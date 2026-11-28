# Xây dựng ngân sách thời gian cho kết nối, xử lý và toàn bộ tác vụ

Một API có thể nhanh trong môi trường phát triển nhưng thường xuyên hết thời gian chờ khi đi qua mạng, gateway, tầng xác thực, database và những dịch vụ phụ thuộc. Nguyên nhân không nhất thiết là một hàm xử lý chậm. Từng tầng có thể tự đặt timeout, retry, chờ connection pool hoặc xếp hàng; vì thế **thời gian từ lúc client bắt đầu đến khi nhận đủ phản hồi** có thể dài hơn nhiều so với thời gian handler của riêng backend.

Giả sử ứng dụng bán hàng chỉ muốn người dùng chờ tối đa **5 giây** để xác nhận đơn hàng. Nếu client, gateway, Orders Service và Inventory Service đều đặt timeout 10 giây mà không phối hợp, hệ thống **không bảo đảm** được lời gọi kết thúc trong 5 giây. Nếu gateway đã đóng kết nối nhưng backend vẫn ghi đơn, client còn có thể hiểu nhầm rằng giao dịch thất bại và gửi lại.

Cần xây dựng **ngân sách thời gian (time budget)** cho toàn bộ hành trình: một giới hạn chờ tổng có chủ đích, các giới hạn thành phần, thời gian dự phòng, cơ chế truyền deadline qua từng hop, chính sách retry và cách diễn giải **kết quả chưa chắc chắn** khi request có side effect.

Bài học **“Xây dựng ngân sách thời gian cho kết nối, xử lý và toàn bộ tác vụ”** thuộc chương **Độ tin cậy và hành vi khi có sự cố** trong module `INTEGRATION_API_FUNDAMENTALS`. Nội dung tiếp cận timeout và deadline như **một phần của hợp đồng giao tiếp API** — gắn với mô hình HTTP request–response, bảo mật, độ tin cậy, hiệu năng và tích hợp giữa các hệ thống — chứ không chỉ là vài con số cấu hình.

Sau bài học, bạn cần có khả năng:

1. Phân biệt **latency**, **timeout**, **deadline**, **remaining budget**, **SLO** và thời hạn nghiệp vụ.
2. Nhận diện các pha DNS, TCP, TLS, gửi body, gateway, queue, handler, DB, downstream và tải response.
3. Thiết kế ngân sách tổng rồi phân bổ theo thời gian còn lại thay vì reset timeout ở mỗi tầng.
4. Tính toán chi phí của fan-out, retry, backoff, kết nối lại và công việc đã xếp hàng.
5. Xử lý đúng timeout, cancellation, rollback và trạng thái giao dịch có thể đã commit.
6. Thiết kế API bất đồng bộ, telemetry, lỗi HTTP và kiểm thử xuyên tầng.

## 1. “Timeout 5 giây” là một phát biểu chưa đủ

Trước khi ghi cấu hình, cần trả lời:

- **Ai** đặt giới hạn: client, gateway, service, database hay worker?
- **Bắt đầu tính lúc nào:** trước DNS, sau khi kết nối, khi body đến đủ hay khi vào handler?
- **Kết thúc lúc nào:** khi có status line, byte đầu tiên hay khi đã tải đủ body?
- **Phạm vi:** một attempt, một RPC, toàn bộ retry hay một workflow chạy nhiều phút?
- **Hành vi khi hết hạn:** ngừng chờ, hủy operation, trả HTTP lỗi, rollback hay tiếp tục nền?
- **Độ chắc chắn:** client có thể biết giao dịch đã xảy ra hay chưa?

Một phát biểu rõ hơn:

> Client dành tối đa 5 giây cho lời gọi đồng bộ tính từ khi bắt đầu thao tác. Mọi attempt nằm trong deadline này. Gateway và backend dùng thời gian còn lại sau khi trừ dự phòng cần thiết. Nếu phản hồi không đến kịp với thao tác ghi, client đối soát bằng idempotency key hoặc tài nguyên trạng thái, không tự kết luận chưa ghi.

Các con số ở đây **chỉ là ví dụ thiết kế**, không phải thời hạn chuẩn của HTTP.

### Các khái niệm chính

| Thuật ngữ | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Latency** | Thời gian thực tế đã trôi qua | Request hoàn tất sau 740 ms |
| **Timeout** | Mức chờ tối đa của một thao tác hoặc tầng | Connect timeout 500 ms |
| **Deadline** | Mốc thời gian cuối cho một phạm vi công việc | Kết thúc chờ trong 5 giây |
| **Remaining budget** | Khoảng thời gian còn lại đến deadline | Sau 1,5 giây còn 3,5 giây |
| **Per-attempt timeout** | Mức chờ cho một lần thử riêng | Mỗi attempt tối đa 800 ms |
| **End-to-end deadline** | Giới hạn của toàn bộ lời gọi gồm cả retry | Tổng không quá 5 giây theo cơ chế kiểm soát |
| **Idle timeout** | Giới hạn không hoạt động giữa các sự kiện/byte | Không nhận byte mới trong 20 giây |
| **SLO** | Mục tiêu chất lượng trong một khoảng đánh giá | 99% yêu cầu đọc dưới ngưỡng đặt ra |
| **Job deadline** | Thời hạn công việc có thể chạy sau HTTP request | Export job hoàn tất trong khung đã công bố |

**Timeout là cơ chế ngừng chờ; deadline là ranh giới điều phối; SLO là mục tiêu chất lượng.** Không nên dùng ba từ này thay nhau.

## 2. Tách timeline từ góc nhìn của client

Xét một lời gọi tạo đơn:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <redacted-access-token>
Content-Type: application/json
Idempotency-Key: create-order-7821

{
  "customerId": "cus_104",
  "items": [{"sku":"SKU-RED-01","quantity":2}]
}
~~~

Một hành trình thường có:

~~~mermaid
flowchart LR
    A["DNS / connection pool"] --> B["TCP / TLS nếu cần"]
    B --> C["Gửi request body"]
    C --> D["Gateway / auth / route"]
    D --> E["Queue / admission"]
    E --> F["Orders handler"]
    F --> G["Inventory / DB"]
    G --> H["Commit + response"]
    H --> I["Client nhận đủ body"]
~~~

Các bước có thể chồng lấp: HTTP/2 tái sử dụng kết nối và ghép kênh; upload streaming có thể được xử lý trước khi body đến hết; một số downstream được gọi song song. Sơ đồ vẫn hữu ích để nhắc rằng **request latency không chỉ bằng handler duration**.

Ví dụ về một request hoàn tất sau 2.470 ms:

| Giai đoạn trên đường thực thi minh họa | Thời gian |
| --- | ---: |
| Lấy kết nối + thiết lập TCP/TLS | 180 ms |
| Gửi request | 80 ms |
| Gateway auth/routing | 70 ms |
| Queue backend | 260 ms |
| Orders logic và đọc dữ liệu | 380 ms |
| Inventory/DB nằm trên critical path | 1.100 ms |
| Commit/serialize/nhận response | 400 ms |
| **Tổng** | **2.470 ms** |

Bảng giả định các pha **không chồng lấp** để minh họa. Khi có fan-out, tính critical path thay vì cộng mọi span ghi nhận riêng lẻ.

### Vì sao handler đo 300 ms nhưng client chờ vài giây?

Chênh lệch có thể nằm ở DNS, TLS, connection pool, gateway, network, xếp hàng, lock DB, body transfer hoặc response buffering. Dashboard của một service không thể đại diện cho trải nghiệm end-to-end nếu các pha khác chưa được đo.

## 3. Một ngân sách tổng, nhiều phần dành cho những việc khác nhau

Với **5.000 ms** cho một lời gọi, một dự kiến phân bổ:

| Thành phần | Ngân sách tham khảo |
| --- | ---: |
| DNS/connection/TLS/pool | 500 ms |
| Upload + gateway | 350 ms |
| Queue/admission | 300 ms |
| Auth, kiểm tra dữ liệu và đọc Orders | 700 ms |
| Downstream nằm trên critical path | 1.700 ms |
| Commit và tạo response | 750 ms |
| Truyền response và dự phòng | 700 ms |
| **Tổng** | **5.000 ms** |

**Đây là ngân sách dự kiến, không phải bảy đồng hồ tự reset.** Giai đoạn nhanh có thể nhường thời gian cho giai đoạn chậm, miễn còn ngân sách tổng và không vượt trần an toàn của từng operation.

Ví dụ:

