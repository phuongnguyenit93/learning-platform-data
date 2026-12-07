# Kiểm tra sức khỏe ứng dụng trước, trong và sau khi quét

Một lượt DAST có thể kết thúc với dòng **“scan completed”** nhưng chưa chắc đạt mục tiêu bảo mật: ứng dụng có thể đã lỗi trước khi quét, bộ kiểm thử bị chuyển về trang đăng nhập, backend quá tải giữa chừng, hoặc các thao tác thử nghiệm tạo ra dữ liệu không mong muốn. Nếu chỉ nhìn số lượng cảnh báo hoặc exit code của scanner, đội ngũ có thể vừa đánh giá sai rủi ro vừa không nhận ra tác động của chính hoạt động kiểm thử.

Trong thực hành **DEVSECOPS_SAST_DAST**, **SAST** bằng Semgrep/CodeQL phân tích mã mà không cần ứng dụng đang chạy; **DAST** với OWASP ZAP tương tác qua HTTP(S) với một ứng dụng đã triển khai. Vì thế, DAST phải gắn với sức khỏe của **đích kiểm thử**, bao gồm độ sẵn sàng, độ trễ, tỷ lệ lỗi, trạng thái dịch vụ phụ thuộc, phiên xác thực, tính toàn vẹn của dữ liệu giả và khả năng trở về trạng thái ban đầu. Bài thuộc chương **Cấu hình DAST**, hướng dẫn xây dựng ba cổng kiểm soát: **trước**, **trong** và **sau** khi quét, cùng quy tắc dừng, bằng chứng và tiêu chí tích hợp vào CI/CD.

> **Nguyên tắc an toàn:** chỉ chạy phép kiểm tra chủ động trên ứng dụng, host, API và thời gian đã được chủ sở hữu cho phép; ưu tiên staging/lab cô lập, tài khoản và dữ liệu giả. Thực hành dưới đây không yêu cầu gửi payload tấn công lên production. Nếu không có khả năng giám sát, khôi phục và dừng, **không khởi động active scan**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **liveness, readiness, availability, correctness, authentication health và data integrity** khi đánh giá đích DAST.
2. Thiết lập **baseline** có ngữ cảnh cho tỷ lệ HTTP 5xx, độ trễ, tài nguyên hệ thống, database, hàng đợi và hành vi nghiệp vụ.
3. Xây dựng điều kiện **go/no-go trước quét** bao gồm target đúng môi trường, dữ liệu giả, quyền kiểm thử, canary xác thực và cơ chế dừng.
4. Nhận biết tín hiệu bất thường **trong quét**, phân biệt lỗi do tải kiểm thử, bộ bảo vệ chủ động, phiên hết hạn và lỗi tồn tại từ trước.
5. Chọn cách **giảm tốc, tạm dừng hoặc hủy** lượt quét dựa trên ngưỡng và chủ thể chịu trách nhiệm.
6. Kiểm tra **sau quét** để phát hiện suy giảm kéo dài, dữ liệu bị đổi, tác vụ nền còn chạy, session/test account chưa được thu hồi hoặc bản báo cáo thiếu phạm vi.
7. Thiết kế log, dashboard, báo cáo và quality gate CI/CD gắn health evidence với finding ZAP và kết quả Semgrep/CodeQL.

## 2. DAST không chỉ là gửi request và đếm alert

DAST (*Dynamic Application Security Testing*) quan sát cách một ứng dụng thực sự phản hồi request. Khi scanner thử nhiều biến thể input, điều quan trọng là hiểu **hành vi ứng dụng trong giới hạn chịu tải và trạng thái nghiệp vụ được phép**. Đặc biệt với active scanning, các request có thể tiêu tốn CPU, mở kết nối DB, tạo thông điệp, kích hoạt bảo vệ tốc độ hoặc làm thay đổi dữ liệu test.

Có ba loại “thành công” khác nhau:

| Loại kết quả | Ví dụ | Điều **chưa được chứng minh** |
| --- | --- | --- |
| **Scanner hoàn thành** | Tiến trình ZAP kết thúc và xuất report | Đích đã luôn khỏe hoặc mọi URL cần thiết đã được quét |
| **Ứng dụng đáp ứng** | `GET /health` trả HTTP 200 | Các API quan trọng, phiên và quyền vẫn hoạt động đúng |
| **Kiểm thử bảo mật có giá trị** | Đã đến được endpoint, có đúng role/fixture, test an toàn và có bằng chứng | Toàn bộ ứng dụng không còn lỗ hổng |

Ngược lại, một request trả `500` cũng chưa tự chứng minh **đã có lỗ hổng khai thác được**. Nó có thể là lỗi sẵn có, lỗi dữ liệu test, một giới hạn cấu hình hoặc tác động của tải. Cần **so sánh với baseline và phép thử đối chứng**, sau đó mới quyết định đó là finding, vấn đề vận hành hay lỗi môi trường kiểm thử.

### 2.1. Ba mốc kiểm soát

```mermaid
flowchart TD
    A[Commit/build & phạm vi được duyệt] --> B[PRE: readiness, auth, baseline, dữ liệu giả]
    B --> C{Đủ điều kiện bắt đầu?}
    C -->|Không| X[NO-GO: sửa môi trường, không active scan]
    C -->|Có| D[RUN: ZAP trong scope với giới hạn]
    D --> E[MONITOR: latency, errors, resource, auth, data]
    E --> F{Có trigger dừng?}
    F -->|Có| S[PAUSE/ABORT, lưu dấu mốc và báo owner]
    F -->|Không| D
    D -->|Kết thúc| G[POST: phục hồi, đối chiếu fixture & session]
    S --> G
    G --> H{Health + coverage + cleanup đạt?}
    H -->|Không| I[INCOMPLETE/INCIDENT/RETEST theo bằng chứng]
    H -->|Có| J[Triage ZAP findings, kết hợp SAST, lưu report]
```

**PRE** không thay **MONITOR** vì ứng dụng có thể khỏe lúc đầu rồi suy giảm. **MONITOR** không thay **POST** vì vấn đề có thể còn tồn tại sau khi scanner dừng: queue chưa tiêu, connection pool chưa phục hồi hoặc dữ liệu test đã bị thay đổi.

## 3. Phân biệt những loại “sức khỏe ứng dụng”

### 3.1. Liveness: tiến trình còn hoạt động?

**Liveness** trả lời liệu tiến trình hoặc pod có dấu hiệu còn sống, có cần khởi động lại hay không. Một endpoint như `/actuator/health/liveness` trong môi trường Spring Boot có thể được cấu hình để báo trạng thái này. Nhưng **process đang chạy không đồng nghĩa mọi dependency và API nghiệp vụ sẵn sàng**.

Tránh phụ thuộc cứng vào URL liveness cụ thể: mỗi ứng dụng/framework có thể sử dụng khác nhau, thậm chí không mở endpoint công khai. Cần xác nhận từ chủ sở hữu dịch vụ.

### 3.2. Readiness: có thể nhận lưu lượng?

**Readiness** cho biết instance hoặc hệ thống có đủ điều kiện phục vụ request theo chính sách deployment. Nó có thể phụ thuộc cấu hình, kết nối hoặc thành phần cần thiết; ví dụ `/actuator/health/readiness` khi Spring Boot Actuator được bật và cấu hình probes phù hợp.

Readiness **không tự kiểm chứng** rằng đăng nhập, truy vấn tạo đơn, phân quyền A/B hoặc xử lý webhook đang đúng. Một API trả 200 từ readiness nhưng fail toàn bộ request cần xác thực vẫn **không đủ điều kiện quét authenticated**.

### 3.3. Availability và correctness: API quan trọng có thực sự dùng được?

Đối với DAST, nên xác minh thêm **hành vi đại diện**:

