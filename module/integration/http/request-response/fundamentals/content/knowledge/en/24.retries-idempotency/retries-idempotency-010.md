# Retry-After với phản hồi 429 hoặc 503

## Mục tiêu bài học

Sau khi học xong, bạn có thể:

1. Phân biệt **`429 Too Many Requests`** với **`503 Service Unavailable`**, đặc biệt về nguyên nhân giới hạn lưu lượng và tình trạng dịch vụ.
2. Đọc đúng header **`Retry-After`** ở cả hai dạng **`delay-seconds`** và **`HTTP-date`**, rồi tính thời gian chờ trước khi thử lại.
3. Giải thích vì sao **`Retry-After` là hướng dẫn về thời gian**, không phải cam kết rằng server sẽ thành công sau đó hay giấy phép retry một thao tác không lũy đẳng.
4. Phối hợp `Retry-After` với **exponential backoff**, **jitter**, giới hạn số lần gửi, deadline tổng, retry budget và việc hủy.
5. Phân biệt trường hợp header vắng mặt, sai cú pháp, quá lớn, có ngày trong quá khứ hoặc bị ảnh hưởng bởi đồng hồ lệch/các tầng trung gian.
6. Thiết kế retry có kiểm soát cho `GET`, `HEAD` và các thao tác ghi theo đúng hợp đồng; không tự gửi lại một `POST` thanh toán khi kết quả trước đó chưa rõ.
7. Thực hành đọc raw HTTP message, viết client/server Java minh họa, sử dụng `curl` và lập bộ test cho rate limiting và overload.

Bài thuộc chương **Thử lại và lũy đẳng** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Module tập trung hiểu hành trình HTTP request–response thông qua URL, method, status code, header, body, phiên bản giao thức, kết nối; đồng thời thực hành cache, redirect, content negotiation và lỗi truyền tải. Chủ đề này đi sâu vào một header thường gặp khi server muốn client **giảm tốc độ gửi request hoặc tạm chờ dịch vụ hồi phục**.

> **Tư duy cốt lõi:** `429`/`503` cho biết **vì sao attempt hiện tại chưa được phục vụ theo kỳ vọng**; `Retry-After` cho biết **server đề nghị chờ bao lâu**; còn **method + hợp đồng API + trạng thái thao tác** mới quyết định **có thể gửi lại hay không**.

---

## 1. Tình huống mở đầu: nhiều client cùng retry

Một client gọi:

```http
GET /catalog/items?category=books HTTP/1.1
Host: api.example.test
Accept: application/json
```

Server đang áp dụng giới hạn tần suất theo tài khoản, nên trả:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 10
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Too Many Requests",
  "status": 429,
  "detail": "Tài khoản đang vượt giới hạn yêu cầu."
}
```

Nếu client lập tức gửi lại 50 lần, nó vừa vi phạm nhịp độ server đề nghị, vừa khiến API thêm tải và có thể tiếp tục bị từ chối.

Một trường hợp khác: hệ thống đang bảo trì, server trả:

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 30
Content-Type: application/problem+json
Cache-Control: no-store

{
  "title": "Service Unavailable",
  "status": 503,
  "detail": "Dịch vụ tạm ngừng để bảo trì."
}
```

Ở cả hai response, `Retry-After` đều chứa **khoảng chờ được đề nghị**. Nhưng `429` và `503` **không phải hai cách viết của cùng một nguyên nhân**.

### Hai câu hỏi phải tách riêng

- **Vì sao bị từ chối/tạm không phục vụ?** Đọc HTTP status và error contract.
- **Khi nào mới nên cân nhắc gửi một attempt nữa?** Đọc `Retry-After` rồi kiểm tra retry policy.

Và còn câu hỏi thứ ba: **“Request này có được phép gửi lại an toàn không?”** Chỉ status/header không trả lời đủ câu hỏi đó.

## 2. `429 Too Many Requests`: giới hạn tốc độ hoặc quota

`429 Too Many Requests` cho biết **user/client đã gửi quá nhiều yêu cầu trong một khoảng thời gian**, theo cách server xác định. Trong HTTP, response này có thể kèm `Retry-After` để chỉ ra nên đợi bao lâu trước khi gửi request mới.

Nguồn giới hạn có thể là:

- Số request mỗi giây/phút.
- Quota theo **API key**, access token hoặc tài khoản.
- Hạn mức theo tenant, người dùng, merchant hoặc IP.
- Rate limiting tại **API gateway**, CDN, reverse proxy hoặc origin.
- Giới hạn số tác vụ đắt đỏ theo một resource hay endpoint.

**Không có quy tắc HTTP bắt buộc scope của mọi `429` là “mỗi IP” hoặc “mỗi phút”.** Server/API cần mô tả phạm vi, ngưỡng, quy tắc reset và các chỉ dẫn cần thiết.

### Ví dụ giới hạn theo tài khoản

Giả sử hợp đồng giả định:

```text
Account A: tối đa 100 request GET /catalog trong 60 giây
Account B: quota riêng
```

Khi A vượt hạn mức, một `GET` từ A có thể nhận `429`, trong khi B vẫn truy cập được.

Không nên “sửa” lỗi rate limit bằng cách:

- Tạo vô hạn token/identity khác để cố vượt hạn mức.
- Đổi IP liên tục để né chính sách được nhà cung cấp công bố.
- Tăng số luồng gọi để thắng bộ hạn chế.
- Retry ngay thay vì đợi hoặc giảm tốc.

Cách đúng là **giảm lưu lượng, điều phối concurrency, tôn trọng hạn mức và liên hệ quota contract khi cần**.

## 3. `503 Service Unavailable`: dịch vụ tạm không phục vụ

`503 Service Unavailable` mô tả server **hiện không thể xử lý yêu cầu**, thường do quá tải tạm thời hoặc bảo trì theo lịch. Nó thường được dùng khi tình trạng được kỳ vọng là tạm thời, nhưng **không bảo đảm chắc chắn khi nào sẽ hồi phục**.

Ví dụ:

- Service đang bảo trì theo lịch.
- Worker/connection pool quá tải.
- Tài nguyên phụ thuộc quan trọng tạm không sẵn sàng.
- Gateway chủ động hạn chế lưu lượng để bảo vệ origin.
- Một vùng dịch vụ đang chuyển đổi hạ tầng.

Với `503`, server **có thể gửi `Retry-After` để ước tính thời gian dịch vụ không sẵn sàng**.

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 120
Content-Type: text/plain; charset=utf-8
Cache-Control: no-store

Dịch vụ đang bảo trì, vui lòng thử lại sau.
```

### Không đồng nhất `503` với lỗi của từng client

`503` thường phản ánh năng lực phục vụ/điều kiện hệ thống hơn là một user vượt quota cá nhân. Nhưng đây là phân biệt về **ý nghĩa status**, không phải lời hứa rằng toàn hệ thống đều lỗi hoặc rằng mọi client nhận cùng status.

Một node có thể quá tải trong khi node khác còn khỏe; một API cụ thể có thể trả `503` nhưng các API khác vẫn phục vụ bình thường.

### `503` không phải bằng chứng một thao tác ghi chưa commit

Nếu gateway trả `503` sau khi upstream đã bắt đầu xử lý, hoặc lỗi xảy ra ở bước trả response sau commit, client có thể nhận `503` dù một tác dụng nghiệp vụ đã diễn ra. Vì vậy **không tự động retry mọi `POST` chỉ vì nhận `503`**.

## 4. So sánh nhanh `429` và `503`

| Tiêu chí | `429 Too Many Requests` | `503 Service Unavailable` |
| --- | --- | --- |
| Trọng tâm | Client/user gửi quá nhiều request theo giới hạn | Server hiện không thể phục vụ, thường quá tải/bảo trì |
| Nguyên nhân hay gặp | Rate limit, quota, throttling | Overload, maintenance, dependency unavailable |
| Scope | Do API định nghĩa: account, token, IP, endpoint… | Có thể một node, một service hoặc vùng hệ thống |
| `Retry-After` | **Có thể** có | **Có thể** có |
| Có bắt buộc phải có header? | Không | Không |
| Có tự chứng minh request trước chưa được xử lý? | Không | Không |
| Có tự cho phép retry `POST` không? | Không | Không |
| Client nên làm gì? | Giảm tốc, tôn trọng scope/quota; chờ nếu retry an toàn | Giảm tải, backoff, chờ phục hồi nếu retry an toàn |
| Server có cần diễn giải lý do không? | Nên có error body/contract hữu ích | Nên có thông tin tạm không sẵn sàng nếu phù hợp |

### Đừng chọn status chỉ theo việc “muốn client thử lại”

Server không nên trả `429` chỉ vì một hệ thống phụ tạm lỗi, hoặc trả `503` chỉ vì **một tài khoản** vượt quota, nếu việc đó làm sai ý nghĩa thực tế của API.

Cả hai đều là status loại 4xx/5xx:

- `429` là **4xx**, báo một hạn chế gắn với lượng request của client/user.
- `503` là **5xx**, báo dịch vụ chưa thể đáp ứng.

Header `Retry-After` bổ sung ngữ nghĩa thời gian chờ, **không thay thế status**.

## 5. Ngữ nghĩa chính xác của `Retry-After`

`Retry-After` là HTTP response header nêu **client cần chờ bao lâu trước khi gửi yêu cầu tiếp theo**, hoặc **một thời điểm mà sau đó có thể cân nhắc yêu cầu tiếp**.

Theo ngữ nghĩa HTTP (RFC 9110), với `503` server có thể dùng nó để chỉ khoảng thời gian dự kiến dịch vụ chưa sẵn sàng; với một số redirect 3xx nó có nghĩa độ trễ tối thiểu trước khi theo redirect. `429` (được định nghĩa trong RFC 6585) cũng có thể mang `Retry-After`.

### Điều header này **không** có nghĩa

`Retry-After` **không**:

1. Cam kết chắc chắn attempt sau sẽ trả `200`.
2. Cam kết quota đã được reset chính xác vào thời điểm đó.
3. Bảo đảm server chưa xử lý request đầu.
4. Biến `POST` hoặc `PATCH` thành lũy đẳng.
5. Xóa các điều kiện `If-Match`/`If-None-Match`.
6. Thay thế `maxAttempts`, overall deadline, retry budget hay cancellation.
7. Cho phép client bỏ qua giới hạn tốc độ áp dụng cho các request khác.
8. Tự trở thành cơ chế queue hoặc endpoint theo dõi trạng thái.

Một client đúng ngữ nghĩa có thể **không retry**, ngay cả khi server gửi `Retry-After`. Ví dụ deadline chỉ còn 2 giây nhưng server yêu cầu chờ 30 giây.

## 6. Dạng thứ nhất: `delay-seconds`

Giá trị `Retry-After` có thể là một số nguyên thập phân **không âm** biểu diễn **số giây** phải chờ:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 5
```

