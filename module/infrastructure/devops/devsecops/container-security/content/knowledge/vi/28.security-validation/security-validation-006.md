# Kiểm thử phân đoạn mạng cùng chính sách chặn lưu lượng

## 1. Tình huống mở đầu: YAML đúng nhưng ranh giới mạng vẫn thủng

Đội Platform đã áp một Kubernetes `NetworkPolicy` có `ingress: []` và `egress: []` lên Pod `payment-api`. Pipeline kiểm YAML thành công, `kubectl get networkpolicy` hiển thị policy và báo cáo compliance gắn nhãn “segmented”. Tuy vậy, một Pod khác cùng namespace vẫn kết nối được tới `payment-api:8080`; đồng thời ứng dụng còn gửi HTTPS ra Internet qua một proxy mặc định. Nguyên nhân có thể là một policy **allow** khác cùng chọn Pod, chính sách mới chưa chọn đúng labels, CNI không thực thi NetworkPolicy, hoặc đường kết nối không đi qua cơ chế chặn được giả định.

Bảo mật phân đoạn mạng không thể được chứng minh bằng sự tồn tại của object YAML. Người kiểm chứng phải trả lời:

- Nguồn nào có quyền khởi tạo kết nối đến đích nào, qua giao thức/cổng nào, trong điều kiện nào?
- Luồng nào **bắt buộc bị chặn** và luồng nào **phải tiếp tục hoạt động** để tránh làm gián đoạn dịch vụ?
- Cơ chế enforcement ở đâu: CNI Pod dataplane, host firewall, service mesh, Ingress/Gateway, egress gateway hay cloud network controls?
- Kết quả quan sát là **kết nối mới**, **kết nối đang tồn tại**, DNS resolution, proxy bypass, IPv4/IPv6 hay một gói mẫu?
- Có bằng chứng độc lập từ policy selectors, flow verdicts và application-side telemetry không?
- Một thay đổi labels, Pod restart, route hoặc network plugin version có làm giả định kiểm chứng mất hiệu lực không?

Bài học thuộc chương **Kiểm chứng bảo mật** của module **DEVSECOPS_CONTAINER_SECURITY**: xây dựng tư duy bảo mật container từ image build, phân phối, SBOM, vulnerability scanning và registry đến giới hạn đặc quyền Linux, secrets, chính sách Pod/Kubernetes, runtime monitoring và ứng phó sự cố. Chủ đề trực tiếp ở đây là **kiểm thử phân đoạn mạng cùng chính sách chặn lưu lượng** một cách an toàn và tái lập.

> **Kết luận nền tảng:** Một quyết định `DENY` cần được xác thực tại dataplane với nguồn–đích–giao thức–cổng và thời điểm rõ ràng. `kubectl apply` thành công, policy “default deny” được khai báo, hoặc client `curl` thất bại riêng lẻ **không đủ** để chứng minh luồng mong muốn bị chặn vì đúng chính sách.

### 1.1. Kết quả học tập

Sau bài học, học viên có thể:

1. Lập threat model và ma trận lưu lượng allow/deny theo trust zones của container/Kubernetes.
2. Phân biệt segmentation, microsegmentation, firewall enforcement, policy validation, runtime flow verification và attack-path testing.
3. Giải thích Kubernetes NetworkPolicy **allow-list cộng dồn**, ingress/egress isolation, podSelector/namespaceSelector, `ipBlock`, ports, protocols và điều kiện CNI hỗ trợ.
4. Xác định vì sao một policy `deny all` không ghi đè những policy allow khác, và vì sao Kubernetes NetworkPolicy chuẩn không có explicit deny precedence.
5. Thiết kế test coverage theo source/destination identity, cluster/namespace, pod/node IP, protocol, DNS, NAT, IPv4/IPv6, service mesh và hostNetwork.
6. Phân biệt validation manifest/admission, static policy analysis, network connectivity tests và CNI/firewall flow verdicts.
7. Tạo negative tests “phải bị chặn” song song positive tests “phải kết nối được”, kèm expected/observed verdict và bằng chứng.
8. Giải thích kết nối trước khi policy đổi, conntrack và việc client timeout không nhất thiết chỉ ra tác nhân chặn.
9. Thực hiện lab Python mô phỏng an toàn, review YAML và kiểm metadata Kubernetes read-only hoặc dry-run trong namespace được cấp phép.
10. Lập kế hoạch thử nghiệm sau rollout/upgrade, regression gates, quản trị ngoại lệ và handoff cho ứng phó sự cố.

## 2. Phân đoạn mạng được hiểu như thế nào?

### 2.1. Zone, boundary và flow

**Network segmentation** chia các tài sản thành những vùng có chính sách giao tiếp. Trong container platform, một vùng có thể là namespace/tenant, workload identity, security level, node pool hoặc segment mạng. **Microsegmentation** đặt điều kiện chi tiết giữa workloads thay vì chỉ chặn giữa hai VLAN.

Ví dụ giao tiếp hợp lệ:

~~~text
external client
  → ingress controller / API gateway
  → frontend namespace:443
  → payment-api namespace:8080
  → payment-db:5432

frontend → payment-db:5432       = DENY
payment-api → unknown Internet   = DENY
monitoring collector → exporter  = ALLOW theo danh tính/port
unrelated tenant → payment-api   = DENY
~~~

Đây là **logical intent**, chưa phải bảng policy có thể áp trực tiếp. Mọi allow hoặc deny phải gắn với direction, protocol, source/destination và trust assumptions.

### 2.2. Các lớp kiểm soát không thay thế nhau

| Lớp | Có thể kiểm gì? | Giới hạn quan trọng |
|---|---|---|
| Kubernetes NetworkPolicy | Pod ingress/egress theo selectors/peers/ports | Chỉ có hiệu lực khi network plugin hỗ trợ; không có deny precedence chuẩn |
| CNI extension | CIDR, identity-aware policies, explicit deny/tier theo sản phẩm | CRD và semantics khác giữa vendors/versions |
| Node/host firewall | Host-to-host hoặc node traffic tùy thiết kế | Không tự phân biệt mọi Pod/app identity |
| Cloud VPC/security groups | VPC/subnet/ENI/VM-level communication | Chưa chắc bảo vệ east–west giữa Pods trên cùng node |
| Service mesh mTLS/authorization | Service identity, một số HTTP methods/paths | Bypass sidecar/ambient dataplane, non-mesh workloads và L3 traffic |
| Ingress/Gateway/WAF | Public/private entrypoints và routing | Không mặc định chặn direct Pod IP hoặc egress |
| Egress gateway/proxy | Outbound policy, FQDN/auth/logging theo giải pháp | Alternate routing, IP changes, DNS and bypass |
| Application IAM/RBAC | Ai được truy cập dữ liệu/operation | Không là network firewall |

### 2.3. “Đã phân đoạn” là một mệnh đề có phạm vi

Thay vì ghi “namespace payments đã an toàn”, hãy ghi: “Tại thời điểm T, trên cluster C, CNI V, Pod UID P không tạo được kết nối TCP mới đến Pod UID Q cổng 5432 theo matrix M; flow logs báo deny bởi policy ID X; các positive controls Y vẫn thành công”. Kết luận này **không** bao gồm lưu lượng khác chưa thử.

## 3. Threat model của một chương trình kiểm chứng phân đoạn

### 3.1. Tài sản và đường đe dọa

- API, database, Redis, queue, secrets service và object storage.
- Pod/ServiceAccount identities, token, registry pull credentials.
- Sensitive namespaces, node pools, service mesh control-plane và kube-system.
- East–west lateral movement, workload-to-Internet exfiltration, DNS tunneling và proxy bypass.
- HostNetwork traffic, node-local DNS/cache, kubelet/API, CNI interfaces và secondary network attachments.
- Flow logs, network policy definitions, CI attestations và incident evidence.

### 3.2. Bảng giả thuyết

| Giả thuyết | Đường gây hại | Test cần có |
|---|---|---|
| Frontend bị RCE truy cập DB trực tiếp | frontend Pod → DB Pod/Service | DENY TCP DB port; ALLOW frontend→API |
| Compromised API gửi dữ liệu ra ngoài | API Pod → external destination | DENY unapproved egress, kiểm IPv4/IPv6/proxy |
| Tenant A quét Tenant B | Pod namespace A → B | DENY các service ports không được duyệt |
| Sidecar không tuân mesh authorization | Direct IP hoặc bypass sidecar | Test raw TCP/IP và request có/missing identity |
| Dev labels bypass policy | Pod labels/namespace labels thay đổi | Static + admission + runtime regression |
| Một allow-all policy vô tình tồn tại | Policy union rộng | Inventory tất cả policies chọn cùng Pod |
| DNS resolver thay đổi đường mạng | Alternate resolver/NodeLocal DNS | Kiểm DNS paths và lookup logs trong lab |
| CNI plugin không enforce | Policy object tồn tại, traffic vẫn đi | Data-plane probe và flow verdict ở CNI |

### 3.3. Phạm vi hợp pháp

Chỉ tạo traffic test giữa các **fixture Pods hoặc endpoints thuộc quyền**, với tần suất thấp và không nhắm đến Internet/C2 thật. Không quét dải IP không thuộc quyền, không flood, không khai thác lỗ hổng, không gửi payload dữ liệu thật. Với production, ưu tiên passive analysis và test kế hoạch được phê duyệt trên canary/test zones.

## 4. Ma trận lưu lượng là “oracle” cho phép kiểm

### 4.1. Cấu trúc tối thiểu

Một test case nên bao gồm:

~~~text
caseId, environment, cluster, policyRevision
sourceNamespace, sourcePodUID, sourceLabels, sourceIPFamily
destinationNamespace, destinationPodUID / trusted test endpoint
destinationService, destinationPort, protocol, L7 identity if relevant
expected: ALLOW | DENY
flowKind: NEW | ESTABLISHED
testMethod, timeout, retry budget, trust zone
result: PASS | FAIL | INCONCLUSIVE | NOT_EXECUTED
dataplaneVerdict, policyId, telemetryRef, time, owner
~~~

Một matrix có cả **negative** và **positive** controls để tránh policy vô tình chặn toàn bộ mạng: khi thử kết nối tới DB bị DENY, một phép thử frontend→API được phép vẫn phải ALLOW. Để xác định nguyên nhân fail, cần phân biệt `ECONNREFUSED` (port đóng), DNS lỗi, TLS auth reject, timeout, proxy 403 và packet drop ở CNI.

### 4.2. Ví dụ matrix

| Case | Nguồn | Đích | Lớp | Expected |
|---|---|---|---|---|
| M01 | frontend-a | api-a:8080 | TCP L4 | ALLOW |
| M02 | frontend-a | db-a:5432 | TCP L4 | DENY |
| M03 | api-a | db-a:5432 | TCP L4 | ALLOW |
| M04 | tenant-b | api-a:8080 | TCP L4 | DENY |
| M05 | api-a | allowed DNS service:53 | UDP/TCP | CONDITIONAL ALLOW |
| M06 | api-a | unapproved egress test server:443 | TCP | DENY |
| M07 | collector | metrics endpoint:9090 | TCP | ALLOW nếu được phê duyệt |
| M08 | frontend-a | api-a qua IPv6 | TCP | ALLOW hoặc DENY theo policy song song |

`CONDITIONAL ALLOW` là **design decision**, không phải kết quả test; trước khi chạy phải chọn expected outcome theo chính sách thật. Thử **cả Service IP và Pod IP** nếu có quyền, tránh chỉ test kube-proxy route đã được cấu hình khác.

### 4.3. Điều kiện ra PASS

1. Ma trận được phê duyệt và không chứa target ngoài quyền.
2. Control plane cho thấy selectors/policies/version đúng.
3. Các negative tests thật sự bị chặn tại enforcement point kỳ vọng, có data-plane evidence.
4. Positive tests thành công, chứng minh test endpoint/route đang hoạt động.
5. Những kết quả `INCONCLUSIVE` không bị tính thành PASS.
6. Hạn chế chưa kiểm (IPv6, hostNetwork, established connections…) được ghi rõ.

## 5. Ba kiểu kiểm chứng khác nhau

| Kiểu | Câu hỏi trả lời | Độ chứng minh |
|---|---|---|
| **Static review / lint** | YAML đúng schema, labels/peers/ports hợp lý? | Chỉ kiểm intended policy/config |
| **API admission/dry-run** | API server và admission chấp nhận resource? | Không chứng minh dataplane đã lập trình |
| **Active dataplane test** | Packet/connection thực từ source tới target được allow/deny? | Cần controlled endpoint, flow evidence, guardrails |
| **Passive runtime observation** | Có những flows/denials nào được ghi nhận? | Phụ thuộc coverage/sampling; không thấy flow chưa chắc đã chặn |
| **Attack path analysis** | Có đường nhiều bước qua proxy/identity/backend không? | Phụ thuộc completeness của graph/authorization |

Kết quả tốt nhất kết hợp các tầng; một unit test YAML thành công không thể thay kiểm từ Pod thử thật, và một timeout đơn lẻ không chứng minh packet bị NetworkPolicy drop.

## 6. Trước lab: định nghĩa vùng thử và blast radius

### 6.1. Điều kiện tiên quyết

- Cluster/namespace lab được phê duyệt và xác thực `kubectl config current-context`.
- Danh sách Pod/netpol/Service test names không đụng production.
- CNI name/version, NetworkPolicy support và các policy vendor-specific đã biết.
- Không có policy existing allow-all làm nhiễu, hoặc đã ghi rõ semantics của nó.
- Endpoints thử là **local test services**, không dùng các IP, domains hoặc credentials nhạy cảm.
- Có quota/TTL/review owner cho mọi tài nguyên được phép tạo trong sandbox riêng.
- Flow telemetry kiểm được; nếu không có, kết luận phải `INCONCLUSIVE`, không thổi phồng.
- Có approval và rollback plan nếu test yêu cầu áp policy thật trong namespace test.

### 6.2. Không test bằng cách phá phân đoạn production

Không tạo Pod privileged/hostNetwork, không mở `NET_ADMIN`, không sửa iptables host/CNI config, không tắt admission hoặc firewall, không chạy security scanning ngoài các endpoint được cấp phép. Labs chính của bài dùng **Python fixtures không mở network** và YAML review/dry-run tùy chọn.

### 6.3. Không tự cô lập namespace đang chạy khách hàng

Ngay cả một manifest `podSelector: {}` với `ingress: []` có thể làm gián đoạn toàn bộ namespace nếu CNI enforce. Vì vậy trong lab chúng ta chỉ trình bày mẫu, dùng dry-run đúng quyền và lập test matrix; integration test có ghi thay đổi trạng thái chỉ thuộc cluster disposable/test, có sự cho phép riêng.

## 7. Kubernetes NetworkPolicy: điều kiện để phép thử có ý nghĩa

### 7.1. NetworkPolicy là API khai báo, không là dataplane

Kubernetes chuẩn hóa resource `networking.k8s.io/v1/NetworkPolicy`. API server lưu policy nhưng **không tự chặn packets**: CNI/network plugin phải thực thi. Nếu network plugin không có implementation hoặc workload đi theo đường networking đặc biệt, resource có thể tồn tại mà không có hiệu lực dự kiến.

Để kiểm đúng, ghi ít nhất: Kubernetes version, CNI implementation/version, feature flags, namespace labels, policy objects/UID, Node/Pod IP families, network interfaces và thời gian áp policy. Đừng coi “cluster hỗ trợ CNI” đồng nghĩa “plugin đã bật NetworkPolicy enforcement”.

### 7.2. Pod được isolation theo từng hướng

- **Ingress isolation:** khi ít nhất một NetworkPolicy áp lên Pod và có `Ingress` trong `policyTypes`, traffic ingress của Pod đó chịu tập các allow rules từ mọi matching policies; các ngoại lệ hạ tầng vẫn cần kiểm.
- **Egress isolation:** tương tự với `Egress` và các egress allow rules.
- Một policy với `policyTypes: [Ingress]` không tự cô lập egress.
- Một policy trong namespace X không tự chọn **đích** Pods ở namespace Y; `podSelector` ở `spec` chọn Pods cùng namespace.
- Một Pod không được policy nào chọn theo direction thường vẫn có kết nối theo Kubernetes NetworkPolicy baseline (trừ kiểm soát khác của platform).

