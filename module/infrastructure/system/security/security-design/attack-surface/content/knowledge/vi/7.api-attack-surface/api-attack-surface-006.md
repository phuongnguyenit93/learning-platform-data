# OpenAPI contract

OpenAPI contract là bản mô tả có cấu trúc về giao diện HTTP của một API. Contract cho biết API có những endpoint nào, hỗ trợ phương thức nào, nhận tham số và dữ liệu gì, trả về response ra sao, sử dụng cơ chế xác thực nào và có những phiên bản nào. OpenAPI Specification (OAS) cung cấp định dạng chuẩn để mô tả các thông tin này, thường được lưu dưới dạng YAML hoặc JSON.

Trong quản trị API attack surface, OpenAPI giúp biến một API từ tập route rời rạc thành một danh mục có thể đọc, kiểm tra, so sánh và tự động hóa. Nhóm bảo mật có thể dùng contract để nhận diện điểm vào, phương thức có thể thay đổi dữ liệu, loại thông tin được trả về, cơ chế xác thực và các thay đổi có thể làm tăng bề mặt tấn công.

Một contract tốt giúp giảm khoảng cách giữa thiết kế, triển khai và kiểm thử. Tuy nhiên, tài liệu OpenAPI chỉ mô tả giao diện theo cách nhóm xây dựng nó khai báo. Nó không tự chứng minh hệ thống đang chạy đúng contract, không tự thực thi authorization và cũng không bảo đảm endpoint không được mô tả là không thể truy cập.

## 1. OpenAPI và vai trò trong API attack surface

OpenAPI Specification là một chuẩn mô tả API HTTP độc lập với ngôn ngữ lập trình. Từ một contract, công cụ có thể tạo tài liệu developer, sinh client hoặc server stub, kiểm tra request/response, tạo mock và hỗ trợ kiểm thử.

Trong inventory bảo mật, contract giúp trả lời:

- API được công bố trên server hoặc môi trường nào?
- Có những path và HTTP method nào?
- Endpoint nhận path, query, header hoặc cookie parameter nào?
- Request body và response có cấu trúc gì?
- Dữ liệu nào có thể được đọc, tạo, sửa hoặc xóa?
- Cơ chế xác thực và scope nào được khai báo?
- Endpoint có được đánh dấu deprecated hoặc có kế hoạch thay thế không?
- Có callback, webhook hoặc luồng tích hợp nào được mô tả?
- Thay đổi mới có tạo endpoint, mở rộng dữ liệu hoặc làm yếu yêu cầu bảo mật không?

Một API có thể có nhiều server, phiên bản hoặc nhóm consumer. Contract cần phân biệt môi trường và phạm vi triển khai khi chúng có khác biệt về exposure hoặc chính sách. Một tài liệu duy nhất cho tất cả môi trường có thể che giấu việc endpoint chỉ nên nội bộ nhưng lại được triển khai công khai.

OpenAPI đặc biệt hữu ích khi liên kết với service catalog, API gateway, mã nguồn, CI/CD và kết quả kiểm thử. Khi các nguồn này được đối chiếu, nhóm có thể phát hiện route thực tế không có trong contract, contract đã lỗi thời hoặc endpoint nhạy cảm thiếu mô tả kiểm soát.

## 2. Các thành phần chính của một OpenAPI document

Một tài liệu OpenAPI thường có các phần:

| Thành phần | Vai trò | Nội dung cần chú ý |
|---|---|---|
| openapi | Phiên bản OAS được sử dụng | Phiên bản parser và quy tắc schema tương ứng |
| info | Metadata của API | Tên, mô tả, phiên bản contract, thông tin liên hệ |
| servers | Địa chỉ server cơ sở | Môi trường, hostname và exposure |
| tags | Nhóm operation | Phân nhóm theo chức năng hoặc miền nghiệp vụ |
| paths | Các path và operation | Endpoint, method, parameter, request và response |
| components | Thành phần tái sử dụng | Schema, parameter, response, header và security scheme |
| security | Yêu cầu xác thực ở cấp document hoặc operation | Cơ chế và scope được yêu cầu |
| externalDocs | Tài liệu tham chiếu | Vị trí tài liệu bổ sung, cần quản lý quyền truy cập |