~~~text
Deadline tổng:                           5.000 ms
Đã dùng cho kết nối, gateway:              900 ms
Còn lại:                                 4.100 ms
Queue + đọc dữ liệu dùng thêm:              800 ms
Còn lại:                                 3.300 ms
Giữ reserve cho commit/response:            400 ms
Ngân sách usable tối đa cho downstream:   2.900 ms
~~~

### Công thức tổ chức

Với tổng ngân sách `B`, thời gian đã dùng `E` và phần dự phòng `R`:

~~~text
remaining = max(0, B - E)
usable_for_next_step = max(0, remaining - R)
~~~

Không nhất thiết đặt mọi timeout thành đúng `usable_for_next_step`. Một RPC có giới hạn riêng nhỏ hơn để tránh giữ tài nguyên quá lâu.

### Reserve quan trọng ở đâu?

Có thể cần reserve cho:

- Hoàn tất transaction hoặc ghi nhận trạng thái xử lý.
- Serialize, gửi response và đi qua gateway.
- Cleanup/cancellation khi phù hợp.
- Trả một phản hồi có cấu trúc thay vì bị cắt kết nối đột ngột.
- Ghi nhận idempotency và correlation.

Reserve **không bảo đảm** rollback side effect đã gửi ra ngoài.

## 4. Deadline phải xuyên tầng, không reset ở mỗi hop

Cấu hình dễ gây lỗi:

~~~text
Client total timeout:          5 s
Gateway upstream timeout:     5 s
Orders RPC timeout:           5 s
Inventory per-attempt timeout: 5 s
Inventory retries:            3
~~~

Nếu Orders retry Inventory ba lần tuần tự, chỉ một nhánh phụ thuộc có thể vượt xa deadline client. Khi client đã bỏ cuộc, backend vẫn có thể tạo thêm tải.

Hướng thiết kế:

~~~text
Client end-to-end deadline: 5 s
    ↓  trừ thời gian đã trôi và reserve
Gateway upstream budget: <= thời gian còn lại
    ↓
Orders processing budget: <= thời gian còn lại
    ↓
Inventory attempt: <= min(per-attempt cap, remaining - reserve)
~~~

**Từng hop phải tính thời gian còn lại từ cùng một ý định deadline**, không tự cấp lại toàn bộ 5 giây mới.

Một hệ thống không thể hứa tất cả tiến trình dừng đúng từng mili giây khi deadline đến: kernel scheduling, GC pause, network và dependency không hỗ trợ cancellation vẫn có thể gây trễ. Contract nên mô tả **khi nào thành phần ngừng chờ, cách thông báo và SLO**, không khẳng định có rollback tức thì.

## 5. SLO, percentile và timeout khác nhau ra sao?

Ví dụ một SLO:

~~~text
99% GET /v1/orders/{id} hợp lệ
hoàn tất response trong 800 ms
được đo ở public gateway
trong cửa sổ đánh giá được công bố.
~~~

Đây chỉ là **ví dụ**, chưa phải SLO của một sản phẩm thực tế. Muốn dùng phải nói rõ:

- Mẫu số là tất cả request hay chỉ request hợp lệ?
- Đo tại client, gateway hay handler?
- Đếm tới TTFB hay đủ body?
- Có gồm cold connection?
- Tính phân vị trên từng region hay tất cả?
- Timeout và lỗi được tính vào chỉ tiêu nào?

### Hiểu p50, p95, p99

Nếu `p99 = 1,6 s`, đa số mẫu trong tập đo nằm dưới hoặc quanh ngưỡng đó, nhưng vẫn có **đuôi trễ hơn**. p99 không phải thời gian tối đa được cam kết. Một timeout đặt quá thấp sẽ cắt nhiều request hợp lệ; quá cao sẽ giữ tài nguyên và làm tăng tail latency dưới tải lớn.

Chọn timeout nên cân nhắc **phân phối latency, chi phí false timeout, tải, mạng, loại operation và ngân sách retry/response**. Không lấy một con số p95 rồi áp vô điều kiện cho mọi route.

### Error budget và time budget

- **Time budget:** số mili giây còn lại của một lời gọi/job.
- **SLO error budget:** số/tỷ lệ vi phạm chất lượng được phép trong cửa sổ đo.

Hai “budget” có đơn vị và ý nghĩa khác nhau. Việc SLO còn error budget không cho phép một request tự ý vượt deadline đã định.

## 6. Ngân sách kết nối: DNS, pool, TCP và TLS

Một HTTP client mới có thể cần:

~~~text
Resolve hostname
  → chờ connection trong pool hoặc tạo socket
  → TCP connect
  → TLS handshake
  → gửi headers/body
  → chờ response headers/body
~~~

Điều kiện thực tế phụ thuộc thư viện và giao thức:

| Pha | Có thể chậm vì | Điều cần làm |
| --- | --- | --- |
| DNS resolution | Resolver, cache miss, DNS timeout | Đo DNS riêng khi thư viện hỗ trợ |
| Pool acquisition | Hết slot, connection leak | Giới hạn thời gian chờ pool và theo dõi saturation |
| TCP connect | Network, backlog, packet loss | Connect timeout rõ |
| TLS handshake | Certificate, network, negotiation | Kiểm tra timeout phù hợp stack |
| Request write | Body lớn, bên nhận không đọc kịp | Write limit/backpressure |
| Response read | Upstream chậm hoặc stream idle | Phân biệt read/idle với total |
| Whole request | Tổng tất cả pha và retry | Deadline end-to-end |

**Connect timeout không mặc nhiên bao gồm toàn bộ DNS và TLS trong mọi thư viện.** Hãy đọc ngữ nghĩa timeout của HTTP client đang dùng, đặc biệt khi kết nối được tái sử dụng.

### Cold và warm connection

Với HTTP keep-alive, HTTP/2 hay HTTP/3, request có thể dùng kết nối có sẵn, không cần handshake mới. Latency trên warm connection có thể thấp hơn nhiều. Test chỉ dùng một connection ấm có thể bỏ sót cold start, pool wait và timeout do kết nối chết.

## 7. Connection pool wait cũng nằm trong thời gian người dùng chờ

Giả sử:

~~~text
Pool chỉ có 20 connection
20 request đang giữ toàn bộ slot
Request thứ 21 đợi 1.200 ms
Backend xử lý thật chỉ 150 ms
→ Tổng ít nhất khoảng 1.350 ms, chưa kể các bước khác
~~~

Backend có thể không thấy request trong 1,2 giây đầu; do đó dashboard backend không thể giải thích latency mà client đo.

Không nên xử lý bằng cách tăng connection pool vô hạn, vì upstream và database cũng có giới hạn. Cần đo **pool acquisition wait, connections in use, pending count, timeouts và leak**.

### Keep-alive connection chết giữa các lần gọi

Kết nối idle có thể bị proxy đóng; client tái sử dụng rồi nhận reset. Cần dùng HTTP client có quản lý pool đúng, phát hiện kết nối lỗi và chỉ retry an toàn. Với POST có side effect, reset kết nối **không bảo đảm** backend chưa nhận request; nếu đã gửi bytes, phải xem kết quả là có thể chưa xác định.

## 8. Upload, download, TTFB và streaming

Một công thức đơn giản hóa:

~~~text
T_total ≈ T_connect + T_upload + T_server + T_download
~~~

Các pha có thể overlap với streaming, nhưng công thức làm rõ vì sao response headers đến nhanh vẫn chưa chứng minh đã nhận đủ dữ liệu.

- **TTFB:** tới byte phản hồi đầu tiên theo điểm đo.
- **Download duration:** thời gian nhận đủ body.
- **Total elapsed:** từ lúc client bắt đầu tới khi kết quả cần thiết sẵn sàng.

### Read timeout đôi khi chỉ là idle timeout

Nếu cấu hình `read_timeout = 2s`, một server gửi một byte mỗi giây có thể giữ kết nối lâu mà không phạm *per-read inactivity timeout* của một số thư viện. Khi cần giới hạn toàn bộ tải xuống, phải có **total deadline** độc lập.

### API streaming cần nhiều loại timeout

Đối với SSE, gRPC streaming, WebSocket hay file download dài:

- Handshake/setup deadline.
- Idle timeout và heartbeat.
- Session lifetime nếu phù hợp.
- Transfer deadline hoặc throughput floor theo use case.
- Cancellation/reconnection.
- Cursor/range/resume để tiếp tục nếu hỗ trợ.

**Heartbeat chỉ chứng minh đường truyền còn hoạt động trong một số điều kiện; không có nghĩa công việc nghiệp vụ đang tiến triển.**

## 9. Queue wait là một phần của ngân sách, kể cả handler chưa chạy

