# Phân biệt lỗi truyền tải, lỗi giao thức và lỗi nghiệp vụ

## 1. Một request thất bại không có nghĩa chỉ có một loại lỗi

Ứng dụng bán hàng gửi yêu cầu giữ ba sản phẩm trong kho. Sau vài giây, màn hình báo “Không thể giữ hàng”. Có ít nhất ba nguyên nhân hoàn toàn khác nhau:

- Mạng bị ngắt trước khi ứng dụng nhận được phản hồi. Ứng dụng **không biết chắc** yêu cầu đã được máy chủ xử lý hay chưa.
- Ứng dụng gửi nội dung không đúng định dạng mà API chấp nhận, ví dụ khai báo `Content-Type` không phù hợp. Máy chủ nhận được request nhưng từ chối ở lớp giao tiếp.
- Request được truyền đi và hiểu đúng, nhưng kho chỉ còn hai sản phẩm. Máy chủ **từ chối theo quy tắc nghiệp vụ** vì không đủ hàng.

Nếu gom cả ba thành một thông báo hoặc một cơ chế thử lại, ứng dụng có thể lặp đơn, che giấu lỗi lập trình hoặc gây thêm tải lên hệ thống. Trong tích hợp API, cần phân biệt:

1. **Lỗi truyền tải (transport error):** thông điệp không thể đi qua mạng hoặc không được nhận trọn vẹn và đáng tin cậy.
2. **Lỗi giao thức (protocol error):** phía gửi và nhận không trao đổi theo những quy tắc kỹ thuật hoặc định dạng giao tiếp đã thống nhất.
3. **Lỗi nghiệp vụ (business error):** thông điệp được hiểu và xử lý đủ để xác định yêu cầu không thỏa điều kiện nghiệp vụ.

Ba nhóm trên là **khung phân tích nguyên nhân**, không phải quy tắc gán cứng mỗi HTTP status vào một nhóm. Một dịch vụ có thể trả mã HTTP hợp lệ để báo lỗi từ hệ thống phụ thuộc, bảo mật hoặc lỗi nội bộ; các trường hợp này cần được gọi tên đúng theo nguyên nhân.

| Tiêu chí | Lỗi truyền tải | Lỗi giao thức / định dạng | Lỗi nghiệp vụ |
| --- | --- | --- | --- |
| Phần nào gặp vấn đề? | Kết nối, truyền nhận, timeout, TLS hoặc đường đi mạng | HTTP message, method, media type, cú pháp/biểu diễn request theo hợp đồng | Quy tắc nghiệp vụ, trạng thái tài nguyên, điều kiện thực hiện |
| Client có nhận HTTP response không? | Thường **không**, hoặc response bị gián đoạn/chưa hoàn chỉnh | Thường **có** phản hồi HTTP thể hiện từ chối hoặc lỗi giải mã | Thường **có** phản hồi HTTP và mã lỗi nghiệp vụ |
| Có thể suy ra server chưa xử lý không? | **Không**, nhất là khi request đã gửi và client mất phản hồi | Tùy điểm phát hiện và cam kết của API | Theo quy tắc nghiệp vụ được công bố; ví dụ không đủ hàng thì không tạo giữ hàng |
| Client nên làm gì đầu tiên? | Kiểm tra lỗi mạng/timeout; xác minh an toàn khi retry | Sửa request, phiên bản hoặc cách diễn giải giao thức | Điều chỉnh quyết định nghiệp vụ hoặc hướng dẫn người dùng |

## 2. Đặt lỗi vào đúng giai đoạn vòng đời request–response

Một lần gọi API qua HTTPS có nhiều bước: phân giải tên miền, kết nối, bắt tay TLS, gửi HTTP request, chuyển qua gateway hoặc proxy, xác thực và kiểm tra dữ liệu, thực thi nghiệp vụ, ghi trạng thái, gửi HTTP response và đọc/giải mã response ở phía client.

```mermaid
flowchart LR
    C["Client tạo request"] --> T["DNS / kết nối / TLS"]
    T --> H["HTTP server / gateway"]
    H --> V["Kiểm tra header, body, quyền"]
    V --> B["Thực hiện quy tắc nghiệp vụ"]
    B --> R["Đóng gói HTTP response"]
    R --> X["Client nhận và giải mã"]
    T -. "Mất kết nối, handshake lỗi" .-> ET["Lỗi truyền tải"]
    H -. "Message hoặc media type sai" .-> EP["Lỗi giao thức"]
    V -. "JSON sai định dạng" .-> EP
    B -. "Không đủ hàng, trạng thái không hợp lệ" .-> EB["Lỗi nghiệp vụ"]
    R -. "Body không đến trọn vẹn" .-> ET
```

Sơ đồ là mô hình khái niệm, không phải trình tự cứng của mọi triển khai. Gateway có thể xác thực trước khi đọc body; proxy có thể tự trả lỗi; việc giải mã JSON có thể xảy ra trong framework hoặc ứng dụng. **Một lỗi quan sát được ở client có thể bắt nguồn từ nhiều thành phần**. Phải xem thông tin thực tế trước khi kết luận.

