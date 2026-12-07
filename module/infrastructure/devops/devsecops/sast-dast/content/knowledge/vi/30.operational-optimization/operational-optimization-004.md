# Điều chỉnh mức đồng thời theo năng lực ứng dụng và scanner

## 1. Vì sao tối ưu quét bảo mật không phải cứ tăng số luồng?

Một pipeline DevSecOps thường có nhiều nhiệm vụ tiêu tốn tài nguyên: **Semgrep** hoặc **CodeQL** phân tích mã nguồn, trình biên dịch dựng chương trình và **OWASP ZAP/Burp Suite** quan sát hoặc kiểm thử ứng dụng đang chạy. Khi muốn giảm thời gian, đội ngũ dễ tăng số **workers**, chạy nhiều scanner cùng lúc hoặc mở nhiều request song song. Nếu chỉ quan tâm "xong nhanh", điều này có thể gây **CPU throttling, out-of-memory, timeout, HTTP 429/503, session invalidation, request backlog** hoặc kết quả quét không đầy đủ.

Ngược lại, đặt tất cả ở mức đồng thời 1 cũng không nhất thiết hợp lý: một runner nhiều CPU có thể nhàn rỗi, các request trong staging chờ network I/O, và thời gian phản hồi cho pull request bị kéo dài không cần thiết.

Bài **“Điều chỉnh mức đồng thời theo năng lực ứng dụng và scanner”** thuộc chương **Tối ưu vận hành** của mô-đun **DEVSECOPS_SAST_DAST**. Mục tiêu là chọn **mức đồng thời thấp nhất đáp ứng mục tiêu thời gian và độ bao phủ** trong giới hạn an toàn, phân biệt **SAST** (Semgrep, CodeQL) với **DAST** (ZAP, Burp Suite), đồng thời xây phương pháp **đo–điều chỉnh–xác minh** và quality gate trong **CI/CD**.

**Nguyên tắc cốt lõi:** Mức quét an toàn bị ràng buộc bởi **năng lực của tất cả thành phần liên quan**, không chỉ CPU của máy chạy scanner. Một scan hoàn tất nhanh nhưng bỏ qua 30% endpoints, làm gián đoạn staging hoặc không chạy đủ queries là **thất bại**, không phải tối ưu.

## 2. Kết quả học tập

Sau bài học, người học có thể:

1. Phân biệt **concurrency**, **parallelism**, **requests per second**, **throughput**, **latency**, **rate limit**, **queue depth** và **CI job fan-out**.
2. Xác định **giới hạn riêng của scanner**, ứng dụng, gateway/WAF, database, container và session/authentication.
3. Ước lượng concurrency từ throughput và latency theo **Little's Law** trong điều kiện thích hợp, tránh dùng công thức như ngưỡng tuyệt đối.
4. Thiết kế **thử nghiệm tăng tải có kiểm soát** với baseline, bước tăng, guardrails, điểm dừng và rollback.
5. Diễn giải p50/p95/p99 latency, `429`, `503`, timeout, CPU, memory, DB pool và scanner backlog.
6. Chọn giới hạn riêng cho **Semgrep/CodeQL SAST**, **ZAP/Burp DAST** và **số jobs song song của CI**, không nhầm các tham số công cụ với nhau.
7. Giới hạn request theo **host, route, account, tenant, environment** và phối hợp nhiều runner cùng quét.
8. Dùng cơ chế adaptive throttling/backoff có ngân sách cố định, không retry vô hạn hoặc vượt quyền kiểm thử.
9. Đánh giá scan completeness, false negatives và report integrity khi tối ưu hiệu năng.
10. Ghi quyết định cấu hình có thể kiểm toán để duy trì **security quality gate** qua các bản triển khai.

## 3. Từ vựng cần phân biệt trước khi cấu hình

| Thuật ngữ | Ý nghĩa | Đơn vị | Ví dụ giả định |
|---|---|---|---|
| **Concurrency** | Số tác vụ/request cùng đang ở trạng thái xử lý/chờ | In-flight operations | 4 requests |
| **Parallelism** | Số công việc thực sự có thể tiến hành đồng thời trên tài nguyên thực | Processes/threads/cores | 4 CPU cores |
| **Request rate** | Số HTTP requests được phát trong một khoảng thời gian | requests/second (RPS) | 5 RPS |
| **Throughput** | Số thao tác được hoàn thành hữu ích trong một khoảng thời gian | completions/second | 4.8 responses/s |
| **Latency** | Thời gian từ lúc gửi tới khi nhận kết quả | ms, p95/p99 | p95 450 ms |
| **Queue depth** | Số việc chờ xử lý ở scanner/app/DB | items | 120 queued |
| **Rate limit** | Ngưỡng phát yêu cầu hoặc xử lý do một layer đặt | requests/time-window | 100 requests/minute |
| **Worker count** | Số tác nhân/threads/tasks thực thi scan | workers | 2 scan threads |
| **CI fan-out** | Số scan jobs độc lập chạy song song | jobs | 3 jobs |
| **Error budget** | Phạm vi lỗi được chấp nhận cho phép đo và môi trường | %/count/time | 0 service-impacting errors |

### 3.1. Concurrency không phải RPS

Nếu có 4 requests in-flight nhưng mỗi request hoàn thành sau 2 giây thì throughput xấp xỉ 2 responses/s trong một hệ ổn định không có giới hạn khác. Nếu latency chỉ 100 ms, cùng 4 in-flight requests **có thể** cho throughput cao hơn nhiều. Do đó thay đổi concurrency mà không đo latency và RPS dễ gây ra đột biến tải.

### 3.2. Số threads của scanner không phải số phiên HTTP

`--threads` của một công cụ phân tích mã có thể điều khiển **CPU-level query evaluation**. Một setting "threads per host" của một active web scanner lại liên quan **HTTP requests đang được phát**. Tăng cả hai cùng lúc không giải cùng một bài toán và có thể tác động khác nhau lên runner lẫn staging.

## 4. Sơ đồ những nơi mức đồng thời bị nhân lên

```mermaid
flowchart TD
    A["Pull request / CI orchestration"] --> B["N job Semgrep"]
    A --> C["M job CodeQL"]
    A --> D["K job DAST"]
    B --> E["Runner CPU / RAM / I/O"]
    C --> E
    D --> F["Global DAST request budget"]
    F --> G["API gateway / WAF rate limit"]
    G --> H["App pods / HTTP worker pools"]
    H --> I["DB / cache / outbound dependencies"]
    D --> J["DAST scanner queue / session state"]
    F --> J
    E --> L["Build/scan completion evidence"]
    I --> M["Target health / latency / error telemetry"]
    J --> N["Route/role coverage + alerts"]
    L --> O["Security gate"]
    M --> O
    N --> O
```

Một cấu hình "4 requests mỗi job" với **3 DAST jobs đồng thời** có thể tạo tới khoảng **12 in-flight requests** tới cùng host, **chưa tính traffic của người dùng/ứng dụng và requests phụ do authentication/spider**. Nếu mỗi runner tự tin mình nằm dưới giới hạn 4, tổng thể vẫn có thể quá tải. Cần **ngân sách cấp toàn môi trường**, không chỉ cấp từng scanner.

## 5. Phân loại bốn tầng concurrency cần quản trị

### 5.1. Concurrency trong một SAST scanner

Semgrep/CodeQL có thể chạy nhiều tác vụ phân tích file/query cùng lúc trên runner. Giới hạn thường là **CPU, RAM, file system, query complexity và build dependency graph**. Không tăng vô hạn theo số files.

### 5.2. Concurrency giữa các SAST jobs

Chạy Java CodeQL và Semgrep cùng lúc có thể chia sẻ CPU/RAM runner. Nếu hai jobs cùng chạy trên một node nhỏ, tổng thời gian **có thể tăng** vì contention; nếu trên runners riêng và đủ quota, có thể giảm critical path.

### 5.3. Concurrency trong một DAST session

ZAP active scanning, crawler, Burp testing hoặc API test harness có thể tạo nhiều HTTP requests. Giới hạn gồm **gateway, app, DB, auth state, network, độ nhạy workflow và sự ổn định scanner**. Passive analysis thuần của traffic đã ghi không giống active request generation, nhưng browser/crawler vẫn tạo requests.

### 5.4. Concurrency giữa các DAST runs và pipeline

Ba team chạy DAST trên một staging cluster cùng giờ có thể vượt ngân sách chung dù mỗi job tuân thủ per-host limit riêng. CI cần lịch/quota/lease hoặc một **coordinator/global rate limiter** khi chung target.

## 6. Phân biệt “năng lực ứng dụng” với “năng lực scanner”

| Nhóm giới hạn | Tín hiệu cần theo dõi | Ví dụ tác động |
|---|---|---|
| **Scanner CPU** | CPU %, run queue, elapsed time/analysis throughput | Nhiều SAST threads làm runner quá tải |
| **Scanner RAM** | RSS, heap, OOM kills, GC pauses | CodeQL query fail/partial results |
| **Scanner disk** | Free space, I/O wait, temporary DB/cache | Extraction/scan lỗi hoặc rất chậm |
| **App CPU/threads** | CPU throttling, thread pool utilization | API p95 tăng |
| **App memory** | Heap/RSS, GC, restarts, OOM | Service trả `5xx` hoặc đổi pod |
| **DB** | Pool active/wait, query latency, locks | API treo khi đồng thời cao |
| **API gateway/WAF** | `429`, `503`, quotas, connection rejects | DAST không còn quan sát ứng dụng thật |
| **Authentication** | Session expiry, lockout, CSRF failures | Scanner lặp login hoặc chỉ thấy `401` |
| **Tenant quotas** | Requests/tenant, per-user quotas | Một actor test bị throttle làm sai coverage |
| **External dependencies** | Timeouts, backpressure, cost quotas | Hỏng dữ liệu/side effects ngoài staging |

**Giới hạn nhỏ nhất tại thời điểm thử** là ràng buộc thực tế. Một scanner chạy mượt không có nghĩa target mượt; một target khỏe không có nghĩa query process không bị OOM.

## 7. Đặt mục tiêu tối ưu: nhanh nhưng còn đúng và an toàn

Trước khi điều chỉnh, cần phát biểu một **mục tiêu và điều kiện biên** có thể đo:

> Hoàn tất bộ SAST/DAST bắt buộc trên release candidate trong khoảng thời gian CI cho phép, **không gây quá tải staging, không làm gián đoạn các actor khác, không mất route coverage hoặc bỏ query**, không vượt phạm vi/phê duyệt.

Các biến:

