# Thiết kế request tối thiểu trong API và microservices

Trong kiến trúc **API và microservices**, một request có thể đi từ ứng dụng người dùng qua API gateway, dịch vụ xác thực, dịch vụ nghiệp vụ, hàng đợi sự kiện và hệ thống của đối tác. Nếu request chứa quá nhiều dữ liệu, mọi điểm trung gian đều có nguy cơ trở thành nơi thu thập, sao chép, ghi log hoặc làm lộ thông tin không cần thiết.

**Thiết kế request tối thiểu** (*data-minimized API requests*) là xác định chính xác thông tin cần cho **một thao tác cụ thể** và chỉ yêu cầu, truyền, xử lý hoặc lưu những trường đó. Đây là ứng dụng trực tiếp của **Privacy by Design** và nguyên tắc **data minimization** trong mô-đun **SECURITY_DATA_PROTECTION_PRIVACY**, nơi bảo vệ quyền riêng tư được đặt trong toàn bộ vòng đời dữ liệu cá nhân: từ mục đích xử lý, thu thập tối thiểu, minh bạch, quản lý chia sẻ cho đến lưu giữ, xóa và thực hiện quyền của chủ thể.

Bài học tập trung vào **request từ client đến API và request giữa các microservice**. Dù chủ đề chính là đầu vào, cần xem xét cả phản hồi, log, trace, sự kiện và dữ liệu dẫn xuất vì đó là những nơi request tiếp tục lan truyền.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Chuyển một yêu cầu nghiệp vụ thành **danh sách trường dữ liệu tối thiểu** theo mục đích, bên nhận và thời điểm xử lý.
2. Nhận biết trường thu thập dư, dữ liệu có thể suy ra trên server và dữ liệu nhạy cảm không nên đi qua URL, query, header hoặc log.
3. Thiết kế contract API theo **allowlist**, dùng schema có kiểm soát và chặn trường không khai báo để tránh *mass assignment* và lộ thông tin.
4. Giảm phạm vi dữ liệu khi gọi microservice, đối tác và khi phát sự kiện không đồng bộ; áp dụng quyền truy cập theo nhiệm vụ.
5. Kiểm thử để chứng minh dữ liệu ngoài mục đích không được thu thập, truyền, lưu hoặc tiếp tục xuất hiện sau khi đã xóa.

## 2. «Tối thiểu» được xác định theo thao tác và mục đích

Một thiết kế tốt không áp dụng quy tắc máy móc «càng ít byte càng tốt». Nó tối thiểu hóa **thông tin có khả năng tiết lộ hoặc liên kết con người**, đủ để thực hiện thao tác một cách chính xác và an toàn.

Chẳng hạn, nghiệp vụ vận chuyển thường có hai bước khác nhau:

- **Ước tính phí giao hàng:** chỉ cần mức phân vùng địa lý đủ để tính giá, loại hàng/khối lượng do server xác định và lựa chọn tốc độ giao.
- **Tạo vận đơn thực tế:** mới có thể cần tên người nhận, địa chỉ giao cụ thể và phương thức liên lạc, tùy mô hình vận chuyển.

Thu thập địa chỉ đầy đủ ngay ở bước báo giá làm tăng lượng dữ liệu cá nhân mà API và nhiều dịch vụ chưa cần sử dụng.

| Câu hỏi thiết kế | Ví dụ quyết định |
|---|---|
| Thao tác này thực sự tạo ra kết quả nào? | Trả phí vận chuyển ước tính, chưa tạo vận đơn. |
| Trường dữ liệu nào ảnh hưởng trực tiếp tới kết quả? | Mã khu vực giao, tốc độ giao, trọng lượng hàng. |
| Trường nào đã có ở server và được phép dùng cho thao tác? | Giỏ hàng trong phiên của người dùng; không cần client gửi lại toàn bộ giỏ. |
| Trường nào có thể làm thô mà vẫn đủ độ chính xác? | Mã vùng thay vì địa chỉ từng nhà. |
| Trường nào chỉ cần ở bước sau? | Tên, số điện thoại, địa chỉ đầy đủ của người nhận. |
| Trường nào tạo ra rủi ro phụ? | Email, số giấy tờ, cookie, thông tin định danh trong URL và log. |
| Trường nào cần để xác thực hoặc chống lạm dụng? | Ngữ cảnh phiên và mã request có kiểm soát, được xử lý theo chính sách riêng. |

**Quan trọng:** Trường được bỏ khỏi body vẫn có thể tồn tại trong **cookie phiên, access token, địa chỉ IP, header, trace, log và dữ liệu liên kết**. Đánh giá request tối thiểu phải nhìn toàn bộ HTTP request và cả luồng hệ thống.

## 3. Ví dụ trước và sau: báo phí giao hàng

Giả sử client gửi request báo giá như sau:

```http
POST /api/shipping/quote HTTP/1.1
Content-Type: application/json
Authorization: Bearer <access-token>

{
  "customer_id": "customer_123",
  "customer_name": "Khách hàng giả lập",
  "email": "sample@example.test",
  "phone": "+84-000-000-000",
  "home_address": "Địa chỉ mô phỏng không có thật",
  "date_of_birth": "1990-01-01",
  "cart_items": [
    {"sku": "item-1", "quantity": 2, "unit_price": 100000}
  ],
  "destination_country": "VN",
  "destination_region": "HCM",
  "delivery_speed": "standard",
  "is_admin": false
}
```

Đây là **dữ liệu minh họa**, không phải thông tin khách hàng thật. Request có nhiều vấn đề:

- Tên, email, điện thoại, địa chỉ chi tiết và ngày sinh không liên quan trực tiếp đến báo giá theo vùng.
- Client gửi lại `customer_id` dù server đã xác định chủ thể từ phiên đăng nhập; điều này có thể tạo cơ hội thao tác trên dữ liệu của người khác nếu thiếu kiểm soát quyền.
- `cart_items` và `unit_price` do client cung cấp có thể sai hoặc bị sửa; server nên lấy thông tin giỏ hàng đáng tin từ nguồn nghiệp vụ.
- `is_admin` là quyết định phân quyền; tuyệt đối không nên tin giá trị này từ body.
- Mỗi trường dư có thể bị tự động serialize vào log, trace, sự kiện hoặc payload gửi đối tác.

Đầu vào được thiết kế lại:

```http
POST /api/shipping/quote HTTP/1.1
Content-Type: application/json
Authorization: Bearer <access-token>

{
  "destination": {
    "country_code": "VN",
    "region_code": "HCM"
  },
  "delivery_speed": "standard"
}
```

Server tự xác định giỏ hàng của chủ thể được xác thực, lấy trọng lượng/loại hàng từ hệ thống đáng tin cậy và tính giá theo vùng. Hệ thống không cần biết tên người nhận ở bước này. Nếu dịch vụ không tính được phí với mã vùng, bổ sung **chính xác** phần thông tin cần cho thuật toán, chẳng hạn mã bưu chính ở độ chi tiết phù hợp, sau khi đánh giá tính cần thiết.

Phản hồi cũng nên tối thiểu:

```json
{
  "currency": "VND",
  "estimated_fee": 30000,
  "delivery_speed": "standard",
  "quote_expires_at": "2026-12-01T00:00:00Z"
}
```

Không trả kèm hồ sơ người dùng, địa chỉ lưu trong tài khoản, lịch sử mua hàng hoặc dữ liệu nội bộ chỉ vì API có thể truy xuất được.

## 4. Bản đồ dữ liệu của một request trong microservices

```mermaid
flowchart TD
    A["Client: region_code + delivery_speed"] --> B["API Gateway: TLS, auth, limits"]
    B --> C["Shipping Quote API: validate allowlist"]
    C --> D["Cart Service: lấy giỏ theo context server"]
    D --> C
    C --> E["Rate Engine: chỉ trọng lượng, vùng, tốc độ"]
    E --> C
    C --> F["Client: phí và thời hạn báo giá"]
    C --> G["Log: event code, status, request_id"]
    H["Hệ thống giao hàng"] -. "Chỉ khi tạo vận đơn, có mục đích hợp lệ" .-> I["Dữ liệu người nhận cần cho giao thực tế"]
```

Mỗi mũi tên là **một ranh giới chia sẻ dữ liệu**. Ngay cả khi tất cả microservice thuộc cùng một tổ chức, việc truyền thông tin người dùng sang tất cả dịch vụ không trở thành cần thiết.

Ở mỗi điểm, cần ghi rõ:

1. **Producer:** ai sở hữu dữ liệu và gửi đi?
2. **Consumer:** ai nhận và cần trường nào để ra quyết định?
3. **Purpose:** trường đó dùng cho mục đích gì?
4. **Access:** request được phép đọc/thực hiện tác vụ nào? Quyền được xác minh ở đâu?
5. **Lifetime:** dịch vụ có lưu, cache, ghi log, phát sự kiện hoặc chuyển tiếp không?
6. **Evidence:** kiểm thử hoặc ghi nhận nào chứng minh dữ liệu dư không đi qua ranh giới?

Tối thiểu hóa không đồng nghĩa làm dịch vụ thiếu dữ liệu để phân quyền, phát hiện gian lận hoặc đáp ứng nghĩa vụ kiểm toán. Những mục đích này cần contract, vai trò và thời hạn giữ phù hợp riêng.

## 5. Bốn nguyên tắc thiết kế request cốt lõi

### 5.1. Chỉ nhận trường cần thiết cho một thao tác

Thay vì một đối tượng `User` hoặc `Order` khổng lồ dùng chung cho mọi endpoint, hãy tạo **DTO/request schema riêng** cho từng hành động:

| Endpoint | Đầu vào phù hợp | Những trường không nên nhận mặc định |
|---|---|---|
| `POST /shipping/quote` | Vùng giao và tốc độ giao. | Tên, email, địa chỉ nhà, ngày sinh, toàn bộ giỏ. |
| `POST /orders/{id}/cancel` | Lý do hủy từ danh mục nếu cần; ID đơn ở path. | Bản sao toàn bộ đơn và hồ sơ người mua. |
| `PATCH /profile/language` | Mã ngôn ngữ mới. | Toàn bộ profile, vai trò, email, lịch sử truy cập. |
| `POST /auth/password-reset/request` | Thông tin tra cứu tối thiểu mà luồng xác minh thực sự cần. | Mật khẩu cũ, nhiều định danh dự phòng không cần thiết. |
| `POST /delivery/create` | Dữ liệu người nhận tối thiểu phục vụ giao thực tế. | Ngày sinh, nghề nghiệp, sở thích, thông tin ngoài giao hàng. |

Một `PATCH` chỉ sửa một thuộc tính không nên buộc client gửi lại cả hồ sơ. Khi tái sử dụng model database làm request DTO, hệ thống dễ vô tình mở cửa cho việc ghi những trường đáng lẽ chỉ server kiểm soát.

### 5.2. Dùng dữ liệu đã tin cậy ở phía server

Một số trường không cần yêu cầu client gửi lại vì đã có trong ngữ cảnh xác thực hoặc cơ sở dữ liệu:

- `subject_id`: xác định qua phiên hoặc token đã kiểm tra; không tin `user_id` trong body để chọn chủ thể tùy ý.
- `tenant_id`: lấy từ ngữ cảnh tenancy đã kiểm tra; nếu cho phép chọn tenant, vẫn phải xác minh quyền truy cập tenant đó.
- `role`, `is_admin`, `permissions`: là quyết định bảo mật từ hệ thống phân quyền, không phải thông tin người dùng được tự đặt.
- Giá, tồn kho, quyền sở hữu tài nguyên: đọc từ nguồn nghiệp vụ đáng tin ở thời điểm thực hiện.

