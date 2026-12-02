# Phát hiện sử dụng vượt giới hạn hoặc lưu lượng xuất bản bất thường

> **Chương:** Quan sát hệ thống  
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS — học vận hành Sonatype Nexus Repository để quản lý, phân phối và kiểm soát artifact trong chuỗi build và phát hành; gồm hosted/proxy/group repository, Maven, npm, Docker registry, chính sách lưu giữ, quyền truy cập, CI/CD, sao lưu và xử lý sự cố.

## Mục tiêu học tập

Sau bài này, bạn có thể:
1. Phân biệt request volume, component/asset count, dung lượng truyền tải và số lần publish.
2. Xây dựng baseline sử dụng theo repository, format, client, identity và thời gian.
3. Phát hiện burst download, upload bất thường, credential dùng sai phạm vi và thay đổi hành vi publisher.
4. Kết hợp Usage Metrics, request log, audit log, Prometheus và CI release records.
5. Thiết kế cảnh báo vượt ngưỡng có ngữ cảnh, tránh nhầm burst hợp lệ với sự cố.
6. Điều tra lưu lượng xuất bản bất thường, bảo vệ artifact và credential, đồng thời lưu evidence.
7. Áp dụng kiểm soát ở Nexus, CI và lớp network/edge mà không giả định mọi edition có sẵn quota/rate-limit giống nhau.

## 1. Định nghĩa điều gì là bất thường

Nexus có nhiều dạng sử dụng và chúng không thể thay thế cho nhau:

| Tín hiệu | Đơn vị đo | Ý nghĩa |
| --- | --- | --- |
| Request volume | HTTP requests | Mức độ truy cập các repository endpoint |
| Download traffic | Bytes gửi tới consumer | Lượng dữ liệu Nexus phục vụ |
| Upload/publish traffic | Bytes nhận, request ghi và component/asset tạo mới | Mức độ thay đổi nội dung repository |
| Component count | Components | Số package logic đang được lưu |
| Asset count | Assets/files | Số file vật lý/logical asset theo format |
| Request errors | HTTP status/error counts | Credential, permission, endpoint hoặc service failure |
| Publisher behavior | Identity, repository, coordinate, version, time | Ai đã publish nội dung nào và khi nào |

Một lần tải package có thể tạo nhiều HTTP requests, ví dụ request metadata, checksum, POM và binary. Vì vậy, request count không đồng nghĩa số component download hoặc số artifact duy nhất. Tương tự, request nhiều chưa chắc là publish nhiều: consumer restore qua group có thể tạo nhiều request GET mà không thay đổi repository.

**Lưu lượng bất thường** là hành vi lệch đáng kể so với baseline và không được giải thích bởi lịch build/release, consumer growth, cache miss, migration hoặc sự kiện đã được duyệt. Cần kết hợp nhiều tín hiệu và ngữ cảnh trước khi kết luận abuse.

## 2. Xây dựng baseline sử dụng

Baseline là mô hình hoạt động bình thường để so sánh. Không nên dùng một ngưỡng chung cho toàn instance nếu các repository có vai trò khác nhau.

Phân chia baseline theo:
- Repository và format: Maven group, Maven hosted, npm proxy, Docker hosted, Raw releases.
- Loại hoạt động: read/download, publish/upload, delete/cleanup, metadata/API.
- Identity: developer, CI consumer, CI publisher, anonymous hoặc partner.
- Thời gian: giờ làm việc, ban đêm, cuối tuần, cửa sổ release.
- Client/source: IP/NAT, user-agent, runner pool, network zone.
- Tài nguyên: requests, bytes, latency, errors, component/asset growth.

Ví dụ baseline đơn giản:

| Nhóm | Hành vi bình thường | Tín hiệu cần xem xét |
| --- | --- | --- |
| CI consumer đọc Maven group | Burst GET theo lịch build, nhiều request metadata | Tăng đột biến ngoài lịch hoặc một identity tải hàng loạt package không liên quan |
| Release publisher ghi Maven hosted | Một số lần publish theo release pipeline | Upload từ user cá nhân, repository lạ hoặc nhiều version trong thời gian ngắn |
| Docker consumer pull image | Nhiều request manifest/layer, bytes cao khi node mới triển khai | Cùng identity kéo hàng loạt image không thuộc namespace được cấp |
| npm publisher | Publish package theo release job được duyệt | Publish từ PR job, package/version bất thường hoặc lặp nhiều lần |
| Raw download | Tải bundle lớn theo rollout window | Scraping toàn bộ path hoặc tải lặp liên tục từ nguồn lạ |

### 2.1. Chọn cửa sổ và thống kê

Thu thập số liệu theo các cửa sổ ngắn và dài:

- 1–5 phút: phát hiện burst, upload/download storm và lỗi đột ngột.
- 15–60 phút: so với giai đoạn build/release thông thường.
- 24 giờ: phát hiện tăng trưởng theo ngày và lịch chạy.
- 7–30 ngày: tìm xu hướng, seasonal pattern và thay đổi baseline.

Với metric có biến động lớn, dùng median và percentile (p95/p99) thay vì chỉ dùng average. Có thể định nghĩa anomaly là vượt ngưỡng tuyệt đối hoặc lệch so với baseline theo tỷ lệ/độ lệch chuẩn, nhưng luôn đặt minimum volume để tránh cảnh báo vì vài request.

Ví dụ chính sách ban đầu (cần hiệu chỉnh bằng dữ liệu thực):

| Tín hiệu | Điều kiện cảnh báo mẫu | Cách giảm false positive |
| --- | --- | --- |
| Download burst | Requests hoặc bytes trong 5 phút cao hơn p95 baseline nhiều lần | Bỏ qua rollout/build window đã đăng ký |
| Publish burst | Publisher identity upload vào hosted ngoài release window hoặc vượt số package dự kiến | So release manifest và CI run ID |
| New publisher | Identity chưa từng publish vào repository | Kiểm tra onboarding/change record |
| Failed auth surge | 401 tăng mạnh từ cùng IP/identity | Tách lỗi credential hết hạn khỏi brute-force/secret misuse |
| Write error surge | 403/409/5xx trên hosted tăng sau deployment | Đối chiếu CI run, permission và repository policy |
| Storage growth | Bytes/components tăng nhanh hơn forecast | Kiểm tra Docker layers, duplicate artifacts và retry |

Các hệ số/ngưỡng trên là ví dụ để khởi tạo, không phải giới hạn mặc định hoặc SLA do Nexus áp đặt.

## 3. Nguồn dữ liệu trong Nexus

Muốn phát hiện bất thường đáng tin cậy cần ghép các nguồn dữ liệu với nhau.

| Nguồn | Dữ liệu hữu ích | Câu hỏi trả lời được |
| --- | --- | --- |
| Usage Metrics / Usage Center | Request totals, peak requests, component totals theo edition/version | Instance đang được sử dụng ở mức nào? |
| Metrics REST API / Prometheus | Metric time series, JVM/system/HTTP indicators và metric được expose | Khi nào tải tăng, instance có bão hòa không? |
| `request.log` | Request time, IP, user, user-agent, method, path, status, bytes, duration | Ai gọi endpoint nào, đọc/ghi bao nhiêu và kết quả ra sao? |
| `audit.log` | User/internal process thay đổi cấu hình, thêm/xóa asset/component, security/task events | Có thay đổi hoặc thao tác ghi/xóa nào xảy ra? |
| `nexus.log` và task logs | Application warning/error, startup/shutdown, task failure | Lỗi nào xảy ra cùng thời điểm? |
| CI/CD release records | Pipeline ID, commit, package coordinate, version, publisher identity | Upload có được một release job hợp lệ khởi tạo không? |
| Reverse proxy/WAF/network logs | Client IP thực, TLS route, rate, deny/allow, request size | Lưu lượng đến từ network nào và edge control đã xử lý ra sao? |

Không phải edition/version nào cũng cung cấp cùng metric hoặc UI. Kiểm tra tài liệu instance và quyền truy cập API trước khi xây dashboard.

## 4. Usage Metrics: request không phải component

