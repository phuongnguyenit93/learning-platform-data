# Rate limiting

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích **rate limiting** (giới hạn tốc độ yêu cầu) là một kiểm soát **availability design**, giúp bảo vệ ngân sách tài nguyên và giảm khả năng một người dùng, workload hoặc kẻ tấn công gây suy giảm dịch vụ.
- Phân biệt **rate limit, quota, concurrency limit, connection limit, request size limit, backpressure, load shedding** và **capacity planning**; hiểu vì sao chúng bổ sung chứ không thay thế nhau.
- Chọn đơn vị tính, khóa phân vùng, tốc độ nạp và sức chứa burst theo **SLO, mức tiêu thụ tài nguyên, tính công bằng và ranh giới tin cậy**.
- Phân tích thuật toán **fixed window, sliding window, token bucket, leaky bucket**; nêu ưu/nhược về burst, chi phí bộ nhớ và triển khai phân tán.
- Bố trí các lớp kiểm soát ở **edge, gateway, API, điểm thực thi tác vụ, queue/worker và dịch vụ downstream**, kể cả khi kẻ tấn công cố vượt qua gateway.
- Thiết kế giới hạn theo **IP, identity đã xác minh, tenant, API key, endpoint, action, workload** mà tránh tin header tự khai hoặc trừng phạt nhầm người dùng chung mạng.
- Xử lý **HTTP 429, Retry-After, timeouts, retries, idempotency, hàng đợi và cancellation** sao cho không tạo retry storm hoặc làm lộ thêm thông tin.
- Thiết kế cơ chế **atomic/distributed rate limiting**, hiểu eventual consistency, Redis/script, clock skew, hot key và rủi ro một limiter chung trở thành điểm lỗi.
- Lập **threat model, test matrix, fault-injection plan, metrics và checklist** để đánh giá hiệu lực và tác động phụ của giới hạn trước khi triển khai.

## 1. Rate limiting là gì, và nó bảo vệ điều gì?

**Rate limiting** là cơ chế quyết định **một chủ thể được phép thực hiện bao nhiêu đơn vị hoạt động trong một khoảng thời gian**, theo chính sách đã định. Ví dụ một API chỉ cho phép một tenant tạo tối đa một số job export mỗi phút, hoặc một endpoint xác thực hạn chế số lần kiểm tra credential theo tài khoản và nguồn truy cập.

Không chỉ mục tiêu chống tấn công: rate limiting còn phân bổ **nguồn lực hữu hạn** giữa các chủ thể hợp lệ, giảm nguy cơ tenant lớn chiếm hết worker và giúp hệ thống giữ đặc tính vận hành khi tải tăng.

Trong mô-đun **Secure Design Principles**, rate limiting hỗ trợ các mục tiêu:

1. **Availability:** giảm khả năng hết CPU, memory, connection, disk I/O, database pool, hàng đợi hoặc quota dịch vụ ngoài.
2. **Attack-surface reduction:** bớt số lần một actor có thể gọi thao tác tốn kém, nhất là export, search, password guessing và API trả dữ liệu.
3. **Least privilege / minimized sharing:** giới hạn lượng tài nguyên chung một caller có thể tiêu thụ; nhưng không thay authorization.
4. **Defense in depth:** nhiều lớp hạn chế để một lỗ hổng ở gateway không mở hoàn toàn đường tới DB hoặc worker.
5. **Fail secure:** lỗi của limiter hoặc dependency không được biến thành một đường đặc quyền mặc định không kiểm soát.

> **Ý chính:** Rate limiting là kiểm soát **tốc độ và ngân sách sử dụng**, không phải bằng chứng người dùng được phép truy cập một tài nguyên. Một request nằm trong quota vẫn cần xác thực và phân quyền.

### Tình huống mở đầu

SaaS hóa đơn cho phép nhiều tenant tìm kiếm và xuất báo cáo. Một tenant gửi 10.000 yêu cầu export trong vài giây. Mỗi request tạo một job, đọc hàng nghìn dòng DB, ghi file ZIP và gọi object storage.

Nếu không có giới hạn, queue phình to, DB connection cạn, worker dùng hết CPU và những tenant khác không tải được hóa đơn.

Giải pháp an toàn không chỉ là “chặn 10.000 requests”. Phải xác định:

- Tenant đã được nhận diện **đúng** chưa?
- Thao tác nào thực sự tiêu thụ nhiều tài nguyên?
- Có thể **đặt giới hạn trước khi tạo job** hay không?
- Có cần giới hạn **đang chạy đồng thời**, không chỉ số request/phút?
- Khi trả 429, client có **retry có kiểm soát** không?
- Nếu Redis chứa bộ đếm hỏng, hệ thống chọn hành vi nào để không thành allow-all hoặc dừng mọi dịch vụ một cách vô lý?

## 2. Rate limit khác quota, concurrency và backpressure

Dùng sai thuật ngữ dẫn đến kiểm soát không đúng tài nguyên.

| Cơ chế | Giới hạn điều gì? | Ví dụ | Điểm cần nhớ |
| --- | --- | --- | --- |
| **Rate limit** | Lượng hoạt động theo tốc độ thời gian | 20 request/giây/người dùng | Kiểm soát tốc độ; có thể cho burst |
| **Quota** | Tổng lượng tiêu thụ trong một kỳ | 10 GiB export/tenant/tháng | Không tự ngăn burst vài giây |
| **Concurrency limit** | Số tác vụ cùng tồn tại/đang thực thi | Tối đa 3 export đang chạy/tenant | Bảo vệ pool/CPU/worker; cần release slot |
| **Connection limit** | Số kết nối đang mở | 50 kết nối đồng thời/client | Hữu ích trước HTTP parsing hoặc DB |
| **Size/complexity limit** | Kích thước/độ phức tạp một request | Upload ≤ 50 MiB, query depth ≤ 8 | Một request vẫn có thể là DoS |
| **Queue capacity** | Số công việc đang chờ | Tối đa 1.000 pending jobs | Tránh hàng đợi tăng vô hạn |
| **Backpressure** | Thông báo upstream giảm tốc dựa trên downstream | Tạm ngừng nhận thêm khi worker bão hòa | Cần truyền tín hiệu và hành vi retry |
| **Load shedding** | Từ chối hoặc loại bớt tải khi quá sức | Từ chối endpoint ít ưu tiên | Bảo vệ đường quan trọng |
| **Timeout/deadline** | Thời gian tài nguyên được chiếm | DB query tối đa 2 giây | Không thay tốc độ cho phép |
| **Circuit breaker** | Ngừng gọi dependency khi lỗi/quá tải | Tạm ngắt provider chậm | Bảo vệ dependency và tài nguyên cục bộ |
| **Autoscaling** | Tăng/giảm năng lực thực thi | Thêm worker khi tải tăng | Không ngăn tiêu thụ vô hạn hoặc chi phí bùng nổ |

**Ví dụ:** giới hạn 100 request/phút có thể không ngăn 100 request đồng loạt khởi chạy 100 job kéo dài 10 phút. Khi đó cần **rate limit + concurrency limit + quota và worker pool**.

### Ba ngân sách thường phải kiểm tra

```text
Admission budget:
  Bao nhiêu yêu cầu được nhận trong một khoảng thời gian?

Execution budget:
  Bao nhiêu tác vụ đang chạy, tốn bao nhiêu CPU/DB/IO?

Total consumption budget:
  Một tenant/actor dùng bao nhiêu tài nguyên trong kỳ?
```

Một thiết kế chỉ có ngân sách admission mà không có execution budget vẫn có thể bị quá tải bởi request đắt đỏ.

## 3. Mô hình đe dọa: bảo vệ trước ai, khỏi tài nguyên nào?

Rate limiting hiệu quả khi xác định **đối tượng gây tải**, **mục tiêu bị tiêu thụ** và **phạm vi thiệt hại chấp nhận được**.

### Các tác nhân

- **Client hợp lệ:** dùng API nhiều trong giờ cao điểm hoặc cấu hình retry sai.
- **Tenant gây ồn (noisy neighbor):** hợp lệ nhưng tiêu thụ tài nguyên chung quá mức.
- **Bot không xác thực:** gửi nhiều request vào endpoint công khai.
- **Attacker có tài khoản:** dùng nhiều token/tài khoản để vượt giới hạn mỗi credential.
- **Attacker phân tán:** dùng nhiều IP, thiết bị hoặc nguồn mạng.
- **Workload nội bộ lỗi:** tạo vòng lặp retry hoặc một job tự sinh nhiều job con.
- **Attacker khai thác chi phí bất đối xứng:** gửi request ngắn nhưng gây query phức tạp, OCR, KMS, email hoặc export nặng.

### Tài sản và mục tiêu bảo vệ

| Tài sản | Kiểu cạn kiệt | Kết quả cần tránh |
| --- | --- | --- |
| CPU và memory API | Parse payload, serialize output, crypto verify | Hết worker/không trả request hợp lệ |
| Database | Connection, query, lock, I/O | Timeout dây chuyền, bế tắc |
| Login service | Password hashing, MFA provider | DoS xác thực hoặc dò mật khẩu |
| Search/index | Query quá rộng, wildcard, deep pagination | Mất dịch vụ tìm kiếm cho tenant khác |
| Object storage | Read/write throughput, signed URL issuance | Tăng chi phí, cạn quota/provider limits |
| Queue | Job pending, DLQ, retries | Latency lớn, lưu giữ dữ liệu ngoài dự kiến |
| Export/OCR workers | CPU, RAM, temp disk | Job hợp lệ không chạy |
| Email/SMS/provider | Gửi hàng loạt | Chi phí tăng, chạm giới hạn bên thứ ba |
| KMS/signing service | Ký/giải mã quá nhiều | Tác vụ bảo mật khác bị chậm |
| Audit/logging | Event flood và cardinality cao | Mất tín hiệu bảo mật hoặc đầy bộ nhớ |

**Giới hạn cần theo tài nguyên gây nghẽn thực**, không chỉ theo request count. Một query search trên 1 triệu dòng không nên có cùng “chi phí” với health check đơn giản.

## 4. Xác định mục tiêu trước khi đặt con số

Không có một ngưỡng “60 request/phút” an toàn cho mọi sản phẩm. Chính sách phải xuất phát từ:

