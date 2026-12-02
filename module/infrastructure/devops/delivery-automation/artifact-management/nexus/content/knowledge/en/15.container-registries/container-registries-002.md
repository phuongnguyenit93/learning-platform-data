# Tạo kho container hosted, proxy và group phù hợp

## 1. Mục tiêu và luồng sử dụng

Sonatype Nexus Repository có thể lưu trữ và phân phối container image theo Docker/OCI Registry. Trong CI/CD, thường cần ba luồng: **hosted** nhận image do tổ chức phát hành; **proxy** cache image từ upstream; **group** cung cấp một endpoint pull tổng hợp từ các member tương thích khi Nexus version và cách expose registry hỗ trợ.

Bài học thuộc chương **Container** của module vận hành Nexus Repository. Mục tiêu là thiết kế topology phù hợp, cấu hình endpoint đúng, phân biệt đường push/pull và xác minh consumer nhận image từ nguồn dự kiến.

Sau bài này, bạn có thể:

1. Phân biệt Docker hosted, proxy và group.
2. Chọn cách expose registry bằng connector port hoặc reverse proxy/subdomain.
3. Thiết kế image path, namespace, tag và registry host nhất quán.
4. Cấu hình Docker client login, pull, tag và push.
5. Hiểu proxy cache, upstream credentials, manifest và layer blobs.
6. Kiểm tra quyền truy cập, TLS, storage, cleanup và backup.
7. Chẩn đoán lỗi 401/403, 404, manifest unknown, blob upload, TLS và sai nguồn image.

> **Nguyên tắc:** CI push image nội bộ vào Docker hosted. Developer và deployment pull qua group nếu topology hỗ trợ. Docker proxy cache image upstream. Không dùng proxy/group làm đích push mặc định.

## 2. Phân biệt hosted, proxy và group

| Loại | Vai trò | Nguồn dữ liệu | Client thường dùng |
|---|---|---|---|
| Docker hosted | Lưu image do tổ chức phát hành | CI/CD push | CI push; consumer pull nếu được cấp quyền |
| Docker proxy | Cache image từ registry remote | Upstream theo nhu cầu | Consumer pull image bên ngoài qua Nexus |
| Docker group | Hợp nhất các Docker repository member | Hosted/proxy theo group config | Developer, build runner, Kubernetes pull |

### 2.1. Hosted: nơi phát hành image nội bộ

Ví dụ Nexus có repository `docker-hosted`. CI push:

~~~text
registry.example.org:18443/team-a/billing:1.4.0
registry.example.org:18443/team-a/billing:git-a1b2c3d
~~~

`registry.example.org:18443` là host/connector minh họa; `team-a/billing` là image path; `1.4.0` và `git-a1b2c3d` là tag. Một hosted repository có thể chứa nhiều image path, vì vậy thường không cần tạo repository riêng cho từng microservice. Dùng namespace/path để phân nhóm và RBAC/content selector phù hợp để kiểm soát quyền khi format/version hỗ trợ.

### 2.2. Proxy: cache image từ upstream

Ví dụ `dockerhub-proxy` trỏ tới Docker Hub hoặc registry ngoài được phê duyệt. Client pull qua Nexus:

~~~text
registry.example.org:18444/library/nginx:1.27
~~~

Nexus kiểm tra cache; khi nội dung chưa có hoặc cần refresh, proxy mới truy cập upstream theo cấu hình. Proxy giúp kiểm soát đường truy cập, giảm tải tải lại và tạo điểm quan sát tập trung. Nó không biến image upstream thành image do tổ chức phát hành; provenance vẫn thuộc publisher gốc.

Với Docker Hub cần hiểu namespace mặc định. Image phổ biến có thể dùng path `library/nginx`, còn image do organization phát hành có namespace riêng. Kiểm tra remote URL và client image name với đúng registry upstream.

### 2.3. Group: một endpoint pull cho nhiều member

~~~text
docker-all (group)
  1. docker-hosted
  2. dockerhub-proxy