Một operation thường đại diện cho một tổ hợp path và HTTP method. Ví dụ, GET /orders và POST /orders là hai operation khác nhau, dù cùng path. Mỗi operation nên có operationId ổn định và duy nhất để hỗ trợ sinh mã, liên kết kiểm thử và theo dõi thay đổi.

OpenAPI 3.1 sử dụng JSON Schema hiện đại cho phần Schema Object. Khi viết contract, cần chọn đúng phiên bản OAS và dùng cú pháp tương ứng. Không nên trộn tùy tiện các quy tắc của OpenAPI 3.0 với 3.1 vì cách biểu diễn một số kiểu dữ liệu và từ khóa schema khác nhau.

## 3. Mô tả endpoint và phương thức HTTP

Phần paths liệt kê các route mà API cung cấp. Với từng operation, cần khai báo mục đích, tham số, request body, response, security requirement và mã lỗi.

Ví dụ:

~~~yaml
paths:
  /orders/{orderId}:
    get:
      operationId: getOrder
      summary: Get an order
      description: Returns an order visible to the authenticated caller.
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
            format: uuid
      responses:
        '200':
          description: Order found
        '401':
          description: Authentication required
        '403':
          description: Access denied
        '404':
          description: Order not found
~~~

Các điểm cần lưu ý:

- Path parameter thường dùng để định danh tài nguyên hoặc phần của route; path parameter bắt buộc phải được đánh dấu required.
- Query parameter thường dùng cho lọc, phân trang, sắp xếp hoặc tùy chọn.
- Header parameter có thể truyền metadata hoặc thông tin theo hợp đồng; không nên khai báo thủ công các header chuẩn đã được OpenAPI xử lý riêng nếu không cần thiết.
- Cookie parameter chỉ nên dùng khi API thực sự nhận giá trị theo cách này; cần mô tả rõ cơ chế bảo vệ session.
- Mỗi operation cần khai báo response thành công và các lỗi có thể xảy ra.
- Không nên dùng một response chung chung cho mọi endpoint nếu cấu trúc dữ liệu hoặc mã lỗi khác nhau.

Phương thức HTTP cũng cung cấp ngữ cảnh bảo mật. GET thường đọc dữ liệu; POST có thể tạo tài nguyên hoặc thực hiện hành động; PUT và PATCH thay đổi dữ liệu; DELETE xóa tài nguyên. Không nên suy luận quyền chỉ từ method. Endpoint GET vẫn có thể trả dữ liệu nhạy cảm, còn POST có thể chỉ thực hiện một truy vấn không thay đổi trạng thái.

Cần rà soát những method được triển khai thực tế và bảo đảm method không hỗ trợ bị từ chối nhất quán. Contract nên mô tả đúng hành vi, kể cả khi API có action endpoint hoặc method ít phổ biến.

## 4. Mô tả parameter và request body

Parameter cần chỉ rõ vị trí, kiểu dữ liệu, tính bắt buộc, giá trị mặc định, giới hạn và cách tuần tự hóa. Các vị trí thường gặp gồm path, query, header và cookie.

Ví dụ parameter phân trang:

~~~yaml
parameters:
  - name: page
    in: query
    required: false
    description: One-based page number.
    schema:
      type: integer
      minimum: 1
      maximum: 1000
      default: 1
  - name: limit
    in: query
    required: false
    description: Maximum number of records.
    schema:
      type: integer
      minimum: 1
      maximum: 100
      default: 20
~~~

Với parameter có thể xuất hiện nhiều lần hoặc chứa mảng, cần khai báo cách serialization phù hợp, ví dụ style và explode. Nếu gateway, framework và ứng dụng hiểu khác nhau về tham số lặp hoặc encoding, có thể phát sinh parameter pollution hoặc bypass kiểm tra. Contract nên quy định cardinality rõ ràng và implementation phải xử lý nhất quán.