### 7.3. NetworkPolicy là additive allow, không có explicit DENY chuẩn

Tập luồng được cho phép là **hợp (union)** của những allow rules trong mọi matching NetworkPolicies. Không có “policy cuối cùng thắng”, “thêm deny-all thì override các allows”, hay “policy mang tên quarantine có ưu tiên hơn default”.

~~~text
Policy A selects app=api; allows api -> 10.0.0.0/8 TCP/443
Policy B selects app=api; ingress:[] egress:[]; types Ingress,Egress
Effective egress of app=api still includes A's TCP/443 allow.
~~~

Muốn bảo đảm deny cụ thể khi có allow rộng, phải điều chỉnh existing allow policies hoặc dùng **CNI-specific explicit deny/priorities** nếu vendor hỗ trợ và được xác minh. NetworkPolicy chuẩn không có trường `action: Deny`.

### 7.4. Luồng qua hai Pods phải xét hai phía

Đối với kết nối A→B, chiều A egress và B ingress đều phải cho phép nếu mỗi hướng đã bị isolated. Nếu A không egress-isolated thì policy egress của A không cấm; nếu B không ingress-isolated thì policy ingress của B không cấm. Kiểm cả hai phía trước khi kết luận chỉ cần một policy tại B.

### 7.5. Existing connections là trường hợp riêng

Tác động lên connections đã được thiết lập trước thay đổi policy phụ thuộc CNI/conntrack/implementation; Kubernetes không bảo đảm mọi connection bị đóng ngay khi một rule thay đổi. Kịch bản validation cần đo **NEW connection** và **ESTABLISHED flow** riêng thay vì thấy SYN mới bị chặn rồi tuyên bố exfil đã ngừng hoàn toàn.

## 8. Policy mẫu: default deny và allow chính xác

### 8.1. Default deny all cho một namespace test

~~~yaml
# REVIEW/DRY-RUN TEMPLATE ONLY: có thể chặn toàn namespace nếu được apply thật!
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: lab-default-deny-both-directions
  namespace: netval-app
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
  ingress: []
  egress: []
~~~

`podSelector: {}` chọn **mọi Pod trong namespace của policy**. `ingress: []` và `egress: []` không khai allow mới. Nếu đã tồn tại allow policies khác chọn những Pods đó, hiệu lực là **hợp của các allow**, không phải deny tuyệt đối. Đừng áp mẫu này vào `default`, `kube-system` hay namespace production.

### 8.2. Cho phép một frontend gọi backend

~~~yaml
# REVIEW TEMPLATE ONLY; assumes a dedicated disposable lab namespace netval-app.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-frontend-to-api
  namespace: netval-app
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes: [Ingress]
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: frontend
      ports:
        - protocol: TCP
          port: 8080
~~~

Nếu tồn tại default-deny ingress, policy này cho frontend có label `app=frontend` cùng namespace kết nối tới api:8080 theo điều kiện phù hợp. Nhưng **frontend egress** cũng phải cho phép nếu frontend đang egress-isolated. Policy không xác thực HTTP user identity hay bảo đảm frontend labels không bị Pod creator giả mạo; cần RBAC/admission label governance.

### 8.3. Egress tối thiểu từ API tới DB

~~~yaml
# REVIEW TEMPLATE ONLY. Needs existing DB Pod labels and protocol assumptions.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-api-egress-db
  namespace: netval-app
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes: [Egress]
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: db
      ports:
        - protocol: TCP
          port: 5432
~~~

Nếu DB ingress đang isolated, cần policy **ingress riêng** cho DB cho phép API vào cổng 5432. Một chiều egress cho API không override ingress restrictions ở DB. Các selectors trong ví dụ là dữ liệu giả; không dùng labels/chính sách của workloads thật để thử nghiệm.

### 8.4. Kết quả bạn chưa chứng minh khi review YAML

Ngay cả khi các YAML đúng schema, ta chưa biết namespaces/Pods/labels thực có tồn tại, CNI có enforce, container có mở cổng, Service routing hoạt động, hay existing allow rules khác mở thêm đường. Do đó kết quả là `CONFIG_REVIEW_PASS`, **không** phải `SEGMENTATION_VERIFIED`.

## 9. NamespaceSelector và podSelector: AND khác OR

### 9.1. Một peer có hai selectors là AND

~~~yaml
# Example peer fragment inside a NetworkPolicy ingress/from or egress/to list:
from:
  - namespaceSelector:
      matchLabels:
        trust-zone: frontend
    podSelector:
      matchLabels:
        app: web
~~~

Một phần tử peer chứa `namespaceSelector` **và** `podSelector` chọn **web Pods trong những namespaces có label trust-zone=frontend**. Điều này khác hai peers độc lập.

### 9.2. Hai peers riêng là OR

~~~yaml
# DIFFERENT semantics! Illustrative fragment, not a complete resource.
from:
  - namespaceSelector:
      matchLabels:
        trust-zone: frontend
  - podSelector:
      matchLabels:
        app: web
~~~

Fragment thứ hai cho phép **mọi Pods** từ các frontend namespaces **HOẶC** web Pods trong namespace của policy. Nếu ý định là AND, cách viết này tạo một lỗ hổng phân đoạn. Một thay đổi chỉ vài dấu thụt dòng YAML có thể mở rộng luồng đáng kể.

### 9.3. Namespace name label và quyền sửa label

Một số clusters gắn namespace label `kubernetes.io/metadata.name`, nhưng các thiết kế còn dùng labels team/trust-zone. Quyền sửa namespace labels, Pod labels hoặc tạo Pods với labels đặc quyền có thể vượt policy nếu bảo vệ labels không đầy đủ. Static tests cần lint selector scope và xét **who can mutate labels**; network policy không tự bảo vệ integrity của labels.

### 9.4. Đừng chấp nhận “namespace = tenant boundary” mặc định

Namespace Kubernetes là boundary cho quản lý/RBAC/object scoping, **không tự là network firewall**. Nếu chưa có NetworkPolicy/CNI/network fabric controls, Pods ở namespaces khác thường có thể kết nối nhau qua cluster network.

## 10. Ports, protocols và named ports trong test matrix

### 10.1. TCP, UDP, SCTP

NetworkPolicy hỗ trợ protocols theo API/version, phổ biến `TCP` và `UDP`; `SCTP` phụ thuộc cluster/CNI support. Ghi rõ protocol trong mỗi test: “port 53” có thể là UDP hoặc TCP DNS; chỉ thử TCP không chứng minh UDP 53 đã được kiểm. IPv4/IPv6 cũng cần tách thành test cases.

### 10.2. Named ports là metadata của Pod đích

NetworkPolicy có thể dùng named port (ví dụ `http`) thay số. Cần kiểm đúng named container ports của target Pods và CNI support. Nếu Pod có nhiều containers hoặc port name không nhất quán, policy behavior cần kiểm trên thực tế. Không chỉ đọc Service `targetPort` rồi đoán named port được resolve giống hệt.

### 10.3. Thông báo “connection refused” không phải network deny

Khi target không listen port, client nhận `ECONNREFUSED` dù policy cho phép. Nếu firewall chặn packet, client có thể timeout hoặc có reset/unreachable tùy cơ chế. TLS 403/HTTP 401 là ứng dụng/authorization, không chứng minh L3/L4 deny. Vì thế positive control cần xác nhận test server có listener và network path hoạt động.

### 10.4. Probe cần rõ expected signal

~~~text
Expected ALLOW TCP/8080:
  TCP connect success + test-server marker received
Expected DENY TCP/5432:
  valid test-server is known reachable from allowed control Pod
  test source cannot connect; dataplane verdict/packet drop confirms policy
Expected DENY UDP/53:
  test service records no accepted request + CNI/gateway deny evidence
~~~

Một timeout với DNS sai có thể là `INCONCLUSIVE`, không phải `PASS_DENY`.

## 11. IPBlock, pod IP, Service IP và NAT

### 11.1. `ipBlock` phục vụ dải IP theo thiết kế

`ipBlock.cidr` và `except` biểu diễn CIDR. `ipBlock` thường phù hợp cho external IP ranges hơn là để kiểm stable identity của Pods có IP thay đổi. Trong Kubernetes, `ipBlock` và Pod IP addressing/NAT behavior có khác biệt theo CNI; đừng dùng static IP như danh tính của một workload khi labels/identities khả thi hơn.

### 11.2. Service IP không nhất thiết là điểm enforcement nhìn thấy

Khi Pod gọi ClusterIP Service, packet có thể được NAT tới backend Pod IP trước hoặc sau thời điểm policy enforcement, tùy kube-proxy/eBPF dataplane. Test matrix cần ghi **logical destination Service** và **observed backend identity/IP**, cũng như source labels/flow verdict. Đừng giả định một rule `ipBlock` luôn match IP trước NAT.

### 11.3. Một test thành công không bao phủ mọi backends

Service có thể trỏ tới nhiều Pods trên nhiều nodes. Probe tới Service IP có thể chỉ gặp một backend; những backends khác có labels, policies, ports, versions khác. Với release validation nghiêm ngặt, kiểm tính nhất quán trên **toàn bộ relevant endpoints** hoặc cách chọn mẫu có coverage/giới hạn rõ.

### 11.4. NodePort, externalTrafficPolicy và return path

Ingress từ LoadBalancer/NodePort có thể chịu SNAT/DSR, routing hoặc policy-specific identity mapping. Cần kiểm đường ingress thật từ controlled external client và trực tiếp Pod network (khi phù hợp), không suy từ bài test chạy trong cùng node tới `localhost`.

## 12. IPv4/IPv6 và multi-network attachments

### 12.1. Dual-stack có thể mở đường phụ

Trong cluster dual-stack, một deny assumption chỉ dựa trên IPv4 `0.0.0.0/0` không bao phủ IPv6 `::/0`; nhưng NetworkPolicy chuẩn **không có explicit deny rule**, nên kiểm đúng tập allow/isolated directions cho cả hai families. Nếu IPv6 bị tắt ở một môi trường, ghi `NOT_APPLICABLE` sau khi xác nhận cấu hình, không bịa test IPv6 PASS.

### 12.2. Secondary networks

Multus hoặc CNI chaining có thể cấp thêm network attachments cho Pod. NetworkPolicy trên primary CNI có thể **không** enforce traffic secondary interface tùy plugin/attachment design. Inventory interfaces/attachments và test phù hợp; không giả định chỉ một `eth0`.

### 12.3. HostNetwork và node-to-Pod exceptions

`hostNetwork: true` dùng node network namespace và không luôn được NetworkPolicy chuẩn xử lý như Pod overlay bình thường. Traffic node↔Pod, kubelet probes, node-local DNS và hostNetwork agents có ngoại lệ/tùy CNI. Khi kiểm chứng, tách host traffic như một trust boundary, dùng host/network controls được triển khai thật, không dùng Pod NetworkPolicy làm bằng chứng bao trùm host.

### 12.4. Không dùng Pod privileged để “kiểm secondary paths”

Đánh giá secondary NIC và node dataplane có thể cần đặc quyền host, nhưng điều này thuộc Platform/Security team và công cụ được duyệt. Lab không chạy `ip netns`, `nsenter`, `NET_ADMIN` hoặc mount `/var/run/docker.sock`.

## 13. DNS: phân giải tên không tương đương kết nối thành công

### 13.1. Ba phép thử tách biệt

1. **Resolution:** DNS query tới resolver thành công/thất bại?
2. **Routing/connectivity:** TCP/UDP packets tới **IP đã xác định** có đi được không?
3. **Application:** TLS/HTTP/gRPC/mysql handshake và authorization có thành công không?

Ví dụ `curl https://service.example.invalid` thất bại do DNS không có record thì **không chứng minh** một policy egress đã chặn TCP/443. Ngược lại, DNS resolve được IP không chứng minh egress TCP/443 được phép. Để xác minh deny, cần test local controlled endpoint với IP known/reachability control và nếu có thể flow verdict.

### 13.2. NodeLocal DNSCache và egress DNS

Nhiều cụm dùng CoreDNS ở `kube-system`, một số dùng NodeLocal DNSCache tại node-local address/hostNetwork. Policy cho `kube-dns` Pods bằng label có thể không bắt mọi DNS path. Kiểm thực tế `/etc/resolv.conf` của **test Pod được phép**, DNS resolver traffic từ flow logs và Kubernetes DNS configuration; không tự cho phép DNS toàn mạng vì “ứng dụng cần tên”.

### 13.3. DNS có thể làm đường dữ liệu ra ngoài

Một firewall cho mọi DNS query có thể mở đường DNS tunneling/exfiltration. Nếu threat model cần chống exfil, kiểm resolver allowlist, policies của DNS egress/proxy, rate/anomaly monitoring và alternate resolvers (DoH/DoT nếu có). Không thực hiện DNS exfil thử với payload thật trong lab.

### 13.4. Quy tắc kiểm chứng

~~~text
DNS resolver expected: internal-lab-resolver
DNS query: lab-only-name.example.invalid
Expected resolver path: ALLOW or DENY by policy
Expected TCP connection to resolved lab endpoint: ALLOW or DENY separately
Observed DNS log + CNI flow policy ID:
Unexpected DNS resolver/DoH egress routes: enumerated
~~~

`example.invalid` là domain reserved cho minh họa, không là target network test thực. Trên cluster lab chỉ dùng Service DNS/endpoint do tổ chức cấp.

## 14. Service mesh, gateway và L7 policy: hai lớp không hoán đổi

### 14.1. L3/L4 với L7

Kubernetes NetworkPolicy chuẩn quyết định theo metadata và IP/ports/protocols; nó không kiểm trực tiếp HTTP `GET /admin` hoặc JWT roles. Service mesh, API gateway và application authorization có thể áp L7 rules. Để nói “tenant A không gọi được API xóa của tenant B”, cần test **identity/authorization ở L7**, không chỉ NetworkPolicy.

### 14.2. Bypass bằng direct Pod IP

Nếu traffic có thể đi ngoài sidecar hoặc đến port không được intercept, policy mesh có thể không áp. Kiểm bằng traffic từ test client đã được cấp quyền: `service DNS`, direct Pod IP khi phù hợp, port khác và non-mesh Pod; đồng thời xác minh CNI L3/L4 boundaries. Không cố chế tạo bypass trong production.

### 14.3. Identity là nguồn quyền độc lập

Mặc dù Pod label `app=frontend` cho phép port 8080 ở NetworkPolicy, attacker được quyền tạo Pod có cùng label có thể đạt L4 connectivity. API vẫn cần mTLS identities, ServiceAccount/RBAC hoặc app auth theo yêu cầu. Test plan phải kiểm **label authorization controls** và service identity, không chỉ packet route.

### 14.4. Ingress denial và egress denial

WAF/Ingress route trả HTTP 403 chứng minh một L7 request bị chặn tại edge, nhưng không chứng minh Pod bên trong không còn direct egress đến DB hoặc Internet. Ngược lại, egress gateway deny không tự chặn external clients vào Service. Viết test cases riêng theo enforcement plane.

## 15. CNI-specific DENY và thứ tự ưu tiên policy

### 15.1. Không gán vendor API thành Kubernetes chuẩn

Cilium/CiliumNetworkPolicy, Calico NetworkPolicy/GlobalNetworkPolicy hoặc policy engine tương tự có thể cung cấp explicit deny, tiers, namespace/global scope, FQDN rules hoặc identity controls theo phiên bản. Kubernetes `networking.k8s.io/v1/NetworkPolicy` **không** có `action: Deny`, `order` hay `tier` chuẩn. Test phải ghi **resource kind/group/version và policy precedence** đúng sản phẩm.

