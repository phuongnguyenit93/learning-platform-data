# Giới hạn tốc độ, quota và giới hạn truy cập đồng thời

## 1. Một API có thể còn quota nhưng vẫn cần từ chối request

Một đối tác gọi API đọc đơn hàng để đồng bộ dữ liệu:

~~~http
GET /v1/orders?status=PAID&pageSize=50 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
~~~

Giả sử gói tích hợp của đối tác có ba chính sách minh họa:

- **Tốc độ:** trung bình bền vững tối đa **2 request/giây**, cho phép một đợt ngắn tối đa **20 request** theo cơ chế token bucket.
- **Quota:** tối đa **10.000 đơn vị sử dụng/ngày** đối với một nhóm thao tác đã xác định.
- **Truy cập đồng thời:** tối đa **8 request đang xử lý** tại Orders API cho cùng tenant, theo một ranh giới thực thi đã công bố.

Ba giới hạn này giải quyết **ba nguy cơ khác nhau**. Một client có thể đã gọi 100 request hôm nay, còn xa quota 10.000, nhưng bất chợt gửi 500 request trong một giây. Nó vẫn có thể bị giới hạn tốc độ. Ngược lại, một client gửi từng request rất chậm nhưng dùng hết quota hôm nay cũng có thể bị từ chối. Một client giữ 8 request báo cáo nặng chạy cùng lúc có thể không vượt mức request/giây nhưng vẫn làm đầy các slot xử lý.

| Tình huống | Tốc độ | Quota kỳ | Đồng thời | Cơ chế có thể chặn |
| --- | --- | --- | --- | --- |
| 500 request trong 1 giây | Vượt burst/rate | Chưa hết | Có thể vượt | **Rate limiting** |
| Đã dùng đủ 10.000 đơn vị/ngày | Có thể rất thấp | Đã hết | Có thể thấp | **Usage quota** |
| 8 tác vụ nặng chưa kết thúc, tác vụ thứ 9 đến | Có thể thấp | Còn nhiều | Đã đầy | **Concurrency limit** |
| Mỗi giây 1 request rẻ, có 2 tác vụ đồng thời | Trong mức | Còn | Trong mức | Có thể chấp nhận |

Những con số trong bài **chỉ là giả định để học cách thiết kế**, không phải ngưỡng chung nên dùng cho mọi API.

Trong module **INTEGRATION_API_FUNDAMENTALS**, API được xem như **hợp đồng giao tiếp giữa các hệ thống**: request-response, dữ liệu HTTP, lỗi, khả năng tương thích, bảo mật, độ tin cậy và hiệu năng phải được thiết kế cùng nhau. Bài **“Giới hạn tốc độ, quota và giới hạn truy cập đồng thời”** thuộc chương **Bảo vệ API trước đầu vào và lưu lượng không tin cậy**. Mục tiêu là bảo vệ hạ tầng trước lạm dụng, ngăn một caller chiếm hết tài nguyên và vẫn cung cấp một hợp đồng lỗi mà client tích hợp có thể xử lý đúng.

**Sau bài học, người học có thể:**

1. Phân biệt **request rate**, **usage quota**, **concurrency cap**, **burst** và **backpressure**.
2. Chọn **khóa giới hạn** (IP, API client, user, tenant, route, resource) theo ranh giới tin cậy và công bằng.
3. Giải thích fixed/sliding window, token bucket, weighted cost, quota ledger và semaphore/lease.
4. Bảo đảm tính **nguyên tử trong môi trường nhiều instance**, không vượt limit do race.
5. Thiết kế HTTP **429**, **503**, **Retry-After** và error contract không làm client gây retry storm.
6. Phối hợp giới hạn với idempotency, timeout, queue, background job, authorization, telemetry và kiểm thử tải.

> **Nguyên tắc:** Rate limit bảo vệ **nhịp độ**, quota bảo vệ **tổng ngân sách sử dụng**, còn concurrency limit bảo vệ **số việc đang chiếm tài nguyên tại một thời điểm**. Không có một giới hạn đơn lẻ thay thế cả ba.

## 2. Định nghĩa từng cơ chế và đơn vị đo

### 2.1. Rate limiting — giới hạn tốc độ đến

Đặt giới hạn về số request hoặc số đơn vị chi phí được tiếp nhận trong một khoảng thời gian:

~~~text
Tốc độ bền vững: 2 request / giây
Burst capacity: 20 request
~~~

Nếu sử dụng **token bucket** có sức chứa 20 token, nạp 2 token mỗi giây, request tốn 1 token, có thể xử lý một burst ngắn khi bucket đầy. Nhưng **điều đó không có nghĩa luôn có hard cap chính xác 120 request trong mọi cửa sổ 60 giây**: bucket cho phép tiêu token tích lũy từ trước và nạp thêm theo thời gian.

**Đơn vị:** requests/second, requests/minute, weighted tokens/second, bytes/second, queries/second, v.v.

### 2.2. Usage quota — hạn mức tổng trong kỳ

Quota tính lượng sử dụng tích lũy trong một kỳ hoặc ngân sách được cấp:

~~~text
Gói tenant A:
  10.000 request units / ngày UTC
  500.000 export units / tháng theo kỳ thanh toán
~~~

Một request có thể tốn **1 đơn vị**, một export nặng tốn **100 đơn vị** nếu hợp đồng công bố cách quy đổi. Cần quy định **kỳ nào, timezone nào, điều kiện nào tính phí và khi nào reset**. Quota không nhất thiết đo request count; có thể tính hàng xuất, byte xử lý, token mô hình, tổng CPU/compute hoặc nghiệp vụ đã xác nhận.

### 2.3. Concurrency limit — giới hạn số việc đang thực thi

Giới hạn số request/tác vụ **chưa hoàn tất**, không phụ thuộc chúng đến trong bao lâu:

~~~text
Max concurrent order-export operations = 8 per tenant
~~~

Một request hoàn tất sẽ **giải phóng slot**; request thứ 9 có thể bị từ chối, chờ trong một hàng đợi có giới hạn hoặc nhận một operation ID để xử lý bất đồng bộ.

**Đơn vị:** in-flight requests, active jobs, active database queries, open streams, worker slots, simultaneous connections. Các đơn vị này **khác nhau**; giới hạn 8 kết nối TCP không đồng nghĩa 8 business operations đang chạy.

### 2.4. Backpressure — phản hồi khi hệ thống không theo kịp

**Backpressure** là cách một thành phần thông báo/điều tiết để upstream giảm tốc hoặc chờ khi downstream không còn năng lực. Rate limiting và concurrency limiting là công cụ, nhưng backpressure còn có **bounded queue**, tín hiệu 429/503, giảm tốc consumer, deadline, circuit breaker hoặc giới hạn số job chưa xử lý.

Không xây một hàng đợi vô hạn chỉ để tránh trả 429/503: queue tăng không giới hạn có thể làm hết bộ nhớ, tăng tail latency và tạo timeout hàng loạt.

## 3. Phân biệt giới hạn ngắn hạn với ngân sách dài hạn

Một policy cụ thể có thể kết hợp:

| Chính sách giả định | Mục đích | Phạm vi |
| --- | --- | --- |
| 20 request burst, nạp 2 token/s | Chống đột biến ngắn | Mỗi tenant + nhóm API |
| 10.000 usage units mỗi ngày UTC | Kiểm soát ngân sách tổng | Mỗi tenant |
| 8 active requests | Giới hạn tài nguyên đang giữ | Mỗi tenant + operation class |
| 100 global active export jobs | Bảo vệ cụm xử lý | Trên toàn dịch vụ |
| 50 requests/giây trước xác thực theo nguồn rủi ro | Giảm dò quét/bot | IP hoặc fingerprint sơ bộ |
| 4 export jobs đang chạy mỗi tài khoản | Bảo đảm công bằng | Principal/tenant |

**Không sao chép bảng vào production** mà không dựa trên tải thực tế. Policy phải trả lời “đối tượng nào chịu giới hạn?”, “được tính gì?”, “khi nào reset?” và “người gọi xử lý ra sao khi bị chặn?”.

### 3.1. Soft limit và hard limit

- **Hard limit:** không chấp nhận vượt ngưỡng trong ranh giới được thiết kế.
- **Soft limit:** cảnh báo, giảm ưu tiên hoặc cho phép vượt có kiểm soát theo chính sách.
- **Burst allowance:** khả năng tiếp nhận tăng ngắn hạn mà vẫn bảo vệ tốc độ dài hạn.

Soft limit cần được mô tả rõ. Đừng công bố “tối đa 1000 requests” rồi âm thầm cho phép lúc nhiều, chặn lúc ít mà không có quy tắc quan sát được.

### 3.2. Các giới hạn có thể xếp chồng

Một request có thể phải vượt **tất cả** lớp:

~~~text
Global service protection
    AND tenant rate policy
    AND tenant daily quota
    AND principal/route policy
    AND active-operation concurrency cap
    AND authorization on resource
~~~

Đã vượt một lớp thì không được “đi vòng” bằng cách đổi IP, key hoặc endpoint khác nếu các request thuộc cùng phạm vi chính sách. Quy trình kiểm tra có thể tối ưu thứ tự để tiết kiệm tài nguyên, nhưng mọi lớp cần bảo vệ trước khi side effect được chấp nhận.

## 4. Chọn khóa giới hạn: ai đang dùng tài nguyên?

Một hệ thống có nhiều thực thể:

- **IP nguồn:** hữu ích cho lưu lượng chưa xác thực, nhưng có NAT, CGNAT, proxy và IPv6 rotation.
- **API key/client ID:** hữu ích cho hệ thống máy gọi máy, nhưng một đối tác có thể dùng nhiều key.
- **User/principal:** bảo vệ tài khoản cụ thể, nhưng một người có thể có nhiều session/device.
- **Tenant/organization:** thường phản ánh hợp đồng quota của khách hàng.
- **Route/operation class:** phân biệt GET rẻ với export/aggregate nặng.
- **Target resource:** đôi khi cần bảo vệ một SKU, account hoặc tenant nóng khỏi contention.
- **Global cluster:** ngăn quá tải tổng ngay cả khi từng tenant vẫn trong quota.

### 4.1. Giới hạn theo IP có thể thiếu công bằng

Nhiều khách hàng hợp lệ dùng chung địa chỉ egress của một doanh nghiệp. Nếu chỉ giới hạn 100 request/phút theo IP, một người dùng ồn ào có thể làm tất cả người dùng sau NAT bị chặn. Ngược lại, kẻ tấn công đổi IP có thể vượt chính sách chỉ dựa IP.

**Giải pháp:** lớp trước xác thực có thể dùng IP/ASN/fingerprint như tín hiệu rủi ro, nhưng sau xác thực cần áp giới hạn **client/tenant/principal** dựa trên danh tính được kiểm chứng.

