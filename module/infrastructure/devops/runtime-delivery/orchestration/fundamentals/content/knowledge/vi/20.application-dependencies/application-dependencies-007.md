# Phân biệt phụ thuộc do nền tảng quản lý với hệ thống bên ngoài cụm

Một workload trên Kubernetes hiếm khi hoạt động độc lập. Ứng dụng có thể cần DNS để tìm dịch vụ, CNI để giao tiếp mạng, CSI để mount volume, Secret để lấy credential, database để lưu dữ liệu, message broker để xử lý bất đồng bộ và API bên ngoài để hoàn tất nghiệp vụ. Khi một phụ thuộc gặp lỗi, Pod vẫn có thể ở trạng thái `Running` nhưng request thất bại, độ trễ tăng hoặc chức năng chỉ hoạt động một phần.

Để thiết kế và vận hành đáng tin cậy, cần phân biệt phụ thuộc do nền tảng cluster quản lý với hệ thống nằm ngoài cluster. Ranh giới này cho biết ai chịu trách nhiệm vòng đời, cấu hình, bảo mật, năng lực, cập nhật và ứng phó sự cố. Vị trí mạng chỉ là một yếu tố: một database chạy trong cluster có thể do đội ứng dụng quản lý; một dịch vụ cloud bên ngoài có thể được đội nền tảng quản lý hợp đồng và kết nối. Không nên suy luận quyền sở hữu chỉ từ việc một endpoint nằm trong hay ngoài cluster.

## Phân loại phụ thuộc theo vị trí và quyền sở hữu

Một phụ thuộc nên được mô tả theo ít nhất bốn câu hỏi:

1. **Nó chạy ở đâu?** Trong cluster, trên hạ tầng cloud cùng tổ chức, tại data center khác hay trên Internet/SaaS.
2. **Ai sở hữu vòng đời?** Đội nền tảng, đội ứng dụng, đội dữ liệu, nhà cung cấp cloud hay đối tác.
3. **Ai vận hành lớp kết nối?** Kubernetes Service/DNS, CNI, CSI, Gateway, firewall, private link, VPN, proxy hay DNS công cộng.
4. **Ai chịu trách nhiệm chất lượng dịch vụ?** Ai theo dõi SLO, cấp quota, xoay credential, xử lý bảo trì và khôi phục.

Các khái niệm này có thể giao nhau. Ví dụ, một PostgreSQL chạy trong Pod là phụ thuộc nội bộ về vị trí nhưng do đội ứng dụng quản lý dữ liệu; một managed database bên ngoài cluster là phụ thuộc ngoài cluster nhưng có thể được đội nền tảng quản lý network path và identity integration.

| Nhóm phụ thuộc | Ví dụ | Trách nhiệm thường gặp |
|---|---|---|
| Dịch vụ nền tảng của cluster | DNS, CNI, kube-proxy hoặc data plane tương đương, CSI node plugin, ingress/gateway controller, metrics pipeline. | Đội nền tảng hoặc nhà cung cấp Kubernetes quản lý cài đặt, nâng cấp và sức khỏe nền tảng. |
| Tài nguyên Kubernetes dùng chung | Service, EndpointSlice, ConfigMap, Secret, PVC, StorageClass, NetworkPolicy, ServiceAccount. | Nền tảng cung cấp cơ chế và policy; đội ứng dụng khai báo cách workload sử dụng. |
| Dịch vụ do ứng dụng vận hành trong cluster | Database, cache, broker, search engine, internal API chạy bằng Deployment/StatefulSet/Operator. | Đội sở hữu ứng dụng hoặc đội dữ liệu quản lý cấu hình, dữ liệu, backup và phiên bản; nền tảng hỗ trợ scheduling/storage/network. |
| Hệ thống ngoài cluster | Managed database, object storage, SaaS, identity provider, payment API, SMTP, hệ thống tại data center. | Đội ứng dụng và chủ dịch vụ ngoài phối hợp; nền tảng quản lý đường kết nối, policy và một số tích hợp hạ tầng. |

Một thành phần được triển khai bằng Helm hoặc Operator không tự động trở thành “do Kubernetes quản lý”. Kubernetes điều khiển các object và controller đã được cài; trách nhiệm vận hành phần mềm, dữ liệu và hợp đồng dịch vụ vẫn thuộc owner được chỉ định.

