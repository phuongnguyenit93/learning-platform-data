# Tách mạng quản trị với truy cập artifact theo kiến trúc

> **Chương:** Mạng và TLS
> **Học phần:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS
> **Phạm vi:** Thiết kế network segmentation và TLS cho Sonatype Nexus Repository. Bài tập trung vào tách management plane khỏi artifact access plane, luồng ingress/egress, reverse proxy, firewall rules, DNS/certificate, Docker routing và kiểm thử vận hành.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:
1. Phân biệt mạng quản trị, mạng truy cập artifact, mạng outbound và mạng dữ liệu/storage.
2. Vẽ luồng north-south và east-west cho Nexus self-hosted.
3. Thiết kế ACL/firewall theo nguồn, đích, port, protocol và mục đích.
4. Đặt reverse proxy/load balancer ở đúng trust boundary và cấu hình TLS an toàn.
5. Quản lý certificate inbound và trust certificate outbound của Nexus.
6. Bảo vệ UI/REST API, registry endpoints và đường truy cập của CI/developer.
7. Xử lý Docker connector hoặc path-based routing phù hợp topology.
8. Kiểm thử kết nối, TLS, routing, proxy cache và khả năng audit sau khi phân vùng mạng.

**Nguyên tắc:** traffic quản trị có quyền thay đổi cấu hình và access control; traffic artifact chủ yếu phục vụ browse/read/publish theo policy. Hai loại traffic có thể đi qua cùng cụm Nexus nhưng cần được kiểm soát riêng bằng subnet, hostname, listener, reverse proxy, ACL và identity.

## 2. Vì sao cần tách management plane và artifact access plane?

Nexus Repository thường phục vụ nhiều nhóm người dùng: developer, CI runner, deployment system, repository administrator, security team và upstream registries. Nếu mọi client đều truy cập cùng một endpoint và cùng một vùng mạng, rủi ro tăng lên:

- Developer hoặc runner có thể tiếp cận UI/API quản trị dù chỉ cần tải package;
- Một lỗ hổng trên client-facing endpoint có thể mở đường tới management services;
- Firewall rule rộng khiến reverse proxy/Nexus/database/storage bị truy cập từ nhiều subnet không cần thiết;
- Admin credential và publish credential dễ bị sử dụng trên workload ít tin cậy;
- Khó phân biệt traffic download/upload với thay đổi role, repository, proxy hay cleanup;
- Điều tra sự cố khó xác định client nào đã thay đổi cấu hình hay chỉ tải artifact.

Tách mạng không tự thay thế authorization. ACL giới hạn đường truyền; Nexus role/privilege giới hạn hành động sau khi request đến ứng dụng. Cần cả hai lớp.

### 2.1. Bốn vùng mạng thường gặp

| Vùng | Thành phần | Mục tiêu |
| --- | --- | --- |
| **Management** | Admin workstation, bastion, privileged access workstation, management proxy | Truy cập UI, REST API quản trị, SSH/console vận hành theo policy |
| **Artifact access** | Developer network, CI runners, deployment nodes, consumers | Truy cập repository endpoints để resolve, upload hoặc pull theo role |
| **Service/egress** | Nexus outbound, proxy gateway, DNS, NTP, LDAP/SSO, SMTP, IQ Server | Kết nối dịch vụ nền và upstream cần thiết |
| **Data/storage** | Blob store, database, shared storage, backup target | Lưu artifact và dữ liệu trạng thái, giới hạn truy cập theo topology |

Đây là cách phân vùng logic. Có thể triển khai bằng VLAN/subnet, security groups, Kubernetes network policy, firewall zone hoặc private endpoint tùy môi trường.

### 2.2. Management plane không đồng nghĩa chỉ UI

Management plane có thể gồm:

- Web UI và REST API dùng để tạo/sửa repository, role, privilege, realm và configuration;
- Administrative endpoints của reverse proxy hoặc load balancer;
- SSH/console tới host/container khi vận hành cho phép;
- Backup/restore control plane;
- Monitoring/logging interfaces có dữ liệu nhạy cảm.

Không phải mọi REST API đều là admin API: package clients cũng sử dụng HTTP endpoints của repository. Không thể chặn toàn bộ REST path mà không làm hỏng Maven/npm/Docker. Phải nhận diện API operations theo authentication/authorization, hostname hoặc ingress route phù hợp.

## 3. Kiến trúc tham chiếu

### 3.1. Phân vùng network tổng thể

