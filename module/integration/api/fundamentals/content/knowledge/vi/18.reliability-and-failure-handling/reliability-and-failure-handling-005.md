# Tôn trọng Retry-After và các chỉ dẫn giảm tốc từ bên phục vụ

## 1. Khi server nói “hãy chậm lại”, client phải hiểu điều gì?

Một ứng dụng bán hàng gửi `GET /v1/inventory` để cập nhật số lượng tồn kho. Hệ thống inventory đang chịu tải cao, trả:

```http
HTTP/1.1 429 Too Many Requests
Date: Fri, 27 Nov 2026 10:00:00 GMT
Retry-After: 30
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/rate-limited",
  "title": "Request rate exceeded",
  "status": 429,
  "detail": "The client has exceeded its request quota."
}
```

Một client xử lý kém có thể retry ngay lập tức, gửi thêm hàng trăm request từ nhiều worker. Lượng request thất bại tăng, tài nguyên vốn đang quá tải tiếp tục bị tiêu thụ, cuối cùng cả những client tuân thủ cũng không được phục vụ. Đây là **retry storm**, một vòng phản hồi bất lợi giữa sự cố và hành vi phục hồi.

Client tốt không chỉ nhận diện status `429`. Nó phải hiểu **chỉ dẫn giảm tốc** của server, chờ đúng mức, điều chỉnh tốc độ của **những request liên quan** và dừng khi không còn thời gian hoặc không thể retry an toàn. Ngay cả khi server không gửi header, client vẫn cần retry budget, backoff và bảo vệ trước quá tải.

Bài **“Tôn trọng Retry-After và các chỉ dẫn giảm tốc từ bên phục vụ”** thuộc chương **Độ tin cậy và hành vi khi có sự cố** của module `INTEGRATION_API_FUNDAMENTALS`. Module xây nền tảng thiết kế API như hợp đồng giao tiếp giữa các hệ thống, từ request–response, dữ liệu trao đổi và HTTP đến lỗi, phiên bản và khả năng tương thích, đồng thời cân nhắc bảo mật, độ tin cậy và hiệu năng. Ở đây, **thời điểm client được thử lại, phạm vi bị giới hạn, cách phục hồi và cách báo lỗi** là những nội dung phải được công bố trong hợp đồng tích hợp.

Sau bài học, bạn sẽ có thể:

1. Giải thích `Retry-After` theo HTTP và phân biệt `429`, `503`, `3xx` và các tình huống liên quan.
2. Phân tích đúng hai định dạng: **delay-seconds** và **HTTP-date**; tránh lỗi đồng hồ, đơn vị và dữ liệu không hợp lệ.
3. Kết hợp chỉ dẫn của server với **exponential backoff, jitter, retry budget và deadline**.
4. Nhận biết khi nào **không được retry**, nhất là POST/PATCH có side effect chưa rõ.
5. Thiết kế client nhiều worker tôn trọng quota/rate/concurrency theo phạm vi phù hợp.
6. Mô tả cách server trả status, header và lỗi giúp client giảm tốc có kiểm soát.
7. Kiểm thử khả năng phục hồi mà không gây retry storm, trùng giao dịch hoặc lộ dữ liệu giữa tenant.

## 2. Phân biệt lỗi tạm thời với sự từ chối cần sửa request

Không phải mọi HTTP response không thành công đều có nghĩa “gửi lại ngay”. Mỗi loại tình huống dẫn đến một hành động khác nhau.

| Tình huống | Ví dụ | Hành động thường phù hợp |
|---|---|---|
| **Vượt quota/tốc độ** | `429 Too Many Requests` | Chờ theo `Retry-After` nếu có; giảm nhịp gửi và tổng concurrency. |
| **Dịch vụ tạm quá tải/bảo trì** | `503 Service Unavailable` | Không retry nóng; áp lịch server gợi ý hoặc backoff có giới hạn. |
| **Gateway không nhận response upstream đúng hạn** | `504 Gateway Timeout` | Kết quả thao tác có thể chưa rõ; chỉ retry nếu an toàn hoặc có idempotency/tra cứu. |
| **Kết nối bị ngắt giữa chừng** | Timeout, connection reset | Không có status HTTP để đọc; retry theo method, intent và ngân sách. |
| **Thiếu xác thực** | `401 Unauthorized` | Xử lý token/credential; không cố giải bằng cách chờ `Retry-After`. |
| **Không có quyền** | `403 Forbidden` | Không retry liên tục; xử lý quyền hoặc yêu cầu hỗ trợ. |
| **Body sai** | `400`, `415`, `422` | Sửa request; không retry nguyên request như thể lỗi tải. |
| **Conflict dữ liệu** | `409`, `412` | Đọc trạng thái/ETag và giải quyết xung đột; không tự retry mọi trường hợp. |
| **Yêu cầu đã được tiếp nhận để xử lý** | `202 Accepted` | Theo dõi operation theo hợp đồng; không gửi lại POST tạo việc một cách mù quáng. |

Đây là **ma trận định hướng**, không thay thế policy riêng của API. Một số dịch vụ có mã lỗi ứng dụng cho quota, payment state hoặc việc giữ quyền thao tác. Client phải kết hợp **HTTP status + mã lỗi ổn định + chỉ dẫn header + tính an toàn của operation**, không chỉ so status theo nhóm `4xx`/`5xx`.

## 3. Retry-After là gì theo HTTP?

`Retry-After` là trường header response mà server gửi để chỉ dẫn **người dùng tác nhân HTTP (user agent) nên đợi bao lâu trước request tiếp theo** trong ngữ cảnh của response. RFC 9110, mục 10.2.3, định nghĩa hai dạng giá trị:

```text
Retry-After = HTTP-date / delay-seconds
delay-seconds = 1*DIGIT
```

Ví dụ:

```http
Retry-After: 120
```

Yêu cầu chờ **120 giây**, không phải 120 mili-giây hay Unix timestamp.

```http
Retry-After: Fri, 27 Nov 2026 10:05:00 GMT
```

Yêu cầu đợi đến thời điểm HTTP-date đó theo cách diễn giải nhất quán. Đây là **mốc thời gian tuyệt đối**, không phải số giây.

### 3.1. Header có nghĩa gì với từng response?

- Với **`503 Service Unavailable`**, `Retry-After` cho biết thời gian dự kiến dịch vụ không sẵn sàng.
- Với **response chuyển hướng `3xx`**, `Retry-After` mô tả **thời gian chờ tối thiểu trước khi gửi request đến đích chuyển hướng**, không nhất thiết retry request cũ.
- Với **`429 Too Many Requests`**, RFC 6585 cho phép server gửi `Retry-After` chỉ dẫn khi nào nên thử lại.
- Một số API sử dụng `Retry-After` cho **`202`, `413` hoặc tình huống đặc thù** theo HTTP semantics/chính sách ứng dụng. Client phải đọc đúng ý nghĩa của response cụ thể, không tự suy ra mọi lần có header đều là “gửi lại POST giống hệt”.

**Không phải mọi `429`/`503` đều có `Retry-After`.** Khi vắng mặt, client vẫn phải có chính sách backoff, giới hạn thử lại và bảo vệ tải.

### 3.2. Retry-After không phải cam kết thành công

Server nói “đợi 30 giây” không bảo đảm sau 30 giây request sẽ thành công, quota đã phục hồi hoặc dữ liệu sẽ luôn được chấp nhận. Lúc retry, có thể gặp `429` lần nữa, token hết hạn, policy thay đổi hoặc đơn hàng đã ở trạng thái khác.

