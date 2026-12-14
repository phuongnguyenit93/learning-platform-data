# Thành phần của môi trường kiểm thử: phần mềm, cấu hình và tài nguyên

Một ca kiểm thử upload bài nộp có thể chạy đúng trên máy của người phát triển nhưng thất bại ở môi trường tích hợp. Một dịch vụ gửi email có thể hoạt động trong staging nhưng không hoạt động khi thiếu quyền truy cập sandbox. Một bài kiểm thử hiệu năng có thể cho kết quả tốt khi chỉ có một người dùng, rồi chậm mạnh khi môi trường dùng chung bị một nhóm khác chiếm CPU hoặc database connection. Những khác biệt này không nhất thiết xuất phát từ logic của ca kiểm thử; chúng có thể đến từ **môi trường kiểm thử**.

Môi trường kiểm thử là tập hợp phần mềm, phiên bản, cấu hình, tài nguyên hạ tầng, kết nối, dịch vụ phụ thuộc, danh tính, dữ liệu nền và cơ chế quan sát cần thiết để thực thi và đánh giá phần mềm trong một điều kiện xác định. Môi trường không chỉ là một máy chủ hoặc một URL. Nó là toàn bộ bối cảnh có thể ảnh hưởng đến hành vi và kết quả kiểm thử.

Bài học này giải thích ba nhóm thành phần cốt lõi được nêu trong đề bài: **phần mềm, cấu hình và tài nguyên**; đồng thời làm rõ các thành phần liên quan như dependency, mạng, dữ liệu, danh tính, thời gian và observability. Người học sẽ biết mô tả môi trường, ghi nhận phiên bản và cấu hình, chuẩn bị tài nguyên phù hợp, đánh giá tính sẵn sàng, phát hiện environment drift và phân biệt lỗi môi trường với defect của sản phẩm.

Bài học thuộc chương **Môi trường và cô lập** của module **VALIDATION_TESTING_FUNDAMENTALS**. Module xây dựng nền tảng kiểm thử từ phân biệt error, defect, failure đến verification, validation, cấp độ và loại kiểm thử; người học thiết kế test case, chuẩn bị dữ liệu và môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận defect và đánh giá mức bao phủ theo rủi ro. Môi trường được mô tả đủ rõ giúp kết quả có thể tái hiện, so sánh và truy vết.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích môi trường kiểm thử gồm những thành phần nào và vì sao mỗi thành phần có thể ảnh hưởng đến kết quả.
2. Phân biệt phần mềm được kiểm thử, phần mềm nền tảng, dependency và công cụ hỗ trợ.
3. Nhận diện các loại cấu hình: ứng dụng, runtime, feature flag, mạng, bảo mật, dữ liệu và tích hợp.
4. Mô tả tài nguyên tính toán, lưu trữ, mạng và giới hạn quota cần thiết cho từng loại kiểm thử.
5. Ghi nhận phiên bản build, artifact, schema, dependency, cấu hình và hạ tầng theo một manifest môi trường.
6. Chuẩn bị môi trường phù hợp cho unit, integration, system, acceptance, performance và security testing.
7. Phân biệt lỗi môi trường, lỗi test setup và defect của sản phẩm bằng evidence.
8. Nhận diện environment drift, shared-resource contention và các yếu tố làm giảm khả năng tái hiện.
9. Dùng checklist readiness và quy trình bàn giao môi trường để bảo đảm test run có giá trị.

## 1. Môi trường kiểm thử là gì?

**Test environment** là tổ hợp các thành phần phần mềm và phần cứng, cấu hình, kết nối và dịch vụ hỗ trợ được thiết lập để chạy một hoặc nhiều hoạt động kiểm thử. Môi trường có thể là máy local, container, máy ảo, cluster, cloud account, thiết bị thật, sandbox của nhà cung cấp hoặc một hệ thống tích hợp nhiều thành phần.

Một môi trường thường bao gồm:

- Phần mềm đang được kiểm thử và artifact cụ thể.
- Hệ điều hành, runtime, web server, database engine và middleware.
- Dependency, thư viện, dịch vụ nền và phiên bản API.
- Cấu hình ứng dụng, biến môi trường, feature flag và chính sách.
- CPU, RAM, disk, storage, network và quota.
- Kết nối tới database, queue, object storage, email, payment sandbox hoặc dịch vụ ngoài.
- Danh tính, role, certificate, secret và quyền truy cập.
- Dữ liệu kiểm thử, trạng thái ban đầu và cơ chế cleanup.
- Đồng hồ hệ thống, timezone, locale và lịch chạy.
- Log, metric, trace, dashboard và cơ chế thu thập evidence.

Không phải mọi bài kiểm thử đều cần tất cả thành phần. Unit test có thể chạy trong process cô lập với dependency giả lập; performance test cần tài nguyên và tải được kiểm soát; acceptance test có thể cần môi trường gần cách người dùng thực sự truy cập.

### 1.1. Môi trường ảnh hưởng đến kết quả thế nào?

Một kết quả test chỉ có ý nghĩa trong bối cảnh đã chạy. Ví dụ:

- Một lỗi chỉ xuất hiện với phiên bản database mới.
- Một request bị từ chối do certificate hết hạn ở môi trường, dù code xử lý đúng.
- Một bài test hiệu năng chậm do máy chạy test bị thiếu CPU.
- Một test timezone sai vì máy test dùng UTC còn fixture giả định giờ địa phương.
- Một test email thất bại vì sandbox chưa cấu hình sender domain.
- Một test bảo mật PASS giả vì staging dùng role quản trị cho mọi tài khoản.

Vì vậy, khi báo cáo kết quả, cần gắn verdict với build, môi trường, cấu hình, dữ liệu và điều kiện thực thi. Không nên viết “tính năng luôn PASS” khi chỉ mới chạy trên một cấu hình.

### 1.2. Môi trường không đồng nghĩa với dữ liệu kiểm thử

