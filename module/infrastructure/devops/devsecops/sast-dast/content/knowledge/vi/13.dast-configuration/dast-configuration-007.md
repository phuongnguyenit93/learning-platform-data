# Thiết lập dữ liệu đầu vào hợp lệ cho biểu mẫu và API

## 1. Vì sao DAST cần dữ liệu đầu vào hợp lệ?

**DAST (Dynamic Application Security Testing)** kiểm thử ứng dụng **đang chạy** bằng cách gửi request và quan sát response, trạng thái và tác dụng phụ. Để kiểm tra một điểm nhập liệu, công cụ không chỉ cần biết URL tồn tại; nó còn phải tạo được **request mà ứng dụng chấp nhận là hợp lệ trong một trạng thái cụ thể**. Khi request thiếu trường bắt buộc, sai định dạng, hết phiên, thiếu CSRF token hoặc tham chiếu tới tài nguyên không tồn tại, ứng dụng có thể trả `400`, `401`, `403` hay `422` **trước khi** đi tới nhánh xử lý mà người kiểm thử muốn đánh giá.

Ví dụ, một API đặt hàng yêu cầu `productId` có trong catalog, `quantity` là số nguyên dương, địa chỉ giao hàng thuộc người dùng và tài khoản đã xác thực. Nếu scanner gửi `productId: "unknown"` cùng `quantity: "text"`, mọi request có thể bị từ chối tại validation. Khi đó **không có cảnh báo DAST không đồng nghĩa mã xử lý đơn hàng đã an toàn**: công cụ chưa đi tới đoạn mã cần kiểm thử.

Trong mô-đun **DEVSECOPS_SAST_DAST**, SAST như **Semgrep** và **CodeQL** giúp xác định route, nguồn dữ liệu, guard, sink và những nhánh mã đáng xem xét. DAST với **OWASP ZAP** và kiểm thử API đối chiếu các nhánh đó với hành vi thật. Để kết nối hai lớp, phải có **bộ dữ liệu tổng hợp hợp lệ, ngữ cảnh phiên và workflow thực hiện được**.

Mục tiêu của bài:

1. Định nghĩa “đầu vào hợp lệ” theo **cú pháp, schema, quyền và trạng thái nghiệp vụ**.
2. Xây fixture tổng hợp cho HTML form, JSON API và những workflow nhiều bước.
3. Dùng tài liệu OpenAPI, schema và ca kiểm thử thực tế để định nghĩa request có thể tái hiện.
4. Thiết lập cookie, bearer token, CSRF token, headers, content type và dynamic IDs đúng chỗ.
5. Tích hợp dữ liệu hợp lệ vào quá trình **discovery → baseline → kiểm thử bảo mật có phạm vi** bằng ZAP.
6. Đọc đúng kết quả `2xx/3xx/4xx/5xx`, phân biệt thiếu tiền điều kiện với phát hiện lỗi và đưa vào CI/CD.

## 2. “Hợp lệ” có ít nhất năm tầng

Một request hợp lệ với JSON parser chưa chắc hợp lệ theo schema; qua schema chưa chắc được phép thực thi hoặc có tác động nghiệp vụ.

| Tầng | Câu hỏi kiểm tra | Ví dụ với `POST /api/orders` | Khi sai có thể xảy ra |
|---|---|---|---|
| **Vận chuyển HTTP** | Đúng method, URL, header, TLS và content type chưa? | `POST`, `Content-Type: application/json` | `404`, `405`, `415` hoặc lỗi ở gateway |
| **Cú pháp và schema** | JSON parse được, trường bắt buộc và kiểu đúng không? | `quantity` là integer, `productId` là string | `400`/`422` trước controller nghiệp vụ |
| **Quy tắc dữ liệu** | Giá trị nằm trong miền cho phép không? | `1 <= quantity <= 20` theo hợp đồng ví dụ | Validation error, không tới lệnh lưu |
| **Xác thực và phân quyền** | Actor có phiên đúng, có quyền dùng tài nguyên không? | Khách A dùng địa chỉ của A, không dùng địa chỉ B | `401`/`403`/`404` |
| **Trạng thái nghiệp vụ** | Tiền điều kiện trong database/workflow đã tồn tại? | Product còn bán, cart mở, address hoạt động | Conflict hoặc validation theo nghiệp vụ |

**Hợp lệ không có nghĩa “nên thành công với mọi role”**. Một request có body đúng schema nhưng gọi tài nguyên ngoài quyền là một **negative authorization test** hợp lệ về mặt hình thức. Khi thiết lập scanner, cần ít nhất **một luồng positive có thể thành công** để biết phần xử lý đã được tới, rồi mới chủ động thay đổi một điều kiện nhằm đánh giá lỗi bảo mật.

### 2.1. Tiêu chí một request nền tốt

Request nền (*valid baseline request*) nên thỏa:

- **Đúng hợp đồng API/form:** method, path, media type, tên trường, giá trị biên trong miền.
- **Đúng danh tính:** account tổng hợp đang login, role và tenant được xác nhận.
- **Đúng trạng thái:** các ID tham chiếu tồn tại và thuộc phạm vi user, workflow đang ở bước tương ứng.
- **Có oracle:** biết status, response, dữ liệu và side effect nào là mong đợi.
- **Có thể lặp lại:** fixture được seed/reset, token động lấy lại khi cần, không dựa vào trạng thái còn sót từ run trước.
- **An toàn:** không chạm sản phẩm thanh toán, email/SMS, khách hàng hoặc secret thật.

## 3. Ví dụ xuyên suốt: một API tạo đơn hàng

Giả sử ứng dụng staging thương mại điện tử có các endpoint được phép:

```text
GET  /api/me                 Xác nhận phiên và tenant hiện hành
GET  /api/products           Lấy sản phẩm thử đang hoạt động
GET  /api/addresses          Lấy địa chỉ giao hàng của người đang login
POST /api/orders             Tạo đơn hàng tổng hợp
GET  /api/orders/{id}        Xem đơn được phép
POST /api/orders/{id}/cancel Hủy đơn ở trạng thái cho phép
```

Một hợp đồng JSON **minh họa**, không phải schema mặc định của bất kỳ sản phẩm nào:

```json
{
  "productId": "product-demo-01",
  "quantity": 2,
  "shippingAddressId": "address-a-01",
  "couponCode": null,
  "note": "Synthetic DAST fixture"
}
```

Giả sử Alice thuộc `tenant-blue`, `product-demo-01` đang có hàng, `address-a-01` thuộc Alice, và giá trị `quantity=2` nằm trong miền được phép. Khi gọi với token Alice, hợp đồng có thể trả `201 Created` cùng ID đơn mới. Khi gọi cùng body bằng tài khoản Bob, `shippingAddressId` không thuộc Bob nên **phải bị từ chối**; đó là một kịch bản phân quyền riêng, không phải lỗi schema.