Sonatype Usage Metrics đếm HTTP requests đi tới repository endpoints (`/repository/*`). Một lần tải component có thể tạo nhiều requests, vì client có thể yêu cầu metadata, artifact và các file liên quan.

Các điểm cần nhớ:
- Usage Metrics chỉ tính request tới repository endpoint theo định nghĩa tài liệu; không đại diện mọi API/admin request.
- Một request count cao có thể là consumer tải nhiều package, không phải publisher tạo nhiều component.
- Component count và asset count là số lượng nội dung, không phải số request.
- Cách hiển thị và chu kỳ cập nhật khác theo Nexus edition/version.
- Monthly request metrics được tính theo UTC; một số số liệu cập nhật theo giờ, một số cập nhật theo ngày.

Tài liệu Sonatype nêu Usage Metrics hiển thị trong Usage Center cho administrator và khác nhau giữa Community/Pro. Hỗ trợ HA cho usage information được bổ sung từ Nexus Repository 3.80.0. Kiểm tra edition/version đang triển khai trước khi dựa vào một metric cụ thể.

### 4.1. Service Metrics Data API

Với Nexus 3.81.0 trở lên, service metrics data endpoint dùng:

~~~text
GET /service/rest/metrics/data
~~~

Trước 3.81.0, endpoint lịch sử là `/service/metrics/data`. API yêu cầu privilege metrics phù hợp (`nx-metrics-all` hoặc quyền metrics được tài liệu phiên bản chỉ định).

Sonatype mô tả một số field liên quan Usage Center:

| Metric | JSON path | Ý nghĩa |
| --- | --- | --- |
| Total Components | `gauges."nexus.analytics.component_total_count".value` | Tổng component hiện tại |
| Requests per Day | `gauges."nexus.analytics.content_request_count".value.day` | Tổng request repository trong ngày |
| Max Components (30 days) | Maximum của component count theo chuỗi thời gian | Đỉnh component count trong cửa sổ theo dõi |

Metric name/path và độ sẵn có có thể thay đổi theo release. Đọc response thực tế và API documentation của instance; không hard-code path nếu version khác.

## 5. Request log: phát hiện hành vi đọc và ghi

`request.log` là nguồn quan trọng để phân tích inbound repository traffic. Theo tài liệu logging của Sonatype, các trường log bao gồm timestamp, client IP, authenticated user ID, user-agent, response status, bytes sent và thời gian xử lý; request data cũng cho biết method và endpoint.

Nhóm hóa theo các chiều:

- `repository`/path: hosted, proxy hay group nào đang nhận traffic.
- HTTP method: GET/HEAD thường liên quan đọc; PUT/POST/PATCH/DELETE có thể liên quan ghi hoặc thao tác khác tùy endpoint/format.
- Status: success, auth failure, forbidden, conflict, server error.
- Authenticated user và source IP: xác định identity và nguồn.
- Bytes sent/received và response time: ước lượng tải download/upload và latency.
- User-agent: nhận diện Maven, npm, Docker, NuGet, automation hoặc client lạ.

Không phân loại publish chỉ bằng HTTP method. Docker upload có nhiều request theo protocol; một số endpoint metadata cũng dùng POST; một số format dùng PUT cho package upload. Phải đối chiếu path, format, identity và audit/CI evidence.

### 5.1. Ví dụ truy vấn log

Giả sử request log đã được ship vào hệ thống log tập trung có field parsing chuẩn hóa. Các truy vấn minh họa dưới đây dùng cú pháp giả định; cần điều chỉnh theo Elasticsearch/OpenSearch/Splunk/Loki mà tổ chức vận hành.

~~~text
Filter: repository = "maven-releases"
       AND method IN ("PUT", "POST")
       AND status >= 400

Group by: user, client_ip, path, status
Window: 15 minutes

Aggregate: count(), sum(bytes_received), p95(response_time)
~~~

Ví dụ phát hiện một user thực hiện nhiều write request vào hosted releases ngoài thời gian release window. Sau đó đối chiếu các path với component/asset trong audit log và release manifest.