Request body mô tả dữ liệu client gửi lên. Cần khai báo media type, schema, trường bắt buộc, giới hạn kích thước hoặc định dạng khi phù hợp. Không nên khai báo một object quá rộng rồi để server tự chấp nhận mọi trường không biết. Với dữ liệu nhạy cảm hoặc thao tác quan trọng, cần xác định trường nào client được phép cung cấp và trường nào do server tự sinh.

Ví dụ:

~~~yaml
requestBody:
  required: true
  content:
    application/json:
      schema:
        type: object
        additionalProperties: false
        required:
          - customerId
          - items
        properties:
          customerId:
            type: string
            format: uuid
          items:
            type: array
            minItems: 1
            maxItems: 50
            items:
              type: object
              additionalProperties: false
              required:
                - productId
                - quantity
              properties:
                productId:
                  type: string
                  format: uuid
                quantity:
                  type: integer
                  minimum: 1
                  maximum: 20
~~~

Schema có thể giúp công cụ phát hiện request thiếu trường hoặc sai kiểu. Nhưng schema không thay thế kiểm tra quyền, kiểm tra trạng thái nghiệp vụ hoặc validation ở runtime. Ví dụ, customerId có định dạng UUID hợp lệ vẫn có thể thuộc tenant khác.

## 5. Mô tả response và dữ liệu trả về

Response là một phần quan trọng của attack surface vì nó cho biết API có thể tiết lộ hoặc thay đổi dữ liệu nào. Contract nên mô tả response theo từng status code và media type.

Cần ghi rõ:

- Schema của response thành công.
- Các trường nhạy cảm có thể xuất hiện.
- Mã lỗi xác thực, phân quyền, validation, giới hạn tốc độ và lỗi server.
- Header có ý nghĩa bảo mật hoặc vận hành.
- Nội dung có thể cache hay không nếu điều đó thuộc hợp đồng.
- Response có chứa liên kết, URL hoặc dữ liệu do người dùng kiểm soát không.

Không nên trả về toàn bộ object nội bộ rồi trông chờ client chỉ hiển thị một số trường. Schema response nên liệt kê rõ dữ liệu được phép công bố. Điều này giúp phát hiện trường nội bộ, thông tin cá nhân hoặc metadata nhạy cảm có thể bị trả ra ngoài.

Một schema response có thể sử dụng chung qua components:

~~~yaml
components:
  schemas:
    Order:
      type: object
      additionalProperties: false
      required:
        - id
        - status
        - createdAt
      properties:
        id:
          type: string
          format: uuid
        status:
          type: string
          enum: [open, paid, cancelled]
        createdAt:
          type: string
          format: date-time
        total:
          type: number
          minimum: 0
~~~

Nếu response chứa dữ liệu tùy theo vai trò hoặc tenant, cần mô tả sự khác biệt có ý nghĩa và kiểm thử để bảo đảm không trả trường ngoài quyền. Một schema chung không thể thay thế logic lọc dữ liệu theo danh tính.

## 6. Khai báo authentication và security scheme

OpenAPI cho phép mô tả nhiều loại security scheme trong components/securitySchemes. Những loại thường gặp:

| Loại | Cách sử dụng | Điểm cần rà soát |
|---|---|---|
| HTTP bearer | Token trong Authorization header | Issuer, audience, chữ ký, thời hạn và scope |
| OAuth 2.0 | Token theo flow OAuth | Flow được phép, scope, token endpoint và audience |
| OpenID Connect | Xác thực dựa trên discovery document OIDC | Issuer, client, redirect URI và validation token |
| API key | Key trong header, query hoặc cookie | Cách cấp, lưu, xoay vòng và thu hồi |
| HTTP Basic | Username/password trong Authorization | Chỉ dùng qua TLS và có lý do tương thích rõ ràng |
| Mutual TLS | Client certificate | Xác thực certificate, mapping identity và thu hồi |

Ví dụ khai báo OAuth 2.0 client credentials:

~~~yaml
components:
  securitySchemes:
    serviceOAuth:
      type: oauth2
      flows:
        clientCredentials:
          tokenUrl: https://identity.example.test/oauth/token
          scopes:
            orders:read: Read orders
            orders:write: Create or update orders
~~~

Sau đó operation có thể khai báo scope cụ thể:

~~~yaml
security:
  - serviceOAuth:
      - orders:read
~~~

Security requirement có thể được đặt ở cấp document hoặc từng operation. Nếu đặt ở cấp document, operation có thể kế thừa yêu cầu đó. Một operation có thể ghi đè bằng security requirement riêng. Cấu hình security rỗng ở cấp operation có nghĩa operation không yêu cầu security theo mô hình OpenAPI; chỉ sử dụng khi endpoint thực sự được thiết kế công khai.

Trong một security requirement object, nhiều scheme cùng xuất hiện có nghĩa là cần đáp ứng đồng thời các scheme đó. Nhiều object trong danh sách security thể hiện các lựa chọn thay thế. Cần hiểu đúng ngữ nghĩa này để contract không vô tình mô tả yêu cầu yếu hơn thiết kế.

OpenAPI mô tả cơ chế xác thực được yêu cầu, nhưng không chứng minh implementation kiểm tra token đúng. Cần kiểm thử issuer, audience, chữ ký, thời hạn, scope và hành vi khi token thiếu hoặc sai.

## 7. Authorization không chỉ là authentication

Authentication xác định caller là ai; authorization xác định caller được phép làm gì và trên tài nguyên nào. OpenAPI có thể mô tả security scheme và scope, nhưng không thể diễn đạt đầy đủ mọi chính sách quyền ở cấp đối tượng hoặc nghiệp vụ.

Ví dụ, scope orders:read có thể cho phép đọc đơn hàng nói chung. Tuy nhiên, server vẫn phải xác minh người dùng chỉ đọc được đơn hàng thuộc tenant hoặc phạm vi được cấp. Nếu endpoint nhận orderId, kiểm tra đăng nhập và scope mà không kiểm tra quyền trên orderId vẫn có thể tạo IDOR hoặc broken object-level authorization.

Contract nên cung cấp thông tin giúp kiểm thử authorization:

- Endpoint truy cập loại tài nguyên nào.
- Tham số nào chọn đối tượng hoặc tenant.
- Scope hoặc role tối thiểu được yêu cầu.
- Các trường hợp 403 và 404 có ý nghĩa gì.
- Quyền khác nhau giữa read, create, update, delete và export.
- Dữ liệu nào bị giới hạn theo owner, tenant hoặc quan hệ nghiệp vụ.

Mô tả trong contract cần nhất quán với chính sách thực tế. Những quy tắc chi tiết có thể được liên kết tới tài liệu authorization hoặc policy catalog, nhưng phải có owner và phiên bản rõ ràng.

## 8. Reuse schema và quản lý components

components giúp tái sử dụng schema, parameter, response, header, example, requestBody và security scheme. Tái sử dụng làm contract nhất quán hơn và giảm lỗi khi nhiều endpoint cùng dùng một cấu trúc.

Có thể tổ chức contract theo các nhóm:

- Schema dữ liệu nghiệp vụ.
- Schema lỗi chung.
- Parameter dùng chung.
- Response chuẩn.
- Header và correlation ID.
- Security scheme.
- Example đã làm sạch dữ liệu.
- Request body và response có thể tái sử dụng.

Sử dụng $ref giúp liên kết tới component đã định nghĩa. Cần quản lý ref nội bộ hoặc nguồn ngoài một cách có kiểm soát. Không tham chiếu tới tài liệu không rõ nguồn gốc hoặc có thể thay đổi mà không qua review, vì nội dung được tham chiếu có thể làm thay đổi contract và công cụ xử lý.

Tránh tạo schema dùng chung quá tổng quát khiến endpoint vô tình công bố nhiều trường hơn cần thiết. Có thể dùng schema riêng cho request và response để phân biệt trường client được phép gửi với trường server trả về.

## 9. Mô tả lỗi và hành vi thất bại