| Thành phần | Đầu vào hợp lệ của ca positive | Biến thể cần test riêng |
|---|---|---|
| `productId` | Sản phẩm tổng hợp đang bán | Không tồn tại, không hoạt động, thuộc phạm vi khác |
| `quantity` | Số nguyên trong miền | `0`, số âm, vượt giới hạn, kiểu chuỗi |
| `shippingAddressId` | ID địa chỉ của người gọi | ID địa chỉ của tài khoản/tenant khác |
| `couponCode` | `null` hoặc mã hợp lệ theo hợp đồng | Mã hết hạn, mã không áp dụng |
| `note` | Chuỗi độ dài cho phép | Chuỗi rỗng, dài sát giới hạn, ký tự Unicode |
| Token/cookie | Phiên test còn hạn của đúng user | Không có token, token hết hạn, token tài khoản khác |
| Trạng thái kho | Đủ tồn kho, được phép bán | Hết hàng hoặc không đáp ứng tiền điều kiện |

**Quy tắc thực hành:** khi muốn kiểm tra một trường, giữ **các trường khác ở baseline hợp lệ**. Nếu thay đổi nhiều điều kiện cùng lúc, khó biết response bị từ chối vì validation, quyền, tiền điều kiện hay cơ chế bảo mật đang thử.

## 4. Thiết kế fixture tổng hợp và dữ liệu quan hệ

Đối với DevSecOps, bộ fixture không phải vài chuỗi ngẫu nhiên. Nó nên phản ánh **quan hệ giữa các đối tượng** đủ để request đi đúng luồng và để kiểm thử phân quyền có oracle rõ ràng.

```mermaid
erDiagram
    TENANT ||--o{ TEST_USER : contains
    TEST_USER ||--o{ ADDRESS : owns
    TEST_USER ||--o{ TEST_ORDER : owns
    PRODUCT ||--o{ TEST_ORDER : referenced_by
    ADDRESS ||--o{ TEST_ORDER : ships_to
    TENANT {
        string id
        string name
    }
    TEST_USER {
        string id
        string tenant_id
        string role
    }
    PRODUCT {
        string id
        string status
        int stock
    }
    ADDRESS {
        string id
        string owner_id
    }
    TEST_ORDER {
        string id
        string owner_id
        string product_id
        string address_id
        string status
    }
```

Ma trận fixture gợi ý:

| Fixture | Tenant | Role/chủ sở hữu | Công dụng |
|---|---|---|---|
| `alice-blue` | `tenant-blue` | `CUSTOMER` | Positive flow, quyền sở hữu A |
| `bob-blue` | `tenant-blue` | `CUSTOMER` | Kiểm tra cross-owner trong cùng tenant |
| `carol-red` | `tenant-red` | `CUSTOMER` | Kiểm tra ranh giới tenant |
| `product-demo-01` | Catalog test | Đang bán, tồn kho đủ | Tạo đơn positive |
| `product-inactive-02` | Catalog test | Ngừng bán | Kiểm tra tiền điều kiện |
| `address-a-01` | `tenant-blue` | Alice | Địa chỉ hợp lệ của A |
| `address-b-01` | `tenant-blue` | Bob | Dùng trong negative ownership test |
| `address-c-01` | `tenant-red` | Carol | Dùng trong negative tenant test |
| `order-a-draft` | `tenant-blue` | Alice | Workflow cập nhật/hủy đơn |

Tất cả email, địa chỉ, số điện thoại, tên và mã đơn **phải là dữ liệu giả**, có tiền tố/nhãn test rõ. Có thể dùng domain dành cho ví dụ như `users.example.test`; không gửi email hay SMS thật. Không sao chép database production để “tiết kiệm công tạo dữ liệu”. Nếu cần cấu trúc thực tế, tạo dữ liệu tổng hợp theo schema/constraints đã thống nhất.

### 4.1. Ưu tiên tính xác định và khả năng reset

Fixture nên có **seed và quan hệ cố định**, hoặc cung cấp cách truy xuất ID vừa được tạo trong một run. Tránh phụ thuộc các ID tồn tại ngẫu nhiên từ trước. Nếu nhiều job chạy song song, gán namespace/run ID hoặc database/schema cô lập để tránh hai run cùng sửa một đơn, làm xuất hiện lỗi giả.

Với endpoint có tác dụng phụ, sau test cần **rollback, xóa tài nguyên tổng hợp bằng cơ chế được phê duyệt hoặc dựng lại môi trường**. Không phụ thuộc một lệnh cleanup có thể thất bại rồi tuyên bố môi trường đã được khôi phục.

### 4.2. Bộ sinh JSON bằng Python chuẩn, có kiểm tra miền

Đoạn code dưới tạo **payload hợp lệ** bằng dữ liệu cố định; không cần gọi mạng và không dùng PII thật:

```python
import json
from pathlib import Path

PRODUCT_IDS = {"product-demo-01", "product-demo-03"}
ADDRESS_BY_USER = {
    "alice-blue": {"address-a-01"},
    "bob-blue": {"address-b-01"},
    "carol-red": {"address-c-01"},
}


def valid_order_payload(user_id, product_id, quantity=2):
    if user_id not in ADDRESS_BY_USER:
        raise ValueError("Unknown synthetic test user")
    if product_id not in PRODUCT_IDS:
        raise ValueError("Product is not in approved test catalog")
    if not isinstance(quantity, int) or isinstance(quantity, bool):
        raise ValueError("quantity must be an integer")
    if not (1 <= quantity <= 20):
        raise ValueError("quantity outside approved domain")

    address_id = sorted(ADDRESS_BY_USER[user_id])[0]
    return {
        "productId": product_id,
        "quantity": quantity,
        "shippingAddressId": address_id,
        "couponCode": None,
        "note": "Synthetic DAST fixture",
    }


payload = valid_order_payload("alice-blue", "product-demo-01")
assert payload["shippingAddressId"] == "address-a-01"
assert payload["quantity"] == 2

out = Path("synthetic-valid-order.json")
out.write_text(json.dumps(payload, indent=2), encoding="utf-8")
```

Ví dụ chỉ minh họa logic xây dữ liệu; **không yêu cầu Worker chạy Python**. Khi triển khai dự án thật, nguồn `PRODUCT_IDS` và quan hệ địa chỉ cần khớp **fixture đã seed trên staging**. Giá trị hard-code trong tài liệu không tự đảm bảo tài nguyên tồn tại ở môi trường khác.

## 5. Từ tài liệu API/OpenAPI tới request hợp lệ

**OpenAPI** là nguồn hữu ích để biết method, path, content type, tham số bắt buộc, schema và response. Nhưng một spec không nhất thiết mô tả đủ **quan hệ sở hữu, trạng thái workflow, CSRF và điều kiện dữ liệu**. Vì vậy cần kết hợp contract với fixture và test hoạt động.

### 5.1. Trích một phần hợp đồng OpenAPI minh họa

```yaml
openapi: 3.0.3
info:
  title: Synthetic Orders API
  version: 1.0.0
paths:
  /api/orders:
    post:
      summary: Create a synthetic order
      security:
        - bearerAuth: []
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [productId, quantity, shippingAddressId]
              properties:
                productId:
                  type: string
                quantity:
                  type: integer
                  minimum: 1
                  maximum: 20
                shippingAddressId:
                  type: string
                couponCode:
                  type: string
                  nullable: true
                note:
                  type: string
                  maxLength: 200
      responses:
        "201":
          description: Order created
        "400":
          description: Invalid input
        "401":
          description: Unauthenticated
        "403":
          description: Forbidden
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
```