### 5.2. Không bỏ qua NAT và user-agent

Nhiều runner có thể chia sẻ cùng một NAT IP; một IP nhiều request không chứng minh một người dùng duy nhất. User-agent có thể bị giả mạo hoặc bị client wrapper thay đổi. Dùng IP và user-agent làm tín hiệu phụ, kết hợp identity, repository scope, CI run ID và audit events.

## 6. Audit log: phát hiện thay đổi repository và publish

Khi Audit capability được bật, Nexus ghi audit events vào `$data-dir/log/audit/audit.log`. Tài liệu Sonatype mô tả audit log ghi các thay đổi cấu hình, thêm/xóa asset hoặc component, cùng các event security/task. Mỗi dòng là JSON và log được rotate.

Ví dụ event types/domain có thể hữu ích:

| Domain/event | Dùng để phát hiện |
| --- | --- |
| `repository.asset` created/deleted | Asset mới được thêm hoặc bị xóa |
| `repository.component` created/deleted | Component mới hoặc bị loại bỏ |
| `security.user` / `security.role` | User/role được tạo, cập nhật hoặc xóa |
| `security.user-role-mapping` | Membership/role mapping thay đổi |
| `tasks` scheduled/started/failed | Task vận hành hoặc cleanup bất thường |
| `blobstore` created/updated/deleted/started/stopped | Thay đổi storage |
| `security.realm` changed | Thay đổi cơ chế xác thực |

Audit log không phải access log đầy đủ của mỗi package download. Để biết request GET nào tải bao nhiêu bytes, dùng request log; để biết ai tạo/xóa component, đối chiếu audit log. Đừng kỳ vọng một event `repository.component created` tự chứa toàn bộ context của pipeline nếu chưa liên kết với request/release record.

### 6.1. Bảo đảm audit event được ghi

Sonatype lưu ý audit events được log ở mức INFO. Nếu ROOT logger được đặt ở mức cao hơn như WARN/ERROR, audit events có thể không được ghi vào audit.log. Kiểm tra log configuration và bảo đảm audit capability đang enabled. Đừng tăng toàn bộ logging lên DEBUG lâu dài chỉ để điều tra vì có thể tăng dung lượng và lộ dữ liệu nhạy cảm.

## 7. Phát hiện lưu lượng xuất bản bất thường

Publisher behavior nên được đánh giá theo ma trận:

| Tín hiệu | Ví dụ bất thường | Bằng chứng cần đối chiếu |
| --- | --- | --- |
| Identity | Developer account bắt đầu publish vào release hosted | Role mapping, request log, audit log |
| Repository | CI publisher ghi vào repository ngoài scope | CI config, privilege, deployment URL |
| Timing | Nhiều upload ngoài release window | Pipeline schedule, approval/change record |
| Volume | Số package/asset hoặc bytes nhận tăng đột biến | Build output manifest, pipeline artifact list |
| Version | Publish lại stable version hoặc nhiều version ngẫu nhiên | Release tag, immutable policy, digest |
| Format/path | Maven publisher ghi Raw/Docker repository không liên quan | Client/user-agent, repository path, identity scope |
| Result pattern | Nhiều 401/403 rồi thành công với credential khác | Secret rotation, login logs, client retry |
| Delete/change | Asset/component bị xóa hàng loạt hoặc repository policy đổi | Audit log, task schedule, admin change ticket |

### 7.1. Phân biệt release burst hợp lệ và sự cố

Release lớn có thể tạo một burst publish hợp lệ. Trước khi cảnh báo thành incident, kiểm tra:

1. Có release window hoặc change ticket đã đăng ký không?
2. Publisher identity có phải service account đã duyệt không?
3. Repository đích có nằm trong allowlist của pipeline không?
4. Coordinate/version có trùng release manifest và Git tag không?
5. Số lượng asset và tổng bytes có gần với build manifest không?
6. Digest sau publish có khớp output đã được duyệt không?
7. Có request/delete/config change lạ đồng thời không?

Nếu event hợp lệ, ghi nhận baseline mới sau khi release hoàn tất. Không tự động nâng baseline chỉ vì một burst chưa được xác minh.

