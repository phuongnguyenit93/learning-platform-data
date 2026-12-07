# Giới hạn và điều kiện riêng cho phép thử có nguy cơ ảnh hưởng tính sẵn sàng

Trong kiểm thử bảo mật động (**DAST**), không phải mọi phép thử đều chỉ “đọc dữ liệu”. Một truy vấn tìm kiếm có thể kích hoạt database scan rất lớn; một form upload có thể khởi động worker chuyển đổi file; một phép thử timeout có thể giữ connection lâu; và một quy tắc active scan có thể phát ra nhiều request hoặc sửa dữ liệu nếu cấu hình không phù hợp. Những hành vi này có thể ảnh hưởng **tính sẵn sàng (availability)** ngay cả khi mục đích ban đầu chỉ là tìm điểm yếu bảo mật.

Bài học **“Giới hạn và điều kiện riêng cho phép thử có nguy cơ ảnh hưởng tính sẵn sàng”** thuộc chương **Cấu hình ứng dụng** của module **DEVSECOPS_SAST_DAST**. Theo mục tiêu của module, ta cần biết chọn **SAST** khi phân tích source code, chọn **DAST** khi cần xác minh hành vi ứng dụng đang chạy, đọc và xác nhận findings, xử lý cảnh báo sai, đưa kết quả vào CI/CD với **Semgrep**, **CodeQL** và **OWASP ZAP**. Với những kiểm tra có nguy cơ làm giảm availability, yêu cầu quan trọng hơn cả là **xác định phạm vi, ngân sách tác động, điều kiện khởi chạy và điều kiện dừng trước khi gửi request**.

Bài học chỉ trình bày những ví dụ **định lượng nhỏ, mô phỏng bằng unit test, hoặc request đơn có kiểm soát** trong local/staging được cấp phép. Không sử dụng flood, payload phá hoại, truy vấn cực lớn, khai thác dịch vụ thật hoặc những phép thử gây gián đoạn.

> **Thông điệp cốt lõi:** Một phép kiểm có giá trị phải chứng minh một **bất biến bảo mật** trong giới hạn đã được duyệt. Việc tạo ra sự cố hoặc làm hệ thống quá tải **không phải điều kiện bắt buộc** để xác minh cơ chế chống lạm dụng tài nguyên.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Nhận biết phép thử DAST nào có nguy cơ ảnh hưởng CPU, bộ nhớ, database, queue, kết nối, hệ thống phụ và người dùng.
2. Phân biệt **rủi ro của lỗ hổng cần tìm** với **rủi ro do chính phép thử gây ra**; phân loại phép kiểm theo tác động và mức phê duyệt cần thiết.
3. Xác định **host, operation, principal, fixture, time window, request budget, concurrency, timeout, retry và side-effect policy** cho từng lượt kiểm.
4. Thiết lập baseline, chỉ số giám sát, **ngưỡng dừng và rollback** phù hợp điều kiện của ứng dụng.
5. Kiểm giới hạn rate, size, page, complexity, timeout và quota bằng **unit/integration tests sát ngưỡng**, không cần bắn tải lớn.
6. Giải thích khi nào HTTP `429`, `403`, `413`, `503` hoặc `504` là một tín hiệu có ích, và tại sao chỉ mã HTTP chưa chứng minh hệ thống được bảo vệ.
7. Cấu hình chiến lược dùng ZAP: ưu tiên passive; chỉ dùng active checks có phê duyệt và trong phạm vi/độ tác động đã hiểu.
8. Dùng Semgrep/CodeQL để định vị các đường mã có thể thiếu limit, deadline, cancellation hay quota; đối chiếu với hành vi runtime.
9. Viết báo cáo phản ánh **bằng chứng và phần chưa kiểm**, rồi đưa các phép thử phù hợp vào CI/CD.

## 1. Tính sẵn sàng là gì và “ảnh hưởng” được hiểu như thế nào?

**Availability** là khả năng dịch vụ tiếp tục cung cấp chức năng theo những điều kiện về chất lượng, thời hạn và phạm vi mà tổ chức đã cam kết. Không nhất thiết phải “sập hoàn toàn” mới có sự cố availability.

Một phép thử có thể gây ảnh hưởng khi:
- Request hợp lệ của người dùng khác bị chậm hơn mức mục tiêu.
- CPU, RAM, số connection hoặc thread/worker bị chiếm giữ bất thường.
- Database connection pool, queue hoặc external API quota bị tiêu hao.
- Dịch vụ gọi tới đối tác vượt hạn mức hoặc bị khóa.
- Hàng đợi công việc tăng không được giải phóng, gây chậm kéo dài.
- Một luồng ghi tạo quá nhiều bản ghi hoặc gửi nhiều thông báo.
- Hệ thống autoscale tốn chi phí không dự kiến, nhưng trải nghiệm người dùng vẫn bị giảm.
- Healthcheck/load balancer đánh dấu instance lỗi, gây chuyển tải dây chuyền.

### 1.1. Vì sao cùng một request có thể có tác động khác nhau?

```mermaid
flowchart LR
    A["Một request DAST"] --> G["Gateway"]
    G --> S["Ứng dụng"]
    S --> D["Database / cache"]
    S --> Q["Queue / worker"]
    S --> X["External API"]
    D --> O["Độ trễ và connection pool"]
    Q --> W["Backlog và công việc chạy sau response"]
    X --> C["Quota, retry, chi phí và rate limit"]
```

Một response HTTP nhanh không tự chứng minh request nhẹ. Ví dụ `POST /exports` có thể trả `202 Accepted` ngay, nhưng sau đó tạo một công việc xuất dữ liệu tốn tài nguyên trong worker. Vì vậy phải đánh giá **đường xử lý đồng bộ và bất đồng bộ**.

### 1.2. Hai trục rủi ro độc lập

| Trục | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Rủi ro bảo mật cần phát hiện** | Nếu không có giới hạn, ứng dụng có thể bị lạm dụng ở mức nào? | API tìm kiếm thiếu giới hạn `pageSize` |
| **Rủi ro do phép thử** | Request của tester có thể gây tác động gì ở môi trường hiện tại? | Thử tìm kiếm dữ liệu lớn trên DB chia sẻ |

Một phát hiện tiềm năng có tác động bảo mật cao **không tự cho phép thực thi** bài test có tác động cao. Ta có thể xác minh guard bằng unit test, test proxy/gateway với một request sát ngưỡng, rồi dùng quy trình phê duyệt khác cho load testing chuyên biệt.

## 2. Không nhầm DAST bảo mật với stress test hoặc thử nghiệm khả năng chịu tải

| Loại hoạt động | Câu hỏi chính | Cách thực hiện thích hợp |
| --- | --- | --- |
| **SAST** | Mã có đường xử lý không giới hạn, thiếu timeout/quota không? | Semgrep, CodeQL, code review, unit tests |
| **DAST có kiểm soát** | Bản triển khai có thực sự từ chối một yêu cầu vượt ngưỡng nhỏ? | Một số request đơn, staging cô lập, metric xác nhận |
| **Integration/contract test** | Các thành phần thống nhất về giới hạn, lỗi và cleanup không? | Mock/fake backend, test fixtures và assertions |
| **Performance test** | Một workload đại diện đạt SLO không? | Kế hoạch và dữ liệu được phê duyệt riêng |
| **Load/stress/soak test** | Khi tăng tải hoặc chạy lâu, hệ thống đáp ứng thế nào? | Chương trình kiểm thử hiệu năng chuyên biệt, đội vận hành giám sát |
| **Chaos/failure injection** | Hệ thống phục hồi thế nào khi dependency lỗi? | Môi trường cô lập, failure injection được phê duyệt |
| **Production security validation** | Rào chắn quan trọng có hiện diện trên bản thật không? | Chỉ phép kiểm thấp tác động đã duyệt; ưu tiên quan sát thụ động |

**Bài này không yêu cầu stress test.** Nếu mục tiêu chỉ là kiểm `maxPageSize=50` có được áp dụng, một request `pageSize=51` tới dataset giả hoặc unit test validator là đủ cho câu hỏi đầu tiên. Không cần gửi hàng nghìn request.

### 2.1. “Dùng DAST” không đồng nghĩa “bật active scan trên toàn hệ thống”

Trong OWASP ZAP, **passive scanning** đọc traffic quan sát được; **active scanning** có thể phát sinh các biến thể request. Mức tác động phụ thuộc **rule, endpoint, dữ liệu và môi trường**, không chỉ tên “active”.

- Passive analysis thường rủi ro thấp hơn **khi traffic nguồn đã được tạo an toàn**.
- Spider/crawler cũng có thể tạo request và kích hoạt một số action nếu ứng dụng thiết kế không đúng.
- Active rules cho input có thể gọi API nhiều lần, thay đổi dữ liệu hoặc kích hoạt backend đắt.
- API scan tự động có thể đi qua các operation POST/PATCH/DELETE nếu không cấu hình phạm vi cẩn thận.
- ZAP không tự biết tác dụng phụ nghiệp vụ của mỗi operation.

Do đó **không có một công tắc “bật tất cả” mặc định an toàn** cho mọi target.

## 3. Phân loại phép thử theo tác động vận hành

Một hệ thống phân loại nội bộ có thể dùng bốn mức:

| Mức | Loại thử | Ví dụ | Điều kiện tối thiểu |
| --- | --- | --- | --- |
| **A0 — Phân tích tĩnh/mô phỏng** | Không gửi traffic tới target thật | SAST, unit test limit, mock timeout | Dùng trong PR; kiểm đúng mã và policy |
| **A1 — Quan sát hoặc kiểm nhẹ** | Traffic rất ít, chỉ truy cập an toàn | Đọc headers, một request GET hợp lệ, test auth health | Target và tài khoản được phép; không có side effect |
| **A2 — Boundary test giới hạn** | Một số request sát ngưỡng | `pageSize=MAX+1`, payload nhỏ vừa vượt body cap lab | Staging cô lập, request budget, metrics, owner đồng ý |
| **A3 — Test có ảnh hưởng trạng thái/worker** | Ghi dữ liệu hoặc gọi dịch vụ tốn tài nguyên | Upload file giả, tạo export job sandbox, test timeout mock | Phê duyệt rõ, fixture/cleanup, dependency mocks, rollback |
| **A4 — Thử nghiệm tải/thất bại nâng cao** | Có thể ảnh hưởng availability nghiêm trọng | Stress/soak/failure injection chuyên biệt | **Ngoài phạm vi DAST thường kỳ**; quy trình hiệu năng/chaos riêng |

