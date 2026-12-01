# Xử lý phân trang, giới hạn tốc độ và lỗi tạm thời của nhà cung cấp

Internal Developer Platform (IDP) thường tích hợp với nhiều hệ thống bên ngoài như cloud provider, source control, artifact registry, ticketing, identity provider, monitoring backend và dịch vụ dữ liệu. API của các nhà cung cấp có thể trả về hàng nghìn bản ghi qua nhiều trang, giới hạn số request trong một khoảng thời gian và tạm thời không khả dụng do bảo trì, quá tải hoặc lỗi mạng. Nếu integration gọi API theo cách đơn giản rồi lặp lại khi thất bại, nó có thể bỏ sót dữ liệu, tạo bản ghi trùng, vượt quota hoặc làm sự cố của nhà cung cấp lan sang các service nội bộ.

Một integration đáng tin cậy cần xử lý ba vấn đề như một phần của cùng một workflow. **Pagination** giúp đọc hết tập dữ liệu lớn theo các trang có thể tiếp tục. **Rate limiting** điều tiết request theo quota và chính sách của provider. **Transient error handling** giúp phục hồi khi lỗi chỉ tồn tại trong thời gian ngắn, đồng thời ngăn retry vô hạn hoặc retry đồng loạt.

Trong IDP, mỗi provider adapter nên chuẩn hóa các khác biệt về pagination, quota headers, error codes và retry semantics thành một contract nội bộ. Workflow cần lưu checkpoint, xử lý dữ liệu idempotent, áp dụng deadline và concurrency limit, ghi telemetry đủ để theo dõi độ trễ đồng bộ và có cơ chế tiếp tục sau khi process hoặc provider bị gián đoạn.

## 1. Vì sao ba vấn đề cần được thiết kế cùng nhau

Pagination, rate limit và transient errors có quan hệ trực tiếp:

- Một lần đồng bộ có nhiều trang tạo ra nhiều API requests và có thể chạm quota.
- Khi provider trả 429, workflow phải chờ trước khi lấy trang tiếp theo.
- Nếu request trang hiện tại timeout, client phải biết có thể retry hay cần làm mới cursor.
- Nếu xử lý trang thành công nhưng lưu checkpoint thất bại, lần chạy sau có thể đọc lại trang đó.
- Nếu retry nhiều trang đồng thời, một lỗi tạm thời có thể tạo retry storm.
- Nếu cursor hết hạn trong lúc chờ rate limit reset, workflow cần resume theo chiến lược khác.

Thiết kế từng phần riêng biệt dễ dẫn tới các lỗi như tăng page size để giảm request nhưng làm payload quá lớn, retry mọi lỗi 4xx, lưu cursor trước khi ghi dữ liệu hoặc tăng concurrency khi thấy throughput giảm vì 429.

Một luồng xử lý nên có các thành phần:

1. Provider adapter chuyển request/response thành mô hình nội bộ.
2. Pagination iterator lấy trang kế tiếp và quản lý continuation token.
3. Rate limiter điều tiết tốc độ và concurrency.
4. Retry controller phân loại lỗi và quyết định có thử lại không.
5. Page processor xử lý record theo cách idempotent.
6. Checkpoint store lưu tiến độ sau khi page được xử lý bền vững.
7. Reconciliation kiểm tra dữ liệu thiếu, trùng hoặc lệch.
8. Observability ghi request, page, retry, quota và sync freshness.

~~~mermaid
flowchart TD
    A["Scheduled or event-triggered sync"] --> B["Provider adapter"]
    B --> C["Pagination iterator"]
    C --> D["Rate limiter and concurrency control"]
    D --> E["Provider API"]
    E --> F{"Response"}
    F -- "Success page" --> G["Validate and process records"]
    G --> H["Commit data idempotently"]
    H --> I["Persist checkpoint"]
    I --> C
    F -- "429 / transient failure" --> J["Retry controller"]
    J --> D
    F -- "Permanent failure" --> K["Fail with normalized error"]
    I --> L["Sync completion and metrics"]
~~~

## 2. Hiểu các kiểu pagination

Provider có thể dùng nhiều cơ chế phân trang. Client phải tuân theo contract của API thay vì tự suy ra cách tính trang từ một ví dụ.

| Kiểu | Cách hoạt động | Ưu điểm | Hạn chế |
|---|---|---|---|
| Offset/limit | Gửi offset và page size | Dễ hiểu, dễ nhảy tới trang | Dễ bỏ sót/trùng khi dữ liệu thay đổi |
| Page number | Gửi số trang và page size | Phù hợp API đơn giản | Không ổn định khi thêm/xóa record trước trang hiện tại |
| Cursor-based | Gửi cursor lấy từ response trước | Tốt hơn với tập dữ liệu thay đổi | Cursor opaque, có thể hết hạn |
| Keyset pagination | Dùng khóa sắp xếp cuối cùng làm mốc | Hiệu quả với tập dữ liệu lớn | Cần thứ tự ổn định và khóa duy nhất |
| Link/continuation URL | Provider trả URL hoặc token trang kế | Client không cần tự tạo tham số | Cần kiểm tra host, auth forwarding và URL an toàn |
| Snapshot pagination | Duyệt trên một snapshot hoặc export job | Tính nhất quán tốt cho bulk sync | Có thể cần tạo job và chờ hoàn tất |

### 2.1. Offset và limit

Client gửi offset và limit, ví dụ offset 0, 100, 200. Cách này đơn giản nhưng có thể gây thiếu hoặc trùng khi dữ liệu thay đổi trong lúc đồng bộ.

Giả sử trang đầu lấy bản ghi A đến J. Trước khi client lấy offset 10, một bản ghi mới được chèn vào đầu danh sách. Khi đó offset 10 có thể trả lại J và đẩy một bản ghi khác sang trang tiếp theo. Nếu một bản ghi bị xóa, client có thể bỏ qua một bản ghi vì vị trí các phần tử dịch chuyển.

Offset phù hợp với tập dữ liệu ít thay đổi, truy vấn báo cáo hoặc API có snapshot semantics. Với đồng bộ incremental lớn, cursor hoặc keyset thường an toàn hơn.

