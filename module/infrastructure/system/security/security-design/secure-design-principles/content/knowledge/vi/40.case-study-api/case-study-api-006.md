# Rate limit và quota

Một API đa tenant cho phép người dùng tra cứu đơn hàng, tạo báo cáo và xuất dữ liệu. Đội phát triển đặt giới hạn “100 request/phút cho mỗi địa chỉ IP”, rồi coi như đã chống được lạm dụng. Tuy nhiên, hàng nghìn người dùng có thể đi qua cùng một NAT và bị chặn oan, trong khi kẻ tấn công phân tán request qua nhiều IP, tài khoản hoặc API key vẫn có thể vượt giới hạn để quét định danh tài nguyên. Thậm chí một request `POST /exports` có thể tạo công việc đọc hàng triệu bản ghi, còn 100 request `GET /health` gần như không tiêu tốn tài nguyên đáng kể. Đếm request không đúng theo **danh tính, hành động, tài nguyên và chi phí** vừa kém công bằng, vừa không bảo vệ được hệ thống.

Bài học **“Rate limit và quota”**, thuộc chương **Case study API** của module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`, dùng một tình huống API thực tế để vận dụng nguyên tắc **đặc quyền tối thiểu**, **mặc định an toàn**, **phòng vệ chiều sâu**, **xử lý lỗi theo hướng bảo vệ hệ thống**, **xác định ranh giới tin cậy** và **giảm bề mặt tấn công**. Trọng tâm không chỉ là đặt một con số RPS, mà là thiết kế chính sách, điểm thực thi, xử lý phân tán và kiểm thử sao cho giới hạn thực sự giảm rủi ro bảo mật mà không tự tạo ra lỗi khả dụng mới.

Rate limiting là một lớp kiểm soát chống lạm dụng và bảo vệ tài nguyên; **nó không thay thế xác thực, phân quyền, kiểm tra dữ liệu đầu vào hoặc giới hạn phạm vi truy cập**. Một request trái phép phải bị từ chối kể cả khi còn quota, và một request hợp lệ vẫn có thể bị trì hoãn khi ngân sách tài nguyên đã hết.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt rate limit, burst limit, quota, concurrency limit, payload limit, budget và cơ chế chống lạm dụng theo ngữ cảnh.
2. Xác định đúng đơn vị tính và danh tính có thẩm quyền để giới hạn theo API key, user, tenant, IP, action, resource hoặc workload.
3. Lựa chọn token bucket, leaky bucket, fixed/sliding window hoặc cơ chế giữ chỗ ngân sách dựa trên thuộc tính nghiệp vụ.
4. Thiết kế kiểm soát nhiều lớp cho gateway, API, worker, queue, database và downstream, không phụ thuộc vào một middleware duy nhất.
5. Xử lý bộ đếm phân tán, retry, idempotency, sự cố cache, network partition, clock skew và hành vi quá hạn mức theo hướng fail secure.
6. Kiểm thử race, bypass, burst, tải bất thường, tính công bằng và việc không làm lộ thông tin nhạy cảm qua response quota.
7. Xây thiết kế API có chính sách, chỉ số quan sát, phương án rollout và runbook điều chỉnh giới hạn an toàn.

## 2. Phân biệt những cơ chế thường bị gọi chung là “rate limit”

| Cơ chế | Câu hỏi trả lời | Ví dụ minh họa | Điều nó không giải quyết |
| --- | --- | --- | --- |
| **Rate limit** | Tối đa bao nhiêu hành động trong một khoảng thời gian? | 60 lần tạo request/phút cho một API key | Chi phí từng request có thể rất khác nhau |
| **Burst limit** | Cho phép dồn bao nhiêu thao tác ngay lập tức? | Tối đa 10 request đồng thời được nhận trong một đợt ngắn | Không giới hạn tổng sử dụng theo ngày |
| **Quota** | Được tiêu thụ bao nhiêu đơn vị trong một chu kỳ? | 20 GB dữ liệu xuất/tenant/tháng | Không tự bảo vệ khỏi burst gây nghẽn trong một giây |
| **Concurrency limit** | Bao nhiêu tác vụ đang chạy cùng lúc? | Mỗi tenant có tối đa 3 job export hoạt động | Không giới hạn số job hoàn tất theo tháng |
| **Payload / cardinality limit** | Một request được yêu cầu lớn đến đâu? | Tối đa 1.000 item trong batch | Không giới hạn số lần gọi liên tục |
| **Cost budget** | Tổng mức tài nguyên ước lượng/tính thực tế là bao nhiêu? | Mỗi GraphQL query tiêu thụ điểm theo độ sâu và số đối tượng | Ước lượng có thể sai nếu query plan thay đổi |
| **Adaptive protection** | Có cần giảm ngưỡng khi hệ thống suy giảm? | Giảm concurrency khi database bão hòa | Không chứng minh caller được phân quyền |

Một API trưởng thành thường kết hợp nhiều rào chắn. Ví dụ xuất báo cáo cần giới hạn request tạo job, số job đang chạy, số bản ghi/tệp tối đa, số byte xuất trong chu kỳ và quyền truy cập dữ liệu. Không thể thay toàn bộ bằng một `requests_per_minute`.

### 2.1. Quota khác quyền truy cập

Quyền `customer.export` trả lời **người dùng có được xuất dữ liệu này không**. Quota trả lời **người dùng/tenant đã dùng bao nhiêu trong ngân sách được cấp**. Một người không có quyền không thể “mua” thêm quyền bằng cách có quota cao, và một tenant có quyền vẫn có thể bị từ chối xuất khi đạt giới hạn nghiệp vụ.

### 2.2. Rate limit khác capacity planning

Giới hạn giúp điều phối nhu cầu và chống lạm dụng nhưng không tự tăng dung lượng CPU, database connection, băng thông hoặc quota của dịch vụ bên thứ ba. Ngưỡng tốt phải được tính từ **năng lực đo được**, đặc điểm request, mức phân bổ tài nguyên và yêu cầu sản phẩm; không dựa duy nhất vào một số phổ biến trên Internet.

## 3. Threat model: giới hạn nhằm bảo vệ tài sản nào?

Các tài sản của hệ thống API bao gồm tính sẵn sàng, độ trễ chấp nhận được, dữ liệu cá nhân, tài nguyên tính phí, ngân sách bên thứ ba, trạng thái giao dịch và công bằng giữa tenant. Khi chuẩn bị chính sách, phân tích ít nhất các tình huống:

| Kịch bản | Điểm vào | Hậu quả | Kiểm soát bổ trợ |
| --- | --- | --- | --- |
| Brute force mật khẩu/OTP | `/login`, `/verify-otp` | Chiếm tài khoản, tăng chi phí gửi mã | Rate limit theo account và nguồn, MFA, phát hiện gian lận |
| Enumeration/IDOR | `GET /users/{id}` | Tiết lộ sự tồn tại hoặc dữ liệu | Authz theo đối tượng; giới hạn chống quét chỉ là lớp bổ sung |
| Request flood | Public API, webhook | Cạn worker/connection, tăng lỗi 5xx | Edge filtering, concurrency, queue, autoscaling hợp lý |
| Expensive query | Search, GraphQL, analytics | CPU/DB bão hòa từ ít request | Complexity budget, pagination, giới hạn dữ liệu |
| Bulk export | `POST /exports` | Rò hoặc tiêu tốn tài nguyên | Authz, quota theo tenant/byte, concurrency và audit |
| Self-inflicted retry storm | Client SDK, worker | Khuếch đại lỗi downstream | Backoff, jitter, idempotency, bounded retries |
| Billing/resource exhaustion | API gọi SMS/email/AI/third party | Tốn chi phí vượt dự toán | Budget theo chủ thể, per-operation limit, cảnh báo |
| Noisy neighbor | Một tenant tạo tải lớn | Tenant khác giảm khả dụng | Per-tenant fairness, resource isolation |
| Credential bị lộ | API key bị đánh cắp | Gọi API trong phạm vi key, tiêu tốn quota | Scope hẹp, rotate/revoke, anomaly detection |

**Giả định cần nói rõ:** kẻ tấn công có thể có tài khoản hợp lệ, đổi IP, có nhiều khóa, gửi request song song, làm client retry hoặc lợi dụng các đường gọi trực tiếp tới worker. Không nên coi `X-Forwarded-For` do người gọi tự khai là danh tính đáng tin, cũng không coi mọi hành vi lớn là tấn công; batch hợp lệ có thể cần quota riêng.

## 4. Sơ đồ API và ranh giới tin cậy

Ví dụ nền tảng SaaS có API công khai cho người dùng và API nội bộ phục vụ tác vụ:

```mermaid
flowchart TD
    C[Client / API consumer] --> E[Edge / WAF / LB]
    E --> G[Gateway: identity và giới hạn thô]
    G --> A[API: AuthN và AuthZ]
    A --> L[Rate / quota decision service]
    L --> K[(Counter store)]
    A -->|Được phép| S[Business handler]
    S --> D[(Database / storage)]
    S --> Q[(Job queue)]
    Q --> W[Worker có identity riêng]
    W --> B[Concurrency / cost budget]
    B --> D
    L --> T[(Telemetry và audit)]
    W --> T