Đây là **phân loại đào tạo do đội tự đặt**, không phải chuẩn phân loại chính thức của OWASP hoặc ZAP. Quan trọng là thống nhất điều kiện chạy trước khi lựa chọn rule.

### 3.1. Một rule có thể có mức tác động thay đổi theo endpoint

Rule thử dữ liệu đầu vào trên một endpoint đọc bộ nhớ có thể thuộc A1/A2. Cũng rule đó trên endpoint `POST /pay` có thể thuộc A3/A4 vì side effect và dịch vụ phụ. **Tác động phải được đánh giá trên operation thật**, không chỉ dựa trên họ lỗ hổng (SQL injection, XSS, SSRF, deserialization…).

### 3.2. Phương thức HTTP chỉ là gợi ý

`GET` và `HEAD` được thiết kế theo semantics an toàn, nhưng một ứng dụng lỗi vẫn có thể tạo side effect qua GET. `POST` không nhất thiết tạo thay đổi trạng thái nếu là validation endpoint. Vì vậy:
1. Đọc API contract và implementation.
2. Hỏi owner về side effect.
3. Kiểm request đi qua gateway và worker nào.
4. Nếu chưa rõ, **không xếp GET vào mức thấp chỉ vì tên method**.

## 4. Hồ sơ phê duyệt trước mỗi lượt kiểm có nguy cơ ảnh hưởng availability

Một phép thử A2/A3 cần có **hợp đồng chạy thử** đã được phê duyệt trước khi bật scanner.

| Trường | Nội dung phải rõ |
| --- | --- |
| **Owner / người phê duyệt** | Ai sở hữu dịch vụ, ai chịu trách nhiệm dừng/quay lui? |
| **Môi trường** | Local, staging riêng, sandbox hay production? Có dùng chung tài nguyên? |
| **Host/operation scope** | Host/path, HTTP methods, GraphQL operations, roles, tenants |
| **Mục tiêu test** | Bất biến nào cần chứng minh: từ chối vượt cap, timeout, queue bound…? |
| **Số request tối đa** | Tổng request, request theo operation, mức concurrency |
| **Thời gian thực thi** | Cửa sổ cho phép, deadline cứng |
| **Dữ liệu** | Fixture giả, trạng thái ban đầu và cách reset |
| **Dependency scope** | DB, queue, cache, SMTP, payment, webhook đã được cô lập chưa? |
| **Metrics** | CPU, DB latency, queue, 5xx, in-flight, user SLI |
| **Stop condition** | Ngưỡng cụ thể và ai có quyền dừng |
| **Cleanup/rollback** | Ai kiểm tra restoration và side effects sau run? |
| **Báo cáo** | Evidence, revision, scan config, exclusions, limitations |

**Không thực thi** nếu không xác định được owner, phạm vi hoặc điểm dừng cho phép thử có side effect.

### 4.1. Một test plan tốt giải thích *tại sao chỉ cần từng đó request*

Ví dụ mục tiêu: “Khi `pageSize` lớn hơn cap 20, request bị từ chối trước repository”. Kế hoạch có thể chỉ gồm:
- Một request hợp lệ `pageSize=20`.
- Một request vượt ngưỡng `pageSize=21`.
- Assertion repository call count bằng 0 cho case từ chối.
- Một request hợp lệ `pageSize=1` sau đó để kiểm hệ thống còn hoạt động.

Điều kiện “chạy 1.000 request để biết rate limit có thật không” **không phù hợp** với mục tiêu trên.

## 5. Chuẩn bị môi trường an toàn: cô lập quan trọng hơn khả năng khôi phục

### 5.1. Ưu tiên theo tầng

1. **Unit test validator**: không khởi động server, không gọi DB.
2. **Integration test với fake/mock dependency**: đo behavior, timeout và retry có kiểm soát.
3. **Staging cô lập**: tài khoản/dữ liệu giả, database và queue riêng, outbound service sandbox.
4. **Staging chia sẻ**: chỉ phép kiểm thấp tác động, có owner và giới hạn rõ.
5. **Production**: ưu tiên quan sát thụ động/telemetry, không tự thử tải hay failure injection.

### 5.2. “Staging” chưa chắc an toàn

Một staging được đặt trên subdomain riêng vẫn có thể:
- Dùng database hoặc connection pool chung.
- Gửi email/SMS thật.
- Gọi payment gateway thật.
- Dùng queue chung với worker production.
- Chạm object storage dùng chung.
- Dùng quota/license/cổng thanh toán của tổ chức.
- Cạnh tranh CPU với các dịch vụ khác trong cùng node cluster.
- Dùng chung cache/Redis namespace hoặc search index.

**Cô lập phải được xác minh theo dependency**, không chỉ theo tên môi trường.

### 5.3. Ma trận cô lập các thành phần

| Thành phần | Điều kiện cho phép thử |
| --- | --- |
| **Database** | Schema/database test riêng, snapshot/reset, giới hạn connection |
| **Queue/worker** | Queue test riêng, drain/cleanup, tối đa số job |
| **Email/SMS** | Mailbox/sink sandbox; không gửi cho người thật |
| **Payment** | Mock/sandbox, không charge thật |
| **Webhook** | Receiver test nội bộ, không gọi đối tác |
| **Object storage** | Bucket/prefix giả có lifecycle cleanup |
| **Cache** | Namespace test và key scoped |
| **Search engine** | Index test nhỏ, không reindex production |
| **Outbound HTTP/DNS** | Host allowlist/egress policy phù hợp |
| **Observability** | Có dashboard để theo dõi test và tác động |

Nếu không thể cô lập service phụ, chuyển bài kiểm sang **mock/integration test** hoặc ghi **not tested**, không âm thầm vượt phạm vi.

## 6. Thiết lập baseline trước khi chạy DAST

Không có baseline, rất khó biết latency hoặc 5xx tăng do phép thử hay do deployment, traffic nền hoặc database migration.

### 6.1. Baseline cần quan sát gì?

| SLI/metric | Mục đích | Nguồn minh họa |
| --- | --- | --- |
| Tỷ lệ request thành công | Kiểm chức năng người dùng còn hoạt động | Gateway/app HTTP metrics |
| Tỷ lệ `5xx` | Nhận biết lỗi backend | Gateway/error handler |
| Latency p50/p95/p99 | Quan sát chất lượng | Trace/metrics có đủ mẫu |
| CPU, RAM, GC | Giám sát worker runtime | Host/container metrics |
| DB connection pool | Tránh chạm giới hạn pool | DB/client pool metrics |
| DB query latency và slow queries | Nhận biết truy vấn đắt | DB metrics/tracing |
| Queue depth và age | Phát hiện backlog sau response | Broker/worker metrics |
| Pending jobs / job failures | Nhận biết side effects bất đồng bộ | Job metrics |
| Thread pool/concurrent requests | Nhận biết công việc đang giữ | Runtime metrics |
| External API errors/quota | Không ảnh hưởng đối tác | Dependency telemetry |
| Cache evictions/miss | Phát hiện tải bất thường | Cache metrics |
| Storage usage | Phát hiện upload/export ngoài dự kiến | Storage metrics |

### 6.2. Mốc đo nên lấy trong điều kiện tương đương

Khi so sánh:
- Cùng release artifact và database size đại diện.
- Cùng cấu hình feature flags.
- Không có migration/job lớn đang chạy.
- Biết traffic nền và các test khác.
- Có thể gắn correlation ID cho request thử.
- Tách kết quả của môi trường staging khỏi production SLO.

Không tạo một “baseline” từ một request duy nhất rồi khẳng định p95 có ý nghĩa thống kê. Với smoke test nhỏ, chỉ kết luận **bất biến chức năng và tín hiệu vận hành tại thời điểm kiểm**, không kết luận khả năng chịu tải toàn hệ thống.

## 7. Ngân sách request: đừng chỉ giới hạn request mỗi giây

Một ngân sách DAST có thể mô tả:

\[
B=(N_{\mathrm{total}},N_{\mathrm{perOperation}},C_{\mathrm{max}},T_{\mathrm{max}},D_{\mathrm{max}})
\]

Trong đó:
- \(N_{\mathrm{total}}\): tổng request tối đa trong lượt kiểm.
- \(N_{\mathrm{perOperation}}\): tối đa số lần gọi một operation.
- \(C_{\mathrm{max}}\): request đồng thời tối đa.
- \(T_{\mathrm{max}}\): thời gian thực thi tối đa.
- \(D_{\mathrm{max}}\): mức tiêu thụ công việc hoặc side effect được phép, nếu xác định được.

**Các giá trị do owner quyết định**, không lấy một con số mặc định rồi áp cho mọi ứng dụng.

### 7.1. Ví dụ ngân sách cực nhỏ để kiểm ranh giới

Với một endpoint đọc dữ liệu giả:
- Tối đa **3 request**: hợp lệ, vượt ngưỡng 1 đơn vị, kiểm phục hồi.
- Concurrency = **1**.
- Không retry tự động.
- Mỗi request có deadline ngắn hợp với SLA staging.
- Không dùng POST/PATCH/DELETE.
- Dừng nếu response bất thường hoặc có side effect.

Ví dụ này chỉ minh họa **logic ngân sách**, không phải giới hạn nên dùng cho mọi sản phẩm. Đối với một bài kiểm đơn giản, dùng unit test còn tốt hơn gửi HTTP.

### 7.2. Cost budget khác request count

Một request GraphQL có thể có chi phí lớn hơn nhiều request GET nhẹ. Nếu chỉ áp 100 request/phút:
- Alias/batching có thể tăng số resolver.
- Pagination lồng nhau có thể tăng số item.
- Một field có thể gọi nhiều service bên dưới.
- Một query sort/filter có thể quét lượng dữ liệu lớn.

Vì vậy cần kết hợp **request rate + cost per operation + concurrency + timeout + backend limits** theo thiết kế ứng dụng.

### 7.3. Batching có thể vượt bộ đếm HTTP

Một số GraphQL transport hỗ trợ HTTP batching; một request HTTP có thể chứa nhiều operations. Rate limiter chỉ đếm HTTP requests có thể bỏ sót tổng công việc. Hãy giới hạn số operations/batch hoặc tắt batching khi không cần, và tính cost aggregate ở server.