### 2.2. Page number

Page number tương tự offset nhưng API nhận page=1, page=2. Client không nên giả định page bắt đầu từ 0 hay 1; phải đọc contract. Cần xác định response báo total pages, total count hay chỉ trả next link.

Page number vẫn chịu vấn đề dịch chuyển dữ liệu nếu provider không cung cấp snapshot hoặc ordering ổn định.

### 2.3. Cursor-based pagination

Response trả một cursor hoặc continuation token để lấy trang kế tiếp. Token thường là giá trị opaque; client không được parse, sửa hoặc tự tạo cursor nếu provider không công bố định dạng.

Ví dụ:

~~~json
{
  "items": [
    {"id": "rec-101", "updatedAt": "2026-12-01T08:00:00Z"},
    {"id": "rec-102", "updatedAt": "2026-12-01T08:01:00Z"}
  ],
  "nextCursor": "eyJwYWdlIjoyLCJzbmFwc2hvdCI6Ijc4OSJ9",
  "hasMore": true
}
~~~

Client truyền nguyên cursor ở request kế tiếp. Cursor có thể chứa trạng thái snapshot hoặc vị trí đọc, có thể gắn với user/token, và có thể hết hạn. Không log raw cursor nếu nó có khả năng hoạt động như bearer token hoặc tiết lộ dữ liệu nội bộ.

### 2.4. Keyset pagination

Keyset dùng khóa sắp xếp để lấy record sau mốc cuối. Ví dụ sắp xếp theo updated_at và id:

~~~sql
SELECT id, updated_at, payload
FROM provider_records
WHERE (updated_at, id) > (:last_updated_at, :last_id)
ORDER BY updated_at, id
LIMIT :page_size;
~~~

Khóa phụ id giúp thứ tự xác định khi nhiều record có cùng timestamp. Nếu chỉ dùng updated_at, client có thể bỏ sót record có timestamp trùng mốc.

Keyset cần index phù hợp và ordering không thay đổi giữa các trang. Nếu provider cho phép record đổi khóa sắp xếp trong lúc đọc, cần snapshot, overlap window hoặc reconciliation.

### 2.5. Link và continuation URL

Một số API trả next URL trong Link header hoặc response body. Client nên dùng URL được provider trả về theo contract, nhưng vẫn phải kiểm tra scheme, host và path thuộc allow-list. Không chuyển Authorization header hoặc client credential sang host không tin cậy.

Nếu provider trả URL absolute, không được mặc định rằng mọi URL trong response đều có thể nhận credential của integration. Điều này đặc biệt quan trọng khi response hoặc dữ liệu có thể bị thao túng.

## 3. Chọn page size phù hợp

Page size ảnh hưởng số request, độ trễ, bộ nhớ và khả năng retry.

- Trang nhỏ giảm kích thước response và thời gian xử lý mỗi trang, nhưng tạo nhiều request hơn.
- Trang lớn giảm số round trip, nhưng tăng payload, memory, timeout risk và chi phí retry nếu thất bại.
- Page size quá lớn có thể vượt giới hạn provider hoặc proxy.
- Page size quá nhỏ có thể làm quota bị tiêu hao cho overhead.

Nên chọn page size mặc định dựa trên provider contract, sau đó điều chỉnh theo payload size, latency, record processing time và rate limit.

### 3.1. Giới hạn trên do provider đặt

Nếu client yêu cầu page size 500 nhưng provider chỉ cho tối đa 100, provider có thể giảm xuống, trả lỗi hoặc bỏ qua tham số. Client phải đọc page size thực tế nếu response cung cấp và không giả định đã nhận đủ số record yêu cầu.

### 3.2. Xử lý response lớn

Với trang lớn, nên stream hoặc xử lý từng batch thay vì load toàn bộ dữ liệu vào memory. Đặt giới hạn response bytes, số record, thời gian xử lý và queue capacity.

Nếu một trang có record lỗi riêng lẻ, quyết định cần rõ:

- Fail toàn trang nếu record bắt buộc phải nhất quán.
- Ghi record lỗi vào dead-letter queue và tiếp tục nếu contract cho phép.
- Lưu partial result cùng trạng thái để retry riêng record.

Không checkpoint toàn trang là hoàn tất nếu một phần record chưa được lưu hoặc đưa vào trạng thái xử lý lại có thể khôi phục.

## 4. Tính nhất quán khi duyệt nhiều trang

Pagination không tự bảo đảm snapshot consistency. Khi dữ liệu thay đổi giữa các request, tập record trả về có thể thay đổi.

Các chiến lược:

- Snapshot token: provider đảm bảo các trang thuộc cùng một snapshot.
- Stable ordering: sắp xếp theo khóa ổn định và có tie-breaker duy nhất.
- Watermark: đồng bộ theo updated_at hoặc sequence đã xác định.
- Overlap window: đọc lặp lại một khoảng thời gian trước watermark để bắt thay đổi đến muộn.
- Deduplication: upsert theo provider record ID hoặc version.
- Reconciliation: định kỳ so sánh số lượng, trạng thái hoặc checksum để tìm thiếu lệch.

### 4.1. Incremental sync bằng watermark

Nếu API hỗ trợ lọc updated_since, integration có thể lưu watermark thời gian. Lần sau đọc từ watermark trừ đi overlap window, ví dụ 2 phút, rồi deduplicate theo record ID và source version.

Không đặt watermark bằng thời gian bắt đầu job. Chỉ cập nhật watermark tới điểm mà mọi trang trước đó đã được xử lý bền vững. Nếu provider có eventual consistency, cần overlap để bắt record xuất hiện muộn.

### 4.2. Xóa và tombstone

Một số API không trả record đã bị xóa trong danh sách thông thường. Nếu cần đồng bộ trạng thái xóa, dùng deletion feed, tombstone hoặc change log của provider. Nếu không có, cần reconciliation định kỳ hoặc đánh dấu record stale theo chính sách.

Không tự xóa local record chỉ vì nó không xuất hiện trong một lần pagination bị gián đoạn hoặc một response thiếu dữ liệu.

## 5. Checkpoint và khả năng tiếp tục