~~~

Group tạo URL pull tổng hợp, nhưng chỉ dùng khi recipe, connector và cách triển khai Nexus hỗ trợ. Member order ảnh hưởng nguồn được tìm trước. Nếu cùng path/tag tồn tại trong nhiều member, cần tránh nội dung khác nhau hoặc kiểm soát rõ thứ tự.

**Group là đường đọc tổng hợp, không phải nơi publish mặc định.** Nếu phiên bản hoặc topology không hỗ trợ group Docker theo cách cần thiết, dùng endpoint pull trực tiếp của từng repository hoặc thiết kế proxy/hostnames riêng.

## 3. Topology tham khảo

~~~mermaid
flowchart LR
  CI["CI build + tests"] -->|push| H["docker-hosted"]
  U["External registry"] -->|remote| P["dockerhub-proxy"]
  H --> G["docker-all group"]
  P --> G
  G -->|pull| DEV["Developer"]
  G -->|pull| RUN["Build / deploy runners"]
  G -->|pull| K8S["Kubernetes nodes"]
~~~

### 3.1. Khi nào cần repository mới?

| Nhu cầu | Lựa chọn | Lý do |
|---|---|---|
| Nhiều team phát hành image cùng policy và quyền đọc | Một hosted, namespace/path riêng | Tránh một repo cho mỗi service |
| Image nhạy cảm có ACL/retention/SLA độc lập | Hosted riêng | Có ranh giới quản trị |
| Cache Docker Hub | Proxy riêng | Upstream/cache policy riêng |
| Cache registry đối tác | Proxy riêng | Remote và credentials khác |
| Consumer cần tập member chung | Group | URL pull ổn định |
| Consumer cần nguồn/quyền khác | Group riêng | Tập member khác |
| Môi trường dev/staging/prod chỉ khác tag | Thường dùng cùng repo/path và tag/digest | Môi trường không tự tạo ranh giới lưu trữ |

Không tạo repository chỉ vì có branch, pipeline, tag hoặc microservice mới. Tạo khi khác biệt về quyền, upstream, version policy, retention, phân loại dữ liệu hoặc SLA cần ranh giới riêng.

## 4. Docker connector: port và reverse proxy

Docker Registry API dùng endpoint dạng registry host; khác Maven URL có path `/repository/<name>/`. Nexus cần expose Docker repository qua connector hoặc reverse proxy theo cách được hỗ trợ.

### 4.1. Port connector

Ví dụ:

~~~text
docker-hosted       -> registry.example.org:18443
dockerhub-proxy     -> registry.example.org:18444
docker-all          -> registry.example.org:18445
~~~

Các port là minh họa. Kiểm tra port thật, HTTPS listener, firewall, load balancer và chứng chỉ TLS.

~~~bash
docker login registry.example.org:18443
docker tag billing:1.4.0 registry.example.org:18443/team-a/billing:1.4.0
docker push registry.example.org:18443/team-a/billing:1.4.0
docker pull registry.example.org:18445/team-a/billing:1.4.0
~~~

Một connector endpoint phải được ánh xạ tới đúng Docker repository. Không tự ý dùng chung port cho nhiều registry độc lập nếu cấu hình Nexus/reverse proxy không định tuyến chính xác.

### 4.2. Reverse proxy với subdomain

Thay vì public nhiều port, tổ chức có thể dùng hostname riêng:

~~~text
docker-hosted.registry.example.org
docker-proxy.registry.example.org
docker-all.registry.example.org
~~~

Reverse proxy chuyển từng hostname tới connector tương ứng của Nexus. Cần cấu hình đúng DNS, TLS, Host/forwarded headers, đường dẫn Registry API, HTTP methods, giới hạn body size, timeout và không rewrite path làm hỏng API.

Client ví dụ:

~~~bash
docker login docker-hosted.registry.example.org
docker tag billing:1.4.0 docker-hosted.registry.example.org/team-a/billing:1.4.0
docker push docker-hosted.registry.example.org/team-a/billing:1.4.0
~~~