Việc tự lấy thông tin từ server chỉ hợp lệ khi **đúng mục đích và quyền truy cập**, không phải giấy phép tự động tra cứu thêm nhiều dữ liệu. Nếu endpoint dành cho người dùng chưa đăng nhập, có thể sử dụng một tham chiếu giỏ hàng khó đoán với cơ chế giới hạn quyền, thay vì buộc gửi hồ sơ định danh.

### 5.3. Giảm độ chi tiết khi mục đích cho phép

Nếu thuật toán chỉ cần tỉnh/thành hoặc vùng giao hàng, hãy nhận mã vùng. Nếu phân tích chỉ cần nhóm tuổi, không yêu cầu ngày sinh chính xác. Nếu chỉ cần biết điều kiện đủ tư cách, cân nhắc xử lý ở hệ thống sở hữu dữ liệu và trả kết quả hợp lệ theo mục đích.

**Không gộp quá mức khi điều đó làm sai quyết định.** Phí giao theo khu vực có thể cần mã bưu chính cụ thể; chăm sóc sức khỏe có thể cần thông tin chính xác để bảo đảm an toàn. Lựa chọn độ chi tiết phải dựa trên yêu cầu thực tế, đánh giá rủi ro và kiểm chứng tính hữu dụng.

### 5.4. Không thu thập «để dùng sau»

Câu «có thể sau này cần email/ngày sinh» chưa đủ để đưa trường vào request hiện tại. Khi xuất hiện mục đích mới, đánh giá lại căn cứ xử lý, tính cần thiết, minh bạch, lưu giữ, chia sẻ và tác động riêng tư trước khi triển khai schema mới.

## 6. Contract API tối thiểu bằng OpenAPI

Ví dụ schema cho `POST /shipping/quote`:

```yaml
openapi: 3.1.0
info:
  title: Shipping quote API
  version: "1.0.0"
paths:
  /api/shipping/quote:
    post:
      summary: Ước tính phí giao hàng theo vùng
      security:
        - bearerAuth: []
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              additionalProperties: false
              required: [destination, delivery_speed]
              properties:
                destination:
                  type: object
                  additionalProperties: false
                  required: [country_code, region_code]
                  properties:
                    country_code:
                      type: string
                      pattern: "^[A-Z]{2}$"
                    region_code:
                      type: string
                      minLength: 1
                      maxLength: 12
                      pattern: "^[A-Z0-9_-]+$"
                delivery_speed:
                  type: string
                  enum: [standard, express]
      responses:
        "200":
          description: Trả kết quả báo giá tối thiểu
        "400":
          description: Request không hợp lệ
        "401":
          description: Chưa được xác thực
        "403":
          description: Không được phép thực hiện
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
```

Một contract rõ ràng giúp:

- Buộc mỗi trường có tên, kiểu, ràng buộc và mục đích.
- **Từ chối trường ngoài danh sách** (`additionalProperties: false`) ở cả cấp cha và object lồng nhau.
- Kiểm soát các enum thay vì chấp nhận chuỗi tự do có thể bị lợi dụng ghi dữ liệu tùy ý.
- Tạo cơ sở cho tài liệu API, code review, test contract và chính sách chia sẻ dữ liệu.

**Giới hạn:** OpenAPI mô tả contract nhưng không tự khiến runtime chặn field. Phải cấu hình bộ kiểm tra thực tế tương ứng và kiểm thử cả JSON lồng nhau, mảng, trường trùng, dữ liệu null và những biến thể Content-Type mà API chấp nhận.

## 7. Kiểm tra request tại runtime và tránh mass assignment

**Mass assignment** xảy ra khi ứng dụng gán trực tiếp các thuộc tính trong request vào model nội bộ, cho phép client chỉnh những field đáng lẽ do server kiểm soát.

Ví dụ sai:

```typescript
// PHẢN VÍ DỤ: không triển khai theo cách này.
async function updateUser(req: { body: Record<string, unknown> }) {
  // Nếu body chứa role/is_admin, thuộc tính đặc quyền có thể bị ghi sai.
  return database.user.update(req.body);
}
```

Thay vào đó, parse vào kiểu request nhỏ, chặn trường ngoài danh sách, rồi ánh xạ tường minh vào thao tác cho phép. Ví dụ TypeScript thuần dưới đây minh họa một tầng kiểm tra độc lập với framework; các giá trị đều là giả lập:

```typescript
type QuoteInput = Readonly<{
  destination: Readonly<{
    country_code: string;
    region_code: string;
  }>;
  delivery_speed: "standard" | "express";
}>;

function isRecord(value: unknown): value is Record<string, unknown> {
  return (
    typeof value === "object" &&
    value !== null &&
    !Array.isArray(value)
  );
}

function rejectUnknownKeys(
  obj: Record<string, unknown>,
  allowed: readonly string[]
): void {
  for (const key of Object.keys(obj)) {
    if (!allowed.includes(key)) throw new Error("INVALID_REQUEST");
  }
}

function parseQuoteInput(raw: unknown): QuoteInput {
  if (!isRecord(raw)) throw new Error("INVALID_REQUEST");
  rejectUnknownKeys(raw, ["destination", "delivery_speed"]);

  const destination = raw.destination;
  if (!isRecord(destination)) throw new Error("INVALID_REQUEST");
  rejectUnknownKeys(destination, ["country_code", "region_code"]);

  const country = destination.country_code;
  const region = destination.region_code;
  const speed = raw.delivery_speed;

  if (typeof country !== "string" || !/^[A-Z]{2}$/.test(country)) {
    throw new Error("INVALID_REQUEST");
  }
  if (typeof region !== "string" || !/^[A-Z0-9_-]{1,12}$/.test(region)) {
    throw new Error("INVALID_REQUEST");
  }
  if (speed !== "standard" && speed !== "express") {
    throw new Error("INVALID_REQUEST");
  }

  return {
    destination: { country_code: country, region_code: region },
    delivery_speed: speed
  };
}

// Controller: authentication middleware đã kiểm tra phiên/token.
// Không nhận customer_id, tenant_id hay price từ input.
async function handleQuote(rawBody: unknown, ctx: {
  authenticatedSubjectId: string;
}) {
  const input = parseQuoteInput(rawBody);
  const cart = await trustedCartService.getActiveCartForSubject(
    ctx.authenticatedSubjectId
  );

  return trustedRateService.estimate({
    shippingZone: input.destination,
    deliverySpeed: input.delivery_speed,
    chargeableWeight: cart.chargeableWeight
  });
}
```