Checkpoint lưu vị trí đã xử lý để job có thể tiếp tục sau crash, timeout hoặc deploy.

Một checkpoint nên gồm:

- Provider và resource/collection.
- Tenant/account hoặc integration identity.
- Cursor/page token hoặc watermark.
- Snapshot ID nếu có.
- Trang hoặc sequence cuối đã commit.
- Thời điểm cập nhật.
- Sync run ID.
- Schema/adapter version nếu ảnh hưởng semantics.

### 5.1. Commit dữ liệu trước, checkpoint sau

Thứ tự an toàn:

1. Lấy trang.
2. Validate response và cursor.
3. Upsert record theo khóa ổn định.
4. Commit dữ liệu.
5. Ghi checkpoint tương ứng.

Nếu checkpoint được ghi trước dữ liệu, crash có thể khiến lần chạy sau bỏ qua trang chưa được lưu. Nếu dữ liệu được commit nhưng checkpoint chưa ghi, lần chạy sau có thể đọc lại trang; upsert idempotent và dedup sẽ xử lý trường hợp này.

### 5.2. Atomicity

Nếu data store hỗ trợ transaction, commit page records và checkpoint trong cùng transaction. Nếu không, thiết kế at-least-once delivery với idempotent writes và deduplication. Không giả định một request API và một lần ghi local database tạo thành distributed transaction.

### 5.3. Cursor hết hạn

Khi cursor hết hạn, không lặp vô hạn với cursor cũ. Provider adapter cần nhận diện error code, sau đó:

- Resume từ watermark hoặc snapshot mới nếu có.
- Khởi động lại từ đầu với dedup nếu collection có thể duyệt lại.
- Yêu cầu tạo export/snapshot job mới.
- Đánh dấu sync cần reconciliation nếu không thể chứng minh dữ liệu đầy đủ.

Ghi nhận cursor expiration như một loại lỗi riêng để đo lường và cảnh báo.

## 6. Hiểu rate limit và quota của provider

Rate limit giới hạn tốc độ request trong một khoảng thời gian. Quota có thể giới hạn tổng số request, số resource, số thao tác ghi hoặc mức sử dụng theo ngày/tháng.

Provider có thể áp dụng quota theo:

- API token hoặc credential.
- User hoặc service principal.
- Tenant/account/project.
- Endpoint hoặc API family.
- Resource type hoặc operation.
- IP address hoặc network client.
- Organization-wide shared quota.

Một integration có nhiều worker vẫn có thể dùng chung một quota token. Nếu mỗi worker tự giới hạn độc lập, tổng request có thể vượt quota.

### 6.1. Rate limit và quota khác nhau

Rate limit thường điều tiết request trong thời gian ngắn, ví dụ request/second hoặc request/minute. Quota thường tính tổng mức sử dụng trong cửa sổ dài hơn, ví dụ API calls mỗi ngày hoặc units mỗi tháng. Một API có thể áp dụng cả hai.

### 6.2. Thuật toán rate limiting

| Thuật toán | Cách hoạt động | Đặc điểm |
|---|---|---|
| Fixed window | Đếm request trong từng cửa sổ cố định | Đơn giản nhưng có burst ở ranh giới cửa sổ |
| Sliding window | Đếm theo cửa sổ trượt | Mượt hơn nhưng tốn trạng thái hơn |
| Token bucket | Token được bổ sung theo tốc độ; request tiêu thụ token | Cho phép burst giới hạn |
| Leaky bucket | Request được xử lý theo tốc độ đều | Làm phẳng burst |
| Concurrency limit | Giới hạn số request đồng thời | Bảo vệ connection và backend capacity |

Client không cần biết chính xác thuật toán nội bộ của provider nếu contract không công bố. Tuy nhiên, hiểu quota scope và response headers giúp chọn chiến lược phù hợp.

### 6.3. Quota dùng chung

Nếu nhiều integration worker gọi cùng một API bằng một token, limiter cần chia sẻ trạng thái giữa worker. Có thể dùng centralized limiter, distributed token bucket hoặc queue theo provider/account.

Một limiter cục bộ trong mỗi pod chỉ giới hạn pod đó. Khi autoscale từ 2 lên 10 pod, tổng tốc độ có thể tăng gấp năm nếu không có coordination.

## 7. Nhận diện rate limit từ response

Phản hồi phổ biến khi vượt rate limit là HTTP 429 Too Many Requests. Một số provider có thể trả 403, 503 hoặc error code riêng; adapter phải dựa trên tài liệu và contract của provider.

Các header thường gặp:

- Retry-After: thời điểm hoặc khoảng chờ trước khi retry.
- RateLimit-Limit: giới hạn được công bố.
- RateLimit-Remaining: số đơn vị còn lại.
- RateLimit-Reset: thời điểm hoặc khoảng thời gian reset.
- X-RateLimit-* hoặc header vendor-specific.

Tên header, đơn vị và semantics có thể khác nhau. Không giả định mọi provider dùng cùng format hoặc mọi header luôn có mặt.

### 7.1. Retry-After

Retry-After có thể biểu diễn số giây hoặc HTTP-date. Client cần parse đúng format, xử lý clock skew và đặt giới hạn chờ theo deadline nội bộ.

Nếu provider yêu cầu chờ 60 giây, client không nên retry sau 1 giây chỉ vì exponential backoff của nó đang ở mức thấp. Retry-After là tín hiệu từ server cần được ưu tiên trong giới hạn operation deadline và policy.

### 7.2. Thiếu rate limit headers

Nếu provider không gửi quota headers, client có thể dùng cấu hình bảo thủ, học từ 429 và điều chỉnh concurrency. Không nên suy luận quota còn lại chỉ từ số request đã gửi nếu có client khác dùng chung credential.

### 7.3. Phân biệt rate limit và quota exhausted

429 tạm thời có thể chỉ yêu cầu chờ tới reset. Quota ngày/tháng đã hết có thể không phục hồi trong thời gian retry thông thường. Provider có thể trả error code khác hoặc Retry-After dài. Adapter nên chuẩn hóa thành:

- Throttle: chờ rồi thử lại.
- Quota exhausted: tạm dừng tới reset hoặc cần tăng quota.
- Policy limit: request bị giới hạn theo loại operation hoặc plan.

## 8. Điều tiết tốc độ và concurrency phía client

Client cần điều tiết request trước khi provider từ chối. Các thành phần thường dùng:

- Rate limiter theo provider/account/credential.
- Concurrency semaphore theo endpoint hoặc resource.
- Queue để làm phẳng burst.
- Adaptive concurrency dựa trên latency và 429 rate.
- Per-tenant fairness để một tenant không chiếm hết quota.
- Priority lane cho request vận hành quan trọng.

### 8.1. Giới hạn tốc độ

Nếu provider cho phép 100 request mỗi phút, client có thể cấu hình tốc độ thấp hơn một khoảng an toàn để dành headroom cho các integration khác và burst cần thiết. Cần xác định quota dùng chung hay riêng trước khi chọn con số.

### 8.2. Giới hạn concurrency

Concurrency limit kiểm soát số request đang bay. Nó hữu ích khi provider chậm hoặc response lớn. Nếu concurrency quá cao, client có thể mở nhiều connection, tăng timeout và khiến retry chồng lấn.

### 8.3. Fairness giữa tenant

IDP có thể có nhiều team hoặc tenant sử dụng cùng provider account. Dùng một queue chung không có fairness có thể để một team đồng bộ dữ liệu lớn chiếm toàn bộ quota.

Có thể áp dụng weighted fair queue, per-tenant token bucket hoặc reserved capacity cho operation quan trọng. Quy tắc phân bổ cần công bố để service owner hiểu vì sao request bị trì hoãn.

## 9. Phân loại lỗi tạm thời và lỗi không thể retry

Không phải lỗi nào cũng nên thử lại. Retry lỗi không thể phục hồi có thể tạo tải thừa, che giấu cấu hình sai và kéo dài sự cố.

| Lỗi | Phân loại thường gặp | Hành động |
|---|---|---|
| Network timeout | Transient hoặc kết quả chưa rõ | Retry có giới hạn; kiểm tra idempotency |
| Connection reset | Transient | Backoff và retry |
| DNS/network unavailable | Có thể transient | Retry theo deadline, kiểm tra dependency |
| HTTP 408 | Request timeout | Retry nếu operation an toàn |
| HTTP 429 | Rate limited | Tôn trọng Retry-After/quota reset |
| HTTP 500 | Provider error | Retry có giới hạn nếu phù hợp |
| HTTP 502/503/504 | Gateway/service unavailable/timeout | Backoff, circuit breaker |
| HTTP 400 | Request invalid | Không retry; sửa payload |
| HTTP 401 | Authentication invalid/expired | Refresh credential một lần nếu đúng semantics, sau đó fail |
| HTTP 403 | Forbidden/quota policy tùy provider | Không retry mù; phân loại error code |
| HTTP 404 | Resource/endpoint không tồn tại | Không retry trừ khi consistency contract cho phép |
| HTTP 409 | Conflict | Re-read/reconcile hoặc giải quyết version conflict |
| HTTP 422 | Validation/business rule failure | Không retry nếu input không đổi |

Đây là phân loại khởi đầu. Provider-specific error code và semantics có quyền ưu tiên. Ví dụ 403 có thể biểu diễn quota limit trong một API nhưng permission failure trong API khác.

### 9.1. Lỗi có kết quả chưa rõ

Timeout sau khi gửi request không chứng minh provider chưa thực hiện thao tác. Với POST tạo resource, provider có thể đã tạo resource nhưng response bị mất. Retry ngay có thể tạo resource trùng.

Khi kết quả chưa rõ:

- Dùng idempotency key nếu provider hỗ trợ.
- Tra cứu operation ID hoặc resource theo client reference.
- Reconcile trạng thái trước khi gửi lại.
- Dùng unique external reference để phát hiện duplicate.

### 9.2. Authentication refresh

Nếu access token hết hạn, adapter có thể refresh token theo contract rồi retry request một lần. Nếu token bị revoke, client ID bị disable hoặc scope thiếu, refresh không giải quyết được. Tránh vòng lặp refresh liên tục khi nhận 401/403.

## 10. Retry với exponential backoff và jitter

Retry policy cần xác định số lần thử, khoảng chờ, deadline, error classes và điều kiện dừng.

Một công thức exponential backoff cơ bản:

**delay = min(max_delay, base_delay × 2^attempt)**

Nếu mọi client dùng cùng lịch chờ, chúng có thể retry đồng thời. Jitter thêm độ ngẫu nhiên để phân tán request:

**full_jitter = random(0, min(max_delay, base_delay × 2^attempt))**

Ví dụ base delay 500 ms, max delay 30 giây và tối đa 5 lần retry. Các giá trị thực tế cần dựa vào latency, provider guidance và operation deadline.

### 10.1. Tôn trọng Retry-After

Nếu provider trả Retry-After, client nên chờ ít nhất khoảng đó, sau đó có thể thêm jitter nhỏ để tránh nhiều client thức dậy cùng lúc. Nếu thời gian chờ vượt operation deadline, đưa operation vào queue delayed hoặc trả trạng thái pending thay vì giữ worker chờ vô hạn.

### 10.2. Retry budget

Retry budget giới hạn phần tải phát sinh do retry. Ví dụ, tổng retry không vượt quá một tỷ lệ nhất định của request gốc trong cửa sổ quan sát. Khi budget cạn, client ngừng retry hoặc giảm concurrency để tránh làm provider quá tải hơn.

### 10.3. Không retry ở mọi tầng

Nếu SDK, provider adapter, workflow engine và API gateway đều retry 3 lần, một request có thể tạo nhiều lần gọi hơn dự kiến. Chọn một lớp chịu trách nhiệm retry chính hoặc phối hợp retry budget giữa các lớp.

### 10.4. Deadline và timeout

Đặt:

- Connect timeout.
- Per-attempt request timeout.
- Overall operation deadline.
- Maximum retry elapsed time.
- Queue wait timeout.