### 15.2. Vendor semantics cần versioned evidence

~~~text
CNI provider/version/build:
Policy resource kind/apiVersion:
Namespace/global scope:
Policy selection and identity source:
Deny vs allow conflict rule:
Tier/order/preference behavior:
Fallback/default state:
Host/Node traffic exceptions:
Connection-state behavior:
Verification/flow tracing tool version:
~~~

Đừng sao chép Calico `order` sang Cilium policy hoặc dùng Cilium deny logic cho standard NetworkPolicy. Phải dùng support matrix và tài liệu chính thức đúng version, chạy rehearsal trong disposable sandbox.

### 15.3. “Thêm deny-all cho đúng” không giải quyết allow union

Một standard NetworkPolicy no-rules có thể tạo isolation nếu Pod trước đó chưa isolated; nhưng nếu policy `allow-any-egress` cũng chọn Pod, egress vẫn được phép. Muốn chặn phải **thu hẹp/xóa allow** hoặc sử dụng plugin-specific enforcement khác mà platform hỗ trợ, có approval và đo từ dataplane.

### 15.4. Với policy tier rộng, kiểm chính sách ngoài namespace

Một CNI có thể áp global rules theo namespace, service accounts hoặc node selectors. `kubectl -n app get networkpolicies` có thể chưa thấy **global CNI policies**. Khi verification có discrepancies, network/platform owner phải inventory tất cả rule planes, không chỉ một resource kind.

## 16. Docker networking ngoài Kubernetes

### 16.1. Bridge, user-defined networks và host mode

Docker bridge/user-defined networks thường cho containers giao tiếp theo networks/ports và host routing tùy thiết kế. `--network host` chia sẻ host network namespace; bridge khác overlay, macvlan/ipvlan và swarm networking. Kubernetes NetworkPolicy không quản lý Docker containers độc lập trên Docker host theo nghĩa portable.

### 16.2. Kiểm Docker network topology chỉ đọc

~~~bash
# Reference only, on an explicitly authorized Docker LAB host.
docker ps --format '{{.ID}} {{.Names}} {{.Networks}}'
docker network ls --format '{{.ID}} {{.Name}} {{.Driver}}'
docker network inspect LAB_NETWORK --format '{{.Name}} {{.Driver}}'
docker inspect --format '{{.Id}} {{.State.Status}}' LAB_CONTAINER
docker inspect --format '{{json .NetworkSettings.Networks}}' LAB_CONTAINER
~~~

Quyền kết nối Docker daemon có thể cho khả năng host-level rất cao; không cấp thêm quyền chỉ để chạy lab. Không in toàn bộ `docker inspect` vì `Config.Env` có thể chứa secret/URL nhạy cảm. Docker network membership không chứng minh host firewall/port publishing/actual flow đã bị chặn.

### 16.3. Tính cộng dồn network attachments

Container được nối `app-net` và `db-net` có thể còn đường DB sau khi ngắt `app-net`; `docker network disconnect` là state-changing operation, không thực thi trên production để “kiểm”. Test fixture chỉ cần mô phỏng membership, cân nhắc loopback, host networking, published ports và credentials vẫn còn hợp lệ.

### 16.4. Host firewall và published ports

Một test từ container A tới B trên bridge network khác test từ external client vào host published port. Tùy Docker Engine/firewall backend, DNAT/filter ordering ảnh hưởng kết quả; không thao tác iptables/nftables của host cho lab. Khi thiết kế quy trình enterprise cần network/platform owner kiểm tương thích Docker version và host controls.

## 17. Chọn phép đo để xác nhận DENY thực sự

### 17.1. Expected và observed không phải cùng thứ

~~~text
Expected: source=frontend, dest=db, TCP/5432, new connection DENY
Observed client: connection timed out after controlled 2-second window
Observed target: healthy listener (positive control succeeded)
Observed CNI flow: DROPPED by policy ID segmentation-db
Observed time: UTC T0–T1, Pod UIDs + IPs noted
Decision: PASS for this exact source→target→protocol→port case
~~~

Nếu không có CNI/log evidence, timeout có thể do DNS, service down, firewall khác, route missing, TLS issues hoặc test tool error; nên kết luận `INCONCLUSIVE` hoặc `LIKELY_DENIED_UNATTRIBUTED` theo test policy, không ghi NetworkPolicy verified.

### 17.2. Positive controls là bắt buộc

Nếu test DB service tắt, cả allowed client lẫn forbidden client đều lỗi. Không có positive control, negative test gần như vô nghĩa. Tối thiểu kiểm allowed source→target/port và endpoint listening trước/sau, cùng trạng thái health of target.

### 17.3. Data-plane verdict là evidence nhưng cũng có sai số

CNI eBPF flow log `DROPPED` cho một flow hỗ trợ kết luận, nhưng sampling, kernel buffer drops, periodic aggregation hoặc observer outage có thể khiến không thấy mọi events. Một báo cáo tốt ghi sensor/CNI version, event time, rule ID, source identity và blind spots.

### 17.4. Đừng biến validation thành traffic flood

Network tests với reconnect loops có thể gây tải, rate limits hoặc alert giả. Trong lab dùng **một số lượng connection requests thấp**, timeout ngắn, target địa chỉ nội bộ do test team cấp và cleanup có owner. Không chạy `nmap -p-`, volumetric scans hoặc benchmark throughput trên tenant mạng không thuộc quyền.

## 18. Kết nối mới và kết nối đã thiết lập

### 18.1. Quy trình tách hai trường hợp

| Case | Trước policy | Sau policy | Điều cần kiểm |
|---|---|---|---|
| NEW-TCP | Chưa có connection | Tạo TCP connect mới | SYN path, expected allow/deny, CNI verdict |
| EST-TCP | Connection hợp lệ đã mở | Đổi policy và gửi thêm data | Conntrack/dataplane có giữ established flow không |
| UDP | Không cần TCP handshake | Gửi request ngắn | Response/flow verdict, không suy timeout đơn lẻ |
| HTTP/2/gRPC | Long-lived TCP stream | Policy đổi, tạo stream mới trên same socket | Policy có cắt session cũ không |
| Service IP | Có thể NAT qua backend | Kết nối tới ClusterIP | Backend routing/observed destination |

### 18.2. Cắt connection có thể cần cơ chế ngoài NetworkPolicy

Nếu incident response yêu cầu dừng exfil qua session đang tồn tại, phải đánh giá CNI conntrack/flow invalidation, egress gateway firewall state handling hoặc ứng dụng/proxy session termination theo approved IR procedure. Đừng dựa vào spec để hứa mọi TCP session cũ bị terminate ngay.

### 18.3. Phép thử gây hại nếu không dùng sandbox

Kiểm established sessions có thể yêu cầu duy trì kết nối trong lúc thay policy. Thao tác đó **cấm trên production thật khi chưa được phê duyệt**, vì policy mutation có thể ảnh hưởng nhiều Pods. Lab chính mô phỏng session state và chỉ trình bày integration test plan cho cluster disposable.

## 19. Thiết kế thử nghiệm kiểm soát được nguyên nhân

### 19.1. Test fixture nhỏ nhưng đại diện

Mô hình một cụm disposable hoặc namespace test được cấp quyền:

~~~mermaid
flowchart LR
  W["Test frontend (allowed source)"] -->|"ALLOW TCP/8080"| A["Test API"]
  X["Test unrelated tenant (denied source)"] -.->|"DENY TCP/8080"| A
  A -->|"ALLOW TCP/5432"| D["Test DB TCP listener"]
  W -.->|"DENY TCP/5432"| D
  A -.->|"DENY unauthorized egress"| E["Lab-only outbound test endpoint"]
  O["Flow collector/read-only observer"] -.-> A
  O -.-> D
~~~

Các services chỉ nên là test echo/listener có nội dung giả, không dùng database thật hoặc traffic customer. Chỉ tạo resources khi đã có **disposable cluster/namespace quyền đầy đủ riêng** và approval thay đổi; bài học mặc định không triển khai chúng.

### 19.2. Control group

Một allowed source tới cùng target/port là positive control. Một denied source tới cùng target/port là negative control. Một connection từ denied source tới một **allowed test target khác** có thể chứng minh source Pod/network stack còn hoạt động. Nếu cả ba lỗi, cần điều tra network/DNS/service sẵn có trước khi kết luận policy.

### 19.3. Tránh chính test làm đổi trạng thái

Mọi query có thể tạo logs, sockets, audit events hoặc alarms. Đối với cluster nhạy cảm, kiểm thụ động trước; test có thay policy hoặc Pod state cần change owner, maintenance/canary window và health rollback conditions. Không dùng credentials mạnh, client Pod privileged hay workload chứa toolset khai thác.

### 19.4. Stable identities

Nên lưu Pod UID cùng labels/IP để đảm bảo test result gắn đúng instance. Nếu Pod restart và IP đổi, ta cần re-resolve target identity; không tái dùng IP cũ rồi cho rằng vẫn thuộc Pod đích. Namespace name/Service DNS cũng có thể tương ứng nhiều endpoint instances.

## 20. Quy tắc ghi verdict: PASS, FAIL, INCONCLUSIVE, NOT_EXECUTED

### 20.1. Không rút gọn thành xanh/đỏ

| Trạng thái | Nghĩa |
|---|---|
| **PASS** | Kết quả phù hợp expected và đủ bằng chứng cho phạm vi case |
| **FAIL** | Quan sát đáng tin cho thấy flow được allow/deny trái expected |
| **INCONCLUSIVE** | Không đủ bằng chứng hoặc lỗi fixture/telemetry |
| **NOT_EXECUTED** | Không có quyền/cluster/support hoặc chưa được chạy |
| **NOT_APPLICABLE** | Case không liên quan sau khi chứng minh đặc tính hệ thống |

### 20.2. Ví dụ quyết định chính xác

Nếu expected DENY, client timeout nhưng test server cũng unreachable từ positive control: `INCONCLUSIVE`, không PASS. Nếu expected ALLOW, TCP connect thành công nhưng TLS trả 403 vì app authentication: **L4 ALLOW PASS** có thể đúng, nhưng **L7 authorization** cần case riêng, tránh đánh đồng.

### 20.3. Test case phải giữ ba loại evidence

1. **Control-plane evidence:** policy object/config/version/selectors được quan sát.
2. **Client/target evidence:** kết nối thực với expected/observed outcome, endpoint healthy.
3. **Enforcement evidence:** CNI/firewall/service mesh verdict/policy hit, nếu có thể; hoặc ghi rõ missing source.

### 20.4. False positive và false negative

False PASS_DENY: target process không chạy hoặc DNS trả NXDOMAIN, client fail nên báo chặn mạng. False PASS_ALLOW: client thử một Service backend vô tình allowed nhưng những backend khác bị deny; report “API reachable” dù một nửa deployment fail. Test reproducibility cần include target endpoints, retries, time bounds và coverage.

## 21. Dữ liệu quan sát và forensic hygiene

### 21.1. Các nguồn log hữu ích

- CNI/Hubble/Calico flow logs hoặc vendor-specific deny verdicts.
- Firewall/egress gateway/proxy/Ingress logs và rule IDs.
- Kubernetes API audit cho việc tạo/sửa/xóa NetworkPolicy/Pods/labels.
- DNS resolver logs và mapping query→IP theo thời điểm.
- Application server accepted connections và health checks.
- Node/CRI metadata khi Platform được quyền; không cần mọi học viên truy cập host.

### 21.2. Giới hạn về retention và sampling

Flow logs có thể bị sampling, buffer loss hoặc chỉ ghi một phần data plane. Nếu không thấy flow `ALLOW` hoặc `DENY`, không kết luận chắc chắn luồng không tồn tại. Ghi trạng thái collector, drops, time source, policy version và request correlation IDs.

### 21.3. Chuỗi bảo toàn bằng chứng

Lưu tên nguồn, incident/test case ID, timestamps UTC, collector identity, hash của file sau khi thu, hệ thống lưu hạn quyền và record policy revision. Hash evidence sau khi thu không chứng minh dữ liệu đã **đúng ngay từ lúc phát sinh**; cần đối chiếu nhiều nguồn. Logs có thể chứa IP/user IDs/internal names: sanitize theo chính sách; không gửi password, raw token, TLS private key hoặc payload khách hàng.

### 21.4. Lệnh audit không được đưa quyền host cho lab

Một số tool quan sát sâu yêu cầu eBPF/host permissions. Học viên có thể review **sanitized flow samples** thay vì tự cài privileged DaemonSet, chạy `tcpdump` bắt payload production hoặc thay kernel sysctls. Khi cần điều tra thật, Security/Network owner thực hiện theo IR policy.

## 22. CI/CD và policy-as-code: kiểm trước khi rollout

### 22.1. Pipeline phù hợp

~~~mermaid
flowchart TD
  P["Network policy change PR"] --> L["Lint/schema + selector scope review"]
  L --> G{"Static gate PASS?"}
  G -->|"No"| F["FAIL PR with reason"]
  G -->|"Yes"| DR["Server admission/dry-run in authorized test env"]
  DR --> MA["Flow matrix + golden expected results"]
  MA --> DP["Disposable CNI integration tests"]
  DP --> OB["Collect data-plane verdict + positive controls"]
  OB --> C{"Coverage and expected PASS?"}
  C -->|"No"| F
  C -->|"Yes"| A["Security/Platform approval"]
  A --> R["Canary rollout and runtime monitoring"]
  R --> RR["Regression after CNI/K8s upgrades"]
~~~

Trong môi trường thật, chỉ chạy `DP` trên cluster test được cấp quyền, không tự áp policy vào production từ pipeline thử. CI static checks không đủ để bảo đảm dataplane.

### 22.2. Regression matrix là artifact có version

Lưu matrix dưới source control cùng policy revisions. Khi bổ sung service hoặc thay namespace labels, những expected flows phải được review; không để test “tự học allowed flows từ chính policy hiện tại”, vì khi một allow-all rule lọt vào thì kết quả expected cũng mở theo.

### 22.3. Chính sách ký/phê duyệt

Mục đích của signed policy decision là xác nhận ai approve thay đổi segmentation, áp dụng cho environment nào, đến khi nào. Chữ ký source control có thể hỗ trợ provenance nhưng không thay **authorization của người duyệt**. Policy repo và production reconciler cần RBAC/branch protections.

### 22.4. Fail-closed có giới hạn vận hành

Nếu validation không có CNI telemetry hoặc không tạo được test endpoint, kết quả cần `INCONCLUSIVE` và block promotion nếu đó là mandatory gate; đừng “PASS vì không có test failure”. Đồng thời có phương án emergency override theo incident commander, expiry, compensating controls, tránh permanent fail-open.

## 23. Kiểm drift sau khi áp policy

### 23.1. Những thứ có thể đổi hành vi mà YAML không đổi

- CNI/kube-proxy/kernel upgrade, eBPF map handling hoặc firewall backend đổi.
- Node pool mới hoặc multiarch node có networking khác.
- Pods đổi labels, Service selectors, namespaces đổi labels/trust zones.
- Sidecar injection hoặc workload chuyển sang `hostNetwork`.
- Thêm NetworkPolicy khác cho allow rộng (additive union).
- IP family hoặc secondary interfaces được bật.
- Egress gateway/proxy/service mesh config đổi.
- Admission mutating webhook thay PodSpec/ports.

### 23.2. Khi nào chạy lại test?

Mỗi thay đổi NetPol/CNI/global policy, namespace trust-zone labeling, workload/Service selector, node/runtime networking, network plugin/security upgrades và sau một incident liên quan lateral/exfil. Chọn cadence định kỳ theo SLA/rủi ro, không tin một đợt kiểm đầu năm có hiệu lực mãi.

### 23.3. Runtime drift detection

So source-of-truth policy bundle với live policy objects, account for CNI-specific global controls. Diff YAML là tín hiệu; flow tests mới xác nhận effective enforcement. Theo dõi ai sửa netpol/labels và cảnh báo những allow-all rules mở unexpected paths.