`trustedCartService` và `trustedRateService` là interface minh họa, cần được triển khai và phân quyền trong hệ thống thật. Ví dụ chỉ trình bày **parse allowlist và tạo đối tượng downstream mới**, không phải endpoint production hoàn chỉnh.

Ngoài schema, runtime vẫn phải có **xác thực, phân quyền theo đối tượng, giới hạn độ dài request, kiểm soát tốc độ, xử lý lỗi thống nhất, giới hạn tài nguyên và TLS**. Chặn unknown keys giảm nguy cơ dữ liệu dư được âm thầm xử lý; thông báo lỗi không nên echo nguyên body chứa thông tin nhạy cảm.

## 8. Tối thiểu ở cả URL, query, header và body

Không chỉ phần JSON body mới có thể chứa dữ liệu cá nhân:

| Vị trí | Ví dụ nguy cơ | Cách thiết kế |
|---|---|---|
| **URL path** | `/users/email@example.test/orders`; thường lọt vào access log, analytics, lịch sử. | Dùng tham chiếu phù hợp khi cần; với thao tác của chính người đang đăng nhập, cân nhắc `/me/orders` và xác định chủ thể từ context. |
| **Query string** | `?token=...`, `?phone=...`, từ khóa tìm kiếm nhạy cảm. | Không đặt mật khẩu, mã đặt lại hay bí mật trong query; đánh giá dữ liệu tìm kiếm có thể bị log hoặc chia sẻ qua hệ thống trung gian. |
| **Header** | Authorization, Cookie, session ID, trace baggage chứa thông tin nhận dạng. | Giữ secret chỉ ở header đúng chức năng; chặn ghi log và không chuyển tiếp nguyên header sang mọi service. |
| **Body** | Đối tượng profile/đơn hàng thô, các field tương lai. | DTO theo mục đích, allowlist, giới hạn độ dài, kiểm tra runtime. |
| **Multipart/file** | Tệp chứa metadata EXIF, GPS, nội dung ngoài nhu cầu. | Chỉ nhận loại tệp cần thiết, giới hạn kích thước, xử lý metadata và đánh giá nội dung theo mục đích. |
| **Telemetry/trace** | Auto instrumentation thu URL đầy đủ, query, body, token. | Chỉ ghi route template, trạng thái, thời lượng, ID ngẫu nhiên; cấu hình redaction tại nguồn và collector. |

**POST không bảo đảm riêng tư chỉ vì thông tin nằm trong body.** Body có thể được ghi log bởi middleware, reverse proxy, APM hoặc hệ thống gỡ lỗi. HTTPS bảo vệ dữ liệu khi truyền giữa các đầu cuối phù hợp nhưng không tự hạn chế người nhận, dữ liệu được ghi, chia sẻ hay lưu trong bao lâu.

Khi thao tác nhạy cảm cần gửi dữ liệu qua body, thiết kế bảo vệ phải xem xét **toàn bộ đường đi** tới các dịch vụ và đối tác.

## 9. Nguyên tắc tối thiểu trong xác thực và phân quyền API

Access token, session và security context cũng có thể chứa dữ liệu cá nhân. Trong microservices, một sai lầm phổ biến là phát JWT chứa toàn bộ profile rồi chuyển tiếp token đó qua mọi service.

### 9.1. Giới hạn claim và audience

Chỉ đưa vào token các claim cần thiết để **xác minh quyền trong phạm vi dự kiến**, ví dụ:

- `sub`: mã chủ thể cần cho kiểm tra quyền, không mặc định là email hoặc số giấy tờ.
- `aud`: đúng dịch vụ hoặc nhóm dịch vụ được phép nhận token.
- `scope`: các quyền cần cho thao tác hiện tại, thay vì quyền rộng.
- `exp`: thời điểm hết hạn có kiểm soát.
- `iss`: bên phát hành đáng tin, dùng để kiểm tra nguồn.
- `tenant`: chỉ nếu thật sự cần và phải được xác minh.

Không thêm tùy tiện địa chỉ, số điện thoại, ngày sinh hoặc hồ sơ hành vi vào token. JWT ký số bảo đảm tính toàn vẹn nếu được kiểm tra đúng; **nội dung JWT thông thường không tự được mã hóa** và có thể bị các bên nhận token đọc.

### 9.2. Không chuyển tiếp đặc quyền không cần thiết

Một số API gateway/microservice cho phép truyền nguyên token của người dùng tới mọi downstream. Nếu dịch vụ nhận không cần tất cả scope/claim, cân nhắc token trao đổi (token exchange), token theo audience, service identity hoặc ngữ cảnh rút gọn được xác thực phù hợp với mô hình ủy quyền.

Nếu downstream thật sự phải truy cập dữ liệu cho một người, cần bảo vệ **quyền theo đối tượng**: mã định danh tối thiểu không tự cho phép đọc mọi hồ sơ tương ứng. Tránh tin `user_id`/ `tenant_id` do client tự truyền nếu chưa xác thực và kiểm tra quyền tương ứng.