Cách hiểu:

```text
Retry-After: 5
=> khoảng chờ 5 giây
=> tương đương 5000 mili-giây
```

Một số ví dụ:

| Header | Cách diễn giải |
| --- | --- |
| `Retry-After: 0` | Không yêu cầu chờ thêm theo header; retry vẫn cần các điều kiện khác |
| `Retry-After: 1` | Chờ 1 giây |
| `Retry-After: 15` | Chờ 15 giây |
| `Retry-After: 120` | Chờ 120 giây |
| `Retry-After: 0.5` | **Không hợp lệ** theo cú pháp delay-seconds |
| `Retry-After: -2` | **Không hợp lệ**: không phải số không âm |
| `Retry-After: 5ms` | **Không hợp lệ**: đơn vị không được viết vào giá trị |
| `Retry-After: soon` | Không phải delay-seconds hay HTTP-date hợp lệ |

### Lỗi đổi đơn vị phổ biến

```text
Sai:  Retry-After: 5 -> Thread.sleep(5)     // 5 milliseconds
Đúng: Retry-After: 5 -> chờ 5000 ms
```

Trong Java, `Thread.sleep(long)` nhận mili-giây. Trong một số timer khác, tham số có thể nhận `Duration` hoặc đơn vị khác. Luôn đọc **cú pháp HTTP** rồi chuyển sang đơn vị của thư viện.

### Giá trị số quá lớn

Nếu server hoặc trung gian gửi một chuỗi số có hàng trăm chữ số, parser không được để phép đổi sang `long` hoặc `milliseconds` overflow thành số âm.

Giải pháp phòng thủ:

- Xác minh cú pháp ký tự.
- Parse với kiểm tra overflow hoặc saturation.
- Nếu chờ vượt deadline, **dừng**; không cắt xuống vài mili-giây rồi retry sớm.
- Ghi metrics/log về response bất thường, tránh log giá trị không được tin cậy quá dài.

## 7. Dạng thứ hai: `HTTP-date`

Server cũng có thể chỉ ra một **thời điểm tuyệt đối** dưới dạng ngày giờ HTTP:

```http
HTTP/1.1 503 Service Unavailable
Retry-After: Tue, 01 Jan 2030 00:00:00 GMT
```

Cú pháp thông dụng là IMF-fixdate (dạng HTTP-date chuẩn):

```text
day-name, DD Mon YYYY HH:MM:SS GMT
```

Ví dụ phần cấu trúc:

| Thành phần | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Thứ | `Tue` | Thứ trong tuần |
| Ngày | `01` | Ngày trong tháng |
| Tháng | `Jan` | Tên tháng tiếng Anh dạng viết tắt |
| Năm | `2030` | Năm bốn chữ số |
| Giờ | `00:00:00` | Giờ:phút:giây |
| Múi giờ | `GMT` | Dạng giờ GMT |

### Tính khoảng chờ

Giả sử (minh họa) thời điểm hiện tại theo đồng hồ client là:

```text
2029-12-31 23:59:55 GMT
```

Header chỉ mốc:

```text
2030-01-01 00:00:00 GMT
```

Thời gian chờ tính được khoảng **5 giây**, nếu đồng hồ đúng và không có độ trễ bổ sung đáng kể.

```text
wait = retryAfterInstant - estimatedNow
wait = max(0, wait)
```

Không parse HTTP-date như một chuỗi thời gian theo timezone địa phương. Các giá trị như `Tue, 01 Jan 2030 00:00:00 GMT` **không có nghĩa 00:00 theo giờ Việt Nam**.

### Ngày trong quá khứ

Nếu header chỉ một thời điểm đã qua, thời gian chờ theo header có thể tính thành **0**. Tuy vậy client vẫn nên áp **backoff/jitter nội bộ** nếu lỗi có khả năng tạm thời và retry an toàn.

### Dạng ngày cũ

HTTP cho phép một số dạng ngày lịch sử vì tương thích. Server mới nên gửi IMF-fixdate; client cần đánh giá có hỗ trợ các dạng cũ được chuẩn cho phép hay không. Mẫu Java ở bài này chỉ parse dạng RFC 1123 phổ biến; **không tự tuyên bố hỗ trợ mọi chuỗi HTTP-date lịch sử**.

## 8. Đồng hồ và độ trễ mạng ảnh hưởng HTTP-date

`Retry-After: 10` dạng số giây không phụ thuộc trực tiếp vào lịch ngày tuyệt đối. Ngược lại, `Retry-After` dạng HTTP-date đòi client ước lượng **hiện tại là lúc nào**.

Các nguồn sai lệch:

- Đồng hồ client nhanh hoặc chậm.
- Đồng hồ server sai.
- Response mất thời gian truyền qua mạng.
- Gateway/proxy có thể thêm hoặc chỉnh metadata.
- Một response có thể đã được tạo trước lúc client nhận.
- Response có thể bị cache/tầng trung gian xử lý theo chính sách.

### Phân biệt hai loại đồng hồ

| Nhu cầu | Loại đồng hồ thích hợp | Ví dụ Java |
| --- | --- | --- |
| Parse mốc HTTP-date và so với giờ thực | Wall clock | `Instant.now()` |
| Đo thời gian trôi qua trong một retry workflow | Monotonic clock | `System.nanoTime()` |
| Truyền deadline sang máy khác | Deadline hoặc remaining duration theo protocol | Không truyền trực tiếp `nanoTime()` |

`System.nanoTime()` **không chứa mốc ngày tháng toàn cầu**. Không được đem nó trừ với timestamp parse từ `Retry-After`.

### `Date` và `Age` có liên quan gì?

Một response có thể kèm:

```http
Date: Tue, 01 Jan 2030 00:00:00 GMT
Age: 2
```

- `Date` mô tả thời điểm tạo thông điệp tại phía origin theo ngữ nghĩa HTTP.
- `Age` (nếu có trong một response đi qua cache) mô tả tuổi ước tính của response.

Chúng có thể cung cấp ngữ cảnh về **đồng hồ và độ cũ của response**, nhưng **không thay thế `Retry-After`** hay làm client chắc chắn biết thời điểm quota reset. Một client production có thể dùng cách ước lượng tuổi và sai lệch đồng hồ phù hợp, song phải tránh suy đoán từ các header có thể thiếu hoặc bị chỉnh bởi tầng trung gian.

### Bẫy với response cũ

Không nên dùng một response `429` cũ được lưu lại rồi cứ chờ nguyên `Retry-After: 10` tính từ **mỗi lần đọc cache** như thể server vừa tạo nó, nếu kiến trúc caching không bảo đảm ngữ nghĩa ấy.

Các API rate-limit/overload thường dùng chính sách cache thận trọng, ví dụ `Cache-Control: no-store` khi có dữ liệu theo tài khoản. Cần kiểm tra chính sách cache cụ thể, không lấy idempotency hoặc Retry-After thay cho cache control.

## 9. Có bắt buộc trả `Retry-After` khi `429` hoặc `503` không?

**Không.** Cả `429` và `503` đều **có thể** kèm `Retry-After`, nhưng không bắt buộc ở mọi phản hồi.

Hai response hợp lệ về ý nghĩa status có thể là:

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json

{"title":"Too Many Requests","status":429}
```

và:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: text/plain; charset=utf-8

Temporarily unavailable
```

### Client làm gì khi thiếu header?

Nếu request **được phép retry**, client có thể dùng:

1. Backoff mặc định theo endpoint.
2. Jitter để phân tán retry.
3. Giới hạn số attempt.
4. Deadline tổng.
5. Retry budget/circuit breaker.
6. Tham số rate limit khác **nếu API thực sự công bố và quy định**.