- một endpoint đọc dữ liệu giả trả schema phù hợp;
- một tài khoản test có thể đăng nhập và được server xác nhận đúng danh tính;
- một đối chứng guest bị từ chối ở nơi cần xác thực;
- một đường đọc tài nguyên thuộc đúng tenant hoạt động;
- request không hợp lệ được xử lý có kiểm soát, không làm thay đổi trạng thái ngoài ý muốn.

Đây là **synthetic canary** hoặc **smoke test có nghiệp vụ**, không nên thiết kế nó như active scan. Lựa chọn hành vi ít rủi ro, giới hạn quyền và số lần gọi.

### 3.4. Data integrity và background health

Sau một lượt quét, cần biết **dữ liệu giả, hàng đợi và công việc nền** có còn đúng không. Ví dụ, test upload có thể tạo file tạm, request POST có thể sinh đơn giả hoặc email sandbox, và callback có thể cập nhật trạng thái payment fixture. Một endpoint `/health` trả 200 không phát hiện hết các tác động này.

| Chiều sức khỏe | Chỉ báo hữu ích | Điểm mù nếu chỉ nhìn chỉ báo ấy |
| --- | --- | --- |
| Process/liveness | Tiến trình, pod, probe status | DB và business API có thể hỏng |
| Readiness | Ready instances, health endpoint | Chưa chắc đúng role/session |
| HTTP | Request rate, 5xx/4xx, latency p95/p99 | Cache có thể che lỗi hoặc chỉ báo của route khác |
| Infrastructure | CPU, memory, file descriptor, restart, connection | Không nói gì về quyền và dữ liệu nghiệp vụ |
| Database | Pool usage, wait time, slow query, lỗi transaction | Một phần API có thể không dùng DB |
| Queue/background | Lag, backlog, failed jobs, dead letter | Có thể tăng trễ sau khi scan ngừng |
| Authentication | `/api/me`, login success, redirect tới login | User đúng nhưng route nghiệp vụ sai |
| Data integrity | Snapshot/fixture counts, trạng thái, audit | Không thay thế kiểm tra availability |

## 4. Trước khi quét: xác minh target, quyền và điều kiện an toàn

**Preflight** là hàng rào để không khởi động scanner sai môi trường hoặc khi ứng dụng vốn đã không ổn định.

### 4.1. Xác nhận danh tính đích

Với một URL cấu hình, ghi lại:

```text
Environment: staging-isolated
Expected origin: https://staging.example.test
Expected artifact: commit/build đã triển khai và được phép kiểm tra
Approved hosts: staging.example.test, api.staging.example.test
Excluded: production, nhà cung cấp SSO ngoài phạm vi, payment thực
Owner/on-call: đội được phân công cho lượt quét
Test window: khung thời gian đã được duyệt
Mode: passive discovery hoặc active scan theo phê duyệt riêng
```

`example.test` là domain dành cho ví dụ. Trong hệ thống thực, **không dựa chỉ vào hostname chứa chữ “staging”**: xác nhận deployment identifier, cấu hình env, DNS/cert và chủ sở hữu đã duyệt. Nếu phát hiện redirect qua host không nằm trong scope, không tự mở rộng quét.

### 4.2. Kiểm tra phiên và endpoint bảo vệ

Nếu DAST cần đăng nhập, một preflight hữu ích gồm:

1. **Guest negative:** không có token/cookie thì không nhận được danh tính authenticated.
2. **Authenticated positive:** phiên test trả đúng user, role và tenant ở một endpoint canary, ví dụ `GET /api/me`.
3. **Protected route positive:** một API nghiệp vụ đọc dữ liệu test trả đúng content type, schema và bản ghi dự kiến.
4. **Redirect check:** request không bị lặng lẽ chuyển tới `/login` hoặc IdP rồi trả HTTP 200 HTML.
5. **ZAP capture check:** request thực sự đi qua proxy/scanner session được sử dụng, không chỉ browser test gửi thành công qua mạng khác.

Nếu canary không đạt, kết quả đúng là **AUTH_PRECHECK_FAILED / NOT_READY_FOR_AUTHENTICATED_SCAN**, không phải “ZAP không phát hiện lỗ hổng”. Có thể giữ lại các finding của vùng công khai nếu chúng được kiểm thử đầy đủ, nhưng phải ghi rõ vùng bảo vệ **chưa được quét**.

### 4.3. Kiểm tra tài khoản, dữ liệu giả và khả năng khôi phục

Trước active scan, chuẩn bị:

- tài khoản test theo vai trò (guest, customer A/B, support…) với quyền tối thiểu, secret ngắn hạn;
- dữ liệu giả có thể tạo và xóa: đơn hàng, bình luận, tệp upload, webhook sandbox;
- một bảng **bất biến dữ liệu** cần đúng sau scan: số bản ghi, chủ sở hữu, trạng thái và các tài nguyên không được phép thay đổi;
- điểm lưu trạng thái hoặc khả năng reset bằng IaC/database fixture trong môi trường lab;
- kiểm soát **dịch vụ ngoài**: email, SMS, thanh toán, queue, object storage phải dùng sandbox/mock được cấp quyền;
- cách dừng ZAP/test runner và liên hệ người vận hành nếu cần.

Một bản backup/snapshot không phải giấy phép để gửi request thay đổi trạng thái không giới hạn. Cần cấu hình scope và loại trừ những đường nguy hiểm từ đầu.

## 5. Thiết lập baseline trước scan

Một request 500 xuất hiện trong lúc scanner chạy chỉ có ý nghĩa nếu biết ứng dụng có **đang tạo lỗi tương tự từ trước** không. **Baseline** giúp phân biệt sai lệch do chính lượt kiểm thử với sự cố đang diễn ra hoặc tải từ hệ thống khác.

### 5.1. Chọn thời gian quan sát phù hợp

Một cách làm trong lab là xem trạng thái ứng dụng **trong vài cửa sổ đo liên tiếp trước lượt quét** (ví dụ mỗi cửa sổ 5 phút hoặc một khoảng đủ lưu lượng để tính tỷ lệ có ý nghĩa), đồng thời chạy một số synthetic canary ít tác động. Không có một mốc 5 phút đúng cho mọi hệ thống.

Trong staging rất ít traffic, tỷ lệ lỗi từ 2 request có thể vô nghĩa. Nếu tổng request quá ít, dùng **kết quả canary có đối chứng** và tình trạng readiness, đồng thời ghi rõ không đủ mẫu để ước lượng p95 hoặc tỷ lệ lỗi thống kê.

### 5.2. Những baseline nên ghi

| Chỉ số | Trước scan cần biết | Vì sao quan trọng? |
| --- | --- | --- |
| **HTTP request rate** | Số request/giây theo route/role nếu có | Phân biệt tải scanner với tải nền |
| **5xx ratio & counts** | Cả tỷ lệ lẫn số lỗi trong mỗi cửa sổ | Tránh kết luận từ mẫu quá nhỏ |
| **429 / 401 / 403 / 302** | Mức và nguyên nhân thường gặp | Phân biệt rate limiting, auth failure và redirect |
| **Latency p50/p95/p99** | Theo endpoint quan trọng, với đủ mẫu | Nhận ra dịch vụ bị chậm nhưng chưa lỗi 500 |
| **CPU/memory/GC** | Biên độ bình thường, restart, OOM dấu hiệu | Phát hiện quá tải/hỏng tiến trình |
| **DB connections/pool waits** | Tỷ lệ sử dụng và thời gian chờ | Tải quét có thể làm cạn pool |
| **Queue lag, failed jobs** | Backlog và thời gian tiêu thụ bình thường | Có thể suy giảm sau khi request kết thúc |
| **Synthetic probes** | Login canary, health, API đọc dữ liệu giả | Kiểm tra đúng chức năng và danh tính |
| **Fixture snapshot** | Trạng thái bản ghi/obj thử nghiệm | Phát hiện thay đổi do scan |