### 2.1. Năm điểm ranh giới cần quan sát

| Giai đoạn | Client quan sát được | Điều có thể và không thể suy ra |
| --- | --- | --- |
| Chưa kết nối được: DNS, TCP, TLS | Exception kết nối, không có HTTP status tin cậy | Chưa trao đổi thành công với endpoint trong lần kết nối đó; không suy ra tình trạng nghiệp vụ từ lỗi này |
| Đã gửi request nhưng mất kết nối | Socket reset, timeout chờ phản hồi, kết nối bị đóng | **Không biết chắc** server có thực hiện tác dụng phụ hay chưa |
| Nhận được status và header | Ví dụ `415`, `409` hoặc `503` | Đường truyền đã chuyển được ít nhất phần đầu một HTTP response; phải xem ý nghĩa status và nguồn trả |
| Đang đọc body thì gián đoạn | Response thiếu bytes, lỗi giải mã do body dở dang | Có thể đã xảy ra hành vi phía server; response hiện tại chưa đủ để dựa vào |
| Đọc trọn response hợp lệ | HTTP status, header, body lỗi hoặc thành công | Có thể phân loại theo hợp đồng; vẫn không suy diễn thêm những bảo đảm ngoài hợp đồng |

**Phân biệt lỗi quan sát và nguyên nhân gốc:** client thấy timeout là một quan sát; nguyên nhân có thể do mạng, proxy, server quá tải hoặc tác vụ nghiệp vụ chậm. Log từ client, gateway và dịch vụ mới giúp xác định nơi phát sinh; việc phân loại cần phản ánh lớp đã phát hiện và nguyên nhân khi xác minh được.

## 3. Lỗi truyền tải: không có kết quả HTTP đủ tin cậy

Lỗi truyền tải xảy ra khi một phía không thiết lập hoặc duy trì được trao đổi qua mạng để nhận thông điệp đầy đủ. Các tình huống tiêu biểu:

| Tình huống | Dấu hiệu ở client | Điều cần chú ý |
| --- | --- | --- |
| Không phân giải được tên miền | DNS lookup failure | Sai tên miền/cấu hình hoặc DNS có vấn đề; thường không ích gì khi retry liên tục không giới hạn |
| Không kết nối TCP được | Connection refused, connect timeout | Server không nghe cổng, mạng chặn, định tuyến lỗi hoặc quá tải |
| Không hoàn tất bắt tay TLS | Chứng chỉ không hợp lệ, lỗi xác minh hostname, lỗi handshake | Có thể là sai cấu hình hoặc vấn đề an toàn; **không bỏ qua kiểm tra chứng chỉ** chỉ để request thành công |
| Kết nối bị đặt lại sau khi gửi request | Connection reset, broken pipe | Không biết chắc request đã được xử lý đến đâu |
| Chờ phản hồi quá thời hạn client đặt | Read timeout, deadline exceeded | Server có thể vẫn đang thực hiện hoặc đã hoàn thành |
| Response đang đọc bị cắt | Incomplete response body, connection closed | Có thể đã nhận status, nhưng không có response hoàn chỉnh để phân tích |

Ở đây `connect timeout` và `read timeout` có giá trị chẩn đoán khác nhau. Lỗi kết nối xảy ra trước khi gửi request qua kết nối đó; lỗi lúc chờ phản hồi có thể xuất hiện **sau khi server đã ghi dữ liệu**. Tuy nhiên, hạ tầng trung gian có thể thực hiện nhiều lần thử hoặc dùng kết nối được tái sử dụng, nên không dùng một chuỗi thông báo lỗi để bảo đảm toàn bộ chuỗi hệ thống chưa có tác dụng phụ.

### 3.1. Timeout là giới hạn chờ của bên gọi, không phải kết quả nghiệp vụ

Ví dụ ứng dụng gửi:

```http
POST /v1/inventory-reservations HTTP/1.1
Host: inventory.example.test
Authorization: Bearer <access-token>
Idempotency-Key: reserve-ORD-5831-01
Content-Type: application/json

{
  "orderId": "ORD-5831",
  "sku": "SKU-1024",
  "quantity": 3
}
```

Giả sử client chờ tối đa 2 giây và gặp timeout. Có thể server **chưa nhận request**, đã nhận nhưng chưa xử lý, đã tạo giữ hàng rồi phản hồi bị mất, hoặc vẫn đang xử lý. Vì vậy:

> **Timeout không đồng nghĩa giao dịch thất bại và cũng không xác nhận giao dịch thành công.**

Nếu client lập tức gửi lại `POST` bằng **một ý định mới**, hệ thống có thể tạo hai lượt giữ hàng. Bên tiêu thụ cần cơ chế an toàn như idempotency key hoặc tra cứu kết quả qua `orderId`/mã tác vụ được hợp đồng hỗ trợ. Phần thiết kế lại các lần thử được trình bày ở mục 7.