- **T_scan:** wall-clock duration từ job bắt đầu đến report/gate hoàn thành.
- **C:** số thao tác in-flight tối đa, có thể tách per-host, per-user hoặc per-run.
- **R:** request initiation rate giới hạn, không đồng nghĩa throughput.
- **L95/L99:** phân vị latency của requests đủ điều kiện.
- **E:** lỗi `429/5xx`, timeouts, connection resets, auth errors, scanner failures.
- **Q:** backlog của scanner và ứng dụng.
- **V:** tỷ lệ bao phủ routes, roles, endpoints, modules và queries theo plan.

### 7.1. Đừng tối ưu một biến mà bỏ các biến khác

Nếu `T_scan` giảm nhưng `V` giảm từ 100% endpoints bắt buộc xuống 70%, đây là **scan incomplete**. Nếu `T_scan` giảm nhưng staging bị restart hoặc 20% requests nhận `503`, đây là **không an toàn**. Nếu tài nguyên CPU luôn 100% nhưng thời gian không giảm, có thể đã quá điểm lợi ích cận biên.

## 8. Little's Law: một công thức giúp ước lượng chứ không phải bảo đảm

Với một hệ **ổn định** ở trạng thái trung bình, một dạng của **Little's Law**:

\[
N \approx \lambda \times W
\]

Trong đó:

- \(N\): số requests/tác vụ trung bình đang ở trong hệ.
- \(\lambda\): throughput hoàn tất trung bình (requests/giây) trong hệ ổn định.
- \(W\): thời gian trung bình một request tồn tại trong hệ (giây).

**Ví dụ hoàn toàn giả định:** muốn hoàn tất 4 requests/s với mean latency 0,5 s, số request trung bình trong hệ khoảng \(4\times0,5=2\). Đây **không có nghĩa “cấu hình 2 threads luôn đủ”**: scheduler overhead, tail latency, queue, pacing, auth và dependencies có thể làm số cần thiết khác. Little's Law **không cho biết server chịu tải tối đa**; nó mô tả quan hệ trung bình khi các giả định phù hợp.

### 8.1. Đừng thay mean latency bằng p95 rồi gọi đó là đẳng thức

P95 là số **phân vị**, còn \(W\) trong Little's Law là **giá trị trung bình**. Thay p95 vào công thức có thể được dùng như **ước lượng bảo thủ thô** để suy nghĩ về số request in-flight, nhưng không còn là Little's Law đúng nghĩa. Dùng metrics quan sát để chọn limit và xác minh tail latency, thay vì dựa duy nhất vào phép tính.

### 8.2. Luật này chưa kể tải nền

App có requests từ UI tests, health checks, người phát triển và các jobs khác. Nếu chỉ tính DAST scan requests mà không tính **background traffic**, giới hạn có thể bị đánh giá quá cao. Luôn dự trữ **headroom** cho vận hành bình thường và failure recovery.

## 9. Giả định tính toán: phân biệt số request in-flight và tốc độ phát

Một scanner có thể phát requests với giới hạn:

- `max_in_flight = 4`.
- `max_start_rate = 3 requests/s`.
- `burst_size = 2`.
- `per_route_cap = 1` cho các API thay state.

Những giới hạn này **bổ sung nhau**, không thay thế nhau. Với app đáp ứng nhanh, concurrency cap 4 **không** ngăn scanner phát 20 requests/s nếu không có pace limiter; với app đáp ứng chậm, rate limit 3 requests/s **không tự** ngăn số in-flight tăng nếu requests tích tụ.

### 9.1. Vì sao cần cả pacing và in-flight guard?

Rate limiter chặn tốc độ **bắt đầu** request; semaphore/concurrency guard chặn số request **đang chờ/được xử lý**. Kết hợp hai cơ chế giúp ứng xử trước cả app nhanh bất thường và app chậm/treo.

## 10. Chọn ngân sách theo môi trường thay vì theo scanner defaults

**Định nghĩa ngân sách DAST** trước khi chạy:

| Thành phần | Gợi ý thiết kế | Trách nhiệm |
|---|---|---|
| Target allowlist | Origins, paths, methods, authentication actors | App owner/AppSec |
| Max in-flight requests | Tổng ngân sách cho staging và phân bổ theo jobs | Platform/SRE |
| Max request rate | Host-wide/tenant-wide/route-specific RPS | Platform/SRE |
| Max total requests | Budget scan theo phiên/lần build | AppSec |
| Per-request timeout | Phù hợp API trong staging, có upper bound | Scanner maintainer |
| Max overall runtime | Timebox để ngăn retry vô hạn | CI owner |
| Session quota | Login attempts, cookie lifecycle, lockout allowance | IAM/App team |
| Stop conditions | `429` kéo dài, `5xx`, p95 threshold, DB pressure | App owner/SRE |
| Cleanup | Reset test data và audit | QA/AppSec |

**Không có số đồng thời mặc định an toàn cho mọi ứng dụng.** Một service đọc dữ liệu public có thể chịu tải khác API cập nhật trạng thái, tạo email, thanh toán hay cấp token. Với các endpoints có side effects, thường cần **serial execution** hoặc mock/fixture sandbox, ngay cả khi các endpoint khác có thể chạy song song.

## 11. Bảng giới hạn mẫu — chỉ để học cách lập ngân sách

Giả sử một staging cô lập với target được cấp quyền; nhóm **đặt trước** ngân sách thử nghiệm, không suy đó là capacity thực:

| Khu vực | Mức giả định ban đầu | Điều kiện áp dụng |
|---|---:|---|
| Tổng HTTP in-flight cho toàn staging | 4 | Mọi scan jobs chia sẻ một giới hạn |
| Request starts tới host | 3 RPS | Bao gồm cả spider/auth requests |
| Public GET endpoints | Tối đa 3 in-flight | Chỉ endpoint đã xác nhận không side effects |
| Authenticated read endpoints | Tối đa 2 in-flight | Session/actor test đúng |
| State-changing endpoints | Tối đa 1 in-flight | Có fixtures và cleanup |
| Login attempts | Tối đa 1 in-flight, rate rất thấp | Không gây lockout/brute force |
| Một DAST run | Tối đa 100 requests | Hết budget thì dừng có trạng thái |
| Phần đầu của pilot | 1 in-flight | Thu metrics baseline |

Các con số trên **là giả định cho bài tập**, không phải giá trị đã benchmark hay khuyến nghị chung cho ZAP/Burp. Trong môi trường thật, yêu cầu phê duyệt của app owner, observability và giới hạn hệ thống có thể chặt hơn.

### 11.1. Một phiên có “100 requests” vẫn có thể rủi ro

Nếu 100 requests là thao tác `POST /refund`, số lượng không nhỏ về mặt tác động. **Độ nguy hiểm của request** quan trọng hơn tổng lượng; kiểm thử chủ động trên API thay state cần test doubles hoặc staging sandbox với dữ liệu tổng hợp và explicit approval.

## 12. Nguồn năng lực ứng dụng: không đo bằng một điểm CPU duy nhất

Khi thử tải có kiểm soát, theo dõi ít nhất:

1. **HTTP status distribution:** `2xx/3xx/4xx/429/5xx`; phân biệt lỗi dự kiến của negative tests.
2. **Latency distribution:** p50, p95, p99 và timeout dưới cùng test fixture.
3. **App CPU & throttling:** cgroup quota, throttled time và số pod đang sẵn sàng.
4. **Memory/GC:** heap pressure, OOM kills, garbage-collection pauses.
5. **Connection pools:** app HTTP workers, JDBC/DB pool saturation và wait time.
6. **Database metrics:** lock contention, slow queries, transaction failures.
7. **Gateway/WAF/CDN:** rate limiting, circuit breaker, TLS handshake failures.
8. **Auth/CSRF:** test session expiry, login failure, lockout và tokens stale.
9. **Background jobs:** queue consumer/notifications/search indexing có bị ảnh hưởng không.
10. **SLO/SLA:** ngưỡng của staging đã thống nhất với owner.

**Một p95 ổn định nhưng `429` tăng** có thể nghĩa chỉ những requests được nhận còn nhanh, trong khi nhiều requests bị từ chối. **Một average latency nhỏ** cũng có thể che p99 rất cao. Cần xem distribution và error denominators.

## 13. Năng lực scanner: đo scanner job chứ không chỉ HTTP latency

| Dạng scanner | Tài nguyên quan trọng | Định nghĩa “quá tải” |
|---|---|---|
| Semgrep (SAST) | CPU, RAM, file enumeration, parsing/rules | OOM, worker crashes, skipped files/rules |
| CodeQL (SAST) | DB extraction time, RAM, query evaluation, disk | Query timeout/partial DB, long queues |
| SonarQube Scanner/Java (SAST) | Build bytecode, CPU/RAM, server analysis queue | Scanner upload OK nhưng server processing timeout/failed |
| ZAP proxy/passive | HTTP history storage, passive scan queue, CPU/RAM | Queue tăng mãi, report xuất trước khi quét xong |
| ZAP crawler/active (DAST) | HTTP requests, auth state, memory/queue | `429/503`, rate limit, session invalid, timeouts |
| Burp Suite (DAST) | Proxy listener, HTTP history, project RAM/disk, task settings | History backlog, tool saturation, target pressure |

Với SAST, **thêm CPU threads không nhất thiết tạo thêm HTTP requests tới ứng dụng**. Với DAST, **tăng scan workers có thể trực tiếp làm tăng requests và tác động đến hệ thống**, nhất là active scanning. Trong hệ thống hỗn hợp, lưu hai loại capacity metrics riêng.

## 14. Baseline: phải đo cùng một phạm vi trước khi tối ưu

Một baseline tốt không chỉ là “một lần quét ở concurrency 1”:

- **Same source SHA và scanner rule/pack revisions** nếu so SAST.
- **Same deployed artifact digest, gateway config, synthetic fixtures** nếu so DAST.
- **Same route list, methods, roles, auth state và crawl limits**.
- **Same time budget, network topology, runner/resources**, hoặc ghi sự khác biệt.
- **Same success criteria** cho các findings, scan health và coverage.
- **Cold/warm cache behavior** được ghi, không trộn vô thức.
- **Background traffic** có thể quan sát để nhận biết nhiễu.

Nếu một run quét 10 APIs và run khác quét 7 APIs, so tổng thời gian không chứng minh run 7 nhanh hơn theo nghĩa **tương đương**. Cần report **time per completed required unit**, coverage và error rate.

## 15. Thí nghiệm tăng tải có kiểm soát: 1 → 2 → 4, không nhảy vọt

Để chọn mức đồng thời, thực hiện **pilot có quyền, trên staging cô lập**, với script chỉ gọi các routes đã xác nhận an toàn hoặc test data có thể reset. Quy trình:

1. Xác minh target digest, account, route inventory, health checks, scope và baseline traffic.
2. Đặt **hard ceilings** không được vượt, ví dụ total request budget và global RPS do owner phê duyệt.
3. Bắt đầu ở **1 request in-flight** và một rate thấp, có thời gian quan sát đủ để phát hiện degradation.
4. Thu p50/p95/p99, successes, expected 4xx, `429`, `5xx`, timeout, queue, CPU/RAM, DB wait.
5. Chỉ khi **mọi guardrails đạt** mới thử 2 in-flight với cùng rate cap hoặc một rate cap đã được duyệt.
6. Tiếp tục lên 4 in-flight **chỉ khi ngân sách toàn môi trường cho phép** và cần để đạt mục tiêu.
7. Nếu thấy error/latency/resource pressure, dừng tăng, giảm về mức ổn định gần nhất hoặc dừng hẳn.
8. Lặp lại phép đo phù hợp để kiểm variance; không chọn cấu hình từ một lần chạy may mắn.

### 15.1. Ví dụ kết quả giả định, không phải benchmark thật

| Cấu hình | Throughput hoàn tất | p95 latency | HTTP `429/5xx` | Target resource | Kết luận giả định |
|---|---:|---:|---:|---|---|
| C=1, RPS cap=2 | 1.6/s | 310 ms | 0 | Headroom tốt | Baseline ổn |
| C=2, RPS cap=3 | 2.7/s | 360 ms | 0 | Headroom tốt | Ứng viên |
| C=4, RPS cap=5 | 4.1/s | 940 ms | 429 tăng | DB pool chờ | Không giữ mức này |
| C=2, RPS cap=3 (retest) | 2.6/s | 370 ms | 0 | Ổn định | Có thể chọn theo policy |

Tất cả số liệu ở đây **là ví dụ sư phạm**. Không tự suy “C=2, 3 RPS an toàn cho mọi API”. Quyết định chỉ có nghĩa khi dựa trên **môi trường được đo, route mix, thời điểm và ngưỡng đã được phê duyệt**.

### 15.2. Không sử dụng thí nghiệm như load testing production

Mục tiêu là tìm **mức concurrency đủ cho quét bảo mật trong staging**, không kiểm tra giới hạn chịu tải tối đa của production. Nếu phép thử khiến app chậm hoặc `429` liên tục, **không tăng tiếp để “tìm điểm gãy”**. Load/stress testing chuyên dụng cần kế hoạch, môi trường và phê duyệt khác.

## 16. Tăng concurrency mà không tăng RPS có tác dụng gì?

Giả sử cùng một giới hạn 2 requests/s:

- 1 request in-flight có thể để scanner bị rỗi nếu API latency > 0,5 s.
- 2 hoặc 3 in-flight có thể giúp duy trì tốc độ được cấp phép khi requests chậm.
- Nếu tăng lên 10 in-flight mà vẫn giữ 2 requests/s, **throughput không nhất thiết tăng**; nhưng số connections đang mở và memory vẫn có thể thay đổi.

Vì vậy nên thử tách hai trục:

1. **Giữ rate cố định**, thay in-flight cap để tìm mức đủ tránh idle.
2. **Giữ in-flight cap ổn định**, tăng rate nhỏ trong ngân sách được duyệt nếu ứng dụng có headroom.
3. Với mỗi bước, theo dõi **throughput thực, errors và latency**.

Đừng đổi cả `C`, `R`, số jobs, query pack và target build trong một thử nghiệm: nếu có regression sẽ không biết nguyên nhân.

## 17. Hiểu tail latency và sự thoái hóa khi tải tăng

Ở cùng mức RPS, p95/p99 tăng mạnh có thể báo hiệu:

- Worker threads/DB connection pool sắp cạn.
- Garbage collection hoặc memory pressure.
- Lock contention trong database.
- Sự cạnh tranh giữa nhiều tenants/services cùng host.
- External dependency throttling.
- Retry storms khiến tải thực **cao hơn** tải gốc.

**p99** đặc biệt có thể dao động lớn nếu số mẫu nhỏ. Không đưa ra kết luận định lượng cứng từ 10 requests rồi ghi “p99=500 ms”. Khi benchmark mẫu nhỏ, nêu rõ **sample size và uncertainty**, dùng nhiều runs/quan sát dài hơn theo budget thay vì tin một phân vị không ổn định.

### 17.1. Một latency histogram giúp hơn average

Ví dụ giả định: 95% requests trả trong 150 ms, 5% còn lại timeout 10 s. Average có thể trông hợp lý hơn rủi ro thật; p95/p99, timeout rate và số requests bị từ chối cho thấy trải nghiệm xấu. Khi chọn concurrency, điều kiện stop nên phản ánh **tail performance và availability**, không chỉ mean latency.

## 18. `429 Too Many Requests`: tín hiệu tuân thủ quota, không phải lời mời tăng workers

Một response `429` thường cho biết một layer từ chối request theo rate policy. Nếu có `Retry-After`, client cần diễn giải và **tuân thủ** trong phạm vi cho phép; giá trị có thể là **số giây hoặc HTTP-date**. Header có thể vắng; mỗi layer có thể dùng semantics khác.

### 18.1. Quy tắc xử lý

- **Giảm tốc hoặc tạm dừng**; không đổi IP, đổi account hoặc chia jobs để lách quota.
- Ghi rate thực và nguồn quota: gateway, app, IdP hay upstream dependency.
- Nếu retry được phép, tôn trọng `Retry-After`, tổng request budget và deadline.
- Với endpoint thay state, **không tự retry** nếu chưa rõ operation idempotent.
- Nếu `429` làm route coverage thiếu, đặt **INCOMPLETE/BLOCKED** thay vì coi response đó là bằng chứng endpoint không có lỗ hổng.
- Nếu `429` có vẻ là policy bình thường dành cho scanner identity, làm việc với owner để chọn test plan phù hợp, không bypass policy.

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Type: application/json

{"error":"rate_limited","requestId":"synthetic-req-12"}
```

Response trên **là minh họa**. Nó không bảo đảm sau 30 giây request sẽ được chấp nhận: quota toàn cục, token bucket, cluster state hoặc các clients khác có thể tiếp tục giới hạn.

## 19. `503`, timeout và connection reset: báo hiệu sức khỏe, không phải discovery

| Tín hiệu | Ý nghĩa có thể | Quy trình |
|---|---|---|
| `503 Service Unavailable` | Gateway/backend overload hoặc bảo trì | Check target health, dừng tăng concurrency |
| `502 Bad Gateway` | Upstream failed/timeouts | Xem proxy/ingress và app logs |
| `504 Gateway Timeout` | Upstream latency vượt ngưỡng | Check DB/worker/timeout chain |
| TCP reset/connection refusal | Connection limit, pod restart, network | Check infrastructure/target state |
| Client read timeout | App chậm, network, proxy hoặc client deadline quá ngắn | Đối chiếu metrics, không tự kết luận app lỗi bảo mật |
| Scanner process OOM | Scanner/runner hết RAM | Giảm scanner threads/ram usage; check query completeness |

**Không lập tức tăng request timeout** để report xanh. Nếu p99 tăng do app overload, nới timeout chỉ làm nhiều operations tồn tại lâu hơn và có thể **tăng concurrency thực/connection pressure**. Tùy nguyên nhân, cần giảm load hoặc sửa hệ thống, không che dấu dấu hiệu quá tải.

## 20. Cơ chế backpressure và retry có giới hạn

**Backpressure** nghĩa là scanner/client giảm hoặc dừng phát thêm việc khi hệ downstream không còn đủ năng lực. Một thiết kế thận trọng có:

- **Token bucket/leaky bucket** hoặc pace limiter để hạn chế request start rate.
- **Semaphore** để giới hạn requests in-flight.
- **Queue bounded** để ngăn hàng chờ tăng vô hạn.
- **Per-request deadline** và max overall wall-clock.
- **Exponential backoff với jitter** cho lỗi được phép retry.
- **Max retries** và **retry budget** tính trong request quota tổng.
- **Circuit breaker/stop condition** khi target health không bảo đảm.

```mermaid
flowchart LR
    A["Approved route candidates"] --> B["Bounded queue"]
    B --> C["Global token bucket / rate cap"]
    C --> D["Per-host / per-tenant concurrency guard"]
    D --> E["Per-request deadline"]
    E --> F["Authorized target"]
    F --> G{"Outcome"}
    G -- "2xx/expected 4xx" --> H["Evidence + progress"]
    G -- "429/5xx/timeout" --> I["Reduce / pause / abort by policy"]
    I --> J{"Budget và target health OK?"}
    J -- "Không" --> K["BLOCKED + explain missing coverage"]
    J -- "Có" --> C
```

### 20.1. Tránh retry storm

Nếu 4 workers cùng retry mỗi giây khi gateway trả `503`, số request có thể tăng đúng lúc server yếu nhất. Backoff **phải có jitter, max concurrency, shared budget** và không tạo nhiều retry chains cho cùng logical request. Với requests có side effects, cần **idempotency policy** hoặc không retry.

## 21. Pseudocode bộ điều khiển đồng thời an toàn

Mã sau **mô tả chính sách**, không phải script quét thực hoặc API của ZAP/Burp; nó cố ý không chứa request payload:

```python
# PSEUDOCODE — cần triển khai bằng scheduler đã được review.
budget = {
    "allowed_origins": {"https://staging.example.test"},
    "max_in_flight_global": 4,
    "max_request_starts_per_second": 3,
    "max_total_requests": 100,
    "max_runtime_seconds": 120,
    "max_retry_per_request": 1,
}

async def handle(approved_request):
    assert approved_request.origin in budget["allowed_origins"]
    assert approved_request.is_approved_for_this_run
    # Shared, atomic counters are required across ALL workers/runners.
    if not global_budget.can_start_more():
        return "BUDGET_EXHAUSTED"

    async with per_route_guard(approved_request.route):
        async with global_in_flight_semaphore():
            await global_rate_limiter.acquire()
            if target_health.is_unhealthy() or deadline.expired():
                return "BLOCKED_TARGET_HEALTH"
            response = await send_once_with_timeout(approved_request)

    if response.status_code == 429:
        global_rate_limiter.decrease()
        return "RATE_LIMITED_REVIEW_RETRY_POLICY"
    if response.status_code >= 500:
        circuit_breaker.open_if_threshold_exceeded()
        return "TARGET_ERROR_STOP_OR_REVIEW"
    return "CAPTURE_REDACTED_EVIDENCE"