### 23.4. Rollback policy có thể không đủ

Roll back policy YAML nhưng existing sockets/conntrack state, proxies, service maps hoặc cache có thể cần thời gian/hành động riêng. Giữ observability sau rollback để xác minh traffic trở về expected matrix và không mở lại đường tấn công.

## 24. Kiểm thử “default deny” mà không tạo outage

### 24.1. Sai lầm phổ biến

Một team áp `podSelector: {}`, `Ingress/Egress` no rules cho namespace đang chạy, rồi nhận hàng loạt `CrashLoopBackOff` do app không truy cập DB/DNS hoặc healthcheck. Đó không phải một phương pháp test an toàn.

### 24.2. Lộ trình thay đổi có kiểm soát

1. Inventory workloads/Service/NetworkPolicy/CNI semantics/required flows.
2. Xây matrix baseline và identify data-plane test points.
3. Dùng YAML review/static validation và server dry-run **trên test cluster**.
4. Dựng disposable namespace với fixture workloads/lab endpoints.
5. Áp deny+minimal allow theo approved change riêng **trong namespace thử**, không phải mặc định trong bài.
6. Xác minh cả positive/negative flows và Service health.
7. Canary policy change trong production theo Platform/Security approval nếu cần.
8. Quan sát SLO và rollback condition; đảm bảo logs/evidence.

### 24.3. “Deny first” cần xét DNS/cluster dependencies

Một `default deny` trong namespace test có thể chặn DNS, metrics, API calls, DB, webhook hoặc storage network; cần đặc tả những ngoại lệ thật sự cần. Nhưng cho phép DNS/API quá rộng có thể tạo đường exfil. Review trust zones/identities thay vì copy một allow `0.0.0.0/0` “để service chạy lại”.

## 25. Thử segmentation cho ứng phó sự cố và runtime

### 25.1. Runtime alert là đầu vào, không là kết luận

Ví dụ runtime phát hiện Pod cố kết nối external IP lạ. Đội IR cần kiểm Pod UID/process, image digest, ServiceAccount, CNI verdict, destination ownership, active/existing connections và legitimate traffic, sau đó mới chọn containment. Một deny policy có thể bị allow union làm vô hiệu, nên flow confirmation là quan trọng.

### 25.2. Containment tests khác regression tests

Regression định kỳ dùng fixture endpoints để kiểm desired segmentation. Incident containment verification cần xác nhận **một đường tấn công cụ thể** bị cắt ngay, có thể bao gồm established sessions, revoked tokens, node/host network. Không dùng Internet/C2 thật làm test target.

### 25.3. Không thay attacker identity bằng Pod IP

Pod IP có thể đổi sau restart; attacker có thể dùng ServiceAccount token đã sao chép từ địa điểm khác. NetworkPolicy của Pod không vô hiệu credential đã lộ. Kết quả IR phải kết hợp identity/backend authorization, secrets rotation và admission controls, ngoài segmentation.

### 25.4. Khôi phục không chỉ là gỡ NetworkPolicy

Gỡ quarantine nếu chưa fix image/source/credential có thể mở lại C2/lateral path. Restoration yêu cầu approved remediation, known-good image digest, runtime evidence và flow-matrix smoke tests trước khi mở traffic từng bước.

## 26. Runbook: một tenant gọi được database tenant khác

### 26.1. Bối cảnh

Một app của tenant A không được phép gọi database của tenant B. SOC ghi nhận kết nối TCP thành công tới port DB từ một Pod của A. Đây là **failed segmentation hypothesis**, không nhất thiết xác nhận data exfiltration; cần đủ identity/backend evidence và policy mapping.

### 26.2. Các bước kiểm

1. Xác minh cluster/context, source/target Pod UIDs, namespaces, labels và Service routes; không dùng một IP log đã hết hạn mà không đối chiếu.
2. Ghi rõ expected `DENY A→B TCP/5432` trong approved matrix, và allowed control `B-app→B-db TCP/5432`.
3. Inventory **tất cả** matching standard NetworkPolicies và plugin-specific global/tier policies ở source egress/target ingress.
4. Phân tích peer semantics: AND/OR, selector labels, `ipBlock` và namespace scope.
5. Kiểm CNI plugin đã bật enforce, node/hostNetwork exceptions, Service NAT/backend selection.
6. Từ telemetry quan sát source identity, time, target backend identity, rule verdict/hit; loại trừ proxy chung hợp pháp.
7. Nếu cần thay rule, Network/Platform team thực hiện theo incident approval; không sửa production chỉ để “test”.
8. Xác minh flow mới từ controlled lab/canary source bị deny, authorized B-app vẫn allowed.
9. Kiểm credentials/backend auth vì network-level deny không làm key đã lộ mất hiệu lực.
10. Ghi FAIL→remediation→retest và cập nhật regression matrix/ticket.

### 26.3. Điểm thất bại hay gặp

Một policy `deny-all-egress` mới không chặn nếu policy khác cho A→B. Nếu DB service expose NodePort/hostNetwork hoặc traffic đi qua proxy, có thể cần kiểm thực ở gateway/host. Đừng xóa policy allow rộng khi chưa biết các workloads khác đang sử dụng nó.

## 27. Runbook: Pod vẫn gửi outbound sau “egress deny”

### 27.1. Điều tra theo lớp

| Bước | Câu hỏi |
|---|---|
| Intent | Egress DENY nghĩa là mọi Internet, hay một CIDR/destination class? |
| Selector | Policy có chọn Pod UID hiện tại không, labels/namespace đúng không? |
| Direction | `Egress` có trong `policyTypes` không? |
| Union | Có allow-all, named port, CIDR/port rule khác cho phép không? |
| CNI | Có plugin enforcement, global policies, tier precedence không? |
| Path | IPv4/IPv6, proxy, gateway, hostNetwork, secondary NIC, DNS/DoH? |
| Connection state | Flow mở trước policy hay connect mới? |
| Telemetry | CNI verdict/flow bytes, dropped events, target logs? |
| Identity | Pod bị tái tạo/đổi IP hoặc dùng token ở nơi khác không? |

### 27.2. Các bước xử lý

Chốt incident scope trước. Với passive flows, xác định traffic mà policy cho phép trái mong muốn; nếu cần urgent containment, chọn enforcement point có explicit deny đã được kiểm/approved. Ghi trạng thái old/new connections và positive controls; không đưa attacker traffic sang test domain ngoài quyền. Kết luận phải nêu remaining paths, không chỉ một `curl` timeout.

### 27.3. Sai lầm khi sửa

Không tắt CNI, không bật `hostNetwork` để “bỏ qua lỗi test”, không cho `0.0.0.0/0` để service hoạt động, không xóa audit logs hoặc patch policy chỉ để dashboard xanh.

## 28. Runbook: NetworkPolicy đúng nhưng CI connectivity test vẫn FAIL

### 28.1. Phân loại lỗi

| Symptom | Khả năng | Bước kiểm an toàn |
|---|---|---|
| `NXDOMAIN` | DNS record/namespace suffix/test name sai | Kiểm service discovery/test DNS riêng |
| TCP `ECONNREFUSED` | Không có listener, target process crash | Positive control/Pod readiness |
| TCP timeout | Drop, route missing, host firewall, wrong target | Flow verdict + route/health evidence |
| TLS x509 | Certificate SAN/CA/time | Không gọi đây là network deny |
| HTTP 401/403 | App auth/WAF/service mesh authorization | Tách L4/L7 cases |
| Service IP works, Pod IP fails | Policy/routing/mesh/reachability khác | Kiểm từng path có quyền |
| Pod IP works, Service fails | Service selector/EndpointSlice/kube-proxy vấn đề | Đọc Service/EndpointSlices |
| One node fails | CNI/node kernel/dataplane drift | Compare node versions/flows |
| Only IPv6 fails | Dual-stack policy/route/capability | Report per-IP-family |
| After policy mutation old flows still work | Conntrack behavior | Check NEW vs ESTABLISHED |

### 28.2. Không “chỉnh expected” để PASS

Khi CI FAIL, không đổi expected DENY thành ALLOW chỉ vì hiện traffic đi được, cũng không lược bỏ namespace/port case. Cập nhật matrix chỉ sau khi architecture/security reviewer phê duyệt thay đổi **intended communication**, có change record.

### 28.3. Đường điều tra

Kiểm trước **test fixture healthy**, sau đó network policy selection, CNI enforcement và finally runtime application/protocol. Đánh dấu `INCONCLUSIVE` khi thiếu data-plane verdict hoặc target không hoạt động. Trong incident severity cao cần escalation/containment riêng thay vì chờ CI.

## 29. Chỉ số, báo cáo và risk acceptance

### 29.1. Chỉ số có ích

- % mandatory denied edges có verified dataplane evidence trong cửa sổ kiểm.
- % allowed critical edges PASS kèm positive controls.
- Số allow-all policies, selectors quá rộng và rule drift mới.
- Số failed segmentation cases theo namespace/trust boundary.
- Coverage IPv4/IPv6, Pod/Service/direct IP, node/host paths đã được phép kiểm.
- Time-to-detect và time-to-remediate unexpected egress/lateral path.
- CNI telemetry health/drop rates, audit retention và tool/version changes.
- Số cases `INCONCLUSIVE`, `NOT_EXECUTED`/reasons chứ không che trong PASS.

Đây là các metric **khái niệm**, không phải tên Prometheus metric mặc định. Chọn cách đo theo CNI/toolchain thực, cố định denominators và danh sách cases để không tăng tỷ lệ PASS bằng cách loại các tests khó.

### 29.2. Trường báo cáo tối thiểu

~~~text
Validation batch and change ID:
Cluster/CNI/Kubernetes version:
Matrix revision and policy commit:
Source/target Pod UID, labels, namespace and IP families:
Expected and observed verdict by flow case:
Positive control endpoint health:
Client error classification and bounded timeout:
Dataplane rule/verdict/telemetry evidence:
Unverified paths and error/sampling gaps:
Impact to critical allowed traffic/SLO:
Review/approval and remediation ticket:
Retest result and expiry:
~~~

### 29.3. Ngoại lệ có thời hạn

Nếu business bắt buộc cho phép một luồng từ namespace legacy tới DB, ghi source identity, exact destination/protocol/port, justification, data class, risk owner, compensating controls, expiry và test review. Không tạo allow-all không thời hạn vì “tạm thời”.

### 29.4. Trách nhiệm liên nhóm

Developer sở hữu intended app dependencies, Platform sở hữu CNI/network topology, Security sở hữu threat model và deny requirements, SRE sở hữu SLO/availability, SOC sở hữu runtime telemetry/response. Kiểm phân đoạn chỉ bền vững khi các vai có cùng matrix và incident escalation.

## 30. Hướng dẫn chạy lab an toàn và tái lập

### 30.1. Bộ lab

Labs **A–H** dùng Python standard library trên **dữ liệu tổng hợp trong bộ nhớ**, không thực hiện network connections, không tạo container/Pod và không gọi API. Lab **I** review YAML mẫu, **J** kiểm Kubernetes metadata read-only nếu được phép, **K** thử server-side dry-run có điều kiện trên namespace disposable, **L** tabletop phân tích failed segmentation. Không bắt buộc có cluster/Docker.

### 30.2. Quy tắc an toàn

- Không tạo/áp NetworkPolicy vào namespaces có workloads thật hoặc `kube-system`.
- Không thử kết nối tới tenant/IP/service không thuộc quyền; không chạy port scan/flood hay mô phỏng exfil với dữ liệu thật.
- Không chạy Docker privileged, mount daemon socket, tạo hostNetwork Pod, sửa CNI host firewall hoặc `NET_ADMIN`.
- Không `kubectl delete`/`drain`/`cordon`/`scale` production để kiểm hiệu quả deny.
- Không in `Secret`/token/kubeconfig/password/traces chứa dữ liệu cá nhân.
- Không vô hiệu admission, NetworkPolicy hay trust certificates để làm phép thử xanh.
- Không dùng code fixture tạo “observed packet drop” giả rồi gọi kết quả thực.
- Trong trường hợp không có quyền test, ghi `NOT_EXECUTED` và giải thích thay vì vượt RBAC.

### 30.3. Kết quả mong đợi

Mỗi lab có mục tiêu, code/matrix, assertions, những gì đã chứng minh và giới hạn chưa chứng minh. Chỉ trong **integration sandbox được phê duyệt** mới được triển khai test Pods/netpol và gửi bounded packets; các ví dụ Python dưới đây **không chạy trên máy người dùng** trong bài soạn này và chỉ là nội dung thực hành cho học viên.

## 31. Lab A — Ma trận luồng và phân loại allow/deny

### 31.1. Mục tiêu

Tạo một test oracle độc lập với policy đang cài. Lab dùng Python standard library và dữ liệu giả, **không mở socket**. Một edge có thể phải ALLOW ở cổng 8080 nhưng DENY ở cổng 5432; không rút gọn tất cả traffic giữa hai namespace thành một Boolean.

### 31.2. Fixture

~~~python
from dataclasses import dataclass

@dataclass(frozen=True)
class Flow:
    source: str
    destination: str
    protocol: str
    port: int

golden = {
    Flow("frontend", "api", "TCP", 8080): "ALLOW",
    Flow("frontend", "db", "TCP", 5432): "DENY",
    Flow("api", "db", "TCP", 5432): "ALLOW",
    Flow("tenant-b", "api", "TCP", 8080): "DENY",
    Flow("api", "external-test", "TCP", 443): "DENY",
    Flow("collector", "metrics", "TCP", 9090): "ALLOW",
}

assert len(golden) == 6
assert golden[Flow("frontend", "db", "TCP", 5432)] == "DENY"
assert golden[Flow("api", "db", "TCP", 5432)] == "ALLOW"

def classify(expected, observed):
    if observed not in {"ALLOW", "DENY"}:
        return "INCONCLUSIVE"
    return "PASS" if observed == expected else "FAIL"

# Observed is a SYNTHETIC verdict, not a packet capture.
fake_observed = {
    Flow("frontend", "api", "TCP", 8080): "ALLOW",
    Flow("frontend", "db", "TCP", 5432): "DENY",
    Flow("api", "db", "TCP", 5432): "ALLOW",
    Flow("tenant-b", "api", "TCP", 8080): "DENY",
    Flow("api", "external-test", "TCP", 443): "DENY",
    Flow("collector", "metrics", "TCP", 9090): "ALLOW",
}
results = {flow: classify(golden[flow], fake_observed.get(flow))
           for flow in golden}
assert all(result == "PASS" for result in results.values())

# A new unauthorized allow should be a FAIL, not a revised "expected".
unexpected = dict(fake_observed)
unexpected[Flow("frontend", "db", "TCP", 5432)] = "ALLOW"
assert classify(
    golden[Flow("frontend", "db", "TCP", 5432)],
    unexpected[Flow("frontend", "db", "TCP", 5432)],
) == "FAIL"
print("LAB_A_PASS_SYNTHETIC_FLOW_MATRIX")
~~~

### 31.3. Kiểm chứng và câu hỏi

Code khẳng định logic so **expected vs observed**. Học viên cần giải thích vì sao `fake_observed` phải đến từ nguồn kiểm chứng tin cậy trong hệ thật, không để policy author tự viết cho mọi case là “DENY”. Hãy thêm case `frontend→api UDP/8080 DENY` và lý giải vì sao cùng port số không đồng nghĩa cùng giao thức.

### 31.4. Giới hạn

Script không parse Kubernetes selectors, không xác minh CNI, không tạo traffic, không đo DNS/IPv6 hoặc connection state. Kết quả chỉ là `PASS_FIXTURE_LOGIC`; report thật cần Pod UID/IP family, timestamp, endpoint healthy và data-plane verdict.

## 32. Lab B — Cộng dồn allow rules: vì sao thêm “deny all” có thể không chặn

### 32.1. Mục tiêu

Mô phỏng phép hợp allow của các NetworkPolicies **cùng chọn một Pod/direction**. Không giả lập explicit deny của CNI vendor hoặc host firewall.