```mermaid
flowchart TB
    subgraph ADMIN[Management zone]
        ADM[Admin workstation / Bastion]
        MGMT[Management ingress / VPN]
    end
    subgraph CLIENTS[Artifact access zone]
        DEV[Developer clients]
        CI[CI runners]
        CD[Deployment nodes]
        ART[Artifact ingress / reverse proxy]
    end
    subgraph SERVICES[Service and egress zone]
        NX[Nexus Repository]
        IQ[IQ Server / security integrations]
        DNS[DNS / NTP / identity / SMTP]
        EPROXY[Outbound proxy / egress gateway]
        UP[Upstream package registries]
    end
    subgraph DATA[Data zone]
        DB[(Nexus database)]
        BLOB[(Blob store)]
        BK[(Backup target)]
    end
    ADM --> MGMT --> NX
    DEV --> ART --> NX
    CI --> ART
    CD --> ART
    NX --> IQ
    NX --> DNS
    NX --> EPROXY --> UP
    NX --> DB
    NX --> BLOB
    DB --> BK
    BLOB --> BK
```

Sơ đồ thể hiện trust zones, không khẳng định mọi deployment có database riêng hoặc cùng đường backup. Với embedded database, HA, cloud object storage và Kubernetes, các luồng data thay đổi theo kiến trúc thực tế.

### 3.2. Tách hostname và ingress

Một triển khai có thể dùng hai hostname:

```text
Management:
https://nexus-admin.example.internal

Artifact access:
https://repo.example.internal
```

Management ingress chỉ nhận nguồn từ VPN/bastion/management subnet. Artifact ingress nhận developer/CI/deploy subnets và route các repository endpoints được phép. Cả hai có thể forward tới cùng Nexus service nhưng áp dụng ACL, logging, authentication và policy khác nhau.

Nếu không thể tách hostname, có thể dùng cùng hostname nhưng giới hạn management route ở network layer hoặc reverse proxy policy. Cần đặc biệt cẩn trọng vì package clients và REST API có thể dùng chung context path.

### 3.3. Một Nexus instance hay nhiều instance?

Tách ingress giúp giảm bề mặt truy cập nhưng không tạo isolation hoàn toàn giữa workload. Cân nhắc instance riêng khi:

- Mức độ nhạy cảm hoặc trust boundary giữa business units khác nhau;
- Một nhóm cần policy, maintenance window hoặc availability khác;
- Workload bên ngoài cần upload nhưng không nên tiếp cận kho phát hành nội bộ;
- Phải cô lập impact của plugin, format, storage hoặc administrator;
- Yêu cầu compliance yêu cầu data plane riêng.

Đổi lại, nhiều instance làm tăng chi phí license/vận hành, backup, upgrade, monitoring và replication. Quyết định dựa trên threat model và owner, không chỉ số subnet.

## 4. Luồng mạng cần phân biệt

### 4.1. Inbound: client tới Nexus

| Nguồn | Đích | Port/protocol minh họa | Mục đích |
| --- | --- | --- | --- |
| Admin subnet/VPN | Management ingress | TCP 443 HTTPS | UI và REST API quản trị |
| Developer subnet | Artifact ingress | TCP 443 HTTPS | Download dependency |
| CI runner subnet | Artifact ingress | TCP 443 HTTPS | Resolve dependency và publish được cấp |
| Deployment subnet | Artifact ingress | TCP 443 HTTPS | Pull artifact/image |
| Reverse proxy | Nexus application listener | TCP 8081 HTTP nội bộ hoặc HTTPS theo thiết kế | Forward request vào ứng dụng |
| Monitoring subnet | Metrics/health endpoint được duyệt | Port theo cấu hình | Health/monitoring |

Port 443 và 8081 chỉ là ví dụ. Dùng port thực tế từ load balancer, reverse proxy và application configuration. Không mở 8081 trực tiếp tới mọi client nếu kiến trúc yêu cầu ingress kiểm soát.

### 4.2. Outbound: Nexus tới upstream và dịch vụ nền

| Nguồn | Đích | Port/protocol thường gặp | Mục đích |
| --- | --- | --- | --- |
| Nexus | Upstream package registry | TCP 443 HTTPS | Proxy repository fetch |
| Nexus | Corporate outbound proxy | Port proxy được cấu hình | Egress tập trung |
| Nexus | DNS resolver | UDP/TCP 53 hoặc DNS service tương ứng | Resolve hostname |
| Nexus | NTP | UDP 123 hoặc time service được cấp | Đồng bộ thời gian |
| Nexus | LDAP/LDAPS/SSO integration | Theo identity provider | Xác thực tích hợp |
| Nexus | IQ Server | HTTPS endpoint được cấu hình | Lifecycle/Firewall integration nếu có |
| Nexus | SMTP relay | Port được cấu hình, TLS theo policy | Email notification/reset nếu dùng |
| Nexus | Object storage/backup endpoint | HTTPS/API hoặc protocol của storage | Blob/backup theo deployment |

Chỉ cho phép destination thực sự cần. Nếu egress đi qua corporate proxy, cấu hình Nexus outbound proxy và trust chain phù hợp; không cho Nexus truy cập Internet tùy ý để tránh bỏ qua kiểm soát egress.

### 4.3. East-west: dịch vụ nội bộ