## Phụ thuộc do nền tảng Kubernetes cung cấp

Nền tảng cluster cung cấp các khả năng mà nhiều workload cùng sử dụng. Nếu một thành phần nền tảng gặp lỗi, nhiều ứng dụng có thể bị ảnh hưởng đồng thời, kể cả khi từng Deployment vẫn có đủ replica.

### DNS và khám phá dịch vụ

CoreDNS hoặc DNS implementation tương đương cung cấp tên dịch vụ trong cluster. Với Service thông thường, ứng dụng có thể truy cập qua DNS dạng:

```text
<service>.<namespace>.svc.cluster.local
```

Ví dụ, một API trong namespace `production` có thể gọi `orders-db.data.svc.cluster.local` nếu Service tên `orders-db` nằm trong namespace `data` và cluster domain là `cluster.local`. DNS giúp ứng dụng dùng tên ổn định thay vì địa chỉ Pod có thể thay đổi.

DNS là phụ thuộc nền tảng; bản thân database được tìm thấy qua DNS vẫn có thể do đội khác quản lý. Cần phân biệt lỗi phân giải tên với lỗi kết nối TCP, TLS hoặc xác thực. Một truy vấn DNS thành công không chứng minh dịch vụ đích đang khỏe.

### Mạng Pod và Service

CNI cung cấp kết nối mạng cho Pod và thường tích hợp routing, policy hoặc encapsulation theo plugin. Service cung cấp địa chỉ logic và tập backend cho ứng dụng. Việc chuyển tiếp Service traffic có thể được thực hiện bởi kube-proxy hoặc data plane tương đương của nền tảng.

Khi ứng dụng không kết nối được một Service, nguyên nhân có thể nằm ở Pod network, Service selector, EndpointSlice, NetworkPolicy, routing hoặc ứng dụng đích. Không nên quy mọi lỗi kết nối cho “Service bị lỗi” trước khi kiểm tra từng lớp.

### Lưu trữ và volume

CSI driver, StorageClass, PersistentVolume và PersistentVolumeClaim cung cấp đường cấp phát, attach và mount volume. Nền tảng có thể quản lý CSI controller/node plugin và policy lưu trữ; nhà cung cấp storage quản lý backend; đội ứng dụng quản lý tính nhất quán dữ liệu và backup theo yêu cầu database.

PVC ở trạng thái `Bound` chưa bảo đảm Pod mount được volume. Lỗi có thể xuất hiện ở topology, attach limit, node plugin, filesystem hoặc quyền truy cập. Khi phụ thuộc là dữ liệu bền vững, cần xác định rõ ai chịu trách nhiệm snapshot, backup, restore và kiểm thử phục hồi.

### Ingress, Gateway và quan sát hệ thống

Ingress controller hoặc Gateway implementation cung cấp đường vào cluster. Metrics, log và tracing pipeline cung cấp khả năng quan sát dùng chung. Các thành phần này thường do đội nền tảng quản lý, nhưng route, dashboard, alert và cách ứng dụng phát telemetry thường do đội ứng dụng cấu hình.

Một lỗi Gateway có thể làm toàn bộ API không truy cập được từ bên ngoài dù Pod vẫn Ready. Một lỗi log collector có thể làm mất log nhưng không nhất thiết làm ứng dụng ngừng phục vụ. Cần phân loại mức độ critical của từng phụ thuộc thay vì coi mọi thành phần nền tảng có cùng ảnh hưởng.

## Hệ thống ngoài cluster

Hệ thống ngoài cluster thường có vòng đời và failure domain riêng. Ví dụ:

- Managed database hoặc database tại data center khác.
- Object storage, backup service và data warehouse.
- Message broker hoặc streaming platform được vận hành tập trung.
- Identity provider, OAuth/OIDC, LDAP hoặc dịch vụ cấp chứng thư.
- API thanh toán, vận chuyển, email, SMS và dịch vụ SaaS.
- DNS, proxy, firewall, VPN, private endpoint hoặc dịch vụ bảo mật bên ngoài.

Các hệ thống này không được Kubernetes tự động tạo lại khi Pod restart. Kubernetes có thể quản lý cấu hình kết nối và workload sử dụng chúng, nhưng việc khôi phục database, tăng quota SaaS, xoay API key hoặc xử lý sự cố của nhà cung cấp cần quy trình riêng.

Một phụ thuộc ngoài cluster thường có các thuộc tính cần ghi nhận:

- Endpoint và DNS name chính thức.
- Protocol, port, TLS mode và CA trust.
- Cơ chế danh tính, credential và quyền truy cập.
- Network path: public egress, NAT, proxy, VPN, peering hoặc private link.
- Quota, connection limit, rate limit và giới hạn payload.
- Availability zone/region, maintenance window và SLO của nhà cung cấp.
- Owner, kênh hỗ trợ, quy trình escalation và phương án degradation.

Không đưa endpoint, token hoặc credential nhạy cảm trực tiếp vào image. Endpoint có thể đặt trong ConfigMap hoặc cấu hình triển khai; credential nên được lấy từ Secret manager hoặc cơ chế workload identity phù hợp.

## Phụ thuộc nội bộ không đồng nghĩa với phụ thuộc do nền tảng sở hữu

Một database chạy trong cluster có thể được triển khai bằng StatefulSet và PVC, nhưng đội ứng dụng vẫn chịu trách nhiệm schema, replication, backup và nâng cấp. Ngược lại, một dịch vụ database ngoài cluster có thể được provision bởi đội nền tảng thông qua cloud account chung nhưng đội dữ liệu quản lý instance và dữ liệu.

Hãy tách ba lớp ownership:

| Lớp | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Runtime/platform | Ai duy trì cluster, DNS, CNI, CSI, ingress và policy? | Đội nền tảng hoặc nhà cung cấp Kubernetes. |
| Service/data | Ai quản lý phiên bản dịch vụ, dữ liệu, backup, quota và SLO? | Đội dữ liệu, đội ứng dụng hoặc owner của SaaS. |
| Integration/consumer | Ai cấu hình endpoint, credential, timeout, retry và cách ứng dụng xử lý lỗi? | Đội phát triển workload. |

Ma trận ownership cần có tên đội hoặc đầu mối cụ thể trong tài liệu vận hành của tổ chức. Nếu không xác định được owner, sự cố dễ bị chuyển qua lại giữa các nhóm trong khi dependency vẫn gián đoạn.

## Kết nối dịch vụ ngoài cluster từ Pod

Pod thường gọi dịch vụ ngoài cluster bằng hostname và port do nhà cung cấp công bố. Đường kết nối có thể đi qua DNS resolver, CNI, NetworkPolicy, node routing, NAT gateway, firewall, proxy hoặc private endpoint trước khi đến đích.

Ví dụ cấu hình ứng dụng:

```yaml
env:
  - name: PAYMENTS_API_BASE_URL
    value: "https://payments.example.net"
  - name: PAYMENTS_API_TOKEN
    valueFrom:
      secretKeyRef:
        name: payments-credentials
        key: token
```

URL là cấu hình không nhạy cảm; token được tham chiếu từ Secret. Trong môi trường thật, có thể lấy credential từ external secret manager hoặc workload identity để tránh lưu token dài hạn trong cluster.

NetworkPolicy có thể giới hạn egress nếu CNI hỗ trợ enforcement. Khi áp dụng default-deny egress, phải cho phép các đích cần thiết như DNS, database, identity provider, proxy hoặc API ngoài. Nếu chỉ cho phép TCP port nhưng bỏ qua DNS, Pod có thể không phân giải được hostname. Nếu DNS hoạt động nhưng firewall/NAT chặn đích, kết nối vẫn thất bại.

### Biểu diễn dịch vụ ngoài bằng Service và EndpointSlice

Một số ứng dụng muốn dùng tên Service nội bộ để gọi một endpoint nằm ngoài cluster. Có thể tạo Service không có selector và quản lý EndpointSlice tương ứng. Kubernetes không tự tìm backend bên ngoài; đội vận hành phải duy trì địa chỉ endpoint và cập nhật khi địa chỉ thay đổi.

Ví dụ minh họa:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: legacy-db
  namespace: production
spec:
  ports:
    - name: postgres
      port: 5432
      protocol: TCP
      targetPort: 5432
---
apiVersion: discovery.k8s.io/v1
kind: EndpointSlice
metadata:
  name: legacy-db-1
  namespace: production
  labels:
    kubernetes.io/service-name: legacy-db
    endpointslice.kubernetes.io/managed-by: platform-team
addressType: IPv4
ports:
  - name: postgres
    protocol: TCP
    port: 5432
