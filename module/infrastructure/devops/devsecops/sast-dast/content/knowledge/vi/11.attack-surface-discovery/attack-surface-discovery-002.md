# Nhập đặc tả OpenAPI và xác minh khớp với bản triển khai

## 1. Vì sao nhập OpenAPI chưa có nghĩa đã kiểm tra được API?

Một nhóm DevSecOps nhận được tệp `openapi.yaml` của dịch vụ đặt hàng và nhập vào OWASP ZAP. Công cụ hiển thị hàng chục endpoint, nhóm thấy quá trình import không báo lỗi nên tưởng rằng bề mặt API đã được kiểm thử đầy đủ. Nhưng ở môi trường staging:

- Một số URL trong đặc tả sử dụng tiền tố `/api/v1`, còn gateway lại định tuyến sang `/v2`.
- Các endpoint yêu cầu Bearer token nhưng scanner chưa cấu hình phiên đăng nhập.
- Một vài phương thức POST có thể tạo đơn hàng, gửi email hoặc thay đổi dữ liệu.
- Có route nội bộ mới đang chạy nhưng đặc tả chưa được cập nhật.
- Một đường dẫn trả `200 OK` với trang HTML mặc định của SPA, không phải dữ liệu API.

**Nhập được đặc tả** mới cho công cụ biết *những gì tài liệu tuyên bố tồn tại*. **Xác minh với bản triển khai** mới giúp biết những tuyến nào thực sự có thể gọi trong ngữ cảnh được cấp phép, phản hồi có đúng hợp đồng không và còn những khoảng trống nào.

Đây là bài thuộc chương **Khám phá bề mặt** trong module **DEVSECOPS_SAST_DAST**. Module giúp người học phân biệt **SAST** (phân tích bảo mật tĩnh ở mã nguồn) với **DAST** (kiểm thử động ứng dụng đang chạy), chọn kỹ thuật thích hợp, đọc và xác minh kết quả, xử lý cảnh báo sai, tích hợp công cụ như **Semgrep, CodeQL, OWASP ZAP** trong CI/CD. OpenAPI đặc biệt hữu ích cho DAST bởi API không nhất thiết có các liên kết HTML để spider tự khám phá.

### Kết quả học tập

Sau bài này, người học có thể:

1. Đọc các thành phần OpenAPI quan trọng cho khám phá bề mặt: `servers`, `paths`, HTTP methods, `parameters`, `requestBody`, `responses`, `components` và `security`.
2. Nhập đặc tả OpenAPI vào công cụ hỗ trợ như ZAP mà không nhầm thao tác import với active scanning.
3. So sánh **route được mô tả** và **route quan sát ở staging**, xét cả method, base path, xác thực, content type, trạng thái và schema.
4. Phân biệt `401/403/404/405/429/5xx` do auth, WAF, gateway, proxy hoặc backend với bằng chứng endpoint thực sự thiếu hay tồn tại.
5. Thiết kế kiểm tra đối chứng an toàn, có tài khoản và dữ liệu thử nghiệm, để xác minh coverage và tránh tác dụng phụ.
6. Đưa đối chiếu OpenAPI–runtime vào CI/CD và ghi rõ sự khác biệt giữa **đã quét**, **không khớp**, **chưa thể xác minh** và **lỗi quét**.

## 2. OpenAPI cung cấp thông tin gì cho DAST?

**OpenAPI Specification (OAS)** là định dạng mô tả hợp đồng HTTP API theo cấu trúc máy đọc được, thường lưu ở YAML hoặc JSON. Nó có thể được dùng để sinh tài liệu, client, mock server, bài test hoặc nhập danh sách API vào công cụ bảo mật.

Một tài liệu OpenAPI cung cấp **mô tả dự kiến**, không phải chứng cứ tự động rằng một server cụ thể có cùng cấu hình, version, quyền truy cập và hành vi tại thời điểm quét.

### 2.1. Các trường cần hiểu trước khi import

| Thành phần | Chức năng trong OpenAPI | Ý nghĩa đối với khám phá/DAST |
|---|---|---|
**`openapi`** | Phiên bản đặc tả, ví dụ `3.0.3`. | Chọn parser/tool tương thích; tránh nhầm với Swagger/OpenAPI 2.0. |
**`info`** | Tên API, version mô tả, metadata. | Liên hệ tài liệu với release; `info.version` không bảo đảm khớp build đang chạy. |
**`servers`** | Địa chỉ server và base URL mặc định/biến thể. | Tạo URL đầy đủ; có thể bị override hoặc cần ánh xạ tới staging. |
**`paths`** | Đường dẫn URL dạng `/orders/{id}`. | Liệt kê endpoint và tham số path. |
**HTTP operations** | `get`, `post`, `put`, `patch`, `delete`... | Cùng một path có thể có nhiều hành vi và mức rủi ro khác nhau. |
**`parameters`** | Path/query/header/cookie parameters, kiểu dữ liệu và ràng buộc. | Biết chỗ có thể truyền giá trị và dữ liệu hợp lệ cần chuẩn bị. |
**`requestBody`** | Schema và media type của body. | Cần tạo JSON/form đúng định dạng để tránh chỉ nhận 400/415. |
**`responses`** | Mã trạng thái, media type và schema đầu ra dự kiến. | Đối chiếu phản hồi thật với hợp đồng, không chỉ nhìn status. |
**`security`** | Yêu cầu xác thực ở mức global/operation. | Xác định phiên/token cần chuẩn bị; mô tả không tự đăng nhập. |
**`components`** | Schema, security scheme và cấu trúc tái sử dụng. | Phục hồi type, object fields, auth và ví dụ payload. |
**`$ref`** | Tham chiếu tới cấu trúc khác trong cùng hoặc ngoài tài liệu. | Parser cần resolve đầy đủ; reference lỗi có thể làm thiếu endpoint hoặc model. |

Ở OpenAPI 3.x, `servers` có thể xuất hiện ở **root**, trong **path item** hoặc trong **operation**; giá trị cụ thể hơn có thể thay thế giá trị cấp trên. Vì vậy, không nên chỉ ghép một `servers[0].url` với mọi path mà không xem override. Tài liệu có thể mô tả nhiều server hoặc môi trường khác nhau; người kiểm thử phải **chọn đúng URL được phép**.

**Swagger/OpenAPI 2.0** thường dùng `host`, `basePath`, `schemes` và `definitions` thay cho những cấu trúc của OAS 3. Cần biết phiên bản để chọn công cụ nhập; không mặc định cùng một parser xử lý mọi định dạng.

## 3. Đọc một đặc tả OpenAPI 3.0 minh họa

Dưới đây là ví dụ **chỉ dành cho staging giả định**. `staging.example.test` là địa chỉ minh họa, không phải hệ thống được cung cấp để quét thực tế:

