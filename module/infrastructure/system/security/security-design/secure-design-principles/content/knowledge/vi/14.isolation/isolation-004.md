# Network isolation

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích **network isolation** (cô lập mạng) và phân biệt nó với mã hóa đường truyền, xác thực, phân quyền ứng dụng và cô lập tiến trình.
- Nhận diện **ranh giới tin cậy**, vùng mạng, tài sản và luồng dữ liệu; mô tả ai được kết nối tới đâu bằng quy tắc **nguồn – đích – giao thức/cổng – chiều – điều kiện**.
- Thiết kế phân đoạn mạng, ingress/egress policy và kết nối quản trị theo **least privilege**, **secure defaults** và **defense in depth**.
- Phân tích giới hạn của subnet, firewall, security group, Kubernetes NetworkPolicy, service mesh và private endpoint; tránh coi “internal network” là đồng nghĩa đáng tin.
- Xác định rủi ro **lateral movement**, truy cập metadata service, SSRF, rò rỉ qua egress, cấu hình fail-open và đường đi vòng qua kiểm soát.
- Lập ma trận kết nối, viết chính sách minh họa, kiểm thử âm và đánh giá rủi ro còn lại trước khi triển khai.

## 1. Network isolation là gì?

**Network isolation** là việc thiết kế và thực thi các ranh giới kết nối để **chỉ các chủ thể, dịch vụ hoặc vùng mạng thực sự cần liên lạc mới có thể trao đổi lưu lượng theo phạm vi được phép**. Mục tiêu không phải khiến hệ thống hoàn toàn không kết nối, mà là loại bỏ những đường mạng không cần cho nghiệp vụ và giới hạn mức độ lan rộng khi một thành phần bị xâm nhập.

Trong một ứng dụng web, trình duyệt cần gọi API công khai, API có thể cần gọi cơ sở dữ liệu, worker xử lý job cần đọc object storage, còn người dùng Internet không cần kết nối trực tiếp đến database hay hệ thống quản trị. Nếu tất cả chạy trên cùng một mạng với chính sách “cho phép tất cả lưu lượng nội bộ”, việc xâm nhập một ứng dụng ít nhạy cảm có thể mở đường đến tài sản quan trọng hơn.

**Cô lập mạng không thay thế phân quyền.** Một kết nối TCP được cho phép tới database không có nghĩa người gọi được phép đọc mọi bảng. Tương tự, mTLS xác minh workload ở tầng ứng dụng không tự bảo đảm rằng một cổng quản trị bị lộ ra Internet đã được chặn ở tầng mạng.

> **Nguyên tắc thiết kế:** Mỗi đường kết nối phải có mục đích nghiệp vụ, chủ sở hữu và phạm vi xác định. Kết nối không được khai báo hợp lệ nên bị chặn; việc một dịch vụ nằm trong mạng nội bộ không tự động cho phép nó gọi mọi dịch vụ khác.

### Ví dụ đơn giản

Giả sử có bốn thành phần:

1. **Public API** nhận yêu cầu người dùng.
2. **Application worker** xử lý dữ liệu bất đồng bộ.
3. **Database** chứa hóa đơn của khách hàng.
4. **Admin plane** cho phép bảo trì hạ tầng.

Thiết kế tốt chỉ mở API qua điểm vào được kiểm soát, cho API/worker kết nối database đúng cổng cần thiết, giới hạn worker đọc object storage đúng phạm vi và đặt admin plane sau cơ chế truy cập riêng. Database không cần IP public để phục vụ chức năng này.

## 2. Network isolation giảm những rủi ro nào?

| Rủi ro | Khi thiếu cô lập mạng | Tác dụng của cô lập đúng phạm vi |
| --- | --- | --- |
| **Lateral movement** (di chuyển ngang) | Một web service bị chiếm có thể dò và kết nối tới nhiều máy/dịch vụ nội bộ | Chỉ còn các đường thực sự cần; giảm mục tiêu có thể tiếp cận |
| **Truy cập dữ liệu trực tiếp** | DB, cache hoặc storage console có thể được gọi từ mạng không tin cậy | Chặn kết nối không được ủy quyền trước lớp ứng dụng |
| **Rò rỉ dữ liệu qua egress** | Workload bị chiếm gọi tùy ý tới máy chủ ngoài để gửi dữ liệu | Giới hạn đích egress và quan sát kết nối ngoài |
| **SSRF** | API được lừa yêu cầu tài nguyên nội bộ hoặc metadata endpoint | Thu hẹp đường egress và chặn đích nhạy cảm |
| **Tấn công dịch vụ quản trị** | Cổng debug, metrics, database admin lộ trên mạng rộng | Giới hạn nguồn quản trị, định danh và đường truy cập |
| **Sự cố lan vùng** | Thay đổi firewall hoặc mạng chung ảnh hưởng mọi môi trường | Tách môi trường và blast radius theo zone, workload |
| **Sai lệch cấu hình** | Môi trường thử/production nối với nhau ngoài dự kiến | Chính sách mạng và kiểm thử tách biệt theo môi trường |