```

**Không chạy trực tiếp**: `global_budget`, `per_route_guard` và các hàm khác là placeholders cần được triển khai bởi CI/test harness. Code cố ý **không tự retry** `POST/PUT/PATCH/DELETE`, tránh tạo side effects. Trong môi trường phân tán, semaphore/tokens phải có **shared coordinator hoặc lease**, không chỉ biến local trong mỗi process.

### 21.1. Vai trò của retries đối với coverage

Nếu request gặp `429`, một retry được phép **không làm biến thành “test đã cover endpoint”** cho tới khi nhận response đúng oracle và actor. Nếu hết budget, ghi **NOT_ASSESSED**. Không đếm mọi HTTP 2xx là kết quả kiểm thử có ý nghĩa nếu body thực là login page hoặc mock fallback.

## 22. Adaptive concurrency: tăng chậm, giảm nhanh, không săn điểm gãy

Một chiến lược thường dùng là **additive increase / multiplicative decrease (AIMD)** trong phạm vi ngân sách:

1. Khởi đầu với mức `C_min` đã được phê duyệt.
2. Sau một cửa sổ quan sát đủ mẫu, nếu **không có lỗi/quota/latency regression** và coverage vẫn đúng, tăng **một đơn vị**.
3. Khi thấy `429`, tail latency vượt guardrail hoặc target health kém, **giảm mạnh hoặc dừng**.
4. Không tăng lại cho tới khi điều kiện phục hồi được đáp ứng và owner cho phép.
5. Không vượt `C_global_hard_max` hoặc `RPS_cap` dù metrics trước đó tốt.

**Đây là chiến lược điều khiển minh họa, không phải một tùy chọn phổ quát của mọi scanner.** Với production hoặc endpoints nhạy cảm, **cố định mức thấp được duyệt** có thể tốt hơn adaptive testing.

### 22.1. Chọn cửa sổ đo sao cho không dao động

Nếu controller cập nhật concurrency sau mỗi request, nó có thể dao động liên tục do jitter của network. Dùng **measurement windows**, hysteresis và sample count hợp lý với ngân sách được cấp; không thử tăng vô hạn để tối đa throughput bất chấp p95.

## 23. Định nghĩa stop conditions trước khi chạy

Stop conditions nên được app owner/SRE duyệt và giám sát **trực tiếp**, không chỉ trên máy scanner:

| Tín hiệu | Loại hành động | Ý nghĩa |
|---|---|---|
| Host ngoài allowlist | **STOP ngay** | Vượt phạm vi kiểm thử |
| Request thay state chưa có authorization/cleanup | **STOP ngay** | Nguy cơ side effects |
| Service health check fail | **STOP/PAUSE** | Ưu tiên ổn định ứng dụng |
| DB pool saturation, pod restart/OOM | **STOP** | Hệ thống downstream chịu tác động |
| `429` hoặc `503` tăng bất thường | **PAUSE, giảm tải, review** | Quota hoặc availability |
| p95/p99 vượt threshold phê duyệt | **Giảm concurrency hoặc dừng** | Không đạt performance guardrail |
| Scan timebox/request budget hết | **STOP + INCOMPLETE report** | Không retry vô hạn |
| Session/auth expired hoặc lockout | **PAUSE/STOP** | Coverage sai và risk IAM |
| Scanner query fail/timeout/OOM | **STOP scan health check** | SAST report không đáng tin |
| Canary/critical API latency xấu | **STOP ngay** | Ảnh hưởng workload khác |

**Không tự gán một con số chung** như “p95 > 1 s luôn STOP” nếu chưa có baseline/SLO. Các ngưỡng là **policy theo môi trường**. Nếu không có observability để phát hiện stop conditions, không thực hiện thử nghiệm nâng mức đồng thời trên môi trường nhạy cảm.

## 24. Phân biệt lỗi dự kiến của negative test và lỗi do quá tải

Một bộ DAST/API tests có thể **cố ý** gửi input không hợp lệ để kiểm validation, khiến `400` hoặc `403` xuất hiện. Không tự tính tất cả 4xx là system error. Ngược lại:

- `429` có thể là **hệ thống rate-limiting** đang bảo vệ đúng và làm thiếu coverage.
- `401` trên protected route có thể do **session test hết hạn**, không phải security result mong đợi.
- `403` trên negative authorization test có thể là PASS, **nếu đúng actor/resource và oracle**.
- `500` bất thường là dấu hiệu lỗi app; không mặc định vulnerability.
- `404` trên path ngoài inventory có thể là kịch bản expected, nhưng nếu route bắt buộc thì là coverage gap.

Đo error rate theo **request class** (expected/invalid/negative control/overload) để không ra quyết định sai.

## 25. Rate limit theo host, theo route và theo actor

Một giới hạn duy nhất cho cả domain có thể chưa đủ:

| Tầng quota | Khi nào hữu ích | Rủi ro nếu bỏ qua |
|---|---|---|
| Host/global | Nhiều tools cùng dùng một staging target | Tổng jobs vượt gateway/app budget |
| Per API route | Route có DB query nặng hoặc state change | Một path nặng làm chậm cả hệ |
| Per user/account | Auth lockout/session restriction | Tài khoản test bị khóa/429 |
| Per tenant | Multi-tenant staging có quota tách biệt | Tác động test data/actor khác |
| Per authentication endpoint | Login/refresh/reset token rất nhạy cảm | Tạo lockout, spam email hoặc token churn |
| Per external dependency | API bên thứ ba có chi phí/quota | Gây side effects và vượt quyền |
| Per scanner type | Burp manual, ZAP crawler, ZAP active khác nhau | Bỏ quên background/crawler traffic |

**Global budget và per-entity limits phải cùng có hiệu lực**, không thể lách hạn host bằng cách chạy nhiều accounts hoặc IPs. Với authorization tests, mỗi actor còn phải có session/tokens riêng và testcase mapping đúng để tránh false positives.

## 26. Authentication và concurrency: nhiều request không luôn độc lập

DAST có thể cần login, refresh token, CSRF token và một chuỗi hành động có trạng thái. Gửi các request của **cùng một workflow** song song có thể làm hỏng chính điều kiện cần kiểm:

- Một session chỉ chấp nhận một thao tác cập nhật state tại một thời điểm.
- Refresh-token rotation làm các requests đồng thời dùng token cũ nhận `401`.
- CSRF token dùng một lần khiến replay song song thất bại.
- Login retries kích hoạt lockout.
- Các API `create → update → view → delete` có dependency theo thứ tự.

### 26.1. Dùng dependency-aware scheduling

Những tasks có thể độc lập (ví dụ `GET` các public static resources đã xác nhận an toàn) mới nên song song trong ngân sách; những bước phụ thuộc trạng thái phải chạy theo **DAG workflow** hoặc serial per session.

```mermaid
flowchart LR
    A["Login alice-blue"] --> B["Get token / session"]
    B --> C["Read own order A"]
    B --> D["Read own profile"]
    C --> E["Compare permitted response marker"]
    D --> E
    E --> F["Logout / cleanup"]
    G["Independent public GET checks"] --> H["Can run in parallel within global cap"]
```

Trong sơ đồ, đọc order và profile chỉ chạy song song nếu **session policy cho phép và workload được phê duyệt**. Login và logout vẫn phải được điều phối để không làm invalid session giữa các requests.

## 27. Multi-tenant và BOLA: thiếu tính độc lập làm sai security conclusion

Giả sử Alice thuộc `tenant-blue`, Carol thuộc `tenant-red`. Một bộ test BOLA cần:

1. Session test cho Alice và Carol riêng, không chia token/cookie.
2. Mỗi actor có fixture tổng hợp, ví dụ `SYNTHETIC_ORDER_A` và `SYNTHETIC_ORDER_C`.
3. Positive controls chạy thành công trước negative controls.
4. Test cross-tenant đọc dữ liệu không thuộc quyền theo chính sách cho phép; không dùng dữ liệu thật.
5. Nếu parallel, bảo đảm data fixtures **không bị thay đổi bởi test khác**.
6. Ghi source SHA/artifact digest và observed response/side effects.

Một response `403` do **rate limit/auth-expired** không nên được báo là “BOLA test PASS” nếu không chứng minh đó là quyết định **object authorization**. Nếu concurrency làm sai session hoặc fixture, bộ test cần được đánh dấu **INCONCLUSIVE**.

## 28. Độ bao phủ không được giảm khi tối ưu

Với DAST, cần xem **route/role/method/state coverage**, không chỉ URLs:

| Dimension | Ví dụ | Cách báo thiếu |
|---|---|---|
| Origin | `https://staging.example.test` | OUT_OF_SCOPE khi host khác |
| Route | `/api/orders/{id}` | NOT_ASSESSED nếu chưa gọi |
| Method | `GET`, `POST` | Không suy GET phủ POST |
| Actor | anonymous/Alice/Carol/admin | Không suy một token phủ mọi role |
| Session state | logged out/logged in/expired | Auth preflight FAILED nếu không đúng |
| Response class | `200` JSON/`401`/`302` login | Không coi redirect là API response |
| Business state | draft/paid/archived | State chưa thử là gap |
| Scan stage | passive/crawl/active/manual | Không giả định các stage tương đương |

**Với SAST**, coverage cần **source files/languages/modules/rules/query packs**. Tăng parallelism mà scanner bỏ một package, timeout query hoặc cắt logs là **không đạt**. So số findings hai runs mà không so **coverage và ruleset** có thể đưa tới kết luận sai.

## 29. Semgrep: điều chỉnh jobs trên máy phân tích mã

Semgrep dùng các rules để phân tích cấu trúc mã và có những chế độ taint/semantic tùy sản phẩm/phiên bản. Một số bản CLI cho phép giới hạn số **jobs/parallel workers**, ví dụ:

```bash
# Ví dụ học tập; cấu hình rules và phiên bản Semgrep phải được pin.
# Chạy trong project do nhóm sở hữu, không phải lệnh đã được thực thi.
semgrep scan \
  --config ./security-rules \
  --jobs 2 \
  --json \
  --output semgrep-results.json
```

**Phải kiểm cú pháp options với Semgrep CLI version đang dùng**. `--jobs 2` điều chỉnh đồng thời phân tích trên runner theo hành vi phiên bản, **không giới hạn HTTP request rates tới ứng dụng**, bởi SAST Semgrep không cần phát requests tới staging để tìm patterns.

### 29.1. Tránh tăng workers khi runner thiếu RAM

Khi mỗi worker xử lý parsing/rules, mức dùng RAM có thể tăng; một số workloads có file/rule nặng, bất cân bằng giữa workers. Đánh giá:

- Run đầy đủ source inventory và ruleset.
- CPU throttling và peak RSS/memory.
- Per-file/per-rule timeout, skipped/unsupported files.
- Exit status, JSON report validity và số results sau dedup.
- Thời gian wall-clock ở `jobs=1,2,4` trong runner được phê duyệt.

**Mục tiêu:** chọn số workers đủ giảm thời gian mà **không mất files/rules hoặc bị timeout**, giữ headroom cho build và scanner khác. Nếu 4 workers tạo OOM làm JSON rỗng, không được gọi là "0 vulnerabilities".