```yaml
openapi: 3.0.3
info:
  title: Orders API - Training
  version: "1.4.0"
servers:
  - url: https://staging.example.test
paths:
  /api/v1/orders:
    get:
      operationId: listOrders
      summary: List current user's orders
      security:
        - bearerAuth: []
      parameters:
        - name: status
          in: query
          required: false
          schema:
            type: string
            enum: [draft, paid, cancelled]
      responses:
        "200":
          description: Orders visible to the current user
          content:
            application/json:
              schema:
                type: array
                items:
                  $ref: "#/components/schemas/Order"
        "401":
          description: Authentication required
    post:
      operationId: createOrder
      summary: Create a test order
      security:
        - bearerAuth: []
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [productId, quantity]
              properties:
                productId:
                  type: string
                quantity:
                  type: integer
                  minimum: 1
      responses:
        "201":
          description: Order created
        "400":
          description: Invalid request
  /api/v1/orders/{orderId}:
    get:
      operationId: getOrder
      security:
        - bearerAuth: []
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
      responses:
        "200":
          description: One authorized order
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Order"
        "404":
          description: Order not found or not visible
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
  schemas:
    Order:
      type: object
      required: [id, status]
      properties:
        id:
          type: string
        status:
          type: string
          enum: [draft, paid, cancelled]
```

Ví dụ nhằm giải thích các trường OpenAPI, **không phải đặc tả đầy đủ của một hệ thống sản xuất**. `bearerFormat: JWT` là mô tả định dạng token; riêng trường này **không tạo token, xác minh JWT hay cấu hình xác thực cho ZAP**. `security` cho biết operation cần bearer token theo tài liệu, nhưng người kiểm thử vẫn phải chuẩn bị tài khoản/credential test đúng và xác minh quyền trên server.

### 3.1. Đổi cấu trúc tài liệu thành danh sách operation

Đối với ví dụ trên, bề mặt được mô tả ban đầu là:

| Operation | URL đầy đủ dự kiến | Input chính | Điều kiện trước |
|---|---|---|---|
`GET /api/v1/orders` | `https://staging.example.test/api/v1/orders` | Query `status` tùy chọn. | Bearer token của user test. |
`POST /api/v1/orders` | Cùng path với GET. | JSON `productId`, `quantity`. | Token + fixture product, có thay đổi dữ liệu. |
`GET /api/v1/orders/{orderId}` | URL với ID đơn test cụ thể. | Path `orderId`. | Token và resource thuộc user/role hợp lệ. |

Đây là **ba operation**, mặc dù chỉ có **hai path template**. Nếu báo cáo coverage chỉ đếm hai URL path và gọi là “100% API”, báo cáo đã bỏ qua sự khác biệt method và nghiệp vụ.

### 3.2. Các trường làm thay đổi khả năng kiểm thử

**`required` và schema.** Một request gửi thiếu `quantity` có thể nhận `400`, nhưng điều đó không chứng minh endpoint tạo đơn đã chạy tới nhánh xử lý thành công. Cần có input hợp lệ khi đo reachability và test riêng đối với input sai.

**`content` và media type.** Nếu API đòi `application/json` mà công cụ gửi `text/plain`, `415 Unsupported Media Type` không có nghĩa operation thiếu.

**`security` theo operation.** Một operation có thể override security requirement cấp global; một số operation có thể khai báo `security: []` để không yêu cầu xác thực theo hợp đồng. Điều đó vẫn phải được xác minh với bản triển khai.

**`$ref` và tổ hợp schema.** `allOf`, `oneOf`, `anyOf`, discriminator hoặc reference ngoài có thể khiến công cụ không tự tạo được một request hợp lệ. Khi đó cần dữ liệu test rõ ràng và kiểm tra thông báo import/schema.

**Examples/defaults.** Ví dụ payload trong tài liệu có thể đã cũ hoặc chứa định danh không tồn tại ở staging. Không dùng example có secret thật hoặc thao tác thay đổi dữ liệu ngoài phạm vi.

## 4. Hai tập cần so sánh: tài liệu và hệ thống đang chạy

Để tránh nhầm lẫn, ký hiệu:

- **D — Documented operations:** những operation được khai báo trong OpenAPI sau khi resolve `servers`, `paths`, method và reference.
- **O — Observed operations:** những operation được quan sát hoặc xác nhận qua một phương pháp hợp lệ trên bản triển khai staging, với auth/context và đầu vào rõ ràng.
- **V — Verified contract cases:** những trường hợp đã thực thi và kiểm tra thêm status, media type, schema, bảo mật và hành vi theo yêu cầu.

Ba tập này không tự bằng nhau:

```text
D: tài liệu mô tả endpoint nào?
O: bản triển khai thực sự phản hồi cho operation nào trong ngữ cảnh test?
V: với những case đã chạy, hành vi có đúng điều kiện hợp đồng?

Import OpenAPI thành công  ->  chưa đủ để có O hoặc V
Một HTTP response bất kỳ   ->  chưa đủ để xác nhận toàn bộ V
Không có finding DAST      ->  không chứng minh D = O = V
```

### 4.1. Bốn dạng chênh lệch chính

| Dấu hiệu | Cách diễn giải ban đầu | Ví dụ |
|---|---|---|
**Documented, not observed** | Chưa xác nhận được operation trong deployment; có thể sai URL/auth/fixture hoặc route thiếu. | Spec có `POST /orders`, scanner chỉ nhận `401`. |
**Observed, not documented** | Bản triển khai có operation chưa được mô tả; cần xác định có phải API được phép/public. | Trên staging có `GET /api/v2/orders` nhưng spec chỉ có v1. |
**Documented + observed, contract mismatch** | Route truy cập được nhưng status/body/schema/auth khác hợp đồng. | Response là HTML thay vì JSON, hoặc thiếu một field bắt buộc. |
**Documented + observed + verified** | Case đã chạy khớp các điều kiện đã kiểm tra. | GET hợp lệ cho JSON 200, schema đúng, role phù hợp. |

Không vội gán **“API không tồn tại”** từ một `404` duy nhất hoặc **“API tồn tại”** từ một `200` duy nhất. Các tầng reverse proxy, API gateway, WAF, cache và SPA fallback có thể tạo response mà backend chưa xử lý operation tương ứng.

### 4.2. Độ bao phủ hợp đồng theo nhiều chiều

Một operation có thể cần các ca kiểm tra khác nhau theo:

`(environment, host, path, method, content_type, parameter_set, role, resource_owner, state)`

Ví dụ `GET /api/v1/orders/{orderId}`:

1. Customer A xem **đơn của chính A** theo dữ liệu thử nghiệm.
2. Customer B thử xem cùng đơn nhưng **không có quyền**.
3. User chưa đăng nhập gọi cùng path.
4. ID không tồn tại theo fixture.
5. Đơn ở trạng thái `draft` và `paid` khi chính sách trả dữ liệu khác nhau.

Việc test case 1 khớp response schema không tự chứng minh case 2 đã được bảo vệ. **BOLA/IDOR và logic nghiệp vụ** thường cần security API tests có vai trò/dữ liệu riêng, không thể giao hết cho công cụ import OpenAPI.

## 5. Chuẩn bị bản đặc tả đúng phiên bản và đúng môi trường

### 5.1. Chọn nguồn đặc tả có thể truy xuất và quản lý thay đổi

