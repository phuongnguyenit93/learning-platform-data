# Hợp đồng cho upload, download và dữ liệu multipart

## 1. File cũng là dữ liệu của hợp đồng API

Một hệ thống tiếp nhận hồ sơ yêu cầu khách hàng gửi ảnh giấy tờ, một bản PDF và những trường mô tả như loại hồ sơ, ngày phát hành. Ở chiều ngược lại, hệ thống cho phép tải biên nhận hoặc báo cáo CSV. Nếu hợp đồng chỉ nói “gửi file bằng POST” và “GET trả file”, những câu hỏi thiết yếu vẫn chưa có lời giải:

- File được gửi dưới dạng **body nhị phân trực tiếp** hay **một phần của multipart**?
- Phần mô tả là text, JSON hay một request riêng? Tên field nào là bắt buộc?
- File tối đa bao nhiêu byte, thuộc định dạng nào, có cần mã băm và kiểm tra nội dung không?
- Server đã **lưu tệp**, đã **quét an toàn**, hay đã **xử lý xong nghiệp vụ** khi trả `201`?
- Nếu client mất response sau khi upload, có được gửi lại mà không tạo tệp trùng không?
- Khi tải xuống, browser nên mở tệp hay lưu tệp? Có hỗ trợ tải tiếp bằng byte range không?
- Ai được truy cập, URI có hết hạn không, và tệp có được cache ở CDN không?

Đây là nội dung bài **Hợp đồng cho upload, download và dữ liệu multipart**, thuộc chương **Tiếp nhận đầu vào, kiểm tra hợp lệ và cập nhật** trong `INTEGRATION_API_FUNDAMENTALS`. Xây nền tảng thiết kế API như hợp đồng giao tiếp giữa các hệ thống đồng nghĩa với việc phải xác định **biểu diễn dữ liệu, phương thức HTTP, mã trạng thái, kiểm tra đầu vào, bảo mật, độ tin cậy, hiệu năng, phiên bản và khả năng tương thích** cả với dữ liệu không chỉ có JSON.

Sau bài học, bạn có thể:

1. Phân biệt `multipart/form-data`, upload body nhị phân và giao thức upload theo từng phần có thể tiếp tục.
2. Đọc đúng `boundary`, `Content-Disposition`, `Content-Type` của từng part và metadata đi kèm.
3. Viết hợp đồng/OpenAPI cho request có file và trường thông tin.
4. Quy định validation, giới hạn tài nguyên, xử lý phần upload chưa hoàn tất và quét an toàn.
5. Thiết kế download với `Content-Type`, `Content-Disposition`, `ETag`, `Range`, quyền truy cập và cache.
6. Xử lý retry, idempotency, URL ký có hạn và tình huống mạng mất response.

## 2. Chọn mô hình truyền file theo ngữ nghĩa thao tác

Không phải mọi “upload nhiều phần” đều là cùng một khái niệm. Trước khi viết endpoint, hãy chọn hình thức dữ liệu phù hợp.

| Mô hình | Request minh họa | Khi phù hợp | Điều cần công bố |
|---|---|---|---|
| **Body nhị phân trực tiếp** | `PUT /v1/files/f_17` với `Content-Type: image/png` | Client đã biết tài nguyên đích; nội dung là một file | Kiểu nội dung, kích thước, validator, quyền, điều kiện ghi đè. |
| **Multipart form-data** | `POST /v1/attachments` với `Content-Type: multipart/form-data; boundary=...` | Một request chứa file cùng nhiều trường, hoặc nhiều file | Tên part, số lượng part, MIME của từng part, schema metadata, tính nguyên tử. |
| **JSON chứa tham chiếu file** | `POST /v1/documents` gửi `{"uploadId":"..."}` | File đã upload hoặc nằm trong kho riêng; bước nghiệp vụ sau chỉ tham chiếu | Ai sở hữu upload, TTL, trạng thái quét, quyền liên kết vào tài nguyên đích. |
| **Upload từng phần có trạng thái** | `POST /v1/upload-sessions`, rồi `PUT /v1/upload-sessions/{id}/parts/{n}` | File lớn, mạng yếu, cần retry từng phần | Kích thước part, thứ tự, checksum, hoàn tất, session TTL và xử lý trùng. |
| **Upload trực tiếp lên object storage** | API cấp thông tin upload, client chuyển bytes đến storage | Giảm băng thông/CPU qua application server | URL ký, phương thức/header bị ràng buộc, thời hạn, xác nhận và quét lại. |
| **Download file** | `GET /v1/files/f_17/content` | Client cần bytes của file đã được phép công bố | MIME, tên gợi ý, phạm vi bytes, cache, version, quyền và cách xử lý lỗi. |

**Phân biệt quan trọng:** `multipart/form-data` là **media type của một thông điệp HTTP với các part**. “Multipart upload” của một dịch vụ object storage có thể là **giao thức lưu các đoạn byte qua nhiều request**. Hai khái niệm không tự tương thích và không thể dùng thay nhau nếu không có hợp đồng cụ thể.

Cũng không mặc định mọi file phải qua `POST multipart`. Nếu một API nhận đúng một file tại một URI đã định danh, `PUT` với binary body có thể đơn giản và dễ kiểm soát idempotency hơn.

## 3. Cấu trúc multipart/form-data: một body, nhiều part

Theo RFC 7578, `multipart/form-data` dùng cú pháp multipart với **boundary** để phân tách các phần dữ liệu. `Content-Type` của request công bố boundary; mỗi part có header của riêng nó và body riêng.

Một request **minh họa** gửi PDF cùng dữ liệu mô tả:

```http
POST /v1/attachments HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Content-Type: multipart/form-data; boundary=UploadBoundary7f2

--UploadBoundary7f2
Content-Disposition: form-data; name="documentType"

IDENTITY_PROOF
--UploadBoundary7f2
Content-Disposition: form-data; name="metadata"
Content-Type: application/json

{"caseId":"case_42","description":"Tài liệu xác minh"}
--UploadBoundary7f2
Content-Disposition: form-data; name="file"; filename="evidence.pdf"
Content-Type: application/pdf

<binary PDF bytes>
--UploadBoundary7f2--
```

Để dễ đọc, ví dụ không hiện rõ các ký tự CRLF dùng trong định dạng MIME thực tế, và `<binary PDF bytes>` chỉ là ký hiệu chỗ chứa bytes, **không phải dữ liệu PDF hợp lệ**. Một thư viện HTTP/browser sẽ mã hóa body và boundary theo quy tắc giao thức; không nên tự ghép request thô bằng phép nối chuỗi ở ứng dụng.

### 3.1. Boundary là ranh giới giữa các part

- Tham số `boundary=UploadBoundary7f2` ở `Content-Type` cho parser biết chuỗi đánh dấu các part.
- Mỗi part mở đầu bằng `--UploadBoundary7f2`; dấu kết thúc multipart dùng `--UploadBoundary7f2--`.
- Boundary phải phù hợp nội dung và không được xuất hiện như delimiter giả bên trong dữ liệu; thư viện multipart xử lý việc lựa chọn boundary.
- Nếu client tự ghi `Content-Type: multipart/form-data` nhưng **không ghi boundary tương ứng với body**, server có thể không phân tích được.

**Với browser `FormData`:** thông thường để browser/fetch tự đặt `Content-Type` kèm boundary. Đừng ép thủ công header multipart không đầy đủ chỉ vì một endpoint nhận file.

### 3.2. Content-Disposition mô tả từng part

Mỗi part trong `multipart/form-data` cần trường `Content-Disposition: form-data` và tham số `name` tương ứng với tên form field. Ví dụ `name="file"` phải khớp tên được hợp đồng công bố; `filename="evidence.pdf"` là **tên file do client khai báo**, không phải chứng cứ file an toàn hoặc tồn tại.

`filename` **có thể không xuất hiện** trong một số trường hợp. Đừng dựa vào sự có mặt của nó như điều kiện duy nhất để phân biệt file và text: server cần schema part, giới hạn và ngữ nghĩa đã thỏa thuận.