Môi trường là bối cảnh để chạy; test data là dữ liệu được đưa vào hoặc tồn tại trong bối cảnh đó.

Ví dụ:

- PostgreSQL 16, cấu hình connection pool và storage sandbox là thành phần môi trường.
- Học viên A, lớp L-101, bài tập AS-10 và tệp PDF F-01 là test data.

Hai khái niệm liên quan chặt chẽ nhưng cần được quản lý riêng. Cùng một môi trường có thể chạy nhiều bộ dữ liệu; cùng một bộ dữ liệu có thể được tạo ở nhiều môi trường. Dữ liệu có thể làm bẩn hoặc ảnh hưởng lẫn nhau nếu không có namespace và cleanup phù hợp.

## 2. Nhóm thành phần phần mềm

Phần mềm trong môi trường không chỉ là ứng dụng chính. Các lớp nền và dịch vụ phụ thuộc cũng có thể làm thay đổi hành vi.

### 2.1. Ứng dụng và artifact đang kiểm thử

Ghi rõ:

- Tên service/application và module liên quan.
- Version, build number, commit hoặc release tag.
- Artifact được triển khai: image, package, binary, bundle hoặc file.
- Nguồn artifact và checksum/digest nếu có.
- Build profile, compile flags và dependency lockfile.
- Migration/schema version đã áp dụng.
- Feature được bật trong build.

Không chỉ ghi “bản mới nhất” hoặc “staging”. Những mô tả này không xác định được artifact chính xác. Nếu hai nhóm chạy hai image khác digest dưới cùng một tag, họ có thể không thực sự kiểm thử cùng một phiên bản.

### 2.2. Hệ điều hành và nền tảng thực thi

Các thành phần nền có thể bao gồm:

- Windows, Linux hoặc macOS và phiên bản.
- Kernel, container runtime hoặc hypervisor.
- Java/JVM, .NET runtime, Node.js, Python hoặc runtime khác.
- Web server, reverse proxy, API gateway.
- Database engine và version.
- Cache, message broker, search engine và scheduler.
- Browser, mobile OS, device firmware hoặc trình điều khiển thiết bị.

Version khác nhau có thể ảnh hưởng tới parser, TLS, timezone database, filesystem, encoding, scheduling, transaction hoặc hiệu năng. Khi test liên quan tới một hành vi nhạy cảm với version, hãy ghi cụ thể version và cấu hình.

### 2.3. Dependency và dịch vụ bên ngoài

Một ứng dụng có thể phụ thuộc:

- Thư viện và package.
- Dịch vụ xác thực/identity provider.
- Payment gateway sandbox.
- Email/SMS provider.
- Object storage.
- Queue/event broker.
- Dịch vụ tìm kiếm hoặc phân tích.
- API của đối tác.

Với mỗi dependency, cần xác định:

1. Tên và version hoặc API contract.
2. Endpoint/môi trường được sử dụng.
3. Cách xác thực và quyền cần thiết.
4. Timeout, retry và rate limit.
5. Trạng thái sẵn sàng và cách mô phỏng lỗi.
6. Dữ liệu hoặc side effect mà dependency tạo ra.

Không được nhầm mock với dịch vụ thật. Mock có thể phù hợp cho unit/component test; integration test cần xác minh hợp đồng hoặc tương tác thực ở phạm vi phù hợp. Báo cáo phải nêu dependency nào được giả lập và dependency nào thực sự được kết nối.

### 2.4. Công cụ hỗ trợ kiểm thử

Công cụ có thể ảnh hưởng đến kết quả hoặc cách thu evidence:

- Test runner và framework.
- Browser automation hoặc mobile automation.
- API client.
- Load generator.
- SAST/DAST/SCA scanner.
- Database client và migration tool.
- Log/metric/trace collector.
- Công cụ tạo dữ liệu và quản lý fixture.

Ghi phiên bản công cụ khi nó ảnh hưởng tới cách chạy, assertion, protocol hoặc kết quả đo. Ví dụ, một browser automation driver không tương thích với browser version có thể tạo lỗi setup bị nhầm là defect UI.

### 2.5. Build và artifact phải nhất quán

Một quy trình đáng tin cậy nên triển khai artifact đã được build và định danh, thay vì build lại tùy ý ở mỗi môi trường. Khi artifact khác nhau, kết quả không thể so sánh trực tiếp.

Nên ghi:

- Build ID và source commit.
- Image/package digest.
- Dependency lock hoặc SBOM khi có.
- Migration version.
- Build configuration.
- Thời điểm triển khai và người/automation triển khai.

## 3. Nhóm thành phần cấu hình

Cấu hình quyết định phần mềm hoạt động trong điều kiện nào. Cùng một artifact có thể có hành vi khác nhau khi cấu hình thay đổi.

### 3.1. Cấu hình ứng dụng

Ví dụ:

- Base URL, route và context path.
- Connection pool size.
- Cache TTL.
- Timeout và retry policy.
- Upload size limit.
- Pagination limit.
- Mức log.
- Cơ chế feature toggle.
- Cấu hình transaction và consistency.

Giá trị cần được quản lý theo môi trường và phiên bản. Tránh ghi cấu hình quan trọng chỉ trong tài liệu cá nhân hoặc thao tác thủ công không truy vết.

### 3.2. Biến môi trường và cấu hình runtime

Biến môi trường có thể dùng để truyền cấu hình khi khởi động. Ví dụ minh họa:

~~~text
APP_ENV=integration
LOG_LEVEL=INFO
DB_POOL_SIZE=20
UPLOAD_MAX_BYTES=20971520
PAYMENT_MODE=sandbox
~~~

Đây là các giá trị giả định cho ví dụ, không phải mặc định phù hợp với mọi ứng dụng. Cần biết:

- Giá trị nào bắt buộc?
- Giá trị mặc định là gì?
- Nếu thiếu hoặc sai định dạng, ứng dụng xử lý thế nào?
- Cấu hình có được validate lúc startup không?
- Thay đổi cần restart hay có hiệu lực động?
- Ai có quyền thay đổi và cách ghi nhận?