Ưu tiên đặc tả nằm trong quy trình version control/CI được team sở hữu, có thể liên kết với:

- Commit hoặc release tag của ứng dụng.
- Build/image digest hoặc deployment ID.
- Ngôn ngữ/phiên bản OpenAPI và công cụ sinh spec.
- API gateway route, base path hoặc rewrite policy tương ứng.
- Thời điểm lấy spec và môi trường mà tài liệu đại diện.

**Không suy luận từ `info.version` rằng spec đúng với mã đang chạy.** Trường đó có thể được cập nhật thủ công. Nếu server phục vụ `/v3/api-docs` hoặc một endpoint tài liệu tương tự, cần kiểm tra **endpoint này thuộc môi trường nào và có hiện đúng schema sau deploy không**; không giả định mọi ứng dụng Spring Boot đều có sẵn cùng URL.

### 5.2. Rà soát đặc tả trước khi import

Checklist cơ bản:

1. File là YAML/JSON hợp lệ, phiên bản OpenAPI được parser hỗ trợ.
2. `paths` có ít nhất những operation quan trọng theo inventory.
3. `$ref` được resolve; các file reference ngoài có tồn tại và được phép tải không?
4. `servers` trỏ đúng staging, hoặc có phương án override/ánh xạ mà scanner hỗ trợ.
5. Path/query/header parameters có kiểu và `required` phù hợp.
6. `requestBody` và `responses` mô tả media type hiện hành.
7. `securitySchemes` và `security` phản ánh cách đăng nhập/role của API.
8. Không có token, mật khẩu, khóa API hoặc dữ liệu khách hàng thật trong `examples`, URL hay file spec.
9. Có người sở hữu rõ ràng khi phát hiện sai khác và có thể cập nhật spec.

Nếu dùng reference ngoài (`$ref` tới URL), cần kiểm soát nguồn tải và phạm vi kết nối của công cụ nhập, nhất là khi quá trình import chạy trên CI. Một tài liệu không tin cậy không nên được dùng làm lý do để scanner hoặc runner truy cập tùy ý tài nguyên nội bộ.

### 5.3. Sự khác nhau giữa URL tài liệu và URL đích

Giả sử:

```text
Vị trí tài liệu:
  https://docs.staging.example.test/openapi.json

Base URL thật của API:
  https://staging.example.test/api/v1

Đường upstream nội bộ:
  http://orders-service:8080/
```

Ba địa chỉ này có chức năng khác nhau. **Nơi tải đặc tả** không mặc định là **server cần gửi request thử nghiệm**. Scanner phải có base URL được xác minh, không suy ra rằng API public ở cùng host với tài liệu; càng không tự ý chọn địa chỉ upstream nội bộ để bỏ qua gateway/WAF.

## 6. Nhập OpenAPI vào OWASP ZAP: xác định đúng tác vụ

ZAP có khả năng nhập mô tả API (qua tính năng/add-on tương ứng) để đưa operations và thông tin request vào cây Sites hoặc danh sách endpoint phục vụ kiểm thử. Tên menu, hỗ trợ phiên bản OpenAPI và cách cấu hình base URL phụ thuộc phiên bản ZAP/add-on đang sử dụng; cần kiểm tra thông báo import thực tế.

### 6.1. Quy trình trong giao diện ZAP

Trên một môi trường staging **được cấp phép**:

1. Chuẩn bị tệp OpenAPI từ nguồn tin cậy hoặc URL đặc tả được phép.
2. Xác nhận base URL/public route tương ứng với staging. Nếu spec có nhiều `servers`, lựa chọn/override theo khả năng add-on.
3. Trong ZAP, dùng chức năng **Import OpenAPI** hoặc mục tương ứng của add-on, chọn file/URL.
4. Đọc log import: số operation được nhận, lỗi `$ref`, schema, version, API URL, method và parameter nào bị bỏ qua.
5. Quan sát **cây Sites/request definitions** sau import: host/path/method có khớp inventory không?
6. Tạo **Context/in-scope URL** và các exclusions theo chính sách; không mở rộng scope sang domain từ example/server ngoài danh sách cho phép.
7. Cấu hình phiên xác thực và tài khoản test; thử một request **đọc an toàn** để xác minh route, role và trạng thái trước khi nghĩ đến active scan.
8. Chỉ sau khi review side effect và được phép mới chạy active scanning trên operation đã chọn.

**Import một mô tả không đồng nghĩa toàn bộ API đã được gọi, hay các security scheme đã được thực thi.** Tùy cách import và lựa chọn của người dùng, có thể có request được tạo/gửi; phải đọc HTTP history và log để biết công cụ thực sự đã làm gì.

### 6.2. Cần kiểm tra kết quả import như thế nào?

Ví dụ:

| Trong đặc tả | Sau import | Cần làm gì |
|---|---|---|
`GET /api/v1/orders` | Có operation GET đúng host | Kiểm tra auth và query `status` bằng test user. |
`POST /api/v1/orders` | Có operation POST | **Không chạy tự động** nếu chưa có fixture/cleanup và phê duyệt. |
`GET /api/v1/orders/{orderId}` | Có path template | Cung cấp ID đơn test thật; không dùng chuỗi `{orderId}` như ID thực. |
`GET /api/v1/report` | Bị skip do schema/reference lỗi | Sửa tài liệu/import; đánh dấu chưa bao phủ. |
Server URL lạc sang production | Site khác xuất hiện | Dừng việc kiểm thử, sửa target/context trước mọi request. |

Quan sát “đã có operation trên UI” không phải evidence rằng phương thức đó đã được backend xử lý. Cần **HTTP request/response** hợp lệ và đối chiếu khi đánh giá reachability.

## 7. ZAP API Scan: import kết hợp active scanning

ZAP có script `zap-api-scan.py` hỗ trợ chạy kiểm tra API theo một số định dạng đầu vào, trong đó có OpenAPI. **API Scan không chỉ là import**: tùy chế độ và cấu hình, script có thể gửi request và thực hiện **active scanning**.

Ví dụ cú pháp minh họa (chỉ dành cho staging được phê duyệt, không chạy nguyên mẫu với endpoint có tác dụng phụ):

```bash
# Chỉ minh họa cú pháp. Đây có thể là ACTIVE scan!
# Phải cấu hình phạm vi, xác thực, excludes và bảo vệ tác dụng phụ trước.
docker run --rm \
  -v "$PWD:/zap/wrk/:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-api-scan.py \
  -t https://staging.example.test/openapi.json \
  -f openapi \
  -r zap-api-report.html
```

Đây **không phải lệnh sẵn sàng dùng trong CI/CD**: chưa thể hiện chính sách giới hạn tải, skip các operation nguy hiểm, context và cơ chế dừng. Đối tượng được chỉ bởi `-t` là **tài liệu OpenAPI**, không tự bảo đảm mọi `servers` trong tài liệu đều trỏ staging. Phải kiểm tra URL đích thực trước khi chạy; cần dùng phiên bản image ZAP cố định sau khi được thử nghiệm thay vì dựa mãi vào tag thay đổi.