## 8. Giới hạn thời gian và khởi động công việc

Timeout có nhiều tầng, và chúng **không thay thế nhau**.

| Tầng | Giới hạn | Lưu ý |
| --- | --- | --- |
| Client/scanner | Tổng thời gian chờ response | Client bỏ cuộc chưa chắc backend dừng |
| Gateway/load balancer | Deadline kết nối/upstream | Có thể trả 504 nhưng service vẫn làm |
| Application request | Deadline theo operation | Cần truyền xuống subcalls |
| Resolver/service method | Per-call timeout | Phải xử lý tài nguyên và cancellation |
| Database | Statement/query timeout | Query có thể cần hủy theo driver/DB |
| Worker/queue | Job timeout và retries | HTTP 202 có thể chỉ là bắt đầu |
| External API | Connection/read timeout, retry budget | Không để chờ vô hạn |
| CI job | Tổng thời gian và cleanup | Workflow fail vẫn phải dọn test data |

### 8.1. “Nhận 504” không đồng nghĩa hệ thống đã tự bảo vệ

Một gateway trả `504 Gateway Timeout` có thể chỉ là **nơi ngừng chờ**, trong khi DB query vẫn chiếm connection. Khi test giới hạn:
1. Dùng **fake slow dependency** trong local integration test.
2. Gắn deadline ngắn do test kiểm soát.
3. Đảm bảo resolver/service nhận cancellation.
4. Quan sát số tác vụ còn chạy sau deadline.
5. Đảm bảo transaction/DB connection được cleanup.
6. Có test gọi lại operation nhẹ để chứng minh pool không bị giữ vô hạn.

Không cố làm chậm DB production để xác minh cancellation.

### 8.2. Timeout quá ngắn cũng có tác dụng phụ

Nếu timeout nhỏ hơn latency bình thường:
- Request hợp lệ bị fail.
- Retry tự động tăng tải.
- Client gửi lại operation ghi và gây trùng.
- Queue xuất hiện nhiều job lặp.
- Circuit breaker kích hoạt sai.

Vì vậy deadline là **chính sách cân bằng availability và công việc hợp lệ**, cần dựa trên SLO, workload và retry semantics.

## 9. Retry, backoff và khuếch đại tải

Một lỗi tạm thời không nhất thiết đáng sợ, nhưng **nhiều tầng cùng retry** có thể khuếch đại lượng công việc.

```mermaid
flowchart TD
    A["Một yêu cầu gốc"] --> B["Client retry"]
    B --> C["Gateway retry"]
    C --> D["Application retry"]
    D --> E["Downstream retry"]
    E --> F["Nhiều lượt xử lý từ một yêu cầu"]
```

Ví dụ mỗi tầng cho retry nhiều lần có thể làm tổng công việc tăng nhanh. Không cần thực nghiệm bằng flood; **review cấu hình retry ở mọi tầng** và viết test giả lập dependency lỗi.

### 9.1. Những nguyên tắc bảo vệ

- Có **retry budget** và số lần thử tối đa.
- Chỉ retry những lỗi và phương thức **thực sự an toàn** theo semantics.
- Dùng exponential backoff và jitter ở nơi phù hợp.
- Tôn trọng `Retry-After` nếu contract và cơ chế cho phép.
- Dùng **idempotency key** hoặc cơ chế chống trùng cho những thao tác ghi được thiết kế để retry.
- Tránh retry vô hạn khi backend trả 429 hoặc hết quota.
- Có stop condition khi dependency lỗi liên tiếp.
- Có bulkhead/circuit breaker để cô lập dịch vụ yếu.

**Không retry một POST tạo thanh toán** chỉ vì “client timeout” nếu chưa có cơ chế idempotency và điều kiện giao dịch rõ.

## 10. Rate limiting và quota: test nhỏ tại ngưỡng

Rate limit thường giới hạn số hành động trong một khoảng thời gian; quota có thể giới hạn chi phí tài nguyên, dung lượng, số job hoặc số thao tác theo principal/tenant.

### 10.1. Định danh cần giới hạn

| Đối tượng | Ví dụ policy | Rủi ro nếu thiếu |
| --- | --- | --- |
| IP hoặc client session | Giới hạn truy cập anonymous | Một nguồn có thể gửi quá nhiều request |
| Principal/user | Giới hạn API theo tài khoản | Một tài khoản hợp lệ lạm dụng chức năng |
| Tenant/tổ chức | Tổng quota cho nhiều accounts | Nhiều user cùng tenant vượt ngân sách chung |
| API key/service identity | Quota theo integration | Một client M2M gây ảnh hưởng cả hệ thống |
| Operation | Quota riêng cho export/upload/report | Một endpoint đắt làm nghẽn tài nguyên |
| Global backend | Connection/concurrency cap | Nhiều tenant cộng lại làm cạn pool |
| Worker queue | Số job/in-flight/size | Backlog kéo dài sau request |
| Downstream service | Rate/connection/circuit breaker | Tác động đối tác và chi phí |

### 10.2. Từ chối rate-limit khác lỗi backend

Một response minh họa:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 10
Content-Type: application/json

{"error":"rate_limit_exceeded"}
```

Khi test thật, API có thể dùng code/format khác theo contract. **Một 429 đơn lẻ không chứng minh hệ thống chịu tải tốt**, và 429 cũng không nói rằng backend work đã dừng nếu handler đã tạo job trước khi trả lỗi.

### 10.3. Test giới hạn mà không tạo tải lớn

Trong **local unit test**, dùng **đồng hồ giả (fake clock)** và số request nhỏ:
1. Cấu hình limit lab bằng 2 trong một cửa sổ giả định.
2. Gửi hai hành động qua limiter **in-memory**; chấp nhận.
3. Gửi hành động thứ ba; kỳ vọng từ chối **trước** business handler.
4. Tiến đồng hồ giả qua ranh giới window.
5. Kiểm limiter cho phép lại theo semantics đã chọn.
6. Kiểm quota theo user khác và tenant chung bằng fixture.

Cách này kiểm logic limit mà không cần chờ phút thực hoặc phát hàng trăm request vào API.

## 11. Kích thước request/body và file upload

Những endpoint nhận JSON, multipart upload, archive hoặc ảnh/video có thể gặp nguy cơ bộ nhớ, CPU và storage nếu không giới hạn kích thước và chi phí xử lý.

### 11.1. Nhiều loại giới hạn cùng tồn tại

- Giới hạn byte của body ở gateway.
- Giới hạn multipart/file mỗi phần và tổng request.
- Giới hạn file count.
- Giới hạn content type và định dạng được hỗ trợ.
- Giới hạn số bản ghi JSON array, độ sâu object, số trường.
- Giới hạn kích thước **sau giải nén/giải mã**, không chỉ compressed bytes.
- Giới hạn thời gian parser/decoder.
- Giới hạn CPU/memory cho job chuyển đổi/preview.
- Storage quota và retention policy.
- Tài khoản/tenant quota cho số file và job đang xử lý.

### 11.2. Vì sao kiểm body cap bằng file lớn là không cần thiết?

Nếu cap lab là 1 KiB, test:
- Body hợp lệ 1.023 byte.
- Body vượt cap 1.025 byte.
- Nếu policy coi đúng 1.024 byte là hợp lệ, thêm một phép đúng ranh giới.

Không dùng file hàng gigabyte để chứng minh giới hạn **1 KiB**. Test chỉ cần vượt ranh giới một lượng nhỏ, đồng thời kiểm **server có đọc body trước khi từ chối không** nếu có telemetry phù hợp.

### 11.3. File nén và kích thước sau giải nén

Một file nén nhỏ có thể phình lớn sau giải nén. Trong bài thực hành chỉ cần:
- Review thư viện parser và cấu hình size/entry limits.
- Unit test một archive **nhỏ, tạo trong lab** với vài entry theo ngưỡng rất thấp.
- Kiểm hệ thống từ chối trước khi cấp phát vượt budget.
- Không xây payload “compression bomb” hoặc thử trên storage dùng chung.

Nếu chương trình xử lý file có worker riêng, kết quả HTTP 200/202 chỉ xác nhận request được nhận; phải kiểm worker job và cleanup.

## 12. Regex, parser và xử lý chuỗi tốn thời gian

Một số endpoint dùng regular expression, parser, template engine hoặc transform trên dữ liệu do user điều khiển. Một pattern regex có thể khiến thời gian xử lý tăng bất thường với một số dạng input; nguy cơ thường được gọi là **ReDoS** khi liên quan đến cơ chế backtracking.

### 12.1. DAST không cần thử input cực dài

Để kiểm một pattern đáng nghi:
1. Dùng SAST/code review xác định regex, thư viện và nguồn input.
2. Phân tích cấu trúc pattern và các trường hợp rủi ro.
3. Viết unit test với **chuỗi ngắn và giới hạn kích thước**, hoặc dùng phương pháp kiểm tĩnh chuyên biệt.
4. Sửa pattern/giới hạn input/đổi engine khi phù hợp.
5. Test regression trong thời hạn và dataset nhỏ.
6. Không cố tạo input làm treo worker trên staging chia sẻ.

### 12.2. Bảo vệ nhiều lớp

- Giới hạn chiều dài và loại dữ liệu đầu vào.
- Tránh regex cấu trúc dễ gây backtracking không cần thiết.
- Dùng parser/regex engine có bảo đảm phù hợp use case khi có thể.
- Giới hạn thời gian và số worker xử lý.
- Dùng circuit breaker hoặc queue nếu tác vụ tốn chi phí.
- Có metric riêng cho parser/validation latency.

Chỉ thấy một request chậm **chưa đủ xác nhận ReDoS**; có thể do DB, cache, network hoặc xử lý khác.

## 13. Truy vấn database và phân trang: chống công việc không giới hạn

Một endpoint tìm kiếm có thể trả ít bản ghi nhưng vẫn buộc database scan/sort lượng lớn dữ liệu. Với `pageSize`/`limit`:
- Có **default** nếu client không cung cấp.
- Có hard cap ở **server**.
- Áp giới hạn trong truy vấn DB, không chỉ cắt mảng sau khi tải tất cả.
- Không cho `pageSize` âm, không hợp lệ hoặc cực lớn.
- Kiểm `sort`/`filter` theo allowlist và index/plan.
- Có DB statement timeout và connection pool limit.
- Cân nhắc cursor và data indexing phù hợp với dataset.
- Tách export/report lớn thành async job có quota nếu cần.

### 13.1. Một test có kiểm soát

Giả sử contract cap `pageSize=20`:
- `GET /search?pageSize=20`: positive control.
- `GET /search?pageSize=21`: kỳ vọng reject hoặc clamp **theo contract**.
- Kiểm DB query/rows fetched qua instrumentation test.
- Gọi lại một search nhỏ để xác minh không tồn tại trạng thái lỗi.

Không cần tạo millions of rows; nếu mục tiêu là **đúng validation**, test trên fixture nhỏ và DB mock. Nếu mục tiêu là hiệu năng ở dữ liệu lớn, chuyển sang **performance test có phê duyệt riêng**.

## 14. GraphQL complexity, depth, alias và batching

GraphQL có thể đặt nhiều bề mặt xử lý dưới `/graphql`. Những giới hạn nên xem:
- Request body/AST nodes.
- Query depth.
- Số field/aliases và chi phí từng field.
- List pagination, nested cardinality.
- Fragment expansion.
- HTTP batching và aggregate cost.
- Concurrency/cost-aware tenant quota.
- Resolver timeout, DataLoader và DB query budget.
- Permission theo field/object để tránh chạy resolver đắt cho user thiếu quyền.

### 14.1. Mô hình chi phí đơn giản

Một số hệ thống dùng mô hình ước lượng:

\[
C(f)=w(f)+m(f)\sum_{c\in children(f)}C(c)
\]

Ở đây \(w\) là trọng số field và \(m\) là số phần tử dự kiến của list. Công thức chỉ là **mô hình minh họa**, không phải chuẩn duy nhất của GraphQL.

Để test `maxCost=30` trong lab:
- Một query có estimated cost 26 được phép nếu đủ quyền.
- Một query có estimated cost 31 bị từ chối **trước resolver**.
- Một query depth thấp nhưng dùng field rất đắt vẫn có thể bị từ chối.
- Không sử dụng query rất sâu hay alias lặp hàng nghìn lần.

### 14.2. Bounded test vẫn cần backend metric

Một GraphQL response có `errors` và HTTP 200 có thể là **từ chối cost hợp lệ theo contract**; phải xem mã lỗi và kiểm resolver không chạy. Một HTTP 504 do gateway timeout **không được coi là bằng chứng cost control đã hoạt động**.

## 15. Tác vụ bất đồng bộ: email, export, preview và worker

Một request `POST /exports` có thể trả 202 rất nhanh:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json

{"jobId":"export-job-test-1","state":"QUEUED"}
```