~~~python
# Each record assumes its policy selects the same target Pod and Egress.
policies = [
    {"name": "legacy-allow", "allowed": {
        ("database", "TCP", 5432),
        ("proxy", "TCP", 443),
    }},
    {"name": "new-quarantine-empty", "allowed": set()},
]

def effective_allowed(items):
    combined = set()
    for item in items:
        combined.update(item["allowed"])
    return combined

effective = effective_allowed(policies)
assert ("database", "TCP", 5432) in effective
assert ("proxy", "TCP", 443) in effective

# Appending another empty allow-list does not revoke old permissions.
more_policies = policies + [{"name": "deny-all-in-name-only",
                             "allowed": set()}]
assert effective_allowed(more_policies) == effective

# Restrict ALL matching allows to empty in this simplified model.
restricted = [{"name": "quarantine", "allowed": set()}]
assert effective_allowed(restricted) == set()
print("LAB_B_PASS_ALLOW_UNION")
~~~

### 32.2. Diễn giải

Một policy `egress: []` là **không khai báo rule cho phép**, chứ không phải explicit deny override. Nếu `legacy-allow` vẫn cho TCP/443, traffic đó có thể được phép qua CNI. Muốn deny chắc, cần sửa matching allow rules hoặc vendor-specific deny được kiểm thử. Một tên policy chứa chữ `deny-all` không tạo priority.

### 32.3. Giới hạn

Script giả định policies đều chọn đúng Pod và cùng hướng. Trong Kubernetes thật, cần lọc theo namespace/pod selectors, `policyTypes`, peer selectors, protocol, port, `ipBlock` và plugin behavior. Nếu chưa biết existing policies, không được sử dụng model này để gán production PASS.

### 32.4. Bài tập

Nếu policy A chỉ Ingress và policy B Egress, có lấy union tất cả rules vào cùng một tập không? **Không**: hai directions được đánh giá riêng; sự hiện diện của policy ingress không cho A egress isolation.

## 33. Lab C — AND/OR của namespaceSelector và podSelector

### 33.1. Mục tiêu

Tái hiện lỗ hổng logic do hai peer objects độc lập được hiểu là **OR** thay vì hai điều kiện trong cùng peer (**AND**).

~~~python
pods = [
    {"name": "web-a", "namespace": "team-a",
     "namespaceLabels": {"trust-zone": "frontend"},
     "podLabels": {"app": "web"}},
    {"name": "debug-a", "namespace": "team-a",
     "namespaceLabels": {"trust-zone": "frontend"},
     "podLabels": {"app": "debug"}},
    {"name": "web-b", "namespace": "team-b",
     "namespaceLabels": {"trust-zone": "untrusted"},
     "podLabels": {"app": "web"}},
]

def selector_matches(labels, required):
    return all(labels.get(k) == v for k, v in required.items())

def and_peer_matches(pod):
    return (
        selector_matches(pod["namespaceLabels"], {"trust-zone": "frontend"})
        and selector_matches(pod["podLabels"], {"app": "web"})
    )

policy_namespace = "team-b"  # The NetworkPolicy object is in team-b.

def mistaken_or_peers_matches(pod):
    return (
        selector_matches(pod["namespaceLabels"], {"trust-zone": "frontend"})
        or (pod["namespace"] == policy_namespace
            and selector_matches(pod["podLabels"], {"app": "web"}))
    )

assert [p["name"] for p in pods if and_peer_matches(p)] == ["web-a"]
assert {p["name"] for p in pods if mistaken_or_peers_matches(p)} == {
    "web-a", "debug-a", "web-b"
}
print("LAB_C_PASS_AND_VS_OR_SCOPE")
~~~

### 33.2. Chuyển mô hình sang YAML đúng

~~~yaml
# Correct AND within one peer; fragment in ingress/from.
from:
  - namespaceSelector:
      matchLabels:
        trust-zone: frontend
    podSelector:
      matchLabels:
        app: web
~~~

Nếu viết hai phần tử `from` riêng, một phần tử chỉ `namespaceSelector`, phần tử còn lại chỉ `podSelector`, tập cho phép sẽ rộng hơn nhiều. Nhớ: peer có `podSelector` đơn độc chọn Pods **cùng namespace policy**, không phải mọi namespaces. Fixture đặt policy trong `team-b` nên `web-b` được phần tử thứ hai chọn; `debug-a` được phần tử `namespaceSelector` chọn. Đây là mô hình thu gọn nhưng giữ đúng phạm vi namespace của peer đơn độc.

### 33.3. Giới hạn

Script cố ý giản lược `matchLabels`; Kubernetes còn có `matchExpressions` và namespace scoping đặc biệt. Để kiểm policy thật, dùng schema-aware parser và inventory namespace labels/Pod labels; không chỉ chạy Python fixture rồi báo đã validate một manifest cụ thể.

## 34. Lab D — Hai phía của một kết nối Pod-to-Pod

### 34.1. Mục tiêu

Hiểu khi source egress và destination ingress **đã bị isolated** thì cả hai phải allow flow. Một Pod đích có ingress policy không tự sửa source egress, và một egress allow không tự cấp quyền ingress.

~~~python
# Simplified policy-plane decisions (the verdicts are SYNTHETIC).
# Each record describes one direction for one exact TCP/port case.
cases = [
    {"name": "both-allow", "sourceEgressIsolated": True,
     "sourceEgressAllows": True, "targetIngressIsolated": True,
     "targetIngressAllows": True, "expected": True},
    {"name": "source-denies", "sourceEgressIsolated": True,
     "sourceEgressAllows": False, "targetIngressIsolated": True,
     "targetIngressAllows": True, "expected": False},
    {"name": "target-denies", "sourceEgressIsolated": True,
     "sourceEgressAllows": True, "targetIngressIsolated": True,
     "targetIngressAllows": False, "expected": False},
    {"name": "source-unisolated", "sourceEgressIsolated": False,
     "sourceEgressAllows": False, "targetIngressIsolated": True,
     "targetIngressAllows": True, "expected": True},
]

def policy_allows(case):
    source_ok = (not case["sourceEgressIsolated"]
                 or case["sourceEgressAllows"])
    target_ok = (not case["targetIngressIsolated"]
                 or case["targetIngressAllows"])
    return source_ok and target_ok

assert all(policy_allows(case) == case["expected"] for case in cases)
print("LAB_D_PASS_TWO_SIDED_POLICY_LOGIC")
~~~

### 34.2. Phân tích

Case `source-unisolated` làm rõ: giá trị `sourceEgressAllows=False` không quan trọng nếu source **không bị egress-isolated theo NetworkPolicy chuẩn**. Nhưng một host firewall hoặc CNI global deny vẫn có thể chặn ở lớp khác, nên model là **Kubernetes standard policy logic**, không mô phỏng toàn mạng.

### 34.3. Giới hạn

Không xét protocol/port selectors, NAT, node, CNI-specific deny, existing connections hoặc actual routing. Không được lấy Boolean `expected=True` trong code này làm evidence rằng một Pod production kết nối được. Cần positive/negative test với identity/port rõ.

## 35. Lab E — Timeout, refused, DNS và nhận định sai về deny

### 35.1. Mục tiêu

Xây bộ phân loại negative test **không tuyên bố DENY PASS chỉ vì một client error**. Lab dùng kết quả tổng hợp, không thực hiện DNS lookup hoặc TCP connection.

~~~python
samples = [
    {"id": "a", "client": "TIMEOUT", "targetHealthy": True,
     "positiveControl": True, "dataplane": "POLICY_DROP"},
    {"id": "b", "client": "ECONNREFUSED", "targetHealthy": False,
     "positiveControl": False, "dataplane": "UNKNOWN"},
    {"id": "c", "client": "NXDOMAIN", "targetHealthy": True,
     "positiveControl": False, "dataplane": "UNKNOWN"},
    {"id": "d", "client": "CONNECTED", "targetHealthy": True,
     "positiveControl": True, "dataplane": "ALLOW"},
    {"id": "e", "client": "TIMEOUT", "targetHealthy": True,
     "positiveControl": True, "dataplane": "UNKNOWN"},
]

def decide_expected_deny(record):
    if record["client"] == "CONNECTED":
        return "FAIL_FORBIDDEN_FLOW_CONNECTED"
    if record["targetHealthy"] is not True:
        return "INCONCLUSIVE_TARGET_UNHEALTHY"
    if record["positiveControl"] is not True:
        return "INCONCLUSIVE_NO_POSITIVE_CONTROL"
    if (record["dataplane"] == "POLICY_DROP"
            and record["client"] in {"TIMEOUT", "UNREACHABLE"}):
        return "PASS_DENY_WITH_DATAPLANE_EVIDENCE"
    return "INCONCLUSIVE_CAUSE_UNKNOWN"

result = {sample["id"]: decide_expected_deny(sample)
          for sample in samples}
assert result["a"] == "PASS_DENY_WITH_DATAPLANE_EVIDENCE"
assert result["b"] == "INCONCLUSIVE_TARGET_UNHEALTHY"
assert result["c"] == "INCONCLUSIVE_NO_POSITIVE_CONTROL"
assert result["d"] == "FAIL_FORBIDDEN_FLOW_CONNECTED"
assert result["e"] == "INCONCLUSIVE_CAUSE_UNKNOWN"
print("LAB_E_PASS_NEGATIVE_TEST_CLASSIFICATION", result)
~~~

### 35.2. Tại sao quan trọng?

Một TCP `ECONNREFUSED` có thể do listener chưa chạy; `NXDOMAIN` là DNS resolution failure trước khi policy TCP được kiểm; `TIMEOUT` có thể do routing/firewall khác. Để chứng minh đúng NetworkPolicy, cần **healthy target/allowed control** và dataplane verdict có rule/policy identity khi có thể.

### 35.3. Giới hạn

Chữ `dataplane=POLICY_DROP` trong fixture là **data giả**, không là CNI event thật. Trong thực tế phải xác minh nguồn log đáng tin, policy version, source/destination Pod UIDs, flow timestamp và sampling. Một log drop cũng chỉ xác nhận case/path cụ thể.

## 36. Lab F — Kiểm coverage IPv4, IPv6, protocol và đường qua Service

### 36.1. Mục tiêu

Một báo cáo có “1/1 tests PASS” có thể che giấu thiếu IPv6/UDP/direct Pod IP. Lab kiểm **coverage của matrix** thay vì chỉ outcome; mọi test record là fixture.

~~~python
required = {
    ("ipv4", "TCP", "direct-pod"),
    ("ipv4", "TCP", "service"),
    ("ipv4", "UDP", "direct-pod"),
    ("ipv6", "TCP", "direct-pod"),
    ("ipv6", "TCP", "service"),
    ("ipv6", "UDP", "direct-pod"),
}
observed = {
    ("ipv4", "TCP", "direct-pod"): "PASS",
    ("ipv4", "TCP", "service"): "PASS",
    ("ipv4", "UDP", "direct-pod"): "PASS",
}

missing = sorted(required - set(observed))
assert len(missing) == 3
assert all(family == "ipv6" for family, _, _ in missing)

def coverage_gate(mandatory, results):
    if mandatory - set(results):
        return "INCOMPLETE_COVERAGE"
    if any(results[k] != "PASS" for k in mandatory):
        return "HAS_FAILED_OR_INCONCLUSIVE_TEST"
    return "PASS_MATRIX_COVERAGE_FIXTURE"

assert coverage_gate(required, observed) == "INCOMPLETE_COVERAGE"
completed = {key: "PASS" for key in required}
assert coverage_gate(required, completed) == "PASS_MATRIX_COVERAGE_FIXTURE"
print("LAB_F_PASS_COVERAGE_DETECTION", missing)
~~~

### 36.2. Diễn giải

Nếu cluster lab **không có IPv6** được xác minh, đừng yêu cầu IPv6 traffic test; đánh dấu `NOT_APPLICABLE` kèm bằng chứng cluster capability và loại family khỏi mandatory matrix bằng **approved policy change**, không tự loại cho báo cáo đẹp. Nếu test Service IP mà không test all backends, cần ghi coverage giới hạn.

### 36.3. Giới hạn

`"PASS"` trong fixture là dữ liệu giả; code không khẳng định một packet nào bị chặn. Trong production, coverage phải bổ sung namespace trust zones, port ranges, named ports, source/destination identity, node pool và existing connection classes phù hợp.

## 37. Lab G — NEW vs ESTABLISHED flows và false containment PASS

### 37.1. Mục tiêu

Hiểu rằng một phép thử TCP mới bị DENY không chứng minh mọi established sessions đã ngừng truyền dữ liệu. Sử dụng dữ liệu traffic record **giả**, không mở sockets hoặc thay đổi network policy thật.

~~~python
flow_records = [
    {
        "id": "old-c2-session",
        "destination": "unapproved-lab-egress",
        "startedBeforePolicy": True,
        "bytesAfterPolicy": 4096,
        "newConnectionVerdict": None,
    },
    {
        "id": "new-c2-attempt",
        "destination": "unapproved-lab-egress",
        "startedBeforePolicy": False,
        "bytesAfterPolicy": 0,
        "newConnectionVerdict": "DENY",
    },
    {
        "id": "allowed-monitoring",
        "destination": "approved-monitor",
        "startedBeforePolicy": False,
        "bytesAfterPolicy": 128,
        "newConnectionVerdict": "ALLOW",
    },
]

def incident_containment_findings(flows):
    findings = []
    for f in flows:
        if f["destination"] != "unapproved-lab-egress":
            continue
        if f["startedBeforePolicy"] and f["bytesAfterPolicy"] > 0:
            findings.append("ESTABLISHED_FLOW_STILL_TRANSFERRING")
        if (not f["startedBeforePolicy"]
                and f["newConnectionVerdict"] != "DENY"):
            findings.append("NEW_FORBIDDEN_FLOW_NOT_DENIED")
    return findings

assert incident_containment_findings(flow_records) == [
    "ESTABLISHED_FLOW_STILL_TRANSFERRING"
]

remediated_fixture = [
    {**f, "bytesAfterPolicy": 0}
    if f["id"] == "old-c2-session" else f
    for f in flow_records
]
assert incident_containment_findings(remediated_fixture) == []
print("LAB_G_PASS_SESSION_STATE_AWARENESS")
~~~

### 37.2. Giới hạn

`bytesAfterPolicy=0` có thể chỉ có nghĩa session đang idle hoặc sensor không đo được, **không chứng minh connection bị cắt**. Data-plane connection-state enforcement cần verification riêng với approved test traffic, CNI/conntrack/gateway observations. Không dùng C2 thật hoặc exfil synthetic payload tới Internet.

### 37.3. Câu hỏi

Một gRPC stream đã thiết lập từ trước còn gửi message mới trên cùng TCP socket; liệu test chỉ tạo TCP SYN mới có đánh giá đường đó? **Không.** Cần test old/new connection classes theo threat model và khả năng platform.

## 38. Lab H — Đường đi gián tiếp qua service/proxy

### 38.1. Mục tiêu

Một firewall chỉ chặn frontend→database trực tiếp nhưng frontend vẫn có thể gọi một proxy được phép, proxy lại gọi DB. Lab mô phỏng directed reachability để khuyến khích kiểm **attack paths**, không tự dùng kết quả thành bằng chứng packet connectivity.

~~~python
from collections import deque

flows = {
    "frontend": {"api-proxy"},
    "api-proxy": {"payment-db", "allowed-metrics"},
    "payment-db": set(),
    "allowed-metrics": set(),
    "unrelated-tenant": set(),
}

def reachable(graph, origin):
    seen = {origin}
    pending = deque([origin])
    while pending:
        node = pending.popleft()
        for destination in graph.get(node, set()):
            if destination not in seen:
                seen.add(destination)
                pending.append(destination)
    return seen - {origin}

assert "payment-db" in reachable(flows, "frontend")
assert "payment-db" not in flows["frontend"]  # no direct edge