Đối với một HTTP 5xx rate, nếu dùng số liệu Prometheus hay OpenTelemetry, phải biết **metric labels và cửa sổ phân tích** đang bao phủ những route nào. Một số metric dùng seconds, những metric khác dùng milliseconds; sai đơn vị dễ khiến đặt ngưỡng nguy hiểm.

### 5.3. Ví dụ bảng baseline giả định

| Chỉ số lab | Trước scan (giả định) | Hướng quan sát |
| --- | --- | --- |
| `GET /health/ready` | 200, probe ổn định | Phát hiện mất readiness |
| `GET /api/me` (A) | 200 JSON, identity customer-a | Giám sát phiên |
| `GET /api/orders/ORDER-A` (A) | 200 JSON, đúng fixture | Giám sát API nghiệp vụ |
| HTTP 5xx | 0 trong cửa sổ có 100 request | So lỗi mới xuất hiện |
| p95 route danh sách | 180 ms ở mẫu đủ lớn | So tăng độ trễ |
| DB pool | 20–35% active bình thường | Nhận ra saturation |
| Queue lag | Dưới 10 tác vụ test | Nhận ra backlog |

Các số trên **chỉ là dữ liệu ví dụ**. Không áp dụng p95=180 ms hoặc một tỷ lệ kết nối pool như chuẩn ngành bắt buộc; SLO và ngân sách tài nguyên phải do đội vận hành quyết định theo kiến trúc và quy mô hệ thống.

## 6. Quy định cổng GO / NO-GO trước active scan

Một cổng **GO** phải chứng minh **đủ điều kiện kiểm thử an toàn**, không chỉ mọi job trên dashboard màu xanh.

### 6.1. Bảng quyết định

| Kiểm tra | GO khi | NO-GO khi |
| --- | --- | --- |
| Scope/permission | Host, phương thức, mode, khung giờ và người phụ trách đã duyệt | Target sai môi trường, không có quyền hoặc host ngoài scope |
| Readiness | Các service cần thiết ổn định theo mục tiêu lab | Probe lỗi, deployment đang rollout hoặc crash loop |
| Auth & protected route | Đúng account/role/tenant, endpoint canary + dữ liệu test hợp lệ | Scanner rơi về login, dùng sai user hoặc cookie không hiệu lực |
| Baseline metrics | Có dữ liệu đủ tin cậy hoặc ghi cách thay thế cho lab ít traffic | Chưa có khả năng phân biệt lỗi nền với tải quét |
| Fixture & cleanup | Dữ liệu giả, khả năng reset/rollback được kiểm chứng | Đang nối dịch vụ thanh toán/email thật, không thể dọn dữ liệu |
| Observability | Có dashboard/log/tracing và chủ thể giám sát | Không thể nhận biết suy giảm hoặc không có quyền dừng |
| Scanner config | Có scope, exclusions, giới hạn concurrency/rate/time | Chạy mặc định không rõ tác động hoặc quét toàn Internet |
| Stop/abort | Có trigger và người ra quyết định | Không có cách dừng hoặc xử lý sự cố |

### 6.2. Chính sách ngưỡng phải có chủ sở hữu

Đặt ngưỡng trước scan, ví dụ **“nếu readiness mất liên tục qua nhiều probe hoặc tỷ lệ 5xx vượt mức đã duyệt trong hai cửa sổ đo hợp lệ, dừng quét và báo owner”**. Đây là **ví dụ logic**, không phải một chính sách duy nhất. Cần xét số mẫu, mức biến thiên trước scan và độ trễ của hệ quan sát.

Thận trọng với hai cực đoan:

- **Ngưỡng quá nhạy:** chỉ một response 500 đã tự dừng dù đó là ca thử mã lỗi có chủ đích, khiến scan không bao giờ hoàn thành.
- **Ngưỡng quá lỏng:** đợi toàn bộ application crash mới dừng, bỏ qua độ trễ, cạn pool hoặc backlog đang tăng.

Quyết định nên dựa trên **nhiều chỉ báo độc lập**, chẳng hạn readiness, canary nghiệp vụ, tỷ lệ lỗi, độ trễ và tài nguyên, cùng điều kiện dừng **tức thì** nếu phát hiện target ngoài scope hoặc thao tác không được phép.

## 7. Cấu hình DAST để giới hạn tác động

### 7.1. Phân biệt các chế độ kiểm thử

| Hình thức | Cách hoạt động | Rủi ro vận hành |
| --- | --- | --- |
| **Quan sát traffic qua proxy** | Ghi request do browser/test chủ động thực hiện | Bản thân hành trình UI vẫn có thể thay đổi trạng thái |
| **Passive scanning** | Phân tích response và metadata đã quan sát | Ít request mới do scanner, nhưng thu dữ liệu nhạy cảm |
| **Spider/AJAX crawling** | Tự đi tìm link, form, request hoặc state | Có thể kích hoạt route không mong muốn nếu ứng dụng dùng GET gây tác dụng phụ |
| **Active scanning** | Gửi các biến thể request để kiểm thử giả thuyết | Tăng tải, kích hoạt lỗi và có thể thay đổi dữ liệu |
| **Authenticated workflow tests** | Dùng tài khoản/fixture và các bước đã định nghĩa | Cần kiểm soát quyền, trạng thái, logout và cleanup |

Không nên dùng thuật ngữ “baseline scan” như lời hứa rằng mọi hành vi đều **không tác động**: tác động phụ thuộc vào **cách discovery và test thực tế được cấu hình**. Cũng không nên đồng nhất passive scan với kiểm thử bao phủ mọi tham số.

### 7.2. Giới hạn từ trước: scope, concurrency, rate, time

Với OWASP ZAP, hãy cấu hình theo **cơ chế được hỗ trợ bởi phiên bản đang dùng**:

1. Chỉ đưa **host/path thuộc scope đã duyệt** vào Context; loại third-party, production, các route phá hủy dữ liệu.
2. Xác định **phương thức và endpoint an toàn để khám phá**, đặc biệt các route create/update/delete, reset password, payment, webhook hoặc tác vụ gửi email.
3. Dùng **giới hạn số luồng/request đồng thời, tốc độ, độ sâu discovery và thời gian** phù hợp với năng lực lab; xác nhận những giới hạn ấy áp dụng vào **job thực tế**, không chỉ được ghi trong tài liệu.
4. Chọn user test và phiên riêng cho từng role; kiểm tra authentication canary trong quá trình quét.
5. Theo dõi **tải cả phía scanner và target**, tránh nhầm scanner hết CPU với ứng dụng bị treo.
6. Bảo đảm một nút/script **abort** thật sự dừng phát request và phần tác vụ tự động khác liên quan.

**Không có một thông số concurrency mặc định an toàn cho mọi ứng dụng.** Mức hợp lý cho một dịch vụ đọc dữ liệu nhẹ có thể gây sự cố với API gửi email hay tạo báo cáo nặng. Cần thử **tăng tải từng mức** trên lab, đo phản ứng và dừng theo chính sách.

### 7.3. Ngăn thao tác thay đổi trạng thái ngoài chủ đích

Một vấn đề thiết kế phổ biến là ứng dụng dùng **GET để gây tác động phụ**, hoặc các route POST có thể khởi động workflow thật. Kể cả không chạy active scan, một spider theo link vẫn có thể gây hành động nếu ứng dụng sai phương thức và không có bảo vệ.

Biện pháp thực hành:

