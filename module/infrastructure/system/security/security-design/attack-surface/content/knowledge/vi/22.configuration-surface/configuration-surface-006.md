# Debug setting: kiểm soát cấu hình gỡ lỗi và bề mặt tấn công

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vai trò của debug setting trong phát triển, kiểm thử và vận hành ứng dụng.
- Nhận diện các cấu hình debug làm lộ thông tin hoặc mở thêm điểm vào.
- Phân biệt debug mode, diagnostic endpoint, verbose logging, source map và remote debugging.
- Thiết kế cấu hình riêng theo môi trường với nguyên tắc secure by default.
- Kiểm soát quyền bật, tắt và thay đổi debug setting.
- Giảm nguy cơ lộ secret, dữ liệu cá nhân, stack trace và thông tin nội bộ.
- Tích hợp kiểm tra debug setting vào build, deployment và runtime monitoring.
- Xác minh cấu hình thực tế và xử lý khi phát hiện debug mode bị bật ngoài dự kiến.

## 2. Debug setting là gì?

### 2.1. Khái niệm

Debug setting là nhóm cấu hình điều khiển khả năng quan sát, chẩn đoán và gỡ lỗi của ứng dụng hoặc hạ tầng. Chúng giúp developer và operator hiểu ứng dụng đang thực hiện điều gì, vì sao một request thất bại hoặc trạng thái nội bộ thay đổi như thế nào.

Các debug setting thường gặp:

- Bật chế độ debug của framework hoặc runtime.
- Hiển thị stack trace và exception detail.
- Bật verbose logging hoặc request/response logging.
- Publish source map và debug symbol.
- Mở diagnostic endpoint hoặc health detail.
- Cho phép remote debugger hoặc profiling agent.
- Bật SQL query logging.
- Hiển thị environment variable hoặc runtime configuration.
- Bật feature flag hoặc test route để chẩn đoán.
- Cho phép actuator, admin console hoặc management interface.

Những chức năng này có thể tiết lộ thông tin về cấu trúc ứng dụng, đường dẫn file, thư viện, phiên bản, truy vấn, token hoặc dữ liệu người dùng. Một số chức năng còn mở thêm cổng, endpoint hoặc quyền truy cập.

### 2.2. Debug không đồng nghĩa với một công tắc duy nhất

Một ứng dụng có thể tắt biến DEBUG nhưng vẫn:

- Trả stack trace chi tiết khi exception.
- Ghi request body vào log.
- Publish source map chứa source code.
- Mở management endpoint trên interface public.
- Cho phép remote profiling agent.
- Ghi SQL parameter có chứa dữ liệu nhạy cảm.
- Bật test route do cấu hình khác điều khiển.

Vì vậy, cần kiểm kê từng setting và đường quan sát, xác định nguồn cấu hình hiệu lực và kiểm tra trạng thái runtime.

### 2.3. Debug setting trong vòng đời ứng dụng

| Môi trường | Mục đích debug | Kiểm soát cần có |
|---|---|---|
| Local development | Gỡ lỗi trực tiếp | Dữ liệu giả, chỉ bind local, secret dev |
| Shared development | Phối hợp nhóm | Authentication, audit, log redaction |
| Test / QA | Chẩn đoán lỗi kiểm thử | Dataset kiểm soát, quyền giới hạn |
| Preview | Xem thay đổi theo PR | Không cấp debug quyền rộng, TTL và access policy |
| Staging | Kiểm tra gần production | Cấu hình gần production, diagnostic có kiểm soát |
| Production | Chẩn đoán sự cố | Tắt debug public, bật diagnostic có phê duyệt và thời hạn |

Production vẫn cần khả năng quan sát. Mục tiêu là duy trì telemetry và diagnostic an toàn, đồng thời giới hạn thông tin nhạy cảm và quyền truy cập.

## 3. Bối cảnh ví dụ

### 3.1. Ứng dụng giả định