1. **SLO:** độ trễ và tỷ lệ thành công mong muốn của các luồng quan trọng.
2. **Capacity test:** mỗi loại thao tác tiêu thụ bao nhiêu CPU, DB, I/O, memory, storage.
3. **Tính công bằng:** một tenant có quyền chiếm bao nhiêu phần của tài nguyên chung?
4. **Peak hợp lệ:** upload batch, giờ chốt sổ, quy trình kế toán hàng tháng.
5. **Mức rủi ro:** login/reset, export toàn bộ dữ liệu, KMS signing, API public.
6. **Mô hình retry:** client có SDK tự retry không, có exponential backoff/jitter không?
7. **Vận hành:** khả năng giám sát/rollback an toàn khi policy gây false positive.
8. **Độ tin cậy của key:** có thể phân biệt người dùng, tenant và workload thực không?

### Tính ngân sách ví dụ

Giả sử backend có thể xử lý ổn định khoảng **200 đơn vị công việc/giây** ở cấu hình thử nghiệm. Một request đọc metadata tốn 1 đơn vị; một yêu cầu tạo export tốn 20 đơn vị *ước lượng admission cost*, chưa kể thời gian worker.

Nếu cấp toàn bộ 200 cho một caller, những caller khác có thể đói tài nguyên. Một phương án bắt đầu có thể dành ngân sách cho đường quan trọng, giới hạn mỗi tenant và đặt hard concurrency cap cho export.

**Đây là ví dụ định tính**, không phải phép chứng minh đủ năng lực sản xuất. Chi phí thực thay đổi theo kích thước dữ liệu, cache hit, loại query và lỗi dependency.

### Một quyết định chính sách có căn cứ

```yaml
# Policy minh họa; KHÔNG tự copy con số vào production.
resource: invoice-export
scope: verified-tenant
budget:
  admission:
    algorithm: token-bucket
    refill_per_minute: 6
    burst_capacity: 3
    request_cost: 1
  concurrency:
    max_running_jobs: 2
  queue:
    max_pending_jobs: 10
failure_policy:
  on_authorization_error: deny
  on_limit_store_unavailable: protected-cap-or-reject
owner: billing-platform
evidence:
  - load-test
  - cross-tenant-isolation-test
  - limiter-outage-test
```

Các con số chỉ minh họa cách nêu quyết định. Phải đánh giá lại với nhu cầu thật, kể cả tenant lớn cần batch hợp lệ.

## 5. Chọn khóa giới hạn: ai đang chiếm ngân sách?

**Key** quyết định những request nào cùng dùng bộ đếm. Chọn key sai có thể làm một attacker vượt giới hạn hoặc làm người dùng vô tội bị ảnh hưởng.

| Key | Dùng khi | Rủi ro/cân nhắc |
| --- | --- | --- |
| **Source IP** | Lớp trước xác thực; giảm traffic chung từ một nguồn | NAT/shared IP, proxy, botnet, IPv6 rotation |
| **Verified principal/user ID** | Giới hạn thao tác user sau authn | Attacker tạo nhiều account; user hợp lệ có nhiều thiết bị |
| **Verified tenant ID** | Fairness tài nguyên trong SaaS | Tenant lớn cần quota riêng; toàn tenant bị ảnh hưởng bởi một user |
| **API client/credential ID** | API đối tác có khóa riêng | Rotate/nhân token để né; không log raw credential |
| **Workload identity** | Internal API/service-to-service | Một service gọi thay nhiều user; cần thêm scope job/tenant |
| **Action/route class** | Search, login, export có chi phí khác | Route tự khai, bypass alternate path |
| **Target account** | Phòng dò password/MFA cho tài khoản | Attacker có thể cố khóa tài khoản nạn nhân |
| **Resource ID** | Ngăn ghi quá nhiều lên một object cụ thể | Một attacker phân tán trên nhiều resource |
| **Global pool** | Bảo vệ capacity của toàn dịch vụ | Có thể không công bằng nếu chỉ dùng global |
| **Composite key** | Tenant + action, user + route, workload + downstream | Cần giữ key an toàn, bounded cardinality, namespace |

### Phân biệt nguồn xác thực và dữ liệu client tự khai

```text
Không tin làm key quyền:
  request.headers["X-Tenant-Id"]
  request.json["userId"]
  request.headers["X-Forwarded-For"] từ client ngoài boundary
  request.json["isAdmin"]

Nguồn đáng tin hơn khi đã được xác minh:
  authenticated_principal.subject_id
  authoritative_membership.tenant_id
  verified_workload.service_id
  trusted_gateway_client_ip (theo cấu hình proxy rõ)
```

Nếu dùng `X-Forwarded-For`, chỉ chấp nhận nó qua **chuỗi proxy đáng tin** và phải loại/chặn header giả ở ranh giới ngoài. Một attacker có thể tự đổi header nếu ứng dụng trực tiếp tin request client. Kiểm tra IPv4/IPv6 normalization và hành vi nhiều hop.

### IP không phải identity người dùng

Nhiều user có thể dùng chung IP NAT của văn phòng, trường học hoặc mạng di động; rate limit IP quá chặt có thể gây **collateral DoS**. Ngược lại, botnet dễ phân tán qua nhiều IP. Vì vậy cần kết hợp **edge IP controls** với **post-auth user/tenant budgets**, không coi IP là bằng chứng cá nhân.

Với IPv6, chỉ chặn từng địa chỉ /128 có thể bị né bằng đổi địa chỉ; gộp prefix quá rộng lại có thể ảnh hưởng nhiều người dùng. Quyết định grouping phải dựa trên môi trường và phép thử, không tự mặc định mọi /64 là một chủ thể.

## 6. Thuật toán fixed window

**Fixed window counter** chia thời gian thành những cửa sổ cố định, ví dụ mỗi phút. Mỗi key được phép tối đa N request trong cửa sổ hiện tại.

### Ví dụ

```text
Limit: 100 requests / calendar minute / key

12:00:00 đến 12:00:59  -> tối đa 100
12:01:00 đến 12:01:59  -> lại tối đa 100
```

**Ưu điểm:** đơn giản, ít state, dễ triển khai với counter và TTL.

**Nhược điểm:** *boundary burst*. Caller có thể gửi 100 request sát cuối phút 12:00 rồi 100 sát đầu phút 12:01, tức **gần 200 request trong một khoảng rất ngắn** mà vẫn không vượt giới hạn ở mỗi cửa sổ.

```mermaid
flowchart LR
    A["12:00:59: 100 req"] --> B["Ranh giới cửa sổ"]
    B --> C["12:01:00: 100 req"]
    C --> D["Tổng gần 200 req trong thời gian ngắn"]
```

Không nên chọn fixed window nếu downstream **không chịu được burst sát ranh giới** mà không có giới hạn đồng thời hoặc biện pháp bổ sung.

## 7. Sliding window

**Sliding window** xem lượng request trong một khoảng di động, ví dụ *60 giây ngay trước thời điểm xét*, thay vì theo ranh giới lịch cố định.

### Biến thể thường gặp

| Biến thể | Cách làm | Ưu điểm | Đánh đổi |
| --- | --- | --- | --- |
| **Sliding log** | Lưu timestamp từng request, xóa điểm đã hết hạn | Đếm khá chính xác trong cửa sổ | Bộ nhớ/CPU theo lượng request |
| **Sliding window counter** | Kết hợp count cửa sổ hiện tại/trước theo tỷ lệ thời gian | Chi phí thấp hơn, làm mượt ranh giới | Sai số xấp xỉ, cần kiểm tra burst |
| **Bucketed window** | Chia nhiều time bucket nhỏ rồi cộng các bucket hợp lệ | Cân bằng độ chính xác/chi phí | Sai số ở ranh giới bucket |

Một cách ước lượng phổ biến:

\[
estimated = count_{current} + w \times count_{previous}
\]

Trong đó \(w\) là tỷ lệ đóng góp còn lại từ cửa sổ trước, xác định theo thời điểm ở cửa sổ hiện tại. **Công thức chỉ là xấp xỉ**, không phải phép đếm từng request chính xác.

### Cần kiểm tra gì?

- Bộ đếm có cập nhật **atomic** khi nhiều instance gọi cùng key?
- Khi hệ thống có nhiều node/region, thời gian chuẩn lấy từ đâu?
- Dung lượng state và tốc độ cleanup khi attacker tạo rất nhiều key?
- Bị mất dữ liệu state khi restart/eviction thì sao?
- Sai số có ảnh hưởng SLO hoặc bảo vệ đường nhạy cảm không?

## 8. Token bucket: tốc độ trung bình và khả năng burst

**Token bucket** là lựa chọn thông dụng khi muốn cho phép burst ngắn nhưng giữ tốc độ trung bình theo chính sách.

Mỗi key có:

- **Capacity \(B\):** số token tối đa có thể tích.
- **Refill rate \(r\):** tốc độ nạp token theo thời gian.
- **Cost \(c\):** số token tiêu thụ cho một request/action.
- **Current tokens \(T\):** lượng còn ở thời điểm xét.

Khi có request ở thời điểm \(t\), sau khi tính phần nạp từ thời điểm cập nhật cuối:

\[
T_{new} = \min(B, T_{old} + r\Delta t)
\]

Chỉ nhận request khi \(T_{new} \ge c\). Nếu nhận, trừ \(c\); nếu không, từ chối hoặc yêu cầu client đợi theo hợp đồng.

### Ví dụ minh họa

```text
B = 20 tokens
r = 5 tokens/second
c = 1 token/request

Sau thời gian idle đủ dài: bucket có tối đa 20 tokens.
40 request đến cùng lúc:
  20 request có thể được chấp nhận ngay
  20 request còn lại bị từ chối/trì hoãn
  (giả định cập nhật atomic, cùng key và không nạp đáng kể trong burst)
```

**Đừng nhầm 20 burst với 20 request mỗi giây**: bucket cho phép tích token tới \(B\), tốc độ nạp dài hạn là \(r\). Nó không bảo đảm số worker hoạt động đồng thời ≤ 20 trong mọi thời điểm; request được nhận có thể chạy rất lâu.

### Weighted token costs

Không phải mọi request tốn bằng nhau:

```text
read_metadata        cost = 1
search_small         cost = 2
search_complex       cost = 5
request_export       cost = 10
download_large_file  cost = usage-dependent policy
```

Chi phí có thể dựa vào kích thước, độ phức tạp hoặc công việc dự kiến. **Không lấy cost từ field client tự khai**. Cần giới hạn tối đa một request và khả năng điều chỉnh sau khi biết chi phí thực tế; tránh để attacker tuyên bố request nhẹ nhưng gây thực thi nặng.

### Tránh rủi ro clock

Token bucket trong một process có thể dùng **monotonic clock** để tính elapsed time. Trong hệ phân tán, nhiều process có clock khác nhau; triển khai shared store cần semantics thời gian nhất quán, cập nhật atomic và không tin timestamp do client cung cấp.

## 9. Leaky bucket và request pacing