Contract cần mô tả lỗi theo cách nhất quán để client xử lý đúng và để nhóm bảo mật nhận biết các ranh giới kiểm soát.

Một ErrorResponse có thể có:

~~~yaml
components:
  schemas:
    ErrorResponse:
      type: object
      additionalProperties: false
      required:
        - code
        - message
      properties:
        code:
          type: string
        message:
          type: string
        requestId:
          type: string
          description: Correlation identifier for support and investigation.
~~~

Các status code thường cần xem xét:

| Status | Ý nghĩa phổ biến | Điểm cần kiểm tra |
|---|---|---|
| 400 | Request không hợp lệ | Không để parser lỗi làm lộ stack trace |
| 401 | Thiếu hoặc không hợp lệ thông tin xác thực | Không trả chi tiết token hoặc credential |
| 403 | Caller không được phép | Không để lộ thông tin tài nguyên không cần thiết |
| 404 | Không tìm thấy tài nguyên | Xem xét chính sách tránh tiết lộ sự tồn tại của đối tượng |
| 409 | Xung đột trạng thái | Không trả dữ liệu nội bộ ngoài nhu cầu |
| 422 | Dữ liệu không thỏa quy tắc nghiệp vụ | Không phản hồi thông tin nhạy cảm trong validation error |
| 429 | Vượt giới hạn request | Có thể mô tả Retry-After hoặc rate limit header |
| 500 | Lỗi nội bộ | Trả thông báo an toàn và request ID để truy vết |

Không nên trả SQL, stack trace, đường dẫn hệ thống, secret hoặc chi tiết cấu hình trong lỗi. Contract nên mô tả cấu trúc lỗi công khai, còn log nội bộ giữ chi tiết kỹ thuật với quyền truy cập phù hợp.

## 10. Versioning, deprecation và thay đổi contract

Contract là một phần của vòng đời API. Khi endpoint, schema, security hoặc response thay đổi, cần xác định thay đổi có tương thích ngược hay không.

Ví dụ thay đổi thường có nguy cơ phá vỡ client:

- Xóa endpoint hoặc method.
- Xóa parameter hoặc thay đổi tên.
- Chuyển parameter từ optional thành required.
- Thu hẹp enum hoặc giới hạn giá trị.
- Thay đổi kiểu dữ liệu.
- Xóa trường response mà client đang dùng.
- Thay đổi authentication hoặc scope bắt buộc.
- Thay đổi semantics của status code hoặc hành vi nghiệp vụ.

Một số thay đổi có thể mở rộng attack surface dù không phá vỡ client, chẳng hạn thêm endpoint quản trị, thêm trường response nhạy cảm hoặc nới lỏng security requirement. Vì vậy, review cần xét cả compatibility lẫn security impact.

Có thể dùng trường deprecated để đánh dấu operation hoặc parameter không nên dùng cho tích hợp mới. Cần kèm kế hoạch sunset, thời hạn hỗ trợ, consumer bị ảnh hưởng và endpoint thay thế. Đánh dấu deprecated không tự tắt route; implementation và API gateway vẫn phải thực hiện kế hoạch ngừng.

Contract nên được version control cùng mã nguồn hoặc kho tài liệu được quản lý. Mỗi thay đổi cần có review, lịch sử diff, người phê duyệt và liên kết tới release tương ứng.

## 11. Webhook, callback và luồng tích hợp

Không phải mọi điểm vào đều là request đồng bộ do client gọi. API có thể gửi webhook tới đối tác hoặc nhận callback từ một hệ thống khác. OpenAPI 3.1 có thể mô tả webhook ở cấp document và callback gắn với operation.

Khi quản lý các luồng này, cần xác định:

- Ai khởi tạo kết nối và hệ thống nào nhận request.
- Hostname hoặc đích gửi đã được phê duyệt.
- Cơ chế xác thực nguồn gửi, chẳng hạn chữ ký hoặc mTLS.
- Cách chống replay và xác định event duy nhất.
- Cách xử lý retry, timeout và duplicate delivery.
- Payload, schema, dữ liệu nhạy cảm và retention.
- Quy trình xoay vòng secret hoặc certificate.
- Owner của hai phía và quy trình ngừng tích hợp.