Không tự coi header thiếu nghĩa là **“retry ngay”**.

### Server làm gì khi chưa biết lúc phục hồi?

Nếu không thể ước lượng thời gian hồi phục, không nên tạo một `Retry-After` ngẫu nhiên rồi **hứa hẹn** dịch vụ sẽ khỏe sau đó. Có thể chỉ trả `503` với error message phù hợp, để client áp chính sách backoff có giới hạn.

Nếu biết lịch bảo trì, server có thể dùng HTTP-date hoặc delay-seconds tương ứng, nhưng phải hiểu đó vẫn là **ước tính/thời gian hướng dẫn**, không phải cam kết uptime tuyệt đối.

## 10. Header lỗi hoặc nhiều giá trị xung đột

Đầu vào từ response là dữ liệu cần được parse phòng thủ.

Ví dụ giá trị bất thường:

```http
Retry-After: -1
```

```http
Retry-After: 1.5
```

```http
Retry-After: tomorrow
```

```http
Retry-After: 999999999999999999999999999999999999999
```

Một số tình huống khó hơn:

- Header lặp lại với hai giá trị khác nhau.
- Chuỗi được trộn thành một field không còn parse được.
- HTTP-date có thứ trong tuần không khớp ngày tháng.
- Whitespace bất thường, encoding không hợp lệ hoặc giá trị vượt giới hạn kích thước.
- Intermediary thay đổi/truncate header.

### Chính sách xử lý phù hợp

- Chấp nhận **một giá trị hợp lệ rõ ràng** theo grammar được hỗ trợ.
- Nếu giá trị không parse được, dùng fallback backoff đã định, **không tin đây là 0 giây**.
- Nếu giá trị hợp lệ nhưng cực lớn, xét deadline và dừng attempt mới thay vì retry sớm.
- Nếu nhiều giá trị xung đột hoặc không rõ ràng, dùng chính sách phòng thủ, telemetry và không đoán bừa.
- Không làm crash toàn ứng dụng chỉ vì một header sai.
- Không ghi toàn bộ header không đáng tin vào log không giới hạn.

**Lưu ý:** một `Retry-After` lớn không có nghĩa client phải giữ một thread đang ngủ nhiều ngày. Hết deadline thì dừng thao tác tương tác; nếu sản phẩm có workflow nền hợp lệ, việc lên lịch lại là quyết định ở tầng ứng dụng.

## 11. Thứ tự xử lý: status → an toàn khi lặp → thời gian chờ

Một cách sắp xếp ra quyết định:

```mermaid
flowchart TD
    A[Nhận HTTP response] --> B{Status đã đạt mục tiêu?}
    B -- Có --> C[Hoàn tất, không retry]
    B -- Không --> D{429 hoặc 503?}
    D -- Không --> E[Phân loại status theo contract riêng]
    D -- Có --> F{Request an toàn khi gửi lại?}
    F -- Không --> G[Không retry mù; tra cứu hoặc đối soát]
    F -- Có --> H{Body có replayable và trạng thái còn hợp lệ?}
    H -- Không --> I[Dừng hoặc phục hồi nguồn request]
    H -- Có --> J{Còn attempts, deadline, budget, chưa hủy?}
    J -- Không --> K[Dừng có mã lý do]
    J -- Có --> L[Parse Retry-After nếu có]
    L --> M[Tính backoff + jitter]
    M --> N{Đợi đủ lâu rồi vẫn còn deadline?}
    N -- Không --> K
    N -- Có --> O[Chờ có thể hủy]
    O --> P[Gửi lại cùng operation đúng contract]
    P --> A
```

Điểm quan trọng: **không phải cứ gặp `Retry-After` là chạy `sleep` rồi retry**. Cần kiểm tra hợp đồng và các điều kiện dừng **trước** khi dùng header vào lịch thử lại.

### Thứ tự kiểm tra đề xuất

1. HTTP response có thật sự là kết quả cuối của thao tác đang xét không?
2. Status có thuộc trường hợp được phép retry?
3. Method và nghiệp vụ có an toàn khi lặp không?
4. Request body/header có thể phát lại đúng ý định không?
5. Caller còn cần kết quả, còn deadline và attempts không?
6. `Retry-After` có hợp lệ không?
7. Backoff/jitter nội bộ đề nghị bao lâu?
8. Chờ bao lâu mới vừa tôn trọng server vừa không vượt deadline?
9. Sau khi chờ có trạng thái mới (cancel, budget cạn, operation đã xong) cần dừng không?

## 12. Phối hợp `Retry-After` và backoff

Khi không có server instruction, client thường chọn độ trễ từ một chính sách như **capped exponential backoff + full jitter**:

```text
cap(r) = min(maxDelay, baseDelay * 2^(r - 1))
localWait(r) = Uniform(0, cap(r))
```

Ở đây `r=1` là **retry thứ nhất**, tức attempt thứ hai.

Khi `Retry-After` có giá trị hợp lệ:

```text
wait = max(localWait, retryAfterWait)
```

Ví dụ:

```text
Retry thứ 3:
    exponential cap = 800 ms
    full jitter chọn = 275 ms

Server:
    Retry-After: 4
    retryAfterWait = 4000 ms

wait = max(275, 4000) = 4000 ms
```

### Vì sao dùng `max`?

Nếu client chỉ dùng jitter 275 ms, nó **thử lại sớm hơn** thời gian server đề nghị 4 giây. Nếu client chỉ dùng `Retry-After`, nó có thể bỏ qua chính sách nghỉ tối thiểu/circuit breaker riêng và đồng bộ nhiều client chính xác ở cùng mốc.

`max` là một cách kết hợp thận trọng; ứng dụng có thể thêm jitter **sau mốc `Retry-After`** để giảm đồng bộ, nếu deadline cho phép.

### Cần một thỏa hiệp giữa delay và deadline

```text
Deadline còn 2 giây
Retry-After yêu cầu 15 giây
=> Không chờ 15 giây trong thao tác tương tác.
=> Không retry sau 1 giây để "kịp deadline".
=> Dừng gửi attempt mới, trả tình trạng phù hợp.
```

Nếu ứng dụng có hàng đợi retry nền lâu dài, nó có thể **lên lịch một thao tác sau** với định danh bền vững và bảo đảm an toàn, nhưng đây không còn là một HTTP request tương tác đang chờ.

## 13. Jitter sau `Retry-After` có lợi khi nhiều client cùng mở khóa

Giả sử một máy chủ trả cùng header cho rất nhiều client:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
```

Nếu mọi client thức dậy đúng sau 30 giây, một **đợt tải đồng bộ mới** có thể xuất hiện.

Có thể dùng chính sách:

```text
minimumWait = 30 seconds
extraJitter = Uniform(0, 5 seconds)
actualWait = minimumWait + extraJitter
```

Tất cả attempts mới đều **không sớm hơn** 30 giây; đồng thời được phân tán đến các thời điểm khác nhau.

### Không phải lúc nào cũng cần cộng thêm

- Với `Retry-After` ngắn và lưu lượng nhỏ, thêm jitter có thể không đáng kể.
- API có thể yêu cầu request chính xác theo lịch điều phối hoặc batch.
- User-interactive endpoint có deadline ngắn không đủ chỗ cho extra jitter.
- Nếu nhiều service sử dụng queue/scheduler chung, một limiter trung tâm có thể phù hợp hơn mỗi client tự thêm jitter.

**Mục tiêu là giảm tải đỉnh**, không phải kéo dài response latency vô cớ.

## 14. `429` cần giảm tốc, không chỉ ngủ rồi lại bắn cùng tốc độ

Một lỗi thiết kế phổ biến:

```text
Gửi 100 request/giây
Nhận 429
Ngủ 5 giây
Tiếp tục gửi 100 request/giây
Nhận 429 lần nữa
```

`Retry-After` giúp xử lý **một lần bị từ chối**, nhưng không thay thế việc điều chỉnh tốc độ gửi **liên tục**.

### Kết hợp các cơ chế kiểm soát lưu lượng

| Cơ chế | Mục đích |
| --- | --- |
| **Client-side rate limiter** | Giữ tốc độ request trong quota công bố |
| **Concurrency limit** | Không mở quá nhiều request đồng thời |
| **Queue có bounded capacity** | Dàn trải công việc, không tích tụ vô hạn |
| **`Retry-After` handling** | Tạm đợi sau khi server chỉ dẫn |
| **Backoff/jitter** | Giảm đợt retry đồng bộ khi không có chỉ dẫn chi tiết |
| **Retry budget** | Ngăn request lỗi nhân thành lưu lượng quá lớn |
| **Circuit breaker** | Chặn nhiều request tới service đang lỗi kéo dài |
| **Quota-aware scheduler** | Phân bổ request giữa user/job theo hạn mức |

### Phạm vi rate limit phải đọc từ hợp đồng

Một `429` có thể chỉ ảnh hưởng **một API key**, không nhất thiết chặn cả ứng dụng. Ngược lại, nếu quota áp dụng toàn tài khoản, chỉ giảm tốc trên **một endpoint** có thể không đủ.

Không suy phạm vi từ riêng status code. Khi nhiều request chia sẻ một quota, các worker nên chia sẻ trạng thái rate-limit hoặc scheduler phù hợp để tránh từng worker tự nghĩ “mình còn quota”.

## 15. `503` cần xét trạng thái dịch vụ, không chỉ rate limit

Với overload hoặc maintenance:

- Giảm concurrency/throughput của client có thể quan trọng hơn sleep riêng lẻ.
- Retry storm khiến service khó hồi phục.
- Backoff có jitter giảm đồng bộ.
- `Retry-After` có thể chỉ ra cửa sổ bảo trì hoặc ước lượng quá tải.
- Circuit breaker và load shedding có thể bảo vệ dependency.
- Ứng dụng cần fallback hoặc graceful degradation nếu có.

### `503` chưa chắc được sửa bằng retry

Một backend có thể liên tục `503` do cấu hình hỏng hoặc dependency ngừng hoạt động kéo dài. Nếu thử lại vô hạn, kết quả chỉ là tăng tài nguyên tiêu thụ.

Ví dụ:

```text
Attempt 1 -> 503
Backoff 200 ms
Attempt 2 -> 503
Backoff 400 ms
Attempt 3 -> 503
Dừng vì maxAttempts = 3
```

**Thời điểm dừng** không chứng minh backend đã hồi phục hoặc vĩnh viễn thất bại. Nó chỉ nói client đã đạt giới hạn đã chọn.

## 16. `Retry-After` không thay thế tính lũy đẳng

HTTP xác định một số method là **idempotent**: nhiều yêu cầu giống hệt có hiệu ứng dự định tương đương một yêu cầu. Các method như `POST` và `PATCH` không có bảo đảm mặc định.

| Method | Safe? | Idempotent theo ngữ nghĩa HTTP? | Khi gặp `429`/`503` |
| --- | --- | --- | --- |
| `GET` | Có | Có | Thường có thể retry có giới hạn sau khi đợi |
| `HEAD` | Có | Có | Tương tự GET |
| `OPTIONS` | Có | Có | Có thể retry khi cần và được phép |
| `TRACE` | Có theo ngữ nghĩa | Có | Thường bị vô hiệu vì lý do bảo mật |
| `PUT` | Không | Có | Cùng target/body/precondition; kiểm tra side effects và cạnh tranh |
| `DELETE` | Không | Có | Có thể retry theo hợp đồng; status lần sau có thể khác |
| `POST` | Không | Không mặc định | Cần idempotency ứng dụng hoặc bằng chứng chưa áp dụng |
| `PATCH` | Không | Không mặc định | Phụ thuộc patch và hợp đồng |

### Ví dụ GET

```http
GET /lessons/42 HTTP/1.1
Host: api.example.test
```

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 2
```

