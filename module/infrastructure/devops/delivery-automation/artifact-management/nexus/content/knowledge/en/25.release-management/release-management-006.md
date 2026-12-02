# Tổ chức điểm truy cập cho bên sử dụng sau khi phát hành

> **Chương:** Quản lý phát hành  
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS — học vận hành Sonatype Nexus Repository để quản lý, phân phối và kiểm soát artifact trong chuỗi build/phát hành; gồm hosted/proxy/group repository, Maven, npm, Docker registry, retention, quyền truy cập, CI/CD, sao lưu và xử lý sự cố.

## Mục tiêu học tập

Sau bài này, bạn có thể:
1. Thiết kế một điểm truy cập ổn định cho developer, CI và môi trường triển khai sau khi artifact được phát hành.
2. Chọn hosted, proxy hoặc group repository phù hợp với nhu cầu consumer.
3. Tổ chức hostname, reverse proxy, TLS, URL path và quy ước endpoint thành hợp đồng tiêu thụ rõ ràng.
4. Cấu hình các client Maven, npm, Docker, NuGet, PyPI, Go và Raw theo đúng endpoint đọc.
5. Tách điểm truy cập nội bộ, đối tác và công khai; áp dụng authentication, authorization và network policy phù hợp.
6. Quản lý thay đổi endpoint, migration, versioning và deprecation mà không làm hỏng consumer.
7. Theo dõi khả năng truy cập, cache, lỗi xác thực và tính sẵn sàng của điểm phân phối.

## 1. Điểm truy cập sau phát hành là gì?

Sau khi CI publish artifact vào hosted repository và release được duyệt, consumer cần một địa chỉ ổn định để tìm, tải và xác minh artifact. Địa chỉ đó là **consumer access point** — điểm truy cập được công bố cho developer, build agent, deployment system hoặc đối tác.

Điểm truy cập có thể gồm:
- Hostname ổn định, ví dụ `packages.example.com`.
- HTTPS/TLS certificate và reverse proxy/load balancer.
- Repository URL theo format, ví dụ Maven group hoặc npm group.
- Authentication và quyền read theo user/group/service account.
- Hướng dẫn cấu hình client, version pinning và checksum/signature verification.
- Quy tắc network access, rate limit, monitoring và hỗ trợ.

Consumer không nên phải biết topology nội bộ gồm bao nhiêu hosted/proxy member hoặc Nexus node nào đang phục vụ request. Họ cần một URL có chủ sở hữu, mục đích, format và chính sách vận hành được công bố.

~~~mermaid
flowchart LR
    D["Developer / CI / Runtime"] --> DNS["Stable DNS name"]
    DNS --> RP["TLS / Reverse proxy / Load balancer"]
    RP --> NX["Nexus Repository"]
    NX --> G["Consumer group endpoint"]
    G --> H["Hosted releases"]
    G --> P["Proxy cache"]
    H --> A["Approved release artifacts"]
    P --> U["Approved upstream content"]
~~~

Đây là topology logic. Cách triển khai network, connector, routing và high availability phụ thuộc Nexus version/edition cùng hạ tầng của tổ chức.

## 2. Thiết kế repository endpoint theo vai trò consumer

Điểm truy cập nên phản ánh mục đích đọc của consumer, không phơi bày mọi repository nội bộ.

| Consumer need | Endpoint gợi ý | Mục tiêu |
| --- | --- | --- |
| Maven dependency resolution | Maven group | Gom release nội bộ và proxy upstream được duyệt |
| npm install | npm group | Cung cấp package nội bộ và package upstream qua một registry URL |
| Docker/OCI pull | Docker group hoặc registry endpoint được công bố | Pull image từ các nguồn được phép |
| NuGet restore | NuGet group | Resolve package nội bộ và upstream |
| Python install | PyPI group | Resolve wheel/sdist từ hosted/proxy |
| Go module download | Go group | Cung cấp module private và public theo policy |
| File/bundle download | Raw repository/path hoặc release portal | Phân phối artifact tĩnh có version rõ ràng |