Hàng đợi có thể xuất hiện trước gateway handler, trong thread pool, trước DB connection hoặc trước worker thực thi.

~~~text
Khi ít tải:
  queue = 20 ms, processing = 180 ms → total ≈ 200 ms

Khi quá tải:
  queue = 3.000 ms, processing = 200 ms → total ≈ 3.200 ms
~~~

Vẫn cùng handler 200 ms, nhưng trải nghiệm đã trở nên tệ. Hãy đo **queue age, admission latency, concurrent work, rejected count**.

### Không bắt đầu việc không còn đủ ngân sách

Nếu request đã chờ quá lâu và khi tới lượt xử lý chỉ còn 80 ms, nhưng operation tối thiểu thường cần 500 ms, service có thể từ chối sớm hoặc dùng cơ chế job đã được công bố. Bắt đầu một thao tác ghi nhiều bước khi không thể trả kết quả trong deadline dễ làm tăng **orphan work**.

Ước lượng thời gian chỉ là ước lượng; server cần kết hợp rủi ro nghiệp vụ, khả năng xử lý và chính sách khi quyết định fail fast.

## 10. Database query, lock, transaction và commit có thời gian khác nhau

Một operation có thể gồm:

~~~text
Validate → authorization → SELECT
→ Inventory RPC → UPDATE
→ COMMIT → outbox/event → response
~~~

Các thời gian cần theo dõi:

| Hạng mục | Ý nghĩa |
| --- | --- |
| DB connection wait | Đợi được cấp connection |
| Lock wait | Đợi tài nguyên đang bị transaction khác giữ |
| Query duration | Thời gian thực thi statement |
| Transaction duration | Từ bắt đầu transaction đến kết thúc |
| Commit latency | Thời gian hoàn tất commit |
| Serialization conflict retry | Chi phí chạy lại transaction khi cần |
| External side effect | Gọi đối tác/queue ngoài ranh giới DB transaction |

### Deadline hết trong lúc commit

Không được giả định HTTP timeout hoặc socket close làm database rollback. Có thể transaction đã commit nhưng response chưa được gửi. Cancellation có thể dừng một statement chưa hoàn thành; nó không thể tự đảo một external payment đã xử lý.

Một lệnh cập nhật có điều kiện:

~~~sql
UPDATE orders
SET status = 'confirmed',
    version = version + 1
WHERE id = :order_id
  AND tenant_id = :authorized_tenant_id
  AND status = 'ready'
  AND version = :expected_version;
~~~

Điều kiện giúp tránh ghi vào trạng thái cũ; **idempotency và quản lý transaction** vẫn cần thiết khi có retry và side effect phân tán.

## 11. Fan-out tuần tự và song song cho critical path khác nhau

Giả sử Orders cần gọi ba dịch vụ:

~~~text
Pricing          400 ms
Inventory        700 ms
Shipping quote   500 ms
~~~

- **Tuần tự:** ít nhất khoảng 1.600 ms trên critical path, chưa tính overhead.
- **Song song độc lập:** tối thiểu khoảng 700 ms, cộng coordination/overhead.

~~~mermaid
flowchart LR
    O["Orders"] --> P["Pricing 400ms"]
    O --> I["Inventory 700ms"]
    O --> S["Shipping 500ms"]
    P --> J["Join"]
    I --> J
    S --> J
    J --> R["Response"]
~~~

Không cộng ba span chạy song song rồi gọi đó là latency end-to-end. Tuy vậy fan-out song song tiêu thụ nhiều connection và tải downstream hơn, có thể làm tăng tail latency hoặc khiến một dependency chậm chặn toàn bộ join.

**Không song song hóa các side effect có thứ tự nghiệp vụ bắt buộc** chỉ để giảm latency. Nhiều thao tác ghi cần transaction/saga/compensation rõ, không được thực thi tùy tiện.

## 12. Truyền remaining budget qua các hop

Một mẫu chính sách:

~~~text
Client deadline D
  ↓
Gateway đặt giới hạn <= remaining(D) - edge reserve
  ↓
Orders đặt giới hạn <= remaining - response reserve
  ↓
Inventory attempt <= min(local cap, remaining - reserve)
~~~

### Relative timeout và absolute deadline

**Relative:** thông điệp nội bộ mang `remainingBudgetMs = 1800`. Receiver bắt đầu đếm từ lúc nhận; phải tính đến việc giá trị có thể cũ do thời gian truyền.

**Absolute:** thông điệp mang `deadlineUtc = 2026-11-27T10:00:05Z`. Host nhận có thể tính theo thời gian hiện tại nhưng cần xét clock skew và đồng bộ thời gian.

Không có một cách duy nhất tối ưu cho mọi hạ tầng. Nếu dùng framework có deadline propagation chuẩn, nên tuân theo ngữ nghĩa framework thay vì tự tạo nhiều header dễ bất đồng.

### Quy tắc an toàn

- Trong một tiến trình, dùng **monotonic clock** để đo elapsed.
- Qua hop, chọn giao thức truyền deadline có đơn vị/clock model rõ.
- Receiver áp **min(local cap, caller remaining)** và trừ reserve.
- Không cho client public nâng trần server bằng header tùy ý.
- Nếu remaining không đủ để làm việc hữu ích, từ chối/đổi hướng có kiểm soát.
- Không cho một deadline âm hoặc đã quá hạn âm thầm biến thành một timeout mặc định dài.

## 13. Retry cũng tiêu tốn time budget

Giả sử có **2.800 ms** khả dụng cho Inventory sau khi đã trừ các phần khác:

| Bước | Ngân sách minh họa |
| --- | ---: |
| Attempt 1 | 800 ms |
| Backoff 1 | 150 ms |
| Attempt 2 | 800 ms |
| Backoff 2 | 250 ms |
| Attempt 3 | 650 ms |
| Reserve | 150 ms |
| **Tổng** | **2.800 ms** |

Đây là phân bổ biên tối đa minh họa khi attempt dùng hết quota. Trong runtime, **tính lại remaining** sau mỗi attempt; không tự cấp lại 2,8 giây ở vòng lặp.

### Điều kiện trước khi retry

1. Loại lỗi có khả năng phục hồi.
2. Operation an toàn để gửi lại theo HTTP và **ý định nghiệp vụ**.
3. Còn deadline, attempt budget và backoff budget.
4. Có jitter/backoff và tôn trọng `Retry-After` khi phù hợp.
5. Không có chính sách rate limit hoặc circuit breaker ngăn gửi.
6. Có đường đối soát nếu attempt trước có thể đã commit.
7. Không có nhiều tầng cùng retry làm phình số request.

Một retry khi còn 100 ms nhưng attempt tối thiểu cần 300 ms hiếm khi hữu ích; nên dừng theo policy thay vì cố gửi.

## 14. Retry amplification: nhiều tầng có thể nhân tải lên

Giả sử:

~~~text
Client tối đa 3 attempts
Gateway tối đa 3 upstream attempts cho mỗi client attempt
Orders tối đa 3 Inventory attempts cho mỗi lần gọi

Trường hợp cực đoan: 3 × 3 × 3 = 27 Inventory attempts
~~~

Đây là **giới hạn lý thuyết trong kịch bản giả định**, không phải số lần luôn xảy ra. Nó cho thấy retry không phối hợp có thể làm một dịch vụ đang quá tải càng quá tải.

### Phân định trách nhiệm retry

- Client có thể retry GET an toàn trong budget và theo status/error.
- Gateway có thể retry một số lỗi kết nối trước khi gửi request, nhưng phải thận trọng khi đã forward body.
- Backend hiểu idempotency và side effect downstream, có thể sở hữu retry nghiệp vụ.
- Nên có **một tầng chủ trách nhiệm retry** cho mỗi loại lỗi hoặc ít nhất một ngân sách tổng phối hợp.
- Quan sát tổng số attempts, kết hợp backoff có jitter và giới hạn concurrency.

### Hedging không phải retry miễn phí

Hedged request gửi thêm attempt song song khi attempt đầu chậm để giảm tail latency. Cách này tăng tải và có rủi ro nhân side effect; chỉ cân nhắc khi operation an toàn/idempotent, có ngân sách chung và hiểu chi phí trên downstream.