- thiết kế ứng dụng tuân thủ phương thức HTTP và CSRF/authorization phù hợp;
- cấu hình crawler và scanner để không chạm route nguy hiểm **trừ khi có test có quyền và fixture tương ứng**;
- dùng sandbox cho thanh toán, mail, SMS, file storage, queue;
- chạy dưới quyền test tối thiểu, giới hạn quota và network egress;
- chuẩn bị cơ chế reset dữ liệu/test environment và dấu mốc đối chiếu trước/sau.

## 8. Trong khi quét: theo dõi liên tục thay vì chờ report

Các chỉ số cần được lấy theo **cửa sổ đủ mẫu** và liên hệ với **thời điểm scanner bắt đầu, thay đổi cường độ, tạm dừng và kết thúc**.

### 8.1. Những tín hiệu cần xem song song

| Tín hiệu | Dấu hiệu cảnh báo | Câu hỏi chẩn đoán |
| --- | --- | --- |
| Readiness/liveness | Probe thất bại lặp lại, pod restart | App crash hay deployment/infra đang đổi? |
| Latency | p95/p99 tăng đáng kể với route trọng yếu | Do scan request hay background load? |
| 5xx | Số và tỷ lệ lỗi tăng so với baseline | Endpoint nào, loại exception nào, sample size? |
| 429 | Lưu lượng test bị rate-limiter chặn | Đây là bảo vệ có chủ đích hay scan vượt ngưỡng? |
| 401/302 login | Authentication canary thất bại | Cookie hết hạn, SSO, wrong role hay session mix? |
| DB pool | Connection wait, timeout, slow query tăng | Request test gây query đắt hoặc lock? |
| Memory/CPU | Resource saturation, GC stall hoặc OOM | Có cần giảm concurrency/dừng ngay không? |
| Queue | Backlog, retries, dead-letter tăng | API thử nghiệm kích hoạt tác vụ nền? |
| Storage | File/bản ghi giả tăng bất thường | Test đang tạo đối tượng ngoài phạm vi dự kiến? |
| Scanner health | ZAP heap/CPU, API không phản hồi, job timeout | Scan bị đình trệ ở phía công cụ thay vì target? |

**Độ trễ p95/p99 với quá ít request không ổn định.** Với staging ít traffic, ưu tiên synthetic canary lặp lại ở nhịp nhẹ và so sánh trạng thái baseline; không tính phần trăm biến thiên vô nghĩa chỉ từ vài lần gọi.

### 8.2. Quan sát đúng dịch vụ và đúng luồng

Nếu một staging có nhiều service, tăng CPU của service A không có nghĩa request ZAP vào service B là nguyên nhân. Cần:

- gắn **scan run ID, thời điểm và target** vào hồ sơ;
- dùng identity test riêng, user-agent hoặc metadata được chấp thuận để lọc log;
- liên hệ request ID/trace ID ở gateway và backend, nhưng **không đưa secret vào header gắn nhãn**;
- so tải từng route/instance và hạ tầng phụ thuộc;
- xem change log hoặc deploy đang chạy song song.

Nếu dùng header thử nghiệm như `X-Test-Run-ID`, chỉ dùng giá trị ngẫu nhiên **không chứa dữ liệu cá nhân**, kiểm tra framework không tin header ấy để cấp quyền, và không để nó làm thay đổi routing/security policy ngoài ý muốn.

### 8.3. Không nhầm 429/403 với lỗ hổng

Khi WAF hoặc rate limiter trả **429 Too Many Requests** hay **403 Forbidden**, đó có thể là **kiểm soát bảo mật hoạt động**. Nhưng cũng có thể là dấu hiệu scanner không đến được endpoint để đánh giá. Cần ghi:

- policy và điều kiện phát sinh 429/403;
- tần suất xuất hiện và tác động tới coverage;
- account/IP có bị ban tạm thời không;
- cần giảm tốc hoặc xin chế độ test được phê duyệt không.

Không tự tắt WAF/rate limiting trên production hoặc mở quyền scanner để “quét cho đủ”. Nếu môi trường staging có cấu hình khác production, ghi rõ khác biệt khi diễn giải kết quả.

## 9. Khi nào tạm dừng, giảm tốc hoặc hủy scan?

Một kế hoạch **stop conditions** cần viết trước khi chạy, với mức phản ứng tương ứng.

### 9.1. Ba mức phản ứng

| Mức | Trigger ví dụ | Phản ứng |
| --- | --- | --- |
| **Quan sát tăng cường** | Latency tăng nhẹ, spike ngắn trong mức được duyệt | Ghi lại, tăng tần suất kiểm tra, không tự kết luận |
| **Giảm tốc / tạm dừng** | 429 tăng nhiều, DB pool chờ cao, canary chập chờn | Hạ concurrency/rate hoặc pause, kiểm tra lại trong cửa sổ có đủ mẫu |
| **Dừng ngay / incident** | Gửi request ngoài scope, gọi dịch vụ thật không được phép, data integrity sai, ứng dụng không phục vụ request quan trọng, tài nguyên chạm ngưỡng nguy hiểm | Abort scan, bảo vệ dữ liệu, báo owner, lưu bằng chứng tối thiểu và bắt đầu quy trình khôi phục |

Ví dụ: “5xx vượt mức baseline trong hai cửa sổ liên tiếp và synthetic business canary lỗi” có thể là một **quy tắc dừng kết hợp**. “Gửi request đến host production ngoài scope” là điều kiện dừng **ngay** không cần đợi thêm mẫu.

### 9.2. Quy trình abort phải hoàn chỉnh

```text
Trigger từ monitor hoặc người phụ trách
   ↓
Tạm ngừng/hủy job gửi request tại ZAP và test runner
   ↓
Xác nhận request rate từ scanner đã giảm về 0 theo dự kiến
   ↓
Ghi timestamp, scan run ID, công việc đã chạy/chưa chạy
   ↓
Đánh giá target: readiness, error, DB/queue, dữ liệu test
   ↓
Thực hiện incident/rollback theo phân quyền nếu cần
   ↓
Chỉ chạy lại sau khi baseline phục hồi và owner duyệt
```

**Hủy tiến trình scanner không tự bảo đảm mọi tác vụ nền dừng ngay.** Request đã tới server có thể vẫn đang xử lý, job queue có thể tiếp tục chạy hoặc tài nguyên vẫn bị giữ. Cần quan sát sau khi hủy như một phần của postflight, không kết luận “đã an toàn” chỉ vì log scanner ngừng xuất hiện.

### 9.3. Một điểm yếu bảo mật có thể xuất hiện từ lỗi vận hành

Một phép thử có thể làm server crash, timeout hoặc trả stack trace. Đây là tín hiệu đáng điều tra, nhưng:

- cần kiểm tra lỗi có **tái hiện dưới điều kiện có kiểm soát** hay không;
- phân biệt hiệu ứng của tải với lỗi input cụ thể;
- xác định ảnh hưởng đến availability, data integrity và quyền;
- ghi rõ mức confidence và điều chưa chứng minh;
- không kích hoạt lại lỗi nguy hiểm chỉ để “lấy thêm ảnh chụp” nếu đang có tác động.

Khi cần kiểm chứng sâu hơn, phối hợp với chủ sở hữu trong lab đủ cô lập. Không tự biến triệu chứng 500 thành tuyên bố “remote code execution” hoặc “critical SQL injection” nếu chưa có đường bằng chứng.

## 10. Sau khi quét: xác nhận phục hồi và tính toàn vẹn

**Postflight** nhằm xác nhận tác động không còn tiếp diễn và đánh giá bản báo cáo có đủ điều kiện sử dụng hay không.

### 10.1. So sánh cùng những chỉ số đã đo trước đó

