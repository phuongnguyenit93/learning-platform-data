# Chẩn đoán container push hoặc pull không đúng endpoint

Khi Docker hoặc Podman không push/pull được image qua Sonatype Nexus Repository, nguyên nhân thường nằm ở địa chỉ registry mà client sử dụng, kiểu Docker routing của repository, cấu hình reverse proxy, hoặc việc phân biệt hosted, proxy và group repository. Một hostname có thể mở được giao diện Nexus nhưng chưa chắc là endpoint Docker; cổng `8081` phục vụ giao diện và API quản trị cũng không tự động là cổng registry.

Bài học này hướng dẫn lần theo request từ lệnh `docker login`, `docker pull` hoặc `docker push` tới đúng Docker repository. Bạn sẽ xác định routing mode, kiểm tra DNS/TLS/port và `/v2/`, xác minh hosted/proxy/group, rồi phân tích các dấu hiệu như `unauthorized`, `manifest unknown`, `connection refused`, redirect sai hoặc layer upload bị treo. Các ví dụ dùng tên miền giả `nexus.example.com`; hãy thay bằng hostname và repository thực tế của môi trường.

## 1. Hiểu đường đi của một Docker request

Docker Registry API sử dụng endpoint gốc `/v2/`. Client gửi request tới registry hostname và port; Nexus hoặc reverse proxy phải định tuyến request đó tới đúng Docker repository. Image reference chứa thêm namespace, tên image và tag/digest.

```mermaid
flowchart TD
    C[Docker hoặc Podman client] --> DNS[DNS phân giải hostname]
    DNS --> TLS[TLS và cổng registry]
    TLS --> RP[Reverse proxy / connector]
    RP --> ROUTE[Docker routing mode]
    ROUTE --> REPO[Hosted, proxy hoặc group repository]
    REPO --> AUTH[Bearer token và quyền repository]
    AUTH --> API[Docker Registry API /v2/]
    API --> BLOB[Manifest và image layers]
```

Có ba phần của image reference cần đọc riêng:

- **Registry endpoint:** hostname và có thể có port, ví dụ `nexus.example.com:18444`.
- **Repository path và image path:** tùy routing mode, tên repository có thể nằm trong path; tiếp theo là namespace và tên image.
- **Tag hoặc digest:** ví dụ `:1.4.2` hoặc `@sha256:...`; tag mặc định là `latest` nếu bỏ qua.

Nếu thiếu hostname registry ở đầu image reference, Docker thường hiểu image thuộc Docker Hub. Ví dụ `team/api:1.4` không có nghĩa là `nexus.example.com/team/api:1.4`; client có thể đang truy cập `docker.io`.

## 2. Phân biệt hosted, proxy và group trước khi chọn endpoint

| Loại repository | Mục đích | Luồng thường dùng |
|---|---|---|
| Docker hosted | Lưu image do tổ chức build và phát hành | `docker push`; có thể `docker pull` trực tiếp |
| Docker proxy | Cache image từ registry upstream như Docker Hub hoặc registry khác | `docker pull`; không push trực tiếp vào proxy repository |
| Docker group | Gom hosted/proxy members dưới một endpoint cho client pull | `docker pull`; với Nexus Repository Pro có thể cấu hình deployment to group để publish qua group |

Trong mô hình thông thường, pipeline push vào hosted repository, còn máy build/runtime pull qua group repository để truy cập cả image nội bộ và image upstream. Không dùng endpoint proxy làm đích push. Nexus Repository Pro có tính năng Deployment to Group Repositories cho Docker và npm: khi cấu hình group, một hosted repository được chỉ định để nhận nội dung publish. Chỉ áp dụng luồng push qua group khi entitlement và cấu hình này thực sự có trong hệ thống.

Ví dụ mô hình:

```mermaid
flowchart LR
    CI[Pipeline build] -->|push| H[ docker-hosted ]
    R[Runtime / Kubernetes] -->|pull| G[ docker-group ]
    G --> H
    G --> P[ docker-proxy ]
    P --> U[Upstream registry]
```

Trước khi thay đổi DNS hoặc quyền, hãy xác nhận repository cần truy cập là `docker-hosted`, `docker-proxy` hay `docker-group`, và request đang được thiết kế để push hay pull. Nhiều lỗi “sai endpoint” thực chất là client đang dùng đúng hostname nhưng sai loại repository.