## 15. Timeout sau commit: kết quả HTTP và nghiệp vụ có thể khác nhau

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant O as Orders Service
    participant D as Database
    C->>G: POST /orders + Idempotency-Key K
    G->>O: Forward
    O->>D: Insert order + COMMIT
    D-->>O: COMMIT thành công
    Note over G: Gateway chờ upstream quá hạn
    G-->>C: 504 Gateway Timeout
    O--xG: 201 Created đến quá muộn
    C->>G: Đối soát hoặc retry cùng K
    G->>O: Tra cứu kết quả theo hợp đồng
    O-->>G: Kết quả đã ghi nhận
    G-->>C: Phản hồi đã xác minh
~~~

**`504 Gateway Timeout` không chứng minh đơn chưa tạo.** Gateway chỉ biết không nhận phản hồi kịp. Client có lỗi giao tiếp, trong khi backend có thể đã thực hiện thành công.

### Hợp đồng idempotency cần làm rõ

- Key gắn với principal, tenant, operation hoặc resource nào.
- Cùng key và payload tương đương sẽ trả kết quả gì.
- Cùng key nhưng payload khác sẽ bị từ chối thế nào.
- TTL của key và bản ghi kết quả.
- Nhiều request cùng key đến đồng thời được đồng bộ ra sao.
- Đối tác thanh toán/inventory có áp dụng cơ chế tương đương không.
- Cách client tra kết quả nếu không nhận response lần đầu.

`Idempotency-Key` là **quy ước ứng dụng**, không tự có hiệu lực nếu server chưa triển khai cơ chế chống trùng đúng ở nơi tạo side effect.

### Giao diện không nên kết luận sai

Khi timeout sau POST ghi, thay vì hiển thị “Đơn đã tạo thất bại”, client có thể thông báo **“Chưa xác minh được kết quả; đang kiểm tra lại trạng thái”**. Điều này đúng hơn khi kết quả thực tế chưa chắc chắn.

## 16. Timeout, cancellation và rollback là ba cơ chế khác nhau

| Cơ chế | Tác dụng | Điều không được suy ra |
| --- | --- | --- |
| **Timeout** | Một thành phần dừng chờ sau giới hạn | Công việc bên kia đã dừng |
| **Cancellation** | Gửi tín hiệu yêu cầu dừng | Dependency đã hủy thành công |
| **Rollback** | Đảo thay đổi trong phạm vi transaction được hỗ trợ | External side effect cũng được hoàn tác |

Client đóng socket có thể khiến backend nhận cancellation, nhưng backend cũng có thể đang commit DB hoặc gọi bên thứ ba. Khi cancellation phù hợp, nên:

- Dừng đọc/tính toán không còn hữu ích.
- Giải phóng tài nguyên và connection có kiểm soát.
- Hoàn tất/rollback transaction theo semantics thực.
- Không để orphan work chạy mãi.
- Ghi kết quả đã xảy ra để đối soát khi cần.
- Không giả mạo thông báo “đã hủy” khi dependency chưa xác nhận.

Một việc đã chuyển thành **background job có vòng đời riêng** không tự bị hủy khi request HTTP dùng để tạo job kết thúc. Phải có hợp đồng cancel job nếu sản phẩm cần.

## 17. Phân biệt HTTP 408, 429, 503, 504 và timeout phía client

Không phải mọi tình huống “đợi quá lâu” đều trả cùng một HTTP status.

| Tình huống | Status/kết quả có thể gặp | Ngữ nghĩa |
| --- | --- | --- |
| Server không nhận request hoàn chỉnh kịp | `408 Request Timeout` | Vấn đề ở giai đoạn nhận request |
| Gateway không nhận upstream response kịp | `504 Gateway Timeout` | Không biết chắc kết quả side effect ở backend |
| Dịch vụ quá tải, tạm không sẵn sàng | `503 Service Unavailable` | Có thể từ chối sớm và hướng dẫn thử lại |
| Caller vượt giới hạn tốc độ | `429 Too Many Requests` | Giới hạn tốc độ hoặc lượng request theo policy |
| Gateway nhận phản hồi không hợp lệ từ upstream | `502 Bad Gateway` | Khác với timeout chờ upstream |
| Backend có lỗi không mong đợi | `500 Internal Server Error` | Không nên dùng chung cho mọi timeout |
| Client gặp DNS/socket/read timeout | **Có thể không có HTTP response** | Đây là lỗi transport từ phía client |
| Job được chấp nhận để chạy sau | `202 Accepted` | Chỉ là acceptance, chưa phải completion |

**`408` không phải tên gọi chung cho một handler chạy chậm.** HTTP status phản ánh nguyên nhân tại tầng phát response. Trong tích hợp có nhiều proxy, phải biết response do gateway hay backend tạo.

Ví dụ service chủ động từ chối vì quá tải:

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 15
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/service-overloaded",
  "title": "Dịch vụ tạm quá tải",
  "status": 503
}
~~~

`Retry-After: 15` biểu thị 15 giây trong ví dụ, nhưng không phải mọi `503` hoặc `429` đều có header này. Retry vẫn cần an toàn theo operation, idempotency, deadline và ngân sách số lần thử.

Nếu client chưa nhận được response HTTP, SDK không được tự gán `status=504` như thể gateway đã gửi nó. Cần một nhánh lỗi `transport_timeout` hoặc `connection_error` riêng.

## 18. Fail fast, admission control và backpressure

Trong lúc quá tải, nếu server cứ nhận request vào hàng đợi không giới hạn, mỗi request có thể chờ lâu rồi timeout. Tình trạng này chiếm connection, thread và memory, đẩy cả request có khả năng hoàn tất vào thất bại.

~~~mermaid
flowchart TD
    A["Request đến"] --> B{"Còn queue/concurrency capacity?"}
    B -->|"Không"| C["Từ chối sớm theo chính sách"]
    B -->|"Có"| D{"Còn thời gian hữu ích?"}
    D -->|"Không"| E["Không bắt đầu thao tác tốn kém"]
    D -->|"Có"| F["Thực thi với remaining deadline"]
    F --> G["Kết quả thật + telemetry"]
~~~

Các kỹ thuật:

- **Bounded queue** ngăn request nằm chờ vô hạn.
- **Concurrency limit** giới hạn số tác vụ đang chạy.
- **Backpressure** báo cho producer biết consumer không theo kịp.
- **Circuit breaker** tránh tiếp tục làm quá tải dependency đang lỗi liên tục.
- **Load shedding** chủ động bỏ bớt request theo mức ưu tiên được kiểm soát.
- **Bulkhead** tách tài nguyên cho batch/critical operation.
- **Retry budget** chặn retry storm từ nhiều tầng.

Từ chối sớm có thể trả `503` hoặc status phù hợp với nguyên nhân. **Không trả `200` cho một công việc chưa hoàn tất, cũng không giả vờ thất bại nếu nó đã có side effect cần đối soát.**

## 19. Tác vụ dài cần ngân sách riêng sau khi HTTP trả về

Một báo cáo xuất dữ liệu mất 2 phút không phù hợp một HTTP connection mà giao diện chỉ muốn đợi 5 giây. Có thể dùng job bất đồng bộ:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Export API
    participant Q as Queue
    participant W as Worker
    C->>A: POST /v1/export-jobs
    A->>Q: Ghi và enqueue job
    A-->>C: 202 Accepted + jobId
    Q->>W: Giao việc
    W->>W: Xử lý trong job deadline
    C->>A: GET /v1/export-jobs/job_901
    A-->>C: 200 + status=running
    C->>A: GET /v1/export-jobs/job_901
    A-->>C: 200 + status=completed
~~~

Cần phân biệt:

| Loại ngân sách | Phạm vi | Ví dụ |
| --- | --- | --- |
| **HTTP acceptance budget** | Xác thực, validate, ghi job và trả URI | 5 giây |
| **Job completion budget** | Queue, worker, retries và tạo kết quả | 10 phút |

`202 Accepted` không bảo đảm job sẽ thành công. Client cần API đọc trạng thái, còn worker cần thời hạn, retry budget, idempotency, terminal state và audit. Một GET trạng thái job thành công có thể trả `200 OK` ngay khi `status=failed`.

Không giữ bearer token người dùng trong queue kéo dài mà không có cơ chế an toàn. Worker có thể dùng workload identity và ngữ cảnh nghiệp vụ được kiểm chứng theo hợp đồng.

## 20. Business deadline không phải request timeout

Một số thời hạn thuộc nghiệp vụ:

- Đơn giữ hàng chỉ còn hiệu lực 15 phút.
- Thanh toán phải hoàn tất trước khi checkout hết hạn.
- Yêu cầu xuất dữ liệu phải xử lý theo thời hạn đã công bố.
- Phê duyệt đơn phải xong trước giờ đóng kho.

Nên tách:

| Lớp | Phạm vi | Ví dụ |
| --- | --- | --- |
| HTTP request | Chờ một response | 5 giây |
| Job/workflow | Nhiều bước và retries | 10 phút |
| Business deadline | Mốc tác vụ còn giá trị | Trước khi giữ hàng hết hạn |

Một HTTP request có thể timeout nhưng tác vụ đã được chấp nhận và tiếp tục hợp lệ. Ngược lại, `202` thành công không chứng minh job sẽ kịp mốc nghiệp vụ. Hợp đồng cần xác định thời điểm kiểm tra điều kiện và cách biểu diễn khi hết hạn.

## 21. Mỗi operation có loại ngân sách riêng

| Operation | Đặc điểm | Hướng thiết kế |
| --- | --- | --- |
| `GET /orders/{id}` | Đọc nhỏ | Deadline ngắn, cache nếu an toàn |
| `GET /orders?limit=100` | List/filter/sort | Query budget, giới hạn trang |
| `POST /orders` | Ghi có side effect | Idempotency, reserve và đối soát |
| `POST /payments` | Side effect tài chính | Retry cẩn trọng, reconciliation chặt |
| `POST /export-jobs` | Chấp nhận công việc nền | Acceptance nhanh, job deadline riêng |
| `GET /export-jobs/{id}/result` | File lớn | Stream/idle/transfer policy |
| Inbound webhook | Nhận event | Fast ack, xử lý nền idempotent |
| SSE/WebSocket | Stream dài | Handshake, idle và session limits |

Không áp một timeout chung cho tất cả route: số lượng dữ liệu, yêu cầu UX, quyền truy cập và tác động nghiệp vụ khác nhau. Có thể tách interactive reads, critical writes, batch và streaming thành các resource pool riêng để tránh batch làm nghẽn request nhạy độ trễ.

## 22. Deadline từ client không phải lệnh cấp thêm tài nguyên

Một client có thể gửi:

~~~http
X-Timeout-Ms: 99999999
X-Priority: system-critical
~~~

Điều đó **không cấp quyền** giữ kết nối hàng giờ hoặc được ưu tiên hơn tenant khác. Nếu API hỗ trợ gợi ý deadline, server phải:

1. Đặt trần theo route, tenant, client và loại operation.
2. Không cho một header không đáng tin nâng thời hạn tối đa.
3. Xác định ngữ nghĩa của giá trị rỗng, âm, 0 và quá lớn.
4. Không cho client tự gán priority cao chỉ bằng chuỗi.
5. Áp rate limit/concurrency và authorization độc lập với timeout.
6. Truyền thông tin deadline nội bộ qua ranh giới có xác thực, không coi mọi header là context đáng tin.

### Deadline cũng là lớp bảo vệ chống lạm dụng

Timeout quá dài có thể giữ socket, memory và worker; timeout quá ngắn có thể kích hoạt retry storm. Gateway có thể cần header/body-read timeouts để bảo vệ trước slow clients, còn backend cần concurrency limit và deadline cho các dependency. **Thời gian chờ là một nguồn tài nguyên phải được quản lý**, không chỉ là tham số UX.

## 23. Đồng hồ đơn điệu và độ lệch đồng hồ liên máy

Để đo thời gian đã trôi trong cùng tiến trình, nên dùng **monotonic clock**:

~~~python
from time import monotonic

deadline = monotonic() + 5.0

def remaining_seconds() -> float:
    return max(0.0, deadline - monotonic())
~~~

`monotonic()` hữu ích vì không chịu điều chỉnh đồng hồ wall-clock theo cùng cách; **không dùng giá trị monotonic từ host A để so trực tiếp với host B**.

Khi truyền qua service:

~~~text
Internal local: monotonic deadline
Cross-service: relative remaining duration
            hoặc absolute UTC deadline có chính sách clock skew
~~~

- Relative timeout có thể giảm sai lệch đồng hồ nhưng phải trừ phần thời gian đã trôi trên từng hop.
- Absolute timestamp UTC mô tả một mốc chung nhưng cần xét clock skew, độ chính xác và độ trễ truyền.
- Framework có deadline propagation được thiết kế sẵn thường an toàn hơn tự định nghĩa nhiều header khác nhau.

### Đơn vị cũng là hợp đồng

`timeout=1000` có thể là 1000 ms hoặc 1000 giây nếu thiếu định nghĩa. Nên chỉ rõ đơn vị, giới hạn, rounding, giá trị mặc định và cách xử lý deadline đã quá hạn. Không lấy giờ do browser khai báo làm bằng chứng an toàn cho một chính sách nghiệp vụ.

## 24. Nhiều proxy có thể cùng gây timeout

Đường truyền có thể là:

~~~text
Client → CDN → WAF → API Gateway → Ingress → Service Mesh → Service
~~~

Mỗi thành phần có connection timeout, request/header timeout, upstream wait, idle timeout và retry/buffering riêng.

Ví dụ, CDN ngắt sau 4 giây nhưng gateway đặt 8 giây, Orders vẫn có thể chạy khi người dùng đã bỏ cuộc. Đổi ngưỡng gateway một mình không nhất thiết sửa được vấn đề.

Một phân bổ minh họa:

~~~text
Client total deadline:      5.000 ms
Edge total bound:           <= 4.700 ms còn lại
Gateway upstream bound:     <= 4.300 ms còn lại
Service bound:              <= 3.900 ms còn lại
Response reserve:           theo tải và network thực tế
~~~

Các số này **không được cộng như những ngân sách độc lập**; ở mỗi hop cần trừ thời gian đã dùng. Cũng không nên đặt tất cả timeout đúng 5 giây, vì response hoàn tất sát ngưỡng ở backend vẫn có thể không đến client đúng hạn.

### Gateway có thể thay hình thức lỗi

WAF có thể trả HTML, CDN có thể đóng kết nối, gateway có thể tự trả `504` dù backend định trả `201`. SDK phải có fallback theo HTTP status thực nhận và nhánh **không có response**, thay vì luôn parse Problem Details JSON.

Telemetry cần phân biệt **lỗi do đâu phát ra** và có request từng vào handler hay chưa.

## 25. Fallback và kết quả một phần phải được công bố

Giả sử API tìm kiếm tồn kho từ hai vùng; một vùng timeout. Các lựa chọn:

- **Fail toàn bộ** nếu tính đúng đắn cần cả hai vùng.
- **Trả partial response** nếu contract cho phép và có metadata đầy đủ.
- **Dùng dữ liệu stale/cache** trong giới hạn đã công bố.
- **Chuyển sang job** nếu công việc dài và không phù hợp response đồng bộ.

Ví dụ partial response có hợp đồng riêng:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "data": [
    {"sku":"SKU-RED-01","available":true}
  ],
  "completeness": "partial",
  "sources": [
    {"name":"warehouse-a","status":"ready"},
    {"name":"warehouse-b","status":"timed_out"}
  ]
}
~~~

`completeness` và `sources` là các trường **ứng dụng minh họa**, không phải chuẩn HTTP. Nếu API hứa dữ liệu đầy đủ, trả 200 mà bỏ một nguồn không thông báo có thể gây quyết định nghiệp vụ sai.

**Partial read không đồng nghĩa được phép thực hiện nửa giao dịch ghi**. Với side effects phân tán, cần trạng thái nghiệp vụ, saga/compensation hoặc đối soát có định nghĩa riêng.

## 26. Ví dụ Python: một deadline chung cho các attempt

Mã minh họa dưới đây tạo deadline một lần, cấp timeout theo thời gian còn lại và tính cả backoff:

~~~python
from dataclasses import dataclass
from time import monotonic, sleep
from typing import Callable, TypeVar

T = TypeVar("T")

class DeadlineExceeded(Exception):
    pass

class RetryableDependencyError(Exception):
    pass

@dataclass(frozen=True)
class Deadline:
    expires_at: float

    @classmethod
    def after_seconds(cls, seconds: float) -> "Deadline":
        if seconds <= 0:
            raise ValueError("seconds must be positive")
        return cls(monotonic() + seconds)

    def remaining(self) -> float:
        return max(0.0, self.expires_at - monotonic())

    def usable(self, reserve: float) -> float:
        return max(0.0, self.remaining() - reserve)