### 29.2. Semgrep rulepack và baseline phải cố định khi so hiệu năng

Nếu giữa hai runs có rules mới, cấu hình include/exclude khác hoặc Semgrep engine được nâng phiên bản, runtime/finding count thay đổi không chỉ do jobs. Ghi `config revision`, full source SHA, CLI version và scan status; so trên cùng workload trước.

## 30. CodeQL: query threads, RAM và database extraction

CodeQL có các giai đoạn **database creation/extraction** và **query evaluation/analysis** với profile tài nguyên khác nhau. Với một database/query suite đã được tạo hợp lệ, ví dụ:

```bash
# Minh họa; cần tạo database và pin CodeQL CLI/query suite trước.
codeql database analyze ./codeql-db \
  ./queries/security.qls \
  --threads=2 \
  --ram=4096 \
  --format=sarif-latest \
  --output=codeql-results.sarif
```

Các options như `--threads` và `--ram` là **ngân sách cho analysis** theo CLI version; phải xem documentation/version đã pin. `--ram=4096` trong ví dụ được dùng như một limit RAM tính theo MB theo cú pháp CLI tương ứng, không có nghĩa toàn bộ container chỉ sử dụng chính xác 4 GiB trong mọi trường hợp. Không copy cấu hình vào node chỉ có ít RAM mà không xét extraction/build và processes khác.

### 30.1. Tăng threads không chữa thiếu bytecode/build context

Nếu CodeQL database thiếu module Java hoặc extraction fail, tăng query threads không làm scan đầy đủ. Phải xác minh **DB creation success, language, build commands/module inventory**, rồi mới benchmark query evaluation. Không so một full database run 20 phút với một partial DB run 5 phút như tối ưu tương đương.

### 30.2. Query cost và memory pressure

Một số dataflow queries dùng nhiều memory/CPU; tăng song song có thể làm **GC/OS paging/heap pressure** tăng và timeout. Hãy kiểm query-level timings, failed queries, SARIF validity, build/extraction logs và runner resources. Có thể **giới hạn CodeQL jobs đồng thời** thay vì mỗi job tăng threads.

## 31. SonarQube/Java: build parallelism khác scanner upload và server queue

Trong dự án Maven/Gradle, đừng nhầm:

| Cấu hình | Tác động | Không phải |
|---|---|---|
| Maven `-T` | Parallelize Maven reactor builds trong phạm vi hỗ trợ | HTTP DAST rate limit |
| Gradle `--max-workers` | Giới hạn Gradle workers/tasks | SonarQube server Compute Engine threads |
| SonarScanner analysis | Đọc build/source metadata và gửi report | Web vulnerability active scanner |
| SonarQube Server Compute Engine | Xử lý báo cáo và tính metrics/gate | Worker cấp cho CodeQL |
| CI job concurrency | Số pipeline jobs chạy đồng thời | Bảo đảm query coverage |

Một job Maven build thành công và SonarScanner upload xong không đồng nghĩa server **đã xử lý analysis hoặc Quality Gate PASS**. Nếu nhiều project jobs cùng upload tới server, **server compute queue** có thể tăng, làm thời gian hoàn tất dài; tăng Maven threads không giải quyết hàng chờ Compute Engine.

### 31.1. Chuỗi tối ưu hợp lý

1. Build Java với mức parallelism an toàn đã được kiểm.
2. Xác nhận compiled bytecode, tests và JaCoCo XML tồn tại/cùng source SHA.
3. Run scanner với đủ build metadata, không exclude modules để tăng tốc.
4. Quan sát server Compute Engine latency/queue và job completion.
5. Lấy gate của **đúng analysis ID**, không dùng trạng thái cũ từ dashboard.

Nếu server đang backlog, giảm **fan-out SonarQube projects** ở CI hoặc dùng queue/lịch phù hợp; không coi số analysis pending là kết quả bảo mật.

## 32. OWASP ZAP: passive queue khác HTTP request concurrency

Với **ZAP**, phải phân biệt:

| Thành phần | Có tự phát HTTP request tới target? | Điều khiển cần xét |
|---|---|---|
| Proxy observation | Browser/API client phát request bình thường | Client traffic rate và scope |
| Passive scan rules | Phân tích messages đã ghi, không cần payload riêng | Passive queue CPU/throughput và completion |
| Traditional/AJAX Spider | Có thể tự khám phá và gửi nhiều HTTP requests | Request/host rate, depth, duration, URL exclusions |
| Active Scan | Có thể gửi thử nghiệm/payload đến target | Threads per host, strength/threshold, rate, stop conditions |
| ZAP Baseline | Thường có bước spider/crawl tạo requests, sau đó passive analysis | Crawl budget và passive queue drain |
| API automation test | Test runner có thể phát requests qua ZAP | Client-level RPS và in-flight budget |

**Không khẳng định ZAP passive scan “không có tải”**: nó tiêu thụ CPU/RAM ở scanner; nếu đi cùng spider thì crawler tạo HTTP traffic. Ngược lại, tăng số threads xử lý passive queue không nhất thiết làm tăng HTTP requests; cần phân biệt nguồn traffic.

### 32.1. Cấu hình ZAP tùy phiên bản và add-ons

Các tùy chọn về **threads, scan policy, max duration, requests per host hoặc delay** có thể đặt tại GUI, API hay Automation Framework tùy ZAP version/add-ons. Khi thực hiện:

1. Xác nhận **phương thức và đơn vị** của option trên bản đang chạy.
2. Đối chiếu **target-wide budget** từ AppSec/SRE với settings.
3. Kiểm request thực trong History/telemetry, không chỉ giá trị UI.
4. Nếu nhiều ZAP jobs cùng target, dùng global coordinator bên ngoài.
5. Ghi ruleset/policy revision, timebox, auth state và queue status.

Không tự bịa flag `--concurrency=N` nếu script không hỗ trợ; **wrapper scripts và Automation Framework có cú pháp riêng**. Hãy lấy cấu hình mẫu do **đúng version** cung cấp và kiểm chứng trong lab.

## 33. ZAP Baseline: quét thụ động nhưng spider vẫn phát requests

Ví dụ Baseline giới hạn **thời gian spider** (không phải giới hạn threads trực tiếp):

```bash
# CHỈ minh họa; không chạy với host ngoài quyền.
docker run --rm \
  -v "$PWD:/zap/wrk/:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-baseline.py \
  -t https://staging.example.test \
  -m 2 \
  -r baseline.html \
  -J baseline.json
```

Điểm cần hiểu:

- `-m 2` trong cách dùng Baseline phổ biến giới hạn **thời gian spider bằng phút**, **không bảo đảm số URLs** hoặc RPS an toàn.
- `stable` là tag ví dụ; pipeline có thể tái hiện nên **pin container image digest/release**.
- Browser/spider requests vẫn có thể thay state nếu target thiết kế GET không an toàn.
- Baseline **không thay active DAST và business-logic tests**.
- Kết quả chỉ hợp lệ nếu có report đúng schema, passive queue hoàn tất, target/auth coverage đủ và scanner không fail.

### 33.1. Đừng “tăng đồng thời” bằng cách khởi chạy nhiều Baseline jobs

Chạy 4 Baseline containers song song với mỗi container spider riêng **có thể tăng gấp nhiều lần tải tới một host**, đồng thời tạo trùng traffic/cảnh báo. Nếu cần chia coverage, phân chia **routes hoặc environments không trùng**, cùng áp dụng global RPS/in-flight limit và ghi scan provenance.

## 34. Burp Suite: proxy history, manual testing và automated scanning

**Burp Proxy** ghi traffic từ browser test; số tab hoặc windows người dùng mở có thể tăng HTTP concurrency. **Repeater** có thể gửi lại requests thủ công; **Intruder/Scanner** tùy edition/license có thể phát nhiều requests. Đừng nhầm concurrency của UI/proxy capture với active testing capacity.

### 34.1. Thực hành an toàn khi chỉnh Burp concurrency

- Chỉ dùng **authorized test project/browser**; scope, account và fixture rõ.
- Xem scanner tool/edition phiên bản có controls về request concurrency/throttle **theo tài liệu phù hợp**.
- Đặt **global rate budget** chung nếu Burp chạy đồng thời ZAP hoặc API tests.
- Với manual Repeater, tránh resend song song POST/DELETE có side effects.
- Ghi request/response evidence, target status, session context và công cụ đã dùng.
- Nếu Burp chạy trên laptop nhỏ, HTTP history/project size có thể tốn RAM/disk; giảm traffic và dọn session theo policy.

**Không dùng Burp Community như thể có cùng Scanner automation với Burp Professional hoặc DAST service**. Phạm vi và tính năng có thể khác theo edition, nên các giới hạn thực phải được đối chiếu với sản phẩm đang vận hành.

## 35. Điều phối Semgrep, CodeQL, ZAP và Burp theo đúng loại tài nguyên

| Workload | Tài nguyên chính | Cách giới hạn |
|---|---|---|
| Semgrep PR quick scan | Runner CPU/RAM | Semgrep jobs và CI runner limits |
| CodeQL Java dataflow | CPU/RAM/database disk | Query threads/RAM, số CodeQL jobs |
| SonarQube scanner & server | Build/analysis CPU, server queue | Build workers + server queue/fan-out |
| ZAP passive | Scanner CPU/queue, logged traffic | Passive completion + input traffic |
| ZAP active/spider | Target HTTP/DB/auth + scanner | Per-host/global RPS/in-flight, timebox |
| Burp manual proxy | Browser/manual actions + scanner history | Session/scoped manual pacing |
| API security regression | App/DB, test fixtures | Per-actor/route concurrency, global limit |

**Không nên cho mọi scanner dùng chung một con số `threads=4`**; con số đó có semantics khác nhau. Một run có thể tối ưu SAST bằng CPU parallelism trên runner mới, trong khi DAST bị giới hạn ở 1–2 requests in-flight theo staging policy.

### 35.1. Tối ưu theo critical path

Giả sử tổng pipeline:

```text
Compile/Test (8m) ──┐
Semgrep (2m) ───────┤
CodeQL (10m) ───────┘ → Build release candidate (3m) → DAST staging (6m)
```

Nếu các jobs đầu chạy song song trên runners **độc lập đủ tài nguyên**, critical path trước build candidate có thể là **10 phút**, không phải 8+2+10 = 20 phút. Nhưng nếu cùng một runner bị contention, thời gian của cả ba có thể dài hơn. Không vội nâng request concurrency của DAST để cải thiện một bottleneck thực nằm ở CodeQL/compile.

## 36. Đặt giới hạn toàn cục khi nhiều CI jobs cùng đụng staging