Nếu còn deadline và budget, client có thể chờ đủ rồi thử lại. GET đúng ngữ nghĩa không yêu cầu thêm tác dụng ghi chỉ vì lặp.

### Ví dụ POST có tác dụng phụ

```http
POST /payments HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"amount":100000,"currency":"VND"}
```

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 10
```

**Không kết luận “đợi 10 giây rồi gửi POST mới là an toàn”.** Nếu request đã đến xử lý trước lỗi, payment có thể đã xảy ra, đặc biệt qua proxy/gateway hoặc lỗi sau commit.

### Điều kiện để retry POST an toàn hơn

- API công bố hỗ trợ `Idempotency-Key` hoặc operation reference.
- Key gắn một **ý định nghiệp vụ**, giữ nguyên qua các attempt.
- Payload/fingerprint và scope giữ ổn định.
- Server có atomic dedup và kết quả đủ để replay/đối soát.
- Chưa hết TTL của key hoặc có cơ chế đối soát khi hết hạn.
- Lỗi/retry được hợp đồng cho phép.
- Có deadline, max attempts, backoff/jitter và tôn trọng `Retry-After`.

Không thể đạt những bảo đảm đó **chỉ** bằng một header `Retry-After` từ server.

## 17. Kết quả chưa xác định sau timeout/`503`

Một client có thể nhận `503` trong khi request đã được gửi qua gateway và server có thể đã xử lý một phần hoặc hoàn tất.

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant S as Order API
    participant D as Database
    C->>G: POST /orders, key K
    G->>S: Chuyển request
    S->>D: Tạo order 101
    D-->>S: COMMIT
    Note over G: Không nhận response upstream đúng hạn
    G-->>C: 503 hoặc 504 theo hành vi của gateway
    Note over C: Outcome chưa xác định
    C->>G: Tra cứu trạng thái K hoặc retry đúng key theo contract
    G->>S: Đối chiếu K
    S-->>C: Kết quả order 101, không tạo order mới
```

Đây là minh họa kiến trúc; mã `503` hay `504` phụ thuộc lý do thực tế và cách gateway áp dụng status. **`504 Gateway Timeout` thường mô tả timeout từ upstream rõ hơn; không nên tùy tiện thay mọi timeout bằng `503`.**

### Unknown outcome khác lỗi 429 trước khi xử lý

Một bộ rate limiter được thiết kế để kiểm tra hạn mức **trước khi gọi handler** có thể biết request bị từ chối trước tác dụng. Tuy nhiên, một client ngoài hệ thống không nên tự coi mọi `429` là bằng chứng chắc chắn không có tác dụng nếu contract và kiến trúc không bảo đảm.

Đối với các giao dịch quan trọng, **bằng chứng xử lý** đến từ idempotency record, operation status, transaction reference hoặc nguồn nghiệp vụ tin cậy.

## 18. `Retry-After` cùng `202 Accepted` và redirect: tránh trộn khái niệm

Bài tập trung vào `429` và `503`, nhưng cùng tên header có thể xuất hiện ở các bối cảnh khác.

### `202 Accepted` với job bất đồng bộ

```http
HTTP/1.1 202 Accepted
Location: /jobs/99
Content-Type: application/json

{"jobId":"99","status":"PENDING"}
```

`202` nghĩa request đã được nhận để xử lý, **không khẳng định tác vụ nền đã hoàn tất**. Nếu server có hợp đồng polling, client dùng `GET /jobs/99` thay vì gửi lại `POST /jobs` để “lấy kết quả”.

Một số API có thể công bố khoảng polling thông qua metadata riêng hoặc `Retry-After` theo cách được hợp đồng hóa. Không tự coi `202` là `503` và áp cùng retry loop.

### Redirect

```http
HTTP/1.1 302 Found
Location: /new-location
Retry-After: 5
```

Trong redirect, `Retry-After` có thể biểu thị **độ trễ tối thiểu trước khi đi theo chuyển hướng**, không phải “thử lại `/old-location` sau 5 giây”. Cần xét method rewriting/body và status redirect theo HTTP.

### Cache validation

`304 Not Modified` là tín hiệu cho conditional GET/cache validation, **không phải lỗi cần `Retry-After`**. Không đưa `304` vào danh sách retry error chung.

## 19. Deadline tổng có thể khiến client không dùng `Retry-After` để retry

Giả sử policy:

```text
maxAttempts = 3          # bao gồm lần gửi đầu
perAttemptTimeout = 2s
overallDeadline = 8s
baseBackoff = 200ms
maxBackoff = 2s
```

Timeline:

```text
t=0.00   GET attempt 1 bắt đầu
t=2.00   Attempt 1 timeout
t=2.35   Hết jitter backoff 350 ms
t=2.35   GET attempt 2 bắt đầu
t=3.10   Server trả 429 Retry-After: 10
t=8.00   Deadline tổng sẽ hết
t=13.10  Mới đủ thời gian chờ 10 giây nếu tiếp tục
```

**Quyết định đúng:** không tạo attempt thứ ba trong thao tác hiện tại vì thời gian chờ vượt deadline.

### Không reset deadline giữa các attempt

Sai:

```text
Attempt 1 được 8 giây
Attempt 2 lại được 8 giây
Attempt 3 lại được 8 giây
=> Đây không phải deadline tổng 8 giây.
```

Đúng: bắt đầu một ý định với **một mốc deadline** và tính toàn bộ thời gian request, backoff, jitter, `Retry-After` và các bước liên quan.

### Đơn vị trong client

| Giá trị | Ví dụ | Chú ý |
| --- | --- | --- |
| Server delay-seconds | `Retry-After: 10` | 10 giây |
| Backoff local | 350 ms | Mili-giây |
| Per-attempt timeout | 2 s | Có thể là `Duration` |
| Remaining deadline | 4.9 s | Phải cập nhật sau mỗi chờ |
| Idempotency TTL | 24 h | Không phải retry deadline |

Không để một phép so sánh giữa giây và mili-giây gây retry quá sớm hoặc ngủ gấp nghìn lần.

## 20. Khi có nhiều tầng retry

Một ứng dụng có thể đi qua:

```text
Client SDK -> API Gateway -> Service -> Downstream
```

Nếu mỗi tầng cho tối đa 3 attempts và không điều phối, một logical operation có thể tạo **đến 27 lần gọi** tới tầng sâu nhất trong kịch bản tất cả tầng sử dụng hết attempts.

### `Retry-After` có thể bị xử lý tại nhiều tầng

- Gateway có thể tự giữ request hoặc trả `429`.
- Origin có thể trả `503` cho gateway.
- SDK có thể xử lý response cuối.
- Một số tầng có thể áp delay khác, hoặc tự retry trước khi client nhìn thấy response.