Cô lập mạng giảm **khả năng kết nối**, không đảm bảo toàn bộ yêu cầu gửi qua kết nối được phép là an toàn. Một API vẫn phải xác thực và phân quyền ở cấp đối tượng, hạn chế input và xử lý lỗi an toàn.

## 3. Phân biệt các mức cô lập

“Cô lập mạng” là tập hợp nhiều kiểm soát, không phải một nút bật/tắt duy nhất.

| Mức / cơ chế | Thường kiểm soát | Điều không tự bảo đảm |
| --- | --- | --- |
| **VPC/VNet, subnet, route table** | Không gian địa chỉ và tuyến đường giữa mạng | Subnet riêng không tự chứng minh mọi kết nối giữa workload đã bị từ chối |
| **Firewall, ACL, security group** | Nguồn, đích, cổng, giao thức, chiều lưu lượng theo khả năng nền tảng | Không kiểm tra quyền nghiệp vụ hoặc người dùng cuối trên từng object |
| **Host firewall** | Kết nối vào/ra một máy hoặc interface | Không thay auth của process hoặc DB |
| **Kubernetes NetworkPolicy** | Kết nối được phép giữa pod/namespace hoặc CIDR/port khi CNI hỗ trợ | Không phải lúc nào cũng áp dụng cho hostNetwork, lưu lượng node hoặc mọi kiểu kết nối ngoài |
| **Service mesh, mTLS, policy L7** | Danh tính workload, mã hóa và chính sách ở tầng dịch vụ | Nếu đường bypass sidecar hoặc port ngoài kiểm soát còn mở, không đủ |
| **Private endpoint / service endpoint** | Đường riêng đến dịch vụ do nhà cung cấp vận hành, tùy cấu hình | Không mặc nhiên từ chối endpoint public hay thay IAM của dịch vụ |
| **Egress proxy, DNS policy** | Kiểm soát kết nối đi ngoài, đôi khi theo hostname/URL | Firewall L3/L4 thông thường không hiểu đầy đủ domain hoặc HTTP path |
| **Microsegmentation** | Chính sách theo workload/ứng dụng thay vì chỉ mạng lớn | Vẫn cần quản lý danh tính, thay đổi cấu hình và bằng chứng vận hành |

**Lưu ý về firewall:** một số security group là **stateful** (lưu lượng phản hồi cho kết nối được phép được xử lý theo trạng thái kết nối), còn network ACL có thể **stateless** và cần quy tắc chiều về. Hành vi cụ thể phụ thuộc nền tảng; không suy luận từ tên công cụ.

**Lưu ý về Kubernetes:** NetworkPolicy không tự động có hiệu lực chỉ vì đối tượng YAML đã được tạo. Cần một plugin mạng/CNI thực thi loại policy tương ứng. Khả năng hỗ trợ egress, FQDN, traffic tới node/host, service NAT hay hostNetwork có thể khác nhau và phải được xác minh trên môi trường triển khai.

## 4. Bắt đầu từ tài sản, luồng dữ liệu và ranh giới tin cậy

Trước khi chọn firewall rule, hãy xác định:

- **Tài sản cần bảo vệ:** database hóa đơn, secrets, object storage, quyền triển khai production, admin API, log có dữ liệu nhạy cảm.
- **Chủ thể/workload:** client công khai, reverse proxy, API, worker, DB, scheduler, CI/CD, người vận hành, dịch vụ bên thứ ba.
- **Kênh và thao tác:** TCP tới DB, HTTPS gọi API, DNS, kết nối đến endpoint cloud, đường health check và metrics.
- **Ranh giới:** Internet ↔ ingress; ingress ↔ API; API ↔ DB; queue ↔ worker; workload ↔ cloud service; vận hành ↔ production.
- **Phạm vi danh tính:** tài khoản dịch vụ nào sử dụng kết nối, khả năng tác động nếu danh tính ấy bị chiếm.
- **Điều kiện lỗi:** route dự phòng, region failover, cache, VPN, gateway, DNS và policy engine không sẵn sàng.

### Sơ đồ kiến trúc mẫu

```mermaid
flowchart LR
    U["Internet / khách hàng"] -->|HTTPS 443| G["Public ingress / gateway"]
    G -->|HTTPS tới API| A["API workload"]
    A -->|TCP 5432 được cấp phép| D[("Private database")]
    A -->|Gửi job đã xác thực| Q["Queue service"]
    Q -->|Thông điệp hợp lệ| W["Worker cô lập"]
    W -->|Đọc/ghi đúng phạm vi| S[("Private object storage")]
    A -->|Outbound qua policy| E["Egress gateway"]
    W -->|Outbound qua policy| E
    E -->|Đích đã duyệt| X["Dịch vụ ngoài"]
    O["Operator có danh tính"] -->|Truy cập quản trị riêng| M["Admin access plane"]
    M -->|Quyền được duyệt| A
    M -->|Quyền được duyệt| D
```

Sơ đồ logic chưa hiển thị chi tiết topology thực tế. Một số dịch vụ như queue/storage được nhà cung cấp quản lý; kiểm soát có thể là private endpoint, IAM và policy tương ứng, không nhất thiết là kết nối trực tiếp giữa hai pod.