Đây là **đoạn OpenAPI hoàn chỉnh tối thiểu để minh họa**, không phải schema của dự án thực. Nó chỉ xác định kiểu/miền của một số trường. Sự tồn tại của `shippingAddressId`, việc địa chỉ thuộc caller và chính sách tenant **phải được bổ sung bằng fixture cùng negative tests**.

### 5.2. Checklist lấy dữ liệu từ schema

| Phần của contract | Cách dùng để tạo input | Cần đối chiếu thêm |
|---|---|---|
| `required` | Gửi đủ các trường bắt buộc | Có trường bắt buộc theo điều kiện nghiệp vụ? |
| `type/format` | Dùng đúng integer, boolean, date-time, UUID… | Framework có parser và format thực tế giống spec? |
| `enum` | Chọn một giá trị được hỗ trợ | Giá trị có hợp lệ ở trạng thái hiện hành? |
| `minimum/maximum` | Chọn giá trị nằm trong miền, có test biên riêng | Giá trị `0` hoặc âm có ý nghĩa đặc biệt? |
| `minLength/maxLength` | Tạo chuỗi có độ dài đúng; cân nhắc Unicode | Backend đếm ký tự hay byte theo quy tắc nào? |
| `array/items` | Tạo mảng phần tử đúng schema | Số lượng, uniqueness và quan hệ giữa phần tử |
| `oneOf/anyOf` | Chọn một nhánh schema rõ ràng | Discriminator và ràng buộc giữa các trường |
| `requestBody.content` | Chọn media type được hỗ trợ | Backend có yêu cầu header/charset đặc thù? |
| `securitySchemes` | Chuẩn bị auth theo cơ chế thích hợp | Token còn hạn, scope/audience/role đủ? |
| `responses` | Đặt oracle status/body dự kiến | Side effect và quyền có được thực thi đúng? |

**Không nên dùng ví dụ `example` bất kỳ trong OpenAPI làm dữ liệu thật để chạy DAST** khi nó chứa ID đã hết hạn, secret giả không hợp lệ hoặc bản ghi không tồn tại. Mỗi ví dụ cần gắn với fixture có thể khởi tạo.

## 6. Thiết lập request hợp lệ cho biểu mẫu HTML

Một **form HTML** có thể dùng `GET` hoặc `POST`, có trường bắt buộc, hidden input, CSRF token, quy tắc phụ thuộc lựa chọn và giá trị được sinh sau khi người dùng tương tác. Traditional spider nhìn thấy form chưa chắc biết **giá trị hợp lệ để gửi**.

Ví dụ một form cập nhật thông tin giao hàng trong staging:

```html
<form action="/profile/shipping" method="post">
  <input type="hidden" name="_csrf" value="DYNAMIC_TEST_TOKEN">

  <label>Mã địa chỉ
    <input name="addressId" value="address-a-01" required>
  </label>

  <label>Tên người nhận
    <input name="recipientName" value="Synthetic Customer A" maxlength="80" required>
  </label>

  <label>Khu vực
    <select name="region">
      <option value="test-zone-1" selected>Test Zone 1</option>
    </select>
  </label>

  <button type="submit">Lưu</button>
</form>
```

Form này có **CSRF token động**. Nếu scanner phát một request dùng token cũ, server có thể trả `403` trước khi kiểm tra input. Ngược lại, nếu tự bỏ CSRF token hoặc tắt cơ chế bảo vệ trên staging, phép kiểm không còn đại diện cho cấu hình vận hành thật.

### 6.1. Hành trình từ tải form tới submit

```mermaid
sequenceDiagram
    participant T as Test client / DAST
    participant A as Ứng dụng staging
    participant S as Session/CSRF service
    T->>A: GET /profile/shipping với phiên Alice
    A->>S: Lấy token/giá trị hiện hành
    S-->>A: Token dành cho phiên/form
    A-->>T: HTML + input hợp lệ + token
    T->>A: POST /profile/shipping với cookie, token, body hợp lệ
    A-->>T: Response theo hợp đồng
    T->>A: GET /profile/shipping hoặc API kiểm tra trạng thái
    A-->>T: Trạng thái mới của fixture
```

Với form được bảo vệ, bài test nên **lấy token/hidden fields mới** trong cùng phiên trước khi submit, không hard-code một giá trị dùng vĩnh viễn. Khi field phụ thuộc vào lựa chọn UI hoặc JavaScript, có thể cần browser automation hoặc test harness thực hiện workflow thay vì chỉ gửi một POST độc lập.

### 6.2. Giá trị hợp lệ không đồng nghĩa có thể submit tự do

Một số form tạo đơn, gửi email, chuyển tiền hoặc xóa tài nguyên. **Traditional Spider và Active Scan không được phép tự động gửi mọi form có thể tìm thấy**, kể cả body hợp lệ. Hãy giới hạn vào môi trường được phép, dùng sản phẩm/tài khoản giả, loại endpoint có side effect ngoài phạm vi, thiết lập giới hạn số lần submit và cơ chế reset.

| Kiểu input | Ví dụ hợp lệ | Lưu ý cho DAST |
|---|---|---|
| `input type=email` | `alice@users.example.test` | Domain ví dụ, không gửi email thật |
| `input type=number` | `quantity=2` | Server cần kiểm tra lại, không tin riêng HTML |
| `select` | `region=test-zone-1` | Value phải có trong danh sách của phiên hiện tại |
| `checkbox` | `acceptTerms=true` | Ý nghĩa true/false và việc field vắng mặt theo HTML |
| `date` | Giá trị đúng định dạng theo API | Timezone và ràng buộc ngày hiệu lực |
| Hidden `_csrf` | Token lấy từ form cùng phiên | Không phát tán token vào report |
| File upload | File thử hợp lệ theo hợp đồng | Kiểm soát kích thước, MIME, extension và nội dung an toàn |

## 7. Định dạng HTTP cần đúng trước khi kiểm thử payload

Với API, **cùng một tập giá trị** nhưng gửi sai method, header hoặc encoding có thể khiến server từ chối ngay tại gateway/parser.

### 7.1. JSON API hợp lệ

```http
POST /api/orders HTTP/1.1
Host: staging.example.test
Authorization: Bearer <SYNTHETIC_TEST_TOKEN>
Content-Type: application/json
Accept: application/json

{"productId":"product-demo-01","quantity":2,"shippingAddressId":"address-a-01","couponCode":null,"note":"Synthetic DAST fixture"}
```

Token là **placeholder**, tuyệt đối không đưa credential thật vào tài liệu, commit hoặc artifact CI. Một request đúng cú pháp có thể trả `201`, nhưng kết quả phải được xác nhận với tài khoản, fixture và trạng thái dữ liệu đã chuẩn bị.

### 7.2. URL-encoded form

```http
POST /profile/shipping HTTP/1.1
Host: staging.example.test
Cookie: SESSION=<TEST_SESSION_COOKIE>
Content-Type: application/x-www-form-urlencoded

addressId=address-a-01&recipientName=Synthetic+Customer+A&region=test-zone-1&_csrf=<DYNAMIC_CSRF_TOKEN>
```

