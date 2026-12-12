# Quy định input contract cho từng endpoint

Mỗi endpoint nhận dữ liệu từ bên ngoài cần có một input contract rõ ràng: endpoint chấp nhận dữ liệu gì, ở định dạng nào, giới hạn ra sao, ai được phép gửi, hệ thống sẽ từ chối trường hợp nào và dữ liệu được dùng vào mục đích gì. Contract là thỏa thuận kỹ thuật giữa client và server, đồng thời là một kiểm soát bảo mật. Khi hợp đồng chỉ được mô tả chung chung hoặc suy ra từ entity nội bộ, các endpoint dễ chấp nhận dữ liệu thừa, kiểu không mong đợi, giá trị vượt giới hạn hoặc những trường mà người gọi không được quyền thay đổi.

Quy định input contract cho từng endpoint nghĩa là thiết kế và quản lý các quy tắc đầu vào ở cấp thao tác cụ thể, thay vì chỉ đặt một bộ kiểm tra chung cho toàn ứng dụng. Endpoint tạo tài khoản, cập nhật hồ sơ, chuyển tiền, tải tệp, tìm kiếm và nhận webhook có mục đích và rủi ro khác nhau; do đó chúng cần hợp đồng khác nhau. Một tiêu chuẩn chung vẫn cần thiết để bảo đảm tính nhất quán, nhưng mỗi endpoint phải công bố rõ các trường, giới hạn, quyền và hành vi lỗi áp dụng cho chính nó.

Input contract không chỉ là JSON Schema hay OpenAPI. Nó bao gồm cả lớp truyền tải, parse, schema validation, canonicalization, kiểm tra nghiệp vụ, xác thực và phân quyền, giới hạn tài nguyên, xử lý lỗi, logging và quy trình thay đổi phiên bản. Các phần này cần được mô tả đủ rõ để lập trình viên, người kiểm thử, nhóm vận hành và người tích hợp đều hiểu cùng một hành vi.

## 1. Vì sao phải định nghĩa contract riêng cho từng endpoint?

Một ứng dụng có thể có nhiều endpoint nhận JSON nhưng không có nghĩa chúng được phép nhận cùng một hình dạng dữ liệu. Ví dụ:

| Endpoint | Dữ liệu client được phép gửi | Dữ liệu do server kiểm soát |
|---|---|---|
| `POST /accounts` | Tên hiển thị, email, mật khẩu ban đầu | ID, tenant, role mặc định, trạng thái xác minh, password hash |
| `PATCH /accounts/{id}/profile` | Tên hiển thị và email theo chính sách cập nhật | Chủ sở hữu, role, trạng thái khóa, thời điểm cập nhật |
| `POST /transfers` | Tài khoản nhận, số tiền, mã tiền tệ, idempotency key | Người khởi tạo, tài khoản nguồn được phép, trạng thái giao dịch, phí và dấu vết kiểm toán |
| `POST /documents` | Metadata được phép và nội dung file theo giới hạn | Đường dẫn lưu trữ, object ID, trạng thái quét, quyền truy cập |
| `GET /search` | Từ khóa, bộ lọc allowlist, phân trang có giới hạn | Phạm vi tenant, quyền xem, giới hạn truy vấn và thứ tự mặc định |
| `POST /webhooks/provider-x` | Payload theo schema của nhà cung cấp | Danh tính webhook đã xác minh, tenant ánh xạ, trạng thái xử lý và khóa chống phát lại |

Nếu mọi endpoint dùng chung một DTO rộng hoặc bind trực tiếp vào entity, trường hợp lệ ở thao tác này có thể trở thành quyền ghi ngoài ý muốn ở thao tác khác. Ví dụ, `role` có thể là trường đầu vào của endpoint quản trị nhưng tuyệt đối không phải trường đầu vào của endpoint cập nhật hồ sơ thông thường. Contract theo endpoint giúp giới hạn quyền ở mức thao tác và giảm rủi ro mass assignment.