Lưu ý về chuẩn: đối với **multipart/form-data**, RFC 7578 không cho dùng tham số `filename*` theo kiểu mở rộng của RFC 5987/8187. Cần xử lý encoding của tên file theo quy tắc multipart và hợp đồng với các client được hỗ trợ. Điều này **khác** với `filename*` trong **response header `Content-Disposition` khi download**, được thảo luận ở phần sau.

### 3.3. Mỗi part có thể có Content-Type riêng

Một part `metadata` ở ví dụ là JSON, nên có `Content-Type: application/json`. Part `file` được client khai là `application/pdf`. Một field text thường có thể ở dạng `text/plain` hoặc sử dụng kiểu mặc định được định nghĩa; **charset** của text cần rõ khi hỗ trợ nhiều ngôn ngữ.

`Content-Type` của **toàn request** là `multipart/form-data`, còn `Content-Type` của **part** là định dạng dữ liệu bên trong part. Server không được chỉ nhìn request-level Content-Type rồi giả định mọi part là text hoặc mọi part là PDF.

### 3.4. Các field trùng tên và nhiều file

Một form có thể gửi nhiều part cùng `name="files"`:

```text
Content-Disposition: form-data; name="files"; filename="front.jpg"
Content-Type: image/jpeg

...bytes...

Content-Disposition: form-data; name="files"; filename="back.jpg"
Content-Type: image/jpeg

...bytes...
```

RFC 7578 cho phép nhiều file qua các part dùng cùng tên. API phải quy định **field được lặp bao nhiêu lần**, thứ tự có ý nghĩa không và cách map thành mảng; không mặc định parser nào cũng xử lý field lặp giống nhau.

Với trường chỉ được xuất hiện một lần như `caseId`, hãy định nghĩa điều gì xảy ra nếu client gửi hai part `caseId` khác nhau: từ chối request mơ hồ thường an toàn hơn “lấy giá trị đầu/cuối” tùy thư viện.

## 4. Định nghĩa ranh giới của các part trong hợp đồng

Một request multipart không tự cung cấp tất cả thông tin cần thiết cho validation. Hãy xây một **ma trận part**.

| Part | Bắt buộc? | Kiểu nội dung | Số lượng | Ý nghĩa/validation |
|---|---:|---|---:|---|
| `file` | Có | `application/pdf` hoặc `image/jpeg`, `image/png` | 1 | Bytes tài liệu chính; giới hạn 10 MiB trong hợp đồng ví dụ. |
| `documentType` | Có | Text UTF-8 | 1 | Enum `IDENTITY_PROOF`, `ADDRESS_PROOF`. |
| `metadata` | Không | `application/json` | 0–1 | Object có `caseId` và mô tả; nếu có phải hợp lệ. |
| `attachments` | Không | JPEG/PNG | 0–3 | Ảnh đính kèm; tổng byte của request vẫn bị giới hạn. |

**Các ngưỡng ở bảng chỉ là giả định ví dụ**, cần xác nhận với yêu cầu sản phẩm và hạ tầng. “File tối đa 10 MiB” phải quy định chính xác `MiB = 1.048.576 byte`, đồng thời cân nhắc giới hạn request tổng vì multipart còn có boundary, header và các field phụ.

Bản mô tả cần trả lời thêm:

- Những part không nhận biết bị từ chối hay bỏ qua? Có cho client mở rộng trong tương lai không?
- Part `metadata` có thể mang JSON `null` không? Nếu thiếu khác thế nào với `{}`?
- Nếu gửi `file` rỗng (0 byte) thì chấp nhận hay từ chối?
- Tên file chứa Unicode, dấu `/` hoặc `\` được xử lý thế nào?
- Thứ tự các part có bị ràng buộc không? Thường không nên nếu không có lý do bắt buộc.
- Toàn request phải thành công nguyên tử hay có thể chấp nhận từng file và trả kết quả riêng?

Chú ý **tính nguyên tử nghiệp vụ**: HTTP không tự áp đặt rằng một request multipart chứa ba file phải được lưu hoặc từ chối cả ba. Nếu hợp đồng yêu cầu “tất cả hoặc không gì”, server phải thực thi bằng staging và commit/cleanup phù hợp. Nếu cho phép thành công từng file, phải thiết kế response liệt kê trạng thái cho từng phần một cách minh bạch, không trả `201` làm như tất cả đều thành công.

## 5. Mô tả multipart trong OpenAPI

OpenAPI cho phép mô tả `multipart/form-data` qua `requestBody.content`, schema của những part và `encoding` để công bố kiểu nội dung ở từng phần.

Ví dụ **OpenAPI 3.1 rút gọn**:

```yaml
openapi: 3.1.0
info:
  title: Attachment API
  version: 1.0.0
paths:
  /v1/attachments:
    post:
      summary: Upload tài liệu cho một hồ sơ
      requestBody:
        required: true
        content:
          multipart/form-data:
            schema:
              type: object
              required:
                - documentType
                - file
              properties:
                documentType:
                  type: string
                  enum: [IDENTITY_PROOF, ADDRESS_PROOF]
                metadata:
                  type: object
                  properties:
                    caseId:
                      type: string
                    description:
                      type: string
                      maxLength: 200
                file:
                  type: string
                  format: binary
                attachments:
                  type: array
                  maxItems: 3
                  items:
                    type: string
                    format: binary
            encoding:
              metadata:
                contentType: application/json
              file:
                contentType: application/pdf, image/jpeg, image/png
              attachments:
                contentType: image/jpeg, image/png
      responses:
        "201":
          description: Tài nguyên đính kèm đã được tạo
          headers:
            Location:
              description: URI của tài nguyên đính kèm
              schema:
                type: string
        "400":
          description: Cấu trúc multipart không hợp lệ
        "413":
          description: Request vượt giới hạn kích thước
        "415":
          description: Kiểu nội dung không được hỗ trợ
        "422":
          description: Dữ liệu hiểu được nhưng không hợp lệ
```

`format: binary` là quy ước OpenAPI phổ biến để mô tả dữ liệu file; việc mã hóa thực tế được quyết định bởi `multipart/form-data` cùng part và thư viện client. Chuỗi `contentType` chứa danh sách lựa chọn trong `encoding` ở ví dụ là cách mô tả các kiểu mà part có thể nhận theo OpenAPI.

**OpenAPI không tự kiểm tra bytes độc hại, giới hạn kích thước toàn request hay quét virus.** Hợp đồng cần mô tả các yêu cầu đó bằng quy tắc bổ sung, middleware và validation phía server. Cũng cần kiểm thử client codegen đang dùng: không phải mọi công cụ đều xử lý metadata part JSON, Unicode filename hoặc part lặp tên giống nhau.

### 5.1. Cẩn thận khi đặt JSON trong multipart

Nếu `metadata` được công bố là một part `application/json`, server phải parse JSON và validate theo schema. Một form client gửi text field `metadata` chứa chuỗi `{"caseId":"case_42"}` nhưng mặc định part là text không nhất thiết được server hiểu như JSON. Hai bên phải thống nhất **part-level media type**.

Với metadata đơn giản gồm vài chuỗi, có thể đặt mỗi field thành một part text. Với object lồng phức tạp, một part JSON hoặc bước POST JSON riêng thường rõ ràng hơn. Đừng trộn tùy tiện kiểu truyền chỉ vì framework cho phép tự ép kiểu.

## 6. Upload đồng bộ: tạo tài nguyên và trả 201 Created

Giả sử server nhận, kiểm tra kích thước/kiểu, xác thực và lưu file vào kho cách ly trước khi công bố nội dung. Khi bản ghi **attachment resource** được tạo xong, API có thể trả:

```http
HTTP/1.1 201 Created
Location: /v1/attachments/att_501
Content-Type: application/json
Cache-Control: private, no-store