```

Các đường có trách nhiệm khác nhau:

- **Client → edge:** giới hạn lưu lượng thô, kết nối và request malformed. Một IP chỉ là tín hiệu, không phải danh tính khách hàng đáng tin.
- **Gateway → API:** xác thực token/audience/scope; nếu gateway cung cấp identity context thì API phải nhận nó qua ranh giới đã bảo vệ, không qua header bên ngoài tự khai.
- **API → limiter:** dùng principal, tenant, action, endpoint class và cost đã **được máy chủ xác minh**. Caller không được tự ghi mình thuộc gói quota cao.
- **API → storage/DB:** giới hạn không thay authorization và kiểm soát tenant tại dữ liệu.
- **Queue → worker:** job có nguồn xác thực và phạm vi; worker kiểm tra concurrency/cost cùng quyền tại thời điểm thực thi.
- **Observability:** ghi thông tin cần thiết để điều tra, tránh lưu API key, token, dữ liệu khách hàng hoặc IP vượt mục đích được phê duyệt.

Vẽ sơ đồ không làm limiter tự an toàn: cần xác nhận điểm triển khai, routing đường vòng, danh tính service, tính nhất quán bộ đếm và đường hồi phục khi một tầng lỗi.

## 5. Đơn vị giới hạn: giới hạn ai, cái gì và ở đâu?

Một rule có thể được định nghĩa theo bộ thuộc tính:

```text
policy = f(
  verified_principal,
  verified_tenant,
  api_key_scope,
  operation_class,
  resource_id,
  risk_level,
  subscription_plan,
  trusted_network_context
)
```

Đừng biến tất cả thuộc tính thành một khóa cache vô hạn chiều; hãy chọn **tập khóa có ý nghĩa** và ngân sách kế thừa. Ví dụ:

| Phạm vi | Ưu điểm | Rủi ro nếu chỉ dùng nó |
| --- | --- | --- |
| IP nguồn đã chuẩn hóa | Có tác dụng trước xác thực và chống flood thô | NAT/CDN, IPv6, proxy và IP phân tán gây sai |
| User ID đã xác thực | Công bằng theo tài khoản | Kẻ tấn công tạo nhiều tài khoản, một user có nhiều khóa |
| API key ID đã xác minh | Tách ứng dụng/integration | Đổi key để né giới hạn nếu tenant không có quota tổng |
| Tenant/organization ID | Bảo vệ hệ thống khỏi noisy neighbor | Một tenant đông người cần chia quota có kiểm soát |
| Endpoint/action class | Phân biệt GET nhẹ và export nặng | Có thể bỏ sót chi phí query thực tế |
| Resource ID | Bảo vệ đối tượng đắt đỏ hoặc dễ bị quét | Cardinality cao; người gọi có thể đổi resource liên tục |
| Region/workload | Giới hạn capacity tại điểm chạy | Một tenant có thể tiêu thụ nhiều region |

### 5.1. Bảo vệ trước xác thực và sau xác thực

**Trước xác thực:** áp dụng giới hạn thô tại edge theo tín hiệu mạng đáng tin, kích thước request và số kết nối; điều này ngăn các request vô danh làm quá tải ngay chính dịch vụ xác thực. **Sau xác thực:** áp dụng quota theo user, tenant, API key, scope và chi phí thực. Chỉ dùng rate limit sau khi `authorize()` có thể khiến kẻ tấn công làm cạn dịch vụ authz trước khi limiter chạy.

Một số endpoint như login phải kết hợp giới hạn theo **tài khoản đích** và **tín hiệu nguồn**; chỉ chặn theo tên tài khoản có thể khiến người xấu cố ý khóa hoặc làm suy giảm trải nghiệm của nạn nhân. Cơ chế tăng cường/khôi phục cần được thiết kế để không biến rate limit thành công cụ từ chối dịch vụ có chủ đích.

### 5.2. X-Forwarded-For và chuỗi proxy

Địa chỉ client chỉ nên được lấy từ kết nối hoặc chuỗi proxy đáng tin theo cấu hình cụ thể. Không lấy `X-Forwarded-For` do client tự gửi làm khóa độc lập; kẻ tấn công có thể thay giá trị để né giới hạn hoặc gây khóa sai người. Cần xác định trusted proxy hops, chuẩn hóa IPv4/IPv6, xử lý NAT và đảm bảo đường vào service không thể bypass proxy đã triển khai.

## 6. Thiết kế chính sách theo cấp bậc

Một request có thể cần vượt nhiều ngân sách cùng lúc:

```text
Global service capacity
  -> Region / deployment capacity
     -> Tenant quota
        -> Principal / API-key rate
           -> Operation cost / endpoint limit
              -> Concurrency và downstream guardrail
```

Ví dụ minh họa (không phải ngưỡng khuyến nghị chung):

| Quy tắc | Giá trị mô phỏng | Mục đích |
| --- | --- | --- |
| Global admission | 10.000 đơn vị chi phí/giây | Bảo vệ tổng năng lực dịch vụ |
| Tenant request rate | 300 request/phút | Giảm noisy neighbor |
| API key burst | 30 token trong bucket | Cho phép tải ngắn, chặn burst quá lớn |
| Search query cost | Tối đa 200 điểm/request | Ngăn một truy vấn quá sâu/đắt |
| Export jobs | 2 job đang chạy/tenant | Bảo vệ worker và database |
| Export monthly quota | 5 GB dữ liệu/tenant/tháng | Ngân sách tài nguyên và sản phẩm |
| Authentication attempts | Policy riêng theo nguồn/tài khoản/rủi ro | Giảm brute force mà tránh lockout gây hại |

Số liệu phải được **đo, kiểm thử tải và xét rủi ro** trước khi áp dụng. Gói doanh nghiệp có quota cao hơn không được phép vượt giới hạn cứng của năng lực chung hoặc bypass chính sách truy cập. Một request chỉ được nhận khi tất cả ngân sách **bắt buộc tương ứng** đều hợp lệ.

### 6.1. Kết hợp bộ đếm mà không trừ hai lần

Nếu một request cần vừa hạn mức tenant vừa hạn mức user, quy trình quyết định phải tránh tình huống trừ quota tenant rồi phát hiện user hết token nhưng không hoàn trả phần giữ chỗ. Có thể dùng reservation được xác thực, atomic multi-bucket operation khi cùng storage hỗ trợ, hoặc cơ chế bù trừ và idempotency rõ. Kiến trúc phân tán không mặc định có giao dịch nguyên tử xuyên mọi vùng/counter store; điều này cần được mô tả thành hợp đồng chấp nhận sai số hoặc chọn nguồn điều phối phù hợp.

## 7. Token bucket và burst control

**Token bucket** lưu số token còn lại tối đa `capacity`. Token được bổ sung theo tốc độ `refill_rate`, và mỗi request hợp lệ tiêu thụ một số token tương ứng `cost`.

Với `C` là dung lượng bucket, `r` là tốc độ bổ sung token/giây, `t` là thời điểm đánh giá và `t_prev` là thời điểm cập nhật trước:

\[
T_{new}=\min(C, T_{prev}+r\cdot\max(0,t-t_{prev}))
\]

Request có chi phí `c` được nhận nếu `T_new >= c`, sau đó còn `T_new - c`. Khi từ chối, bucket không được tự xuất token ngoài giới hạn. Trong hệ thống thực, thời gian, đơn vị chi phí, số học thập phân, concurrency và việc hết hạn key cần được xử lý nhất quán.

### 7.1. Ví dụ cụ thể

Giả sử bucket có dung lượng 10 token, refill 2 token/giây và mỗi request tốn 1 token. Khi đầy, client có thể thực hiện 10 request liên tục; sau đó tốc độ dài hạn được điều tiết bởi refill. Nếu một operation tốn 5 token, nó không thể đi qua khi bucket chỉ còn 3 token. Không nên cho client tự quyết định `cost=0`.

### 7.2. Pseudocode đánh giá nguyên tử

```text
consume(bucket_key, verified_cost, now):
    require(verified_cost > 0)
    atomically:
        state = load(bucket_key) or initial_full_bucket()
        elapsed = clamp_nonnegative(now - state.last_update)
        tokens = min(capacity, state.tokens + elapsed * refill_rate)

        if tokens < verified_cost:
            save(tokens, now)
            return DENIED(retry_after_estimate)

        save(tokens - verified_cost, now)
        return ALLOWED
```

Giả mã không biểu diễn API hoàn chỉnh. **Atomically** phải được bảo đảm bởi cơ chế như transaction/compare-and-swap hoặc thao tác server-side phù hợp. Nếu hai instance cùng đọc `tokens=1` rồi cùng ghi `tokens=0` không đồng bộ, cả hai request có thể được nhận. Chỉ thêm `synchronized` trên từng process không sửa được race xuyên nhiều instance.

## 8. Các thuật toán thường dùng và đánh đổi

| Thuật toán | Cách hoạt động | Ưu điểm | Giới hạn |
| --- | --- | --- | --- |
| Fixed window | Đếm số request trong cửa sổ thời gian cố định | Đơn giản, ít trạng thái | Có thể dồn gần gấp đôi ngưỡng quanh ranh giới hai cửa sổ |
| Sliding log | Giữ timestamp của từng event trong cửa sổ trượt | Chính xác theo cửa sổ | Tốn bộ nhớ/ghi với lưu lượng lớn |
| Sliding window counter | Kết hợp bộ đếm cửa sổ hiện tại và trước theo trọng số | Gọn hơn sliding log | Là xấp xỉ, cần định lượng sai số |
| Token bucket | Token tái tạo đều; chấp nhận burst giới hạn | Linh hoạt với burst, chi phí theo request | Phải xử lý cập nhật nguyên tử và clock |
| Leaky bucket / pacing | Điều tiết đầu ra với tốc độ tương đối đều | Hữu ích cho downstream cần dòng ổn định | Có thể tăng độ trễ, hàng đợi cần giới hạn |
| Concurrency semaphore | Cấp slot cho tác vụ đang chạy | Bảo vệ tài nguyên hữu hạn | Cần xử lý slot rò rỉ khi worker crash |
| Cost quota ledger | Trừ ngân sách theo chi phí thực hoặc giữ chỗ | Phù hợp export, AI/GraphQL, thanh toán | Cần xử lý idempotency, hoàn trả và đối soát |

**Fixed window boundary burst:** giới hạn 100 request/phút có thể nhận 100 request ngay trước cuối phút và 100 request ngay đầu phút sau, khiến tải dồn trong thời gian ngắn. Nếu hệ thống chịu burst kém, cần thêm bucket/concurrency hoặc giới hạn ở lớp thấp hơn.

**Leaky bucket** đôi khi được dùng để mô tả hàng đợi xả đều, đôi khi triển khai thành counter trạng thái. Khi thiết kế, hãy ghi rõ **ngữ nghĩa thực tế** (admission, queue, drop, pacing) thay vì chỉ nêu tên thuật toán.

## 9. Quota theo chi phí: một request không đồng nghĩa một đơn vị công việc

Rate limit dạng `1 request = 1 token` không đủ với query có pagination lớn, GraphQL nested selection, AI inference, xuất dữ liệu, tính toán báo cáo hoặc API gọi downstream nhiều lần.

Ví dụ một `GET /orders?limit=1000` có thể tốn hơn `GET /orders?limit=10`. Nếu cho client đặt `limit=1000000` rồi chỉ tính một request, họ có thể gây quá tải ngay trong một lượt gọi. Giải pháp:

- **Input bound:** số record, độ sâu, kích thước body, số trường và thời gian chạy tối đa.
- **Cost estimation:** giá trị cost do server tính từ truy vấn đã parse/validate, không tin tham số `request_cost` của client.
- **Cost reservation:** giữ trước ngân sách cho tác vụ lớn, định nghĩa hoàn trả khi không chạy hoặc khi kết quả nhỏ hơn dự kiến.
- **Execution guardrail:** timeout, giới hạn memory/CPU, DB statement timeout và downstream budget ngay khi thực thi.
- **Quota accounting:** ghi nhận chi phí thực theo đơn vị rõ ràng như bytes, rows, operations hoặc provider credits.

### 9.1. Cost model minh họa

```text
search_cost = base_cost
            + page_size * row_cost
            + selected_expensive_fields * field_cost
            + bounded_join_complexity