endpoints:
  - addresses:
      - "10.20.30.40"
    conditions:
      ready: true
```

Địa chỉ `10.20.30.40` là ví dụ và phải được thay bằng IP có thể định tuyến từ Pod. Service không có selector không tự tạo EndpointSlice; EndpointSlice cần label `kubernetes.io/service-name` khớp tên Service và được cập nhật khi backend đổi địa chỉ. EndpointSlice ở đây chỉ mô tả endpoint; nó không kiểm tra database có nhận truy vấn thành công hay không.

Ứng dụng có thể gọi `legacy-db.production.svc.cluster.local:5432`. Đường routing thực tế vẫn cần cho phép kết nối đến IP đích. Cần tránh dùng IP tĩnh nếu nhà cung cấp có thể thay đổi địa chỉ; khi đó nên có controller hoặc quy trình cập nhật EndpointSlice tự động.

### ExternalName không phải proxy

Service `type: ExternalName` tạo một alias DNS dạng CNAME đến hostname bên ngoài:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: reports-db
  namespace: production
spec:
  type: ExternalName
  externalName: reports-db.vendor.example
```

Kubernetes DNS trả về alias đến hostname được chỉ định. Service này không tạo ClusterIP proxy, không tạo EndpointSlice backend và không kiểm tra sức khỏe endpoint. Client tự kết nối đến hostname đích sau khi phân giải DNS.

Một số ứng dụng có thể gặp vấn đề nếu dùng alias Service nhưng TLS certificate, SNI hoặc HTTP Host yêu cầu hostname chính thức của nhà cung cấp. Hãy kiểm tra hostname mà client sử dụng cho xác minh TLS và header ứng dụng. Nếu cần kiểm soát endpoint, port, health hoặc routing, cân nhắc Service không selector với EndpointSlice hoặc một proxy/gateway chuyên dụng.

## Phân tích đường đi của một request

Khi Pod gọi một API bên ngoài, đường đi logic có thể gồm:

```mermaid
flowchart LR
    A[Application container] --> B[DNS resolver]
    B --> C[Pod network / CNI]
    C --> D[NetworkPolicy / egress rule]
    D --> E[Node routing / NAT / proxy / private link]
    E --> F[Firewall hoặc provider edge]
    F --> G[External service]
    G --> H[Response và TLS validation]
    H --> A
```

Không phải cluster nào cũng có đủ mọi thành phần trong sơ đồ. Ví dụ, egress có thể đi thẳng qua NAT hoặc qua proxy; private endpoint có thể bỏ qua Internet công cộng. Hãy vẽ đường đi thực tế theo network architecture và xác định owner cho từng chặng.

Các lỗi có thể được phân biệt theo lớp:

| Lớp | Triệu chứng thường gặp | Kiểm tra |
|---|---|---|
| DNS | `NXDOMAIN`, timeout phân giải tên hoặc trả địa chỉ cũ. | DNS name, resolver, CoreDNS, upstream DNS và TTL. |
| Pod/CNI | Pod không kết nối được các đích mạng dù DNS đúng. | Pod IP, route, CNI health và node condition. |
| NetworkPolicy | Chỉ một namespace/Pod bị chặn egress. | Policy chọn Pod, namespace selector, egress rule và CNI enforcement. |
| Node egress/NAT/firewall | Kết nối timeout hoặc bị reset ở nhiều Pod cùng node/zone. | Route, NAT capacity, firewall rule, proxy và provider path. |
| TCP/service | `Connection refused`, timeout hoặc port không mở. | Host/port, listener, security group và backend health. |
| TLS | Handshake error, hostname mismatch hoặc CA unknown. | SNI, certificate SAN, CA bundle, expiry và clock. |
| Authentication/authorization | HTTP `401`/`403` hoặc database permission denied. | Credential source, token expiry, scope, role và audit. |
| Quota/application | HTTP `429`, `5xx`, latency tăng hoặc request bị từ chối. | Provider status, quota, rate limit, concurrency và payload. |

Một lỗi có thể đi qua nhiều lớp. Ví dụ `Connection timeout` có thể do egress policy, route, firewall, backend không phản hồi hoặc connection pool cạn. Cần kiểm tra từ gần Pod ra ngoài và đối chiếu log/metric ở phía dịch vụ đích.

## Đánh giá mức độ quan trọng của phụ thuộc

