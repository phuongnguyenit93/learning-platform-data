# Kiểm tra unknown field theo hợp đồng API

JSON object thường có nhiều thuộc tính, nhưng một API chỉ nên nhận những thuộc tính mà hợp đồng của endpoint cho phép. Khi client gửi một field chưa được định nghĩa, server cần có chính sách rõ ràng: từ chối, bỏ qua có kiểm soát hay chấp nhận trong một vùng mở rộng được thiết kế riêng. Để parser hoặc ORM tự quyết định cách xử lý có thể dẫn tới lỗi tương thích, mass assignment, ghi đè thuộc tính nhạy cảm hoặc khác biệt diễn giải giữa các tầng.

Kiểm tra unknown field là một phần của input validation. Nó xác định hình dạng object được phép trước khi ứng dụng ánh xạ dữ liệu vào model, thực hiện nghiệp vụ hoặc lưu trữ. Chính sách phải nhất quán với phiên bản API và loại thông điệp. Request thay đổi trạng thái thường cần hợp đồng chặt; consumer đọc event hoặc response có thể cần khả năng tương thích tiến nếu hợp đồng cho phép bỏ qua field mở rộng.

Bài học này thuộc phạm vi bảo vệ dữ liệu không tin cậy ở JSON context. Mục tiêu là kiểm tra thuộc tính theo schema, giữ dữ liệu ngoài hợp đồng khỏi logic nhạy cảm và xử lý thay đổi API mà không tạo ra hành vi mơ hồ.

## Kết quả cần đạt

Sau bài học, người phát triển có thể:

- Giải thích unknown field là gì và vì sao cần kiểm tra ở runtime.
- Chọn chính sách reject, ignore hoặc extension namespace theo loại API và phiên bản.
- Kiểm tra field ở mọi object lồng nhau, không chỉ object gốc.
- Ngăn mass assignment và các vấn đề từ object merge không an toàn.
- Thiết kế schema JSON với quy tắc thuộc tính bổ sung rõ ràng.
- Xử lý field mới trong quá trình nâng cấp client, server và message consumer.
- Tránh khác biệt parser như duplicate key, key có kiểu hoặc biểu diễn Unicode bất thường.
- Trả lỗi và ghi log an toàn mà không phản chiếu giá trị không tin cậy.
- Kiểm thử unknown field trong request, response, event và nested object.

## 1. Unknown field là gì?

Một field được xem là unknown khi tên thuộc tính đó không nằm trong hợp đồng dữ liệu của schema hoặc phiên bản API đang xử lý.

Ví dụ, endpoint cập nhật hồ sơ chỉ công bố các field displayName và locale:

~~~json
{
  "displayName": "An",
  "locale": "vi-VN",
  "isAdmin": true
}
~~~

Trong ví dụ này, isAdmin là unknown field nếu hợp đồng không định nghĩa nó. Server không được tự động coi field đó là một thuộc tính hợp lệ chỉ vì JSON parser có thể đọc nó.

Cần phân biệt:

- **Known field:** thuộc tính được định nghĩa trong schema và được phép xuất hiện ở vị trí hiện tại.
- **Unknown field:** thuộc tính không được schema của object đó công bố.
- **Known but forbidden field:** thuộc tính có tồn tại trong model nội bộ nhưng không được caller hoặc endpoint hiện tại gửi lên, ví dụ role, tenantId hoặc createdAt.
- **Extension field:** thuộc tính nằm trong một vùng mở rộng được hợp đồng cho phép rõ ràng, có namespace và quy tắc riêng.

Một field có trong database hoặc class nội bộ không có nghĩa nó được phép trong API request. Hợp đồng API là allowlist cho từng thao tác, không phải bản sao toàn bộ model lưu trữ.

### 1.1 Unknown field khác field có giá trị không hợp lệ

Nếu schema định nghĩa quantity là số nguyên nhưng client gửi quantity là chuỗi, đó là known field với kiểu dữ liệu sai. Nếu client gửi qtyTotal mà schema chỉ định nghĩa quantity, đó là unknown field.

Hai trường hợp có thể trả mã lỗi khác nhau và giúp client sửa đúng vấn đề:

| Trường hợp | Ví dụ | Kiểm tra |
|---|---|---|
| Unknown field | isAdmin không có trong schema | Kiểm tra tập tên thuộc tính |
| Sai kiểu | quantity là chuỗi thay vì số | Kiểm tra kiểu runtime |
| Sai miền giá trị | quantity = -5 | Kiểm tra constraint |
| Field bị cấm trong thao tác | role có trong model nhưng không được phép cập nhật | Allowlist theo endpoint/quyền |
| Field thiếu | Không có displayName bắt buộc | Kiểm tra required |

Không gộp mọi lỗi thành một bước ép kiểu hoặc tự xóa field. Hãy xác định nguyên nhân theo hợp đồng.

## 2. Vì sao cần kiểm tra unknown field

### 2.1 Ngăn mass assignment

