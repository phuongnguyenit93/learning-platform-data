# Chọn phương án endpoint qua cổng, tên miền hoặc reverse proxy

> **Chương:** Container  
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS — học vận hành Sonatype Nexus Repository để quản lý và phân phối artifact trong chuỗi build/phát hành, gồm hosted/proxy/group repository, Maven, npm, Docker registry, quyền truy cập, chính sách lưu giữ, tích hợp CI/CD, sao lưu và xử lý sự cố.

## Mục tiêu học tập

Sau bài này, bạn có thể:
1. Giải thích endpoint mà Docker/OCI client sử dụng để truy cập registry.
2. So sánh Docker connector port, hostname/virtual host và reverse proxy.
3. Chọn phương án theo DNS, TLS, firewall, CI runner và Kubernetes.
4. Cấu hình routing, authentication và privilege cho pull/push.
5. Kiểm thử endpoint và chẩn đoán lỗi DNS, TLS, 401/403, 404, timeout.
6. Lập kế hoạch migration endpoint có kiểm soát.

## 1. Endpoint registry là gì?

Docker image thường được tham chiếu như sau:

~~~text
registry.example.com/team/inventory-api:2.4.0
~~~

`registry.example.com` là registry endpoint; phần còn lại xác định image và tag. Khi cần định danh nội dung ổn định, consumer có thể dùng digest như `registry.example.com/team/inventory-api@sha256:<digest>`.

Với Sonatype Nexus Repository, Docker repository có thể là hosted, proxy hoặc group. Client phải kết nối tới endpoint được ánh xạ đúng vào repository theo **Docker Registry HTTP API**. URL của trang UI hoặc URL Maven như `/repository/maven-public/` không tự biến thành Docker registry.

| Thành phần | Ví dụ | Trách nhiệm |
| --- | --- | --- |
| Nexus repository | `docker-internal` | Cấu hình logic hosted/proxy/group |
| Connector/listener | Cổng riêng của Docker repository | Nhận request và gắn với repository |
| Public endpoint | `registry.example.com:5443` | Địa chỉ Docker client dùng |

Endpoint public có thể kết nối trực tiếp tới connector hoặc đi qua reverse proxy/load balancer. Proxy không thay thế repository recipe; nó route request tới listener phù hợp.

~~~mermaid
flowchart LR
    C["Docker / OCI client"] --> D["DNS resolve"]
    D --> T["TCP + TLS"]
    T --> R["Connector hoặc reverse proxy"]
    R --> N["Nexus Docker repository"]
    N --> B["Blob store và metadata"]
    N --> U["Upstream registry khi proxy cần tải"]
~~~

Pull từ hosted trả image đã lưu; proxy có thể cần truy cập upstream khi cache miss/revalidation; group phân giải từ các member cùng format theo cấu hình.

## 2. Ba phương án công bố endpoint

Ba cách triển khai phổ biến là:
- **Docker connector port:** Nexus lắng nghe repository qua một cổng riêng; client dùng hostname kèm port.
- **Hostname/virtual host:** client dùng hostname riêng; DNS và cơ chế route ánh xạ hostname tới repository.
- **Reverse proxy:** proxy/load balancer nhận request, xử lý TLS và chuyển tiếp tới connector/repository tương ứng.

Tên trường UI và khả năng hỗ trợ thay đổi theo phiên bản/edition Nexus. Phải xác minh tài liệu của phiên bản thực tế; không mặc định mọi bản hỗ trợ mọi kiểu virtual-host routing.

| Tiêu chí | Connector port | Hostname / virtual host | Reverse proxy |
| --- | --- | --- | --- |
| Client endpoint | `registry.example.com:5443` | `docker-internal.example.com` | Hostname/port do proxy công bố |
| DNS | Có thể dùng một hostname nhiều port | Một record cho mỗi host hoặc wildcard | DNS trỏ tới proxy/LB |
| TLS | Certificate phải khớp hostname | Certificate SAN/wildcard phù hợp host | Thường kết thúc TLS ở proxy; có thể dùng TLS upstream |
| Phân biệt repository | Port riêng | Hostname route | Rule host/path tới connector |
| Ưu điểm | Trực tiếp, dễ hiểu | Endpoint dễ nhớ, dùng 443 thuận tiện | Tập trung TLS, routing, ACL và log |
| Hạn chế | Phải mở/quản lý nhiều port | Cần DNS, cert và mapping | Thêm lớp timeout/body-size/header cần cấu hình |