Không phải phụ thuộc nào cũng cần làm ứng dụng dừng hoạt động khi không truy cập được. Phân loại theo mức độ cần thiết giúp thiết kế startup, readiness, fallback và cảnh báo phù hợp.

| Mức độ | Đặc điểm | Ví dụ | Hành vi khi lỗi |
|---|---|---|---|
| Critical | Không thể thực hiện chức năng chính nếu thiếu. | Database chính của giao dịch, hệ thống xác thực bắt buộc. | Không nhận loại request phụ thuộc; báo lỗi rõ và phục hồi có kiểm soát. |
| Degraded/important | Một số chức năng giảm chất lượng nhưng chức năng cốt lõi còn hoạt động. | Search index, recommendation API, cache. | Dùng fallback hoặc chế độ giới hạn; theo dõi chất lượng suy giảm. |
| Optional | Không cần cho request cốt lõi. | Analytics, telemetry phụ, gửi thông báo không đồng bộ. | Queue/buffer hoặc bỏ qua theo chính sách; không làm liveness thất bại. |

Phân loại phải gắn với từng luồng nghiệp vụ. Một dịch vụ email có thể optional khi gửi hóa đơn trễ được, nhưng critical với luồng xác minh một lần nếu không có kênh thay thế. Không nên gắn nhãn toàn hệ thống một cách chung chung.

### Startup dependency và runtime dependency

Một ứng dụng có thể cần dependency ở giai đoạn khởi động nhưng không cần gọi nó trên mọi request. Ví dụ, ứng dụng đọc schema/config từ service registry lúc startup, sau đó phục vụ request từ cache cục bộ. Ngược lại, API có thể khởi động dù database chưa sẵn sàng nhưng chỉ nhận request sau khi kết nối được thiết lập.

Hãy xác định:

- Dependency nào bắt buộc để process khởi tạo cấu hình?
- Dependency nào chỉ cần khi xử lý một route hoặc job cụ thể?
- Có thể khởi động ở chế độ degraded khi dependency tạm mất không?
- Ứng dụng có thể reconnect và tự phục hồi mà không restart không?
- Khi dependency mất, nên fail closed, fail open, trả stale data hay đưa công việc vào queue?

Không đưa tất cả dependency vào liveness probe. Nếu một dịch vụ ngoài cluster bị gián đoạn, liveness của mọi Pod có thể đồng loạt thất bại và gây restart storm. Readiness có thể phản ánh việc ứng dụng không thể nhận một loại request, nhưng cần cân nhắc khả năng phục vụ các route không phụ thuộc hệ thống đang lỗi.

## Thiết kế timeout, retry và circuit breaker theo dependency

Mỗi dependency nên có timeout kết nối và timeout request phù hợp. Không dùng một timeout chung cho DNS, database query, API đồng bộ và thao tác object storage vì độ trễ và ngữ nghĩa khác nhau.

Các nguyên tắc cơ bản:

- Đặt connect timeout và request/read timeout hữu hạn.
- Chia sẻ deadline còn lại giữa các tầng gọi, tránh mỗi tầng chờ tối đa riêng.
- Chỉ retry lỗi có khả năng tạm thời; dùng exponential backoff, jitter và giới hạn số lần thử.
- Tôn trọng `Retry-After` hoặc quota policy của provider khi có.
- Dùng idempotency key hoặc deduplication cho thao tác có tác dụng phụ.
- Dùng circuit breaker để ngừng gọi dependency đang lỗi kéo dài.
- Giới hạn connection pool và concurrency để bảo vệ hệ thống đích.
- Phân biệt lỗi xác thực/cấu hình với lỗi tạm thời để không retry credential sai.

Nếu một external API trả `429`, tăng số Pod hoặc retry ngay có thể làm vượt quota nặng hơn. Khi đó cần giảm concurrency, tôn trọng rate limit và có thể queue công việc để xử lý sau. Nếu database ngoài cluster mất kết nối, API có thể tiếp tục chạy nhưng trả lỗi có kiểm soát cho route cần database; không nên restart mọi Pod chỉ vì kết nối bị mất.

## Quản lý cấu hình endpoint và credential

Endpoint và credential có vòng đời khác nhau:

- Endpoint/port/region thường là cấu hình, có thể đặt trong ConfigMap hoặc deployment values.
- Password, API token, private key và certificate private key là bí mật, cần Secret hoặc secret manager.
- CA bundle và hostname verification là một phần của trust configuration; phải có kế hoạch cập nhật và overlap khi xoay CA.
- Credential ngắn hạn có thể được cấp qua workload identity thay vì lưu key tĩnh.