server_side_assert(page_size <= MAX_PAGE_SIZE)
server_side_assert(search_cost <= MAX_COST_PER_REQUEST)
reserve_budget(verified_tenant, search_cost)
```

Không để một công thức ước lượng đơn giản được coi như chứng minh runtime không vượt chi phí: dữ liệu skew, query plan xấu, số lần retry và fan-out có thể làm tiêu thụ thực tế tăng. Giới hạn cost cần được đo và hiệu chỉnh bằng telemetry, đồng thời có biện pháp hard cap tại engine thực thi.

## 10. Quota theo chu kỳ: dùng bao nhiêu, ai trả và khi nào reset?

Quota thường được dùng cho ngân sách tài nguyên theo ngày/tháng, gói dịch vụ, giới hạn bên thứ ba hoặc bảo vệ dữ liệu. Khác rate limit ngắn hạn, quota cần định nghĩa:

1. **Chủ sở hữu ngân sách:** tenant, organization, project, API key hay user; nếu nhiều API key thuộc cùng tenant, có quota tổng hay không?
2. **Đơn vị đo:** request hợp lệ, dữ liệu thực đọc, số byte công bố, số tệp, phút tính toán hoặc đơn vị chi phí bên thứ ba.
3. **Điểm tính phí:** request được chấp nhận, job bắt đầu, job kết thúc hay output được trao? Các thao tác thất bại có bị tính và tính bao nhiêu?
4. **Chu kỳ:** rolling 24 giờ, ngày UTC, tháng theo hợp đồng hay kỳ billing; time zone và thời điểm reset được xử lý rõ.
5. **Giữ chỗ và hoàn trả:** reservation còn hiệu lực bao lâu, bị worker crash hoặc request retry thì xử lý ra sao?
6. **Phạm vi toàn cục:** quota có áp dụng chung nhiều region hay từng region? Nếu vùng tách mạng thì có cho vượt tạm thời hay phải chờ?
7. **Điều chỉnh:** ai được tăng quota, theo quy trình nào, có audit, giới hạn trần và thời hạn?

### 10.1. Mô hình reserve–settle–release

Đối với job xuất dữ liệu:

```text
REQUESTED  -> RESERVATION_CREATED -> QUEUED -> RUNNING
                          |                         |
                          | timeout/cancel          | success
                          v                         v
                      RELEASED                 SETTLED
                                                    |
                                             usage ledger updated
```

Nếu ước lượng phải giữ trước 500 MB nhưng job chỉ tạo 120 MB, hệ thống cần quy tắc quyết toán phần chênh lệch. Nếu job bị hủy, cơ chế dọn reservation phải có thời hạn và idempotency; không được “trả lại” ngân sách hai lần vì hai consumer cùng xử lý sự kiện cancel.

### 10.2. Hạch toán đồng thời và ledger

Một quota theo tháng có thể được biểu diễn bằng **usage ledger** (sổ ghi nhận sử dụng), nơi mỗi sự kiện tính chi phí có `operation_id` duy nhất và số đơn vị đã xét duyệt. Khi nhiều job đồng thời yêu cầu ngân sách còn lại, việc **kiểm tra số dư và giữ chỗ** cần đủ tính nguyên tử để không cho cả hai tiêu hết cùng một phần. Với hệ thống eventual consistency, có thể dùng escrow/quota allocation theo vùng và đối soát, nhưng phải xác định ngưỡng oversubscription chấp nhận được; với giới hạn an toàn cứng, cần chặn khi thiếu nguồn quyết định đủ tin cậy.

## 11. Rate limiter phân tán: race, consistency và clock

Một limiter lưu biến đếm trong bộ nhớ từng instance có thể hoạt động trong thử nghiệm đơn máy nhưng thất bại khi scale ngang. Ví dụ, giới hạn 100 request/phút, có 10 API instances, mỗi instance cấp 100 request ⇒ tổng có thể lên gần 1.000 request/phút nếu request được phân phối rộng và không có ngân sách chung.

### 11.1. Các mô hình triển khai

| Mô hình | Khi phù hợp | Rủi ro cần tính |
| --- | --- | --- |
| Counter in-process | Throttle cục bộ, bảo vệ CPU instance | Không phải quota toàn tenant, reset khi restart |
| Shared atomic store | Rate limit theo key chung nhiều instance | Độ trễ, hotspot, availability và consistency khi failover |
| Sharded counters | Số lượng key lớn | Định tuyến key, rebalancing và thay đổi shard |
| Region-local budget | API đa vùng, cần giảm round trip | Một tenant có thể dùng nhiều vùng; tổng mức cần phân bổ |
| Central quota service | Quyết định ngân sách toàn cục có thẩm quyền | Độ trễ, điểm lỗi và năng lực chịu tải |
| Hybrid local admission + global quota | Edge bảo vệ nhanh, backend giữ ngân sách tổng | Phức tạp về phân bổ và độ lệch |

**Atomicity không đồng nghĩa global linearizability.** Một thao tác cập nhật nguyên tử trên một node lưu trữ có thể bị mất/ghi đè khi failover bất đồng bộ hoặc khi nhiều region có replica độc lập. Thiết kế phải mô tả bảo đảm thực tế của storage và mức sai số tối đa chấp nhận được.

### 11.2. Độ lệch đồng hồ

Nếu mỗi API instance tự dùng clock để tính TTL, cửa sổ hoặc token refill, clock skew có thể gây refill quá mức hoặc giữ quota vô hạn. Có thể dùng thời gian do counter store cấp, clock monotonic cho elapsed time cục bộ khi phù hợp, và quy tắc clamp thời gian âm. Dùng timestamp từ client để quyết định quota là ranh giới nguy hiểm: client có thể cố ý gửi thời gian giả.

### 11.3. Key cardinality và hotspot

Một attacker có thể tạo vô số API key giả, IP biến thể hoặc resource ID để khiến limiter sinh hàng triệu key và tự quá tải. Cần chuẩn hóa khóa, từ chối identity chưa được xác thực, giới hạn cardinality, TTL dọn state và chính sách coarse-grained cho lưu lượng chưa xác minh. Đồng thời một tenant rất lớn có thể trở thành hot key; chiến lược phân mảnh phải không làm mất bất biến quota tổng.

## 12. Ranh giới nhận diện: IP, API key, tenant và service identity

Trong API case study, thứ tự kiểm soát nên phản ánh ranh giới:

```mermaid
sequenceDiagram
    participant C as Client
    participant E as Edge
    participant A as API
    participant Z as AuthZ
    participant L as Limiter
    participant H as Handler
    C->>E: Request + token
    E->>E: Kiểm tra kích thước, kết nối, giới hạn thô
    E->>A: Forward qua đường tin cậy
    A->>A: Xác thực credential và tenant
    A->>L: Check principal/tenant/action/cost đã xác minh
    L-->>A: ALLOW / THROTTLED / UNKNOWN
    A->>Z: Kiểm tra quyền actor-action-resource
    Z-->>A: ALLOW / DENY / UNKNOWN
    A->>H: Chỉ khi các điều kiện bắt buộc đạt
    H-->>C: Result hoặc job reference
```

Sơ đồ là một trình tự có thể dùng; thứ tự authz và quota thực tế thay đổi theo chi phí của mỗi kiểm tra, privacy và loại API. Điều không được phá vỡ là **không handler nhạy cảm nào thực thi khi thiếu quyết định authz đáng tin**; limiter không được tự suy ra role/tenant từ dữ liệu không xác thực.

### 12.1. Giới hạn không cho phép né phân quyền

Ví dụ `POST /tenant/B/exports` với API key của tenant A. Đừng chỉ tạo limiter key dựa trên tenant B trong URL, vì client có thể ép ngân sách của B bị cạn. Trước khi trừ quota tenant, phải xác minh thuộc tính tenant đích thuộc quyền caller hoặc tính phí theo **principal thực**, tránh biến rate limiter thành công cụ denial-of-wallet với nạn nhân.

### 12.2. Đường nội bộ không mặc nhiên miễn giới hạn

Một worker nội bộ bị lỗi có thể tạo retry storm mạnh hơn client thông thường. Service-to-service APIs nên có xác thực workload, giới hạn theo service identity/action và ngân sách downstream. Không nên tạo `if internal: bypass_all_limits` khi định nghĩa “internal” chỉ dựa trên IP hoặc một header dễ giả.

## 13. Thiết kế response API khi bị giới hạn

Với HTTP API, **429 Too Many Requests** là phản hồi thông dụng cho yêu cầu bị từ chối vì vượt rate limit. Server có thể cung cấp thông tin chờ phù hợp, ví dụ `Retry-After`, nhưng không nên đưa dữ liệu quota của tenant khác hoặc logic phát hiện gian lận nhạy cảm vào response.

### 13.1. Ví dụ phản hồi

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 12
Cache-Control: no-store

{
  "type": "https://api.example.invalid/problems/rate-limited",
  "title": "Too many requests",
  "status": 429,
  "detail": "Try again after the indicated delay.",
  "request_id": "req_52a9"
}
```