Không có phương án tối ưu cho mọi môi trường. Số repository, chính sách firewall, khả năng quản trị DNS/PKI và vị trí CI/Kubernetes quyết định lựa chọn.

## 3. Phương án A — Docker connector port

Ví dụ mapping:

| Repository | Format/type | Port minh họa | Endpoint |
| --- | --- | ---: | --- |
| `docker-internal` | Docker hosted | 5443 | `registry.example.com:5443` |
| `docker-proxy` | Docker proxy | 5444 | `registry.example.com:5444` |
| `docker-all` | Docker group | 5445 | `registry.example.com:5445` |

Các port chỉ là ví dụ; cần chọn port chưa được sử dụng và cấu hình listener theo đúng tính năng của Nexus version. Quy trình:
1. Tạo repository đúng type: hosted để push nội bộ, proxy để lấy upstream, group để pull hợp nhất nếu cần.
2. Cấu hình Docker connector phù hợp cho repository.
3. Mở port từ các network được phép qua host firewall, security group và load balancer.
4. Thiết lập HTTPS/certificate phù hợp hostname.
5. Cấu hình authentication realm và privilege cho pull/push.
6. Thử Docker login, push image lab vào hosted và pull qua endpoint dự kiến.

Ví dụ client:

~~~bash
docker login registry.example.com:5443
docker tag inventory-api:2.4.0 registry.example.com:5443/team/inventory-api:2.4.0
docker push registry.example.com:5443/team/inventory-api:2.4.0
docker pull registry.example.com:5443/team/inventory-api:2.4.0
~~~

Push hướng tới hosted endpoint mà account được cấp quyền. Pull có thể từ hosted hoặc group. Không giả định group là đích push. Connector port phù hợp lab hoặc mạng nội bộ cho phép port riêng; nếu edge chỉ mở 443, hostname/reverse proxy có thể thuận lợi hơn.

## 4. Phương án B — hostname hoặc virtual host

Ví dụ endpoint:

~~~text
docker-internal.example.com
docker-proxy.example.com
docker-all.example.com
~~~

DNS cần trỏ các hostname tới proxy/load balancer hoặc hạ tầng có khả năng route tới đúng Docker connector. Hostname tự nó không chọn repository; phải có mapping theo Host header/SNI hoặc virtual-host mechanism được Nexus hỗ trợ.

| Hostname public | Đích nội bộ ví dụ | Repository | Mục đích |
| --- | --- | --- | --- |
| `docker-internal.example.com` | Connector 5443 | `docker-internal` | Push/pull nội bộ |
| `docker-proxy.example.com` | Connector 5444 | `docker-proxy` | Pull/cache upstream |
| `docker-all.example.com` | Connector 5445 | `docker-all` | Pull hợp nhất |

Ưu điểm là endpoint sạch, dễ phân biệt repository và có thể dùng HTTPS cổng chuẩn. Đổi lại, phải quản trị DNS, certificate, SNI và route. Khi đổi hostname, cập nhật Docker login, image references, CI variables, Kubernetes manifests, imagePullSecrets và allowlists.

Chỉ tạo DNS record là chưa đủ. Xác minh request của từng hostname thật sự đi tới connector/repository mong muốn.

## 5. Phương án C — reverse proxy tập trung

Reverse proxy/ingress tiếp nhận kết nối và chuyển tới Docker connector. Nó có thể kết thúc TLS ở edge, áp dụng ACL, giới hạn nguồn, tạo access log và route theo hostname.

~~~mermaid
flowchart TD
    C["CI / Developer / Kubernetes node"] -->|"HTTPS 443"| LB["Reverse proxy / load balancer"]
    LB -->|"Host: docker-internal"| H["Nexus connector :5443"]
    LB -->|"Host: docker-proxy"| P["Nexus connector :5444"]
    LB -->|"Host: docker-all"| G["Nexus connector :5445"]
    H --> N["Nexus Repository"]
    P --> N
    G --> N
~~~