# Policy design change: proxy no longer has DB access (fixture only).
restricted = {name: set(peers) for name, peers in flows.items()}
restricted["api-proxy"].discard("payment-db")
assert "payment-db" not in reachable(restricted, "frontend")
assert "allowed-metrics" in reachable(restricted, "frontend")
print("LAB_H_PASS_INDIRECT_GRAPH_PATH")
~~~

### 38.2. Điều phải phân biệt

Graph chỉ mô tả network edges. Một proxy có thể kiểm application auth và không chuyển yêu cầu trái quyền; vì vậy network reachability **không đồng nghĩa lỗ hổng authorization**. Ngược lại, API có backend token chung có thể vẫn dùng được nếu không có workload network connectivity khác. Trong IR cần xác minh request identities, L7 authorization, backend logs và policies.

### 38.3. Bài tập

Nếu thêm một egress gateway có thể relay tới DB, graph phải chứa edge qua gateway. Một test chỉ source frontend→DB trực tiếp báo DENY vẫn không kiểm đường gián tiếp; hãy cập nhật matrix và ghi **legitimate vs unauthorized forwarding** riêng.

## 39. Lab I — Review YAML bằng checklist: policy nào thực sự chọn Pod?

### 39.1. Mục tiêu

Đọc hai mẫu policy để chỉ ra **phạm vi selection**, hướng isolation và rủi ro allow union. Không apply, không kết nối cluster, không parse file lạ. Toàn bộ thông tin sau là **fixture trên giấy**.

### 39.2. Input: Pods giả trong `netval-app`

| Pod | Namespace | Labels | Vai trò |
|---|---|---|---|
| `web-1` | `netval-app` | `app=web`, `tier=frontend` | Client |
| `api-1` | `netval-app` | `app=api`, `tier=service` | Target |
| `api-2` | `netval-app` | `app=api`, `tier=service` | Target |
| `db-1` | `netval-app` | `app=db`, `tier=data` | Database |
| `web-other` | `netval-other` | `app=web` | Other tenant |

**Policy P1 — intent giới hạn API ingress:**

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-web-to-api
  namespace: netval-app
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes: [Ingress]
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: web
      ports:
        - port: 8080
          protocol: TCP
~~~

**Policy P2 — rủi ro allow rộng:**

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-any-ingress-to-api
  namespace: netval-app
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes: [Ingress]
  ingress:
    - {}
~~~

### 39.3. Câu trả lời chuẩn

1. P1 và P2 cùng chọn **api-1 + api-2** (không chọn DB, web hoặc namespace khác).
2. P1 cho ingress từ **web-1 trong cùng namespace** đến TCP/8080; không có namespaceSelector nên `web-other` ở namespace khác không match P1.
3. P2 `ingress: - {}` là allow rule **mọi nguồn và tất cả ports/protocols theo semantics rule trống**; do rule union, nó mở rộng quyền dù P1 rất hẹp.
4. Cả P1 và P2 chỉ có `Ingress`, **không** có nghĩa API đã egress-isolated.
5. Thêm một policy mới `ingress: []` cho api-1/api-2 **không override P2**; phải sửa/quản trị P2.
6. Nếu policy không chọn đúng labels, kết quả khác. Nếu CNI không enforce, không thể kết luận packet behavior chỉ từ review.

### 39.4. Một lỗi khác: allow chính API gọi DB?

P1 là **ingress của API**, không cấp API→DB egress. Muốn API gọi DB trong cluster egress/ingress isolated, phải có rules ở cả source API egress và DB ingress (nếu directions đó bị isolated). Không lấy P1 để biện hộ quyền database.

### 39.5. Kết quả nộp

~~~text
Lab I status: PASS / FAIL / NOT_EXECUTED
Selected Pods P1/P2:
P1 allowed ingress:
P2 allowed ingress:
Effective union after both policies:
Expected DENY cases inadvertently opened:
Can NetworkPolicy deny-all override P2?:
Which directions are still not isolated?:
Data-plane verification: NOT_EXECUTED
~~~

## 40. Lab J — Đọc Kubernetes metadata trong namespace được cấp phép

### 40.1. Điều kiện

Chỉ sử dụng kubeconfig **được cấp quyền trên cluster test**, namespace `netval-app` có thật và người học có permission `get/list` đối với các resources liên quan. Nếu chưa có cluster/permission, ghi `NOT_EXECUTED`; không xin cluster-admin hay chạy lệnh đổi trạng thái.

### 40.2. Kiểm context và plugin ownership

~~~bash
# READ-ONLY on an authorized test cluster.
kubectl config current-context
kubectl version --client
kubectl -n netval-app get pods -o wide
kubectl -n netval-app get networkpolicies
kubectl -n netval-app get services
kubectl -n netval-app get endpointslices
~~~

Không cần chạy `kubectl get nodes -o yaml` hoặc dump thông tin cluster không liên quan. NetworkPolicy resources Kubernetes chưa bao gồm CNI-specific policies/global rules; ghi gap và liên hệ Platform owner thay vì tự cấp quyền xem toàn cluster.

### 40.3. Xem labels và selector theo phạm vi cho phép

~~~bash
kubectl -n netval-app get pods --show-labels
kubectl -n netval-app get networkpolicy LAB_POLICY_NAME -o yaml

# Read Pod UID/ServiceAccount/node only for a lab-owned Pod:
kubectl -n netval-app get pod LAB_POD_NAME \
  -o jsonpath='{.metadata.uid}{" "}{.spec.nodeName}{" "}{.spec.serviceAccountName}{"\n"}'

kubectl -n netval-app get events --sort-by=.lastTimestamp
~~~

`kubectl get networkpolicy -o yaml` không thay tài nguyên, nhưng có thể làm lộ internal namespaces/IPs/policy details; redaction trong báo cáo. Kubernetes Events không phải API audit hay CNI flow logs và có thể không ghi các packet denials.

### 40.4. Khi labels không khớp

Nếu policy chọn `app=api` nhưng Pod ghi `app=api-v2`, hãy báo `SELECTOR_MISMATCH` và nguyên nhân. Đừng sửa Pod label để làm test PASS: việc đó là state-changing, có thể làm Services/NetworkPolicies khác chọn Pod không mong muốn. Gửi phát hiện qua change review.

### 40.5. Kết luận có giới hạn

~~~text
Cluster and namespace authorized: YES / NO
Pod UIDs and labels observed:
NetworkPolicies observed:
Policy selector matches expected Pods: YES / NO / UNKNOWN
Global/vendor-specific policies available: YES / NO / UNKNOWN
Dataplane CNI enforcement observed: NOT_VERIFIED_BY_READ_ONLY_API
Service healthy and flow verdicts: NOT_TESTED
Security findings and owner:
~~~

Đọc metadata là bằng chứng control plane, **không xác nhận packet đã bị chặn**. Để kiểm live dataplane cần integration test riêng được phê duyệt hoặc flow telemetry đáng tin của Network team.

## 41. Lab K — Server-side dry-run một NetworkPolicy

### 41.1. Mục tiêu

Kiểm API validation/admission với một NetworkPolicy mẫu mà **không lưu object** hoặc làm thay đổi dataplane. Chỉ chạy trên cluster test/namespace `netval-app` được phê duyệt. Webhooks cần được Platform xác nhận hỗ trợ dry-run side-effects đúng chuẩn; không chạy trên production có webhook chưa được review.

### 41.2. Lệnh tham khảo

~~~bash
# REQUIRES authorized test context and namespace; not executed in lesson.
kubectl config current-context

# A server-side dry-run request: no persisted NetworkPolicy should be created.
kubectl -n netval-app create --dry-run=server -f - <<'YAML'
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: lab-validate-deny-all
  namespace: netval-app
spec:
  podSelector:
    matchLabels:
      security.example.invalid/test: "true"
  policyTypes:
    - Ingress
    - Egress
  ingress: []
  egress: []
YAML
~~~

Lệnh này là ví dụ cho **shell có hỗ trợ here-document** (Bash/POSIX shell), không dùng nguyên văn trên PowerShell. Nếu dùng PowerShell, chuẩn bị manifest string trong bộ nhớ và truyền qua stdin bằng cú pháp phù hợp; không cần tạo tệp ngoài phạm vi đã được phê duyệt. Không chạy nếu RBAC hoặc webhook không hỗ trợ cách kiểm này.

### 41.3. Kiểm ý nghĩa output

| Phản hồi | Có thể kết luận | Không kết luận |
|---|---|---|
| API trả success dry-run | Manifest được API/admission chấp nhận | CNI đã chặn traffic |
| `Forbidden` từ RBAC | Principal thiếu quyền dùng request này | Policy sai/đúng về data plane |
| Validation error | Schema/missing fields hoặc policy không chấp nhận | Luồng có đi hay không |
| Webhook dry-run refused | Admission webhook compatibility hoặc cấu hình có vấn đề | CNI plugin không hỗ trợ |
| Timeout | API/webhook/connectivity test path lỗi | Mọi flows sẽ bị chặn |

`--dry-run=server` không tạo Pod test, không tạo policies persistent và không chứng minh policy match target Pods. Nếu có webhook side-effects ngoài hợp đồng, **không** thực hiện thử nghiệm này; Platform phải kiểm và phê duyệt trước.

### 41.4. Bước hậu kiểm không ghi dữ liệu

Để xác định không có resource tạo bởi dry-run, có thể đọc `kubectl -n netval-app get networkpolicy lab-validate-deny-all` trong cluster lab. Nếu resource đã tồn tại từ trước, hậu kiểm không chứng minh nó do dry-run tạo; cần so UID/timestamps nếu có quyền. Không delete object có thể thuộc người khác để “dọn”.

### 41.5. Phiếu kết quả

~~~text
Lab K status: PASS / FAIL / NOT_EXECUTED
Authorized context/namespace:
API server and webhook dry-run compatibility:
Manifest validation result:
Resource persisted: NO (as per dry-run semantics)
Dataplane programmed: NOT_TESTED
Actual DENY/ALLOW traffic: NOT_VERIFIED
Limitations and next approved integration step:
~~~

## 42. Lab L — Tabletop: đội triển khai báo “DENY PASS”, dữ liệu vẫn đi

### 42.1. Kịch bản

~~~text
CASE-SEG-TRAINING-042
09:00 DevSecOps tạo policy default-deny trong namespace payments.
09:02 API server accepts NetworkPolicy, CI YAML lint PASS.
09:04 CNI flow logs chưa được kiểm.
09:05 Một Pod app=web gửi TCP/5432 tới payment-db thành công.
09:07 Investigator thấy allow-any-egress policy cũ chọn app=web.
09:08 Service account của Pod có quyền truy cập backend dùng chung.
09:10 Security phát hiện IPv6 path chưa có test case.
09:12 Operator đề nghị xóa toàn bộ NetworkPolicies để "làm lại".
09:13 Product owner muốn giữ uptime và yêu cầu xác nhận blast radius.
09:15 Team IR phải đưa ra decision và kế hoạch test an toàn.
~~~

Đây là **dữ liệu giả trên giấy**, không yêu cầu kết nối tới database hoặc sửa NetworkPolicy thật.

### 42.2. Vai trò trong diễn tập

| Vai trò | Trách nhiệm |
|---|---|
| Security validation lead | So flow matrix, outcomes, evidence gaps |
| Platform/CNI engineer | Phân tích allow union, selectors, plugin capability và flow verdict |
| Application owner | Xác định luồng DB hợp pháp, service dependencies, SLO |
| SOC/IR investigator | Đối chiếu traffic, Pod UID, identity, token exposure và timeline |
| Change approver | Xác nhận sửa policy ở đâu, rủi ro/rollback/approval |
| Auditor | Ghi `PASS/FAIL/INCONCLUSIVE` chính xác và evidence references |

### 42.3. Đáp án mẫu

1. **FAILED SEGMENTATION** cho case web→payment-db TCP/5432 nếu có evidence kết nối thực trái matrix; không ghi PASS chỉ vì API accepted policy.
2. Standard NetworkPolicy default-deny không override `allow-any-egress`. Xem thêm target DB ingress policy và CNI/global rules.
3. Thu thập flow logs/policy IDs/UIDs và test positive controls hợp pháp; **không** chạy live probe tới DB production nếu chưa được phép.
4. Kiểm IPv6, existing connections, proxy, service mesh, NodeLocal paths và policy labels/RBAC.
5. Cần review ảnh hưởng app/SLO trước khi thu hẹp allow-any; nếu nguy cơ exfil active, IR containment riêng có thể cần áp ngay tại CNI/gateway theo runbook.
6. NetworkPolicy không thu hồi ServiceAccount/backend token; phải kiểm quyền dữ liệu/identity.
7. Xóa tất cả NetworkPolicies có thể khiến Pods **không còn ingress/egress isolated**, mở nhiều đường nguy hiểm hơn và gây drift; không làm như một cách reset mù quáng.
8. Sau remediation, kiểm lại negative + positive matrix và bằng chứng dataplane, giữ incident/change record.

### 42.4. Báo cáo nhóm

~~~text
Incident/case and expected denied edge:
Pod UID/source labels/namespace and destination identity:
Evidence of unexpected successful connection:
All matching NetworkPolicies and CNI/global controls:
Union/selector/namespace/port analysis:
IPv4/IPv6 and established session coverage:
Identity/data authorization concerns:
Containment/remediation owner and approval:
Positive control and negative control plan:
Dataplane-verdict instrumentation:
Service dependencies and SLO rollback threshold:
Decision: FAIL / HOLD / INCONCLUSIVE:
Follow-up retest, evidence and unresolved paths:
~~~

### 42.5. Mở rộng có điều kiện: integration rehearsal

Trên **disposable Kubernetes cluster** được sở hữu/duyệt riêng, tổ chức có thể tạo đúng hai test client Pods (allowed và denied), một test TCP listener và các NetworkPolicies tương ứng; giới hạn test vào Service/Pod IP test, một vài kết nối ngắn, hai chiều, với flow telemetry. **Không chạy những lệnh này trong bài mẫu**, không dùng Redis/DB/Internet thật hoặc Pod privileged. Sau mỗi policy change, đo both allowed and denied paths, existing connections nếu scope cho phép, cleanup chỉ tài nguyên của lab và giữ evidence. Rehearsal thực tế mới cung cấp `DATAPLANE_TESTED`, còn tabletop là `NOT_EXECUTED` đối với live traffic.

## 43. Checklist kiểm thử phân đoạn mạng đầu-cuối

### A. Scope và authority

- [ ] Có owner của cluster, namespace, CNI, policy repository và security matrix.
- [ ] Test chỉ nhắm endpoints thuộc quyền; không quét tài sản production/tenant khác.
- [ ] Phân biệt active tests, passive analysis, static lint và API dry-run.
- [ ] Có approval cho mọi thay đổi NetworkPolicy/Service/Pod, nhất là default-deny.
- [ ] Có SLO/rollback conditions và quarantine plan nếu integration test có rủi ro.
- [ ] Không yêu cầu privileged Pod, Docker socket, host network hoặc NET_ADMIN để học lab.
- [ ] Thông tin khách hàng/credentials/traffic payload được redacted.
- [ ] Xác minh cluster context và namespace trước bất kỳ lệnh nào.
- [ ] Không âm thầm mở proxy/Internet để tạo test endpoints ngoài phạm vi.

### B. Ma trận trust zones và traffic

- [ ] Mỗi case ghi exact source namespace/Pod identity, destination, port, protocol, direction.
- [ ] Có expected ALLOW và expected DENY, ít nhất một positive control cùng target/port.
- [ ] Phân biệt Service IP, direct Pod IP, ingress gateway và external route.
- [ ] Ghi latency/timeout/retry budget, flow kind NEW/ESTABLISHED và timeframe.
- [ ] Ghi Pod UID/image/labels, node và expected environment/trust zone.
- [ ] Bao gồm lateral movement giữa namespaces/tenants khi phù hợp.
- [ ] Bao gồm unapproved egress, proxy, DNS, service mesh và alternate paths theo threat model.
- [ ] Bao gồm IPv4/IPv6/UDP/TCP và ports liên quan, hoặc NOT_APPLICABLE có chứng cứ.
- [ ] Với DB/queue/stateful systems, không dùng dữ liệu thật để làm mục tiêu.
- [ ] “No connection” do DNS/service down không được tính thành verified policy deny.