## 3. Bốn cách định tuyến Docker trong Nexus

Nexus Repository hỗ trợ các cách công bố Docker repository dưới đây. Tên và URL mà client sử dụng phụ thuộc routing mode được bật trong cấu hình repository.

| Routing mode | Image reference minh họa | Cách Nexus chọn repository |
|---|---|---|
| Path-based routing | `nexus.example.com/docker-group/library/alpine:3.20` | Tên repository nằm ngay sau hostname trong path |
| Port connector | `nexus.example.com:18443/library/alpine:3.20` | Port đã gán cho Docker repository/group |
| Subdomain connector | `docker-group.nexus.example.com/library/alpine:3.20` | Subdomain được ánh xạ tới repository |
| Reverse proxy mapping | `docker.example.com/library/alpine:3.20` | Reverse proxy ánh xạ port hoặc hostname tới base path của repository |

### 3.1. Path-based routing

Path-based routing được giới thiệu từ Nexus Repository 3.83.0 và là phương thức được Sonatype ưu tiên. Tên repository được đưa vào image path. Ví dụ:

```bash
docker login nexus.example.com
docker pull nexus.example.com/docker-group/library/alpine:3.20
docker tag my-api:1.4.2 nexus.example.com/docker-hosted/payments/my-api:1.4.2
docker push nexus.example.com/docker-hosted/payments/my-api:1.4.2
```

Trong URL của Docker client, bỏ đoạn `/repository/`. Ví dụ `nexus.example.com/docker-hosted/...` là path-based syntax; `nexus.example.com/repository/docker-hosted/...` là context path kiểu truy cập repository thông thường và có thể làm Docker authentication/routing thất bại. Khi Nexus proxy tới một Nexus khác, trường Remote Storage URL vẫn phải dùng URL repository đầy đủ theo chuẩn, gồm `/repository/{repository_name}/`.

Path-based routing chỉ được bật khi tạo hoặc sửa cấu hình Docker repository. Hãy kiểm tra từng repository/group được client gọi đã chọn đúng routing mode. Nexus Repository Cloud chỉ hỗ trợ path-based routing; port connector và subdomain connector không được hỗ trợ trên Cloud.

### 3.2. Port connector

Với port connector, mỗi Docker repository hoặc group có một HTTP/HTTPS port riêng được cấu hình trong Nexus. Ví dụ:

```bash
docker login nexus.example.com:18444
docker push nexus.example.com:18444/payments/my-api:1.4.2

docker login nexus.example.com:18443
docker pull nexus.example.com:18443/library/alpine:3.20
```

Trong ví dụ, `18444` là connector của hosted repository và `18443` là connector của group repository. Hãy dùng đúng port đã lưu trong cấu hình Nexus; cổng UI mặc định `8081` không thay thế connector. Port phải được mở trên firewall, publish từ container/VM và được load balancer hoặc NAT chuyển tới Nexus đúng cách.

Port connector là phương thức legacy. Sonatype khuyến nghị giới hạn dưới 20 connector trên một instance vì mỗi connector tiêu thụ tài nguyên để lắng nghe port. Từ Nexus Repository 3.94.0, giao diện có thể gợi ý port đang khả dụng tại thời điểm kiểm tra; việc gợi ý không tự cấu hình firewall, reverse proxy, load balancer hay Kubernetes Service.

### 3.3. Subdomain connector

Subdomain connector dùng một subdomain riêng cho từng Docker repository, ví dụ:

```bash
docker login docker-hosted.nexus.example.com
docker push docker-hosted.nexus.example.com/payments/my-api:1.4.2

docker login docker-group.nexus.example.com
docker pull docker-group.nexus.example.com/library/alpine:3.20
```

DNS phải trỏ subdomain về Nexus hoặc reverse proxy phù hợp; chứng thư TLS phải hợp lệ cho các hostname đó. Trong cấu hình Docker repository, bật Allow Subdomain Routing và nhập đúng tên subdomain, không nhập cả FQDN. Subdomain connector yêu cầu entitlement Nexus Repository phù hợp và không có trong Nexus Repository Cloud.

### 3.4. Reverse proxy remap port hoặc hostname