Cần xác định:

1. Ai sở hữu quyết định retry?
2. Scope của rate limit ở tầng nào?
3. Deadline và retry budget được truyền thế nào?
4. Header `Retry-After` từ upstream có được chuyển tiếp, thay đổi hoặc tiêu thụ đúng không?
5. Tầng nào bảo đảm idempotency cho thao tác ghi?
6. Làm sao đo **tổng upstream attempts**, không chỉ số requests client thấy?

Một client chờ đúng 10 giây nhưng gateway đã tự retry 5 lần trong khi backend quá tải vẫn có thể gây khuếch đại tải.

## 21. Bảo vệ với rate limit và retry budget ở client

`429` thường xuất hiện khi client gửi nhiều request hơn quota. Vì vậy đợi sau từng response chưa đủ; client nên có **bộ điều phối tốc độ**.

### Một chính sách đơn giản

```text
for each account:
    maximum concurrency = 5
    local rate limiter = 20 requests/second
    retry budget = 10 retries per 100 initial requests
    maxAttempts per logical operation = 3
```

Con số chỉ để minh họa. API thật có thể dùng quota khác hoặc hạn mức thay đổi động.

### Tại sao cần retry budget?

`maxAttempts=3` giới hạn **một** operation. Nhưng nếu 10.000 operations đồng thời nhận `503`, tổng retry có thể lên tới 20.000 requests mới.

Retry budget giới hạn **lượng retry cấp service**, giúp giảm tải khi backend lỗi trên diện rộng. Khi budget cạn, dừng retries không thiết yếu, dù mỗi operation riêng còn lượt.

### Circuit breaker và load shedding

Khi nhiều lỗi `503` xảy ra, circuit breaker có thể mở để tạm chặn lời gọi; không dùng `Retry-After` như lý do để **vượt qua breaker đang mở**.

Nếu có queue công việc, cần giới hạn kích thước và tốc độ xử lý. Không giữ mọi job trong bộ nhớ vô hạn chỉ để chờ một `Retry-After` rất dài.

## 22. Hợp đồng server tốt khi trả `429`

Một response `429` rõ ràng có thể gồm:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 12
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Too Many Requests",
  "status": 429,
  "code": "RATE_LIMITED",
  "detail": "Hạn mức truy vấn tài khoản đã đạt.",
  "retryable": true
}
```

Ở đây:

- `Retry-After: 12` là hướng dẫn chờ 12 giây.
- `Content-Type: application/problem+json` mô tả body lỗi.
- `Cache-Control: no-store` là một lựa chọn bảo vệ dữ liệu/hạn mức cá nhân.
- `code` và `retryable` là **trường mở rộng của ứng dụng**, không phải trường bắt buộc của HTTP/Problem Details.

### Nên diễn giải thêm gì?

Nếu phù hợp với hợp đồng và không làm lộ thông tin nhạy cảm:

- Scope áp dụng: tenant/account/resource.
- Đơn vị quota hoặc hạn mức tổng.
- Cách tránh tạo request trùng.
- Trang tài liệu về rate limit.
- Nếu có nhiều loại quota, loại nào vừa bị chạm.
- Cơ chế backoff/retry được cho phép.

**Không bắt buộc công bố ngưỡng nội bộ nếu gây rủi ro lạm dụng.** Quan trọng là client có đủ thông tin để cư xử đúng.

### Đặt `Retry-After` nhất quán với limiter

Một limiter dựa trên token bucket có thể ước lượng thời gian tới khi có token mới. Nếu server nói “đợi 1 giây” nhưng quota thực tế còn khóa 60 giây, client sẽ lặp `429` dù làm đúng hướng dẫn. Hãy tính thời gian từ **chính state limit đang áp dụng** và cân nhắc concurrency.

## 23. Hợp đồng server tốt khi trả `503`

Một response `503` có thể:

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 60
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Service Unavailable",
  "status": 503,
  "detail": "Dịch vụ đang trong khoảng bảo trì dự kiến."
}
```

`Retry-After: 60` phản ánh **ước lượng 60 giây**, không hứa server sẽ hoạt động tại giây thứ 60.

### Tránh trả thời gian chờ không có căn cứ

Một service có thể biết chính xác cửa sổ bảo trì đã lên lịch. Nhưng sự cố dependency bất ngờ có thể chưa có thời điểm hồi phục. Trong trường hợp đó:

- Có thể bỏ `Retry-After` nếu không có dự đoán hữu ích.
- Nêu thông tin lỗi phù hợp, không lộ stack trace.
- Để client áp bounded backoff + jitter.
- Đảm bảo load balancing/health check phù hợp nếu chỉ một instance lỗi.
- Không sử dụng `503` để che lỗi validation do client gây ra.

### Không trả success body với status `503`

Nếu status là `503`, response phải phản ánh **dịch vụ chưa thể đáp ứng** theo ngữ nghĩa. Trộn một body khẳng định giao dịch đã commit thành công với status `503` mà không có contract rõ sẽ gây bối rối, đặc biệt với client tự retry.

Nếu một thao tác nghiệp vụ đã hoàn tất nhưng hệ thống chỉ gặp lỗi khi trả kết quả, cần cơ chế kết quả bền vững/đối soát thay vì phụ thuộc vào suy luận từ status.

## 24. Java server: trả `429`/`503` có `Retry-After`

Ví dụ dùng `com.sun.net.httpserver.HttpServer` trong module JDK `jdk.httpserver` để mô phỏng một server trả hai trạng thái. Đây là **server học tập** cho `GET`, không có rate limiter/maintenance scheduler thực.

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;

import java.io.IOException;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;

public class RetryAfterDemoServer {
    private static void respond(
            HttpExchange exchange, int status,
            String retryAfter, String body) throws IOException {

        byte[] bytes = body.getBytes(StandardCharsets.UTF_8);

        exchange.getResponseHeaders().set(
            "Content-Type", "application/problem+json");
        exchange.getResponseHeaders().set(
            "Cache-Control", "no-store");
        exchange.getResponseHeaders().set(
            "Retry-After", retryAfter);

        exchange.sendResponseHeaders(status, bytes.length);
        try (var out = exchange.getResponseBody()) {
            out.write(bytes);
        }
    }