## 10. Dữ liệu qua service boundary: chỉ gửi thứ bên nhận cần

Ví dụ một service tính phí giao hàng không cần biết `customerName`, `email` hay `phone`. Thông điệp giữa dịch vụ nên chỉ gồm:

```json
{
  "shipping_zone": {
    "country_code": "VN",
    "region_code": "HCM"
  },
  "delivery_speed": "standard",
  "chargeable_weight_grams": 1500
}
```

Tương tự, service gửi thông báo có thể cần địa chỉ liên hệ, nhưng service phân tích hiệu năng không nên nhận dữ liệu liên hệ chỉ để tính thời gian gửi.

### 10.1. Tránh mô hình «cứ truyền cả object»

Kiểu tích hợp sau dễ phát tán PII:

```text
Order Service --> Payment Service: full Order + full Customer
Order Service --> Analytics: full Order + full Customer
Order Service --> Notification: full Order + full Customer
```

Thiết kế theo nhu cầu từng bên:

```text
Payment: số tiền, tiền tệ, tham chiếu giao dịch, dữ liệu bắt buộc theo phương thức
Analytics: loại sự kiện và số liệu ít định danh, tổng hợp khi đủ dùng
Notification: kênh liên hệ cần thiết + nội dung thông báo tối thiểu
Shipping: thông tin giao nhận cần thiết khi thực sự tạo vận đơn
```

Không có **một payload chung tối thiểu cho mọi dịch vụ**. Mức tối thiểu là theo mục đích và quyền của từng consumer. Với đối tác bên ngoài, cần rà soát trường bắt buộc trong hợp đồng/API của họ; không tự mở rộng chia sẻ các trường tùy chọn chỉ vì đối tác hỗ trợ.

### 10.2. Chú ý sự kiện bất đồng bộ và bản sao

Sự kiện như `order.created` có thể được nhiều consumer giữ lại lâu, đưa vào data lake hoặc dùng để tạo dữ liệu dẫn xuất. Vì vậy:

- Event theo chủ đề nên chứa dữ liệu vừa đủ, không mặc định công bố trọn object nguồn.
- Không đặt email, địa chỉ, số điện thoại trong sự kiện rộng khi chỉ cần một tham chiếu có kiểm soát.
- Quy định bên nào được subscribe và xử lý, mục đích nào, thời hạn lưu, khả năng xóa hoặc giảm nhận dạng.
- Nếu consumer cần thông tin thêm, thiết kế truy vấn có phân quyền và logging phù hợp; không biến tham chiếu thành cổng truy xuất không giới hạn.
- Kiểm tra dead-letter queue, retry store, event replay, snapshot, cache, analytics và backup, vì chúng cũng giữ dữ liệu.

Một ID ngẫu nhiên duy nhất có thể giảm lộ định danh trực tiếp nhưng **vẫn cho phép liên kết hành vi** khi được dùng ổn định qua nhiều sự kiện. Nó không mặc nhiên là dữ liệu đã ẩn danh.

## 11. Quản lý dữ liệu theo toàn bộ vòng đời

Mục tiêu «request tối thiểu» sẽ thất bại nếu dữ liệu đã loại bỏ từ API vẫn bị lưu từ nguồn khác trong cùng luồng.

| Giai đoạn | Câu hỏi kiểm soát | Cách kiểm tra |
|---|---|---|
| **Thiết kế** | Mục đích của từng trường là gì? Có thể dùng dữ liệu ít chi tiết hơn? | Ma trận trường – mục đích – bên nhận – thời hạn. |
| **Thu thập** | Client có gửi trường dư, request mới có từ chối không? | Validation, contract test, kiểm tra SDK/telemetry. |
| **Xử lý** | Service có tự lấy thêm profile/metadata ngoài mục đích? | Dataflow review, tracing không chứa payload nhạy cảm. |
| **Chia sẻ** | Downstream và đối tác chỉ nhận thông tin cần cho tác vụ? | Kiểm kê payload và người nhận, contract riêng từng service. |
| **Lưu giữ** | Log, cache, queue, event, database, bản sao có TTL phù hợp? | Retention matrix, job cleanup, kiểm thử xóa. |
| **Minh bạch/quyền chủ thể** | Có thể giải thích các trường thu thập và xử lý yêu cầu hợp lệ? | Thông báo riêng tư, hồ sơ xử lý, quy trình quyền chủ thể. |
| **Đánh giá lại** | Khi thêm trường, SDK, mục đích hoặc đối tác có review không? | Checklist thay đổi, đánh giá rủi ro/DPIA khi thích hợp. |

Pháp luật có thể yêu cầu lưu một số dữ liệu nhất định để thực hiện giao dịch, phòng gian lận hoặc chứng minh tuân thủ. Khi đó, ghi nhận rõ căn cứ và thời hạn; vẫn có thể giới hạn **dịch vụ nào được nhận dữ liệu** và **mức chi tiết ở từng thời điểm**.

### 11.1. Lưu giữ và xóa

Xóa field khỏi request mới không xóa dữ liệu đã có trong log, trace, cache, event queue, backup hoặc dữ liệu dẫn xuất. Khi thu hẹp schema, cần đánh giá:

1. Dữ liệu cũ đang nằm ở những kho nào?
2. Có căn cứ giữ lại hay phải áp dụng xóa/giảm nhận dạng theo chính sách và yêu cầu áp dụng?
3. Có bản sao được lưu ở đối tác/nhà cung cấp không?
4. Có thể xác định và xử lý yêu cầu của chủ thể dữ liệu không?
5. Các consumer cũ có còn yêu cầu field đã bỏ không; có cần migration contract và sunset hợp lý không?

Khả năng xóa chọn lọc ở backup và event store có thể hạn chế; cần thiết kế vòng đời và chính sách xử lý từ trước, tránh hứa xóa tuyệt đối ngay lập tức trong mọi trường hợp.