Reverse proxy có thể ánh xạ một port hoặc hostname tới base path repository ở phía Nexus. Ví dụ:

```text
https://nexus.example.com:8086
    -> http://nexus.example.com:8081/repository/docker-hosted-project

https://project-push.example.com
    -> http://nexus.example.com:8081/repository/docker-hosted-project
```

Trong kiểu này, client dùng hostname/port do proxy công bố; reverse proxy tự thêm base path nội bộ. Repository không cần cấu hình connector/subdomain riêng cho trường hợp remap đó. Đây là cấu hình reverse proxy, không phải path-based routing của Nexus.

Reverse proxy phải chuyển tiếp đầy đủ request registry API, giữ nguyên method/body và các header cần thiết, không redirect `/v2/` sang trang UI hoặc trang đăng nhập HTML. Với upload layer lớn, kiểm tra request buffering, timeout và giới hạn body. Forwarded host/proto/port cần phản ánh URL bên ngoài để các URL được trả trong response không trỏ về hostname hoặc scheme nội bộ.

### Chọn một routing mode nhất quán

Sonatype ghi rõ chỉ một routing method được sử dụng tại một thời điểm; không trộn các kiểu routing trong cùng phương án cấu hình. Khi chuyển từ port/subdomain sang path-based routing, hãy tạo repository/group mới cùng routing mode để client chuyển dần, hoặc lên kế hoạch cutover có kiểm soát. Không đổi routing mode giữa lúc pipeline và runtime vẫn dùng URL cũ.

## 4. `docker login` phải trỏ tới registry root

Với port connector, lệnh login có dạng:

```bash
docker login nexus.example.com:18444
```

Với subdomain connector:

```bash
docker login docker-hosted.nexus.example.com
```

Với path-based routing, login vào hostname gốc:

```bash
docker login nexus.example.com
```

Không thêm context path như `nexus.example.com/repository/docker-hosted` vào `docker login`. Docker Registry API gọi `/v2/` ở registry root; context path sai có thể khiến request xác thực tới sai endpoint. Docker lưu credential trong `~/.docker/config.json` và cần login riêng cho từng repository/group endpoint được truy cập khi dùng các port hoặc subdomain khác nhau.

Nexus cần bật **Docker Bearer Token Realm** trong Settings → Realms để Docker Engine, Docker Desktop hoặc Podman truy cập Docker repository. Realm này cũng cần cho anonymous pull. Nếu cho phép anonymous pull, kiểm tra cả cấu hình anonymous access toàn cục, cài đặt cho từng repository/group và quyền `nx-view`/`read` tương ứng. Đừng bật anonymous access toàn cục chỉ để né lỗi xác thực của pipeline.

## 5. Quy trình chẩn đoán từ client tới Nexus

### Bước 1: Ghi lại image reference đầy đủ

Trước khi sửa cấu hình, ghi lại nguyên văn:

- Lệnh `docker login`, `docker pull` hoặc `docker push` đã chạy.
- Registry hostname, port, repository path, namespace, image name, tag hoặc digest.
- Docker Engine/CLI hoặc Podman version và môi trường chạy (máy dev, CI runner, Kubernetes node).
- Thời điểm, HTTP status/error message và phần log đã loại bỏ credential.
- Repository đích mong muốn trong Nexus và routing mode hiện tại.

Ví dụ `docker push payments/api:1.4` có thể đang push tới Docker Hub vì không có registry hostname. Image reference cần chỉ rõ registry:

```bash
docker tag payments/api:1.4 nexus.example.com:18444/payments/api:1.4
docker push nexus.example.com:18444/payments/api:1.4
```

### Bước 2: Kiểm tra DNS, port và TLS

Từ đúng máy chạy Docker daemon hoặc CI runner, xác minh hostname phân giải tới IP dự kiến và port có thể kết nối. Trên Linux có thể dùng `getent hosts`, `nslookup`, `nc -vz` hoặc `openssl s_client`; trên Windows có thể dùng `Resolve-DnsName` và `Test-NetConnection`.

```powershell
Resolve-DnsName nexus.example.com
Test-NetConnection nexus.example.com -Port 18444
```