**Điểm an toàn quan trọng:** nếu mục tiêu trước mắt chỉ là **nhập và đối chiếu định nghĩa**, dùng import và smoke tests không phá hủy hoặc công cụ contract testing có chính sách phù hợp. Không dùng API Scan active để “xác minh đường dẫn có tồn tại” khi đặc tả gồm thao tác tạo đơn, gửi email hoặc xóa dữ liệu.

### 7.1. Baseline, API Scan và kiểm thử hợp đồng không giống nhau

| Phương pháp | Trả lời tốt câu hỏi nào? | Không thể kết luận chỉ từ phương pháp này |
|---|---|---|
**ZAP import OpenAPI** | Những path/method/parameter nào công cụ hiểu từ tài liệu? | Không chứng minh route có chạy hoặc trả schema đúng. |
**ZAP Baseline** | Các dấu hiệu có thể phân tích thụ động từ traffic được khám phá. | Không tự kiểm tra mọi API nghiệp vụ hay injection qua active payload. |
**ZAP API Scan** | DAST cho API dựa trên spec trong phạm vi đã cấu hình. | Không tự hiểu bất biến nghiệp vụ, quyền chủ sở hữu và side effect. |
**Smoke/contract tests** | Với input và role xác định, implementation có khớp hợp đồng không? | Không tự tìm mọi lỗ hổng bảo mật ngoài các case/rule có trong test. |
**Security API tests** | Các tình huống phân quyền, lạm dụng và dữ liệu nhạy cảm theo policy. | Không tự bảo đảm toàn bộ endpoint đã được khám phá. |

Một chương trình kiểm thử tốt kết hợp nhiều nguồn bằng chứng, không cố dùng duy nhất một script cho mọi mục tiêu.

## 8. Xác minh URL, route và method trên staging

Sau import, chọn các **operation an toàn**, đủ dữ liệu đầu vào và đã được phê duyệt để so với bản triển khai. Đừng thử tất cả method một cách mù quáng, nhất là với hành động thay đổi trạng thái.

### 8.1. Bắt đầu bằng request đọc có dữ liệu test

Ví dụ dùng cURL minh họa:

```bash
# TEST_TOKEN phải là credential thử nghiệm, không lưu vào repository.
# Tránh bật verbose/debug CI có thể in header xác thực.
curl --show-error --silent \
  --header "Authorization: Bearer $TEST_TOKEN" \
  --header "Accept: application/json" \
  --dump-header - \
  "https://staging.example.test/api/v1/orders?status=draft"
```

Khi lưu bằng chứng thực hành, **ẩn token và dữ liệu cá nhân** trước khi đưa output vào ticket hoặc artifact. Việc đặt token trong biến môi trường không đảm bảo tuyệt đối không lộ (ví dụ shell tracing, môi trường runner, process inspection); phải áp chính sách quản lý secret phù hợp.

Đối chiếu:

1. **Host và protocol:** request có thực sự đến staging HTTPS không?
2. **Path và query:** URL công khai khớp `servers` + `paths` không, có rewrite ở gateway không?
3. **Method:** response là của GET này, không phải POST hoặc một redirect khác.
4. **Xác thực:** token còn hợp lệ và đúng role.
5. **Status/body:** phản hồi phù hợp scenario, media type và schema được mong đợi.
6. **Trace/request ID:** nếu có, xác nhận proxy/gateway và backend nhận đúng request.

### 8.2. Cùng một path nhưng method khác nhau

Giả sử cả GET và POST tồn tại trên `/api/v1/orders`. Một GET trả `200` **không chứng minh POST đã được triển khai**. Khi dùng đặc tả làm inventory, cần khóa theo:

`(normalized_public_base_url, path_template, http_method)`

Các tiêu chí khác như role, content type và trạng thái nên là thuộc tính của từng phép kiểm thử operation, không gộp các method cùng path thành một.

**`405 Method Not Allowed`** có thể là dấu hiệu một method không được gateway/backend cho phép tại URL đó; nó không tự chứng minh tất cả method còn lại tồn tại. **`Allow` header** nếu có là manh mối, không thay cho kiểm tra route/config đúng môi trường.

### 8.3. Path parameter phải có fixture

OpenAPI mô tả `/api/v1/orders/{orderId}` là **template**, không phải URI gọi trực tiếp. Muốn kiểm tra:

- Chuẩn bị một `orderId` thuộc Customer A trong database test.
- Gọi với Bearer token của A.
- Nếu kiểm thử phân quyền, gọi cùng resource bằng token của B theo kịch bản được phê duyệt và xác nhận **không tiết lộ** dữ liệu của A.
- Gọi ID chắc chắn không tồn tại để quan sát mã lỗi theo hợp đồng.

Một `404` với ID tùy ý không chứng minh route thiếu. Nó có thể là API cố tình che việc tài nguyên không thuộc quyền người gọi.

## 9. Diễn giải các HTTP status khi đối chiếu

Đây là nơi rất dễ tạo kết luận sai trong DAST.

| Quan sát | Có thể xảy ra | Bằng chứng cần bổ sung |
|---|---|---|
`200 OK` | Backend trả đúng dữ liệu; gateway mock/cache; SPA fallback trả HTML. | `Content-Type`, schema/body, route log, request ID, dữ liệu đúng fixture. |
`201 Created` | POST tạo tài nguyên; proxy hoặc mock giả lập; response thiếu hợp đồng. | Tài nguyên test có thật, location/schema, tác dụng phụ được kiểm soát. |
`301/302/307/308` | HTTP→HTTPS, auth redirect, đổi base path hoặc route. | Chuỗi `Location`, host cuối, cookie/session, quyền truy cập. |
`400/422` | Input sai schema, validation, dữ liệu thử không hợp lệ. | Kiểu/required fields, body, content type, rule validate. |
`401 Unauthorized` | Chưa xác thực, token hết hạn hoặc gateway yêu cầu đăng nhập. | Credential, auth flow, token refresh và log tương quan. |
`403 Forbidden` | WAF chặn, gateway chặn theo policy hoặc backend từ chối quyền. | WAF action, gateway auth, log service, role test. |
`404 Not Found` | Sai base path, không có route, tài nguyên/tenant không tồn tại hoặc ẩn quyền. | Route table và upstream logs, ID test hợp lệ. |
`405 Method Not Allowed` | Method không được phép, route/mapping khác dự kiến. | Gateway/backend routing, `Allow` nếu có, đúng host/path. |
`406/415` | Sai `Accept` hoặc `Content-Type`. | Kiểu media trong spec và nội dung request thực. |
`429 Too Many Requests` | WAF/API gateway/service giới hạn tốc độ. | Request rate, ngưỡng, tỷ lệ bị chặn và coverage bị ảnh hưởng. |
`502/503/504` | Proxy/upstream lỗi hoặc timeout; service quá tải. | Health, kết nối upstream, log và tác động scan. |

Không có **mã trạng thái duy nhất** chứng minh operation được triển khai và hoạt động đúng hợp đồng. Cần đối chứng status với method, dữ liệu hợp lệ, body, schema, quyền truy cập và nguồn tạo response.