    public static void main(String[] args) throws IOException {
        HttpServer server = HttpServer.create(
            new InetSocketAddress("127.0.0.1", 8080), 0);

        server.createContext("/rate-limited", exchange -> {
            if (!"GET".equals(exchange.getRequestMethod())) {
                respond(exchange, 405, "0",
                    "{\"title\":\"Method Not Allowed\",\"status\":405}");
                return;
            }
            respond(exchange, 429, "5",
                "{\"title\":\"Too Many Requests\",\"status\":429}");
        });

        server.createContext("/overloaded", exchange -> {
            if (!"GET".equals(exchange.getRequestMethod())) {
                respond(exchange, 405, "0",
                    "{\"title\":\"Method Not Allowed\",\"status\":405}");
                return;
            }
            respond(exchange, 503, "10",
                "{\"title\":\"Service Unavailable\",\"status\":503}");
        });

        server.start();
        System.out.println("Server test on http://127.0.0.1:8080");
    }
}
```

### Giới hạn của server minh họa

- Nó **luôn** trả `429` hoặc `503`, không triển khai quota hay tự phục hồi.
- Không dùng làm server production; không có TLS, authentication, rate limit thật, logging, graceful shutdown hay giám sát.
- Các response `405` minh họa trên chỉ nên trả phương thức/metadata theo thiết kế thực (ví dụ `Allow` khi cần); code cố ý tối giản cho hai endpoint GET.
- `Retry-After` ở đây không phản ánh token bucket hoặc lịch bảo trì thật.
- Không dùng server này để đánh giá throughput hoặc bảo mật.

Lệnh chạy có thể cần thêm module `jdk.httpserver` tùy cách cấu hình môi trường Java. Khi thử qua `curl`, dùng chính hai path đã khai báo; không giả định nó có endpoint đặt hàng/thanh toán.

## 25. Java client: parse `Retry-After` rồi retry GET có giới hạn

Đoạn mã sau minh họa Java 11+. Nó chỉ tự retry **`GET`** khi nhận `429`, `503` hoặc `HttpTimeoutException`. Các lỗi `IOException` khác được đưa về caller để phân loại, không tự động retry vô điều kiện.

Chính sách:

- `MAX_ATTEMPTS = 3` (bao gồm lần gửi đầu).
- `TOTAL_DEADLINE = 8 giây`.
- `PER_ATTEMPT_TIMEOUT = 2 giây`, nhưng không vượt thời gian còn lại.
- Exponential backoff với **full jitter**.
- Parse `Retry-After` dạng giây và RFC 1123 HTTP-date.
- Dừng khi không đủ thời gian chờ, hết attempt hoặc bị interrupt.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;
import java.time.Instant;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.util.concurrent.ThreadLocalRandom;

public class RetryAfterGetClient {
    private static final int MAX_ATTEMPTS = 3;
    private static final long DEADLINE_NS =
        Duration.ofSeconds(8).toNanos();
    private static final long ATTEMPT_NS =
        Duration.ofSeconds(2).toNanos();
    private static final long SAFETY_NS =
        Duration.ofMillis(100).toNanos();

    private static long remainingNs(long started) {
        return DEADLINE_NS - (System.nanoTime() - started);
    }

    // retryNumber=1 -> max jitter 200ms, retryNumber=2 -> 400ms.
    private static long jitterMs(int retryNumber) {
        long cap = 200L;
        for (int i = 1; i < retryNumber; i++) {
            cap = Math.min(2_000L, cap * 2L);
        }
        return ThreadLocalRandom.current().nextLong(cap + 1L);
    }

    // -1 => header thiếu/không parse được.
    // Long.MAX_VALUE => thời gian quá lớn; đừng retry sớm.
    private static long retryAfterMs(HttpResponse<?> response) {
        String raw = response.headers()
            .firstValue("Retry-After").orElse("").trim();

        if (raw.isEmpty()) return -1L;

        if (raw.matches("[0-9]+")) {
            try {
                return Math.multiplyExact(
                    Long.parseLong(raw), 1_000L);
            } catch (NumberFormatException | ArithmeticException ex) {
                return Long.MAX_VALUE;
            }
        }

        try {
            Instant target = ZonedDateTime.parse(
                raw, DateTimeFormatter.RFC_1123_DATE_TIME)
                .toInstant();

            return Math.max(0L,
                Duration.between(Instant.now(), target).toMillis());
        } catch (DateTimeParseException ex) {
            return -1L;
        } catch (ArithmeticException ex) {
            return Long.MAX_VALUE;
        }
    }

    public static HttpResponse<String> execute(
            HttpClient client, URI uri)
            throws IOException, InterruptedException {

        long started = System.nanoTime();
        HttpTimeoutException lastTimeout = null;
        HttpResponse<String> lastResponse = null;

        for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
            if (Thread.currentThread().isInterrupted()) {
                throw new InterruptedException("Cancelled");
            }

            long available = remainingNs(started);
            if (available <= SAFETY_NS) {
                throw new IOException("Overall deadline exceeded",
                    lastTimeout);
            }

            HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofNanos(
                    Math.min(ATTEMPT_NS, available)))
                .header("Accept", "application/json")
                .GET()
                .build();

            try {
                HttpResponse<String> response = client.send(
                    request, HttpResponse.BodyHandlers.ofString());

                lastTimeout = null;
                lastResponse = response;

                int status = response.statusCode();
                if (status != 429 && status != 503) {
                    return response; // Thành công hoặc status terminal.
                }
            } catch (HttpTimeoutException ex) {
                lastTimeout = ex;
                lastResponse = null;
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                throw ex;
            }

            if (attempt == MAX_ATTEMPTS) {
                break;
            }

            long localWaitMs = jitterMs(attempt);
            long waitMs = localWaitMs;

            if (lastResponse != null) {
                long suggested = retryAfterMs(lastResponse);
                if (suggested >= 0L) {
                    waitMs = Math.max(localWaitMs, suggested);
                }
            }

            long remaining = remainingNs(started);
            if (remaining <= SAFETY_NS) {
                break;
            }

            // So sánh bằng chia, tránh chuyển wait rất lớn
            // sang nanoseconds làm overflow.
            long allowableMs =
                (remaining - SAFETY_NS) / 1_000_000L;

            if (waitMs > allowableMs) {
                break; // Tôn trọng Retry-After và deadline.
            }

            Thread.sleep(waitMs);
        }

        if (lastResponse != null) {
            return lastResponse; // 429/503 cuối, caller quyết định.
        }

        throw new IOException(
            "GET stopped: timeout, deadline or attempts exhausted",
            lastTimeout);
    }

    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .build();

        HttpResponse<String> result = execute(
            client, URI.create(
                "http://127.0.0.1:8080/rate-limited"));

        System.out.println("HTTP: " + result.statusCode());
        System.out.println("Body: " + result.body());
    }
}
```

### Đọc kỹ ví dụ

1. `attempt=1` là lần đầu, sau đó `jitterMs(1)` tính delay cho retry thứ nhất.
2. Nếu `Retry-After: 5` nhưng jitter là 0–200 ms, `waitMs` trở thành 5000 ms.
3. Nếu còn 3 giây trong deadline, code **không chờ 5 giây rồi retry** mà dừng.
4. Nếu server không gửi `Retry-After`, chỉ dùng local backoff/jitter.
5. Nếu `Retry-After` có số khổng lồ, code xử lý như delay cực lớn, không overflow.
6. Khi response là `400`, `401`, `404`, `409`… code **không retry** và trả response để caller quyết định.
7. Với `HttpTimeoutException` trên GET, code có thể thử lại nếu còn ngân sách; nó **không áp chính sách đó cho POST**.
8. Khi caller interrupt, không bắt đầu attempt mới.

### Giới hạn cần lưu ý

- Ví dụ chỉ xét `429`, `503` và timeout của GET; production có thể cần phân loại `408`, `502`, `504` hoặc những lỗi mạng khác theo contract.
- `DateTimeFormatter.RFC_1123_DATE_TIME` không bao phủ mọi biến thể HTTP-date cũ; cần bổ sung parser nếu hệ thống yêu cầu khả năng tương thích đó.
- Với `Retry-After` HTTP-date, code tính từ `Instant.now()` tại thời điểm xử lý, chưa hiệu chỉnh clock skew hay response age.
- `HttpRequest.timeout` có ngữ nghĩa của Java `HttpClient`, không phải cam kết hard real-time tuyệt đối cho mọi bước DNS/TLS/stream.
- `Thread.sleep` chặn thread; ứng dụng nhiều request nên dùng timer async có khả năng cancel.
- Code không triển khai **retry budget toàn hệ thống**, circuit breaker, rate limiter, auth, parsing Problem Details và schema business.
- Nếu nhiều proxy/SDK tự retry ngầm, số request upstream có thể vượt số attempts mà code đếm.
- Body response được đọc thành String; với response lớn/streaming, cần thiết kế tiêu thụ response và timeout phù hợp.
- Đây là bài tập để học nguyên tắc; **không sao chép vòng lặp này sang endpoint thanh toán hoặc tạo đơn chưa có dedup**.

## 26. Java: kiểm thử parser mà không phải đợi thực

Một bài test đơn vị có thể tách hàm đọc header ra khỏi `HttpResponse<?>`, truyền vào chuỗi header và thời điểm giả lập:

```java
// Mô hình test, không phải thư viện có sẵn:
assert parseRetryAfter("5", fakeNow) == 5_000ms;
assert parseRetryAfter("0", fakeNow) == 0ms;
assert parseRetryAfter("-1", fakeNow) == INVALID;
assert parseRetryAfter("0.5", fakeNow) == INVALID;
assert parseRetryAfter("Tue, 01 Jan 2030 00:00:00 GMT",
                       fakeNowFiveSecondsEarlier) ~= 5_000ms;
```

Trong code thật, nên dùng một abstraction:

```text
RetryAfterParser
    input: raw header, wall clock
    output:
      - ABSENT
      - VALID(delay)
      - INVALID
      - TOO_LARGE
```

Tách như vậy giúp kiểm thử:

- Header rỗng.
- Header có số giây cực lớn.
- HTTP-date trong tương lai/quá khứ.
- Đồng hồ client bị lệch.
- Response có nhiều header xung đột.
- Jitter local nhỏ hơn server delay.
- Deadline không đủ để thực hiện wait.
- Caller hủy khi đang chờ.

**Đừng dùng `Thread.sleep(10000)` trong mọi unit test** chỉ để xem retry có chờ 10 giây; fake clock, fake scheduler và fake random giúp bài test nhanh, xác định, không flaky.

## 27. Thực hành với `curl`

Giả sử bạn đã chạy server test của mục 24 trên `127.0.0.1:8080`.

### 27.1. Đọc response `429`

```bash
curl -i http://127.0.0.1:8080/rate-limited
```

Dự kiến nhìn thấy:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 5
Content-Type: application/problem+json
Cache-Control: no-store

{"title":"Too Many Requests","status":429}
```

Tùy HTTP server, response còn có header khác như `Date`, `Content-length` hoặc thay đổi thứ tự; đừng assert nguyên văn thứ tự header.

### 27.2. Đọc response `503`

```bash
curl -i http://127.0.0.1:8080/overloaded
```

Dự kiến status `503` và `Retry-After: 10`.

### 27.3. Quan sát retry của curl

```bash
curl -v \
  --retry 2 \
  --connect-timeout 2 \
  --max-time 3 \
  http://127.0.0.1:8080/rate-limited
```

`--retry 2` cho phép tối đa **hai lần retry** ngoài lần đầu khi curl xem lỗi có thể retry; hành vi cụ thể với `429` và `Retry-After` cần xác nhận theo phiên bản curl đang dùng.

**Cẩn trọng:** `--max-time 3` thường giới hạn **một transfer**, không phải hard overall deadline cho cả chuỗi retries. Nếu server trả `Retry-After: 5`, tool có thể chờ quá 3 giây giữa các lần thử tùy semantics và phiên bản.

### 27.4. Điều chỉnh retry window

```bash
curl -v \
  --retry 2 \
  --retry-max-time 8 \
  --connect-timeout 2 \
  --max-time 3 \
  http://127.0.0.1:8080/rate-limited