Công ty NovaPay vận hành API thanh toán và cổng quản trị. Một đợt triển khai mới gây lỗi xác nhận giao dịch. Đội phát triển đề nghị bật debug mode để thu thập thêm thông tin.

Ứng dụng gồm:

- Public API gateway.
- Payment API và transaction service.
- Admin portal.
- Identity provider.
- Database và message queue.
- Centralized logging.
- Kubernetes workload.
- CI/CD pipeline và configuration store.
- Monitoring dashboard và diagnostic endpoint.

Một số cấu hình hiện tại:

- Debug flag được đọc từ biến môi trường.
- Khi debug bật, API trả stack trace trong response.
- Request logging có thể ghi body.
- Management endpoint được publish qua ingress.
- Một số source map được upload lên static asset server.
- Operator có thể thay đổi setting qua config store.

### 3.2. Rủi ro được phát hiện

1. Debug flag của một workload production đang bật.
2. Stack trace hiển thị đường dẫn source và tên dependency.
3. Request log ghi một phần thông tin xác thực.
4. Management endpoint có thể truy cập từ mạng rộng.
5. Không có audit rõ ràng về người thay đổi debug setting.
6. Không có TTL tự động khi bật diagnostic tạm thời.

### 3.3. Mục tiêu xử lý

- Giữ đủ thông tin để chẩn đoán lỗi giao dịch.
- Ngăn người dùng public nhận thông tin nội bộ.
- Không ghi secret hoặc dữ liệu nhạy cảm vào log.
- Giới hạn quyền bật diagnostic.
- Có thời hạn, owner và audit cho thay đổi tạm thời.
- Có thể xác minh trạng thái thực tế sau khi rollback hoặc hết hạn.

## 4. Bước 1 — Kiểm kê debug surface

### 4.1. Các nhóm cấu hình cần kiểm tra

| Nhóm | Ví dụ | Rủi ro |
|---|---|---|
| Runtime mode | DEBUG, development mode | Hiển thị thông tin nội bộ |
| Error handling | Verbose exception, stack trace | Lộ file path, query và dependency |
| Logging | Request/response body, SQL log | Lộ token, dữ liệu cá nhân |
| Diagnostic endpoint | Actuator, metrics detail, config endpoint | Lộ cấu hình và trạng thái nội bộ |
| Remote debug | Debug port, profiler listener | Mở đường truy cập trực tiếp |
| Source map | JavaScript source map | Lộ source và cấu trúc ứng dụng |
| Test feature | Test route, mock mode | Bỏ qua luồng bảo vệ hoặc tạo hành vi giả |
| Admin setting | Runtime config console | Thay đổi setting trái phép |
| Infrastructure | Cloud debug agent, node diagnostic | Mở rộng quyền ở control plane |

### 4.2. Nguồn cấu hình

Kiểm tra nơi setting được định nghĩa và nơi giá trị cuối cùng được áp dụng:

- Source code và default value.
- File config theo môi trường.
- Environment variable.
- Secret hoặc configuration store.
- Helm values, manifest và deployment template.
- Container image và build argument.
- Feature flag platform.
- Runtime admin console.
- Framework hoặc application server default.
- Sidecar, agent và observability collector.

Giá trị trong repository không luôn là giá trị runtime. Environment variable, config store hoặc command-line argument có thể ghi đè default. Cần xác minh effective configuration tại workload.

### 4.3. Inventory mẫu

| ID | Setting | Nguồn | Phạm vi | Owner |
|---|---|---|---|---|
| DBG-01 | Runtime debug mode | Environment variable | Payment API | Application team |
| DBG-02 | Verbose error response | Framework config | Public API | API team |
| DBG-03 | Request body logging | Logging config | Gateway | Platform team |
| DBG-04 | Management endpoint | Service config | Admin service | SRE |
| DBG-05 | Remote profiler | Runtime argument | Worker | Runtime team |
| DBG-06 | Source map publish | Build pipeline | Frontend | Web team |
| DBG-07 | SQL parameter logging | ORM config | Transaction service | Data team |