Tên subdomain không tự được tạo bởi Nexus; đội hạ tầng cấu hình DNS, certificate và route.

### 4.3. Chọn cách expose

| Tiêu chí | Connector port | Reverse proxy/subdomain |
|---|---|---|
| Phân biệt repository | Port | Hostname |
| Hạ tầng | Mở các port | DNS và routing |
| TLS | Certificate phù hợp endpoint | Có thể quản lý tập trung ở proxy |
| Client | Host:port | Hostname |
| Rủi ro cấu hình | Sai port/mapping | Sai Host, forwarded headers, path, body limit |

Chọn một chuẩn URL cho developer, CI và cluster. Ghi rõ endpoint push và pull trong tài liệu vận hành để tránh mỗi pipeline dùng một địa chỉ.

## 5. Tạo Docker hosted repository

Trong Nexus UI (nhãn menu có thể khác tùy version):

1. Mở **Settings → Repositories → Create repository**.
2. Chọn Docker **hosted** recipe.
3. Đặt tên, ví dụ `docker-hosted`.
4. Cấu hình connector port hoặc reverse proxy theo topology.
5. Chọn deployment policy và tùy chọn liên quan theo phiên bản.
6. Lưu repository, kiểm tra trạng thái và endpoint.
7. Tạo publisher role, consumer role và xác nhận storage còn đủ dung lượng.

### 5.1. Quy tắc phát hành

- Dùng image path nhất quán: `team-a/billing`, `team-b/catalog`.
- Tag release thể hiện version; có thể thêm tag commit để truy vết.
- Hạn chế quyền push/delete theo namespace khi privilege/format hỗ trợ.
- Không dùng `latest` làm định danh triển khai bất biến.
- Ghi manifest digest sau push; deployment ưu tiên digest đã được duyệt.
- Quy định ai có thể ghi đè tag và xóa image.

**Tag không phải digest.** Tag có thể được cập nhật để trỏ tới manifest khác; digest xác định nội dung manifest/index cụ thể. Tính bất biến phải được bảo vệ bởi quyền, policy và quy trình publish.

## 6. Tạo Docker proxy repository

Proxy cache image từ remote. Ví dụ thiết kế:

~~~text
Name: dockerhub-proxy
Format: Docker
Type: proxy
Remote storage: upstream registry được phê duyệt
Connector: endpoint riêng hoặc reverse proxy host
~~~

Trong UI, chọn Docker **proxy** recipe và nhập remote storage URL theo hướng dẫn Nexus version đang chạy. Với Docker Hub, xác minh remote URL được Sonatype khuyến nghị; không đoán URL từ trang web browser.

### 6.1. Upstream authentication và rate limit

Một số upstream yêu cầu xác thực hoặc giới hạn pull theo tài khoản/IP. Khi cấu hình:

- Dùng account/token riêng nếu upstream yêu cầu.
- Cấp quyền chỉ đọc, scope thấp nhất.
- Không ghi username/password trong README hoặc log.
- Theo dõi rate-limit, 401/403 ở outbound log.
- Tuân thủ điều khoản và chính sách sử dụng của upstream.
- Có kế hoạch rotation và thử lại proxy sau rotation.

Proxy có thể trả image đã cache khi upstream tạm thời không sẵn sàng. Nhưng cache không phải backup dài hạn hoặc bảo đảm mọi tag/digest đã từng được lưu.

### 6.2. Cache và làm mới nội dung

Proxy có thể cache manifest, metadata và layer. Hành vi phụ thuộc cấu hình, cache headers, media type và version:

- Client có thể tiếp tục nhận manifest cache còn hợp lệ.
- Request tag/manifest khác request blob layer.
- Layer đã cache có thể tái sử dụng theo digest.
- Cache miss cần kết nối upstream; lỗi remote có thể làm request thất bại.
- Invalidate Cache không sửa một image nội bộ đã publish sai.