Nhưng worker có thể:
- Đọc nhiều bản ghi.
- Tạo file lớn.
- Gọi hệ thống lưu trữ.
- Gửi email khi xong.
- Retry sau lỗi.
- Cạnh tranh queue/concurrency với công việc khác.

### 15.1. Giới hạn cần được áp ở đâu?

| Vị trí | Kiểm soát |
| --- | --- |
| API khi nhận request | Authz, quota, idempotency, max items, input validation |
| Queue | Max job count/size, per-tenant quota, scheduling/fairness |
| Worker | Concurrency, memory/time budget, cancellation, retry cap |
| Database | Query/transaction timeout và index |
| Storage | File size, upload bandwidth, retention |
| Notification | Sink sandbox, không gửi thật trong DAST |
| Monitoring | Queue age, dead-letter, active jobs, outbox status |

Một test chống lạm dụng tài nguyên **không đạt** nếu API trả 429 nhưng trước đó vẫn tạo job hàng loạt.

### 15.2. Kịch bản test không cần làm worker tải nặng

- Dùng **fake queue** kiểm max pending jobs.
- Dùng **fake worker** với một nhiệm vụ nhỏ, xác minh deadline.
- Kiểm idempotency cùng một operation test hai lần **trong local integration test**.
- Kiểm rollback/cleanup khi job bị hủy.
- Chỉ chạy **một job giả** trên staging nếu có owner và sandbox.

## 16. SSRF, outbound calls và giới hạn side effect

Một API nhận URL hoặc webhook destination có thể khiến server tạo outbound request. Rủi ro bảo mật có thể liên quan **SSRF** hoặc lạm dụng tài nguyên/chi phí. Với bài kiểm availability, điều kiện tối thiểu là:
- Chỉ gửi tới **endpoint test do đội sở hữu**.
- Có host/port/protocol allowlist và egress restrictions.
- Không gửi request tới internal metadata service, mạng nội bộ hoặc bên thứ ba ngoài scope.
- Có connect/read timeout và redirect policy.
- Có quota/circuit breaker cho outbound requests.
- Có receiver giả và kiểm một yêu cầu đơn trong lab.
- Không dùng các địa chỉ đặc biệt hoặc danh sách target để dò mạng.

Một request đến URL ngoài scope có thể vừa gây vấn đề an toàn thông tin vừa gây tác động vận hành. **Không dùng chính scanner để tự khám phá mạng hoặc ép backend gọi endpoint không được cấp phép.**

## 17. Authentication, lockout và availability của người dùng

Một số active checks lặp request có thể kích hoạt:
- Account lockout hoặc MFA challenge.
- Login throttling.
- Rate limiting của identity provider.
- Logout/invalidation của session test.
- Ban IP hoặc WAF rule chung.
- Hết quota token endpoint.

Nếu dùng **tài khoản thật hoặc IP dùng chung**, phép thử có thể làm người dùng hợp lệ không đăng nhập được.

### 17.1. Cách kiểm an toàn

- Tạo tài khoản test riêng với quyền tối thiểu.
- Ghi số lần login/auth requests được phép.
- Không gửi nhiều password sai để thử lockout trên hệ thống chung.
- Kiểm policy lockout qua unit/integration test với fake clock.
- Nếu cần test runtime, chỉ vài request theo plan và owner phê duyệt.
- Không “tăng concurrency” để khắc phục scan bị 401/429.
- Dừng khi tài khoản test bị khóa hoặc IdP báo throttle.

**Auth failure là coverage gap cho những kịch bản cần phiên**, không phải bằng chứng quyền hoặc resource limits đã pass.

## 18. Giám sát và điều kiện dừng: thiết kế “stop trước khi gây hại”

**Stop condition** phải được xác định **trước** khi quét và có cơ chế thực thi được. Đừng đặt ngưỡng tùy tiện cho mọi ứng dụng; ngưỡng phải dựa trên baseline/SLO và sự đồng ý của owner.

### 18.1. Ma trận trigger

| Trigger | Dấu hiệu | Hành động |
| --- | --- | --- |
| **Sai scope** | Host/method/operation ngoài allowlist | Dừng ngay; không retry |
| **Sai identity** | Scanner dùng nhầm principal/tenant | Dừng các test có auth; xác minh lại |
| **Vượt request/time budget** | Counter/deadline đạt mức đã duyệt | Ngừng gửi request mới |
| **Side effect bất ngờ** | Tạo job, email hoặc dữ liệu ngoài fixture | Dừng ngay, kiểm trạng thái và cleanup |
| **5xx tăng bất thường** | Vượt ngưỡng vận hành được phê duyệt | Dừng active checks, báo owner |
| **Latency/CPU/DB tăng** | SLI/metric vượt giới hạn đã chọn | Dừng và điều tra tác động |
| **Queue backlog** | Job age/depth tăng bất thường | Dừng test ghi và hỗ trợ drain |
| **Dependency quota warning** | Đối tác/gateway báo giới hạn | Dừng outbound tests |
| **Mất observability** | Không nhận được metrics/trace cần giám sát | Dừng phần test có rủi ro |
| **Hết thời gian phê duyệt** | Vượt change window | Dừng và cleanup |

### 18.2. Ngưỡng tương đối và ngưỡng tuyệt đối

Ví dụ minh họa **không phải con số mặc định**:
- Một ngưỡng **tuyệt đối**: “không tạo quá 1 export job test”.
- Một ngưỡng **tương đối**: “nếu DB latency vượt baseline đã được owner duyệt thì dừng”.
- Một ngưỡng **thời gian**: “dừng mọi test active trước khi kết thúc change window”.
- Một ngưỡng **trạng thái**: “nếu xuất hiện response 5xx không mong muốn, dừng ngay và triage”.

Ngưỡng tương đối có thể nhiễu do traffic nền; cần dashboard/owner xác nhận. Khi chưa có metric đủ tin cậy, **đừng nâng cấp loại test**.

### 18.3. Dừng scanner không luôn dừng hậu quả

Khi dừng gửi request, công việc đã bắt đầu trong DB, queue hoặc remote service vẫn có thể chạy. Vì vậy cần:
1. Dừng request mới.
2. Xác định các job/transactions đã được tạo.
3. Cancel/drain trong phạm vi quyền và API được hỗ trợ.
4. Theo dõi metric trở về mức ổn định.
5. Cleanup fixture và credential.
6. Ghi trạng thái những tác vụ chưa thể thu hồi.

Không “xóa hàng loạt” trực tiếp trên DB để cleanup nếu không có kế hoạch restore được duyệt.

## 19. Đặc điểm của một “kill switch” hiệu quả

Một kill switch có thể là nút dừng pipeline, lệnh dừng ZAP job hoặc feature flag của test harness. Tuy nhiên:
- Phải **ngăn phát request mới** ngay.
- Có người trực tiếp biết cách dùng.
- Dùng được khi CI mất kết nối hoặc job timeout.
- Có phương án hủy/cleanup tác vụ đã tạo nếu hệ thống hỗ trợ.
- Không phụ thuộc duy nhất vào một dashboard đang bị ảnh hưởng.
- Có audit trail: ai dừng, tại sao, thời điểm, những test nào chưa hoàn tất.

**Một checkbox “stop_on_failure: true” trong YAML tự đặt không có tác dụng nếu pipeline không thực thi nó.**

### 19.1. Fail-closed khi thiếu điều kiện

Nếu thiếu một trong các điều kiện thiết yếu, **không bắt đầu active test**:
- Target không đúng staging đã duyệt.
- Không xác minh được tài khoản/role.
- Không có request budget.
- Mất metrics quan sát.
- Không có cleanup/rollback cho write operation.
- Dependency vẫn trỏ production.
- Không rõ rule active có side effect gì.