Tổng thời gian retry và backoff không được vượt deadline của workflow. Timeout quá ngắn gây retry không cần thiết; timeout quá dài giữ worker và connection trong thời gian không hiệu quả.

## 11. Idempotency và an toàn khi retry

Idempotency bảo đảm lặp lại cùng một thao tác không tạo thêm tác dụng phụ ngoài dự kiến.

Các thao tác GET thường an toàn để retry. PUT và DELETE được thiết kế idempotent theo HTTP semantics nhưng vẫn cần kiểm tra implementation của provider. POST thường không idempotent nếu provider không hỗ trợ key hoặc operation reference.

### 11.1. Idempotency key

Client gửi một key ổn định cho cùng một logical operation:

~~~http
POST /v1/resources
Idempotency-Key: idp-op-01J9CREATE
Content-Type: application/json
~~~

Nếu response timeout, retry với cùng key. Provider có thể trả kết quả của operation ban đầu thay vì tạo resource mới. Không tạo key mới cho mỗi retry.

### 11.2. Idempotency phía IDP

Nếu provider không hỗ trợ idempotency key, IDP có thể:

- Tạo operation ID nội bộ.
- Gửi external reference nếu API có trường tương ứng.
- Lưu trạng thái request trước khi gọi provider.
- Tra cứu resource theo external reference sau timeout.
- Dùng unique constraint khi ghi kết quả.
- Chuyển trạng thái sang unknown và yêu cầu reconciliation nếu không xác định được.

Không giả định exactly-once execution qua mạng. Thực tế thường là at-least-once delivery kết hợp idempotent processing.

### 11.3. Idempotent page processing

Khi đọc trang, upsert theo provider record ID và source version. Nếu cùng một trang được xử lý lại sau crash, local state không tạo duplicate. Nếu record có version thấp hơn version đã lưu, không ghi đè dữ liệu mới hơn.

## 12. Circuit breaker, bulkhead và backpressure

Retry giúp vượt qua lỗi ngắn hạn, nhưng khi provider đang hỏng, retry liên tục làm tăng tải và kéo dài phục hồi. Circuit breaker tạm ngừng request khi lỗi vượt ngưỡng.

Trạng thái phổ biến:

- Closed: request được phép đi qua và lỗi được theo dõi.
- Open: chặn request mới trong một khoảng thời gian.
- Half-open: cho một số probe request thử lại; nếu thành công thì đóng circuit, nếu thất bại thì mở lại.

### 12.1. Bulkhead

Bulkhead tách pool worker, connection hoặc queue theo provider/tenant. Khi provider A chậm, nó không chiếm hết worker của provider B hoặc các workflow nội bộ khác.

### 12.2. Backpressure

Khi tốc độ xử lý thấp hơn tốc độ nhận request, queue tăng. Backpressure làm chậm producer, giới hạn queue hoặc từ chối request sớm. Cần có queue capacity và policy khi đầy, tránh giữ dữ liệu vô hạn trong memory.

### 12.3. Kết hợp với retry

Khi circuit open, không tiếp tục retry từng request. Đưa operation vào delayed queue hoặc báo dependency unavailable. Khi half-open, chỉ gửi số probe có giới hạn.

## 13. Xử lý pagination khi gặp 429 hoặc lỗi tạm thời

Pagination workflow cần duy trì cursor và checkpoint khi có lỗi.

Một quy tắc:

1. Đọc cursor hiện tại từ checkpoint.
2. Xin permit từ rate limiter.
3. Gọi provider.
4. Nếu 429, đọc Retry-After và chờ qua scheduler/queue.
5. Nếu transient error, retry cùng cursor theo retry budget.
6. Nếu response thành công, validate page và next cursor.
7. Upsert record và xử lý record-level errors.
8. Commit page result.
9. Lưu next cursor/checkpoint.
10. Tiếp tục cho tới khi provider báo hết trang.

### 13.1. Không tiến cursor khi page chưa được xử lý

Nếu response trả nextCursor=C2 nhưng xử lý page hiện tại thất bại, không lưu C2 làm checkpoint hoàn tất. Lần chạy sau cần đọc lại page cũ hoặc khôi phục partial processing theo trạng thái đã lưu.

### 13.2. Retry cùng cursor

Khi request trang bị timeout hoặc 503, retry cùng cursor nếu cursor còn hợp lệ. Không tăng page number hoặc tự tạo cursor mới vì có thể bỏ qua dữ liệu.

### 13.3. Cursor có thể hết hạn trong thời gian chờ

Nếu Retry-After dài hơn cursor lifetime, lần retry có thể trả cursor expired. Adapter cần chuyển sang resume từ watermark/snapshot mới, hoặc restart với dedup. Ghi rõ trạng thái partial sync và không đánh dấu job hoàn tất.

### 13.4. Page processing kéo dài

Nếu xử lý một trang lâu hơn cursor lifetime, có thể cần persist page payload tạm thời hoặc tách fetch khỏi process. Khi đó storage tạm cần retention, encryption, access control và dedup. Không nên giữ cursor sống bằng cách gọi provider quá nhanh để tránh rate limit.

## 14. Phân loại và chuẩn hóa lỗi theo provider

Mỗi provider có error schema riêng. Adapter nên chuyển lỗi về mô hình nội bộ thống nhất mà vẫn giữ provider code để điều tra.

Một normalized error có thể gồm:

- Provider ID và endpoint.
- HTTP status.
- Provider error code.
- Error category: throttled, transient, auth, permission, validation, not found, conflict, quota exhausted.
- Retryable flag.
- Retry-After hoặc reset time nếu có.
- Request/correlation ID từ provider.
- Operation ID và pagination cursor reference.
- Sanitized message.

Không đưa raw response body vào log nếu có thể chứa token, PII hoặc payload nhạy cảm. Giữ response metadata cần thiết và link tới secure diagnostic record nếu cần.

### 14.1. Adapter contract

Ví dụ TypeScript minh họa:

~~~typescript
type ProviderErrorCategory =
  | "throttled"
  | "transient"
  | "authentication"
  | "permission"
  | "validation"
  | "not_found"
  | "conflict"
  | "quota_exhausted"
  | "unknown";