Trong HA hoặc deployment phân tán, có thể có traffic giữa Nexus nodes, database, shared storage, load balancer, monitoring và backup. Dùng port/protocol được tài liệu kiến trúc của đúng topology chỉ định. Không mở toàn bộ subnet data cho developer/CI.

## 5. Thiết kế ACL và firewall rules

### 5.1. Nguyên tắc

1. Default deny giữa các zone.
2. Allow theo source, destination, port, protocol và business purpose.
3. Không dùng `any-any` cho Nexus hoặc blob/database.
4. Admin ingress chỉ nhận từ management zone hoặc ZTNA/VPN được phê duyệt.
5. Artifact ingress không đồng nghĩa mọi user có quyền publish; authorization vẫn do Nexus xử lý.
6. Nexus egress chỉ tới upstream/proxy/service đã duyệt.
7. Ghi owner và ngày review cho từng rule.
8. Có logging ở các deny quan trọng và giám sát thay đổi firewall.

### 5.2. Ma trận rule tham khảo

| Rule | Source | Destination | Service | Action |
| --- | --- | --- | --- | --- |
| NET-001 | Admin subnet | Management ingress | TCP/443 | Allow |
| NET-002 | Developer subnet | Artifact ingress | TCP/443 | Allow |
| NET-003 | CI subnet | Artifact ingress | TCP/443 | Allow |
| NET-004 | Deployment subnet | Artifact ingress | TCP/443 | Allow |
| NET-005 | Artifact ingress | Nexus app subnet | TCP/8081 hoặc listener được cấu hình | Allow |
| NET-006 | Nexus subnet | Corporate outbound proxy | Proxy port được cấp | Allow |
| NET-007 | Nexus subnet | DNS/NTP/Identity/IQ services | Port/service cụ thể | Allow |
| NET-008 | Developer/CI subnet | Nexus host direct listener | TCP/8081 | Deny nếu ingress là đường bắt buộc |
| NET-009 | Internet/untrusted subnet | Management ingress | TCP/443 | Deny |
| NET-010 | Client subnets | Database/blob backend | Data ports | Deny |

Đây là template. Điều chỉnh theo reverse proxy đặt cùng host hay riêng, Kubernetes ingress, HA, storage và cách quản lý identity. Rule NET-008 không áp dụng nếu client được thiết kế truy cập trực tiếp listener; khi đó cần giới hạn chính xác theo subnet và mục đích.

### 5.3. Network policy cho Kubernetes

Nếu Nexus chạy trong Kubernetes:

- Ingress controller chỉ route hostname/path được công bố;
- NetworkPolicy giới hạn pod ingress từ ingress controller/management components;
- Pod Nexus chỉ egress tới DNS, upstream proxy, IQ, identity, storage và monitoring cần thiết;
- Database/object storage dùng private endpoint và security group riêng;
- Không expose NodePort/LoadBalancer service công khai nếu không cần;
- RBAC Kubernetes tách khỏi Nexus user/role; cả hai lớp đều cần least privilege.

NetworkPolicy chỉ có hiệu lực khi CNI triển khai hỗ trợ semantics tương ứng. Xác nhận policy thực sự được enforce, không chỉ apply thành công.

## 6. Reverse proxy và TLS termination

Sonatype khuyến nghị phổ biến đặt reverse proxy trước Nexus để xử lý HTTPS, certificate và bảo vệ application server. Reverse proxy có thể ở DMZ hoặc ingress zone, còn Nexus listener chỉ nhận traffic nội bộ.

### 6.1. TLS termination

Luồng phổ biến:

```text
Client -- HTTPS/TLS --> Reverse proxy -- HTTP nội bộ --> Nexus
```

Ưu điểm: tập trung certificate lifecycle, giảm cấu hình keystore trên Nexus và cho phép policy ingress/WAF/rate limit. Giới hạn: nếu network giữa proxy và Nexus không đáng tin, HTTP nội bộ có thể làm lộ nội dung/credential.

Trong môi trường nhạy cảm, dùng re-encryption:

```text
Client -- HTTPS --> Reverse proxy -- HTTPS/mTLS --> Nexus
```

Chọn TLS termination hay re-encryption dựa trên trust zone, compliance, khả năng quản lý certificate và topology. HTTPS ngoài biên không tự bảo vệ hop nội bộ nếu hop đó là HTTP.

### 6.2. Reverse proxy responsibilities

Reverse proxy/ingress thường cần:

- Terminate TLS với certificate có SAN phù hợp hostname client;
- Chuyển tiếp Host/forwarded headers đúng và giữ context path;
- Cho phép request body và response lớn cho package/image layers;
- Cấu hình timeout phù hợp upload/download dài;
- Hỗ trợ HTTP methods cần thiết cho package clients;
- Không rewrite path gây sai repository endpoint;
- Không cache private artifact ở edge ngoài policy;
- Ghi request ID, status, upstream time và source identity/IP;
- Giới hạn admin hostname/path theo management zone;
- Chuyển tiếp auth headers/cookies một cách có kiểm soát.