Việc chuyển sang passive/source review và ghi **deferred** là một lựa chọn hợp lý, không phải bỏ qua bảo mật.

## 20. Test theo ngưỡng: đúng bản chất mà không tạo tải

Một phép thử giới hạn nên có ba phần:
- **Positive control:** request hợp lệ sát ngưỡng được xử lý đúng.
- **Negative control:** request chỉ vượt ngưỡng **một đơn vị nhỏ** bị từ chối.
- **Recovery control:** request hợp lệ nhỏ sau khi bị từ chối vẫn hoạt động.

Ví dụ API upload lab có max 1.024 byte:
- Upload 1.023 byte: accepted.
- Upload 1.025 byte: rejected.
- Upload 64 byte: accepted sau đó.

Có thể cần thêm test đúng 1.024 byte để xác minh inclusive/exclusive boundary. Nếu ứng dụng chọn **clamp** thay vì reject, expected phải ghi rõ theo contract, không tự gán 4xx là bắt buộc.

### 20.1. Kiểm “từ chối trước công việc tốn kém”

Một test chỉ assert `400` hay `413` là chưa đủ. Nếu request đã được parse/copy vào RAM hoặc job đã được enqueue trước khi trả lỗi, cơ chế giới hạn có thể quá muộn.

Trong integration test dùng fake dependency:
- Đếm số lần repository được gọi.
- Đếm số job được queue.
- Đếm số outgoing RPC.
- Kiểm count bằng **0** khi input vượt cap.
- Kiểm không có dữ liệu bị ghi.

### 20.2. Unit test kiểm logic, runtime smoke test kiểm wiring

Unit test chứng minh validator đúng trong isolation. Một request smoke trên staging chứng minh thành phần **đã được nối vào đường xử lý runtime**. Hai lớp cần bổ sung nhau; không cần tạo tải lớn để chuyển từ unit sang runtime validation.

## 21. Lab Python: bộ kiểm “được phép chạy hay không” không tạo request mạng

Ví dụ dưới đây mô phỏng **preflight gate** cho một kế hoạch DAST. Nó không mở socket, không chạy scanner, không tạo workload. Các giới hạn số trong mã chỉ để người học thấy cơ chế **fail-closed**.

```python
# training_scan_gate.py -- mô hình unit test, KHÔNG gửi HTTP.
from dataclasses import dataclass
import unittest


@dataclass(frozen=True)
class ScanPlan:
    target: str
    approved: bool
    isolated_environment: bool
    valid_test_identity: bool
    observability_ready: bool
    has_side_effects: bool
    cleanup_ready: bool
    external_integrations_sandboxed: bool
    max_requests: int
    max_concurrency: int
    duration_seconds: int


ALLOWED_TARGET = "https://staging.example.test"
REQUEST_BUDGET = 3
CONCURRENCY_BUDGET = 1
DURATION_BUDGET_SECONDS = 60


def check_plan(plan: ScanPlan) -> tuple[bool, str]:
    if plan.target != ALLOWED_TARGET:
        return False, "WRONG_TARGET"
    if not plan.approved:
        return False, "NO_APPROVAL"
    if not plan.isolated_environment:
        return False, "NOT_ISOLATED"
    if not plan.valid_test_identity:
        return False, "INVALID_IDENTITY"
    if not plan.observability_ready:
        return False, "NO_MONITORING"
    if plan.max_requests < 1 or plan.max_requests > REQUEST_BUDGET:
        return False, "REQUEST_BUDGET"
    if plan.max_concurrency != CONCURRENCY_BUDGET:
        return False, "CONCURRENCY_BUDGET"
    if plan.duration_seconds < 1 or plan.duration_seconds > DURATION_BUDGET_SECONDS:
        return False, "DURATION_BUDGET"
    if plan.has_side_effects:
        if not plan.cleanup_ready:
            return False, "NO_CLEANUP"
        if not plan.external_integrations_sandboxed:
            return False, "EXTERNAL_INTEGRATION_UNSAFE"
    return True, "ALLOWED"


def safe_plan(**changes):
    base = {
        "target": ALLOWED_TARGET,
        "approved": True,
        "isolated_environment": True,
        "valid_test_identity": True,
        "observability_ready": True,
        "has_side_effects": False,
        "cleanup_ready": False,
        "external_integrations_sandboxed": False,
        "max_requests": 3,
        "max_concurrency": 1,
        "duration_seconds": 60,
    }
    base.update(changes)
    return ScanPlan(**base)


class ScanPlanGateTests(unittest.TestCase):
    def test_valid_read_only_plan(self):
        self.assertEqual(check_plan(safe_plan()), (True, "ALLOWED"))

    def test_wrong_host_is_blocked(self):
        self.assertEqual(
            check_plan(safe_plan(target="https://other.example.test"))[1],
            "WRONG_TARGET",
        )

    def test_missing_approval_is_blocked(self):
        self.assertEqual(
            check_plan(safe_plan(approved=False))[1],
            "NO_APPROVAL",
        )

    def test_unisolated_environment_is_blocked(self):
        self.assertEqual(
            check_plan(safe_plan(isolated_environment=False))[1],
            "NOT_ISOLATED",
        )

    def test_missing_monitoring_is_blocked(self):
        self.assertEqual(
            check_plan(safe_plan(observability_ready=False))[1],
            "NO_MONITORING",
        )

    def test_request_budget_is_enforced(self):
        self.assertEqual(
            check_plan(safe_plan(max_requests=4))[1],
            "REQUEST_BUDGET",
        )

    def test_concurrency_budget_is_enforced(self):
        self.assertEqual(
            check_plan(safe_plan(max_concurrency=2))[1],
            "CONCURRENCY_BUDGET",
        )

    def test_side_effect_needs_cleanup(self):
        self.assertEqual(
            check_plan(safe_plan(has_side_effects=True))[1],
            "NO_CLEANUP",
        )

    def test_side_effect_needs_dependency_sandbox(self):
        self.assertEqual(
            check_plan(safe_plan(
                has_side_effects=True,
                cleanup_ready=True,
                external_integrations_sandboxed=False,
            ))[1],
            "EXTERNAL_INTEGRATION_UNSAFE",
        )

    def test_sandboxed_write_plan_can_pass_gate(self):
        self.assertEqual(
            check_plan(safe_plan(
                has_side_effects=True,
                cleanup_ready=True,
                external_integrations_sandboxed=True,
            )),
            (True, "ALLOWED"),
        )


if __name__ == "__main__":
    unittest.main()
```

Lệnh dành cho **người học** nếu tự lưu file vào lab:

```bash
python -m unittest -v training_scan_gate
```

Bước soạn tài liệu **không chạy Python**. Code chỉ cho thấy **gate logic**; “ALLOWED” trong mô phỏng không phải phê duyệt thực tế, không thể thay xác nhận owner, xác thực host, việc kiểm tra các dependency và khả năng thực thi ngân sách trong scanner.

### 21.1. Các giới hạn của lab

- Không kiểm ZAP hoặc mạng thật.
- Không đo CPU/latency, không khởi động worker.
- Không tự xác thực người đã phê duyệt.
- Không thể chứng minh staging thật đã cô lập.
- Không cưỡng chế request budget tại proxy.
- Không hủy các request đang chạy.
- Không cho phép gọi route ngoài operation allowlist chỉ nhờ host đúng.
- Không thể thay change-management và runbook của tổ chức.

Một pipeline thật cần dùng **signed/approved config**, runtime checks, logging và một **client/wrapper có counter/stop mechanism**; có thể chọn công cụ hỗ trợ quản lý ngân sách phù hợp.

## 22. Lab giả lập giới hạn ở backend: kiểm trước side effect

Ví dụ một validator cho phép tối đa 2 công việc export đang chờ trong queue **giả**:

```python
# Minh họa unit test nhỏ; không kết nối queue thật.
class FakeQueue:
    def __init__(self):
        self.pending = []

    def enqueue(self, name):
        self.pending.append(name)


def schedule_export(queue: FakeQueue, tenant: str, max_pending: int = 2):
    if len(queue.pending) >= max_pending:
        return {"accepted": False, "reason": "QUEUE_QUOTA"}
    queue.enqueue("export-for-" + tenant)
    return {"accepted": True, "reason": "QUEUED"}


def test_queue_bound():
    q = FakeQueue()
    assert schedule_export(q, "tenant-test")["accepted"]
    assert schedule_export(q, "tenant-test")["accepted"]
    denied = schedule_export(q, "tenant-test")
    assert denied == {"accepted": False, "reason": "QUEUE_QUOTA"}
    assert len(q.pending) == 2
```

Đây là mô hình **queue chung**, chưa xử lý quota per-tenant, race condition/concurrent requests hoặc persistence. Dùng trong đào tạo để thấy bất biến **“reject trước enqueue”**, không sao chép làm production queue limiter. Thực tế cần transaction/atomic counters và cơ chế reset quota đáng tin.

### 22.1. Race condition của quota

Nếu hai request đồng thời đều thấy `pending=1` rồi cùng enqueue, giới hạn 2 có thể bị vượt. Không cần flood để kiểm:
- Dùng **unit/integration test có hai tác vụ đồng bộ bằng barrier** trong database/fake queue.
- Kiểm quota update nguyên tử.
- Không dựa vào `if count < MAX` mà không có cơ chế đồng bộ khi concurrency có thể xảy ra.
- Review các tình huống retry/duplicate event.

Để chứng minh atomicity trên queue/DB thật, cần test có phạm vi và phê duyệt tương ứng.

## 23. ZAP: chọn nhóm phép thử phù hợp với availability budget

### 23.1. Khởi đầu từ passive-oriented baseline

Một lệnh minh họa khi bản ZAP đã cung cấp script và target được phép:

```bash
# Chỉ minh họa trên staging được phê duyệt.
zap-baseline.py \
  -t https://staging.example.test \
  -J zap-passive-report.json
```

Lệnh này thường tổ chức một lượt khám phá/quan sát và passive checks; **không bảo đảm không phát request** vì spider/crawl có thể hoạt động. Nó cũng **không kiểm đầy đủ** rate limit, queue quota, cancellation hoặc độ phức tạp truy vấn.

Trước khi chạy:
1. Xác nhận host và route/operation theo scope.
2. Kiểm spider sẽ đi qua những link/form nào.
3. Tránh route có side effect qua GET.
4. Xác định tài khoản test và session handling nếu cần.
5. Ghi số request tối đa và cách dừng ở pipeline/harness.
6. Bảo vệ log có cookie/token.