### 9.1. Proxy và gateway làm lệch path như thế nào?

Ví dụ:

```text
URL public:
  https://staging.example.test/api/v1/orders

API gateway rewrite:
  /api/v1/orders  ->  /orders

Backend controller:
  GET /orders
```

Nếu importer gửi request vào `http://orders-service:8080/api/v1/orders`, backend có thể trả 404 vì không có prefix `/api/v1`; điều đó **không có nghĩa** public API thiếu. Ngược lại, quét trực tiếp upstream sẽ bỏ qua hành vi xác thực, rate limit và WAF tại gateway.

Để kết luận phù hợp với trải nghiệm người dùng bên ngoài, đối chiếu tại **public entry point**, rồi dùng route/config/log nội bộ để truy nguyên chênh lệch.

### 9.2. SPA fallback và cache

Một reverse proxy cho SPA có thể trả `index.html` với status `200` cho mọi path lạ. Vì vậy:

- So sánh `Content-Type` và body JSON dự kiến.
- Dùng một URL không tồn tại **đã biết** làm đối chứng.
- Nếu response giống HTML SPA hoặc trang lỗi WAF, chưa coi operation API thành công.
- Kiểm tra cache policy và upstream log để phân biệt response từ cache với response mới.

## 10. Xác minh hợp đồng response: không dừng ở status

Giả sử OpenAPI định nghĩa:

```yaml
responses:
  "200":
    description: Order details
    content:
      application/json:
        schema:
          type: object
          required: [id, status]
          properties:
            id:
              type: string
            status:
              type: string
              enum: [draft, paid, cancelled]
```

Response runtime:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":"order-test-17","status":"unknown"}
```

Status và media type nhìn chung phù hợp, nhưng **`status: "unknown"` không thuộc enum** của schema minh họa. Đây là một trường hợp có thể bị **contract mismatch**, cần biết tài liệu hay implementation nào mới đúng theo quyết định thiết kế.

### 10.1. Các lớp kiểm tra hợp đồng

| Lớp | Điều kiểm tra | Ví dụ lệch |
|---|---|---|
Transport | TLS, URL, redirect, host, method. | Spec ghi HTTPS nhưng request bị chuyển hướng tới host khác ngoài scope. |
Protocol | Status và header liên quan. | Response 200 thay cho 201 ở ca tạo tài nguyên theo hợp đồng. |
Representation | `Content-Type` và cấu trúc body. | Server trả HTML khi tài liệu yêu cầu JSON. |
Schema | Required fields, kiểu, enum, cấu trúc object/array. | `id` là number thay vì string. |
Input validation | Server xử lý required/range/media type thế nào. | Chấp nhận quantity âm trái policy. |
Security | Xác thực, role, sở hữu tài nguyên, hạn chế dữ liệu. | Customer B đọc được đơn của A. |
Business workflow | Trạng thái và bất biến nghiệp vụ. | Đơn đã hủy vẫn được thanh toán theo flow không hợp lệ. |

**Hợp đồng API đúng chưa bảo đảm an toàn bảo mật**: schema có thể hợp lệ nhưng trả dữ liệu của sai người. Ngược lại, một phản hồi không khớp enum là vấn đề chất lượng hợp đồng cần đánh giá, không mặc định là lỗ hổng nghiêm trọng.

### 10.2. Xét các status lỗi và trường hợp không thành công

Nếu đặc tả chỉ liệt kê `200` và `401`, implementation vẫn có thể trả `403`, `404`, `429` hoặc `500` trong tình huống khác. Đừng tự kết luận mọi mã chưa liệt kê là lỗ hổng; hãy xác định **API contract có mô tả thiếu, implementation có sai hoặc test case đã chọn không hợp lệ**.

Với error response, kiểm tra:

- Có lộ stack trace, SQL query, địa chỉ nội bộ hoặc secret không?
- Status và body có được tạo bởi backend, gateway hay WAF?
- Dữ liệu nhạy cảm trong request có bị phản chiếu lại không?
- Hợp đồng lỗi dùng trường nào, có cho phép lộ exception message không?

SAST có thể tìm mẫu trả `ex.getMessage()` trong source; DAST/contract tests xác minh response runtime. Hai cách kiểm tra bổ sung cho nhau.

## 11. Phân loại sai khác theo nguyên nhân thay vì chỉ ghi FAIL

Một phép đối chiếu OpenAPI với runtime nên có ít nhất các trạng thái:

| Trạng thái | Diễn giải | Ví dụ |
|---|---|---|
`MATCH_VERIFIED` | Test case trong phạm vi đã chạy với input/role phù hợp và khớp điều kiện đã kiểm tra. | GET hợp lệ trả JSON 200 theo schema. |
`DOCUMENTED_NOT_OBSERVED` | Tài liệu có operation nhưng chưa xác minh được ở staging. | POST chưa được phép gọi do side effect. |
`OBSERVED_NOT_DOCUMENTED` | Có bằng chứng route đang chạy nhưng spec không mô tả. | Endpoint v2 được client hợp lệ sử dụng. |
`CONTRACT_MISMATCH` | Đã truy cập operation nhưng phản hồi/input khác đặc tả. | Sai enum hoặc media type. |
`AUTH_OR_SCOPE_BLOCKED` | Session, WAF hoặc policy chặn việc quan sát mong muốn. | `401` hoặc WAF `403` khi chưa có test context. |
`SPEC_OR_IMPORT_ERROR` | Parser/schema/reference hoặc mapping base URL lỗi. | Import không resolve `$ref`. |
`SCAN_ABORTED_SAFETY` | Dừng vì tải hoặc tác dụng phụ vượt điều kiện cho phép. | Request rate gây tăng 5xx hoặc queue. |
`NEEDS_TRIAGE` | Có tín hiệu nhưng chưa đủ bằng chứng nguồn và nguyên nhân. | 404 có thể do gateway, auth hoặc backend. |

Đừng chuyển `DOCUMENTED_NOT_OBSERVED` thành “đã loại bỏ endpoint” khi thực tế chỉ **chưa thử được**. Cũng đừng chuyển `AUTH_OR_SCOPE_BLOCKED` thành “an toàn” vì không có alert.

### 11.1. Phân biệt ba loại vấn đề

**Spec drift:** tài liệu khác với hành vi của bản triển khai; có thể tài liệu cũ, API thay đổi không tương thích, môi trường sai hoặc sinh spec không đúng bản build.

**Security issue:** implementation cho phép truy cập/chỉnh sửa ngoài policy hoặc lộ dữ liệu, bất kể nó có đúng schema OpenAPI hay không.

**Scanner/coverage issue:** công cụ chưa gửi đúng request, thiếu auth, thiếu fixture hoặc parser không hiểu schema; không phải bằng chứng về lỗi hay an toàn của service.

Việc tách này giúp giao ticket cho **đúng owner**: đội API contract, gateway/DevOps, security testing hay nhóm phát triển ứng dụng.

## 12. Ma trận kiểm thử so khớp trên một ứng dụng giả định

Giả sử một Orders API có ba operation trong đặc tả như mục 3. Sau khi import, nhóm điều hành đã chuẩn bị Customer A, Customer B và một đơn hàng `order-test-17` thuộc A.

| Operation/test case | Mong đợi từ spec và policy | Quan sát minh họa | Kết luận |
|---|---|---|---|
GET danh sách với token A | 200 JSON array các đơn A được phép xem. | 200 JSON array đúng schema. | `MATCH_VERIFIED` cho case đã chạy. |
GET danh sách thiếu token | 401 hoặc phản hồi auth theo hợp đồng. | 302 redirect tới login. | Cần xem giao thức/gateway và hợp đồng auth. |
GET đơn `order-test-17` bằng A | 200 JSON `Order` đúng schema. | 200 JSON đúng fixture. | `MATCH_VERIFIED` cho owner A. |
GET đơn đó bằng B | Không được trả dữ liệu của A. | 403 từ service được xác minh trong log. | Trường hợp từ chối đã kiểm tra; không suy rộng mọi ID. |
GET `/api/v2/orders` | Không có trong spec hiện dùng. | 200 JSON từ service, sau xác minh route. | `OBSERVED_NOT_DOCUMENTED`. |
POST tạo đơn | 201 khi input hợp lệ và được phép. | Chưa thực thi do không có sandbox phù hợp. | `DOCUMENTED_NOT_OBSERVED`, chưa được quét. |
GET một path không tồn tại | Không kỳ vọng API operation. | 200 HTML trang SPA. | Không coi là API tồn tại. |

Những kết quả trên là **dữ liệu mô phỏng phục vụ học tập**. Không thể dùng một case đơn và một role để tuyên bố toàn bộ luồng Orders đã an toàn.

### 12.1. Đo độ bao phủ theo từng mục tiêu

Có thể tính chỉ số mô tả, ví dụ:

```text
documented_operations = 3
operations_with_verified_valid_request = 2
operations_unverified_due_to_side_effect_risk = 1