Body khác JSON ở cơ chế encoding. Dấu `+`, `%20`, các ký tự Unicode và những tham số lặp có thể được framework xử lý khác nhau. **Không tự chuyển JSON thành form hoặc ngược lại** nếu endpoint chỉ hỗ trợ một content type.

### 7.3. Multipart/form-data

Upload file cần **boundary**, tên part, file giả được phép, kích cỡ và metadata hợp lệ. DAST nên dùng file tạo riêng cho staging, không chứa PII, malware hoặc thông tin kinh doanh thật. Nếu API hỗ trợ `multipart/form-data`, việc chỉ gửi JSON thay thế sẽ không chạm vào luồng xử lý file.

### 7.4. Định dạng ngày giờ và số

Trường `createdAt` có thể yêu cầu ISO 8601 và timezone; `amount` có thể yêu cầu số nguyên đơn vị nhỏ nhất thay vì dấu phẩy thập phân. Dùng kiểu và format **theo hợp đồng backend**, không theo cách input trông có vẻ hợp lệ trong trình duyệt. Một test bảo mật cần đến được logic mục tiêu trước khi đánh giá lỗi.

## 8. API có trạng thái: tiền điều kiện và chuỗi request

Nhiều API không chấp nhận request độc lập; muốn gọi `POST /api/orders/{id}/cancel`, trước tiên phải **tạo hoặc tìm một đơn ở trạng thái được phép hủy**.

```mermaid
flowchart TD
    A["Tạo synthetic fixture + tài khoản Alice"] --> B["Xác minh /api/me đúng user và tenant"]
    B --> C["Lấy sản phẩm/địa chỉ hợp lệ"]
    C --> D["POST /api/orders với body hợp lệ"]
    D --> E{"201 và có orderId?"}
    E -- "Không" --> F["BLOCKED: kiểm tra dữ liệu, schema và phiên"]
    E -- "Có" --> G["Lưu orderId của chính run này"]
    G --> H["GET /api/orders/{orderId} kiểm tra trạng thái"]
    H --> I["POST cancel khi status cho phép"]
    I --> J["Kiểm tra response và side effect"]
    J --> K["Reset fixture / môi trường"]
```

Chạy trực tiếp bước `cancel` với một ID lấy từ báo cáo cũ có thể tạo `404`, `409` hoặc `403` không liên quan tới lỗi đang tìm. Tốt hơn là **lưu dynamic ID** từ response đã xác minh của cùng run, rồi dùng nó cho request sau.

### 8.1. Phân biệt tiền điều kiện của từng trạng thái

| Workflow | Tiền điều kiện | Request hợp lệ tiếp theo | Ca bất thường riêng |
|---|---|---|---|
| Tạo đơn | User, sản phẩm và địa chỉ hoạt động | `POST /api/orders` | Thiếu field, ID khác chủ |
| Xem đơn | Đơn tồn tại và người xem có quyền | `GET /api/orders/{id}` | Đọc chéo owner/tenant |
| Hủy đơn | Đơn còn ở trạng thái được hủy | `POST /api/orders/{id}/cancel` | Hủy sau trạng thái đã khóa |
| Đặt lại mật khẩu | Token thử hợp lệ, chưa dùng và chưa hết hạn | Submit theo hợp đồng test | Token hết hạn/đã dùng; không gửi email thật |
| Cập nhật hồ sơ | Login hợp lệ, CSRF token còn hạn nếu áp dụng | `POST /profile/shipping` | Thiếu CSRF, sửa profile người khác |
| Upload | Metadata/file hợp lệ, quota trong phạm vi | `POST multipart` | Loại file không hỗ trợ, vượt kích cỡ |

Một lỗi từ chối ở nhánh **tiền điều kiện sai** không nói về mức an toàn của nhánh **tiền điều kiện đúng**. Ghi rõ biến nào đang cố ý bị thay đổi.

## 9. Chạy baseline request trước khi thử dữ liệu bất thường

Thứ tự hợp lý là **valid path trước, negative variation sau**. Với cùng một endpoint, nên có hai nhóm ca:

1. **Positive control:** đầu vào, quyền và trạng thái đều hợp lệ; chứng minh code path dự kiến được kích hoạt.
2. **Negative controls/security tests:** chỉ thay một yếu tố hoặc một lớp điều kiện, để biết ứng dụng phản ứng thế nào; ví dụ thiếu field, sai kiểu, khác owner, thiếu CSRF, giá trị ranh giới.

| Test ID | Điều gì được thay? | Oracle cần quan sát |
|---|---|---|
| `INPUT-BASE-01` | Không thay; request chuẩn | `201` và bản ghi test được tạo đúng, hoặc kết quả theo hợp đồng |
| `INPUT-TYPE-02` | `quantity` từ integer thành chuỗi | Từ chối validation có kiểm soát, không thay đổi data |
| `INPUT-BOUNDARY-03` | `quantity` vượt ngưỡng | Từ chối đúng giới hạn, không tạo đơn |
| `INPUT-OWNER-04` | Địa chỉ của Bob dùng với token Alice | Bị từ chối theo chính sách phân quyền |
| `INPUT-TENANT-05` | Địa chỉ tenant red dùng với token blue | Không lộ dữ liệu tenant red, không có side effect |
| `INPUT-CSRF-06` | Token CSRF không hợp lệ ở form cần bảo vệ | Từ chối ở lớp CSRF như hợp đồng |
| `INPUT-SESSION-07` | Phiên hết hạn | Từ chối xác thực, không chuyển thành phiên user khác |
| `INPUT-STATE-08` | Hủy đơn đã khóa | Từ chối xung đột nghiệp vụ, trạng thái không đổi |

Không dùng một ca `400` chung để kết luận mọi kiểm tra bảo mật đã qua. **`400` do schema validation chưa đến đoạn xử lý SQL có thể khiến một bài kiểm thử injection không có ý nghĩa**; nếu mục tiêu là sink SQL, cần request nền đủ hợp lệ để đến đoạn xử lý đó.

### 9.1. Gherkin cho luồng hợp lệ và quyền chéo

```gherkin
Feature: Dữ liệu đầu vào hợp lệ cho đơn hàng staging

  Scenario: Alice tạo đơn bằng fixture hợp lệ
    Given Alice thuộc tenant blue đã đăng nhập
    And product-demo-01 đang hoạt động và còn hàng
    And address-a-01 thuộc Alice
    When Alice tạo đơn với quantity 2
    Then API trả kết quả thành công theo hợp đồng
    And đơn mới thuộc Alice và tenant blue

  Scenario: Alice không được dùng địa chỉ của Bob
    Given Bob sở hữu address-b-01
    And Alice đang có phiên hợp lệ
    When Alice tạo đơn với địa chỉ address-b-01
    Then API từ chối theo chính sách quyền
    And không có đơn mới dùng địa chỉ của Bob

  Scenario: Thiếu phiên không thay thế kết quả validation
    Given request không có phiên hợp lệ
    When request gửi body tạo đơn đúng schema
    Then API từ chối xác thực
    And kết quả được gắn nhãn auth negative test
```

## 10. Đánh giá response đúng bối cảnh, không chỉ dựa vào mã HTTP

Mã status là tín hiệu đầu tiên, không phải toàn bộ oracle. Nhiều API trả `200` cho login page, SPA shell hoặc một JSON báo lỗi nghiệp vụ; một số API trả `202 Accepted` cho tác vụ bất đồng bộ chưa hoàn thành.