{
  "id": "att_501",
  "fileName": "evidence.pdf",
  "contentType": "application/pdf",
  "sizeBytes": 829440,
  "status": "PENDING_SCAN",
  "_links": {
    "self": {"href": "/v1/attachments/att_501"}
  }
}
```

Ở đây `201` nói rằng **tài nguyên attachment đã được tạo**, **không** khẳng định file đã được phép tải công khai hay đã qua bước kiểm tra an toàn. `status: PENDING_SCAN` phải có ngữ nghĩa riêng và đường theo dõi.

Client có thể `GET /v1/attachments/att_501` để đọc trạng thái; chỉ khi server công bố `READY` theo chính sách thì liên kết `content` mới xuất hiện hoặc trả nội dung tải được.

### 6.1. Location định danh tài nguyên mới

`Location` trên `201 Created` chỉ URI của tài nguyên chính được tạo. Nếu POST vào collection `/v1/attachments`, nên trả URI cụ thể `/v1/attachments/att_501`; không bắt client tự đoán vị trí bằng cách nối ID hoặc lưu URI kho nội bộ.

Đừng trả đường dẫn như `http://storage.internal/bucket/key` nếu client công khai chỉ có thể gọi `https://api.example.test`. Gateway phải tạo URL công khai đáng tin cậy hoặc dùng relative URI đúng; không lấy host không xác minh từ input client để ghép `Location`.

### 6.2. Khi nào trả 200, 204 hoặc 201?

- `POST` tạo attachment resource mới: `201` thường phù hợp.
- `PUT` ghi mới tại URI đích và tài nguyên mới được tạo: `201` theo HTTP.
- `PUT` thay thế trạng thái một tài nguyên đã tồn tại: `200` hoặc `204` thường phù hợp theo HTTP.
- `202` nếu request **đã được tiếp nhận nhưng chưa hoàn tất** theo ý nghĩa của thao tác đã yêu cầu; cần cung cấp cách theo dõi kết quả.

Chọn theo **điều server có thể bảo đảm tại thời điểm trả response**, không chỉ vì đã bắt đầu nhận bytes.

## 7. Upload nhị phân trực tiếp: PUT tới URI đã định danh

Khi chỉ gửi **một file** và client biết URI đích, có thể dùng PUT:

```http
PUT /v1/files/file_901/content HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Content-Type: image/png
If-None-Match: *

<PNG binary bytes>
```

`If-None-Match: *` là precondition có thể dùng để yêu cầu **chỉ tạo khi tài nguyên đích chưa có representation hiện tại**. Nếu điều kiện không thỏa, server có thể trả `412 Precondition Failed`. Phải phân biệt `/v1/files/file_901/content` với metadata `/v1/files/file_901` và nói rõ có cho phép tạo content riêng không.

PUT có ngữ nghĩa **idempotent** trong HTTP: nhiều request giống nhau tới cùng đích có cùng tác động dự định. Nhưng không suy ra có thể lặp PUT vô hạn mà không xem xét:

- Nếu request dùng `If-None-Match: *` và lần đầu đã tạo thành công, retry có thể nhận `412`. Điều đó **không tự chứng minh** lần đầu là request đã tạo; caller khác cũng có thể đã tạo tài nguyên.
- Nếu PUT ghi đè file đã tồn tại, cần `If-Match` hoặc chính sách versioning để tránh mất cập nhật đồng thời.
- Quét an toàn, sự kiện, log và downstream processing có thể có hiệu ứng phụ; backend phải thiết kế tránh xử lý lặp ngoài chủ đích.
- Content-Type phải phản ánh dữ liệu được phép, không phải mọi byte tùy ý được đặt nhãn `image/png` đều được chấp nhận.

### 7.1. Tính toàn vẹn và checksum

Nếu rủi ro file bị hỏng trên đường truyền hoặc khi lưu là đáng kể, API có thể công bố checksum/digest. Ví dụ `Content-Digest` theo RFC 9530 cho phép mô tả giá trị băm nội dung bằng cú pháp Structured Fields, và server có thể so sánh với bytes thực tế.

Một ví dụ **ký hiệu**, không phải header hoàn chỉnh sẵn dùng:

```text
Client tính SHA-256 trên đúng bytes sẽ gửi.
Client đính kèm Content-Digest với giá trị băm Base64 theo RFC 9530.
Server tính lại trên nội dung thực nhận và so sánh trước khi xác nhận.
Nếu mismatch, từ chối và không công bố file.
```

**Checksum không chứng minh file an toàn** và không thay thế TLS hay xác thực. Hash trùng chỉ cho biết dữ liệu khớp theo thuật toán và phạm vi bytes đã định nghĩa. Với nén, biến đổi ảnh hoặc lưu định dạng khác, phải quy định hash trên **bytes upload** hay **bytes canonical sau biến đổi**.

## 8. 202 Accepted: bytes đã nhận nhưng quy trình chưa hoàn tất

Một hệ thống có thể cần quét malware, bóc tách metadata, xử lý OCR hoặc tạo thumbnail trước khi tệp dùng được. Nếu API nhận một **yêu cầu xử lý tài liệu** nhưng chưa hoàn thành công việc được yêu cầu, `202 Accepted` có thể phù hợp:

```http
HTTP/1.1 202 Accepted
Location: /v1/operations/op_811
Content-Type: application/json
Cache-Control: private, no-store

{
  "operationId": "op_811",
  "status": "PENDING",
  "statusUrl": "/v1/operations/op_811"
}
```

**Lưu ý:** `Location` trong phản hồi `202` được dùng làm **URI theo dõi theo quy ước API minh bạch**, không phải ngữ nghĩa phổ quát mặc định của RFC 9110 cho mọi response 202. Một API khác có thể đặt URI trạng thái trong body hoặc `Link`.

Khi client gọi `GET /v1/operations/op_811`:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "operationId": "op_811",
  "status": "RUNNING",
  "phase": "SECURITY_SCAN"
}
```

Khi xong:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "operationId": "op_811",
  "status": "SUCCEEDED",
  "result": {"href": "/v1/attachments/att_501"}
}
```

`200 OK` của GET trạng thái chỉ xác nhận **việc đọc operation thành công**; kết quả xử lý nằm ở `status`. `FAILED` có thể là trạng thái cuối được trả trong body `200` nếu API đọc trạng thái vẫn hoạt động bình thường.

### 8.1. Quarantine trước khi phát hành

Một quy trình upload an toàn thường gồm:

```mermaid
flowchart TD
    A[Client gửi bytes và metadata] --> B[Gateway: xác thực, size/rate limits]
    B --> C[Server parse multipart và validate schema]
    C --> D[Stream đến vùng staging/quarantine]
    D --> E[Kiểm tra signature, loại file, checksum]
    E --> F[Quét và xử lý theo chính sách]
    F --> G{Đạt kiểm tra?}
    G -- Không --> H[REJECTED; từ chối công bố và dọn staging]
    G -- Có --> I[Commit metadata và trạng thái READY]
    I --> J[Cho phép download theo quyền]
```

Sơ đồ tách **tiếp nhận bytes**, **xử lý an toàn** và **công bố tài nguyên**. Khi cần xử lý bất đồng bộ, API phải nói rõ trạng thái trung gian và thời gian lưu file staging. Nếu request bị ngắt giữa chừng, server cần cleanup phần upload dở, không để object chưa kiểm tra trở thành file công khai.

## 9. Kiểm tra hợp lệ cho file: không tin tên file và MIME do client khai

Một file upload là đầu vào **không tin cậy**, kể cả khi đến từ một client thuộc tổ chức. Parser, bộ giải nén, thư viện đọc ảnh/PDF, antivirus và pipeline OCR đều có thể gặp dữ liệu sai định dạng hoặc bị cố tình tạo để khai thác lỗi.

### 9.1. Các lớp validation