Các điểm cần review:

1. Nếu người lạ biết địa chỉ database, **có tuyến mạng** từ Internet tới database không?
2. Nếu API bị chiếm, nó có thể kết nối tới các workload khác ngoài DB/queue cần thiết không?
3. Worker có cần egress Internet rộng hay chỉ cần vài endpoint được phê duyệt?
4. Đường truy cập admin có thực sự được tách khỏi API public không?
5. Có route phụ nào vượt qua chính sách không: VPN, peering, NAT, private/public endpoint song song, failover?
6. Nếu network policy không tải hoặc CNI chưa hỗ trợ, trạng thái mặc định thực tế là gì?

## 5. Ma trận kết nối: từ “mạng nào nói chuyện với mạng nào” đến least privilege

Một ma trận mẫu cho workload hóa đơn:

| Nguồn | Đích | Hướng | Giao thức / cổng | Mục đích | Chính sách |
| --- | --- | --- | --- | --- | --- |
| Internet | Gateway public | Ingress | HTTPS / 443 | Nhận yêu cầu khách hàng | Cho phép, qua bảo vệ ingress |
| Internet | Database | Ingress | TCP / 5432 | Không có nhu cầu | **Từ chối** |
| Gateway | Invoice API | Ingress nội bộ | HTTPS / cổng API được khai báo | Chuyển tiếp yêu cầu | Cho phép theo danh tính/nguồn cần thiết |
| Invoice API | Database | Egress | TCP / 5432 | Truy vấn hóa đơn | Cho phép đúng DB, không phải toàn subnet |
| Invoice API | Queue | Egress | TLS tới endpoint queue | Tạo job nghiệp vụ | Cho phép theo endpoint và IAM |
| Worker | Object storage | Egress | HTTPS / 443 | Lấy file job, ghi đầu ra | Cho phép đúng endpoint/bucket/prefix theo khả năng |
| Worker | Internet bất kỳ | Egress | Mọi cổng | Không có nhu cầu | **Từ chối** |
| Laptop bất kỳ | Admin DB | Ingress | Mọi cổng | Không có nhu cầu | **Từ chối** |
| Admin access plane | Quản trị DB | Kênh được chỉ định | Theo công cụ quản trị | Bảo trì có phê duyệt | Cho phép có điều kiện, ghi audit |
| API/worker | DNS resolver được tin cậy | Egress | DNS theo hạ tầng thực tế | Phân giải tên cần thiết | Cho phép có giới hạn |

Để triển khai từ ma trận, mỗi hàng cần thêm **owner, môi trường, quy tắc tương ứng, thời hạn nếu tạm thời và bằng chứng kiểm thử**.

### Không nên dùng quy tắc quá rộng thay mục tiêu hẹp

Ví dụ, cho phép API kết nối tới toàn bộ dải private `10.0.0.0/8` trên mọi cổng vì “đều là internal” tạo bề mặt tấn công lớn. Nếu API chỉ cần DB, nên giới hạn tới **định danh DB/security group/workload đích** hoặc tập địa chỉ chính xác phù hợp công nghệ.

Ngược lại, việc khóa mọi egress trừ một IP cố định của dịch vụ cloud dùng endpoint thay đổi có thể làm hỏng ứng dụng hoặc thúc đẩy nhân viên mở lại `0.0.0.0/0`. Cần chọn cơ chế phù hợp: private endpoint, service tag, egress gateway/proxy, danh tính workload hoặc khả năng kiểm soát theo tên miền nếu nền tảng hỗ trợ.

## 6. Ingress isolation: bảo vệ đường vào

**Ingress** là lưu lượng đi vào workload hoặc một vùng mạng. Các câu hỏi review quan trọng:

- Cổng nào thực sự phải nhận yêu cầu từ Internet? Có public load balancer nào ngoài dự kiến?
- Application server/origin có thể bị gọi trực tiếp qua public IP, hostname hoặc cổng debug không?
- Endpoint health/metrics có mang dữ liệu nhạy cảm hoặc khả năng điều khiển không?
- Database, cache, message broker, metadata service và admin console có được giới hạn đường truy cập không?
- Có thể gọi API nội bộ bằng địa chỉ private do VPN/peering hoặc workload khác đã bị chiếm không?
- Khi áp dụng WAF/gateway, backend có xác thực workload và phân quyền tài nguyên hay chỉ tin header từ nguồn chưa được kiểm chứng?

### Tách “public”, “application”, “data” và “management”

Một phân vùng logic điển hình:

- **Public edge:** ingress từ Internet; TLS termination phù hợp, rate limiting, bảo vệ đầu vào.
- **Application zone:** API và worker, không mặc định có inbound từ Internet tới mọi pod/instance.
- **Data zone:** database/cache/storage private, chỉ nhận các kết nối được chỉ định.
- **Management zone:** công cụ quản trị và đường truy cập có kiểm soát, xác thực mạnh, audit; tách khỏi đường người dùng.

Đây là **các nhãn kiến trúc**, không bắt buộc mỗi zone là một subnet vật lý. Ranh giới có thể thực thi bởi cloud security group, firewall, policy workload hoặc nhiều lớp phối hợp.