Mass assignment xảy ra khi ứng dụng đưa trực tiếp object từ request vào model hoặc ORM. Nếu model có các thuộc tính nhạy cảm, client có thể gửi thêm field mà endpoint không dự định cho phép thay đổi.

Ví dụ không an toàn:

~~~ts
// Không an toàn: body có thể chứa thuộc tính ngoài ý muốn.
await userRepository.update(userId, request.body);
~~~

Nếu model có role, isActive, tenantId, passwordHash hoặc approvalState, một thao tác tưởng chỉ cập nhật hồ sơ có thể vô tình thay đổi các thuộc tính đó.

Cách an toàn là kiểm tra schema và ánh xạ từng field được phép:

~~~ts
const input = parseUpdateProfile(request.body);

await userRepository.update(userId, {
  displayName: input.displayName,
  locale: input.locale
});
~~~

Không chuyển toàn bộ request object vào ORM, entity, cấu hình hoặc đối tượng quyền. Việc loại bỏ unknown field là một lớp bảo vệ; ánh xạ rõ từng field vẫn cần thiết.

### 2.2 Tránh ghi đè thuộc tính điều khiển bảo mật

Một số field phải do server quyết định:

- role và permission.
- tenantId hoặc organizationId hiện hành.
- ownerId và accountId.
- trạng thái phê duyệt.
- cờ verified, locked hoặc suspended.
- createdAt, updatedAt và audit metadata.
- các trường nội bộ dùng cho phân luồng hoặc chính sách.

Nếu endpoint không cho phép caller cập nhật một field, hãy loại nó khỏi schema request. Không chỉ dựa vào giao diện client để ẩn field. Client có thể tự tạo JSON request với bất kỳ thuộc tính nào.

### 2.3 Giảm khác biệt giữa các tầng

Một API gateway, validator, service và ORM có thể xử lý field lạ khác nhau. Ví dụ:

- Gateway giữ lại mọi thuộc tính.
- Validator bỏ qua thuộc tính không biết.
- Service merge object vào model.
- ORM lưu một số field hoặc xử lý nested relation.

Khi các tầng không có cùng hợp đồng, dữ liệu có thể bị bỏ qua ở nơi này nhưng lại có tác dụng ở nơi khác. Kiểm tra rõ ràng tại boundary và ánh xạ sang DTO nội bộ giúp giảm rủi ro này.

### 2.4 Ngăn lạm dụng parser và dữ liệu thừa

Client có thể gửi hàng nghìn field, tên field rất dài hoặc cấu trúc lồng sâu. Nếu server xử lý, log hoặc trả lại toàn bộ nội dung, request có thể tiêu tốn tài nguyên và tạo log noise.

Giới hạn số field, độ dài tên field, kích thước request, độ sâu object và số phần tử array. Unknown field không nên được sao chép nguyên vẹn vào response hoặc log.

## 3. Chọn chính sách: reject, ignore hay extension

Không có một chính sách duy nhất cho mọi loại JSON. Hợp đồng cần nói rõ server xử lý field lạ như thế nào.

| Chính sách | Hành vi | Phù hợp khi | Rủi ro cần quản lý |
|---|---|---|---|
| Reject | Từ chối object có field không biết | Command, request ghi dữ liệu, cấu hình bảo mật | Client cũ có thể không tương thích khi server thêm field vào request contract |
| Ignore | Bỏ qua field không biết | Consumer đọc response/event có yêu cầu tương thích tiến | Client có thể bỏ qua field quan trọng nếu hợp đồng thay đổi sai cách |
| Extension namespace | Chỉ cho phép field mở rộng trong một vùng đã định nghĩa | Plugin, vendor metadata hoặc tính năng mở rộng | Cần giới hạn namespace, kích thước, kiểu và quyền sử dụng |

### 3.1 Reject unknown field

Reject phù hợp khi client gửi một lệnh hoặc yêu cầu thay đổi trạng thái. Nó giúp phát hiện:

- Typo trong tên field.
- Client dùng sai phiên bản API.
- Field bị cấm được gửi lên.
- Payload bị thay đổi ngoài hợp đồng.
- Lỗi mapping giữa client và server.

Ví dụ, API chuyển tiền chỉ nhận sourceAccountId, destinationAccountId, amountMinor và currency. Nếu request có thêm approvedBy hoặc bypassLimit, server nên từ chối thay vì bỏ qua âm thầm.

Reject cũng giúp lỗi tích hợp được phát hiện sớm. Client nhận mã unknown_field và có thể sửa request thay vì nghĩ thao tác đã thành công trong khi server bỏ qua một phần dữ liệu.

### 3.2 Ignore unknown field

Ignore có thể phù hợp với consumer đọc response hoặc event khi hợp đồng tuyên bố rõ các field mới là optional và consumer cũ được phép bỏ qua.

Ví dụ, một response profile có thể bổ sung avatarColor. Client cũ không cần dùng field mới để hiển thị các field còn lại. Trong trường hợp đó, bỏ qua field chưa biết giúp client cũ tiếp tục hoạt động.

