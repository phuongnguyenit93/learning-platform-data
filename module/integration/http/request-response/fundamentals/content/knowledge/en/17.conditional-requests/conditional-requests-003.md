# Last-Modified và giới hạn độ chính xác thời gian

Khi client yêu cầu lại một tài nguyên, làm sao server biết có cần gửi toàn bộ dữ liệu lần nữa? Khi người dùng cập nhật một bản ghi dựa trên dữ liệu đã đọc từ trước, làm sao tránh ghi đè một thay đổi vừa được người khác thực hiện? Một cách kiểm tra trong HTTP là sử dụng **thời điểm sửa đổi cuối cùng**, được biểu diễn qua response field `Last-Modified` và các request fields có điều kiện như `If-Modified-Since`, `If-Unmodified-Since`.

Ví dụ, server có thể gửi `Last-Modified: Tue, 10 Nov 2026 09:00:00 GMT`. Client lưu mốc đó và sau này hỏi: “Tài nguyên đã đổi kể từ thời điểm này chưa?”. Nếu không đổi, một yêu cầu `GET` có điều kiện có thể nhận **`304 Not Modified`** thay vì tải lại toàn bộ representation. Nhưng nếu hai lần sửa xảy ra **trong cùng một giây**, mốc thời gian này không chắc phân biệt được chúng. Đó là giới hạn quan trọng của validator dựa trên thời gian.

Bài học thuộc chương **Yêu cầu có điều kiện** của phần HTTP request–response fundamentals. Ta sẽ đọc các cặp request/response, phân tích URL, method, status, fields, body, cache, byte range và kết nối; từ đó hiểu **khi nào thời gian có ích và khi nào cần ETag mạnh hơn**.

## 1. Last-Modified là gì?

`Last-Modified` là **response field** chứa thời điểm mà origin server tin rằng **biểu diễn được chọn (selected representation)** của tài nguyên đã được sửa đổi lần cuối. Nó là một **validator dựa trên thời gian**, được dùng để đánh giá yêu cầu HTTP có điều kiện.

Ví dụ một cặp HTTP/1.1 message:

**Request:**

```http
GET /guides/http HTTP/1.1
Host: docs.example.test
Accept: application/json

```

**Response:**

```http
HTTP/1.1 200 OK
Date: Tue, 10 Nov 2026 09:05:00 GMT
Last-Modified: Tue, 10 Nov 2026 09:00:00 GMT
Content-Type: application/json
Cache-Control: max-age=60
Content-Length: 16

{"title":"HTTP"}
```

Trong ví dụ:

| Thành phần | Giá trị | Cách hiểu |
| --- | --- | --- |
| Method + target | `GET /guides/http` | Client yêu cầu biểu diễn tài nguyên tại URI đích |
| `Host` | `docs.example.test` | Host/authority ở HTTP/1.1 |
| Status | `200 OK` | Request thành công; response gửi content |
| `Date` | `09:05:00 GMT` | Thời điểm phát sinh thông điệp theo ngữ nghĩa field `Date` |
| `Last-Modified` | `09:00:00 GMT` | Thời điểm server gắn cho lần sửa đổi cuối của biểu diễn được chọn |
| `Content-Type` | `application/json` | Dữ liệu trả về là representation có media type JSON |
| `Cache-Control` | `max-age=60` | Metadata về thời gian có thể coi response fresh theo quy tắc cache |
| `Content-Length` | `16` | Body của HTTP/1.1 response có đúng **16 byte ASCII** |

**Không nhầm `Date` với `Last-Modified`:** `Date` mô tả thời điểm thông điệp được phát sinh, còn `Last-Modified` mô tả thời điểm sửa đổi biểu diễn. Một tài liệu sửa lúc 09:00 vẫn có thể được trả trong response tạo lúc 09:05, 10:00 hoặc ngày hôm sau.

**Không phải response nào cũng phải có `Last-Modified`.** Server chỉ nên gửi field này khi có cơ sở thích hợp để xác định thời điểm sửa đổi. Nó không phải method, status, body, token xác thực hay timestamp của request từ client.

## 2. Cú pháp HTTP-date và độ phân giải theo giây

`Last-Modified` được biểu diễn bằng một **HTTP-date**. Bên gửi tạo ngày theo dạng IMF-fixdate của HTTP:

```text
Last-Modified: Tue, 10 Nov 2026 09:00:00 GMT
               └───────────────────────────┘
                   một HTTP-date
```

| Phần của giá trị | Ý nghĩa |
| --- | --- |
| `Tue` | Tên thứ trong tuần, viết tắt tiếng Anh |
| `10 Nov 2026` | Ngày, tháng và năm |
| `09:00:00` | Giờ, phút, **giây** |
| `GMT` | Mốc múi giờ của HTTP-date; không dùng tên múi giờ địa phương tùy ý |

Ví dụ trên dùng ngày **thứ Ba, 10/11/2026**, dưới định dạng HTTP-date; không nên thay phần `GMT` bằng `ICT`, `UTC+7` hay giờ địa phương khi tự tạo HTTP field.

**Điểm quan trọng nhất:** dạng thời gian này có **độ phân giải một giây**. Nó không mang phần nghìn giây hoặc nano giây, nên không thể tự phân biệt hai thay đổi diễn ra trong cùng một giây.

### 2.1. Mốc thời gian có độ phân giải một giây không phải đồng hồ phiên bản tuyệt đối