Contract rõ ràng cũng làm giảm sự phụ thuộc vào chi tiết triển khai. Thay đổi entity, ORM hoặc cấu trúc database không nên tự động thay đổi API công khai. Client cần dựa vào hợp đồng ổn định, còn server có thể thay đổi nội bộ mà không vô tình mở thêm trường hoặc làm thay đổi cách parse.

## 2. Mẫu thông tin bắt buộc trong một input contract

Mỗi endpoint có khả năng thay đổi trạng thái hoặc xử lý dữ liệu không tin cậy nên có một bản mô tả tối thiểu gồm các mục sau:

1. **Mục đích và tác dụng phụ:** endpoint thực hiện thao tác gì, tạo/cập nhật tài nguyên nào, có phát event, gửi thông báo hoặc gọi hệ thống khác không.
2. **Danh tính và quyền:** loại caller được phép, quyền cần có, phạm vi tenant/resource và nguồn xác định actor. Không lấy quyền từ trường do client tự khai báo.
3. **Phương thức và định dạng:** HTTP method, path, content type, charset, encoding, quy tắc nén và các header bắt buộc.
4. **Schema:** trường bắt buộc/tùy chọn, kiểu, miền giá trị, enum, định dạng, cấu trúc lồng nhau, chính sách trường lạ và ý nghĩa của `null`.
5. **Giới hạn tài nguyên:** kích thước body, độ dài chuỗi, số phần tử, độ sâu, số file, kích thước file, timeout, phân trang và tốc độ gọi.
6. **Quy tắc canonicalization:** trường nào được chuẩn hóa, chuẩn hóa ở đâu, biểu diễn chuẩn được dùng để validate và so sánh ra sao.
7. **Quy tắc nghiệp vụ:** quan hệ giữa các trường, trạng thái được phép, kiểm tra tham chiếu, tenant, quyền và idempotency.
8. **Hành vi lỗi:** mã HTTP hoặc mã lỗi, trường thông tin được trả, khả năng retry, cách xử lý request sai và điều kiện không tạo tác dụng phụ.
9. **Logging và audit:** dữ liệu nào được ghi, dữ liệu nào phải che, correlation ID, sự kiện bảo mật và thời hạn lưu.
10. **Phiên bản và tương thích:** version hiện tại, quy tắc thay đổi, thời gian hỗ trợ client cũ và chủ sở hữu contract.

Các mục này cần được mô tả theo mức độ rủi ro. Endpoint nhận một truy vấn tìm kiếm có thể cần giới hạn độ dài, filter allowlist và rate limit. Endpoint chuyển tiền còn cần idempotency, kiểm tra số dư, quyền tài khoản nguồn, đơn vị tiền tệ, giới hạn giao dịch và audit. Không nên áp một mẫu kiểm tra quá sơ sài cho endpoint nhạy cảm chỉ vì nó cũng nhận JSON.

## 3. Quy định kiểu dữ liệu và trường được phép

Contract phải xác định rõ từng trường có ý nghĩa gì và ai được phép cung cấp giá trị. Tránh các mô tả như “object tùy ý”, “chuỗi hợp lệ” hoặc “mảng các phần tử” mà không có giới hạn. Với mỗi trường, cần ghi:

- Tên và ý nghĩa nghiệp vụ; không dùng cùng một tên cho hai ý nghĩa khác nhau.
- Kiểu dữ liệu chính xác; không tự động nhận cả số lẫn chuỗi số nếu hợp đồng chỉ cho một dạng.
- Bắt buộc hay tùy chọn; phân biệt trường bị thiếu với trường có giá trị `null`.
- Độ dài, miền số, số phần tử, pattern và enum được phép.
- Có được canonicalize hay không, quy tắc chuẩn hóa nào được áp dụng.
- Có nhạy cảm hay không và có được xuất hiện trong response/log hay không.
- Nguồn có thẩm quyền: client, principal đã xác thực, server, database hoặc dịch vụ tin cậy.