| Status/hiện tượng | Diễn giải có thể | Điều cần kiểm tra |
|---|---|---|
| `200/201` | Request có thể đã được xử lý thành công | Body/schema, người sở hữu, dữ liệu/side effect |
| `202` | Job bất đồng bộ đã nhận | Theo dõi ID job và kết quả cuối, không tự coi tác vụ thành công |
| `302 /login` | Chưa đăng nhập hoặc hết phiên | Kiểm tra cookie/header và preflight danh tính |
| `400/422` | Validation/schema sai | Body có đúng mẫu; field nào bị từ chối? |
| `401` | Chưa xác thực theo hợp đồng | Token hết hạn, auth flow không hoạt động? |
| `403` | Không được phép hoặc bị CSRF/WAF từ chối | Phân biệt tầng bảo vệ, role và tiền điều kiện |
| `404` | Route/tài nguyên không tồn tại hoặc được che quyền | Kiểm tra route inventory và dữ liệu fixture |
| `409` | Xung đột trạng thái nghiệp vụ | Có tạo đúng trạng thái trước khi gọi? |
| `415` | Media type không được hỗ trợ | `Content-Type` có khớp contract? |
| `429` | Rate limit hoặc quota | Giảm tải, dừng theo policy; không thử vượt giới hạn |
| `5xx` | Lỗi server hoặc hạ tầng | Xác minh reproducibility, môi trường, không tự coi là lỗ hổng khai thác |

**Một ca negative test đúng mong đợi có thể có status `4xx`.** Nhưng nếu tất cả ca positive đều `4xx`, kết quả DAST về logic sâu thường thiếu căn cứ. Hãy báo `BLOCKED/INCOMPLETE` khi scanner không có request hợp lệ dẫn tới phần cần kiểm tra.

## 11. Cấu hình ZAP để nhận đầu vào và ngữ cảnh đúng

**OWASP ZAP** hỗ trợ discovery và kiểm tra HTTP trên ứng dụng đã chạy. Tùy phiên bản và add-on, có thể sử dụng **Context/User, authentication, session management, Traditional/AJAX Spider, OpenAPI import, Automation Framework và scripts**. Việc chọn một URL không đủ bảo đảm mọi request sau đó có đầu vào hợp lệ.

### 11.1. Quy trình chuẩn bị ZAP ở mức khái niệm

1. **Scope:** xác định origin, path, method, role và endpoint bị loại trừ; không để scanner tự đi theo redirect ra ngoài vùng được phép.
2. **Seed/API inventory:** lấy OpenAPI hoặc collection được phê duyệt, thêm URL/endpoint mà spider không thể khám phá từ HTML.
3. **Context/User:** cấu hình đúng cơ chế đăng nhập, cookie/token, CSRF nếu có; chạy preflight danh tính như `GET /api/me`.
4. **Valid request samples:** lưu các request JSON/form/multipart hợp lệ cho từng workflow bằng test harness hoặc cơ chế request generation được hỗ trợ.
5. **State preparation:** seed fixture, tạo cart/order/address và lưu ID mới của từng run.
6. **Discovery:** chạy spider đúng context; với SPA hoặc hành động UI, dùng browser-based workflow khi phù hợp.
7. **Bảo mật:** chỉ chạy active scan khi đã được phê duyệt về phạm vi, tải và side effect; không quét payment, xóa dữ liệu hoặc gửi thông báo thật.
8. **Verification:** kiểm tra scanner có dùng đúng input/session và đã tới nhánh nghiệp vụ chưa, trước khi tin vào cảnh báo hoặc “0 findings”.

**Import OpenAPI giúp biết cấu trúc endpoint, không tự tạo ra mọi quan hệ dữ liệu hợp lệ.** Một `shippingAddressId` không thể được chọn đúng bằng schema string chung nếu không có fixture hoặc cơ chế truy xuất bản ghi tương ứng.

### 11.2. Dữ liệu đầu vào cho form trong ZAP

Một số scanner có cơ chế tạo giá trị cho form fields, tự gửi form hoặc dùng script tùy cấu hình. **Không giả định các giá trị tự điền mặc định là hợp lệ cho nghiệp vụ**. Nếu cần, xây một luồng test/browser automation cung cấp giá trị đã được kiểm chứng và chuyển request đã hợp lệ vào phạm vi ZAP hoặc đưa các giá trị đó cho test harness có kiểm soát.

Đặc biệt với CSRF token, giá trị chỉ hợp lệ với một phiên hoặc một lần submit; **không lưu cố định trong file rules**. Với multipart, trường file phải dùng fixture thực của môi trường thử, không phải một chuỗi mô phỏng path.

### 11.3. Ví dụ ZAP Baseline có giới hạn

Lệnh minh họa trên staging được phép:

```bash
docker run --rm \
  -v "$PWD:/zap/wrk/:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-baseline.py \
  -t https://staging.example.test \
  -m 2 \
  -r zap-baseline.html \
  -J zap-baseline.json
```

ZAP Baseline thường sử dụng spider trong khoảng thời gian cấu hình và **passive scan**, nhưng request discovery vẫn có thể gây tác dụng phụ nếu ứng dụng có GET sai thiết kế. Lệnh này **không thiết lập đăng nhập, không import tự động fixture/API schema và không chứng minh workflow tạo đơn hoạt động**. Chỉ chạy nguyên ví dụ khi toàn bộ seed và link được theo đã được xác minh an toàn; với ứng dụng thực phải dùng context/exclude và quy trình phù hợp phiên bản ZAP.

Trong CI nên **pin phiên bản image hoặc digest** đã được phê duyệt để có kết quả có thể tái hiện, và xem ý nghĩa exit code cùng option theo phiên bản công cụ. Không mặc định có report nghĩa là scan đã đủ coverage.

### 11.4. Khi nào cần automation hoặc script chuyên biệt?

| Tình huống | Vì sao scan chung dễ bị chặn? | Cách bổ sung |
|---|---|---|
| Login qua OAuth/OIDC | Nhiều redirect, token scope/expiry | Browser/test harness xác thực được phép, context đúng user |
| CSRF token đổi mỗi form | Replay request cũ bị từ chối | Lấy token mới trước submit trong cùng phiên |
| ID được sinh trong bước trước | Static input tham chiếu bản ghi không tồn tại | Capture ID từ response rồi dùng ở request kế tiếp |
| Schema có `oneOf`/quan hệ trường | Dữ liệu sinh ngẫu nhiên sai điều kiện | Fixture theo từng biến thể hợp lệ |
| Cursor phân trang | Cursor tự tạo không hợp lệ | Lấy cursor từ response trước theo hợp đồng |
| File upload | Cần binary part và metadata đúng | File giả hợp lệ, giới hạn kích cỡ và content type |
| Async job | `202` chưa phải kết quả cuối | Poll trong giới hạn hoặc chờ trạng thái đã định |
| Multi-tenant | Cùng ID/path nhưng phạm vi khác | Client/user/tenant riêng và negative authorization test |