### 4.2. Không tin X-Forwarded-For tùy ý

Ví dụ:

~~~http
GET /v1/orders HTTP/1.1
Host: api.example.test
X-Forwarded-For: 203.0.113.42
~~~

Nếu server coi header do client Internet gửi là IP thật, caller có thể tự sửa nó để né IP rate limit.

Chỉ dùng forwarding headers qua **trusted proxy chain** đã cấu hình, với chính sách loại bỏ/ghi đè header ở ingress. Một số kiến trúc dùng kết nối mTLS/gateway authenticated context; không coi bất kỳ header “X-Client-Id” nào từ Internet là danh tính đã xác minh.

### 4.3. Không lấy tenantId từ body để quyết định quota

~~~json
{
  "tenantId": "tenant-other",
  "externalOrderId": "P-42"
}
~~~

Body do caller gửi không đủ làm bằng chứng tenant. Scope của quota phải đến từ **ngữ cảnh xác thực đáng tin cậy**, contract/subscription hoặc nguồn dữ liệu có thẩm quyền. Không để caller tự chọn quota của người khác.

### 4.4. Phạm vi limit cần được tài liệu hóa

Một đối tác dùng hai API keys cho cùng tenant. Nếu quota là **per tenant**, tổng sử dụng phải được tính chung; nếu rate là **per client credential**, hai keys có thể có bucket riêng theo hợp đồng. Nếu muốn bảo vệ tổng cả tenant, cần thêm tầng tenant rate thay vì chỉ per-key rate.

Chính sách quota/rate phải đi cùng nguyên tắc **least privilege**: token chỉ được cấp quyền cần thiết và một tenant không thể dùng giới hạn truy cập như cách vượt qua authorization trên tài nguyên. Limiter xác định **khi nào được nhận việc**; authorization xác định **caller có được phép làm việc đó không**.

## 5. Chọn giới hạn theo chi phí, không nhất thiết theo số request

Một request **GET /health** và một request **POST /v1/reports/export-all-orders** có thể khác nhau rất nhiều về CPU, DB I/O, memory, thời gian và fan-out downstream.

Nếu mọi request đều tốn một token, client có thể làm hệ thống quá tải bằng một lượng nhỏ request cực nặng dù rate limit chưa chạm ngưỡng.

### 5.1. Weighted rate/cost

Policy minh họa:

| Operation | Cost units ví dụ |
| --- | ---: |
| GET /v1/orders/{id} | 1 |
| GET /v1/orders?pageSize=50 | 2 |
| POST /v1/orders:bulkValidate | 5 |
| POST /v1/reports/exports | 20 |
| GET /v1/jobs/{id} | 1 |

Một bucket có sức chứa 40 units và nạp 5 units/giây có thể nhận một export giá 20 units khi còn đủ token, nhưng không nhận liên tiếp quá nhiều export.

Cách chọn cost cần đo **tài nguyên backend thực tế**, không chỉ gán số theo cảm tính. Các operation có chi phí phụ thuộc input có thể cần cost estimate/giới hạn body trước khi chạy.

### 5.2. Bảo vệ độ lớn input và fan-out

Một API cho query có thể nhận:

~~~http
GET /v1/orders?include=lineItems,paymentEvents&range=365d&pageSize=5000 HTTP/1.1
~~~

Ngay cả một request có thể gây rất nhiều truy vấn. Cần kết hợp:

- **Giới hạn pageSize và time range**.
- **Maximum payload/body size** và độ sâu JSON.
- **Query complexity budget** hoặc weighted cost.
- **Backend concurrency** và timeout.
- **Pagination/async export** cho thao tác dài.
- **Authorization** để tránh đọc dữ liệu vượt quyền.

Rate limiting **không thay thế input validation hoặc phân quyền**; đây là phòng vệ bổ sung.

## 6. Fixed window counter: đơn giản nhưng dễ dồn lưu lượng ở ranh giới

Với policy **120 request/phút** theo cửa sổ phút cố định:

~~~text
Window: 10:00:00 - 10:00:59  -> max 120
Window: 10:01:00 - 10:01:59  -> max 120
~~~

Một client có thể gửi 120 request ngay trước 10:01 và 120 request ngay sau 10:01. Như vậy có thể nhận gần **240 request trong vài giây**, dù không vượt counter của từng phút.

**Ưu điểm:** dễ triển khai, nhớ ít trạng thái, dễ giải thích cho quota thời gian.

**Nhược điểm:** boundary burst, phụ thuộc xác định mốc cửa sổ, có thể tạo hiệu ứng đồng bộ khi mọi client reset cùng lúc.

### 6.1. Sliding window log

Ghi nhận timestamp từng request trong một khoảng trượt, ví dụ “không quá 120 yêu cầu trong bất kỳ 60 giây nào”.

~~~text
Mỗi request:
    loại bỏ timestamp cũ hơn now - 60s
    đếm các request còn trong cửa sổ
    nếu chưa đủ 120 -> ghi timestamp mới và chấp nhận
    ngược lại -> từ chối
~~~

Cách này có semantics trực giác hơn nhưng **tốn bộ nhớ và thao tác hơn**, đặc biệt ở key rất nóng. Trong hệ phân tán, check/count/append phải nguyên tử nếu muốn hard cap.

### 6.2. Sliding window counter

Có thể xấp xỉ số request cửa sổ trượt bằng cách kết hợp counter ở cửa sổ hiện tại và cửa sổ trước với trọng số thời gian. Giảm trạng thái so với log nhưng là **ước lượng**, có thể cho phép hoặc từ chối khác giới hạn trượt chính xác ở một số tình huống. Cần công bố mức bảo đảm thực, không quảng cáo tuyệt đối nếu thuật toán xấp xỉ.

## 7. Token bucket: bảo vệ tốc độ bền vững và burst

Token bucket là thuật toán phổ biến để cân bằng **nhịp độ dài hạn** với khả năng xử lý burst ngắn.

Trạng thái:

~~~text
capacity       = B  (số token tối đa)
refillRate     = r  (token mỗi giây)
tokens         = số token đang có, 0..B
lastRefillTime = mốc cập nhật gần nhất
~~~

Khi có request tốn **cost** token:

~~~text
elapsed = max(0, now - lastRefillTime)
tokens = min(B, tokens + elapsed * r)

if tokens >= cost:
    tokens = tokens - cost
    ACCEPT
else:
    deficit = cost - tokens
    retryAfterSeconds = deficit / r
    REJECT

lastRefillTime = now
persist state atomically
~~~

Đây là **pseudocode**, không phải triển khai production hoàn chỉnh. Phải dùng nguồn thời gian đáng tin, xử lý fixed-point/rounding, token size limit, TTL và atomicity.

### 7.1. Ví dụ hai request/giây, burst 20

Bucket bắt đầu có **20 token**. Client gửi ngay 18 request có cost=1:

~~~text
Trước: 20 token
Sau 18 request thành công: 2 token
Request kế tiếp tốn 1: thành công, còn 1
Request tiếp nữa tốn 1: thành công, còn 0
Request tiếp sau ngay lập tức: bị giới hạn
~~~

Nếu không có request khác, sau khoảng **0,5 giây** bucket có thể nạp **1 token**, đủ cho một request cost=1 (trong mô hình refill liên tục).

**Lưu ý:** Bucket có capacity=20 và refill=2/s không đặt hard cap 120 cho mọi cửa sổ 60 giây. Nếu cần giới hạn cứng theo kỳ, kết hợp thêm window quota/counter riêng.

### 7.2. Retry-After phải phù hợp cost và khả năng thực tế

Nếu request tốn 5 token nhưng bucket mới có 1 token, với refill 2 token/s thì thời gian để tích thêm 4 token là **khoảng 2 giây**, nếu không có request khác. Nhưng nhiều caller cạnh tranh có thể lấy token trước, vì vậy Retry-After là **hướng dẫn thử lại**, không phải cam kết giữ chỗ.

### 7.3. Cost lớn hơn capacity

Nếu một request tốn **50 token** nhưng capacity chỉ **20**, nó sẽ không bao giờ được chấp nhận theo mô hình đó. Policy phải định nghĩa rõ:

- Chặn upfront và yêu cầu operation khác.
- Giảm/nhóm cost hoặc thay đổi capacity khi phù hợp.
- Phân luồng task nặng sang quota/queue riêng.
- Không trả Retry-After 100 năm do một request **không thể** đạt điều kiện trong mọi thời điểm.

## 8. Leaky bucket, GCRA và kiểm soát nhịp đầu ra

**Leaky bucket** có thể mô hình hóa một hàng đợi/token chảy ra ở tốc độ giới hạn, giúp làm mượt lưu lượng. **GCRA (Generic Cell Rate Algorithm)** dùng thời điểm đến được phép theo một biến thời gian ảo và tolerance để biểu diễn rate/burst với ít trạng thái.

Mỗi thuật toán có tính chất khác nhau:

| Thuật toán | Thế mạnh | Điều cần chú ý |
| --- | --- | --- |
| Fixed window | Counter đơn giản, dễ vận hành | Boundary burst |
| Sliding log | Kiểm soát cửa sổ trượt chính xác hơn | Bộ nhớ/chi phí nhiều |
| Sliding counter | Chi phí thấp, gần cửa sổ trượt | Có sai số xấp xỉ |
| Token bucket | Cho burst có kiểm soát, average rate | Không tự là hard quota theo kỳ |
| Leaky bucket / pacing | Làm mượt luồng ra | Có thể tăng latency nếu queue |
| GCRA | Rate/burst với ít state | Khó giải thích nếu policy không rõ |

Không nhất thiết phải dùng một thuật toán giống nhau cho mọi tầng. Một gateway có thể dùng token bucket per client, backend dùng bounded queue và global concurrency cap cho một pool tài nguyên nặng.

## 9. Quota: ngân sách sử dụng có kỳ hạn và cách tính

Một quota khác với rate ở chỗ nó có thể hết **dù mỗi request đến rất thưa**.

Ví dụ sản phẩm công bố:

~~~text
Quota name: daily_order_read_units
Scope: tenant
Limit: 10.000 units
Period: ngày theo UTC 00:00 - 23:59:59...
Cost: GET /orders/{id} = 1 unit
      GET /orders list = 2 units
Reset: mốc bắt đầu ngày UTC tiếp theo
~~~

### 9.1. Quota phải nói rõ những thao tác nào bị tính

Các câu hỏi cần quyết định:

- Request trả **400/401/403** có bị tính usage không?
- Request bị chặn **429** có bị tính không?
- **5xx**, timeout hoặc caller cancel có bị tính không?
- Với operation bất đồng bộ, tính lúc **accept job** hay lúc **job completed**?
- Retry cùng **Idempotency-Key** có bị tính lại không?
- Truy vấn lấy 0 item có tính như truy vấn thường không?
- Có tính byte/row thực tế sau khi query hay chỉ cost estimate?

Không có một quy tắc chung cho mọi API; đây là **điều khoản hợp đồng và hệ thống đo usage/billing**. Phải định nghĩa cụ thể để tránh tranh chấp và tránh double charge.

### 9.2. Chu kỳ sử dụng và múi giờ

Nếu quota reset theo **UTC midnight**, ghi rõ điều đó. Nếu reset theo **kỳ thanh toán của tenant**, có thể là ngày bắt đầu subscription và timezone xác định. Không dựa vào thời gian địa phương của client để tính giới hạn.

### 9.3. Quota không nhất thiết là billing

Quota có thể chỉ là cơ chế bảo vệ hoặc hợp đồng gói dịch vụ, không cần thu tiền theo usage. Ngược lại, hóa đơn dựa usage có thể dùng một ledger riêng có độ chính xác/kiểm toán cao hơn cơ chế rate-limit cache.

**Một counter Redis phù hợp để hạn chế request không mặc nhiên là sổ cái có thể kiểm toán phục vụ tính tiền.**

### 9.4. Khi hết quota kéo dài

Nếu quota đã hết cho cả tháng, việc trả **429 Too Many Requests** vẫn có thể phù hợp theo chính sách nhiều API; một số sản phẩm chọn **403** với mã **QUOTA_EXHAUSTED** hoặc trạng thái gói khác. Quan trọng là **mã lỗi máy đọc được** và hướng khắc phục: chờ reset, nâng gói hoặc liên hệ quản trị; không khuyến khích retry mỗi giây khi quota còn hết nhiều ngày.

## 10. Bảo vệ quota dưới cạnh tranh: dùng cập nhật nguyên tử

Một logic nguy hiểm:

~~~text
used = SELECT used_units
if used + cost <= quota:
    UPDATE used_units = used + cost
    ALLOW
~~~

Hai request đồng thời cùng đọc **used=9.999** với quota **10.000**, mỗi request cost=1, có thể cùng đi qua check nếu thao tác không đồng bộ, dù tổng thực tế đã vượt hạn mức. Hoặc lost update làm counter ghi thấp hơn usage thực.

### 10.1. Conditional update trong transaction

Ví dụ PostgreSQL-style:

~~~sql
UPDATE quota_period
SET used_units = used_units + :cost
WHERE tenant_id = :tenant_id
  AND period_id = :period_id
  AND :cost > 0
  AND used_units <= limit_units - :cost
RETURNING used_units, limit_units;
~~~

Với transaction/isolation và database semantics phù hợp, **điều kiện quota và tăng usage nằm trong một thao tác atomic**. Nếu không trả row, cần phân biệt thiếu cấu hình quota với quota đã hết theo chính sách.

Phải bảo đảm **period_id** được xác định từ thời gian trusted, có uniqueness/index, và counter không được âm hoặc overflow. Dùng transaction/constraints nếu việc giữ quota phải đồng thời với một business mutation cùng database.

### 10.2. Reservation rồi commit usage

Với tác vụ nặng chưa biết cost cuối, một mô hình có thể:

~~~text
1. Ước lượng maximumCost hoặc reservationCost.
2. Reserve units trong quota ledger một cách nguyên tử.
3. Tiếp nhận operation với operationId bền vững.
4. Khi hoàn tất: commit actualCost, refund phần không dùng theo policy.
5. Khi crash/timeout: reconcile reservation và trạng thái operation.
~~~

**Không hoàn quota hai lần** nếu worker nhận duplicate completion event. Cần operation ID và trạng thái usage idempotent.

### 10.3. Reservation gây nguy cơ giữ quota vô thời hạn

Nếu một job treo, quota reservation có thể bị kẹt. Cần TTL/lease, reconciliation, policy về hoàn usage và audit. Nhưng **không tự refund khi lease hết hạn nếu job thực tế có thể vẫn đang chạy và tính phí**. Quy trình phải phân biệt stopped, unknown và completed.

## 11. Concurrency limit: số tác vụ đang chiếm tài nguyên

Rate limiting đo **số request đến trong thời gian**, concurrency limiting đo **bao nhiêu request chưa kết thúc**.

Ví dụ **maxInFlight=8** per tenant:

~~~mermaid
sequenceDiagram
    participant C as Tenant client
    participant G as Concurrency gate
    participant W as Worker / backend
    C->>G: 8 request dài
    G->>W: Cho 8 request lấy slot
    Note over G,W: 8 slots đang dùng
    C->>G: Request thứ 9
    G-->>C: Reject hoặc queue có giới hạn
    W-->>G: Một request kết thúc
    Note over G: Giải phóng 1 slot
    C->>G: Request tiếp
    G->>W: Có thể cấp slot mới
~~~

### 11.1. Semaphore/counter nguyên tử

Pseudocode:

~~~text
acquire(tenantKey):
    atomically:
        if activeCount >= maxActive:
            REJECT
        else:
            activeCount += 1
            return PERMIT

try:
    executeWork()
finally:
    releaseExactlyOnce(PERMIT)
~~~

**try/finally** giúp release trong cùng tiến trình, nhưng chưa đủ nếu worker crash hoặc mạng chia cắt. Trong môi trường nhiều instance, cần **lease/token/expiration** có cơ chế khôi phục.

### 11.2. Lease và fencing để chống slot “ma”

Nếu một worker giữ slot rồi crash trước khi release, counter vĩnh viễn kẹt ở mức tối đa. Có thể dùng **lease có TTL và heartbeat/renewal**. Tuy nhiên, khi lease hết hạn, worker cũ có thể chưa dừng và vẫn ghi dữ liệu.

Vì vậy:

- Worker phải được quản lý deadline/cancellation theo hợp đồng.
- Lease expiry cần phối hợp với heartbeat và thực tế thời gian xử lý.
- Nếu thao tác có thể ghi trùng vào cùng tài nguyên, cân nhắc **fencing token/epoch** hoặc guard trên nguồn dữ liệu để ngăn worker cũ tiếp tục commit sau khi mất lease.
- Release phải **idempotent**, không cho một worker giải phóng slot của worker khác.
- Dựa vào distributed store có atomic compare-and-set hoặc cơ chế thuê chỗ tin cậy.

**Đếm in-flight là cơ chế kiểm soát công suất; không tự thay thế transaction, ownership hoặc bảo vệ side effect nghiệp vụ.**

### 11.3. Concurrency cap ở nhiều nơi

Có thể đặt:

- **Per tenant:** fairness giữa khách hàng.
- **Per route:** chặn export nặng chiếm mọi slot của GET đơn hàng.
- **Per downstream service:** bulkhead bảo vệ Inventory/Payment.
- **Per database connection pool:** tránh quá nhiều query chờ kết nối.
- **Global:** giới hạn tổng hoạt động của cluster.

Nếu cap chỉ nằm **trong một instance**, ba replicas mỗi instance cap=8 có thể cho tổng **24**, không phải một hard cap 8 toàn tenant. Hợp đồng “per tenant toàn cụm” cần cơ chế distributed coordination hoặc mô hình phân vùng/route có bảo đảm tương đương.

## 12. Hàng đợi có giới hạn, chờ slot hay từ chối ngay?

Khi concurrency cap đã đầy, có ba cách phổ biến.

| Chiến lược | Hành vi | Khi phù hợp |
| --- | --- | --- |
| **Reject fast** | Trả 429/503 theo nguyên nhân | API tương tác cần latency thấp và client có backoff |
| **Bounded waiting queue** | Chờ ngắn với deadline và queue cap | Burst nhỏ, thời gian xử lý tương đối ổn định |
| **Async operation** | Tạo job resource, trả 202 + statusUrl | Công việc dài, không nên giữ HTTP request mở |

### 12.1. Bounded queue phải có deadline

Nếu backend mất 10 giây/request, queue 10.000 request có thể tạo thời gian chờ rất lớn và memory pressure. Đặt:

~~~text
maxActive = 8
maxQueued = 32
maxQueueWaitMs = 500
requestDeadlineMs = 5000
~~~

Đây là ví dụ; thực tế phải đo p95/p99 và SLO. Request quá deadline phải thoát queue và release state đúng, không âm thầm “xử lý sau” nếu hợp đồng chỉ là synchronous HTTP.

### 12.2. 202 không có nghĩa job hoàn tất

~~~http
HTTP/1.1 202 Accepted
Location: /v1/jobs/job_42
Content-Type: application/json

{
  "jobId": "job_42",
  "state": "queued",
  "statusUrl": "/v1/jobs/job_42"
}
~~~

**202 Accepted** nghĩa request đã được chấp nhận để xử lý, **không cam kết đã thành công**. Muốn đúng hợp đồng, server phải thực sự ghi bền vững job hoặc có cơ chế bảo đảm tiếp nhận đã công bố. GET trạng thái job cần auth/authorization và rate limit phù hợp.

### 12.3. Không chuyển overload sang queue không có giới hạn

Một queue vô hạn có thể khiến API báo “accepted” nhiều hơn năng lực hoàn tất, tăng chi phí, làm timeout downstream và gây mất dữ liệu khi queue bị tràn. **Admission control** cần quyết định nhận hay từ chối trước khi cam kết tác dụng phụ.

## 13. Mối quan hệ với latency và công suất backend

Để ước lượng số request đang xử lý, có thể dùng **Little's Law** ở trạng thái ổn định:

\[
L = \lambda \times W
\]

Trong đó **L** là số yêu cầu trung bình trong hệ thống, **λ** là throughput yêu cầu hoàn tất mỗi giây, và **W** là thời gian trung bình mỗi yêu cầu ở trong phạm vi đo.

Ví dụ minh họa:

~~~text
Throughput = 40 request/giây
Thời gian trung bình = 0,2 giây
In-flight trung bình xấp xỉ 40 * 0,2 = 8
~~~

Đây là quan hệ trung bình **trong hệ thống ổn định**, không khẳng định max concurrent=8 đủ cho mọi burst hoặc p99 latency. Nếu một số request mất 5 giây, tail concurrency có thể tăng mạnh dù trung bình vẫn thấp.

### 13.1. Một request có thể giữ nhiều loại tài nguyên

Request kéo dài có thể giữ:

- DB connection hoặc transaction lock.
- HTTP socket và stream.
- Worker thread/event loop slot.
- Memory/CPU cho deserialize, sort hoặc compression.
- Downstream connection pool.
- Resource lease hoặc distributed lock.

Vì vậy max concurrent requests phải dựa vào **điểm nghẽn thật**, không chỉ so với số CPU cores.