### C. Kubernetes NetworkPolicy

- [ ] CNI hỗ trợ và đã bật NetworkPolicy enforcement đúng version.
- [ ] `policyTypes: [Ingress]` không bị nhầm với Egress isolation.
- [ ] `spec.podSelector` được hiểu trong namespace của resource.
- [ ] Đánh giá **mọi matching policies** ở cùng direction, không chỉ policy mới.
- [ ] Hiểu union của allow rules; standard NetworkPolicy không có deny precedence.
- [ ] Xác minh `namespaceSelector`/`podSelector` trong cùng peer = AND, hai peers khác nhau = OR.
- [ ] Với peer chỉ có `podSelector`, nhớ giới hạn cùng namespace policy.
- [ ] Review `ipBlock`, `except`, named ports, TCP/UDP/SCTP support và Service NAT behavior.
- [ ] Không cho app principal quyền tùy ý sửa labels để né quarantine selectors.
- [ ] Có inventory CNI-specific/global policies hoặc ghi khoảng trống nếu không được quyền.
- [ ] Default-deny YAML không được áp lên `kube-system` hoặc production trong lab.
- [ ] Test không dựa vào policy name chứa chữ `deny` mà coi là logic ưu tiên.

### D. Path coverage

- [ ] Service VIP→backend routing và direct Pod-IP connectivity được đối chiếu.
- [ ] Multiple endpoints/nodes/architectures có coverage hoặc sampling rõ.
- [ ] IPv4/IPv6 dual-stack/disabled capability được ghi.
- [ ] Kubelet/node/hostNetwork/NodeLocal DNSCache exceptions được đánh giá.
- [ ] Multus/secondary interfaces có kiểm soát riêng nếu dùng.
- [ ] NodePort/LB/Ingress/Gateway/firewall/egress gateway có rule-plane rõ.
- [ ] Proxy và service mesh L7 rules được kiểm riêng với NetworkPolicy L4.
- [ ] DNS resolution và actual TCP/UDP connection được kiểm tách biệt.
- [ ] Flow qua existing sessions/conntrack được kiểm khi incident requirement cần.
- [ ] Known bypass paths chưa test được liệt kê, không gán `PASS` toàn cục.

### E. Test methodology

- [ ] Có test endpoint healthy và positive controls trước/sau negative tests.
- [ ] Có expected/observed verdict và thời gian với source/destination identities.
- [ ] Công cụ probe có timeout nhỏ, rate thấp, không flood/scan ports.
- [ ] Bảng lỗi phân biệt refused, timeout, DNS failure, TLS/auth errors.
- [ ] Nếu CNI flow logs có drop/allow, ghi rule/policy ID và source/tool version.
- [ ] API server validation và client/server dry-run không bị nhận nhầm dataplane test.
- [ ] Missing telemetry/target unhealthy được gắn INCONCLUSIVE, không phải PASS.
- [ ] Ứng dụng sạch/critical flows được kiểm ALLOW để tránh collateral outage.
- [ ] Evidence có thời gian/UTC, collector, hash/retention và redaction.
- [ ] Regression matrix nằm trong source control với expected values độc lập policy live.

### F. Vận hành và bảo trì

- [ ] Có test lại sau thay đổi Pod/namespace labels, Service selectors, NetworkPolicies.
- [ ] Có test lại sau upgrade Kubernetes/CNI/kernel/service mesh hoặc bật dual-stack.
- [ ] Có alert allow-all policies, unauthorized policy changes, policy drift.
- [ ] Có risk acceptance cho ngoại lệ theo source/destination/protocol/expiry.
- [ ] Nếu FAIL, có owner/ticket/root cause, sửa và retest đúng case.
- [ ] Rollback policy kiểm lại cả allowed và denied flows, không chỉ giảm errors.
- [ ] Không xóa toàn bộ NetworkPolicies để “reset” khi chưa phân tích rủi ro.
- [ ] Test results được giao cho Security, Platform, SRE, SOC và app owner phù hợp.
- [ ] Không in `production verified` nếu chưa có authorized live evidence.

### G. Dọn lab và audit

- [ ] Labs Python không để file outputs ngoài nơi được phê duyệt.
- [ ] Lab review/dry-run không tạo hoặc xóa Kubernetes resources.
- [ ] Không xóa resource của người khác để làm sạch.
- [ ] Nếu có disposable integration lab được duyệt, cleanup đúng owner/UID/labels.
- [ ] Evidence retention, exceptions và conclusions được lưu có quyền.
- [ ] Mọi `NOT_EXECUTED`, `INCONCLUSIVE` được báo cáo trung thực.

## 44. Ba mươi tình huống chẩn đoán và quyết định đúng

### Tình huống 1 — API nhận NetworkPolicy, egress vẫn đi

`kubectl apply` success nhưng Pod vẫn gọi external proxy. **Xử lý:** API object chỉ chứng minh control plane đã nhận; kiểm CNI, matching policies, allow union và data-plane verdict. Đừng báo segmentation PASS chỉ từ YAML.

### Tình huống 2 — “Deny all” không override allow-all

NetworkPolicy A `egress: []` và policy B cho mọi egress cùng chọn Pod. **Xử lý:** NetworkPolicy standard additive; thay allow rules đúng quyền hoặc dùng explicit deny của vendor đã kiểm. Policy A không có ưu tiên “deny”.

### Tình huống 3 — Ingress đã isolated, C2 egress vẫn hoạt động

Policy chỉ có `policyTypes: [Ingress]`. **Xử lý:** ingress và egress độc lập; cần xác định egress isolation và điểm chặn thực. Không suy một directions bảo vệ directions còn lại.

### Tình huống 4 — Pod chưa được policy nào chọn

Policy match `app=payments` nhưng Pod mới có label `app=payments-v2`. **Xử lý:** selector mismatch; cần inventory labels, owner controller, admission governance, không tự sửa Pod production trong lab.

### Tình huống 5 — NamespaceSelector/podSelector viết thành hai peers

Intent là frontend-web, YAML OR cho cả frontend namespace và web Pod local. **Xử lý:** đặt hai selectors trong **cùng peer** để AND, review labels/namespace scope và test với các Pod thuộc trust zone khác.

### Tình huống 6 — CNI không enforce NetworkPolicy

API lưu chính sách nhưng packets vẫn đi trên overlay. **Xử lý:** xác nhận CNI product/version/features, đọc provider documentation, test với controlled endpoint; không sửa YAML mù quáng.

### Tình huống 7 — Client nhận TCP connection refused

Operator báo DENY PASS, nhưng listener test đã stop. **Xử lý:** required positive control và target health; phân loại `INCONCLUSIVE_TARGET_UNHEALTHY`, không gọi `ECONNREFUSED` là firewall drop.

### Tình huống 8 — DNS trả NXDOMAIN

`curl` không thể resolve Service nên báo network deny. **Xử lý:** tách DNS resolution và TCP/IP cases; dùng approved test endpoint đúng tên/IP, kiểm DNS logs và flow verdicts.

### Tình huống 9 — TLS trả HTTP 403

Client kết nối tới API nhưng thiếu JWT và bị 403. **Xử lý:** L4 connectivity đã được thiết lập; L7 authorization từ chối, không thể dùng 403 chứng minh L3/L4 NetworkPolicy DENY.

### Tình huống 10 — Service IP thành công nhưng một backend lỗi

Service có 3 replicas, chỉ node A được test. **Xử lý:** kiểm EndpointSlices và per-backend/pod/node coverage; không suy tất cả backends có cùng policy behavior.

### Tình huống 11 — Pod IP blocked nhưng NodePort hoạt động

Ingress đi qua một path/NAT/firewall khác. **Xử lý:** kiểm NodePort/LB externalTrafficPolicy, source identity trong CNI verdict và route; không coi một test IP bao phủ mọi ingress paths.

### Tình huống 12 — IPv6 bypass

Cluster dual-stack, matrix chỉ IPv4. **Xử lý:** bổ sung IPv6 test cases theo authorized lab, đánh giá ipBlock/routers/egress family; không tự đánh IPv6 `NOT_APPLICABLE` khi chưa xác nhận disabled.

### Tình huống 13 — UDP/53 vẫn đi khi TCP/53 chặn

Policy/test chỉ nói “DNS port 53” mà không xác định protocol. **Xử lý:** tách UDP và TCP cases; xem NodeLocal DNS/proxy/DoH routes và expected flows.

### Tình huống 14 — Existing TCP stream vẫn truyền

Tạo policy xong các kết nối TCP mới bị deny, nhưng established session còn gửi bytes. **Xử lý:** kiểm conntrack/dataplane state và IR policy; không chỉ thử SYN mới rồi báo exfil đã dừng.

### Tình huống 15 — Sidecar bypass mesh policy

Test mTLS qua service name bị từ chối, nhưng direct Pod IP tới cổng non-intercept vẫn reachable. **Xử lý:** phân biệt L7 mesh controls và CNI L3/L4; review listener/sidecar injection, apply app auth và segmentation đúng plane.

### Tình huống 16 — NodeLocal DNS traffic không theo kỳ vọng

Policy chỉ allow Pods có label `k8s-app=kube-dns`, nhưng cluster dùng NodeLocal DNSCache. **Xử lý:** inventory resolver IP/hostNetwork path và CNI node exceptions; không đánh giá DNS containment chỉ theo CoreDNS Pod labels.

### Tình huống 17 — HostNetwork workloads bỏ qua giả định

Một node agent với `hostNetwork: true` không bị Pod policy giới hạn như regular Pod. **Xử lý:** kiểm host firewall/network fabric/CNI behavior theo version; đừng kết luận host isolated bằng standard Pod NetworkPolicy.

### Tình huống 18 — Secondary interface chưa được test

Pod có Multus secondary attachment. **Xử lý:** review network attachment policies và traffic từ các interfaces có quyền; primary CNI result không bao phủ mọi network path.

### Tình huống 19 — Cilium/Calico policy bị sao chép sai

CRD vendor A được áp logic precedence của vendor B. **Xử lý:** dùng exact apiVersion/kind và versioned semantics của CNI thực tế; không dùng một mẫu chuẩn hóa giả để suy DENY priority.

### Tình huống 20 — CIDR `0.0.0.0/0` trong allow rule

Egress policy allow mọi IPv4 đích TCP/443 để “sửa lỗi Internet”. **Xử lý:** đây là mở rộng attack surface; review allowed destination identity/gateway/FQDN controls và đánh giá policy union, không giữ allow-all không expiry.

### Tình huống 21 — Proxy hợp pháp relay traffic ngoài quyền

Frontend không gọi DB trực tiếp, nhưng proxy được frontend gọi có thể gọi DB. **Xử lý:** kiểm graph hai bước, proxy authorization và identity, không coi direct edge DENY là toàn bộ segmentation achieved.

### Tình huống 22 — Một policy mới làm DB mất quorum

Broad deny chặn replication/gossip giữa StatefulSet Pods. **Xử lý:** positive control cho data/replication flows, preflight dependency matrix, change approval/rollback; tránh apply thử ở production.

### Tình huống 23 — Target Pod được tạo lại

Pod UID/IP đổi sau restart, script kết luận PASS vì IP cũ timeout. **Xử lý:** re-resolve target/current UID/EndpointSlice và xác nhận positive control tới instance đang chạy.

### Tình huống 24 — False FAIL vì test tool không có listener

Tool `nc` mở kết nối sai protocol hoặc server chưa listen. **Xử lý:** chuẩn hóa fixture và health check, record tool image/version/port/protocol; retry bounded theo kế hoạch, không tự sửa expected.

### Tình huống 25 — Không có flow logs sau policy

Nhóm bảo mật nói “không thấy exfil, vậy đã deny”. **Xử lý:** telemetry có thể mất/sampling/retention; kiểm collector health và multi-source evidence, report `INCONCLUSIVE` nếu không xác minh được đường traffic.

### Tình huống 26 — Webhook từ chối server dry-run

Admission webhook không hỗ trợ dry-run side effects hoặc RBAC thiếu. **Xử lý:** đó là API validation issue, không cho thấy CNI policy đúng/sai. Không bật `failurePolicy: Ignore` để “đạt test”.

### Tình huống 27 — Docker network disconnect một NIC

Một container vẫn gắn backend network. **Xử lý:** inspect tất cả Docker networks/host paths và state, không gọi disconnect một mạng là complete segmentation; không thực thi state change ngoài quyền.

### Tình huống 28 — Policy drift sau CNI upgrade

Golden matrix từng PASS trước upgrade nhưng traffic mới bất thường. **Xử lý:** regression test sau upgrade theo exact plugin/kernel versions, đối chiếu policy/eBPF dataplane và rollback theo Platform runbook.

### Tình huống 29 — Developer sửa Pod labels để né rule

App principal có quyền patch labels và NetworkPolicy chỉ chọn `quarantine=true`. **Xử lý:** authorization/admission bảo vệ labels, network boundary nhiều lớp; cảnh báo unauthorized label changes.

### Tình huống 30 — Gỡ quarantine khi alert biến mất

SOC thấy không có alert mới nên gỡ rules dù chưa verify root cause/credentials. **Xử lý:** yêu cầu exit criteria theo IR, verified remediation, positive+negative flow retests, identity revoke/rotation, SLO và incident approval.

### Câu hỏi kiểm tra nhanh

1. `kubectl get networkpolicy` có chứng minh packet bị chặn không? **Không.**
2. Một policy `egress: []` có override matching allow-all? **Không.**
3. Chọn Pod ingress-isolated có tự isolate egress không? **Không.**
4. Peer một phần tử có namespaceSelector và podSelector là AND? **Có.**
5. Hai peer list items độc lập là OR? **Có.**
6. Peer podSelector đơn lẻ là cross-namespace? **Không; cùng namespace policy.**
7. Namespace Kubernetes tự phân đoạn network? **Không.**
8. Lỗi DNS có chứng minh L4 DENY không? **Không.**
9. TCP `ECONNREFUSED` chắc là network firewall drop? **Không.**
10. HTTP 403 là chứng cứ L4 deny? **Không.**
11. CNI không hỗ trợ NetworkPolicy thì API policy có chặn không? **Không được giả định.**
12. Một test Service IP có bao trùm mọi backend? **Không.**
13. IPv4 test có đại diện IPv6 không? **Không.**
14. Connected TCP session có thể tồn tại sau policy change? **Có tùy dataplane.**
15. Standard NetworkPolicy có `action:Deny` priority? **Không.**
16. CNI-specific global policies có thể nằm ngoài `networking.k8s.io/v1`? **Có.**
17. NetworkPolicy có tự thu hồi credentials bị lộ? **Không.**
18. Dry-run có lập trình CNI dataplane không? **Không.**
19. Positive control có giúp phân biệt server down và policy drop? **Có.**
20. Kết quả không đủ evidence nên là `INCONCLUSIVE`? **Có.**

## 45. Rubric đánh giá và mẫu báo cáo kiểm chứng

### 45.1. Rubric theo năng lực