Không mặc định Maximum Metadata Age/Component Age hoạt động giống nhau với mọi Docker version. Kiểm tra cấu hình thực tế và request logs trước khi thay đổi.

## 7. Tạo Docker group repository

Group cung cấp endpoint pull chung khi nhiều nguồn cần được kết hợp. Nếu instance hỗ trợ Docker group:

1. Chọn Docker **group** recipe.
2. Đặt tên, ví dụ `docker-all`.
3. Chọn member repositories Docker tương thích.
4. Sắp member order có chủ đích.
5. Cấu hình connector/reverse proxy endpoint riêng.
6. Cấp quyền đọc trên group cho consumer.
7. Test image path từ từng member qua group.

Ví dụ:

~~~text
docker-all
  1. docker-hosted
  2. dockerhub-proxy
~~~

Hosted thường được đặt trước để ưu tiên image nội bộ. Không để cùng path/tag có bytes khác nhau trong nhiều member mà không có quy tắc rõ.

**Kiểm chứng theo version/edition:** Docker group support, connector behavior và reverse proxy configuration có thể khác nhau theo Nexus Repository version/edition và deployment mode. Kiểm tra recipe có trong instance, đọc tài liệu đúng phiên bản, rồi thử login, manifest, config và layer download. Đừng suy rằng group có thể nhận push chỉ vì hosted member bên trong nhận push.

## 8. Docker client: login, tag, push và pull

### 8.1. Login hosted

~~~bash
docker login registry.example.org:18443
~~~

Nhập username/token qua prompt hoặc secret của CI, tránh truyền password trực tiếp trên command line. Với pipeline:

~~~bash
printf '%s' "$NEXUS_DOCKER_PASSWORD" |
  docker login registry.example.org:18443 \
    --username "$NEXUS_DOCKER_USER" --password-stdin
~~~

Bảo đảm shell không bật trace làm lộ biến; CI masking phải được cấu hình. Developer có thể dùng Docker credential helper.

### 8.2. Tag và push

~~~bash
docker build -t billing:1.4.0 .
docker tag billing:1.4.0 \
  registry.example.org:18443/team-a/billing:1.4.0
docker push registry.example.org:18443/team-a/billing:1.4.0
~~~

Tên image đầy đủ gồm registry host/port, path và tag. Nếu thiếu registry host, Docker có thể hiểu đó là Docker Hub và push nhầm nơi.

### 8.3. Pull qua group/proxy

~~~bash
docker login registry.example.org:18445
docker pull registry.example.org:18445/team-a/billing:1.4.0
docker pull registry.example.org:18445/library/nginx:1.27
~~~

Hai lệnh có thể được đáp ứng bởi hosted hoặc proxy tùy group configuration. Muốn khẳng định nguồn, kiểm tra member content/log và digest chứ không chỉ nhìn command.

### 8.4. Kiểm tra image và manifest

~~~bash
docker image inspect registry.example.org:18445/team-a/billing:1.4.0
docker buildx imagetools inspect registry.example.org:18445/team-a/billing:1.4.0
~~~

Các lệnh hiển thị image config hoặc manifest tùy tool version. Lưu **digest do registry trả về**, ghi rõ digest của manifest hay index. Local image ID không nhất thiết bằng registry manifest digest; đây là định danh ở các lớp khác nhau.

## 9. Authentication, RBAC và TLS

Docker Registry API thường dùng challenge/auth flow: client nhận `401` cùng `WWW-Authenticate`, sau đó lấy bearer token theo realm registry trả về. Vì vậy reverse proxy đổi hostname/HTTPS hoặc rewrite header có thể làm token flow lỗi dù login UI thành công.

| Principal | Quyền mục tiêu | Không nên cấp mặc định |
|---|---|---|
| Developer | Pull từ group/proxy được duyệt | Push/delete mọi image |
| CI publisher | Push vào hosted/path được giao | Nexus admin |
| Deployment node | Pull từ group/hosted | Push |
| Security/audit | Read metadata/report theo scope | Edit/delete |
| Nexus admin | Quản trị repo, role, connector, storage | Token admin trong workload |