### 13.2. Concurrency không đồng nghĩa throughput

Giới hạn 100 in-flight không hứa 100 request/giây. Nếu mỗi request chạy 10 giây, throughput ước tính tối đa trong điều kiện ổn định khoảng 10 request/giây khi có đủ công việc và mô hình phục vụ phù hợp.

Ngược lại, một dịch vụ rất nhanh có thể xử lý hàng nghìn request/giây dù chỉ cho vài chục in-flight.

### 13.3. Rate limit không chữa được slow requests

Nếu một endpoint nhận rất ít request nhưng mỗi request chạy nhiều phút, rate 10 request/phút vẫn có thể tạo **hàng chục in-flight**. Cần deadline/concurrency cap/async job, chứ không chỉ đếm request trong cửa sổ.

## 14. Hạn mức trong hệ phân tán: nhiều instance phải thống nhất phép đếm

Giả sử Orders API có ba replicas:

~~~text
Instance A: local counter = 10
Instance B: local counter = 10
Instance C: local counter = 10
~~~

Nếu mỗi instance cho **10 request/giây per tenant**, tổng tenant có thể được nhận đến **30 request/giây** tùy cách load balancing, chứ không phải hard limit 10 trên toàn cluster.

### 14.1. Các chiến lược phân phối state

| Chiến lược | Ưu điểm | Rủi ro/chi phí |
| --- | --- | --- |
| **Local counters** | Rất nhanh, đơn giản | Chỉ giới hạn per instance, không hard cap toàn cụm |
| **Central atomic store** | Chia sẻ state, dễ enforce per tenant | Network latency, hot key, store availability |
| **Sharding theo tenant** | Mỗi tenant có nơi tính quota nhất quán | Hot tenant, routing/failover phức tạp |
| **Local leases/budget allocation** | Ít gọi central store, scale tốt | Có sai số/budget over-allocation khi failover |
| **Database transactional ledger** | Hợp quota cần tính đúng/audit | Chi phí và contention cao hơn counter in-memory |
| **Gateway + backend limits** | Chặn sớm và bảo vệ dependency sâu | Phải tránh nhầm scope/đếm hai lần |

### 14.2. Check-then-increment phải nguyên tử

Không đủ:

~~~text
value = redis.GET(key)
if value < limit:
    redis.SET(key, value + 1)
    ACCEPT
~~~

Hai instance có thể cùng đọc value thấp rồi đều chấp nhận. Cần **atomic increment + điều kiện/TTL**, transaction script (ví dụ Redis Lua), compare-and-swap hoặc cơ chế được backend bảo đảm đúng.

Với token bucket, **refill + kiểm tra cost + consume + ghi trạng thái** phải là một thao tác nhất quán với cùng nguồn thời gian. Lưu một timestamp từ clock mỗi app node rồi cập nhật qua node khác có thể gây lệch nếu clocks không đồng bộ.

### 14.3. Key/TTL phải phù hợp policy

Ví dụ key logic:

~~~text
ratelimit:tenant:<tenant-hash>:orders-read
quota:tenant:<tenant-hash>:daily:2026-11-27
concurrency:tenant:<tenant-hash>:exports
~~~

Tên key chỉ minh họa. Không đưa token/PII thô vào key hoặc metric label không cần thiết. TTL của window counter phải đủ để cửa sổ hoạt động đúng nhưng không giữ vô hạn trạng thái tenant không còn sử dụng.

### 14.4. Fail-open hay fail-closed khi limiter store down?

Nếu shared limit store unavailable, một hệ thống có thể:

- **Fail-closed:** chặn request cần giới hạn cứng; bảo đảm ngân sách nhưng có nguy cơ ảnh hưởng availability.
- **Fail-open có kiểm soát:** tạm dùng giới hạn local/giảm ưu tiên với một số GET ít rủi ro, chấp nhận overage có giới hạn.
- **Degraded mode:** chỉ cho endpoint ít tốn tài nguyên, dùng fallback quota dự phòng hoặc từ chối thao tác chi phí cao.

Không có quy tắc chung. **Hard financial quota hoặc API nhạy cảm** thường cần quyết định thận trọng hơn endpoint đọc công khai. Nhưng fail-open không được biến thành bỏ authentication, authorization hoặc invariant nghiệp vụ.

Tài liệu vận hành phải nói rõ **mức quá ngưỡng có thể xảy ra khi degrade** và cách đối soát, nếu chính sách cho phép.


## 15. Luồng tiếp nhận một request: quyết định giới hạn trước side effect

Một endpoint tạo đơn có các ranh giới cần bảo vệ:

~~~mermaid
flowchart TD
    C["Client gửi request"] --> P["Ingress: TLS, body size, chống abuse trước auth"]
    P --> A["Xác thực caller và xác định tenant đáng tin"]
    A --> R["Tìm policy: tenant, route, subscription"]
    R --> L{"Rate budget còn?"}
    L -->|Không| E429["429 + hướng dẫn giảm tốc"]
    L -->|Có| Q{"Quota kỳ còn?"}
    Q -->|Không| EQ["QUOTA_EXHAUSTED theo contract"]
    Q -->|Có| S{"Có concurrency slot?"}
    S -->|Không| EB["429/503 hoặc bounded queue"]
    S -->|Có| D["Xử lý domain và downstream"]
    D --> M["Commit/meter usage theo chính sách"]
    M --> F["Release slot; response"]
~~~

Luồng trên là **một mô hình logic**, không khẳng định mọi production request sẽ có đúng thứ tự. Nếu request cần authorization theo resource, lớp đó vẫn phải chạy ở điểm phù hợp; có hệ thống đặt concurrency gate trước quota để tránh giữ quota của request chỉ chờ. Điều bắt buộc là **mỗi chính sách được enforce nhất quán và không chấp nhận side effect ngoài phạm vi đã cam kết**.

### 15.1. Định nghĩa khi nào “chấp nhận” một request

Với một POST có side effect, cần phân biệt:

1. **Received:** proxy đã nhận bytes.
2. **Authenticated:** đã biết caller/tenant theo nguồn tin cậy.
3. **Admitted:** đã vượt các giới hạn và được phép bắt đầu xử lý.
4. **Committed:** tác dụng phụ nghiệp vụ đã ghi thành công.
5. **Responded:** caller đã nhận response.

**Admitted không đồng nghĩa committed**, và committed không chứng minh caller nhận được response. Metering/quota/idempotency phải xác định **mốc nào thực sự tiêu usage**.

### 15.2. Khi quota đã được reserve nhưng không lấy được slot

Nếu một request reserve quota trước rồi bị concurrency gate từ chối, phải theo policy về **refund/release**. Nếu không, nhiều request bị 429 vẫn làm quota cạn dù chưa thực hiện nghiệp vụ.

Không được tùy tiện refund nếu một worker đã commit side effect nhưng response bị mất. Cần operation ID và trạng thái usage để tránh **double charge** hoặc **double refund**.

### 15.3. Nơi thực thi rate limit phải có thẩm quyền

Một client UI có thể tự giới hạn số request để làm trải nghiệm tốt, nhưng **client-side throttling không bảo vệ được API trước caller không tin cậy**. Backend/gateway phải thực thi chính sách với dữ liệu tin cậy, không dựa vào client tự khai “remaining=100”.

## 16. HTTP error contract: 429, 503, Retry-After và RateLimit fields

### 16.1. 429 Too Many Requests cho giới hạn của caller

**429 Too Many Requests** (RFC 6585) thường phù hợp khi một caller gửi quá nhiều request theo policy.

~~~http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 3
Cache-Control: no-store
X-Request-Id: req_rate_42

{
  "type": "https://api.example.test/problems/rate-limit",
  "title": "Đã vượt giới hạn tốc độ",
  "status": 429,
  "code": "RATE_LIMIT_EXCEEDED",
  "requestId": "req_rate_42"
}
~~~

**Retry-After: 3** có nghĩa hướng dẫn chờ khoảng **3 giây** trước khi thử lại, không phải cam kết chắc chắn lần sau sẽ được cấp phép. Trong khoảng đó, caller khác vẫn có thể lấy token hoặc policy có thể thay đổi.

### 16.2. 503 Service Unavailable cho quá tải dịch vụ

Nếu **toàn bộ service** đang quá tải hoặc đang tạm không nhận thêm việc, **503 Service Unavailable** thường phù hợp:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Retry-After: 10
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/capacity-unavailable",
  "title": "Dịch vụ tạm không thể tiếp nhận thêm tác vụ",
  "status": 503,
  "code": "CAPACITY_UNAVAILABLE"
}
~~~

**Không bắt buộc** mọi concurrency cap phải trả 503. Nếu cap là **giới hạn per tenant** trong hợp đồng, 429 có thể phù hợp hơn. Nếu backend chung quá tải dù caller không vi phạm chính sách tenant, 503 thể hiện nguyên nhân chính xác hơn. Điều quan trọng là **phân loại ổn định, để client quyết định backoff đúng**.

### 16.3. Quota exhausted có thể là lỗi kéo dài

Ví dụ quota dùng hết trong ngày:

~~~http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/quota-exhausted",
  "title": "Đã dùng hết hạn mức của kỳ hiện tại",
  "status": 429,
  "code": "QUOTA_EXHAUSTED",
  "resetAt": "2026-11-28T00:00:00Z",
  "action": "WAIT_FOR_RESET"
}
~~~

**resetAt** và **action** là extension theo hợp đồng ví dụ, không phải field bắt buộc của RFC 9457 Problem Details. Nếu hết quota theo **gói đăng ký không tự reset**, hành động có thể là **UPGRADE_PLAN** hoặc **CONTACT_ADMIN**, không khuyến khích retry liên tục.

Một số API trả **403** đối với hạn mức cố định gắn điều kiện hợp đồng. Hãy chọn status theo ngữ nghĩa sản phẩm và tài liệu hóa; **không dùng cùng code QUOTA_EXHAUSTED cho cả lỗi tốc độ 1 giây và ngân sách cả tháng nếu client cần hành động khác**.

### 16.4. Retry-After có hai định dạng

Theo HTTP semantics, **Retry-After** có thể là:

~~~http
Retry-After: 5
~~~

hoặc:

~~~http
Retry-After: Sat, 28 Nov 2026 00:00:00 GMT
~~~

Dạng đầu biểu diễn **delta-seconds**; dạng sau là **HTTP-date**. Client phải parse đúng định dạng, không tự mặc định mọi giá trị là epoch seconds.

### 16.5. Các trường RateLimit trong HTTP

**RFC 9333 — RateLimit Fields for HTTP** mô tả các field như:

~~~http
RateLimit-Limit: 120
RateLimit-Remaining: 0
RateLimit-Reset: 30
~~~