Automation không phải quyền truy cập bổ sung: script chỉ được tương tác với endpoint, account và môi trường **đã được phê duyệt**, không tắt các cơ chế xác thực/CSRF hoặc tự ý tạo request gây tác động thực.

## 12. Tự động kiểm tra positive control trước khi bắt đầu DAST

Một chương trình kiểm thử API có thể thực hiện preflight và **dừng sớm khi điều kiện nền không đạt**, nhờ đó tránh tạo hàng nghìn cảnh báo nhiễu hoặc báo cáo xanh giả.

```python
# Pseudocode cho test harness; api_client và fixtures do dự án cung cấp.
def verify_scan_preconditions(api_client, fixtures):
    identity = api_client.get("/api/me")
    if identity.status_code != 200:
        raise RuntimeError("BLOCKED: authentication/session invalid")

    actor = identity.json()
    if actor["userId"] != "alice-blue":
        raise RuntimeError("BLOCKED: wrong account")
    if actor["tenantId"] != "tenant-blue":
        raise RuntimeError("BLOCKED: wrong tenant")

    payload = fixtures.valid_order_payload_for("alice-blue")
    result = api_client.post("/api/orders", json=payload)
    if result.status_code != 201:
        raise RuntimeError("BLOCKED: valid order was not accepted")

    data = result.json()
    order_id = data.get("id")
    if not order_id:
        raise RuntimeError("BLOCKED: missing dynamic order ID")

    details = api_client.get("/api/orders/" + order_id)
    if details.status_code != 200:
        raise RuntimeError("BLOCKED: created order not accessible to owner")
    if details.json().get("ownerId") != "alice-blue":
        raise RuntimeError("BLOCKED: order ownership mismatch")

    return order_id
```

Đây là **pseudocode**, không được chạy trực tiếp vì `api_client` và `fixtures` chưa định nghĩa. Một thực hiện đúng còn cần `try/finally` hoặc cơ chế reset môi trường, kiểm soát retry cho tác vụ có side effect, và secret management. Không được lặp lại request `POST /api/orders` vô hạn khi lỗi mạng: server có thể đã tạo đơn dù client chưa nhận response.

### 12.1. Idempotency và retry

Với API tạo tài nguyên, khi có timeout, **retry có thể tạo bản ghi trùng** nếu backend không có cơ chế idempotency. Nếu hợp đồng hỗ trợ `Idempotency-Key`, dùng khóa độc lập cho một thao tác test rồi giữ nguyên khóa trong retry **theo đúng hướng dẫn backend**. Đừng tự thêm header và giả định backend sẽ hỗ trợ.

Lưu run ID và ID bản ghi vào **artifact đã làm sạch** để cleanup và đối chiếu. Khi không xác định được request trước đã thành công hay chưa, chuyển sang `NEEDS_REVIEW/BLOCKED` và kiểm tra trạng thái, thay vì tự gửi lại liên tục.

## 13. Thiết kế đầu vào cho kiểm thử bảo mật có mục tiêu

Khi baseline request hợp lệ, có thể thiết kế những biến thể **được phép và có kiểm soát**, mỗi biến thể nhắm một loại sai sót. Việc đổi dữ liệu nhằm kiểm chứng input validation/authorization không nhất thiết đòi hỏi gửi payload tấn công mạnh; bài học này ưu tiên **xác minh đường đi và bằng chứng**.

| Mục tiêu | Giữ hợp lệ | Thay đổi có kiểm soát | Kết luận cần tránh |
|---|---|---|---|
| Validation kiểu | Auth, sản phẩm, địa chỉ, trạng thái kho | `quantity` thành chuỗi | `400` nghĩa injection được ngăn trên mọi route |
| Validation giới hạn | Hợp đồng, role và data | `quantity` = 0 hoặc vượt ngưỡng | Một lỗi UI tự chứng minh backend an toàn |
| BOLA/IDOR | JSON, phiên Alice, sản phẩm hợp lệ | Dùng `address-b-01` hoặc `order-b` | `403` do CSRF là chứng minh kiểm tra chủ sở hữu |
| Multi-tenant | Body đúng schema, token blue hợp lệ | ID tài nguyên thuộc tenant red | Không lộ một field nghĩa không có side effect |
| XSS/HTML output | Form hợp lệ, phiên và workflow đúng | Chuỗi thử vô hại theo policy | Không thấy phản hồi nghĩa mọi output đã escape đúng |
| SQL query handling | Schema và điều kiện route hợp lệ | Giá trị tìm kiếm bất thường đã được phê duyệt | `500` tự chứng minh SQL Injection |
| Session | Body valid và tài nguyên test | Bỏ/thu hồi token thử | Từ chối thiếu auth chứng minh authorization đúng |
| CSRF | Phiên valid, form và các hidden fields khác đúng | CSRF token thiếu/sai | `403` do CSRF nghĩa role access bị chặn |

**SAST bổ sung điều gì?** Semgrep/CodeQL có thể chỉ ra một query động hoặc điểm render HTML tiềm ẩn; DAST cần tạo dữ liệu **đi qua được các kiểm tra trước sink đó**. Nếu validator từ chối request ở lớp trên, test chưa thực sự đánh giá sink và phải ghi thiếu coverage hoặc thiết kế lại input hợp lệ trong phạm vi được phép.

## 14. Đo độ bao phủ input, không chỉ đếm URL

Một endpoint có thể đã được spider phát hiện nhưng không có **request body hợp lệ** nào tới business handler. Vì vậy báo cáo nên phân biệt:

- **Discovered:** tìm thấy URL/method hoặc route pattern.
- **Schema-valid attempted:** đã gửi một request đúng contract ở mức cấu trúc.
- **Authorized/state-valid reached:** actor và trạng thái hợp lệ, request đi đến chức năng mong đợi.
- **Security scenarios executed:** đã chạy các biến thể được chọn với oracle rõ ràng.
- **Findings triaged:** đã xác minh cảnh báo hoặc ghi khoảng trống/bằng chứng chưa đủ.

| Chỉ số | Mẫu số phù hợp | Chú ý |
|---|---|---|
| **Route discovery coverage** | Route/method trong inventory được phê duyệt | Không nói gì về body/role hợp lệ |
| **Valid-input coverage** | Route có input bắt buộc cần positive control | Cần status + body + side effect phù hợp |
| **Role/tenant coverage** | Cặp route–role–tenant bắt buộc | Cùng route nhưng actor khác không thể gộp tùy tiện |
| **Workflow coverage** | Các chuỗi trạng thái nghiệp vụ đã liệt kê | Không chỉ test từng endpoint độc lập |
| **Negative test coverage** | Ca sai kiểu, quyền, state, CSRF đã định | Ca bị lỗi môi trường không được tính đã test |

Ví dụ inventory có 10 endpoint cần body; 7 endpoint đã gửi được positive request đúng hợp đồng, 2 chỉ trả `4xx` do thiếu fixture, 1 chưa có session. **Valid-input coverage hiện đạt 7/10**, còn ba endpoint phải được ghi **chưa bao phủ**. Không thể tính 10/10 chỉ vì cả 10 URL từng xuất hiện trong log scanner.

## 15. Phân biệt false positive, false negative và lỗi cấu hình kiểm thử

