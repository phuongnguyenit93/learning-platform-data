# Quản lý cổng, giao thức và giới hạn của chính sách mạng lớp truyền tải

Một ứng dụng Kubernetes có thể có ba cổng phục vụ ba mục đích khác nhau: cổng HTTP cho người dùng, cổng gRPC nội bộ và cổng metrics cho hệ thống giám sát. **Không phải Pod nào trong cluster cũng nên kết nối được tới cả ba cổng.** Khi nhiều workload và nhiều team dùng chung hạ tầng, việc phân luồng mạng cần được mô tả dưới dạng chính sách thay vì dựa vào quy ước “chỉ ứng dụng tin cậy mới biết địa chỉ”.

Đối tượng `NetworkPolicy` của Kubernetes cho phép mô tả **Pod nào được giao tiếp với Pod nào, theo hướng ingress/egress, trên cổng và giao thức nào**. Đây chủ yếu là chính sách ở **lớp mạng/lớp truyền tải (L3/L4)**, không phải tường lửa có khả năng hiểu mọi giao thức ứng dụng. Một rule cho phép TCP cổng 8080 **không biết** request HTTP đó là `GET /health` hay `POST /admin/delete`; việc xác thực người dùng, phân quyền theo đường dẫn và kiểm soát payload phải do thành phần phù hợp ở tầng ứng dụng đảm nhiệm.

Trong chương **NetworkPolicy** của mô-đun **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**, bài học kết nối bảo mật mạng với Pod, Deployment, Service, DNS, CNI, scheduling, RBAC, autoscaling, giám sát và khắc phục sự cố workload theo **trạng thái mong muốn và nguyên tắc vận hành an toàn**.

Sau bài học, bạn có thể:

- Hiểu chính xác cách `podSelector`, `policyTypes`, `ingress` và `egress` xác định các Pod được cách ly.
- Phân biệt **cổng đích** trong NetworkPolicy với cổng Service, `targetPort` và cổng nguồn tạm thời của client.
- Viết rule cho **TCP, UDP, SCTP**, cổng số, cổng có tên và dải `endPort` khi CNI hỗ trợ.
- Diễn giải đúng phép **OR giữa các policy/rule**, phép **AND/OR của selector** và ý nghĩa của danh sách rỗng.
- Thiết kế luồng **DNS UDP/TCP 53** khi áp dụng egress default-deny, tránh vô tình làm ứng dụng mất phân giải tên.
- Nhận diện giới hạn quan trọng: **L7 HTTP/TLS, FQDN, ICMP, hostNetwork, đường qua node, NAT/Service VIP, dual-stack và sự phụ thuộc CNI**.
- Thực hành chính sách **deny ingress → chỉ cho phép một client trên TCP 8080**, trong khi cổng 9090 và client khác vẫn bị chặn.
- Dùng bảng kiểm và quy trình test **positive/negative** để xác minh chính sách thực thi, không nhầm API apply thành bảo mật đã hoạt động.

## 1. NetworkPolicy kiểm soát ở lớp nào?

Một request từ Pod A tới ứng dụng trong Pod B có thể đi qua các lớp:

```mermaid
flowchart LR
    A["Client Pod A"] --> E["Egress policy của A"]
    E --> DNS["DNS / Service discovery"]
    DNS --> VIP["Service VIP / proxy (nếu có)"]
    VIP --> I["Ingress policy của Pod B"]
    I --> TCP["TCP/UDP/SCTP socket trong Pod B"]
    TCP --> APP["HTTP, gRPC, database hoặc giao thức ứng dụng"]
```

Đường trên là **mô hình logic**; không phải thứ tự hook packet filtering cố định cho mọi CNI. Một số dataplane thực thi policy trước/sau dịch địa chỉ Service hoặc trong eBPF thay vì iptables. Điều quan trọng đối với người viết policy là: **cần kiểm tra cả nguồn, đích, giao thức, cổng đích và hướng kết nối**.

### 1.1. L3/L4 khác L7

| Khía cạnh | NetworkPolicy chuẩn có diễn đạt trực tiếp? | Giải pháp phù hợp khi cần nhiều hơn |
| --- | --- | --- |
| Chọn Pod theo nhãn | **Có** | `podSelector`, `namespaceSelector` |
| Cho phép kết nối tới CIDR | **Có** | `ipBlock`, lưu ý NAT/CNI |
| Hướng traffic vào/ra Pod | **Có** | `policyTypes: Ingress/Egress` |
| TCP/UDP/SCTP | **Có trong API**, khả năng thực thi tùy CNI/cluster | CNI hỗ trợ protocol tương ứng |
| Cổng số, cổng tên | **Có** | `ports[].port` |
| Dải cổng liên tiếp | **Có** với `endPort` theo điều kiện hỗ trợ | Kiểm tra CNI và phiên bản |
| HTTP method/path/Host/header | **Không** | Gateway, proxy L7, service mesh, policy mở rộng |
| URL, domain/FQDN cho egress | **Không phải tính năng của NetworkPolicy chuẩn** | DNS-aware egress proxy/CNI extension |
| SNI/certificate identity | **Không** | TLS/mTLS, identity-aware proxy, mesh |
| Giới hạn request/s, quota HTTP | **Không** | Rate limiting tại gateway/app |
| Chặn theo user/JWT/role ứng dụng | **Không** | Authentication/authorization tại L7 |
| ICMP type/code theo policy chuẩn | **Không có trường tương ứng** | CNI policy mở rộng hoặc firewall phù hợp |

**Chốt phạm vi:** NetworkPolicy chuẩn chủ yếu xác định **kết nối L3/L4 có được phép không**, còn ứng dụng vẫn phải tự bảo vệ thao tác có đặc quyền và dữ liệu nhạy cảm.

### 1.2. Muốn policy có tác dụng phải có CNI thực thi

Kubernetes API server có thể chấp nhận một đối tượng `NetworkPolicy` dù cluster **không có plugin mạng thực thi chính sách**. NetworkPolicy không tự biến thành firewall chỉ nhờ tồn tại trong etcd.

Hãy xác nhận từ tài liệu nền tảng:

- CNI đang chạy có hỗ trợ **ingress và egress policy** không?
- Có hỗ trợ **UDP, SCTP, named ports, `endPort` và IPv6** ở chế độ hiện tại không?
- NetworkPolicy có áp dụng cho Pod với `hostNetwork`, tunnel, node-local traffic hay không?
- Policy hoạt động thế nào khi đi qua **Service ClusterIP, NodePort, LoadBalancer, overlay/eBPF hoặc NAT**?

**Không chạy thử trên production bằng cách cố tình khóa kết nối.** Dùng namespace lab với nguồn/đích xác định và test cả luồng cho phép lẫn luồng bị từ chối.

## 2. Cấu trúc NetworkPolicy và ý nghĩa chọn Pod

Ví dụ một chính sách inbound:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: only-web-ingress
  namespace: shop
spec:
  podSelector:
    matchLabels:
      app: checkout
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              role: frontend
      ports:
        - protocol: TCP
          port: 8080
```

Diễn giải:

1. Chính sách ở namespace `shop`.
2. Chỉ áp dụng cho **Pod có nhãn `app=checkout` trong namespace `shop`**.
3. Chỉ cách ly và xác định các luồng **Ingress** của Pod được chọn.
4. Cho phép traffic **TCP tới cổng đích 8080** từ Pod có `role=frontend` trong **cùng namespace**.
5. Không mặc nhiên cấm egress của Pod `checkout` vì chính sách này chỉ có `policyTypes: [Ingress]`.
6. Nếu có một chính sách khác cùng chọn Pod và cho phép thêm một luồng, các luồng được phép được **hợp lại**, không phải bị chính sách này phủ quyết.

### 2.1. `podSelector` ở cấp spec chọn Pod đích của policy

```yaml
spec:
  podSelector: {}
```

Trong một NetworkPolicy thuộc namespace `shop`, `podSelector: {}` chọn **tất cả Pod trong namespace đó**. Đây là cách thường dùng cho default-deny theo hướng ingress/egress.

Ngược lại:

```yaml
spec:
  podSelector:
    matchLabels:
      app: checkout