def invoke_with_budget(
    call: Callable[[float], T],
    deadline: Deadline,
    *,
    max_attempts: int = 3,
    reserve_seconds: float = 0.2,
) -> T:
    """
    Chỉ áp cho operation được xác định là retry-safe.
    call(timeout_s) phải tự thực thi per-attempt timeout.
    """
    for attempt in range(max_attempts):
        usable = deadline.usable(reserve_seconds)
        if usable < 0.1:
            raise DeadlineExceeded()

        slots_left = max_attempts - attempt
        timeout = min(usable, max(0.1, usable / slots_left))

        try:
            return call(timeout)
        except RetryableDependencyError:
            if attempt == max_attempts - 1:
                raise

            # Backoff minh họa; production nên dùng jitter,
            # Retry-After và cancellation theo chính sách.
            backoff = 0.1 * (2 ** attempt)
            if deadline.usable(reserve_seconds) <= backoff:
                raise DeadlineExceeded()
            sleep(backoff)

    raise DeadlineExceeded()
~~~

**Đây không phải HTTP SDK sản xuất**: còn thiếu phân loại lỗi thật, cancellation, logging, retry policy, cơ chế an toàn ghi và integration với thư viện HTTP. Không dùng hàm này cho thanh toán hay POST có side effect nếu chưa có idempotency/reconciliation phù hợp.

Điểm quan trọng: deadline được tạo **một lần**; timeout từng attempt và thời gian backoff đều nằm trong cùng budget. Wrapper cũng không thể hủy một dependency vốn không hỗ trợ cancellation.

## 27. Case study: xác nhận đơn trong 5 giây

Sales Portal muốn xác nhận `ord_517`; Orders kiểm tra quyền/trạng thái, gọi Inventory rồi commit.

~~~mermaid
sequenceDiagram
    participant C as Sales Portal
    participant G as Gateway
    participant O as Orders Service
    participant I as Inventory Service
    participant D as Orders DB
    C->>G: POST /orders/ord_517/confirmations + key
    G->>O: Verified context + remaining deadline
    O->>D: Đọc order/version theo tenant
    D-->>O: State + version
    O->>I: Reserve trong remaining budget
    I-->>O: Reservation result
    O->>D: Conditional commit + idempotency record
    D-->>O: COMMIT
    O-->>G: 201 Created
    G-->>C: 201 Created
~~~

Một lần xử lý minh họa:

| Pha | Đã dùng |
| --- | ---: |
| Client connect/upload | 220 ms |
| Gateway auth/routing | 80 ms |
| Queue Orders | 180 ms |
| DB read + authz/state | 320 ms |
| Inventory RPC | 1.400 ms |
| Orders commit | 500 ms |
| Response về client | 200 ms |
| **Tổng** | **2.900 ms** |

Ngân sách còn khoảng 2.100 ms so với deadline 5 giây, dùng làm margin hoặc retry **nếu an toàn**.

Nếu tới bước Inventory chỉ còn 250 ms mà giữ hàng cần tối thiểu gần 500 ms, không nên bắt đầu một side effect khó kiểm soát. Nếu backend đã commit và gateway `504` sau đó, client đối soát hoặc retry cùng idempotency key — không tạo một confirmation mới với key mới.

Bài học từ case study: **một response timeout có thể cùng tồn tại với một giao dịch đã thành công**, và chỉ một cơ chế đối soát đáng tin mới giải quyết được nhập nhằng đó.

## 28. Thiết kế phản hồi lỗi HTTP và Problem Details

Một API có thể dùng Problem Details khi lỗi được biểu diễn bằng JSON.

Dịch vụ quá tải từ chối sớm:

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 10
Content-Type: application/problem+json
X-Request-Id: req_82a

{
  "type": "https://api.example.com/problems/service-overloaded",
  "title": "Dịch vụ tạm quá tải",
  "status": 503,
  "requestId": "req_82a"
}
~~~

Gateway không nhận upstream response kịp:

~~~http
HTTP/1.1 504 Gateway Timeout
Content-Type: application/problem+json
X-Request-Id: req_82b

{
  "type": "https://api.example.com/problems/upstream-timeout",
  "title": "Hết thời gian chờ dịch vụ phụ thuộc",
  "status": 504,
  "detail": "Chưa xác nhận được kết quả xử lý.",
  "requestId": "req_82b"
}
~~~

Trong Problem Details, `type`, `title`, `status` và `detail` có ý nghĩa chuẩn; `requestId` là **extension do API định nghĩa**. Một số response có thể thiếu field tùy chọn. Client không parse câu văn trong `detail` để ra quyết định, mà dựa vào HTTP status, problem type/extension ổn định theo hợp đồng và idempotency policy.

### Các điểm cần thống nhất qua tầng

- Gateway và backend không trả `status` trong body mâu thuẫn với status HTTP thực nhận.
- `401` đi với `WWW-Authenticate` phù hợp; `405` có `Allow`.
- `429`/`503` có thể dùng `Retry-After` khi xác định được, nhưng không bắt buộc trong mọi trường hợp.
- Không hứa mọi lỗi đều là JSON nếu WAF/CDN có thể trả HTML hoặc đóng kết nối.
- Không trả stack trace, tên máy, SQL, token hoặc dữ liệu tenant khác trong `detail`.
- Dùng correlation ID để đối soát qua log; ID này **không cấp quyền** xem dữ liệu nhạy cảm.

Không nên gộp `503` do overload với `504` do gateway timeout dưới cùng một thông báo “server lỗi” nếu client cần chính sách retry/đối soát khác nhau.

## 29. Tài liệu OpenAPI cần công bố timeout semantics

Một trích đoạn OpenAPI 3.0.3:

~~~yaml
openapi: 3.0.3
info:
  title: Orders Integration API
  version: 1.0.0

paths:
  /v1/orders:
    post:
      summary: Tạo đơn hàng
      description: >
        Lời gọi có giới hạn thời gian đồng bộ theo hợp đồng.
        Nếu không nhận response do timeout, kết quả tạo đơn
        có thể chưa xác định. Client nên đối soát hoặc retry
        cùng Idempotency-Key và payload theo chính sách.
      parameters:
        - in: header
          name: Idempotency-Key
          required: true
          schema:
            type: string
            maxLength: 128
          description: >
            Khóa chống tạo trùng trong phạm vi principal,
            tenant và ý định nghiệp vụ được công bố.
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [customerId, items]
              properties:
                customerId:
                  type: string
                items:
                  type: array
                  minItems: 1
                  maxItems: 100
                  items:
                    type: object
                    required: [sku, quantity]
                    properties:
                      sku:
                        type: string
                      quantity:
                        type: integer
                        minimum: 1
      responses:
        '201':
          description: Đơn được tạo thành công
        '202':
          description: Công việc đã nhận để xử lý sau nếu được hỗ trợ
        '400':
          description: Dữ liệu không hợp lệ
        '409':
          description: Xung đột trạng thái hoặc idempotency
        '429':
          description: Vượt giới hạn tốc độ
        '503':
          description: Dịch vụ quá tải/tạm không sẵn sàng
        '504':
          description: Gateway chờ upstream quá hạn
~~~

Đây là **trích đoạn minh họa**, chưa có full response schema, security, tài nguyên tra kết quả, error schema hay thông số SLO cụ thể. OpenAPI tự nó không cấu hình được end-to-end timeout cho tất cả proxy và service.

### Tài liệu tích hợp cần nói thêm

1. Từ lúc nào tới lúc nào được coi là **request elapsed time**.
2. Thời gian chờ được khuyến nghị cho từng loại operation.
3. Gateway timeout khác client-side timeout thế nào.
4. Cách tra trạng thái thao tác ghi sau `504`/socket reset.
5. Idempotency key: phạm vi, TTL, cùng key/cùng payload và khác payload.
6. Retry-safe operations, retry budget, backoff và hạn mức.
7. `202`/status job và thời hạn hoàn tất workflow nếu hỗ trợ.
8. Chính sách lỗi Problem Details và fallback khi không có JSON.

Không coi việc ghi một con số `timeout=5000` trong mô tả là bảo đảm tất cả thư viện client đều dùng đúng cấu hình.

## 30. Observability: đo cả đường đi chứ không chỉ handler

Một trace minh họa:

~~~text
client total:                  2.900 ms
  connect + upload:             220 ms
  gateway auth/routing:          80 ms
  backend queue:                180 ms
  Orders work:                2.220 ms
    DB read/authz:              320 ms
    Inventory RPC:           1.400 ms
    DB commit:                 500 ms
  response transit/read:        200 ms
~~~

Đây là timeline **đơn giản hóa theo đường tuần tự**, không phải phép cộng span tùy ý. Trong hệ thống thật, các span có thể chồng lấp hoặc instrumentation có thể thiếu. Cần xác định critical path.