Group thường là điểm đọc thuận tiện khi consumer cần nhiều nguồn cùng format. Hosted vẫn là đích publish của release pipeline; proxy là điểm lấy/cache upstream. Không cấu hình consumer publish vào group chỉ vì group là URL được dùng để download.

### 2.1. Tạo contract endpoint

Mỗi endpoint công bố nên có một record quản trị:

| Thuộc tính | Nội dung cần xác định |
| --- | --- |
| Logical name | Tên dễ hiểu, ví dụ `maven-public` |
| Format | Maven, npm, Docker, NuGet, PyPI, Go hoặc Raw |
| URL | HTTPS URL chuẩn, trailing slash nếu client yêu cầu |
| Purpose | Nội dung nào được phục vụ, nhóm consumer nào dùng |
| Authentication | Anonymous, user token, bearer/API key hoặc cơ chế khác |
| Authorization | Read scope và repository/group được bao gồm |
| Network | Internal, partner, VPN, private link hoặc public |
| Owner | Team chịu trách nhiệm endpoint |
| SLO/support | Health check, lịch hỗ trợ và thông báo thay đổi |
| Lifecycle | Created date, review date, deprecation/retirement policy |

Contract giúp nhóm ứng dụng tích hợp mà không cần tự tìm URL từ trang quản trị Nexus hoặc hỏi trực tiếp người vận hành.

## 3. Ổn định hostname và URL

Tránh đưa IP node, port container nội bộ hoặc hostname của một máy Nexus riêng lẻ vào cấu hình ứng dụng. Dùng DNS name ổn định, ví dụ:

~~~text
packages.example.com
maven.packages.example.com
npm.packages.example.com
docker.packages.example.com
~~~

Có thể dùng một hostname chung với path theo repository hoặc hostname riêng theo format. Chọn mô hình phù hợp với DNS, TLS, routing và khả năng cấu hình client.

### 3.1. Một hostname chung hay nhiều hostname?

| Mô hình | Ưu điểm | Cần cân nhắc |
| --- | --- | --- |
| Một hostname + path | Quản trị certificate/DNS đơn giản; URL có quy ước chung | Reverse proxy phải route path đúng; client có thể cần path cụ thể |
| Hostname theo format | Phân tách network policy, TLS và log theo hệ sinh thái | Nhiều DNS/certificate và cấu hình hơn |
| Hostname theo trust zone | Phân biệt internal/partner/public | Cần quản lý endpoint và quyền không bị chồng lấn |

Không chọn hostname theo tên node hoặc địa chỉ tạm thời. Nếu thay Nexus cluster, reverse proxy hoặc storage topology, consumer URL vẫn nên giữ nguyên khi contract không đổi.

### 3.2. Reverse proxy và context path

Reverse proxy/load balancer thường đảm nhiệm TLS termination, routing, request size/timeouts và access logging. Cần bảo đảm:

- Giữ đúng `Host` và các header forwarding theo cấu hình được hỗ trợ.
- Không làm mất `Authorization`, `WWW-Authenticate` hoặc redirect cần thiết cho Docker/token flow.
- Chuyển đúng base path, ví dụ `/repository/<repo-name>/` và `/service/rest/` nếu API được công bố.
- Hỗ trợ request method và body size phù hợp với upload/download của format.
- Thiết lập timeout và buffering phù hợp với artifact lớn.
- Không cache response riêng tư hoặc response mang thông tin xác thực.
- Không ghi Authorization header, token hoặc password vào access log.

Đừng tự viết lại URL path hoặc strip prefix mà chưa kiểm thử bằng client thật. Một browser GET thành công không chứng minh Maven deploy, Docker push hay npm publish sẽ hoạt động qua proxy.

## 4. TLS và certificate cho consumer

Consumer cần trust certificate của hostname công bố. Nếu endpoint nằm sau reverse proxy, certificate mà client thấy thường là certificate của proxy/load balancer.

Checklist:
1. SAN chứa đúng hostname mà client dùng.
2. Certificate còn hạn và chain được gửi đầy đủ.
3. CA enterprise đã được cài trong trust store của runtime liên quan.
4. Maven/Gradle JVM, npm/Node, Docker daemon và OS tools được kiểm tra riêng.
5. Internal service-to-service TLS cũng được xác minh nếu proxy/Nexus dùng HTTPS ở các hop phía sau.