**Leaky bucket** thường biểu diễn việc nhận tải vào một hàng đợi/“thùng” giới hạn rồi **xử lý/cho đi ở tốc độ đều**, hoặc như một bộ điều tiết tốc độ với lịch phát lệnh theo thời gian.

| Thuật toán | Hành vi burst | Tính phù hợp |
| --- | --- | --- |
| Fixed window | Có thể burst mạnh ở ranh giới | API ít nhạy burst, đơn giản |
| Sliding window | Làm mượt tổng request trong cửa sổ | Cần giới hạn gần với “N/60s” |
| Token bucket | Cho phép burst tối đa theo token tích lũy | API cần đáp ứng request ngắn hạn |
| Leaky bucket/pacing | Làm mượt tốc độ thực hiện | Downstream cần dòng tải đều |
| Concurrency semaphore | Giới hạn số việc đồng thời | Tác vụ dài, DB pool, OCR/export |

Không nên nhầm thuật toán **đếm request** với cơ chế **xếp hàng thực tế**. Nếu dùng leaky bucket có queue, phải có **capacity, deadline và cancellation**; nếu không một attacker có thể đẩy hàng đợi tăng vô hạn, gây độ trễ và tốn memory dù tốc độ ra đã hạn chế.

### Chọn thuật toán theo mục tiêu

- Muốn API linh hoạt với burst nhỏ: token bucket.
- Muốn giới hạn chặt số sự kiện trong một khoảng trượt: sliding log/window.
- Muốn tối ưu đơn giản/ít state và chịu được boundary burst: fixed window.
- Muốn làm mượt downstream: pacing/leaky bucket kết hợp queue bounded.
- Muốn không quá tải job kéo dài: **concurrency cap**, bổ sung rate limit.

**Không có thuật toán duy nhất giải quyết DDoS phân tán hoặc resource exhaustion**. Chọn theo nghẽn thực, threat model và chi phí triển khai.

## 10. Rate limiting theo nhiều tầng

Một kiến trúc an toàn thường có **nhiều quyết định admission** với mục tiêu khác nhau.

```mermaid
flowchart TD
    C["Client / bot / tenant"] --> E["Edge: network/IP/connection controls"]
    E --> G["Gateway: route + verified client policy"]
    G --> A["API: verified user/tenant + action cost"]
    A --> P{"Authn/authz + business state"}
    P -->|"DENY"| R["Từ chối không làm side effect"]
    P -->|"ALLOW"| J["Job admission + tenant queue quota"]
    J --> W["Worker: concurrency + resource budget"]
    W --> D["DB / storage / provider limits"]
    E -.-> OBS[("Minimal telemetry/audit")]
    A -.-> OBS
    W -.-> OBS
```

### Lớp 1: Edge/network

Ngăn kết nối quá nhiều, các request hiển nhiên không hợp lệ, traffic flood và một phần lạm dụng IP trước khi request tới logic đắt đỏ. Cần bảo vệ chi phí **TLS handshake, HTTP parsing, upload bytes** và endpoint công khai. Với DDoS lớn, các cơ chế upstream network/CDN/provider vẫn cần thiết; application limiter một mình có thể bị bão hòa trước khi kịp đếm.

### Lớp 2: Gateway/API

Áp chính sách route/action, user/tenant/API client đã xác minh; bảo vệ user-level fairness. Cần **không cho bypass gateway qua direct origin hoặc endpoint cũ**.

### Lớp 3: Application/domain

Limit các hành động nghiệp vụ như export hàng loạt, sinh link tải, tạo tài khoản, gửi reset password; kiểm tra authorization, state, idempotency và chi phí dự kiến.

### Lớp 4: Queue/worker

Ngăn một tenant tạo số job pending/running không giới hạn; worker có quota CPU, memory, temp disk và giới hạn provider. Retry và cron phải dùng ngân sách riêng khi phù hợp.

### Lớp 5: Dependency

Giới hạn connection/query, bulkhead và timeout tới DB, search, KMS, bên thứ ba để tránh cascading failure. Cần tránh một dependency pool chung làm cạn năng lực của đường quan trọng.

**Rate limiting ở gateway không đủ** nếu worker có quyền gọi storage trực tiếp mà không kiểm tra scope hoặc có endpoint bypass công khai. Rate limit là lớp bảo vệ năng lực, còn **non-bypassability và complete mediation** cần bảo đảm các đường nhạy cảm đều được kiểm soát.

## 11. Thứ tự identity, authorization và rate limit

Không có một thứ tự tuyệt đối áp dụng cho mọi tầng. Những request chưa xác thực vẫn phải bị chặn **trước khi tiêu tốn bước xác thực đắt**, nhưng một limit theo user/tenant chỉ đáng tin **sau khi xác minh danh tính**.

### Hai tuyến bổ sung

```text
Pre-auth:
  connection/IP/route budget
  request size and body limits
  parser/authn cost defense
  authenticated identity is not yet available

Post-auth:
  verified principal + tenant/action budget
  object/action authorization
  job/concurrency and downstream budgets
```

### Cảnh báo thiết kế

- Không dùng `username` hoặc `tenantId` do client tự khai như **nguồn quyền**. Với login abuse, target account có thể được dùng làm **tín hiệu rủi ro**, nhưng phải xem nguy cơ bị lợi dụng để khóa nạn nhân.
- Không đếm request vào tenant do client khai trước khi xác minh membership rồi khóa cả tenant của nạn nhân.
- Không bỏ object-level authz chỉ vì request còn token bucket.
- Không cho user không có quyền thực hiện một thao tác nhạy cảm với lý do “còn quota”.
- Không thiết kế endpoint để attacker đo được **tồn tại user/resource** chỉ từ khác biệt rate limit hoặc response một cách không cần thiết.

### Các lớp không phải hoàn toàn độc lập

Nếu gateway và API dùng cùng Redis cluster để giữ mọi bộ đếm và policy mà cluster này hỏng, nhiều lớp có thể cùng fail. **Defense in depth** nên tính đến **failure domain**: edge cap cục bộ, API admission, worker concurrency và dependency quota có thể cần mức độc lập hợp lý.

## 12. Chống credential stuffing mà không tự tạo account lockout DoS

Login, OTP, password reset và MFA là những endpoint có rủi ro đặc biệt: attacker có thể dùng nhiều IP hoặc chọn **tài khoản nạn nhân** làm khóa giới hạn để chặn người thật.

### Cách tiếp cận nhiều tín hiệu

- Per-source/IP budget tại edge để giảm tải rõ rệt.
- Per-account/identity-target signal ở backend để phát hiện số lần sai bất thường.
- Per-device/client fingerprint *nếu được chính sách riêng tư và kỹ thuật cho phép*, không coi fingerprint là danh tính tuyệt đối.
- Progressive friction/risk challenges theo chính sách thay vì khóa cứng vô thời hạn dễ bị lạm dụng.
- Hạn chế chi phí password hashing, MFA provider và email/SMS reset.
- Giữ response đủ nhất quán để không tạo **account enumeration** rõ ràng.
- Phân biệt rate limit dùng bảo vệ hạ tầng với chính sách khóa tài khoản, giám sát false positive.
- Tránh tạo record/bộ đếm không giới hạn cho mỗi username giả do attacker gửi.

### Một ví dụ sai

```text
Sai:
  Nếu có 5 login failed với username "victim@example.test"
  -> khóa mọi login của victim 24 giờ, bất kể nguồn.

Rủi ro:
  Attacker liên tục gửi 5 password sai để DoS tài khoản victim.
```

Thiết kế có thể dùng các biện pháp phối hợp như **cooldown có điều kiện, step-up challenge, rate limit theo nhiều chiều, phát hiện tài khoản bị nhắm mục tiêu, đường khôi phục an toàn**, theo threat model thực tế. Không có ngưỡng cố định bảo đảm không bị lạm dụng.

## 13. HTTP 429 và Retry-After: contract giữa server và client

Đối với HTTP API, **429 Too Many Requests** là mã thông dụng khi một client vượt chính sách giới hạn yêu cầu. Server **có thể** gửi header `Retry-After` để chỉ thời gian gợi ý đợi trước khi thử lại.

Ví dụ minh họa:

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 5
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Too Many Requests",
  "status": 429,
  "detail": "Request budget exceeded; retry later.",
  "requestId": "req-opaque-44"
}
```

**Đây là contract mẫu**, không có nghĩa mọi 429 phải chờ đúng 5 giây. `Retry-After` có thể diễn đạt số giây hoặc dạng ngày theo ngữ nghĩa HTTP; client cần xử lý giá trị hợp lệ, áp giới hạn retry của mình và không lặp vô hạn.

### Phân biệt 429 với các trường hợp khác

| Trạng thái | Ý nghĩa trong thiết kế | Điều cần tránh |
| --- | --- | --- |
| **401 Unauthorized** | Thiếu/không hợp lệ bằng chứng xác thực theo contract HTTP | Dùng 429 thay cho mọi lỗi identity |
| **403 Forbidden** | Caller không có quyền trên action/resource | Cho thêm quota để vượt authz |
| **429 Too Many Requests** | Client đã vượt ngưỡng request/admission đã định | Trả mã nhưng vẫn tạo job/side effect |
| **503 Service Unavailable** | Service/dependency tạm không khả dụng hoặc quá tải | Dùng 429 để che mọi sự cố hạ tầng |
| **408/timeout ứng dụng** | Tác vụ không hoàn tất đúng thời hạn | Tự retry không có idempotency |
| **202 Accepted** | Job được nhận xử lý bất đồng bộ | Đồng nhất với job đã hoàn thành |

**Lưu ý:** 429 và 503 có thể cùng gắn `Retry-After` theo tình huống. Khi hệ thống quá tải nói chung, 503 thường phản ánh đúng trạng thái hơn một “user vượt quota”. Đừng tiết lộ chính xác cấu hình phòng vệ nhạy cảm nếu không có nhu cầu phục vụ client.

### Các header quota phụ

API có thể công bố thông tin như **limit, remaining, reset** theo contract đã chọn và triển khai tương ứng. Không giả định một bộ header hoặc định dạng nào mặc nhiên bắt buộc với mọi API. Việc công bố mức còn lại có thể giúp SDK backoff, nhưng cũng hỗ trợ attacker dò ranh giới nếu quá chi tiết.

## 14. Client retries: đừng biến 429 thành retry storm

Rate limiting chỉ hiệu quả khi client **không phản ứng bằng cách gửi lại ngay lập tức nhiều lần**.

### Hành vi client phù hợp

1. Khi gặp 429, đọc `Retry-After` nếu có và hợp lệ.
2. Áp **exponential backoff** và **jitter** để tránh nhiều client dồn lại cùng một thời điểm.
3. Có **retry budget tối đa** và deadline, không retry vô hạn.
4. Chỉ retry thao tác phù hợp với semantics; phân biệt idempotent và non-idempotent.
5. Với POST tạo job/payment, dùng **idempotency key** và contract chống gửi lặp.
6. Tôn trọng cancellation và propagating deadline; không tạo job mồ côi.
7. Theo dõi số lần retry thật, không chỉ request người dùng trực tiếp.

### Retry storm

```mermaid
sequenceDiagram
    participant C as 100 clients
    participant API as Rate-limited API
    participant D as Downstream
    C->>API: Burst requests
    API-->>C: 429 Retry-After: 1
    Note over C: Nếu mọi client retry cùng giây
    C->>API: Burst đồng bộ sau 1 giây
    API-->>C: Lại 429 / overload
    Note over C: Backoff + jitter + bounded retries giảm đồng pha