## 7. Egress isolation: giảm khả năng đi ra ngoài

**Egress** là lưu lượng workload phát tới tài nguyên khác hoặc Internet. Chỉ chặn inbound là chưa đủ: nếu một API bị chiếm hoặc có lỗi SSRF, nó có thể dùng khả năng egress để gọi tài nguyên nội bộ, endpoint metadata hoặc gửi dữ liệu ra bên ngoài.

### Những lớp egress nên xem xét

1. **Danh mục đích hợp lệ:** DB, queue, storage, DNS, API của nhà cung cấp thực sự cần thiết.
2. **Giới hạn nguồn:** workload nào được gọi đích nào, bằng danh tính nào.
3. **Phân tách nội bộ và Internet:** API dùng private endpoint khi phù hợp; lưu lượng Internet đi qua egress proxy/gateway nếu cần chính sách tập trung.
4. **Bảo vệ endpoint metadata và dịch vụ đặc quyền:** sử dụng cơ chế cấu hình metadata phù hợp của nền tảng; không coi địa chỉ link-local là luôn an toàn để mọi tiến trình gọi.
5. **Quan sát:** thu log/flow metadata, cảnh báo kết nối không mong muốn, nhưng không log token hay nội dung dữ liệu nhạy cảm.
6. **Xử lý lỗi:** nếu egress proxy lỗi, không tự động chuyển sang đường Internet mở không kiểm soát chỉ để tác vụ hoàn thành.

### Vì sao DNS filtering không đủ?

Một workload có thể truy cập trực tiếp địa chỉ IP, sử dụng DNS khác, tạo kết nối tới proxy hoặc dùng giao thức khác. DNS policy hữu ích để giảm bề mặt tấn công, nhưng **không thay được kiểm soát kết nối**. Ngược lại, firewall theo IP thuần túy khó quản lý endpoint có địa chỉ thay đổi; kiểm soát FQDN/HTTP đòi hỏi thành phần và khả năng tương ứng.

Chặn mọi DNS cũng có thể khiến các thành phần không hoạt động. Chính sách default deny cần kèm danh sách **những kết nối thiết yếu** như resolver, dịch vụ định danh, health check, telemetry tối thiểu và API cloud đã được duyệt; không biến khả năng vận hành thành lý do mở toàn bộ egress.

## 8. Ví dụ cấu hình Kubernetes NetworkPolicy

Giả sử namespace `billing` có pod `invoice-api`, `invoice-db` và ingress controller ở namespace `ingress-system`. Đây là **mô hình minh họa**, không tự áp dụng nguyên trạng cho mọi cluster.

### Bước 1 — Mặc định từ chối pod ingress và egress

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny
  namespace: billing
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
```

Policy này chọn tất cả pod trong namespace `billing` và không khai báo quy tắc `ingress` hoặc `egress` cho phép. Khi network plugin hỗ trợ và thực thi NetworkPolicy, các pod bị chọn trở thành **isolated** đối với hai chiều theo mô hình NetworkPolicy, trừ lưu lượng được cho phép bởi các policy khác cùng áp dụng. **NetworkPolicy có tính cộng gộp các allow rule**, không có một “deny rule” ưu tiên chặn mọi allow khác trong mô hình chuẩn.

### Bước 2 — Chỉ cho API nhận từ ingress controller và gọi DB

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: invoice-api-traffic
  namespace: billing
spec:
  podSelector:
    matchLabels:
      app: invoice-api
  policyTypes:
    - Ingress
    - Egress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: ingress-system
          podSelector:
            matchLabels:
              app: ingress-controller
      ports:
        - protocol: TCP
          port: 8080
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: invoice-db
      ports:
        - protocol: TCP
          port: 5432
```

Vì default-deny ở trên cũng chọn `invoice-db`, chỉ cho **API egress tới DB** chưa đủ để DB nhận kết nối: DB còn phải có **ingress allow** tương ứng.

### Bước 3 — Giới hạn DB chỉ nhận từ API

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: invoice-db-ingress
  namespace: billing
spec:
  podSelector:
    matchLabels:
      app: invoice-db
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: invoice-api
      ports:
        - protocol: TCP
          port: 5432