## 12. Logging, monitoring và phản hồi lỗi cũng phải tối thiểu

Một lỗi có thể khiến middleware ghi nguyên request body hoặc header `Authorization`. Một thông báo xác thực có thể trả về quá nhiều dữ liệu giúp đối thủ xác định tài khoản tồn tại. Việc thiết kế request tối thiểu cần gắn với kiểm soát đầu ra của hệ thống vận hành.

**Ví dụ log nên tránh:**

```text
POST /api/shipping/quote failed; body=<entire request>;
Authorization=Bearer <secret>; Cookie=<session>
```

**Ví dụ log theo mục đích vận hành:**

```json
{
  "event": "shipping.quote_rejected",
  "reason_code": "INVALID_REQUEST",
  "status": 400,
  "service": "shipping-api",
  "route": "/api/shipping/quote",
  "request_id": "random-test-correlation-id"
}
```

Lưu ý kỹ thuật:

- Không log body, token, cookie, query string và thông điệp lỗi có thể chứa dữ liệu riêng tư.
- Dùng `route template` thay vì URL đầy đủ trong log và trace.
- Kiểm soát nhãn metric và thuộc tính span; tránh email, ID người dùng hoặc token là nhãn.
- Sinh hoặc xác minh request/correlation ID từ nguồn đáng tin, giới hạn độ dài; không cho client dùng chuỗi tùy ý chứa PII làm key xuyên hệ thống.
- Trả lỗi có mã chuẩn hóa; không echo đầu vào thô trong error response hoặc ticket.
- Giám sát thay đổi schema, xuất log và truy cập dữ liệu bất thường.

Tối thiểu hóa dữ liệu trong log không làm mất yêu cầu audit bảo mật. Với hành động cần truy vết chủ thể, có thể có **luồng audit riêng** với định danh được bảo vệ và quyền truy cập, thời hạn lưu phù hợp.

## 13. Kiểm thử request tối thiểu

### 13.1. Test theo contract

Với request báo giá, xây dựng bộ kiểm tra:

| Kịch bản | Kết quả mong đợi |
|---|---|
| Chỉ gửi `destination` và `delivery_speed` hợp lệ | Request được kiểm tra đúng và chuyển cho nghiệp vụ. |
| Gửi thêm `email` | Bị từ chối vì trường ngoài schema; thông báo lỗi không phản chiếu giá trị email. |
| Gửi thêm `is_admin: true` | Không ảnh hưởng quyền, bị từ chối; server không map trường vào model. |
| Bỏ `country_code` hoặc `region_code` | Bị từ chối vì thiếu dữ liệu tính giá. |
| `delivery_speed` chứa chuỗi dài tùy ý | Bị từ chối vì ngoài enum; không rơi vào log raw. |
| Gửi `tenant_id` của người khác | Không được tin; endpoint chỉ lấy tenant từ ngữ cảnh đã xác minh và kiểm tra quyền. |
| Client đặt `cart_items`/giá tiền tùy ý | Request bị từ chối; giá và giỏ được xác định từ nguồn server đáng tin. |
| Bật APM/proxy logging | Không phát sinh bản sao body/header nhạy cảm trong log, trace, alert. |
| Chia sẻ payload với rate engine | Chỉ thấy vùng, tốc độ, khối lượng và trường được phép. |

Test **phải kiểm tra payload thực tế giữa các service**, không chỉ object được khai báo trong code. Trong runtime, thư viện có thể tự gắn headers, context hoặc metadata.

### 13.2. Mã minh họa kiểm tra trường thừa

```typescript
const valid = {
  destination: { country_code: "VN", region_code: "HCM" },
  delivery_speed: "standard"
};
const forbidden = {
  ...valid,
  email: "synthetic@example.test",
  is_admin: true
};

// parseQuoteInput là hàm minh họa ở phần 7.
parseQuoteInput(valid); // PASS
try {
  parseQuoteInput(forbidden); // Phải thất bại
  throw new Error("Unexpectedly accepted forbidden fields");
} catch (err) {
  if (!(err instanceof Error) || err.message !== "INVALID_REQUEST") {
    throw err;
  }
}
```

Ví dụ test chỉ chứng minh parser từ chối hai field bổ sung. Kiểm thử thật cần dùng môi trường staging/dữ liệu giả lập, đồng thời kiểm tra network, request được gửi downstream, log, cache, event và phản hồi. Không đưa dữ liệu cá nhân thật vào fixture, screenshot hoặc bug report.

### 13.3. Test thay đổi contract và quyền

Ngoài trường hợp thông thường, cần thử:

- **Object lồng nhau/mảng:** không cho phép trường mới chui qua trong `metadata`, `attributes`, `items`.
- **Kiểu không hợp lệ:** `null`, boolean, số thay cho chuỗi, string rất dài, ký tự đặc biệt.
- **Trường trùng và content type:** xác định parser HTTP/JSON xử lý nhất quán; ngăn khác biệt diễn giải giữa gateway và service.
- **Đăng nhập sai/khác tenant:** quyền truy cập dữ liệu được xác minh độc lập với body, path, object ID.
- **Thay đổi phiên bản:** khi field bị bỏ, contract cũ không tiếp tục phát tán dữ liệu mà không có lộ trình thay đổi.
- **Request bị lỗi:** thông báo validation và log không phản chiếu dữ liệu nhạy cảm.
- **Giới hạn tần suất và kích thước:** tránh lợi dụng API nhỏ để dò dữ liệu hàng loạt hoặc gây quá tải.

## 14. Những lựa chọn trade-off cần giải thích

### 14.1. Truyền ID tham chiếu hay dữ liệu đầy đủ?