Các giá trị trên **chỉ minh họa cho một chính sách cụ thể**, không phải hợp đồng bắt buộc của mọi API. **RateLimit-Reset** theo cách biểu diễn của RFC 9333 là một khoảng thời gian tính bằng giây, **không phải Unix timestamp**. **RateLimit-Remaining** thể hiện thông tin quota/tài nguyên có thể dùng theo policy đang được mô tả; với nhiều window/cost policy, cần tuân đúng semantics được triển khai, không tự gán một con số thiếu căn cứ.

Các field này có thể hỗ trợ client lập lịch, nhưng **server không bắt buộc công bố mọi quota nội bộ**, và số remaining trong response không phải một reservation nguyên tử cho request tương lai. Nếu có cả Retry-After và RateLimit-Reset, client cần tuân theo Retry-After như tín hiệu ưu tiên về thời gian chờ; các caller khác và cạnh tranh đồng thời vẫn có thể làm thay đổi khả năng được chấp nhận ở lần thử sau.

### 16.6. Các response có thể được tạo tại tầng khác nhau

Gateway có thể trả 429 trước khi backend xử lý; service có thể trả 503 khi DB pool đầy; queue có thể từ chối job vì capacity. Client **không nên giả định mọi 429/503 đều có cùng JSON schema** trừ khi cả gateway/proxy đã được cấu hình tuân hợp đồng.

Khi response body là HTML hoặc rỗng, client phải dựa vào **HTTP status/headers** và có fallback an toàn, không crash vì parse JSON.

## 17. Thiết kế hành vi client: backoff, jitter và retry budget

Rate limiting ở server chỉ có ích nếu client không lập tức gửi lại cùng request hàng nghìn lần.

### 17.1. Quy trình retry có kiểm soát

Một client SDK có thể:

~~~text
if response.status == 429:
    read Retry-After if valid and within policy
    otherwise compute exponential backoff
    add jitter to avoid synchronized retry
    respect overall deadline / maximum attempts
    retry only if request can be repeated safely

if response.status == 503:
    consider server Retry-After
    inspect operation type and idempotency
    never assume a write definitely did not commit

if error.code == QUOTA_EXHAUSTED:
    do not retry every second before the known reset
    follow account/plan or reset guidance
~~~

### 17.2. Exponential backoff với jitter

Ví dụ giá trị cơ sở **0,5 giây**, tăng gấp đôi qua mỗi attempt với trần **8 giây**, rồi thêm ngẫu nhiên có kiểm soát:

~~~text
attempt 1: backoff base 0,5 giây
attempt 2: backoff base 1 giây
attempt 3: backoff base 2 giây
attempt 4: backoff base 4 giây
attempt 5+: backoff base <= 8 giây

actualWait = randomized wait according to chosen jitter policy
~~~

Đây là ví dụ về thuật toán, không phải chính sách chung. Nếu có Retry-After hợp lệ, client cần tính đến giá trị đó để **không retry quá sớm**; đồng thời vẫn có **deadline và retry budget**, tránh giữ request trong nhiều giờ chỉ để đợi.

### 17.3. Tránh synchronized retry storm

Nếu 1000 clients đều bị 429 và cùng được hướng dẫn chờ đúng 5 giây, tất cả có thể bắn lại cùng lúc. **Jitter** giúp trải các lần thử. Có thể cân nhắc **client-side token bucket**, tự giới hạn số request song song, và chia sẻ quota policy giữa các worker của một ứng dụng.

### 17.4. Phân biệt lỗi có thể sửa bằng retry

- **429 rate:** giảm nhịp theo Retry-After/budget.
- **429 quota tháng:** chờ reset/nâng gói; retry sớm vô ích.
- **503 overload:** retry có giới hạn khi an toàn; có thể khác nguyên nhân 429.
- **401 invalid token:** xin token đúng issuer/audience/scope, không retry mù.
- **403 thiếu quyền:** thường cần cấp quyền, không giải quyết bằng backoff.
- **400/422 input sai:** sửa request; không gửi nguyên trạng liên tục.

**HTTP status là tín hiệu, error code và operation contract cho biết hành động thực tế.**

## 18. Idempotency: lệnh ghi bị retry không được gây side effect trùng

Rate limiting và idempotency không thay thế nhau.

Một đối tác tạo đơn:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: partner-a-ord-42

{
  "externalOrderId": "P-42",
  "customerId": "cus_8"
}
~~~

Nếu request đã commit nhưng response bị mất, client có thể thấy timeout và retry. **Timeout không chứng minh server chưa xử lý**. Nếu client tạo Idempotency-Key mới, server có thể tạo thêm một lệnh nghiệp vụ khác.

### 18.1. Giữ cùng một intent khi retry

Cần chính sách:

- **Cùng Idempotency-Key + cùng payload/intent** được deduplicate hoặc trả lại kết quả/trạng thái cũ theo contract.
- **Cùng key nhưng payload khác** bị từ chối bằng một mã conflict ổn định.
- **RequestId** có thể thay theo mỗi HTTP attempt, khác **Idempotency-Key**.
- **Quota metering** cần công bố cùng intent được tính một lần hay tính từng attempt; không để double charge do race.
- **Rate limiter** có thể tính mỗi HTTP attempt để bảo vệ tài nguyên; điều đó **khác** với billing/usage quota của một business operation.

### 18.2. Cần áp limiter trước side effect khi đã cam kết 429 không xử lý

Nếu contract nói **429 có nghĩa request chưa được tiếp nhận để tạo side effect**, phải đặt admission gate đủ sớm và tránh một nhánh downstream đã commit rồi cuối cùng mới trả 429.

Trong kiến trúc nhiều tầng, 429 từ downstream sau khi upstream đã ghi một phần có thể dẫn tới trạng thái cần compensation/đối soát. **Không tự suy ra mọi 429 đều bảo đảm “chưa có mutation ở bất cứ tầng nào”** trừ khi hệ thống thực sự bảo đảm và ghi rõ.

### 18.3. Dedup quota cho async job

Một request tạo job với Idempotency-Key có thể được retry 3 lần. Nếu service đã tạo **job_42**, ba lần retry phải được đối soát với cùng job theo hợp đồng, không tự tạo ba job và trừ quota ba lần.

Điều này cần **unique operation key, atomic claim, trạng thái IN_PROGRESS/COMPLETED và usage ledger có tính idempotent**, không chỉ một bộ đếm request ở gateway.

## 19. Fairness: chống noisy neighbor và ưu tiên có kiểm soát

Một tenant lớn gửi 1000 request/s có thể làm tenant nhỏ không truy cập được API nếu cả hai chỉ dùng một global pool. Giới hạn theo tenant giúp công bằng, nhưng còn cần xử lý **thứ tự phục vụ và ưu tiên**.

### 19.1. Một tầng global và một tầng per-tenant

~~~text
Global cap: tránh toàn bộ cluster quá tải
Per-tenant cap: tránh tenant A chiếm toàn bộ
Per-operation cap: tránh báo cáo nặng làm chậm GET đơn
Per-downstream cap: bảo vệ DB và dependency
~~~

Một hệ thống có thể dùng **weighted fair queuing**, queue riêng theo tenant hoặc reserved capacity cho tác vụ ưu tiên. Nhưng cần tránh việc một client trả tiền nhiều hơn được phép làm sập dịch vụ dùng chung.

### 19.2. Hot key và contention

Nếu mọi request của một tenant phải increment cùng key trong distributed cache, một tenant rất nóng có thể tạo bottleneck trên key đó. Các lựa chọn:

- Chia quota theo shard/partition với budget allocation có tính toán.
- Dùng local batch leases có giới hạn overage và cơ chế reconciliation.
- Tách limiter toàn cục và per-tenant theo kiến trúc.
- Dùng store/algorithm tối ưu atomic operations.
- Đo latency limiter và số lần retry khi backend contention.

**Không được tuyên bố hard cap chính xác** nếu mô hình budget phân tán cho phép vượt giới hạn khi failover hay split-brain. Hợp đồng nên nêu mức guarantee thực tế khi cần.

### 19.3. Một khách hàng có nhiều keys

Nếu quota theo tenant nhưng rate theo API key, tenant có thể dùng nhiều keys để chia tải hợp pháp. Tuy nhiên, global tenant gate vẫn phải bảo vệ ngân sách tổng. Đừng để đổi credential vô tình nhân quota theo số keys nếu hợp đồng không cho phép.

## 20. Rate limiting là một lớp bảo vệ, không phải giải pháp an ninh toàn bộ

Giới hạn request có thể giảm:

- Credential stuffing/brute force.
- Dò tài nguyên theo ID và enumeration.
- Spam tạo tài khoản/OTP.
- Scraping dữ liệu công khai vượt mức được phép.
- Tấn công tiêu tốn CPU/DB qua truy vấn lặp.
- Retry storms từ client lỗi.
- Flood đối với endpoint thanh toán hoặc gửi email.

Nhưng **không thay thế**:

- Authentication và authorization.
- Object-level access control (ngăn BOLA/IDOR).
- Input validation, JSON/body size limits.
- CSRF/CORS policy khi phù hợp.
- WAF/bot detection và DDoS protection ở edge.
- Idempotency, transaction và business invariants.
- Abuse detection dựa trên hành vi/velocity nhiều chiều.
- Quản lý secret và audit.

### 20.1. Endpoint nhạy cảm cần chính sách khác

Ví dụ login/OTP có thể cần giới hạn theo **IP + account identifier đã chuẩn hóa/được che + device risk + tenant**, với chính sách chống enumeration. Tránh trả “email này có đúng 3 lần thử còn lại” nếu điều đó tiết lộ account existence.

Một API đọc dữ liệu công khai có thể dùng rate limit lỏng hơn, nhưng vẫn cần global resource protection.

### 20.2. Đừng để rate-limit error tiết lộ quá nhiều

Nếu một token không hợp lệ cũng nhận **RateLimit-Remaining của tenant nội bộ** trước khi auth, response có thể tiết lộ tenant/quota. Chỉ công bố dữ liệu usage theo đúng quyền caller và policy.

### 20.3. Chống lạm dụng khác với gây khó khăn cho client hợp lệ

Limit quá thấp hoặc chia bucket không hợp lý có thể làm tăng lỗi 429 và khiến SDK retry mạnh hơn, làm suy giảm availability. Đo lưu lượng bình thường, thông báo thay đổi chính sách và có đường tăng quota hợp lý cho tích hợp được cấp phép.

## 21. Đặt limiter ở đâu: CDN, gateway, service hay downstream?