Không bật caching tại reverse proxy cho mọi URL chỉ để tăng tốc. Package metadata, token responses và private content có semantics/cache-control khác nhau.

### 6.3. Forwarded headers

Khi Nexus chạy sau reverse proxy, forwarded headers giúp ứng dụng nhận diện scheme/host/client origin ở phía ngoài. Sonatype lưu ý cần giữ khả năng **HTTP Forwarded Headers** được bật khi Nexus đứng sau reverse proxy; nếu tắt, Nexus không dùng forwarded headers do proxy đặt để xác định request origin.

Chỉ tin forwarded headers từ proxy đáng tin. Proxy phải ghi đè giá trị từ client bên ngoài thay vì nối thêm một header giả mạo. Không cho client truy cập trực tiếp Nexus listener để bypass trusted proxy nếu ứng dụng dựa vào forwarded identity/origin.

### 6.4. Base URL và context path

Nếu proxy expose Nexus dưới một path khác, ví dụ `/nexus`, cần cấu hình context path và base URL/capability tương ứng theo hướng dẫn version. Mismatch có thể gây redirect sai, link email sai, callback auth sai hoặc client gọi repository URL không đúng.

Kiểm tra:

- URL UI sau login/redirect;
- Repository URLs được copy từ giao diện;
- REST API links và pagination;
- Docker registry host/path;
- Callback/SSO host headers nếu sử dụng;
- Email/reset links nếu bật SMTP.

## 7. TLS certificate và trust store

### 7.1. Inbound TLS certificate

Certificate dùng cho client-facing hostname cần:

- SAN chứa đúng hostname; không dựa vào Common Name cũ;
- Chain tới CA mà client/runner tin cậy;
- Còn hạn và key usage phù hợp;
- Private key được bảo vệ tại proxy hoặc Nexus;
- Rotation có kế hoạch overlap để không làm hỏng CI/dev clients;
- Monitoring cảnh báo expiry.

Certificate wildcard chỉ phù hợp khi phạm vi hostname và policy cho phép. Không dùng một wildcard rộng cho management và artifact hostnames nếu hai zone có trust boundary khác nhau mà không đánh giá rủi ro.

### 7.2. Outbound TLS: Nexus tin upstream

Nexus là TLS client khi kết nối proxy repository tới remote HTTPS. Nếu upstream sử dụng CA công cộng, JVM/runtime thường có CA tương ứng; với internal CA hoặc TLS-inspecting proxy, administrator có thể cần thêm certificate vào Nexus trust store theo hướng dẫn sản phẩm.

Nexus Repository cung cấp giao diện quản lý trust certificate cho outbound connections trong Settings → SSL Certificates. Với proxy repository HTTPS, tùy cấu hình có thể bật Nexus Repository Truststore và quản lý certificate remote tại đó.

Không sửa cacerts của JVM hoặc tắt hostname/certificate verification theo cách tùy tiện. Trust store phải chứa CA/certificate được xác minh, không phải certificate do một kết nối bất kỳ trả về mà không kiểm tra.

### 7.3. TLS inspection proxy

Nếu doanh nghiệp giải mã TLS outbound tại proxy, Nexus cần:

1. Kết nối tới đúng corporate proxy.
2. Tin CA ký certificate do TLS inspection proxy phát hành.
3. Kiểm tra hostname/chain theo đúng TLS inspection architecture.
4. Ghi nhận policy về dữ liệu được phép inspect.
5. Test remote repositories sau thay đổi certificate.

Nếu thiếu CA, Nexus có thể gặp SSLException hoặc proxy repository không fetch được. Không khắc phục bằng cách bỏ kiểm tra TLS.

### 7.4. Inbound TLS trực tiếp trên Nexus

Nexus có thể được cấu hình phục vụ HTTPS trực tiếp, nhưng việc này cần tuân theo hướng dẫn runtime/SSL của release. Sonatype ghi nhận Nexus Repository 3.81 trở lên dùng Jetty 12; thay đổi này có thể yêu cầu điều chỉnh cấu hình ở instance phục vụ HTTPS trực tiếp. Vì vậy, trước upgrade hãy kiểm tra cấu hình SSL hiện tại và release notes thay vì chỉ sao chép cấu hình Jetty cũ.

## 8. Docker registry routing và port connectors

Docker registry có yêu cầu endpoint đặc thù. Một Nexus instance có thể phục vụ nhiều Docker repositories; cách định tuyến cần nhất quán với reverse proxy và client.

### 8.1. Hai mô hình chính

| Mô hình | Cách định tuyến | Điểm cần cân nhắc |
| --- | --- | --- |
| Port connectors | Mỗi Docker repository dùng port connector riêng | Dễ ánh xạ nhưng tăng listener/port/firewall rules |
| Reverse proxy routing | Proxy ánh xạ port/subdomain/path tới repository path | Giảm connector nhưng routing nằm ở proxy, cần quản trị và debug rõ |