```

chỉ chọn Pod khớp nhãn. Nếu label sai, một Pod dự định bảo vệ có thể **không bị chọn bởi bất kỳ policy nào**, tức không được cách ly theo cách bạn tưởng.

**Cần phân biệt:** `spec.podSelector` cấp cao chọn Pod **chịu chính sách**; `ingress[].from[].podSelector` hoặc `egress[].to[].podSelector` là **điều kiện cho peer**.

### 2.2. `policyTypes` xác định hướng bị cách ly

```yaml
policyTypes:
  - Ingress
  - Egress
```

Khi một policy chọn Pod với `Ingress` trong `policyTypes`, Pod trở thành **ingress-isolated**: chỉ những kết nối inbound được cho phép bởi **ít nhất một** policy áp dụng mới qua được.

Tương tự, `Egress` làm Pod trở thành **egress-isolated**. Đối với kết nối giữa hai Pod, nếu nguồn bị cách ly egress **và** đích bị cách ly ingress, cần có quyền phù hợp **ở cả hai phía**. Có luồng mở từ nguồn không có nghĩa đích tự động cho phép.

Nên **khai báo `policyTypes` tường minh** để người đọc không phải suy ra mặc định từ sự có mặt của `egress`. Khi không khai báo, Kubernetes áp dụng quy tắc mặc định có liên quan: `Ingress` luôn được xét; `Egress` được thêm khi có các rule egress.

### 2.3. Không có thứ tự deny-then-allow

NetworkPolicy chuẩn có **mô hình cộng dồn quyền cho phép (additive allow)**:

- Không có `deny` rule chuẩn có mức ưu tiên cao để phủ quyết một `allow` khác.
- Không có thứ tự policy “áp dụng policy A trước rồi policy B”.
- Nếu Pod bị cách ly, **hợp của tất cả các luồng được phép** trong các policy chọn Pod quyết định traffic được đi qua.
- Nếu Pod **không** bị chọn bởi policy cách ly theo hướng tương ứng, traffic hướng đó mặc định không bị NetworkPolicy chuẩn hạn chế.

Vì vậy, áp dụng một policy `default-deny` sau khi đã có policy `allow-all-ingress` cùng chọn Pod **không làm allow-all biến mất**. Muốn thu hẹp quyền, phải **loại/sửa policy đang cấp quyền quá rộng**, đồng thời chú ý ownership/GitOps.

## 3. Danh sách rỗng và rule rỗng: khác nhau rất lớn

Đây là nhóm lỗi cú pháp có thể biến một policy hạn chế thành policy mở rộng.

### 3.1. Deny tất cả ingress cho Pod được chọn

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-all-ingress
spec:
  podSelector: {}
  policyTypes:
    - Ingress
  ingress: []
```

Policy này không có rule ingress cho phép. Nếu không có policy khác mở thêm, **mọi inbound traffic được NetworkPolicy quản lý tới Pod trong namespace bị chặn**, còn egress không bị policy này cách ly.

### 3.2. Deny tất cả egress

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-all-egress
spec:
  podSelector: {}
  policyTypes:
    - Egress
  egress: []
```

Lúc này Pod không được NetworkPolicy cho phép gửi egress tới điểm đến nào, **trừ những ngoại lệ/hành vi giao tiếp không thuộc phạm vi chuẩn và cách thực thi CNI**. Hãy đặc biệt xem DNS, control-plane dependencies, telemetry và cloud services trước khi áp dụng.

### 3.3. Một rule `{}` không phải deny

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-all-ingress
spec:
  podSelector: {}
  policyTypes:
    - Ingress
  ingress:
    - {}
```

Rule `- {}` không giới hạn peer hay port, nên **cho phép mọi ingress thuộc phạm vi NetworkPolicy quản lý** tới các Pod được chọn. Nó khác hoàn toàn `ingress: []`.

| Cấu hình | Ý nghĩa đối với hướng đã chọn |
| --- | --- |
| `ingress: []` | Không có rule allow ingress |
| `ingress: - {}` | Một rule cho phép ingress từ mọi peer trên mọi port/protocol được hỗ trợ |
| `egress: []` | Không có rule allow egress |
| `egress: - {}` | Một rule cho phép egress tới mọi đích trên mọi port/protocol được hỗ trợ |
| Bỏ `ports` trong một rule cho phép | Rule đó không giới hạn cổng |
| `ports: []` trong một rule cho phép | Không có giới hạn cổng, tương tự bỏ trường ports |
| Bỏ `from`/`to` trong một rule cho phép | Không giới hạn peer |

Khi review manifest, cần nhìn cả **cấp độ list** lẫn **cấp độ phần tử của list**. Một dấu gạch ngang sai vị trí có thể đảo ngược chủ đích.

## 4. Quy tắc cổng và giao thức trong `ports`

Một `NetworkPolicyPort` có các trường:

```yaml
ports:
  - protocol: TCP
    port: 8080
```

Trong đó:

- `protocol`: `TCP`, `UDP` hoặc `SCTP`; nếu không khai báo thường mặc định là **`TCP`**.
- `port`: **cổng số** (1–65535) hoặc **tên cổng** hợp lệ.
- `endPort`: **số cổng kết thúc** của dải liên tiếp, khi `port` là số; hai đầu của dải được tính vào.
- Nếu rule không có `ports`, nó không bị giới hạn theo cổng/giao thức.

### 4.1. Cho phép nhiều cổng, nhiều protocol

Giả sử Pod backend mở:

- TCP 8080 cho HTTP ứng dụng.
- TCP 9090 cho metrics nội bộ.
- UDP 8125 cho một giao thức telemetry giả định.

Một rule có thể nêu:

```yaml
ports:
  - protocol: TCP
    port: 8080
  - protocol: TCP
    port: 9090
  - protocol: UDP
    port: 8125
```

Mỗi phần tử cho phép **một protocol/cổng đích**; cùng số port giữa TCP và UDP là hai luồng khác nhau. `TCP/8080` **không đồng nghĩa** `UDP/8080`.

**Quan trọng:** nếu cả ba cổng có mức nhạy cảm khác nhau, đừng đặt chung trong một rule từ cùng tập client chỉ cho tiện. Hãy dùng các rule/policy khác nhau theo identity/role của peer.

### 4.2. Rule chia theo nhóm caller và port

```yaml
ingress:
  - from:
      - podSelector:
          matchLabels:
            role: frontend
    ports:
      - protocol: TCP
        port: 8080
  - from:
      - podSelector:
          matchLabels:
            role: monitoring
    ports:
      - protocol: TCP
        port: 9090
```

Mẫu này có ý nghĩa:

- `role=frontend` được tới TCP/8080.
- `role=monitoring` được tới TCP/9090.
- Không phải mọi caller được tới cả hai cổng.

Nếu một Pod mang **cả hai label phù hợp**, hoặc một policy khác mở rộng quyền, Pod có thể được phép trên cả hai cổng. Hãy đọc **hợp quyền của tất cả policy**, không chỉ một YAML.

## 5. TCP, UDP và SCTP: điểm giống và khác

### 5.1. TCP

TCP là giao thức kết nối, thường dùng cho HTTP/HTTPS, gRPC, PostgreSQL, Redis và nhiều dịch vụ khác. Ví dụ:

```yaml
ports:
  - protocol: TCP
    port: 5432
```

Policy này cho phép **kết nối TCP tới cổng đích 5432** đối với peer được chọn, **không có nghĩa PostgreSQL đã bật TLS, xác thực hoặc phân quyền dữ liệu**.

Lưu lượng phản hồi của một kết nối đã được phép thường được CNI xử lý bằng cơ chế theo dõi trạng thái kết nối. Không phải tạo rule “mở toàn bộ cổng nguồn ngẫu nhiên” cho từng TCP response; nhưng phải kiểm tra khả năng thực thi khi dùng giao thức/tunnel đặc biệt.

### 5.2. UDP

UDP dùng cho DNS, một số telemetry, QUIC/HTTP/3, streaming hoặc giao thức ứng dụng riêng.

```yaml
ports:
  - protocol: UDP
    port: 53
```

Cho phép UDP/53 không đảm bảo tên được phân giải: còn cần **đúng đích DNS**, service/pod DNS hoạt động và đường phản hồi. Một số truy vấn DNS có thể dùng **TCP/53** (ví dụ khi dữ liệu lớn, fallback, zone operations hoặc tùy resolver), vì vậy khi thiết kế DNS egress thường cân nhắc cả **UDP và TCP cổng 53**.