Không ghi mật khẩu, private key, token hoặc credential thật vào Markdown, test report, source control hay log. Dùng secret manager hoặc cơ chế cấp secret được tổ chức phê duyệt.

### 3.3. Feature flag và cấu hình theo tenant

Feature flag có thể bật/tắt tính năng theo môi trường, tenant, nhóm người dùng hoặc tỷ lệ rollout. Test cần ghi:

- Flag name và trạng thái.
- Scope áp dụng.
- Cách xác định người dùng/tenant thuộc nhóm.
- Thời điểm snapshot.
- Các flag phụ thuộc hoặc loại trừ nhau.

Một lỗi có thể chỉ xuất hiện khi flag A bật và flag B tắt. Vì thế feature flag là factor của môi trường và có thể cần kiểm tra tổ hợp theo rủi ro.

### 3.4. Cấu hình mạng và giao tiếp

Các yếu tố:

- DNS và hostname.
- HTTP/HTTPS, TLS version và certificate.
- Proxy, firewall, ingress/egress rule.
- Load balancer và health check.
- Timeout, retry, circuit breaker.
- Bandwidth, latency, packet loss và connection limit.
- CORS, cookie domain và trusted proxy.

Một môi trường test có thể cho kết quả khác vì đường mạng hoặc certificate. Nếu test mục tiêu là resilience, các điều kiện mạng phải được mô phỏng có kiểm soát và ghi lại; nếu mục tiêu là chức năng cơ bản, cần bảo đảm mạng nền ổn định.

### 3.5. Cấu hình bảo mật và danh tính

Bao gồm:

- Authentication provider và cách cấp token.
- Role, permission, group và tenant mapping.
- Certificate, trust store và key rotation.
- Cookie/session policy.
- Encryption at rest/in transit.
- CORS, CSP và security headers.
- Quyền của service account.
- Chính sách audit và retention.

Không nên dùng một tài khoản admin chung cho toàn bộ test. Cấu hình quyền sai có thể khiến test authorization PASS giả hoặc bỏ qua đường kiểm soát quan trọng. Mỗi principal thử nên có role và scope rõ ràng.

### 3.6. Cấu hình dữ liệu, locale và thời gian

Các yếu tố có thể ảnh hưởng:

- Locale và ngôn ngữ.
- Timezone và định dạng ngày/giờ.
- Decimal separator và currency.
- Collation và encoding database.
- Clock/time synchronization.
- Feature data, reference data và seed.
- Chính sách retention hoặc cleanup.

Ví dụ ngày 03/04/2026 có thể được hiểu khác nhau theo locale. Một deadline lúc 00:00 UTC không giống 00:00 giờ Việt Nam. Ghi rõ timezone, locale và precision khi test liên quan ngày giờ hoặc số liệu.

## 4. Nhóm tài nguyên hạ tầng

Tài nguyên là năng lực tính toán, lưu trữ, mạng và giới hạn hệ thống được cấp cho môi trường. Thiếu hoặc tranh chấp tài nguyên có thể làm test chậm, flaky hoặc không thể kết luận.

### 4.1. Tài nguyên tính toán

Ghi nhận:

- Số CPU/vCPU và quota.
- RAM limit/request.
- Số instance/replica.
- Worker/thread pool.
- Autoscaling policy.
- CPU throttling và memory pressure.
- Runtime heap hoặc garbage collection settings khi liên quan.

Một bài test hiệu năng chạy trên máy nhỏ hơn production không thể dùng trực tiếp để suy ra production capacity. Ngược lại, một môi trường quá lớn có thể che giấu vấn đề về resource usage.

### 4.2. Tài nguyên lưu trữ

Bao gồm:

- Disk capacity và IOPS.
- Database storage và connection limit.
- Object storage bucket/container.
- File system permission.
- Cache capacity.
- Queue retention và message storage.
- Backup/snapshot và cơ chế phục hồi.

Với upload/download, cần biết giới hạn kích thước, timeout, checksum, encryption và quota. Một test có thể FAIL vì bucket hết quota, nhưng đó là lỗi môi trường hay hành vi cần kiểm tra phụ thuộc mục tiêu test.

### 4.3. Tài nguyên mạng

Các yếu tố:

- Băng thông.
- Latency.
- Jitter.
- Packet loss.
- Số kết nối đồng thời.
- DNS resolution.
- Throughput của ingress/egress.
- Giới hạn request hoặc rate limit.

Performance test cần tải và mạng được kiểm soát. Nếu generator và hệ thống đích cùng chia sẻ một tài nguyên bị nghẽn, kết quả có thể phản ánh generator thay vì sản phẩm.

### 4.4. Quota và giới hạn dịch vụ

Cloud account, sandbox hoặc dịch vụ ngoài có thể giới hạn:

- Số request mỗi phút.
- Số email/SMS mỗi ngày.
- Số bucket, queue hoặc connection.
- Dung lượng lưu trữ.
- Số user hoặc tenant.
- Số instance và thời gian chạy.

Ghi quota, cách theo dõi và cách reset. Không thực hiện tải lớn trên sandbox hoặc dịch vụ ngoài nếu chưa có phạm vi và giới hạn được phê duyệt.

### 4.5. Thiết bị và phần cứng

Với phần mềm chạy trên thiết bị, cần ghi:

- Model và phiên bản firmware.
- CPU, RAM, storage.
- OS và driver.
- Độ phân giải, input method và cảm biến liên quan.
- Kết nối ngoại vi.
- Trạng thái pin hoặc nguồn nếu ảnh hưởng.

Thiết bị giả lập có thể không phản ánh đầy đủ driver, hiệu năng hoặc phần cứng thật. Báo cáo phải phân biệt emulator/simulator với thiết bị vật lý.

## 5. Dịch vụ phụ thuộc, mạng và ranh giới môi trường

### 5.1. Sơ đồ môi trường điển hình

Một ứng dụng web có thể được triển khai như sau:

~~~mermaid
flowchart LR
    U["Browser / Mobile client"] --> GW["DNS / CDN / Gateway"]
    GW --> APP["Application service"]
    APP --> DB["Database"]
    APP --> CACHE["Cache"]
    APP --> Q["Message queue"]
    APP --> OBJ["Object storage"]
    Q --> W["Background worker"]
    W --> NOTIFY["Email / Notification sandbox"]
    APP --> IDP["Identity provider"]
    APP --> EXT["External API sandbox"]
    APP --> OBS["Logs / Metrics / Traces"]
~~~

Sơ đồ chỉ minh họa một kiến trúc phổ biến. Mỗi môi trường cần ghi thành phần nào là thật, thành phần nào được mock, thành phần nào dùng chung và thành phần nào nằm ngoài quyền kiểm soát của nhóm.

### 5.2. Mock, stub, fake và sandbox

- **Stub:** trả lời theo kịch bản đã định để hỗ trợ test.
- **Mock:** mô phỏng dependency và có thể xác minh tương tác được mong đợi.
- **Fake:** triển khai đơn giản nhưng hoạt động được cho test, ví dụ in-memory repository.
- **Sandbox:** môi trường thử do nhà cung cấp hoặc tổ chức cung cấp, thường tách khỏi production.

Các cách này giúp kiểm soát dependency, nhưng không thay thế mọi integration test. Một mock có thể xác nhận ứng dụng gọi đúng hàm nhưng không chứng minh API bên ngoài chấp nhận request. Một fake database có thể không mô phỏng transaction/locking giống database thật.

### 5.3. Xác định ranh giới và quyền sở hữu

Với mỗi thành phần, ghi:

- Owner hoặc nhóm vận hành.
- Endpoint/namespace.
- Môi trường và version.
- Quyền truy cập.
- SLO/availability hoặc lịch bảo trì nếu có.
- Cách cấp dữ liệu và cleanup.
- Cách liên hệ khi thành phần không sẵn sàng.

Nếu dịch vụ nằm ngoài phạm vi kiểm soát, test plan phải xác định fallback: mock, sandbox, contract test hay BLOCKED khi phụ thuộc không khả dụng.

## 6. Các loại môi trường và mục đích sử dụng

Tên gọi thay đổi giữa tổ chức, nhưng thường gặp:

| Môi trường | Mục đích thường dùng | Lưu ý |
| --- | --- | --- |
| Local/developer | Phát triển và test nhanh | Có thể dùng dependency giả lập, cấu hình khác production |
| Unit/component test | Kiểm tra logic hoặc thành phần cô lập | Nên nhanh, có fixture và dependency kiểm soát |
| Integration | Kiểm tra tương tác giữa service, database và dependency | Quản lý version/contract và dữ liệu |
| System/QA | Kiểm tra hệ thống tích hợp theo hành trình | Cần cấu hình và dữ liệu gần use case |
| Staging/pre-production | Diễn tập release và xác minh cấu hình gần production | Không mặc định giống production hoàn toàn |
| UAT/acceptance | Người dùng/đại diện nghiệp vụ xác nhận nhu cầu | Dữ liệu và quyền cần phù hợp, có kiểm soát |
| Performance | Đo tải, latency, throughput và resource | Cần capacity và tải generator phù hợp |
| Security test | Kiểm tra bảo mật trong phạm vi được phép | Cần tài khoản, dữ liệu giả, scope và cơ chế dừng |
| Production | Quan sát vận hành và smoke check được phê duyệt | Không dùng như môi trường thử tùy ý |

Một môi trường có thể phục vụ nhiều mục đích, nhưng cần tránh để test hiệu năng, exploratory và UAT gây nhiễu nhau. Mục tiêu khác nhau thường cần cấu hình, dữ liệu và mức cô lập khác nhau.

### 6.1. Môi trường gần production

Staging thường được thiết kế gần production về kiến trúc, phiên bản, cấu hình và tích hợp để phát hiện sai lệch trước release. Tuy nhiên, có thể khác về:

- Quy mô dữ liệu.
- Số replica và resource quota.
- Dịch vụ thanh toán/email sandbox.
- Secret và certificate.
- Traffic và autoscaling.
- Tích hợp với hệ thống thật.

Không nên tuyên bố staging “giống production” nếu chưa có so sánh cụ thể. Hãy ghi các khác biệt có thể ảnh hưởng đến test và quyết định release.

### 6.2. Môi trường chuyên biệt

Một số test cần môi trường riêng:

- Performance lab để giảm nhiễu và kiểm soát tải.
- Security sandbox để thử hành vi được phép mà không tác động dữ liệu thật.
- Browser/device lab để kiểm tra compatibility.
- Fault-injection environment để mô phỏng timeout, mất node hoặc lỗi dependency.
- Data migration rehearsal để chạy thử migration trên snapshot được phép.

Không dùng chung một môi trường cho mọi mục tiêu nếu việc đó làm mất tính hợp lệ của phép đo hoặc tạo rủi ro ngoài ý muốn.

## 7. Manifest mô tả môi trường

Một môi trường nên có bản mô tả đủ để người khác hiểu và tái tạo ở mức cần thiết. Có thể gọi là environment manifest, environment profile hoặc deployment specification.

### 7.1. Những trường nên có

| Nhóm | Thông tin |
| --- | --- |
| Identity | Environment ID, mục đích, owner, thời điểm cập nhật |
| Application | Build, commit, artifact digest, migration |
| Platform | OS, runtime, container/orchestrator, browser/device |
| Dependencies | Database, cache, queue, identity provider, external APIs |
| Configuration | Config version, feature flags, timeout, locale, timezone |
| Resources | CPU, memory, storage, network, quota, replica |
| Security | Auth method, role fixture, certificate reference, secret reference |
| Data | Dataset/seed version, namespace, reset/cleanup method |
| Observability | Log/metric/trace endpoint, dashboard, retention |
| Limitations | Known differences, excluded components, maintenance window |