| Trước scan | Sau scan cần kiểm tra |
| --- | --- |
| Readiness ổn định | Đã trở lại trạng thái mong đợi qua nhiều probe? |
| API canary đúng role/data | Vẫn trả dữ liệu đúng, không bị chuyển login hoặc lẫn session? |
| Latency baseline | p95 và các phép đo đại diện đã giảm về mức chấp nhận? |
| 5xx baseline | Có lỗi còn kéo dài khi scanner dừng không? |
| DB pool/locks | Connection/transaction chờ đã giải phóng, có lock lâu bất thường? |
| Queue backlog | Job và retry đã giảm, không còn tác vụ gây tác động ngoài dự kiến? |
| Memory/CPU | Không tiếp tục tăng hoặc crash loop sau khi dừng? |
| Data fixture | Các bản ghi/file/trạng thái thử nghiệm còn đúng bất biến? |

Một phép so sánh cần có **thời gian chờ phục hồi do đội vận hành quyết định**, ví dụ đợi các job nền trong lab hoàn tất rồi đo lại. Đừng ghi postflight PASS trong vài giây khi hệ thống dùng hàng đợi có độ trễ nhiều phút.

### 10.2. Kiểm tra thay đổi dữ liệu một cách có chủ đích

Ví dụ fixture trước quét:

```text
Order ORDER-A: owner=customer-a, state=CREATED
Order ORDER-B: owner=customer-b, state=CREATED
Customer profiles: 2 accounts used by scan
Sandbox messages: 0 pending before scan
Object storage fixtures: 3 dummy documents
```

Sau scan, test phải xác định:

- có đơn nào chuyển trạng thái trái kế hoạch không;
- có bản ghi hoặc tệp mới không thuộc fixture không;
- queue có job ngoài dự kiến hoặc retry vô hạn không;
- có request đã gửi email/payment ngoài sandbox không;
- có dữ liệu cần cleanup nhưng cleanup thất bại không.

Không nhất thiết dữ liệu **phải giống hệt 100%** nếu test đã được duyệt tạo/chỉnh sửa fixture. Điều quan trọng là **chênh lệch nằm trong kịch bản đã cho phép**, có thể truy vết và được dọn dẹp. Với chức năng có tác động phụ, dùng test assertion về **trạng thái dự kiến**, không chỉ đếm tổng bản ghi.

### 10.3. Kiểm tra tài khoản test và dữ liệu nhạy cảm

Sau quét:

1. Dừng các job scanner/test runner có thể tiếp tục gửi request.
2. Đăng xuất/thu hồi token test hoặc kết thúc session theo cơ chế lab.
3. Xóa fixture hoặc reset môi trường theo quyền đã duyệt.
4. Kiểm tra report, log, ZAP session và HAR **không bị tự động công khai**.
5. Che Authorization, Cookie, `Set-Cookie`, thông tin cá nhân, signed URL, mật khẩu, OTP và dữ liệu phản hồi trước khi chia sẻ.
6. Bảo vệ raw evidence bằng ACL và thời hạn lưu; khi không cần giữ, hủy theo chính sách.

Một report hoàn chỉnh không cần chứa toàn bộ request body để chứng minh health regression. Có thể dùng **request ID, timestamp, route chuẩn hóa, loại lỗi, run ID và artifact nội bộ có quyền truy cập**.

### 10.4. Đóng scan: bốn trạng thái khác nhau

| Trạng thái | Khi dùng | Hành động tiếp |
| --- | --- | --- |
| **COMPLETED_HEALTHY** | Scan trong scope hoàn tất, pre/in/post checks đạt, coverage đủ theo kế hoạch | Triage findings và phát hành report có giới hạn |
| **COMPLETED_WITH_FINDINGS** | Scan hợp lệ, có finding cần review; target vẫn khỏe | Đánh giá lỗ hổng, không xem finding là lỗi hạ tầng |
| **PARTIAL/ANALYSIS_INCOMPLETE** | Auth/capture/coverage/scan bị ngắt hoặc thiếu dữ liệu | Sửa nguyên nhân và chạy lại phần thiếu |
| **ABORTED_HEALTH/INCIDENT** | Mất readiness, data integrity sai hoặc trigger an toàn | Dừng, khôi phục, điều tra trước khi mở lại kiểm thử |

Các nhãn là **ví dụ trạng thái nội bộ**. Một tổ chức có thể đặt tên khác, nhưng không nên gộp “scan thiếu phạm vi” vào “0 findings”.

## 11. Thực hành cURL: smoke check trước và sau scan

Các lệnh dưới đây chỉ nên chạy với target lab được phép, endpoint ít tác động và **không dùng token thật**. Cần cài cURL; trong ví dụ dùng shell hỗ trợ các lệnh POSIX và chương trình `jq` khi parse JSON. Những lệnh này kiểm tra trạng thái HTTP/API, **không phải active scanner**.

### 11.1. Đo status, thời gian kết nối và tổng thời gian

```bash
# Thay URL bằng staging đã được cấp quyền.
curl --silent --show-error --output /dev/null \
  --connect-timeout 3 --max-time 8 \
  --write-out 'status=%{http_code} connect=%{time_connect}s total=%{time_total}s\n' \
  https://staging.example.test/health/ready
```

Ví dụ đầu ra:

```text
status=200 connect=0.020s total=0.085s
```

Các trường `time_connect`, `time_total` phản ánh thời gian quan sát từ **client tại điểm kiểm tra**. Mạng/proxy/TLS có thể ảnh hưởng giá trị; dùng cùng vị trí quan sát và so sánh nhiều lần thay vì kết luận một mẫu là latency của toàn ứng dụng.

### 11.2. Kiểm tra JSON theo contract

Giả định staging có `GET /health/ready` trả JSON `{"status":"UP"}`:

```bash
set -eu

BASE_URL='https://staging.example.test'
body="$(curl --fail --silent --show-error \
  --connect-timeout 3 --max-time 8 \
  "$BASE_URL/health/ready")"

printf '%s' "$body" | jq -e '.status == "UP"' > /dev/null
echo 'Readiness contract: PASS'
```

**Đây là contract giả định**; không phải endpoint health nào cũng trả field `status`, và một số thiết kế cố ý chỉ trả trạng thái HTTP. Khi áp dụng phải kiểm tra response thật của ứng dụng và tránh xuất các trường nội bộ nhạy cảm lên log. Nếu HTTP 200 trả HTML login, `jq` không parse được JSON và bước kiểm tra nên thất bại, thay vì báo PASS vì mã 200.

### 11.3. Không đưa token vào script được commit

Một kiểm tra authenticated canary cần token/session của **tài khoản test** được cấp qua secret store và thực hiện bằng client phù hợp. Không lưu Authorization/cookie trong ví dụ học tập, không dùng token trong URL hoặc lệnh dễ bị log. Kết luận chỉ nên là:

```text
AUTH_CANARY_RESULT=PASS
EXPECTED_ROLE=customer-test
EXPECTED_TENANT=tenant-test
PROTECTED_API_RESULT=PASS
SECRET_VALUES=NOT_COLLECTED
```

**Không coi một URL health công khai là bằng chứng xác thực.** Readiness và authentication canary cần được kiểm tra **tách biệt**.

### 11.4. So sánh dữ liệu hai lần đo

Để tránh kết luận chỉ từ số 200, báo cáo pre/post nên ghi:

```text
Run: DAST-LAB-2026-EXAMPLE
Build: <commit SHA / artifact ID>
PRE:
  readiness: PASS
  authenticated canary: PASS / customer-test
  business read canary: PASS
  5xx baseline: 0 / 100 sample requests
  latency: p95 baseline 180 ms (sample size documented)
  db pool: within agreed range
POST:
  readiness: PASS
  authenticated canary: PASS / customer-test
  business read canary: PASS
  5xx observed: 0 / 120 sample requests
  latency: p95 190 ms (same route/window definition)
  fixture invariant: PASS
  cleanup: PASS
Conclusion: healthy within the stated test scope
```