### 23.2. Active scan phải có profile riêng

Đối với ZAP active rules hoặc API scan:
- Xem danh sách **rule ID và mô tả hành vi** thực sự bật ở phiên bản đang cài.
- Loại những rule hoặc request có nguy cơ ảnh hưởng availability nếu không có sandbox.
- Dùng **Context, include/exclude scope, scan policy, target allowlist** phù hợp.
- Giới hạn tốc độ, concurrency, duration và độ mạnh quét **bằng các cơ chế được phiên bản/tool hỗ trợ**; nếu thiếu, dùng wrapper/gateway kiểm soát bổ sung.
- Không coi setting “threshold” của rule là giới hạn tác động vật lý.
- Không để ZAP tự đi qua payment, export, delete hoặc URL đối tác.
- Dừng nếu metrics vượt ngưỡng hoặc auth/session lỗi.
- Xác minh report có scope/rules executed, không chỉ số alerts.

**Không phát minh tên option cấu hình của ZAP** rồi cho rằng scanner tự thi hành. Khi triển khai phải đối chiếu tài liệu của **phiên bản và add-on đang dùng**.

### 23.3. Phân nhóm job thay vì “Scan all”

| Job | Cấp | Mục tiêu | Ranh giới |
| --- | --- | --- | --- |
| **SAST/Config Review** | A0 | Tìm code thiếu limit/quota/timeout | Không gọi target |
| **Passive Header/Traffic** | A1 | Quan sát response an toàn | Chỉ traffic/route đã duyệt |
| **Boundary Validator Smoke** | A2 | Kiểm cap +1, timeout mock | Số request nhỏ, dữ liệu giả |
| **Authenticated API Policy Tests** | A2 | Kiểm quyền, quota theo principal | Tài khoản test, operation readonly |
| **File/Export Sandbox Tests** | A3 | Kiểm worker queue/upload limits | Dependency mocks, cleanup/rollback |
| **Load/Chaos Program** | A4 | Kiểm chịu tải/phục hồi | Quy trình chuyên biệt ngoài DAST thường kỳ |

Một job có nhiều route nên được phân loại theo **tác động cao nhất của những route được phép**, không gắn mặc định A1 cho mọi hành động vì nó chạy từ ZAP baseline.

## 24. SAST: tìm các dấu hiệu có thể gây hao tài nguyên

Khi review source, cần tìm cả lỗi trực tiếp và những chỗ thiếu giới hạn gián tiếp.

### 24.1. Nguồn và đường xử lý đáng xem

| Source không tin cậy | Sink/đường xử lý | Câu hỏi bảo mật |
| --- | --- | --- |
| `pageSize`/`limit` | Repository, search service | Có default, cap và DB LIMIT thật không? |
| JSON body/array | Parser, batch processing | Có body size, element count và time budget? |
| File upload | Decompress, image/video convert | Có max decoded size, worker quota và cleanup? |
| URL/webhook target | HTTP client, DNS, redirect | Có allowlist, egress policy, timeout, retry budget? |
| GraphQL query | Resolver, DataLoader, DB | Có depth/cost/pagination và authorization? |
| Regex input | Pattern match, parser | Có input cap và pattern an toàn? |
| Report/export | DB scan, queue, storage | Có quota, asynchronous job limit và cancellation? |
| Token/login request | Password hashing, IdP | Có lockout/rate limit không gây self-DoS? |
| User-defined filters | DB sort/group/aggregate | Có index, query plan và execution budget? |

### 24.2. Dấu hiệu cấu hình đáng review

- Timeout bị đặt thành vô hạn hoặc vô tình bỏ mặc định.
- Vòng lặp retry không có số lần tối đa.
- Batch size/queue size không giới hạn.
- API nhận pagination nhưng không kiểm max.
- Đọc toàn bộ stream/file vào RAM trước khi kiểm kích thước.
- Dùng parser có phép mở rộng dữ liệu không có cap.
- Gọi downstream bên trong vòng lặp qua mỗi item.
- Quota chỉ nằm ở frontend hoặc một trong nhiều entrypoint.
- Có `@Async`/scheduler tạo job mà không có tenant limit.
- Error handling nuốt cancellation rồi tiếp tục làm việc.

Những dấu hiệu này là **đối tượng phân tích**, không tự chứng minh một lỗ hổng. Cần xem framework default và đường code thực tế.

## 25. Semgrep: một rule heuristic để review HTTP client thiếu timeout

Một lỗ hổng availability có thể đến từ **outbound HTTP** không có thời hạn hợp lý. Ví dụ ứng dụng Python dùng thư viện `requests` với `timeout=None`.

```python
import requests

# Cần review vì HTTP client không có timeout hữu hạn.
result = requests.get(
    "https://dependency.example.test/status",
    timeout=None,
)
```

Một rule Semgrep mang tính **heuristic**:

```yaml
rules:
  - id: training.python.review-explicit-no-timeout
    languages: [python]
    severity: WARNING
    message: >-
      HTTP request có timeout=None. Xác minh budget thời gian,
      retry và khả năng giữ connection của operation này.
    metadata:
      category: security
      cwe: ["CWE-400"]
      confidence: LOW
    pattern-either:
      - pattern: requests.get(..., timeout=None, ...)
      - pattern: requests.post(..., timeout=None, ...)
```

**Giới hạn của rule:**
- Không thấy `requests.get()` thiếu tham số timeout; mặc định cũng có thể không có deadline.
- Không thấy `Session` alias, wrapper hoặc thư viện HTTP khác.
- Có thể có timeout ở tầng khác, nên finding không tự là lỗ hổng.
- Có thể là test code hợp lệ mà không được dùng runtime.
- Cần test cú pháp pattern trên Semgrep version thật và positive/negative examples.
- Không đo được số connection/calls hoặc deadline propagation.

Nếu đã có rule tại `security/review-timeout.yml`, lệnh minh họa:

```bash
semgrep scan \
  --config security/review-timeout.yml \
  --json --output semgrep-timeout.json .
```

Không xem tất cả findings cùng mức severity nếu một số call nằm trong mock test hoặc có timebox ở cấp service.

### 25.1. Test dương và âm cho rule

| Case | Đoạn mã | Cách đánh giá |
| --- | --- | --- |
| P1 | `requests.get(url, timeout=None)` | Cần review deadline |
| P2 | Retry wrapper vô hạn gọi HTTP không có budget | Rule nâng cao/manual review |
| N1 | `requests.get(url, timeout=(2, 5))` | Có timeout client, vẫn kiểm retry |
| N2 | Client được cấu hình timeout tại wrapper | Có thể FP nếu chỉ soi lời gọi |
| N3 | Mock fake HTTP client trong unit tests | Không phải runtime risk |
| R1 | `requests.get(url)` không khai báo timeout | Có thể bị rule trên bỏ sót |
| R2 | Java/Spring/WebClient hoặc Node HTTP client | Cần rule khác, không áp rule Python |

**SAST có ích để ưu tiên**: khi một lệnh HTTP thiếu timeout nằm trên đường xử lý từ user input và có nhiều retries, nó có nguy cơ hơn một lệnh dùng trong script offline nhỏ.

## 26. CodeQL: nhìn đường dữ liệu và control flow

CodeQL có thể hỗ trợ truy vấn và phân tích mã nguồn các ngôn ngữ được hỗ trợ; mức phát hiện risk như thiếu timeout, vòng lặp, input đưa vào query đắt hoặc SSRF phụ thuộc **query pack, model thư viện và custom queries**. Không mặc định query pack bảo mật có sẵn phát hiện mọi khả năng DoS/resource abuse.

Ví dụ CLI minh họa cho dự án Java có Maven Wrapper:

```bash
codeql database create ./codeql-java-db \
  --language=java-kotlin \
  --source-root=. \
  --command="./mvnw -B -DskipTests compile"

codeql database analyze ./codeql-java-db codeql/java-queries \
  --format=sarif-latest \
  --output=codeql-availability-review.sarif
```

Lệnh này yêu cầu CodeQL CLI/build tương thích, **không bảo đảm** có finding cụ thể về pagination, queue hoặc timeout.

### 26.1. Các câu hỏi khi triage đường code

- Source từ request có ảnh hưởng số bản ghi, số lần lặp hay duration không?
- Có validation/quota trước sink tốn tài nguyên?
- Có đường bypass qua route khác, job hoặc message consumer?
- Có cancellation/timeout ở DB và downstream hay chỉ HTTP client?
- Có retry tạo tác động nhân không?
- Có queue/job rate cap và tenant isolation?
- Có cache/worker dùng chung làm lan tác động sang tenant khác?
- Module/library có thực sự được extract trong CodeQL database?
- Finding liên quan release artifact nào?

**Không có finding** chỉ có ý nghĩa khi biết query/rule và source scope, không phải bằng chứng mặc định toàn bộ availability được bảo vệ.

## 27. Tích hợp CI/CD theo mức tác động

Một pipeline hiệu quả **không kích hoạt tải cao trên mỗi PR**, nhưng vẫn kiểm được phần lớn bất biến bảo mật.

```mermaid
flowchart TD
    A["Pull request"] --> B["SAST: Semgrep / CodeQL"]
    B --> C["Unit: cap, quota, timeout, cancellation"]
    C --> D["Integration: mock DB/queue/downstream"]
    D --> E["Deploy staging cô lập đúng revision"]
    E --> F["ZAP passive / request đơn an toàn"]
    F --> G{"Active boundary test được duyệt?"}
    G -- "Không" --> H["Ghi deferred / coverage gap"]
    G -- "Có" --> I["Boundary tests nhỏ + monitoring + stop conditions"]
    I --> J["Cleanup và kiểm hệ thống ổn định"]
    H --> K["Triage findings và release risk"]
    J --> K
```

### 27.1. Phân tầng thực thi

| Giai đoạn | Test | Tại sao |
| --- | --- | --- |
| **PR** | Rule SAST, unit limit tests, fake clock, mock cancellation | Nhanh, không ảnh hưởng service |
| **Integration build** | Test gateway/body size, queue quota, permission guard | Kiểm wiring và side effects trong sandbox |
| **Staging deploy** | Passive DAST và một số boundary smoke tests | Xác minh cấu hình runtime |
| **Định kỳ** | Authenticated API tests có phê duyệt, review metrics | Kiểm rủi ro tích lũy |
| **Trước release** | Review các operation nhạy cảm chưa kiểm và điều kiện giới hạn | Quyết định chấp nhận/giảm rủi ro |
| **Load/chaos program riêng** | Đo SLO dưới tải, failure injection | Quy trình vận hành chuyên biệt |