| Tầng | Chỉ số nên đo |
| --- | --- |
| Client | Total, DNS, connect, pool wait, TTFB, full body, transport timeouts |
| Gateway | Queue, auth, upstream wait, retries, generated 429/503/504 |
| Orders | Remaining deadline at entry/exit, validation, business work, commit |
| Database | Pool wait, lock wait, query, transaction/commit |
| Dependency | RPC duration, attempts, cancellation/circuit state |
| Worker | Queue age, job runtime, retry count, deadline breach |
| End-to-end | Latency percentile, error rate, late completion after timeout |

### Theo dõi “timeout nhưng commit thành công”

Một điều tra có thể cần ghép:

~~~text
gateway_timed_out = true
orders_transaction_committed = true
same_operation_or_idempotency_key = true
~~~

Đây là một tình huống **cần idempotency/reconciliation**, không chỉ tăng timeout gateway. Ghi nhận bằng correlation/tracing có quyền và retention phù hợp; không đưa bearer token vào log.

### Các ID khác nhau

- `requestId`: liên kết một HTTP request.
- `traceId`: liên kết các span trong nhiều service.
- `idempotencyKey`: nhận diện một ý định ghi trong phạm vi hợp đồng.
- `orderId`: tài nguyên nghiệp vụ.

Chúng không có cùng ý nghĩa và không thể thay thế nhau.

## 31. Giám sát chất lượng không chỉ dựa vào `5xx`

Một hệ thống có thể có ít `5xx` nhưng client thường timeout trước khi nhận response; gateway/backend có thể ghi log “đã thành công” muộn hơn, còn người dùng không có kết quả kịp.

Nên theo dõi:

- Latency p50/p95/p99 tại **điểm đo SLO**.
- Tỷ lệ vượt deadline của client.
- Socket/DNS/pool timeout không có HTTP response.
- Gateway `504` và backend commit.
- Attempts/request, retry amplification và backoff.
- Queue wait và concurrency saturation.
- Tỷ lệ cancellation và orphan work.
- Job quá hạn completion/business deadline.
- Partial results hoặc stale data được phục vụ.

**Không dùng p50 đẹp để kết luận tail latency không có vấn đề.** Cũng không alert chỉ bằng một percentiles lẻ trên rất ít request mà không xét số mẫu và cửa sổ đánh giá.

### Tính hữu ích của deadline budget ở thời điểm vào

Nếu backend luôn nhận request với `remaining < 100 ms` dù handler cần 300 ms, vấn đề có thể nằm ở **gateway queue hoặc các hop phía trước**, không phải chỉ DB query. Ghi metric remaining budget at entry có thể cho thấy một tầng đang tiêu tốn quá nhiều thời gian trước khi work bắt đầu.

## 32. Ma trận kiểm thử time budget xuyên tầng

| Tình huống | Cách kiểm tra | Kỳ vọng |
| --- | --- | --- |
| Cold connection | DNS/TCP/TLS không có cache | Được tính trong tổng nếu contract quy định |
| Warm keep-alive | Tái sử dụng connection | Không giả handshake mới |
| Pool exhausted | Giữ hết connection slots | Đo pool wait và giới hạn đợi |
| DNS chậm | Thêm latency resolver | Phân loại lỗi DNS/timeout đúng |
| TLS chậm | Delay handshake | Không vượt ngưỡng cấu hình không kiểm soát |
| Upload chậm | Gửi body lớn trên mạng yếu | Có total/upload policy phù hợp |
| Streaming liên tục chậm | Chunk trước idle deadline | Không nhầm idle với total |
| Backend queue dài | Bão hòa worker pool | Queue age/fail-fast phù hợp |
| DB lock wait | Giữ lock trên record | Statement/transaction budget |
| Downstream chậm | Delay Inventory | Remaining giảm và được truyền |
| Parallel fan-out | Ba RPC khác duration | Trace cho biết critical path |
| Retry + backoff | Tạo lỗi retryable liên tục | Tổng attempts trong deadline |
| Retry storm | Bật retry nhiều tầng | Amplification được giới hạn |
| Client tự khai deadline lớn | Header không đáng tin | Server cap vẫn có hiệu lực |
| Clock skew | Giả lập host lệch UTC | Propagation đúng hoặc fail an toàn |
| Gateway `504` sau commit | Delay response sau DB commit | Đối soát, không tạo trùng |
| Client socket timeout | Đóng trước response | SDK không tự bịa HTTP status |
| Cancellation | Ngắt khi handler đang chờ DB | Cleanup đúng; không giả rollback |
| Circuit breaker open | Dependency lỗi liên tục | Fail fast theo policy |
| Job xử lý lâu | POST job rồi worker chậm | `202` nhanh, status resource rõ |
| Job quá deadline | Worker không kết thúc | Terminal status/action |
| Partial response | Một nguồn timeout | Fail hoặc partial contract đúng |
| WAF trả HTML | Gateway trả lỗi không JSON | SDK fallback |
| Vượt rate limit | Nhiều request nhanh | `429`/`Retry-After` theo contract |
| Multi-tenant burst | Một tenant chạy batch lớn | Không starvation tenant khác ngoài policy |
| Deadline rollout | Đổi timeout ở gateway | Test tương thích toàn tuyến |

### Test quan trọng nhất với thao tác ghi

Cố ý để backend **commit thành công**, sau đó chậm gửi response khiến gateway trả `504`. Retry **cùng idempotency key và payload**. Kiểm chứng:

1. Không tạo hai đơn cho cùng ý định.
2. Không giữ hàng/thanh toán trùng ở downstream.
3. Có thể truy vấn trạng thái cuối.
4. Gateway timeout và backend commit cùng xuất hiện trong log tương ứng.
5. Client không kết luận “chưa tạo” chỉ từ timeout.

Chỉ kiểm tra `HTTP status == 504` chưa đủ chứng minh an toàn nghiệp vụ.

## 33. Những ngộ nhận thường gặp

| Nhầm lẫn | Vì sao không đúng | Cách điều chỉnh |
| --- | --- | --- |
| “Đặt mọi timeout bằng 5 giây là đủ” | Mỗi tầng bắt đầu đếm khác nhau và còn thời gian trả response | Deadline chung và reserve |
| “Handler 200 ms thì client không thể chờ 2 giây” | Pool, queue, network không được tính | E2E tracing |
| “Read timeout 2 giây là tải đủ body trong 2 giây” | Có thể chỉ là khoảng idle giữa các lần đọc | Total deadline riêng |
| “TCP connect timeout bao gồm mọi DNS/TLS” | Ngữ nghĩa tùy HTTP client | Đo và cấu hình từng pha |
| “SLO p99 là thời gian tối đa” | Vẫn có các request ở tail ngoài p99 | Dùng phân vị đúng |
| “Gateway 504 chứng minh chưa ghi” | DB có thể đã commit | Reconciliation |
| “Client timeout là HTTP 504” | Có thể chưa nhận HTTP response | Transport error riêng |
| “Đóng socket là rollback” | Side effect có thể còn chạy | Cancellation + transaction semantics |
| “Mỗi retry có thêm 5 giây” | Tổng latency phình lên | Retry nằm trong total deadline |
| “Backoff không tốn ngân sách” | Thời gian vẫn trôi | Trừ backoff khỏi remaining |
| “Retry mọi POST khi 5xx” | Có thể tạo trùng side effect | Idempotency và retry safety |
| “Fan-out latency là tổng mọi span” | RPC có thể chạy song song | Tính critical path |
| “Tăng pool là hết chậm” | Có thể chuyển nghẽn sang DB hoặc upstream | Capacity và queue metrics |
| “Chỉ đếm 5xx là biết người dùng có bị timeout” | Client có thể tự ngắt trước | Client-side telemetry |
| “202 là job hoàn tất” | Chỉ chấp nhận xử lý | Job status và completion deadline |
| “Header timeout của client luôn đáng tin” | Caller có thể tự khai thời gian quá lớn | Server cap và trust boundary |
| “Cùng một deadline cho mọi route là tối ưu” | Workload và side effect khác nhau | Per-operation budgets |
| “Tăng timeout sẽ sửa quá tải” | Queue và resource consumption có thể tăng | Fail fast và load shedding |
| “Clock giữa các host luôn chính xác như nhau” | Có clock skew | Monotonic local + propagation |
| “Kết quả thiếu một nguồn vẫn là đầy đủ” | Bên tích hợp có thể ra quyết định sai | Partial contract hoặc lỗi rõ |
| “Hủy request đã nhận thì job nền cũng bị hủy” | Job có vòng đời riêng | Cancel-job contract rõ |
| “Được phép thử lại miễn có Retry-After” | Operation có thể ghi, và budget có thể đã hết | Xét idempotency + deadlines |