```

### Idempotency không thay rate limiting

Một request POST có idempotency key giúp tránh **tạo nhiều tài nguyên giống nhau** do retry, nhưng attacker vẫn có thể gửi vô số key khác nhau và gây tải. Cần **admission budget + idempotency + queue/concurrency control**, không chọn một trong ba.

## 15. Khi nào trừ ngân sách: trước hay sau hành động?

Quyết định này dễ bị bỏ qua, nhưng ảnh hưởng cả bảo mật và tính đúng.

### Các lựa chọn

| Cách | Ưu điểm | Rủi ro |
| --- | --- | --- |
| **Reserve trước khi làm việc** | Chặn chi phí trước khi tiêu thụ | Cần hoàn/giải phóng hợp lý nếu bước sau lỗi |
| **Charge sau khi thành công** | Chỉ tính tác vụ hoàn tất | Attacker gây vô số lỗi đắt mà không bị trừ |
| **Charge theo chi phí ước lượng** | Tối ưu admission cho query/job tốn kém | Cần ước lượng và giới hạn sai số |
| **Charge theo chi phí thực sau thực thi** | Fairness theo consumption | Không đủ chống overload trước thực thi |
| **Hai bước reserve + reconcile** | Admission an toàn, tính dùng hợp lý | Phức tạp, cần chống double charge/rollback |

**Với endpoint gây việc đắt**, thường cần **admission protection trước** khi tạo chi phí, rồi xử lý accounting/quotas theo state chính xác.

### Authn/authz và chi phí lỗi

Không phải request sai quyền đều miễn ngân sách. Một attacker có thể lợi dụng 401/403 để tiêu thụ CPU hoặc database qua vô số yêu cầu không hợp lệ. Cần budget riêng cho **authentication attempts, invalid requests, policy evaluation** và các thao tác nhạy cảm. Nhưng cũng không được dùng thông tin user không đáng tin làm key để gây khóa tài khoản người khác.

### Khi request không tiêu thụ đúng dự kiến

Nếu limiter đã reserve 10 tokens nhưng client ngắt kết nối trước khi công việc bắt đầu, hoàn token có thể hợp lý theo contract. Tuy nhiên, **không hoàn tự do dựa trên input client** vì attacker có thể lạm dụng bằng gửi nhiều request rồi cố ý hủy để tiêu tốn CPU miễn phí.

## 16. Concurrency limit và queue cho tác vụ dài

Tác vụ export/OCR có thể chạy vài phút. Rate limit mỗi phút không trực tiếp giới hạn số job đang chạy.

### Mô hình hai tầng

```text
Admission:
  Token bucket per verified tenant/action

Queue:
  Max pending jobs per tenant, global capacity

Execution:
  Max running jobs per tenant and per worker pool
  CPU/memory/temp disk budgets
  Provider/DB connection caps

Completion:
  Release concurrency slot exactly once per execution generation
  Commit outcome and cleanup scratch
```

### State machine minh họa

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> REJECTED: không đủ admission budget
    REQUESTED --> PENDING: reserve thành công và job được ghi
    PENDING --> RUNNING: claim slot concurrency
    PENDING --> CANCELLED: hủy hợp lệ
    RUNNING --> COMPLETED: commit kết quả
    RUNNING --> FAILED: lỗi terminal
    RUNNING --> RETRY_PENDING: retry theo policy
    RETRY_PENDING --> PENDING: job generation mới
    RUNNING --> CANCELLED: hủy có fencing
    COMPLETED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
    REJECTED --> [*]
```

**Điểm thực thi quan trọng:** slot concurrency không được “mất” mãi sau worker crash, nhưng cũng không được giải phóng sớm để hai worker chạy cùng job. Dùng lease, heartbeat, fencing, durable state và reconcile theo khả năng hạ tầng.

### Tránh head-of-line blocking

Một global queue FIFO có thể khiến job lớn của tenant A chặn job ngắn của B. Cân nhắc **per-tenant queues, weighted fair scheduling, priority có kiểm soát** và giới hạn tài nguyên thực tế. Ưu tiên cao không có nghĩa một tenant được phá giới hạn global hoặc chiếm toàn bộ worker.

## 17. Redis/distributed limiter: cần atomicity và giới hạn sai số

Một triển khai một process có thể giữ token bucket trong memory và lock cục bộ. Nhưng khi có nhiều API replicas, mỗi replica có bộ đếm riêng sẽ cho phép burst **nhân với số replica**, nếu đó không phải chính sách chủ đích.

### Lỗi race thường gặp

```text
Remaining = 1

API replica A: GET remaining -> 1
API replica B: GET remaining -> 1
A: SET remaining -> 0, allow
B: SET remaining -> 0, allow

Kết quả: 2 requests được nhận khi chỉ có 1 token.
```

Một backend chung cần **read–refill–decide–decrement** thực hiện nguyên tử theo cùng key, ví dụ qua transaction/script trên data store có semantics phù hợp. Một `GET` rồi `SET` không nguyên tử không đủ.

### Redis làm gì và không làm gì?

Redis có thể lưu state và hỗ trợ **script/operation atomic trên một primary**. Nhưng cần xem:

- Persistence, failover và replica semantics: một vài update có thể bị mất hoặc không sẵn có theo cấu hình.
- Multi-region: gửi mọi request về một region thêm latency; chia state ra các region có thể tạo **over-admission**.
- Hot key: global/tenant phổ biến có thể quá tải một shard.
- Key cardinality: attacker tạo vô số user/IP/key để tiêu thụ RAM.
- TTL: state không cần tồn tại vô hạn; eviction/restart phải có failure policy.
- Time source: nhiều API host với clock lệch; nên quy định nguồn thời gian và monotonicity.
- Atomic script: cần tránh **negative balance, clock rollback** và lỗi làm mất cấu hình.

**Không khẳng định Redis “đúng toàn cầu” chỉ vì mỗi script atomic.** Atomicity cục bộ và tính nhất quán cross-region là hai đặc tính khác nhau.

### Phân loại bảo đảm limiter

| Kiểu triển khai | Ưu điểm | Sai số hoặc điểm yếu |
| --- | --- | --- |
| Per-process local bucket | Rất nhanh, ít phụ thuộc | Tổng phép nhận tăng khi scale replicas |
| Shared regional limiter | Kiểm soát gần với budget vùng | Regional outage/hot key |
| Quota phân bổ theo vùng | Tránh request cross-region mỗi lần | Có thể vượt giới hạn toàn cục trong thay đổi phân bổ |
| Central authoritative limiter | Quyết định tập trung hơn | Latency, availability và điểm nghẽn |
| Hierarchical limits | Local edge cap + shared tenant budget | Phải quản lý hai ngưỡng, độ lệch và lỗi |

Chọn **độ chính xác yêu cầu**. Một endpoint public có thể chấp nhận sai số nhỏ để ưu tiên availability, trong khi một thao tác thanh toán hoặc tác vụ có chi phí lớn có thể cần reservation bền vững hơn.

## 18. Ví dụ Python: token bucket minh họa

Mục đích đoạn mã là minh họa phép tính và **kiểm tra giả định**. Đây **không phải** limiter production phân tán, không tự bảo vệ nhiều process, không có TTL/IAM và không tích hợp HTTP framework.

### Một bucket cục bộ với đồng hồ monotonic

```python
from dataclasses import dataclass
from threading import Lock
from time import monotonic
import math


@dataclass(frozen=True)
class LimitDecision:
    allowed: bool
    remaining: float
    retry_after_seconds: float


class TokenBucket:
    def __init__(self, capacity: float, refill_per_second: float):
        if capacity <= 0 or refill_per_second <= 0:
            raise ValueError("positive capacity and refill required")

        self.capacity = float(capacity)
        self.rate = float(refill_per_second)
        self.tokens = float(capacity)
        self.last_update = monotonic()
        self._lock = Lock()

    def admit(self, cost: float = 1.0, *, now=None) -> LimitDecision:
        if not math.isfinite(cost) or not (0 < cost <= self.capacity):
            raise ValueError("invalid request cost")

        current = monotonic() if now is None else float(now)
        if not math.isfinite(current):
            raise ValueError("invalid time")

        with self._lock:
            # Không nạp token âm nếu clock thực nghiệm bị lùi.
            elapsed = max(0.0, current - self.last_update)
            self.tokens = min(
                self.capacity, self.tokens + elapsed * self.rate
            )
            self.last_update = max(current, self.last_update)

            if self.tokens >= cost:
                self.tokens -= cost
                return LimitDecision(True, self.tokens, 0.0)

            deficit = cost - self.tokens
            retry_after = deficit / self.rate
            return LimitDecision(False, self.tokens, retry_after)
```

### Tính chất của ví dụ

- Sử dụng `Lock` để tránh race giữa các thread **trong cùng process**.
- Dùng `monotonic()` thay wall clock cho khoảng thời gian cục bộ.
- Hạn chế `cost` dương và không vượt capacity để tránh một request không bao giờ có đủ token.
- Có **burst capacity** và **long-term refill rate** rõ ràng.
- Kết quả bị từ chối không tiêu token, nhưng có thể gây chi phí xử lý request ở bên ngoài limiter.
- `retry_after_seconds` là ước tính theo trạng thái bucket tại thời điểm xét, **không phải bảo đảm** request sau chắc chắn thành công khi có cạnh tranh.

### Giới hạn bảo mật cần nêu

- Một dictionary `key -> TokenBucket` phải có **key cardinality cap, TTL/eviction và concurrency control**; không để attacker tạo vô hạn key.
- Một instance khác có bucket riêng; để có limit toàn service cần store chung hoặc budget phân vùng có căn cứ.
- Test dùng `now` chỉ là injection để kiểm thử; production không lấy `now` do client truyền.
- Không dùng in-memory bucket làm bằng chứng enforce **billing quota** bền vững qua restart.
- Không đưa `Retry-After` dạng float tùy ý ra header mà không xử lý làm tròn/chính sách.
- Authorization vẫn phải chạy; `admit=True` không có nghĩa được phép đọc object.