Đối với UDP không có handshake TCP, việc gửi một datagram thành công **không chứng minh server nhận và xử lý**; test cần xác minh response hoặc metric ở phía đích.

### 5.3. SCTP

SCTP là giao thức truyền tải phục vụ một số ứng dụng viễn thông/chuyên biệt. Kubernetes NetworkPolicy API có giá trị `SCTP`:

```yaml
ports:
  - protocol: SCTP
    port: 5000
```

Tuy nhiên **không phải mọi CNI, kernel, node image, cloud firewall hoặc load balancer hỗ trợ SCTP**. API accept không chứng minh đường dữ liệu SCTP sẽ được lọc hoặc chuyển tiếp đúng. Cần xác nhận feature trong **cluster và dataplane hiện tại**, rồi kiểm thử bằng client/server SCTP được ủy quyền.

### 5.4. Những giao thức khác nằm ngoài trường `protocol`

`NetworkPolicyPort.protocol` chuẩn **không có giá trị `ICMP`, `ICMPv6` hoặc `ANY`**. Nếu bạn cần chính sách theo ICMP type/code, GRE, ESP, ARP hoặc protocol đặc biệt, NetworkPolicy chuẩn không có mô hình đầy đủ cho yêu cầu đó.

Một số CNI có extension cho ICMP/FQDN/L7, nhưng extension là **đặc thù implementation**, không thể giả định chạy trên mọi cluster. Việc traffic không phải TCP/UDP/SCTP được xử lý thế nào dưới policy cách ly có thể phụ thuộc plugin; **không dùng ping thành công/thất bại làm bằng chứng duy nhất về HTTP policy**.

## 6. Cổng số, cổng có tên và `endPort`

### 6.1. Cổng số

Ví dụ:

```yaml
ingress:
  - ports:
      - protocol: TCP
        port: 8080
```

Ở đây port được hiểu là **cổng đích trên kết nối tới Pod**, không phải cổng nguồn ngẫu nhiên mà client dùng để mở TCP connection.

### 6.2. Cổng có tên

Pod container có thể khai báo:

```yaml
containers:
  - name: api
    image: registry.example.com/team/api:1.0.0
    ports:
      - name: web
        containerPort: 8080
        protocol: TCP
```

Policy ingress có thể tham chiếu:

```yaml
ports:
  - protocol: TCP
    port: web
```

`web` được hiểu như tên cổng tương ứng ở **Pod đích được policy bảo vệ**. Ưu điểm là khi tên `web` giữ nguyên nhưng container port thay đổi hợp lệ, rule có thể tiếp tục dùng tên thay vì hard-code số, với điều kiện CNI thực thi named ports đúng.

**Không nhầm:** `port: web` của NetworkPolicy không có nghĩa “cho phép mọi kết nối tới Service tên web”. Đây là **tên container port**, không phải tên Service. Trong manifest lab, named port `web` sẽ tương ứng **TCP/8080** của container receiver.

Với **egress named port**, việc ánh xạ thường gắn với **Pod đích**. Kết nối tới IP ngoài cluster hoặc `ipBlock` không có Pod đích/port-name rõ ràng có thể không mang ý nghĩa bạn mong đợi; nên dùng **cổng số** khi cho phép egress tới endpoint ngoài.

### 6.3. Dải cổng bằng `endPort`

Ví dụ ứng dụng thật có ba cổng TCP liên tiếp:

```yaml
ports:
  - protocol: TCP
    port: 8080
    endPort: 8082
```

Rule trên mô tả cổng **8080, 8081 và 8082**, bao gồm hai đầu. Không có ba lần rule riêng nếu CNI hỗ trợ `endPort`.

Các quy tắc quan trọng:

1. `endPort` là **số nguyên lớn hơn hoặc bằng `port`**.
2. `port` **phải là cổng số** khi dùng `endPort`, không dùng `port: web` đi với `endPort`.
3. Không vượt miền giá trị port hợp lệ 1–65535.
4. `endPort` chỉ mở rộng **dải số port**, không mở rộng tới protocol khác hoặc peer khác.
5. **Support ở API/server không đồng nghĩa CNI hỗ trợ enforcement endPort**; kiểm tra plugin trước khi production.

**Không mở dải rộng như 1–65535 vì “dễ cấu hình”.** Tập port càng rộng thì diện tích tấn công càng lớn, nhất là khi process thay đổi hoặc một container mới vô tình lắng nghe cổng chưa được xét duyệt.

## 7. Service `port`, `targetPort` và cổng mà NetworkPolicy xét

Đây là nguồn lỗi phổ biến khi ứng dụng được Service expose một cổng khác với cổng thực tế của Pod.

Giả sử:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: orders
spec:
  selector:
    app: orders
  ports:
    - name: http
      port: 80
      targetPort: 8080
      protocol: TCP
```

Backend thực sự lắng nghe **TCP/8080**; client gọi `http://orders:80`. Service dataplane chuyển kết nối đến Pod endpoint với cổng đích **8080**.

Vì NetworkPolicy áp dụng cho **kết nối tới Pod**, rule ingress thông thường cần cho phép **cổng đích container là 8080**, không phải Service port 80:

```yaml
ingress:
  - from:
      - podSelector:
          matchLabels:
            role: frontend
    ports:
      - protocol: TCP
        port: 8080
```

Hoặc dùng `port: web` nếu Pod backend khai báo named container port `web=8080`.

### 7.1. Bảng ánh xạ cổng

| Thuộc tính | Ví dụ | Có ý nghĩa tại đâu? |
| --- | --- | --- |
| Client URL | `http://orders:80` | Client kết nối Service DNS/VIP cổng 80 |
| `Service.spec.ports[].port` | `80` | Cổng frontend của Service |
| `Service.spec.ports[].targetPort` | `8080` hoặc `web` | Cổng endpoint Pod nhận traffic |
| `Pod.spec.containers[].ports[].containerPort` | `8080` | Khai báo cổng container; không tự mở socket |
| `NetworkPolicy.ingress[].ports[].port` | `8080` hoặc `web` | Port đích được phép tới Pod |
| TCP source port của client | Ví dụ `49152` | Cổng tạm do client chọn, **không phải port cần mở trong rule ingress** |

**Lưu ý về thời điểm NAT:** IP đích và quá trình đánh giá egress `ipBlock`/Service VIP có thể khác nhau giữa CNI/dataplane. Bảng trên mô tả ý nghĩa chung của **ingress destination port tại Pod**, không phải quy tắc tuyệt đối về thứ tự iptables/eBPF/NAT trong mọi nền tảng.

### 7.2. Container port declaration không thay khả năng lắng nghe

`containerPort: 8080` chỉ là metadata có ích cho đặt tên, Service và tooling. Ứng dụng phải thực sự bind socket tới địa chỉ/cổng đúng. Một Pod có cổng được policy cho phép vẫn có thể trả **connection refused** vì process chưa listen; đây là lỗi khác với packet bị policy drop.

### 7.3. Đừng dùng port-forward để chứng minh NetworkPolicy

`kubectl port-forward` đi qua cơ chế API server/kubelet/tunnel, không giống traffic từ một Pod client bình thường qua CNI. Kết quả port-forward thành công **không xác nhận** NetworkPolicy trên đường **Pod A → Service/Pod B** cho phép kết nối.

Để kiểm chứng, nên chạy client trong Pod test riêng và gửi TCP/UDP traffic thực trong cluster.

## 8. Giới hạn peer bằng Pod, namespace và CIDR

Một rule `from` (ingress) hoặc `to` (egress) có thể kết hợp:

- `podSelector`: chọn Pod theo label.
- `namespaceSelector`: chọn namespace theo label.
- `ipBlock`: chọn IP/CIDR, có thể có `except`.

### 8.1. Chỉ Pod trong cùng namespace

```yaml
ingress:
  - from:
      - podSelector:
          matchLabels:
            role: frontend
    ports:
      - protocol: TCP
        port: 8080
```

Khi chỉ có `podSelector` trong `from` mà không có `namespaceSelector`, nó chọn các Pod **ở cùng namespace với NetworkPolicy**.

### 8.2. Kết hợp namespaceSelector **và** podSelector: phép AND