### 3.2. Chú ý lỗi do trình duyệt hoặc chính client tạo ra

Một lời gọi từ trình duyệt có thể thất bại do **chính sách CORS** dù máy chủ vẫn trả HTTP response cho request mạng. Trình duyệt không cho mã JavaScript đọc phản hồi không được phép, và lỗi đôi khi được hiển thị tương tự lỗi mạng. CORS là chính sách truy cập của trình duyệt tại ranh giới origin; đừng kết luận dịch vụ phía sau đã chết chỉ từ thông báo “Failed to fetch”.

Tương tự, client chủ động hủy request bằng `AbortController` hoặc đóng ứng dụng tạo lỗi hủy/abort; nguyên nhân là phía gọi không còn chờ nữa. Server không nhất thiết đã hủy tác vụ tương ứng. Cần ghi nhận rõ **client cancellation** và **deadline** trong quan sát sự cố.

## 4. Lỗi giao thức: hai bên không diễn giải thông điệp theo cùng quy tắc

Giao thức HTTP định nghĩa phương thức, URI, header, message framing và mã trạng thái. Hợp đồng API bổ sung định dạng nội dung (như JSON), phiên bản biểu diễn, quy tắc request/response và các kiểu dữ liệu. Nhóm lỗi ở ranh giới này gồm hai tình huống:

1. **Vi phạm hoặc không xử lý được quy tắc HTTP:** HTTP request malformed, header không hợp lệ, phương thức không được hỗ trợ, media type không được chấp nhận.
2. **Vi phạm cấu trúc biểu diễn đã công bố:** JSON sai cú pháp, thiếu trường bắt buộc, kiểu dữ liệu không hợp lệ hoặc phản hồi không khớp schema đã cam kết.

Một số tài liệu gọi nhóm thứ hai là **lỗi kiểm tra đầu vào/hợp đồng**, thay vì “lỗi giao thức HTTP” theo nghĩa hẹp. Khi thiết kế và giám sát, nên tách hai loại nhỏ này để tìm nguyên nhân chính xác; trong bài, chúng cùng nằm ở **ranh giới diễn giải thông điệp**, trước khi xét điều kiện nghiệp vụ.

### 4.1. Ví dụ request từ chối do giao thức/định dạng

Giả sử API chỉ nhận JSON nhưng phía gọi gửi:

```http
POST /v1/inventory-reservations HTTP/1.1
Host: inventory.example.test
Content-Type: text/plain

orderId=ORD-5831&sku=SKU-1024&quantity=3
```

Một phản hồi phù hợp có thể là:

```http
HTTP/1.1 415 Unsupported Media Type
Content-Type: application/json

{
  "error": {
    "code": "UNSUPPORTED_MEDIA_TYPE",
    "message": "Endpoint chỉ chấp nhận application/json"
  }
}
```

Nếu `Content-Type` là `application/json` nhưng body là `{"quantity":`, server thường trả `400 Bad Request` vì JSON sai cú pháp. Nếu JSON hợp lệ nhưng `quantity` được gửi là chuỗi thay vì số nguyên, có thể trả `400` hoặc `422 Unprocessable Content` tùy quy ước của API. Mã cụ thể phải được công bố trong hợp đồng; không có quy tắc phổ quát “sai schema nhất định là 422”.

| Tình huống | HTTP status thường gặp | Bản chất |
| --- | --- | --- |
| HTTP message không đúng cấu trúc có thể xử lý | `400 Bad Request` | Yêu cầu không đúng cú pháp hoặc khung giao tiếp |
| Gọi phương thức chưa được hỗ trợ cho tài nguyên | `405 Method Not Allowed` | Method không phù hợp; HTTP yêu cầu server cung cấp header `Allow` trong phản hồi 405 |
| `Content-Type` request không được endpoint chấp nhận | `415 Unsupported Media Type` | Định dạng nội dung gửi đi không phù hợp |
| Không thể tạo biểu diễn đáp ứng `Accept` | `406 Not Acceptable` | Không tìm được dạng response phù hợp yêu cầu đàm phán nội dung; hành vi có thể tùy server |
| Body vượt giới hạn cấu hình | `413 Content Too Large` | Giới hạn kích thước nội dung request |
| Header quá lớn | `431 Request Header Fields Too Large` | Giới hạn trường header của request |
| JSON sai cú pháp hoặc thiếu trường được yêu cầu | Thường `400` | Sai biểu diễn/hợp đồng đầu vào; có thể đặt quy ước khác phù hợp |

Điểm mấu chốt: khi server trả `415` cùng một JSON lỗi hợp lệ, **HTTP đã hoạt động**. Lỗi nằm ở cách client sử dụng giao thức hoặc hợp đồng, không phải do mạng không chuyển được request.

### 4.2. Phản hồi sai hợp đồng cũng là lỗi