## 8. Phát hiện sử dụng vượt giới hạn

“Vượt giới hạn” có thể là vượt quota/plan, vượt ngân sách sử dụng nội bộ, hoặc vượt ngưỡng vận hành do tổ chức tự đặt. Cần phân biệt rõ:

- **Usage allowance/plan metric:** số liệu do edition/license/contract quy định và Usage Center hiển thị.
- **Operational threshold:** ngưỡng do đội vận hành đặt về request rate, bytes, storage growth, latency hoặc concurrency.
- **Security threshold:** ngưỡng kích hoạt điều tra khi identity/IP/repository có hành vi bất thường.

Không coi Usage Metrics là một rate limiter. Đo lường request không tự chặn request. Không giả định mọi Nexus deployment có per-user quota hoặc per-repository hard limit sẵn có. Khi cần giới hạn tốc độ hoặc burst, chọn control phù hợp ở CI, reverse proxy/WAF/API gateway hoặc lớp network theo kiến trúc; xác minh khả năng của edition và không làm hỏng package protocol.

### 8.1. Ví dụ operational thresholds

| Resource | Ngưỡng cần theo dõi | Hành động |
| --- | --- | --- |
| Requests/minute | Vượt baseline theo repository/client | Điều tra burst, cache miss hoặc loop |
| Upload bytes/hour | Cao hơn release plan/forecast | Kiểm tra publisher identity và manifest |
| Component growth/day | Tăng nhanh ngoài lịch | Tìm duplicate version, automation loop hoặc malicious upload |
| Disk/blob store | Free space thấp, growth rate cao | Capacity alert và review cleanup/retention |
| 401/403 rate | Tăng từ identity/IP cụ thể | Kiểm tra credential misuse và role |
| 5xx/latency | Tăng khi traffic tăng | Kiểm tra saturation, DB, storage và upstream |

Đặt warning/critical threshold theo dung lượng thực và SLO. Ví dụ warning khi dự báo storage còn dưới 20% trong 7 ngày hoặc upload rate vượt p95 baseline trong 10 phút; con số cần được hiệu chỉnh theo capacity model.

## 9. Dashboard và alert design

Dashboard nên tách panel theo câu hỏi vận hành:

**Usage:** requests/day/month, bytes in/out, component/asset count và storage growth.

**Traffic:** top repository/path, top authenticated users, client IP/network, user-agent, method và status.

**Publishing:** component/asset created, publisher identity, hosted target, release window match và upload bytes.

**Errors:** 401/403/409/5xx, timeout, upload retries và task failures.

**Capacity:** blob store free space, filesystem/inodes, database, JVM heap/GC và request latency.

Alert tốt cần có:
- Scope: instance/repository/format/identity.
- Window: 5 phút, 1 giờ hoặc 24 giờ.
- Baseline/threshold và số lần liên tiếp vượt.
- Exclusion có expiry cho maintenance/release window đã duyệt.
- Owner và runbook link.
- Evidence: query, dashboard, request/audit log reference.

Không gửi alert chung chung kiểu “Nexus traffic high”. Alert phải cho biết repository nào, identity nào, loại traffic nào và sai lệch so với baseline ra sao.

## 10. Kiểm soát giảm thiểu rủi ro

Khi đã phát hiện bất thường, phản ứng theo mức độ và bằng chứng:

1. Xác minh alert có phải release/build/migration đã đăng ký không.
2. Xác định user/service account, source network, repository, path và format.
3. Nếu nghi credential lộ, revoke/rotate credential theo incident procedure; không chờ kết luận mọi request.
4. Thu hẹp privilege của publisher hoặc tạm dừng pipeline bị ảnh hưởng theo change/incident authority.
5. Dùng edge controls (rate limit, IP allowlist, network segmentation) khi cần, nhưng thử nghiệm package protocol và partner access.
6. Nếu artifact nghi độc hại đã được publish, quarantine/deny promotion, xác định digest và consumer đã tải.
7. Giữ request/audit/nexus/CI logs và release evidence trước cleanup/rotation.
8. Sau khắc phục, kiểm tra read/write bằng identity hợp lệ và xem traffic trở về baseline.