### Dùng trong API cần gì thêm?

```text
trusted identity -> normalized rate-limit key
  -> choose route/action cost
  -> local or distributed admission
  -> authz and domain invariants
  -> guarded side effect / job reservation
  -> 429 (when exceeded) + bounded retry information
  -> minimal telemetry

Important:
  endpoint authentication, authorization and storage scoping
  remain separate from the rate-limit decision.
```

## 19. Kiểm thử unit cho token bucket

Các ví dụ sau giả định lớp `TokenBucket` ở trên đã được nhập trong môi trường test. Không nên chạy nguyên trạng trong mọi repository nếu chưa có cách tổ chức module/fixture phù hợp.

```python
import pytest


def test_bucket_allows_initial_burst_only_up_to_capacity():
    bucket = TokenBucket(capacity=3, refill_per_second=1)
    t = bucket.last_update

    assert bucket.admit(now=t).allowed
    assert bucket.admit(now=t).allowed
    assert bucket.admit(now=t).allowed

    denied = bucket.admit(now=t)
    assert not denied.allowed
    assert denied.remaining == pytest.approx(0.0)
    assert denied.retry_after_seconds == pytest.approx(1.0)


def test_bucket_refills_up_to_capacity():
    bucket = TokenBucket(capacity=2, refill_per_second=2)
    t = bucket.last_update
    assert bucket.admit(now=t).allowed
    assert bucket.admit(now=t).allowed

    denied = bucket.admit(now=t)
    assert not denied.allowed

    assert bucket.admit(now=t + 0.5).allowed
    assert bucket.admit(now=t + 0.5).allowed is False
    # Để tránh hiểu nhầm thứ tự: sau hai token ban đầu,
    # 0.5 giây chỉ nạp thêm 1 token.


def test_bucket_rejects_nonfinite_or_oversized_cost():
    bucket = TokenBucket(capacity=3, refill_per_second=1)
    for cost in (-1, 0, float("nan"), float("inf"), 4):
        with pytest.raises(ValueError):
            bucket.admit(cost=cost)


def test_bucket_refill_is_capped():
    bucket = TokenBucket(capacity=5, refill_per_second=1)
    t = bucket.last_update

    assert bucket.admit(cost=5, now=t).allowed
    assert not bucket.admit(now=t).allowed

    later = bucket.admit(cost=5, now=t + 1000)
    assert later.allowed
    assert later.remaining == pytest.approx(0.0)
```

**Ghi chú:** test minh họa cho một instance. Test phân tán thực tế phải xác minh **atomicity khi 100 request đồng thời cùng key**, scaling replicas, failover, clock skew và giới hạn toàn cục. Đừng coi unit test bucket là bằng chứng bảo vệ một API production.

## 20. Distributed policy: key space, state và IAM

Một limiter chung cần bảo vệ chính cơ sở dữ liệu bộ đếm, vì đó là **control plane của availability**.

### Mô hình key có namespace

```text
rate:<environment>:<policy_revision>:<scope_type>:<opaque_scope_id>:<action>

Ví dụ logic:
  rate:prod:p12:tenant:tenant-A:invoice-export

Không nên:
  rate:<raw-user-email>:<raw-authorization-header>
```

Nếu dùng hash/pseudonymous ID để tránh đưa email vào Redis key/log, cần tính đến rủi ro liên kết dữ liệu, key management và cardinality. Một identity ID khó đoán **không thay quyền truy cập** vào Redis.

### Quyền của limiter

- API/workload chỉ được thao tác namespace cần thiết.
- Không cho client hoặc service ít tin cậy tùy tiện `FLUSHALL`, chỉnh limit config hoặc xóa bộ đếm tenant khác.
- Tách identity quản trị policy với producer/checker theo mức rủi ro.
- Log/audit thay ngưỡng quan trọng, nhưng không log raw credential và full user IDs không cần.
- TTL/eviction có chủ đích; không để storage quá tải trở thành đường bypass.
- Giám sát hot keys, số key mới/giây, memory và latency của atomic operations.
- Khi policy có thể chỉnh động, có version, owner, phê duyệt và rollback được kiểm thử.

### Policy drift

Nếu gateway dùng 10 req/s và application dùng 10 req/min theo tài liệu cũ, hành vi sẽ khó dự đoán. Cần **nguồn chính sách rõ ràng, version và quyền thay đổi**, cùng contract test để phát hiện lệch giữa các lớp.

## 21. Limiter thất bại thì fail-open hay fail-closed?

Đây là quyết định **bảo mật và khả dụng**, không có một đáp án cho mọi endpoint.

Nếu Redis bị lỗi và mọi request được phép, một attacker có thể lợi dụng lúc limiter hỏng để tạo tải lớn. Nếu mọi request bị chặn, một lỗi Redis có thể làm dừng cả dịch vụ dù backend còn khỏe.

### Phân loại theo mức nhạy

| Loại thao tác | Khi store limiter không khả dụng | Hướng quyết định |
| --- | --- | --- |
| Endpoint công khai tốn CPU hoặc dễ bị abuse | Không cho allow-all mặc định | Local emergency cap hoặc từ chối có kiểm soát |
| Login/password reset/MFA | Không bỏ bảo vệ brute-force | Chính sách giới hạn dự phòng, kiểm soát phí và UX |
| Export/large query/giải mã hàng loạt | Bảo vệ worker/DB/provider | Local/global guard khác, giới hạn concurrency hoặc tạm ngừng admission |
| Health check/critical control endpoint | Có thể được xử lý với đường riêng có giới hạn | Không để limiter chung chặn hoàn toàn điều khiển an toàn |
| Đọc metadata rất nhẹ của user đã xác minh | Có thể có degraded-mode policy có giới hạn | Quyết định dựa trên capacity và rủi ro |
| Ghi audit/điều tra sự cố bắt buộc | Không được lặng lẽ loại mọi evidence | Có đường durable/reconcile theo policy |

**Nguyên tắc:** không chuyển một lỗi không rõ thành **quyền vô hạn**. Chọn **degraded mode có giới hạn** hoặc từ chối theo class tài nguyên, có deadline và cảnh báo.

### Ví dụ degraded mode

```text
Normal:
  Shared regional limiter -> scoped tenant + action budget
  Plus per-process emergency concurrency limit

Limiter backend unavailable:
  Reject expensive export admissions
  Keep bounded read-only critical requests via local caps
  Keep authn/authz checks mandatory
  Emit minimal outage evidence and alert
  Recover through controlled policy, not global allow-all
```

**Lưu ý:** local caps trên 20 replicas vẫn có thể cộng thành 20 lần ngưỡng cục bộ. Degraded budget phải xét **số replica tối đa**, không khẳng định thay thế hoàn toàn giới hạn toàn cục.

### Cơ chế tránh cascading failure

- Timeout ngắn hợp lý cho limiter store, tránh mọi request chờ Redis vô hạn.
- Circuit breaker/backoff khi dependency lỗi, không retry dồn.
- Bảo vệ worker thread/connection pool của limiter.
- Tách limit key hot hoặc workload nặng khỏi đường điều khiển cần khả dụng.
- Không ghi một event quá lớn cho mỗi 429 để tránh log flood.
- Thử kịch bản failover trước production thay vì chỉ có runbook lý thuyết.

## 22. Multi-region và sai số nhất quán

Khi traffic tới nhiều region, giới hạn toàn cục theo một tenant có thể gặp tradeoff:

- **Central coordination:** dễ kiểm soát ngân sách hơn, nhưng latency và phụ thuộc network.
- **Per-region allowance:** nhanh và chống mất kết nối giữa region, nhưng có thể **over-admit** nếu phân bổ sai.
- **Token leasing:** phân phối quota nhỏ xuống từng region, có reconcile và ràng buộc epoch.
- **Eventual accounting:** thích hợp khi sai số chấp nhận được, không dùng làm bảo đảm tuyệt đối cho hành động nhạy cảm.

### Ví dụ budget chia vùng

```text
Global target: 100 requests/second for tenant A

Region 1 allocated 50/s
Region 2 allocated 50/s

Nếu toàn bộ traffic chuyển tới Region 1 do failover:
  Region 1 vẫn có 50/s trừ khi có cơ chế tái phân bổ,
  hoặc hệ thống có chính sách emergency vượt giới hạn.
```

Nếu mỗi region tự coi mình có 100/s, tổng có thể lên đến 200/s. **Phải viết rõ mức over-admission tối đa chấp nhận được** và điều kiện chuyển vùng, không dùng từ “global” cho một tập local counters độc lập.

### Clock và consistency

Thời gian theo client là dữ liệu không đáng tin. Clock trên nhiều node có thể lệch; một thuật toán dựa vào timestamp cần test **clock skew, rollback, leap/offset change và delay**. Nguồn thời gian nên được thiết kế phù hợp backend; không dùng wall clock cục bộ của từng caller làm authoritative store time mà không phân tích.

## 23. Rate limiting cho GraphQL, search, export và upload

Các API có **chi phí thay đổi lớn giữa request** không nên chỉ giới hạn theo tổng số request.

### GraphQL/search

Một GraphQL query có depth/complexity lớn hoặc search query wildcard không nên có cùng cost với query nhỏ. Cân nhắc:

- Giới hạn query depth/complexity và response size.
- Weighted admission cost tính từ AST/query plan **đã kiểm tra**, không tin cost client khai.
- Timeout và bounded pagination.
- Cache scoped authz và resource version khi cần.
- Per-tenant và per-route/query class budgets.
- Limit DB concurrency/connection pool.

### Upload

Một request duy nhất có thể gửi file rất lớn. Ngoài requests/giây cần:

- Max body size, bytes/giây hoặc upload quota theo tenant.
- Max concurrent uploads và network connections.
- Storage/temp disk quota và scan/parse budget.
- Giới hạn multipart parts và tài nguyên file descriptor.
- Timeout cho client gửi quá chậm (slow upload) theo chính sách.
- Cleanup unfinished upload và staged data sau lỗi.

### Export/batch

- Giới hạn số job **được tạo**, **pending**, **running** và **chi phí thực tế**.
- Không chấp nhận request rồi tạo job trước khi limit check.
- Mỗi job có server-owned ID, actor/action/resource scope và idempotency.
- Job bị hủy/retry phải có lease/fencing, không chạy vô hạn.
- Artifact private, download theo quyền riêng và TTL/retention khác queue.

### Password recovery và notification