### 7.2. Ví dụ manifest không chứa bí mật

~~~yaml
environment:
  id: integration-qa-01
  purpose: integration-testing
  owner: learning-platform-qa
  updated_at: "2026-12-14T09:00:00Z"

application:
  service: submission-api
  build: "qa-2026.12.14.3"
  commit: "example-commit-id"
  artifact_digest: "sha256:example-digest"
  schema_version: "submission-v18"

platform:
  os: "Linux"
  runtime: "Node.js 22.x"
  browser_matrix:
    - "Browser-A version-pinned"
    - "Browser-B version-pinned"

dependencies:
  database: "PostgreSQL 16.x"
  cache: "Redis 7.x"
  object_storage: "storage-sandbox"
  identity_provider: "idp-test-tenant"
  email: "notification-sandbox"

configuration:
  locale: "vi-VN"
  timezone: "Asia/Ho_Chi_Minh"
  upload_max_bytes: 20971520
  payment_mode: "sandbox"
  feature_flags:
    new_submission_flow: true

resources:
  app_replicas: 2
  cpu_request: "1 vCPU"
  memory_request: "2 GiB"
  database_connection_limit: 100
  storage_quota: "10 GiB"

data:
  dataset: "submission-fixtures-v4"
  namespace: "run-specific"
  cleanup: "automated-after-run"

observability:
  logs: enabled
  metrics: enabled
  traces: enabled

limitations:
  - "External email delivery is simulated"
  - "Resource size is smaller than production"
~~~

Đây là ví dụ minh họa. Tên version, resource và endpoint cần được thay bằng giá trị thực của dự án. Manifest không được chứa password, token, private key hoặc secret value. Chỉ tham chiếu tới secret manager/key identifier theo cơ chế an toàn của tổ chức.

### 7.3. Version hóa manifest

Manifest nên được lưu và review như một phần của cấu hình dự án nếu quy trình cho phép. Khi thay đổi:

- Tăng version hoặc ghi commit.
- Nêu thay đổi và lý do.
- Xác định test nào bị ảnh hưởng.
- Ghi người phê duyệt nếu thay đổi nhạy cảm.
- Có khả năng quay lại cấu hình trước.

Không cập nhật manifest sau khi test chạy mà không giữ lại bản đã dùng; nếu không, người điều tra không thể biết môi trường thực tế tại thời điểm test.

## 8. Environment readiness trước khi chạy test

### 8.1. Kiểm tra sẵn sàng

Trước test run, xác minh:

1. Artifact đúng build đã được triển khai.
2. Các service cần thiết đang healthy.
3. Dependency và endpoint đúng môi trường.
4. Cấu hình/feature flag khớp test plan.
5. Tài nguyên còn đủ và quota chưa bị vượt.
6. Database schema/migration đúng version.
7. Test account, role và secret reference hoạt động.
8. Dataset/fixture đúng trạng thái và namespace.
9. Đồng hồ, timezone, locale và certificate phù hợp.
10. Log, metric, trace và evidence collection sẵn sàng.
11. Không có maintenance hoặc test khác gây nhiễu ngoài dự kiến.
12. Có phương án cleanup và khôi phục.

### 8.2. Smoke check môi trường

Smoke check môi trường là tập kiểm tra ngắn để xác nhận các thành phần cơ bản sẵn sàng, ví dụ:

- Health endpoint của service trả trạng thái phù hợp.
- Database connection và read-only query hoạt động.
- Queue có thể publish/consume test message trong namespace.
- Object storage sandbox có thể ghi/đọc fixture.
- Identity provider cấp token cho test account.
- Browser automation có thể mở ứng dụng.
- Observability nhận được một trace mẫu.

Smoke check không chứng minh mọi tính năng đúng. Nó chỉ giúp tránh chạy test sâu khi điều kiện nền chưa sẵn sàng.

### 8.3. Readiness status

Có thể dùng các trạng thái:

| Trạng thái | Ý nghĩa |
| --- | --- |
| READY | Các điều kiện bắt buộc đã đạt |
| READY WITH LIMITATIONS | Có khác biệt đã biết, test vẫn hợp lệ trong phạm vi được nêu |
| BLOCKED | Thiếu điều kiện bắt buộc hoặc dependency không sẵn sàng |
| DEGRADED | Thành phần hoạt động nhưng có suy giảm cần đánh giá tác động |
| MAINTENANCE | Đang bảo trì, không chạy test bị ảnh hưởng |

Không dùng READY nếu chưa biết trạng thái dependency quan trọng. Nếu môi trường degraded, quyết định chạy tiếp cần căn cứ vào mục tiêu test; performance test có thể mất giá trị khi tài nguyên đang bị tranh chấp, trong khi một số negative test có thể vẫn thực hiện được.

## 9. Phân biệt lỗi môi trường và defect của sản phẩm

Khi test FAIL, không nên lập tức kết luận code có defect. Cần phân loại dựa trên evidence.

### 9.1. Những nguyên nhân thường gặp

| Hiện tượng | Nguyên nhân môi trường có thể có | Defect sản phẩm có thể có |
| --- | --- | --- |
| API timeout | Network chậm, gateway giới hạn, dependency down | Deadlock, query chậm, retry sai |
| Login thất bại | IdP sandbox, certificate hoặc test account lỗi | Token validation hoặc session logic sai |
| Upload lỗi | Bucket quota, quyền storage, network | Xử lý file, retry hoặc permission sai |
| Test database fail | Migration chưa chạy, fixture sai | Query hoặc transaction sai |
| UI không mở | Browser driver mismatch, DNS lỗi | Frontend crash hoặc route sai |
| Performance thấp | Generator thiếu CPU, tài nguyên bị chia sẻ | Code/resource usage kém |
| Event không tới | Queue sandbox ngừng, consumer chưa deploy | Publish/consume logic hoặc schema sai |

Một hiện tượng có thể do cả hai phía. Ví dụ network latency cao là điều kiện test được chủ ý mô phỏng, nhưng ứng dụng không có timeout/retry phù hợp cũng có thể là defect. Phải đối chiếu mục tiêu test và manifest.