```yaml
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            networking.example.com/team: shop
        podSelector:
          matchLabels:
            role: frontend
    ports:
      - protocol: TCP
        port: 8080
```

**Cả hai selector trong cùng một phần tử peer** nghĩa là Pod phải vừa có `role=frontend` **và** ở namespace mang `networking.example.com/team=shop`.

### 8.3. Hai phần tử peer: phép OR

```yaml
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            networking.example.com/team: shop
      - podSelector:
          matchLabels:
            role: frontend
    ports:
      - protocol: TCP
        port: 8080
```

Hai phần tử trong list `from` có nghĩa:

- **Mọi Pod** trong namespace có label team=shop **HOẶC**
- Những Pod `role=frontend` trong **namespace hiện tại**.

Nó **rộng hơn** ví dụ AND. **Một dấu `-` khác vị trí có thể thay đổi ranh giới tin cậy rất lớn.**

### 8.4. Giới hạn theo IP/CIDR

```yaml
egress:
  - to:
      - ipBlock:
          cidr: 198.51.100.0/24
          except:
            - 198.51.100.128/25
    ports:
      - protocol: TCP
        port: 443
```

Đây là **địa chỉ dành cho tài liệu**, không phải allowlist production. Rule minh họa cho phép TCP/443 tới phần `198.51.100.0/24` **không thuộc** `198.51.100.128/25`.

Các điểm cần nhớ:

- `except` chỉ loại **dải con** của `cidr`, không phải một rule deny áp dụng toàn cluster.
- `ipBlock` phù hợp khi cần định nghĩa dải **đích bên ngoài** có địa chỉ có ý nghĩa ổn định; tránh dùng nó để xác thực identity các Pod vốn có IP thay đổi.
- Trên mạng có NAT/Service VIP, **thời điểm dịch địa chỉ** và cách CNI nhận diện `ipBlock` có thể làm kết quả khác nhau theo nền tảng.
- `namespaceSelector`/`podSelector` thường phù hợp hơn IP cứng cho traffic giữa các workload Kubernetes.

### 8.5. Có thể nhầm label với danh tính bảo mật

Một policy dùng `role: frontend` chỉ thực sự tạo ranh giới nếu **không phải mọi người dùng đều được sửa label để tự nhận vai trò**. Người có quyền tạo Pod tùy ý trong namespace hoặc patch nhãn Pod/namespace có thể làm một Pod khớp selector nếu không có admission/ownership phù hợp.

NetworkPolicy theo label không thay Kubernetes RBAC, admission và quản lý danh tính ứng dụng. Với yêu cầu multi-tenant nhạy cảm, phải xác định **ai được quyền thay label tạo ra quyền mạng**.

## 9. Egress default-deny và bài toán DNS

Một workload được chặn mọi egress cũng không thể tùy ý kết nối tới **DNS server** để tìm địa chỉ Service, trừ khi CNI có ngoại lệ hoặc đã có rule khác mở luồng.

### 9.1. Tại sao phải cho phép DNS?

Client thực hiện:

```text
GET http://orders.shop.svc.cluster.local:80/
          │
          ├── DNS query tới CoreDNS hoặc NodeLocal DNSCache
          │
          └── TCP connection tới Service/Pod backend
```

Hai luồng khác nhau:

1. DNS client → DNS server, thường UDP/53, đôi khi TCP/53.
2. Client → ứng dụng backend, ví dụ TCP/8080 hoặc frontend Service port tương ứng.

Cho phép TCP/8080 tới Pod backend **không tự cho phép DNS/53**. Nếu DNS bị chặn, lệnh `curl http://orders` thất bại vì không tìm được tên, dễ bị hiểu nhầm là Service không hoạt động.

### 9.2. Ví dụ chỉ mở DNS tới CoreDNS có nhãn đã kiểm chứng

Giả sử cluster dùng CoreDNS Pods trong namespace có label chuẩn `kubernetes.io/metadata.name=kube-system` và CoreDNS Pod có label `k8s-app=kube-dns`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-dns-egress
spec:
  podSelector:
    matchLabels:
      app: api-client
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: kube-system
          podSelector:
            matchLabels:
              k8s-app: kube-dns
      ports:
        - protocol: UDP
          port: 53
        - protocol: TCP
          port: 53
```

Đây là **mẫu phụ thuộc nhãn thực tế**:

- Không phải mọi cluster sử dụng nhãn `k8s-app=kube-dns`.
- DNS có thể chạy qua **NodeLocal DNSCache** ở địa chỉ node-local/hostNetwork, và cách NetworkPolicy xử lý luồng đó có thể khác.
- Một số hệ thống dùng DNS proxy/CNI DNS policy hoặc resolver ngoài namespace `kube-system`.
- DNS Service VIP và đường NAT có thể làm việc lọc theo endpoint thay đổi theo implementation.

**Không apply nguyên mẫu trước khi kiểm tra DNS architecture/labels bằng quyền đọc được cấp.** Hãy xác minh luồng thực tế tới DNS server của Pod rồi viết policy tương ứng, thay vì mở `UDP/53` tới toàn Internet cho tiện.

### 9.3. DNS được phép không có nghĩa mọi tên miền được phép

Policy trên cho client hỏi DNS server, **không tự quyết định được FQDN nào hợp lệ**. NetworkPolicy chuẩn không có trường “`to: example.com`”.

Nếu yêu cầu nghiệp vụ là “chỉ được kết nối API `payments.example.com` qua HTTPS”, cần cân nhắc **FQDN-aware policy của CNI**, egress proxy, service mesh hoặc application gateway được quản trị, bao gồm vấn đề DNS cache, IP thay đổi, CDN, SNI và HTTP Host. **Không dùng allow toàn bộ TCP/443** rồi gọi đó là kiểm soát domain.

### 9.4. Kết nối cần cả hai phía cho phép

Ví dụ Pod A trong namespace `client` bị Egress-isolated, Pod B trong `server` bị Ingress-isolated:

```text
Client A → TCP/8080 → Server B
     │                     │
     └─ Egress allow?      └─ Ingress allow?

           Cả hai đều phải cho phép nếu đều bị isolate.
```

Một bên cho phép không bù được bên kia đang chặn. Đọc mọi policy chọn **Pod nguồn** và **Pod đích**, không chỉ policy trong namespace server.

## 10. Những giới hạn quan trọng của NetworkPolicy chuẩn

### 10.1. Không kiểm soát trực tiếp HTTP/gRPC method, path và header

```text
TCP/8080 allowed
 ├── GET /health
 ├── GET /orders
 ├── POST /orders
 └── DELETE /admin/accounts