Sonatype khuyến nghị giới hạn số port connectors, tài liệu hiện hành đề xuất dưới 20 connector/repository cho instance để tránh overhead. Với Docker path-based routing, tính năng được giới thiệu từ Nexus Repository 3.83.0; chỉ dùng khi version/deployment hỗ trợ.

### 8.2. Port connector

Ví dụ minh họa:

```text
https://nexus.example.internal:18443  -> docker-hosted
https://nexus.example.internal:18444  -> docker-proxy
https://nexus.example.internal:18445  -> docker-group
```

Port phải được cấu hình riêng trên repository và không được dùng bởi process/repository khác. Network/firewall phải route port đó tới Nexus. Port connector không được hỗ trợ cho Nexus Repository Cloud theo tài liệu Docker hiện hành.

### 8.3. Reverse proxy path/subdomain

Ví dụ subdomain mapping:

```text
https://docker-push.example.internal
  -> http://nexus.internal:8081/repository/docker-hosted

https://docker-pull.example.internal
  -> http://nexus.internal:8081/repository/docker-group
```

Ví dụ path-based routing có thể đưa repository name vào Docker image path theo quy tắc feature của version. Không tự ghép path Maven `/repository/<name>/` vào mọi image reference; dùng đúng hướng dẫn Sonatype cho phương thức Docker routing đã chọn.

Chỉ dùng một routing method theo giới hạn sản phẩm tại một thời điểm; không trộn port connectors với reverse proxy routing cho cùng setup nếu tài liệu không cho phép. Cần test login, token challenge, manifest, blob upload/download và image path.

### 8.4. Docker TLS và Bearer token

Docker client phải tin certificate của hostname registry. Nếu reverse proxy làm TLS termination, nó phải forward auth/token requests và headers cần thiết chính xác. Hostname dùng cho registry và token realm cần nhất quán; proxy rewrite sai có thể khiến login hoạt động nhưng push/pull thất bại.

## 9. DNS, naming và certificate lifecycle

### 9.1. DNS separation

Dùng hostname riêng cho management và artifact access nếu kiến trúc cho phép. DNS nội bộ có thể trả địa chỉ private; split-horizon DNS chỉ áp dụng khi có owner và test để tránh client nhận địa chỉ khác nhau không mong muốn.

Ví dụ:

```text
nexus-admin.example.internal -> management ingress private IP
repo.example.internal        -> artifact ingress private IP
```

Không đặt hostname admin vào public DNS nếu không có lý do và kiểm soát tương ứng. Nếu CI runner ở cloud/VPC khác, cấp private connectivity hoặc endpoint được kiểm soát thay vì mở cổng Nexus tới Internet tùy ý.

### 9.2. Certificate inventory

Quản lý một inventory có:

- Hostname/SAN;
- Certificate issuer và serial/fingerprint;
- Vị trí terminate TLS;
- Owner/private-key location;
- Not-before/not-after;
- Client trust dependencies;
- Renewal automation;
- Rollback certificate và change record.

### 9.3. Gia hạn không gián đoạn

1. Tạo certificate mới trước expiry.
2. Xác nhận SAN, chain và key pair.
3. Cài trên staging/reverse proxy dự phòng.
4. Test từ developer/CI/deploy networks.
5. Deploy certificate theo rolling/reload procedure.
6. Theo dõi TLS handshake, 4xx/5xx và client failures.
7. Gỡ certificate cũ sau thời gian overlap và khi không còn client phụ thuộc.

Tránh đổi CA gốc đột ngột nếu runner/JVM/container images chưa được cập nhật trust store.

## 10. Outbound proxy và remote repository

Nexus proxy repositories cần truy cập upstream. Cấu hình outbound proxy tập trung giúp kiểm soát egress, logging và allowlist domains.

### 10.1. Cấu hình outbound

Trong Nexus, HTTP/HTTPS proxy settings được cấu hình ở phần Settings → HTTP (tên UI có thể khác theo release). Các setting có thể gồm proxy host/port, authentication và bypass list. Proxy host là hostname/IP theo field được chỉ định, không phải một URL đầy đủ nếu UI yêu cầu host.

Chỉ cho phép upstream cần thiết, ví dụ Maven Central, npm registry hoặc registry/container source được sử dụng. Danh sách domain phải theo package ecosystem, redirect/CDN và quy trình chứng thư của upstream.

### 10.2. Proxy repository TLS trust

Nếu outbound request nhận SSLException:

1. Xác nhận Nexus resolve đúng host/port upstream.
2. Kiểm tra proxy/firewall có TLS inspection không.
3. Kiểm tra certificate chain và hostname.
4. Kiểm tra trust store của Nexus.
5. Thử lại remote fetch bằng một package chưa cache.

Package đã cache có thể tiếp tục được serve khi upstream down; điều này không chứng minh outbound TLS đang hoạt động.

### 10.3. Proxy auto-blocking