Không tự động xóa artifact chỉ vì upload rate cao; có thể là release hợp lệ hoặc evidence cần giữ cho điều tra. Không block toàn bộ IP NAT nếu còn nhiều consumer hợp lệ dùng chung egress.

## 11. Correlation: kết nối request, audit và CI

Để điều tra publisher bất thường, cần liên kết:

| Nguồn | Key ghép nối |
| --- | --- |
| CI release record | Pipeline/run ID, commit SHA, tag, actor |
| Request log | Timestamp, authenticated user, client IP, method, path, user-agent, status |
| Audit log | Timestamp, initiator, event type, component/asset/repository context nếu có |
| Search API | Repository, component coordinate, asset ID, version, checksum |
| Storage metrics | Blob store/repository usage before-after |

Đồng bộ timezone giữa Nexus, CI, proxy và SIEM. Nexus Usage Metrics có thể tính theo UTC; log có thể có timezone/offset. Lưu raw timestamp và normalize khi phân tích.

Ví dụ quy trình correlation:

~~~text
CI run release-4812
  -> publisher identity: ci-release-bot
  -> expected target: maven-releases
  -> expected coordinate: org.example:payments-api:2.8.1
  -> expected asset set: POM + JAR + sources JAR
  -> expected digest list: release manifest

request.log
  -> identity/path/method/status/bytes/time

audit.log
  -> component/asset created events

Search API + download
  -> verify final component and each asset digest
~~~

Nếu event không có pipeline run tương ứng hoặc coordinate/bytes/path sai so với manifest, escalate để điều tra. Một pipeline ID có thể chưa xuất hiện trực tiếp trong request log; phải liên kết qua identity, thời điểm, endpoint và release record.

## 12. Data retention, privacy và log hygiene

Request log và audit log có thể chứa username, IP, path, user-agent và thông tin về hoạt động nội bộ. Quản lý chúng như dữ liệu vận hành nhạy cảm:

- Ship log tới SIEM/log store có access control và retention phù hợp.
- Đồng bộ clock/NTP để correlation chính xác.
- Không ghi Authorization header, password, bearer token hoặc API key.
- Giới hạn ai được đọc audit/request logs và ai được export.
- Bảo vệ log integrity và backup theo incident/audit policy.
- Giữ thời gian đủ dài để điều tra release/credential incident; cân bằng privacy và yêu cầu pháp lý.
- Xem xét masking IP/identity trong dashboard chia sẻ rộng.

Tài liệu Sonatype mô tả request log, audit log và log rotation; số ngày retention mặc định có thể khác theo log type/version/edition hoặc cấu hình. Xác minh policy thực tế trước khi dựa vào log như nguồn evidence duy nhất.

## 13. Bài thực hành: phát hiện publisher bất thường

**Bối cảnh:** `maven-releases` thường có 1–3 release publish mỗi ngày từ `ci-release-bot`. Đột nhiên trong 10 phút xuất hiện lượng upload lớn từ một tài khoản developer và nhiều component version lạ.

### Nhiệm vụ A — tạo baseline
1. Thu thập request counts, bytes received/sent, status và latency trong 30 ngày.
2. Phân nhóm theo repository, user, method, path và user-agent.
3. Đối chiếu audit events `repository.component` và `repository.asset`.
4. Lấy lịch release/CI để đánh dấu peak hợp lệ.
5. Tính p50/p95/p99 và xác định warning/critical threshold.

### Nhiệm vụ B — điều tra alert
1. Xác định identity, source IP, client và repository có upload bất thường.
2. Kiểm tra có release ticket/pipeline run tương ứng không.
3. Search component/asset theo version và path được tạo.
4. So digest/asset list với release manifest.
5. Kiểm tra event security/user-role mapping có thay đổi trước alert không.
6. Phân loại: release hợp lệ, pipeline loop, credential misuse hoặc chưa rõ.