Không yêu cầu consumer tắt certificate validation hoặc dùng `curl -k` để giải quyết lỗi. Hãy phân phối CA đúng theo nền tảng/client và duy trì kế hoạch rotation.

### 4.1. TLS trust khác nhau theo client

| Client | Nơi cần kiểm tra |
| --- | --- |
| Maven/Gradle | JVM truststore mà tiến trình thực sự dùng |
| Java deployment agent | JSSE hoặc custom SSLContext của ứng dụng |
| npm/Node | Node CA configuration và trust behavior của runtime |
| Docker | Docker daemon/registry CA trust theo OS/container runtime |
| curl/wget | OS CA bundle hoặc cấu hình riêng của tool |
| Browser | OS/browser certificate store |

Việc browser truy cập được không chứng minh mọi client khác đã trust endpoint.

## 5. Công bố endpoint theo format

### 5.1. Maven

Consumer thường cấu hình mirror tới Maven group trong `settings.xml`:

~~~xml
<settings>
  <mirrors>
    <mirror>
      <id>company-maven</id>
      <mirrorOf>*</mirrorOf>
      <url>https://packages.example.com/repository/maven-public/</url>
    </mirror>
  </mirrors>
</settings>
~~~

Release publisher sử dụng hosted URL trong `distributionManagement`; endpoint group công bố cho consumer không phải deployment target. Hướng dẫn cần nêu ID server credential, read token/anonymous policy, và cách xác minh version bằng Maven CLI.

### 5.2. npm

Consumer có thể đặt registry group trong `.npmrc`:

~~~ini
registry=https://packages.example.com/repository/npm-all/
@acme:registry=https://packages.example.com/repository/npm-all/
~~~

Token được cấu hình theo registry host/path và quyền đọc package. Publisher dùng npm hosted endpoint riêng được ghi trong publish configuration. Không phát hành token publisher trong tài liệu cấu hình dành cho mọi developer.

### 5.3. Docker/OCI

Consumer pull từ registry/group endpoint đã công bố:

~~~bash
docker login docker.packages.example.com
docker pull docker.packages.example.com/team/base-image:1.2.0
~~~

Registry URL thực tế phụ thuộc connector/port hoặc reverse proxy. Công bố rõ login server, image namespace, quy tắc tag/digest và CA trust. Nếu Docker Bearer Token flow được dùng, kiểm tra `/v2/` challenge và token service từ network của consumer.

### 5.4. NuGet

Consumer khai báo NuGet source trỏ tới NuGet group trong `NuGet.Config`. Restore source có thể khác URL push vào NuGet hosted. Hướng dẫn endpoint cần ghi rõ URL v2/v3 được Nexus cung cấp, cách lưu credential an toàn và lệnh restore thử nghiệm.

### 5.5. PyPI và Go

Với PyPI, công bố index/group URL dùng cho install và upload endpoint hosted riêng cho publisher. Với Go, công bố `GOPROXY` trỏ group/proxy; nếu dùng module private, mô tả `GOPRIVATE`, `GONOPROXY`, `GONOSUMDB` theo topology để tránh bypass hoặc tiết lộ module path.

### 5.6. Raw

Với Raw, URL path là contract phân phối. Công bố quy ước product/component/version/platform, checksum/signature và link manifest. Consumer phải pin version/path cụ thể; Raw không tự cung cấp package version resolution.

## 6. Phân tách điểm truy cập theo trust zone

Không phải artifact nào cũng dành cho mọi consumer. Có thể tổ chức endpoint theo trust zone:

| Zone | Consumer | Phạm vi nội dung | Kiểm soát gợi ý |
| --- | --- | --- | --- |
| Internal | Developer, CI nội bộ, deployment agent | Private package và upstream được phê duyệt | VPN/private network, SSO/token, read scope |
| Partner | Đối tác hoặc vendor được chọn | Package/bundle được chia sẻ cụ thể | Dedicated group/host, named identity, audit |
| Public | Consumer bên ngoài | Chỉ artifact public đã duyệt | Anonymous read hoặc public identity, rate limit, metadata review |