Nhưng ignore không an toàn nếu field mới có ý nghĩa bắt buộc để quyết định hành động. Ví dụ, nếu server thêm requireStepUpAuth mà client cũ bỏ qua, client có thể tiếp tục quy trình mà không thực hiện bước xác minh mới. Với thay đổi ảnh hưởng bảo mật, cần versioning, capability negotiation hoặc fail closed theo hợp đồng.

Không dùng ignore như một cách tránh thiết kế schema. Chỉ bỏ qua khi consumer có thể tiếp tục đúng và an toàn mà không cần biết field mới.

### 3.3 Extension namespace

Nếu API cần cho phép metadata mở rộng, dành riêng một field chứa extension:

~~~json
{
  "displayName": "An",
  "extensions": {
    "vendor.example/color": "blue",
    "vendor.example/source": "import"
  }
}
~~~

Hợp đồng có thể cho phép keys bên trong extensions thay đổi, nhưng vẫn phải quy định:

- Namespace được chấp nhận.
- Kiểu dữ liệu và kích thước tối đa.
- Số lượng extension tối đa.
- Có cho phép nested object hay không.
- Extension nào được phép ảnh hưởng tới nghiệp vụ.
- Extension có được lưu, trả lại hoặc chuyển tiếp không.
- Cách xử lý key trùng và versioning.

Không cho extension tùy ý điều khiển quyền, tenant, giá trị giao dịch hoặc trạng thái bảo mật. Nếu extension chỉ là metadata, hãy giữ nó tách biệt khỏi model nghiệp vụ và không merge vào object điều khiển ứng dụng.

## 4. Chính sách phụ thuộc loại thông điệp

Phân biệt producer gửi request với consumer đọc response hoặc event.

| Loại dữ liệu | Chính sách thường phù hợp | Lý do |
|---|---|---|
| Command ghi dữ liệu | Reject unknown field | Tránh thao tác ngoài hợp đồng và mass assignment |
| Request thay đổi quyền/trạng thái | Reject và allowlist field nghiêm ngặt | Field lạ có thể nhắm tới thuộc tính nhạy cảm |
| Cấu hình triển khai | Reject hoặc schema version rõ ràng | Không để typo tạo cấu hình tưởng đã áp dụng |
| Response API cho client | Có thể ignore field optional chưa biết | Hỗ trợ server bổ sung field mà client cũ không dùng |
| Event queue | Ignore field optional theo schema version; cách ly event type không biết | Hỗ trợ producer/consumer triển khai lệch phiên bản |
| Plugin extension | Chỉ chấp nhận vùng extension đã định nghĩa | Cho phép mở rộng có kiểm soát |

Chính sách phải được ghi trong hợp đồng API. Không suy luận rằng mọi request đều phải reject hoặc mọi response đều được ignore.

### 4.1 Producer và consumer có thể có chính sách khác nhau

Một server tạo response có thể thêm field mới mà không làm hỏng client cũ nếu client được thiết kế để bỏ qua field không biết. Nhưng nếu client gửi một field mới tới server cũ, server strict có thể từ chối request.

Điều đó không nhất thiết là lỗi. Hãy thiết kế thứ tự triển khai và tương thích:

1. Phát hành server có thể nhận field mới nhưng chưa yêu cầu client gửi.
2. Triển khai server tới các node được hỗ trợ.
3. Chờ rollout hoàn tất hoặc xác nhận mọi node có thể nhận field.
4. Triển khai client gửi field mới.
5. Chỉ yêu cầu field mới sau khi các client được hỗ trợ đã nâng cấp hoặc đã version hóa endpoint.

Nếu không thể triển khai theo thứ tự, dùng API version mới hoặc capability negotiation.

Không dựa vào việc “thêm field là luôn backward-compatible”. Tính tương thích phụ thuộc hướng dữ liệu, chính sách unknown field và ý nghĩa của field mới.

## 5. Kiểm tra unknown field ở mọi cấp JSON

Một object gốc có thể hợp lệ nhưng object lồng bên trong vẫn chứa field ngoài hợp đồng.

Ví dụ:

~~~json
{
  "profile": {
    "displayName": "An",
    "locale": "vi-VN",
    "permissions": {
      "admin": true
    }
  }
}
~~~

Nếu schema chỉ định nghĩa profile.displayName và profile.locale, cả permissions ở profile và admin trong object con đều phải được xem xét. Không chỉ kiểm tra keys ở root.

Quy tắc:

- Mỗi object trong schema có chính sách unknown field riêng.
- Kiểm tra nested object đệ quy theo schema.
- Với array chứa object, kiểm tra từng phần tử theo item schema.
- Với map/dictionary có key động, định nghĩa pattern, kiểu value, giới hạn key và kích thước.
- Không cho object không biết đi qua một bước merge sâu vào model nội bộ.
- Giới hạn độ sâu và số phần tử để tránh payload gây quá tải.