Nexus proxy repository có thể có blocked/auto-blocking behavior. Khi remote unavailable và auto-block enabled, proxy có thể tự block outbound request; nội dung đã có trong local cache vẫn được serve. Điều tra cần phân biệt:

- Artifact đã cache: có thể trả thành công;
- Artifact chưa cache: cần truy cập upstream, có thể thất bại;
- Proxy bị blocked: Nexus không thử remote cho tới khi điều kiện unblock được xử lý.

Không thay DNS/proxy/remote URL trong production chỉ để bypass outage mà không có change record.

## 11. Security controls tại ingress

Reverse proxy/WAF có thể cung cấp:

- IP allowlist cho management ingress;
- Rate limiting cho login/API endpoints phù hợp;
- Request size/timeouts đủ cho package/layer lớn;
- Chặn protocol/method không cần thiết nếu đã kiểm tra client compatibility;
- TLS policy và certificate renewal;
- Access log với request ID và upstream timing;
- Header normalization và trusted proxy chain;
- Thông báo/alert khi có admin request từ subnet lạ.

Không chặn OPTIONS/PUT/POST/PATCH/DELETE toàn cục mà không kiểm tra package format và REST API cần method nào. Một số client cần PUT/POST để publish; quản trị viên cần API method để thay đổi cấu hình. ACL cần dựa trên route/identity/scope, không chỉ method.

### 11.1. Management ingress policy

Management ingress nên:

1. Chỉ cho phép VPN/ZTNA/bastion hoặc admin subnet được duyệt.
2. Yêu cầu authentication mạnh và MFA ở identity layer nếu hỗ trợ.
3. Không cache UI/API response có dữ liệu nhạy cảm.
4. Log actor/source/request ID.
5. Không expose health/debug/admin endpoint ra artifact ingress nếu không cần.
6. Có timeout/session policy phù hợp admin operations.

### 11.2. Artifact ingress policy

Artifact ingress nên:

1. Cho phép đúng developer/CI/deploy networks.
2. Chỉ expose repository paths/endpoints cần thiết.
3. Dựa vào Nexus authorization cho từng identity.
4. Hỗ trợ upload/download lớn và streaming.
5. Không cache private packages ngoài policy.
6. Log request và status mà không ghi credential.

## 12. Bài thực hành: thiết kế segmentation và TLS

### Điều kiện lab

- Một Nexus Repository self-hosted trong subnet private;
- Có thể cấu hình reverse proxy hoặc ingress riêng;
- Một management client, một developer client và một CI runner test;
- DNS nội bộ và CA/certificate lab;
- Một hosted/proxy/group repository đại diện;
- Firewall/security-group lab hoặc môi trường staging được duyệt.

Không áp dụng thay đổi firewall/TLS cho production trong bài thực hành nếu chưa có change approval.

### Bước A — Vẽ topology hiện tại

Ghi các zone/subnet, ingress hostname, listener, data services, upstream proxy và management endpoints. Đánh dấu client nào cần read, publish, admin hoặc outbound.

### Bước B — Thiết kế ingress riêng

Đề xuất:

```text
Management zone -> nexus-admin.example.internal:443
Artifact zone   -> repo.example.internal:443
Reverse proxy   -> Nexus app listener:8081 (private)
Nexus egress    -> corporate-proxy:3128
```

Các port/hostname là ví dụ; xác nhận đúng topology của lab.

### Bước C — Thiết lập TLS

1. Cài certificate có SAN cho hostname management và artifact.
2. Cấu hình reverse proxy terminate TLS.
3. Forward Host/forwarded headers chính xác.
4. Nếu threat model yêu cầu, bật HTTPS/mTLS trên hop proxy→Nexus.
5. Kiểm tra trust chain từ admin, developer và CI clients.

### Bước D — Viết firewall matrix

Điền nguồn/đích/port/protocol/action/owner. Thêm explicit deny từ Internet vào management và từ client subnet tới database/blob ports. Chỉ mở Nexus egress tới outbound proxy, DNS, NTP, IQ/identity và storage cần thiết.

### Bước E — Kiểm tra luồng

| Test | Nguồn | Kết quả mong đợi |
| --- | --- | --- |
| Admin UI qua management hostname | Admin subnet | Thành công |
| Admin UI từ developer subnet | Developer subnet | Bị chặn theo design |
| Dependency download | Developer subnet | Thành công qua artifact ingress |
| Publish test package | CI publisher | Thành công vào hosted được cấp |
| Publish từ consumer | Consumer | Bị Nexus từ chối |
| Nexus fetch uncached dependency | Nexus egress | Thành công qua corporate proxy |
| Client truy cập DB/blob trực tiếp | Client subnet | Bị chặn |
| HTTPS với certificate sai hostname | Test client | TLS verification fail |

### Bước F — Xác minh TLS và HTTP headers

Ví dụ kiểm tra certificate:

```bash
openssl s_client -connect repo.example.internal:443 -servername repo.example.internal -showcerts
```