Giả sử hai lần cập nhật được lưu vào cơ sở dữ liệu:

| Sự kiện | Thời gian nội bộ giả định | Last-Modified được phát ra |
| --- | --- | --- |
| A ghi bản `v1` | `09:00:00.120 GMT` | `09:00:00 GMT` |
| B ghi bản `v2` | `09:00:00.780 GMT` | `09:00:00 GMT` |

Hai bản có thể **khác dữ liệu đáng kể** nhưng cùng hiện ra dưới một giá trị `Last-Modified`. Nếu một hệ thống chỉ so timestamp với độ phân giải một giây, nó có nguy cơ **không nhận ra thay đổi giữa hai lần ghi gần nhau**.

```mermaid
flowchart LR
    A["09:00:00.120 — ghi bản v1"] --> B["09:00:00.780 — ghi bản v2"]
    B --> C["Cả hai có thể hiện thành 09:00:00 GMT trong Last-Modified"]
```

Sơ đồ chỉ minh họa; server thật có thể sử dụng thời điểm lưu trữ hoặc cách tạo validator khác. **Không suy ra `Last-Modified` có độ chính xác mili giây chỉ vì cơ sở dữ liệu lưu timestamp mili giây.**

### 2.2. Đồng hồ sai lệch và timestamp không đáng tin

Trong hệ thống phân tán, các server có thể có đồng hồ không đồng bộ hoàn toàn. Tệp được sao chép qua máy khác có thể giữ thời gian sửa đổi cũ; bản ghi có thể được thay mới nhưng metadata thời gian không được cập nhật nhất quán. Các tình huống này làm giảm độ tin cậy của validator thời gian.

Theo nguyên tắc HTTP, origin server không nên tạo `Last-Modified` thể hiện thời điểm **sau thời điểm phát sinh response**; các quy tắc của RFC 9110 yêu cầu xử lý mốc sửa đổi trong tương lai theo thời điểm phát sinh thông điệp. Nhưng việc giá trị không ở tương lai **không bảo đảm** nó phát hiện được mọi thay đổi trong một giây.

Đối với client, cách an toàn là **dùng lại nguyên HTTP-date server đã gửi**, không tự lấy giờ hiện tại của máy client làm `If-Modified-Since`. Đồng hồ client có thể nhanh hoặc chậm hơn origin server.

## 3. Vai trò của Last-Modified trong conditional request

`Last-Modified` nằm ở **response**. Để biến mốc thời gian này thành một điều kiện, client đưa nó vào **request** qua những field khác nhau:

| Field | Chiều trao đổi | Câu hỏi về biểu diễn |
| --- | --- | --- |
| `Last-Modified` | Response | “Biểu diễn được chọn sửa đổi lần cuối khi nào?” |
| `If-Modified-Since` | Request | “Chỉ trả nội dung của `GET`/`HEAD` nếu biểu diễn đã sửa đổi **sau** mốc này” |
| `If-Unmodified-Since` | Request | “Chỉ thực hiện thao tác nếu biểu diễn **không bị sửa đổi sau** mốc này” |
| `Date` | Thường response | “Thông điệp được phát sinh lúc nào?” — không phải điều kiện request |

**Tên gần giống không có nghĩa chức năng giống nhau.** `If-Modified-Since` thường dùng để **tiết kiệm truyền tải khi đọc**; `If-Unmodified-Since` có thể dùng để **bảo vệ thao tác ghi**. Đảo lẫn hai field dễ tạo ra kết quả trái với ý định của client.

```mermaid
flowchart TD
    A["Client biết Last-Modified từ response trước"] --> B{"Mục đích lần gọi tiếp theo"}
    B -->|"Đọc lại"| C["GET + If-Modified-Since"]
    C --> D{"Biểu diễn đã sửa sau mốc đó?"}
    D -->|"Có"| E["Thông thường 200 + biểu diễn mới"]
    D -->|"Không"| F["304 Not Modified, không có body"]
    B -->|"Cập nhật khi bản cũ chưa đổi"| G["PUT/PATCH + If-Unmodified-Since"]
    G --> H{"Biểu diễn đã sửa sau mốc đó?"}
    H -->|"Có"| I["Thông thường 412, không thực hiện ghi"]
    H -->|"Không"| J["Có thể xử lý thao tác, còn xét điều kiện khác"]
```

Sơ đồ chỉ mô tả các trường hợp cơ bản. Trong thực tế, **thứ tự kiểm tra nhiều precondition, tình trạng tài nguyên, xác thực và kết quả xử lý thông thường** cũng ảnh hưởng đến status cuối cùng.

## 4. Conditional GET: dùng If-Modified-Since để giảm dữ liệu truyền

Giả sử client đã lưu JSON cùng `Last-Modified: Tue, 10 Nov 2026 09:00:00 GMT`. Sau khi bản lưu cần được xác thực lại, client gửi một request có điều kiện.

### 4.1. Client gửi request

```http
GET /guides/http HTTP/1.1
Host: docs.example.test
Accept: application/json
If-Modified-Since: Tue, 10 Nov 2026 09:00:00 GMT

```

Ý nghĩa: client hỏi origin server liệu **biểu diễn hiện tại đã thay đổi sau thời điểm đó hay chưa**. `If-Modified-Since` là điều kiện thích hợp cho `GET` hoặc `HEAD`. Nó không có nghĩa client đang đặt lịch tải lúc 09:00 và cũng không yêu cầu server trả dữ liệu được tạo đúng tại 09:00.