Không tạo một group chung chứa cả public và private hosted member rồi mở anonymous read nếu chưa đánh giá toàn bộ nội dung được group expose. Anonymous access là một identity có quyền; cần kiểm thử browse/search/download chứ không chỉ kiểm tra một URL.

### 6.1. Không nhầm endpoint public với artifact public

Hostname có thể truy cập từ Internet không có nghĩa mọi repository bên dưới phải công khai. Reverse proxy routing, Nexus anonymous permissions và repository group membership cùng quyết định nội dung nào thực sự lộ ra.

Review:
- Group membership và thứ tự member.
- Anonymous browse/read privilege.
- Search API và component metadata có thể làm lộ tên/version.
- URL trực tiếp tới hosted/proxy repository nếu còn route public.
- Cache hoặc CDN có thể giữ nội dung sau khi quyền bị thu hồi.

## 7. Discovery và tài liệu dành cho consumer

Điểm truy cập chỉ hữu ích khi consumer biết cách sử dụng. Một trang catalog nội bộ hoặc runbook nên công bố:

1. Endpoint chuẩn theo format.
2. Nhóm package/repository được phục vụ.
3. Cách xác thực, cấp quyền và yêu cầu CA/TLS.
4. Ví dụ cấu hình client và lệnh kiểm tra kết nối.
5. Quy tắc version pinning, snapshot/stable và digest.
6. Chính sách retention, deprecation và release support.
7. Cách báo lỗi, owner và SLA/support channel.
8. Cảnh báo khi endpoint hoặc certificate sắp thay đổi.

Không ghi token, password, private key hoặc URL chứa credential vào catalog. Tài liệu public chỉ nên chứa thông tin được phép công khai; internal endpoint và private package naming không nhất thiết đưa ra Internet.

### 7.1. Consumer quick-start

Quick-start nên có các bước ít nhất:

- Kiểm tra DNS/TLS tới hostname.
- Thêm endpoint group đúng format vào package manager.
- Cấu hình token/read identity theo cơ chế secret an toàn.
- Thử truy vấn package đã biết.
- Tải version đã pin và xác minh digest khi policy yêu cầu.
- Chỉ dẫn troubleshooting 401/403/404/TLS/timeout.

Ví dụ kiểm tra URL HTTP cơ bản:

~~~bash
curl --fail --silent --show-error --head \
  https://packages.example.com/repository/maven-public/
~~~

HEAD có thể không được mọi repository/client hỗ trợ giống nhau; một response 405 không nhất thiết chứng minh endpoint hỏng. Hãy kiểm tra bằng package manager thật, ví dụ Maven dependency resolve hoặc npm view.

## 8. Endpoint stability và migration

Consumer access point là hợp đồng. Thay đổi URL có thể ảnh hưởng hàng trăm build agent, developer workstation và deployment system.

Quy trình migration nên gồm:

1. Xác định lý do thay đổi: hostname, certificate, repository topology, format hoặc trust zone.
2. Công bố endpoint mới và ngày chuyển đổi.
3. Duy trì endpoint cũ trong khoảng overlap nếu khả thi.
4. Cập nhật catalog, base image, CI templates, developer docs và deployment configuration.
5. Kiểm thử consumer trên endpoint mới bằng các client được hỗ trợ.
6. Theo dõi traffic còn dùng endpoint cũ.
7. Thu hồi endpoint cũ sau khi owner xác nhận đã migrate.
8. Giữ rollback plan và bản ghi thay đổi.

Không thay DNS hoặc reverse proxy routing một cách âm thầm nếu consumer đang pin hostname/path cũ.

### 8.1. Version hóa URL hay giữ URL ổn định?

Thông thường hostname và path repository nên ổn định; version thuộc về package coordinate/tag/digest. Không tạo URL mới cho từng release version nếu package manager đã có cơ chế version selection.

URL versioned có thể phù hợp với file/bundle Raw hoặc release portal cần pin một file. Dù vậy, vẫn nên có canonical catalog và retention policy cho từng path.

Ví dụ:

~~~text
https://packages.example.com/repository/maven-public/       # endpoint ổn định
https://packages.example.com/repository/npm-all/             # endpoint ổn định
https://downloads.example.com/edge-agent/1.7.2/linux-amd64/  # artifact path có version
~~~

### 8.2. Deprecation và retirement

Thông báo deprecation cần nêu:
- Endpoint cũ và endpoint thay thế.
- Consumer/format bị ảnh hưởng.
- Thời điểm bắt đầu deprecation và ngày ngừng phục vụ.
- Cách kiểm tra consumer còn sử dụng endpoint cũ.
- Hướng dẫn migration theo từng client.
- Contact/owner và cơ chế exception có thời hạn.

Không giữ endpoint cũ vô thời hạn nếu nó còn policy yếu hoặc certificate hết hạn; cũng không xóa ngay khi chưa kiểm kê consumer.

## 9. Availability, performance và caching

Endpoint tốt cần được kiểm soát vận hành:

- **Health:** kiểm tra DNS, TLS, reverse proxy và Nexus health bằng probes phù hợp.
- **Capacity:** theo dõi request rate, concurrent downloads, response size và storage.
- **Timeout:** đặt timeout tương xứng artifact lớn; tránh proxy đóng kết nối sớm.
- **Cache:** hiểu cache của Nexus proxy, HTTP proxy/CDN và package manager; tránh cache private response ngoài trust zone.
- **Rate limit:** bảo vệ endpoint public/partner trước burst hoặc abuse.
- **Retry:** consumer retry lỗi tạm thời với backoff; không retry vô hạn cho 401/403 hoặc certificate error.
- **Resilience:** xác định behavior khi Nexus/upstream unavailable; build có thể dùng cache cục bộ nhưng phải có policy.

Không dùng một health check chỉ kiểm tra TCP port để kết luận consumer có thể tải package. Nên có synthetic transaction đọc package thử nghiệm qua đúng endpoint/format.

### 9.1. Proxy cache và artifact đã phát hành

Proxy repository cache nội dung upstream theo semantics của format và Nexus. Hosted release repository giữ artifact do tổ chức sở hữu. Consumer nên dùng group ổn định để truy cập nội dung được phép, nhưng cần biết group chứa member nào và policy thay đổi ra sao.

Cache stale hoặc negative cache có thể khiến package vừa publish chưa xuất hiện ngay theo kỳ vọng. Khi điều tra, kiểm tra hosted source, group membership, request URL, cache behavior và client local cache; không xóa cache rộng trên production như bước đầu tiên.

## 10. Quan sát và audit điểm truy cập

Theo dõi tối thiểu:

| Chỉ số/sự kiện | Ý nghĩa |
| --- | --- |
| Request count theo endpoint/format | Mức sử dụng và endpoint bất thường |
| 401/403/404 theo route | Auth, permission hoặc path errors |
| 5xx/timeout/latency | Sức khỏe proxy/Nexus/network |
| Download bytes và concurrency | Capacity và traffic trend |
| Upstream proxy failures | Khả năng resolve dependency public |
| Certificate expiry | Rủi ro TLS outage |
| Consumer/user-agent hoặc identity | Hỗ trợ migration và điều tra |
| Endpoint version/config change | Audit thay đổi contract |

Log phải loại Authorization header, password, bearer token và API key. Nếu ghi user-agent hoặc identity, tuân theo chính sách privacy/audit của tổ chức.

### 10.1. Synthetic consumer test

Một kiểm tra tổng hợp nên dùng một account read-only và package đã biết:

1. Resolve metadata qua group endpoint.
2. Download artifact có version cố định.
3. Kiểm tra status, kích thước và digest.
4. Ghi latency, repository/endpoint và kết quả.
5. Không publish hoặc thay đổi artifact trong synthetic test.

Chạy riêng theo format quan trọng. `curl` GET một file Raw không thay thế thử nghiệm Maven/npm/Docker client nếu các client có auth/metadata flow riêng.

## 11. Quyền truy cập tại điểm consumer

Endpoint ổn định không có nghĩa một credential dùng được mọi thao tác.