Một field có thể được phép trong extensions nhưng không được phép ở root. Vị trí của field là một phần của hợp đồng.

## 6. Dùng JSON Schema để quy định thuộc tính

JSON Schema có thể mô tả object và chính sách thuộc tính bổ sung. Trong các dialect phổ biến, additionalProperties mặc định cho phép thuộc tính không được khai báo. Nếu muốn reject field lạ, cần đặt chính sách rõ ràng.

Ví dụ schema nghiêm ngặt:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "properties": {
    "displayName": {
      "type": "string",
      "minLength": 1,
      "maxLength": 80
    },
    "locale": {
      "type": "string",
      "enum": ["vi-VN", "en-US"]
    },
    "preferences": {
      "type": "object",
      "properties": {
        "emailUpdates": {
          "type": "boolean"
        }
      },
      "required": ["emailUpdates"],
      "additionalProperties": false
    }
  },
  "required": ["displayName"],
  "additionalProperties": false
}
~~~

Trong ví dụ này:

- Root chỉ nhận displayName, locale và preferences.
- preferences chỉ nhận emailUpdates.
- Field lạ ở root hoặc nested preferences đều bị từ chối.
- Kiểu dữ liệu và constraint được kiểm tra cùng với tên field.

Nếu không khai báo additionalProperties: false, validator có thể chấp nhận các thuộc tính không được liệt kê, tùy schema và cấu hình. Không giả định rằng việc liệt kê properties tự động làm object strict.

### 6.1 Cẩn thận với schema composition

Khi dùng allOf, oneOf, anyOf hoặc schema tái sử dụng, additionalProperties có thể chỉ nhìn thấy properties được khai báo trong schema cùng phạm vi. Điều này có thể khiến field được khai báo ở một nhánh khác bị coi là unknown ngoài ý muốn.

Trong JSON Schema 2020-12, unevaluatedProperties có thể hữu ích để kiểm soát thuộc tính chưa được các schema áp dụng đánh giá. Tuy nhiên, cần hiểu dialect, validator và cách composition hoạt động. Không sao chép một cấu hình strict từ ví dụ đơn giản sang schema phức tạp mà không có test.

Với OpenAPI, xác định rõ phiên bản hỗ trợ JSON Schema nào và cách generator/validator diễn giải additionalProperties. Test schema thực tế trong runtime mà API sử dụng.

### 6.2 Cho phép dictionary có key động một cách tường minh

Một số object thực sự là map với tên key động, ví dụ bản dịch theo locale hoặc metadata theo mã sản phẩm. Không thể dùng danh sách properties cố định cho mọi key, nhưng vẫn phải định nghĩa phạm vi.

Ví dụ:

~~~json
{
  "labels": {
    "vi-VN": "Hồ sơ",
    "en-US": "Profile"
  }
}
~~~

Schema có thể dùng additionalProperties với schema value, patternProperties hoặc một định nghĩa map riêng để giới hạn:

- Key theo pattern được công bố.
- Value chỉ là string.
- Độ dài key và value.
- Số lượng entry.
- Không cho key điều khiển quyền hoặc truy cập object nội bộ.

Allow dynamic keys không có nghĩa cho phép mọi cấu trúc tùy ý.

## 7. Kiểm tra bằng code ở runtime

TypeScript interface không kiểm tra dữ liệu JSON khi chạy. Dữ liệu từ mạng cần được xác thực ở runtime trước khi được sử dụng.

Ví dụ hàm kiểm tra field ở root:

~~~ts
type UpdateProfileInput = {
  displayName: string;
  locale?: "vi-VN" | "en-US";
};

const allowedKeys = new Set(["displayName", "locale"]);

function assertNoUnknownFields(
  value: Record<string, unknown>
): void {
  const unknown = Object.keys(value).filter(
    (key) => !allowedKeys.has(key)
  );

  if (unknown.length > 0) {
    throw new UnknownFieldError(unknown);
  }
}

function parseUpdateProfile(raw: unknown): UpdateProfileInput {
  if (
    raw === null ||
    typeof raw !== "object" ||
    Array.isArray(raw)
  ) {
    throw new Error("Expected an object");
  }

  const value = raw as Record<string, unknown>;
  assertNoUnknownFields(value);

  if (
    typeof value.displayName !== "string" ||
    value.displayName.trim().length === 0 ||
    value.displayName.length > 80
  ) {
    throw new Error("Invalid displayName");
  }

  if (
    value.locale !== undefined &&
    value.locale !== "vi-VN" &&
    value.locale !== "en-US"
  ) {
    throw new Error("Invalid locale");
  }

  return {
    displayName: value.displayName,
    ...(value.locale === undefined ? {} : { locale: value.locale })
  };
}
~~~

Ví dụ này minh họa một object đơn giản. Trong ứng dụng thực tế:

- Dùng schema validator đã được duy trì nếu schema phức tạp.
- Kiểm tra unknown field ở nested object và array item.
- Giới hạn kích thước request trước parse và số field sau parse.
- Không dùng toán tử in để kiểm tra field cho phép nếu cần chỉ xét own property; thuộc tính kế thừa không phải field do JSON gửi.
- Không dùng type assertion thay cho validation.
- Sau parse, tạo DTO mới chỉ chứa field được phép.

### 7.1 Kiểm tra own property

JSON object chứa các thuộc tính riêng. Khi xử lý object có thể đến từ nguồn khác ngoài JSON.parse, không dùng phép kiểm tra có thể nhìn cả prototype chain để quyết định field có được gửi hay không.

Dùng Object.hasOwn(object, key) khi cần xác nhận thuộc tính là own property. Nếu xử lý object từ parser hoặc thư viện không rõ nguồn gốc, xác định rõ prototype và cách tạo object trước khi kiểm tra.

Không dùng phép kiểm tra prototype-chain như toán tử in để xác định field client đã gửi, vì nó cũng có thể trả true cho thuộc tính kế thừa.

## 8. Tránh prototype pollution và merge object không an toàn

Một số key như __proto__, constructor và prototype cần được xử lý cẩn trọng khi object được merge hoặc gán sâu vào object JavaScript. Tác động phụ thuộc parser, cấu trúc object và thư viện merge; JSON.parse một mình không đồng nghĩa mọi payload đã gây prototype pollution. Rủi ro thường xuất hiện khi ứng dụng đưa key không tin cậy qua các thao tác gán hoặc merge có thể thay đổi prototype hay thuộc tính dùng chung.

Biện pháp:

- Reject unknown field trước khi merge.
- Không merge request object vào object cấu hình, permission hoặc model.
- Dùng DTO allowlist được tạo mới.
- Với dictionary cần key tùy ý, cân nhắc Map hoặc object không có prototype như Object.create(null).
- Dùng thư viện merge đã được cập nhật và kiểm tra cách nó xử lý các key đặc biệt.
- Có thể từ chối rõ các key nguy hiểm nếu chúng không thuộc hợp đồng.
- Kiểm thử nested object, array và đường dẫn key sâu.
- Không cho key do client gửi quyết định tên method, property hoặc function sẽ được gọi.

Ví dụ không an toàn:

~~~ts
// Không an toàn: merge sâu payload không tin cậy vào cấu hình.
deepMerge(applicationConfig, request.body);
~~~

Cách an toàn hơn là parse theo schema rồi gán từng giá trị đã được cho phép vào cấu trúc mới:

~~~ts
const input = parseThemePreferences(request.body);

const preferences = {
  theme: input.theme,
  compactMode: input.compactMode
};
~~~

Nếu ứng dụng cần một dictionary mở, hãy giữ nó ở một vùng dữ liệu riêng và không dùng trực tiếp làm object cấu hình hoặc quyền hạn.

## 9. Field nhạy cảm phải bị cấm theo endpoint

Unknown field check chỉ phát hiện tên không có trong schema. Một field có thể được biết trong toàn hệ thống nhưng không được phép ở endpoint cụ thể.

Ví dụ model User có:

- displayName.
- locale.
- role.
- tenantId.
- isVerified.
- passwordHash.

Endpoint PATCH /profile chỉ nên cho phép displayName và locale. Nếu client gửi role, field này không phải unknown đối với model tổng thể, nhưng phải bị từ chối hoặc xử lý như forbidden field theo hợp đồng endpoint.

Hãy tạo DTO riêng cho từng thao tác:

| Endpoint | Field có thể cho phép | Field không nên nhận từ client |
|---|---|---|
| Cập nhật hồ sơ | displayName, locale | role, tenantId, isVerified |
| Tạo đơn hàng | productId, quantity, shippingAddress | totalPrice, approved, ownerId |
| Cập nhật địa chỉ | street, city, postalCode | userId, verified, riskScore |
| Yêu cầu chuyển tiền | destination, amount, currency | approvedBy, feeOverride, sourceOwner |
| Gửi phản hồi | message, category | moderationStatus, internalNote |

Server tự lấy userId, tenantId, role và các trường kiểm soát từ session hoặc context đã xác thực. Không dùng giá trị do client gửi làm nguồn quyền hạn.

## 10. Duplicate JSON keys và khác biệt parser

Một JSON object có thể chứa cùng một tên field nhiều lần:

~~~json
{
  "role": "user",
  "role": "admin"
}
~~~

Nhiều JSON parser chấp nhận cú pháp này và chọn một giá trị, thường là giá trị xuất hiện sau cùng. Hành vi có thể khác giữa gateway, validator, logging pipeline và service. Một tầng có thể nhìn thấy giá trị đầu, tầng khác nhìn thấy giá trị cuối.

Đây là vấn đề parser differential. Nếu field nhạy cảm bị lặp, các tầng có thể đưa ra quyết định khác nhau.

Biện pháp:

- Dùng parser hoặc chế độ parser có thể phát hiện duplicate object member names nếu hợp đồng yêu cầu.
- Đảm bảo gateway, validator và service có cách xử lý nhất quán.
- Không validate một bản parse rồi chuyển raw body cho một parser khác với hành vi khác.
- Kiểm thử duplicate key ở root và nested object.
- Ghi nhận và từ chối payload mơ hồ nếu các tầng không thể bảo đảm cùng cách diễn giải.

JSON object member names theo đặc tả nên là duy nhất để tránh hành vi không xác định giữa implementation. Không dựa vào thứ tự key hoặc việc parser chọn giá trị đầu/cuối làm quy tắc nghiệp vụ.

### 10.1 Tên field và Unicode

Tên field trong API thường nên dùng một tập ký tự giới hạn và quy ước rõ, ví dụ camelCase ASCII. Nếu cho phép Unicode trong key, cần quy định normalization, case sensitivity và so sánh. Không để một tầng chuẩn hóa tên field còn tầng khác giữ nguyên, vì chúng có thể nhận diện các key khác nhau.

Không tự động chuyển key sang chữ thường nếu hợp đồng phân biệt hoa/thường. Một key lạ có thể giống key hợp lệ khi hiển thị nhưng khác code point. Với API machine-to-machine, quy ước ASCII cho tên thuộc tính thường đơn giản và ít mơ hồ hơn.

## 11. Versioning và tương thích API

Reject unknown field tăng tính nghiêm ngặt nhưng có thể ảnh hưởng triển khai khi API thay đổi. Cần có chiến lược versioning.

### 11.1 Khi thêm field mới vào request

Nếu server cũ reject unknown field, client mới gửi field mới tới server cũ có thể nhận lỗi. Để triển khai an toàn:

1. Thêm field vào schema server nhưng giữ optional.
2. Triển khai server tới các node được hỗ trợ.
3. Chờ rollout hoàn tất hoặc xác nhận mọi node có thể nhận field.
4. Triển khai client gửi field mới.
5. Chỉ yêu cầu field mới sau khi các client được hỗ trợ đã nâng cấp hoặc đã version hóa endpoint.

Nếu không thể triển khai theo thứ tự, dùng API version mới hoặc capability negotiation.

### 11.2 Khi thêm field mới vào response

Client nên được thiết kế để bỏ qua field optional chưa biết nếu hợp đồng cho phép. Tuy nhiên, field mới không được mang ý nghĩa bảo mật bắt buộc mà client cũ cần thực hiện.

Nếu client phải thay đổi hành vi theo field mới, cần versioning hoặc capability negotiation. Không giả định client cũ sẽ hiểu field mới.

### 11.3 Event và message queue

Với event schema versioned:

- Consumer có thể bỏ qua field optional mới nếu hợp đồng nói rõ.
- Field bắt buộc mới cần schema version mới hoặc cơ chế tương thích được công bố.
- Event type không biết nên được cách ly, dead-letter hoặc xử lý theo chính sách; không coi nó là event mặc định.
- Unknown enum trong field ảnh hưởng trạng thái hoặc quyền cần fail closed.
- Giữ event ID, schema version và producer identity để điều tra.
- Replay message sau khi consumer nâng cấp phải giữ idempotency.

Unknown field và unknown event type là hai vấn đề khác nhau. Consumer có thể chấp nhận thêm field trong event đã biết nhưng vẫn phải từ chối event type chưa hỗ trợ.

## 12. Xử lý lỗi unknown field an toàn

Một response lỗi tốt giúp client sửa payload nhưng không phản chiếu dữ liệu tùy ý.

Ví dụ:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
Cache-Control: no-store
~~~

~~~json
{
  "type": "https://api.example.test/problems/unknown-field",
  "title": "Request chứa thuộc tính không được hỗ trợ",
  "status": 400,
  "code": "unknown_field",
  "detail": "Xóa các thuộc tính không có trong hợp đồng API rồi thử lại.",
  "requestId": "req_82b1d4"
}
~~~

Tùy API, có thể trả thêm danh sách field lạ đã giới hạn và đã làm sạch. Không trả giá trị của field, raw body hoặc object đầy đủ.

Quy tắc:

- Dùng mã lỗi ổn định để client xử lý.
- Không đưa tên field cực dài hoặc ký tự điều khiển trực tiếp vào HTML response.
- Giới hạn số field lạ được báo; nếu nhiều hơn, trả thông báo tổng hợp.
- Không trả giá trị field lạ.
- Không tiết lộ tên thuộc tính nội bộ hoặc danh sách field nhạy cảm nếu điều đó giúp dò model.
- Dùng JSON serializer chuẩn.
- Gắn request ID để tra cứu log nội bộ.
- Với API công khai nhạy cảm, có thể dùng thông báo chung hơn theo chính sách.

### 12.1 Log không được trở thành nơi chứa payload

Log nội bộ có thể ghi:

- Endpoint và API version.
- Request ID hoặc correlation ID.
- Mã lỗi unknown_field.
- Số lượng field lạ.
- Tên field đã giới hạn và escape nếu cần điều tra.
- Client/integration ID đã xác thực, nếu được phép.