## 34. Checklist trước khi triển khai deadline và timeout

- [ ] Xác định **điểm bắt đầu và kết thúc** của thời gian end-to-end.
- [ ] Có SLO latency, failure rate và phương pháp đo cho từng nhóm operation.
- [ ] Phân biệt cold/warm connection, DNS, TCP, TLS và pool acquisition.
- [ ] Hiểu read/write/idle timeout theo đúng HTTP client đang dùng.
- [ ] Đo upload, queue, backend, DB lock/commit, downstream và download.
- [ ] Có end-to-end deadline; không reset không giới hạn ở từng hop.
- [ ] Per-step timeout ≤ remaining budget sau khi trừ reserve.
- [ ] Deadline propagation có đơn vị, quy tắc clock/trust rõ.
- [ ] Dùng monotonic clock cho elapsed time trong cùng tiến trình.
- [ ] Có xử lý clock skew nếu truyền absolute deadline liên máy.
- [ ] Rate limit, concurrency và deadline do client yêu cầu không cho phép vượt policy server.
- [ ] Có giới hạn tổng attempts, per-attempt timeout, backoff và jitter.
- [ ] Retry chỉ cho lỗi/operation phù hợp và an toàn với side effects.
- [ ] Không để client, gateway và backend cùng retry tạo bão tải.
- [ ] Có idempotency và cơ chế đối soát cho thao tác ghi khi timeout/reset.
- [ ] Không suy `504` hoặc client timeout là transaction rollback.
- [ ] Cancellation có cleanup và hành vi transaction rõ, không hứa vượt khả năng thực thi.
- [ ] Admission control/queue/backpressure không để request đợi vô hạn.
- [ ] Có fail-fast policy khi không còn budget để làm việc hữu ích.
- [ ] Tác vụ dài có HTTP acceptance và job completion deadline riêng.
- [ ] API status phân biệt `408`, `429`, `503`, `504` và lỗi không có HTTP response.
- [ ] Client chịu được lỗi HTML/no-body từ WAF/CDN/gateway.
- [ ] Partial response/stale cache có completeness semantics nếu được dùng.
- [ ] Monitoring có client-side timeout, gateway 504, retry count, late commit.
- [ ] Contract tests chạy qua gateway và cố ý tạo “commit trước khi timeout”.
- [ ] Thay timeout ở proxy/gateway/service phải được kiểm thử cùng nhau.

## 35. Tự luyện theo tình huống

**Tình huống A — Ba tầng dùng cùng timeout.** Client, gateway và backend đều đặt 5 giây. Backend hoàn tất sau 4,9 giây tính từ lúc handler bắt đầu, nhưng client không nhận được kết quả. Giải thích vì sao.

**Gợi ý:** Client có thể đã dành thời gian cho kết nối, gateway, queue và network. Mỗi tầng tính từ thời điểm khác nhau; cần remaining deadline và reserve.

**Tình huống B — Pool wait bị giấu.** Service log handler 120 ms, client thấy 2 giây. Pool chờ connection 1,5 giây. Nên thêm metric nào?

**Gợi ý:** Pool acquisition wait, queue pending, connect và total elapsed từ client.

**Tình huống C — Streaming.** Read timeout 3 giây, server gửi chunk mỗi 2 giây trong một phút. Client có chắc ngắt ở giây thứ 3 không?

**Gợi ý:** Không nếu read timeout là idle giữa các lần đọc. Muốn giới hạn tổng cần total deadline hoặc policy stream riêng.

**Tình huống D — Retry không đủ thời gian.** Còn 400 ms trước deadline, backoff là 350 ms, attempt cần tối thiểu 200 ms. Có nên retry?

**Gợi ý:** Không; backoff + attempt đã vượt remaining, chưa kể reserve.

**Tình huống E — `504` sau commit.** Backend đã tạo đơn, gateway trả `504`, client gửi POST mới với key mới. Rủi ro?

**Gợi ý:** Tạo trùng. Đối soát hoặc retry cùng key và payload theo contract.

**Tình huống F — DNS timeout.** Client chưa kết nối TCP vì resolver thất bại. SDK có nên ghi response status `504` không?

**Gợi ý:** Không có HTTP response. Đây là transport/DNS error, không phải một status server đã gửi.

**Tình huống G — Fan-out.** Pricing 200 ms, Inventory 400 ms, Shipping 900 ms chạy song song. Có phải phần chờ downstream tối thiểu 1.500 ms?

**Gợi ý:** Không. Nếu độc lập và song song, critical path ít nhất khoảng 900 ms cộng overhead.

**Tình huống H — Job mất 2 phút.** UI chỉ có ngân sách 5 giây; có nên tăng gateway timeout thành 3 phút?

**Gợi ý:** Xem xét job bất đồng bộ trả `202`, có URI/status và completion deadline riêng.

**Tình huống I — Client yêu cầu timeout lớn.** Header tự khai `X-Timeout-Ms: 600000` được gửi tới API có trần 5000 ms. Xử lý thế nào?

**Gợi ý:** Server áp trần/validate header; không nhường tài nguyên vượt chính sách.

**Tình huống J — Client đóng socket.** Payment Provider đang xử lý, client hủy request. Có chắc thanh toán chưa thành công?

**Gợi ý:** Không. Cancellation có thể không dừng side effect đã bắt đầu; cần reconciliation.

**Tình huống K — `503` và `504`.** Backend chủ động từ chối do quá tải, còn gateway hết hạn khi chờ upstream. Phân biệt mã?

**Gợi ý:** `503` có thể phù hợp khi service tạm không sẵn sàng; `504` khi gateway không nhận upstream response kịp.

**Tình huống L — SLO.** SLO 99% request dưới 800 ms. Có nghĩa phải cắt mọi request ở 800 ms?

**Gợi ý:** Không. SLO là mục tiêu thống kê; deadline là giới hạn thực thi được thiết kế riêng.

**Tình huống M — Budget bị queue sử dụng hết.** Client cho 5 giây, request đến handler sau 4,8 giây; thao tác cần 1 giây. Nên làm gì?

**Gợi ý:** Từ chối sớm hoặc chuyển workflow đã công bố khi phù hợp; không tự giữ request để làm công việc không còn hữu ích.

**Tình huống N — Clock skew.** Host A và B lệch UTC 700 ms nhưng gửi absolute deadline không có biên an toàn. Rủi ro?

**Gợi ý:** Receiver tính remaining sai. Cần clock model, đồng bộ thời gian hoặc giao thức relative budget phù hợp.

**Tình huống O — Partial response.** Kho B timeout, API tổng hợp trả 200 chỉ dữ liệu kho A mà không nói thiếu nguồn. Điều gì sai?

**Gợi ý:** Nếu hợp đồng hứa kết quả đầy đủ, client bị đánh lừa. Cần lỗi rõ hoặc partial metadata được công bố.

**Tình huống P — Retry storm.** Client, gateway và backend đều retry ba lần. Vì sao tăng số retries có thể làm outage kéo dài?

**Gợi ý:** Multiplicative attempts làm dependency quá tải hơn; cần một tầng chủ chính sách hoặc tổng retry budget được phối hợp.

**Tình huống Q — Timeout trước/ sau commit.** Request A timeout khi chờ connection pool, request B timeout sau khi DB commit. Có thể dùng cùng một quy tắc retry không?

**Gợi ý:** Không tự động. A có thể chưa gửi request, còn B có side effect rồi. Cần biết điểm lỗi và idempotency, không chỉ so tên exception.

## Ghi nhớ

**Ngân sách thời gian là thiết kế xuyên suốt toàn bộ lời gọi**, từ DNS, kết nối, request upload, gateway, queue, backend, database và downstream đến khi client nhận đủ response. Timeout từng tầng **không tự tạo thành một deadline tổng**. SLO và các phân vị latency giúp chọn mục tiêu, còn remaining budget cùng reserve giúp điều phối thời gian thực thi.

Hãy đặt deadline chung, truyền context đáng tin, giới hạn retry trong cùng budget và dùng fail-fast/backpressure khi không còn khả năng phục vụ. **Timeout không chứng minh rollback**, đặc biệt với thao tác ghi: cần idempotency, trạng thái rõ và đường đối soát sau `504` hoặc lỗi mạng. Với tác vụ dài, hãy tách **HTTP acceptance** khỏi **job completion**. Một hợp đồng có thể đo, kiểm thử và giải thích được sẽ giúp các hệ thống tích hợp xử lý sự cố trung thực, tránh nhân tải và giữ tính đúng đắn nghiệp vụ.