| Persona | Quyền truy cập nên có | Không nên có theo mặc định |
| --- | --- | --- |
| Developer | Read các group phục vụ phát triển | Publish release, delete |
| CI consumer | Read group/proxy cần cho build | Publish, repository administration |
| CI publisher | Publish vào hosted được giao; read dependency cần thiết nếu build | Admin toàn instance, delete nếu không cần |
| Partner | Read repository/package được chia sẻ | Read toàn bộ internal group |
| Anonymous public user | Read nội dung public đã duyệt | Private browse/read, write |
| Operator | Quản trị endpoint/repository trong phạm vi trách nhiệm | Dùng credential operator trong job build |

Kiểm tra cả direct repository URL và group URL. Nếu hosted private vẫn được route trực tiếp ra ngoài, quyền group không đủ để bảo vệ hosted endpoint đó.

## 12. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| DNS không phân giải | Record sai/chưa propagate hoặc client dùng resolver khác | Kiểm tra DNS từ network consumer |
| TLS hostname mismatch | SAN không chứa hostname công bố | Kiểm tra certificate trên endpoint thật |
| `PKIX path building failed` | JVM thiếu CA hoặc chain không đầy đủ | Kiểm tra đúng JVM truststore và intermediate |
| `401 Unauthorized` | Credential thiếu/sai, token realm/challenge hoặc token path không khớp | Kiểm tra auth flow và secret |
| `403 Forbidden` | Identity thiếu read privilege hoặc bị giới hạn network | Kiểm tra user/group và repository permission |
| `404 Not Found` | URL path/repository sai hoặc content chưa có | So sánh catalog, Nexus URL và repository name |
| Browser được nhưng CLI lỗi | Client dùng truststore/auth/protocol khác | Test bằng đúng Maven/npm/Docker/NuGet client |
| Consumer lấy package từ nguồn ngoài Nexus | Mirror/proxy config thiếu hoặc fallback không đúng policy | Kiểm tra client configuration và egress |
| Download chậm | Reverse proxy buffering, timeout, network hoặc storage | Đo latency theo từng hop và file size |
| Endpoint public lộ package private | Group member/anonymous privilege hoặc route trực tiếp quá rộng | Review trust zone, group và direct URLs |
| Package vừa publish chưa thấy | Hosted/group/cache/index/client cache chưa đồng bộ | Kiểm tra hosted trước, sau đó group/client |
| Endpoint cũ vẫn có traffic | Consumer config chưa migrate | Phân tích route/user-agent, liên hệ owner và deprecate có kế hoạch |

### 12.1. Quy trình điều tra

1. Thu thập URL đầy đủ, format, client/version, thời điểm và network zone.
2. Kiểm tra DNS và TLS từ đúng máy/container của consumer.
3. Xác định request tới reverse proxy hay Nexus trực tiếp.
4. Kiểm tra auth identity và repository privilege, không thu thập token thô.
5. Xác nhận group/member và hosted/proxy nguồn chứa artifact.
6. Thử request metadata rồi download bằng đúng package manager.
7. So log consumer, reverse proxy và Nexus theo correlation/time window.
8. Nếu migration, kiểm tra traffic endpoint cũ và trạng thái catalog.

## 13. Bài thực hành: công bố điểm truy cập Maven và npm

**Bối cảnh:** Tổ chức có Nexus nội bộ. Developer và CI cần một endpoint ổn định để lấy package; release pipeline publish vào hosted riêng.

### Nhiệm vụ A — thiết kế endpoint contract
1. Chọn hostname ổn định, ví dụ `packages.example.com`.
2. Tạo Maven group `maven-public` và npm group `npm-all` với member đã được duyệt.
3. Ghi URL chuẩn, owner, trust zone, TLS và cách authentication.
4. Xác định hosted repository nào nhận publish; không công bố group làm upload target.

### Nhiệm vụ B — cấu hình consumer
1. Cấu hình Maven mirror tới `maven-public`.
2. Cấu hình npm registry tới `npm-all`.
3. Dùng read-only identity hoặc anonymous read nếu policy cho phép.
4. Cài CA vào đúng trust store của runner/consumer.
5. Kiểm tra một dependency đã biết bằng Maven và `npm view`.