| Tình huống | Nguyên nhân có thể | Bằng chứng cần thu |
|---|---|---|
| Scanner báo “có lỗi” vì `400` trên mọi request | Generator gửi body sai schema | Request mẫu, OpenAPI version, response validation |
| ZAP không có finding ở endpoint mới | Endpoint chưa được import hoặc scanner thiếu session/input | Inventory, route, request đã gửi, preflight |
| API trả `403` với request có body hợp lệ | Thiếu CSRF, hết token, role không đúng hoặc WAF | Xác định lớp từ chối, thông tin account/tenant |
| Test BOLA nhận `404` | Có thể che tài nguyên đúng, hoặc đơn không tồn tại | Fixture ownership, ID tồn tại, hợp đồng response |
| Test tạo đơn nhận `409` | Tồn kho/workflow chưa ở trạng thái mong đợi | Trạng thái fixture trước và sau |
| Test báo thành công nhưng không có đơn | Client chỉ nhìn `200` của trang hoặc proxy | Kiểm tra response schema và database |
| Cùng test chạy lần đầu PASS, lần sau FAIL | Dữ liệu bị tiêu thụ, token hết hạn hoặc test không idempotent | Run ID, thứ tự test và cleanup |
| SAST nêu sink nhưng DAST không chạm tới | Guard/schema/workflow chặn trước sink | Path condition, source–sink, request hợp lệ đang thiếu |

### 15.1. Cách triage một cảnh báo có căn cứ

1. Ghi rule/query ID, file/URL, commit/build, actor/tenant, môi trường và cấu hình scanner.
2. Xác nhận **request nền hợp lệ đã được chấp nhận** trong cùng workflow.
3. Kiểm tra response, trạng thái database, audit/log và thời điểm quyền/validation được thực thi.
4. Nếu test không đến được sink do body/CSRF/auth thiếu, gắn `BLOCKED/INCOMPLETE`, không kết luận false positive.
5. Nếu cảnh báo là false positive, ghi **vì sao điều kiện công cụ giả định không đúng**, ví dụ input đã được bind tham số tại sink, kèm bằng chứng code và test.
6. Nếu lỗi thật, sửa nguyên nhân gốc, thêm regression test và chạy lại với phiên bản/fixture đã ghi.

**Không tắt rule bảo mật vì một request mẫu trả `400`.** Kết luận chỉ hợp lệ trong điều kiện test thực sự đi tới chức năng/đường dữ liệu cần xác minh.

## 16. Kết hợp Semgrep và CodeQL với dữ liệu đầu vào DAST

Một route Java/Spring có thể trông như sau:

```java
@PostMapping("/api/orders")
ResponseEntity<OrderDto> create(
        @Valid @RequestBody CreateOrderRequest request,
        Principal principal) {
    return ResponseEntity.status(201).body(
        orderService.createOrder(principal, request)
    );
}
```

**Semgrep** có thể dùng rule/pattern để rà soát endpoint, nguồn input hoặc API sink đáng chú ý. **CodeQL** có thể cung cấp quan hệ call/data flow theo model ngôn ngữ/framework thích hợp. Nhưng câu lệnh `@Valid` không chứng minh mọi trường hợp an toàn; nó chỉ cho biết một cơ chế validation có thể được dùng. Người phân tích cần biết:

- `CreateOrderRequest` yêu cầu trường gì và validation được thực thi ở lớp nào?
- `orderService` kiểm tra sản phẩm, địa chỉ, tenant và quantity như thế nào?
- Dữ liệu có đi tới SQL/JPQL, template hoặc side effect nào?
- Có nhánh chỉ xảy ra khi coupon hợp lệ, stock đủ hoặc user có role cụ thể?
- DAST có fixture để đi qua nhánh đó chưa?

Một cách đối chiếu:

```text
Semgrep/CodeQL: route và sink nghi ngờ
   → OpenAPI / DTO / domain rules: valid input shape
   → Synthetic fixture + authenticated preflight
   → Positive request được chấp nhận
   → Negative/security variations có kiểm soát
   → DAST/API test + code review
   → Triage, fix, regression, CI gate
```

SAST và DAST **không cùng đo một loại coverage**. Mã chứa route chưa chắc được deploy, còn API được proxy/third-party cung cấp có thể nằm ngoài repository đang quét. Phải đối chiếu **bản build, cấu hình, OpenAPI và route inventory** trước khi tuyên bố một nhánh đã được kiểm thử.

## 17. CI/CD: tự động hóa dữ liệu hợp lệ mà không biến scan thành rủi ro

Một pipeline có thể tách **seed → positive preflight → DAST/security tests → cleanup → evidence**:

```mermaid
flowchart TD
    A["PR / commit"] --> B["SAST Semgrep/CodeQL + unit tests"]
    B --> C["Deploy staging cô lập"]
    C --> D["Seed users/products/addresses/orders tổng hợp"]
    D --> E["Auth + schema + state preflight"]
    E --> F{"Có positive request hợp lệ?"}
    F -- "Không" --> X["BLOCKED: sửa fixture/schema/auth"]
    F -- "Có" --> G["ZAP discovery + API workflows có phạm vi"]
    G --> H["Security negative tests theo rủi ro"]
    H --> I["Kiểm tra response và side effects"]
    I --> J["Cleanup/reset synthetic fixtures"]
    J --> K{"Coverage và gate đạt?"}
    K -- "Không" --> L["FAIL/NEEDS_REVIEW/BLOCKED có owner"]
    K -- "Có" --> M["Báo cáo đã redact + quyết định phát hành"]
```

### 17.1. Ma trận job và điều kiện nghiệm thu

| Job | Kiểm tra | Kết quả cần lưu |
|---|---|---|
| `fixtures-seed` | Tài khoản, tenant, sản phẩm và địa chỉ tồn tại đúng quan hệ | Fixture version, seed/run ID, không lưu credential |
| `auth-preflight` | `/api/me` trả đúng user/tenant và token còn hạn | Actor label, status, kết luận PASS/BLOCKED |
| `positive-contract` | Form/API có request hợp lệ và side effect đúng | Method, route, status, schema, bản ghi test |
| `dast-discovery` | ZAP Spider/import API trên scope được phép | URLs, method, missing routes, session status |
| `security-verification` | Negative tests validation/authz/CSRF và scan có mục tiêu | Kịch bản, oracle, response đã redact |
| `cleanup` | Tài nguyên synthetic được reset/xóa đúng | Test run ID, trạng thái sau cleanup |
| `release-gate` | Tổng hợp findings và khoảng trống coverage | `PASS/FAIL/NEEDS_REVIEW/BLOCKED`, owner, ngoại lệ có hạn |

Đừng coi tạo thành công file report là PASS. Nếu không đăng nhập được, thiếu fixture, không đọc được OpenAPI hoặc workflow bị `400/409` liên tục, **bài kiểm tra tương ứng chưa đạt điều kiện tiền đề**, phải ghi `BLOCKED` hoặc `INCOMPLETE` theo chính sách.

### 17.2. Quản trị dữ liệu và quyền scanner