```

`--retry-max-time` của curl ảnh hưởng cửa sổ quyết định thử lại, nhưng **không nhất thiết hủy ngay một transfer đang chạy** khi đã vượt mốc. Đừng coi nó mặc nhiên là một hard deadline của toàn ứng dụng.

### 27.5. Đặt delay cố định

```bash
curl -v \
  --retry 2 \
  --retry-delay 1 \
  http://127.0.0.1:8080/overloaded
```

Lệnh minh họa một tùy chọn điều khiển khoảng chờ. **Không suy rằng `--retry-delay 1` tự triển khai jitter hoặc luôn có độ ưu tiên cao hơn `Retry-After`**; hãy kiểm tra hành vi của bản curl đang sử dụng và quan sát timestamps.

### 27.6. Không thử trên endpoint thanh toán thật

```bash
curl -i \
  -H 'Content-Type: application/json' \
  --data '{"amount":100000,"currency":"VND"}' \
  http://localhost:8080/payments
```

Đây chỉ là ví dụ hình thức request. Không bật `--retry-all-errors` cho một `POST` có tác dụng phụ khi API chưa hỗ trợ idempotency; timeout/`503` có thể xuất hiện sau khi server đã xử lý.

Chỉ sử dụng **API mock và dữ liệu kiểm thử** khi tạo lỗi `429`/`503` bằng fault injection.

## 28. Ví dụ kịch bản tích hợp: giới hạn quota và phục hồi

Một client cần gọi `GET /reports/summary` 4 lần trong ngắn hạn; server áp quota theo account.

### Request 1

```http
GET /reports/summary HTTP/1.1
Host: api.example.test
Authorization: Bearer <redacted>
```

Response:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 3
Content-Type: application/problem+json

{"title":"Too Many Requests","status":429}
```

Client có `maxAttempts=3` và deadline tổng 10 giây.

### Quyết định sau response 1

- GET là safe/idempotent theo HTTP nếu server tuân ngữ nghĩa.
- Request body không có vấn đề replay.
- Retry budget còn.
- Server đề nghị đợi 3 giây.
- Backoff local chọn 180 ms.
- Chọn `wait=max(3000,180)=3000ms`.
- Còn đủ deadline nên đợi 3 giây.

### Request 2

Sau 3 giây, server vẫn trả:

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 8
```

Client đã mất thêm thời gian xử lý và chỉ còn khoảng 6 giây.

### Quyết định

Không khởi động request 3 sau 1 giây cho “kịp số lượt”. `Retry-After: 8` vượt deadline còn lại. Client **dừng** và trả tình trạng tạm lỗi cho caller, có thể kèm retry metadata nội bộ nhưng không hứa một request nền sẽ tự chạy nếu chưa có scheduler thực sự.

### Bài học từ kịch bản

`429` và `503` có ý nghĩa khác nhau, nhưng đều có thể khiến client dừng retry vì deadline. **Không bắt buộc dùng hết `maxAttempts`** khi một điều kiện dừng khác xuất hiện.

## 29. Trường hợp POST đã được server chống trùng

Một API tạo đơn có thể công bố hỗ trợ idempotency.

Lần đầu:

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: order-op-1001

{"sku":"BOOK-42","quantity":1}
```

Server trả:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 5
Content-Type: application/problem+json

{"title":"Too Many Requests","status":429}
```

Nếu **hợp đồng endpoint nói rõ** request bị hạn chế trước xử lý hoặc bảo đảm chống lặp cho cùng key/payload, client có thể cân nhắc retry sau tối thiểu 5 giây, trong budget.

### Giữ cùng một ý định

```text
Attempt 1:
    key = order-op-1001
    payload = {"sku":"BOOK-42","quantity":1}

Attempt 2, nếu được phép:
    key = order-op-1001      # Giữ nguyên
    payload = như ban đầu     # Giữ nguyên ý định