| Năng lực | PASS học thuật khi | FAIL hoặc chưa đạt khi |
|---|---|---|
| Scope/authorization | Test giới hạn test endpoints và cluster được duyệt | Quét IP/tenant ngoài quyền |
| Threat model | Nhận diện east–west, exfil, DNS/proxy/host paths | Chỉ nói “firewall đã bật” |
| Golden flow matrix | Mọi case có source/dest/port/protocol/expected | Không có target/control cụ thể |
| Positive controls | Allowed source→healthy target được kiểm | Negative test chỉ dựa vào timeout |
| Static/API/dataplane | Phân biệt rõ ba tầng | Xem `kubectl apply` là packet drop |
| NetworkPolicy isolation | Hiểu policyTypes ingress/egress riêng | Cho rằng ingress tự chặn egress |
| Additive allow | Đánh giá union và existing allow | Tin “deny all” ghi đè matching allow-all |
| Peer selection | Đúng AND/OR, same-namespace podSelector | Chọn tất cả tenants không chủ ý |
| Selector governance | Biết label/RBAC mutation risk | Tin label do app tự set là trusted |
| CNI enforcement | Kiểm plugin version/features và rule plane | Coi resource tồn tại là enforcement |
| IPBlock/NAT/Service | Biết ClusterIP, backend/Pod IP path khác | Chỉ thử một VIP rồi báo toàn hệ thống |
| IPv4/IPv6 | Có tests từng family hoặc N/A có evidence | Bỏ IPv6 mà không ghi gap |
| Protocol/ports | Phân biệt TCP/UDP/SCTP/named ports | Chỉ thử TCP khi intent có UDP |
| DNS | Tách DNS resolution với L4 connection | Báo NXDOMAIN = packet deny |
| Service mesh | Tách L3/L4 và L7 authorization | Báo HTTP 403 = NetworkPolicy |
| Node/hostNetwork | Hiểu host traffic exceptions | Dùng Pod policy chứng minh host isolation |
| Secondary network | Inventory Multus/multi-NIC khi có | Mặc định chỉ một interface |
| Established flows | Kiểm state sau policy change nếu cần | Chỉ kiểm SYN mới rồi tuyên bố exfil dừng |
| Data-plane verdict | Có policy ID/time/source identity | Chỉ ghi `curl failed` |
| Telemetry health | Ghi sampling/retention/drop gaps | Không log = traffic không đi |
| Docker networking | Biết bridge/network attachments và phạm vi docker inspect | Tin disconnect một network = toàn bộ isolation |
| Lab A/B | Flow matrix + allow-union assertions đúng | Gọi Python fixture là real network test |
| Lab C/D | AND/OR + two-sided policy model đúng | Quên namespace scoping |
| Lab E/F | Phân loại errors + coverage IPv6/UDP | Timeout thành PASS vô điều kiện |
| Lab G/H | Established traffic + indirect graph | Bỏ proxy/long-lived sessions |
| Lab I | Review P1/P2 và allow-all risk đúng | Không thấy `ingress: - {}` mở rộng |
| Lab J | Chỉ đọc metadata đúng quyền | In Secrets hoặc chạy privileged debug |
| Lab K | Dry-run hiểu là validation, không dataplane | Báo server accepted = isolation verified |
| Lab L | Điều tra incident matrix, CNI, identity và availability | Xóa toàn bộ policies “cho sạch” |
| Regression | Có trigger sau CNI/policy/label changes | Tin một lần PASS luôn đúng |
| Reporting | Dùng PASS/FAIL/INCONCLUSIVE/NOT_EXECUTED | Che thiếu evidence thành PASS |

### 45.2. Mẫu báo cáo học viên

~~~text
Module: DEVSECOPS_CONTAINER_SECURITY
Lesson: security-validation-006
Topic: Kiểm thử phân đoạn mạng cùng chính sách chặn lưu lượng
Lab mode: in-memory Python fixtures / authorized read-only observation
No live production network/K8s/Docker changes: YES

Scope and ownership:
  cluster/context and namespace (if authorized):
  Kubernetes version:
  CNI provider/version and network policy support:
  test window and time source:
  approved flow matrix revision:
  source/dest trust zones:
  testing authority/change record:

Baseline policy review:
  NetworkPolicies that select source egress:
  NetworkPolicies that select destination ingress:
  CNI-specific/global policy types:
  selector labels/namespace roles:
  effective allowed rule union:
  DNS/proxy/Service/NodePort/hostNetwork/IPv6 paths:
  expected allowed and denied cases:
  positive control endpoint and listener status:

Lab outcomes:
  A flow matrix classification: PASS / FAIL / NOT_EXECUTED
  B additive allow union: PASS / FAIL / NOT_EXECUTED
  C selector AND/OR semantics: PASS / FAIL / NOT_EXECUTED
  D two-sided policy logic: PASS / FAIL / NOT_EXECUTED
  E client errors and deny reasoning: PASS / FAIL / NOT_EXECUTED
  F IPv4/IPv6/protocol coverage: PASS / FAIL / NOT_EXECUTED
  G established connection states: PASS / FAIL / NOT_EXECUTED
  H indirect/proxy attack path model: PASS / FAIL / NOT_EXECUTED
  I YAML policy review: PASS / FAIL / NOT_EXECUTED
  J Kubernetes read-only metadata: PASS / FAIL / NOT_EXECUTED
  K Kubernetes server dry-run: PASS / FAIL / NOT_EXECUTED
  L incident tabletop: PASS / FAIL / NOT_EXECUTED

Actual dataplane validation (only if authorized and executed):
  source Pod UID/labels/IP/family:
  destination test Pod UID/Service/backend:
  port/protocol and new or established flow:
  expected: ALLOW / DENY
  client observed: CONNECTED / REFUSED / TIMEOUT / OTHER
  positive control: PASS / FAIL / NOT_EXECUTED
  CNI/firewall verdict/policy ID:
  evidence timestamp and telemetry reliability:
  verdict: PASS / FAIL / INCONCLUSIVE / NOT_EXECUTED
  blind spots (proxy, IPv6, hostNetwork, sessions):
  impact to legitimate Services:

Decision:
  config review: PASS / FAIL / NOT_VERIFIED
  data-plane enforcement: VERIFIED / PARTIAL / NOT_VERIFIED
  unexpected allow/deny edges:
  immediate containment required?:
  remediation/change owner:
  re-test scope and schedule:
  rollback criteria, approver and evidence retention:
~~~

### 45.3. Phân biệt fixture PASS và thực tế PASS

Nếu học viên không có Kubernetes/Docker lab, có thể hoàn thành các Python fixtures A–H, YAML review I và tabletop L; đánh dấu J/K `NOT_EXECUTED`. Không được tự ghi CNI flow `DROP`, `CERTIFIED`, `PRODUCTION_VERIFIED` hoặc deployment outcome nếu không có nguồn thật được cấp quyền. Việc giữ ranh giới giữa kết quả mô phỏng và chứng cứ thật là **tiêu chí chấm đạt**.

### 45.4. Quản trị evidence và quyền riêng tư

Flow logs có thể lộ IP nội bộ, user IDs, service identities hoặc domain truy vấn. Chỉ ghi trường cần cho xác minh, redaction/retention theo policy, lưu evidence có control access và không copy raw kubeconfig/JWT/secrets. Nếu có khả năng ảnh hưởng khách hàng, chuyển báo cáo theo incident/privacy procedure trước khi chia sẻ.

### 45.5. Dọn môi trường

Python fixtures sử dụng memory và không tạo resources. Lab I chỉ đọc YAML mẫu, J chỉ `kubectl get`, K server dry-run, L tabletop. Không dọn bằng `kubectl delete --all`, `docker system prune` hay xóa policies của người khác. Với bài integration thực trên disposable cluster, chỉ xóa resources có owner/UID được phép và giữ audit evidence.

## 46. Tài liệu tham khảo, tiêu chuẩn và cách đối chiếu phiên bản

Một phép thử segmentation mang tính triển khai phụ thuộc mạnh vào Kubernetes release, CNI vendor/kernel, deployment topology, proxy/mesh, NetworkPolicy features và các controls của host/cloud. Trước khi đưa lệnh hoặc YAML mẫu vào CI/production, xác minh **tài liệu chính thức đúng phiên bản và môi trường đang dùng**; links bên dưới là nguồn học tập, không phải khẳng định tổ chức có mọi features được nêu.

### 46.1. Kubernetes networking và policy

1. [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — isolation directions, additive allow semantics, selectors, IPBlock, implementation caveats.
2. [Kubernetes API — NetworkPolicy v1](https://kubernetes.io/docs/reference/kubernetes-api/policy-resources/network-policy-v1/) — định nghĩa `spec.podSelector`, `policyTypes`, `ingress`, `egress`, `ports`.
3. [Kubernetes — Services](https://kubernetes.io/docs/concepts/services-networking/service/) — ClusterIP/NodePort/LoadBalancer và service routing.
4. [Kubernetes — EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/) — backend endpoint discovery và lifecycle.
5. [Kubernetes — DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/) — phân giải tên trong cluster.
6. [Kubernetes — IPv4/IPv6 dual-stack](https://kubernetes.io/docs/concepts/services-networking/dual-stack/) — cluster IP families và Service behavior.
7. [Kubernetes — Ingress](https://kubernetes.io/docs/concepts/services-networking/ingress/) — inbound HTTP routing, không thay Pod egress controls.
8. [Gateway API](https://gateway-api.sigs.k8s.io/) — gateway/route semantics theo controller.
9. [Kubernetes — Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/) — Pod UID, readiness và recreation.
10. [Kubernetes — ServiceAccounts](https://kubernetes.io/docs/concepts/security/service-accounts/) — workload identity không thay network restrictions.
11. [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — quyền sửa Pod, namespace labels và NetworkPolicies.
12. [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) — API audit sources và event metadata.
13. [Kubernetes — ValidatingAdmissionPolicy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/) — kiểm API objects theo điều kiện khai báo.
14. [Kubernetes — Admission Webhooks](https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers/) — `dry-run` semantics, `sideEffects` và failure modes.

### 46.2. Container networking và CNI

15. [Container Network Interface (CNI) specification](https://github.com/containernetworking/cni) — contract giữa container runtime/network plugins.
16. [Cilium Documentation](https://docs.cilium.io/) — Cilium policy, identity, observability và deny-specific semantics khi tổ chức dùng Cilium.
17. [Hubble](https://docs.cilium.io/en/stable/observability/hubble/) — Cilium flow observability, verdicts và cấu hình theo release.
18. [Calico Documentation](https://docs.tigera.io/calico/latest/network-policy/) — policy semantics/tiers nếu cụm chạy Calico.
19. [Multus CNI](https://github.com/k8snetworkplumbingwg/multus-cni) — secondary network attachments và giới hạn multi-network.
20. [Docker Engine Networking](https://docs.docker.com/engine/network/) — bridge/host/overlay networking, published ports.
21. [Docker — network inspect](https://docs.docker.com/reference/cli/docker/network/inspect/) — đọc network membership và properties.
22. [Docker — network disconnect](https://docs.docker.com/reference/cli/docker/network/disconnect/) — tác động của state-changing disconnect.

### 46.3. Bảo mật, kiểm thử và threat model

23. [NIST SP 800-115 — Technical Guide to Information Security Testing and Assessment](https://csrc.nist.gov/pubs/sp/800/115/final) — xây kế hoạch test, phương pháp đánh giá và phạm vi được phép.
24. [NIST SP 800-53 Rev. 5](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final) — các nhóm controls như boundary protection, access control, monitoring.
25. [NIST SP 800-61 Rev. 3](https://csrc.nist.gov/pubs/sp/800/61/r3/final) — incident response như một phần risk management.
26. [NIST Cybersecurity Framework](https://www.nist.gov/cyberframework) — govern/identify/protect/detect/respond/recover.
27. [OWASP Kubernetes Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Kubernetes_Security_Cheat_Sheet.html) — defense-in-depth cho workloads, RBAC và network policies.
28. [CISA Kubernetes Hardening Guidance](https://www.cisa.gov/resources-tools/resources/kubernetes-hardening-guidance) — security controls cơ bản theo threat model.
29. [RFC 2606](https://www.rfc-editor.org/rfc/rfc2606) — reserved domain names như `.invalid` cho ví dụ tài liệu.
30. [RFC 5737](https://www.rfc-editor.org/rfc/rfc5737) và [RFC 3849](https://www.rfc-editor.org/rfc/rfc3849) — IPv4/IPv6 prefixes cho tài liệu, **không dùng để test connectivity**.

### 46.4. Checklist phiên bản khi áp tài liệu vào thực tế

~~~text
Kubernetes server version and NetworkPolicy API:
Cluster CNI version/feature flags and enforcement mode:
Node kernel versions and eBPF/iptables/nftables backend:
Pod CIDR, Service CIDR, IPv4/IPv6, NAT/NodePort/LB behavior:
HostNetwork/NodeLocal DNS/secondary CNI support:
NetworkPolicy + vendor-specific global policy resource versions:
Service mesh/egress gateway policy and bypass paths:
Namespace and Pod labels, RBAC/admission protections:
Metrics/flow logging versions, retention and sampled rate:
Test endpoints/permissions/timeout budget:
Golden expected traffic matrix and approval:
Rollback and incident escalation contacts:
~~~

Không chọn tool chỉ vì nó nổi tiếng: một cluster dùng Cilium với các global policies cần checker khác cluster dùng Calico; một Docker bridge host độc lập không có Kubernetes NetworkPolicy. Tài liệu chính thức cần được diễn giải theo security topology đang được xác minh.

## 47. Tổng kết: chỉ công bố DENY khi đã có phép thử và chứng cứ đúng

Kiểm thử phân đoạn mạng là quá trình chứng minh **những giao tiếp được duyệt vẫn hoạt động** và **những đường gây hại bị chặn đúng nơi**, trong một phạm vi xác định. Những policy YAML có vẻ đúng nhưng thiếu CNI enforcement, selector sai, allow rules cộng dồn, IPv6/secondary paths hoặc old sessions vẫn có thể để lọt traffic. Ngược lại, một timeout chỉ là tín hiệu client, chưa xác định root cause của chặn.

Mười điều cần nhớ:

1. **Xác định ý định trước:** test oracle phải là ma trận ALLOW/DENY được phê duyệt độc lập với policy hiện tại, kèm source, dest, protocol, port, direction và identity.
2. **Kubernetes NetworkPolicy là additive allow:** một `ingress: []`/`egress: []` không override matching allow khác; standard API không có explicit deny priority.
3. **CNI thực thi, API chỉ lưu:** `kubectl get`/server dry-run/API accepted chưa chứng minh dataplane đã drop packet.
4. **Đúng selector mới đúng phạm vi:** `podSelector` chọn Pods cùng namespace policy; peer namespaceSelector+podSelector trong cùng phần tử là AND, các peers khác nhau là OR.
5. **Kiểm hai hướng và nhiều đường:** source egress, destination ingress, Pod IP, Service IP, Ingress/Gateway, proxy, service mesh và CNI/global policies là các plane khác nhau.
6. **Không bỏ protocol/IP family:** TCP/UDP, named ports, IPv4/IPv6, NAT, NodeLocal DNSCache, hostNetwork và secondary interfaces có thể thay kết quả.
7. **Positive control đi với negative test:** server cần healthy; DNS fail, connection refused hoặc 403 không tự chứng minh network policy deny.
8. **Existing connections và telemetry có giới hạn:** conntrack, long-lived streams, sampling/retention gaps khiến “không có flow” chưa phải evidence tuyệt đối.
9. **Dùng lab an toàn và kết luận trung thực:** Python fixtures/YAML review chứng minh logic, dry-run chứng minh validation; chỉ approved dataplane tests mới chứng minh flows thực.
10. **Kiểm lại liên tục:** labels, Pod churn, CNI/Kubernetes/mesh upgrades, firewall changes hoặc incident có thể thay các đường giao tiếp; giữ matrix, evidence, rollback và owner.

Trong module **DEVSECOPS_CONTAINER_SECURITY**, bảo mật container từ image/registry/SBOM, Linux privileges, Pod policy, runtime monitoring tới incident response đều dựa trên việc kiểm chứng thật thay vì tin vào cấu hình. Câu hỏi cuối của bài là: **“Chúng ta đã xác định đúng nguồn–đích và tất cả đường lưu lượng liên quan, đã chứng minh luồng cấm bị chặn tại điểm thực thi nào với positive control nào, những luồng hợp lệ có còn hoạt động không, và bằng chứng/giới hạn đó có được ghi nhận để tái kiểm sau thay đổi hay chưa?”**