**Tôn trọng chỉ dẫn giảm tốc** là hành vi hợp tác để hạn chế tải và lỗi, không phải một giao kèo bảo đảm tài nguyên.

## 4. Phân tích delay-seconds chính xác

Theo RFC 9110, `delay-seconds` là **số nguyên thập phân không âm**. Các trường hợp:

| Giá trị | Cách diễn giải |
|---|---|
| `Retry-After: 0` | Không yêu cầu đợi thêm theo header; client vẫn có thể áp backoff/jitter riêng. |
| `Retry-After: 3` | Đợi ít nhất khoảng 3 giây kể từ khi nhận phản hồi. |
| `Retry-After: 60` | Đợi ít nhất khoảng 1 phút. |
| `Retry-After: 120` | Đợi khoảng 2 phút; không phải 120 ms. |
| `Retry-After: 1.5` | **Không hợp lệ** theo `delay-seconds`. Không tự giả định 1,5 giây theo chuẩn. |
| `Retry-After: -5` | **Không hợp lệ**: số giây không được âm. |
| `Retry-After: abc` | **Không hợp lệ**, nếu cũng không phải HTTP-date. |
| Một số nguyên cực lớn | Có thể hợp cú pháp nhưng không khả thi với client; phải kiểm tra overflow và retry budget. |

Client không nên ép mọi giá trị về số bằng phép parse lỏng như `parseInt("15junk")`, vì chuỗi lỗi có thể bị chấp nhận thành 15. Nên kiểm tra chính xác `^[0-9]+$` và chỉ sau đó chuyển sang số theo đơn vị giây.

### Lỗi đơn vị thường gặp

```text
Server: Retry-After: 30  (giây)

Sai:
  setTimeout(retry, 30)     → chỉ đợi 30 ms

Đúng về đơn vị:
  setTimeout(retry, 30000)  → đợi 30.000 ms
```

Đây là minh họa; trong production vẫn cần hủy, deadline, số lần retry tối đa và xử lý lịch chạy khi ứng dụng ngủ/khởi động lại.

## 5. HTTP-date và vấn đề đồng hồ giữa hai hệ thống

Khi `Retry-After` là ngày giờ HTTP:

```http
HTTP/1.1 503 Service Unavailable
Date: Fri, 27 Nov 2026 10:00:00 GMT
Retry-After: Fri, 27 Nov 2026 10:02:00 GMT
```

Theo thời điểm server nêu, dịch vụ gợi ý còn khoảng **120 giây**. Client cần chuyển HTTP-date thành thời điểm và so với thời gian hiện tại ước lượng.

### 5.1. Lệch đồng hồ

Giả sử đồng hồ máy client nhanh hơn server 5 phút. Nếu client dùng trực tiếp `Date.now()`, thời điểm `Retry-After` có thể trông như **đã qua**, khiến client retry ngay dù server đang yêu cầu chờ.

Các biện pháp:

- Đồng bộ đồng hồ hệ thống bằng cơ chế thời gian đáng tin cậy.
- Khi xử lý date-form, cân nhắc **`Date` của response**, độ trễ nhận response và `Age` nếu ngữ cảnh cache phù hợp, theo thiết kế HTTP stack.
- Không giả định độ lệch đồng hồ luôn bằng 0 hoặc network latency không đáng kể.
- Dùng **đồng hồ đơn điệu (monotonic clock)** cho việc đếm thời gian chờ sau khi đã xác định delay, để thay đổi giờ hệ thống không khiến timer chạy sai.
- Đặt ngưỡng/lối xử lý khi thời gian bị lệch lớn, nhưng không dùng “clock skew” làm lý do cố retry sớm.

### 5.2. Giá trị HTTP-date đã ở quá khứ

Nếu ngày giờ đã qua thực sự theo thông tin đáng tin, delay từ header có thể được tính là 0. Client vẫn có thể dùng **backoff và jitter riêng** để tránh đồng loạt dội lại lên hệ thống.

### 5.3. Header sai format hoặc rất lớn

Khi parse thất bại, không crash, không chờ vô hạn và không áp `NaN` làm timeout. Fallback về backoff theo policy; log một mã sự kiện không nhạy cảm để phát hiện server gửi header lỗi. Nếu một thời điểm xa tương lai vượt quá retry budget, **không gửi trước hạn chỉ vì local maxDelay thấp**; thay vào đó hãy dừng/hoãn tác vụ và báo cần thử lại sau.

## 6. 429 Too Many Requests: giảm tốc vì quota

RFC 6585 định nghĩa `429 Too Many Requests` khi client gửi quá nhiều request trong một khoảng thời gian. Cách server nhận diện “client” hoặc đếm quota **không bắt buộc thống nhất**: có thể theo người dùng, token, ứng dụng, địa chỉ IP, tenant, endpoint hoặc nhiều điều kiện.

Ví dụ một giới hạn theo API client:

```http
HTTP/1.1 429 Too Many Requests
Date: Fri, 27 Nov 2026 10:00:00 GMT
Retry-After: 45
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/quota-exceeded",
  "title": "Request quota exceeded",
  "status": 429,
  "detail": "Reduce request rate for this API client.",
  "code": "CLIENT_RATE_LIMIT"
}
```

`code` là extension member do API định nghĩa, không phải trường bắt buộc của RFC 9457. **Không cần tiết lộ thuật toán chặn abuse hay hạn mức chi tiết của tenant khác** trong body lỗi.

### 6.1. Tôn trọng phạm vi của quota

Nếu server giới hạn **mỗi client ID**, 10 worker dùng chung client ID không thể mỗi worker tự chờ 45 giây rồi cùng gửi 10 request. Cần điều phối tốc độ tại phạm vi **toàn client**. Nếu quota theo **tenant**, yêu cầu giảm tốc của tenant A không nhất thiết phải khóa toàn bộ tenant B.

Bất kỳ phạm vi nào cũng phải **được công bố đủ rõ** để client biết nên giảm tốc cho một request, một endpoint, một user, một app hay toàn dịch vụ.

### 6.2. 429 không phải “thiếu scope”

Một `403 Forbidden` thường phản ánh quyền truy cập, không tự được chữa bằng cách chờ. `429` là tín hiệu về lượng sử dụng/giới hạn, nhưng ngay cả khi đã chờ xong, client vẫn phải có credential và quyền hợp lệ.

### 6.3. Không giả định server luôn trả 429

Khi bị tấn công hoặc quá tải, server có thể ngắt kết nối hay xử lý khác thay vì tạo đầy đủ response `429`. Client cũng cần chiến lược cho **timeout, connection errors và `5xx`**, không phụ thuộc hoàn toàn vào header.

## 7. 503 Service Unavailable: giảm tốc vì năng lực phục vụ

`503` cho biết server tạm không xử lý được request do quá tải hoặc bảo trì. Khi có `Retry-After`, server đang gợi ý khoảng thời gian chưa sẵn sàng:

```http
HTTP/1.1 503 Service Unavailable
Retry-After: Fri, 27 Nov 2026 10:10:00 GMT
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/maintenance",
  "title": "Service temporarily unavailable",
  "status": 503
}
```

So sánh:

| 429 | 503 |
|---|---|
| Tín hiệu chủ yếu về **giới hạn request** đối với một tập client/đối tượng theo policy | Tín hiệu chủ yếu về **năng lực server tạm thời** hoặc bảo trì |
| Nên giảm **tần suất/chi phí** request trong phạm vi quota | Nên giảm thử lại để hệ thống có thời gian phục hồi |
| Có thể chỉ ảnh hưởng một tenant/client | Có thể ảnh hưởng toàn endpoint, cluster hoặc một upstream |
| `Retry-After` có thể kèm theo, không bắt buộc | `Retry-After` có thể kèm theo, không bắt buộc |
| Thời gian chờ không bảo đảm quota ngay lập tức được cấp lại | Thời gian chờ không bảo đảm dịch vụ chắc chắn hoạt động lại |

Không áp một con số retry chung cho mọi `5xx`. Với `503` trong bảo trì đã biết, đợi theo giờ server nêu có thể thích hợp hơn retry liên tục. Với `504`, thao tác đã được upstream thực hiện hay chưa có thể **không xác định**.

## 8. Retry-After trong chuyển hướng 3xx có nghĩa khác

RFC 9110 cho phép `Retry-After` cùng response `3xx`. Ở đây, header nói **đợi tối thiểu bao lâu trước khi gửi request đến Location**, không đồng nghĩa cứ retry địa chỉ cũ.

```http
HTTP/1.1 302 Found
Location: https://api-new.example.test/v1/catalog
Retry-After: 10
```

Client theo hợp đồng có thể đợi ít nhất 10 giây trước khi thực hiện redirected request. Cần xử lý cả:

- `Location` có hợp lệ, thuộc origin được phép không?
- Redirect có giữ method/body hay đổi sang GET theo status và hành vi client library?
- Có nguy cơ chuyển `Authorization` hoặc cookie sang origin khác không?
- Delay có vượt deadline của người dùng không?
- Redirect loop, URL hết hạn hoặc lỗi TLS phía đích có được giới hạn không?

**Đừng dùng `Retry-After` của `3xx` làm tín hiệu “thực hiện lại POST tại origin cũ”.** Với `307`/`308`, HTTP quy định không tự đổi method khi redirect; việc phát lại body có side effect cần cẩn trọng. Với `303`, đích thường được truy xuất bằng GET. Trách nhiệm an toàn không chỉ là chờ bao nhiêu giây.

## 9. Một số status khác có thể liên quan đến việc chờ

### 9.1. 413 Content Too Large và điều kiện tạm thời

Nếu server từ chối request vì nội dung quá lớn, giải pháp thường là **giảm kích thước, đổi kiểu upload hoặc tuân theo quota**; retry cùng body sau 1 giây không có ích. HTTP semantics cho phép server nêu `Retry-After` khi việc từ chối do kích thước **là tạm thời**.

Ví dụ một endpoint tạm hạn chế kích thước do quá tải:

```http
HTTP/1.1 413 Content Too Large
Retry-After: 300
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/temporary-upload-limit",
  "title": "Temporary upload restriction",
  "status": 413
}
```

**Không hiểu mọi `413` là retryable.** Nếu file 5 GiB nhưng hợp đồng giới hạn cứng 10 MiB, chờ 300 giây không làm file hợp lệ. Body lỗi và API contract phải phân biệt giới hạn tạm với giới hạn cố định.

### 9.2. 202 Accepted khi xử lý bất đồng bộ

Một API nhận yêu cầu xuất báo cáo:

```http
HTTP/1.1 202 Accepted
Location: /v1/operations/op_901
Retry-After: 15
Content-Type: application/json

{"operationId":"op_901","status":"PENDING"}
```

Một số API dùng `Retry-After` để gợi ý **khoảng chờ trước lần polling operation status tiếp theo**. Đây phải được mô tả thành **quy ước của API**, không phải ngữ nghĩa mặc định rằng client được retry nguyên `POST` tạo báo cáo.

Client nên `GET /v1/operations/op_901` khi đến lịch theo dõi, không gửi thêm 10 `POST /v1/report-exports` làm tạo 10 công việc.

### 9.3. 408, 425 và các lỗi mạng

`408 Request Timeout`, `425 Too Early` hoặc ngắt kết nối có điều kiện retry riêng theo giao thức và side effect, không thể lấy `Retry-After` làm công thức duy nhất. Với request không idempotent, cần bảo đảm trạng thái gốc được tra cứu/đối soát trước khi chạy lại.

## 10. Backoff của client và chỉ dẫn của server: kết hợp thế nào?

Một chính sách retry tốt không chỉ làm theo server hoặc chỉ làm theo client; nó kết hợp cả hai.

- **Server hint:** khoảng thời gian **không nên thử trước** theo response.
- **Exponential backoff:** thời gian chờ tăng sau mỗi lần thất bại để không tạo tải nóng.
- **Jitter:** độ ngẫu nhiên giảm nguy cơ các client đồng loạt thức dậy.
- **Retry budget:** giới hạn số lần, tổng thời gian và tổng chi phí cho một ý định.
- **Deadline/cancellation:** không thử lại nếu tác vụ không còn cần hoặc quá hạn.
- **Concurrency/admission control:** giảm số request đồng thời khi dịch vụ đang tải cao.

Một cách chọn thời gian chờ cho lần retry đủ điều kiện:

\[
d_{\mathrm{client}}(n)=\operatorname{random}(0,\min(d_{\max},d_0 2^{n-1}))
\]

\[
d_{\mathrm{wait}}=\max(d_{\mathrm{server}},d_{\mathrm{client}})
\]

Với `n` là số lần thất bại tính từ 1, `d_0` là nền backoff, `d_max` là trần **cho thành phần backoff của client**, còn `d_server` là thời gian phải chờ do server gợi ý đã diễn giải hợp lệ.

**Điểm rất quan trọng:** Nếu server yêu cầu chờ 120 giây mà client chỉ cho backoff tối đa 30 giây, **không được dùng `min(120,30)=30` rồi retry sau 30 giây**. Trần 30 giây chỉ giới hạn delay tự tính; với server hint 120 giây, client phải **đợi ít nhất 120 giây hoặc không retry trong tác vụ này**.

### Ví dụ số

Giả sử:

```text
Backoff cơ sở: 500 ms
Backoff tối đa của client: 30 s
Lần thất bại thứ 3: d_client được jitter trong [0, 2 s]
Retry-After: 10

→ d_wait >= 10 s
```

Nếu `Retry-After: 90` nhưng deadline của request chỉ còn 8 giây, lựa chọn đúng là **ngừng retry và thông báo trạng thái phù hợp**, không cắt delay xuống 8 giây rồi gửi request bất chấp lời server.

## 11. Jitter giải quyết thundering herd như thế nào?

Giả sử 10.000 client đều nhận:

```http
Retry-After: 60
```

Nếu tất cả cùng retry chính xác ở giây 60, server có thể gặp một đỉnh tải thứ hai. **Jitter** giúp phân tán thời điểm gửi.

Tuy nhiên, cần phân biệt:

- Jitter **chỉ được thêm sau mốc tối thiểu server yêu cầu**, không làm retry sớm hơn.
- Nếu có deadline, dừng tác vụ không còn hợp lệ; không tạo hàng chờ vô hạn.
- Chỉ jitter ở từng request có thể chưa đủ nếu 10.000 client có cùng quota và cùng giờ thức dậy. Cần cả **global pacing/concurrency control**.
- Server có thể dùng thêm chỉ dẫn chính sách quota để client giảm tốc **trước khi** chạm giới hạn.

Ví dụ lập lịch:

```text
serverNotBefore = thời điểm nhận + 60 s
jitter = ngẫu nhiên 0..5 s

nextAttempt = serverNotBefore + jitter
```

Ở ví dụ này, không client nào thử trước 60 giây; những request được phân tán trong 5 giây sau đó. Đừng thay bằng `60 ± 5` nếu điều đó tạo request sớm ở giây 55.

## 12. Retry budget, deadline và hủy tác vụ

Một người dùng nhấn “Cập nhật tồn kho” có thể không muốn UI đứng chờ 10 phút. Một batch job ban đêm có thể chấp nhận chờ dài hơn. Cùng một `Retry-After: 120` phải được đánh giá trong **ngân sách tác vụ**, không phải áp vô điều kiện.

| Ràng buộc | Ví dụ | Hành vi |
|---|---|---|
| **Tổng deadline** | 8 giây cho request UI | Nếu phải đợi 120 giây, dừng, trả trạng thái có thể phục hồi |
| **Số attempt** | Tối đa 4 lần trong một intent | Không tạo vòng lặp vô hạn |
| **Tổng thời gian chờ** | 90 giây cho batch task | Có thể trì hoãn/cấp lịch chạy lại khi cần |
| **Cancellation** | User đóng màn hình hoặc job bị hủy | Ngừng tạo retry mới, giải phóng tài nguyên |
| **Lưu trạng thái** | Job còn `PENDING` | Lưu not-before time nếu chạy nền và có restart |
| **Mức ưu tiên** | Payment capture quan trọng hơn refresh bảng dữ liệu | Chia quota theo class/task phù hợp |

**Deadline không phải lý do thử sớm**: nếu không còn đủ thời gian đợi theo server, không retry trong request đó. Với tác vụ nền, có thể đưa công việc vào hàng chờ chậm và phục hồi sau khi thời gian đến.

### Không ngủ chiếm worker/connection vô hạn

Một service có 500 request đồng thời đều gặp `Retry-After: 600`. Nếu giữ 500 thread/connection trong 10 phút, client tự gây cạn tài nguyên. Với delay dài, **lên lịch lại trên queue/scheduler** thường tốt hơn giữ một request HTTP mở.

## 13. Retry chỉ an toàn nếu thao tác có thể thực hiện lại

`Retry-After` **không tự biến một thao tác không idempotent thành idempotent**. Một POST tạo thanh toán có thể đã được server ghi thành công trước khi gateway trả `503` hoặc kết nối mất response.

### 13.1. GET và HEAD

GET/HEAD có ngữ nghĩa safe theo HTTP. Retry đọc thông tin thường ít rủi ro về side effect nghiệp vụ nếu endpoint tuân thủ chuẩn; vẫn cần tôn trọng backoff, rate limit, quyền và chi phí.

### 13.2. PUT, DELETE và tính idempotent

PUT/DELETE idempotent về **tác động dự định** theo HTTP; nhưng retry có thể gặp điều kiện `If-Match`, `If-None-Match`, phiên bản, xử lý downstream hoặc lỗi mạng. Hãy kiểm tra conflict/ETag thay vì kết luận retry chắc chắn cho cùng response.

### 13.3. POST và PATCH có side effect

Một request:

```http
POST /v1/payments HTTP/1.1
Idempotency-Key: payment-intent-771
Content-Type: application/json

{"orderId":"ord_771","amountMinor":250000,"currency":"VND"}
```

Nếu server đã charge nhưng proxy trả `503`, retry với **key mới** có thể double charge. Cần:

- Idempotency key gắn với đúng intent và payload.
- Lưu kết quả/status bền vững; chống hai request cùng key song song.
- Endpoint tra cứu payment/operation khi response không rõ.
- Provider transaction reference và reconciliation nếu external payment API involved.
- Không retry mù request không idempotent chỉ vì có `Retry-After`.

### 13.4. Hai quyết định độc lập

Trước khi retry, cần trả lời cả:

1. **WHEN:** đã qua mốc `Retry-After` và đủ retry budget chưa?
2. **WHETHER:** operation có thể retry an toàn mà không tạo tác động trùng không?

“Đã đến lúc” không đồng nghĩa “được phép tái thực hiện”.

## 14. Một thuật toán retry tổng quát ở mức khái niệm

```text
perform(operation, intent):
    establish total deadline, maxAttempts, retryable policy
    preserve intentId / idempotencyKey for operations that require it

    for attempt from 1 to maxAttempts:
        if canceled or deadline exceeded:
            stop with recoverable outcome

        result = send_one_http_attempt_with_its_own_timeout()

        if success according to operation contract:
            return result

        if operation side effect may already have happened:
            reconcile status / original intent before any replay

        if result is non-retryable:
            return result

        serverDelay = parse Retry-After if present and valid
        clientDelay = jittered exponential backoff
        wait = max(serverDelay or 0, clientDelay)

        if wait cannot fit remaining deadline/budget:
            stop; do not retry earlier than server hint

        coordinate with per-origin/per-tenant global limiter
        wait cancelably, preferably via scheduler for long delay

    stop; expose final transport/result state without fabricating success
```

Đây là **pseudocode kiến trúc**, không phải implementation đã đủ để đưa vào production. Cần xử lý body có thể không replay được, token refresh, tracing, phạm vi quota, sự khác nhau giữa các HTTP library và việc shutdown/cancel.

## 15. Ví dụ mã TypeScript: parse Retry-After có kiểm soát

Ví dụ dưới đây minh họa **cách diễn giải header**, không phải parser HTTP hoàn chỉnh. Trước khi dùng production, cần kiểm tra nghiêm ngặt HTTP-date theo runtime được chọn và xử lý lệch đồng hồ bằng thông tin thời gian tin cậy.

```typescript
// null: không có chỉ dẫn hợp lệ.
// Infinity: số giây hợp cú pháp nhưng quá lớn để lên timer an toàn.
function parseRetryAfterMs(
  value: string | null,
  receivedAtMs: number
): number | null {
  if (value === null) return null;

  const raw = value.trim();
  if (/^[0-9]+$/.test(raw)) {
    const seconds = Number(raw);
    if (!Number.isSafeInteger(seconds)) return Infinity;
    if (seconds > Number.MAX_SAFE_INTEGER / 1000) return Infinity;
    return seconds * 1000;
  }

  // Minh họa. Production cần một HTTP-date parser phù hợp RFC 9110.
  const dateMs = Date.parse(raw);
  if (!Number.isFinite(dateMs)) return null;
  return Math.max(0, dateMs - receivedAtMs);
}

function chooseNextDelayMs(
  retryAfterMs: number | null,
  attemptNumber: number,
  baseMs = 500,
  maxClientBackoffMs = 30_000
): number {
  const exponential = Math.min(
    maxClientBackoffMs,
    baseMs * 2 ** Math.min(attemptNumber - 1, 20)
  );
  const jitteredBackoff = Math.random() * exponential;
  return Math.max(retryAfterMs ?? 0, jitteredBackoff);
}

function fitsRetryBudget(waitMs: number, remainingMs: number): boolean {
  return Number.isFinite(waitMs) && waitMs < remainingMs;
}
```

Những điểm cần chú ý:

- `receivedAtMs` là mốc client dùng để tính delay từ response. Trong production có thể cần điều chỉnh bằng `Date`/ước lượng clock skew; tính xong nên dùng monotonic clock để đếm thời gian thực.
- `Number.MAX_SAFE_INTEGER` tránh số cực lớn tạo overflow. Nếu server yêu cầu đợi quá lâu, **bỏ retry hiện tại hoặc hẹn job**, không ép thành khoảng chờ ngắn.
- `Math.random()` ở đây dùng để **phân tán tải**, không phải tạo khóa bí mật hay token bảo mật.
- `chooseNextDelayMs` giữ nguyên **server minimum** vì dùng `Math.max`, không giới hạn server hint bằng trần backoff local.
- Nếu `Retry-After` sai, `null` chuyển về policy backoff. Cần log metric về malformed hints để phát hiện hợp đồng sai.
- Một request với `Retry-After` trên response không retryable **vẫn không được tự retry** chỉ vì parser trả delay.

### Lưu ý về thời gian tuyệt đối

Khi HTTP-date nằm trong tương lai và thời gian cần chờ vượt deadline, client **không được kết luận nó bằng một timer 0 ms**. Tính toán lịch gửi phải được duy trì trong trạng thái có thể phục hồi nếu là công việc nền.

## 16. Quản lý concurrency và tốc độ trên nhiều worker

Một client SDK chạy trong 20 worker thường có 20 retry loops độc lập. Nếu mỗi loop chỉ tôn trọng timer cá nhân mà không có hạn mức chung, tổng tải vẫn quá lớn.

Có thể cần điều phối:

- **Token bucket/leaky bucket** theo app/tenant hoặc quota partition phù hợp.
- **Concurrency semaphore** giới hạn số request đang bay.
- **Shared cooldown**: khi một worker nhận `429 Retry-After: 60`, những worker khác cùng phạm vi quota cũng giảm tốc hoặc chờ.
- **Admission control**: không nhận thêm công việc nền khi backlog vượt khả năng xử lý.
- **Priority policy**: dành phần tải cho tác vụ quan trọng thay vì để polling chiếm hết quota.
- **Budget cho retry**: request retry không được chiếm đa số capacity khiến request mới hợp lệ bị đói.

### Ví dụ quota phối hợp

```text
Server công bố: tối đa 100 request/phút cho client A
Client A có 10 worker, mỗi worker 20 request/phút

Nếu không điều phối:
  Tổng khoảng 200 request/phút → chạm 429

Nếu có limiter chung:
  Worker cùng lấy quyền gửi từ một ngân sách 100/phút
  Có pacing, không để burst cao vượt policy
```

**Phải hỏi server về scope của limit**: per API key, tenant, user, endpoint, vùng hay tổ hợp nhiều điều kiện? Nếu một client phục vụ nhiều tenant, không nên đặt cooldown của tenant A lên tenant B khi hai quota độc lập; ngược lại, một global limit có thể yêu cầu giảm tốc toàn ứng dụng.

## 17. Các chỉ dẫn hạn mức ngoài Retry-After

Nhiều API cung cấp các header như:

```http
X-RateLimit-Limit: 1000
X-RateLimit-Remaining: 12
X-RateLimit-Reset: 1795773600
```

**Đây là ví dụ theo quy ước riêng của nhà cung cấp, không phải bộ header HTTP chung có ngữ nghĩa đồng nhất.** Một API có thể hiểu `X-RateLimit-Reset` là Unix epoch seconds, API khác dùng delay theo giây, milliseconds hoặc HTTP-date. Không lấy parser của dịch vụ A áp cho B nếu chưa đọc contract.