Kiểm tra certificate chain, SAN/hostname, ngày hiệu lực và CA trust store mà Docker daemon sử dụng. Nếu proxy kết thúc TLS, certificate phải khớp hostname bên ngoài. Nếu dùng CA nội bộ, cài CA đó vào trust store theo hướng dẫn của hệ điều hành/Docker Engine. Không coi việc mở được UI bằng trình duyệt là bằng chứng Docker daemon tin cậy cùng certificate.

### Bước 3: Thử registry API `/v2/`

Gọi endpoint gốc đúng theo routing mode:

```bash
# Port connector
curl -i https://nexus.example.com:18444/v2/

# Path-based routing: registry API vẫn bắt đầu tại /v2/ trên hostname gốc
curl -i https://nexus.example.com/v2/
```

Một response `200 OK` có thể xuất hiện khi endpoint cho phép truy cập phù hợp. Với repository yêu cầu xác thực, `401 Unauthorized` kèm `WWW-Authenticate: Bearer ...` có thể là challenge bình thường để client lấy token. Những dấu hiệu sau gợi ý request chưa tới đúng Docker endpoint:

- `404` kèm HTML hoặc trang giao diện Nexus: proxy đang gửi `/v2/` tới web UI hoặc rewrite sai path.
- `301/302` sang trang đăng nhập hoặc hostname khác: kiểm tra redirect, base URL và forwarded headers.
- `502/504`: reverse proxy không kết nối được upstream hoặc timeout khi upload/download.
- `connection refused`/timeout: port chưa được mở, connector không lắng nghe, DNS sai hoặc network policy chặn.
- Lỗi certificate: hostname, CA chain hoặc TLS termination không khớp.

`curl` xác minh đường đi HTTP/TLS; nó không thay thế phép thử `docker pull`/`push`, vì Docker còn thực hiện token exchange, manifest và blob upload/download.

### Bước 4: Đối chiếu routing mode với URL

Mở Settings → Repositories và kiểm tra Docker repository/group đang được client sử dụng. Xác nhận:

1. Routing mode là path-based, port connector, subdomain hay reverse proxy mapping.
2. Repository/group đã bật đúng mode và port/subdomain đúng giá trị.
3. URL trong lệnh Docker khớp mode đó; không thêm hoặc bỏ tên repository sai vị trí.
4. DNS, firewall, Kubernetes Service/Ingress, load balancer và reverse proxy chuyển request tới đúng listener.
5. Không còn URL cũ trong pipeline variable, Helm values, Kubernetes Secret, deployment manifest hoặc cache cấu hình của runner.

Nếu dùng reverse proxy, kiểm tra `/v2/` và các đường dẫn `/v2/<name>/...` đều được chuyển tiếp tới cùng repository. Tránh chỉ kiểm tra request đầu tiên; manifest/layer request tiếp theo có thể dùng `Location` URL được trả về trong response.

### Bước 5: Kiểm tra repository type và quyền

- Pull từ hosted repository hoặc group có quyền đọc phù hợp.
- Pull từ proxy repository cần proxy Online, remote URL/upstream truy cập được và quyền `read`.
- Push thông thường cần hosted repository và quyền `add`/`edit` theo thao tác.
- Push qua group chỉ dùng khi Nexus Repository Pro có cấu hình Deployment to Group Repositories và group đã chọn hosted member để nhận artifact.
- Docker Bearer Token Realm phải nằm trong Active Realms; anonymous pull cần cấu hình global và repository-level tương ứng.

Nếu login thành công nhưng push/pull vẫn bị từ chối, kiểm tra user/service account, privilege repository-view, token challenge và quyền trên repository thực sự nhận request. `docker login` chỉ chứng minh credential được chấp nhận ở bước xác thực; nó không đảm bảo user có quyền đọc hoặc ghi image.

### Bước 6: Kiểm tra manifest, tag và layer

Nếu endpoint trả lời được nhưng pull báo `manifest unknown` hoặc `not found`, kiểm tra image name, namespace, tag/digest và repository member chứa image. Không suy luận rằng tag tồn tại chỉ vì component cùng tên xuất hiện trong UI.

Nếu push bắt đầu upload nhưng lỗi ở một layer hoặc manifest:

- Kiểm tra disk/blob store còn dung lượng và Nexus log có lỗi ghi blob không.
- Kiểm tra reverse proxy timeout, request body buffering, upload size limit và kết nối giữa proxy với Nexus.
- Kiểm tra `Location` header trong response upload có hostname, scheme và port truy cập được từ client không.
- Kiểm tra tag/deployment policy và quyền `add/edit`.
- Nếu lỗi chỉ xảy ra với image lớn, so sánh thời gian upload và kích thước layer để tìm timeout hoặc giới hạn body.

## 6. Ví dụ thực hành: tách endpoint push và pull

Giả sử Nexus self-hosted có hai repository:

- `docker-hosted`: nơi pipeline publish image nội bộ, connector HTTPS port `18444`.
- `docker-group`: group gồm `docker-hosted` và `docker-proxy`, connector HTTPS port `18443`.

Pipeline build và publish:

```bash
docker build -t payments-api:1.4.2 .
docker login nexus.example.com:18444
docker tag payments-api:1.4.2 nexus.example.com:18444/payments/payments-api:1.4.2
docker push nexus.example.com:18444/payments/payments-api:1.4.2
```

Runtime pull qua group:

```bash
docker login nexus.example.com:18443
docker pull nexus.example.com:18443/payments/payments-api:1.4.2
docker pull nexus.example.com:18443/library/alpine:3.20
```

Nếu nhóm dùng path-based routing thay cho port connector, cấu hình routing mode tương ứng cho repository/group và chuyển URL client, ví dụ:

```bash
docker login nexus.example.com
docker push nexus.example.com/docker-hosted/payments/payments-api:1.4.2
docker pull nexus.example.com/docker-group/payments/payments-api:1.4.2
docker pull nexus.example.com/docker-group/library/alpine:3.20
```

Không trộn hai ví dụ trong cùng cấu hình repository. Khi đổi từ port connector sang path-based, cần cập nhật đồng bộ các pipeline và runtime manifest sang endpoint mới.

Nếu dùng Nexus Repository Pro Deployment to Group Repositories, hãy cấu hình group để `docker-hosted` nhận nội dung publish. Khi đó một endpoint group có thể phục vụ cả push và pull; xác minh tính năng entitlement và repository nhận publish trước khi chuyển pipeline.

## 7. Ma trận lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Image bị pull từ Docker Hub thay vì Nexus | Image reference thiếu registry hostname | Kiểm tra phần đầu image reference; tag lại với hostname Nexus đầy đủ |
| UI Nexus mở được nhưng `docker login` thất bại | Dùng port UI thay connector; Docker Bearer Token Realm chưa bật; TLS sai | Kiểm tra port/mode, `/v2/` challenge, realm và certificate |
| `404` hoặc HTML khi gọi `/v2/` | URL/rewrite sai, request tới UI hoặc repository path không khớp | Kiểm tra routing mode, reverse proxy location và base path |
| `unauthorized: authentication required` | Credential không được gửi, sai account hoặc token challenge không hoàn tất | Login đúng endpoint; kiểm tra realm và credential của Docker daemon |
| `denied: requested access to the resource is denied` | Thiếu quyền ghi, push vào proxy hoặc sai hosted/group endpoint | Kiểm tra repository type, role và Deployment to Group nếu dùng group |
| Pull báo `manifest unknown` | Sai repository path, namespace, tag/digest hoặc image chưa được publish | Kiểm tra Browse, image reference và tag thực tế |
| `connection refused` | Connector chưa lắng nghe hoặc port không được publish/mở | Kiểm tra Nexus connector, firewall, container port mapping và Service |
| `i/o timeout` | DNS/network route sai, proxy upstream timeout hoặc port bị chặn | Kiểm tra từ chính runner/node; đối chiếu proxy và network policy |
| `x509: certificate signed by unknown authority` | Docker daemon không tin CA hoặc thiếu intermediate certificate | Cài CA chain đúng vào trust store của daemon; kiểm tra SAN và hostname |
| Push upload layer bị treo hoặc `502/504` | Timeout, buffering, body limit hoặc upstream mất kết nối | Kiểm tra proxy timeout/buffering, `Location` header và Nexus log |
| Push thành công nhưng pull qua group không thấy image | Hosted repository chưa là member của group hoặc sai group endpoint | Kiểm tra member list, routing và repository chứa image |
| Một số image pull được, image khác không | Tag/namespace khác, manifest list/architecture hoặc proxy cache | Kiểm tra manifest, tag, kiến trúc và remote proxy status |