Reverse proxy phải bảo toàn các thành phần giao thức:
- HTTP methods cần thiết cho registry, như GET, HEAD, POST, PATCH, PUT và các method khác theo thao tác/API.
- Path `/v2/`, manifest, blob và upload session; không rewrite prefix tùy tiện.
- `WWW-Authenticate`, `Authorization` và bearer token challenge/response.
- Host/scheme/forwarded headers đúng để URL và redirect được tạo phù hợp.
- Streaming/body lớn, timeout đọc/ghi và hành vi redirect/range phù hợp.
- TLS hostname, SNI và certificate chain; nếu dùng TLS upstream, phải xác minh certificate Nexus.

Nếu proxy timeout quá ngắn hoặc buffer layer lớn vào bộ nhớ/đĩa tạm, push/pull có thể lỗi dù login thành công.

### Ví dụ Nginx minh họa

Đoạn dưới chỉ minh họa virtual host; không dùng nguyên trạng cho production. Cần chỉnh upstream, TLS, forwarded headers, timeout, body size, logging và auth theo kiến trúc thực tế:

~~~nginx
server {
    listen 443 ssl;
    server_name docker-internal.example.com;
    ssl_certificate /etc/ssl/certs/docker-internal.crt;
    ssl_certificate_key /etc/ssl/private/docker-internal.key;
    client_max_body_size 0;
    proxy_read_timeout 900s;
    proxy_send_timeout 900s;
    location / {
        proxy_pass http://nexus.example.internal:5443;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Real-IP $remote_addr;
    }
}
~~~

`client_max_body_size 0` bỏ giới hạn body ở Nginx; chỉ cân nhắc khi đã có quota/giới hạn phù hợp ở tầng khác và hiểu rủi ro tài nguyên. Ví dụ dùng HTTP upstream; nếu yêu cầu mã hóa proxy-to-Nexus, cấu hình HTTPS upstream và xác minh CA thay vì bỏ kiểm tra certificate. Với nhiều repository, dùng server block/rule riêng hoặc cơ chế virtual host đã được kiểm chứng.

## 6. Chọn phương án theo môi trường

| Điều kiện | Phương án thường phù hợp | Lý do |
| --- | --- | --- |
| Lab nhỏ, mạng mở được port riêng | Connector port | Ít lớp, dễ kiểm tra |
| Chỉ mở HTTPS 443, DNS/PKI sẵn có | Hostname + reverse proxy | Dùng standard port |
| Nhiều Docker hosted/proxy/group | Hostname hoặc reverse proxy | Route dễ phân biệt |
| Kubernetes đã có ingress được quản lý | Reverse proxy/ingress | Dùng chung TLS, monitoring |
| CI runner ngoài mạng nội bộ | Public/partner HTTPS endpoint | Không mở nhiều port trực tiếp |
| Yêu cầu egress/audit tập trung | Proxy tập trung | ACL và log tại edge |

Trước khi chốt, trả lời: client ở laptop, cloud runner hay Kubernetes node? Mạng có cho port riêng không? Ai quản lý DNS/certificate? Proxy có hỗ trợ streaming upload lớn? Có bao nhiêu repository? Token realm tạo URL có thể truy cập từ client không? Cách chuyển endpoint ảnh hưởng image references và secret nào?

## 7. DNS, TLS và firewall

**DNS:** tạo A/AAAA/CNAME theo kiến trúc; kiểm tra từ đúng runner/node; với split-horizon DNS, thử cả mạng nội bộ và bên ngoài. TTL DNS thấp chỉ hỗ trợ cutover, không bảo đảm mọi resolver cập nhật ngay.

**TLS:** certificate cần chứa hostname public trong SAN và được Docker engine/container runtime tin cậy. Với connector port, port không nằm trong SAN nhưng hostname phải khớp. Nếu TLS kết thúc ở proxy, client xác minh certificate proxy; proxy cần xác minh certificate Nexus khi TLS upstream được dùng.

Không dùng `--tls-verify=false`, insecure registry hoặc tắt xác minh certificate như giải pháp mặc định. Với CA nội bộ, cài CA vào trust store phù hợp của Docker/container runtime và OS.

**Firewall:** chỉ mở source/port cần thiết. Ví dụ:

| Nguồn | Đích | Port | Mục đích |
| --- | --- | ---: | --- |
| Developer workstation | Public endpoint | 443 hoặc connector port | Pull/push theo quyền |
| CI runner | Registry endpoint | 443/port công bố | Pull base image, push image |
| Kubernetes node/runtime | Registry endpoint | 443/port công bố | Pull image khi khởi chạy Pod |
| Reverse proxy | Nexus connector | Port nội bộ | Chuyển request đúng repository |
| Nexus proxy | Upstream registry | 443 | Lấy manifest/layer |

Kubernetes node/container runtime có thể pull image trước khi container chạy; network policy của Pod không đủ để chứng minh node truy cập registry được.

## 8. Authentication, token và repository privilege

Docker login thường dùng hostname/port của registry. Nexus cần realm phù hợp cho Docker bearer token flow theo phiên bản; nếu có reverse proxy, challenge phải được client truy cập đúng.

- Token realm/auth challenge phải công bố URL realm/service mà client phân giải được.
- Bảo toàn `WWW-Authenticate`, `Authorization`, Host và scheme qua proxy.
- Anonymous pull chỉ bật khi tổ chức chủ động chấp nhận; không mở anonymous push.
- CI publisher dùng service account có quyền ghi vào Docker hosted cần thiết.
- Kubernetes pull secret hoặc credential provider chỉ cần quyền đọc.
- Kiểm tra token không bị redirect hoặc gửi sang host/path ngoài dự kiến.

Ví dụ push hosted:

~~~bash
docker login docker-internal.example.com
docker tag inventory-api:2.4.0 docker-internal.example.com/team/inventory-api:2.4.0
docker push docker-internal.example.com/team/inventory-api:2.4.0
~~~

Ví dụ pull group:

~~~bash
docker login docker-all.example.com
docker pull docker-all.example.com/team/inventory-api:2.4.0
~~~

Hostname ví dụ phải được cấu hình DNS/TLS/route đúng. Nếu dùng connector port, thêm port thực tế trong login và image reference.

## 9. Kiểm tra Registry HTTP API và endpoint

Request cơ bản:

~~~bash
curl -i https://docker-internal.example.com/v2/
~~~

Endpoint có thể trả `200 OK` hoặc `401 Unauthorized` kèm `WWW-Authenticate` challenge tùy anonymous/auth policy. **401 ở bước chưa đăng nhập có thể là hành vi bình thường**; cần xác minh challenge trỏ tới token realm có thể truy cập và login/pull tiếp theo thành công.

| Kiểm tra | Bằng chứng |
| --- | --- |
| DNS | Hostname phân giải đúng IP/LB |
| TCP | Port mở từ network client |
| TLS | Certificate hợp lệ, đúng SAN/chain |
| Registry API | `/v2/` trả response phù hợp |
| Auth challenge | `WWW-Authenticate` có realm/service reachable |
| Pull hosted | Image lab tải được và digest đúng |
| Push hosted | CI publisher đẩy image lab thành công |
| Pull group/proxy | Image được lấy qua endpoint mong muốn |
| Logging | Request xuất hiện đúng ở edge và Nexus |

Kiểm tra manifest nếu Buildx có sẵn:

~~~bash
docker buildx imagetools inspect docker-all.example.com/team/inventory-api:2.4.0
~~~

Sau push, ghi digest được registry xác nhận và dùng `image@sha256:...` trong production khi cần ghim nội dung.

## 10. Lỗi endpoint thường gặp

| Triệu chứng | Nguyên nhân có thể | Bước điều tra |
| --- | --- | --- |
| `no such host` | DNS record/resolver/split DNS sai | Kiểm tra DNS từ đúng runner/node |
| `connection refused` | Sai port hoặc listener chưa mở | Kiểm tra connector, firewall, service |
| Timeout | Firewall drop, route hoặc proxy/Nexus chậm | TCP probe, LB/Nexus logs, latency |
| Certificate mismatch | Hostname không khớp SAN hoặc SNI route sai | Kiểm tra certificate và virtual host |
| `x509: certificate signed by unknown authority` | CA chưa tin cậy ở Docker runtime | Cài CA đúng trust store |
| `401 Unauthorized` | Token thiếu/sai hoặc realm/challenge sai | Đọc `WWW-Authenticate`, auth log |
| `403 Forbidden` | User xác thực nhưng thiếu privilege | Kiểm tra read/write role |
| `404` qua group | Sai image path/tag hoặc group thiếu member | Kiểm tra hosted trực tiếp và group |
| `manifest unknown` | Tag/digest không tồn tại | Xác minh image path, tag, digest |
| Push layer lớn thất bại | Body limit, timeout, buffering hoặc storage | Kiểm tra proxy và blob store |
| Login được nhưng push bị từ chối | User chỉ có read hoặc sai target | Kiểm tra hosted endpoint và write privilege |
| `/v2/` được nhưng pull lỗi | Route, redirect, auth hoặc layer path sai | Theo dõi manifest/token/blob request |
| Route nhầm repository | Host header/virtual host mapping sai | Kiểm tra proxy rule và connector |