Không chỉ phía gọi có thể tạo lỗi định dạng. Bên cung cấp có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"reservationId": "RSV-9027", "reservedQuantity": "3"}
```

Nếu hợp đồng quy định `reservedQuantity` phải là số nguyên, trường `"3"` là **lỗi tương thích biểu diễn do provider**. Client không nên lặng lẽ coi mọi giá trị chuỗi là số nếu hợp đồng không cho phép; làm vậy có thể che mất việc triển khai server sai. Tùy độ quan trọng, client có thể ghi nhận lỗi giải mã/validation, sử dụng phương án dự phòng an toàn và báo cho đội cung cấp.

Một ví dụ khác là phản hồi `204 No Content` nhưng client vẫn cố đọc JSON bắt buộc. Nếu hợp đồng thực sự cho phép `204`, **client phải xử lý phản hồi không có body**; ngược lại, nếu API luôn cam kết trả body khi thành công mà trả `204` bất ngờ thì đó là thay đổi hành vi/response cần xem xét.

### 4.3. Không đồng nhất “HTTP status 4xx” với “lỗi giao thức”

- `401 Unauthorized` là tín hiệu HTTP về **thiếu xác thực hợp lệ**; nguyên nhân có thể do credential hết hạn hoặc cấu hình. Nó không chứng minh HTTP message sai cú pháp.
- `403 Forbidden` biểu thị **không được phép thực hiện thao tác** dù server hiểu request; đây là lỗi truy cập/chính sách quyền.
- `404 Not Found` có thể phản ánh tài nguyên không tồn tại hoặc chính sách không tiết lộ tài nguyên; không nhất thiết là URL sai.
- `409 Conflict` có thể phản ánh xung đột trạng thái nghiệp vụ hoặc xung đột khi dùng khóa chống trùng.
- `429 Too Many Requests` phản ánh chính sách giới hạn lưu lượng; đây là một loại từ chối ở lớp vận hành/hợp đồng, không phải bằng chứng message bị sai định dạng.

**Mã trạng thái là tín hiệu giao tiếp; nguyên nhân phân loại phải dựa vào ngữ nghĩa trong hợp đồng và vị trí lỗi.**

## 5. Lỗi nghiệp vụ: request hợp lệ nhưng không đáp ứng điều kiện để thực hiện

Lỗi nghiệp vụ xảy ra khi máy chủ hiểu yêu cầu và đánh giá được quy tắc miền nghiệp vụ, nhưng không thể hoặc không được thực hiện kết quả mà bên gọi mong muốn.

Với API giữ hàng:

- SKU và kho tồn tại nhưng số lượng sẵn có nhỏ hơn lượng yêu cầu.
- Đơn đã bị hủy nên không thể giữ thêm hàng.
- Lượt giữ hàng đã hết hạn nên không thể xác nhận.
- Người dùng yêu cầu hoàn tiền ngoài thời hạn cho phép.
- Một chương trình khuyến mãi không áp dụng với loại khách hàng hoặc thời điểm đó.

Ví dụ: client yêu cầu giữ 3 sản phẩm, kho chỉ còn 2. Server trả:

```http
HTTP/1.1 409 Conflict
Content-Type: application/json
X-Request-Id: req-a731