Không ghi credential vào image, command line hoặc log. Không hardcode Pod IP hoặc IP backend nếu endpoint có thể thay đổi. Dùng DNS name ổn định hoặc cơ chế service discovery được owner công bố.

Khi endpoint hoặc credential được luân chuyển, cần xác định ứng dụng đọc cấu hình khi nào. Environment variable từ Secret thường chỉ được nạp lúc container start; cập nhật Secret không tự thay đổi environment của tiến trình đang chạy. Secret volume có thể được cập nhật theo cơ chế projection, nhưng ứng dụng phải đọc lại file để nhận giá trị mới. Cần rollout hoặc reload có kiểm soát và xác minh credential cũ đã bị thu hồi sau khi client chuyển sang giá trị mới.

## Quản lý phiên bản và thay đổi của phụ thuộc ngoài

External service có thể thay đổi endpoint, certificate, API version, schema, quota hoặc maintenance window mà không đi cùng lần phát hành ứng dụng. Cần quản lý hợp đồng phụ thuộc:

- Theo dõi thông báo bảo trì và thay đổi API của nhà cung cấp.
- Dùng versioned API và kiểm thử contract trước khi nâng cấp client.
- Kiểm tra backward compatibility của schema và event.
- Có thời gian overlap khi chuyển DNS, certificate hoặc credential.
- Không phụ thuộc vào IP tĩnh nếu provider công bố hostname ổn định.
- Có phương án fallback hoặc tắt feature nếu dịch vụ ngoài suy giảm.
- Ghi rõ người phê duyệt và đầu mối hỗ trợ của cả hai bên.

Với database managed, cần biết lịch bảo trì, failover behavior, DNS endpoint sau failover, giới hạn connection và cách restore. Với SaaS, cần theo dõi quota, rate limit, API deprecation và chính sách dữ liệu. Với hệ thống tại data center, cần theo dõi VPN/private link, firewall change và routing.

## Availability và failure domain

Một ứng dụng có thể chạy nhiều replica trong cluster nhưng vẫn phụ thuộc một endpoint ngoài duy nhất. Nếu endpoint đó nằm trong một region hoặc một failure domain, số replica API không làm tăng khả năng sẵn sàng của dependency.

Khi đánh giá availability, cần xem:

- Dependency có multi-zone hoặc multi-region không?
- Failover có đổi DNS/IP hay cần cập nhật endpoint?
- Client có reconnect sau failover và làm mới connection pool không?
- Dữ liệu có replication và consistency model nào?
- Có giới hạn connection hoặc quota dùng chung cho toàn cluster không?
- Khi mất kết nối, ứng dụng có thể tiếp tục phục vụ chức năng độc lập không?
- Có thể chuyển traffic sang provider hoặc region dự phòng không?

Nếu tất cả Pod gọi cùng một managed database, scale API từ 5 lên 50 replica có thể làm tăng tổng connection đến database. Cần tính connection budget toàn cluster, không chỉ giới hạn mỗi Pod. Tương tự, một NAT gateway hoặc proxy duy nhất có thể trở thành điểm nghẽn chung dù các node nằm ở nhiều zone.

## Bản đồ phụ thuộc và hợp đồng vận hành

Với mỗi workload quan trọng, nên duy trì bảng dependency tối thiểu:

| Trường | Nội dung cần ghi |
|---|---|
| Tên dependency | Tên dịch vụ hoặc capability mà ứng dụng sử dụng. |
| Vị trí | Namespace/Service, cluster khác, private network, region hoặc Internet. |
| Owner | Đội chịu trách nhiệm dịch vụ và đầu mối escalation. |
| Criticality | Critical, degraded hoặc optional theo luồng nghiệp vụ. |
| Endpoint/protocol | DNS name, port, protocol, TLS và API version. |
| Identity | ServiceAccount, workload identity, Secret reference hoặc cơ chế auth. |
| Network path | CNI, NetworkPolicy, proxy, NAT, VPN, firewall hoặc private link. |
| Capacity/quotas | Connection limit, request rate, storage, throughput và quota. |
| Reliability policy | Timeout, retry, deadline, circuit breaker, fallback. |
| Health/observability | Metric, log, trace, alert và health endpoint có liên quan. |
| Recovery | Backup/restore, failover, DR, RPO/RTO và quy trình liên hệ. |