**Tham chiếu** giảm số trường đi qua network và tránh nhân bản một bản ghi đầy đủ, nhưng có thể là định danh cá nhân, liên kết được giữa các hệ thống hoặc bị đoán. Nên dùng mã khó đoán, giới hạn quyền tra cứu theo đối tượng và mục đích, scope và thời hạn phù hợp.

**Dữ liệu đầy đủ** có thể cần thiết cho consumer thực sự xử lý giao dịch, nhưng nên giới hạn endpoint và thời điểm; không đưa vào event rộng hoặc kênh analytics.

### 14.2. Tính ở client hay server?

Tính tại client có thể tránh gửi dữ liệu nhạy cảm nếu thuật toán phù hợp và không cần xác thực trên server. Tuy nhiên, client không phải nguồn tin cậy cho quyết định giá, quyền và trạng thái tài nguyên. Chọn vị trí tính dựa trên **tính đúng đắn, bảo mật và mức giảm dữ liệu**, thay vì mặc định mọi thông tin phải lên server.

### 14.3. Batch nhiều việc hay chia request theo bước?

Một API nhận hồ sơ đầy đủ từ đầu có thể giảm round-trip nhưng thu thập quá sớm. Chia thành các bước theo thời điểm cần thiết giúp giảm dữ liệu; tuy nhiên nếu tách quá nhỏ làm lộ thêm thông tin qua log hoặc tăng số request không cần thiết thì phải đánh giá lại tổng thể.

### 14.4. Hạn chế trường tự do có ảnh hưởng trải nghiệm?

Một `notes` tự do có thể chứa thông tin sức khỏe, địa chỉ hoặc bí mật tùy ý. Nếu có thể thay bằng danh mục lựa chọn, hãy làm vậy. Nếu nghiệp vụ thực sự cần ghi chú, định nghĩa độ dài tối đa, cảnh báo nội dung không phù hợp, kiểm soát lưu/chia sẻ, quyền truy cập và thời hạn.

## 15. Chỉ số và bằng chứng triển khai

Có thể theo dõi sự tiến bộ bằng các thước đo sau:

| Chỉ số | Ý nghĩa | Giới hạn |
|---|---|---|
| Số trường cá nhân trên mỗi loại request | Cho thấy mức độ thu thập tại entry point. | Đếm trường không phản ánh hết độ nhạy từng trường. |
| Số bên nhận một trường nhạy cảm | Cho thấy diện tích chia sẻ dữ liệu. | Cần tính cả log/queue/backup và bên thứ ba. |
| Tỷ lệ request bị chặn do trường ngoài schema | Phát hiện client cũ hoặc nhập dữ liệu ngoài mục đích. | Không khẳng định mọi nguồn thu thập đã được kiểm soát. |
| Tỷ lệ contract có purpose/owner/retention rõ | Đo chất lượng quản trị API. | Tài liệu phải phù hợp triển khai thực tế. |
| Số trường nhạy cảm xuất hiện trong log/trace mẫu | Gợi ý nơi rò rỉ cần xử lý. | Scanner có thể bỏ sót và không thay kiểm soát tại nguồn. |
| Kết quả test phân quyền và payload downstream | Chứng minh trường bị cấm không đi qua boundary. | Chỉ đúng với trường hợp và môi trường đã thử. |

Một hồ sơ phê duyệt nên lưu **schema version, mục đích, chủ dữ liệu, trường được phép, lý do cần thiết, bên nhận, TTL, kiểm thử, rủi ro còn lại và quyết định**. Nếu áp dụng đánh giá tác động quyền riêng tư, hồ sơ này là đầu vào hữu ích để đánh giá quy mô thu thập, khả năng liên kết và tác động tới chủ thể.

## 16. Các sai lầm thường gặp

| Sai lầm | Vì sao có rủi ro | Cách sửa |
|---|---|---|
| «Dùng HTTPS là đủ.» | HTTPS không ngăn dữ liệu dư đi vào service, log hoặc đối tác. | Tối thiểu theo mục đích và kiểm soát toàn bộ chuỗi. |
| «Không lưu trường dư, nhận thêm cũng không sao.» | Request có thể bị log, queue, trace hoặc gửi tiếp. | Không yêu cầu/nhận trường dư ngay từ entry point. |
| «Dùng chung database entity cho request.» | Dễ mass assignment, lộ field nội bộ và khó kiểm soát thay đổi. | DTO và schema riêng cho từng endpoint. |
| «ID ngẫu nhiên là ẩn danh.» | ID có thể liên kết hành vi hoặc tra ngược từ hệ thống khác. | Đánh giá rủi ro liên kết, scope, quyền và thời hạn. |
| «Gateway đã xác thực nên mọi service tin body.» | Xác thực không thay phân quyền theo tài nguyên và kiểm tra dữ liệu. | Xác minh context, tenant/object authorization và input tại ranh giới. |
| «Xóa field khỏi API là dữ liệu đã biến mất.» | Log, event, cache và backup vẫn có thể giữ dữ liệu. | Lập bản đồ vòng đời, retention và xóa theo quy định. |
| «Schema chỉ mô tả trong OpenAPI là đủ.» | Runtime có thể bỏ qua `additionalProperties` hoặc tự deserialize toàn object. | Enforce runtime và kiểm tra tích hợp. |
| «Chỉ cần làm ít field ở gateway.» | Các microservice vẫn có thể tự query thêm cả profile. | Áp dụng minimization cho từng boundary và nhiệm vụ. |

## 17. Tình huống áp dụng

### Tình huống A — Dịch vụ kiểm tra điều kiện khuyến mại

Một service marketing cần biết đơn hàng có đủ điều kiện áp dụng mã khuyến mại hay không. Nhóm phát triển đề xuất gửi toàn bộ thông tin cá nhân, lịch sử mua và địa chỉ của khách hàng từ Order Service.