```

NetworkPolicy không phân biệt bốn request trên nếu chúng dùng cùng **địa chỉ peer, cổng và giao thức**. Muốn phân quyền endpoint, cần authentication/authorization trong ứng dụng hoặc API gateway/service mesh có policy L7 phù hợp.

### 10.2. Không kiểm chứng danh tính TLS hoặc JWT

Cho phép TCP/443 **không có nghĩa** certificate hợp lệ, client đã xác thực hoặc user được phép đọc dữ liệu. TLS handshake, certificate SAN/SNI, mTLS và JWT/role authorization đều cần giải pháp ở lớp khác.

### 10.3. Không có deny ưu tiên hoặc thứ tự rule

Không thể viết một NetworkPolicy chuẩn kiểu “deny mọi ingress nhưng override bằng allow khác có priority” theo mô hình firewall priority. Quy tắc là **hợp của allow**. Một policy mở nhầm sẽ mở thêm luồng kể cả khi default-deny vẫn tồn tại.

### 10.4. ICMP và các gói không phải TCP/UDP/SCTP

NetworkPolicy v1 không có rule `protocol: ICMP` hoặc policy cho ICMP type/code. Hành vi đối với ICMP, ARP, một số traffic node và các giao thức đặc biệt phụ thuộc CNI/kernel; không suy ra “ping thất bại nghĩa HTTP được chặn” hoặc ngược lại.

### 10.5. `hostNetwork`, node-local và system traffic

Một số nguồn/đích đặc biệt không được bảo vệ theo đúng kiểu **Pod-to-Pod thông thường**:

- Pod `hostNetwork: true` chia sẻ network namespace với node; CNI có thể áp dụng policy theo cách khác, hoặc không phân biệt peer như Pod riêng.
- Traffic trực tiếp từ/to **node chạy Pod** có những ngoại lệ và hành vi theo tiêu chuẩn/nền tảng; NetworkPolicy không thay host firewall.
- Kubelet probes, node-local DNS, CNI agents, CSI, API server, mesh sidecars hoặc cloud metadata endpoint có thể đi qua các đường khác.
- NetworkPolicy không thay security group, firewall VPC, node firewall, Kubernetes RBAC hoặc isolation của runtime.

**Không thiết kế ranh giới bảo mật host/node chỉ bằng NetworkPolicy chuẩn**. Hãy đọc chính sách nền tảng và kiểm thử đúng flow cần bảo vệ.

### 10.6. Không đảm bảo cách đánh giá trước/sau NAT ở mọi CNI

Một số đường kết nối tới Service VIP, NodePort hoặc LoadBalancer đi qua DNAT/SNAT. Nếu `ipBlock` dựa vào IP mà policy implementation thấy **sau khi dịch địa chỉ**, rule có thể không khớp dải IP ban đầu; implementation khác có thể hành xử khác.

Trong production, khi muốn chặn theo external CIDR hoặc Service IP, xác minh **chính xác CNI/dataplane đang dùng** và kết quả test. Ưu tiên selector theo Pod/namespace cho traffic nội bộ khi phù hợp.

### 10.7. IPv4, IPv6 và dual-stack

Một policy dùng `ipBlock.cidr: 10.0.0.0/8` chỉ mô tả IPv4. Khi Pod có IPv6, cần xem IPv6 CIDR/policy behavior tương ứng; không để đường IPv6 vô tình trở thành lối đi ngoài kiểm soát.

`podSelector`/`namespaceSelector` giúp chọn workload độc lập với IP cụ thể, nhưng **CNI vẫn phải hỗ trợ và thực thi NetworkPolicy cho IPv6**. Dùng test IPv4 và IPv6 riêng khi cluster dual-stack.

### 10.8. Policy không sửa lỗi cấu hình ứng dụng

Nếu backend không mở socket, Pod chưa Ready, Service selector sai, EndpointSlice trống hoặc DNS lỗi, việc tạo một allow-all policy có thể **không giải quyết gì** nhưng lại làm hệ thống kém an toàn.

Luôn chẩn đoán lần lượt: **địa chỉ/selector → endpoint → DNS → Pod listen → NetworkPolicy/CNI → TLS/HTTP/application**.

## 11. Thực hành: cô lập TCP/8080, chặn TCP/9090 và client không được cấp quyền

Lab này tạo một backend phục vụ **hai cổng TCP** và hai client trong namespace riêng:

- `policy-web`: Deployment một Pod, ứng dụng HTTP demo lắng nghe `8080` (cổng “web”) và `9090` (cổng “admin” giả).
- `web-l4`: ClusterIP Service ánh xạ `port 80 → targetPort 8080` và `port 9090 → targetPort 9090`.
- `policy-approved`: Pod client có nhãn `role=approved-client`.
- `policy-other`: Pod client có nhãn `role=other-client`.
- `deny-web-ingress`: policy chặn tất cả ingress tới Pod backend.
- `allow-approved-web`: policy mở **TCP 8080** cho client đã được gắn nhãn `approved-client`.

Kết quả cần kiểm chứng:

| Thời điểm | Client | TCP tới Service `:80` → Pod 8080 | TCP tới Service `:9090` → Pod 9090 |
| --- | --- | --- | --- |
| Trước khi áp dụng NetworkPolicy | Approved | Có thể kết nối | Có thể kết nối |
| Trước khi áp dụng NetworkPolicy | Other | Có thể kết nối | Có thể kết nối |
| Sau `deny-web-ingress` | Approved | Bị chặn | Bị chặn |
| Sau `deny-web-ingress` | Other | Bị chặn | Bị chặn |
| Sau khi thêm `allow-approved-web` | Approved | **Được phép** | Bị chặn |
| Sau khi thêm `allow-approved-web` | Other | Bị chặn | Bị chặn |

Đây là **kết quả mục tiêu trên CNI thực thi NetworkPolicy đúng**. Nếu plugin không hỗ trợ policy, bảng kết quả không nhất thiết xảy ra. “Bị chặn” có thể biểu hiện timeout/drop; một số dataplane trả lỗi nhanh, nên không dựa vào một thông báo cụ thể.

### 11.1. Điều kiện và giới hạn an toàn

Bạn cần:

- Một cluster/sandbox cho phép tạo namespace, Pod, Deployment, Service và NetworkPolicy.
- CNI được xác nhận có **thực thi NetworkPolicy ingress**.
- Quyền xem Pod/EndpointSlice/Events và quyền `pods/exec` trong namespace lab để kiểm tra.
- Node pull được image `busybox:1.36`.

Lab **không** thay CNI, không can thiệp iptables/eBPF/node firewall và không tạo tải lớn. Không chạy trong namespace ứng dụng đang phục vụ người dùng thật.

### 11.2. Namespace riêng và quyền cần thiết

```bash
kubectl config current-context
kubectl cluster-info
kubectl create namespace np-l4-lab

kubectl auth can-i create deployments.apps -n np-l4-lab
kubectl auth can-i create services -n np-l4-lab
kubectl auth can-i create pods -n np-l4-lab
kubectl auth can-i create networkpolicies.networking.k8s.io -n np-l4-lab
kubectl auth can-i create pods/exec -n np-l4-lab
```

Nếu namespace đã tồn tại hoặc thuộc đội khác, chọn tên riêng được phép và thay đồng bộ trong lệnh. **Không tạo RoleBinding cluster-admin để “vượt qua” giới hạn cluster**.

### 11.3. Tạo file `np-workloads.yaml`

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: policy-web
  labels:
    app: policy-web
spec:
  replicas: 1
  selector:
    matchLabels:
      app: policy-web
  template:
    metadata:
      labels:
        app: policy-web
    spec:
      automountServiceAccountToken: false
      securityContext:
        fsGroup: 10001
      containers:
        - name: web
          image: busybox:1.36
          imagePullPolicy: IfNotPresent
          command: ["/bin/sh", "-ec"]
          args:
            - |
              printf 'hello-from-policy-web\n' > /tmp/index.html
              httpd -p 8080 -h /tmp
              exec httpd -f -p 9090 -h /tmp
          ports:
            - name: web
              containerPort: 8080
              protocol: TCP
            - name: admin
              containerPort: 9090
              protocol: TCP
          readinessProbe:
            httpGet:
              path: /
              port: web
            periodSeconds: 5
            timeoutSeconds: 2
          resources:
            requests:
              cpu: 20m
              memory: 16Mi
            limits:
              cpu: 100m
              memory: 64Mi
          volumeMounts:
            - name: web-root
              mountPath: /tmp
          securityContext:
            runAsNonRoot: true
            runAsUser: 10001
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
      volumes:
        - name: web-root
          emptyDir:
            sizeLimit: 16Mi
---
apiVersion: v1
kind: Service
metadata:
  name: web-l4
spec:
  type: ClusterIP
  selector:
    app: policy-web
  ports:
    - name: web
      port: 80
      targetPort: web
      protocol: TCP
    - name: admin
      port: 9090
      targetPort: admin
      protocol: TCP
---
apiVersion: v1
kind: Pod
metadata:
  name: policy-approved
  labels:
    role: approved-client
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  containers:
    - name: toolbox
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["sleep 3600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
---
apiVersion: v1
kind: Pod
metadata:
  name: policy-other
  labels:
    role: other-client
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  containers:
    - name: toolbox
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["sleep 3600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

**Điểm thiết kế lab:**

1. BusyBox `httpd` phục vụ cùng một nội dung demo trên cổng 8080 và 9090; không có thông tin nhạy cảm.
2. `Service` chuyển `80 → 8080` để kiểm chứng policy phải nhắm **cổng thực của Pod**.
3. `fsGroup` và `emptyDir` cung cấp thư mục `/tmp` cho container non-root ghi file HTML; không dùng `hostPath`.
4. Hai client chỉ khác **nhãn role**, không có ServiceAccount API token; nhãn phục vụ mô phỏng policy, **không phải danh tính bảo mật chống giả mạo**.
5. Nếu cluster có admission khác, Pod có thể bị thay đổi/default tài nguyên hoặc policy; đọc Pod thực để xác minh.

### 11.4. Dry-run, apply và baseline không có policy

```bash
kubectl -n np-l4-lab apply --dry-run=server -f np-workloads.yaml
kubectl -n np-l4-lab apply -f np-workloads.yaml