Một hướng tiêu chuẩn hóa đang được thảo luận qua **Internet-Draft của IETF HTTPAPI** cho `RateLimit` và `RateLimit-Policy`. Tại thời điểm biên soạn (27/11/2026), tài liệu [draft-ietf-httpapi-ratelimit-headers-12](https://datatracker.ietf.org/doc/draft-ietf-httpapi-ratelimit-headers/12/) vẫn là **dự thảo**, không nên trình bày cú pháp của nó như RFC ổn định đã được mọi client hỗ trợ. Khi triển khai cần kiểm tra phiên bản tài liệu và hợp đồng của server cụ thể.

### 17.1. Các thông tin cần hỏi server

| Thông tin | Câu hỏi cho hợp đồng |
|---|---|
| **Limit** | Bao nhiêu đơn vị chi phí trong một cửa sổ? |
| **Remaining** | Còn lại bao nhiêu tại thời điểm response? Có tính request đang bay không? |
| **Reset/TTL** | Thời điểm quota phục hồi là mốc tuyệt đối hay thời lượng? |
| **Scope** | Quota theo client, tenant, token, IP, endpoint, tổ hợp hoặc global? |
| **Unit** | Một request = một đơn vị hay theo cost/bytes/tokens? |
| **Window** | Fixed window, sliding window, token bucket hay thuật toán khác? |
| **Multiple limits** | Đồng thời giới hạn theo phút, ngày, user, tenant và toàn dịch vụ? |
| **Precedence** | Khi `Retry-After` và quota reset khác nhau, client nên hành xử ra sao? |
| **Visibility** | Các trường có được trả cả trên `200` để client chủ động giảm tốc không? |
| **Privacy** | Có lộ thông tin quota của tenant/người dùng khác không? |

### 17.2. Thông tin “remaining > 0” không bảo đảm request tới sẽ được chấp nhận

Còn 10 đơn vị quota lúc response được sinh ra không có nghĩa một phút sau hoặc giữa 20 worker vẫn còn 10. Các request đồng thời, các policy khác và thay đổi capacity đều có thể làm kết quả khác. Thông tin này giúp **điều chỉnh tốc độ có dự phòng**, không phải giấy phép bỏ kiểm tra `429`.

## 18. Khi nhiều chỉ dẫn mâu thuẫn: ưu tiên tính an toàn

Giả sử:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 60
X-RateLimit-Remaining: 0
X-RateLimit-Reset: 1795773600
```

Không thể tự lấy `Reset` làm số giây mà không biết semantics. Với những chỉ dẫn đã được diễn giải đúng và áp dụng cho **cùng request/quota**, một hướng bảo thủ là chọn **mốc không thử trước muộn nhất**, sau đó thêm jitter. Nếu không đủ thời gian, dừng/đặt lịch lại.

### Ma trận quyết định

| Tín hiệu | Quyết định |
|---|---|
| `Retry-After` hợp lệ, retryable operation | Không retry trước mốc đó; kết hợp backoff/jitter. |
| `Retry-After` hợp lệ nhưng request không an toàn để replay | Không tự retry; đối soát hoặc báo thao tác cần xử lý thủ công. |
| Không có `Retry-After` | Dùng backoff và limit nội bộ, không retry nóng. |
| Header sai cú pháp | Bỏ giá trị sai, metric + fallback; không crash. |
| Hint dài hơn deadline | Không retry sớm; trả trạng thái/đặt lịch lại. |
| Quota còn ít ngay trên response thành công | Chủ động giảm nhịp, giới hạn concurrency hoặc phân bổ lại công việc. |
| Nhiều quota theo scope khác nhau | Áp mọi quota liên quan, không lấy một limit lớn để bỏ qua limit nhỏ. |
| Server đổi policy giữa các response | Theo policy mới còn hiệu lực, nhưng tránh “reset” cooldown sớm vì một response stale. |

Một response có thể đến **muộn hoặc không đúng thứ tự**. Nếu một worker mới đã nhận cooldown 60 giây, còn worker cũ vừa trả về một snapshot quota với thời gian reset ngắn hơn, không được vô tình hạ shared cooldown mà không có chứng cứ hợp lệ.

## 19. Circuit breaker, bulkhead và backpressure bổ sung cho Retry-After

`Retry-After` là chỉ dẫn từ server **sau khi client đã gửi request**. Khi server mất khả năng trả response, client vẫn cần cơ chế bảo vệ của chính mình.

### 19.1. Circuit breaker

Nếu nhiều request liên tiếp gặp `503`, timeout hoặc lỗi kết nối, circuit breaker có thể tạm **mở mạch**, không gửi thêm cho tới khi chính sách cho phép thử lại. Trạng thái half-open thường cho phép một số request thử phục hồi có giới hạn.

**Đừng bỏ qua `Retry-After` chỉ vì circuit breaker đã chuyển sang half-open.** Một lần thử probe cũng phải tuân thủ mốc không gửi trước, quota và quyền của operation.

### 19.2. Bulkhead

Tách pool tài nguyên cho những tích hợp khác nhau để một upstream lỗi không ăn hết thread/connection/queue của toàn ứng dụng. Ví dụ dịch vụ phân tích ảnh bị `503` không nên ngăn API đặt đơn hoạt động.

### 19.3. Backpressure

Nếu hàng chờ đang dài, upstream/downstream có thể cần giảm nhịp nhận công việc. Client nên kiểm soát **số việc đang chạy, số việc đã chờ và tốc độ phát mới**, không chỉ tăng timeout.

### 19.4. Retry budget

Khi nhiều request ban đầu thất bại, 3 retries cho mỗi request có thể biến 100 request thành 400 attempts. Một retry budget toàn hệ thống giới hạn phần năng lực dành cho attempts bổ sung để tránh tự khuếch đại sự cố.

## 20. Đừng retry ở mọi tầng cùng lúc

Một request thường đi qua:

```text
Mobile App
  → API Gateway
  → Orders Service
  → Inventory Service
  → Database / External Provider
```

Giả sử mỗi tầng retry 3 lần trong lúc upstream chậm. Tải có thể bị nhân lên rất nhanh: một yêu cầu từ người dùng kích hoạt nhiều lần gọi phía sau dù user chỉ nhấn một lần.

```mermaid
flowchart TD
    A[Client gửi một request] --> B[Gateway retry nhiều lần]
    B --> C[Orders tự retry]
    C --> D[Inventory tự retry]
    D --> E[Database/Provider quá tải]
    E --> F[Timeout và 503/429]
    F --> G[Nhiều tầng cùng tăng retry]
    G --> E
```

**Một chiến lược tốt:**

- Chọn **tầng sở hữu trách nhiệm retry** cho từng hop và operation.
- Truyền deadline/cancellation phù hợp để không tiếp tục làm việc vô ích.
- Hạn chế max attempts ở từng tầng và cả end-to-end.
- Giữ nguyên idempotency/correlation context khi retry theo ý định.
- Không để gateway retry tự động POST tạo side effect khi không chứng minh an toàn.
- Quản lý quota theo client và downstream; không để việc retry chồng nhau làm lạm dụng dịch vụ.
- Log attempt number/hop rõ ràng để quan sát tổng tải.

## 21. Khi gateway trả 429/503 thay cho backend

Đôi khi một request bị chặn tại CDN, WAF, API Gateway hoặc service mesh trước khi vào ứng dụng. Body lỗi có thể khác schema của backend:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 20
Server: edge-gateway
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/edge-rate-limit",
  "title": "Gateway quota exceeded",
  "status": 429
}
```

**Header `Server` ở đây là minh họa**, không phải bằng chứng xác thực nguồn phát. Client vẫn phải xem response đến qua kết nối/route được tin cậy.

Cần thống nhất:

- Gateway và backend có cùng định nghĩa scope quota không?
- Khi gateway trả `Retry-After`, client có giảm tốc các request khác qua gateway hay chỉ endpoint hiện tại?
- Gateway có giữ/chuyển `Retry-After` từ upstream, hay thay bằng chính sách riêng?
- Một `503` của gateway là bảo trì thật hay lỗi kết nối tới backend?
- Có tạo nhiều tầng rate limit với các thời gian reset mâu thuẫn không?
- Các response lỗi có `Date`, content type, request ID và no-store policy phù hợp không?

**Không mặc định backend đã thấy request chỉ vì client nhận response từ gateway**. Điều này đặc biệt quan trọng với POST có side effect: gateway có thể trả timeout sau khi upstream đã commit.

## 22. Cache, proxy và thông tin thời gian có thể cũ

Một response giới hạn tốc độ được cache hoặc tái sử dụng sai có thể khiến client trì hoãn quá lâu hoặc retry quá sớm. Theo RFC 6585, response `429` **không được lưu bởi cache**. Với `503` và những response khác, cacheability phụ thuộc HTTP caching rules và directives; API nên đặt chính sách phù hợp với dữ liệu/quota nhạy cảm.

### Những điều cần lưu ý

- Dùng `Cache-Control: no-store` khi không muốn lưu response chứa quota/caller-specific details.
- Nếu một quota theo người dùng/tenant, không để shared cache phát response có quota của A cho B.
- `Date` và `Age` có thể giúp hiểu tuổi của response khi tính HTTP-date; không coi mọi response nhận được là được sinh ra “ngay bây giờ”.
- Khi response có `Retry-After` đã quá hạn, client không tự khẳng định dịch vụ ổn; vẫn áp backoff và budget.
- Không ghi bearer token, credential, PII hoặc signed URLs vào body/header log theo cơ chế quota.
- Cache của kết quả `GET` hợp lệ không thay thế **thực thi rate limit tại server**.

Nếu nhiều proxy xử lý khác nhau, cần contract tests ở đường đi thực tế, không chỉ unit test backend.

## 23. Thiết kế response giảm tốc đủ rõ cho client

Một API có thể chọn contract cho quota theo tenant như sau.

### 23.1. Khi quota còn đủ

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
X-RateLimit-Limit: 100
X-RateLimit-Remaining: 8
X-RateLimit-Reset: 1795773600

{"items":[{"id":"ord_771","status":"PENDING"}]}
```

Trong **hợp đồng ví dụ này**:

- `X-RateLimit-Limit` là tối đa 100 request cho một cửa sổ theo policy.
- `X-RateLimit-Remaining` là ước lượng còn lại tại thời điểm phát response.
- `X-RateLimit-Reset` được **quy định riêng** là Unix epoch seconds.
- Scope là tenant đã xác thực + API client trên collection `orders`; nếu có thêm global quota, contract phải nói rõ.

Đây là **định nghĩa minh họa của một API**, không phải quy tắc chung cho mọi `X-RateLimit-*`.

### 23.2. Khi bị giới hạn

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/rate-limited",
  "title": "Rate limit reached",
  "status": 429,
  "code": "ORDERS_COLLECTION_RATE_LIMIT",
  "detail": "Reduce the request rate for this tenant and client."
}
```

Client nên trì hoãn **mọi request cùng quota partition** nếu hợp đồng quy định như vậy, không chỉ request thất bại.

### 23.3. Khi quá tải toàn dịch vụ

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 60
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/temporarily-unavailable",
  "title": "Orders API is temporarily unavailable",
  "status": 503
}
```

Một `503` có thể đến từ ingress/gateway trước khi Orders xử lý request, hoặc đến từ Orders sau khi nhận yêu cầu. Contract cần giúp client xác định operation nào có thể retry, operation nào cần đối soát trạng thái gốc.

## 24. OpenAPI và chính sách retry của endpoint

OpenAPI có thể mô tả **headers và responses**, nhưng không tự thực thi backoff, scope quota, idempotency hoặc deadline.

Ví dụ OpenAPI 3.1 rút gọn:

```yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
paths:
  /v1/orders:
    get:
      summary: Lấy danh sách đơn thuộc phạm vi đã xác thực
      parameters:
        - in: query
          name: limit
          schema:
            type: integer
            minimum: 1
            maximum: 100
            default: 20
      responses:
        "200":
          description: Trang danh sách đơn
          content:
            application/json:
              schema:
                type: object
                properties:
                  items:
                    type: array
                    items:
                      type: object
        "429":
          description: Quá hạn mức theo tenant và API client
          headers:
            Retry-After:
              description: Non-negative delay-seconds or HTTP-date
              schema:
                type: string
          content:
            application/problem+json:
              schema:
                type: object
        "503":
          description: Tạm thời không phục vụ được
          headers:
            Retry-After:
              description: Suggested time before another attempt
              schema:
                type: string
          content:
            application/problem+json:
              schema:
                type: object