### Nhiệm vụ C — phản ứng
1. Trong lab, rotate/revoke publisher credential giả lập.
2. Thử hạn chế publisher role chỉ còn repository được giao.
3. Nếu dùng reverse proxy/WAF rate limit, mô phỏng burst và kiểm tra client hợp lệ vẫn hoạt động.
4. Xác định artifact cần quarantine/hold và consumer nào đã tải.
5. Giữ log/evidence trước khi cleanup.

### Nhiệm vụ D — cải thiện alert
1. Thêm alert riêng cho request burst và publish event burst.
2. Thêm exclusion theo CI release window có expiry.
3. Cảnh báo publisher identity mới hoặc repository target ngoài allowlist.
4. Thêm correlation dashboard request + audit + CI run.
5. Kiểm tra false positive bằng một release lớn đã được phê duyệt.

### Biên bản nghiệm thu

| Trường | Dữ liệu cần ghi |
| --- | --- |
| Nexus version/edition | Phiên bản và edition thực tế |
| Usage source | Usage Center, metrics API, Prometheus, logs |
| Baseline window | Khoảng thời gian và timezone |
| Repository/format | Scope theo dõi |
| Identity | Developer, CI consumer, publisher, anonymous |
| Traffic | Requests, bytes, method, status, latency |
| Publish evidence | Audit event, component/asset, CI run ID |
| Threshold | Warning/critical, duration, exclusions |
| Response | Credential, role, edge control, quarantine |
| Evidence | Log references, query, digest, owner |

### Câu hỏi tự đánh giá
1. Vì sao request count không tương đương số package download?
2. Usage Metrics chủ yếu đếm request tới endpoint path nào?
3. Vì sao component count và asset count cần theo dõi riêng?
4. Request log và audit log trả lời những câu hỏi khác nhau nào?
5. Những trường request log nào giúp nhận diện publisher bất thường?
6. Vì sao không thể chỉ dựa vào HTTP PUT/POST để xác định publish?
7. Baseline nên phân nhóm theo repository, identity và thời gian như thế nào?
8. Làm thế nào phân biệt burst release hợp lệ với credential misuse?
9. Service Metrics Data API có thể cung cấp những metric nào liên quan Usage Center?
10. Vì sao usage metric không phải rate limiter?
11. Khi phát hiện upload bất thường, nên giữ bằng chứng và giảm thiểu ra sao?
12. Làm thế nào liên kết request, audit event, Search API và CI run?

## 14. Ghi nhớ

- Phân biệt requests, bytes, component count, asset count và publish events; một download có thể tạo nhiều HTTP requests.
- Xây baseline theo repository, format, operation, identity, client/network và time window; dùng p95/p99 cùng ngưỡng tuyệt đối.
- Usage Metrics tập trung vào request tới `/repository/*`; cách hiển thị/cập nhật thay đổi theo edition/version.
- Dùng `request.log` để phân tích inbound traffic, method, path, identity, IP, user-agent, status, bytes và duration.
- Dùng `audit.log` để theo dõi component/asset created/deleted, security/configuration/task changes; audit log không phải access log đầy đủ.
- Ghép request + audit + CI release record + Search API/digest để xác minh upload có được pipeline hợp lệ khởi tạo không.
- Usage Metrics đo lường; nó không tự chặn request. Rate limit/quota cần control được hỗ trợ ở edition hoặc triển khai tại CI/edge/network.
- Trước khi block hoặc xóa, loại trừ release window, NAT/shared runner và maintenance; giữ evidence, xử lý credential/privilege và quarantine theo incident process.

## Tài liệu tham khảo

- [Sonatype — Usage Metrics](https://help.sonatype.com/en/usage-metrics.html)
- [Sonatype — Auditing](https://help.sonatype.com/en/auditing.html)
- [Sonatype — Logging](https://help.sonatype.com/en/logging.html)
- [Sonatype — Service Metrics Data API](https://help.sonatype.com/en/service-metrics-data-api.html)
- [Sonatype — Prometheus](https://help.sonatype.com/en/prometheus.html)
- [Sonatype — Usage-Based Consumption Guide](https://help.sonatype.com/en/usage-based-consumption-guide-for-self-hosted.html)