```

**Quan trọng:** đây là các chính sách **tối giản để giải thích**, chưa bao gồm mọi kết nối có thể cần trong deployment thật, ví dụ DNS egress, queue/cloud API, metrics, health probe, init job hoặc traffic do CNI xử lý đặc biệt. Cần bổ sung từng allow có căn cứ theo ma trận kết nối và test trong môi trường đại diện.

**Một số bẫy cần chú ý:**

- `podSelector` không chứa `namespaceSelector` thường chọn pod **trong cùng namespace của policy**. Khi muốn chọn namespace khác, cần mô tả rõ hai selector theo đúng cấu trúc YAML; biểu thức sai thụt lề có thể đổi ý nghĩa kết hợp selector.
- NetworkPolicy không mã hóa traffic hoặc xác thực người dùng ứng dụng. Cho phép TCP 5432 không đồng nghĩa cấp quyền SQL.
- Một số đường qua Service, NodePort, ingress controller, NAT hoặc hostNetwork có thể tạo khác biệt giữa địa chỉ nguồn quan sát được và selector mong đợi. Phải test trên CNI và hạ tầng thực tế.
- Nếu dùng service mesh, cần test mTLS, authorization policy và **đường có thể đi vòng sidecar** chứ không chỉ kiểm tra sự tồn tại của YAML.
- Việc nhiều policy cùng áp dụng là **hợp** của các đường allow; thêm một policy permissive có thể mở lại đường mà nhóm nghĩ đã chặn bằng default-deny.

### Kiểm thử có hệ thống sau khi khai báo policy

Trong staging có dữ liệu giả, xác minh:

- Ingress controller thật sự truy cập API được.
- Pod API gọi DB đúng cổng cần thiết được.
- Một pod không có role `invoice-api` không thể gọi DB.
- API không kết nối được tới pod admin hoặc một đích Internet không được phép.
- DNS và các dịch vụ bắt buộc còn hoạt động **sau khi thêm rule rõ ràng**.
- Nếu CNI không hỗ trợ enforcement, test phải **FAIL** và không được báo policy đã bảo vệ.

Có thể dùng lệnh chỉ-đọc như sau để kiểm kê (thay namespace theo môi trường):

```bash
kubectl get networkpolicy -n billing
kubectl describe networkpolicy -n billing
kubectl get networkpolicy -n billing -o yaml
```

**Cảnh báo:** danh sách policy chỉ xác minh **khai báo**, không chứng minh hành vi mạng. Cần các phép thử kết nối dương/âm với pod thử được cấp quyền trong môi trường kiểm thử và quan sát kết quả ở lớp mạng, không dựa hoàn toàn vào output của `kubectl get`.

## 9. Cô lập mạng trên cloud: subnet không đủ

Trong môi trường cloud, các tầng thường phối hợp:

- **Route/subnet:** hạn chế luồng giữa zone và kết nối ra/vào.
- **Security group/firewall:** chỉ mở cổng nguồn–đích cần thiết; hạn chế cả egress khi có thể.
- **Private endpoint:** ưu tiên đường riêng tới dịch vụ cần thiết theo cấu hình của nhà cung cấp.
- **Identity/IAM:** giới hạn dịch vụ hoặc người có thể đọc/ghi dữ liệu khi đã kết nối.
- **Control plane:** giới hạn người hoặc hệ thống có quyền sửa security group, route, ingress, VPN/peering.
- **Observability:** phát hiện thay đổi policy, lưu lượng bất thường và các exception sắp hết hạn.

Ví dụ một database trong “private subnet” có thể vẫn tiếp cận được từ hàng trăm workload trong VPC nếu SG cho phép cả CIDR nội bộ. Từ “private” không chứng minh đã cô lập ở mức **workload-to-workload**.

### Cạm bẫy thường gặp

| Cấu hình / giả định | Vì sao rủi ro | Hướng review |
| --- | --- | --- |
| `0.0.0.0/0` cho ingress DB | Đường vào rộng ngoài nhu cầu | Hạn chế nguồn đến app workload đúng nhiệm vụ |
| Mọi workload được egress `0.0.0.0/0` | Một process bị chiếm có thể gọi rất nhiều đích | Hạn chế theo workload, private endpoint, egress gateway |
| “Mọi service trong VPC đều trusted” | Tài khoản hoặc workload bị chiếm có thể di chuyển ngang | Phân đoạn và xác thực workload, phân quyền riêng |
| Public và private endpoint cùng tồn tại | Đường public có thể đi vòng cơ chế private | Kiểm tra trạng thái public access, route và IAM thực tế |
| Mạng staging kết nối production không hạn chế | Công cụ/credential test có thể chạm tài sản thật | Phân tách môi trường và tài khoản/danh tính |
| Peering/VPN được thêm mà không review | Mở đường vòng vào mạng vốn được cho là cô lập | Kiểm kê đường route, ACL, owner và thời hạn |
| Policy thay đổi thủ công không audit | Dễ phát sinh quy tắc mở lâu dài | Quản lý bằng IaC, review thay đổi và drift detection |

**Lưu ý:** một policy `allow` hẹp trên tầng này có thể bị mở rộng bởi tầng khác hoặc bởi đường truy cập khác không đi qua kiểm soát dự kiến. Hãy đánh giá **đường end-to-end**, không dựa vào một tấm ảnh cấu hình.

## 10. Isolation không đồng nghĩa zero trust hoặc bảo vệ dữ liệu toàn diện

Mô hình **zero trust** coi vị trí mạng không phải bằng chứng đủ để tin cậy. Một request từ bên trong vẫn phải đáp ứng điều kiện danh tính, quyền và bối cảnh. Network isolation bổ sung cho tư duy đó nhưng không thay thế nó.

| Kiểm soát | Phạm vi |
| --- | --- |
| NetworkPolicy/SG | Có thể mở kết nối từ nguồn tới đích theo chính sách mạng không? |
| Workload identity/mTLS | Thành phần kết nối có phải workload được tin cậy và kênh có bảo vệ không? |
| Authorization nghiệp vụ | Người yêu cầu có quyền đọc/sửa tài liệu cụ thể trong tenant không? |
| IAM/DB role | Danh tính máy thực hiện được những thao tác hạ tầng/dữ liệu nào? |
| Audit và rate limit | Có thể phát hiện, hạn chế và điều tra hành vi bất thường không? |

Nếu invoice API có thể kết nối tới database nhưng dùng một tài khoản SQL có quyền xóa toàn bộ dữ liệu, network isolation chưa giải quyết vấn đề **least privilege** ở lớp DB. Ngược lại, DB role hẹp giúp hạn chế tác hại nếu một đường mạng bị vượt, nhưng không làm việc mở DB ra Internet trở nên hợp lý.

Cũng cần phân biệt **cô lập mạng**, **cô lập tiến trình/container** và **cô lập dữ liệu theo tenant**. Pod khác namespace có thể bị chặn lưu lượng nhưng vẫn chạy trên chung host; hai tenant trong cùng DB có thể cần row-level authorization và mã hóa thích hợp. Không suy ra một loại cô lập tự động cung cấp loại khác.

## 11. Threat modeling: kiểm tra đường tấn công và đường vòng

Lấy tình huống một API công khai bị chiếm do lỗi xử lý đầu vào. Kẻ tấn công tìm cách mở rộng ảnh hưởng:

```mermaid
flowchart TD
    A["Kẻ tấn công kiểm soát process API"] --> B{"Có đường mạng tới DB/admin/Internet không?"}
    B -->|DB được cho phép| C["Thử dùng credential DB của API"]
    B -->|Admin bị chặn| D["Không kết nối trực tiếp admin"]
    B -->|Egress bị chặn| E["Giảm kênh thoát dữ liệu ngoài"]
    C --> F{"DB role có vượt nhiệm vụ API?"}
    F -->|Có| G["Blast radius có thể lớn"]
    F -->|Không| H["Tác động bị giới hạn bởi DB authorization"]
    E --> I["Vẫn cần phát hiện và hạn chế các đường hợp lệ bị lạm dụng"]