~~~mermaid
flowchart LR
    C["Client"] --> E["Edge / CDN / WAF"]
    E --> G["API gateway"]
    G --> A["Orders API"]
    A --> DB["Database"]
    A --> D["Inventory / Payment"]
    E -.-> LE["Lọc flood và traffic chưa xác thực"]
    G -.-> LG["Rate theo credential/tenant/route"]
    A -.-> LA["Quota nghiệp vụ và operation cost"]
    DB -.-> LD["Connection pool / query concurrency"]
    D -.-> LB["Downstream bulkhead"]
~~~

### 21.1. Chặn sớm có lợi nhưng không đủ

Edge và gateway có thể chặn số lượng lớn request trước khi tiêu DB connection, nhưng chỉ application/domain mới biết một **export request** có cost nghiệp vụ thực tế hoặc một action đã commit chưa.

**Gateway rate limiting** và **service quota metering** có thể dùng cùng một principal, nhưng phải tránh tính usage sai do một request bị nhiều lớp đếm khác nhau mà không có chính sách.

### 21.2. Bulkhead và circuit breaker khác limiter

- **Bulkhead:** chia pool/concurrency theo dependency/workload để lỗi ở một nơi không làm sập nơi khác.
- **Circuit breaker:** tạm ngừng gọi dependency đang lỗi theo chính sách để tránh tiếp tục gây tải.
- **Rate limiter:** kiểm soát nhịp request/cost.
- **Concurrency limiter:** kiểm soát số tác vụ đồng thời.

Một circuit breaker có thể trả 503 ngay dù tenant còn rate/quota. Một bulkhead đầy có thể trả lỗi capacity mà caller không vi phạm rate per-second. Client cần mã lỗi phân biệt nếu hành động khác nhau.

### 21.3. Cách xác định tầng tạo lỗi

Thống nhất propagation:

- **X-Request-Id/traceId** nối gateway và backend.
- **Problem Details** hoặc fallback cho lỗi do proxy tạo.
- Không forward raw internal stack/host.
- **Retry-After** không bị xóa tùy tiện khi chuyển qua gateway.
- Metrics phân biệt **rejected_by_edge**, **rejected_by_tenant_rate**, **rejected_by_quota**, **rejected_by_concurrency**, **rejected_by_overload**.

## 22. Quan sát: đo limiter, quota và các tác động phụ

Chỉ xem tỷ lệ HTTP 429 là chưa đủ. Có thể có limiter “hoạt động tốt” nhưng latency limiter store quá cao, hàng đợi dài hoặc client liên tục retry.

### 22.1. Những chỉ số hữu ích

| Metric/event | Mục tiêu |
| --- | --- |
| **admission_requests_total** theo decision/reason | Đếm ACCEPT/REJECT bằng loại giới hạn |
| **rate_limit_rejections_total** | Phát hiện burst, bot, SDK sai nhịp |
| **quota_units_used / reserved / refunded** | Đối soát usage quota theo policy |
| **quota_exhausted_total** | Hiểu khách hàng gần/đã hết ngân sách |
| **concurrency_inflight** | Đo số slot đang dùng, per pool/workload |
| **concurrency_wait_time** | Quan sát hàng đợi trước khi được xử lý |
| **queue_depth / queue_rejections** | Phát hiện backpressure thiếu hiệu quả |
| **limiter_store_latency / errors** | Đo rủi ro store trở thành bottleneck |
| **retry_attempts / retry_amplification** | Phát hiện retry storm |
| **backend_cpu/memory/db_pool** | Kiểm chứng limit bảo vệ tài nguyên thật |
| **p95/p99 request latency** | Kiểm tra tác động tới SLO client |
| **idempotency_replays / usage_reconciliation** | Tránh double processing/charging |

### 22.2. Metric labels phải có cardinality thấp

Không đưa **token raw**, **requestId**, **userId**, **tenantId riêng lẻ** vào metric labels cho mọi request: gây cardinality cao và có thể tiết lộ thông tin. Có thể dùng **plan tier**, **route template**, **reason category**, **operation class**. Nếu cần điều tra tenant cụ thể, dùng log/traces có phân quyền và retention phù hợp.

### 22.3. Log an toàn khi bị giới hạn

~~~json
{
  "timestamp": "2026-11-27T09:00:00Z",
  "event": "admission_rejected",
  "route": "GET /v1/orders",
  "limitType": "RATE",
  "policyId": "orders-read-standard",
  "decision": "REJECTED",
  "requestId": "req_rate_42",
  "retryAfterSeconds": 3
}
~~~

Log ví dụ không chứa Authorization hoặc raw body. **policyId** là identifier nội bộ; nếu khách hàng không cần biết chi tiết thuật toán/nhóm hạ tầng, không đưa mọi metadata nội bộ vào public response.

### 22.4. Cảnh báo theo chất lượng trải nghiệm

Một dashboard có 429 tăng có thể chỉ ra client lạm dụng, nhưng cũng có thể chỉ ra **đã thay policy quá chặt** hoặc **dịch vụ lỗi làm client retry liên tục**. Nên xét tỷ lệ accepted, user impact, top reason, downstream saturation, queue wait và thay đổi cấu hình gần thời điểm sự cố.

## 23. Hiệu năng, độ tin cậy và các tình huống suy giảm

### 23.1. Limiter không được biến thành điểm nghẽn mới

Nếu mỗi request phải gọi một central Redis hay SQL database để quyết định quota, latency/kết nối của hệ thống đó trở thành một phần đường xử lý nóng. Cần:

- Phân cấp giới hạn edge/local/central hợp lý.
- Có budget cho limiter decision, timeout và fallback theo policy.
- Giới hạn số key và TTL state.
- Phân chia hot keys hoặc lease budget khi cần.
- Đo p95/p99 latency ở cùng mức tải production dự kiến.
- Không làm nhiều round trips cho một phép check-and-consume có thể thực hiện nguyên tử.

### 23.2. Bảo vệ khỏi key explosion

Kẻ tấn công có thể gửi hàng triệu API keys giả/IP giả/header giá trị ngẫu nhiên nhằm tạo state limiter vô hạn. Cần kiểm soát key origin:

- Chỉ tạo **per-principal quota state** sau khi danh tính được xác thực.
- Lớp pre-auth dùng giới hạn key cardinality và TTL.
- Không tin forwarding headers từ caller để tạo vô số key.
- Giới hạn độ dài/format và tránh đưa PII vào key.
- Theo dõi số key mới, memory và cache eviction.

### 23.3. Race, failover và multi-region

Một hệ thống active-active ở hai vùng có thể nhận đồng thời request cho cùng quota tenant. Nếu mỗi vùng dùng counter riêng mà không đồng bộ mạnh, **quota toàn cầu có thể vượt** theo mức độ replication lag. Có thể:

- Dùng một ledger có thẩm quyền và consistency phù hợp.
- Phân bổ budget trước cho từng vùng với giới hạn overage.
- Định tuyến tenant về một vùng có thẩm quyền.
- Công bố eventual quota enforcement nếu policy cho phép.

**Không hứa hard cap tuyệt đối trên mọi vùng** khi kiến trúc chỉ đảm bảo eventual consistency.

### 23.4. Sự cố store và overload chung

Khi limiter store down, backup mode phải phân biệt endpoint ít rủi ro và thao tác có chi phí/billing/side effect. Không được tự mở unlimited admission làm DB quá tải, cũng không nên vô điều kiện trả 500 không có hướng khôi phục nếu có degraded policy đã được phê duyệt.

### 23.5. Điều chỉnh giới hạn phải dựa trên dữ liệu

Đo peak RPS, burst distribution, backend CPU/DB I/O, dependency capacity, p99 latency, tỷ lệ 429, số retry và mức công bằng giữa tenant. Thử trên tải hỗn hợp **nhiều tenant + nhiều loại operation**, không chỉ một benchmark GET đơn giản.

## 24. OpenAPI 3.1: mô tả lỗi và giới hạn có thể dự đoán

Ví dụ contract rút gọn cho Orders API:

~~~yaml
openapi: 3.1.0
info:
  title: Orders Integration API
  version: 1.0.0
servers:
  - url: https://api.example.test
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    OrdersPage:
      type: object
      required: [items, nextCursor]
      properties:
        items:
          type: array
          items:
            type: object
            required: [id]
            properties:
              id:
                type: string
        nextCursor:
          type: [string, 'null']
    PublicProblem:
      type: object
      required: [type, title, status, code]
      properties:
        type:
          type: string
          format: uri-reference
        title:
          type: string
        status:
          type: integer
        code:
          type: string
        requestId:
          type: string
        resetAt:
          type: string
          format: date-time
        action:
          type: string
paths:
  /v1/orders:
    get:
      summary: Liệt kê đơn hàng
      security:
        - bearerAuth: []
      description: >
        Giới hạn tốc độ, quota và đồng thời áp dụng theo
        tenant/plan/operation policy. Chi tiết mức giới hạn
        có thể thay đổi theo gói đã công bố.
      x-example-rate-limit-policy:
        scope: tenant
        sustainedRateRequestsPerSecond: 2
        burstCapacityRequests: 20
        maxConcurrentRequests: 8
      parameters:
        - in: query
          name: pageSize
          schema:
            type: integer
            minimum: 1
            maximum: 200
            default: 50
      responses:
        '200':
          description: Một trang đơn được phép đọc.
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/OrdersPage'
        '401':
          description: Thiếu hoặc sai credential.
        '403':
          description: Không đủ quyền.
        '429':
          description: Vượt giới hạn caller hoặc quota theo policy.
          headers:
            Retry-After:
              description: Khoảng chờ hoặc HTTP-date nếu có.
              schema:
                type: string
            RateLimit-Limit:
              description: RateLimit field nếu dịch vụ công bố.
              schema:
                type: string
            RateLimit-Remaining:
              description: RateLimit field nếu dịch vụ công bố.
              schema:
                type: string
            RateLimit-Reset:
              description: RateLimit field nếu dịch vụ công bố.
              schema:
                type: string
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/PublicProblem'
        '503':
          description: Dịch vụ tạm quá tải hoặc không sẵn sàng.
          headers:
            Retry-After:
              description: Hướng dẫn thời gian chờ nếu có.
              schema:
                type: string
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/PublicProblem'
~~~

**x-example-rate-limit-policy** là **OpenAPI extension tự định nghĩa cho ví dụ**, không phải property chuẩn bắt buộc của OAS 3.1. Các con số cần khớp policy triển khai nếu dùng tài liệu công khai. API có thể không tiết lộ giới hạn thật cho endpoint chống abuse nhạy cảm.

### 24.1. Điều OpenAPI mô tả được

- Endpoint, scopes/cơ chế authentication và query parameters.
- Response **429/503** và body Problem Details.
- Header **Retry-After** và các RateLimit fields nếu thực sự được hỗ trợ.
- Cách client phân biệt **RATE_LIMIT_EXCEEDED**, **QUOTA_EXHAUSTED**, **CAPACITY_UNAVAILABLE**.
- Một phần mô tả chính sách burst/rate/quota và phiên bản hợp đồng.