Hạn chế tần suất email/SMS và phí provider, nhưng không để attacker lợi dụng target email để khóa tài khoản hoặc phán đoán user tồn tại. Có thể dùng user-independent response và tín hiệu risk với quy trình phục hồi được duyệt.

## 24. Rate limiting và billing/consumption accounting

**Rate limit** thường dựa vào state ngắn hạn, có thể chấp nhận sai số nhỏ. **Billing/quota** liên quan quyền lợi hoặc chi phí, có thể cần tính **chính xác và bền vững** hơn.

Ví dụ: “10.000 API calls/tháng” dùng cho thanh toán không nên phụ thuộc duy nhất vào một Redis token bucket dễ mất state khi failover.

### Tách hai lớp

```text
Admission limiter:
  fast, approximate when acceptable, protects immediate resources

Usage accounting/quota:
  durable, idempotent, reconciled, auditable,
  contractually defined billable events
```

Nếu request được rate limit từ chối, việc tính phí phải theo hợp đồng. Nếu request được nhận nhưng downstream thất bại, quota có hoàn lại không? **Cần định nghĩa trước**, tránh lỗ hổng “gọi lỗi miễn phí” hoặc tranh chấp chi phí.

### Cân nhắc request cost theo dữ liệu thật

Query 100 đối tượng có thể tốn nhiều hơn query 1 đối tượng; nhưng nếu cost được tính sau DB query, limiter không bảo vệ được DB trong giai đoạn nặng nhất. Sử dụng **giới hạn chi phí dự kiến trước**, rồi đối soát/charge sau theo kết quả trong phạm vi được chấp nhận.

## 25. Không biến rate limiting thành denial of service nhắm mục tiêu

Attacker có thể cố đẩy người khác vượt ngưỡng, làm hết budget tenant hoặc khiến một IP NAT bị chặn.

### Các lỗi thiết kế

| Lỗi | Cách attacker lợi dụng | Cách giảm |
| --- | --- | --- |
| Key bằng username tự khai | Gửi failed login cho nạn nhân | Rate theo nhiều tín hiệu, tránh khóa cứng chỉ từ target |
| Key bằng tenantId client | Làm hết quota tenant bất kỳ | Lấy tenant từ verified membership |
| Limit toàn IP công ty quá chặt | Một máy gây ảnh hưởng cả văn phòng | Post-auth per-user/tenant fairness |
| Một global queue không có quota tenant | Tenant A giữ toàn bộ slot | Per-tenant pending/running quotas |
| Retry-After cố định cho mọi client | Hàng nghìn client retry đồng pha | Jitter + bounded retries |
| Per-key state không TTL | Attacker gửi vô số giả identity | State cap, TTL và admission trước key creation |
| 429 response quá chi tiết | Dò ngưỡng/quyền theo account | Phản hồi an toàn, không tiết lộ không cần |
| Endpoint thay key bằng random UUID client | Mỗi request có key mới | Server-derived stable scope |
| Limiter chung có quyền admin rộng | Một service sửa quota tenant khác | IAM, separation of duties, policy audit |
| Giới hạn chỉ ở gateway | Direct origin/legacy bypass | Non-bypassability và downstream guard |

Một policy được xem là an toàn không chỉ khi chặn attacker, mà còn phải có **tỷ lệ false positive chấp nhận được** và không tạo cơ chế attacker dùng để tước dịch vụ người khác dễ dàng.

## 26. Threat modeling cho availability rate limits

### Các câu hỏi STRIDE và lạm dụng tài nguyên

- **Spoofing:** attacker có thể giả IP, account, tenant, service identity hoặc API key để nhận quota mới không?
- **Tampering:** ai có thể xóa counter, đổi threshold, tạo policy bypass?
- **Repudiation:** có evidence ai đã thay quota và tác vụ nào gây overload, mà không log credential không?
- **Information disclosure:** response 429 hoặc key/metric có lộ account tồn tại, tenant ID hoặc traffic volume không?
- **Denial of service:** attacker có thể dùng nhiều key, mở nhiều connection, queue flood hay làm backend limiter chết không?
- **Elevation of privilege:** có thể dùng lỗi limiter hoặc 429 fallback để bỏ authn/authz không?
- **Fairness:** một người dùng hợp lệ có làm cả tenant hoặc NAT bị khóa không?
- **Availability dependency:** limiter có là single point of failure không; có degraded mode không?
- **Lifecycle:** token/identity bị thu hồi thì counter và quota có bị dùng sai không?
- **Distributed consistency:** nhiều region có nhân limit, failover có làm mất state không?

### Ma trận đe dọa

| ID | Kịch bản | Invariant bị đe dọa | Kiểm soát |
| --- | --- | --- | --- |
| R01 | X-Forwarded-For giả | Không giả mạo quota nguồn | Trusted proxy chain, header sanitation |
| R02 | TenantId giả | Không đốt quota tenant khác | Verified tenant/context |
| R03 | Tạo hàng triệu key | Limiter không tự mất RAM | State cap, TTL, edge rate controls |
| R04 | Concurrent requests trên cùng token | Không vượt bucket do race | Atomic update / shared store |
| R05 | Nhiều API replicas | Global budget không bị nhân ngầm | Shared/hierarchical limiter |
| R06 | Failover mất counter | Không allow-all quá mức | Failure policy, bounded local cap |
| R07 | Retry storm sau 429 | Tải giảm chứ không tăng | Retry-After + jitter/budget |
| R08 | Request nhỏ tạo query rất nặng | CPU/DB vẫn được bảo vệ | Weighted cost + DB caps |
| R09 | Job đã nhận chạy vô hạn | Không chiếm worker mãi | Concurrency, deadlines, cancellation |
| R10 | Một tenant chiếm queue | Tenant khác vẫn được phục vụ | Per-tenant quota/fair scheduler |
| R11 | App authz bypass do còn token | Không lộ data | Explicit object/action authz |
| R12 | Limiter outage kéo theo downtime | Critical service có degraded plan | Independent emergency budgets |
| R13 | Endpoint 429 tiết lộ account | Không tạo user enumeration | Response semantics/normalization |
| R14 | Admin thay quota không audit | Không có privilege/policy drift âm thầm | Change control và audit |
| R15 | Direct origin bypass gateway | Bảo vệ không bỏ qua theo alternate route | Origin restriction, app guard |
| R16 | Log mọi request 429 chứa token | Không đưa credential vào log | Structured minimal telemetry |
| R17 | IPv6/source rotation | Không né toàn bộ defense bằng đổi IP | Multi-signal identity + edge controls |
| R18 | Credential stuffing target-based lock | Không bị khóa nạn nhân dễ dàng | Progressive/risk-based controls |

## 27. Bộ kiểm thử chức năng và bảo mật

### Dữ liệu thử

Sử dụng identity và payload **giả**:

- Tenant A có user A1, A2 và workload export A.
- Tenant B có user B1.
- Hai client cùng IP NAT nhưng thuộc các principal khác nhau.
- Một client có nhiều IP, một IP có nhiều client.
- Hai replicas API và Redis/shared store trong môi trường test.
- Endpoint metadata read, search phức tạp, login, export và upload.
- Worker pool có giới hạn pending/running, dependency chậm.
- Giả lập Redis timeout, clock skew, failover, HTTP 429 và Retry-After.

### Ma trận kiểm thử

| ID | Tình huống | Kết quả mong đợi | Bằng chứng |
| --- | --- | --- | --- |
| L01 | N request đúng ngưỡng trong window | Chấp nhận theo policy | Counter + API |
| L02 | Request N+1 trong cùng budget | Từ chối/đợi đúng contract | 429 + no side effect |
| L03 | Token bucket idle lâu | Tích tối đa capacity, không vô hạn | State |
| L04 | 100 concurrent requests cùng key | Không over-admit ngoài guarantee đã định | Shared counter |
| L05 | Boundary fixed window | Sai số/burst đúng kỳ vọng và downstream còn an toàn | Load test |
| L06 | Hai user cùng IP NAT | Không chặn nhầm toàn bộ nếu policy dùng post-auth | User/tenant budget |
| L07 | Header XFF giả | Không tạo quota/IP mới tùy ý | Gateway logs + limiter key |
| L08 | Client giả tenant B | Không tiêu quota B/đọc dữ liệu B | Identity + quota state |
| L09 | API key bị rotate | Quota scope theo principal/policy đúng | Credential/limit store |
| L10 | Attacker tạo nhiều key mới | Bộ nhớ/bộ đếm trong giới hạn | Memory/metrics |
| L11 | Rate limit ở gateway nhưng direct origin | Không bypass kiểm soát và authz | Alternate route E2E |
| L12 | Export rate vượt | Không tạo job/artifact trước khi 429 | Job DB + queue |
| L13 | Export concurrency vượt | Chỉ số job chạy trong cap | Worker state |
| L14 | Job timeout/worker crash | Slot được reconcile không nhân chạy | Lease/fencing |
| L15 | Retry cùng idempotency key | Không tạo job trùng ngoài contract | Job table |
| L16 | 429 có Retry-After | SDK backoff/jitter/budget; không storm | Client + load traces |
| L17 | Redis timeout khi export | Không allow-all hoặc phát job ngoài cap | Failure policy |
| L18 | Redis outage khi read nhẹ | Degraded path giới hạn và authz vẫn chạy | Local counters + API |
| L19 | Redis recovery/failover | Không tạo state không kiểm soát | Counter + failover logs |
| L20 | Multi-region traffic chuyển vùng | Over-admission ≤ mức thiết kế | Region budgets |
| L21 | Cost search phức tạp | Charge theo backend estimate, không bằng request nhẹ | CPU/query metrics |
| L22 | Upload rất lớn nhưng một request | Body/bytes/concurrency limits hoạt động | Upload/staging |
| L23 | Login stuffing nhiều IP | Không làm mất bảo vệ hashing/MFA | Authn cost metrics |
| L24 | Tấn công victim login lockout | Không dễ khóa nạn nhân chỉ bằng username tự khai | UX + risk policy |
| L25 | 429 trên endpoint authn | Không lộ sự tồn tại tài khoản quá mức | Response tests |
| L26 | Policy đổi threshold | Có version/owner và rollback an toàn | Config/audit |
| L27 | 429 flood tạo log | Log pipeline không tự quá tải/lộ token | Audit/log metrics |
| L28 | Một tenant noisy neighbor | Tenant khác giữ SLO theo mục tiêu | Multi-tenant load |
| L29 | Policy DENY nhưng còn quota | Vẫn DENY, không bytes/link | Authz + storage |
| L30 | Worker nội bộ lặp gọi dependency | Bị budget nội bộ và circuit breaker bảo vệ | Workload/DB |
| L31 | Client hủy request sau reserve | Accounting/slot không leak hoặc refund sai | Reservation ledger |
| L32 | Retry vượt deadline | Không tiếp tục vô hạn | Client/queue metrics |