Inventory cần có environment, current value, allowed value, source of truth, access policy, expiry nếu tạm bật và bằng chứng kiểm tra.

## 5. Bước 2 — Phân tích attack path

### 5.1. Stack trace bị trả về client

1. Người dùng gửi request gây exception.
2. Debug handler trả chi tiết exception trong response.
3. Response chứa đường dẫn file, class name, framework version hoặc query.
4. Attacker dùng thông tin để hiểu cấu trúc ứng dụng và tìm điểm yếu liên quan.
5. Nếu exception chứa dữ liệu request hoặc secret, thông tin nhạy cảm có thể bị lộ.

Control phù hợp:

- Generic error response ở public boundary.
- Correlation ID để tra cứu nội bộ.
- Stack trace chỉ trong log có kiểm soát.
- Redaction và access control cho diagnostic log.
- Kiểm thử exception handling ở production build.

### 5.2. Verbose logging làm lộ secret

1. Debug logging ghi toàn bộ request hoặc response.
2. Header Authorization, cookie hoặc API key đi vào log.
3. Log được gửi tới hệ thống tập trung và lưu theo retention dài.
4. Người có quyền xem log hoặc hệ thống downstream có thể truy cập secret.
5. Credential bị lạm dụng ngoài phạm vi ban đầu.

Control phù hợp:

- Allowlist trường được log.
- Redaction tại application hoặc collector.
- Không ghi authorization header, cookie, password và secret.
- Giới hạn quyền xem log.
- Kiểm tra log trước khi phát hành cấu hình mới.

### 5.3. Diagnostic endpoint bị public

1. Endpoint quản trị hoặc diagnostic được bật.
2. Ingress hoặc service binding publish endpoint ra mạng rộng.
3. Endpoint trả cấu hình, environment detail hoặc runtime information.
4. Attacker thu thập thông tin và có thể thực hiện hành động nếu endpoint có chức năng thay đổi.
5. Rủi ro tăng nếu authentication hoặc authorization yếu.

Control phù hợp:

- Không publish endpoint diagnostic ra public ingress.
- Bind vào loopback hoặc private interface khi phù hợp.
- Dùng access gateway hoặc private management network.
- Authentication và role riêng.
- Tách read-only diagnostic khỏi thao tác thay đổi.

### 5.4. Remote debugger hoặc profiler bị lộ

1. Debug port được mở để operator attach debugger.
2. Port được publish qua service hoặc firewall.
3. Người không được phép kết nối tới runtime process.
4. Tùy công cụ và quyền, họ có thể quan sát memory, thread, request hoặc tác động execution.
5. Secret và dữ liệu đang xử lý có thể bị lộ.

Control phù hợp:

- Tắt remote debugging trong production theo mặc định.
- Không publish debug port qua Internet.
- Dùng session truy cập quản trị có phê duyệt và audit.
- Thời hạn ngắn, giới hạn source và operator.
- Đóng listener và xác minh sau phiên chẩn đoán.

### 5.5. Source map bị công bố ngoài dự kiến

1. Build pipeline tạo source map.
2. Source map được upload cùng static asset.
3. Public web server phục vụ file đó.
4. Người ngoài có thể xem source hoặc comment và cấu trúc nội bộ.
5. Nếu bundle chứa dữ liệu nhạy cảm do build-time injection, mức ảnh hưởng tăng.

Control phù hợp:

- Quy định source map theo môi trường.
- Private error monitoring upload khi cần.
- Không nhúng secret vào frontend build.
- Kiểm tra artifact trước khi publish.
- Xóa hoặc giới hạn truy cập source map cũ.

## 6. Bước 3 — Thiết kế secure default

### 6.1. Quy tắc nền tảng