Không log toàn bộ request body, token, mật khẩu hoặc giá trị field lạ theo mặc định. Nếu cần lưu payload để điều tra, phải có mục đích, retention ngắn, mã hóa và quyền truy cập hạn chế.

## 13. Thứ tự xử lý request JSON

Một pipeline thực tế có thể thực hiện:

~~~mermaid
flowchart TD
    A["Raw HTTP body"] --> B["Giới hạn byte và Content-Type"]
    B --> C["Parse JSON theo chính sách duplicate key"]
    C --> D["Kiểm tra root type"]
    D --> E["Validate schema và unknown fields"]
    E --> F["Kiểm tra kiểu và miền giá trị"]
    F --> G["Ánh xạ sang DTO allowlist"]
    G --> H["Kiểm tra nghiệp vụ và quyền"]
    H --> I["Thực hiện transaction"]
    I --> J["Serialize response theo hợp đồng"]
~~~

Một số kiểm tra có thể chạy cùng giai đoạn, nhưng thứ tự phải bảo đảm:

- Không parse body vượt giới hạn.
- Không dùng dữ liệu trước khi kiểm tra schema.
- Không merge raw object vào model.
- Không thực hiện side effect trước khi kiểm tra quyền.
- Không trả raw parser exception hoặc raw field value.
- Mọi response đều được serialize theo định dạng đã công bố.

Unknown field validation là một bước trong pipeline, không phải toàn bộ bảo mật của API.

## 14. Ví dụ đầy đủ: endpoint cập nhật hồ sơ

Giả sử API PATCH /profile chỉ cho phép displayName và locale. Chính sách là reject unknown field.

~~~ts
type ProfilePatch = {
  displayName?: string;
  locale?: "vi-VN" | "en-US";
};

const allowedProfileFields = new Set([
  "displayName",
  "locale"
]);

function parseProfilePatch(raw: unknown): ProfilePatch {
  if (
    raw === null ||
    typeof raw !== "object" ||
    Array.isArray(raw)
  ) {
    throw new ValidationError("Expected an object");
  }

  const value = raw as Record<string, unknown>;
  const keys = Object.keys(value);

  if (keys.length === 0) {
    throw new ValidationError("At least one field is required");
  }

  const unknown = keys.filter(
    (key) => !allowedProfileFields.has(key)
  );

  if (unknown.length > 0) {
    throw new UnknownFieldError(unknown.slice(0, 10));
  }

  const result: ProfilePatch = {};

  if (Object.hasOwn(value, "displayName")) {
    if (
      typeof value.displayName !== "string" ||
      value.displayName.trim().length === 0 ||
      value.displayName.length > 80
    ) {
      throw new ValidationError("Invalid displayName");
    }

    result.displayName = value.displayName.trim();
  }

  if (Object.hasOwn(value, "locale")) {
    if (
      value.locale !== "vi-VN" &&
      value.locale !== "en-US"
    ) {
      throw new ValidationError("Invalid locale");
    }

    result.locale = value.locale;
  }

  return result;
}

async function updateProfile(
  authenticatedUserId: string,
  rawBody: unknown
): Promise<void> {
  const patch = parseProfilePatch(rawBody);

  // Chỉ dùng danh tính đã xác thực từ server context.
  await profileService.update(authenticatedUserId, patch);
}
~~~

Ví dụ này cho thấy:

- Unknown field bị từ chối trước khi cập nhật.
- Chỉ hai field đã công bố được ánh xạ vào DTO.
- User ID lấy từ danh tính đã xác thực, không từ body.
- Giá trị được kiểm tra runtime.
- Hàm cập nhật nhận DTO giới hạn thay vì raw request object.

Trong triển khai thực tế, cần định nghĩa riêng cách xử lý null, field bị bỏ qua, optimistic concurrency và lỗi nghiệp vụ. UnknownFieldError cũng phải được ánh xạ thành response công khai an toàn.

## 15. Các lỗi triển khai thường gặp

- **Tin rằng TypeScript interface đã validate JSON:** type bị xóa khi chạy; request vẫn có thể chứa field lạ.
- **Dùng model database làm request DTO:** vô tình công bố các field nội bộ.
- **Merge trực tiếp request body vào entity:** tạo mass assignment.
- **Chỉ kiểm tra root object:** nested object hoặc array item vẫn chứa field lạ.
- **Không khai báo additionalProperties:** validator có thể chấp nhận field không được định nghĩa.
- **Reject unknown field ở mọi nơi:** có thể phá tương thích consumer response/event mà hợp đồng cho phép mở rộng.
- **Ignore mọi field lạ:** có thể bỏ qua field mới mang ý nghĩa bảo mật hoặc nghiệp vụ bắt buộc.
- **Dùng extension bag không giới hạn:** tạo vùng chứa dữ liệu tùy ý, dễ bị lạm dụng hoặc merge nhầm.
- **Dùng phép kiểm tra prototype-chain như toán tử in:** có thể nhầm thuộc tính kế thừa với field riêng của JSON object.
- **Không xử lý duplicate key:** gateway và service có thể diễn giải payload khác nhau.
- **Trả nguyên tên và giá trị field lạ:** phản chiếu dữ liệu không tin cậy và có thể làm lộ thông tin.
- **Dựa vào UI để ngăn field nhạy cảm:** client có thể tự tạo request.
- **Không version hóa schema:** rollout client/server có thể tạo lỗi không dự kiến.
- **Coi unknown field check là kiểm tra quyền:** field đúng schema vẫn cần authorization.