kubectl -n np-l4-lab rollout status deployment/policy-web --timeout=180s
kubectl -n np-l4-lab wait --for=condition=Ready pod/policy-approved --timeout=120s
kubectl -n np-l4-lab wait --for=condition=Ready pod/policy-other --timeout=120s

kubectl -n np-l4-lab get deployment,pods,services -o wide
kubectl -n np-l4-lab get endpointslices \
  -l kubernetes.io/service-name=web-l4 -o yaml
```

Khi **chưa có NetworkPolicy khác chọn các Pod lab**, kiểm tra kết nối từ cả hai client tới cả hai cổng:

```bash
kubectl -n np-l4-lab exec pod/policy-approved -- \
  wget -T 3 -t 1 -qO- http://web-l4:80/

kubectl -n np-l4-lab exec pod/policy-approved -- \
  wget -T 3 -t 1 -qO- http://web-l4:9090/

kubectl -n np-l4-lab exec pod/policy-other -- \
  wget -T 3 -t 1 -qO- http://web-l4:80/

kubectl -n np-l4-lab exec pod/policy-other -- \
  wget -T 3 -t 1 -qO- http://web-l4:9090/
```

Kết quả HTTP thành công thông thường trả về:

```text
hello-from-policy-web
```

Đây là **kết quả dự kiến**, không phải output từ cluster đã chạy. Nếu một trong bốn kiểm tra baseline không thành công, **dừng lại và sửa nguyên nhân** (DNS, EndpointSlice, image, Pod Ready, CNI, policy khác) trước khi thêm deny policy; nếu không, bạn sẽ không chứng minh được nguyên nhân do NetworkPolicy.

### 11.5. Áp dụng `deny-web-ingress`

Lưu `np-deny.yaml`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-web-ingress
spec:
  podSelector:
    matchLabels:
      app: policy-web
  policyTypes:
    - Ingress
  ingress: []
```

Tạo policy:

```bash
kubectl -n np-l4-lab apply --dry-run=server -f np-deny.yaml
kubectl -n np-l4-lab apply -f np-deny.yaml
kubectl -n np-l4-lab get networkpolicies
kubectl -n np-l4-lab describe networkpolicy deny-web-ingress
```

Giờ thử lại **cùng phép đo**:

```bash
kubectl -n np-l4-lab exec pod/policy-approved -- \
  wget -T 3 -t 1 -qO- http://web-l4:80/

kubectl -n np-l4-lab exec pod/policy-other -- \
  wget -T 3 -t 1 -qO- http://web-l4:80/
```

Nếu CNI thực thi policy và không có rule mở rộng khác, các kết nối ingress TCP tới `policy-web` từ client Pod sẽ bị **từ chối hoặc timeout**. Kiểm tra sau khi policy đã hội tụ; không gắn cứng kỳ vọng một chuỗi lỗi `wget` cụ thể.

**Đừng kết luận chỉ từ readinessProbe:** kubelet có thể kiểm tra readiness từ node theo đường traffic đặc biệt mà NetworkPolicy xử lý khác. Pod vẫn Ready trong khi client Pod bình thường không thể kết nối, hoàn toàn có thể xảy ra.

### 11.6. Chỉ cho phép client đã phê duyệt tới TCP 8080

Lưu `np-allow.yaml`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-approved-web
spec:
  podSelector:
    matchLabels:
      app: policy-web
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              role: approved-client
      ports:
        - protocol: TCP
          port: web
```

**`port: web` là cổng TCP 8080 được khai báo ở container Pod backend**, không phải Service port 80. Nhãn `approved-client` chỉ có ý nghĩa cho các Pod trong namespace lab.

Áp dụng:

```bash
kubectl -n np-l4-lab apply --dry-run=server -f np-allow.yaml
kubectl -n np-l4-lab apply -f np-allow.yaml
kubectl -n np-l4-lab get networkpolicies
kubectl -n np-l4-lab describe networkpolicy allow-approved-web
```

Thử đủ ma trận:

```bash
# Được phép: approved client → Service:80 → Pod:8080
kubectl -n np-l4-lab exec pod/policy-approved -- \
  wget -T 3 -t 1 -qO- http://web-l4:80/

# Bị chặn: approved client → Service:9090 → Pod:9090
kubectl -n np-l4-lab exec pod/policy-approved -- \
  wget -T 3 -t 1 -qO- http://web-l4:9090/

# Bị chặn: other client → Service:80 → Pod:8080
kubectl -n np-l4-lab exec pod/policy-other -- \
  wget -T 3 -t 1 -qO- http://web-l4:80/

# Bị chặn: other client → Service:9090 → Pod:9090
kubectl -n np-l4-lab exec pod/policy-other -- \
  wget -T 3 -t 1 -qO- http://web-l4:9090/
```

Ở môi trường lab có một CNI hỗ trợ NetworkPolicy/named port và không có policy khác mở thêm, kết quả kỳ vọng là **chỉ phép thử đầu tiên trả nội dung HTML demo**. Nếu port 9090 vẫn thông, hãy kiểm tra mọi policy đang chọn Pod đích và hỗ trợ enforcement của CNI; default-deny policy vẫn tồn tại nhưng **không phủ quyết một allow khác**.

### 11.7. Thử thay named port bằng port số

Nếu CNI không hỗ trợ named port đúng kỳ vọng, hãy kiểm tra capability trước. Có thể sửa file `np-allow.yaml` **của lab** từ:

```yaml
ports:
  - protocol: TCP
    port: web
```

thành:

```yaml
ports:
  - protocol: TCP
    port: 8080
```

Sau đó apply lại policy đã sửa, chờ policy hội tụ và thử lại ma trận. **Đừng biến thay đổi này thành giải pháp khắc phục bảo mật mặc định** nếu chưa xác định vì sao named port thất bại: nguyên nhân cũng có thể là client DNS, CNI hoặc selector.

### 11.8. Dọn lab theo thứ tự

Chỉ trong namespace do bạn sở hữu:

```bash
kubectl -n np-l4-lab delete -f np-allow.yaml
kubectl -n np-l4-lab delete -f np-deny.yaml
kubectl -n np-l4-lab delete -f np-workloads.yaml
```

Chỉ xóa namespace nếu chính bạn đã tạo riêng và đã xác nhận không có tài nguyên của người khác:

```bash
kubectl delete namespace np-l4-lab
```

**Không dùng lệnh `delete networkpolicy --all` trong namespace chung**, vì nó có thể gỡ các ranh giới mạng không thuộc bài tập.

## 12. Mở rộng có kiểm soát: Egress và nhiều loại cổng

Lab chính chỉ áp dụng **Ingress** vào Pod server. Trong production thường cần thêm Egress, nhưng phải tạo policy có chủ đích theo dependency.

### 12.1. Chỉ cho phép client tới backend ứng dụng

Giả sử client `role=approved-client` cần tới Pod `app=policy-web` trên TCP/8080:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: client-egress-web-only
spec:
  podSelector:
    matchLabels:
      role: approved-client
  policyTypes:
    - Egress
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: policy-web
      ports:
        - protocol: TCP
          port: 8080
```

**Không apply riêng manifest này rồi kỳ vọng URL `http://web-l4` vẫn phân giải**, vì nó **chưa mở DNS egress**. Để dùng Service name, thêm rule DNS phù hợp với DNS architecture thực tế (mục 9) hoặc kiểm chứng bằng địa chỉ Pod chỉ trong lab.

### 12.2. Không nên mở toàn bộ UDP khi chỉ cần DNS

Sai lầm thường gặp:

```yaml
egress:
  - ports:
      - protocol: UDP
```

Trong một rule cho phép như trên, không có `port` và không có `to`, ý nghĩa là **cho phép UDP tới mọi đích và mọi cổng UDP**, không riêng DNS. Cần chỉ định đúng **peer DNS + UDP/53 và TCP/53** theo hệ thống, không dùng một rule “UDP bất kỳ”.