documented_operation_reachability_coverage = 2 / 3
```

Tỷ lệ **2/3 ≈ 66,7%** ở ví dụ chỉ nói về **operation được xác minh bởi một request hợp lệ**. Nó không đo bao nhiêu input, role, trạng thái, lỗi bảo mật hay đường đi của backend đã được kiểm tra. Với operation POST chưa chạy, phải ghi lý do, không tự cho PASS hoặc FAIL.

Các chỉ số khác nên có:

- Số `path + method` được import/số dự kiến từ spec.
- Số operation được gọi thành công với fixture và auth hợp lệ.
- Số operation bị auth/WAF/rate limit chặn.
- Số case response hợp schema, sai schema hoặc chưa kiểm chứng.
- Số route **đã xác minh thật sự hoạt động** nhưng chưa có trong đặc tả.
- Số chức năng quan trọng cần ma trận role/tenant hoặc kiểm thử trạng thái riêng.

Mẫu số phải được lấy từ inventory/spec phiên bản đã quản lý; nếu chỉ lấy số route công cụ phát hiện được, tỷ lệ coverage có thể cao giả tạo.

## 13. Quy trình thực hành có kiểm soát từ đầu đến cuối

### Bước 1 — Xác định bản build và nguồn OpenAPI

Ghi môi trường staging, public base URL, commit/image tag, version spec, phiên bản scanner và người chịu trách nhiệm. Kiểm tra spec lấy từ cùng release hoặc đã có bằng chứng tương thích.

### Bước 2 — Kiểm tra đặc tả trước khi import

Rà soát cú pháp, version, `servers`, `paths`, `$ref`, content type, required schema và auth schemes. **Không để URL môi trường production hay credential thật trong tệp**.

### Bước 3 — Nhập vào ZAP, đọc log import

Đối chiếu các operation trong cây Sites với inventory đã trích xuất. Nếu một operation thiếu vì lỗi parser, đánh dấu `SPEC_OR_IMPORT_ERROR`, không tự coi là endpoint không có trên server.

### Bước 4 — Khóa phạm vi và chuẩn bị phiên thử nghiệm

Đặt Context/scope chỉ cho public staging host/path, cấu hình tài khoản test và kiểm tra login/refresh. Loại trừ những endpoint có side effect nguy hiểm khỏi kiểm thử tự động cho đến khi có fixture và phê duyệt riêng.

### Bước 5 — Chạy smoke test với request không phá hủy

Chọn các operation GET đã biết an toàn trong hệ thống cụ thể, cung cấp path parameter hợp lệ và role thích hợp. Kiểm tra status, content type, schema và trace/request ID.

### Bước 6 — Đối chiếu với log ứng dụng/gateway

Nếu nhận 401/403/404/405, xác minh request đã tới đâu và vì sao. Không tự thay đổi target sang backend nội bộ hoặc tắt WAF để vượt chặn.

### Bước 7 — Thêm kiểm thử bảo mật được phê duyệt

Thực hiện test hợp đồng JSON, trường nhạy cảm, dữ liệu hai tài khoản, phân quyền và trạng thái có chủ đích. Chỉ chạy active scan trên những endpoint đã đánh giá side effect và có guardrails.

### Bước 8 — Tạo báo cáo sai khác có bằng chứng

Mỗi finding gồm spec version, endpoint/method, user/role, fixture, request đã ẩn dữ liệu nhạy cảm, response, log correlation, nguồn phản hồi, trạng thái so khớp và owner xử lý.

### Bước 9 — Sửa và chạy lại đúng phép kiểm tra

Nếu spec sai, sửa generator/source hợp đồng. Nếu implementation sai, sửa code/config và tạo regression test. Nếu parser/scanner sai, sửa cấu hình hoặc model. Không gộp cả ba loại lỗi vào một nhãn “DAST fail”.

```mermaid
flowchart TD
    A["Spec version + staging build"] --> B["Validate schema, servers, refs"]
    B --> C["Import OpenAPI vào ZAP"]
    C --> D["So sánh danh sách path + method"]
    D --> E["Auth, role, fixture và scope"]
    E --> F["Smoke/contract tests không phá hủy"]
    F --> G{"Có khớp runtime?"}
    G -- "Có, trong case đã test" --> H["Ghi MATCH_VERIFIED + coverage"]
    G -- "Không hoặc chưa rõ" --> I["Triage route, gateway, auth, WAF, schema"]
    I --> J["Sửa spec / implementation / test config"]
    J --> F
    H --> K["Security tests theo quyền và trạng thái"]
    K --> L["Lưu báo cáo và hồi quy CI/CD"]