Ví dụ, trong request chuyển tiền, client có thể gửi `destinationAccountId`, `amountMinor` và `currency`. `sourceAccountId` có thể được lấy từ tài khoản đã chọn nhưng vẫn phải kiểm tra quyền của actor; `initiatedBy`, `tenantId`, `status`, `fee` và `approvedBy` cần được xác định bởi server hoặc domain theo chính sách. Không cho client gửi `status: "COMPLETED"` để bỏ qua quy trình xử lý.

Với object lồng nhau, chỉ nhận các trường thực sự cần cho thao tác. Nếu request tạo đơn hàng cần sản phẩm và số lượng, nhận `productId` cùng `quantity`; tải sản phẩm và giá từ nguồn có thẩm quyền. Không nhận nguyên object `Product` rồi gắn vào entity. Với danh sách, quy định `minItems`, `maxItems`, tính duy nhất, thứ tự có ý nghĩa hay không và cách xử lý phần tử trùng.

Chính sách trường không được khai báo cũng cần rõ. Với endpoint nhạy cảm, từ chối unknown property giúp phát hiện client gửi sai contract và tránh trường bất ngờ bị bind. Nếu cần mở rộng, tạo vùng `extensions` riêng với allowlist tên, kiểu, kích thước và số lượng. Không mở toàn bộ object chỉ để tránh phải version contract.

## 4. Mô tả contract bằng OpenAPI và schema

OpenAPI giúp công bố hợp đồng HTTP theo cách máy có thể đọc, sinh tài liệu, tạo client và chạy kiểm tra contract. Với OpenAPI 3.1, schema request có thể dùng ngữ nghĩa tương thích JSON Schema 2020-12. Tuy nhiên, tài liệu OpenAPI chỉ hữu ích khi được đồng bộ với validator và hành vi thực tế của server.

Ví dụ rút gọn cho endpoint cập nhật hồ sơ:

```yaml
openapi: 3.1.0
info:
  title: Account API
  version: 1.0.0
paths:
  /accounts/{accountId}/profile:
    patch:
      operationId: updateAccountProfile
      summary: Cập nhật hồ sơ tài khoản
      parameters:
        - name: accountId
          in: path
          required: true
          schema:
            type: string
            format: uuid
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/UpdateProfileRequest'
      responses:
        '200':
          description: Hồ sơ đã được cập nhật
        '400':
          description: Request không đúng contract
        '401':
          description: Chưa xác thực
        '403':
          description: Không có quyền cập nhật tài khoản
        '404':
          description: Không tìm thấy tài khoản trong phạm vi được phép
        '409':
          description: Xung đột trạng thái hoặc phiên bản dữ liệu
        '413':
          description: Request body vượt giới hạn
        '415':
          description: Content-Type không được hỗ trợ
components:
  schemas:
    UpdateProfileRequest:
      type: object
      additionalProperties: false
      minProperties: 1
      properties:
        displayName:
          type: string
          minLength: 1
          maxLength: 80
        email:
          type: string
          format: email
          maxLength: 254
```

Schema này mô tả các trường client được phép gửi và giới hạn cơ bản. Contract còn cần nêu rõ semantics của PATCH: trường bị bỏ qua giữ nguyên giá trị; `null` bị từ chối trong ví dụ này; email mới có thể phải qua xác minh trước khi trở thành email hoạt động. `format: email` không chứng minh địa chỉ tồn tại hoặc người gửi sở hữu nó.

OpenAPI không tự áp đặt tất cả kiểm soát. Nó không chứng minh actor có quyền với `accountId`, không giới hạn CPU của business logic, không tự bảo đảm body byte đã được giới hạn ở ingress và không thay thế output encoding. Những quy tắc này phải được triển khai trong middleware, validator, service, gateway và hệ thống vận hành tương ứng. Nếu dùng `format`, cần xác nhận validator runtime thật sự bật kiểm tra format; không giả định mọi công cụ đều xử lý giống nhau.

## 5. Chuẩn hóa, validation và kiểm tra nghiệp vụ