Đây là ví dụ minh họa: đường dẫn `.invalid` không phải endpoint có thật. `Retry-After` là tín hiệu để client điều tiết, không phải cam kết chắc chắn request tiếp theo được nhận. Không nên trả danh sách key, ngưỡng chi tiết của nhiều tenant hoặc thông tin về thuật toán chống lạm dụng.

### 13.2. Phân biệt 429, 401, 403 và 503

| Điều kiện | Phản hồi điển hình | Lưu ý |
| --- | --- | --- |
| Không có credential hợp lệ | 401 theo hợp đồng xác thực API | Có thể giới hạn trước auth để chống flood |
| Danh tính hợp lệ nhưng thiếu quyền | 403 hoặc mã che giấu tài nguyên theo chính sách | Quota còn không biến DENY thành ALLOW |
| Vượt rate limit đã xác định | 429 | Dùng thông tin retry an toàn, không tiết lộ tenant khác |
| Limiter hoặc dependency quan trọng không xác định được quyết định | 503/loại lỗi phù hợp với hợp đồng API | Không giả vờ đã vượt quota nếu thực ra hệ thống kiểm soát lỗi |
| Quota nghiệp vụ/billing hết | 429 hoặc response lỗi miền nghiệp vụ có tài liệu rõ | Phải phân biệt từ chối tạm với cần nâng hạn mức |

Thứ tự response có thể được thiết kế để tránh enumeration và giữ tính nhất quán: một endpoint nhạy cảm có thể không tiết lộ sự tồn tại tài nguyên qua sự khác biệt giữa 403/404/429. Không cần khẳng định mọi trường hợp bắt buộc dùng cùng một mã; quan trọng là **hợp đồng ổn định, an toàn, đo được**.

### 13.3. Client retry đúng cách

SDK nên tôn trọng `Retry-After`, exponential backoff kèm jitter và giới hạn số lần retry, tổng deadline, ngân sách thử lại. Không retry vô hạn, không tạo `POST` trùng tác động khi không có idempotency key, và không đồng loạt retry ngay khi cửa sổ quota reset.

## 14. Retry storm, idempotency và quota accounting

Một request có thể đi qua API, tạo job rồi response mất do network; client không biết đã thành công nên gửi lại. Nếu hệ thống tính quota và thực thi một lần ở mỗi request, có thể vừa **trừ tiền/ngân sách hai lần** vừa tạo hai job xuất.

Thiết kế idempotency cho tác vụ tạo tài nguyên:

```text
POST /exports
Idempotency-Key: client-generated-unique-key
Authorization: valid-token

Server:
  1. Authenticate caller, verify tenant and permission.
  2. Scope idempotency key to principal + tenant + operation.
  3. Verify request fingerprint against existing key use.
  4. Atomically find-or-create a job and its quota reservation.
  5. Return same job reference for safe retries.
```

**Idempotency key không phải credential**: nó không thay authn/authz; không được cho phép key từ tenant khác truy cập kết quả hoặc thay đổi tham số khác mà vẫn nhận job cũ. Đặt thời hạn lưu phù hợp và kiểm tra body fingerprint theo cách tránh lưu dữ liệu cá nhân không cần thiết.

### 14.1. Đếm request hay đếm operation?

Đếm request tại edge phục vụ bảo vệ capacity, nên retry vẫn là một request tiêu tốn tài nguyên và có thể bị tính rate. Quota **nghiệp vụ** như “10 báo cáo hoàn tất/tháng” thường cần tính theo operation/job duy nhất. Hai lớp có thể có quy tắc tính khác nhau; tài liệu phải định nghĩa rõ.

### 14.2. Budget của retry ở tầng service

Ngay cả client hợp lệ có backoff đúng, internal worker có thể nhân một request thành 50 lần gọi downstream. Mỗi service nên có deadline, retry budget và circuit breaker thích hợp; không cho phép mỗi tầng retry 3 lần tạo tổng (3^n) nỗ lực ở chuỗi nhiều tầng. Với một giao dịch không idempotent, retry phải có mã nhận diện operation và policy bảo vệ riêng.

## 15. Concurrency: bảo vệ những thứ rate limit không bảo vệ

Rate limit 60 request/phút vẫn có thể nhận cùng lúc 60 tác vụ kéo dài 90 giây, gây cạn DB connection hoặc worker. **Concurrency limit** giới hạn số công việc đang sử dụng tài nguyên hữu hạn:

```text
if active_exports_for_tenant >= 2:
    reject_or_queue_with_bounded_wait()
else:
    acquire_slot_with_lease()
    run_export()
    release_slot_idempotently()
```

Trong hệ thống phân tán, một slot cần có **lease/expiry** hoặc điều phối chống thất thoát khi worker crash. Nhưng khi lease hết hạn mà worker cũ vẫn chạy, không được để cả worker cũ và mới cùng ghi tác động nhạy cảm: nơi nhận cần kiểm tra fencing token hoặc trạng thái job có thẩm quyền khi commit.

| Tình huống | Lỗi dễ gặp | Cách kiểm chứng |
| --- | --- | --- |
| Hai worker cùng acquire slot | Đều thấy còn 1 slot | Atomic acquire và negative concurrency test |
| Worker crash trước release | Slot tồn tại mãi | Lease/garbage collection và reconciliation |
| Lease hết hạn, worker cũ còn ghi | Có hai publisher cùng job | Fencing/version tại nơi xuất kết quả |
| Queue đầy | Vẫn nhận job vô hạn | Admission control, bounded queue và backpressure |
| Tenant khác thiếu tài nguyên | Một tenant chiếm mọi worker | Fair scheduling, pool hoặc budget tách biệt |

Concurrency control nên gắn với **tài nguyên thật**. Chẳng hạn, giới hạn slot theo tenant chưa đủ nếu một tenant được phép chiếm hết pool chung; cần thêm global cap và phương pháp phân bổ công bằng.

## 16. GraphQL, batch API, pagination và fan-out

Một API cho phép gói nhiều yêu cầu vào một HTTP call có thể né limiter đếm request thô:

- GraphQL query lồng nhiều level hoặc aliases gây N+1 DB queries.
- REST batch cho phép 1 request chứa 10.000 operations.
- Search/pagination `limit` không giới hạn làm một request đọc khối lượng lớn.
- Webhook hoặc event handler gọi hàng trăm dịch vụ downstream theo một input.
- Endpoint upload cho phép file lớn hoặc giải nén bùng nổ kích thước.

### 16.1. Giới hạn theo công việc thực

Đặt giới hạn tại parser/scheduler: độ sâu query, số node, độ phức tạp truy vấn, `max_batch_items`, số trang, thời hạn xử lý, output bytes, fan-out và số request downstream. Với GraphQL, **cost theo AST/schema đã xác minh** có thể tốt hơn chỉ đo số byte query, nhưng vẫn cần chặn tại DB/worker vì runtime cost không phải lúc nào dự đoán chính xác.

### 16.2. Test bypass bằng batching

```text
Given: request_rate_limit = 100/minute, max_batch_items = 50.
When:  Client gửi một request chứa 5.000 items.
Then:  Batch bị từ chối trước khi cấp tài nguyên tốn kém.
And:   Không có 5.000 tác vụ downstream được tạo.
```

Nếu API tự chia một batch 5.000 phần tử thành 100 job mà limiter chỉ trừ 1 token, cần budget theo tổng số operation/cost hoặc hạn mức phân tách. Không thể coi một endpoint “nội bộ” là an toàn chỉ vì người dùng không gọi trực tiếp.

## 17. Noisy neighbor và công bằng giữa tenant

Trong SaaS đa tenant, bảo vệ tổng capacity không đủ nếu tenant lớn chiếm quá nhiều slot làm tenant khác bị timeout. Phân bổ công bằng có thể gồm per-tenant rate, weighted fair queueing, reserved capacity, admission khi tải cao hoặc pool chuyên biệt cho workload rủi ro.

| Mục tiêu | Cách tiếp cận | Rủi ro/đánh đổi |
| --- | --- | --- |
| Bảo vệ tenant nhỏ | Trần per-tenant và queue công bằng | Tenant lớn có thể thấy throughput thấp hơn |
| Hỗ trợ hợp đồng enterprise | Weight hoặc capacity riêng có kiểm soát | Không cho VIP vượt global safety cap |
| Tính sẵn sàng cho API quan trọng | Ưu tiên request phân loại đúng | Client có thể giả `priority=critical` nếu không xác minh |
| Bảo vệ DB | Concurrency per query class | Cần phân loại query chính xác |
| Chống tenant quét toàn hệ thống | Quota hợp nhất theo tổ chức, key và user | Điều kiện mapping tenant phải đáng tin |

### 17.1. Tránh tự gây denial-of-service do quota

Kẻ tấn công có thể spam thử đăng nhập với username nạn nhân để khiến nạn nhân bị chặn. Một tenant admin có thể tạo nhiều API key để tiêu hết quota chung rồi khiến mọi người trong tổ chức bị ảnh hưởng. Cần kết hợp phát hiện bất thường, phân biệt đối tượng đích với nguồn phát, điều tiết có mức và cơ chế khôi phục được bảo vệ; đừng tự khóa tài khoản chỉ dựa vào counter không chứng minh được danh tính người thực hiện.

### 17.2. Quy tắc ưu tiên phải được xác minh

Không tin header `X-Priority: emergency`, query `tier=premium` hoặc plan ID do caller tự cung cấp. Tier và policy lấy từ hệ thống có thẩm quyền, có cache/version/expiry và quy tắc fallback khi chưa đồng bộ. Nếu không biết một tenant có quyền quota cao hay không, không được âm thầm cho hạn mức vô hạn.

## 18. Rate limiter lỗi: fail secure nhưng không tạo điểm lỗi toàn cục

Một limiter phụ thuộc Redis, KV store hoặc quota service có thể timeout. Có hai anti-pattern trái ngược:

- **Fail open vô điều kiện:** mọi request được nhận khi counter store chết; kẻ tấn công có thể nhắm chính counter store để vô hiệu bảo vệ.
- **Fail closed vô điều kiện trên mọi endpoint:** một sự cố limiter khiến cả health check, nội dung công khai hoặc thao tác phục hồi ngừng hoạt động.