Mọi con số đều **giả định để minh họa báo cáo**, không phải phép đo đã chạy. Việc ghi mẫu, phương thức đo và thời gian quan sát là thiết yếu để người khác kiểm tra lại.

## 12. ZAP và giám sát: cách kết hợp mà không nhầm vai trò

ZAP là công cụ DAST/proxy, **không thay thế hệ thống quan sát dịch vụ**. Nó ghi request/response, chỉ báo alert và trạng thái các job quét; còn Prometheus/Grafana, APM, log tập trung hoặc công cụ observability khác cung cấp thông tin tài nguyên, độ trễ, DB và queue.

### 12.1. Bảng nguồn quan sát

| Nguồn | Tín hiệu | Giới hạn |
| --- | --- | --- |
| **ZAP History** | URL, method, status, response, redirect, session traffic | Chỉ thấy lưu lượng đi qua ZAP, không toàn bộ hệ thống |
| **ZAP scan status** | Job đang chạy, tiến độ, số alert | Tiến độ không chứng minh ứng dụng khỏe |
| **Browser/API tests** | Auth canary, route/protected fixture, DOM behavior | Chỉ bao phủ ca thử đã định nghĩa |
| **Application metrics** | HTTP 5xx/p95, CPU, memory, DB pool | Không tự xác nhận quyền và logic nghiệp vụ |
| **Infrastructure metrics** | Pod restart, instance readiness, disk/network | Có thể trễ so với request lỗi cụ thể |
| **DB/queue logs** | Lock, timeout, retry, backlog | Có thể thiếu liên kết tới scan run |
| **Audit/fixture checks** | Thay đổi trạng thái nghiệp vụ, tác vụ thật/sandbox | Cần bảo vệ dữ liệu và quyền truy cập |
| **Semgrep/CodeQL** | Mẫu mã nguồn và đường data flow đáng ngờ | Không đo sức khỏe runtime khi ZAP quét |

### 12.2. Khi nào chỉ passive, khi nào active?

Nếu hạ tầng monitoring chưa sẵn sàng hoặc chỉ cần **khám phá bề mặt và phân tích thụ động**, có thể thực hiện browsing có kiểm soát và passive ZAP, vẫn phải kiểm tra tính an toàn của hành trình. Với **active scanning**, cần ngưỡng dừng, approval riêng, hạn chế rate/concurrency và khả năng cleanup; không coi nó là “chế độ mặc định” của một job PR.

Khi sử dụng ZAP Automation Framework hoặc API, cấu trúc YAML/job, tham số quét và cách hủy thay đổi theo phiên bản và add-on. Hãy kiểm chứng với tài liệu đúng bản đã pin và thực nghiệm trên lab trước khi đưa vào pipeline. **Không copy một file cấu hình chưa kiểm tra rồi tin rằng mọi exclusion hay rate limit đã được áp dụng.**

### 12.3. Nhận biết một lượt quét không còn có giá trị

Ví dụ:

```text
ZAP: scanner process exit code 0, 0 alerts
History: nhiều lần GET /orders -> 302 /login -> 200 HTML
Auth canary: HTTP 401 sau thời điểm T2
Business canary: không trả dữ liệu test
Health readiness: vẫn UP
```

Kết luận đúng là **application readiness có thể vẫn đạt, nhưng authenticated DAST coverage đã mất**. Không có căn cứ tuyên bố các chức năng bên trong `/orders` đã được kiểm thử. Bởi vậy phải kiểm tra sức khỏe **theo nhiều chiều**, không chỉ endpoint health hoặc ZAP report.

## 13. Gắn giám sát sức khỏe vào CI/CD

### 13.1. Kiến trúc job đề xuất

```mermaid
flowchart TD
    PR[PR/commit] --> SAST[Semgrep + CodeQL trên source]
    PR --> DEPLOY[Build và deploy staging cô lập]
    DEPLOY --> FIXTURE[Tạo fixture / account giả]
    FIXTURE --> METRICS[Baseline health + metrics + identity]
    METRICS --> GATE{GO theo chính sách?}
    GATE -->|NO| NO[Không chạy active DAST; lưu lý do]
    GATE -->|YES| ZAP[ZAP trong scope và limits]
    ZAP --> MONITOR[Theo dõi health + auth + data]
    MONITOR --> STOP{Trigger dừng?}
    STOP -->|YES| ABORT[Abort, lưu time/range, điều tra]
    STOP -->|NO| DONE[Scan kết thúc]
    DONE --> POST[Postflight health/data/cleanup]
    ABORT --> POST
    POST --> REPORT[Coverage + findings + report có giới hạn]
    SAST --> REPORT
```

Đừng đợi đến khi ứng dụng bị quá tải rồi mới quyết định ai được phép dừng scan. **Owner, người vận hành, tiêu chí GO/STOP/POST và kênh liên lạc** phải nằm trong kế hoạch trước khi chạy.

### 13.2. Mẫu pseudocode pipeline

Đây là **pseudocode mang tính kiến trúc**, không phải YAML hợp lệ cho mọi nền tảng CI. Những script `./ci/...` là vị trí dự kiến nhóm tự xây dựng, **không phải các tệp đã tồn tại**:

```yaml
steps:
  - name: Deploy isolated authorized target
    run: ./ci/deploy-dast-target.sh
  - name: Seed test accounts and synthetic fixtures
    run: ./ci/seed-dast-fixtures.sh
  - name: Verify scope, auth and health preflight
    run: ./ci/dast-preflight.sh
  - name: Record baseline metrics
    run: ./ci/capture-baseline.sh
  - name: Start monitoring with a defined stop policy
    run: ./ci/start-dast-monitor.sh
  - name: Run approved ZAP profile with explicit limits
    run: ./ci/run-zap-approved-profile.sh
  - name: Verify recovery, business fixtures and coverage
    run: ./ci/dast-postflight.sh
  - name: Publish only sanitized findings and metrics
    run: ./ci/publish-dast-evidence.sh
  - name: Ensure scanner, session and fixture cleanup
    run: ./ci/dast-cleanup.sh
```

Trong GitHub Actions, GitLab, Jenkins hoặc hệ khác, cần cấu hình **finally/always-run teardown**, vì nếu scan job lỗi giữa chừng thì bước cleanup đặt cuối không tự động chạy. Monitor và cơ chế dừng cũng phải **thực sự hoạt động trong lúc scan đang chạy**, không chỉ là bước đọc số liệu sau khi scan kết thúc.

### 13.3. Quality gate có nhiều chiều

| Điều kiện | Kết quả nên thể hiện |
| --- | --- |
| Baseline trước quét không đạt | **NO_GO_PRECHECK**, không khởi động active scan |
| Không thể xác minh đúng target/host được phép | **STOP_SCOPE**, cần điều tra |
| Auth canary thất bại nhưng public routes vẫn accessible | **PARTIAL_COVERAGE**, không đánh dấu scan authenticated thành công |
| Tỷ lệ lỗi/tài nguyên vượt ngưỡng dừng đã duyệt | **ABORTED_HEALTH**, khôi phục và đánh giá tác động |
| Postflight không chứng minh dữ liệu/queue đã phục hồi | **POSTCHECK_FAILED**, giữ job cần can thiệp |
| Scanner 0 alerts, đầy đủ health và coverage theo test plan | **Không có findings khớp trong scope**, không tuyên bố toàn ứng dụng an toàn |
| Có finding thật, nhưng app khỏe | **SECURITY_FINDINGS**, cần triage/sửa theo chính sách |
| Quét không hoàn tất vì lỗi ZAP/network/timeout | **ANALYSIS_INCOMPLETE**, sửa cấu hình và quét lại |

**Không gộp các trạng thái vào một mã PASS/FAIL duy nhất trong báo cáo.** Mã CI có thể dùng để chặn merge, nhưng artifact nên nêu rõ **lỗi security, lỗi sức khỏe, lỗi xác thực, lỗi độ bao phủ hay lỗi hạ tầng**.