Input contract cần phân biệt ba bước:

- **Canonicalization:** đưa biểu diễn về dạng chuẩn đã định nghĩa, ví dụ chuẩn hóa mã quốc gia theo chữ hoa hoặc xử lý Unicode theo chính sách của identifier.
- **Schema validation:** kiểm tra cấu trúc, kiểu, độ dài, miền giá trị, enum và các giới hạn của dữ liệu.
- **Semantic/business validation:** kiểm tra giá trị có hợp lệ trong trạng thái hệ thống và ngữ cảnh caller hay không, ví dụ tài khoản tồn tại, thuộc đúng tenant và được phép chuyển tiền.

Thứ tự và vị trí thực hiện phải được quy định rõ. Không trim, đổi chữ hoa/thường, percent-decode hoặc normalize Unicode một cách tự động cho mọi trường. Những thao tác này có thể làm thay đổi ID, chữ ký, mật khẩu hoặc ý nghĩa dữ liệu. Với webhook ký trên raw body, xác minh chữ ký theo đúng byte và quy trình của nhà cung cấp trước khi parse/biến đổi nếu giao thức yêu cầu như vậy. Sau canonicalization, validator và sink cần dùng cùng biểu diễn chuẩn.

Schema hợp lệ không đồng nghĩa request được phép. Một `accountId` đúng UUID có thể thuộc người khác; `productId` có thể tồn tại nhưng không được bán trong tenant hiện tại; `amountMinor` có thể nằm trong miền nhưng vượt hạn mức của người dùng. Quyền và quy tắc nghiệp vụ phải được kiểm tra ở server sau khi parse, không tin các trường `ownerId`, `tenantId` hoặc `isAdmin` trong body.

Không dùng một hàm sanitize chung để biến mọi input thành an toàn. Contract quy định dữ liệu được chấp nhận và các phép biến đổi được phép. Output encoding phải diễn ra ở nơi sử dụng theo ngữ cảnh HTML, JavaScript, URL, JSON, SQL hoặc shell. Một chuỗi được chấp nhận theo contract vẫn có thể cần encode khi render; việc nó hợp lệ không chứng minh nó an toàn cho mọi sink.

## 6. Quy định content type, encoding và giới hạn tài nguyên

Mỗi endpoint cần công bố định dạng nhận, ví dụ `application/json` hoặc `multipart/form-data`, charset được hỗ trợ và cách xử lý request không đúng định dạng. Không âm thầm đoán encoding, chuyển ký tự lỗi thành ký tự thay thế hoặc chấp nhận nhiều định dạng hơn hợp đồng. Với JSON, cần thống nhất cách xử lý UTF-8, duplicate keys, trailing tokens và `null`.

Giới hạn body phải được áp dụng trước khi parse ở reverse proxy/API gateway và ở ứng dụng. Không chỉ dựa vào `Content-Length`, vì request có thể được truyền theo streaming hoặc chunked. Bộ đọc phải đếm byte thực tế và dừng khi vượt giới hạn. Nếu cho phép nén, giới hạn cả kích thước nén và sau giải nén để tránh decompression bomb. Cần có timeout đọc body, giới hạn kết nối đồng thời và chính sách từ chối request quá chậm.

Giới hạn cần phù hợp với loại endpoint:

| Loại input | Giới hạn cần công bố |
|---|---|
| JSON object | Byte body, độ sâu lồng nhau, độ dài string/number, số thuộc tính |
| Collection/batch | Số phần tử, số cấp lồng, kích thước mỗi phần tử và tổng chi phí xử lý |
| Search/filter | Độ dài từ khóa, số filter, tập field/sort allowlist, page size tối đa |
| File upload | Số file, kích thước từng file/tổng, loại nội dung dự kiến, thời gian upload và quota |
| Webhook/message | Kích thước payload, phiên bản schema, thời gian xử lý, retry và DLQ |
| URL/query parameter | Độ dài URL, số tham số, số lần lặp và quy tắc duplicate parameter |