Thiết kế cần phân loại theo **mức rủi ro** và **loại năng lực**:

| Đường xử lý | Nếu limiter không thể trả quyết định tin cậy | Kiểm soát bổ sung |
| --- | --- | --- |
| Export dữ liệu nhạy cảm/bulk | Hoãn/từ chối nhận job mới theo chính sách | Authz, global cap, queue cap, audit |
| API thanh toán có hạn mức cứng | Không thực thi vượt giới hạn khi không xác minh được ngân sách | Transaction/ledger có thẩm quyền |
| Login/OTP | Giảm/từ chối lưu lượng nghi ngờ theo policy; không bỏ kiểm soát | Bảo vệ edge, phát hiện abuse, quy trình khôi phục |
| Dữ liệu công khai ít tốn kém | Có thể cho phục vụ với fallback local cap giới hạn | Edge/throttle, circuit breaker, capacity guard |
| Health/recovery có quyền phù hợp | Cơ chế bypass đã định nghĩa, phạm vi hẹp | Không dựa trên header client; audit và authn |
| Internal worker retry | Chặn/giảm concurrency, dừng tự retry không giới hạn | Retry budget, circuit breaker, queue limit |

### 18.1. Trạng thái `UNKNOWN` cần được xử lý riêng

```text
ALLOW    = Quyết định quota/rate hợp lệ và còn ngân sách.
LIMITED  = Quyết định hợp lệ rằng đã vượt ngân sách.
UNKNOWN  = Không đánh giá được do timeout, state cũ hoặc lỗi cấu hình.
```

`UNKNOWN` không đồng nghĩa `LIMITED` vì vận hành cần biết limiter lỗi, nhưng với hành động nhạy cảm **UNKNOWN không được tự trở thành ALLOW**. Một local emergency budget được kiểm soát có thể hỗ trợ khả dụng nếu có global cap, thời hạn và mức overshoot đã phân tích; không nên tự tạo “quota vô hạn” khi mất kết nối.

### 18.2. Cẩn thận với cache stale và failover

Nếu counter được cập nhật bất đồng bộ, một region hoặc replica có thể đọc ngân sách cũ và cho phép vượt quota. Chọn bảo đảm nhất quán theo hậu quả: quota billing có thể có cơ chế đối soát; hạn mức giao dịch tài chính hoặc quyền chi tiêu an toàn cứng cần quyết định tại nguồn đủ mạnh. Đừng khẳng định một counter `INCR` đơn lẻ trên replica đồng nghĩa quota toàn cầu chính xác.

## 19. Case study xuyên suốt: API xuất dữ liệu khách hàng đa tenant

### 19.1. Bối cảnh và yêu cầu

Một hệ thống SaaS có các endpoint:

```http
GET  /v1/customers?limit=50
GET  /v1/customers/{customerId}
POST /v1/reports
GET  /v1/reports/{reportId}
GET  /v1/reports/{reportId}/download
```

Mỗi tenant có nhiều user và API key. `GET /customers` chủ yếu tiêu tốn DB read; `POST /reports` có thể tạo job xử lý hàng triệu bản ghi và file xuất chứa dữ liệu cá nhân. Một số tenant có hợp đồng nhiều tài nguyên hơn nhưng vẫn phải chia sẻ hạ tầng. Người dùng cần truy cập dữ liệu **đúng quyền**, hệ thống cần ngăn một tenant làm ảnh hưởng tenant khác và cảnh báo khi lượng export bất thường.

**Mục tiêu an toàn:** không đọc chéo tenant; không xuất khi không có quyền; không tạo job vượt capacity; giới hạn ngân sách export và công bằng; quản trị được lỗi limiter; không tạo tác động trùng do retry; không rò dữ liệu cá nhân qua telemetry.

### 19.2. Security invariants

```text
INV-01. API luôn xác thực actor và kiểm tra action/resource/tenant
        trước khi trả dữ liệu hoặc tạo công việc nhạy cảm.
INV-02. Request không được dựa vào tenant, role, cost hoặc plan
        do client tự khai để chọn quota có quyền cao hơn.
INV-03. Export job chỉ được tạo sau khi ngân sách và quyền hợp lệ
        được kiểm chứng theo hợp đồng đã định.
INV-04. Tổng số export đang chạy không vượt giới hạn an toàn
        khi có nhiều API instance/worker đồng thời.
INV-05. Retry cùng operation không tạo thêm report hoặc tính
        quota nghiệp vụ hai lần.
INV-06. Không thể biến timeout, cache stale hoặc mất quota service
        thành quyền xuất dữ liệu không giới hạn.
INV-07. Worker không được vượt quota downstream dù gateway
        đã nhận request trước đó.
INV-08. Một tenant không được chiếm hết capacity chung và làm
        mất đường phục vụ cần thiết của tenant khác theo policy.
INV-09. Mọi deny/limit nhạy cảm có tín hiệu giám sát cần thiết
        nhưng không lộ secret, token hoặc dữ liệu ngoài phạm vi.
INV-10. Thay đổi ngưỡng có owner, phê duyệt phù hợp, audit và
        khả năng rollback không mở quyền nguy hiểm.
```

### 19.3. Các lớp giới hạn được chọn

| Điểm | Bảo vệ | Ngân sách / thông tin đầu vào | Kết quả |
| --- | --- | --- | --- |
| Edge | Flood thô, kích thước, connection | IP/client network đã chuẩn hóa; endpoint class | Chặn request bất thường trước khi chiếm tài nguyên |
| API authn/authz | Kiểm tra chủ thể và quyền theo dữ liệu | Principal, tenant, action, resource có thẩm quyền | Thiếu quyền ⇒ từ chối độc lập quota |
| Rate limiter | Admission theo tenant/user/key | Key được xác minh và cost theo operation | Nếu vượt ⇒ 429 hoặc response miền nghiệp vụ |
| Quota ledger | Tổng byte/số report trong chu kỳ | Tenant, operation ID, reservation | Giữ chỗ/settle theo idempotency |
| Queue admission | Chống job flood | Giới hạn job đang chờ, tổng queue, TTL | Không nhận vô hạn khi worker chậm |
| Worker | Concurrency và phạm vi dữ liệu | Workload identity, job đã xác thực, slot, budget | Chặn/lùi job vượt capacity |
| DB/storage | Resource enforcement | Query scope, statement budget, object policy | Không tin API đã giới hạn là đủ |
| Telemetry | Phát hiện lạm dụng và drift | Policy version, decision, scope giả danh phù hợp | Cảnh báo, đối soát, audit |

Những lớp này không phải rào chắn độc lập tuyệt đối: nếu tất cả dùng cùng một nguồn trạng thái và nguồn đó lỗi, chúng có thể cùng thất bại. Vì thế cần phân tích failure domain, fallback và điểm bảo vệ cuối như giới hạn kết nối DB hoặc quota storage/cloud độc lập.

### 19.4. Quyết định quota theo nguy cơ

Thay vì áp dụng một quota giống nhau:

- `GET /customers/{id}`: rate theo user/tenant, authz theo object; nếu trả dữ liệu từ cache phải kiểm tra quyền theo hợp đồng.
- `GET /customers?limit=N`: cost theo số kết quả tối đa và bộ lọc; server áp dụng `MAX_PAGE_SIZE`.
- `POST /reports`: authz export + reservation số byte/đơn vị công việc dự kiến + job capacity + idempotency.
- `GET /reports/{id}`: authz resource, rate nhẹ; không tin report ID có thể đoán.
- `GET /reports/{id}/download`: authz download ở nơi thực thi, giới hạn số lần/bytes và bảo vệ link; quota không thay quyền.

Một ngưỡng có thể khác cho từng gói, nhưng **giới hạn truy cập dữ liệu và global safety cap** vẫn có hiệu lực với mọi gói.

## 20. Mẫu thực thi admission nhiều lớp

### 20.1. Giả mã xử lý request

```text
handle_create_report(request, verified_session):
    actor = require_authenticated_principal(verified_session)
    tenant = resolve_authoritative_tenant(actor, request.tenant_reference)
    scope = resolve_authoritative_report_scope(tenant, request.resource_ids)

    require_authorized(actor, "report.export", scope)
    normalized = validate_and_bound_report_parameters(request)
    cost = estimate_server_side_cost(normalized, scope)

    operation = verified_idempotency_scope(
        actor, tenant, "report.create", request.idempotency_key, normalized
    )

    admission = quota_service.reserve_once(
        tenant_id = tenant.id,
        operation_id = operation.id,
        cost = cost,
        policy_version = trusted_plan_policy(tenant),
        require_fresh_decision = true
    )

    if admission == LIMIT_REACHED:
        return throttled_response()
    if admission != ALLOWED:
        return unavailable_without_creating_sensitive_effect()

    job = persist_once_with_reservation(
        operation, verified_scope=scope, deadline=bounded_deadline()
    )
    publish_via_transactional_outbox(job)
    return accepted(job.id)
```

Đây là **giả mã kiến trúc**, không phải một API SDK có sẵn. Trong triển khai thực, cần bảo đảm reservation và việc tạo job có cơ chế phục hồi giao dịch; nếu quota service và database nằm trong hai failure domain, một lần gọi `reserve_once` không tạo ra atomicity xuyên hệ thống. Có thể dùng state machine, outbox, lease và reconciliation để giải quyết trường hợp đã reserve nhưng chưa tạo job, hoặc đã tạo job nhưng response bị mất.

### 20.2. Mô hình trạng thái job/quota

```mermaid
stateDiagram-v2
    [*] --> Received
    Received --> Rejected: Không có quyền / input không hợp lệ
    Received --> Throttled: Vượt quota hợp lệ
    Received --> Pending: Giữ chỗ ngân sách thành công
    Pending --> Running: Có slot và quyền còn hợp lệ
    Pending --> Cancelled: TTL hết / thu hồi quyền
    Running --> Completed: Xác minh và công bố output
    Running --> Failed: Lỗi xử lý
    Failed --> Reconciled: Settle hoặc release theo policy
    Completed --> Reconciled: Settle chi phí thực
    Cancelled --> Reconciled: Release idempotent
    Rejected --> [*]
    Throttled --> [*]
    Reconciled --> [*]
```