Giả sử một môi trường staging được phép tối đa **4 in-flight requests DAST** theo thử nghiệm đã duyệt:

- ZAP job A xin 2 slots.
- API test job B xin 1 slot.
- Burp manual lab xin 1 slot.
- ZAP job C đến sau phải **chờ lease**, không tự nhận 2 slots nữa.

**Một biến môi trường `MAX_IN_FLIGHT=4` đặt riêng ở từng job không tạo global cap.** Cần một coordinator có atomic counters/leases hoặc scheduler xếp hàng jobs để bảo đảm **tổng** không vượt quota.

### 36.1. Tài nguyên cần khóa theo target identity

Một lease key có thể dựa trên **staging environment + origin/API gateway + tenant quota class**; nếu hai DNS names cùng trỏ một gateway/DB, khóa theo hostname đơn thuần có thể không bảo vệ shared bottleneck. Ngược lại, gộp các staging clusters hoàn toàn độc lập vào một khóa sẽ làm chậm không cần thiết.

### 36.2. Khi coordinator lỗi

Quy tắc an toàn: **không có lease thì không phát thêm HTTP requests** đối với scan bắt buộc dùng shared budget. Không fallback thành “mỗi job tự quét tối đa 4” vì sẽ phá global cap. Trạng thái nên là **BLOCKED/RETRY_LATER** theo CI policy, không tự chuyển sang PASS.

## 37. Scheduling cho nhiều scans: tránh cùng lúc cao điểm

Để giảm contention trên staging và CI:

1. Dùng **per-target scan lock** cho jobs DAST nặng khi cần.
2. Chia các nhóm tests theo API boundary/tenant với tổng quota chung.
3. Lên lịch full DAST vào thời gian staging ít có các tests khác.
4. Giữ PR SAST nhanh trên runner riêng; full scan có thể chạy ở pre-merge/nightly/release theo risk policy.
5. Tránh nhiều branches deploy liên tục lên **một shared staging target** trong khi DAST đang chạy.
6. Gắn scan với immutable artifact digest và deployment lease, không để ứng dụng đổi version giữa run.
7. Nếu dừng do health, có quy trình cleanup và reschedule rõ ràng.

**Không chuyển bảo mật quan trọng ra ngoài release gate chỉ để giảm thời gian** nếu policy yêu cầu kiểm trước triển khai. Cần phân biệt scan tiers theo risk, bảo đảm có coverage bắt buộc cho từng release.

## 38. Một ma trận cấu hình theo mức độ nhạy cảm

| Loại endpoint | Chiến lược mặc định | Mức đồng thời |
|---|---|---|
| Static assets công khai, đã versioned | Passive/header checks, GET bounded | Có thể song song trong host budget |
| Public GET API không side effects | Bounded crawler/API tests | Tăng chậm nếu telemetry ổn |
| Authenticated read API | Per-user session, protected fixtures | Cap theo session/tenant |
| Login/password reset | Manual/controlled tests, tránh lockout | Rất thấp; serial khi cần |
| Create/update/delete | Synthetic fixtures + idempotency/cleanup | Serial hoặc DAG-aware |
| Payment/notification/external API | Mock/sandbox, no production effect | Tối thiểu và pre-approved |
| Resource-intensive export/search | Dedicated capacity/DB safeguards | Giới hạn theo p95/DB pool |
| Admin/API privileged operations | Role-specific approved tests | Không dùng auto discovery bừa |

Mục tiêu không phải tạo một rate cho mọi route. **Có thể cho phép 4 concurrent public GETs trong lab nhưng chỉ một operation reset password được kiểm soát**, ngay trong cùng scan.

## 39. CI/CD gate phải biết scanner hoàn thành thật hay chỉ kết thúc process

Một **security gate** đáng tin phải tách:

| Kết quả | Ý nghĩa | Quyết định |
|---|---|---|
| **Scan completed + all coverage satisfied + no blocking risk** | Kết quả hợp lệ trong phạm vi policy | PASS stage |
| **Scan completed + blocking finding** | Đầy đủ bằng chứng, vi phạm điều kiện | FAIL stage |
| **Rate limit/target health stop** | Chưa đánh giá hết phạm vi DAST bắt buộc | BLOCKED / INCOMPLETE |
| **Scanner OOM/query errors** | SAST không thực thi hết rules/queries | BLOCKED |
| **Auth preflight failed** | Không quan sát authenticated behavior | NOT_ASSESSED |
| **Report missing/malformed** | Không đủ bằng chứng kết quả | BLOCKED |
| **Server-side analysis pending** | Server còn xử lý, quality gate chưa biết | PENDING / BLOCKED khi timeout |
| **Risk cần AppSec xác minh** | Alert chưa đủ dữ kiện quyết định | NEEDS_REVIEW với owner/SLA |

**Không nên tự bỏ qua scanner error vì job đã timeout**. `0 findings` trong report rỗng, query failed, hoặc HTTP `429` trên mọi route không phải là "không có lỗ hổng".

## 40. Sơ đồ điều phối concurrency và scan health cho CI

```mermaid
flowchart TD
    A["Immutable source SHA + release artifact"] --> B["SAST runner quotas: CPU/RAM"]
    A --> C["Deploy approved staging digest"]
    B --> D["Semgrep / CodeQL / SonarQube analysis"]
    C --> E["Acquire global DAST quota lease"]
    E --> F["ZAP/Burp/API test bounded HTTP traffic"]
    F --> G{"Target health và scan budget OK?"}
    G -- "Không" --> X["Pause/Stop; BLOCKED + missing coverage"]
    G -- "Có" --> H["Finish required routes/roles and queue"]
    D --> I{"SAST complete, files/queries covered?"}
    I -- "Không" --> X
    I -- "Có" --> J["SAST report + metadata"]
    H --> K["DAST evidence + coverage + metrics"]
    J --> L["Security policy evaluator"]
    K --> L
    L --> M{"Blocking issue hay missing evidence?"}
    M -- "Blocking issue" --> N["FAIL with remediation owner"]
    M -- "Missing evidence" --> X
    M -- "Không" --> O["PASS stage; retain audit/provenance"]
```

Để tránh lỗi giao dịch, coordinator **release lease** khi job kết thúc/dừng theo chính sách và có **TTL/heartbeat** cho các jobs bị kill. Tuy nhiên TTL không nên tự làm mất khóa nếu scanner vẫn đang phát requests; cần cơ chế dừng traffic hoặc quarantine runner khi lease hết hạn.

## 41. Manifest cấu hình concurrency để tái hiện một run

Một tài liệu cấu hình **nội bộ** nên có:

```yaml
# CONCEPTUAL POLICY RECORD, không phải schema native của Semgrep/ZAP/CodeQL.
policy_id: devsecops-staging-scan-budget-v3
target:
  origin: https://staging.example.test
  artifact_digest: sha256:<SYNTHETIC_ARTIFACT_DIGEST>
  environment: isolated-staging
  approved_route_inventory: synthetic-orders-v2
limits:
  global_http_in_flight: 4
  global_request_starts_per_second: 3
  per_session_in_flight: 2
  state_changing_route_in_flight: 1
  max_requests_per_run: 100
  overall_runtime_seconds: 120
  max_retries_per_request: 1
  require_shared_lease: true
scanner_workers:
  semgrep_jobs: 2
  codeql_threads: 2
  codeql_ram_mb: 4096
  dast_job_fanout: 1
stop_conditions:
  - out_of_scope_request
  - target_health_failure
  - unexpected_overload_response
  - db_pool_saturation
  - scanner_oom_or_query_failure
quality:
  require_static_modules_covered: true
  require_authenticated_route_controls: true
  require_passive_queue_drained: true
  require_report_integrity: true
  fail_closed_on_incomplete: true
owner: appsec-platform
review_after: "next scanner or deployment architecture change"
```

**Toàn bộ số đo và thresholds trên là giá trị giả định để minh họa**, không phải tuning đã được xác minh. Một tổ chức nên điền bằng baseline đo và chính sách phê duyệt; không upload file này rồi cho rằng ZAP/Burp tự áp global cap. Các giá trị như `require_shared_lease` cần được **CI coordinator** triển khai thật.

### 41.1. Tách cấu hình khỏi telemetry

**Configured cap = 4** không chứng minh **actual max in-flight ≤ 4** khi có các clients ngoài scheduler. Manifest phải được đối chiếu với metrics thực: số requests phát và nhận, in-flight gauge, rate, background load, queue và errors.

## 42. Scan run manifest: cấu hình nào đã được dùng và có đầy đủ không?

```json
{
  "scanRunId": "scan-staging-1042",
  "policyRevision": "devsecops-staging-scan-budget-v3",
  "sourceSha": "<FULL_SOURCE_SHA>",
  "artifactDigest": "sha256:<SYNTHETIC_ARTIFACT_DIGEST>",
  "tools": {
    "semgrep": {"version": "<PINNED>", "jobs": 2, "status": "completed"},
    "codeql": {"version": "<PINNED>", "threads": 2, "status": "completed"},
    "zap": {"version": "<PINNED>", "mode": "authorized-staging", "status": "completed"}
  },
  "capacity": {
    "configuredMaxHttpInFlight": 4,
    "observedMaxHttpInFlight": 3,
    "configuredStartRateRps": 3,
    "observedStartRateRps": 2.7,
    "httpTimeouts": 0,
    "http429Count": 0,
    "http5xxCount": 0
  },
  "coverage": {
    "requiredRoutes": 12,
    "verifiedRoutes": 12,
    "authRoles": ["alice-blue", "carol-red"],
    "staticModulesRequired": ["orders-api"],
    "staticModulesAnalyzed": ["orders-api"]
  },
  "reports": {
    "semgrepHash": "<REPORT_SHA256>",
    "codeqlSarifHash": "<REPORT_SHA256>",
    "zapReportHash": "<REPORT_SHA256>"
  },
  "releaseGate": "PENDING_APPSEC_REVIEW"
}
```

**JSON minh họa, không phải kết quả quét thật**. Trường `observedMaxHttpInFlight` cần có nguồn đo đủ tin cậy; nếu chỉ được ước lượng từ một process, ghi rõ **measurement scope/uncertainty**. Dữ liệu có thể thiếu những requests từ browser, load balancer hoặc jobs chạy ngoài coordinator.

### 42.1. Không đặt status completed nếu còn query hoặc queue pending

CodeQL/SonarQube có thể có analysis stage bất đồng bộ; ZAP có passive queue; CI upload report chưa chắc đã hoàn thành. Mỗi tool cần **health status riêng** trước khi policy evaluator dùng reports. Nếu thiếu source SHA hoặc artifact digest, không tự liên kết SAST và DAST thành cùng một release candidate.

## 43. Cách đo throughput mà không tạo ảo giác nhanh hơn