RBAC, repository privileges và content selectors có thể giúp phân quyền; cần kiểm thử phạm vi Registry API bao gồm manifest, tag và blob. Quyền đọc group có thể cho phép đọc content qua group endpoint. Không đưa repository mật vào group công cộng.

TLS checklist:

- HTTPS ở endpoint Docker mà client dùng.
- Certificate chain có hostname/SAN phù hợp và được Docker host tin cậy.
- Reverse proxy chuyển Host và forwarded headers theo tài liệu Sonatype.
- Body limit và timeout đủ cho layer lớn.
- Không dùng insecure registry để chữa lỗi certificate.
- Kiểm soát TLS outbound tới upstream proxy.

Khi có lỗi x509, sửa CA chain, SAN và trust store; không tắt TLS verification.

## 10. Storage, layers, cleanup và backup

Docker image gồm manifest, config và layer blobs. Nhiều image có thể chia sẻ layer; dung lượng logic theo tag không bằng tổng bytes duy nhất trong blob store.

| Thành phần | Ý nghĩa |
|---|---|
| Manifest | Liệt kê config và các layer |
| Image config | Metadata, entrypoint, env, history |
| Layer blob | Nội dung filesystem layer |
| Tag | Tên có thể trỏ tới manifest |
| Digest | Hash của manifest/index hoặc blob |
| Blob store | Storage phía Nexus cho bytes |

### 10.1. Retention và cleanup

Cleanup cần tính đến release đang chạy/rollback, tag tạm, multi-platform manifests, shared layers, proxy cache và khả năng upstream xóa hoặc đổi tag. Retention phải khớp SLA/backup/khôi phục.

Nexus cleanup policy/task và cách thu hồi dung lượng phụ thuộc format/version/edition. Dùng cơ chế Sonatype hỗ trợ; không xóa blob/manifest trực tiếp bằng filesystem hoặc database. Trước cleanup production, xác định rollback window và kiểm thử restore.

### 10.2. Backup và restore

Backup Nexus cần tính nhất quán database, blob store và cấu hình theo phương pháp được hỗ trợ. Snapshot riêng một thư mục blob store không mặc nhiên đủ khôi phục registry. Thử restore trong môi trường cô lập và kiểm tra:

- Hosted manifest/config/layers truy cập được.
- Tag/digest vẫn trỏ đúng nội dung.
- Consumer pull với quyền thực tế.
- Group members/connectors và proxy upstream đúng.
- Pipeline resolve image mong đợi.

## 11. Ma trận kiểm thử

| Kiểm thử | Hosted | Proxy | Group |
|---|---|---|---|
| Login | Publisher/reader theo quyền | Reader theo policy | Reader |
| Push image mới | Đúng publisher | Không dùng làm đích | Không dùng làm đích |
| Pull image có sẵn | Có | Nếu cache/remote có | Từ member phù hợp |
| Pull image upstream | Không phải mục đích | Có nếu upstream cho phép | Nếu proxy là member |
| Kiểm tra digest | So với digest publish | So upstream/cache | So member và response |
| Sai quyền | 401/403 theo auth/RBAC | 401/403 hoặc remote auth | Kiểm tra group/member |

### 11.1. Bài lab

Endpoint lab minh họa:

~~~text
docker-hosted  -> registry.example.org:18443
docker-proxy   -> registry.example.org:18444
docker-group   -> registry.example.org:18445
~~~

**Bài A — Hosted**

1. Tạo Docker hosted và connector lab.
2. Tạo publisher account quyền tối thiểu.
3. Login, build và push image path/tag riêng.
4. Pull lại bằng consumer read-only.
5. Ghi manifest digest.

**Bài B — Proxy**