Mọi chuyển trạng thái phải có kiểm tra phiên bản và tính idempotent phù hợp; không được hoàn ngân sách hai lần khi vừa timeout vừa nhận sự kiện cancel. Với job đã publish, rollback quota không tự thu hồi file hoặc quyền tải; đó là một phần vòng đời dữ liệu độc lập.

### 20.3. Không cho phép request lẩn qua đường phụ

API batch, endpoint version cũ, webhook hoặc worker nội bộ có thể gọi thẳng handler để né limiter ở gateway. Nên đặt **điểm thực thi giới hạn ngay trước năng lực có chi phí** (database, queue admission, operation service) và định nghĩa trách nhiệm từng lớp. Một middleware chung chỉ hiệu quả khi mọi đường phải đi qua nó; negative tests phải thử đường gọi trực tiếp.

## 21. Quan sát, audit và quyền riêng tư trong rate limiting

Một policy rate limit không thể vận hành an toàn nếu không biết ai bị chặn, trên route nào và vì sao. Tuy nhiên, thu thập quá nhiều thông tin cũng tạo rủi ro riêng tư hoặc trở thành công cụ enumeration.

### 21.1. Event minh họa

```json
{
  "event_type": "api.admission_decision",
  "occurred_at": "2026-12-03T04:12:00Z",
  "environment": "production",
  "service": "report-api",
  "operation_class": "report.create",
  "principal_ref": "pseudonymous_principal_71",
  "tenant_ref": "tenant_ref_14",
  "policy_id": "report-create-tenant-budget",
  "policy_version": 8,
  "decision": "limited",
  "budget_unit": "estimated_compute_points",
  "decision_source": "verified_quota_ledger",
  "request_id": "req_81c7"
}
```

Đây là dữ liệu minh họa. Không ghi full API key, Authorization header, payload báo cáo, số thẻ, email hoặc nội dung file vào log. Tùy chính sách dữ liệu, các reference của principal/tenant cũng cần giảm nhận dạng và hạn chế quyền truy cập. **Metric labels** không nên chứa API key ID hoặc request ID có cardinality gần như vô hạn.

### 21.2. Các chỉ số vận hành hữu ích

| Metric | Mục đích | Điều cần lưu ý |
| --- | --- | --- |
| `admission_allowed_total` theo policy/operation | Xác định nhu cầu và tải được nhận | Không đồng nghĩa request hoàn tất |
| `admission_limited_total` | Biết ai bị chặn theo lớp chính sách | Nhiều 429 có thể do client retry sai |
| `admission_unknown_total` | Biết limiter gặp lỗi và dùng fallback | Không gộp với “vượt quota” |
| Counter store latency/error | Phát hiện điểm nghẽn limiter | Cần đo tail latency và failover |
| Quota reservation/settlement mismatch | Phát hiện rò ngân sách hoặc hạch toán sai | Theo operation ID, có reconciliation |
| Job queue depth/age | Phát hiện backlog | Phân tách theo lớp tác vụ có rủi ro |
| Active worker slots | Đo concurrency hữu hiệu | Slot rò rỉ khi worker crash |
| Tenant fairness / throttled share | Xem một tenant có chiếm quá nhiều capacity không | Không công khai dữ liệu tiêu thụ tenant khác |
| Authz deny kèm rate-limit anomalies | Phát hiện enumeration, key bị lộ | Không kết luận tấn công chỉ từ một tín hiệu |
| Retry amplification factor | Phát hiện lỗi client/worker khuếch đại tải | Phải gắn correlation/idempotency khi phù hợp |

### 21.3. Khi nào cần cảnh báo?

Cảnh báo theo rủi ro: tăng mạnh request bị giới hạn trên một account, tải export tăng đột biến, tỷ lệ `UNKNOWN` sau deploy, số lần client retry quá mức, độ lệch quota ledger, một tenant chiếm phần lớn slot hoặc nhiều instance liên tục không nhận được policy mới. Không đặt ngưỡng tùy tiện rồi coi đó là tiêu chuẩn cho mọi hệ thống; đo baseline và kiểm tra tác động cảnh báo giả.

### 21.4. Rate limit có thể trở thành kênh thông tin phụ

Nếu response báo “quota của tenant X còn đúng 17 request” trước khi xác minh quyền truy cập X, attacker có thể suy ra hoạt động của tenant khác. Cần tính scope quota từ principal đã xác minh, không trả thông tin usage của chủ thể khác và có chính sách phản hồi nhất quán với tài nguyên không được phép. Endpoint quản lý quota có thể là một **tài nguyên nhạy cảm cần authorization** riêng.

## 22. Ma trận kiểm thử bảo mật và chức năng

Một bộ test có chất lượng phải chứng minh: request hợp lệ vẫn dùng được, request vượt quota bị hạn chế ở đúng nơi, người dùng không thể thay danh tính để né hạn mức, và lỗi hệ thống không làm bỏ kiểm soát.

| ID | Tình huống kiểm thử | Oracle cần quan sát |
| --- | --- | --- |
| RL-01 | User hợp lệ gửi dưới ngưỡng | Request được xử lý, counter cập nhật đúng |
| RL-02 | User gửi vượt ngưỡng qua cùng API key | Bị hạn chế đúng chính sách; không có tác động ngoài ý muốn |
| RL-03 | Burst ở ranh giới hai fixed windows | Guardrail bổ sung vẫn bảo vệ capacity |
| RL-04 | User A tự đổi `tenant_id=B` | Không trừ quota B hoặc đọc dữ liệu B |
| RL-05 | User A gửi `tier=premium` | Tier server-side không đổi |
| RL-06 | Client giả `X-Forwarded-For` | Không né limiter dựa trên nguồn không tin cậy |
| RL-07 | Hai API keys cùng tenant cùng gửi nhiều request | Tenant aggregate quota vẫn hiệu lực |
| RL-08 | API request đến hai region cùng lúc | Mức toàn cục đúng bảo đảm đã thiết kế |
| RL-09 | Hai worker cùng tranh một slot cuối | Không vượt concurrency cap |
| RL-10 | Worker crash trước release slot | Lease/cleanup giải phóng hoặc đối soát đúng |
| RL-11 | Token bucket có một token và nhiều request song song | Chỉ số request được nhận đúng atomicity |
| RL-12 | Counter store timeout | Fallback đúng policy; không vô hạn export |
| RL-13 | Redis/cache failover khi đang có tải | Không tạo overshoot ngoài giới hạn đã cam kết |
| RL-14 | Đồng hồ lệch giữa instance | Không refill vô hạn hoặc reset sai |
| RL-15 | Job tạo thành công nhưng client không nhận response và retry | Idempotency không tạo hai job/quota charge |
| RL-16 | Job bị hủy, event cancel lặp | Chỉ release reservation một lần |
| RL-17 | Batch chứa số item vượt giới hạn | Không tạo fan-out trước khi chặn |
| RL-18 | GraphQL query có độ sâu/độ phức tạp cao | Bị bound và không làm nghẽn DB |
| RL-19 | Người ít quyền còn quota | Authz vẫn từ chối; không leak object |
| RL-20 | Tenant lớn tạo tải, tenant nhỏ gửi request hợp lệ | Kiểm chứng fairness/capacity theo hợp đồng |
| RL-21 | Nội dung công khai khi limiter bị lỗi | Hành vi suy giảm theo policy, không dừng vô cớ |
| RL-22 | Thay rule production không có quyền | Control plane từ chối và audit |
| RL-23 | Client retry 429 liên tục không tôn trọng delay | Edge và API giới hạn tải, telemetry nhận diện |
| RL-24 | Request chạm TTL/hạn chu kỳ quota | Không tính nhầm hoặc tiêu ngân sách hai lần |
| RL-25 | Endpoint trả thông tin quota tenant khác | Không lộ usage, key hoặc danh tính |

### 22.1. Oracle không chỉ là HTTP 429

Một request được trả 429 **sau khi** handler đã enqueue job hoặc gọi provider tính phí vẫn là lỗi bảo vệ. Test cần kiểm tra DB/queue/storage, số slot, reservation ledger và downstream calls không xuất hiện tác động mới trái policy. Với công việc bất đồng bộ, xác minh tại producer hoặc qua correlation ID/reconciliation, không kết luận chỉ vì chưa thấy tệp xuất ngay lập tức.

### 22.2. Positive controls

Đừng tạo hệ thống “an toàn” bằng cách luôn từ chối. Test phải chứng minh user hợp lệ dưới ngưỡng, tenant đúng quyền và worker có slot vẫn hoàn thành tác vụ trong phạm vi cho phép. Những phép thử này bảo vệ yêu cầu khả dụng và phát hiện rule quá chặt gây gián đoạn ngoài ý muốn.

## 23. Kiểm thử concurrency và lỗi phân tán có thể tái hiện

Chạy 10.000 request ngẫu nhiên giúp kiểm thử tải nhưng chưa chắc tái hiện race trừ quota. Đối với invariant concurrency, nên **điều khiển thứ tự** ở điểm đọc và ghi trạng thái:

```text
Given: tenant remaining quota = 1 unit.
       API instance A và B cùng đọc trạng thái.

Step 1: Pause A và B ngay sau khi load quota.
Step 2: Release cả hai đồng thời.
Expected: chỉ một reservation hợp lệ được tạo.
          Trường hợp còn lại nhận LIMITED hoặc chờ.
          Ledger không có số dư âm hoặc hai event chi phí trùng.
```

Một cách kiểm thử chuyên sâu là dùng property/state-machine test để sinh `reserve`, `retry`, `settle`, `cancel`, `expire` và `reconcile` trong thứ tự khác nhau rồi xác minh tổng ngân sách, trạng thái duy nhất và giới hạn overshoot đã thiết kế.

### 23.1. Fault injection có giới hạn

Trong môi trường an toàn, mô phỏng:

- Quota service timeout trước/sau khi commit reservation.
- Message settle bị giao trùng, đảo thứ tự hoặc đến sau expire.
- Worker chết khi đang giữ concurrency lease.
- Region A còn quota cục bộ nhưng global quota đã hết.
- Redis failover, mất một write chưa được sao chép hoặc trả giá trị cũ.
- Policy version đổi khi request đang chạy.
- Client retry toàn bộ request sau một phản hồi mạng bị mất.