Một phép so sánh hợp lệ nên dùng **cùng tập công việc**:

| Chỉ số | Cách đo | Sai lầm cần tránh |
|---|---|---|
| Wall-clock scan duration | Đầu job tới report valid/queue drained | Chỉ đo thời gian process scanner |
| Completed required requests | Requests qua đúng auth/response oracle | Đếm `401/302` như thành công |
| Unique route/role/method coverage | Inventory vs observed outcomes | Đếm URL duplicate là coverage mới |
| SAST analyzed files/modules | Inventory theo source SHA | Dùng tổng lines in repo |
| Query/rule completeness | Succeeded/failed/skipped counts | Coi SARIF rỗng khi query timeout là clean |
| Effective throughput | Valid useful completions / duration | Đếm retries như tests hữu ích mới |
| p95/p99 | Response timings từ đủ sample size | Dùng p99 từ 5 samples |
| Scanner resource efficiency | CPU-seconds/RAM peak theo run | Chỉ xem %CPU một lúc |
| Target impact | Health/DB/other actors' SLO | Chỉ xem scanner logs |

### 43.1. Đừng dùng số findings làm một throughput metric

Một scan trả **nhiều alerts** không nhất thiết tốt hơn scan trả ít alerts; có thể có duplicate, false positives hoặc thay đổi rules. Việc điều chỉnh concurrency chủ yếu nhắm **thời gian, resource usage và coverage completeness**, không phải tối đa hóa số alerts.

## 44. Risk khi chạy nhiều scanner: tài nguyên và tác động tổng hợp

Một pipeline có thể chạy:

- Semgrep trên PR: CPU-heavy trong thời gian ngắn.
- CodeQL dataflow: RAM/CPU-heavy.
- Maven build: CPU/disk-heavy, có thể dùng network để tải dependencies.
- ZAP crawler: tăng request load vào staging.
- ZAP passive: xử lý queue trên runner.
- API authz tests: có session state và fixtures riêng.

### 44.1. Chọn topology tránh resource contention

| Topology | Lợi ích | Rủi ro |
|---|---|---|
| Tất cả tools trên một runner | Dễ setup, ít hạ tầng | CPU/RAM/disk contention, scan OOM |
| SAST trên runners độc lập | Giảm cạnh tranh query/build | Quản trị quota/chi phí cần rõ |
| DAST trên runner gần staging | Độ trễ network ổn định hơn | Có thể ảnh hưởng cùng cluster nếu không cách ly |
| Nhiều DAST jobs chung target | Parallel coverage tiềm năng | Chia sẻ DB/rate limit và auth lockouts |
| Staging riêng mỗi branch | Cô lập runtime state | Tốn tài nguyên, cần xác minh digest/network |

**Giải pháp không luôn là tăng machines**. Với scanner nặng, giảm fan-out, pin query suites, tăng RAM có kiểm chứng hoặc tách runners có thể hiệu quả hơn tăng threads. Với DAST, thêm workers **không thay thế quota của ứng dụng**.

## 45. Quy trình xử lý khi tối ưu làm xuất hiện false negatives

Một dấu hiệu: run nhanh hơn rất nhiều nhưng findings biến mất. Trước khi đánh dấu “đã sửa”:

1. **So source SHA/artifact digest** giữa hai runs.
2. So scanner/query pack/ruleset versions và profile settings.
3. So scope: modules, files, URL/method/actor/state.
4. Xem skipped files, failed queries, timeouts, passive queue và HTTP errors.
5. Với DAST, xác nhận **test session còn hiệu lực**, không chỉ nhận login page.
6. Với SAST, xác minh bytecode/DB extraction đầy đủ và report hash hợp lệ.
7. Nếu scan incomplete, phân loại **NOT_ASSESSED/BLOCKED**, không “FALSE_POSITIVE” hoặc “FIXED”.
8. Lặp lại run với concurrency thấp, cùng workload, để phân biệt tác động cấu hình.

### 45.1. Ví dụ “thời gian giảm 60%” nhưng sai

Ở concurrency cao, crawler kết thúc sau 2 phút nhưng 40% requests nhận `429`, chỉ 60% authenticated routes được phân tích. Report có ít alerts hơn; đó là **coverage regression**, không phải giảm vulnerabilities. Con số thời gian chỉ có nghĩa khi đi cùng tỷ lệ **valid completed checks**.

## 46. Thực hành A: lựa chọn cấu hình từ bảng đo

**Cho dữ liệu giả định trên staging được cấp phép:**

| Run | Global in-flight | RPS cap | p95 (ms) | 429/5xx | DB pool wait | Verified coverage |
|---|---:|---:|---:|---:|---|---:|
| A | 1 | 2 | 320 | 0/0 | Thấp | 12/12 |
| B | 2 | 3 | 370 | 0/0 | Thấp | 12/12 |
| C | 4 | 5 | 1150 | 8/3 | Cao | 9/12 |
| D | 2 | 3 | 390 | 0/0 | Thấp | 12/12 |

**Yêu cầu:**

1. Run nào không đủ bằng chứng để PASS? Vì sao?
2. Trong dữ liệu đã cho, mức nào có vẻ là **ứng viên** để cấu hình thử tiếp?
3. Những metrics nào còn thiếu để phê duyệt production/staging policy thật?
4. Nếu C hoàn thành nhanh nhất nhưng 9/12 routes được xác minh, có nên chọn không?
5. Nếu Semgrep `jobs=4` làm CodeQL OOM trên cùng runner, điều chỉnh tầng nào?
6. Nếu `429` chỉ xảy ra trên login, nên thay global limit hay per-route/per-account policy?

### 46.1. Gợi ý đáp án

- **Run C không đạt** vì 429/5xx, DB wait cao và coverage thiếu; không chọn dù thời gian ngắn.
- **B/D là ứng viên** trong thí nghiệm, nhưng phải xem ngưỡng của app owner, uncertainty, scanner completeness và tải nền.
- Cần **sample size, timestamps, target health/CPU/DB metrics, total budget, source/artifact identity, retries, scan tool version** và SLO được duyệt.
- Semgrep/CodeQL trên cùng runner tranh CPU/RAM thì giảm **SAST concurrency hoặc tách runners**, không chỉnh HTTP DAST rate để sửa OOM.
- Với login, giảm **per-auth endpoint/account rate**, tránh lockout; tổng quota vẫn phải được giữ.

## 47. Thực hành B: thiết kế scan budget cho hai jobs cùng target

**Bối cảnh giả định:** ZAP có nhiệm vụ kiểm response headers trên `orders-api`, API test runner kiểm cross-tenant authorization trên `billing-api`. Cả hai đi qua **cùng gateway**, DB cluster và staging ingress.

### 47.1. Nhiệm vụ

Tạo policy có:

- Global max in-flight và global RPS, được owner phê duyệt.
- Per-job slots và cách đăng ký **lease**.
- Per-account/tenant limits; login/refresh serial khi cần.
- Danh sách endpoint cấm crawler và state-changing calls cần mock.
- Health guardrails, request/time budget, backoff/stop.
- Coverage inventory của cả `orders-api` và `billing-api`.
- Scan manifest có actor, source SHA, artifact digest và queue status.

### 47.2. Hướng thiết kế

**Không cấp 4 slots cho mỗi job nếu global chỉ 4**. Một cấu hình phân bổ 2 slots cho ZAP và 2 slots cho API runner có thể hợp lệ **chỉ khi** các constraints theo route, session, RPS và health cùng thỏa. Nếu một job kết thúc, slots được trả lại an toàn; job mới chỉ bắt đầu sau khi coordinator xác nhận lease. Nếu coordinator không hoạt động, fail closed, không tự vượt quota.

## 48. Gherkin: nghiệm thu điều chỉnh mức đồng thời có trách nhiệm

```gherkin
Feature: Điều chỉnh concurrency của SAST/DAST theo năng lực đã phê duyệt

  Scenario: RPS limit và in-flight limit không được nhầm
    Given một scanner có global in-flight limit là 4
    And global request start rate là 3 requests per second
    When scanner điều phối các requests đã được phê duyệt
    Then số requests in-flight không được vượt limit đã cấu hình
    And tốc độ phát requests được kiểm riêng theo time window

  Scenario: Hai DAST jobs dùng chung quota của một staging
    Given staging có global in-flight budget là 4
    And ZAP job A đang giữ 3 slots
    When API test job B xin 2 slots
    Then job B không được nhận nhiều hơn slots còn trống
    And nếu không có lease hợp lệ job B phải chờ hoặc ghi BLOCKED

  Scenario: Rate limiting khiến kết quả DAST incomplete
    Given authenticated order API là required route
    And request tới API nhận 429 do rate limit
    When run kết thúc mà chưa có response hợp lệ của đúng actor
    Then route được đánh dấu NOT_ASSESSED hoặc INCOMPLETE
    And report không được coi là PASS chỉ vì không có alert

  Scenario: Stop condition bảo vệ target staging
    Given app health threshold đã được owner phê duyệt
    And concurrency tăng làm app p95 và DB wait vượt threshold
    When controller nhận metrics vượt giới hạn
    Then controller phải giảm hoặc dừng phát requests
    And chưa tiếp tục thử tăng khi chưa có authorization/health recovery

  Scenario: Semgrep jobs tăng không làm mất rule coverage
    Given hai Semgrep runs quét cùng source SHA và ruleset
    When runner đổi jobs từ 1 sang 4
    Then cả hai runs phải có đầy đủ files/rules được phân tích
    And OOM hoặc skipped files khiến run tương ứng bị BLOCKED

  Scenario: CodeQL tăng threads nhưng DB thiếu module
    Given database CodeQL không chứa mã của billing-api
    When query được chạy với 4 threads và SARIF không có finding
    Then billing-api vẫn là NOT_ASSESSED
    And không tự kết luận zero vulnerabilities cho billing-api

  Scenario: Authenticated workflow không bị concurrency làm hỏng
    Given Alice có session/token hợp lệ và synthetic order A
    And workflow dùng CSRF token với giới hạn vòng đời
    When DAST chạy đọc order bằng mức đồng thời được duyệt
    Then positive control phải nhận đúng SYNTHETIC_ORDER_A
    And response 401 do token invalid không được tính là security test PASS

  Scenario: Không dùng scanner error để che gate
    Given DAST report bị thiếu do scan timeout
    And quality evaluator không có đủ required evidence
    When CI cân nhắc cho phép release candidate
    Then gate phải trả BLOCKED hoặc yêu cầu đánh giá lại theo policy
    And không tự trả PASS vì số alerts bằng không
```

Các kịch bản Gherkin trên là **acceptance criteria**, không tự trở thành bài kiểm thử chạy được. Cần step definitions, metrics adapter, policy evaluator, scanner config và fixtures đúng phạm vi. Không thực hiện tải thử trên production để chứng minh một kịch bản học tập.