1. Tạo Docker proxy trỏ tới upstream được phép.
2. Cấu hình credentials nếu remote yêu cầu.
3. Pull image/tag lần đầu, quan sát outbound request/cache.
4. Pull lại để kiểm tra cache behavior.
5. Đối chiếu digest và log.

**Bài C — Group**

1. Tạo group gồm hosted và proxy nếu instance hỗ trợ.
2. Đặt member order có chủ đích.
3. Expose group qua connector/reverse proxy.
4. Pull một image hosted và một image upstream qua group.
5. Đối chiếu member repository, request log và digest.
6. Xác nhận account chỉ pull không thể push vào group.

**Bài D — Reverse proxy/TLS**

1. Cấu hình hostname lab riêng.
2. Kiểm tra DNS/certificate từ máy Docker client.
3. Login và pull/push theo mục tiêu.
4. Khi lỗi, lưu WWW-Authenticate, HTTP status, Host/forwarded headers và reverse proxy log.
5. Khôi phục cấu hình chuẩn và kiểm thử mà không dùng insecure registry.

### 11.2. Tiêu chí PASS

- Phân biệt đúng hosted, proxy và group.
- Publisher chỉ push vào hosted được cấp quyền.
- Consumer pull đúng image qua group/proxy.
- Connector port hoặc reverse proxy route khớp URL client.
- TLS và bearer-token challenge hoạt động.
- Xác định đúng image path, tag và manifest digest.
- Kiểm tra được cache/upstream behavior.
- Cleanup/backup không làm mất image cần thiết.
- Không có secret trong source, log hoặc image metadata.

## 12. Troubleshooting

| Triệu chứng | Nguyên nhân thường gặp | Kiểm tra |
|---|---|---|
| `unauthorized: authentication required` | Login sai host/port, token realm URL không tới được | Docker login, WWW-Authenticate, reverse proxy |
| HTTP 401 liên tục | User/token sai, Host header hoặc auth flow lỗi | Auth challenge, TLS và Nexus log |
| HTTP 403 khi push | User thiếu privilege upload | Nexus role/privilege, hosted target |
| `denied: requested access to the resource is denied` | Namespace/path hoặc quyền push sai | Registry host, image path, account |
| `manifest unknown` | Tag/manifest không tồn tại hoặc sai path | Kiểm tra manifest/tag ở member và remote |
| `blob unknown` hoặc layer upload/download lỗi | Blob cache/storage hoặc upload bị cắt | Blob requests, logs, storage, proxy limits |
| `manifest invalid` | Manifest/media type không hỗ trợ hoặc bị biến đổi | Client/build version và media type |
| `x509: certificate signed by unknown authority` | Docker daemon không tin CA/certificate | CA store, SAN và TLS chain |
| Login thành công nhưng push thất bại | Auth đạt nhưng thiếu quyền hoặc push nhầm group/proxy | Hosted endpoint và RBAC |
| Pull qua group ra image không mong muốn | Member order, cùng path/tag tồn tại nhiều nguồn | Group order và digest từng member |
| Upstream image mới nhưng proxy vẫn trả cũ | Cache/metadata age hoặc upstream đổi tag | Cache policy, invalidate cache, outbound log |
| Upload image lớn bị 413/timeout | Reverse proxy body limit, timeout hoặc storage pressure | Proxy limits, ingress logs, blob store |
| Nexus hết dung lượng | Blob store tăng, cleanup/compact chưa đủ | Storage metrics, cleanup task, capacity plan |

### 12.1. Quy trình điều tra

1. Ghi endpoint host/port, image path/tag/digest, thời gian và client version.
2. Xác định thao tác là login, push, pull, manifest hay blob.
3. Đọc status, response body và WWW-Authenticate.
4. Đối chiếu Nexus request log và reverse proxy log.
5. Kiểm tra repository type, connector, group order, role và path.
6. Với proxy, kiểm tra remote URL, outbound logs, cache và rate limit.
7. Với image tải về, so manifest digest và platform; không chỉ so tag.
8. Thử lại trên image lab sau khi sửa endpoint/policy/quyền.
9. Không xóa blob/cache thủ công và không tắt TLS verification.