### 27.2. Không chỉ dùng severity của ZAP để gate

Phân biệt:
- **Confirmed vulnerability:** có bằng chứng endpoint thiếu cap/timeout/quota gây vi phạm policy.
- **Heuristic SAST alert:** cần code review và kiểm runtime nếu thích hợp.
- **Scanner incomplete:** tool lỗi, auth không thành công, route không đạt, monitoring thiếu.
- **Test deferred:** chưa đủ điều kiện phê duyệt/cô lập.
- **Environment failure:** staging bị lỗi trước test hoặc dependency không sẵn.
- **Limit working in bounded scenario:** test gần ngưỡng pass; không đồng nghĩa khả năng chống mọi dạng DoS.

Release decision cần xét **severity, scope, bằng chứng và coverage gap**, không chỉ số alert.

## 28. YAML chính sách kiểm thử mang tính mô tả

Bảng chính sách dưới đây là **pseudocode thiết kế**, không phải định dạng thực thi của ZAP/GitHub Actions/GraphQL framework. Mọi điều kiện phải được ánh xạ sang **cơ chế thật** và được kiểm chứng.

```yaml
# Pseudocode: PHẢI có implementation của scan harness/CI.
availability_sensitive_scan:
  purpose: "verify bounded limits without service disruption"
  owner_approval: required
  environment: "isolated-staging"
  deployment_revision: "record-current-artifact"

  scope:
    host_allowlist:
      - staging.example.test
    operation_allowlist:
      - "GET /api/search"
      - "POST /api/validate"
    excluded:
      - "payments"
      - "production-webhooks"
      - "bulk-delete"
      - "live-email"

  identity:
    principal_alias: "availability-test-user"
    expected_role: "test-only"
    healthcheck_required: true

  budget:
    total_requests: 3
    per_operation_requests: 3
    max_concurrency: 1
    max_duration_seconds: 60
    retries: 0

  safety:
    fake_data_only: true
    dependency_sandbox_verified: true
    monitoring_ready: true
    stop_on_unexpected_5xx: true
    stop_on_unexpected_side_effect: true
    stop_on_missing_metrics: true
    cleanup_required: true

  evidence:
    - "response status and sanitized body"
    - "backend work count for rejected request"
    - "metrics before and after"
    - "execution scope and exact revision"

  report:
    distinguish:
      - "confirmed"
      - "false-positive"
      - "inconclusive"
      - "not-tested"
      - "scanner-failure"
```

**Cảnh báo:** Giá trị `total_requests: 3` chỉ minh họa một bài kiểm rất nhỏ; không phải mặc định production. Trường `stop_on_unexpected_5xx` không tự hoạt động nếu chỉ ghi trong tài liệu. Các loại request, timeout và stop hooks phải được cài đặt/kiểm thử trong pipeline thật.

## 29. Đọc và triage kết quả đúng cách

### 29.1. Có 429 không tự là “an toàn tuyệt đối”

Một API trả 429 khi vượt quota. Phải xác minh:
- 429 xảy ra **trước khi** tạo job/DB work đắt?
- Giới hạn áp theo **principal/tenant** đúng không?
- Có thể đi vòng qua một route/operation khác không?
- Bộ đếm quota có hoạt động dưới concurrency không?
- Một user được phép còn thao tác hợp lệ sau cửa sổ limit?
- Retry client có tự nhân tải khi nhận 429 không?

Không cần kiểm tất cả bằng traffic thật; nhiều câu hỏi giải được bằng unit test, audit config và code review.

### 29.2. Một 500/503/504 có thể là dấu hiệu sự cố, không phải phòng vệ

Nếu request vượt cap dẫn tới 500, có thể parser/backend đã gặp lỗi trước khi validator chặn. Phải kiểm trace và side effect. Không đánh dấu “pass” vì server từ chối bằng bất cứ lỗi nào.

### 29.3. False positive cần bằng chứng

Ví dụ Semgrep báo `timeout=None` trong một unit test mock, không chạy khi deploy. Có thể là **false positive về rủi ro runtime** khi xác định đúng vị trí/đường gọi. Nhưng nếu production wrapper vẫn dùng cấu hình tương đương, không được đóng finding chỉ vì tên function có chữ “test”.

### 29.4. False negative thường đến từ thiếu bề mặt

ZAP có thể không cảnh báo vì:
- Chỉ crawl public homepage.
- Không có auth để đến search/export.
- Chưa bật rule phù hợp.
- Không có API schema/operation inventory.
- Không gửi boundary values.
- Không nhìn thấy công việc worker sau HTTP 202.
- Scope loại trừ một phần mà không ghi.

**Không có alert** không có nghĩa không có resource abuse.

### 29.5. Inconclusive và deferred là kết quả trung thực

Nếu không có staging cô lập cho export:
- Ghi **deferred: chưa đủ điều kiện an toàn**.
- Nêu chính xác vì sao chưa test.
- Đề xuất mock/integration test hoặc sandbox setup.
- Ghi owner và rủi ro còn lại.
- Không báo “đã kiểm chức năng export an toàn”.

## 30. Phân tích kịch bản điển hình

### Tình huống A — Tìm kiếm có giới hạn nhưng DB vẫn chậm

API `GET /search?pageSize=1` trả một item nhưng query sort không có index.

**Phân tích:** Output size nhỏ không đảm bảo DB work thấp. Review query plan và index bằng công cụ phù hợp; test limit ở unit/integration, tránh dữ liệu lớn trên staging chung.

### Tình huống B — GraphQL depth cap được bật

GraphQL cho phép query nông chứa nhiều alias hoặc nested lists.

**Phân tích:** Depth cap chỉ là một lớp. Cần cost/alias/pagination/operation quotas; test near-boundary, không viết query cực sâu.

### Tình huống C — HTTP 504 sau khi client timeout

Gateway trả 504 nhưng DB connection vẫn bị giữ trong vài phút.

**Phân tích:** Cancellation/deadline chưa đi tới DB. Dùng fake slow backend kiểm propagation và cleanup; không cố gây timeout trên production.

### Tình huống D — Export trả 202 rất nhanh

Ứng dụng tạo job xuất file không giới hạn.

**Phân tích:** Thời gian HTTP ngắn không chứng minh an toàn. Kiểm queue quota, per-tenant limits, worker concurrency và storage trong lab.

### Tình huống E — Rate limit 429 nhưng job vẫn được tạo

Một controller enqueue trước khi kiểm quota.

**Phân tích:** Giới hạn áp quá muộn. Test bất biến `queue depth` không tăng với request bị từ chối, rồi sửa thứ tự kiểm.

### Tình huống F — Scanner dùng tài khoản thật

Một active rule gửi nhiều request login không hợp lệ, tài khoản support bị lockout.

**Phân tích:** Dừng ngay, khôi phục theo runbook; lần sau dùng account test và mock lockout behavior. Không để DAST làm gián đoạn người dùng.

### Tình huống G — Staging gọi payment gateway thật

Một endpoint thử thanh toán vẫn sử dụng credential thật.

**Phân tích:** Không active scan. Thay bằng sandbox/mocks và xác minh cách ly; ghi route excluded cho đến khi đủ điều kiện.

### Tình huống H — Upload file lớn “để biết cap có hiệu lực”

Cap file là 1 KiB nhưng người kiểm muốn tải file hàng gigabyte.

**Phân tích:** Không cần; test 1.025 byte đủ để chứng minh validation theo policy. Kiểm server có từ chối trước khi allocate/parse không bằng fake stream/instrumentation.

### Tình huống I — Cài timeout client nhưng worker vẫn chạy

Browser đóng tab, server job vẫn tạo file sau khi user bỏ cuộc.

**Phân tích:** Client timeout không phải cancellation của worker. Cần job policy, cancel/deadline/cleanup ở backend và kiểm side effects.

### Tình huống J — Retry ở nhiều tầng

Gateway, client và ứng dụng đều retry một request idempotent.

**Phân tích:** Dù từng tầng có giới hạn, tổng attempts có thể tăng. Cần retry budget end-to-end và quan sát tổng số backend calls.

### Tình huống K — Rate limit theo user nhưng không theo tenant

Tenant có nhiều accounts, mỗi account có quota riêng.

**Phân tích:** Có thể vượt budget tenant; thêm quota theo tenant hoặc cost budget tùy use case. Kiểm bằng fake clock và nhiều principal test, không flood.

### Tình huống L — DAST báo 0 alerts trong khi metrics bất thường

Scanner kết thúc “clean”, nhưng queue depth tăng do một request export.

**Phân tích:** Report chỉ phản ánh rules và traffic, không đủ về side effects. Dừng, cleanup, đối chiếu metric/correlation ID; không phát hành kết luận sạch.

### Tình huống M — ZAP active scan vô tình thử DELETE

OpenAPI nhập có DELETE và active policy không exclude.

**Phân tích:** Có nguy cơ xóa dữ liệu. Phải kiểm operation allowlist/route exclusions và chỉ chạy trong sandbox có rollback; không coi active scan tự phân biệt được an toàn nghiệp vụ.

### Tình huống N — Không có monitoring nhưng owner muốn test

Staging thiếu DB/queue metrics nên không biết khi nào phải dừng.

**Phân tích:** Fail-closed cho test A2/A3 nếu thiếu khả năng theo dõi thiết yếu. Chuyển sang SAST, unit tests và bổ sung observability.

### Tình huống O — Request bị 403 do thiếu quyền

Tester gửi query đắt bằng tài khoản thiếu role và nhận 403.

**Phân tích:** Đây là kết quả authz, không chứng minh cost limit. Cần principal phù hợp hoặc kiểm cost validator ở unit lab.

### Tình huống P — Response 200 nhưng gây side effect sau vài phút

API kiểm file trả 200, worker sau đó retry nhiều lần và tạo hàng đợi lớn.

**Phân tích:** Phải kiểm cả tác vụ bất đồng bộ, retry cap và cancellation. Không chỉ dùng response time như chỉ số availability.

### Tình huống Q — Autoscaling làm chi phí tăng