### 13.4. Tránh ảnh hưởng đến PR từ nguồn không tin cậy

Pipeline nhận pull request có thể thực thi mã mà người đóng góp không tin cậy kiểm soát. Không cung cấp production secret hoặc tài khoản scanner quyền cao cho build PR. Dùng tài nguyên cô lập, network egress allowlist, tài khoản test hạn chế, hủy môi trường sau run và review rule/target được PR thay đổi. Không cho một PR tự sửa biến `DAST_BASE_URL` để scanner quét host bên ngoài phạm vi cho phép.

## 14. Triage finding và xác định nguyên nhân sức khỏe bất thường

Một cảnh báo do ZAP, log hoặc monitor tạo ra không tự nói **đó là lỗi bảo mật hay lỗi vận hành**. Để xử lý đúng, nên ghi đường bằng chứng.

### 14.1. Mẫu phân loại hiện tượng

| Quan sát | Diễn giải ban đầu | Bằng chứng cần bổ sung |
| --- | --- | --- |
| 500 xuất hiện sau request test | Có lỗi server ở tình huống đã thử | Đã có trước scan không? Có tái hiện ở lab? Stack trace nào và dữ liệu nào? |
| 429 tăng khi ZAP active | Rate limiting có thể đang hoạt động hoặc bị quá tải | Policy limiter, request rate, account/IP, mức coverage bị chặn |
| p95 tăng, 5xx không tăng | Có suy giảm chất lượng phục vụ | Route nào, mẫu đủ lớn không, CPU/DB pool có thay đổi? |
| Queue backlog kéo dài sau scan | Scan có thể kích hoạt tác vụ nền nặng | Event IDs/test fixture, số retry, worker health và cleanup |
| Health UP, auth canary 401 | Dịch vụ sống nhưng authenticated coverage mất | Cookie/session/SSO, role, History redirect chain |
| 0 alerts nhưng scan ngắn bất thường | Có thể thiếu path/fixture/credentials | So inventory, ZAP History, active/passive mode và error logs |
| Fixture đổi trạng thái không mong muốn | Có tác động dữ liệu cần xử lý | Audit log, method/route đã gọi, quyền scanner, backup/cleanup |

### 14.2. Causal inference: tránh đổ lỗi chỉ vì trùng thời điểm

Việc “lỗi tăng sau khi scan bắt đầu” là tín hiệu về **tương quan thời gian**, chưa đủ khẳng định scan là nguyên nhân. Nên:

1. ghi baseline trước khi chạy;
2. ghi mốc ZAP start/stop, thay đổi tốc độ và request trace;
3. so với tải nền/deployment khác cùng thời gian;
4. kiểm tra route, DB/queue và log liên quan;
5. giảm tốc/dừng theo chính sách rồi quan sát có phục hồi không;
6. chỉ tái hiện sau khi đã khôi phục và được duyệt, bằng fixture an toàn.

Nếu một HTTP 500 có stack trace tiết lộ thông tin nhạy cảm, có thể có **finding information disclosure** riêng, dù nguyên nhân request là một lỗi validation. Nhưng không nên tự gắn nhãn “SQL injection confirmed” chỉ từ một response 500.

### 14.3. Báo cáo mức tin cậy tách biệt severity

Ví dụ:

```text
Run: DAST-LAB-EXAMPLE
Observation: API p95 increased from 180ms to 950ms at T2
Context: active scan concurrency increased within approved lab
Evidence: metric dashboard window, request trace IDs, DB pool waits
Confirmed: latency regression occurred in staging at T2
Not confirmed: vulnerability exploitable by external attacker
Confidence: high for health regression; incomplete on root cause
Severity/priority: assessed separately with service owner
Action: abort, restore, tune scan/profile, inspect code/path and retest
```

**Confidence cao về health regression không đồng nghĩa severity cao của lỗ hổng bảo mật**. Một tổ chức cần phân loại sự cố và lỗ hổng theo quy trình liên quan thay vì dùng chung một mức “Critical” không có bằng chứng.

### 14.4. False positive, false negative và giới hạn kiểm chứng

Một **false positive** là cảnh báo mà giả thuyết bảo mật cụ thể của rule **không đúng trong ngữ cảnh đã xác minh**. Ví dụ, ZAP đánh dấu một phản hồi là nguy cơ lộ thông tin nhưng sau khi kiểm tra thấy nội dung chỉ gồm dữ liệu test công khai, được tạo và phân phối đúng chính sách. Việc bác bỏ phải dựa trên response, route, role, policy và bằng chứng, không chỉ vì đội vận hành nói “ứng dụng vẫn chạy”.

Một **false negative** có thể xảy ra khi điểm yếu tồn tại nhưng phép kiểm tra không phát hiện, chẳng hạn scanner bị trả về trang đăng nhập hoặc không đến được endpoint. **Không tìm thấy alert khi quét thiếu phạm vi** nên được ghi chính xác là **coverage incomplete**; nó báo một điều kiện có thể dẫn tới false negative, nhưng chưa đủ để khẳng định lỗ hổng cụ thể đã bị bỏ sót.

| Quan sát | Cách xử lý đúng |
| --- | --- |
| Lỗi 500 do fixture đã sai từ trước scan | Điều tra nguyên nhân, không mặc định là finding bảo mật có thể khai thác |
| ZAP cảnh báo nhầm vì response test có chuỗi giống secret | Rà nguồn, policy và evidence; chỉ đóng false positive khi bác bỏ được giả thuyết |
| Scanner 0 alerts nhưng auth canary thất bại | Ghi **analysis incomplete**, sửa phiên và chạy lại phần chưa bao phủ |
| Sau scan thấy lỗi thật ở API quan trọng | Giữ bằng chứng, đánh giá cả ảnh hưởng vận hành lẫn giả thuyết bảo mật, không xóa alert |

**Mức tin cậy của kết luận** khác với **mức nghiêm trọng**: có thể xác minh rất chắc chắn rằng active scan gây suy giảm hiệu năng trên staging, nhưng chưa chứng minh có lỗ hổng mà người ngoài khai thác được. Luôn nêu rõ điều đã quan sát, điều chưa biết và bước xác minh tiếp theo.

## 15. Bài thực hành: kiểm tra hệ thống đặt hàng trước, trong, sau ZAP

**Bối cảnh:** một hệ thống Node.js hoặc Spring Boot dùng PostgreSQL và queue để xử lý email trong staging cô lập. Đội dự án cho phép **passive scan và một active scan giới hạn đã được duyệt** vào các route thử nghiệm. Có user `customer-a`, `customer-b` và đơn hàng giả `ORDER-A`. Mục tiêu là tìm lỗi input/output bằng ZAP, đối chiếu finding Semgrep/CodeQL và bảo đảm hệ thống không bị suy giảm sau test.

### 15.1. Bộ đo preflight

Giả sử ghi:

```text
Deployment: commit TEST-COMMIT-001
Scope: staging.example.test /api/orders (test fixtures only)
Ready probe: PASS
GET /api/me as customer-a: 200 JSON, subject=customer-a
Guest GET /api/me: 401
GET /api/orders/ORDER-A as customer-a: 200 JSON
Baseline HTTP 5xx: 0 / 200 requests
Baseline p95: 220 ms on protected read endpoint
DB pool: stable
Queue backlog: 0 test tasks
Fixture: ORDER-A state=CREATED
Stop condition: readiness failure or other owner-approved thresholds
```

**Câu hỏi:** chỉ với readiness PASS đã có thể bắt đầu active scan chưa?

**Đáp án:** chưa. Cần xác nhận cả **auth, protected business route, scope, fixture, hạ tầng quan sát, ngưỡng dừng và khả năng cleanup**. Readiness chỉ nói một phần tình trạng dịch vụ.