### 9.2. Quy trình điều tra

1. Xác minh test case và expected có đúng phiên bản không.
2. Kiểm tra build/artifact thực tế.
3. Kiểm tra readiness và health của dependency.
4. So cấu hình thực tế với manifest.
5. Kiểm tra resource usage, quota và network.
6. Đối chiếu request ID, trace, log và timestamp.
7. Tái hiện trên môi trường đã biết ổn định nếu có.
8. Xác định verdict: product FAIL, environment BLOCKED, test setup error hoặc INCONCLUSIVE.

Không xóa evidence hoặc chạy lại liên tục cho đến khi PASS mà không lưu lần FAIL đầu. Lần FAIL có thể chứa tín hiệu quan trọng về defect hoặc môi trường.

### 9.3. Ví dụ: upload bị timeout

Giả sử test yêu cầu upload tệp 10 MiB qua mạng ổn định, expected là hoàn tất trong 10 giây.

Actual: request timeout sau 30 giây.

Trước khi tạo defect:

- Kiểm tra network profile có đúng “ổn định” không.
- Kiểm tra storage sandbox có sẵn sàng và đủ quota không.
- Kiểm tra CPU, memory và network throughput của app và test generator.
- Kiểm tra gateway timeout và upload limit.
- Đọc trace để biết thời gian nằm ở client, gateway, app hay storage.

Nếu môi trường không đáp ứng profile đã định, test có thể BLOCKED. Nếu môi trường đúng profile và app xử lý chậm vượt ngưỡng, có cơ sở ghi defect performance.

## 10. Environment drift và khả năng tái hiện

### 10.1. Environment drift là gì?

**Environment drift** là sự khác biệt giữa cấu hình hoặc trạng thái môi trường thực tế với baseline/manifest đã được xác định. Drift có thể xuất hiện do:

- Cập nhật package hoặc image ngoài quy trình.
- Thay đổi biến môi trường thủ công.
- Feature flag bị bật/tắt.
- Certificate hoặc secret được rotate.
- Database migration chạy lệch.
- Resource quota hoặc autoscaling thay đổi.
- DNS, firewall hoặc route được chỉnh sửa.
- Test data hoặc cache không được reset.

Drift khiến cùng một test case có thể cho kết quả khác nhau mà không có thay đổi source code.

### 10.2. Phát hiện drift

Có thể dùng:

- Configuration as Code và version control.
- Infrastructure as Code plan/state.
- Image digest và dependency lock.
- Deployment manifest.
- Config diff và policy check.
- Health/metrics và resource snapshot.
- Audit log thay đổi môi trường.
- Automated readiness checks.

Không phải mọi khác biệt đều là lỗi; cần phân biệt thay đổi được phê duyệt với thay đổi ngoài baseline.

### 10.3. Khả năng tái hiện

Để tái hiện một test run, lưu tối thiểu:

- Test case/procedure version.
- Build/commit/artifact digest.
- Environment manifest version.
- Config/feature flag snapshot không chứa secret.
- Dependency version và trạng thái.
- Test data seed/fixture.
- Role, session type và trạng thái ban đầu.
- Timestamp, timezone và network profile.
- Test tool version.
- Evidence và run ID.

Nếu một yếu tố không thể đóng băng, ví dụ dịch vụ ngoài hoặc dữ liệu thời gian thực, ghi rõ cách quan sát và giới hạn tái hiện.

## 11. Tài nguyên môi trường theo loại kiểm thử

Mỗi loại test cần cấu hình tài nguyên khác nhau.

| Loại kiểm thử | Thành phần quan trọng | Lưu ý |
| --- | --- | --- |
| Unit | Runtime, test runner, dependency giả lập | Giữ nhanh và cô lập |
| Component | Service, database/cache fake hoặc thật theo mục tiêu | Ghi rõ ranh giới mô phỏng |
| Integration | Các dependency cần kiểm tra hợp đồng | Quản lý version, credentials và data namespace |
| System/E2E | App stack, browser/device, identity, storage, queue | Cần dữ liệu và cleanup nhất quán |
| Acceptance/UAT | Môi trường gần use case, role người dùng, dữ liệu đại diện | Kiểm soát quyền và dữ liệu cá nhân |
| Performance | App cluster, DB, network, load generator và observability | Kiểm soát tài nguyên và nhiễu |
| Security | Scope, account/role, sandbox, logs và quyền dừng | Chỉ thử trong phạm vi được phép |
| Compatibility | Browser/OS/device matrix | Ghi version và loại thiết bị |
| Recovery/resilience | Failure injection, backup/snapshot, dependency isolation | Có kế hoạch phục hồi và dừng |

### 11.1. Performance environment

Performance test cần:

- Xác định mục tiêu tải, concurrency và workload.
- Đảm bảo load generator đủ năng lực.
- Ghi cấu hình CPU/RAM/replica/database.
- Kiểm tra network path và latency.
- Có dữ liệu đủ đại diện nhưng không chứa dữ liệu nhạy cảm.
- Theo dõi CPU, memory, DB connection, queue lag và error rate.
- Tránh test khác làm nhiễu.

Không nên so sánh trực tiếp kết quả giữa hai môi trường có tài nguyên hoặc topology khác nhau mà không chuẩn hóa và giải thích.

### 11.2. Security environment

Security test cần:

- Tài khoản thử theo role và scope.
- Dữ liệu giả hoặc đã được phê duyệt.
- Endpoint/host/tenant trong phạm vi.
- Credential sandbox và secret được quản lý an toàn.
- Log/audit để xác minh hành vi.
- Giới hạn tải và quy tắc dừng.
- Phương án cleanup và thu hồi token/session.

Không dùng production data hoặc thử truy cập tài nguyên người dùng thật để lấp khoảng trống test.

## 12. Môi trường dùng chung và nguy cơ nhiễu

### 12.1. Shared environment