```

## 14. Đưa kiểm tra OpenAPI–runtime vào CI/CD

Một pipeline tốt kiểm tra cả **chất lượng đặc tả** và **hành vi deploy**, nhưng không cho rằng cùng một job giải quyết được mọi khía cạnh.

### 14.1. Phân tách thành từng gate

| Giai đoạn | Phép kiểm tra | Điều kiện thành công có ý nghĩa |
|---|---|---|
Pull request | Lint/validate OpenAPI, resolve reference, review breaking change. | Tài liệu hợp lệ, không có lỗi schema/reference, thay đổi hợp đồng được review. |
Pull request | Semgrep/CodeQL trên code Java/Python/Node… | Source được phân tích theo rule/query, không âm thầm bỏ qua module. |
Build | Sinh artifact và spec gắn với build nếu quy trình hỗ trợ. | Spec/commit/build ID có thể truy xuất được. |
Deploy staging | Smoke test URL public, gateway rewrite, TLS và health. | Đúng host/path/môi trường; ứng dụng và auth khả dụng. |
API discovery | Import đặc tả vào ZAP, so path/method với inventory. | Không thiếu operation vì lỗi parser/mapping. |
Contract tests | Gửi request hợp lệ không phá hủy theo role/fixture. | Status, media type và schema đúng trong các case đã chạy. |
Security checks | ZAP passive/active có kiểm soát, test BOLA và dữ liệu nhạy cảm. | Finding được xác minh, coverage và side effect được ghi. |
Release | Triage drift và finding; quản lý ngoại lệ và owner. | Lỗi trọng yếu và khoảng trống đã được xử lý theo policy. |

### 14.2. Không coi lỗi công cụ là “0 finding”

Ví dụ các trạng thái:

```text
OPENAPI_INVALID       : tài liệu lỗi cú pháp/reference/schema
IMPORT_INCOMPLETE     : parser không nhập đủ operation
DEPLOYMENT_UNREACHABLE: không kết nối được đúng staging
AUTH_NOT_READY        : thiếu phiên test hoặc token hết hạn
CONTRACT_MISMATCH     : request hợp lệ có response lệch hợp đồng
UNEXPECTED_OPERATION  : operation được xác minh nhưng không trong spec
SECURITY_FINDING      : có bằng chứng vấn đề bảo mật cần xử lý
NOT_COVERED           : chưa test vì side effect, role, fixture hoặc scope
MATCH_VERIFIED        : case được kiểm thử thực tế đã khớp tiêu chí
```

Một pipeline có thể ghi **nhiều trạng thái đồng thời**: ví dụ 20 operation MATCH, 2 NOT_COVERED và 1 CONTRACT_MISMATCH. Không ép toàn bộ thành một chữ PASS chỉ vì script trả exit code 0.

### 14.3. Hạn chế phát hiện “thêm API” bằng phương pháp sai

So sánh `D` với `O` cần có **nguồn độc lập đáng tin cậy** cho phía runtime: API gateway route inventory, telemetry trên staging, integration tests, hoặc traffic thực được cấp phép. Chỉ dùng OpenAPI để sinh các request rồi lại dùng chính các request đó làm mẫu số của `O` sẽ **không tìm được những route chưa có trong tài liệu**.

Ngược lại, không tự coi mọi `404`/route trong gateway là bề mặt truy cập được từ bên ngoài; cần phân biệt internal routing và public exposure theo quyền.

### 14.4. Quản lý thay đổi hợp đồng

Những thay đổi cần kiểm tra trong PR:

- Thêm/xóa operation, đổi path hoặc method.
- Đổi `servers`/base path, version hay routing.
- Thêm/bỏ `security`, scope và yêu cầu auth.
- Đổi required field, enum, schema hoặc content type.
- Thêm output chứa PII/secret hoặc trường mà role khác không nên thấy.
- Thay đổi `$ref` ngoài, generator hoặc server-side validation.

Một thay đổi có thể **tương thích** với client hiện có nhưng vẫn có rủi ro bảo mật, ví dụ thêm một field JSON nhạy cảm. Vì vậy contract diff và security review cần phối hợp, không thay thế nhau.

## 15. Phân biệt OpenAPI, SAST và DAST trong cùng một vấn đề

Hãy xét endpoint `GET /api/v1/orders/{orderId}`. Đặc tả mô tả `orderId` là string và response trả object `Order`.

**OpenAPI** có thể trả lời: path/method gì, body hoặc response schema ra sao, có yêu cầu bearer token không.

**SAST** với Semgrep/CodeQL có thể kiểm tra code xử lý request có ghép input vào SQL không an toàn, có gọi API nguy hiểm, có đường truy cập thiếu kiểm tra quyền theo model/rule hay không.

**DAST** với ZAP và API tests có thể quan sát route được triển khai thực sự trả gì cho request có token phù hợp; test chuyên biệt có thể dùng hai người dùng để xác minh phân quyền.

Một lỗi BOLA có thể xảy ra **dù schema OpenAPI hoàn toàn khớp**. Một lỗi SQL injection có thể tồn tại trong code nhưng request thử qua WAF nhận `403`. Ngược lại, response thực tế có thể sai schema dù SAST không tìm thấy lỗi bảo mật trong source. Các bằng chứng này khác mục tiêu và nên được tổng hợp thay vì thay thế lẫn nhau.

## 16. Bài thực hành: phát hiện sai khác giữa spec và staging

### 16.1. Tình huống giả định

Bạn nhận một tài liệu OpenAPI mô tả:

```text
GET    /api/v1/products
GET    /api/v1/products/{productId}
GET    /api/v1/orders
POST   /api/v1/orders
GET    /api/v1/orders/{orderId}
```

Môi trường staging có kết quả quan sát mô phỏng:

| Request thử | Kết quả | Thông tin bổ sung |
|---|---|---|
`GET /api/v1/products` | 200 JSON array | Trả đúng schema trên public entry point. |
`GET /api/v1/products/sku-1` | 200 JSON object | Đã có fixture `sku-1`. |
`GET /api/v1/orders` không token | 302 tới login | Chưa có phiên xác thực. |
`GET /api/v1/orders` với token test A | 200 JSON array | Service log xác nhận request đã đến. |
`GET /api/v1/orders/random-id` | 404 JSON | ID không tồn tại trong dữ liệu test. |
`POST /api/v1/orders` | Chưa gửi | Không có sandbox thanh toán/cleanup phù hợp. |
`GET /api/v2/products` | 200 JSON | Route v2 được gateway và service xác nhận. |
`GET /unknown-path` | 200 HTML | Reverse proxy trả SPA fallback. |

### 16.2. Nhiệm vụ

1. Hãy tạo bảng inventory theo khóa **`path + method`** và gắn trạng thái `MATCH_VERIFIED`, `NOT_COVERED`, `NEEDS_TRIAGE` hoặc `OBSERVED_NOT_DOCUMENTED`.
2. Vì sao `GET /api/v1/orders` trả 302 khi chưa có token **không đủ** để kết luận sai khác hợp đồng?
3. `GET /api/v1/orders/random-id` trả 404 có chứng minh `/api/v1/orders/{orderId}` không tồn tại không? Cần tạo fixture gì?
4. `GET /api/v2/products` nên được xử lý như một finding bảo mật hay một vấn đề **spec drift** ban đầu? Cần điều tra thêm điều gì?
5. Vì sao `200 HTML` của `/unknown-path` không chứng minh đây là API endpoint?
6. Trước khi kiểm tra POST tạo đơn, cần có những điều kiện an toàn nào?
7. Nếu OpenAPI và runtime đều trả đúng schema nhưng Customer B đọc được đơn của A, đó là loại vấn đề gì và cần phép kiểm tra bổ sung nào?

### 16.3. Hướng giải và đối chứng

| Trường hợp | Phân loại bước đầu | Lý do |
|---|---|---|
GET danh sách products | `MATCH_VERIFIED` | Đã có request hợp lệ và schema đúng trong case cụ thể. |
GET chi tiết product `sku-1` | `MATCH_VERIFIED` | Fixture tồn tại, operation có response phù hợp. |
GET orders không token | `AUTH_OR_SCOPE_BLOCKED` cho request này | Chưa kiểm tra được chức năng cần đăng nhập bằng request đó. |
GET orders với token A | `MATCH_VERIFIED` cho vai trò A | Chưa bao phủ mọi role/tenant. |
GET order bằng `random-id` | `NEEDS_TRIAGE` hoặc case not-found hợp lệ | Muốn xác minh lấy đơn thật cần ID thuộc tài khoản test. |
POST tạo đơn | `DOCUMENTED_NOT_OBSERVED` | Chưa kiểm tra vì side effect; không coi PASS/FAIL. |
GET products v2 | `OBSERVED_NOT_DOCUMENTED` | Đã thấy route hoạt động nhưng spec hiện tại chưa có; cần xác minh ownership/exposure. |
GET unknown path | Không coi là API operation mới | HTML SPA fallback không phải evidence API tồn tại. |

### 16.4. Bài tập mở rộng với ZAP

Trên **staging riêng thuộc phạm vi được phép**:

1. Dùng một file OpenAPI đã được nhóm xác minh nguồn gốc; ghi spec version, build ID.
2. Nhập đặc tả vào ZAP, chụp lại số operation và các lỗi import nếu có.
3. Chọn một endpoint GET an toàn, cấu hình token thử và xác minh status/content type/schema.
4. Lặp lại với một path parameter dùng fixture hợp lệ.
5. Đối chiếu request ID với gateway/service log để xác nhận nguồn phản hồi.
6. Ghi số operation đã xác minh, số thiếu auth, số chưa được thử vì side effect.
7. Đưa một chênh lệch giả định vào báo cáo gồm evidence và owner, tránh xuất token thật.

Mục tiêu không phải làm ZAP tạo nhiều alert, mà là **xác định rõ hợp đồng nào đã được đối chiếu với bản triển khai bằng dữ liệu thật của môi trường thử nghiệm**.

## 17. Những ngộ nhận phổ biến

**“OpenAPI import thành công nên toàn bộ endpoint đã được quét.”** Sai. Import có thể chỉ tạo định nghĩa request; độ bao phủ phải xác minh từ traffic và test cases thực tế.

**“`info.version` khớp release nên tài liệu chắc chắn đúng.”** Sai. Metadata có thể được cập nhật thủ công, spec có thể sinh từ nhánh khác; cần gắn commit/build và kiểm chứng.

**“API trả 404 nghĩa là route bị xóa.”** Sai. Có thể thiếu ID thật, sai quyền, sai base path hoặc gateway rewrite.

**“401/403 chứng minh endpoint được bảo vệ đầy đủ.”** Sai. Chưa chắc mọi role, object và luồng nghiệp vụ đã được kiểm tra; response có thể do WAF/gateway tạo.

**“Có thể active scan ngay tất cả các operation được import.”** Sai. OpenAPI có thể chứa endpoint tạo/xóa dữ liệu, gửi email, thanh toán hoặc gọi hệ thống ngoài; phải phân loại side effect và thiết lập guardrails.

**“Hợp đồng JSON đúng thì không có lỗi bảo mật.”** Sai. Một API có thể đúng schema nhưng tiết lộ tài nguyên của người dùng khác hoặc thiếu quy tắc nghiệp vụ.

**“Chỉ nhìn traffic do OpenAPI sinh ra là tìm được API ngoài đặc tả.”** Sai. Cần nguồn inventory/telemetry/deployment độc lập để phát hiện undocumented operations.

**“Cứ dùng ZAP API Scan là đã làm contract testing đầy đủ.”** Sai. ZAP tập trung vào DAST và các kiểm tra bảo mật; kiểm tra mọi ràng buộc schema và bất biến nghiệp vụ đòi hỏi contract/API tests phù hợp.

## 18. Checklist trước khi kết luận một lần nhập và xác minh OpenAPI

| Hạng mục | Đã có bằng chứng nào? |
|---|---|
Nguồn spec và commit/build được xác định | Tên spec, version, commit và image đang chạy. |
Định dạng/phiên bản hợp lệ, reference resolve được | Kết quả parser/linter, số operation parse/skip. |
Target là staging public host được phép | Base URL, mapping `servers`, routing/gateway. |
Đã xem operation theo path **và method** | Inventory đầy đủ, không gộp GET và POST. |
Đã kiểm tra auth/session/role | Test account, credential test và log xác nhận. |
Có fixture hợp lệ cho path/body | ID tài nguyên test, tham số và media type đúng. |
Endpoint có side effect được phân loại | Danh sách loại trừ, phê duyệt active scan và cleanup. |
Đã ghi status/body/schema với request thực | Bằng chứng đã ẩn dữ liệu nhạy cảm. |
Đã đối chiếu gateway/WAF và SPA fallback | Nguồn response và request ID/log khi có. |
Có đánh giá undocumented operations từ nguồn độc lập | Route inventory/telemetry/contract khác spec. |
Các trạng thái NOT_COVERED/ERROR được ghi riêng | Không nhầm với PASS hoặc không có lỗ hổng. |
Có owner và test hồi quy cho sai khác | Ticket, thay đổi spec/code/config, quyết định release. |

## 19. Tổng kết

**OpenAPI là bản đồ dự kiến của API, không phải phép đo tự động của hệ thống đang chạy.** Nhập đặc tả vào ZAP giúp khám phá path, method, parameter, schema và yêu cầu bảo mật, nhưng chỉ được gọi là đã xác minh khi có request/response thực tế trong **đúng môi trường, role, phiên và trạng thái dữ liệu**.

Quy trình phù hợp là **xác định nguồn và phiên bản spec → kiểm tra `servers` và reference → nhập vào công cụ → so sánh path/method → thực hiện smoke/contract tests an toàn → đối chiếu gateway/service log → phân loại sai khác → kiểm thử bảo mật và hồi quy**. Cần ghi riêng những operation chưa kiểm tra do authentication, WAF, thiếu fixture hoặc rủi ro side effect; không được biến chúng thành kết quả an toàn.

Trong module **DEVSECOPS_SAST_DAST**, kết hợp OpenAPI discovery với **SAST qua Semgrep/CodeQL**, **DAST qua OWASP ZAP** và **API security/contract tests** giúp kiểm soát cả mã nguồn lẫn hành vi runtime. Giá trị của lần quét không nằm ở số lượng endpoint công cụ hiển thị mà ở **bằng chứng khớp hợp đồng, độ bao phủ có thể giải thích và những khoảng trống được công khai rõ ràng**.