{
  "error": {
    "code": "INSUFFICIENT_STOCK",
    "message": "Không đủ tồn khả dụng để giữ 3 sản phẩm",
    "requestId": "req-a731",
    "details": {
      "requestedQuantity": 3,
      "availableQuantity": 2
    }
  }
}
```

Trong **hợp đồng minh họa** này, `409 INSUFFICIENT_STOCK` đồng nghĩa với **không tạo lượt giữ hàng mới**. Đó là cam kết quan sát được mà bên gọi dựa vào. Nếu cần bảo vệ thông tin tồn kho, API có thể không trả `availableQuantity` cho mọi đối tượng; quyền thấy chi tiết lỗi cũng là một phần hợp đồng.

Các lỗi nghiệp vụ không nhất thiết là sự cố kỹ thuật: hệ thống có thể hoạt động chính xác khi từ chối giữ hàng thiếu tồn. Client nên cung cấp phương án thay thế, chẳng hạn giảm số lượng, đổi kho hoặc thông báo hết hàng, **không retry liên tục cùng request**.

### 5.1. Phân biệt validation cú pháp và validation nghiệp vụ

| Request | Đánh giá | Ví dụ phản hồi |
| --- | --- | --- |
| `quantity: "ba"` thay vì số nguyên | Sai kiểu dữ liệu/biểu diễn | `400 INVALID_REQUEST` |
| `quantity: 0` khi hợp đồng yêu cầu số dương | Sai miền giá trị đầu vào | `400` hoặc `422` theo quy ước đã công bố |
| `quantity: 3`, kho chỉ còn 2 | Đầu vào đúng định dạng, **xung đột nghiệp vụ** | `409 INSUFFICIENT_STOCK` |
| `quantity: 3`, đơn đã hủy | Xung đột trạng thái nghiệp vụ | `409 ORDER_CANCELLED` |
| `quantity: 3`, đủ hàng và đủ quyền | Đạt điều kiện nghiệp vụ | `201 Created` kèm mã giữ hàng |

Không nên dựa vào mỗi số HTTP để kết luận loại lỗi. Mã nghiệp vụ ổn định như `INSUFFICIENT_STOCK` hoặc `ORDER_CANCELLED` giúp ứng dụng quyết định hành vi phù hợp; chuỗi `message` dành cho người đọc có thể thay đổi ngôn ngữ và cách diễn đạt.

## 6. Những lỗi hợp lệ qua HTTP nhưng không thuộc ba nhóm một cách đơn giản

Để phân tích chính xác, phải nhận biết các trường hợp **lỗi kỹ thuật phía server hoặc hạ tầng** được báo bằng một HTTP response hợp lệ:

| HTTP status | Tín hiệu thường gặp | Không nên kết luận |
| --- | --- | --- |
| `500 Internal Server Error` | Máy chủ lỗi bất ngờ khi xử lý | “Client gửi sai giao thức” hoặc “nghiệp vụ đã từ chối hợp lệ” |
| `502 Bad Gateway` | Gateway/proxy nhận phản hồi không hợp lệ từ upstream | “Client không kết nối mạng được”; client có thể đã nhận response HTTP hoàn chỉnh từ gateway |
| `503 Service Unavailable` | Dịch vụ tạm không sẵn sàng/quá tải/bảo trì | “Request chắc chắn chưa có tác dụng phụ” |
| `504 Gateway Timeout` | Gateway/proxy không nhận response kịp từ upstream | “Server nghiệp vụ chắc chắn chưa thực hiện request” |
| `429 Too Many Requests` | Chính sách quota/rate limit đang từ chối | “Cần gửi lại ngay” |

Các mã này thường thuộc **lỗi vận hành, khả dụng hoặc phụ thuộc dịch vụ**. Chúng được **biểu đạt bằng giao thức HTTP hợp lệ**. Khi phân loại trong hệ thống giám sát, có thể thêm nhóm `server/infrastructure` để tránh ép mọi `5xx` thành “lỗi giao thức”.

Đặc biệt, `504` là timeout **theo góc nhìn của gateway**; upstream có thể đang xử lý hoặc đã ghi trạng thái nhưng không kịp gửi response qua gateway. Với thao tác ghi, cần cơ chế xác định kết quả trước khi thử lại. Header `Retry-After`, nếu được cung cấp và phù hợp, cho biết thời gian server đề xuất client chờ, nhưng không biến một thao tác không idempotent thành thao tác retry an toàn.

## 7. Quyết định xử lý lỗi: retry hay sửa request?

Thử lại (*retry*) chỉ hữu ích khi nguyên nhân có thể tạm thời **và** việc gửi lại không gây tác dụng phụ không mong muốn. Hai điều kiện này phải được xét **độc lập**:

1. **Khả năng hồi phục:** sự cố có thể hết sau một khoảng chờ không? Ví dụ 503 do quá tải khác 415 do sai Content-Type.
2. **Tính an toàn khi gọi lại:** nếu request trước thực sự đã được xử lý, gửi lại có tạo kết quả sai không?

| Tình huống quan sát | Hướng xử lý ưu tiên | Retry? |
| --- | --- | --- |
| Sai DNS cố định hoặc sai hostname | Kiểm tra cấu hình; cảnh báo đội vận hành | Không retry dồn dập |
| TLS certificate/hostname validation lỗi | Sửa chứng chỉ, cấu hình hoặc tin cậy; không bỏ xác minh TLS | Không retry vô hạn hoặc bỏ qua TLS |
| Mất kết nối/read timeout với `GET` chỉ đọc | Có thể thử lại có giới hạn, timeout và backoff | Thường được, vì `GET` theo hợp đồng an toàn/idempotent |
| Timeout sau `POST` tạo giữ hàng | Dùng cùng idempotency key trong thời hạn; hoặc tra cứu kết quả trước | Chỉ khi hợp đồng hỗ trợ an toàn |
| `400`, `405`, `406`, `415` do request sai | Sửa phương thức, header, body hoặc cách đàm phán | Không lặp y nguyên liên tục |
| `401` hoặc `403` | Kiểm tra luồng xác thực/quyền, xin quyền hợp lệ khi cần | Không xem là lỗi mạng tạm thời |
| `409 INSUFFICIENT_STOCK` | Giảm số lượng, đổi kho hoặc đề xuất phương án khác | Không retry y nguyên ngay |
| `429` hoặc `503` có `Retry-After` | Xem xét chờ và retry giới hạn nếu thao tác an toàn | Có điều kiện |
| `502`/`504` cho request ghi | Đối chiếu trạng thái hoặc idempotency trước | Có điều kiện; tránh tạo tác dụng phụ trùng |
| Provider trả body sai schema | Ghi nhận vi phạm hợp đồng, xử lý fallback an toàn | Retry không phải cách sửa sai mặc định |

### 7.1. Retry đồng bộ và idempotency key

Giả sử API công bố quy tắc sau cho `POST /v1/inventory-reservations`:

- Client gửi `Idempotency-Key` duy nhất cho **một ý định giữ hàng**.
- Trong 24 giờ kể từ lần xử lý đầu tiên, cùng danh tính gọi, cùng endpoint, cùng key và cùng payload sẽ **không tạo lượt giữ hàng thứ hai**; server trả lại kết quả đã lưu theo cách hợp đồng quy định.
- Dùng cùng key với payload khác bị từ chối bằng mã lỗi được công bố, ví dụ `409 IDEMPOTENCY_KEY_CONFLICT`.
- Sau khi key hết hiệu lực, client phải đối chiếu trạng thái qua một cơ chế tra cứu thay vì mặc định gửi lại là an toàn.

Đây là **thiết kế minh họa**, không phải quy tắc mặc định của HTTP hay mọi API sử dụng header `Idempotency-Key`.

```mermaid
sequenceDiagram
    participant C as Client
    participant G as API Gateway
    participant S as Inventory Service
    C->>G: POST giữ hàng, key=K
    G->>S: Chuyển request
    S->>S: Tạo giữ hàng RSV-9027
    S-->>G: 201 Created
    G--xC: Mất phản hồi trên mạng
    Note over C: Timeout, chưa biết tác dụng phụ
    C->>G: POST giống hệt, key=K
    G->>S: Chuyển request
    S-->>G: Kết quả đã lưu, không tạo lần hai
    G-->>C: Kết quả tương ứng với key=K