| Lớp kiểm tra | Ví dụ | Vì sao cần |
|---|---|---|
| **Authentication/authorization** | Caller có quyền thêm tệp vào `case_42` không? | Ngăn ghi vào hồ sơ người khác. |
| **Giới hạn HTTP** | Content length, tổng bytes stream, số header, thời gian upload | Chống quá tải và request kéo dài. |
| **Cú pháp multipart** | Boundary hợp lệ, part header, part count, không có field mơ hồ | Tránh parser hiểu sai hoặc chấp nhận nội dung lạ. |
| **Schema metadata** | `caseId` đúng kiểu, `documentType` trong enum | Giữ đúng hợp đồng nghiệp vụ. |
| **Kích thước part** | File chính tối đa 10 MiB, số ảnh phụ tối đa 3 | Giới hạn RAM, disk và chi phí. |
| **Kiểu file được phép** | Chỉ PDF, JPEG hoặc PNG tùy use case | Giảm bề mặt tấn công. |
| **Dấu hiệu bytes/file structure** | Kiểm tra magic bytes, parser an toàn, nội dung thực | Chống đổi phần mở rộng hoặc MIME giả. |
| **Quét an toàn** | Malware scan, chính sách đối với script/macro/active content | Ngăn công bố nội dung nguy hiểm. |
| **Quy tắc nghiệp vụ** | Số giấy tờ, kích thước ảnh, số trang tối đa | Dữ liệu dùng được trong quy trình. |
| **Vòng đời** | Staging → scanning → ready/rejected, TTL | Không công bố tệp chưa duyệt hoặc bỏ quên file dở. |

**Tên file, extension và Content-Type của part chỉ là dữ liệu do client khai.** Server phải tự thực hiện kiểm tra tương xứng rủi ro. Không chỉ kiểm tra extension `.pdf` rồi chấp nhận bytes bất kỳ. Cũng không chỉ kiểm tra vài magic bytes mà bỏ qua cấu trúc/độc tính của phần còn lại.

### 9.2. Filename phải được xem là metadata không tin cậy

Client có thể gửi:

```text
../../admin.csv
C:\users\name\secret.pdf
evidence.pdf.exe
ảnh-định-danh.png
report<script>.html
```

Server nên lưu file bằng **storage key do server sinh**, ví dụ `att_501/blob`, không dùng trực tiếp `filename` của client làm path trên filesystem. Tên gốc nếu được lưu chỉ phục vụ hiển thị/tải xuống, sau khi đã giới hạn độ dài, chuẩn hóa theo chính sách và xử lý an toàn các ký tự nguy hiểm.

Cần chống path traversal, ghi đè file, ký tự điều khiển, Unicode khó nhìn, tên thiết bị đặc biệt trên hệ điều hành và rò đường dẫn nội bộ. **Không được nối `filename` vào đường dẫn hệ thống rồi tin rằng đã an toàn vì dùng thư viện multipart.**

### 9.3. Kiểm soát file nén và dữ liệu phức tạp

Một tệp ZIP nhỏ có thể giải nén thành dung lượng rất lớn (*decompression bomb*); PDF/ảnh có thể chứa cấu trúc khiến parser tiêu thụ nhiều CPU/RAM. Khi xử lý:

- Giới hạn tổng bytes sau giải nén, số file con, độ sâu thư mục và thời gian CPU.
- Dùng thư viện parser được cập nhật, chạy với quyền tối thiểu và cô lập khi thích hợp.
- Không mở tệp đã upload bằng phần mềm hoặc dịch vụ có đặc quyền không cần thiết.
- Nếu cho phép ZIP, xác thực lại đường dẫn entry bên trong, không ghi đè file ngoài thư mục đích.
- Với CSV hoặc spreadsheet được xuất lại cho người dùng, cân nhắc nguy cơ **formula injection** nếu dữ liệu do người dùng cung cấp có thể được phần mềm bảng tính diễn giải thành công thức.

Các biện pháp cụ thể phụ thuộc loại nội dung; không có một bộ validation chung đủ cho mọi file.

## 10. Giới hạn tài nguyên và lỗi khi upload

Không thể dựa hoàn toàn vào `Content-Length` do client gửi. Một số request có thể stream, truyền theo framing khác hoặc cố khai sai kích thước. Hệ thống cần **đếm bytes thực nhận** và áp giới hạn tại các tầng phù hợp.

### 10.1. Những giới hạn cần đưa vào hợp đồng

- Kích thước **mỗi file**, tổng kích thước **mỗi request**, số part, kích thước từng text field, độ dài filename.
- Số upload đồng thời mỗi user/tenant, băng thông, thời gian nhận bytes, thời gian xử lý.
- Ngưỡng quota lưu trữ và chính sách xóa tài nguyên dở/thất bại.
- Định dạng hỗ trợ, số trang hoặc pixel tối đa nếu có pipeline xử lý.
- Hành vi khi hết quota hoặc file bị từ chối sau khi bytes đã truyền xong.

### 10.2. Mã trạng thái thường gặp

| Status | Tình huống phù hợp | Ghi chú cho client |
|---|---|---|
| `400 Bad Request` | Multipart sai cú pháp, thiếu boundary/part bắt buộc theo hợp đồng | Sửa cấu trúc request. |
| `401 Unauthorized` | Chưa xác thực | Không retry bytes liên tục nếu chưa có credential hợp lệ. |
| `403 Forbidden` | Không có quyền upload vào đối tượng đích | Đừng suy ra biết ID hồ sơ là có quyền ghi. |
| `404 Not Found` | Resource cha không tồn tại/không công bố | Không tiết lộ tồn tại của dữ liệu ngoài quyền. |
| `409 Conflict` | Trùng yêu cầu/đang xử lý/xung đột trạng thái nghiệp vụ | Kiểm tra tình huống, không retry mù. |
| `412 Precondition Failed` | `If-Match` hoặc điều kiện HTTP không thỏa | Lấy lại trạng thái/validator. |
| `413 Content Too Large` | Request vượt giới hạn kích thước server cho phép | Không tiếp tục upload cùng file nếu không đổi điều kiện. |
| `415 Unsupported Media Type` | Request/part có định dạng không hỗ trợ theo hợp đồng | Chọn kiểu nội dung hợp lệ. |
| `422 Unprocessable Content` | Đã parse được nhưng file/schema/ý nghĩa không đạt quy tắc | Sửa file hoặc metadata. |
| `429 Too Many Requests` | Quá hạn mức upload | Backoff; tôn trọng `Retry-After` khi có. |
| `500`/`503`/`504` | Lỗi máy chủ hoặc trung gian | Có thể chưa rõ file đã được ghi chưa; tra cứu trạng thái trước khi gửi lại. |

Không có một chuẩn bắt buộc phải dùng `400` hay `422` cho mọi lỗi validation; **hợp đồng API phải chọn và công bố một chính sách nhất quán**.

Khi lỗi có body, có thể dùng `application/problem+json` (RFC 9457):

```http
HTTP/1.1 413 Content Too Large
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/file-too-large",
  "title": "Uploaded file exceeds limit",
  "status": 413,
  "detail": "The primary file must not exceed 10 MiB.",
  "maxBytes": 10485760
}
```

`maxBytes` ở đây là **extension member do API định nghĩa**; RFC 9457 không bắt buộc field này. Nếu server phát hiện vượt ngưỡng trước khi đọc hết body, nó có thể ngừng nhận/đóng kết nối theo khả năng giao thức; client không nên mặc định sẽ luôn nhận được JSON lỗi đẹp sau mọi lần upload bị từ chối.

## 11. Download: một response phải mô tả đúng bytes và cách sử dụng

Khi client tải tệp, server thường trả nội dung với `GET`. Response cần cho biết **kiểu tệp**, cách browser nên xử lý và chính sách cache.

Ví dụ tải CSV:

```http
GET /v1/reports/r_501/content HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Accept: text/csv
```

```http
HTTP/1.1 200 OK
Content-Type: text/csv; charset=utf-8
Content-Disposition: attachment; filename="sales-report.csv"
Cache-Control: private, no-store
X-Content-Type-Options: nosniff

<CSV bytes>
```

Ở đây `<CSV bytes>` chỉ là minh họa. Với một file thực tế, server truyền bytes đúng kiểu và độ dài/framing; không thêm JSON bao quanh rồi vẫn để `Content-Type: text/csv`.

### 11.1. Content-Type là loại biểu diễn trả về