Không đặt một giới hạn cực lớn chỉ để tránh lỗi cho một client. Giới hạn nên dựa trên nhu cầu nghiệp vụ, năng lực dịch vụ và ngân sách tài nguyên; trường hợp cần xử lý dữ liệu lớn nên dùng luồng upload/import riêng, streaming hoặc batch bất đồng bộ.

## 7. Contract riêng cho file upload và dữ liệu nhị phân

Endpoint tải file cần quy định riêng về multipart field, số lượng file, kích thước, tên file, metadata và hành vi khi một file không hợp lệ. `Content-Type` và phần mở rộng do client gửi chỉ là gợi ý, không chứng minh loại nội dung thực tế. Server cần kiểm tra signature/magic bytes, phân tích định dạng theo thư viện an toàn, quét malware theo chính sách và lưu file trong vùng không thực thi.

Không dùng tên file từ client làm đường dẫn lưu trữ. Tạo object ID hoặc tên lưu trữ do server cấp; giữ tên gốc như metadata đã kiểm soát nếu cần hiển thị. Canonicalize và kiểm tra tên khi hiển thị, ngăn path traversal, kiểm soát symlink và bảo đảm file được tải xuống với header phù hợp. Không phục vụ file upload trực tiếp từ cùng origin có quyền thực thi script nếu không cần thiết.

Contract cũng cần quy định trạng thái xử lý bất đồng bộ: file mới tải lên có thể ở trạng thái `PENDING_SCAN`, chưa được tải xuống hoặc chia sẻ cho tới khi quét hoàn tất. Không nhận trường `scanStatus: "CLEAN"` từ client. Nếu upload thành công nhưng quét thất bại, endpoint phải mô tả trạng thái và quy trình retry/quarantine, không tự đánh dấu an toàn.

## 8. Xác thực, phân quyền, idempotency và tác dụng phụ

Mỗi contract cần nói rõ endpoint yêu cầu danh tính nào và quyền gì. Xác thực chứng minh caller là ai; phân quyền xác định caller có thể thực hiện hành động trên tài nguyên cụ thể hay không. Kiểm tra quyền phải dựa trên principal đã xác thực và dữ liệu tài nguyên được tải từ nguồn tin cậy, không dựa vào `userId`, `ownerId` hoặc `tenantId` do body tự khai báo.

Với thao tác tạo giao dịch, thanh toán, đặt hàng hoặc phát lệnh, contract nên xác định idempotency key: vị trí truyền, định dạng, phạm vi duy nhất, thời hạn lưu và hành vi khi cùng key được gửi lại với payload khác. Server phải lưu kết quả hoặc dấu idempotency một cách nhất quán với tác dụng phụ để retry không tạo giao dịch thứ hai. Không coi một header có tên `Idempotency-Key` là đủ nếu không có logic lưu và so khớp.

Contract cần chỉ rõ thứ tự xử lý: giới hạn truyền tải, parse, schema validation, xác thực/chữ ký theo giao thức, kiểm tra quyền và nghiệp vụ, idempotency, transaction, phát event và acknowledge. Thứ tự chính xác giữa xác minh chữ ký và parse phụ thuộc giao thức; nhưng không được tạo tác dụng phụ trước khi các kiểm tra cần thiết hoàn tất. Với lỗi không hợp lệ, không ghi một phần dữ liệu hoặc phát event rồi mới trả lỗi.

## 9. Chuẩn hóa lỗi và phản hồi an toàn

Client cần biết request thất bại vì lý do gì để sửa dữ liệu hoặc quyết định retry. Contract nên thống nhất cấu trúc lỗi, ví dụ `code`, `message`, `requestId` và danh sách lỗi field đã được lọc. Không trả stack trace, tên lớp, SQL, đường dẫn nội bộ, schema bí mật, token hoặc raw payload.

Ví dụ response lỗi:

```json
{
  "code": "VALIDATION_FAILED",
  "message": "Request không đáp ứng input contract.",
  "requestId": "req_8a71c2",
  "fieldErrors": [
    {
      "field": "amountMinor",
      "rule": "minimum",
      "message": "Giá trị phải lớn hơn hoặc bằng 1."
    }
  ]
}
```

Chỉ trả tên field và quy tắc cần thiết; không phản chiếu toàn bộ giá trị do attacker gửi vào response. Nếu message lỗi chứa dữ liệu không tin cậy, encode theo ngữ cảnh response và không để chuỗi đó điều khiển cấu trúc JSON/HTML.

Mã lỗi phải giúp client phân biệt các trường hợp:

- `400 Bad Request`: cú pháp hoặc dữ liệu không đáp ứng contract.
- `401 Unauthorized`: thiếu hoặc không hợp lệ thông tin xác thực.
- `403 Forbidden`: caller đã xác thực nhưng không có quyền thao tác.
- `404 Not Found`: tài nguyên không tồn tại hoặc chính sách không tiết lộ sự tồn tại.
- `409 Conflict`: xung đột trạng thái, version hoặc idempotency key dùng lại với payload khác.
- `413 Content Too Large`: body vượt giới hạn.
- `415 Unsupported Media Type`: content type không được hỗ trợ.
- `429 Too Many Requests`: vượt rate limit; có thể kèm `Retry-After` theo chính sách.

Lỗi validation/schema thường không thể khắc phục bằng retry cùng payload. Lỗi hạ tầng tạm thời có thể retry theo backoff. Contract cần mô tả hành vi retry và bảo đảm idempotency cho các thao tác có tác dụng phụ.

## 10. Versioning và quản lý thay đổi contract

Contract cần có chủ sở hữu và quy trình thay đổi. Một thay đổi có thể phá vỡ client dù code server vẫn biên dịch thành công. Thay đổi kiểu, ý nghĩa trường, miền giá trị, trường bắt buộc, chính sách unknown field hoặc hành vi lỗi đều có thể là breaking change.

Một số nguyên tắc quản lý phiên bản:

- Không thay đổi ý nghĩa trường hiện tại trong cùng version.
- Thêm trường tùy chọn chỉ khi chính sách tương thích cho phép và server/client cũ xử lý được trường đó.
- Thêm trường bắt buộc, đổi kiểu hoặc thu hẹp miền giá trị thường cần version mới hoặc giai đoạn chuyển tiếp có kiểm soát.
- Không âm thầm chấp nhận kiểu cũ và kiểu mới nếu chúng có thể tạo cách diễn giải khác nhau giữa các thành phần.
- Công bố thời gian hỗ trợ, kế hoạch ngừng version cũ, cách quan sát mức sử dụng và owner chịu trách nhiệm.
- Với message/event, giữ schema version rõ ràng và kiểm tra tương thích producer/consumer trước khi phát hành.

Không nên dùng versioning để hợp thức hóa việc mở rộng contract vô hạn. Mỗi version vẫn cần allowlist trường, giới hạn và quy tắc bảo mật như nhau. Nếu cần extension, quy định một vùng mở có giới hạn và kiểm tra extension theo đúng mục đích.

## 11. Governance: đưa contract vào quy trình phát triển

Một input contract chỉ có giá trị khi nó được duy trì cùng code. Nên lưu OpenAPI/schema trong repository có version control, gắn với endpoint owner và thay đổi trong cùng pull request với implementation. CI có thể kiểm tra:

- Schema hợp lệ và không có tham chiếu ngoài dự kiến.
- DTO, validator và OpenAPI không lệch nhau ở các trường, kiểu, required, enum và giới hạn.
- Contract mới tương thích với version được hỗ trợ hoặc có ghi nhận breaking change.
- Không có trường nhạy cảm được mở ra ở endpoint không có quyền phù hợp.
- Các endpoint có body đều khai báo content type, byte limit, timeout và error behavior.
- Test contract xác nhận input hợp lệ được chấp nhận, input sai bị từ chối và không tạo side effect.
- API có rate limit, audit/logging và owner theo mức độ rủi ro.