```

Sơ đồ nhấn mạnh rằng **client không biết kết quả chỉ từ lần timeout đầu tiên**. Cơ chế chống trùng phải được **server triển khai đúng và đủ**; chỉ thêm header ở phía gọi không tự tạo ra bảo đảm an toàn.

### 7.2. Backoff, giới hạn và deadline

Đối với những lỗi được phép thử lại, nên dùng:

- **Số lần retry hữu hạn**; tránh vòng lặp vô tận.
- **Backoff** (thời gian chờ tăng dần), có thể thêm ngẫu nhiên (*jitter*) để nhiều client không đồng loạt gửi lại.
- **Deadline tổng** cho cả quy trình, ngoài timeout của từng lần gọi.
- **Retry budget** hoặc giới hạn số request bổ sung để bảo vệ hệ thống đang quá tải.
- **Tôn trọng `Retry-After`** nếu server công bố và chỉ dẫn phù hợp.

Ví dụ một request 2 giây có ba lần thử có thể vượt thời gian chờ tổng mà màn hình cho phép. Kế hoạch retry phải phù hợp mục tiêu trải nghiệm, độ trễ dịch vụ và mức chấp nhận rủi ro nghiệp vụ. Không nên tự nâng thời gian chờ vô hạn chỉ để giảm số lỗi hiển thị.

## 8. Mẫu phân loại lỗi ở phía client

Một ứng dụng cần tách **lỗi gọi mạng**, **HTTP response lỗi**, **lỗi giải mã/vi phạm schema** và **lỗi nghiệp vụ có cấu trúc**.

Mã giả sau minh họa trình tự, không phụ thuộc framework:

```text
function callApi(request):
    try:
        response = sendAndReceiveHttp(request)
    catch NetworkOrTimeoutError:
        return TRANSPORT_UNKNOWN_OUTCOME

    if response.bodyIsTruncated:
        return INCOMPLETE_RESPONSE_UNKNOWN_OUTCOME

    if not response.matchesExpectedRepresentationRules:
        return PROTOCOL_OR_CONTRACT_ERROR

    if response.status indicates successful result:
        return SUCCESS(response.data)

    if response.status indicates known business refusal
       and response.error.code is documented:
        return BUSINESS_ERROR(response.error.code, response.error.details)

    if response.status indicates authentication or authorization failure:
        return ACCESS_ERROR(response.status)

    if response.status indicates temporary server/gateway failure:
        return SERVER_OR_DEPENDENCY_ERROR(response.status)

    return UNKNOWN_HTTP_ERROR(response.status)