### 24.2. Điều OpenAPI không tự chứng minh

- Atomicity của token bucket/counter qua nhiều replicas.
- Semaphore lease được release khi crash.
- Quota ledger và billing không double charge.
- Retry không tạo side effect trùng.
- Giới hạn thực sự bảo vệ DB khi downstream chậm.
- Không leak tenant/quota metadata trước authentication.
- Failover/multi-region tôn trọng độ chính xác cam kết.

Cần implementation, tài liệu vận hành và kiểm thử tải/thất bại thực.

## 25. Thực hành với curl: đọc tín hiệu giới hạn

Địa chỉ **api.example.test** chỉ để minh họa. Khi thử trên staging/lab được phép, không cần gửi hàng nghìn request đến dịch vụ thật để kiểm tra nếu chưa có kế hoạch tải được phê duyệt.

### 25.1. Xem status, headers và body

~~~bash
curl -i \
  -H 'Accept: application/json' \
  'https://api.example.test/v1/orders?pageSize=10'
~~~

Nếu endpoint cần token, cung cấp qua cơ chế secret management an toàn; không commit giá trị Authorization vào tài liệu hoặc script dùng chung.

### 25.2. Trích HTTP status và thời gian

~~~bash
curl -sS -o /dev/null \
  -w 'status=%{http_code} time=%{time_total}s\n' \
  'https://api.example.test/v1/orders?pageSize=10'
~~~

Ví dụ kết quả:

~~~text
status=429 time=0.021s
~~~

Một **429 nhanh** có thể cho thấy gateway từ chối trước khi truy vấn DB; tuy nhiên không thể kết luận chính xác tầng chặn chỉ từ latency. Cần requestId/traces có quyền để xác minh.

### 25.3. Kiểm tra Retry-After

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 3
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/rate-limit",
  "title": "Đã vượt giới hạn tốc độ",
  "status": 429,
  "code": "RATE_LIMIT_EXCEEDED"
}
~~~

Client phải parse **Retry-After**, áp deadline và jitter hợp lý. Không parse body bằng JSON nếu Content-Type khác hoặc response rỗng.

### 25.4. Không load-test bằng vòng lặp vô hạn

Thử tải cần bảo đảm:

- Môi trường staging được phép, tenant thử nghiệm.
- Xác định maximum RPS, concurrency, duration và stop conditions.
- Không dùng credential production.
- Không làm nghẽn dependency dùng chung của tenant khác.
- Đo cả backend và limiter, không chỉ count status.
- Có người chịu trách nhiệm và khả năng dừng ngay nếu ảnh hưởng dịch vụ.

Một benchmark ngắn có thể làm rate limiter “đạt test” nhưng không bắt được clock skew, race, failover hoặc quota reset. Cần bộ kiểm thử riêng cho các trường hợp đó.

## 26. Ma trận 50 tình huống kiểm thử giới hạn và chống abuse

| # | Tình huống | Điều cần xác minh |
| --- | --- | --- |
| 1 | Dưới tốc độ bền vững và còn quota | Request được xử lý theo quyền và hợp đồng |
| 2 | Burst trong token bucket capacity | Chỉ số request đủ token được chấp nhận |
| 3 | Burst vượt capacity ngay lập tức | Phần vượt bị giới hạn, không tràn downstream |
| 4 | Refill token bucket theo thời gian | Token được cấp lại đúng rate/policy |
| 5 | Cost=5 trong bucket chỉ còn 4 | Bị từ chối hoặc chờ theo policy |
| 6 | Cost lớn hơn bucket capacity | Lỗi rõ, không trả retry vô nghĩa mãi |
| 7 | Fixed window ở sát điểm reset | Nhận biết boundary burst |
| 8 | Sliding window log với timestamps trùng | Không vượt hard cap do race |
| 9 | Sliding counter approximate | Sai số nằm trong mức đã chấp nhận |
| 10 | 100 request đồng thời trên cùng tenant/key | Atomic counter không cho over-admit |
| 11 | Ba replicas enforce tenant hard cap | Tổng toàn cụm đúng scope/policy |
| 12 | Ba vùng cùng nhận request | Độ chính xác/overage theo thiết kế đã công bố |
| 13 | Client đổi IP dưới cùng tenant | Không vượt tenant quota |
| 14 | Nhiều client dùng chung IP NAT | Không chặn sai tenant khác do dùng IP duy nhất |
| 15 | X-Forwarded-For giả mạo từ Internet | Không thay nguồn IP đáng tin |
| 16 | Body tự khai tenantId khác | Quota theo tenant đã xác thực, không body |
| 17 | Nhiều API keys của cùng tenant | Quota tổng tenant không bị nhân lên |
| 18 | API key chưa xác thực/giá trị rác liên tục | Không tạo vô hạn per-key state |
| 19 | Quota đạt đúng giới hạn | Request kế tiếp theo policy bị từ chối |
| 20 | Hai request cùng thấy gần hết quota | Chỉ số request còn ngân sách được chấp nhận |
| 21 | Daily quota reset ở 00:00 UTC | Không reset theo local clock của client |
| 22 | Kỳ quota tháng theo subscription | Period boundary không nhầm timezone/DST |
| 23 | Request 400/401/429 | Metering theo quy tắc công bố |
| 24 | Retry cùng Idempotency-Key sau timeout | Không tạo intent hoặc charge trùng trái contract |
| 25 | Cùng Idempotency-Key nhưng payload khác | Conflict, không lấy quota của intent cũ sai |
| 26 | Job reserve quota rồi crash | Có reconciliation, không giữ quota vô thời hạn |
| 27 | Duplicate completion event của job | Không refund/commit usage hai lần |
| 28 | Quota exhausted kéo dài | Mã QUOTA_EXHAUSTED và action không khuyến khích retry storm |
| 29 | 8 in-flight, request thứ 9 đến | Concurrency cap đúng, không vượt |
| 30 | Một request hoàn tất | Slot được release đúng một lần |
| 31 | Worker crash khi giữ slot | Lease/TTL/recovery hoạt động |
| 32 | Worker lease hết hạn nhưng vẫn chạy | Guard/fencing ngăn ghi sai nếu cần |
| 33 | Request cancel khi đang chờ queue | Queue item được xóa, không rò slot |
| 34 | Queue đủ maximum depth | Từ chối có kiểm soát, không memory explosion |
| 35 | Queue wait vượt deadline | Timeout/cancel và slot accounting đúng |
| 36 | Backend pool đầy nhưng rate chưa vượt | Báo lỗi capacity/503 phù hợp |
| 37 | Downstream timeout kéo dài | Bulkhead hạn chế lan truyền overload |
| 38 | Một tenant spam export nặng | GET của tenant khác không bị starvation ngoài policy |
| 39 | Weighted requests có pageSize lớn | Cost/giới hạn input thực thi đúng |
| 40 | RateLimit-Reset và Retry-After | Client parse đúng đơn vị/semantics |
| 41 | Retry-After dạng HTTP-date | Client không hiểu nhầm thành epoch |
| 42 | 429 từ gateway trả HTML | Client fallback theo status/headers |
| 43 | 503 do global overload | Không báo sai là tenant hết quota |
| 44 | 429 response có metadata của tenant khác | Không rò thông tin qua body/headers |
| 45 | Limiter state store unavailable | Fail-open/closed/degraded theo policy, không bỏ auth |
| 46 | Store latency cao | Không vượt latency budget và không làm nghẽn toàn hệ thống |
| 47 | Hot key tenant lớn | Thông lượng và tính đúng đắn theo SLO/guarantee |
| 48 | Proxy retry một POST sau mất response | Không có side effect trùng, đối soát theo operation |
| 49 | Metrics/logging khi reject | Không log token, request body nhạy cảm hoặc tenant label quá lớn |
| 50 | Thay limit trong lúc đang có traffic | Rollout, compatibility và client behavior có kiểm soát |

### 26.1. Phân tầng test

**Unit tests:** thử thuật toán token bucket, time policy, reset, cost, Retry-After và lỗi rate/quota.

**Integration tests:** thử atomic updates trong Redis/SQL thật, quota reservation, lease expiration, gateway metadata và idempotency.

**Load/concurrency tests:** hàng trăm request song song từ nhiều replicas và tenants, high-rate burst, long-running requests, queue saturation, real DB pool.

**Chaos/failure tests:** mất kết nối limiter store, replica restart, split-brain, network partition, clock skew, key eviction, worker crash và retry storms.

### 26.2. Thuộc tính cần kiểm chứng

Với hard quota theo kỳ trong một cơ sở dữ liệu có transaction đủ mạnh:

~~~text
acceptedCostSum(period, tenant) <= quotaLimit(period, tenant)
usedUnits >= 0
reservedUnits >= 0
request bị reject trước business side effect => không tạo side effect
mỗi operation được commit/refund usage nhiều nhất một lần theo policy
~~~

Với concurrency gate:

~~~text
activeLeases(tenant, operationClass) <= maxActive
mỗi permit có định danh và chỉ release bởi owner hợp lệ
expired lease không được dùng để tiếp tục commit sai khi cần fencing
~~~

Các thuộc tính phải được diễn đạt đúng theo **mức bảo đảm thực tế**. Nếu hệ thống cho overage bounded qua local leases, đừng assert hard quota toàn cụm bằng 0 sai số rồi “sửa” test bằng cách bỏ qua mọi race.

## 27. Bài tập tình huống: 429 tăng, quota không hết nhưng database sập

**Bối cảnh:** Một công ty tích hợp Orders API với ba replicas. Nhóm vận hành định nghĩa giới hạn **100 request/giây per tenant** nhưng implement bằng **counter local tại từng replica**. Ngoài ra, mỗi request **POST /v1/reports/exports** chạy truy vấn báo cáo 10 giây, không có concurrency cap. Khi downstream chậm, SDK retry mọi 503 ngay lập tức.

Những biểu hiện:

1. Tenant A gửi **180 request/giây** được chia đều qua ba replicas. Mỗi replica chỉ thấy 60 nên local limiter không chặn.
2. Export requests chạy lâu, tạo nhiều active DB queries và chiếm connection pool.
3. Tenant B gửi ít request nhưng vẫn nhận 503 do global pool đã đầy.
4. SDK của A và B retry cùng thời điểm, lưu lượng vào tăng thêm.
5. Product dashboard chỉ có **429 count** và **quota usage**, báo “quota vẫn còn, không rõ lý do quá tải”.

### 27.1. Phân loại vấn đề