### 4.2. Trường hợp chưa sửa đổi: 304 Not Modified

```http
HTTP/1.1 304 Not Modified
Date: Tue, 10 Nov 2026 09:06:00 GMT
Last-Modified: Tue, 10 Nov 2026 09:00:00 GMT
Cache-Control: max-age=60

```

Response `304` **không có response body**. Client/cache có thể dùng **representation đã lưu phù hợp** sau khi cập nhật metadata theo quy tắc cache.

Chú ý ba điều:

1. **Status `304` không đồng nghĩa body JSON dài 0 byte.** Nó có nghĩa server không gửi lại representation content trong response xác thực lại.
2. `Last-Modified` ở response là **metadata**, không phải một dòng dữ liệu sau header.
3. Một `304` chỉ hữu ích để dùng lại content khi phía nhận có **bản đã lưu phù hợp**. Nếu không có bản lưu, không được tự parse response `304` thành `[]`, `{}` hoặc `null`.

### 4.3. Trường hợp đã sửa đổi: nhận biểu diễn mới

Giả sử tài liệu được sửa lúc `09:04:00 GMT`. Server có thể trả:

```http
HTTP/1.1 200 OK
Date: Tue, 10 Nov 2026 09:06:00 GMT
Last-Modified: Tue, 10 Nov 2026 09:04:00 GMT
Content-Type: application/json
Content-Length: 19

{"title":"HTTP v2"}
```

Byte body `{"title":"HTTP v2"}` dài **19 byte ASCII**. Server gửi representation data mới, và client cập nhật body cùng validator thời gian nếu chính sách lưu cho phép.

**Quy tắc đọc:** Điều kiện `If-Modified-Since` có ý nghĩa “đã sửa đổi **sau** mốc gửi lên” — **không phải** “đã sửa đổi sau hoặc bằng mốc”. Khi thời điểm sửa cuối bằng mốc request, trường hợp thông thường là **không bị sửa đổi sau mốc**.

### 4.4. Timeline trao đổi

```mermaid
sequenceDiagram
    participant C as Client/Cache
    participant S as Origin server
    C->>S: GET /guides/http
    S-->>C: 200 + Last-Modified 09:00 + JSON
    Note over C: Giữ body và validator nếu được phép cache
    C->>S: GET + If-Modified-Since 09:00
    alt Biểu diễn chưa đổi
        S-->>C: 304 + metadata, không có content
        Note over C: Dùng bản đã lưu phù hợp
    else Biểu diễn đã đổi
        S-->>C: 200 + Last-Modified mới + content mới
    end
```

## 5. Vì sao Last-Modified có thể bỏ sót một thay đổi?

Trong thực hành, **một giây có thể chứa nhiều giao dịch cập nhật**. Hãy xét một tài liệu được sửa lần thứ hai sau lần đầu chỉ 200 mili giây:

```text
09:00:00.200  Server lưu {"title":"HTTP"}
09:00:00.400  Client GET và nhận Last-Modified: 09:00:00 GMT
09:00:00.800  Server lưu {"title":"HTTP v2"}
09:00:01.100  Client GET + If-Modified-Since: 09:00:00 GMT
```

Nếu server dùng **chính timestamp độ phân giải giây** làm dấu hiệu duy nhất và cả hai bản được gắn `09:00:00 GMT`, hệ thống có nguy cơ xem bản mới là “không đổi” dù nội dung đã khác. Điều này cho thấy validator thời gian có thể **yếu hơn validator dựa trên phiên bản dữ liệu thực sự**.

Các nguyên nhân dễ gặp:

- **Độ phân giải một giây:** nhiều thay đổi trong một giây không được phân biệt trong HTTP-date.
- **Độ phân giải lưu trữ:** metadata hệ thống tệp hoặc database có thể còn thô hơn hoặc bị làm tròn.
- **Đồng hồ phân tán:** hai node tạo response và ghi dữ liệu có thể ghi nhận các thời điểm khác nhau.
- **Cập nhật không đi cùng metadata:** dữ liệu thay đổi nhưng Last-Modified chưa kịp hoặc không được cập nhật.
- **Nhiều representation:** JSON, HTML, các ngôn ngữ hoặc content coding có thể có vòng đời sửa đổi khác nhau.

**Kết luận thực hành:** Không dùng `Last-Modified` làm “số phiên bản tuyệt đối” để bảo vệ thao tác ghi có tần suất cao. Khi cần phát hiện cập nhật đồng thời chính xác, hãy ưu tiên **strong ETag** được origin quản lý đúng hoặc một cơ chế version/transaction phù hợp.

## 6. Last-Modified có phải luôn là weak validator không?

**Không thể mặc định mọi Last-Modified đều đủ mạnh để chứng minh hai biểu diễn giống byte.** Theo RFC 9110, một mốc thời gian khi dùng làm validator **thường được xem là yếu nếu không có bằng chứng để coi là mạnh**. Tuy nhiên, trong một số điều kiện cụ thể, Last-Modified **có thể được xem là strong validator**.

Ví dụ về loại bằng chứng có thể liên quan:

1. **Origin server biết chắc** biểu diễn không bị thay đổi hai lần trong cùng một giây đang xét, dựa trên cơ chế quản lý trạng thái của chính nó.
2. **Client/cache có thêm thông tin thời gian đáng tin** theo điều kiện của RFC, ví dụ mốc `Last-Modified` **sớm hơn `Date` ít nhất 60 giây** trong trường hợp chuẩn cho phép suy luận độ mạnh.