## 13. Checklist trước production

| Hạng mục | Câu hỏi |
|---|---|
| Topology | Image nào hosted, upstream nào proxy, consumer nào dùng group? |
| Namespace | Có naming convention theo team/service? |
| Endpoint | Connector port hay reverse proxy/subdomain; ai vận hành DNS/TLS? |
| Authentication | Publisher, developer, cluster pull dùng account nào? |
| RBAC | Ai push, pull, delete? Image nhạy cảm cách ly ra sao? |
| Group order | Member nào được ưu tiên? Có trùng path/tag? |
| Upstream | Remote URL, credential, rate limit và routing policy? |
| Cache | Metadata/component/negative cache đã phù hợp? |
| Storage | Blob capacity, growth, monitoring và alert? |
| Cleanup | Giữ release/rollback bao lâu? |
| Backup | Database/blob/config được backup và restore thử thế nào? |
| Supply chain | Có digest pinning, SBOM, signature/attestation và scan? |
| Operations | Có dashboard, logs, runbook và owner? |

## 14. Câu hỏi tự kiểm tra

1. **Docker hosted dùng để làm gì?** Nhận image do tổ chức build và publish.
2. **Docker proxy dùng để làm gì?** Cache image từ upstream theo nhu cầu.
3. **Docker group dùng để làm gì?** Endpoint pull tổng hợp từ member khi version/topology hỗ trợ.
4. **Có push vào group/proxy không?** Publish vào hosted cụ thể.
5. **Connector port và reverse proxy khác gì?** Một mô hình phân biệt registry bằng port, mô hình kia bằng hostname/route.
6. **401 và 403 khác nhau thế nào?** 401 liên quan auth/challenge; 403 thường là identity đã biết nhưng không được phép thao tác, cần xem thêm reverse proxy.
7. **Tag `1.4.0` có bảo đảm image bất biến?** Không; ghi digest và bảo vệ quyền push.
8. **Một image gồm những gì?** Manifest/index, config và layer blobs.
9. **Vì sao không xóa blob bằng filesystem?** Có thể làm hỏng metadata/index và layer sharing; dùng supported cleanup/restore.
10. **Login thành công nhưng push 403 vì sao?** Account thiếu write privilege hoặc endpoint sai.
11. **Group pull ra image sai nguồn cần kiểm tra gì?** Member order, nội dung member, path/tag và digest.
12. **Proxy cache hit có cần gọi upstream mỗi lần?** Không, tùy cache validity/refresh policy.

## Tài liệu tham khảo chính thức

- [Sonatype – Docker Repositories](https://help.sonatype.com/en/docker-repositories.html): Docker hosted/proxy/group và thuộc tính repository.
- [Sonatype – Docker Registry Configuration](https://help.sonatype.com/en/docker-registry-configuration.html): connector, reverse proxy và Docker client endpoint.
- [Sonatype – Repository Types](https://help.sonatype.com/en/repository-types.html): hosted, proxy và group.
- [Sonatype – Routing Rules](https://help.sonatype.com/en/routing-rules.html): giới hạn remote path trên proxy.
- [Sonatype – Repository Actions](https://help.sonatype.com/en/repository-actions.html): invalidate cache và repository actions.
- [Docker – Registry authentication](https://docs.docker.com/reference/api/registry/auth/): bearer token challenge/auth flow.
- [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec): registry API, manifest và blob.
- [OCI Image Specification](https://github.com/opencontainers/image-spec): image manifest, config, layers và digest.

*Tên repo, host, connector port, image path và tag là ví dụ. Khả năng Docker group, connector/reverse proxy và cache thay đổi theo Nexus version/edition. Trước khi áp dụng production, đối chiếu tài liệu đúng instance và kiểm thử pull/push bằng Docker client thực tế.*