```

Không tạo `order-op-1002` chỉ vì attempt đầu nhận `429` hoặc `503`. Nếu key mới, server có thể coi đó là thao tác khác.

### Đừng bỏ qua fingerprint, scope và TTL

API phải xác định:

- Key được lưu trong bao lâu.
- Có yêu cầu fingerprint payload không.
- Mismatch key/payload trả lỗi nào.
- Khi operation đầu còn xử lý, duplicate được xử lý thế nào.
- Nếu request đã commit nhưng response lỗi, client tra cứu kết quả ở đâu.
- Key có áp dụng theo user/tenant/merchant không.

`Retry-After` **chỉ chi phối lịch gửi lại**; các cơ chế trên mới bảo vệ tác dụng nghiệp vụ.

## 30. Ma trận kiểm thử 36 tình huống

| Ca | Input/tình huống | Điều cần xác minh |
| --- | --- | --- |
| T1 | `429 Retry-After: 5` | Parse thành 5000 ms |
| T2 | `503 Retry-After: 2` | Parse thành 2000 ms |
| T3 | `429 Retry-After: 0` | Không có minimum wait thêm từ header; vẫn áp policy |
| T4 | `429 Retry-After: 0.5` | Không parse thành 0.5 giây; coi sai cú pháp |
| T5 | `503 Retry-After: -5` | Không dùng delay âm |
| T6 | `503 Retry-After: soon` | Fallback chính sách local |
| T7 | `429` không có `Retry-After` | Backoff+jitter trong budget |
| T8 | `503` không có `Retry-After` | Không mặc định retry ngay |
| T9 | HTTP-date trong tương lai 5 giây | Tính delay từ mốc ngày đúng |
| T10 | HTTP-date trong quá khứ | Delay theo header 0, vẫn xét local backoff |
| T11 | Client clock lệch 2 phút | Chính sách xử lý lệch đồng hồ/Date rõ |
| T12 | Header có delay cực lớn | Không overflow hoặc retry sớm do overflow |
| T13 | Header có nhiều giá trị xung đột | Không chọn bừa; policy phòng thủ |
| T14 | `429` từ quota per-account | Không làm lẫn quota của tenant khác |
| T15 | `429` từ gateway | Client biết scope/contract đúng nếu API cung cấp |
| T16 | `503` do maintenance | Chờ theo `Retry-After` nếu retry an toàn |
| T17 | `503` do dependency lỗi kéo dài | Dừng theo max attempts/deadline |
| T18 | Full jitter 200 ms, `Retry-After: 5` | Không retry trước 5 giây |
| T19 | Nhiều client cùng `Retry-After: 30` | Extra jitter sau mốc giúp phân tán |
| T20 | `Retry-After` vượt deadline | Không gửi attempt mới |
| T21 | `maxAttempts=1` | Không retry dù có header |
| T22 | Hết retry budget service | Dừng, không tạo retry storm |
| T23 | Circuit breaker Open | Không vượt breaker |
| T24 | Caller hủy khi đang chờ | Hủy timer, không gửi attempt tiếp |
| T25 | GET trả `503` rồi `200` | Dừng ngay khi thành công |
| T26 | GET trả `400` với `Retry-After` bất thường | Không retry lỗi terminal chỉ vì header |
| T27 | GET trả `401` do credential sai | Xử lý auth theo contract, không lặp mãi |
| T28 | PUT có `If-Match` cũ, retry gặp `412` | Đọc lại/đối soát, không retry y nguyên |
| T29 | POST payment không idempotency, `503` | Không retry mù |
| T30 | POST có key và hợp đồng dedup | Giữ cùng key/payload/scope |
| T31 | POST key đã hết TTL | Đối soát, không giả định chống trùng mãi |
| T32 | Body stream không replayable | Dừng hoặc dùng resume protocol |
| T33 | Gateway và SDK đều retry | Kiểm đếm amplification ở origin |
| T34 | Response `202 Accepted` | Theo dõi job, không retry submit |
| T35 | `304 Not Modified` | Cache validation, không coi là lỗi retry |
| T36 | `Retry-After` trong redirect | Xử lý theo quy tắc chuyển hướng, không retry origin cũ mù |

### Kiểm thử fault injection

Trong môi trường test, có thể:

1. Trả `429` từ rate limiter trước handler.
2. Trả `503` do overload sau khi một dependency đã được gọi.
3. Làm mất response sau commit một `POST` có key.
4. Để nhiều request đồng thời nhận cùng `Retry-After`.
5. Cố ý cho HTTP-date lệch về tương lai/quá khứ.
6. Gửi header chứa số rất lớn hoặc sai cú pháp.
7. Thay đổi deadline/cancellation ngay khi timer sắp kết thúc.
8. Cho server hồi phục sau một khoảng không đúng bằng giá trị ước tính.
9. Ghi nhận request count ở client, gateway, origin.
10. Đếm **business effects**, không chỉ HTTP attempts, khi thử retry của thao tác ghi.

**Không thử nghiệm thanh toán thật hoặc cố ý tạo duplicate trên production.**

## 31. Tự kiểm tra kiến thức

**Câu 1.** `429` và `503` khác nhau chủ yếu ở ý nghĩa nào?

**Câu 2.** `Retry-After: 7` nghĩa là 7 giây hay 7 mili-giây?

**Câu 3.** `Retry-After: 0.5` có phải delay-seconds hợp lệ không?

**Câu 4.** `Retry-After: Tue, 01 Jan 2030 00:00:00 GMT` biểu diễn điều gì?

**Câu 5.** Server có bắt buộc gửi `Retry-After` với mọi `429` hay `503` không?

**Câu 6.** Không có header này, GET nhận `503` nên retry ngay hay có backoff?

**Câu 7.** Full jitter chọn 250 ms, header là `Retry-After: 5`. Một chính sách thận trọng chờ tối thiểu bao lâu?

**Câu 8.** Nếu deadline chỉ còn 2 giây nhưng `Retry-After` là 30 giây, có nên chờ 30 giây bên trong request tương tác không?

**Câu 9.** Tại sao `Retry-After` không làm `POST /payments` tự an toàn khi retry?

**Câu 10.** Tại sao không nên sinh key mới cho mỗi retry của cùng một ý định đặt hàng?

**Câu 11.** Header ngày quá khứ nên được xử lý thế nào?

**Câu 12.** Khi nhiều client đều được thông báo chờ đúng 30 giây, jitter có thể dùng thế nào mà vẫn tôn trọng server?

**Câu 13.** `429` có luôn được giới hạn theo IP không?

**Câu 14.** `503` có bảo đảm rằng server không xử lý request trước đó không?

**Câu 15.** Vì sao một client nên đo cả per-attempt timeout lẫn overall deadline?

**Câu 16.** Tại sao việc có `Retry-After` hợp lệ vẫn không buộc client phải dùng hết số retry?

**Câu 17.** `Date` và `Age` có thể giúp điều tra vấn đề gì của một HTTP-date?

**Câu 18.** Khi status là `202 Accepted`, client có nên retry nguyên `POST` để chờ job hoàn tất không?

**Câu 19.** Ba tầng mỗi tầng retry tối đa 3 attempts có thể tạo tối đa bao nhiêu request tới dependency sâu nhất trong worst-case mô hình nhân?

**Câu 20.** Nêu ít nhất sáu điều kiện dừng retry, dù server trả `429` hoặc `503`.

### Gợi ý trả lời

1. `429` liên quan client/user gửi quá nhiều request theo giới hạn; `503` liên quan dịch vụ chưa thể phục vụ do tình trạng tạm thời như overload/bảo trì.
2. **7 giây**, tức 7000 ms.
3. Không, delay-seconds là số nguyên thập phân không âm.
4. Một **thời điểm tuyệt đối** theo HTTP-date, không phải số giây tương đối.
5. Không. Cả hai status có thể có hoặc không có header.
6. Dùng backoff+jitter nếu GET an toàn, lỗi có thể hồi phục và còn attempts/deadline/budget.
7. Ít nhất **5 giây**; có thể chờ hơn nếu policy/deadline cho phép.
8. Không. Dừng attempt mới hoặc chuyển workflow được lên lịch riêng.
9. Header chỉ nói thời gian chờ; payment trước đó có thể đã commit, cần server-side idempotency hoặc đối soát.
10. Key mới có thể khiến server coi retry là một operation độc lập và tạo duplicate.
11. Delay theo header có thể là 0; vẫn cân nhắc backoff/jitter local.
12. Thêm khoảng ngẫu nhiên **sau** 30 giây, không sớm hơn mốc server đề nghị.
13. Không. Scope phụ thuộc rate-limit policy của API/gateway.
14. Không. Một lỗi gateway/response sau commit có thể làm client không biết kết quả.
15. Vì toàn workflow còn thời gian chờ, nhiều attempts và xử lý khác; per-attempt timeout không giới hạn tổng.
16. Có thể đã thành công, lỗi terminal, caller hủy, body không replayable, hết deadline hoặc cạn budget.
17. Ước lượng tuổi response, sai lệch đồng hồ hoặc response cũ ảnh hưởng việc tính khoảng chờ; không thay thế header.
18. Không chỉ vì chưa thấy kết quả; theo dõi trạng thái job theo contract.
19. Tới **27 lời gọi** trong worst-case giả định ba tầng đều tiêu hết 3 attempts.
20. Ví dụ: đã thành công, lỗi terminal, thao tác không an toàn khi lặp, body không replayable, hết attempts, deadline hết, caller hủy, retry budget cạn, circuit breaker mở, operation đã chuyển sang workflow polling.

## 32. Những hiểu nhầm cần tránh

| Hiểu nhầm | Cách hiểu đúng |
| --- | --- |
| “`429` là server đã sập.” | `429` chủ yếu là giới hạn lượng request của client/user |
| “`503` là user gửi quá nhiều request.” | `503` chủ yếu nói dịch vụ hiện không thể phục vụ |
| “Hai status đều phải có `Retry-After`.” | Header là tùy chọn |
| “`Retry-After: 3` nghĩa 3 ms.” | Là 3 giây |
| “Có thể dùng `Retry-After: 0.5`.” | Delay-seconds không nhận số thập phân |
| “Ngày HTTP-date là theo timezone máy client.” | Giá trị theo ngữ nghĩa GMT/HTTP-date |
| “HTTP-date trong quá khứ nghĩa bắt buộc retry ngay.” | Chỉ không có minimum wait từ mốc đó; local backoff vẫn áp |
| “`Retry-After` bảo đảm retry thành công.” | Chỉ là chỉ dẫn/ước lượng về thời gian |
| “`Retry-After` cho phép retry POST thanh toán.” | Tính an toàn khi lặp do method/contract quyết định |
| “Gặp `503` thì upstream chắc chắn chưa commit.” | Có thể đã có side effect rồi response thất lạc |
| “Giá trị rất lớn thì cắt xuống 1 giây cho nhanh.” | Không nên retry sớm hơn chỉ dẫn; dừng theo deadline |
| “Không có header thì retry ngay.” | Dùng bounded backoff+jitter nếu retry được phép |
| “Chỉ cần ngủ rồi lặp cùng tốc độ sau `429`.” | Cần rate limiter/concurrency/quota awareness |
| “Jitter nên trừ bớt `Retry-After`.” | Chỉ thêm phân tán mà không vi phạm thời gian tối thiểu |
| “`202` là một loại `503`.” | `202` nghĩa được chấp nhận xử lý bất đồng bộ |
| “`304` là một lỗi retry.” | Là cache revalidation |
| “Có header thì phải dùng hết attempts.” | Success/terminal/deadline/cancellation có thể dừng sớm |
| “HTTP/2 hoặc HTTP/3 tự đổi nghĩa `Retry-After`.” | Framing/protocol khác, ngữ nghĩa header vẫn giữ |
| “Chỉ cần kiểm tra status cuối để biết retry an toàn.” | Phải đo tác dụng nghiệp vụ, nhất là với POST/PATCH |
| “Retry ở mọi tầng sẽ phục hồi nhanh hơn.” | Có thể nhân tải đến backend |
| “`Cache-Control` và `Retry-After` là cùng một cơ chế.” | Cache quản lý lưu/tái sử dụng response; Retry-After định lịch request tiếp theo |
| “Idempotency-Key có tác dụng ở mọi API.” | Server phải công bố và triển khai cơ chế đó |
| “Một timer sleep là một deadline tổng.” | Deadline phải bao phủ attempts và thời gian chờ |
| “Client cancel đồng nghĩa server rollback.” | Hủy phía client không bảo đảm hủy side effects phía server |

## Ghi nhớ

- **`429 Too Many Requests`** liên quan **rate limit/quota/throttling** của client hoặc user; **`503 Service Unavailable`** liên quan **khả năng phục vụ tạm thời** của server, thường overload hoặc bảo trì.
- **`Retry-After` là header tùy chọn** ở cả hai response. Nó có hai dạng: **số giây không âm** hoặc **HTTP-date**.
- **`Retry-After: 5` nghĩa đợi khoảng 5 giây**, không phải 5 ms; header ngày phải parse như thời điểm tuyệt đối.
- **Không có header không đồng nghĩa retry ngay**; header sai cần fallback phòng thủ; header quá lớn cần dừng theo deadline chứ không tự rút ngắn để thử sớm.
- **Phân loại an toàn khi retry trước khi tính thời gian chờ.** GET thường an toàn khi lặp; POST/PATCH ghi dữ liệu cần idempotency theo hợp đồng hoặc đối soát kết quả không chắc chắn.
- **Kết hợp backoff+jitter với `Retry-After` mà không retry sớm hơn server đề nghị**, rồi kiểm tra overall deadline, max attempts, retry budget và cancellation.
- **`429` cần giảm tốc lưu lượng ở mức scope phù hợp**, không chỉ ngủ vài giây rồi gửi tiếp cùng tốc độ. **`503` cần hạn chế retry storm** trong lúc dịch vụ chưa hồi phục.
- **Tại nhiều tầng, retry có thể khuếch đại số request**. Cần xác định tầng sở hữu retry và theo dõi lượng request thực tới origin/downstream.
- **`Retry-After` không hứa thành công hay bảo đảm chưa commit.** Với một tác vụ nghiệp vụ quan trọng, trạng thái cuối phải được đối soát bằng operation/business reference đáng tin cậy.

Khi gặp `429` hoặc `503`, hãy đọc thông điệp theo chuỗi **status → nguyên nhân → có an toàn khi lặp không → `Retry-After` hợp lệ không → backoff/jitter → deadline/budget → retry hoặc dừng/đối soát**. Đây là cách tôn trọng cả người dùng, ngữ nghĩa HTTP và sức khỏe hệ thống.