- Debug setting mặc định tắt ở production.
- Production build không tự chuyển sang debug khi thiếu cấu hình.
- Cấu hình không hợp lệ phải fail closed theo policy.
- Public error response không chứa internal detail.
- Diagnostic endpoint không được public mặc định.
- Remote debug chỉ bật theo quy trình ngoại lệ có thời hạn.
- Log phải giảm thiểu dữ liệu và redaction.
- Mọi thay đổi setting nhạy cảm phải có owner và audit.
- CI/CD kiểm tra cấu hình trước deploy.
- Runtime monitoring phát hiện drift.

### 6.2. Cấu hình theo môi trường

| Setting | Development | Test / Preview | Staging | Production |
|---|---|---|---|---|
| Runtime debug | Có thể bật local | Tắt hoặc giới hạn | Tắt | Tắt |
| Verbose application log | Có kiểm soát | Theo test | Tạm thời theo phê duyệt | Tắt mặc định |
| Detailed error to client | Local only | Không | Không | Không |
| Diagnostic endpoint | Local/private | Private | Private | Private management only |
| Remote debugger | Local only | Hạn chế | Ngoại lệ có thời hạn | Tắt mặc định |
| Source map | Theo nhu cầu | Hạn chế | Private | Private upload hoặc tắt public |
| SQL parameter log | Dữ liệu giả | Dữ liệu giả | Redacted | Tắt hoặc redacted |

Không sao chép toàn bộ cấu hình development sang production. Dùng cấu hình production rõ ràng và kiểm tra giá trị hiệu lực.

### 6.3. Fail-safe khi cấu hình thiếu hoặc lỗi

Ví dụ, nếu DEBUG không được khai báo:

- Production phải chọn giá trị an toàn là tắt.
- Development có thể chọn giá trị phù hợp với policy local.
- Nếu config store không truy cập được, không tự bật diagnostic.
- Nếu feature flag service lỗi, giữ trạng thái an toàn đã được xác định.
- Cảnh báo khi effective value khác baseline.

Không dùng chuỗi rỗng, giá trị không rõ nghĩa hoặc parse lỗi để quyết định bật debug.

## 7. Bước 4 — Bảo vệ error handling

### 7.1. Public response và internal diagnostic

Public response nên cung cấp:

- Mã lỗi ổn định.
- Thông điệp ngắn và phù hợp người dùng.
- Correlation ID hoặc request ID.
- Hướng dẫn liên hệ hỗ trợ nếu cần.

Internal diagnostic có thể chứa:

- Exception class.
- Stack trace.
- Component và build version.
- Trace ID.
- Request metadata đã được lọc.
- Dependency và operation liên quan.
- Timestamp và environment.

Diagnostic chỉ được ghi vào hệ thống có authentication, authorization, encryption và retention phù hợp.

### 7.2. Ví dụ response an toàn

~~~json
{
  "error": {
    "code": "PAYMENT_PROCESSING_FAILED",
    "message": "Không thể xử lý giao dịch lúc này.",
    "correlationId": "req-8f21c4"
  }
}
~~~

Thông tin chi tiết được tra cứu qua correlation ID trong hệ thống log có quyền truy cập phù hợp.

### 7.3. Kiểm tra exception path

Kiểm thử:

- Lỗi validation.
- Lỗi database.
- Timeout tới dependency.
- Lỗi xác thực và authorization.
- Lỗi parsing payload.
- Lỗi không dự kiến.
- Lỗi ở background worker.

Mỗi trường hợp phải xác nhận response không lộ stack trace, file path, query, token hoặc dữ liệu nhạy cảm.

## 8. Bước 5 — Bảo vệ logging và telemetry

### 8.1. Thiết kế allowlist

Chọn trường cần ghi theo mục đích:

- Timestamp.
- Request ID và trace ID.
- Service name và version.
- Route template thay vì full URL có dữ liệu.
- Status code và duration.
- Error category.
- Actor ID đã được xử lý theo policy.
- Dependency name và outcome.

Tránh ghi:

- Password và reset token.
- Authorization header và session cookie.
- API key và signing secret.
- Full payment card data.
- Request body không cần thiết.
- Dữ liệu cá nhân không có mục đích rõ.
- SQL parameter chứa dữ liệu nhạy cảm.

### 8.2. Redaction ở nhiều lớp

Redaction nên được áp dụng càng gần nguồn càng tốt. Collector có thể là lớp phòng vệ bổ sung, nhưng nếu application đã gửi secret vào log thì secret vẫn có thể tồn tại trong buffer, queue hoặc hệ thống trung gian.

Kiểm tra:

- Application logger.
- HTTP middleware.
- Reverse proxy.
- API gateway.
- ORM và database driver.
- Tracing instrumentation.
- Error reporting agent.
- CI log và build output.

### 8.3. Quyền truy cập log

- Chỉ cấp quyền theo team và mục đích.
- Tách quyền xem log khỏi quyền quản trị logging platform.
- Audit truy vấn và export log nhạy cảm.
- Giới hạn retention và export.
- Bảo vệ API token của logging agent.
- Cảnh báo khi thay đổi log sink hoặc access policy.

## 9. Bước 6 — Bảo vệ diagnostic endpoint và remote debug

### 9.1. Phân loại endpoint

| Endpoint | Dữ liệu hoặc hành động | Kiểm soát |
|---|---|---|
| Liveness | Process còn hoạt động | Response tối giản |
| Readiness | Có thể nhận traffic | Không trả secret hoặc topology chi tiết |
| Metrics | Metric vận hành | Private scrape hoặc authenticated |
| Health detail | Dependency và component status | Chỉ operator được phép |
| Config view | Effective configuration | Restricted, redacted, read-only |
| Thread / heap dump | Dữ liệu runtime nhạy cảm | Quy trình break-glass, mã hóa và retention |
| Admin action | Thay đổi runtime | Role riêng, approval và audit |

### 9.2. Remote debugging

Remote debugger có thể cung cấp quyền quan sát rất sâu vào process. Vì vậy:

- Không bind debug listener trên public interface.
- Không tạo port-forward lâu dài.
- Dùng kênh quản trị đã xác thực và audit.
- Cấp quyền theo workload, operator và thời hạn.
- Không cho phép attach debugger vào workload nhạy cảm nếu không có phê duyệt.
- Ghi nhận thời điểm bắt đầu và kết thúc.
- Đóng listener và thu hồi session ngay sau khi xong.
- Xác minh không còn listener hoặc rule tạm.

### 9.3. Diagnostic artifact

Heap dump, thread dump, core dump và profiler snapshot có thể chứa secret, token, dữ liệu giao dịch hoặc nội dung request. Xử lý chúng như dữ liệu nhạy cảm:

- Lưu trong storage private.
- Mã hóa khi truyền và khi lưu.
- Giới hạn người được tải xuống.
- Có retention ngắn theo mục đích.
- Audit mọi lần truy cập và export.
- Xóa theo quy trình sau khi hoàn tất điều tra.

## 10. Bước 7 — Quản lý source map và debug symbol

### 10.1. Source map frontend

Source map giúp ánh xạ minified bundle về source gốc để debug. Cần quyết định:

- Có cần public source map không?
- Có thể upload riêng cho error monitoring không?
- Có chứa source hoặc comment nội bộ không?
- Build-time variable có vô tình chứa secret không?
- Source map cũ có được giữ sau release không?

Nếu không cần public, không publish source map ra static asset công khai. Việc private upload vẫn cần quyền truy cập và retention phù hợp.

### 10.2. Debug symbol cho native application

Debug symbol giúp phân tích crash nhưng có thể tiết lộ symbol name, function và cấu trúc nội bộ. Lưu symbol trong artifact repository riêng và chỉ cấp cho nhóm vận hành được phép.

### 10.3. Kiểm tra build artifact

Trước publish:

- Quét file map và debug symbol.
- Kiểm tra bundle không chứa secret.
- Xác minh source map policy theo environment.
- Kiểm tra artifact được tạo từ commit dự kiến.
- Ghi nhận artifact digest và nơi lưu symbol.
- Xác minh public asset server không phục vụ file ngoài policy.

## 11. Bước 8 — Quản lý thay đổi debug setting

### 11.1. Quy trình bật diagnostic tạm thời

Một yêu cầu bật diagnostic trong production cần có:

1. Incident hoặc ticket tham chiếu.
2. Mục đích và phạm vi cụ thể.
3. Setting cần bật và workload chịu ảnh hưởng.
4. Owner và approver.
5. Mức độ dữ liệu có thể xuất hiện.
6. Thời điểm bắt đầu và expiry.
7. Phương án rollback.
8. Cách xác minh sau khi tắt.
9. Log và bằng chứng thay đổi.

Không bật verbose mode toàn hệ thống nếu chỉ cần quan sát một service hoặc một request path.

### 11.2. Giới hạn phạm vi

- Chỉ bật trên instance hoặc replica cần điều tra.
- Chỉ áp dụng cho route hoặc component cụ thể nếu công cụ hỗ trợ.
- Dùng sampling hoặc thời lượng ngắn.
- Không ghi body hoặc header nhạy cảm.
- Hạn chế người truy cập diagnostic data.
- Có kill switch để tắt nhanh.

### 11.3. TTL và tự động hết hạn

Cấu hình tạm thời phải có expiry được thực thi. Ticket hết hạn hoặc operator rời ca trực không được làm setting tiếp tục bật vô thời hạn.

### 11.4. Ví dụ change record

~~~yaml
debug_change:
  id: DBG-2026-014
  environment: production
  service: payment-api
  setting: diagnostic_sampling
  value: enabled
  scope:
    instance: payment-api-replica-3
    sampling_percent: 5
    sensitive_fields_redacted: true
  owner: payment-oncall
  approver: incident-commander
  reason: investigate-latency-incident
  expires_at: "2026-11-28T23:30:00+07:00"
  rollback:
    value: disabled
    verify_effective_config: true
~~~

Ví dụ chỉ minh họa hồ sơ thay đổi. Không đưa secret hoặc dữ liệu khách hàng vào change record.

## 12. Bước 9 — Tích hợp kiểm tra vào CI/CD

### 12.1. Kiểm tra trước deploy

Pipeline có thể xác minh:

- Production debug flag không bật.
- Error response không chứa stack trace.
- Diagnostic endpoint không được publish qua public ingress.
- Remote debug port không mở.
- Logging config không cho phép secret field.
- Source map theo đúng policy.
- Container image và manifest không chứa debug tool không cần thiết.
- Configuration diff được review.

### 12.2. Policy kiểm tra cấu hình

~~~yaml
debug_security_policy:
  production:
    runtime_debug: false
    verbose_error_response: false
    request_body_logging: false
    remote_debug_listener: false
    public_diagnostic_endpoint: false
    public_source_map: false
    secret_redaction: required
    temporary_diagnostic:
      approval_required: true
      expiry_required: true
      maximum_duration_minutes: 60
  preview:
    runtime_debug: false
    verbose_error_response: false
    diagnostic_endpoint: private_only
    production_secret_access: denied
~~~

Đây là policy khái niệm. Cần chuyển thành rule phù hợp với framework, pipeline và nền tảng triển khai.

### 12.3. Kiểm tra drift ở runtime

CI chỉ chứng minh cấu hình trong artifact hoặc manifest tại thời điểm build. Runtime có thể bị thay đổi qua config store, console hoặc thao tác operator. Cần đối chiếu effective setting với baseline sau deploy và định kỳ.

## 13. Bước 10 — Giám sát và phát hiện bất thường

Theo dõi các sự kiện:

- Debug flag chuyển từ false sang true.
- Diagnostic endpoint được tạo hoặc publish.
- Debug port hoặc listener mới xuất hiện.
- Logging level tăng bất thường.
- Request body logging được bật.
- Source map được upload lên public storage.
- Quyền xem log hoặc diagnostic artifact thay đổi.
- Config store hoặc feature flag bị sửa ngoài change record.
- Diagnostic setting không tự hết hạn.
- Runtime config khác baseline.

Cảnh báo cần kèm service, environment, actor, source of change, timestamp và change ID. Không gửi giá trị secret hoặc payload nhạy cảm vào alert.

## 14. Bước 11 — Ứng phó khi debug setting bị bật ngoài dự kiến

1. Xác định workload, setting, thời điểm và nguồn thay đổi.
2. Đánh giá thông tin có thể đã được trả về client hoặc ghi vào log.
3. Tắt debug mode hoặc diagnostic exposure theo quy trình.
4. Chặn endpoint hoặc listener bị publish ngoài policy.
5. Xác minh cấu hình hiệu lực sau khi tắt.
6. Kiểm tra log, source map, dump và artifact có chứa secret hay dữ liệu nhạy cảm.
7. Nếu credential có thể đã lộ, thu hồi và xoay vòng theo quy trình.
8. Giữ audit và bằng chứng cần thiết.
9. Xác định nguyên nhân: default sai, override, thao tác thủ công hay pipeline.
10. Bổ sung policy và regression test để ngăn tái diễn.

Nếu log hoặc diagnostic artifact có secret, việc tắt debug không xóa được bản sao đã tồn tại. Cần đánh giá retention, quyền truy cập, export và khả năng thu hồi credential.

## 15. Case study: NovaPay xử lý debug mode production

### 15.1. Hiện trạng

Payment API trả stack trace cho một số lỗi. Request logging ghi một phần header và management endpoint được publish qua ingress nội bộ rộng. Debug flag bật trên một replica để điều tra độ trễ nhưng không có expiry.

### 15.2. Phân tích

- Stack trace tạo ra thông tin nội bộ trong public response.
- Header logging có nguy cơ ghi credential.
- Management endpoint có nhiều thông tin runtime.
- Debug setting thiếu owner, thời hạn và audit đầy đủ.
- Không có kiểm tra effective config sau deployment.

### 15.3. Biện pháp

- Chuyển public error response sang mã lỗi chung và correlation ID.
- Giữ stack trace trong log private có redaction.
- Loại bỏ authorization header và cookie khỏi log.
- Chuyển management endpoint sang private management network.
- Giới hạn diagnostic role và audit truy cập.
- Tắt debug flag sau khi thu thập bằng chứng cần thiết.
- Thêm expiry và tự động rollback cho diagnostic tạm thời.
- Thêm CI policy và runtime drift detection.

### 15.4. Tiêu chí nghiệm thu

| Kiểm tra | Kết quả mong đợi |
|---|---|
| Request gây exception | Response không có stack trace |
| Log request | Không chứa token hoặc cookie |
| Public ingress | Không truy cập management endpoint |
| Operator không có role | Không xem diagnostic detail |
| Debug flag hết hạn | Tự chuyển về trạng thái an toàn |
| Runtime config | Khớp baseline production |
| Source map | Không public ngoài policy |
| Thay đổi setting | Có actor, approver và audit |

### 15.5. Rủi ro còn lại

Diagnostic log vẫn có thể chứa thông tin nhạy cảm nếu schema hoặc redaction thay đổi. Management network và identity provider vẫn là dependency quan trọng. Cần review định kỳ, test redaction và kiểm tra quyền truy cập artifact chẩn đoán.

## 16. Chỉ số đánh giá

| Chỉ số | Ý nghĩa |
|---|---|
| Production debug compliance | Tỷ lệ workload có debug setting đúng baseline |
| Public diagnostic exposure | Số endpoint diagnostic public ngoài policy |
| Sensitive log findings | Số finding về secret hoặc dữ liệu nhạy cảm trong log |
| Temporary debug expiry compliance | Tỷ lệ setting tạm thời tự hết hạn đúng |
| Runtime config drift | Số workload khác baseline |
| Error response disclosure | Số response chứa internal diagnostic |
| Source map exposure | Số source map public ngoài policy |
| Diagnostic access review | Tỷ lệ quyền diagnostic được review |
| Debug port exposure | Số listener hoặc port debug không được phép |