`Content-Type: application/pdf`, `image/png`, `text/csv` hoặc `application/octet-stream` cho biết kiểu dữ liệu. Nếu server không biết loại thực tế, `application/octet-stream` có thể phù hợp để biểu diễn binary chung, nhưng **không biến bytes không an toàn thành an toàn**.

Khi hệ thống cho phép người dùng upload HTML/SVG và tải lại qua origin ứng dụng, có nguy cơ nội dung được trình duyệt thực thi trong bối cảnh bảo mật của site. Cần cân nhắc `attachment`, `nosniff`, origin riêng và chính sách nội dung phù hợp; không chỉ dựa vào extension.

### 11.2. Content-Disposition: inline hay attachment?

| Giá trị | Ý nghĩa thực tế thường gặp | Cần cân nhắc |
|---|---|---|
| `Content-Disposition: inline` | Trình duyệt có thể hiển thị trực tiếp nếu hỗ trợ | Chỉ dùng với loại nội dung được phép và đã cân nhắc rủi ro active content. |
| `Content-Disposition: attachment` | Gợi ý browser lưu/tải xuống thay vì hiển thị nội tuyến | Phù hợp với báo cáo, chứng từ hoặc file cần tải về. |
| `filename="report.csv"` | Tên tệp gợi ý khi tải | Browser có thể thay đổi/sanitise; không ép ghi đè file của người dùng. |
| `filename*=UTF-8''...` | Cung cấp tên quốc tế hóa theo cú pháp HTTP response phù hợp | Phân biệt với `filename*` **không được dùng** trong part của `multipart/form-data` theo RFC 7578. |

Ví dụ tải tên có dấu:

```http
Content-Disposition: attachment; filename="bao-cao.csv"; filename*=UTF-8''b%C3%A1o-c%C3%A1o.csv
```

Theo RFC 6266, `filename` và `filename*` giúp server cung cấp tên fallback ASCII và tên được mã hóa khi client hỗ trợ. Client vẫn nên **xử lý an toàn tên file nhận được**, không tin đường dẫn hoặc ký tự điều khiển từ server hay dữ liệu người dùng đã upload.

### 11.3. Content-Length, HEAD và ETag

- `Content-Length` cho biết độ dài nội dung theo quy tắc HTTP, phải khớp bytes thực tế khi được dùng; tránh giữ độ dài cũ sau khi nén/chuyển đổi.
- `HEAD` cho phép hỏi metadata tương ứng GET mà không trả body; thích hợp khi client muốn biết kiểu file, kích thước, validator trước khi tải.
- `ETag` hoặc `Last-Modified` giúp kiểm tra phiên bản file. Nếu file có thể thay đổi, URI và validator phải được thiết kế để tránh tải lẫn hai phiên bản.
- `Cache-Control` quyết định việc cache; file riêng tư thường cần `private` hoặc `no-store` theo mức nhạy cảm, không mặc định cache công khai.

Một response `HEAD` có thể công bố `Content-Length` phản ánh body của GET tương ứng mà nó sẽ gửi nếu phương thức là GET; **HEAD không có response body**.

## 12. Download theo khoảng byte: Range, 206 và 416

Với file lớn, client có thể muốn tiếp tục tải từ chỗ bị ngắt. HTTP hỗ trợ **range requests** khi server công bố và thực thi đúng.

Client yêu cầu 1 KiB đầu:

```http
GET /v1/files/f_17/content HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Range: bytes=0-1023
```

Nếu file được chọn có tổng độ dài **5000 byte** và server hỗ trợ byte ranges, response minh họa:

```http
HTTP/1.1 206 Partial Content
Content-Type: application/octet-stream
Accept-Ranges: bytes
Content-Range: bytes 0-1023/5000
Content-Length: 1024
ETag: "file-f_17-v4"
Cache-Control: private, no-store

<exactly 1024 bytes>
```

`<exactly 1024 bytes>` là placeholder; response thực tế phải chứa chính xác 1024 byte. `Content-Range` cho biết **phạm vi bytes và tổng độ dài của biểu diễn đã chọn**. `206` không có nghĩa file lỗi hoặc upload chưa hoàn tất; nó nói rằng server trả một **phần nội dung được yêu cầu**.

### 12.1. Nếu phạm vi không thỏa

Với file 5000 byte, request `Range: bytes=8000-9000` là không thỏa. Server có thể trả:

```http
HTTP/1.1 416 Range Not Satisfiable
Content-Range: bytes */5000
Cache-Control: private, no-store
```

Không được trả `206` với phạm vi không tồn tại hoặc `Content-Length` không khớp body. Nếu server **bỏ qua Range**, một response `200 OK` với toàn bộ nội dung có thể phù hợp; client phải hiểu `200` lúc đó là bản đầy đủ và không nối bytes vào phần đã tải như thể đang nhận `206`.

### 12.2. If-Range và validator

Nếu file có thể thay đổi giữa hai lần tải, client có thể dùng `If-Range` với **strong ETag** phù hợp để yêu cầu tiếp tục tải **chỉ khi biểu diễn vẫn cùng phiên bản**. Nếu điều kiện không thỏa, server gửi toàn bộ biểu diễn thay vì phần range theo quy tắc HTTP.

**Không ghép byte từ hai phiên bản file**: kết quả có thể bị hỏng mà checksum từng đoạn vẫn có vẻ hợp lệ. Một API tải file có phiên bản bất biến hoặc URL gắn checksum/version thường đơn giản hơn cho client xử lý resume.

### 12.3. Nén và Range

Byte range áp dụng lên **biểu diễn được chọn**, nên `Content-Encoding` (ví dụ gzip) ảnh hưởng đến các byte mà range đang đề cập. Nếu client cần resume trên bytes của tệp gốc, hai bên phải hiểu rõ representation và content negotiation; đừng tự cắt range theo file chưa nén rồi gửi header của biến thể nén. Test với `Accept-Encoding` và `Vary` khi CDN/proxy có thể biến đổi dữ liệu.

## 13. Upload file lớn: resumable và chunked upload theo hợp đồng

Với file hàng GiB hoặc mạng di động không ổn định, client không muốn gửi lại cả file từ đầu sau khi mất kết nối. Có thể thiết kế một **upload session** có trạng thái.

### 13.1. Một giao thức chia phần minh họa

1. `POST /v1/upload-sessions` với metadata kích thước, content type và checksum tổng dự kiến; server tạo session.
2. Server trả `201 Created` và `Location: /v1/upload-sessions/us_71`.
3. Client gửi từng phần qua `PUT /v1/upload-sessions/us_71/parts/1`, `.../parts/2`. Mỗi part là body bytes trực tiếp; API quy định kích thước, thứ tự và checksum.
4. Client `GET /v1/upload-sessions/us_71` để biết part đã ghi thành công, không đoán từ việc thiếu response.
5. Client gửi `POST /v1/upload-sessions/us_71/completions` hoặc thao tác tương đương **được hợp đồng định nghĩa** để kết thúc.
6. Server kiểm tra đầy đủ parts, tổng hash, quyền, quét file và tạo resource có thể truy cập khi sẵn sàng.

Ví dụ tạo session:

```http
POST /v1/upload-sessions HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Content-Type: application/json
Idempotency-Key: upload-intent-01

{
  "fileName": "archive.pdf",
  "sizeBytes": 52428800,
  "contentType": "application/pdf"
}
```

Response:

```http
HTTP/1.1 201 Created
Location: /v1/upload-sessions/us_71
Content-Type: application/json

{
  "uploadId": "us_71",
  "partSizeBytes": 5242880,
  "expiresAt": "2026-11-28T12:00:00Z",
  "status": "OPEN"
}
```

PUT part:

```http
PUT /v1/upload-sessions/us_71/parts/1 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Content-Type: application/octet-stream
If-None-Match: *

<binary part bytes>
```

**Đây là giao thức ứng dụng minh họa, không phải chuẩn HTTP resumable upload phổ quát.** Đặc biệt, không mặc định gửi `Content-Range` trong request PUT để “nối vào file” nếu endpoint chưa công bố rõ cơ chế và không kiểm tra quy định HTTP; HTTP Range dùng chính cho GET chọn vùng bytes. Các giao thức upload tiếp tục khác có metadata riêng như offset, chunk ID, checksum và điều kiện xử lý trùng.