Một số request xử lý dữ liệu lớn kích hoạt scale-out; người dùng không thấy 5xx ngay.

**Phân tích:** Availability và **unrestricted resource consumption** còn có chiều chi phí. Giới hạn request/job/cost, monitoring ngân sách; không dùng autoscaling làm lời giải thay quota.

### Tình huống R — Backend khỏe nhưng dịch vụ đối tác bị throttle

API call qua HTTP client không có timeout/rate control, đối tác trả 429.

**Phân tích:** Cần retry/backoff phù hợp, circuit breaker, quota theo dependency và sandbox. Không dùng đối tác thật làm mục tiêu test tải.

## 31. Bài thực hành: đánh giá một kế hoạch DAST trước khi cấp phép

Giả sử một hệ thống Spring Boot có:
- `GET /api/search?pageSize=...`.
- `POST /api/exports`.
- `POST /api/files/preview`.
- `POST /graphql`.
- PostgreSQL, Redis, worker queue và một SMTP integration.

Môi trường thử là `https://staging.example.test`. Có tài khoản `availability-test-user`, dataset test riêng và dashboard cơ bản.

### 31.1. Phân nhóm theo tác động

| Operation | Giả thuyết rủi ro | Phép kiểm ưu tiên | Điều kiện bổ sung |
| --- | --- | --- | --- |
| `GET /api/search` | Pagination không giới hạn | Unit cap test, một request +1 | Dataset/DB metrics |
| `POST /api/exports` | Job quota/worker backlog | Fake queue test | Export sandbox, cleanup |
| `POST /api/files/preview` | Parser/worker cost | Fake parser + file nhỏ | Storage sandbox, decoded-size cap |
| `POST /graphql` | Depth/cost/alias/batching | Cost validator unit tests | Auth, operation allowlist |
| SMTP notification | Retry/side effects | Mail sink/mock | Không gửi email thật |

### 31.2. Bài tập thiết kế

Hãy tự trả lời:
1. Operation nào **không được active scan** khi chưa cô lập worker?
2. Vì sao `pageSize=MAX+1` đủ cho một test boundary?
3. Nếu HTTP 429 nhưng vẫn có job trong queue, bất biến nào bị vi phạm?
4. Có thể thay test timeout thực bằng mô phỏng gì?
5. Khi ZAP không truy cập được GraphQL authenticated operation, trạng thái kết luận là gì?
6. Điều kiện dừng nào cần dựa trên DB/queue metrics?
7. Nếu staging gửi email thật, phương án thay thế là gì?
8. Mỗi finding nên ghi những giới hạn/quyền/fixtures nào?
9. Vai trò SAST trong việc chọn trường hợp cần test động?
10. Một kết quả 0 alerts có đủ để kết luận không có rủi ro availability không?

### 31.3. Gợi ý đáp án ngắn

1. Export/preview và các write operations có side effect phải được sandbox trước.
2. Vì mục tiêu là kiểm enforcement tại ranh giới, không thử hệ thống dưới tải.
3. Quota đã được kiểm quá muộn hoặc không đồng bộ với queue.
4. Fake slow dependency, fake clock, stub cancellable.
5. **Inconclusive/coverage gap**, không phải pass.
6. DB latency/connections, queue depth/age và lỗi backend.
7. Mock SMTP hoặc mailbox sandbox.
8. Target, principal, operation, budget, revision, expected/actual, side-effect evidence.
9. Tìm đường code thiếu limit, timeout, retry, giúp DAST test mục tiêu.
10. Không; chỉ chứng minh scanner không báo trong phạm vi đã chạy.

### 31.4. Mẫu bảng báo cáo người học cần điền

| Case | Điều kiện an toàn | Bằng chứng dự kiến | Actual | Status |
| --- | --- | --- | --- | --- |
| Search page cap | GET, 3 requests max, dataset giả | 20 cho phép; 21 bị xử lý theo contract | Chưa chạy | Not tested |
| Export quota | Fake queue, không SMTP thật | Request vượt cap không enqueue | Chưa chạy | Not tested |
| Preview timeout | Fake parser/worker | Deadline được truyền, cleanup | Chưa chạy | Not tested |
| GraphQL cost | Unit validator + 1 smoke nếu duyệt | Cost vượt budget bị reject trước resolver | Chưa chạy | Not tested |
| Outbound retries | Mock dependency | Attempts nằm trong retry budget | Chưa chạy | Not tested |

Không ghi “PASS” trong `Actual` khi chưa có test run thực hoặc bằng chứng phù hợp.

## 32. Mẫu báo cáo kỹ thuật của một lượt kiểm

```yaml
# Báo cáo minh họa, KHÔNG phải schema bắt buộc của ZAP.
availability_sensitive_scan_report:
  scan_id: "training-example-not-executed"
  status: "not-executed"
  environment: "isolated-staging"
  target: "https://staging.example.test"
  deployment_revision: "record-actual-commit-or-image-digest"
  principal_alias: "availability-test-user"
  owner_approval: "record-approval-reference"

  scope:
    approved_operations:
      - "GET /api/search"
    excluded_operations:
      - "POST /api/exports: worker not isolated"
      - "POST /api/files/preview: parser sandbox missing"

  budget:
    max_requests: 3
    max_concurrency: 1
    timeout_seconds: 60
    retries: 0

  preflight:
    authentication_verified: false
    monitoring_verified: false
    dependency_isolation_verified: false

  evidence:
    boundary_validation: "not tested"
    backend_side_effect_count: "not measured"
    metrics_before_after: "not captured"
    cleanup_status: "not applicable"

  findings:
    confirmed: []
    pending_triage: []
    inconclusive:
      - "All runtime checks deferred pending preflight"

  restrictions:
    load_stress_testing_performed: false
    real_user_data_used: false
    raw_credentials_logged: false
```

Tài liệu mẫu **cố ý ghi “not executed”**. Khi chạy thật, không điền sẵn `preflight: true` hoặc `cleanup: pass` nếu chưa có evidence. Một báo cáo tốt trả lời:
- Đã kiểm gì, bằng công cụ/rule/phiên bản nào?
- Trên target, commit/image nào?
- Có đủ preconditions/authorization không?
- Ngân sách thực tế đã tiêu thụ bao nhiêu?
- Side effects và metrics có thay đổi không?
- Có phần nào **không thể kết luận**?
- Ai chịu trách nhiệm khắc phục/kiểm lại?

## 33. Checklist trước, trong và sau phép thử ảnh hưởng availability

### Trước khi chạy

- [ ] Có owner/approval rõ ràng và cửa sổ kiểm thử được phép.
- [ ] Môi trường được xác nhận đúng hostname/revision, không nhầm production.
- [ ] Đã phân loại phép thử A0–A4 theo tác động và rủi ro nghiệp vụ.
- [ ] Có operation/method allowlist, không chỉ host allowlist.
- [ ] Có tài khoản test riêng, quyền tối thiểu, fixture giả và cơ chế cleanup.
- [ ] Database, queue, SMTP, payment, webhook, storage được kiểm isolation.
- [ ] Có request budget, concurrency, deadline, retry budget và hard stop.
- [ ] Có baseline/metric giám sát phù hợp với request và side effects.
- [ ] Có quy tắc xử lý 401/403/429/5xx và những trường hợp chưa kết luận.
- [ ] Có người chịu trách nhiệm dừng/khôi phục; đã biết kill switch thực thi thế nào.
- [ ] Không gửi file/batch/query vượt quá phạm vi hoặc tạo tải lớn không cần thiết.

### Trong khi kiểm

- [ ] Chỉ dùng request sát ngưỡng hoặc mock/unit test cho các rủi ro cao.
- [ ] Đọc lại principal/role/tenant sau khi session refresh; dừng nếu sai.
- [ ] Theo dõi số request thật, in-flight, timeout, 5xx và side effects.
- [ ] Kiểm không enqueue/ghi DB khi request bị từ chối.
- [ ] Không retry vô hạn, không tăng concurrency để “vượt” throttle.
- [ ] Dừng khi mất metric, vượt ngân sách hoặc thấy dấu hiệu tác động người dùng.
- [ ] Không coi 504 là bằng chứng backend đã được hủy.
- [ ] Không gắn token/cookie hoặc PII vào log/report.
- [ ] Chỉ bật active rules đã hiểu và được phê duyệt trong đúng policy.

### Sau khi kiểm

- [ ] Dừng các request mới và xác minh không còn job/worker test chạy ngoài dự kiến.
- [ ] Cleanup/rollback các fixtures, storage objects và auth sessions theo chính sách.
- [ ] Kiểm metrics/queue/backend về mức ổn định, không chỉ scanner đã thoát.
- [ ] Đối chiếu actual với expected, status, side effects và telemetry.
- [ ] Phân loại finding thành confirmed, false positive, inconclusive, deferred hoặc scanner error.
- [ ] Ghi rõ phần route/operation/rule/role chưa được kiểm.
- [ ] Đề xuất sửa tại tầng thích hợp: input cap, quota, permission, timeout, retries, queue.
- [ ] Thêm regression unit/integration test trước khi lặp DAST.
- [ ] Đối chiếu kết quả SAST/DAST đúng artifact và phiên bản tool.
- [ ] Không công bố “đã chống DoS” chỉ vì một vài boundary smoke tests pass.

### Ghi nhớ

- **Availability risk có hai chiều:** điểm yếu ứng dụng cần tìm và tác động của phép thử lên hệ thống.
- **Phạm vi an toàn gồm host, operation, principal, fixture, dependency và request budget**; không chỉ một URL staging.
- **Boundary tests sát ngưỡng** và **mô phỏng** thường đủ để kiểm validator, quota, timeout mà không gây tải lớn.
- **429, 403, 413, 503, 504** phải được đọc theo API contract và tác dụng phụ; status một mình không chứng minh cơ chế đã bảo vệ backend.
- **Active DAST/ZAP** cần hiểu rule, giới hạn và kill switch; baseline không đồng nghĩa zero traffic.
- **SAST Semgrep/CodeQL** giúp tìm nơi thiếu cap/deadline/retry budget; **DAST** giúp kiểm enforcement runtime trong phạm vi cho phép.
- **Stop condition và rollback phải được thi hành**, không chỉ ghi trong tài liệu.
- **Một kết quả trung thực gồm cả coverage gaps/deferred tests**, không biến “0 alerts” thành “0 risk”.