type NormalizedProviderError = {
  provider: string;
  category: ProviderErrorCategory;
  httpStatus?: number;
  providerCode?: string;
  retryable: boolean;
  retryAfterMs?: number;
  requestId?: string;
  message: string;
};
~~~

Mỗi adapter ánh xạ provider-specific errors vào contract này. Retry controller dùng category và retryable flag; portal và logs có thể hiển thị reason code nhất quán.

### 14.2. Unknown errors

Nếu không nhận diện được lỗi, mặc định không retry vô hạn. Có thể cho một số lần retry thận trọng với network/5xx đã xác định, nhưng lỗi unknown cần ghi nhận, mở cảnh báo và có đường điều tra.

## 15. Thiết kế retry controller

Retry controller cần nhận operation context, attempt count, deadline, provider guidance và idempotency semantics.

Pseudo-code:

~~~typescript
async function callWithRetry<T>(
  operation: () => Promise<T>,
  policy: RetryPolicy,
  deadline: number
): Promise<T> {
  let attempt = 0;

  while (true) {
    try {
      return await operation();
    } catch (error) {
      const normalized = normalizeProviderError(error);
      if (!normalized.retryable || attempt >= policy.maxRetries) {
        throw normalized;
      }

      const backoff = fullJitterDelay(
        policy.baseDelayMs,
        policy.maxDelayMs,
        attempt
      );
      const delay = Math.max(
        backoff,
        normalized.retryAfterMs ?? 0
      );

      if (Date.now() + delay >= deadline) {
        throw new RetryDeadlineExceeded(normalized);
      }

      await sleep(delay);
      attempt += 1;
    }
  }
}
~~~

Đây là pseudo-code minh họa. Production implementation cần xử lý cancellation, injected clock/random source để test, retry budget, circuit breaker, distributed rate limiter và không dùng retry cho operation không idempotent nếu chưa có bảo vệ.

Không nên để một worker sleep lâu trong khi giữ semaphore hoặc connection. Với Retry-After dài, hãy đưa operation vào delayed queue, giải phóng worker và schedule lại vào thời điểm phù hợp.

## 16. Ví dụ cấu hình integration policy

IDP có thể cung cấp profile retry/pagination theo provider và operation:

~~~yaml
apiVersion: integration.platform.example/v1
kind: ProviderSyncPolicy
metadata:
  provider: source-control
  integration: service-catalog-sync
spec:
  pagination:
    mode: cursor
    pageSize: 100
    maxPagesPerRun: 500
    checkpoint: durable
    deduplicateBy:
      - externalId
      - sourceVersion
  rateLimit:
    scope: credential-and-tenant
    requestsPerSecond: 4
    maxConcurrency: 3
    respectRetryAfter: true
  retry:
    maxAttempts: 5
    baseDelay: 500ms
    maxDelay: 30s
    jitter: full
    retryOn:
      - network-timeout
      - connection-reset
      - http-408
      - http-429
      - http-500
      - http-502
      - http-503
      - http-504
  circuitBreaker:
    failureThreshold: 8
    openDuration: 45s
    halfOpenProbes: 1
  deadline: 20m
~~~

Các giá trị chỉ là ví dụ. Provider có thể có quota theo phút, theo ngày hoặc shared account; page size, retry và concurrency cần được điều chỉnh theo contract thật. Schema phải phân biệt maxAttempts gồm lần đầu hay chỉ số lần retry để tránh hiểu khác nhau.

### 16.1. Policy theo operation

GET collection có thể retry nhiều hơn POST create resource. Export job có thể dùng polling interval riêng. Bulk write có thể có partial failure và cần retry theo batch. Một policy duy nhất cho mọi endpoint thường quá thô.

### 16.2. Policy theo environment

Development có thể dùng quota thấp và sync chậm; production integration có thể cần reserved capacity. Không để môi trường thử nghiệm tiêu thụ hết quota dùng chung của production.

## 17. Đồng bộ incremental và xử lý thay đổi đến muộn

Nhiều integration không cần tải toàn bộ dữ liệu mỗi lần. Incremental sync dùng updated_since, sequence ID, webhook cursor hoặc change token.

### 17.1. Watermark và overlap

Giả sử watermark đã commit là 10:00. Lần sync mới có thể truy vấn từ 09:58 để tạo overlap hai phút, rồi deduplicate theo ID và source version. Điều này giúp bắt record đến muộn hoặc provider cập nhật index trễ.

Overlap làm tăng request và dữ liệu lặp, nhưng giảm nguy cơ bỏ sót. Chọn độ dài overlap theo eventual consistency của provider và tần suất cập nhật.

### 17.2. Event ordering

Webhook và polling có thể đến sai thứ tự. Dùng provider version, sequence number hoặc updated timestamp có độ tin cậy để tránh ghi đè state mới bằng event cũ.

Nếu provider không có version, lưu received_at và source_updated_at riêng, xác định precedence và dùng reconciliation để phát hiện lệch.

### 17.3. Full resync

Khi cursor hoặc checkpoint bị hỏng, có thể cần full resync. Đây là operation tốn quota và cần được điều tiết. Nên chạy theo collection/tenant, có giới hạn concurrency, checkpoint riêng và không xóa dữ liệu local trước khi full snapshot hoàn tất.

## 18. Dead-letter queue và xử lý record lỗi

Không phải mọi lỗi đều ở cấp request. Một record có thể không hợp lệ trong khi các record khác trong trang vẫn xử lý được.

Dead-letter queue (DLQ) lưu record hoặc operation không thể xử lý tự động, kèm:

- Provider và resource ID.
- Sync run/page reference.
- Error category và code.
- Attempt count.
- First/last failure time.
- Payload reference được bảo vệ.
- Replay eligibility và owner.

DLQ không phải nơi lưu raw secret hoặc dữ liệu nhạy cảm không giới hạn. Cần encryption, access control, retention và redaction.

### 18.1. Poison record

Một record luôn làm parser hoặc mapper thất bại có thể khiến toàn bộ pagination dừng lại. Nếu contract cho phép partial processing, đưa record đó vào DLQ, tiếp tục các record khác và đánh dấu sync partial. Không bỏ qua âm thầm.