Ngưỡng **60 giây** này là một quy tắc suy luận theo tiêu chuẩn trong hoàn cảnh thích hợp, **không phải** lời khẳng định rằng mọi timestamp cách thời điểm hiện tại hơn 60 giây đều chắc chắn an toàn. Phải xét **mối quan hệ cụ thể giữa validator, Date, bản biểu diễn đã lưu và vai trò bên so sánh**.

| Nhận định | Đúng hay sai? | Giải thích |
| --- | --- | --- |
| “Last-Modified luôn chính xác tới mili giây” | **Sai** | HTTP-date có độ phân giải giây |
| “Last-Modified luôn là strong validator” | **Sai** | Cần bằng chứng đáp ứng điều kiện mạnh |
| “Last-Modified không bao giờ có thể là strong” | **Sai** | RFC cho phép suy luận mạnh trong một số trường hợp |
| “Một thời điểm cũ hơn 60 giây tự bảo đảm mọi race condition đã hết” | **Sai** | Không thay thế kiểm soát cập nhật đồng thời |
| “Strong ETag hữu ích hơn cho cập nhật cần kiểm soát phiên bản chính xác” | **Thường đúng** | Strong comparison của ETag giúp ràng buộc biểu diễn cụ thể |

Không tự tạo validator mạnh bằng cách thêm `W/`, bỏ `W/` hoặc sửa ngày trong client. Độ mạnh được xác định bởi **ngữ nghĩa và tính đáng tin của validator**, không bởi một thủ thuật định dạng.

## 7. If-Unmodified-Since: kiểm tra trước khi ghi

Mốc Last-Modified còn được dùng trong yêu cầu **chỉ thực hiện phương thức nếu biểu diễn không bị sửa đổi sau thời điểm đã biết**. Đây là mục đích của `If-Unmodified-Since`.

### 7.1. Ví dụ chỉnh sửa dựa trên phiên bản cũ

Client trước đó nhận:

```http
HTTP/1.1 200 OK
Last-Modified: Tue, 10 Nov 2026 09:00:00 GMT
Content-Type: application/json
Content-Length: 16

{"title":"HTTP"}
```

Client chỉnh sửa và gửi:

```http
PUT /guides/http HTTP/1.1
Host: docs.example.test
If-Unmodified-Since: Tue, 10 Nov 2026 09:00:00 GMT
Content-Type: application/json
Content-Length: 19

{"title":"HTTP v2"}
```

Ý nghĩa của `If-Unmodified-Since`: *“Chỉ thực hiện thao tác này nếu biểu diễn không có lần sửa đổi sau mốc tôi đã biết.”*

Nếu server thấy biểu diễn đã được cập nhật lúc `09:04:00 GMT`, điều kiện không thỏa và server thông thường trả:

```http
HTTP/1.1 412 Precondition Failed
Content-Length: 0

```

**`412`** cho biết một precondition đã thất bại; không phải thông báo rằng server không hiểu JSON, không phải `404` và cũng không phải lỗi kết nối. Server không thực hiện thao tác ghi vi phạm điều kiện, ngoại trừ những trường hợp đặc biệt được HTTP quy định cho yêu cầu đã được áp dụng.

### 7.2. Vì sao If-Unmodified-Since vẫn có thể không ngăn mọi lost update?

Nếu hai client cùng dựa trên timestamp `09:00:00 GMT` và có những lần ghi trong **cùng giây**, cả hai có thể vượt qua phép so sánh thời gian dù đang làm việc trên những trạng thái khác nhau, nếu server không có cơ chế kiểm tra mạnh hơn.

Trong hệ thống ứng dụng thực tế, việc **kiểm tra điều kiện và cập nhật dữ liệu** còn cần được thực hiện **nhất quán/nguyên tử** ở tầng lưu trữ. Nếu server kiểm tra timestamp, sau đó một giao dịch khác ghi, rồi request đầu mới ghi, vẫn có thể xảy ra **lost update**. HTTP định nghĩa ý nghĩa precondition chứ không tự thực thi transaction thay cơ sở dữ liệu.

### 7.3. Chọn If-Match với strong ETag khi cần chính xác hơn

Đối với API cập nhật thường xuyên, một luồng hữu ích là:

```text
GET /guides/http
→ 200 OK
  ETag: "guide-v8"

PUT /guides/http
If-Match: "guide-v8"
→ 204 No Content (nếu điều kiện khớp và cập nhật thành công)
→ 412 Precondition Failed (nếu điều kiện không khớp)
```

`If-Match` sử dụng **strong ETag comparison**. Khi được server quản lý đúng, nó giúp ràng buộc cập nhật với **phiên bản biểu diễn cụ thể**, thay vì chỉ với một mốc ngày có độ phân giải giây.

**Chú ý:** `If-Unmodified-Since` có vai trò hữu ích khi chưa có ETag phù hợp; đây không phải một field cần loại bỏ hoàn toàn. Cần chọn cơ chế theo **độ chính xác dữ liệu và rủi ro ghi đè** của ứng dụng.

## 8. Thứ tự ưu tiên khi có cả ETag và Last-Modified

Một request có thể vô tình hoặc có chủ đích gửi cả điều kiện ETag và điều kiện ngày. Server phải theo **thứ tự đánh giá precondition** của HTTP, không chọn tùy ý một điều kiện dễ xử lý hơn.