### Nhiệm vụ C — bảo vệ publisher
1. Tạo publisher identity riêng cho Maven và npm hosted.
2. Chỉ inject secret trong protected release job.
3. Thử publish vào hosted đúng và xác nhận publish vào group bị từ chối.
4. Xác nhận read token không publish được.
5. Tải lại artifact qua group và so digest với release output.

### Nhiệm vụ D — diễn tập migration
1. Tạo endpoint DNS/path thay thế trong lab.
2. Cập nhật consumer config và chạy synthetic tests.
3. Theo dõi request endpoint cũ.
4. Phát hành deprecation notice và rollback plan.
5. Ngừng endpoint cũ sau khi consumer đã chuyển và owner xác nhận.

### Biên bản nghiệm thu

| Trường | Dữ liệu cần ghi |
| --- | --- |
| Endpoint | Hostname, path, format |
| Repository topology | Group member và hosted publish target |
| Consumer | Developer, CI, partner/public |
| Network zone | Internal/partner/public |
| TLS | Certificate subject/SAN, CA, expiry |
| Authentication | Anonymous/token/identity provider |
| Authorization | Read scope, publisher scope |
| Client config | Maven settings, npmrc, Docker/NuGet config |
| Verification | Resolve/download, status, digest |
| Observability | Synthetic check, latency, error rate |
| Migration | Old/new URL, overlap, retirement date |
| Ownership | Team, support channel, review date |

### Câu hỏi tự đánh giá
1. Consumer access point khác repository nội bộ như thế nào?
2. Vì sao group thường phù hợp cho resolve/read còn hosted dành cho publish?
3. Khi nào nên chọn một hostname chung và khi nào nên tách hostname theo format/trust zone?
4. Reverse proxy có thể làm hỏng những flow nào nếu bỏ header hoặc rewrite path sai?
5. Vì sao browser thành công không chứng minh Maven JVM trust TLS?
6. Những thông tin nào phải có trong endpoint contract?
7. Vì sao public hostname không đồng nghĩa mọi repository được public?
8. Cần kiểm tra gì trước khi bật anonymous read trên group?
9. Khi nào URL nên ổn định và khi nào path nên mang version?
10. Migration endpoint nên có khoảng overlap và deprecation plan ra sao?
11. Vì sao synthetic check phải dùng đúng package client?
12. Làm thế nào phát hiện consumer còn sử dụng endpoint cũ?

## 14. Ghi nhớ

- **Điểm truy cập consumer là hợp đồng phân phối.** Công bố URL ổn định, format, owner, mục đích, TLS, authentication và support policy.
- Group thường là endpoint đọc/resolve hợp nhất; hosted là đích publish; proxy phục vụ upstream/cache. Không dùng URL group làm upload target theo giả định.
- Dùng DNS/hostname ổn định thay cho IP/node/port nội bộ; reverse proxy phải giữ auth challenge, header, path, method và upload behavior cần thiết.
- Mỗi client có TLS trust và auth behavior riêng. Kiểm tra Java, npm/Node, Docker daemon, NuGet/PyPI/Go và native tools từ đúng runtime.
- Tách internal, partner và public trust zone. Review group membership, anonymous permissions, search metadata và direct hosted routes.
- Viết quick-start/catalog giúp consumer dùng đúng endpoint, credential, version pinning và checksum verification.
- Migration cần công bố, overlap, theo dõi traffic cũ, rollback và deprecation/retirement owner.
- Theo dõi synthetic resolve/download, latency, error, certificate expiry và cache; không dùng TCP health đơn lẻ để kết luận package endpoint hoạt động.

## Tài liệu tham khảo

- [Sonatype — Repository Management](https://help.sonatype.com/en/repository-management.html)
- [Sonatype — Repository Formats](https://help.sonatype.com/en/repository-formats.html)
- [Sonatype — Maven Repositories](https://help.sonatype.com/en/maven-repositories.html)
- [Sonatype — npm Repositories](https://help.sonatype.com/en/npm-registry.html)
- [Sonatype — Docker Repositories](https://help.sonatype.com/en/docker-registry.html)
- [Sonatype — Security and Authentication](https://help.sonatype.com/en/security.html)