### 15.2. Tình huống A: 5xx và DB pool tăng

Trong scan, sau vài phút, số request 500 tăng liên tiếp, p95 tăng từ mức trước đó lên khoảng 1.200 ms và DB pool thường xuyên chờ kết nối. Route đơn hàng thử nghiệm có dấu hiệu timeout.

**Bài làm:** nêu hai hành động ngay và ba bằng chứng cần lưu.

**Đáp án tham khảo:** thực hiện stop policy (giảm tốc/tạm dừng hoặc abort theo ngưỡng đã duyệt), báo người chịu trách nhiệm và kiểm tra canary/business health; không tiếp tục gửi request để “thu đủ finding”. Bằng chứng: mốc thời gian/rate của scan, log request/trace tới route gây tải, metrics DB pool/p95/5xx và baseline. Sau dừng phải kiểm tra trạng thái phục hồi và job nền.

### 15.3. Tình huống B: readiness UP nhưng scanner ở login

ZAP có báo cáo `completed; 0 alerts`. `GET /health/ready` luôn trả 200, nhưng ZAP History cho thấy `GET /api/orders → 302 /login → 200 HTML`, còn `/api/me` trả 401.

**Đáp án:** readiness tốt **không đảm bảo authentication health**. Phân loại **AUTH_FAILURE/PARTIAL_COVERAGE**, sửa cơ chế login/session/Context, kiểm tra user và protected canary rồi quét lại phần bị ảnh hưởng. Không dùng `0 alerts` để bác bỏ finding CodeQL/Semgrep ở route `/api/orders`.

### 15.4. Tình huống C: không có alert nhưng dữ liệu giả bị đổi

Sau active scan, `ORDER-A` chuyển từ `CREATED` sang `CANCELLED` dù test plan không cho phép. Application readiness và latency vẫn ổn.

**Đáp án:** postflight **FAILED** vì bất biến dữ liệu bị vi phạm. Ngừng/giữ môi trường theo quy trình, đối chiếu audit trace và request nào đã gọi route thay đổi trạng thái, khôi phục fixture và rà lại cấu hình scope/CSRF/permission. Đây là **sự cố an toàn của hoạt động kiểm thử** cần xử lý; chưa thể kết luận endpoint có lỗ hổng CSRF hay BOLA khi chưa xác minh nguồn và điều kiện quyền.

### 15.5. Tình huống D: cảnh báo 500 ở một input đặc biệt

ZAP gửi một request trong scope với dữ liệu giả, một lần server trả 500, nhưng test lại với input hợp lệ cũng trả 500 ngay cả sau khi scanner đã ngừng.

**Đáp án:** chưa đủ căn cứ gắn lỗ hổng bảo mật vào input đặc biệt. Cần xem baseline và tình trạng dịch vụ, dữ liệu fixture, lỗi DB/queue, trace và điều kiện tái hiện trong lab. Phân loại **needs review/health regression**, khắc phục môi trường trước rồi mới xác minh giả thuyết security một cách an toàn.

### 15.6. Tình huống E: SAST phát hiện SSRF, DAST chưa được phép thử

CodeQL hoặc Semgrep báo luồng URL từ API đến HTTP client phía server. Để xác nhận, người thử muốn đưa URL trỏ tới một dịch vụ nội bộ không thuộc scope.

**Đáp án:** không gửi request tới đích ngoài scope. Có thể đọc source→sink, kiểm tra URL validation/network policy và, nếu cần, phối hợp tạo **mock service hoặc sink kiểm thử** trong mạng lab đã được cấp quyền. Không cần đánh đổi ranh giới an toàn để có thêm bằng chứng runtime.

## 16. Checklist trước khi chấp nhận một lượt DAST

### Trước quét

- [ ] Target/host/commit/mode và khung giờ đã được xác minh đúng và cấp quyền?
- [ ] Có owner và phương án liên lạc khi scan ảnh hưởng dịch vụ?
- [ ] Readiness/liveness và synthetic business canary hoạt động, với các giới hạn đã biết?
- [ ] Auth canary có đối chứng guest và đúng user/role/tenant, không chuyển về login?
- [ ] Có baseline lỗi HTTP, độ trễ, CPU/memory, DB pool và queue phù hợp?
- [ ] Có fixture giả và bất biến dữ liệu, không chạm thanh toán/email/SSO production?
- [ ] ZAP Context, URL exclusion, scan mode, concurrency/rate/time đã được kiểm tra?
- [ ] Có chính sách stop/abort, cơ chế khôi phục và quyền thao tác rõ?

### Trong quét

- [ ] Đang theo dõi readiness, 5xx, latency, DB/queue và lỗi tài nguyên theo cửa sổ đo đủ mẫu?
- [ ] Authentication canary được kiểm tra lại trong scan dài?
- [ ] ZAP History chứng minh scanner tới đúng route/role, không lặp `/login`?
- [ ] 429/401/403 được phân loại theo chính sách, không tự gắn nhãn exploit?
- [ ] Monitor có thể dừng job ngay khi đi ngoài scope hoặc sai bất biến an toàn?
- [ ] Có ghi run ID, timestamp, phạm vi, thay đổi cường độ và evidence cần thiết?

### Sau quét

- [ ] Scanner/test runner thật sự ngừng phát request, kể cả khi job fail?
- [ ] Readiness, business canary và authentication canary phục hồi theo chính sách?
- [ ] Tỷ lệ lỗi, độ trễ, DB connections, queue lag và resource đã được đối chiếu baseline?
- [ ] Tất cả thay đổi dữ liệu giả đúng kế hoạch hoặc đã được điều tra/khôi phục?
- [ ] Test account/token, fixture, session và dịch vụ sandbox đã cleanup?
- [ ] Raw logs/HAR/ZAP session không lộ secret và có ACL/TTL bảo vệ?
- [ ] Báo cáo phân biệt **COMPLETED**, **PARTIAL**, **ABORTED_HEALTH** và **SECURITY_FINDINGS**?
- [ ] Finding có đường bằng chứng source→sink hoặc runtime, mức tin cậy, giới hạn và owner?
- [ ] Kết quả Semgrep/CodeQL không bị bác bỏ chỉ vì ZAP thiếu coverage hoặc có 0 alerts?
- [ ] Các lỗi và kịch bản hồi quy đã được chuyển thành test/monitor cho lần chạy tiếp?

## 17. Kết luận và nguyên tắc ghi nhớ

**Kiểm tra sức khỏe ứng dụng trước, trong và sau DAST** là cách chứng minh rằng một lượt quét **được phép, có điều kiện bắt đầu rõ, được giám sát khi phát request và không để lại tác động không mong muốn**. Trước khi quét, cần baseline, quyền kiểm thử, dữ liệu giả, readiness và authentication canary; trong lúc quét, cần theo dõi latency, lỗi, tài nguyên, phiên và ngưỡng dừng; sau khi quét, phải xác minh phục hồi, tính toàn vẹn dữ liệu, cleanup và mức bao phủ thực tế.

Không đánh đồng **“health endpoint trả 200”**, **“ZAP báo 0 alerts”** và **“ứng dụng đã an toàn”**. Một lượt scan không đến được protected route là **coverage incomplete**; một lượt scan khiến ứng dụng suy giảm phải được **dừng và điều tra**; còn finding thật sự phải được phân loại bằng bằng chứng, đối chứng và mức tin cậy. Khi ghép ZAP với Semgrep/CodeQL và một cổng sức khỏe trong CI/CD, nhóm DevSecOps không chỉ tìm lỗi bảo mật sớm hơn mà còn **giữ quá trình kiểm thử có thể kiểm soát, tái hiện và chịu trách nhiệm**.