| Quan sát | Vấn đề chính | Bảo vệ nên bổ sung |
| --- | --- | --- |
| 180 RPS vẫn qua “100 RPS per tenant” | Scope thực tế là per instance | Shared limiter/tenant routing hoặc đổi contract đúng |
| Export chạy 10 giây | In-flight tăng dù RPS có thể không quá cao | Concurrency cap, timeout, async job |
| Tenant B bị 503 | Noisy neighbor dùng chung pool | Per-tenant fairness và global bulkhead |
| SDK retry mọi 503 ngay | Retry amplification | Exponential backoff, jitter, retry budget |
| Dashboard chỉ theo quota | Thiếu quan sát limiter và backend | Active slots, queue, latency, dependency metrics |

### 27.2. Thiết kế lại hợp đồng và kiến trúc

Một phương án:

- Tại **edge/gateway**, chặn flood chưa xác thực và giới hạn per-client hợp lý.
- Tại **tenant limiter**, dùng shared atomic state hoặc budget allocation có giới hạn rõ; công bố scope thật.
- Với **export**, đặt concurrency cap riêng, bounded queue và cân nhắc **202 + job resource**.
- Tại backend, dùng **global pool/bulkhead** để một workload không chiếm tất cả DB connections.
- Với quota ngày/tháng, dùng **usage ledger/reconciliation** theo nghiệp vụ, không chỉ Redis request counter.
- Client SDK xử lý **429 rate**, **QUOTA_EXHAUSTED**, **503 capacity** khác nhau; tôn trọng Retry-After và deadline.
- Mọi POST có tác dụng phụ cần **idempotency/operation tracking** để retry không tạo job trùng.
- Bổ sung metrics về quyết định limiter, in-flight, queue wait, DB pool saturation, retries và độ trễ.

### 27.3. Câu hỏi tự đánh giá

1. Vì sao counter per instance không bảo đảm hard limit per tenant toàn cụm?
2. Nếu một request chạy 10 giây, chỉ giới hạn RPS có đủ ngăn nhiều in-flight không?
3. Một client hết quota ngày khác gì client vượt burst trong 1 giây?
4. Vì sao Retry-After không phải cam kết đặt chỗ?
5. Khi limit store unavailable, có được bỏ cả authentication/authorization không?
6. Vì sao quota dùng cho billing cần cơ chế bảo vệ khác một cache rate-limit thông thường?
7. Một request retry sau timeout có chắc chắn chưa tạo job không?
8. Lúc nào dùng 429, lúc nào dùng 503 cho concurrency overload?
9. Với token bucket capacity=20 refill=2/s, hard cap 120 mọi 60s có tự đúng không?
10. Tại sao dùng chung IP NAT có thể làm IP-only limiter thiếu công bằng?
11. Vì sao một response RateLimit-Remaining không bảo đảm request tiếp theo được nhận?
12. Cần kiểm thử gì sau khi thêm một replica mới?

**Gợi ý:** (1) Mỗi replica nhìn state riêng. (2) Không, cần concurrency/timeout. (3) Ngân sách theo kỳ vs nhịp độ ngắn hạn. (4) Caller khác có thể lấy capacity. (5) Không. (6) Cần accounting/reconciliation/audit chính xác. (7) Không, outcome có thể unknown. (8) Per-caller policy vs global service capacity. (9) Không. (10) Nhiều caller dùng một IP. (11) State có thể đổi dưới cạnh tranh. (12) Test giới hạn tổng toàn cụm, race, failover và latency.

## 28. Quy trình rollout và thay đổi chính sách an toàn

Giới hạn là **một phần của hợp đồng dịch vụ**, nhất là khi client tự điều phối hàng nghìn requests.

### 28.1. Quan sát trước khi siết limit

1. Đo **traffic baseline** theo tenant/route/plan, peak RPS, burst và chi phí thật.
2. Đo **backend bottleneck**, latency p95/p99 và SLO.
3. Chọn policy/algorithms phù hợp, thử dry-run hoặc shadow mode nếu khả thi.
4. Xác định status/error code, Retry-After và documented client behavior.
5. Test nhiều replicas, đồng thời, failover và đa tenant.
6. Rollout theo tỷ lệ/tenant có kiểm soát với metrics.
7. Có rollback và cơ chế xử lý tenant cần quota hợp lệ cao hơn.

### 28.2. Thay ngưỡng có thể là breaking change hành vi

Nếu trước đây một client được 500 RPS, nay chỉ còn 50 RPS, API schema không đổi nhưng workflow của client có thể không còn hoàn tất đúng deadline. Vì vậy:

- Công bố chính sách theo gói/SLO.
- Hạn chế thay đột ngột với tích hợp đang hoạt động, trừ tình huống bảo mật/khẩn cấp.
- Cho client phương án batch, pagination, webhook, async job hoặc nâng quota.
- Kiểm thử SDK và ứng dụng đối tác với lỗi 429/503, không chỉ happy path.
- Giữ mã lỗi và format response ổn định khi có thể.

### 28.3. Theo dõi kết quả sau rollout

Đo có giảm CPU/DB pool saturation và sự cố không, 429 có tăng vượt mong muốn không, tenant hợp lệ có bị đói tài nguyên không, và retry traffic có giảm không. **Một limiter chỉ được coi thành công khi vừa bảo vệ backend, vừa giữ chất lượng dịch vụ trong phạm vi hợp đồng**.

## 29. Checklist review trước khi đưa rate/quota/concurrency policy vào production

1. **Đối tượng:** Giới hạn per IP, principal, API key, tenant, route hay cluster?
2. **Nguồn danh tính:** Chỉ dùng ngữ cảnh auth/trusted proxy, không lấy tenant từ body?
3. **Đơn vị:** Count requests, weighted cost, bytes, jobs hay in-flight tasks?
4. **Rate:** Burst và sustainable refill có đúng yêu cầu, không nhầm hard window quota?
5. **Quota:** Kỳ, timezone, reset, usage metering, charge/refund và gói dịch vụ rõ?
6. **Concurrency:** Slot đại diện request, DB query, stream hay job; global/per tenant?
7. **Fairness:** Có ngăn noisy neighbor, hot tenant, priority inversion?
8. **Complexity:** Request nặng đã có pageSize, payload limit và cost budget?
9. **Atomicity:** Counter/refill/check-and-consume có nguyên tử qua replicas?
10. **Multi-region:** Hard cap hay bounded overage; failover có được kiểm chứng?
11. **Lease:** Worker crash, timeout, retry và fencing có tránh rò/mất slot?
12. **Queue:** Bounded queue, deadline, cancellation và drop/reject policy?
13. **Admission:** Lỗi 429 có xảy ra trước side effect theo đúng cam kết không?
14. **Idempotency:** Retry cùng intent có tạo trùng job hoặc charge hai lần không?
15. **Backpressure:** 429/503, Retry-After, client jitter và retry budget được thiết kế?
16. **HTTP:** Content-Type, Problem Details, RateLimit fields và fallback proxy nhất quán?
17. **Quota exhausted:** Có phân biệt hết kỳ dài với burst ngắn; action đúng?
18. **Security:** Chống spoof forwarded headers, account enumeration và key explosion?
19. **Availability:** Khi limiter store down, fail-open/closed/degraded theo risk policy?
20. **Privacy:** Không lộ tenant metadata, token hoặc usage của account khác qua response/log?
21. **Observability:** Quyết định ACCEPT/REJECT, reason, concurrency, queue, usage, retries và p99?
22. **Performance:** Limiter không trở thành bottleneck; index/TTL/hot key đã thử?
23. **Compatibility:** Thay limit có thông báo, test SDK và kế hoạch rollout/rollback?
24. **Testing:** Đã thử concurrency race, window boundary, multi-replica, chaos và tenant fairness?
25. **Documentation:** Ví dụ request-response, scope, units, expiry, retry và công cụ hỗ trợ đầy đủ?

## 30. Ghi nhớ

- **Rate limiting** kiểm soát nhịp đến và burst. **Quota** kiểm soát tổng lượng sử dụng trong một kỳ. **Concurrency limit** kiểm soát số tác vụ đang giữ tài nguyên.
- **Token bucket** hỗ trợ burst và sustainable rate, nhưng không tự tương đương một hard quota chính xác cho mọi cửa sổ thời gian. Fixed/sliding windows có các đánh đổi khác nhau.
- **Khóa giới hạn phải đúng nguồn tin**: IP hữu ích trước auth nhưng thiếu công bằng dưới NAT; tenant/client/principal cần xác thực, và scope toàn cụm phải được enforce qua nhiều replicas.
- **Quyết định quota/cost phải nguyên tử** khi cần hard cap; usage dùng để billing/side effect cần reservation, commit/refund và đối soát để không double charge.
- **Concurrency limiter cần lease/release và xử lý crash**, không chỉ một counter local. Bounded queue, deadline, bulkhead và async job giúp ngăn quá tải.
- **429** phù hợp với giới hạn caller, **503** thường phù hợp quá tải dịch vụ. **Retry-After** hướng dẫn chờ nhưng không bảo đảm còn slot/quota; **RateLimit fields** là thông tin theo contract.
- **Client cần backoff, jitter, retry budget và idempotency**. Retry không kiểm soát có thể biến một quá tải nhỏ thành retry storm và tạo side effect trùng.
- **Giới hạn không thay authentication, authorization, validation hay bảo vệ bất biến nghiệp vụ**. Đây là một lớp trong thiết kế chống abuse.
- **Telemetry và kiểm thử phân tán là thiết yếu**: nhiều replicas/regions, hot keys, crash, key rotation, quota reset, tenant fairness và lỗi store phải được thử thật.
- **Chính sách giới hạn thuộc hợp đồng API**: thay ngưỡng có thể ảnh hưởng client dù không thay HTTP schema.

**Tài liệu chuẩn tham khảo:** [RFC 6585 — Additional HTTP Status Codes (429)](https://www.rfc-editor.org/rfc/rfc6585), [RFC 9110 — HTTP Semantics (503, Retry-After)](https://www.rfc-editor.org/rfc/rfc9110), [RFC 9333 — RateLimit Fields for HTTP](https://www.rfc-editor.org/rfc/rfc9333), [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457) và [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0). Chính sách token bucket, quota và concurrency cụ thể là **quyết định kiến trúc/sản phẩm**, không được các RFC trên áp đặt một thuật toán bắt buộc cho mọi API.

Một API đáng tin cậy không chỉ trả lời **“caller được gọi endpoint này không?”** mà còn phải quyết định **“có nên nhận request này ngay bây giờ, trong ngân sách và năng lực thực tế hiện tại không?”**. Thiết kế đúng cả tốc độ, quota và đồng thời giúp bảo vệ backend, giữ công bằng giữa các đối tác và cho client một cách phục hồi rõ ràng khi bị giới hạn.