```

Trong mô tả production phải bổ sung:

- Xác thực, phạm vi rate limit và chính sách quyền.
- Định nghĩa retryable status và loại lỗi ứng dụng.
- Max attempts/deadline kỳ vọng hoặc hướng dẫn client.
- Quy tắc không retry trước `Retry-After`, xử lý header vắng/sai.
- Các quota metadata theo đúng ngữ nghĩa API và thời gian reset.
- Idempotency cho thao tác ghi và tra cứu trạng thái sau timeout.
- Cam kết về polling, đổi phiên bản response và tương thích client cũ.

`Retry-After` không nên chỉ xuất hiện trong ví dụ văn bản mà mất khỏi OpenAPI và client SDK nếu sản phẩm yêu cầu consumer tuân thủ nó.

## 25. Ma trận kiểm thử client và server

Kiểm thử không chỉ so “client retry được hay không” mà phải kiểm tra **thời điểm, tổng attempts, side effects, global quota và hành vi dưới tải**.

| Tình huống | Kỳ vọng |
|---|---|
| `429 Retry-After: 30` | Không có retry trước 30 giây; có giới hạn attempts và jitter. |
| `503 Retry-After: 120` | Không retry trước 120 giây hoặc dừng/hẹn lại nếu deadline ngắn. |
| `Retry-After: 0` | Không bắt buộc delay từ server, nhưng vẫn áp backoff/jitter/budget. |
| Giá trị `Retry-After: 1.5` | Bị nhận diện sai cú pháp delay-seconds; fallback an toàn. |
| Giá trị âm/chữ rác hoặc quá lớn | Không crash, overflow hoặc timer âm; có metrics. |
| HTTP-date hợp lệ | Tính đúng mốc UTC và chờ tương ứng. |
| Client clock lệch ±5 phút | Có chính sách bù/đánh giá lệch; không tạo retry storm. |
| HTTP-date ở quá khứ | Không chờ âm; vẫn tôn trọng backoff và quota khác. |
| `Retry-After` dài hơn deadline | Không rút ngắn server minimum rồi retry sớm. |
| `429` không có header | Áp backoff exponential+jitter và limit nội bộ. |
| `503` không có header | Không retry nóng; áp retryable policy/budget. |
| Một response `200` báo quota còn rất thấp | Client chủ động giảm tốc theo quota contract. |
| Scope theo client với nhiều worker | Shared limiter giữ tổng request trong giới hạn. |
| Scope theo tenant A/B độc lập | Quota của A không khóa nhầm B. |
| Nhiều quota đồng thời | Client tôn trọng mọi constraint liên quan. |
| 10.000 client cùng `Retry-After: 60` | Jitter/pacing tránh đỉnh tải tập trung tại giây 60. |
| Response đến không đúng thứ tự | Không hạ shared cooldown sớm do header cũ. |
| `3xx + Retry-After` | Chờ trước redirected request, không retry nhầm origin cũ. |
| Redirect sang host khác | Không tự chuyển bearer token/cookie trái chính sách. |
| `202 + Retry-After` theo quy ước polling | GET operation status, không tạo thêm POST job. |
| POST payment trả timeout sau charge | Reconcile/idempotency; không double charge dù có 503 hint. |
| GET inventory với `429` | Retry sau chỉ dẫn, không làm trùng side effect nghiệp vụ. |
| `401`, `403`, `422` | Không retry tự động như lỗi tải. |
| Gateway và backend đều retry | Tổng attempts end-to-end bị giới hạn. |
| User hủy thao tác | Hủy timer, không gửi request sau cancel. |
| Quota header có giá trị khác chuẩn nhà cung cấp | Parser theo API contract, không dùng sai đơn vị. |
| Response `429` riêng tư qua CDN | Không bị cache/replay sang tenant khác. |
| Server bảo trì kết thúc muộn hơn dự kiến | Client tiếp tục backoff và không gửi vòng lặp dày. |
| Nhiều request retry chiếm quá nửa traffic | Retry budget toàn client giới hạn tải phát sinh. |
| Bài test mất mạng kéo dài | Circuit breaker/backpressure giúp client không cạn connection/queue. |

### 25.1. Kiểm tra header của server bằng curl

```bash
curl -i --max-time 10 \
  -H 'Authorization: Bearer <test_token>' \
  -H 'Accept: application/json' \
  'https://api.example.test/v1/orders?limit=20'
```

`-i` cho thấy header của response. Tuy nhiên, **curl đơn giản không tự chứng minh SDK đã lập lịch chờ đúng `Retry-After`**; cần fake clock/HTTP mock hoặc test quan sát request timestamps ở client.

### 25.2. Test retry bằng clock giả lập

Thay vì thực sự chờ 120 giây trong mọi unit test:

```text
Fake HTTP server:
  request #1 → 429 Retry-After: 30
  request #2 → 200

Fake clock:
  T0: request #1
  T0 + 10 s: assert chưa có request #2
  T0 + 29 s: assert chưa có request #2
  T0 + >= 30 s: client có thể gửi request #2 (sau jitter)