### Given–When–Then

```text
Given: Tenant A có token bucket còn 1 token.
When: 50 requests được xử lý đồng thời trên nhiều API replicas.
Then: Chỉ số requests được admit tuân giới hạn và sai số đã định.
And: Không dùng GET rồi SET không atomic để tạo 50 ALLOW.

Given: User A thuộc tenant A, không có quyền đọc hóa đơn B1.
When: A có đủ rate-limit tokens và gửi request B1.
Then: Authorization vẫn DENY.
And: Không có bytes, signed URL hoặc artifact B1.

Given: Export worker đã chạy tối đa số job của tenant A.
When: Tenant A tạo thêm yêu cầu export.
Then: Job được từ chối hoặc xếp vào queue bounded theo policy.
And: Tenant B vẫn có khả năng được phục vụ theo fairness target.

Given: Limiter backend không truy cập được.
When: User yêu cầu export đắt tiền.
Then: Hệ thống dùng degraded policy bảo vệ tài nguyên hoặc từ chối.
And: Không tự chuyển sang allow-all hoặc bỏ kiểm tra quyền.
```

## 28. Test Python minh họa cho không tạo side effect

Đoạn dưới là pseudocode pytest. Test production phải sử dụng API, job store và limiter thật hoặc contract fake đủ rõ.

```python
# Pseudocode: các fixture, exception và type chưa được định nghĩa.
def test_rejected_export_creates_no_job(
    export_api, tenant_a, limiter, job_store, queue
):
    limiter.exhaust_budget(
        principal=tenant_a,
        action="invoice:export",
    )
    jobs_before = job_store.count_for_tenant(tenant_a.id)
    messages_before = queue.count_messages()

    response = export_api.request_export(
        principal=tenant_a,
        invoice_ids=["A1"],
    )

    assert response.status_code == 429
    assert job_store.count_for_tenant(tenant_a.id) == jobs_before
    assert queue.count_messages() == messages_before


def test_wrong_tenant_header_does_not_spend_victim_budget(
    api, user_a, limiter
):
    before_b = limiter.remaining("tenant-B", "invoice:search")
    api.search(
        authenticated_user=user_a,
        headers={"X-Tenant-Id": "tenant-B"},
        query="fake",
    )
    after_b = limiter.remaining("tenant-B", "invoice:search")

    assert after_b == before_b


def test_limiter_timeout_does_not_turn_export_into_allow_all(
    api, limiter, job_store, authorized_export_user
):
    limiter.simulate_timeout()
    before = job_store.count()

    response = api.create_export(
        principal=authorized_export_user,
        invoices=["A1"],
    )

    assert response.is_rejected_or_controlled_degraded()
    assert job_store.count() == before
```

**Giới hạn:** `is_rejected_or_controlled_degraded()` là helper giả, không có trong HTTP client thông thường. Kiểm thử thật phải định nghĩa policy chính xác. Đặc biệt, test per-process token bucket **không chứng minh** consistency phân tán hoặc IAM data-path.

### Kiểm thử hiệu năng và hỗn hợp tải

Chạy ít nhất các dạng:

- Burst ngắn trên key đơn và nhiều key.
- Sustained load đủ dài để thấy refill/stability.
- Tenant lớn hợp lệ song song với tenant gây quá tải.
- Request nhẹ trộn với export/search đắt.
- Traffic tăng nhanh khi autoscaling/failover.
- Dependency chậm, Redis failover, network partition và worker crash.
- Client retry theo SDK thực tế, không chỉ curl một lần.
- 429 high-cardinality và quan sát memory/CPU của limiter store.

Đo **độ trễ P95/P99 và tỷ lệ thành công của luồng hợp lệ**, không chỉ số request đã chặn. Một limiter chặn 99% traffic nhưng chặn luôn mọi user thật là thiết kế thất bại.

## 29. Quan sát, audit và SLO

Rate limiting phải được quan sát đủ để phân biệt **bị abuse**, **capacity thiếu**, **cấu hình sai** và **incident ở dependency**.

### Metrics gợi ý

| Metric | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| Allowed/denied requests theo policy/action | Biết ngân sách có tác động | Không đặt raw user/token vào label |
| 429/503 rate | Phân biệt caller over-budget và service overload | Xem theo route class và môi trường |
| Limiter decision latency | Limiter có làm chậm API không | P95/P99 và timeout |
| Limiter backend errors | Redis/sidecar/policy unavailable | Alert trước khi mất năng lực |
| Tokens/remaining distribution | Ngưỡng có phù hợp không | Dùng aggregated/bucketed data |
| Concurrent jobs/pending queue | Bảo vệ worker và fairness | Phân bố tenant theo cách không lộ PII |
| Retry amplification | Một logical operation tạo bao nhiêu attempts | Client/SDK behavior |
| Rate-limit false positives | Tác động lên traffic hợp lệ | Xem incident, support và SLO |
| Resource usage | CPU, DB pool, I/O, memory, disk | Đối chiếu hiệu quả thực tế |
| Per-tenant fair share | Noisy neighbor có chiếm pool không | Bảo vệ ID/tenant metadata |
| Policy change events | Ai đổi ngưỡng và khi nào | Audit control plane, không log credential |
| Cost/usage reconciliation | Budget admission so với consumption | Không dùng Redis counter làm billing source duy nhất |

### Một event đã lọc

```json
{
  "event_type": "request.admission.denied",
  "event_id": "evt-opaque-931",
  "occurred_at": "2026-12-03T04:00:00Z",
  "workload_ref": "billing-api/prod",
  "request_ref": "req-opaque-331",
  "scope_type": "verified-tenant",
  "scope_ref": "tenant-pseudonymous-A",
  "action": "invoice:export",
  "policy_revision": "rate-p12",
  "decision": "RATE_LIMITED",
  "reason_code": "BURST_BUDGET_EXCEEDED",
  "retry_after_seconds": 5
}
```

Không log `Authorization`, raw API key, password, raw query hoặc signed URL. Một `scope_ref` vẫn có thể là dữ liệu nhạy cảm; phân quyền truy vấn và retention thích hợp.

### Cảnh báo và SLO

- Alert nếu tỷ lệ 429 tăng đột ngột ở luồng hợp lệ, đặc biệt sau thay policy.
- Alert khi limiter backend lỗi, timeout, memory hoặc key growth vượt ngưỡng.
- Alert khi queue/concurrency vẫn vượt SLO dù rate limit không báo.
- SLO theo **user journey**, ví dụ đọc hóa đơn hợp lệ vẫn hoàn tất trong ngưỡng, không chỉ CPU còn thấp.
- Giám sát **error budget và rollback trigger**, tránh bật unlimited toàn bộ khi thấy 429 bất thường.

## 30. Vận hành thay đổi giới hạn an toàn

### Rollout theo pha

1. **Inventory:** liệt kê endpoint, actor, capacity, dependency và các đường bypass.
2. **Shadow mode:** tính decision không chặn (nếu có khả năng vận hành an toàn), đo phân phối và false positive; bảo vệ riêng đường nhạy cảm khi cần.
3. **Chọn policy có owner:** thuật toán, key, refill/burst, cost, concurrency, failure behavior, thời hạn review.
4. **Load test:** burst, concurrent, mixed traffic và failure injection trên môi trường đại diện.
5. **Canary rollout:** bật một phần traffic/tenant, quan sát SLO và fairness.
6. **Enforce + monitor:** xem 429, queue, downstream pool, retry amplification và resource usage.
7. **Hỗ trợ client:** contract 429/Retry-After, backoff/jitter, idempotency.
8. **Tune có căn cứ:** sửa key/threshold theo dữ liệu, không chỉ tăng ngưỡng khi có ticket.
9. **Review các đường phụ:** direct origin, cron, worker, admin tools, backup jobs, third-party.
10. **Diễn tập outage:** Redis unavailable, region failover, clock skew, stale counter, cache eviction.

### Quy trình rollback

Nếu ngưỡng quá chặt khiến user hợp lệ không hoạt động:

- Xác định **policy version và endpoint** gây ảnh hưởng.
- Thay đổi có giới hạn và kiểm tra owner/approval.
- Ưu tiên **khôi phục ngưỡng đã kiểm thử** hoặc mở riêng scope hợp lệ, không tắt mọi limiter.
- Giữ worker concurrency, IAM và authz trong lúc sửa rate policy.
- Theo dõi tác động downstream sau rollback; tăng limit không tạo thêm capacity tự động.
- Ghi sự kiện thay đổi policy và lý do.

**Không khuyến nghị “tạm cho tất cả allow”** trên toàn hệ thống như một cách rollback vô thời hạn.

## 31. ADR minh họa: rate limiting cho SaaS hóa đơn

```yaml
# ADR minh họa, không phải cấu hình production.
decision_id: ADR-AVAILABILITY-RATE-003
title: layered-rate-limits-for-multi-tenant-invoice-saas
status: proposed
objectives:
  - protect-availability-under-abuse
  - preserve-tenant-fairness
  - prevent-expensive-request-amplification
trust_boundaries:
  - untrusted-client-to-edge
  - edge-to-authenticated-api
  - api-to-job-store-and-queue
  - worker-to-database-storage-and-providers
policies:
  - pre-auth-ip-connection-and-request-size-limits
  - verified-tenant-per-action-token-buckets
  - per-user-authentication-abuse-controls
  - bounded-export-pending-and-running-jobs
  - downstream-query-and-provider-budgets
  - explicit-authorization-independent-of-rate-limits
algorithm_choices:
  ingress: layered-edge-controls
  api: token-bucket-for-bursty-actions
  long_running_jobs: concurrency-plus-queue-cap
  heavy_search: weighted-admission-plus-query-timeout
identity_sources:
  - verified-principal
  - authoritative-tenant-membership
  - trusted-proxy-source-ip
distributed_consistency:
  - atomic-regional-bucket-updates
  - documented-multi-region-overadmission-bound
failure_behavior:
  - protect-expensive-work-when-limiter-unavailable
  - bounded-degraded-policy-for-critical-light-reads
  - never-bypass-authn-or-authz
client_contract:
  - 429-with-appropriate-retry-guidance
  - backoff-with-jitter
  - bounded-retries-and-idempotency
verification:
  - concurrent-atomicity-tests
  - spoofed-ip-and-tenant-tests
  - redis-outage-and-failover-tests
  - noisy-neighbor-load-tests
  - no-side-effects-on-rejection-tests
  - worker-concurrency-and-retry-tests
residual_risks:
  - distributed-botnets-and-identity-rotation
  - approximate-cross-region-accounting
  - privileged-limiter-store-compromise
  - false-positives-from-shared-nat-ip
owners:
  - platform-team
  - security-team
  - billing-service-owner
```