## 49. Troubleshooting: khi cấu hình concurrency không mang lại hiệu quả

| Triệu chứng | Nguyên nhân có thể | Cách kiểm an toàn |
|---|---|---|
| Tăng Semgrep `jobs` mà thời gian gần như không đổi | I/O/file parsing/bottleneck khác; overhead hoặc rules không cân | So scanner timings và runner CPU/RAM |
| Semgrep nhanh hơn nhưng nhiều files skipped | Memory/timeout/path exclusions | Kiểm scan health, file inventory, rules |
| CodeQL threads tăng rồi OOM | RAM không đủ cho concurrent queries | Giảm threads, tăng RAM đã kiểm hoặc tách runners |
| CodeQL SARIF có ít findings hơn | Query fail, DB thiếu module hoặc rule pack đổi | So source SHA, query/DB coverage và logs |
| SonarScanner upload nhanh, gate chậm | Compute Engine server queue/backlog | Theo dõi analysis task/gate, giảm CI fan-out |
| ZAP passive queue kéo dài | Passive rules tiêu thụ CPU/IO; quá nhiều messages | Giảm input traffic, đảm bảo queue drain |
| ZAP active nhanh nhưng `429` tăng | RPS quá cao hoặc nhiều jobs cùng target | Hạ tốc, kiểm global budget và Retry-After |
| Burp browser request chậm | Proxy interception/History/project size hoặc target chậm | Tách client/proxy/target latency |
| API `401` khi concurrency cao | Session rotation/CSRF/cookie race | Serial per session; xác minh auth positive control |
| API `403` trên cross-tenant test | Có thể authz đúng **hoặc** WAF/quota chặn | Kiểm oracle, security headers, server policy |
| API p95 tăng nhưng CPU còn thấp | DB pool, locks, network/upstream chậm | Theo dõi DB wait, pool occupancy và dependencies |
| p99 ổn bất thường sau tăng tải | Sample count ít, 429 bị loại khỏi latency stats | Báo n/denominator/errors và retest |
| Retry khiến traffic vượt budget | Retry không bị trừ quota, nhiều jobs độc lập | Bounded retries và atomic global counters |
| Scan report rỗng khi timeout | Error swallowed/`|| true` | Phân biệt FAILED/BLOCKED và validation |
| DAST target đổi version giữa run | Shared staging redeploy trong lúc test | Deployment lease + immutable digest |
| Full scan đêm nhanh, PR scan chậm | Runner capacity/queue/cache khác | So môi trường và critical path |
| Nhiều jobs share một gateway | Per-job limits không có global coordinator | Target-wide lease/rate limit |

### 49.1. Thứ tự điều tra để không chỉnh nhầm tầng

1. Kiểm **identity và scope**: source SHA, artifact digest, scanner version, ruleset, route inventory.
2. Kiểm **scan health**: process exit, report integrity, query/errors/queue, auth preflight.
3. Kiểm **traffic thật**: requests started/completed, RPS, in-flight, retry count.
4. Kiểm **target health**: app p95, DB/worker pool, rate limits, error types.
5. Kiểm **runner resources**: CPU/RAM/disk I/O và CI job co-location.
6. Chỉnh **một tham số một lần**, lặp pilot trong quota và so với baseline tương đương.
7. Ghi **disposition/owner/next action** nếu còn thiếu evidence.

**Đừng dùng cấu hình đồng thời cao hơn như một cách “ép” sự cố lặp lại** khi đã có dấu hiệu ứng dụng quá tải. Nếu môi trường chưa có telemetry đáng tin hoặc request side effects chưa được kiểm soát, dừng tối ưu và thiết lập điều kiện an toàn trước.

## 50. Checklist trước khi thay số luồng hoặc chạy thêm scanner

### 50.1. Phạm vi và năng lực ứng dụng

- [ ] Target origin, environment và deployment artifact digest đã được phê duyệt.
- [ ] Dữ liệu thử nghiệm, tài khoản và tài sản đều tổng hợp/được cấp quyền.
- [ ] Danh sách routes/methods/roles/state bắt buộc đã xác định.
- [ ] Có ngân sách **global requests in-flight** cho tất cả scanners/test runners.
- [ ] Có giới hạn **request starts/second** bên cạnh in-flight cap.
- [ ] Có per-route/per-account/per-tenant constraints khi cần.
- [ ] Endpoints có side effects, login, token rotation, email/payment được cách ly.
- [ ] Global request quota bao gồm **retries, auth requests, spider requests**.
- [ ] Có max overall duration, timeout và shutdown/cleanup policy.
- [ ] Thời gian tải nền và headroom dành cho users/services khác đã được cân nhắc.
- [ ] Có metrics p95/p99, status codes, `429/5xx` và health checks của target.
- [ ] Có app/DB/connection pool/queue metrics hoặc không làm thử nghiệm vượt baseline.
- [ ] Có stop conditions được owner duyệt, không chỉ scanner completion.

### 50.2. Scanner và CI runner

- [ ] Tách semantics của **Semgrep jobs**, **CodeQL threads/RAM**, build workers và DAST request concurrency.
- [ ] Pin scanner version, query pack/ruleset, configs và source SHA trước benchmark.
- [ ] Xác minh Semgrep không skipped files/rules hoặc timeout khi tăng jobs.
- [ ] Xác minh CodeQL database extraction/modules/queries hoàn thành, không OOM.
- [ ] Xác minh SonarQube Java build/bytecode/test report đủ scope.
- [ ] Không coi SonarScanner upload hoàn thành là server quality gate PASS.
- [ ] ZAP passive queue đã drained trước khi kết luận.
- [ ] ZAP Baseline spider traffic đã được tính vào request budget.
- [ ] ZAP/Burp active scanner settings được kiểm theo đúng edition/version.
- [ ] Không giả định tăng CPU scanner làm tăng DAST HTTP coverage.
- [ ] Số CI jobs fan-out được kiểm soát với global target quota.
- [ ] Nếu dùng distributed jobs, rate limiter/lease có atomic coordination.
- [ ] Khi coordinator fail, các jobs không tự vượt rate/in-flight cap.
- [ ] Runner CPU, RAM, disk, cgroup quotas và OOM events được theo dõi.

### 50.3. Đo lường, tính đúng và bảo mật

- [ ] Baseline, target build và route set giữ tương đương giữa các runs.
- [ ] Đo throughput thực, không chỉ cấu hình số workers.
- [ ] Dùng **mean latency** khi áp Little's Law; không lấy p95 làm đẳng thức.
- [ ] Ghi p95/p99 cùng sample size và tỉ lệ lỗi.
- [ ] Tách expected negative-test 4xx khỏi overload/auth failures.
- [ ] `429/Retry-After` được tôn trọng, không lách bằng nhiều accounts/IPs.
- [ ] Retry có backoff/jitter, quota và deadline; không retry vô hạn.
- [ ] Không tự retry state-changing requests nếu idempotency chưa được xác minh.
- [ ] Auth/session positive controls PASS cho mọi role cần kiểm.
- [ ] Route/method/tenant/state coverage không bị giảm do timeout/throttle.
- [ ] SAST file/module/query coverage không bị cắt để đạt thời gian mong muốn.
- [ ] HTTP response marker/response class xác thực đúng route và actor.
- [ ] Không dùng rate-limited login page làm bằng chứng API đã được kiểm.
- [ ] DAST report và SAST report có source SHA/artifact digest khi cần đối chiếu.
- [ ] Tool errors, incomplete scans và missing reports trả **BLOCKED/NOT_ASSESSED**, không PASS.
- [ ] Scanner report và telemetry được lưu với hashes/retention/access controls.
- [ ] Không lưu token/session cookie/PII trong artifacts chia sẻ.
- [ ] Mọi exception/override về quota hoặc gate có reviewer/owner/hạn áp dụng.

### 50.4. Sau khi chọn mức đồng thời

- [ ] Đã xác minh cấu hình trên **ít nhất một retest tương đương** hoặc theo yêu cầu policy.
- [ ] Mức chọn cân bằng thời gian/coverage/health, không chỉ tối đa throughput.
- [ ] Hard caps và stop conditions được lưu ở CI policy có kiểm soát.
- [ ] Đã có lịch đánh giá lại khi đổi scaling, database pool, API routes hoặc scanner versions.
- [ ] Nếu nhiều teams cùng staging, quyền cấp lease/quota và escalation path rõ ràng.
- [ ] Kết quả được ghi vào scan manifest; không mô tả con số giả định như benchmark thật.
- [ ] Security quality gate vẫn cần Semgrep/CodeQL và DAST/API tests trong scope được quy định.

## 51. Tổng kết

**Điều chỉnh mức đồng thời theo năng lực ứng dụng và scanner** đòi hỏi phân biệt **số việc đang diễn ra**, **tốc độ phát request**, **tốc độ hoàn thành**, **độ trễ** và **số jobs CI độc lập**. Với **SAST**, Semgrep/CodeQL chủ yếu bị giới hạn bởi **CPU, RAM, database/build và query completeness**; với **DAST**, ZAP/Burp hoặc API test harness có thể trực tiếp tăng **HTTP load, tiêu thụ auth/session quotas và gây side effects cho ứng dụng**. Mức concurrency tối ưu vì vậy là kết quả của **ngân sách chung, thử nghiệm có kiểm soát và bằng chứng đo**, không phải một con số mặc định cho mọi scanner.

Một phương pháp đúng bắt đầu bằng **source/artifact identity và scope rõ**, thiết lập **rate cap + in-flight cap + bounded queue**, đo baseline ở mức thấp, tăng từng bước chỉ khi metrics an toàn, rồi giảm/dừng khi gặp **`429`, `5xx`, p95/p99 thoái hóa, DB pressure hoặc authentication drift**. Chạy nhiều CI jobs trên cùng staging phải có **global lease/rate coordination**; per-job quotas không tự bảo vệ hệ thống chung. Little's Law giúp hiểu quan hệ trung bình giữa throughput/latency/concurrency, nhưng **không dự báo giới hạn chịu tải hay thay telemetry thực tế**.

Trong **DEVSECOPS_SAST_DAST**, tối ưu vận hành chỉ thành công khi **Semgrep/CodeQL quét đủ files/queries**, **ZAP/Burp thấy đủ routes/actors/states được phê duyệt**, báo cáo được xử lý xong và security gate phân biệt rõ **PASS, FAIL, NEEDS_REVIEW, BLOCKED/NOT_ASSESSED**. **Tăng tốc độ không được đánh đổi bằng độ bao phủ, độ chính xác của findings hoặc sự ổn định của ứng dụng đang kiểm thử.**