```

Trong triển khai thực tế, cần xử lý cả `204 No Content` (không có body), `202 Accepted` (đã nhận yêu cầu nhưng có thể chưa hoàn tất), content type, giới hạn kích thước, encoding và schema khác nhau theo status. Trạng thái `202` không được tự động hiển thị là “nghiệp vụ đã hoàn tất” nếu hợp đồng mô tả xử lý bất đồng bộ.

### 8.1. Ví dụ cụ thể với JavaScript `fetch`

Một điểm dễ nhầm: với `fetch` của trình duyệt, HTTP response `404` hoặc `503` **thường vẫn làm Promise resolve** thành một đối tượng `Response`. `fetch` reject trong các trường hợp như lỗi mạng, hủy request hoặc một số lỗi thiết lập request. Do đó, cần kiểm tra `response.ok` và `response.status` riêng, thay vì xem mọi exception như lỗi nghiệp vụ.

```javascript
async function getOrder(orderId, signal) {
  let response;
  try {
    response = await fetch(
      "/v1/orders/" + encodeURIComponent(orderId),
      { headers: { Accept: "application/json" }, signal }
    );
  } catch (err) {
    // Mạng, abort hoặc lỗi thiết lập request; chưa có HTTP response đủ dùng.
    return { kind: "transport-or-client", cause: err };
  }

  let data;
  try {
    // Ví dụ giả định endpoint này luôn trả JSON khi có body.
    data = response.status === 204 ? null : await response.json();
  } catch (err) {
    // Có HTTP response, nhưng body không đọc/giải mã đúng.
    return { kind: "invalid-response", status: response.status, cause: err };
  }

  if (response.ok) {
    return { kind: "success", status: response.status, data };
  }
  if (response.status === 404 && data?.error?.code === "ORDER_NOT_FOUND") {
    return { kind: "business", code: "ORDER_NOT_FOUND" };
  }
  return { kind: "http-error", status: response.status, data };
}
```

Đây là ví dụ về **phân biệt kênh lỗi**, chưa phải HTTP client hoàn chỉnh: chưa xác thực schema response, kiểm tra `Content-Type`, giới hạn body hay thiết kế retry. Nếu `response.json()` thất bại, nguyên nhân có thể là JSON sai, body trống không mong đợi hoặc luồng đọc bị ngắt; log và phân loại chi tiết cần dựa vào lỗi thực tế.

## 9. Ghi nhận lỗi đúng lớp để điều tra và vận hành

Một hệ thống tốt cần phân biệt lỗi theo góc nhìn của **client, gateway và service**:

| Thành phần | Nên ghi gì? | Để làm rõ điều gì? |
| --- | --- | --- |
| Client | Tên thao tác, request ID nếu đã nhận, thời gian bắt đầu/kết thúc, loại exception, timeout, status, mã lỗi hợp đồng | Bên gọi có HTTP response hay không? |
| Gateway/proxy | Phương thức, route, upstream được chọn, status trả client, thời gian chờ upstream, số lần retry do gateway thực hiện nếu có | Lỗi xuất hiện trước hay sau khi gateway chuyển request? |
| Service | Correlation/request ID, kết quả kiểm tra đầu vào, kết quả nghiệp vụ, mã lỗi nội bộ đã kiểm soát, thay đổi trạng thái thực tế | Request có được thực thi? Có tác dụng phụ hay không? |

Với dịch vụ nhiều tầng, chuẩn hóa một mã liên hệ như `X-Request-Id` hoặc ngữ cảnh trace tương thích hệ thống giúp nối log. Nhưng **request ID không phải bằng chứng duy nhất về một giao dịch**: cần đối chiếu thêm ID đơn, ID lượt giữ và thông tin nguồn dữ liệu có thẩm quyền, tùy quyền truy cập.

Không ghi nguyên access token, mật khẩu, thông tin thẻ hoặc toàn bộ payload nhạy cảm vào log chỉ để điều tra. Với mã lỗi nghiệp vụ, phần mô tả có thể cung cấp thông tin hữu ích nhưng không nên tiết lộ chi tiết nội bộ cho client không có quyền.

### 9.1. Đo đúng chỉ số

Ví dụ với endpoint giữ hàng:

- **Transport failure rate** ở client: tỷ lệ lời gọi không nhận được HTTP response hoàn chỉnh, phân biệt timeout, abort và lỗi kết nối.
- **Protocol/schema error rate:** tỷ lệ request bị từ chối vì cú pháp, media type, schema; nên nhóm theo phiên bản consumer để phát hiện client lỗi triển khai.
- **Business refusal rate:** tỷ lệ từ chối theo nguyên nhân như thiếu tồn, đơn đã hủy; không mặc định xem tăng lỗi nghiệp vụ là giảm độ ổn định kỹ thuật.
- **Server/gateway failure rate:** tỷ lệ `5xx` hoặc lỗi phụ thuộc, kèm độ trễ, tải, timeout và chỉ báo tình trạng upstream.
- **Latency và completion rate:** đo thời gian và kết quả nghiệp vụ, đặc biệt khi có xử lý bất đồng bộ.

Một tỷ lệ `409 INSUFFICIENT_STOCK` cao trong đợt khuyến mãi có thể phản ánh nhu cầu vượt hàng tồn, chứ không nhất thiết là server gặp sự cố. Ngược lại, tỷ lệ `503` tăng đột biến là dấu hiệu cần kiểm tra khả năng phục vụ. Định nghĩa SLI/SLO cần phân biệt rõ các trường hợp trước khi tổng hợp số liệu.

## 10. Các nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng hơn |
| --- | --- |
| “Cứ gặp timeout là server chưa xử lý.” | Timeout chỉ nói client không có kết quả trong giới hạn chờ; server có thể đã thực hiện tác dụng phụ. |
| “Mọi mã 4xx đều là lỗi giao thức.” | `403` là quyền, `409` có thể là nghiệp vụ, `429` là giới hạn sử dụng. |
| “Mọi mã 5xx đều là lỗi truyền tải.” | `500`/`503`/`504` thường là HTTP response hợp lệ báo lỗi server/gateway. |
| “HTTP 200 là chắc chắn nghiệp vụ thành công.” | `200` xác nhận HTTP request được xử lý thành công theo nghĩa HTTP, nhưng kết quả nghiệp vụ phụ thuộc hợp đồng; ví dụ kết quả kiểm tra trạng thái có thể là `PENDING`. |
| “Lỗi nghiệp vụ đồng nghĩa API hoạt động sai.” | Từ chối đúng vì thiếu hàng hoặc trạng thái không hợp lệ có thể là hành vi chính xác. |
| “Cứ retry là sẽ ổn.” | Retry request ghi không idempotent có thể tạo tác dụng phụ trùng; lỗi request sai không tự biến mất. |
| “Có `Idempotency-Key` là đủ.” | Phía server phải công bố và thực hiện phạm vi, thời hạn, so khớp payload và kết quả khi gọi lặp. |
| “Một lỗi ‘Failed to fetch’ có nghĩa server sập.” | Có thể do mạng, CORS, TLS, client abort hoặc điều kiện khác; cần kiểm tra thêm. |
| “Mã lỗi hiển thị cho người dùng là đủ để debug.” | Cần request/correlation ID và log theo từng lớp, bảo vệ dữ liệu nhạy cảm. |

## 11. Bài tập phân tích tình huống

Xét dịch vụ thanh toán giả định nhận `POST /v1/payments` với số tiền, mã đơn và khóa chống trùng. Hợp đồng công bố: cùng idempotency key và cùng nội dung trong thời hạn 24 giờ chỉ tạo tối đa một giao dịch.

**Tình huống A:** Client gửi JSON không đóng dấu ngoặc và nhận `400 INVALID_JSON`. Lỗi thuộc nhóm nào? **Lỗi cú pháp biểu diễn/hợp đồng ở ranh giới giao thức**. Phải sửa body; retry y nguyên không có ích.

**Tình huống B:** Client gửi yêu cầu hợp lệ, nhận `409 PAYMENT_ALREADY_SETTLED` vì đơn đã được thanh toán. Lỗi thuộc nhóm nào? **Lỗi nghiệp vụ/trạng thái**. Cần hiển thị hoặc đối chiếu trạng thái hiện có, không tự tạo thanh toán thứ hai.

**Tình huống C:** Client gửi request, sau đó gặp read timeout. Có thể kết luận chưa trừ tiền không? **Không.** Client chưa biết kết quả; cần dùng khóa chống trùng hoặc truy vấn giao dịch theo hợp đồng.

**Tình huống D:** Gateway trả `504 Gateway Timeout`. Đây có phải “client không nhận HTTP response” không? **Không.** Client đã nhận response HTTP hợp lệ từ gateway, nhưng gateway không kịp nhận kết quả upstream. Tác dụng phụ của giao dịch vẫn cần đối chiếu.

**Tình huống E:** Máy chủ trả `200` cùng body có `amount` là chuỗi, trong khi schema cam kết số nguyên. Phân loại gì? **Vi phạm hợp đồng biểu diễn phía server**; không tự sửa nghĩa dữ liệu bằng cách ép kiểu mà không có quy tắc.

**Tình huống F:** Dịch vụ từ chối request vì token không có quyền thanh toán cho đơn của tài khoản khác, trả `403`. Đây có phải lỗi JSON hoặc hết hạn mạng không? **Không.** Đây là **lỗi phân quyền**, được biểu đạt bằng HTTP.

Một câu hỏi hữu ích khi điều tra bất kỳ lời gọi API nào là: **request đã đến được lớp nào, bên gọi nhận được phản hồi đáng tin cậy chưa, điều kiện nào đã được kiểm tra, và thao tác có thể đã tạo tác dụng phụ hay không?** Từ câu trả lời đó mới quyết định sửa dữ liệu, đổi hành vi nghiệp vụ, kiểm tra kết nối, thử lại an toàn hay xử lý sự cố ở server.

**Phân biệt lỗi truyền tải, lỗi giao thức và lỗi nghiệp vụ** là nền tảng để xây API như một hợp đồng giữa các hệ thống: thông điệp phải đi được, phải được hiểu đúng và phải được xử lý theo quy tắc đã công bố. Một thiết kế tin cậy còn phải giải thích trường hợp kết quả **không chắc chắn do mất phản hồi**, cách xác thực và phân quyền, cơ chế retry/idempotency, giới hạn vận hành và nghĩa vụ tương thích khi hợp đồng thay đổi.