```

Cần test cả **không gửi trước min delay** và **không tạo infinite retries**. Dùng clock có kiểm soát giúp test nhanh, ổn định và tái hiện race.

## 26. Tình huống thực hành: Inventory API trong đợt cao điểm

Một hệ thống thương mại điện tử có:

- 12 worker của Order Service cùng gọi Inventory API.
- Inventory giới hạn 600 request/phút theo **API client** và có thêm giới hạn theo tenant.
- Khi có đợt sale, gateway trả `429 Retry-After: 60` cho một tenant.
- Một số request `GET` có kết quả từ cache; request `POST /v1/reservations` tạo giữ chỗ hàng.
- Orders SDK hiện retry mọi `5xx`/`429` ngay tối đa 5 lần.
- Sau timeout, một số worker tạo **idempotency key mới** khi tạo reservation.
- Một worker đọc `X-RateLimit-Reset` như milliseconds, worker khác hiểu là Unix seconds.
- UI có deadline 7 giây, batch sync có thể chờ tối đa 20 phút.
- API Gateway và Orders SDK đều được cấu hình tự retry.
- Inventory đôi khi trả `503` khi đang bảo trì, nhưng có lần không gửi `Retry-After`.

### Câu hỏi

1. Chỉ ra ít nhất sáu điểm có nguy cơ tạo retry storm hoặc side effect trùng.
2. Với `Retry-After: 60` và UI deadline 7 giây, client có nên retry sau 7 giây không? Vì sao?
3. Thiết kế shared rate limiter cho 12 worker theo quota client và tenant.
4. Khi response `200` báo remaining gần 0, client nên làm gì **trước khi** nhận 429?
5. Khi server chỉ trả `503` không có header, chính sách nào thay thế?
6. Vì sao không được tự coi `X-RateLimit-Reset` là một kiểu thời gian chung?
7. Đề xuất retry policy khác nhau cho GET stock và POST reservation.
8. Nếu reservation đã commit nhưng response mất, client cần khôi phục trạng thái thế nào?
9. Thiết kế để tránh gateway và SDK cùng nhân số lần retry không kiểm soát.
10. Đề xuất ít nhất tám contract tests với mock response, fake clock và side-effect counter.

### Gợi ý trả lời

- **(1)** Retry ngay, retry ở nhiều tầng, thiếu jitter, giới hạn phân tán không phối hợp, key mới sau timeout, đọc sai đơn vị reset và không có retry budget là những vấn đề chính.
- **(2)** Không. Nếu server yêu cầu ít nhất 60 giây, deadline 7 giây không cho phép gửi sớm; UI nên trả trạng thái chậm/đang chờ, có thể lập lịch nền nếu tác vụ cần.
- **(3)** Có limiter chung theo client và phạm vi tenant được xác thực, giới hạn concurrency, áp cooldown tới những worker cùng partition.
- **(4)** Giảm pacing và tránh tạo burst, vì remaining là snapshot không bảo đảm mọi request tương lai chắc chắn thành công.
- **(5)** Exponential backoff với jitter, max attempts, circuit breaker/retry budget và chính sách timeout theo operation.
- **(6)** `X-RateLimit-*` là quy ước vendor, có thể khác nhau về đơn vị/thời điểm; phải đọc contract.
- **(7)** GET an toàn hơn để retry có giới hạn; POST reservation cần idempotency key ổn định, stored result/status và đối soát.
- **(8)** Tra operation/reservation intent hoặc query idempotency, không tạo key mới và không tự giữ chỗ lần hai.
- **(9)** Chỉ định rõ tầng sở hữu retry và giới hạn tổng attempts end-to-end; bảo đảm không tự retry POST khi kết quả không rõ.
- **(10)** Kiểm thử 429 với 60 giây, HTTP-date lệch clock, header sai, deadline 7 giây, nhiều worker, multi-tenant quotas, POST timeout sau commit, 503 không header, gateway+SDK retry và client cancel.

**Bài tập mở rộng:** Thiết kế một bộ điều phối retry gồm `notBeforeByQuota`, `retryBudget`, `maxInflight` và `operationId`. Mô tả cách cập nhật trạng thái khi hai worker nhận `429` khác nhau, cách lập lịch job vượt deadline UI và cách khôi phục sau restart mà không bỏ qua `Retry-After`.

## 27. Checklist trước khi công bố và triển khai

- [ ] Biết những response nào có thể mang `Retry-After` theo HTTP và theo hợp đồng API.
- [ ] Parse chính xác **delay-seconds nguyên không âm** và **HTTP-date**.
- [ ] Không đọc giây như mili-giây; không giả định HTTP-date là Unix timestamp.
- [ ] Có xử lý clock skew, Date/Age thích hợp và timer monotonic.
- [ ] Header sai hoặc thiếu có fallback an toàn; không crash hoặc retry nóng.
- [ ] Tôn trọng server minimum; không dùng local max delay để retry trước hạn.
- [ ] Có exponential backoff, jitter và retry budget toàn tác vụ/toàn client.
- [ ] Chỉ retry khi method, side effect và idempotency/status cho phép.
- [ ] POST/PATCH không bị replay mù sau timeout hoặc gateway error.
- [ ] Tác vụ có deadline và cancellation; job dài được hẹn lại thay vì giữ thread vô hạn.
- [ ] Global limiter chia theo phạm vi thực: client, tenant, endpoint, cost và concurrency.
- [ ] Những header RateLimit riêng được giải thích bằng contract cụ thể, không đoán đơn vị.
- [ ] Client có thể giảm tốc trước 429 khi nhận thông tin remaining/capacity hợp lệ.
- [ ] Không xem `Retry-After` là bảo đảm retry sẽ thành công.
- [ ] Không áp retry lên 401/403/422 như lỗi tải hoặc bỏ qua quyền.
- [ ] Xử lý `3xx` là chuyển hướng chậm, không retry nhầm POST tại origin.
- [ ] `202` dùng lịch polling theo quy ước API, không tạo tác vụ mới khi đang chạy.
- [ ] Gateway, SDK, service và worker không cùng nhân số retry ngoài kiểm soát.
- [ ] Circuit breaker, backpressure, bulkhead và connection pooling hỗ trợ phục hồi.
- [ ] Quota/cooldown không bị trộn giữa tenant/credentials và cache không rò dữ liệu.
- [ ] Response 429/503 có thông tin lỗi ổn định, Retry-After nếu biết, policy và observability.
- [ ] Kiểm thử fake clock, hàng loạt client, nhiều worker, timeout sau commit và các response lỗi.

## 28. Ghi nhớ

**`Retry-After` là chỉ dẫn server muốn client chờ trước request tiếp theo** trong ngữ cảnh response. Giá trị có thể là **số giây nguyên không âm** hoặc **HTTP-date**. Với `429`, nó giúp client tránh vượt quota; với `503`, nó cho biết khoảng tạm không sẵn sàng; với `3xx`, nó hướng dẫn **đợi trước redirect**. Những trường hợp như `202` polling có thể dùng header theo **quy ước API** và cần được mô tả rõ.

Tôn trọng `Retry-After` không có nghĩa cứ ngủ rồi gửi lại: client phải **kiểm tra request có thể retry an toàn không**, kết hợp server minimum với backoff+jitter, deadline, retry budget, giới hạn số request đồng thời và phạm vi quota. Nếu thời gian đợi dài hơn ngân sách, **dừng hoặc lên lịch lại, không retry trước thời điểm server yêu cầu**. Với POST có side effect, cần idempotency, lưu kết quả và đối soát khi timeout vì không nhận response **không chứng minh thao tác thất bại**.

Cuối cùng, chỉ giảm tốc từng request chưa đủ để phòng retry storm trong hệ thống phân tán. SDK, gateway, service và worker cần một hợp đồng rõ về **ai retry, ở tầng nào, trong phạm vi quota nào và cách phát hiện lỗi**. Thiết kế đó vừa bảo vệ bên phục vụ khỏi quá tải, vừa giúp phía tiêu thụ hoạt động đáng tin cậy và giữ đúng ngữ nghĩa API.

**Tài liệu tham khảo:** [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) (`Retry-After`, `503`, `3xx`, tính idempotent của method); [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585) (`429` và `Retry-After` tùy chọn); [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111) (cache và header thời gian); [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457) (body lỗi); [RFC 9110 — HTTP-date và Date/Age](https://www.rfc-editor.org/rfc/rfc9110) (định dạng thời gian); [OpenAPI Specification](https://spec.openapis.org/oas/latest.html) (mô tả response headers); [IETF Internet-Draft — RateLimit header fields for HTTP, bản -12 tháng 11/2026](https://datatracker.ietf.org/doc/draft-ietf-httpapi-ratelimit-headers/12/) (tài liệu dự thảo, **chưa phải RFC** tại thời điểm biên soạn).