Kiểm tra kết quả cuối cùng và **trạng thái trong cửa sổ lỗi**. Một hệ thống cuối cùng đối soát đúng vẫn có thể đã cho phép một thao tác chi phí lớn vượt hard cap trước đó; nếu giới hạn cứng là bất biến, tính nhất quán cuối cùng đơn thuần không đủ.

### 23.2. Property-based test cho ngân sách

```text
For each tenant and generated sequence of operations:
  unique_settled_usage <= approved_budget + documented_tolerance
  no operation is settled more than once
  released_reservation cannot later be settled without valid transition
  unauthorized_operation cannot acquire a spendable reservation
  active_slots <= configured_global_and_tenant_caps
```

Cần định nghĩa điều kiện bắt đầu, những trường hợp idempotent replay, giới hạn dung sai và clock của mô hình. Nếu test chỉ sinh request sai schema khiến API trả 400, nó chưa kiểm tra logic quota; đảm bảo generator đi qua các state hợp lệ và các đường lỗi đáng quan tâm.

## 24. Hiệu chỉnh ngưỡng bằng capacity và hành vi thực tế

Ngưỡng rate/quota nên bắt đầu từ câu hỏi **“Hệ thống chịu được bao nhiêu công việc với các yêu cầu an toàn và chất lượng đã cam kết?”**. Có thể dùng quy trình:

1. Phân loại operation theo đường thực thi và tài nguyên tiêu thụ: cache, DB read, DB write, CPU, storage, network, third-party.
2. Đo chi phí ở p50, p95, p99 với dữ liệu và kích thước request đại diện; không chỉ benchmark `GET /health`.
3. Xác định concurrency tối đa phù hợp với DB connection, worker pool, queue age, memory và giới hạn nhà cung cấp.
4. Chọn ngân sách tenant/user và global cap để giảm noisy neighbor, nhưng vẫn đáp ứng lưu lượng hợp lệ thông thường.
5. Diễn tập burst, mất quota store, retry storm và worker crash; xem latency, lỗi, số request bị từ chối và trạng thái budget.
6. Chạy shadow/advisory mode nếu phù hợp để đo ngưỡng trước khi cưỡng chế, nhưng **không dùng shadow mode thay thế lớp bảo vệ bắt buộc đã có**.
7. Đặt guardrail theo bằng chứng và xem lại sau rollout; ngưỡng “một lần rồi thôi” sẽ lỗi thời khi workload thay đổi.

### 24.1. Thí dụ tính công suất sơ bộ

Giả sử pool export có 8 worker slots, mỗi job chiếm một slot và chạy trung bình 40 giây. Theo mô hình đơn giản, throughput dài hạn **xấp xỉ** `8 / 40 = 0,2 job/giây` khi các giả định đúng. Con số này không bảo đảm p99 hoặc tác động tài nguyên: job có kích thước khác nhau, DB dùng chung và retry có thể làm thời gian thực tăng mạnh. Do đó nên dùng đồng thời **giới hạn số job đang chạy**, **giới hạn queue/age**, **quota theo tenant** và **cap input/output**; không dùng phép chia throughput trung bình như bảo đảm an toàn tuyệt đối.

### 24.2. Phân biệt hard limit và soft limit

**Hard limit** bảo vệ bất biến bắt buộc như số tiền tối đa, số byte xuất đã được phê duyệt, hoặc giới hạn công suất không được vượt. Nếu không thể xác minh, phải tránh thực thi vượt ngưỡng. **Soft limit** phục vụ trải nghiệm/công bằng có thể có chính sách vượt ngắn hạn với giới hạn chặt, giám sát và phê duyệt; không được “mềm hóa” một kiểm soát bảo mật cốt lõi chỉ vì áp lực vận hành.

## 25. Rollout và quản trị thay đổi chính sách

Thay đổi cấu hình rate limit có thể tác động khách hàng ngang với thay đổi code. Nếu một người vận hành đặt ngưỡng xuống 1 request/phút nhầm tenant, họ có thể gây sự cố khả dụng; nếu tăng vô hạn global cap, họ có thể làm mất khả năng chống lạm dụng.

### 25.1. Hồ sơ policy nên có gì?

```yaml
# Minh họa thiết kế, không phải YAML thực thi của một sản phẩm cụ thể.
id: reports-create-tenant
owner: api-platform-team
environment: production
operation: report.create
subject: verified_tenant
algorithm: token_bucket
capacity: 30
refill_per_minute: 10
max_concurrent_jobs_per_tenant: 2
cost_source: server_estimated
unknown_behavior: defer_sensitive_operation
max_queue_delay: policy_defined
rollback_owner: oncall-platform
review_due: policy_defined
```

Ngưỡng ví dụ chỉ để minh họa; cần kiểm chứng bằng capacity và hợp đồng sản phẩm trước khi triển khai. Một policy thực tế cần xác định **đơn vị cost**, quan hệ với quota global, phương pháp reset/expiry, người phê duyệt và trạng thái lỗi. Không cho mọi consumer tự sửa ngưỡng runtime của chính mình bằng request payload.

### 25.2. Kế hoạch rollout từng đợt

| Bước | Hành động | Điều kiện đi tiếp |
| --- | --- | --- |
| Phân tích | Inventory route, chi phí và traffic baseline | Không bỏ sót API version/worker/đường gọi trực tiếp |
| Định nghĩa | Viết bất biến, owner, ngưỡng, fallback | Có threat model và policy rõ ràng |
| Thử nghiệm | Unit, concurrency, fault và load tests | Chứng minh atomicity, fairness, không fail open |
| Shadow mode nếu phù hợp | Quan sát policy sẽ từ chối gì, chưa cưỡng chế rule mới | Không làm giảm lớp bảo vệ cũ |
| Canary | Bật cưỡng chế cho cohort đã chọn | 429, latency, queue, lỗi nghiệp vụ trong ngưỡng |
| Mở rộng | Nâng tỷ lệ có guardrail | Không vượt global safety cap, tenant ít bị ảnh hưởng ngoài ý muốn |
| Duy trì | Audit, alert, review ngưỡng, diễn tập fallback | Có owner và khả năng ứng cứu |

### 25.3. Ai được chỉnh quota?

Tách vai trò đọc, đề xuất, phê duyệt và áp dụng thay đổi, đặc biệt với policy ảnh hưởng tài chính, dữ liệu nhạy cảm hoặc global capacity. Một tenant admin có thể được cấp phép xem mức tiêu thụ của tenant hoặc yêu cầu nâng gói, nhưng không được tự đổi `global_limit` hay vô hiệu hóa rule của tenant khác. Emergency override nên có scope, thời hạn, audit và quy trình hậu kiểm. Không giữ một flag `disable_all_limits` không kiểm soát trong production.

### 25.4. Rollback không mở đường bypass

Khi policy mới chặn nhầm người dùng, rollback nên quay về **phiên bản policy an toàn đã kiểm chứng**, không tự chuyển thành `unlimited`. Nếu quá tải đang xảy ra, cần ưu tiên giảm chức năng có chi phí cao hoặc tạm dừng một operation theo runbook; phục hồi toàn bộ khả năng gửi vô hạn có thể làm sự cố nặng thêm.

## 26. Runbook ứng cứu khi limiter hoặc quota gặp sự cố

### Kịch bản A: Redis/Counter store gián đoạn

1. Phân loại đường ảnh hưởng: login, public API, export, billing hay job nội bộ.
2. Xác định limiter trả `UNKNOWN`, số policy đang failover và fallback thực tế được áp dụng.
3. Kích hoạt rào chắn capacity độc lập (global concurrency/queue cap, circuit breaker) theo runbook đã kiểm thử.
4. Với thao tác nhạy cảm/cost cao, tạm hoãn hoặc từ chối theo thiết kế; không tự cấp ngân sách vô hạn.
5. Điều tra failover, clock, hot key, lưu lượng bất thường và khả năng dữ liệu counter bị mất.
6. Khôi phục counter store, đối soát quota ledger/reservation và kiểm tra không bị tính hai lần.
7. Chạy test/kiểm tra xác minh quyết định `ALLOW/LIMITED/UNKNOWN` sau khôi phục.
8. Hậu kiểm nguyên nhân và cập nhật alert, fallback hoặc cách phân phối tải.

### Kịch bản B: nghi API key bị lộ và dùng để export hàng loạt

1. Xác minh dấu hiệu bất thường bằng audit và nguồn danh tính đáng tin, tránh kết luận từ IP đơn lẻ.
2. Giới hạn scope hoặc revoke/rotate credential theo mức độ sự cố; áp dụng chặn tại authn/authz và queue.
3. Tạm dừng job mới, xử lý job đang chạy, signed URL/tệp đã cấp và đường tải sau xuất.
4. Giữ bằng chứng: request correlation, principal, tenant, object, lượng bytes, policy version, thời điểm.
5. Xem xét dữ liệu đã được truy cập/xuất, downstream costs và quyền phụ có thể bị lộ.
6. Khôi phục luồng hợp lệ bằng credential/phạm vi mới, không dùng credential bị nghi lộ làm fallback.
7. Cập nhật giới hạn và phát hiện lạm dụng nếu điều tra cho thấy policy chưa đủ.

**Rate limit không thể thu hồi dữ liệu đã bị gửi**. Khi rò rỉ xảy ra, phải xử lý tài nguyên và quyền đã cấp theo quy trình sự cố, không chỉ giảm request per minute. Tương tự, một lần reset quota không tự hủy các job chưa hoàn tất hoặc API key đã bị chiếm.

## 27. Những sai lầm thiết kế thường gặp