- Chỉ chạy trên **môi trường staging/test được phê duyệt**, không tự bật active scan vào production.
- Chỉ dùng **dữ liệu tổng hợp** và account test có quyền tối thiểu; không gửi email/SMS thanh toán thật.
- Credential lấy từ **secret store của môi trường thử**, không hard-code trong YAML/Markdown/log.
- Cấu hình allowlist host/path/method, exclude logout và endpoint gây tác dụng phụ ngoài phạm vi.
- Giới hạn concurrency/rate/time, dừng khi có `429`, nhiều `5xx` hoặc dấu hiệu mất session theo chính sách.
- Pin version tool, image và rule/query pack; lưu commit SHA, OpenAPI/fixture version, scope và thời điểm run.
- Che token, cookie, ID nhạy cảm, request/response chứa dữ liệu cá nhân trước khi chia sẻ artifact.
- Nếu job thất bại giữa chừng, phải có cách **kiểm kê và làm sạch** những bản ghi synthetic đã tạo.

## 18. Bài thực hành: chẩn đoán vì sao DAST không tới handler

Một nhóm chạy ZAP với `POST /api/orders` trên staging, nhưng nhận:

```text
Run A:
  actor = alice-blue
  Content-Type = text/plain
  body = {"productId":"product-demo-01","quantity":2,"shippingAddressId":"address-a-01"}
  result = 415 Unsupported Media Type

Run B:
  actor = alice-blue
  Content-Type = application/json
  body = {"productId":"unknown","quantity":"2","shippingAddressId":"address-a-01"}
  result = 422 Unprocessable Content

Run C:
  actor = alice-blue
  Content-Type = application/json
  body = {"productId":"product-demo-01","quantity":2,"shippingAddressId":"address-b-01"}
  result = 403 Forbidden

Run D:
  actor = alice-blue
  Content-Type = application/json
  body = {"productId":"product-demo-01","quantity":2,"shippingAddressId":"address-a-01"}
  result = 201 Created; orderId = synthetic-order-123
```

### 18.1. Nhiệm vụ

1. Phân biệt **nguyên nhân tầng HTTP, schema và quyền** của từng run.
2. Run nào chứng minh request đi được qua positive flow theo hợp đồng minh họa? Cần xác nhận thêm điều gì ngoài `201`?
3. Nếu mục tiêu SAST là một truy vấn SQL trong `orderService.createOrder`, run nào phù hợp nhất làm baseline để đánh giá nhánh đó?
4. Nêu vì sao run C có thể là kết quả phân quyền đúng, nhưng **không đủ** xác minh phần tạo đơn của Alice an toàn trước injection.
5. Thiết kế một negative test `quantity=0` và một cross-tenant test dùng tài khoản Carol trong môi trường có fixture phù hợp.
6. Mô tả cách bắt `orderId` từ Run D, thực hiện request đọc/hủy được phép, rồi reset môi trường.
7. Xây tiêu chí `PASS/FAIL/BLOCKED` để CI không báo quét thành công khi chỉ có Run A/B.

### 18.2. Hướng giải

- **A:** `415` do media type sai. Sửa `Content-Type` trước khi đánh giá business logic.
- **B:** body sai kiểu và ID sản phẩm không tồn tại; `422` có thể phản ánh validation, nhưng không chứng minh sink bảo mật đã được thực thi.
- **C:** request đúng cấu trúc nhưng địa chỉ thuộc Bob; nếu đã xác minh identity, fixture và lớp từ chối, đây là ca negative authorization hợp lệ.
- **D:** là **ứng viên positive control**. Cần kiểm tra `orderId` tồn tại, `ownerId`/tenant đúng, số lượng/địa chỉ khớp, không có side effect ngoài dự kiến. Khi đó mới dùng làm nền cho các biến thể security tests có kiểm soát.
- **CI:** nếu chưa tạo được request positive nào, kết quả nên là `BLOCKED` cho ca kiểm thử đòi hỏi đến business handler. Một ca negative bị từ chối đúng hợp đồng có thể PASS riêng, nhưng không thay thế positive coverage.

## 19. Checklist trước khi chấp nhận dữ liệu đầu vào của DAST

- [ ] Có endpoint inventory và hợp đồng method, path, media type, schema và expected responses.
- [ ] Có **positive request** thành công cho mỗi workflow cần kiểm tra, hoặc có lý do rõ ràng về phần chưa bao phủ.
- [ ] Dữ liệu **hoàn toàn tổng hợp**, bao gồm người dùng, địa chỉ, sản phẩm, đơn hàng và token test.
- [ ] ID tham chiếu tồn tại, đúng owner/tenant và ở trạng thái nghiệp vụ phù hợp.
- [ ] Field có type/format/enum/range/length đúng; trường conditional và mảng có giá trị phù hợp.
- [ ] HTTP headers, content type, form encoding/multipart và timezone đúng hợp đồng.
- [ ] Session còn hạn, `/api/me` xác nhận đúng actor/tenant; không lẫn token giữa job.
- [ ] CSRF token và hidden fields được lấy từ đúng form, đúng phiên và đúng thời điểm.
- [ ] Với workflow nhiều bước, các dynamic IDs/cursor được lấy từ response của run hiện hành.
- [ ] Request có side effect được kiểm soát bằng fixture, budget và cơ chế reset/idempotency theo contract.
- [ ] ZAP Spider/API discovery được chạy trong scope và không tự giả định dữ liệu sinh ngẫu nhiên là hợp lệ.
- [ ] OpenAPI import đã được bổ sung tiền điều kiện quyền và nghiệp vụ bằng test harness.
- [ ] Mỗi security negative case thay đổi có mục đích và có oracle ngoài HTTP status.
- [ ] `400/401/403/409/415/422` được phân loại đúng tầng từ chối; không kết luận bảo mật từ status đơn lẻ.
- [ ] Các route khó vào được đã gắn `BLOCKED/INCOMPLETE` và có owner xử lý.
- [ ] SAST Semgrep/CodeQL được dùng để kiểm tra đường source–sink/guard có thể chưa được DAST chạm tới.
- [ ] CI lưu commit, công cụ, fixture, OpenAPI, scope, actor và kết quả đã redact.
- [ ] Test kết thúc có kiểm tra cleanup, side effect, regression và tình trạng dữ liệu synthetic.

## 20. Tổng kết

**Thiết lập dữ liệu đầu vào hợp lệ cho biểu mẫu và API** là điều kiện nền của DAST đáng tin cậy. Một scanner gửi đúng URL nhưng sai schema, hết phiên, thiếu CSRF token hoặc thiếu bản ghi liên quan sẽ không kiểm tra được nhánh nghiệp vụ mà nó muốn đánh giá. Cần thiết kế dữ liệu theo **cú pháp, kiểu, quan hệ, quyền và trạng thái**, tạo fixture tổng hợp có thể reset, và chứng minh **positive flow** trước khi thực hiện các biến thể bảo mật.

Trong **DEVSECOPS_SAST_DAST**, kết hợp **OpenAPI/HTML form, ZAP, kiểm thử API** với **Semgrep/CodeQL** để biết cả bề mặt runtime và đường mã đáng điều tra. Đưa dữ liệu hợp lệ, xác minh session, workflow và negative tests vào CI/CD, lưu bằng chứng có phạm vi, xử lý cảnh báo sai đúng nguyên nhân, và **không coi một lượt quét chỉ nhận `4xx` hoặc `0 findings` là bằng chứng ứng dụng an toàn**.