| Cặp field trong request | Quy tắc ưu tiên quan trọng |
| --- | --- |
| `If-None-Match` cùng `If-Modified-Since` | **Ưu tiên `If-None-Match`**; bỏ qua `If-Modified-Since` |
| `If-Match` cùng `If-Unmodified-Since` | **Ưu tiên `If-Match`**; bỏ qua `If-Unmodified-Since` |
| `If-Range` cùng `Range` | Áp dụng quy tắc chuyên biệt về tính hợp lệ của byte range và validator |

### 8.1. Ví dụ GET có cả hai field

```http
GET /guides/http HTTP/1.1
Host: docs.example.test
If-None-Match: "guide-v8"
If-Modified-Since: Tue, 10 Nov 2026 09:00:00 GMT

```

Nếu server hiện có ETag `"guide-v9"` nhưng mốc Last-Modified của hệ thống chưa phản ánh chính xác việc thay đổi, **không được lấy kết quả so ngày để thay thế ETag**: `If-Modified-Since` bị bỏ qua, và `If-None-Match` là điều kiện cần xét. Đây là một lý do quan trọng để ưu tiên dùng ETag khi origin hỗ trợ cả hai validator.

### 8.2. Ví dụ PUT có cả hai field

```http
PUT /guides/http HTTP/1.1
Host: docs.example.test
If-Match: "guide-v8"
If-Unmodified-Since: Tue, 10 Nov 2026 09:00:00 GMT
Content-Type: application/json
Content-Length: 19

{"title":"HTTP v2"}
```

Với trường hợp này, `If-Match` điều khiển phép kiểm tra ETag theo quy tắc áp dụng. `If-Unmodified-Since` bị bỏ qua khi `If-Match` xuất hiện, thay vì có hai cuộc so sánh độc lập và tự chọn kết quả.

Lưu ý thứ tự đánh giá còn phụ thuộc **request sẽ có kết quả gì nếu không có điều kiện** và các bước xử lý khác theo RFC 9110. Việc gửi precondition không cấp quyền truy cập nếu thiếu xác thực hoặc ủy quyền.

## 9. Last-Modified, cache freshness và Date: ba vấn đề khác nhau

Validator thường xuất hiện cùng các trường cache, nhưng **thời điểm sửa đổi cuối không đồng nghĩa thời hạn được lưu hoặc dùng lại**.

| Field | Vai trò chính | Câu hỏi |
| --- | --- | --- |
| `Last-Modified` | Validator và metadata biểu diễn | “Biểu diễn được sửa đổi lần cuối khi nào?” |
| `Date` | Thời điểm phát sinh message | “Response được tạo lúc nào?” |
| `Cache-Control: max-age=60` | Chỉ dẫn freshness | “Khi nào bản cache có thể còn fresh theo quy tắc?” |
| `Age` | Tuổi ước lượng của response trong cache | “Bản lưu đã bao nhiêu tuổi theo phép tính cache?” |
| `Expires` | Thời điểm hết fresh theo cơ chế ngày tuyệt đối | “Theo thông tin expiration, response hết fresh lúc nào?” |
| `ETag` | Validator theo entity tag | “Biểu diễn hiện tại có khớp tag đã biết không?” |

### 9.1. Cache còn fresh: không cần hỏi origin mỗi lần

Nếu cache có response hợp lệ với `Cache-Control: max-age=60` và chưa hết freshness theo quy tắc HTTP caching, nó **có thể tái sử dụng response mà không gửi conditional request**. Vì vậy việc client không thấy `304` không đồng nghĩa `Last-Modified` bị bỏ qua sai.

### 9.2. Cache đã stale: revalidation

Khi cần xác thực lại, cache có thể gửi `If-None-Match` hoặc `If-Modified-Since` dựa trên validator đã lưu. Nếu điều kiện phù hợp, `304` giúp tránh chuyển lại representation data. Nếu nội dung thay đổi, origin có thể trả `200` cùng body mới.

Trong một số trường hợp **không có freshness rõ ràng**, RFC 9111 cho phép cache tính **heuristic freshness** dựa trên metadata, trong đó có `Last-Modified`. Đây là **chính sách ước lượng có điều kiện**, không phải quy tắc “Last-Modified cách hiện tại 5 phút thì cache luôn fresh 5 phút”.

### 9.3. Vary và các biểu diễn được chọn

```http
HTTP/1.1 200 OK
Content-Type: text/html
Content-Language: vi
Vary: Accept-Language
Last-Modified: Tue, 10 Nov 2026 09:00:00 GMT
```

Khối này **chỉ minh họa response headers**, không phải response hoàn chỉnh có body. `Vary: Accept-Language` cho cache biết request fields nào ảnh hưởng đến việc chọn bản lưu phù hợp. Một URI có bản tiếng Việt và bản tiếng Anh **không nhất thiết chia sẻ cùng mốc sửa đổi hay cùng representation data**. Không lấy `Last-Modified` của biến thể bất kỳ để suy ra tất cả biến thể đều không thay đổi.

## 10. Last-Modified và byte range: cẩn thận với If-Range

Một client đang tải tệp lớn có thể muốn tiếp tục tải đúng phần byte còn thiếu. HTTP hỗ trợ `Range` và `If-Range` để tránh ghép những mảnh của **hai phiên bản biểu diễn khác nhau**.