| Sai lầm | Hậu quả | Điều chỉnh |
| --- | --- | --- |
| Chỉ rate limit theo IP | NAT bị chặn oan, IP phân tán né được | Tín hiệu IP tại edge + identity/tenant sau auth |
| Tin `X-Forwarded-For` từ client | Attacker đổi khóa limiter | Chỉ tin trusted proxy chain và đường vào đã bảo vệ |
| Dùng `tenant_id` từ body làm quota key | Trừ nhầm quota nạn nhân hoặc né quota | Tenant từ nguồn xác minh tại server |
| Mọi endpoint cùng giá `1 request` | Query/export lớn làm cạn tài nguyên | Cost, payload, concurrency và downstream budget |
| Fixed window không giới hạn burst | Dồn tải ở giáp hai cửa sổ | Token bucket/burst cap/concurrency bổ sung |
| Counter in-memory trên từng instance | Scale ngang làm tăng quota hữu hiệu | Shared counter hoặc ngân sách phân bổ được kiểm chứng |
| Check-then-write không nguyên tử | Hai instance dùng cùng token cuối | Atomic reservation / CAS/transaction phù hợp |
| Quota service lỗi thì cho mọi request | Mất guardrail đúng lúc dễ bị lợi dụng | Fallback theo rủi ro, giữ global hard cap |
| Quota service lỗi thì từ chối mọi API | Tự gây mất khả dụng không cần thiết | Phân loại chức năng, suy giảm an toàn |
| Đổi key/API user để reset giới hạn tenant | Một tenant tiêu vượt ngân sách tổng | Quota tổng theo tenant bên cạnh per-key |
| Client gửi `cost=0` hoặc `tier=premium` | Tăng quyền tài nguyên | Server tính cost/tier từ dữ liệu đáng tin |
| Bỏ authorization vì còn quota | IDOR/BOLA và lộ dữ liệu | Quyền là kiểm soát độc lập |
| Retry `POST` không có idempotency | Tạo job và tính quota nhiều lần | Reservation/job gắn operation ID |
| Chỉ giới hạn API mà không giới hạn worker | Queue/job vẫn gây quá tải | Backpressure, concurrency và cost tại thực thi |
| Tạo URL download trước khi chặn | 429 không ngăn tác động phụ | Admission trước operation, kiểm tra output và storage |
| Công bố quota chính xác của tenant khác | Rò usage, hỗ trợ enumeration | Authz cho quota API, response không tiết lộ |
| Chỉ dựa vào test 429 | Không biết DB/queue đã tác động | Oracle kiểm tra side effects và audit |
| Tăng quota không audit | Bypass âm thầm hoặc gây sự cố capacity | Change control, owner, cảnh báo và điều kiện rollback |

## 28. Bài tập thực hành: sửa hệ thống giới hạn không an toàn

### 28.1. Tình huống

Một hệ thống SaaS có API cho 500 tenant. Gateway đang giới hạn `100 requests/minute` theo IP bằng bộ đếm trong memory của từng pod. Hệ thống có 12 pod, chạy ở hai region. Gateway tin trường `X-Forwarded-For` do client gửi, và client có thể tự khai `plan=enterprise`. Bất kể endpoint, mọi request đều trừ một token.

Các tenant có thể dùng `POST /reports` để xuất tới 2 triệu dòng dữ liệu; endpoint tạo job ngay rồi mới đánh giá quota. Report worker chạy với credential đọc toàn bộ tenant, không giới hạn số job đồng thời. Retry của client tạo job mới; URL tải sống 24 giờ. Khi Redis (được dự kiến dùng làm store mới) timeout, đội phát triển muốn `catch { return ALLOW; }` để bảo vệ khả dụng. Nhóm chỉ đo HTTP 429 và chưa có audit theo principal/tenant.

### 28.2. Yêu cầu

1. Vẽ trust boundaries từ client, edge, gateway, authn/authz, limiter, queue, worker đến DB và object storage.
2. Liệt kê ít nhất **mười đường tấn công hoặc lỗi thiết kế**, phân nhóm theo identity spoofing, bypass, capacity, quota consistency, fail secure và data leakage.
3. Viết tối thiểu **tám bất biến bảo mật** cho quyền truy cập, resource cap, tenant fairness và tác động phụ.
4. Chọn đơn vị giới hạn cho `GET /reports/{id}`, `POST /reports`, login và GraphQL search. Giải thích vì sao không cùng ngưỡng.
5. Thiết kế rule nhiều tầng: global, tenant, API key, operation, concurrency và dữ liệu đầu ra; đề xuất ví dụ ngưỡng **chỉ có tính giả định**.
6. Chọn thuật toán cho burst và quota theo tháng; giải thích mức bảo đảm đồng bộ cần có khi hai region cùng xử lý.
7. Đề xuất state machine cho reservation, job và settlement; nêu cách retry không trừ quota nghiệp vụ hai lần.
8. Thiết kế phản hồi 429, `Retry-After`, trạng thái `UNKNOWN` và hành vi khi counter store bị partition.
9. Viết tối thiểu **12 negative tests**, gồm giả header IP/tier, thay tenant, batch lớn, hai request cùng token cuối, Redis outage, replay job, signed URL và quyền không hợp lệ.
10. Nêu ít nhất năm metric và một runbook khi một tenant chiếm 80% worker slots hoặc khi nghi có API key bị lộ.
11. Lập kế hoạch rollout gồm canary, guardrail, người phê duyệt thay đổi hạn mức và điều kiện đóng trước production.

### 28.3. Gợi ý đối chiếu

Cần thay bộ đếm per-pod/IP dễ né bằng giới hạn theo **nguồn đáng tin** và danh tính server-side, kết hợp edge coarse throttling. Quota tổng phải gắn với tenant đã xác thực; gói enterprise không bypass giới hạn an toàn toàn hệ thống. `POST /reports` phải xác thực quyền trước khi enqueue, giữ chỗ ngân sách có idempotency, áp dụng concurrency/queue caps và worker recheck phạm vi quyền. Báo cáo lớn phải có cost dựa trên dữ liệu đã validate và giới hạn bytes/rows. Khi limiter không thể quyết định, đường export nhạy cảm không tự được cấp quyền; các endpoint công khai nhẹ có thể tiếp tục với mức giảm chức năng có kiểm soát. Tắt job mới không tự thu hồi signed URL cũ; cần quản lý vòng đời tải riêng. Nghiệm thu phải kiểm tra side effects, quyền runtime và độ đồng bộ ngân sách, không chỉ mã 429.

## 29. Checklist review kiến trúc và verification

- [ ] Mỗi API operation được phân loại theo tính nhạy cảm, chi phí và tài nguyên downstream.
- [ ] Rate limit, burst, quota, concurrency và payload size được phân biệt rõ.
- [ ] Có inventory route/phiên bản cũ, batch, worker, webhook và các đường gọi trực tiếp.
- [ ] Danh tính trước/sau xác thực có nguồn đáng tin; `X-Forwarded-For` chỉ được tin qua proxy đã cấu hình.
- [ ] Tenant, user, API key, role, tier và cost được lấy từ ngữ cảnh được server xác minh.
- [ ] Limiter không thay authn/authz theo actor, action, resource, tenant và mục đích.
- [ ] Có chính sách global cap, tenant fairness và giới hạn theo hành động có chi phí cao.
- [ ] Burst và tốc độ dài hạn được kiểm soát, không chỉ đếm fixed window theo IP.
- [ ] Bộ đếm phân tán/ledger có bảo đảm atomicity và consistency tương xứng hậu quả.
- [ ] Đã xét multi-region, failover, skew clock, hot key, key cardinality và TTL.
- [ ] Có hard limit trên batch, query complexity, pagination, CPU/memory/time và output bytes.
- [ ] Export/operation nhạy cảm dùng reservation, idempotency và settlement/reconciliation.
- [ ] Retry budget, backoff và jitter được thực thi cho client lẫn service nội bộ.
- [ ] Queue có bounded admission, worker có concurrency cap và lease/fencing khi cần.
- [ ] Không tạo job/file/URL hoặc gọi downstream trái phép trước khi chặn admission.
- [ ] Trạng thái `UNKNOWN` của limiter có fallback theo rủi ro, không biến thành unlimited.
- [ ] Phản hồi 429/`Retry-After` có hợp đồng rõ và không tiết lộ quota tenant khác.
- [ ] Có negative tests cho giả IP/tier/tenant, race, bypass, token cuối và request trùng.
- [ ] Có fault injection cho timeout, network partition, failover, worker crash và đồng hồ lệch.
- [ ] Có positive tests chứng minh các request hợp lệ vẫn được xử lý, không tự gây outage.
- [ ] Telemetry đo ALLOW/LIMITED/UNKNOWN, queue depth, slot, latency, fairness và budget mismatch.
- [ ] Log không chứa API key, token, dữ liệu export hoặc thuộc tính nhận dạng vượt mục đích.
- [ ] Thay đổi policy có owner, phê duyệt, audit, canary, guardrail và rollback an toàn.
- [ ] Runbook xử lý sự cố limiter và nghi lộ credential có kiểm tra tác động lên dữ liệu/job cũ.
- [ ] Mọi ngưỡng và dung sai được giải thích bằng capacity/risk, không chỉ vì “số tròn” tiện nhớ.

## 30. Ghi nhớ

**Rate limit và quota là cơ chế kiểm soát khả năng tiêu thụ tài nguyên, không phải cơ chế cấp quyền.** Một thiết kế API an toàn phải biết **ai** đang gọi từ danh tính đã xác minh, **hành động gì** có quyền thực hiện, **tài nguyên nào** bị tiêu thụ, **chi phí bao nhiêu** và **điểm nào** phải cưỡng chế giới hạn. Rate limit ngắn hạn, quota theo chu kỳ, concurrency, input bounds và downstream guardrail giải quyết các vấn đề khác nhau; thường cần kết hợp chúng.

Trong hệ thống phân tán, công thức token bucket chỉ là bước đầu. Cần bảo đảm cập nhật nguyên tử, nhất quán ngân sách theo mức rủi ro, idempotency khi retry, giới hạn job và hành vi rõ khi limiter lỗi. Phòng vệ chiều sâu và đặc quyền tối thiểu giúp một đường gọi bị bypass không phá toàn bộ hệ thống; fail secure giúp một lỗi cache không biến thành “vô hạn quyền”. Cuối cùng, thiết kế chỉ đáng tin khi negative tests, fault injection, audit và quan sát thực tế chứng minh được rằng **các thao tác hợp lệ được phục vụ trong ngân sách, còn các thao tác trái quyền hoặc vượt giới hạn bị chặn trước khi gây tác động không thể hoàn tác**.