Có thể sinh test từ OpenAPI hoặc schema, nhưng không nên chỉ kiểm tra tài liệu tự nhất quán với chính nó. Cần integration test gửi request thật qua ingress, framework binding, validation và service. Với endpoint nhạy cảm, thêm test quyền truy cập chéo tenant, mass assignment, replay, duplicate request và tác dụng phụ.

Một quy trình review tốt yêu cầu người thay đổi contract giải thích mục đích trường mới, nguồn dữ liệu, quyền ghi, giới hạn, tác động tương thích và nơi dữ liệu được dùng. Reviewer cần kiểm tra cả request và response contract vì endpoint có thể vừa nhận dữ liệu không tin cậy vừa vô tình xuất trường nội bộ. Với dữ liệu nhạy cảm, nhóm security hoặc owner kiểm soát phù hợp cần tham gia theo quy trình của tổ chức.

## 12. Logging, audit và quản lý dữ liệu

Log và audit là một phần của contract vận hành. Ghi nhận request ID, actor đã xác thực, endpoint, kết quả, mã lỗi và các trường cần thiết cho điều tra. Không log toàn bộ body theo mặc định. Mật khẩu, token, cookie, session ID, dữ liệu thanh toán và thông tin cá nhân cần được loại bỏ hoặc che theo chính sách.

Phân biệt log vận hành với audit trail. Log vận hành phục vụ chẩn đoán và có thể lấy mẫu; audit trail ghi hành động quan trọng, actor, tài nguyên, thời điểm và kết quả theo yêu cầu kiểm soát. Không dùng giá trị tùy ý từ client làm metric label có cardinality cao. Encode ký tự CR/LF và ký tự điều khiển trước khi ghi log dạng dòng để ngăn log injection. Quy định thời hạn lưu, quyền truy cập, mã hóa và quy trình xóa dữ liệu.

Nếu endpoint nhận dữ liệu cá nhân hoặc dữ liệu nhạy cảm, contract cần nêu mục đích thu thập, trường bắt buộc, thời hạn lưu và cách xử lý khi người dùng yêu cầu sửa/xóa theo chính sách áp dụng. Không thu thập trường “có thể hữu ích sau này” nếu không có mục đích và căn cứ phù hợp.

## Checklist review input contract

- [ ] Endpoint có mục đích, owner, caller và quyền cần thiết được mô tả.
- [ ] Request DTO/schema riêng, chỉ chứa trường được phép cho thao tác.
- [ ] Kiểu, required/optional/null, enum, miền giá trị, format và unknown field có quy tắc rõ.
- [ ] Content-Type, charset, encoding và cách xử lý parse error được công bố.
- [ ] Có giới hạn body byte, độ sâu, độ dài, collection, file, timeout và rate.
- [ ] Canonicalization có quy tắc rõ; validation và sink dùng cùng biểu diễn chuẩn.
- [ ] Kiểm tra nghiệp vụ, tenant, quyền tài nguyên và idempotency được thực hiện ở server.
- [ ] Không bind trực tiếp vào domain/entity hoặc tin trường quyền do client gửi.
- [ ] Error response không lộ nội bộ và phân biệt lỗi có thể retry với lỗi request.
- [ ] OpenAPI/schema, implementation và integration test được đồng bộ trong CI.
- [ ] Có versioning, owner, review breaking change và kế hoạch deprecation.
- [ ] Log/audit không làm lộ bí mật và có chính sách lưu trữ phù hợp.

Input contract theo endpoint biến việc nhận dữ liệu thành một thỏa thuận có thể review, kiểm thử và quản trị. Khi mỗi thao tác công bố rõ dữ liệu được phép, giới hạn, quyền, hành vi lỗi và tác dụng phụ, nhóm phát triển có thể thay đổi API có kiểm soát, client hiểu đúng kỳ vọng và các lớp bảo vệ input/output được thực thi nhất quán từ ingress tới domain và sink.