### 13.2. Khả năng idempotent ở cấp part

Nếu `PUT /parts/1` được thiết kế là ghi **đúng part số 1** với checksum cố định, retry cùng bytes có thể an toàn. Nếu part đã tồn tại và request dùng `If-None-Match: *`, server có thể trả `412`; client cần đọc trạng thái part/hash để xác minh rằng **đúng nội dung** đã được ghi, chứ không coi mọi `412` là thành công.

Với lệnh hoàn tất session, cần ngăn hai request đồng thời tạo hai attachment; có thể dùng idempotency key, transition trạng thái nguyên tử và uniqueness theo session. Nếu response hoàn tất bị mất, client hỏi session/result trước khi gửi hoàn tất lại.

### 13.3. Chi phí và cleanup của session bỏ dở

Một session có thể không được hoàn tất vì client mất mạng hoặc người dùng bỏ thao tác. Server cần TTL, quota storage, job dọn rác, metric cho upload bỏ dở và quy tắc hủy session. Không giữ vô hạn hàng trăm part chưa xác minh vì chỉ tính quota với file “đã hoàn tất”.

## 14. Direct-to-storage bằng URL ký: tách đường dữ liệu và đường kiểm soát

Với file lớn, một API có thể cấp cho client thông tin để upload thẳng đến object storage. Kiến trúc thường gồm:

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API nghiệp vụ
    participant S as Object Storage
    participant W as Scan Worker
    C->>A: POST /upload-authorizations + metadata
    A-->>C: URL ký có hạn + method/headers
    C->>S: PUT bytes theo URL và điều kiện đã ký
    S-->>C: Xác nhận nhận bytes
    C->>A: POST /uploads/{id}/completions
    A->>S: Xác minh object, kích thước, checksum
    A->>W: Yêu cầu quét và xác nhận metadata
    W-->>A: Kết quả quét
    A-->>C: Attachment READY / REJECTED qua status API