Sơ đồ dependency nên thể hiện cả luồng đồng bộ và bất đồng bộ. Mũi tên đồng bộ giúp nhận diện chuỗi latency; queue/event giúp tách thời gian xử lý nhưng tạo thêm phụ thuộc về broker, retention, schema và consumer lag.

## Ví dụ: API trong cluster sử dụng database và dịch vụ thanh toán bên ngoài

Một hệ thống thương mại điện tử có thể gồm:

- `orders-api` chạy bằng Deployment trong namespace `production`.
- `orders-db` là StatefulSet trong namespace `data`, có PVC riêng và do đội dữ liệu vận hành.
- CoreDNS, CNI, CSI và Gateway do đội nền tảng vận hành.
- Payment API là dịch vụ SaaS ngoài cluster, truy cập qua egress gateway và TLS.
- Secret manager cấp token payment cho workload thông qua tích hợp đã được phê duyệt.

Luồng xử lý đơn hàng có thể là:

```mermaid
flowchart TD
    A[Client] --> B[Gateway / Ingress]
    B --> C[orders-api Deployment]
    C --> D[CoreDNS + Service discovery]
    D --> E[orders-db Service]
    E --> F[Database StatefulSet + PVC]
    C --> G[Workload identity / Secret]
    G --> H[Egress policy / NAT / proxy]
    H --> I[External payment API]
    C --> J[Message broker]
    J --> K[Notification worker]
```

Trong mô hình này, lỗi CoreDNS có thể ảnh hưởng cả database Service và hostname payment. Lỗi CNI hoặc egress gateway có thể làm payment API không truy cập được dù database nội bộ vẫn khỏe. Database có thể sẵn sàng nhưng hết connection; payment API có thể trả `429` do quota. Mỗi lỗi cần được chẩn đoán và xử lý ở lớp tương ứng.

Đội nền tảng chịu trách nhiệm cluster DNS, CNI, Gateway, egress và policy. Đội dữ liệu chịu trách nhiệm database, backup, replication và dung lượng. Đội ứng dụng chịu trách nhiệm query, connection pool, timeout, idempotency và cách xử lý payment failure. Nhà cung cấp payment chịu trách nhiệm availability và quota theo hợp đồng; đội ứng dụng cần đầu mối escalation và fallback nghiệp vụ.

## Chẩn đoán phụ thuộc theo từng lớp

Khi ứng dụng không kết nối được dependency, bắt đầu từ Pod và đi dần ra ngoài. Không xuất Secret hoặc toàn bộ environment khi thu thập bằng chứng.

```bash
# Xem Pod, node và trạng thái container
kubectl get pods -n production -o wide

# Xem event của Pod
kubectl describe pod <pod-name> -n production

# Xem Service và EndpointSlice của dependency nội bộ
kubectl get svc -n data
kubectl get endpointslices -n data

# Kiểm tra NetworkPolicy áp dụng trong namespace
kubectl get networkpolicy -n production

# Kiểm tra trạng thái DNS Pod nền tảng
kubectl get pods -n kube-system -l k8s-app=kube-dns

# Xem sự kiện gần đây
kubectl get events -n production --sort-by=.metadata.creationTimestamp
```

Label selector của CoreDNS có thể khác theo bản phân phối cluster; kiểm tra label thực tế trước khi dùng lệnh lọc. Để kiểm tra DNS/TCP/TLS từ Pod, dùng công cụ chẩn đoán được phê duyệt hoặc ephemeral container có giới hạn quyền. Không cài công cụ tùy tiện vào image production.

Một quy trình chẩn đoán thực tế:

1. Xác định dependency và luồng nghiệp vụ bị ảnh hưởng; kiểm tra lỗi xảy ra với mọi Pod hay chỉ một node/namespace.
2. Xác minh hostname và port cấu hình có đúng môi trường không.
3. Kiểm tra DNS resolution và TTL; phân biệt NXDOMAIN với timeout.
4. Kiểm tra Pod/Service/EndpointSlice nếu đích là dịch vụ Kubernetes.
5. Kiểm tra NetworkPolicy, CNI, route, egress gateway, NAT, firewall hoặc proxy theo đường đi.
6. Kiểm tra TCP handshake, TLS hostname/CA/expiry và đồng hồ hệ thống.
7. Kiểm tra credential, token expiry, role và quota.
8. Đối chiếu metric/log phía dependency, connection pool, latency và rate limit.
9. Áp dụng fallback hoặc giảm tải theo runbook; ghi nhận owner xử lý từng lớp.