## 8. Checklist xác nhận endpoint đúng

- [ ] Ghi lại đầy đủ lệnh Docker/Podman và image reference.
- [ ] Xác định repository mong muốn là hosted, proxy hay group.
- [ ] Xác nhận routing mode và endpoint trong cấu hình Nexus.
- [ ] `docker login` dùng hostname/port hoặc subdomain đúng; không thêm context path không hợp lệ.
- [ ] DNS phân giải đúng và port truy cập được từ Docker daemon/CI runner.
- [ ] TLS certificate hợp lệ và được Docker daemon tin cậy.
- [ ] Request `GET /v2/` tới registry API, không tới trang UI hoặc endpoint khác.
- [ ] Docker Bearer Token Realm được bật; anonymous access chỉ bật khi có yêu cầu và được giới hạn.
- [ ] Push tới hosted repository hoặc group có Deployment to Group Repositories được cấu hình.
- [ ] Pull từ group/proxy đúng member và đúng tag/digest.
- [ ] Reverse proxy giữ method/body/headers, không rewrite sai path và timeout đủ cho layer lớn.
- [ ] Pipeline, Helm chart, Kubernetes manifest và runner variable đều dùng cùng endpoint đã thống nhất.
- [ ] Kiểm thử pull bằng tag và digest; kiểm thử push image nhỏ trước khi xác minh image lớn.

## 9. Mẫu biên bản xử lý sự cố endpoint

| Trường | Thông tin cần ghi |
|---|---|
| Thời điểm và môi trường | Thời gian, CI runner/cluster/máy dev và phiên bản client |
| Image reference | Registry, repository path, namespace, image, tag/digest |
| Repository Nexus | Tên, loại hosted/proxy/group, member list nếu là group |
| Routing | Path-based, port, subdomain hoặc reverse proxy; URL client và URL upstream |
| Network/TLS | DNS/IP, port, certificate issuer/SAN/expiry và kết quả kết nối |
| Registry API | Status và header của `GET /v2/`; che token và thông tin nhạy cảm |
| Authentication | Realm, tài khoản/service account và kết quả login; không lưu mật khẩu/token |
| Kết quả | Push/pull, manifest, layer, thời gian và lỗi cuối cùng |
| Nguyên nhân và khắc phục | Cấu hình sai, endpoint cũ, quyền, proxy, TLS hoặc repository type |
| Xác minh sau sửa | Pull theo tag/digest, push thử và kết quả pipeline |

Một endpoint chỉ được coi là đúng khi request `/v2/` đến đúng Docker repository, client nhận được challenge/token phù hợp, và thao tác pull/push thực tế hoàn tất với image mong muốn. Việc trang UI Nexus mở được hoặc `docker login` trả thành công chưa đủ để chứng minh toàn bộ luồng registry đã hoạt động.

## Tài liệu tham khảo

- [Sonatype: Docker Registry](https://help.sonatype.com/en/docker-registry.html) — routing mode, path-based routing, port connector, URL image và giới hạn connector.
- [Sonatype: Docker Authentication](https://help.sonatype.com/en/docker-authentication.html) — Docker Bearer Token Realm, `docker login`, context path và anonymous pull.
- [Sonatype: Docker Reverse Proxy Strategies](https://help.sonatype.com/en/docker-repository-reverse-proxy-strategies.html) — ánh xạ port/subdomain qua reverse proxy và ví dụ cấu hình.
- [Sonatype: Hosted Repository for Docker](https://help.sonatype.com/en/hosted-repository-for-docker.html) — cấu hình hosted repository và deployment policy.
- [Sonatype: Proxy Repository for Docker](https://help.sonatype.com/en/proxy-repository-for-docker.html) — cấu hình Docker proxy repository.
- [Sonatype: Pushing Images](https://help.sonatype.com/en/pushing-images.html) — tag/push image, connector port và pull qua group.
- [Sonatype: Nexus Repository Pro Features](https://help.sonatype.com/en/nexus-repository-pro-features.html) — Deployment to Group Repositories cho Docker/npm.
- [Sonatype: Run Behind a Reverse Proxy](https://help.sonatype.com/en/run-behind-a-reverse-proxy.html) — forwarded headers và cấu hình reverse proxy tổng quát.