```

Bước xác minh server-side là quan trọng: **không tin hoàn toàn lời client nói “tôi đã upload xong”**. Phải xác nhận object thực sự tồn tại, thuộc đúng upload ID/tenant, kích thước và nội dung phù hợp với điều kiện đã cấp.

### Các điều khoản bảo mật của URL ký

- URL chỉ có hiệu lực trong khoảng thời gian đủ ngắn theo rủi ro, phương thức và vị trí nhận bytes được giới hạn.
- Nếu chữ ký ràng buộc `Content-Type`, checksum hoặc header khác, client phải gửi **đúng** những giá trị đã ký; thay đổi có thể khiến request bị từ chối.
- Không chuyển URL ký vào log công khai, analytics, referrer hoặc tin nhắn không được bảo vệ; URL có thể đóng vai trò capability.
- Quota, rate limit, quyền tạo upload và giới hạn kích thước cần được thực thi cả ở bước cấp quyền lẫn bước xác minh.
- Object phải ở vùng private/quarantine trước khi kiểm tra; không để client quyết định vị trí public tùy ý.
- Khi URL hết hạn, API cần có cơ chế cấp lại hoặc phục hồi session, không buộc tạo ý định nghiệp vụ mới không kiểm soát.

**Một URL ký có hạn không thay thế toàn bộ authorization của ứng dụng.** Quyết định file được liên kết vào hồ sơ nào, ai được tải, khi nào có hiệu lực phải do service có thẩm quyền xác nhận.

## 15. Download an toàn: phân quyền, cache, URL và chuyển hướng

### 15.1. ID tài nguyên không phải bằng chứng quyền truy cập

`GET /v1/attachments/att_501/content` phải kiểm tra người gọi có quyền xem đúng attachment/hồ sơ hay không. Không chỉ kiểm tra `att_501` tồn tại. Với file nhạy cảm, cần kiểm soát cả **response body, header, caching, logging và CDN**.

### 15.2. Cache phải phù hợp độ nhạy dữ liệu

Một file ảnh công khai bất biến có thể dùng cache công khai với tên phiên bản và TTL dài; một tài liệu nhận dạng cá nhân có thể yêu cầu:

```http
Cache-Control: private, no-store
```

`private` không cho shared cache lưu, còn `no-store` yêu cầu không lưu response trong cache theo chính sách HTTP; hai chỉ thị không hoàn toàn đồng nghĩa. Nếu dùng CDN cho file cá nhân hóa, phải kiểm tra cookie, `Authorization`, token, cache key, `Vary` và giới hạn phạm vi. Một response cache nhầm tenant có thể gây rò rỉ dữ liệu nghiêm trọng.

### 15.3. Redirect khi file nằm ở storage

API có thể trả redirect đến URL tải có hạn nếu hợp đồng cho phép:

```http
HTTP/1.1 303 See Other
Location: https://downloads.example.test/objects/signed-file-url
Cache-Control: no-store
```

Đích `Location` ở đây là URL minh họa; trong thực tế nó có thể mang token ký và phải được bảo vệ. Client cần biết URL thuộc origin được phép, **không tự chuyển tiếp `Authorization` tới host khác**. Một số HTTP library theo redirect khác nhau; cần test chính sách redirect và credential.

`303 See Other` thích hợp khi muốn client lấy biểu diễn từ tài nguyên khác bằng GET. `307`/`308` có quy tắc giữ method khi redirect, nên không dùng bừa nếu việc phát lại POST/PUT sang đích mới có thể gây tác động hoặc lộ thông tin.

### 15.4. Bảo vệ khỏi active content khi download

Nếu server trả file HTML/SVG hoặc loại có thể thực thi trên browser dưới cùng origin với ứng dụng, nội dung tải có thể mang rủi ro XSS/đọc tài nguyên theo phiên. Cần:

- Chính sách allowlist loại file và kiểm tra nội dung trước khi công bố.
- Dùng `Content-Disposition: attachment` khi không muốn nội dung chạy trong browser.
- Cân nhắc `X-Content-Type-Options: nosniff` và tách origin nội dung không tin cậy.
- Không lấy `Content-Type` từ extension do người dùng gửi mà không xác minh.
- Không để tên file và header bị chèn ký tự xuống dòng hoặc nội dung không hợp lệ.

## 16. Timeout, retry và chống trùng khi upload/download

### 16.1. Khi upload không nhận response

Client gửi `POST /v1/attachments`, server đã lưu và tạo resource `att_501`, nhưng response `201` bị mất. Từ phía client, timeout chỉ có nghĩa **không nhận được kết quả**, không chứng minh upload đã thất bại.

Nếu client gửi lại một POST với key mới, hệ thống có thể tạo thêm attachment `att_502`. Với upload quan trọng, hợp đồng cần:

1. Client sinh `Idempotency-Key` ổn định trước lần gửi đầu và giữ nó khi retry cùng một ý định.
2. Server ràng buộc key với tenant, endpoint/operation và metadata/nội dung có ý nghĩa, lưu kết quả bền vững.
3. Hai request cùng key và cùng payload không tạo hai tài nguyên; nếu khác payload, trả lỗi xung đột theo chính sách.
4. Có endpoint tra cứu theo upload/session/clientRequestId nếu response ban đầu mất.
5. Quản lý thời hạn lưu key, điều kiện chống trùng đồng thời và trạng thái đang quét/đang xử lý.
6. Nếu không biết chắc kết quả, client đối soát thay vì tạo lệnh mới một cách mù quáng.

**Idempotency-Key là hợp đồng ứng dụng nếu server hỗ trợ**, không phải tính năng tự động của HTTP POST hoặc `multipart/form-data`. Nếu byte stream lớn, server phải thiết kế cách so khớp payload bằng checksum/metadata và chống gửi hai lần song song; không nhất thiết giữ toàn bộ request body để so sánh.

### 16.2. Retry download khác retry upload

GET là phương thức safe/idempotent theo HTTP nếu endpoint tuân thủ ngữ nghĩa đọc. Retry GET có thể phù hợp hơn, nhưng phải tính đến:

- File có thay đổi phiên bản giữa lần tải đầu và lần retry không?
- Phần bytes đã nhận có được xác minh trước khi nối tiếp không?
- URL ký có hết hạn giữa chừng không?
- Download có bị giới hạn tốc độ hoặc quota truy cập không?
- Có thể tải qua một host mới mà không gửi nhầm token không?

Với file nhỏ có URL ổn định, retry GET toàn bộ có thể đơn giản. Với file lớn, dùng `Range`/`If-Range` và validator mạnh nếu server hỗ trợ.

### 16.3. Gateway có thể timeout trước khi backend kết thúc

Một proxy hoặc gateway trả `504 Gateway Timeout` khi upstream chậm không chứng minh file chưa được lưu. Cần bảo đảm gateway/service mesh không tự động retry POST upload tùy tiện. Nếu stream lớn bị ngắt ở một hop, backend có thể đã nhận phần lớn bytes; quy trình staging/cleanup và operation status phải xử lý trạng thái không chắc chắn.

## 17. Hiệu năng và quan sát vận hành

Upload/download là những tác vụ tiêu thụ băng thông và tài nguyên đáng kể. Cần thiết kế đường đi dữ liệu để không làm chậm các API JSON thông thường.

| Khía cạnh | Giải pháp cần cân nhắc | Điều cần đo/kiểm thử |
|---|---|---|
| **Streaming** | Stream bytes đến staging thay vì giữ toàn bộ file trong RAM | Peak memory, backpressure, timeouts. |
| **Giới hạn request** | Giới hạn từ gateway đến service và storage | `413`, quota, số part, request dở. |
| **Quét/biến đổi** | Worker bất đồng bộ, hàng đợi có kiểm soát, quarantine | Độ trễ `PENDING_SCAN` → `READY`, tỷ lệ lỗi. |
| **Resumable upload** | Session và part retry độc lập | Tỷ lệ hoàn tất, bytes gửi lại, TTL cleanup. |
| **Download lớn** | Range, CDN có kiểm soát, URL có hạn | Throughput, 206/416, cache hit, độ mới. |
| **Checksum** | Xác minh tính toàn vẹn ở ranh giới phù hợp | Mismatch, hash compute cost, corrupted files. |
| **Bảo mật** | Storage private, authz theo attachment, scan, no-sniff | Truy cập cross-tenant, tệp độc hại, token leak. |
| **Tracing/audit** | upload ID, attachment ID, operation ID và trace context | Nối được log client–gateway–service–storage. |

Trong log, không nên ghi nguyên file bytes, URL ký, token hoặc metadata nhạy cảm. Có thể ghi kích thước, MIME được xác minh, mã kết quả, ID tài nguyên, trạng thái scan, tenant đã ẩn danh theo policy, thời gian và lý do từ chối. Khi gửi event `AttachmentReady`, cần event ID/version để consumer xử lý trùng hoặc sai thứ tự.

Cũng cần xác định **chi phí lưu trữ** và vòng đời: file staging/quarantine giữ bao lâu, bản thumbnail có thể tái tạo không, data retention/erase có được kiểm soát theo chính sách, và cách xóa file liên quan khi tài nguyên nghiệp vụ bị xóa.

## 18. Kiểm thử hợp đồng end-to-end

Hãy kiểm thử **qua chính endpoint công khai** mà client sử dụng, gồm gateway, reverse proxy, CDN/storage nếu có. Không chỉ test parser multipart trong unit test.

| Tình huống | Kỳ vọng |
|---|---|
| Multipart đúng boundary và đủ part bắt buộc | Server nhận và xác thực đúng field/file; trả status và resource theo hợp đồng. |
| Thiếu boundary hoặc boundary không khớp body | Từ chối cú pháp; không tạo attachment READY. |
| `documentType` thiếu, trùng hai lần hoặc ngoài enum | Trả lỗi validation nhất quán, không tùy ý chọn một giá trị. |
| `metadata` là JSON part đúng schema | Parse được Unicode, kiểu trường, giới hạn và quyền. |
| `metadata` gửi text thay vì JSON | Chấp nhận hoặc từ chối đúng theo hợp đồng, không tự ép kiểu tùy parser. |
| Một part file rỗng hoặc sai extension | Validation theo loại file; không công bố tệp không hợp lệ. |
| Extension là .pdf nhưng bytes không phải PDF | Không tin filename; kiểm tra nội dung thực tế. |
| File vượt max nhưng không có `Content-Length` | Server vẫn giới hạn bytes thực nhận, cleanup đúng. |
| Gửi quá nhiều part hoặc nhiều field trùng tên | Không gây resource exhaustion hoặc diễn giải mơ hồ. |
| Filename chứa đường dẫn, ký tự điều khiển, Unicode | Không tạo path traversal/header injection; lưu và trả tên an toàn. |
| Multipart có một file lỗi, một file hợp lệ | Hành vi all-or-nothing hoặc partial success đúng contract. |
| Upload thành công nhưng scan chưa xong | Resource không thể download khi chưa READY; status phản ánh đúng. |
| Scan thất bại hoặc worker restart | Trạng thái cuối/đối soát/cleanup đúng, không bỏ quên file công khai. |
| POST commit xong nhưng response bị mất | Retry cùng key/tra cứu không tạo hai attachment. |
| PUT có `If-None-Match: *` vào file đã tồn tại | Trả `412` theo precondition, không ghi đè. |
| Hai upload session hoàn tất đồng thời | Không tạo hai kết quả từ cùng session; checksum và trạng thái đúng. |
| GET file có `Content-Disposition` | Browser nhận tên hợp lệ, đúng MIME và bytes. |
| HEAD file | Metadata nhất quán với GET, không có body. |
| Range hợp lệ `bytes=0-1023` | `206`, `Content-Range` và length chính xác. |
| Range vượt kích thước | `416` và Content-Range phù hợp nếu có, không đưa dữ liệu sai. |
| Resume khi ETag thay đổi | Không ghép bytes của hai phiên bản. |
| File cá nhân hóa và người khác tenant | Không tải/đọc metadata trái quyền, không rò từ shared cache. |
| Redirect sang URL tải có hạn | Không gửi Authorization sang origin không được phép, TTL được tôn trọng. |
| URL ký hết hạn sau khi upload xong | Có cơ chế xin URL hợp lệ hoặc tra cứu resource, không tạo upload trùng. |

### 18.1. Gửi multipart bằng curl

Trong môi trường thử nghiệm có file `./evidence.pdf`, có thể gọi:

```bash
curl -i --max-time 60 \
  -H 'Authorization: Bearer <test_token>' \
  -F 'documentType=IDENTITY_PROOF' \
  -F 'metadata={"caseId":"case_42","description":"Tài liệu xác minh"};type=application/json' \
  -F 'file=@./evidence.pdf;type=application/pdf' \
  'https://api.example.test/v1/attachments'
```

`-F` tự tạo multipart body và boundary. Không tự đặt `Content-Type: multipart/form-data` thiếu boundary. Khi thao tác với file thật, tránh để token trong shell history, và sử dụng credential test an toàn.

### 18.2. Tải file và kiểm tra response

```bash
curl -i --max-time 30 \
  -H 'Authorization: Bearer <test_token>' \
  'https://api.example.test/v1/attachments/att_501'
```

Khi muốn lưu bytes **không trộn header vào file**:

```bash
curl --fail-with-body --location --max-time 60 \
  -H 'Authorization: Bearer <test_token>' \
  --output downloaded-report.csv \
  'https://api.example.test/v1/reports/r_501/content'
```

Tùy công cụ và chính sách redirect, cần kiểm soát việc chuyển credential sang host khác. `--location` tự theo redirect nên chỉ dùng với những host đã được kiểm tra và không dựa vào URL do bên không tin cậy cung cấp. `example.test` chỉ là miền ví dụ, không phải API thật.

Kiểm tra partial download:

```bash
curl -i --max-time 30 \
  -H 'Range: bytes=0-1023' \
  'https://api.example.test/v1/files/f_17/content'