Trình tự xử lý: ghi image reference/lệnh/thời điểm → kiểm tra DNS → TCP/port → TLS/SNI → `/v2/` và challenge → login bằng user tối thiểu → repository route/member → manifest/digest/blob store → đối chiếu log edge và Nexus. Không tắt TLS, mở anonymous write hay cấp admin để thử.

## 11. Migration endpoint an toàn

Đổi connector port sang hostname/reverse proxy có thể ảnh hưởng Dockerfiles, CI variables, Kubernetes manifests, Helm values, imagePullSecrets, allowlists và tài liệu. Thực hiện theo trình tự:

1. **Kiểm kê:** tìm mọi endpoint cũ và credential gắn với hostname đó.
2. **Dựng endpoint mới song song:** DNS, route, certificate, connector và auth; chưa dừng endpoint cũ.
3. **Kiểm thử pull:** tải image hosted và image qua proxy/group; đối chiếu digest.
4. **Kiểm thử push:** đẩy image lab mới vào hosted; xác minh manifest/digest.
5. **Chuyển theo đợt:** cập nhật developer, CI, cluster và secret; xác nhận node runtime truy cập được.
6. **Giám sát:** theo dõi 401/403, 404, timeout, latency và push/pull success.
7. **Cắt endpoint cũ:** chỉ sau khi không còn traffic hợp lệ; giữ kế hoạch rollback DNS/route.

Không rebuild image chỉ để đổi hostname registry nếu mục tiêu là giữ nguyên nội dung. Có thể pull, retag và push cùng nội dung vào endpoint mới, sau đó xác minh digest/manifest theo công cụ hỗ trợ. DNS TTL ảnh hưởng cache resolver nhưng không bảo đảm mọi client chuyển đồng thời.

## 12. Kubernetes và CI/CD

Kubernetes cần credential hợp lệ qua `imagePullSecrets` hoặc credential provider được cluster hỗ trợ. Ví dụ:

~~~yaml
spec:
  containers:
    - name: inventory-api
      image: docker-internal.example.com/team/inventory-api@sha256:<digest-da-duyet>
  imagePullSecrets:
    - name: nexus-registry-pull
~~~

Đây là Pod spec minh họa; Secret phải ở đúng namespace, có định dạng hợp lệ và được quản lý an toàn. Node/container runtime cần tin cậy certificate và truy cập endpoint; lỗi `ImagePullBackOff` có thể xảy ra trước khi container chạy.

CI thường cần pull base image qua proxy/group và push image tạo ra vào hosted. Ví dụ:

~~~bash
set -eu
printf '%s' "$REGISTRY_TOKEN" | docker login docker-internal.example.com -u "$REGISTRY_USER" --password-stdin
docker build -t docker-internal.example.com/team/inventory-api:"$IMAGE_VERSION" .
docker push docker-internal.example.com/team/inventory-api:"$IMAGE_VERSION"
docker buildx imagetools inspect docker-internal.example.com/team/inventory-api:"$IMAGE_VERSION"
~~~

Credential phải lấy từ secret manager, không bật shell trace và không ghi token ra log. Runner cần được kiểm tra DNS/TLS/firewall từ chính network của nó; laptop truy cập được không chứng minh runner truy cập được.

## 13. Bài thực hành: chọn endpoint cho ba loại registry

**Bối cảnh:** Có Docker hosted `docker-internal`, proxy `docker-proxy` và group `docker-all`. Developer dùng VPN; CI runner ở subnet riêng; Kubernetes production pull image trong private network. Edge firewall chỉ mở HTTPS 443 nhưng mạng nội bộ có thể mở connector port.