Một môi trường có thể được nhiều nhóm dùng chung. Điều này tiết kiệm chi phí nhưng tạo ra:

- Dữ liệu bị ghi đè hoặc cleanup nhầm.
- Test chạy song song tranh chấp tài nguyên.
- Feature flag thay đổi giữa test run.
- Deployment của nhóm khác làm đổi build.
- Queue hoặc email sandbox chứa message từ nhiều test.
- Cache/shared session gây kết quả không ổn định.

### 12.2. Cách giảm nhiễu

- Dùng namespace hoặc tenant riêng theo run.
- Đặt tên fixture có test run ID.
- Tránh dùng chung account hoặc mutable resource.
- Quản lý lock/lease cho test cần tài nguyên độc quyền.
- Lên lịch test tải nặng.
- Ghi build và config snapshot.
- Cleanup theo owner và namespace, không xóa dữ liệu không thuộc test.
- Dùng môi trường ephemeral cho test cần cô lập cao khi khả thi.

### 12.3. Khi nào cần môi trường ephemeral?

Ephemeral environment được tạo cho một branch, pull request hoặc test run và bị hủy sau khi hoàn tất. Nó phù hợp khi:

- Cần cô lập dữ liệu và deployment.
- Test song song nhiều phiên bản.
- Muốn tránh drift từ môi trường dùng chung.
- Có thể tạo tài nguyên bằng automation.

Tuy nhiên, môi trường ephemeral vẫn cần kiểm soát version, secrets, quota, cleanup và khác biệt với production. Tạo môi trường mới không tự động làm nó đại diện cho production.

## 13. Ví dụ xuyên suốt: môi trường cho nền tảng học tập

### 13.1. Mục tiêu test

Nhóm cần kiểm thử luồng học viên nộp PDF và giảng viên xem bài:

- Học viên ACTIVE đăng nhập qua identity provider.
- API nhận tệp và metadata.
- Nội dung lưu trong object storage.
- Metadata lưu trong database.
- Event được gửi qua queue để cập nhật trạng thái.
- Giảng viên được phân công có thể xem bài.
- Người học nhận biên nhận và thông báo.

### 13.2. Thành phần môi trường

| Nhóm | Thành phần ví dụ | Cần ghi |
| --- | --- | --- |
| Application | Web client, submission API, worker | Build, commit, image digest |
| Platform | Linux, runtime, container platform | Version và resource limits |
| Database | PostgreSQL | Version, schema, connection limit |
| Queue | Message broker | Version, topic/queue, retention |
| Storage | Object storage sandbox | Bucket, quota, access policy |
| Identity | Test IdP tenant | Client/config reference, role mapping |
| Notification | Email sandbox | Sender, quota, message capture |
| Network | DNS, gateway, TLS | Route, certificate reference, timeout |
| Config | Upload limit, feature flags, timezone | Manifest/config version |
| Data | Student A, instructor G1, assignment AS-10 | Fixture version và namespace |
| Observability | Logs, metrics, traces | Correlation ID và dashboard |

### 13.3. Readiness checklist cho luồng nộp bài

Trước khi chạy:

1. Web client và API đúng build.
2. Database schema đã migrate.
3. Queue và worker healthy.
4. Object storage sandbox có quota và policy đúng.
5. IdP cấp được session cho A và G1.
6. A là học viên lớp L1; G1 được phân công L1.
7. Assignment AS-10 đang OPEN.
8. Upload limit và network profile đúng test plan.
9. Email sandbox đang nhận message.
10. Log/trace liên kết được request với storage object và queue event.

### 13.4. Phân tích một test thất bại

Test ghi nhận API trả 202 nhưng trạng thái submission không chuyển sang SUBMITTED.

Điều tra theo các điểm:

- Queue có nhận event không?
- Worker có đang chạy đúng version không?
- Consumer có quyền đọc queue và ghi database không?
- Object storage có lưu file và checksum đúng không?
- Database có migration tương thích không?
- Feature flag có bật đúng không?
- Trace có cho biết worker timeout hay bị exception không?

Nếu queue sandbox down, môi trường không đáp ứng readiness và test có thể BLOCKED. Nếu queue healthy, worker đúng version, nhưng code không xử lý message hợp lệ, đó có thể là defect sản phẩm. Nếu worker xử lý nhưng database schema không đúng version do setup sai, cần phân loại environment/setup error.

### 13.5. Bàn giao môi trường cho nhóm khác

Gói bàn giao nên có:

- Manifest và owner.
- Build/artifact digest.
- Config version và feature flag.
- Endpoint và dependency status.
- Account/role fixture reference.
- Dataset/namespace.
- Hướng dẫn smoke check.
- Known limitations.
- Thời gian sử dụng/maintenance window.
- Quy trình cleanup và người liên hệ.

Không gửi password hoặc token qua tài liệu bàn giao thông thường; cấp quyền qua cơ chế được phê duyệt.

## 14. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ ghi tên môi trường là staging | Không biết build/config thực tế | Ghi manifest và version cụ thể |
| Dùng tag artifact thay cho digest | Có thể chạy image khác dưới cùng tag | Ghi build ID và immutable digest |
| Không ghi dependency version | Khó tái hiện lỗi tích hợp | Khóa hoặc ghi version/contract |
| Dùng chung account và dữ liệu | Test ghi đè hoặc ảnh hưởng nhau | Namespace, fixture và cleanup riêng |
| Dùng admin cho mọi test | Bỏ sót lỗi authorization | Role fixture theo mục tiêu |
| Để secret trong file test | Rủi ro lộ credential | Secret manager và reference an toàn |
| Không kiểm tra quota | Test fail do hết tài nguyên | Readiness và quota monitoring |
| Coi mock là tích hợp thật | Bỏ sót lỗi contract/network | Thêm integration test phù hợp |
| Không ghi timezone/locale | Sai expected ngày giờ/định dạng | Khai báo rõ trong manifest |
| Test performance trên môi trường nhiễu | Số đo không đáng tin | Cô lập tải và ghi tài nguyên |
| Không lưu config snapshot | Không biết môi trường lúc test | Version hóa và lưu snapshot |
| Cleanup toàn môi trường dùng chung | Xóa dữ liệu của nhóm khác | Cleanup theo owner/namespace |