### 12.3. Kiểm tra endPort bằng bài test được phê duyệt

Nếu ứng dụng cần dải TCP/8100–8110, policy ứng viên:

```yaml
ports:
  - protocol: TCP
    port: 8100
    endPort: 8110
```

Trong môi trường thử nghiệm, cần có **server thực sự lắng nghe** cổng đầu, giữa và cuối, cùng một cổng **ngoài dải**, để test cả positive và negative. Nếu không có tiến trình lắng nghe, kết quả `connection refused` không chứng minh NetworkPolicy đã chặn.

Nếu CNI không hỗ trợ `endPort`, cân nhắc liệt kê từng cổng cần thiết thay vì để dải chưa được enforce nhưng tưởng đã bảo vệ.

### 12.4. UDP và SCTP cần công cụ test riêng

`wget`/`curl` mặc định kiểm tra HTTP qua TCP, **không phải UDP hoặc SCTP**. Muốn test UDP cần ứng dụng phản hồi hoặc bộ thu có log/metric để chứng minh datagram được nhận; với SCTP cần client/server SCTP, node và CNI hỗ trợ. Không dùng một lệnh TCP thành công để xác nhận policy UDP/SCTP.

## 13. Quy trình chẩn đoán mạng khi policy không hoạt động như mong đợi

### 13.1. Đọc đối tượng và trạng thái ứng dụng trước

```bash
kubectl config current-context
kubectl -n np-l4-lab get pods -o wide --show-labels
kubectl -n np-l4-lab get services,networkpolicies -o wide
kubectl -n np-l4-lab get deployments

kubectl -n np-l4-lab get endpointslices \
  -l kubernetes.io/service-name=web-l4 -o yaml

kubectl -n np-l4-lab get networkpolicy deny-web-ingress -o yaml
kubectl -n np-l4-lab get networkpolicy allow-approved-web -o yaml
kubectl -n np-l4-lab get events \
  --sort-by=.metadata.creationTimestamp
```

Những dữ liệu trên giúp xác minh **Pod labels**, Service selector/port, EndpointSlice Ready và YAML policy đã được API server lưu. Kubernetes Events thường **không ghi từng gói tin bị NetworkPolicy drop**, nên không có `Event Denied` không chứng minh traffic được cho phép.

### 13.2. Chẩn đoán từ client Pod

```bash
# DNS: tên Service được phân giải không?
kubectl -n np-l4-lab exec pod/policy-approved -- \
  nslookup web-l4

# Kết nối đúng cổng phục vụ HTTP có phản hồi không?
kubectl -n np-l4-lab exec pod/policy-approved -- \
  wget -T 3 -t 1 -qO- http://web-l4:80/

# Cổng khác phải được kiểm chứng riêng
kubectl -n np-l4-lab exec pod/policy-approved -- \
  wget -T 3 -t 1 -qO- http://web-l4:9090/
```

Nếu tên phân giải thất bại, đừng lập tức sửa `ingress` ở Pod server: **DNS query xuất phát từ client** và có thể bị client egress policy hoặc lỗi DNS/NodeLocal DNSCache.

Nếu DNS đúng, xem port Service/targetPort, Pod readiness, luật egress nguồn, luật ingress đích, rồi mới kiểm tra CNI flow logs hoặc dataplane với quyền phù hợp.

### 13.3. Phân biệt dấu hiệu

| Dấu hiệu | Có thể do | Cách phân biệt |
| --- | --- | --- |
| DNS không resolve Service | CoreDNS/NodeLocal lỗi, egress DNS bị chặn, sai tên namespace | `nslookup` và kiểm tra DNS flow |
| `connection refused` | Không có tiến trình listen, Pod/port sai, dataplane phản hồi reject | Kiểm tra backend socket/log và lệnh baseline |
| Timeout TCP | NetworkPolicy drop, route/CNI/firewall, node pressure, backend treo | So allowed/denied matrix và flow logs |
| Một client thành công, client khác không | Selector/namespace labels, egress/ingress rules, app identity | So Pod labels và policy effective |
| TCP/8080 chạy, TCP/9090 không | Có thể đúng port rule, hoặc 9090 chưa listen | Test 9090 **trước khi áp policy** để chứng minh listener hoạt động |
| Mọi client vẫn vào được sau default-deny | CNI không enforce, policy không chọn Pod, allow policy khác, host bypass | So selectors, các policy và plugin support |
| Service có endpoint nhưng traffic vẫn fail | NetworkPolicy, app port, CNI, NAT, DNS cache | Service/EndpointSlice và Pod-IP test |
| Một namespace hoạt động, namespace khác bị chặn | `namespaceSelector`, labels hoặc policy khác | So namespace labels và peer list AND/OR |
| `ICMP ping` được nhưng HTTP bị chặn | ICMP không theo cùng rule TCP hoặc CNI xử lý khác | Test đúng TCP/port, không dùng ping suy luận |
| IPv4 hoạt động, IPv6 lỗi | CNI IPv6 policy/route, backend bind, EndpointSlice.addressType | Test từng family, logs/router |
| Lỗi chỉ qua NodePort/LoadBalancer | NAT/SNAT, node/network security group, source IP preservation | So đường Pod-to-Pod và external LB |

### 13.4. Các bước xử lý không mở rộng quyền bừa bãi

1. Xác nhận policy có **chọn đúng Pod** hay không.
2. Xác nhận hướng `Ingress`/`Egress` và tất cả policy có thể mở quyền.
3. So **peer selector**: cùng namespace, cross-namespace AND, các phần tử OR, IP CIDR.
4. So **protocol và cổng đích thực**, đặc biệt khi Service `port != targetPort`.
5. Nếu lỗi DNS, kiểm tra DNS client egress policy và kiến trúc CoreDNS/NodeLocal.
6. Kiểm tra API resource, EndpointSlice, Pod readiness và socket lắng nghe.
7. Kiểm chứng CNI có **NetworkPolicy enforcement** đúng loại protocol/feature không.
8. Chỉ khi đã khoanh vùng, sửa policy tối thiểu qua GitOps/CI và chạy lại positive/negative matrix.

Không phản ứng bằng cách áp `ingress: - {}` hoặc `egress: - {}` trên production khi chưa hiểu hậu quả, vì đó là **mở toàn bộ hướng tương ứng**.

## 14. Ranh giới bảo mật: NetworkPolicy và những công cụ bổ sung

### 14.1. RBAC và quyền quản trị policy

Người có quyền `create/patch/delete networkpolicies` trong namespace có thể thay đổi phân vùng mạng theo khả năng policy. Người có quyền đổi Pod labels, namespace labels hoặc controller Pod templates cũng có thể ảnh hưởng đối tượng được chọn.

| Quyền | Rủi ro | Biện pháp |
| --- | --- | --- |
| `patch networkpolicies` | Tự mở ingress/egress ngoài tiêu chuẩn | Review, GitOps, admission và audit |
| `delete networkpolicies` | Mất lớp cách ly đang bảo vệ Pod | Giới hạn quyền và cảnh báo xóa |
| `create pods` với nhãn tùy ý | Tự nhận nhãn “được phép” để khớp peer selector | Admission, namespace/tenant isolation, identity policy |
| `patch pods` hoặc sửa Deployment template | Thay labels/ports làm policy lệch | Quản lý nguồn sự thật của workload |
| `patch namespaces` | Tự đổi nhãn dùng làm `namespaceSelector` | Nền tảng sở hữu nhãn phê duyệt |
| Sửa CNI/dataplane/host firewall | Có thể ảnh hưởng enforcement cả cluster | Quyền nền tảng tối thiểu, change control |

RBAC không thay NetworkPolicy và ngược lại. Với Pod được dùng Secret, NetworkPolicy cũng **không ngăn tiến trình đã được cấp credential đọc giá trị ấy trong filesystem/env**; cần kiểm soát nguồn Secret và khả năng tạo workload.

### 14.2. L7 security và zero trust

NetworkPolicy là một lớp của mô hình **defense in depth**:

```text
RBAC/admission:   Ai được tạo Pod/policy/route?
NetworkPolicy:    Pod/namespace nào kết nối cổng nào?
TLS/mTLS:         Kết nối có được mã hóa/xác thực danh tính peer?
L7 authz:         User/service được gọi method/path nào?
Rate limiting:   Có chặn bùng nổ request?
Audit/telemetry: Phát hiện truy cập sai, bị từ chối hoặc anomalous?
```

Trong một mô hình zero-trust thực sự, **địa chỉ IP và label không phải danh tính bảo mật duy nhất**. Dùng identity-aware policy hoặc mTLS khi ứng dụng yêu cầu xác thực peer, và phân quyền dữ liệu ở tầng ứng dụng.

### 14.3. Kubernetes NetworkPolicy không phải firewall ngoài cluster

NetworkPolicy không thay:

- Cloud security group, VPC ACL, host firewall.
- WAF/API Gateway bảo vệ HTTP/TLS.
- Egress gateway/NAT/FQDN filtering.
- Hệ thống phát hiện xâm nhập hoặc mạng quản trị node.
- Service mesh và admission khi cần kiểm soát identity/HTTP.

Ngược lại, firewall ở bên ngoài không tự biết Kubernetes Pod labels hay giúp kiểm soát giao tiếp east-west giữa Pod một cách chính xác.

## 15. Checklist triển khai chính sách lớp truyền tải trong production

1. **Xác nhận CNI hỗ trợ enforcement:** ingress, egress, named ports, endPort, UDP/SCTP và IPv6 theo đúng chế độ đang chạy.
2. **Liệt kê dependency ứng dụng:** nguồn, đích, hướng, cổng đích, protocol, DNS, metrics, external APIs.
3. **Chọn Pod được bảo vệ chính xác:** label ổn định, namespace và người có quyền sửa label.
4. **Bắt đầu từ default-deny có kế hoạch:** tách ingress/egress rõ ràng, không khóa production khi chưa lập bảng allow cần thiết.
5. **Viết allow tối thiểu:** đúng peer, đúng protocol và port; tránh port range rộng hoặc allow-all.
6. **So `port` với `targetPort`:** không dùng Service port khi cần port endpoint của Pod.
7. **Đánh giá namespaceSelector AND/OR:** cùng phần tử là AND, khác phần tử peer là OR.
8. **Thiết kế DNS egress:** UDP/TCP 53 tới DNS được duyệt, phù hợp CoreDNS/NodeLocal và implementation.
9. **Đọc mọi policy hiệu lực:** policy additive, default-deny không phủ quyết allow-all đã tồn tại.
10. **Kiểm thử positive lẫn negative:** ít nhất nguồn được phép, nguồn bị chặn, cổng được phép, cổng bị chặn và từng protocol cần dùng.
11. **Giữ baseline không policy:** chứng minh ứng dụng thực sự lắng nghe và DNS/route hoạt động trước khi thử deny.
12. **Quan sát flow logs đúng CNI:** Kubernetes Events không là log packet-drop; có request ID/trace khi cần.
13. **Kiểm tra đặc biệt:** Service NAT, hostNetwork, node-local, probes, external LB và dual-stack.
14. **Không nhầm L4 với L7:** HTTP method/path/auth/TLS certificate/FQDN cần lớp phù hợp.
15. **Kiểm soát quyền chỉnh policy và label:** RBAC, admission, GitOps review, audit và rollback.
16. **Triển khai từng bước:** staging → canary namespace/workload → kiểm tra SLO → production có giám sát.
17. **Ghi runbook khắc phục sự cố:** nguồn nào có thể thay policy, ai sở hữu CNI, dấu hiệu khi DNS/Pod/Service fail.
18. **Review định kỳ:** Pod labels, port changes, deployment releases, policy drift và những rule tạm không còn cần thiết.

## 16. Câu hỏi tự kiểm tra

1. NetworkPolicy Kubernetes chủ yếu xử lý các yếu tố nào của kết nối? Vì sao không thay cho HTTP authorization?
2. `podSelector` cấp cao của NetworkPolicy khác `from[].podSelector` hoặc `to[].podSelector` như thế nào?
3. Một Pod được áp policy `Ingress` nhưng không có policy `Egress`. Pod đó có bị chặn outbound mặc định không?
4. Nếu Pod A bị Egress-isolated và Pod B bị Ingress-isolated, kết nối A → B cần thỏa các điều kiện nào?
5. Phân biệt ý nghĩa của `ingress: []` và `ingress: - {}`.
6. Nhiều NetworkPolicy cùng chọn một Pod có thứ tự hoặc policy deny ưu tiên không?
7. Rule `port: 8080` mặc định dùng protocol nào? TCP/8080 có đồng nghĩa UDP/8080?
8. Vì sao `Service.port=80` và `targetPort=8080` thường yêu cầu ingress NetworkPolicy cho TCP/8080?
9. `port: web` có nghĩa là cổng của Service tên `web` hay named container port của Pod đích?
10. Khi dùng `endPort`, `port` có thể là tên không? Dải có bao gồm hai đầu không?
11. Một network rule cho phép UDP/53 có đảm bảo mọi truy vấn DNS đều thành công không? Tại sao cần xét TCP/53?
12. Vì sao danh sách hai `from` peers riêng biệt rộng hơn một `from` peer chứa cả `namespaceSelector` và `podSelector`?
13. `ipBlock.except` có phải một lệnh deny phủ quyết các policy khác không?
14. Một Pod có thể tự thêm label `role=approved-client` nếu có quyền tạo Pod trong namespace. Điều đó gợi ý điều gì cho thiết kế quyền mạng?
15. Vì sao `kubectl apply` NetworkPolicy thành công chưa chứng minh policy đã được enforce?
16. Nếu HTTP/9090 bị refused từ trước lúc áp policy, việc nó vẫn refused sau khi deny có chứng minh chính sách đã chặn cổng 9090 không?
17. Tại sao `kubectl port-forward` và ICMP ping không phải bài test kết luận cho NetworkPolicy ingress TCP?
18. NetworkPolicy chuẩn có chọn theo tên miền HTTPS hoặc HTTP path/Host không?
19. Trong cluster dual-stack, một `ipBlock` IPv4 có bao phủ IPv6 không?
20. Vì sao khi triển khai default-deny egress phải kiểm tra cả CoreDNS, NodeLocal DNSCache, NetworkPolicy và dữ liệu resolver?

**Gợi ý đáp án:** (1) Pod/namespace/IP, hướng, TCP/UDP/SCTP và port; không phân biệt HTTP method/path. (2) Selector cấp cao chọn Pod chịu policy, selector peer chọn nguồn/đích được phép. (3) Không; hướng chưa bị isolate trừ khi policy khác chọn. (4) Egress của A và ingress của B đều cho phép. (5) Danh sách rỗng không có allow; một rule rỗng cho phép toàn bộ hướng. (6) Không, các allow hợp lại. (7) TCP; không. (8) Port tại Pod là 8080 sau khi Service chuyển tiếp. (9) Named port của Pod, không phải Service name. (10) Phải là số; dải bao gồm cả hai đầu. (11) Không; DNS server/đường đi/response và TCP fallback còn phải đúng. (12) Cùng peer là AND, hai peer là OR. (13) Không, chỉ trừ dải con khỏi rule IP đó. (14) Phải bảo vệ quyền sửa label và admission/namespace isolation. (15) CNI có thể không enforce hoặc không hỗ trợ feature. (16) Không, có thể do app không listen. (17) Port-forward đi đường khác, ICMP không phản ánh TCP rule. (18) Không; cần policy L7 hoặc extension. (19) Không; cần xem cả IPv6 và CNI. (20) DNS có nhiều cơ chế/đường truyền, phải cấp đúng cả nguồn, đích, protocol/port.

**Ghi nhớ:** **NetworkPolicy chỉ thực sự an toàn khi đúng Pod, đúng hướng, đúng peer, đúng giao thức và đúng cổng đích — đồng thời CNI phải thực thi chính sách.** Phân biệt **Service port với Pod targetPort**, **TCP với UDP/SCTP**, **rule rỗng với list rỗng**, **selector AND với OR**, và **L3/L4 với L7**. Hãy xác minh bằng **kết nối thành công cần được phép + kết nối thất bại cần bị chặn**, theo dõi DNS/Service/EndpointSlice/CNI và duy trì kiểm soát RBAC, admission, GitOps trong toàn bộ vòng đời workload.