Webhook inbound là điểm vào cần được xác minh nguồn và kiểm tra payload. Webhook outbound có thể tạo SSRF hoặc rò rỉ dữ liệu nếu người dùng được tự chọn đích URL. Contract cần làm rõ đích được cấu hình bởi quản trị viên hay do caller cung cấp.

## 12. Kiểm tra chất lượng và bảo mật của OpenAPI contract

Contract nên được kiểm tra tự động trong CI/CD và được review như mã nguồn. Một quy trình có thể gồm:

1. **Parse:** xác nhận YAML hoặc JSON hợp lệ và đúng phiên bản OAS.
2. **Lint:** kiểm tra quy tắc đặt tên, operationId, mô tả, response và cấu trúc.
3. **Reference check:** xác minh mọi $ref đều phân giải được và nguồn tham chiếu được kiểm soát.
4. **Schema validation:** kiểm tra schema, kiểu dữ liệu, giới hạn và ví dụ.
5. **Security review:** xác nhận endpoint nhạy cảm có security requirement và scope phù hợp.
6. **Sensitive data review:** kiểm tra response schema, example, server URL và tài liệu không làm lộ dữ liệu hoặc hạ tầng nhạy cảm.
7. **Breaking change detection:** so sánh với phiên bản trước và phân loại tác động.
8. **Implementation parity:** đối chiếu route thực tế, gateway và contract.
9. **Runtime validation:** kiểm tra request/response thực tế có tuân thủ contract.
10. **Approval and release:** lưu kết quả review, owner và phiên bản được phát hành.

Các công cụ lint và diff có thể phát hiện nhiều vấn đề cấu trúc, nhưng không thay thế review ngữ cảnh. Một endpoint có security scheme vẫn có thể kiểm tra authorization sai; một response schema hợp lệ vẫn có thể tiết lộ dữ liệu không nên công bố.

## 13. Ví dụ contract rút gọn cho Orders API

Ví dụ dưới đây thể hiện một contract OpenAPI 3.1 với endpoint liệt kê và đọc đơn hàng, schema tái sử dụng, OAuth 2.0 scope và response lỗi. Đây là ví dụ minh họa, không phải cấu hình production.

~~~yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
  description: API for reading order information.
servers:
  - url: https://api.example.test/v1
tags:
  - name: Orders
paths:
  /orders:
    get:
      tags: [Orders]
      operationId: listOrders
      summary: List orders visible to the caller
      security:
        - serviceOAuth:
            - orders:read
      parameters:
        - name: page
          in: query
          required: false
          schema:
            type: integer
            minimum: 1
            maximum: 1000
            default: 1
        - name: limit
          in: query
          required: false
          schema:
            type: integer
            minimum: 1
            maximum: 100
            default: 20
      responses:
        '200':
          description: A page of orders
          content:
            application/json:
              schema:
                type: object
                additionalProperties: false
                required: [items, page, limit]
                properties:
                  items:
                    type: array
                    items:
                      $ref: '#/components/schemas/Order'
                  page:
                    type: integer
                  limit:
                    type: integer
        '401':
          $ref: '#/components/responses/Unauthorized'
        '403':
          $ref: '#/components/responses/Forbidden'
        '429':
          description: Too many requests
  /orders/{orderId}:
    get:
      tags: [Orders]
      operationId: getOrder
      summary: Get an order visible to the caller
      security:
        - serviceOAuth:
            - orders:read
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
            format: uuid
      responses:
        '200':
          description: Order details
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
        '401':
          $ref: '#/components/responses/Unauthorized'
        '403':
          $ref: '#/components/responses/Forbidden'
        '404':
          description: Order not found