Chỉ số cần được đo theo workload và environment. Một tỷ lệ tổng hợp cao có thể che khuất một service payment hoặc identity có mức quan trọng rất lớn.

## 17. Checklist kiểm soát debug setting

- [ ] Đã kiểm kê runtime debug, error handling, logging và diagnostic endpoint.
- [ ] Đã xác định source of truth và effective value của từng setting.
- [ ] Production debug mode mặc định tắt.
- [ ] Public response không chứa stack trace hoặc internal detail.
- [ ] Request logging dùng allowlist và redaction.
- [ ] Không ghi password, token, cookie hoặc secret.
- [ ] Diagnostic endpoint chỉ truy cập qua kênh được bảo vệ.
- [ ] Remote debugger và profiler listener không public.
- [ ] Source map và debug symbol được lưu theo policy.
- [ ] Thay đổi debug setting có owner, approver và audit.
- [ ] Diagnostic tạm thời có TTL và rollback tự động.
- [ ] CI/CD kiểm tra cấu hình trước deploy.
- [ ] Runtime monitoring phát hiện drift.
- [ ] Có test cho exception, log redaction và endpoint exposure.
- [ ] Diagnostic artifact được bảo vệ và xóa theo retention.
- [ ] Có quy trình xử lý nếu secret đã đi vào log hoặc dump.

## 18. Bài tập tự kiểm tra

**Bài tập 1 — Stack trace**

Một API production trả stack trace khi database timeout. Hãy xác định thông tin nào có thể bị lộ và đề xuất cách duy trì khả năng điều tra.

Gợi ý: trả error code và correlation ID; lưu exception detail trong log private; kiểm soát quyền, retention và redaction.

**Bài tập 2 — Request logging**

Một nhóm muốn ghi toàn bộ request body để điều tra lỗi thanh toán. Hãy phân tích rủi ro và thiết kế allowlist phù hợp.

Gợi ý: xác định trường cần cho chẩn đoán; loại bỏ token, cookie, thông tin thanh toán và dữ liệu cá nhân; dùng sampling và retention ngắn; test redaction.

**Bài tập 3 — Diagnostic endpoint**

Management endpoint chỉ được dự định cho operator nhưng ingress đang publish trong mạng rộng. Hãy đề xuất cách thu hẹp exposure và kiểm chứng.

Gợi ý: private management network, authentication, role riêng, ingress policy, audit và kiểm tra trực tiếp từ các vùng mạng không được phép.

**Bài tập 4 — Debug tạm thời**

Incident commander yêu cầu bật diagnostic sampling trong 30 phút. Hãy xác định các trường cần có trong change record và cách xác nhận setting đã tắt.

Gợi ý: service, instance, setting, scope, owner, approver, reason, expiry, rollback, audit; đọc effective runtime config và kiểm tra listener/log level sau khi hết hạn.

## 19. Kết luận

Debug setting hỗ trợ chẩn đoán nhưng có thể mở thêm endpoint, listener và đường lộ thông tin. Kiểm soát hiệu quả cần kiểm kê mọi nguồn debug, đặt production ở trạng thái an toàn mặc định, tách public error response khỏi diagnostic nội bộ, giảm thiểu dữ liệu log, giới hạn quyền và thời hạn khi bật chức năng tạm thời. CI/CD giúp ngăn cấu hình sai trước deploy, còn runtime monitoring phát hiện thay đổi sau deploy. Bằng chứng về effective configuration, access audit và teardown diagnostic giúp bảo đảm khả năng gỡ lỗi vẫn được duy trì mà không tạo ra bề mặt tấn công ngoài kiểm soát.