```

Sơ đồ không phải kịch bản khai thác chi tiết; nó giúp đội thiết kế **đánh giá hậu quả sau khi một lớp đã thất bại**. Network isolation giảm đường kết nối ngang và egress không cần, còn IAM và phân quyền ứng dụng bảo vệ các kết nối còn được phép.

### Ma trận đe dọa – biện pháp – bằng chứng

| Kịch bản | Khoảng trống | Biện pháp | Bằng chứng cần có |
| --- | --- | --- | --- |
| Workload bị chiếm kết nối cổng admin | Vùng application có route tới admin plane | Chặn application → admin, phân tách quản trị | Kết nối thử bị chặn, audit quy tắc |
| Pod lạ gọi trực tiếp DB | Cho phép toàn namespace/subnet | Allow theo workload label/SG đích và port chính xác | Pod hợp lệ pass; pod lạ fail |
| Worker gửi dữ liệu ra endpoint ngoài | Egress Internet rộng | Default deny + allow-list/proxy | Kết nối đến đích không duyệt bị chặn |
| SSRF truy cập metadata nội bộ | Workload egress tới endpoint nhạy cảm | Cơ chế chặn metadata, giới hạn egress và credential | Request giả lập không tiếp cận tài sản |
| Legacy ingress bỏ WAF/policy | Có public origin/route thay thế | Khóa origin, đồng nhất xác thực/ủy quyền | Alternate route không làm suy yếu kiểm soát |
| Failover làm policy mất hiệu lực | Cấu hình region dự phòng khác | Kiểm thử trước chuyển đổi, cấu hình đồng nhất | Negative tests pass trên cả hai vùng |
| CNI không thực thi NetworkPolicy | YAML có nhưng traffic không bị chặn | Xác minh CNI và dữ liệu flow | Test thực tế xác nhận isolation |
| Người dùng mở rule tạm rồi quên đóng | Không có owner và TTL cho ngoại lệ | Phê duyệt, expiration, audit, kiểm tra drift | Không còn mở quá thời hạn |

Một kết nối bị chặn chưa đồng nghĩa kẻ tấn công không thể làm hại hệ thống qua **đường hợp lệ khác**, ví dụ gọi API được phép với tham số sai quyền. Kết hợp network isolation với **complete mediation** và **non-bypassability** ở tất cả các đường tới tài sản.

## 12. Kiểm thử network isolation: không chỉ xem policy

### 12.1. Quy trình kiểm chứng có trách nhiệm

1. **Xác định phạm vi:** môi trường thử, danh tính, workload và địa chỉ được quyền kiểm tra; dùng dữ liệu giả.
2. **Lấy ma trận allow/deny:** nguồn, đích, giao thức/cổng, đường và bằng chứng kỳ vọng.
3. **Thử dương:** những kết nối nghiệp vụ bắt buộc thực sự hoạt động.
4. **Thử âm:** kết nối ngoài ma trận bị chặn; thử cả ingress, egress và đường ngang.
5. **Thử đường thay thế:** IP/hostname origin nếu có, private/public endpoint, VPN/peering, CDN, failover theo phạm vi được cho phép.
6. **Thử trạng thái lỗi:** DNS/proxy/policy/CNI gặp sự cố; không tự mở đường mạng vì retry/fallback.
7. **Quan sát và đối soát:** flow logs, kết quả ứng dụng, rule hiệu lực, route table, CNI enforcement, IAM và mạng dự phòng.
8. **Ghi rủi ro còn lại:** chủ sở hữu, exceptions, thời hạn và các luồng chưa được kiểm chứng.

### 12.2. Ma trận kiểm thử dương/âm mẫu

| Mã | Nguồn → đích | Tình huống | Kết quả kỳ vọng |
| --- | --- | --- | --- |
| N01 | Internet → gateway:443 | Truy cập endpoint public hợp lệ | **Cho phép** qua ingress được thiết kế |
| N02 | Internet → database:5432 | Kết nối trực tiếp trái mục đích | **Chặn** |
| N03 | Gateway → invoice API | Request hợp lệ từ ingress | **Cho phép** trong phạm vi được định |
| N04 | Invoice API → invoice DB:5432 | Query nghiệp vụ được phép | **Cho phép** kết nối; SQL vẫn cần quyền riêng |
| N05 | Pod không thuộc invoice API → DB:5432 | Lateral movement giả lập | **Chặn** |
| N06 | Invoice worker → Internet tùy ý | Egress không có trong allow-list | **Chặn** |
| N07 | Worker → object storage đã duyệt | Job hợp lệ | **Cho phép**, IAM vẫn giới hạn quyền |
| N08 | Public client → admin plane | Không có đường quản trị được ủy quyền | **Chặn** |
| N09 | Invoice API → metadata endpoint không cần | Giả lập SSRF trong phạm vi lab | **Chặn** bằng lớp phù hợp |
| N10 | Failover API → DB/admin | Chuyển vùng dự phòng | Cho phép kết nối cần thiết, chặn đường ngoài ma trận |
| N11 | NetworkPolicy tồn tại nhưng CNI không enforcement | Kiểm tra cấu hình sai | **FAIL bảo mật**, không báo thành công |
| N12 | Cập nhật rule permissive ngoài chủ đích | Test hồi quy | Cảnh báo drift và negative test thất bại |

**Mô tả kết quả:** “Chặn” có thể biểu hiện bằng timeout, connection refused hoặc deny theo cách nền tảng thực thi. Không coi một mã lỗi mạng cụ thể là tiêu chí duy nhất; cần đối chiếu policy và hành vi thực tế. “Cho phép” ở mạng chỉ xác nhận khả năng kết nối, không chứng minh lệnh SQL hoặc API được phân quyền nghiệp vụ.

### 12.3. Kiểm thử lỗi và cấu hình dự phòng

Cần đặc biệt kiểm tra:

- **Policy thiếu:** nếu công cụ không áp dụng policy, mặc định môi trường có cho phép tất cả kết nối không?
- **DNS lỗi:** ứng dụng có chuyển sang đích IP/đường proxy ngoài allow-list không?
- **Egress gateway lỗi:** có dùng NAT hoặc kết nối Internet trực tiếp như đường dự phòng không?
- **Failover region:** network ACL, SG, peering, private endpoint và IAM có phạm vi tương đương không?
- **Node/hostNetwork:** workload có thể đi qua đường mạng mà NetworkPolicy chuẩn không quản lý theo cách mong đợi không?
- **Cập nhật chính sách:** có khoảng thời gian mở vượt phạm vi khi thay policy, hoặc policy xung đột cộng gộp không?

**Fail secure** trong cô lập mạng nghĩa là thiếu bằng chứng quyền kết nối không dẫn tới mở thông suốt. Đối với sự cố hạ tầng thực, cần có kế hoạch vận hành và rollback an toàn; không nên tự động mở `0.0.0.0/0` khi một service bất thường.

## 13. Bài thực hành: thiết kế isolation cho dịch vụ hóa đơn

**Bối cảnh:** Hệ thống hóa đơn đa tenant gồm ingress public, API, worker xuất báo cáo, database PostgreSQL, object storage và cổng quản trị. Hiện các workload nằm trong một VPC; security group cho phép kết nối từ toàn bộ CIDR VPC tới mọi cổng nội bộ, còn API/worker được egress Internet tùy ý. Database không có public IP, nhưng bất kỳ workload nội bộ nào cũng truy cập được cổng 5432.

### Nhiệm vụ

1. **Vẽ sơ đồ vùng mạng** và đánh dấu các ranh giới Internet → ingress, ingress → API, API/worker → data, workload → Internet và operator → admin.
2. **Lập ma trận kết nối tối thiểu** với ít nhất tám hàng: đường hợp lệ và đường phải chặn. Giải thích vì sao “DB private” chưa đủ.
3. **Đề xuất policy cho API và worker:** ai có thể gọi DB, ai được truy cập storage, egress nào thực sự cần, DNS và queue xử lý ra sao.
4. **Thiết kế kiểm thử** gồm một positive test API → DB, ít nhất bốn negative tests: pod lạ → DB, Internet → DB, worker → đích ngoài không duyệt, API → admin.
5. **Mô phỏng hậu quả khi API bị chiếm:** đường nào kẻ tấn công còn có thể kết nối? Lớp IAM/authorization nào cần tồn tại dù mạng đã cô lập?
6. **Xác định đường đi vòng và lỗi:** peering/VPN, failover region, public endpoint storage, quyền admin khẩn cấp, CNI không thực thi policy.
7. **Ghi tiêu chí nghiệm thu** và rủi ro còn lại cho thay đổi trước khi triển khai production.

### Gợi ý lời giải

- Chỉ **ingress** nhận HTTPS từ Internet; DB không cần public route và SG/NetworkPolicy chỉ nhận từ workload đã duyệt trên cổng đúng.
- API có egress tới DB, queue và những endpoint thực sự cần. Worker có thể không cần DB nhưng cần object storage/queue; không cấp Internet egress rộng chỉ để thuận tiện.
- Đường quản trị dùng danh tính và điểm truy cập riêng, có audit; không mở từ mọi workload trong VPC.
- NetworkPolicy/SG phải được kiểm chứng bằng **tổ hợp kiểm thử dương và âm**, kể cả một workload đã bị chiếm hoặc có label không thuộc danh sách cho phép.
- Quyền mạng không thay quyền SQL/IAM. API có đường tới DB vẫn phải dùng DB role đúng nhiệm vụ và giữ phân quyền theo tenant tại tầng ứng dụng hoặc DB theo thiết kế.
- Rủi ro còn lại gồm API có thể lạm dụng những kết nối được phép, các sai lệch do NAT/CNI, liên kết private/public ngoài dự kiến và cấu hình failover chưa được test.

**Tiêu chí nghiệm thu mẫu:** các kết nối nghiệp vụ bắt buộc vẫn pass; kết nối trái mục đích bị chặn; không tồn tại đường direct origin hoặc admin không được phép; egress bất thường được phát hiện; quyền DB/IAM giới hạn đúng nhiệm vụ; mọi exception có owner và thời hạn.

## 14. Checklist network isolation trước triển khai

- [ ] Đã liệt kê tài sản, workload, ranh giới tin cậy và các đường ingress, egress, lateral, admin, failover.
- [ ] Ma trận kết nối có nguồn, đích, cổng/giao thức, lý do nghiệp vụ, owner và bằng chứng.
- [ ] Internet chỉ đến các điểm public được chấp thuận; DB, cache, queue và admin không vô tình lộ cổng public.
- [ ] Workload nội bộ không được tin cậy mặc định; chỉ có kết nối theo nhiệm vụ, theo least privilege.
- [ ] Cấu hình mặc định chặn đường không có yêu cầu, không mở mọi cổng/mọi CIDR khi dependency lỗi.
- [ ] Đã giới hạn **cả ingress và egress**, kể cả lưu lượng ra Internet, metadata service và dịch vụ ngoài.
- [ ] Đường quản trị tách biệt, có xác thực mạnh, phân quyền nhiệm vụ và audit.
- [ ] Chính sách VPC/subnet/route/SG/ACL/NetworkPolicy được đánh giá end-to-end; không dựa vào mỗi tên “private”.
- [ ] Với Kubernetes, đã xác nhận CNI thực thi NetworkPolicy; xem xét pod/namespace selector, hostNetwork, Service/NAT và policy cộng gộp.
- [ ] DNS, health checks, dịch vụ định danh và các đường vận hành cần thiết có allow rõ, không phá chức năng hợp lệ.
- [ ] Egress proxy, private endpoint, storage IAM và workload identity được kiểm tra theo khả năng nền tảng.
- [ ] Không dùng network isolation thay thế object-level authorization, database role, MFA/mTLS hoặc xử lý input.
- [ ] Đã thử positive và negative paths, gồm direct origin, workload không được phép, egress tùy ý, admin và failover.
- [ ] Test xác minh **hành vi thực**, không chỉ việc tồn tại YAML hoặc hình sơ đồ.
- [ ] Có phát hiện cấu hình drift, thay đổi peering/VPN, policy permissive và ngoại lệ hết hạn.
- [ ] Các đường chưa kiểm chứng ghi `UNKNOWN`, có owner, độ ưu tiên và tiêu chí khắc phục trước phát hành.

## Kết luận

**Network isolation** giới hạn khả năng kết nối giữa các thành phần để giảm bề mặt tấn công, chặn đường không cần thiết và hạn chế **blast radius** khi một workload bị xâm nhập. Thiết kế hiệu quả bắt đầu từ luồng dữ liệu và ranh giới tin cậy, triển khai **default deny với allow theo nhu cầu**, xét cả ingress lẫn egress, bảo vệ đường quản trị và thử cả các tuyến dự phòng. Network isolation phát huy hiệu quả cao nhất khi phối hợp với **least privilege, complete mediation, non-bypassability, secure defaults, fail secure và defense in depth**: mạng chỉ mở đúng đường cần, còn danh tính, dữ liệu và thao tác vẫn được xác minh quyền tại nơi sử dụng.