Ví dụ representation đầy đủ là `HelloWorld` (**10 byte ASCII**), client đã có một phần và muốn lấy 5 byte đầu:

```http
GET /files/sample.txt HTTP/1.1
Host: files.example.test
Range: bytes=0-4
If-Range: Tue, 10 Nov 2026 09:00:00 GMT

```

Giả sử mốc ngày trong `If-Range` **đủ điều kiện được coi là strong validator** theo RFC và biểu diễn chưa thay đổi. Server có thể trả:

```http
HTTP/1.1 206 Partial Content
Content-Type: text/plain
Last-Modified: Tue, 10 Nov 2026 09:00:00 GMT
Content-Range: bytes 0-4/10
Content-Length: 5

Hello
```

`Content-Range` cho biết response gửi byte từ vị trí 0 đến 4 của biểu diễn dài 10 byte; `Content-Length: 5` là số byte body của response hiện tại.

**Ràng buộc rất quan trọng:** Client **không được tạo `If-Range` với HTTP-date yếu**. Nếu không có cơ sở xác định ngày đó là strong validator, hãy dùng **strong ETag** phù hợp trong `If-Range` hoặc tải lại representation đầy đủ theo phương án an toàn. Với `If-Range` dạng ETag, weak ETag (`W/"..."`) cũng không được sử dụng.

Nếu `If-Range` không khớp, server bỏ qua `Range` và xử lý `GET` như yêu cầu tải đầy đủ; response thường là `200 OK` và representation mới, **không phải `412` chỉ vì `If-Range` không khớp**.

## 11. HTTP/1.1, HTTP/2 và HTTP/3: ngữ nghĩa ngày không đổi

`Last-Modified`, `If-Modified-Since` và `If-Unmodified-Since` thuộc **ngữ nghĩa HTTP dùng chung** theo RFC 9110. Chúng không phụ thuộc vào việc request/response được tuần tự hóa dạng văn bản hay frame:

| Khía cạnh | HTTP/1.1 | HTTP/2 | HTTP/3 |
| --- | --- | --- | --- |
| Method/status | Request line và status line | Pseudo-header như `:method`, `:status` | Pseudo-header tương tự |
| `Last-Modified` | Field line trong header section, kết thúc CRLF | Field `last-modified` trong HEADERS block (HPACK) | Field `last-modified` trong HEADERS block (QPACK) |
| `If-Modified-Since` | Request field line | Request HEADERS | Request HEADERS |
| Response `304` | Không có message body | Không có response content | Không có response content |
| Body cho `200` | Theo HTTP/1.1 framing | DATA frames trên stream | DATA frames trên QUIC stream |
| Độ phân giải HTTP-date | **Giây** | **Giây** | **Giây** |

HTTP/1.1 sử dụng `CRLF`, `Content-Length` hoặc transfer coding như chunked khi phù hợp; HTTP/2 và HTTP/3 sử dụng các frame và stream. **Thay phiên bản không tự tăng độ chính xác của `Last-Modified` lên mili giây.**

Khi có CDN, reverse proxy hoặc gateway, phiên bản HTTP ở từng chặng có thể khác nhau. Cần đối chiếu các HTTP fields và status **thật sự được chuyển qua mỗi chặng**, cùng cache behavior của trung gian, thay vì giả định mọi vấn đề đều do HTTP/2 hoặc QUIC.

## 12. Thực hành với curl và Java HttpClient

Các địa chỉ dưới đây là **môi trường minh họa**. Lệnh chỉ chạy nếu bạn có API kiểm thử ở `localhost:8080` với dữ liệu và hành vi phù hợp.

### 12.1. Quan sát và xác thực lại bằng curl

```bash
# 1. Lấy response và kiểm tra Last-Modified, Date, ETag
curl --http1.1 -i -v http://localhost:8080/guides/http

# 2. Conditional GET bằng đúng HTTP-date mà server đã cung cấp
curl --http1.1 -i \
  -H 'If-Modified-Since: Tue, 10 Nov 2026 09:00:00 GMT' \
  http://localhost:8080/guides/http

# 3. Conditional PUT - chỉ làm trên dữ liệu thử nghiệm
curl --http1.1 -i -X PUT \
  -H 'If-Unmodified-Since: Tue, 10 Nov 2026 09:00:00 GMT' \
  -H 'Content-Type: application/json' \
  --data-binary '{"title":"HTTP v2"}' \
  http://localhost:8080/guides/http
```

- `-i` hiển thị response headers; `-v` thêm log thông tin request/response; `--http1.1` yêu cầu HTTP/1.1.
- Nếu bản hiện tại chưa đổi, ví dụ thứ hai có thể nhận `304`. Nếu đã đổi, có thể nhận `200` cùng representation mới.
- Ví dụ thứ ba có body JSON **19 byte ASCII**, và có thể nhận `412` nếu precondition không thỏa.
- Trên Windows PowerShell, nên gọi `curl.exe` và điều chỉnh cách viết dấu nháy theo shell thực tế.

Không tự thay HTTP-date bằng giờ hiện tại của máy để “thử mạnh hơn”; hãy lấy mốc do origin cung cấp. Khi chia sẻ trace, bỏ `Authorization`, cookie, token và dữ liệu nhạy cảm.

### 12.2. Java 11+: dùng lại nguyên giá trị Last-Modified

Ví dụ Java HttpClient dùng một lần `GET` để lấy validator thời gian, rồi gửi `GET` có điều kiện. Chương trình không giả định server bắt buộc trả `Last-Modified`.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;