### 18.2. Replay

Replay cần dùng cùng idempotency key hoặc source record ID, có rate limit và audit. Trước khi replay, kiểm tra schema/adapter đã được sửa và record không còn chứa dữ liệu độc hại.

## 19. Observability cho integration

Cần quan sát cả hiệu năng, độ đầy đủ và trạng thái quota của từng provider.

Metrics gợi ý:

| Metric | Ý nghĩa |
|---|---|
| provider_requests_total | Số request theo provider/endpoint/status |
| provider_request_duration_seconds | Latency của request |
| provider_rate_limit_total | Số lần bị throttled |
| provider_quota_remaining | Quota còn lại nếu provider công bố |
| provider_retry_attempts_total | Số lần retry theo error category |
| provider_retry_delay_seconds | Thời gian chờ retry |
| provider_circuit_state | Trạng thái circuit breaker |
| pagination_pages_total | Số trang đã lấy |
| pagination_records_total | Số record đọc và xử lý |
| pagination_cursor_expired_total | Số cursor hết hạn |
| sync_checkpoint_age_seconds | Tuổi checkpoint cuối |
| sync_lag_seconds | Độ trễ dữ liệu so với provider |
| sync_duplicate_records_total | Record bị deduplicate |
| integration_dlq_records | Số record chờ xử lý |
| integration_queue_lag_seconds | Độ trễ queue |

### 19.1. Không dùng cardinality cao trong metric labels

Không đưa raw cursor, request ID, resource ID hoặc user ID vào metric labels. Dùng provider, endpoint template, status class, tenant tier hoặc integration ID có giới hạn. Chi tiết từng operation nên nằm trong logs/traces có kiểm soát.

### 19.2. Structured logs và traces

Log nên có provider, operation, attempt, page number hoặc cursor fingerprint, checkpoint ID, status, normalized error category và provider request ID. Không log token, raw cursor nhạy cảm hoặc payload chứa PII.

Trace có thể liên kết sync run, page fetch, retry wait, page processing và checkpoint commit. Dùng trace ID nội bộ để tương quan, nhưng không dùng trace ID làm metric label.

### 19.3. SLO cho integration

Các SLI có thể gồm:

- Sync freshness: thời gian từ provider update tới khi dữ liệu sẵn sàng trong IDP.
- Sync completeness: tỷ lệ record hoặc collection được đồng bộ đầy đủ.
- Request success rate sau retry.
- Tỷ lệ sync run hoàn tất trước deadline.
- DLQ age và backlog.

Một integration có request success rate cao nhưng checkpoint cũ nhiều giờ vẫn không đáp ứng nhu cầu người dùng. Theo dõi kết quả cuối cùng thay vì chỉ đếm HTTP 200.

## 20. Security và bảo vệ dữ liệu trong pagination/retry

Pagination và retry cũng có rủi ro bảo mật:

- Cursor có thể chứa thông tin nội bộ hoặc hoạt động như bearer token.
- Next URL có thể bị thao túng để dẫn tới host ngoài.
- Retry log có thể ghi lại request header hoặc payload chứa secret.
- DLQ có thể giữ record nhạy cảm lâu hơn backend chính.
- Checkpoint store có thể cho phép tenant đọc cursor của tenant khác.
- Retry sau khi credential bị revoke có thể tạo tải hoặc phát tán credential mới.

Biện pháp:

- Mã hóa checkpoint và cursor khi lưu.
- Phân quyền theo integration/tenant.
- Không log raw Authorization header, cursor hoặc payload.
- Allow-list host cho continuation URL.
- Không forward credential sang host khác.
- Redact provider error body trước khi log.
- Đặt retention cho checkpoint, retry queue và DLQ.
- Ghi audit khi replay hoặc reset checkpoint.

## 21. Ví dụ end-to-end: đồng bộ service catalog từ source control

Giả sử IDP đồng bộ repositories và team metadata từ một source control provider.

**Bước 1: Khởi tạo sync.** Scheduler tạo sync run cho organization, đọc checkpoint đã lưu và xác định collection cần cập nhật.

**Bước 2: Lấy trang.** Adapter gọi API với cursor và page size 100. Rate limiter cấp permit theo credential và organization quota.

**Bước 3: Xử lý response.** Nếu response thành công, adapter validate schema, lấy next cursor và chuyển record cho processor. Processor upsert theo repository ID và source version.

**Bước 4: Commit checkpoint.** Sau khi toàn bộ record trong trang được commit hoặc đưa vào trạng thái DLQ có thể khôi phục, checkpoint được cập nhật sang next cursor.

**Bước 5: Xử lý 429.** Provider trả 429 và Retry-After 20 giây. Adapter đưa operation vào delayed queue, giải phóng worker và không gọi trang kế tiếp trong thời gian chờ.

**Bước 6: Retry timeout.** Một trang tiếp theo timeout sau khi request gửi đi. Vì GET collection an toàn, adapter retry cùng cursor với backoff/jitter. Nếu cursor hết hạn, adapter resume từ watermark hoặc tạo sync run mới có dedup.

**Bước 7: Xử lý record lỗi.** Một repository record có schema không hợp lệ được đưa vào DLQ; các record còn lại được xử lý nếu contract cho phép partial progress. Sync run ghi trạng thái partial và cảnh báo owner.

**Bước 8: Hoàn tất và reconciliation.** Khi hết trang, IDP ghi sync completion, số record đọc/ghi/duplicate/DLQ và thời gian trễ. Reconciliation định kỳ so sánh provider inventory với catalog.

~~~mermaid
sequenceDiagram
    participant S as Scheduler
    participant W as Sync Worker
    participant R as Rate Limiter
    participant P as Provider API
    participant DB as Catalog Store
    participant CP as Checkpoint Store
    participant Q as Delayed Queue/DLQ
    S->>W: Start sync run
    W->>CP: Load cursor and watermark
    W->>R: Request permit
    R-->>W: Permit granted
    W->>P: Fetch page with cursor
    P-->>W: Page, next cursor
    W->>DB: Idempotent upsert records
    DB-->>W: Page committed
    W->>CP: Save next cursor
    W->>R: Request next permit
    R-->>W: Permit granted
    W->>P: Fetch next page
    P-->>W: 429 + Retry-After
    W->>Q: Schedule delayed retry
    Q-->>W: Resume after delay
    W->>R: Request permit
    R-->>W: Permit granted
    W->>P: Retry same cursor
    P-->>W: Page response
    W->>DB: Process and deduplicate
    W->>CP: Commit checkpoint