## 16. Kiểm thử unknown field theo hợp đồng

Bộ test nên bao gồm:

| Nhóm | Payload cần thử | Kết quả mong đợi |
|---|---|---|
| Field hợp lệ | Chỉ chứa field đã khai báo | Chấp nhận nếu kiểu và constraint hợp lệ |
| Field lạ ở root | Thêm isAdmin | Reject hoặc ignore đúng chính sách |
| Field lạ nested | Thêm permissions.admin | Áp dụng policy tại nested schema |
| Field lạ trong array | Một item chứa key không biết | Kiểm tra từng item |
| Field sai kiểu | quantity là chuỗi | Lỗi type, không phải unknown field |
| Field bị cấm | role có trong model nhưng không có trong DTO | Reject hoặc forbidden theo hợp đồng |
| Extension hợp lệ | Key trong namespace extensions | Chấp nhận nếu schema extension hợp lệ |
| Extension sai | Namespace ngoài allowlist hoặc value quá lớn | Reject |
| Duplicate key | Lặp role hoặc amount | Reject theo parser policy |
| Key đặc biệt | __proto__, constructor, prototype | Không làm thay đổi prototype hoặc cấu hình |
| Tên key bất thường | Rất dài, Unicode hoặc control character | Giới hạn và xử lý an toàn |
| Quá nhiều field | Object có hàng nghìn key | Từ chối theo giới hạn tài nguyên |
| Version cũ/mới | Client cũ và server mới | Hành vi theo compatibility contract |
| Event type mới | Consumer nhận loại event chưa hỗ trợ | Cách ly hoặc dead-letter theo policy |

Ngoài unit test cho validator, cần integration test qua API gateway, parser, service và database. Xác nhận không có side effect khi request bị từ chối. Test cả request đồng thời, nested object, schema composition và client/server rollout.

Có thể dùng property-based testing để sinh key ngẫu nhiên, nested object và tên field đặc biệt. Mục tiêu là bảo đảm parser luôn thực thi đúng chính sách đã định, không crash và không làm lộ payload.

## 17. Checklist trước khi phát hành

- [ ] Mỗi endpoint có schema request riêng, không dùng trực tiếp database entity.
- [ ] Hợp đồng quy định reject, ignore hoặc extension namespace.
- [ ] Field nhạy cảm không xuất hiện trong DTO nếu caller không được phép thay đổi.
- [ ] Unknown field được kiểm tra ở root, nested object và array item.
- [ ] JSON Schema khai báo additionalProperties hoặc chính sách map rõ ràng.
- [ ] Schema composition được kiểm thử với đúng dialect và validator runtime.
- [ ] Dictionary động có pattern, kiểu value và giới hạn kích thước.
- [ ] Không merge raw request object vào model, config hoặc permission object.
- [ ] Mapping sang DTO chỉ chọn field được phép.
- [ ] Kiểm tra own property đúng cách; không nhầm prototype property với field gửi lên.
- [ ] Duplicate JSON keys được xử lý nhất quán giữa gateway và service.
- [ ] Unknown field name, count và request size có giới hạn.
- [ ] Error response không chứa raw value hoặc toàn bộ payload.
- [ ] Log có cấu trúc và không ghi secret hoặc dữ liệu nhạy cảm.
- [ ] API versioning và rollout client/server có kế hoạch tương thích.
- [ ] Event type và unknown enum được xử lý fail closed hoặc cách ly khi cần.
- [ ] Có test mass assignment, nested unknown field, prototype pollution, duplicate key và version compatibility.
- [ ] Request bị từ chối không tạo side effect.

## Kết luận

Kiểm tra unknown field giúp API thực thi đúng hợp đồng dữ liệu và ngăn thuộc tính ngoài dự kiến đi vào logic nhạy cảm. Hãy chọn rõ reject, ignore hoặc extension namespace theo loại thông điệp; kiểm tra ở mọi cấp object; dùng DTO allowlist và tránh merge raw JSON vào model. Với request thay đổi trạng thái, hợp đồng chặt thường giúp phát hiện typo và field bị cấm sớm. Với response hoặc event, chỉ bỏ qua field mới khi tương thích tiến được quy định rõ và không làm mất yêu cầu bảo mật. Kết hợp schema validation, versioning, parser nhất quán, lỗi an toàn và kiểm thử end-to-end để giữ hành vi API rõ ràng qua các lần thay đổi.