### Nhiệm vụ A — chọn phương án
1. Đề xuất endpoint cho developer push vào hosted.
2. Đề xuất endpoint cho CI pull base image qua proxy và push image ứng dụng.
3. Chọn cách Kubernetes node pull image production bằng digest.
4. So sánh connector port, hostname/virtual host và reverse proxy theo DNS, firewall, certificate, route.

### Nhiệm vụ B — thiết kế mapping

| Public endpoint | Listener/proxy đích | Nexus repository | Quyền | Client |
| --- | --- | --- | --- | --- |
| ? | ? | `docker-internal` | ? | ? |
| ? | ? | `docker-proxy` | ? | ? |
| ? | ? | `docker-all` | ? | ? |

Vẽ đường đi gồm DNS, TLS, connector/proxy, auth challenge và repository. Ghi rõ endpoint nào dùng để push và endpoint nào dùng để pull.

### Nhiệm vụ C — kiểm thử lab
1. Kiểm tra DNS và TCP từ laptop, CI runner và Kubernetes node.
2. Gọi `/v2/`, ghi status và `WWW-Authenticate` (che thông tin nhạy cảm).
3. Pull image lab và push tag mới vào hosted.
4. Đối chiếu manifest/digest; xác nhận CD dùng digest.
5. Thử sai port hoặc user read-only trong lab để phân biệt lỗi kết nối và privilege.
6. Mô phỏng timeout/body limit trong lab và xác định log edge/Nexus.
7. Thử Pod pull image qua imagePullSecret trên môi trường tương đương production.

### Biên bản nghiệm thu

| Trường | Dữ liệu cần ghi |
| --- | --- |
| Nexus version/edition | Phiên bản thực tế |
| Repository | Name, format, type |
| Endpoint | Hostname, port, scheme |
| Routing | Connector, virtual host hoặc reverse proxy rule |
| DNS/TLS | Record, SAN/CA, expiry |
| Firewall | Source/destination/port |
| Authentication | Realm, token challenge, identity |
| Authorization | Quyền pull/push theo hosted/group |
| Test | `/v2/`, login, pull, push, digest |
| Clients | Developer, CI runner, Kubernetes node |
| Operations | Log/metrics, owner, rollback |

### Câu hỏi tự đánh giá
1. Vì sao Docker cần Registry API endpoint thay URL repository Maven?
2. Connector port và hostname/virtual host khác nhau ở phần mapping nào?
3. Reverse proxy phải giữ những path/header nào để bearer token flow hoạt động?
4. Khi nào `/v2/` trả 401 là auth challenge bình thường?
5. Vì sao cần kiểm tra DNS/TLS từ Kubernetes node?
6. Vì sao login thành công nhưng push vẫn có thể nhận 403?
7. Vì sao CD production nên dùng digest thay tag mutable?
8. Vì sao không nên mở connector port hoặc bỏ TLS trên mạng công cộng?
9. Khi đổi endpoint, những cấu hình nào phải cập nhật ngoài Docker CLI?
10. Vì sao proxy timeout/body limit có thể làm push layer lớn lỗi?
11. Nếu hostname route nhầm repository, cần kiểm tra Host/SNI và connector thế nào?
12. Kế hoạch rollback phải giữ mapping và credential nào?

## 14. Ghi nhớ

- Docker/OCI client cần **registry endpoint** route đúng theo Docker Registry API; Nexus repository name và hostname public là hai khái niệm khác nhau.
- **Connector port** trực tiếp nhưng cần quản lý nhiều port; **hostname/virtual host** dễ nhớ nhưng cần DNS/certificate/route; **reverse proxy** tập trung TLS và routing nhưng phải bảo toàn protocol, auth challenge, path, body và timeout.
- Chọn phương án theo firewall, DNS/PKI, Nexus version, số repository, vị trí CI runner và Kubernetes node.
- TLS, DNS, connector mapping, Docker bearer token realm và privilege phải hoạt động đồng bộ. Hosted thường nhận publish; group/proxy phục vụ pull.
- Kiểm thử từ đúng network location bằng `/v2/`, auth challenge, login, pull, push và digest. 401 ở endpoint chưa đăng nhập có thể là challenge bình thường.
- Khi migration, dựng endpoint song song, kiểm thử digest, chuyển consumer theo đợt, giám sát log/metrics và chỉ đóng endpoint cũ sau khi xác nhận không còn traffic.