## 15. Bài tập thực hành: chuẩn bị môi trường cho kiểm thử tích hợp

Một nhóm cần kiểm thử luồng nộp bài trong môi trường integration. Kiến trúc gồm:

- Web client và Submission API.
- PostgreSQL lưu metadata.
- Object storage lưu file.
- Message queue và worker cập nhật trạng thái.
- Identity provider cấp session.
- Email sandbox gửi biên nhận.

Yêu cầu kiểm thử:

1. Học viên ACTIVE nộp PDF hợp lệ.
2. Worker cập nhật trạng thái SUBMITTED.
3. Giảng viên được phân công xem được bài.
4. Người khác không xem được bài.
5. Upload retry không tạo submission trùng.

Thông tin ban đầu:

- API đã deploy build qa-14.
- Database vừa được restore từ snapshot cũ, chưa xác nhận migration.
- Worker chưa được kiểm tra version.
- Object storage sandbox còn quota nhưng policy chưa được xác minh.
- IdP có một account admin dùng chung.
- Email sandbox đang hoạt động.
- Logs có nhưng chưa bật distributed trace.

### Câu hỏi

1. Những thành phần nào chưa READY?
2. Cần bổ sung thông tin gì vào manifest?
3. Vì sao account admin dùng chung không phù hợp?
4. Cần smoke check nào trước khi chạy test sâu?
5. Nếu API trả 202 nhưng worker không cập nhật trạng thái, cần điều tra những điểm nào?
6. Môi trường có thể được đánh dấu READY WITH LIMITATIONS không?

### Lời giải định hướng

**1. Chưa READY:** database migration chưa xác minh; worker version chưa rõ; storage policy chưa xác minh; IdP chỉ có account admin dùng chung; trace chưa bật trong khi cần điều tra luồng bất đồng bộ. API và email sandbox đã có thông tin ban đầu nhưng vẫn cần xác minh health và endpoint.

**2. Manifest cần thêm:** build/commit/digest của web, API và worker; schema/migration version; database version/connection limit; queue version và topic; storage bucket/quota/policy reference; IdP tenant và role mapping; email sandbox quota; feature flags, upload limit, network timeout, locale/timezone; data fixture, namespace, log/trace settings và known limitations.

**3. Account admin không phù hợp:** nó không đại diện học viên hoặc giảng viên; có thể bỏ qua lỗi quyền, làm test âm không có giá trị và tạo rủi ro khi chia sẻ credential. Cần fixture riêng theo role, quyền tối thiểu và session riêng.

**4. Smoke check:** kiểm tra health API/web/worker, migration/schema, database read, queue publish/consume, storage write/read fixture, IdP cấp session cho role thử, email sandbox nhận message, trace/log có correlation ID và cleanup.

**5. Điều tra 202:** xác minh queue nhận event, worker đúng version và healthy, quyền consumer, retry/DLQ, storage object tồn tại, database schema và lỗi transaction, feature flag, trace/span và log theo correlation ID.

**6. Chưa nên READY.** Có thể đánh BLOCKED cho integration test cần worker/database/storage/role vì điều kiện bắt buộc chưa xác minh. Sau khi các thành phần đó đạt, nếu trace vẫn thiếu nhưng logs đủ cho mục tiêu hạn chế, có thể xem xét READY WITH LIMITATIONS và ghi rõ giới hạn. Với mục tiêu điều tra bất đồng bộ hoặc lỗi retry, thiếu trace có thể khiến môi trường chưa đủ sẵn sàng.

## 16. Checklist mô tả và chuẩn bị môi trường kiểm thử

### Phần mềm

- [ ] Application build, commit và artifact digest đã xác định?
- [ ] OS, runtime, browser/device và nền tảng đã ghi version?
- [ ] Database, cache, queue, worker và dependency có version/contract rõ?
- [ ] Công cụ test và driver tương thích?
- [ ] Migration/schema đã áp dụng đúng?

### Cấu hình

- [ ] App config, runtime variables và feature flags có version?
- [ ] Endpoint, DNS, TLS, timeout, retry và network policy đúng?
- [ ] Role, permission, tenant và identity provider phù hợp?
- [ ] Locale, timezone, clock, encoding và data seed rõ?
- [ ] Secret được quản lý qua cơ chế an toàn, không lưu trong source/report?

### Tài nguyên

- [ ] CPU, RAM, storage, network, replicas và quota đáp ứng mục tiêu?
- [ ] Load generator không trở thành nút nghẽn?
- [ ] Resource contention và shared environment được kiểm soát?
- [ ] Thiết bị thật/giả lập được phân biệt?
- [ ] Có kế hoạch phục hồi và cleanup?

### Readiness và tái hiện

- [ ] Dependency health và smoke checks đạt?
- [ ] Dataset, namespace, account/role fixture sẵn sàng?
- [ ] Logs, metrics, traces và evidence collection hoạt động?
- [ ] Environment manifest được lưu cùng test run?
- [ ] Known differences so với production được ghi?
- [ ] Drift được kiểm tra và thay đổi có audit?
- [ ] Trạng thái READY/BLOCKED/DEGRADED được xác định?

**Ghi nhớ:** môi trường kiểm thử là tổng thể phần mềm, cấu hình, tài nguyên và các điều kiện phụ thuộc làm nên bối cảnh thực thi. Muốn kết quả có thể tin cậy và tái hiện, hãy định danh artifact, ghi version/config, kiểm soát quota và kết nối, chuẩn bị role/data fixture, kiểm tra readiness và lưu manifest cho từng test run. Khi test thất bại, dùng evidence để phân biệt defect sản phẩm với lỗi setup hoặc môi trường; đừng kết luận chỉ từ một thông báo lỗi hoặc tên môi trường.