Ví dụ kiểm tra endpoint:

```bash
curl -I https://repo.example.internal/
curl -I https://repo.example.internal/repository/maven-public/
```

Phản hồi 401/403 có thể bình thường tùy endpoint/auth. Không dùng `curl -k` trong test nghiệm thu TLS; mục đích là kiểm tra client có xác minh chain/hostname.

### Bước G — Kiểm tra Docker routing nếu dùng

Thử login/pull/push bằng endpoint Docker đã cấu hình. Xác nhận `/v2/`, token challenge, manifest và blob upload/download. Ghi rõ đang dùng port connector hay reverse proxy path/subdomain routing.

### Phiếu nghiệm thu

| Hạng mục | Trạng thái | Evidence |
| --- | --- | --- |
| Management network tách khỏi client network | PASS/FAIL | Firewall rule/diagram |
| Artifact ingress chỉ expose endpoint cần thiết | PASS/FAIL | Proxy route/config |
| Nexus listener không bị client bypass | PASS/FAIL | Network test |
| TLS certificate/SAN/chain hợp lệ | PASS/FAIL | openssl/client output |
| Forwarded headers trusted | PASS/FAIL | Proxy/Nexus logs |
| Nexus egress qua allowlist/proxy | PASS/FAIL | Egress logs |
| Upstream TLS trust hoạt động | PASS/FAIL | Fetch package chưa cache |
| Docker routing đúng nếu áp dụng | PASS/FAIL | Docker client results |
| Data services không truy cập từ client | PASS/FAIL | Network deny test |
| Audit/monitoring ghi nhận request | PASS/FAIL | Log reference |

**Tiêu chí đạt:** management chỉ truy cập từ zone được duyệt; developer/CI chỉ vào artifact endpoints cần thiết; Nexus egress chỉ tới dependency/services được phép; TLS được xác minh trên từng hop theo trust model.

## 13. Xử lý sự cố mạng và TLS

| Triệu chứng | Nguyên nhân có thể | Cách điều tra |
| --- | --- | --- |
| UI trả redirect sai host hoặc HTTP | Forwarded headers/base URL/context path sai | Kiểm tra Host, X-Forwarded-Proto/Host và Base URL |
| Client báo unknown CA | Client trust store thiếu CA | Cài CA đúng chain vào runner/host |
| Nexus proxy SSLException | Outbound CA/proxy/TLS inspection | Kiểm tra Settings → SSL Certificates và outbound proxy |
| 502/504 từ reverse proxy | Nexus upstream down, timeout hoặc upload/download lớn | Proxy logs, Nexus health, timeout/body limits |
| 413 khi publish | Request body limit thấp | Tăng limit theo policy và test upload lớn |
| Docker login được nhưng pull fail | Token path/forwarded headers/routing sai | Kiểm tra `/v2/`, challenge, hostname và connector |
| Docker port connector không nghe | Port collision/firewall hoặc cấu hình chưa áp dụng | Kiểm tra listener và repository connector |
| Dependency cached tải được nhưng dependency mới fail | Egress/proxy/upstream lỗi | Test package chưa cache và kiểm tra proxy blocked |
| DNS trả IP khác giữa subnet | Split-horizon/stale record | So DNS answers, TTL và resolver |
| CI lỗi nhưng developer chạy được | ACL, DNS, CA hoặc identity khác nhau | Test từ runner subnet và đúng CA/credential |
| Client timeout khi tải artifact lớn | Idle timeout/buffering/streaming | Kiểm tra proxy/LB timeouts và backend |
| Admin UI bị chặn từ bastion | ACL hoặc route nhầm ingress | Kiểm tra source zone, DNS và firewall logs |

### 13.1. Quy trình khoanh vùng

1. Xác định nguồn request, đích, DNS answer và port.
2. Xác minh TCP handshake tới đúng ingress/listener.
3. Kiểm tra TLS certificate, SAN, chain và hostname.
4. Kiểm tra reverse proxy route, Host và forwarded headers.
5. Đối chiếu Nexus request/audit logs.
6. Nếu lỗi proxy repository, kiểm tra outbound proxy, DNS, trust store và remote status.
7. Dùng artifact chưa cache để xác minh đường egress thực sự hoạt động.
8. Test bằng đúng client/identity và lưu request ID.
9. Chỉ thay firewall, certificate hoặc proxy config sau khi xác định layer gây lỗi.

Không khắc phục lỗi bằng cách mở rộng firewall `any-any`, disable TLS verification hoặc cho client đi thẳng ra Internet ngoài policy.

## 14. Runbook thay đổi mạng/TLS

Trước change:

- Ghi topology, DNS, hostname, ports và current certificate fingerprints;
- Export proxy/ingress/firewall configuration theo change process;
- Xác định client groups và CI pipelines bị ảnh hưởng;
- Chuẩn bị CA trust rollout nếu đổi issuer;
- Xác định health check và rollback trigger.