public class LastModifiedExample {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newHttpClient(); // Java 11+
        URI uri = URI.create("http://localhost:8080/guides/http");

        HttpRequest firstRequest = HttpRequest.newBuilder(uri)
                .header("Accept", "application/json")
                .GET()
                .build();
        HttpResponse<String> first = client.send(
                firstRequest,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
        );

        if (first.statusCode() != 200) {
            System.out.println("GET ban dau: HTTP " + first.statusCode());
            return;
        }

        String lastModified = first.headers()
                .firstValue("Last-Modified")
                .orElse(null);
        if (lastModified == null) {
            System.out.println("Server khong cung cap Last-Modified.");
            return;
        }

        // Luu nguyen HTTP-date tu server, khong thay bang gio may client.
        HttpRequest conditionalRequest = HttpRequest.newBuilder(uri)
                .header("Accept", "application/json")
                .header("If-Modified-Since", lastModified)
                .GET()
                .build();
        HttpResponse<String> result = client.send(
                conditionalRequest,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
        );

        if (result.statusCode() == 304) {
            // Ban demo khong co cache that: khong parse body thanh JSON.
            System.out.println("Khong co body moi. Can dung ban da luu phu hop.");
        } else if (result.statusCode() == 200) {
            System.out.println("Nhan bieu dien: " + result.body());
        } else {
            System.out.println("HTTP " + result.statusCode());
        }
    }
}
```

**Giới hạn của ví dụ:** Chương trình chỉ minh họa field và status, **chưa cài đặt một HTTP cache hoàn chỉnh**. Để xử lý `304` trong ứng dụng thật, client phải có representation đã lưu tương ứng, xem xét `Cache-Control`, `Vary`, metadata, và không đọc `304` như một JSON document mới.

### 12.3. Phân biệt lỗi điều kiện với lỗi truyền tải

| Hiện tượng | Phạm vi cần kiểm tra |
| --- | --- |
| `304` không có JSON body | Ngữ nghĩa conditional GET/cache — bình thường khi phù hợp |
| `412` trên `PUT` | Precondition không thỏa, phải tải lại/giải quyết xung đột |
| `200` dù client gửi `If-Modified-Since` | Biểu diễn có thể đã đổi, điều kiện bị bỏ qua theo quy tắc, hoặc server xử lý khác theo bối cảnh |
| Client thấy `Last-Modified` lùi/nhảy bất thường | Metadata, clock skew, triển khai origin, các proxy/cache |
| JSON thiếu byte so với `Content-Length` | Lỗi framing hoặc kết nối, **không** phải lỗi độ chính xác của HTTP-date |
| Response bị reset trên HTTP/2/3 | Stream/transport, không tự suy ra validator đã đổi |

## 13. Các lỗi thiết kế cần tránh

| Sai lầm | Hậu quả tiềm ẩn | Cách đúng |
| --- | --- | --- |
| Dùng `Last-Modified` như version tăng sau mỗi lần ghi | Hai lần sửa trong một giây có thể giống timestamp | Dùng strong ETag/version kiểm soát đồng thời khi cần |
| Tự tạo `If-Modified-Since` bằng giờ client | Đồng hồ client khác origin, request có thể nhận kết quả không mong đợi | Giữ nguyên ngày server phát |
| Nghĩ `Date` là ngày sửa đổi cuối | Hiểu sai lý do server trả `304` | Phân biệt Date và Last-Modified |
| Đổi `09:00:00 GMT` thành ngày cục bộ không đúng chuẩn | Request field không đúng HTTP-date | Dùng IMF-fixdate với `GMT` |
| Gửi cả ETag và ngày rồi tự yêu cầu server áp dụng cả hai | Tính sai điều kiện | Theo ưu tiên `If-None-Match` / `If-Match` |
| Tự coi mọi Last-Modified là strong | Tải sai byte range hoặc bỏ sót thay đổi nhanh | Chỉ dùng như strong khi có cơ sở phù hợp RFC |
| Tạo `If-Range` bằng timestamp yếu | Có thể ghép byte từ hai biểu diễn khác nhau | Dùng strong validator hợp lệ hoặc tải toàn bộ |
| Thấy `304` thì thay cache bằng body rỗng | Mất biểu diễn đã lưu | Dùng lại bản đã lưu phù hợp |
| Dựa vào `If-Unmodified-Since` mà bỏ transaction | Race condition, lost update | Kiểm tra điều kiện và ghi nhất quán/nguyên tử |
| Coi `Last-Modified` là TTL | Cache sai freshness | Dùng `Cache-Control`, `Expires`, `Age` và RFC 9111 |

**Quy trình debug ngắn:** (1) xem URI/method; (2) ghi lại `Last-Modified` và `Date` ở response trước; (3) xác nhận request gửi đúng `If-Modified-Since` hoặc `If-Unmodified-Since`; (4) xem có `If-None-Match`/`If-Match` ưu tiên cao hơn không; (5) kiểm tra selected representation, cache và `Vary`; (6) xác minh status và body/framing; (7) nếu đang ghi, kiểm tra cơ chế transaction và version.

## 14. Bài tập tự kiểm tra có đáp án

**Câu 1.** `Last-Modified` xuất hiện ở request hay response? Nó mô tả điều gì?

**Đáp án:** Thường là **response field**. Nó nêu mốc thời gian server tin rằng **biểu diễn được chọn** được sửa đổi lần cuối.

**Câu 2.** `Date: Tue, 10 Nov 2026 09:05:00 GMT` và `Last-Modified: Tue, 10 Nov 2026 09:00:00 GMT` có mâu thuẫn không?

**Đáp án:** Không. Message có thể phát lúc 09:05 trong khi biểu diễn được sửa lần cuối lúc 09:00.

**Câu 3.** Hai lần ghi tại `09:00:00.120` và `09:00:00.780` có thể cùng HTTP-date không?

**Đáp án:** Có. HTTP-date có **độ phân giải theo giây**, nên mốc được gửi có thể không phân biệt hai thay đổi.

**Câu 4.** Client gửi `GET` kèm `If-Modified-Since` và biểu diễn chưa đổi sau mốc. Status thường là gì và có body không?

**Đáp án:** **`304 Not Modified`**, không có response content; bên nhận có thể dùng representation đã lưu phù hợp.

**Câu 5.** Client gửi `PUT` kèm `If-Unmodified-Since`, origin phát hiện biểu diễn đã sửa đổi sau mốc đó. Kết quả thường là gì?

**Đáp án:** **`412 Precondition Failed`**; thao tác ghi vi phạm điều kiện không được thực hiện theo quy tắc HTTP.

**Câu 6.** Nếu request có cả `If-None-Match` và `If-Modified-Since`, server phải xử lý thế nào?

**Đáp án:** **Ưu tiên `If-None-Match`** và bỏ qua `If-Modified-Since` theo thứ tự đánh giá precondition.

**Câu 7.** Nếu request có cả `If-Match` và `If-Unmodified-Since`, trường nào có hiệu lực ưu tiên?

**Đáp án:** **`If-Match`**; `If-Unmodified-Since` bị bỏ qua khi `If-Match` có mặt.

**Câu 8.** Last-Modified có phải luôn weak, không bao giờ strong?

**Đáp án:** Không. Mặc định cần thận trọng vì độ chính xác thời gian, nhưng trong **những điều kiện cụ thể** RFC cho phép coi validator thời gian là strong. Không được suy luận mạnh chỉ từ việc timestamp trông cũ.

**Câu 9.** Dùng một HTTP-date bất kỳ trong `If-Range` để tải tiếp byte range có an toàn không?

**Đáp án:** Không. HTTP-date trong `If-Range` phải đáp ứng điều kiện **strong validator**; nếu không, dùng strong ETag thích hợp hoặc tải lại toàn bộ.

**Câu 10.** `Cache-Control: max-age=60` có cùng nghĩa với `Last-Modified: ...` không?

**Đáp án:** Không. `max-age` là chỉ dẫn về **freshness**; `Last-Modified` là metadata/validator về **thời điểm sửa đổi**.

**Câu 11.** Vì sao một API cập nhật thường xuyên nên xem xét strong ETag thay vì chỉ `If-Unmodified-Since`?

**Đáp án:** Strong ETag có thể ràng buộc phiên bản cụ thể chính xác hơn, trong khi HTTP-date chỉ có độ phân giải một giây và có nguy cơ bỏ sót những cập nhật rất gần nhau.

**Câu 12.** Đổi HTTP/1.1 sang HTTP/3 có tự tăng độ phân giải Last-Modified không?

**Đáp án:** Không. **HTTP semantics không đổi theo phiên bản**: Last-Modified vẫn dùng HTTP-date; khác biệt nằm ở cách truyền HEADERS/DATA và stream.

## Ghi nhớ

- `Last-Modified` là **validator dựa trên thời điểm sửa đổi của selected representation**; khác với `Date` (thời điểm message) và `Cache-Control` (chỉ dẫn cache).
- HTTP-date có **độ phân giải giây**, nên nhiều lần cập nhật trong cùng một giây, clock skew hoặc metadata không đồng bộ có thể làm validator thời gian không đủ chính xác.
- `If-Modified-Since` trên `GET`/`HEAD` có thể trả **`304 Not Modified` không có content** để tránh gửi lại dữ liệu không đổi.
- `If-Unmodified-Since` giúp bảo vệ thao tác ghi; điều kiện thất bại thường trả **`412 Precondition Failed`**, nhưng vẫn phải thiết kế cập nhật nhất quán ở tầng lưu trữ.
- Khi có cả **ETag và ngày**, `If-None-Match` được ưu tiên so với `If-Modified-Since`; `If-Match` được ưu tiên so với `If-Unmodified-Since`.
- **Last-Modified thường yếu nhưng có thể được xem là mạnh trong những điều kiện chuẩn cho phép.** Khi cần byte range hoặc tránh lost update chính xác, ưu tiên **strong ETag** được quản lý đúng.
- HTTP/1.1, HTTP/2 và HTTP/3 **giữ cùng ngữ nghĩa validator**; cách mã hóa headers, body và stream thay đổi, còn độ phân giải HTTP-date vẫn là giây.

### Tài liệu chuẩn

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): §8.8.2 `Last-Modified` và độ mạnh validator, §13.1.3 `If-Modified-Since`, §13.1.4 `If-Unmodified-Since`, §13.2 về thứ tự precondition, §13.1.5 `If-Range`.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): freshness, heuristic expiration, revalidation, `Age` và `304`.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): header section, CRLF, message framing và body.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113) và [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): biểu diễn HTTP fields trong HEADERS và dữ liệu trong DATA frames/streams.