components:
  securitySchemes:
    serviceOAuth:
      type: oauth2
      flows:
        clientCredentials:
          tokenUrl: https://identity.example.test/oauth/token
          scopes:
            orders:read: Read orders
  schemas:
    Order:
      type: object
      additionalProperties: false
      required: [id, status, createdAt]
      properties:
        id:
          type: string
          format: uuid
        status:
          type: string
          enum: [open, paid, cancelled]
        createdAt:
          type: string
          format: date-time
  responses:
    Unauthorized:
      description: Authentication required
    Forbidden:
      description: Access denied
~~~

Khi áp dụng vào hệ thống thực, cần thay server URL, identity provider, schema và scope theo kiến trúc đã được phê duyệt. Đặc biệt, scope orders:read không thay thế việc kiểm tra người gọi có quyền đọc orderId cụ thể hay không.

## 14. Sai lầm thường gặp

- **Coi OpenAPI là bằng chứng runtime:** contract có thể không khớp route thực tế.
- **Thiếu endpoint hoặc method:** inventory không nhìn thấy đầy đủ điểm vào.
- **Mô tả schema quá rộng:** request nhận trường tùy ý hoặc response công bố dữ liệu không cần thiết.
- **Chỉ khai báo authentication:** bỏ qua authorization theo đối tượng và tenant.
- **Khai báo security không chính xác:** operation nhạy cảm vô tình không yêu cầu xác thực hoặc scope.
- **Dùng example chứa dữ liệu thật:** tài liệu trở thành nơi rò rỉ secret hoặc thông tin cá nhân.
- **Không kiểm tra $ref:** contract phụ thuộc tài liệu ngoài không ổn định hoặc không đáng tin cậy.
- **Không quản lý breaking change:** client bị lỗi hoặc endpoint cũ tiếp tục tồn tại.
- **Đánh dấu deprecated nhưng không sunset:** route cũ vẫn là một phần attack surface.
- **Chỉ lint cú pháp:** bỏ qua rủi ro nghiệp vụ, dữ liệu, quyền và exposure.
- **Công bố contract nội bộ rộng rãi:** làm lộ endpoint quản trị, server nội bộ hoặc quan hệ dịch vụ.

## 15. Checklist rà soát OpenAPI contract

Khi tạo mới hoặc review một contract, hãy kiểm tra:

- [ ] Phiên bản OpenAPI được khai báo rõ và công cụ sử dụng tương thích không?
- [ ] Servers, môi trường và hostname có phản ánh đúng phạm vi triển khai không?
- [ ] Tất cả path và method thực tế đã được mô tả chưa?
- [ ] Mỗi operation có operationId duy nhất, mục đích và owner rõ ràng không?
- [ ] Path, query, header và cookie parameter có kiểu, cardinality và giới hạn phù hợp không?
- [ ] Request body có schema, media type, trường bắt buộc và giới hạn không?
- [ ] Response chỉ công bố dữ liệu được phép và có schema rõ ràng không?
- [ ] Các status code lỗi quan trọng được mô tả nhất quán không?
- [ ] Security scheme và scope có đúng với endpoint không?
- [ ] Authorization theo đối tượng, tenant và nghiệp vụ có được mô tả hoặc liên kết tới policy không?
- [ ] Webhook và callback có xác thực, chống replay và owner rõ ràng không?
- [ ] Example không chứa secret, token hoặc dữ liệu cá nhân thực không?
- [ ] Các $ref có nguồn đáng tin cậy và phân giải được không?
- [ ] Contract có được lint, kiểm tra breaking change và đối chiếu với implementation không?
- [ ] Thay đổi version, deprecated và sunset có owner cùng thời hạn không?
- [ ] Tài liệu contract được lưu và chia sẻ theo quyền phù hợp không?

OpenAPI contract là một nguồn dữ liệu quan trọng để hiểu API attack surface. Khi contract mô tả chính xác endpoint, phương thức, parameter, schema, response và security requirement, nhóm có thể kiểm kê điểm vào, phát hiện thay đổi và tự động hóa kiểm tra. Giá trị bảo mật chỉ được bảo đảm khi contract được đối chiếu với implementation, authorization thực tế, dữ liệu trả về và quy trình vận hành của API.