**Cách thiết kế:** Xác định quy tắc cần thiết, ví dụ loại đơn hàng, tổng giá trị đơn và nhóm điều kiện được cho phép. Nếu điều kiện cần dữ liệu tài khoản, cân nhắc cho dịch vụ sở hữu dữ liệu trả **kết quả đủ điều kiện** hoặc tập thuộc tính nhỏ có kiểm soát; không mặc định sao chép toàn hồ sơ. Kiểm tra quyền truy cập và tính công bằng của quy tắc kinh doanh.

### Tình huống B — Mobile app tự gửi `is_admin`

Mobile client gửi `{ "language": "vi", "is_admin": true }` vào endpoint sửa ngôn ngữ. Server chỉ dùng `language` khi ghi cơ sở dữ liệu và bỏ qua `is_admin`.

**Cách thiết kế:** Request ngoài schema nên bị từ chối có kiểm soát, tránh việc field dư bị một phiên bản code khác xử lý, log hoặc chuyển tiếp. Tạo contract chỉ gồm `language`, kiểm tra kiểu/enum, log mã lỗi thay vì body và bổ sung test chống mass assignment.

### Tình huống C — Query URL có số điện thoại

Hệ thống dùng `GET /search?phone=...` để tìm hồ sơ khách hàng. Proxy và APM lưu URL đầy đủ trong 90 ngày.

**Cách thiết kế:** Đánh giá lại mục đích tìm kiếm và mức dữ liệu thật sự cần. Nếu cần tra cứu thông tin nhạy cảm, dùng endpoint/luồng được bảo vệ phù hợp, kiểm soát quyền, loại giá trị nhạy cảm khỏi URL và telemetry, giảm retention theo chính sách. Chuyển sang POST body có kiểm soát cũng **không thay thế** các bước kiểm soát log và quyền.

### Tình huống D — Tạo vận đơn

Ở bước tạo vận đơn, đối tác vận chuyển cần tên người nhận, số liên lạc và địa chỉ chi tiết; báo giá trước đó chỉ cần vùng. Nhóm muốn dùng một endpoint duy nhất nhận tất cả dữ liệu ngay lúc báo giá.

**Cách thiết kế:** Chia contract theo hai mục đích. Chỉ thu thập dữ liệu nhận hàng tại thời điểm thực sự xác nhận giao, gửi đúng trường đối tác yêu cầu, giới hạn bên nhận và thời gian lưu. Cập nhật thông báo dữ liệu và quy trình xử lý quyền chủ thể khi có các bên tham gia.

## 18. Checklist thiết kế trước khi phát hành

- [ ] Có mô tả **mục đích cụ thể** của endpoint và quyết định nghiệp vụ nó phục vụ.
- [ ] Mỗi field được đối chiếu tính cần thiết; dữ liệu có thể suy ra an toàn từ server không được client gửi lại tùy ý.
- [ ] DTO/contract theo từng thao tác; `additionalProperties: false` hoặc cơ chế tương đương được **thực thi tại runtime**, kể cả nested object.
- [ ] Các field phân quyền/tenant/role không tin dữ liệu tự khai báo từ body; kiểm tra authorization theo tài nguyên.
- [ ] Tránh dữ liệu nhạy cảm trong URL/query; bảo vệ header, body, multipart và metadata.
- [ ] Mỗi service/downstream/đối tác chỉ nhận trường cần cho mục đích, với quyền và thời hạn riêng.
- [ ] Token có audience, scope và claim tối thiểu; không đưa hồ sơ cá nhân đầy đủ vào JWT thường.
- [ ] Log, trace, alert, cache và event không tự động sao chép request chứa dữ liệu nhạy cảm.
- [ ] Có chính sách giữ/xóa dữ liệu đã phát sinh và cách thực hiện quyền chủ thể khi áp dụng.
- [ ] Có tài liệu thông báo, quản trị chia sẻ và đánh giá tác động quyền riêng tư khi cần.
- [ ] Kiểm thử trường dư, mass assignment, phân quyền, nested payload, lỗi validation và luồng downstream.
- [ ] Có người sở hữu schema, phê duyệt khi thêm trường mới hoặc thay mục đích/người nhận.

## 19. Ghi nhớ cốt lõi

**Một request tối thiểu là request chỉ mang thông tin đủ cho một hành động được phép, ở đúng thời điểm và đúng bên nhận.** Muốn đạt điều đó phải có quyết định thiết kế từ sớm: tách contract theo mục đích, không tin field đặc quyền do client gửi, chỉ truyền dữ liệu cần thiết giữa microservice, và kiểm tra mọi bản sao trong log, cache, sự kiện, backup và hệ thống của đối tác.

Khi định thêm trường vào API, hãy tự hỏi: **«Để thực hiện thao tác này, dịch vụ cần biết chính xác điều gì; có cách ít nhận dạng hơn không; ai có thể đọc thông tin đó và khi nào nó hết cần thiết?»** Câu trả lời phải thể hiện được trong schema, runtime, test và hồ sơ quản trị dữ liệu.

### Tài liệu định hướng tìm hiểu thêm

- **OWASP API Security Top 10** — các nhóm rủi ro về xác thực, phân quyền theo đối tượng/thuộc tính và tiêu thụ tài nguyên trong API.
- **OpenAPI Specification 3.1** — đặc tả contract API và cấu trúc JSON Schema cho validation.
- **OWASP Mass Assignment Cheat Sheet** — các cách tránh ánh xạ không kiểm soát giữa request và model nội bộ.
- **NIST Privacy Framework** — phương pháp quản trị rủi ro quyền riêng tư khi thiết kế và vận hành hệ thống.

Các tài liệu kỹ thuật hỗ trợ cách triển khai; yêu cầu về căn cứ xử lý, thông báo, chia sẻ, lưu giữ, xóa và quyền của chủ thể cần được đối chiếu với pháp luật áp dụng và chính sách của tổ chức.