`Connection refused` thường cho biết đích đã trả lời nhưng không có listener phù hợp hoặc port bị từ chối. Timeout có thể do packet bị drop, route, firewall hoặc backend không phản hồi. `401`/`403` thường liên quan danh tính/quyền; `429` liên quan quota/rate limit. Đây là dấu hiệu để thu hẹp phạm vi, không phải kết luận tuyệt đối.

## Runbook khi phụ thuộc ngoài cluster gián đoạn

Khi external service lỗi:

1. Xác định phạm vi: một Pod, một node, một zone, toàn cluster hay chỉ một dependency.
2. Kiểm tra status page/alert của nhà cung cấp và thông báo bảo trì.
3. Xác minh DNS, egress route, NAT/proxy, firewall và TLS từ môi trường bị ảnh hưởng.
4. Kiểm tra quota, rate limit, connection limit và credential expiry.
5. Giảm concurrency, áp dụng backoff+jitter, circuit breaker và load shedding theo chính sách.
6. Tắt chức năng optional hoặc dùng dữ liệu cache/stale nếu nghiệp vụ cho phép.
7. Queue công việc có thể xử lý sau; bảo đảm idempotency và retention đủ dài.
8. Không restart đồng loạt Pod nếu process còn có thể phục hồi và nguyên nhân là dependency chung.
9. Phối hợp owner của external service để xác nhận phục hồi và giới hạn tải khi reconnect.
10. Tăng lưu lượng trở lại theo từng đợt, kiểm tra backlog, giao dịch trùng/mất và SLO.

Nếu dependency là critical và không có fallback, cần truyền trạng thái suy giảm rõ ràng cho client, tránh trả thành công giả. Nếu dependency optional, ứng dụng có thể tiếp tục phần chức năng độc lập và ghi nhận công việc cần xử lý sau.

## Những sai lầm thường gặp

- Coi mọi dịch vụ trong cluster là do đội nền tảng sở hữu.
- Coi mọi endpoint ngoài cluster là không liên quan đến Kubernetes dù đường đi phụ thuộc DNS, CNI, NetworkPolicy hoặc egress gateway.
- Nghĩ rằng Service `ExternalName` proxy traffic hoặc kiểm tra health endpoint.
- Dùng IP Pod hoặc IP backend tĩnh thay cho tên dịch vụ ổn định khi địa chỉ có thể thay đổi.
- Cho rằng DNS thành công nghĩa là TCP/TLS và ứng dụng đích đã khỏe.
- Đưa mọi dependency vào liveness probe và tạo restart storm khi dịch vụ ngoài gián đoạn.
- Retry vô hạn hoặc tăng replica khi provider đang trả `429`/`503`.
- Chỉ giới hạn connection pool theo Pod mà không tính tổng connection toàn cluster.
- Không xác định owner, SLO, quota, maintenance window và đầu mối escalation.
- Cập nhật Secret/CA nhưng không kiểm tra ứng dụng đã nạp giá trị mới hay chưa.
- Không diễn tập failover, egress outage hoặc phục hồi dependency.

## Ghi nhớ

Phụ thuộc do nền tảng quản lý thường gồm DNS, CNI, Service routing, CSI, ingress/gateway và các capability dùng chung của cluster. Hệ thống ngoài cluster gồm managed database, object storage, SaaS, identity provider và API đối tác. Một dịch vụ chạy trong cluster vẫn có thể do đội ứng dụng hoặc đội dữ liệu sở hữu; một dịch vụ ngoài cluster vẫn có thể phụ thuộc mạnh vào network path do đội nền tảng quản lý.

Hãy ghi rõ vị trí, owner, criticality, endpoint, protocol, identity, network path, quota, SLO và recovery cho từng dependency. Khi chẩn đoán, đi theo đường DNS → Pod/CNI → policy/route/egress → TCP/TLS → authentication → quota/application. Thiết kế timeout, retry, circuit breaker và fallback theo từng dependency; không để một hệ thống ngoài bị lỗi kéo theo restart hoặc scale-up đồng loạt trong cluster.