Trong change:

1. Áp dụng rule/route trên staging hoặc một ingress node.
2. Kiểm tra HTTPS UI và artifact endpoint.
3. Test read, publish test artifact và readback.
4. Test outbound proxy bằng dependency chưa cache.
5. Test admin access từ đúng management subnet.
6. Theo dõi 4xx/5xx, TLS failures, latency và client errors.

Sau change:

- Cập nhật network diagram, firewall rule owner và certificate inventory;
- Thu hồi route/port cũ sau thời gian overlap;
- Kiểm tra không còn direct listener bypass;
- Ghi kết quả, incident và follow-up tasks;
- Đặt reminder cho certificate renewal/ACL review theo quy trình vận hành.

## 15. Checklist kiến trúc production

- [ ] Management plane và artifact access plane có trust boundary rõ.
- [ ] Admin UI/API chỉ truy cập từ VPN/bastion/management zone được duyệt.
- [ ] Developer/CI/deploy chỉ vào artifact ingress cần thiết.
- [ ] Nexus application listener không bị expose công khai ngoài thiết kế.
- [ ] Database/blob/storage chỉ nhận traffic từ service identity/subnet cần thiết.
- [ ] Nexus outbound đi qua egress proxy/allowlist.
- [ ] DNS/NTP/LDAP/SSO/IQ/SMTP/storage flows được liệt kê.
- [ ] Firewall rules theo source/destination/port/protocol và có owner.
- [ ] TLS client-facing có SAN/chain/expiry hợp lệ.
- [ ] TLS nội bộ/re-encryption phù hợp trust model.
- [ ] Nexus trust store có CA upstream/internal proxy đã được xác minh.
- [ ] Forwarded headers chỉ tin từ reverse proxy được kiểm soát.
- [ ] Base URL/context path khớp ingress routing.
- [ ] Docker routing chọn rõ connector hoặc reverse proxy path/subdomain.
- [ ] Request size, timeout và streaming hỗ trợ package/layer lớn.
- [ ] Private artifact không bị cache tại edge ngoài policy.
- [ ] Logs có request ID và không lộ Authorization header/token.
- [ ] Test từ từng source zone bằng đúng client/identity.
- [ ] Có backup config, rollback và owner cho từng ingress/certificate/rule.
- [ ] Có monitoring certificate expiry, TLS errors, 4xx/5xx và upstream failures.

## 16. Tài liệu tham khảo

Đối chiếu tài liệu Sonatype của đúng Nexus Repository release:

1. [Sonatype — Run Behind a Reverse Proxy](https://help.sonatype.com/en/run-behind-a-reverse-proxy.html): reverse proxy, TLS termination, forwarded headers và routing.
2. [Sonatype — Configuring SSL](https://help.sonatype.com/en/configuring-ssl.html): inbound/outbound TLS và trust certificates.
3. [Sonatype — Configuring the Runtime Environment](https://help.sonatype.com/en/configuring-the-runtime-environment.html): application port, context path và runtime properties.
4. [Sonatype — HTTP Request and Proxy Settings](https://help.sonatype.com/en/http-request-and-proxy-settings.html): outbound proxy, retry và timeout.
5. [Sonatype — Docker Registry](https://help.sonatype.com/en/docker-registry.html): Docker path-based routing và port connectors.
6. [Sonatype — Docker Repository Reverse Proxy Strategies](https://help.sonatype.com/en/docker-repository-reverse-proxy-strategies.html): port, host và path mapping cho Docker.
7. [Sonatype — Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html): SSL truststore và proxy configuration.
8. [Sonatype — Capabilities](https://help.sonatype.com/en/capabilities.html): Base URL và các capability của instance.

Sonatype hiện nêu Nexus Repository 3.81+ dùng Jetty 12 và Docker path-based routing từ 3.83.0; hãy đối chiếu release notes khi nâng cấp hoặc thay connector. Cấu hình/port ví dụ trong bài không thay thế network design của môi trường thực tế.

## 17. Tổng kết

Tách management plane khỏi artifact access plane giúp giới hạn nguồn có thể truy cập UI/API quản trị và giảm khả năng client thường xuyên chạm vào vùng dữ liệu hoặc dịch vụ nền. Kiến trúc hiệu quả cần phân loại cả inbound, outbound và east-west traffic; quy định ACL theo nguồn/đích/port; đặt reverse proxy đúng trust boundary; quản lý TLS trên từng hop; và giữ authorization bên trong Nexus theo vai trò.

Đừng dừng ở việc bật HTTPS. Hãy xác nhận DNS, certificate chain, forwarded headers, repository routing, outbound trust store, Docker endpoint và các firewall denies bằng đúng client từ từng subnet. Khi ingress, egress, management access và storage path đều có owner/evidence, Nexus có thể phục vụ artifact cho developer/CI mà vẫn giữ quyền quản trị và dữ liệu trong vùng được kiểm soát.