Một ADR không tự chứng minh policy đã được enforce. Cần đối chiếu edge/gateway/backend, store configuration, worker scheduling, IAM, SDK retry và test thực tế.

## 32. Bài thực hành: bảo vệ API export trước noisy neighbor

**Bối cảnh:** SaaS hóa đơn có 50 tenants, API gateway, Redis, DB, queue và 8 export workers. Mỗi export đọc nhiều file, tạo ZIP và gửi email. Gateway có fixed-window 100 request/phút/IP. User trong cùng văn phòng chia sẻ NAT. Worker nhận `jobId` nhưng service account có quyền đọc toàn storage. Một tenant có bot liên tục tạo account mới và phát request export; mỗi 429 khiến SDK retry ngay. Khi Redis lỗi, code trả `ALLOW`. Queue không giới hạn độ dài, còn log chứa raw bearer token trong `Authorization`.

### Yêu cầu

1. **Vẽ DFD và trust boundary** từ client qua edge, authn, API, job, worker đến DB/storage/email.
2. **Liệt kê ít nhất mười vấn đề**: IP NAT, account rotation, fixed-window boundary, Redis outage allow-all, queue vô hạn, missing concurrency cap, SDK retry storm, shared worker IAM, log token, thiếu endpoint cost.
3. **Định nghĩa SLO và resource budget**: sự công bằng giữa tenant, max pending/running, query timeout và thao tác ưu tiên.
4. **Chọn key:** pre-auth IP budget và post-auth verified tenant + action/user budget; giải thích cách chống header giả.
5. **So sánh thuật toán:** fixed window, sliding window và token bucket; nêu ngưỡng/burst phải rút từ load test chứ không lấy số ví dụ.
6. **Thiết kế layered control:** gateway IP/connection, API tenant action, queue capacity, worker concurrency, storage/provider cap.
7. **Viết HTTP contract 429 và Retry-After**, chiến lược SDK retry có jitter, deadline và idempotency.
8. **Thiết kế Redis failure policy** không mở vô hạn export nhưng vẫn bảo vệ đường nhẹ quan trọng theo policy.
9. **Xây test matrix ≥ 12 ca** gồm concurrent race, NAT, tenant giả, direct origin, key cardinality, queue side effects, worker crash, Redis outage và multi-region failover.
10. **Phân tích residual risk**: botnet, actor tạo nhiều tài khoản, chi phí estimate sai, false positive, quyền máy của worker và data leak độc lập với rate limit.
11. **Viết ADR** có owner, policy version, khả năng rollback và evidence nghiệm thu.

### Gợi ý lời giải

- Chuyển từ chỉ IP fixed-window sang **nhiều ngân sách phân tầng**; không trừng phạt vô cớ nhiều nhân viên cùng NAT.
- Sử dụng **verified tenant/action** sau xác thực; không lấy tenant từ request body/header.
- Chặn tạo export **trước khi enqueue**, thêm pending/running caps và thời hạn job.
- 429 không tạo job hay artifact; client backoff + jitter + bounded retry, POST có idempotency.
- Khi Redis lỗi, **không allow-all export**; có local/emergency budgets hoặc dừng admission theo policy.
- Enforce IAM và object authorization tại worker/storage; rate limiter không có tác dụng thay quyền.
- Test cùng key trên nhiều replicas để phát hiện lost update; quan sát fairness/SLO dưới tải hỗn hợp.
- Không log raw token, không dùng metric labels với user email, tenant raw ID hay mỗi request ID.

## 33. Những hiểu lầm thường gặp

**“Rate limiting là chống DDoS hoàn chỉnh.”** Không. Attacker phân tán có thể bão hòa mạng/proxy trước ứng dụng; cần edge/provider mitigation, capacity và nhiều lớp.

**“Đã có rate limit thì không cần authorization.”** Sai. Request hợp quota vẫn có thể là đọc dữ liệu trái quyền.

**“60 request/phút nghĩa là mỗi giây chỉ một request.”** Không đúng với fixed window hoặc token bucket; burst phụ thuộc thuật toán.

**“Đặt limiter chỉ ở gateway là đủ.”** Không nếu direct origin, worker, cron hoặc dependency có đường bypass hay cost amplification.

**“IP là người dùng.”** Không. NAT, mạng di động, botnet và IPv6 khiến IP không đại diện đáng tin cho một cá nhân.

**“Redis atomic script nghĩa là giới hạn toàn cầu chính xác.”** Không nếu multi-region, failover, state loss hoặc budget theo replica.

**“Limiter lỗi thì luôn phải fail open để giữ availability.”** Rủi ro abuse tăng. Cần chính sách degraded mode theo mức nhạy và capacity.

**“Limiter lỗi thì phải chặn mọi request của mọi endpoint.”** Có thể gây tự DoS cho đường quan trọng; có thể dùng local safety cap và phân loại tác vụ.

**“429 nên được retry ngay vì là lỗi tạm thời.”** Retry ngay đồng bộ có thể làm tải xấu hơn; dùng Retry-After, backoff/jitter và budget.

**“Một request luôn có cùng chi phí.”** Không với export, search, GraphQL, upload và mật mã; cần cost/complexity limit.

**“Token bucket bảo đảm không có hơn B job đang chạy.”** Không. Bucket giới hạn admission/burst, không phải số job sống; cần concurrency cap.

**“Một actor tiêu hết quota thì chắc chắn là attacker.”** Không. Có thể là batch hợp lệ hoặc retry bug; xem context và false positives.

**“Chỉ cần tăng ngưỡng để xử lý ticket 429.”** Tăng limit có thể quá tải backend; phải dựa trên metrics/capacity và policy version.

**“Quotas có thể tính tiền trực tiếp từ counter RAM.”** Không đáng tin khi restart/failover hoặc cần tính toán chính xác; accounting cần durability và reconcile.

## 34. Checklist thiết kế Rate limiting trước triển khai

- [ ] Đã xác định tài sản cần bảo vệ: CPU, DB, worker, queue, IO, storage, provider, login và audit.
- [ ] Có threat model cho bot chưa xác thực, tenant noisy neighbor, actor hợp lệ gây tải, botnet và service lỗi retry.
- [ ] Có SLO/capacity test làm căn cứ đặt ngưỡng, không dùng con số theo thói quen.
- [ ] Đã phân biệt rate, quota, concurrency, connection, request size, backpressure và load shedding.
- [ ] Mỗi chính sách có owner, policy version, action/resource class, key, algorithm, burst/refill và failure behavior.
- [ ] Pre-auth budget giảm chi phí parser/authn, post-auth budget dùng principal/tenant/workload đã xác minh.
- [ ] Không tin `X-Forwarded-For`, `X-Tenant-Id`, `userId` hoặc `isAdmin` tự khai; proxy chain và header sanitation rõ.
- [ ] IP/NAT/IPv6/account rotation được đánh giá để tránh false positive và bypass.
- [ ] Tài khoản bị nhắm mục tiêu không dễ bị khóa cứng vô thời hạn qua failed login giả.
- [ ] Đã chọn fixed/sliding/token/leaky bucket theo burst, độ chính xác, state và capacity thật.
- [ ] State limiter cập nhật atomic khi cần, có test concurrency nhiều replicas.
- [ ] Time source, clock skew, key cardinality, TTL/eviction và Redis hot key có chính sách.
- [ ] Multi-region limit có sai số/over-admission và failover contract được diễn đạt rõ.
- [ ] Redis/limiter backend unavailable có degraded mode hoặc reject có kiểm soát, không allow-all không chủ đích.
- [ ] Limiter không tạo shared single point of failure không có phương án ứng phó.
- [ ] Gateway/origin/legacy route/worker đều được review chống bypass.
- [ ] Rate limit không thay object-level authorization, verified identity hoặc IAM least privilege.
- [ ] Endpoint đắt có weighted admission, query/size/depth caps và timeout.
- [ ] Queue có max pending, worker có max concurrent, cancellation/lease/reconcile.
- [ ] Đối với rejected request, không sinh job, signed URL, artifact hoặc side effect trái hợp đồng.
- [ ] HTTP response phân biệt 429 với 401/403/503 và có retry guidance khi phù hợp.
- [ ] Client SDK dùng exponential backoff + jitter, retry budget/deadline, idempotency cho POST cần thiết.
- [ ] Usage billing/quota bền vững tách khỏi admission state gần đúng khi có nhu cầu chính xác.
- [ ] Có metrics tỷ lệ 429, Redis errors, request latency, backend load, job queue và false positives.
- [ ] Log/trace không chứa raw user data, API key, token, signed URL hoặc label cardinality cao.
- [ ] Có security audit về thay ngưỡng và quyền quản trị limiter, không cấp app quyền xóa/quản trị toàn bộ store.
- [ ] Có test dương cho burst hợp lệ và test âm cho over-limit, spoof, direct origin, policy outage, retry storm.
- [ ] Test đo ảnh hưởng tới tenant khác và user hợp lệ trong mixed load; không chỉ tỉ lệ request bị chặn.
- [ ] Các đường chưa được kiểm chứng ghi `UNKNOWN` với owner, không tự đánh dấu PASS.
- [ ] Có ADR, rollback theo policy version và trigger review khi đổi endpoint, worker, capacity, region, SDK hoặc dependency.

## Kết luận

**Rate limiting** là một công cụ thiết kế **availability** bảo vệ ngân sách tài nguyên và phân chia công bằng năng lực xử lý, đồng thời giảm tác động của lạm dụng API và những request có chi phí lớn. Một chính sách tốt phải đi từ **SLO, threat model, chi phí thực thi, trust boundary và danh tính đã xác minh**, rồi mới chọn thuật toán fixed/sliding window, token/leaky bucket và ngưỡng phù hợp. Cần kết hợp nhiều lớp **edge → API → domain action → queue/worker → dependency**, cộng với **concurrency, quota, timeout, retry/backoff, idempotency và kiểm soát lỗi phân tán**. Rate limiting **không thay authentication/authorization**, không loại bỏ DDoS hay đảm bảo availability một mình; nó phát huy giá trị khi được thực thi không thể bypass, có degraded-mode an toàn, được kiểm thử dưới tải thực và quan sát tác động tới người dùng hợp lệ. Trong Secure Design Principles, đây là sự kết hợp của **least privilege, secure defaults, fail secure, complete mediation, minimized sharing và defense in depth** để hệ thống hoạt động bền bỉ ngay cả khi một bên gửi lượng yêu cầu vượt nhu cầu chính đáng.