```

Với binary response, dùng cách lưu header riêng và output riêng trong test thực tế để tránh nội dung nhị phân làm rối terminal.

## 19. Bài tập tình huống: nền tảng tiếp nhận chứng từ

Một nền tảng kế toán có yêu cầu:

- Người dùng gửi PDF hóa đơn (tối đa 20 MiB), mã doanh nghiệp và ghi chú.
- Có thể gửi thêm hai ảnh JPEG chụp chứng từ.
- Tệp phải được quét an toàn trước khi nhân viên kế toán tải xuống.
- Khi nhận file, hệ thống tạo attachment ID và scan job. Scan có thể mất vài phút.
- Client thường dùng mạng di động; mất response sau khi upload là tình huống thường gặp.
- PDF sau khi sẵn sàng được tải qua URI ổn định với quyền theo tenant; báo cáo lớn hỗ trợ Range.
- Thư viện client hiện định tự gửi `Content-Type: multipart/form-data` **không có boundary**.
- Một thành viên đề nghị lưu file trực tiếp dưới tên `filename` và cho phép người dùng truy cập qua URL public.

### Câu hỏi

1. Chọn mô hình upload nào cho PDF + metadata + ảnh phụ? Nêu tên part, media type và giới hạn.
2. Vì sao request-level `multipart/form-data` cần boundary? Browser/curl nên xử lý thế nào?
3. Khi server đã lưu attachment nhưng chưa scan, có thể trả `201` hay `202`? Phải làm rõ ý nghĩa gì?
4. Nếu mất response `201` hoặc `202` sau khi server ghi dữ liệu, client cần cơ chế nào để không tạo file trùng?
5. Vì sao không thể tin `filename`, extension và part-level `Content-Type`?
6. Hãy thiết kế response download PDF với `Content-Type`, `Content-Disposition` và `Cache-Control` phù hợp.
7. Với một file dài 5000 byte, request `Range: bytes=0-1023` thành công phải trả metadata nào? Khi file đã đổi phiên bản thì làm sao tránh ghép byte sai?
8. Nếu bộ phận kế toán muốn tải qua URL ký có hạn, cần kiểm soát quyền, TTL và chuyển credential ra sao?
9. Hãy nêu ít nhất năm contract tests ưu tiên cho tính đúng đắn và bảo mật.

### Gợi ý trả lời

- **(1)** Có thể dùng `POST /v1/attachments` với `multipart/form-data`: part `file` là PDF bắt buộc, `companyCode` là text bắt buộc, `note` tùy chọn, `images` lặp 0–2 lần là JPEG. Quy định max per-file, tổng body, part count và validation.
- **(2)** Boundary định ranh giới các part; để HTTP library/browser/curl tạo body và header tương ứng. Không gửi header multipart trống tham số.
- **(3)** `201` phù hợp nếu **attachment resource đã tạo**, nhưng body phải ghi rõ `PENDING_SCAN` và chưa cho tải. `202` phù hợp nếu request được **tiếp nhận để xử lý và chưa hoàn thành**; location status là quy ước API phải được mô tả. Không dùng status như cam kết quét đã xong.
- **(4)** Client sinh key/ID ý định ổn định, server chống trùng và có endpoint tra cứu resource/operation; timeout không tự chứng minh lệnh thất bại.
- **(5)** Tên và MIME do client khai, có thể giả mạo hoặc chứa path traversal; lưu bằng storage key server cấp, kiểm tra bytes và quét an toàn.
- **(6)** `Content-Type: application/pdf`, `Content-Disposition: attachment; filename="invoice.pdf"`, `Cache-Control: private, no-store` nếu tài liệu riêng; kiểm tra authz ở endpoint content.
- **(7)** `206 Partial Content`, `Content-Range: bytes 0-1023/5000`, `Content-Length: 1024` và validator phù hợp; dùng `If-Range`/strong ETag khi resume.
- **(8)** URL ký có thời gian sống ngắn, không log/đăng công khai, kiểm soát origin và credential; mỗi lần tải vẫn phải phù hợp chính sách ủy quyền/capability đã thiết kế.
- **(9)** Test boundary lỗi, MIME giả, file quá lớn, tên traversal, response mất sau commit, scan fail, cross-tenant download, Range/ETag và cache riêng.

**Bài tập mở rộng:** Thiết kế một flow upload session gồm 3 part, giả lập mất response ở part 2 và lúc hoàn tất. Viết lại hợp đồng sao cho client kiểm tra được part đã lưu, server không tạo hai attachment, và không có file nào ở trạng thái `READY` trước khi kiểm tra checksum và quét an toàn.

## 20. Checklist trước khi công bố hợp đồng

- [ ] Đã chọn rõ **binary body**, `multipart/form-data`, upload session hay direct-to-storage.
- [ ] Với multipart, đã mô tả **boundary, tên part, MIME per-part, số lần lặp, thứ tự và JSON metadata**.
- [ ] Đã xác định required/optional/null, enum, độ dài, số part và giới hạn bytes.
- [ ] Server không tin `filename`, extension và MIME client; có kiểm tra bytes, parser và quét theo rủi ro.
- [ ] File không an toàn hoặc upload dở không được công bố; có staging/quarantine và cleanup.
- [ ] Đã định nghĩa rõ **tài nguyên nào đã tạo** khi trả `201` và **việc gì chưa xong** khi trả `202`.
- [ ] Có `Location`/status URL, state machine và cách tra cứu kết quả sau timeout.
- [ ] Retry có giới hạn; Idempotency-Key hoặc upload session tránh tạo tác động trùng.
- [ ] Download có `Content-Type` chính xác, `Content-Disposition` phù hợp và xử lý filename an toàn.
- [ ] Nếu hỗ trợ resume, `Range`, `206`, `416`, `ETag`/`If-Range` được kiểm thử đúng trên bytes của representation.
- [ ] Có phân quyền theo tài nguyên và tenant, kiểm soát CDN/cache, URL ký và redirect.
- [ ] Có quota, backpressure, timeout, cleanup TTL và quan sát vận hành.
- [ ] OpenAPI, ví dụ client và contract tests đồng nhất; không chỉ test endpoint nội bộ.
- [ ] Khả năng tương thích khi đổi tên part, media type, giới hạn file hoặc URL đã được hoạch định.

## 21. Ghi nhớ

**Hợp đồng file API không chỉ là “POST upload” và “GET download”.** Dữ liệu multipart có cấu trúc riêng gồm boundary, các part, `Content-Disposition` và media type của từng part. Upload binary trực tiếp, form-data và giao thức resumable là các lựa chọn khác nhau; cần chọn theo nhu cầu nghiệp vụ, kích thước file và điều kiện mạng.

Hệ thống phải bảo vệ ranh giới giữa **nhận bytes, kiểm tra nội dung, tạo resource và công bố file**. `201` và `202` có ý nghĩa khác nhau; khi mất response, client không được mặc định upload thất bại. Download cần bảo toàn bytes, tên file, MIME, quyền truy cập và chính sách cache; với file lớn, byte-range và validator giúp tải tiếp an toàn khi hợp đồng hỗ trợ. Một thiết kế đáng tin cậy phải được kiểm chứng qua **gateway, service, storage, scan worker và client thực tế**.

**Tài liệu tham khảo:** [RFC 7578 — Returning Values from Forms: multipart/form-data](https://www.rfc-editor.org/rfc/rfc7578) (boundary, part, filename); [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) (method, status, Range, conditional requests); [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111); [RFC 6266 — Content-Disposition in HTTP](https://www.rfc-editor.org/rfc/rfc6266) (download filename); [RFC 8187 — Character Encoding and Language for HTTP Header Field Parameters](https://www.rfc-editor.org/rfc/rfc8187); [RFC 9530 — Digest Fields](https://www.rfc-editor.org/rfc/rfc9530) (kiểm tra toàn vẹn nội dung); [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457); [OpenAPI Specification](https://spec.openapis.org/oas/latest.html) (mô tả multipart); [OWASP File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html) (phòng vệ cho file upload).