~~~

## 22. Những sai lầm thường gặp

- **Tăng offset sau timeout:** có thể bỏ qua trang chưa được xử lý.
- **Lưu next cursor trước khi commit page:** crash có thể làm mất dữ liệu.
- **Parse hoặc tự sửa opaque cursor:** phá semantics của provider.
- **Giả định mọi trang có page size yêu cầu:** provider có thể giảm số record trả về.
- **Dùng offset trên collection thay đổi liên tục:** dễ trùng hoặc thiếu record.
- **Retry mọi lỗi 4xx:** làm tăng tải và che giấu request sai.
- **Retry POST không có idempotency:** tạo resource trùng sau timeout.
- **Bỏ qua Retry-After:** tiếp tục bị throttled và có thể bị block lâu hơn.
- **Mỗi worker tự rate limit riêng:** tổng request vượt quota dùng chung.
- **Không có retry budget/deadline:** worker bị giữ vô hạn.
- **Retry đồng loạt không jitter:** tạo thundering herd.
- **Retry ở nhiều tầng:** nhân số request ngoài dự kiến.
- **Giữ worker sleep lâu:** làm cạn worker pool và connection.
- **Không có circuit breaker:** tiếp tục gửi request khi provider đang outage.
- **Không có DLQ:** một record poison chặn cả collection.
- **Đánh dấu sync thành công dù còn record lỗi:** catalog có thể stale mà không ai biết.
- **Log raw cursor hoặc provider response:** có thể lộ token và dữ liệu nhạy cảm.
- **Chỉ đo HTTP success:** bỏ qua sync freshness và completeness.

## 23. Checklist thiết kế

Trước khi đưa một provider integration vào production, hãy xác nhận:

- [ ] Pagination mode và semantics được xác định theo API contract.
- [ ] Page size có giới hạn và có thể cấu hình.
- [ ] Ordering ổn định hoặc có snapshot/watermark strategy.
- [ ] Cursor được coi là opaque và có xử lý expiry.
- [ ] Checkpoint được lưu sau khi page data commit.
- [ ] Page processing idempotent và có dedup key.
- [ ] Incremental sync có overlap/reconciliation khi cần.
- [ ] Rate limit scope theo credential/account/tenant/endpoint đã rõ.
- [ ] Distributed workers dùng limiter chung khi quota shared.
- [ ] Client tôn trọng Retry-After và quota reset semantics.
- [ ] Lỗi transient và permanent được phân loại theo provider.
- [ ] Retry có exponential backoff, jitter, max attempts và deadline.
- [ ] Retry budget và cancellation được hỗ trợ.
- [ ] Non-idempotent operation có idempotency key hoặc reconciliation.
- [ ] Circuit breaker, bulkhead, concurrency limit và backpressure có cấu hình.
- [ ] Cursor expiration, partial page và poison record có recovery path.
- [ ] DLQ có owner, retention, access control và replay policy.
- [ ] Logs/metrics/traces không chứa token, raw cursor hoặc payload nhạy cảm.
- [ ] Metrics đo quota, retries, page progress, sync lag và completeness.
- [ ] Có runbook cho provider outage, quota exhaustion và checkpoint reset.

## 24. Lộ trình triển khai trong IDP

Có thể triển khai theo các giai đoạn:

1. **Kiểm kê provider contract:** ghi pagination mode, page-size cap, quota scope, headers, error codes và idempotency support.
2. **Chuẩn hóa provider adapter:** ánh xạ response, pagination và errors về contract nội bộ.
3. **Xây pagination iterator:** hỗ trợ cursor, link, page number hoặc keyset theo provider; có checkpoint.
4. **Thiết kế idempotent processing:** upsert, deduplication và durable page commit.
5. **Triển khai rate limiter:** quota theo provider/account/tenant và coordination giữa worker.
6. **Chuẩn hóa retry controller:** transient classification, Retry-After, exponential backoff, jitter, budget và deadline.
7. **Bảo vệ dependency:** circuit breaker, bulkhead, queue và backpressure.
8. **Bổ sung DLQ và reconciliation:** xử lý poison record, cursor expiry và full resync.
9. **Thiết lập observability:** metrics, logs, traces, sync freshness và alert.
10. **Diễn tập lỗi:** 429, 503, timeout sau POST, cursor expiry, worker crash và provider outage.
11. **Tối ưu theo dữ liệu:** điều chỉnh page size, concurrency và sampling theo quota, latency và completeness.

Nên bắt đầu với một provider có API pagination và rate limit rõ ràng. Hoàn thiện adapter, checkpoint, retry và dashboard trước khi nhân rộng. Sau đó dùng cùng contract để các provider khác chỉ cần cung cấp phần mapping riêng, không tự xây lại cơ chế điều tiết và phục hồi.

## 25. Kết luận

Xử lý phân trang, giới hạn tốc độ và lỗi tạm thời là nền tảng để IDP tích hợp ổn định với nhà cung cấp bên ngoài. Pagination cần cursor/checkpoint và ordering rõ để không bỏ sót dữ liệu. Rate limiter cần hiểu quota scope và phối hợp giữa các worker. Retry phải phân loại lỗi, tôn trọng Retry-After, dùng exponential backoff với jitter, deadline và retry budget. Idempotency, circuit breaker, bulkhead, backpressure, DLQ và reconciliation giúp kiểm soát tác dụng phụ và phục hồi sau gián đoạn.

Khi provider adapter chuẩn hóa semantics, page data được commit trước checkpoint, operation có thể retry an toàn và telemetry đo được freshness/completeness, IDP có thể tiếp tục đồng bộ ngay cả khi provider chậm, throttled hoặc tạm thời không khả dụng mà không làm lỗi lan sang các workflow khác.
