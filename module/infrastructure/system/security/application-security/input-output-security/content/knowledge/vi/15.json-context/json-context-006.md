# Không tin field type chỉ vì client khai báo

JSON có kiểu dữ liệu rõ ràng: string, number, boolean, null, object và array. Tuy nhiên, ứng dụng không được tin một trường type do client gửi để quyết định cách deserialize, class nào được tạo, quyền nào được cấp hoặc quy tắc validation nào được bỏ qua. Một request có thể tự khai báo rằng dữ liệu là integer, admin, trusted hoặc một kiểu object cụ thể; đó chỉ là dữ liệu do người gửi kiểm soát.

Server phải chọn schema và quy tắc xử lý dựa trên endpoint, phiên bản API và cấu hình nội bộ. Sau khi parse JSON bằng parser chuẩn, server kiểm tra kiểu thực tế của từng giá trị, cấu trúc object, miền dữ liệu và quan hệ nghiệp vụ. Trường type do client gửi chỉ có thể đóng vai trò discriminator trong một hợp đồng đã định nghĩa, không phải nguồn xác thực hoặc chỉ thị để server nạp kiểu tùy ý.

## Kết quả học tập

Sau bài này, bạn có thể:

- Phân biệt kiểu JSON thực tế với trường type hoặc Content-Type do client khai báo.
- Thiết kế schema phía server và kiểm tra kiểu mà không dựa vào coercion tùy tiện.
- Xử lý rõ ràng missing, null, empty string, number, integer và chuỗi số.
- Tránh unsafe polymorphic deserialization, type confusion, mass assignment và prototype pollution.
- Kiểm soát object lồng nhau, field trùng, field ngoài schema và kích thước JSON.
- Kiểm thử request có kiểu sai, discriminator giả mạo, số vượt miền và cấu trúc mơ hồ.

## 1. Kiểu được khai báo không chứng minh kiểu thực tế

Một API có thể nhận object như sau:

~~~json
{
  "type": "integer",
  "value": "42"
}
~~~

Trường type ở đây là một chuỗi do client gửi. JSON parser không tự biến value thành số nguyên chỉ vì type ghi integer. Giá trị thực tế vẫn là string. Nếu ứng dụng tin type và ép kiểu một cách dễ dãi, các tầng có thể hiểu dữ liệu khác nhau.

Một ví dụ khác:

~~~json
{
  "type": "AdminUser",
  "id": "u-123",
  "permissions": ["read", "write", "manage"]
}
~~~

Client có thể tự khai báo AdminUser và gửi permissions tùy ý. Điều đó không làm người gọi trở thành quản trị viên, cũng không chứng minh object đã được tạo bởi server. Danh tính, vai trò và quyền phải được lấy từ cơ chế xác thực và policy phía server.

Hãy tách ba khái niệm:

- **JSON type:** Kiểu cú pháp mà JSON parser tạo ra, như string, number, boolean, null, object hoặc array.
- **Application schema:** Hợp đồng do server định nghĩa cho endpoint, ví dụ quantity là integer dương, status thuộc enum hoặc address là object có các field cụ thể.
- **Client discriminator:** Một field như type, kind hoặc variant có thể chọn một nhánh trong tập lựa chọn đã được server công bố. Nó không được chọn class tùy ý hoặc mở rộng quyền hạn.

Client có thể gửi dữ liệu phù hợp schema hoặc không. Server luôn là bên quyết định schema nào áp dụng và request có được chấp nhận hay không.

## 2. Content-Type không xác nhận nội dung

Header Content-Type mô tả định dạng body mà client tuyên bố gửi, ví dụ application/json. Nó giúp server chọn parser, nhưng không bảo đảm body hợp lệ hoặc các giá trị có đúng kiểu nghiệp vụ.

Endpoint JSON cần:

1. Chỉ chấp nhận media type đã công bố, có xử lý rõ tham số charset.
2. Giới hạn số byte thực tế đọc, độ sâu, số phần tử và thời gian parse.
3. Dùng JSON parser chuẩn, được cập nhật và cấu hình an toàn.
4. Từ chối JSON sai cú pháp, key trùng hoặc cấu trúc vượt giới hạn theo policy.
5. Validate object sau parse bằng schema do server quản lý.

Không thử lần lượt nhiều parser cho đến khi một parser chấp nhận body. Proxy, gateway và ứng dụng phải thống nhất cách diễn giải request. Nếu endpoint chỉ nhận JSON, không âm thầm chấp nhận form hoặc định dạng khác.

Ví dụ, header có thể ghi application/json nhưng body thực tế là:

~~~text
{"quantity": "12"}
~~~

Đây là JSON hợp lệ, nhưng quantity là string. Nếu schema yêu cầu number hoặc integer, server phải từ chối hoặc áp dụng quy tắc chuyển đổi được định nghĩa rõ. Không tự coi mọi chuỗi số là số.

## 3. Kiểm tra kiểu JSON thực tế

JSON có sáu nhóm giá trị cơ bản. Schema endpoint cần quy định chính xác loại nào được chấp nhận tại từng field.

| Giá trị JSON | Kiểu thực tế | Ví dụ |
|---|---|---|
| String | Chuỗi Unicode | "hello" |
| Number | Số JSON | 12, 12.5, -3, 1e3 |
| Boolean | Boolean | true, false |
| Null | Giá trị null | null |
| Object | Tập key/value | {"name":"Lan"} |
| Array | Danh sách có thứ tự | ["a","b"] |

Các kiểu này không thể thay thế tùy ý cho nhau. Chuỗi "false" không phải boolean false; chuỗi "12" không phải number 12; null không giống field bị thiếu; object không phải array.

### Kiểm tra bằng schema, không đoán theo tên field

Giả sử endpoint nhận đơn hàng:

~~~json
{
  "quantity": 3,
  "giftWrap": false,
  "note": null
}
~~~

Schema phía server có thể quy định:

- quantity bắt buộc là integer từ 1 đến 20.
- giftWrap bắt buộc là boolean.
- note có thể là null hoặc string tối đa 500 ký tự.
- Các field ngoài hợp đồng bị từ chối.

Một validator nên kiểm tra kiểu thực tế sau parse, không chỉ xem field có tồn tại. Pseudocode:

~~~text
requireObject(payload)
rejectUnknownFields(payload, ["quantity", "giftWrap", "note"])

requireInteger(payload.quantity)
requireRange(payload.quantity, 1, 20)

requireBoolean(payload.giftWrap)

if payload.note is not null:
    requireString(payload.note)
    requireMaxLength(payload.note, 500)
~~~

Trong triển khai thực tế, dùng thư viện schema validation phù hợp với ngôn ngữ và framework. Giữ schema phía server trong mã hoặc cấu hình được kiểm soát và version hóa cùng API.

### Missing, null và empty là khác nhau

Với JSON, các trường hợp sau có ngữ nghĩa khác nhau:

~~~json
{}
~~~

~~~json
{"nickname": null}
~~~

~~~json
{"nickname": ""}
~~~

~~~json
{"nickname": "An"}
~~~

- Field bị thiếu có thể có nghĩa là không cập nhật giá trị.
- null có thể có nghĩa là xóa giá trị hoặc biểu diễn không có dữ liệu, nếu hợp đồng cho phép.
- Chuỗi rỗng là một string có độ dài bằng không.
- Chuỗi có nội dung là giá trị văn bản.

Không tự động đổi null thành chuỗi rỗng hoặc field thiếu thành giá trị mặc định nếu điều đó làm thay đổi ý nghĩa nghiệp vụ. Với PATCH, phân biệt field không gửi và field gửi null đặc biệt quan trọng.

## 4. Number không đồng nghĩa với integer

JSON chỉ có một kiểu number. JSON không định nghĩa riêng kiểu integer, decimal, float hay bigint. Schema ứng dụng phải quy định miền số và độ chính xác.

### Integer và số thập phân

Nếu quantity yêu cầu số nguyên, các giá trị như 2.5 phải bị từ chối. Một validator có thể kiểm tra rằng số là hữu hạn và không có phần thập phân theo cách biểu diễn của runtime. Nếu hợp đồng yêu cầu lexical form thập phân cụ thể, parser phải giữ được token gốc hoặc API nên truyền ID/số lớn dưới dạng chuỗi có grammar rõ ràng.

Không dùng parseInt để xác nhận một chuỗi là integer hợp lệ:

~~~javascript
parseInt("12items", 10); // Kết quả 12
~~~

Hàm trên chấp nhận một phần tiền tố. Kiểm tra toàn bộ chuỗi trước khi chuyển kiểu, hoặc yêu cầu JSON number nếu schema quy định number.

### NaN, Infinity và giá trị lớn

JSON chuẩn không cho phép NaN, Infinity hoặc -Infinity như number literal. Parser chuẩn phải từ chối chúng. Tuy nhiên, một số thư viện hoặc bước chuyển đổi có thể tạo ra các giá trị không hữu hạn sau parse; kiểm tra Number.isFinite khi xử lý dữ liệu trong JavaScript.

JavaScript Number chỉ biểu diễn chính xác mọi số nguyên đến 9007199254740991 (2^53 - 1). ID hoặc số nguyên 64-bit lớn hơn giới hạn này có thể bị làm tròn. Nếu cần giữ chính xác bigint, hãy truyền dưới dạng chuỗi thập phân và validate toàn bộ chuỗi bằng grammar cùng miền số đã công bố.

~~~json
{
  "recordId": "9223372036854775000"
}
~~~

Ở đây recordId là string theo hợp đồng API. Client phải giữ nguyên chuỗi, không parse thành Number rồi serialize lại. Backend dùng kiểu integer chính xác và kiểm tra giới hạn trước khi truy vấn hoặc lưu.

### Không coercion âm thầm

Các chuyển đổi tự động có thể tạo ra hành vi khó dự đoán:

- String "0" có thể bị coi là false trong một số quy tắc ép kiểu, nhưng vẫn là chuỗi trong JSON.
- Boolean true có thể bị chuyển thành số 1.
- null có thể bị chuyển thành 0 hoặc chuỗi "null" tùy ngôn ngữ.
- Chuỗi rỗng có thể bị chuyển thành 0 bởi một số hàm parse.
- Array hoặc object có thể được chuyển thành chuỗi ngoài dự kiến.

Nếu API cần chấp nhận nhiều dạng tương thích, hãy quy định chính xác từng dạng, chuyển đổi trong một bước có kiểm soát và kiểm tra kết quả. Không dựa vào implicit coercion của runtime.

## 5. Không để client chọn class hoặc kiểu deserialize tùy ý

Một rủi ro nghiêm trọng xuất hiện khi framework hỗ trợ polymorphic deserialization: JSON chứa metadata kiểu như type, class, @type hoặc $type và thư viện dùng nó để quyết định class sẽ khởi tạo.

Ví dụ dữ liệu:

~~~json
{
  "$type": "Some.Runtime.Type",
  "value": "..."
}
~~~

Nếu server bật cơ chế cho phép client chọn tên class tùy ý, dữ liệu có thể khiến ứng dụng tạo object không được endpoint dự kiến. Trong một số thư viện và cấu hình, quá trình khởi tạo hoặc xử lý object có thể kích hoạt hành vi nguy hiểm, truy cập tài nguyên hoặc tạo gadget chain dẫn đến thực thi mã. Mức độ rủi ro phụ thuộc serializer, runtime, classpath và cấu hình.

### Quy tắc an toàn

- Tắt unsafe polymorphic deserialization hoặc default typing mở rộng cho dữ liệu không tin cậy.
- Không nạp class theo tên do client gửi.
- Không cho phép client chọn constructor, module, package hoặc handler nội bộ.
- Dùng DTO/schema cố định cho từng endpoint.
- Nếu cần nhiều biến thể, dùng discriminator trong allowlist nhỏ do server định nghĩa.
- Ánh xạ discriminator sang handler cụ thể bằng bảng ánh xạ tĩnh; từ chối giá trị không biết.
- Không để discriminator quyết định role, tenant, owner hoặc permission.

Ví dụ mapping an toàn:

~~~javascript
const handlers = Object.freeze({
  card: handleCardPayment,
  bankTransfer: handleBankTransfer
});

if (
  typeof payload.paymentMethod !== "string" ||
  !Object.hasOwn(handlers, payload.paymentMethod)
) {
  throw new Error("Unsupported payment method");
}

const handler = handlers[payload.paymentMethod];
return handler(validatedPayment);
~~~

Server chỉ hỗ trợ hai lựa chọn được công bố. Trước khi gọi handler, vẫn phải validate schema riêng của từng biến thể, kiểm tra danh tính và quyền, rồi tạo command nội bộ từ field được phép. Không dùng object client gửi trực tiếp làm domain object hoặc entity lưu trữ.

## 6. Discriminator hợp lệ vẫn cần schema và authorization

Một API có thể định nghĩa tagged union, ví dụ payment method có hai biến thể. Field paymentMethod là discriminator hợp lệ vì server đã quy định tập giá trị và schema của từng nhánh.

~~~json
{
  "paymentMethod": "card",
  "card": {
    "lastFour": "4242",
    "token": "provider-token"
  }
}
~~~

Server cần:

1. Kiểm tra paymentMethod là string và thuộc enum đã công bố.
2. Chọn schema nhánh card do server định nghĩa.
3. Từ chối field ngoài schema và cấu trúc không phù hợp.
4. Kiểm tra token theo giao thức của nhà cung cấp; không tin field lastFour để xác thực thanh toán.
5. Xác minh actor có quyền thực hiện giao dịch và áp dụng giới hạn nghiệp vụ.
6. Tạo object nội bộ chỉ từ dữ liệu đã kiểm tra.

Nếu paymentMethod là bankTransfer nhưng request vẫn gửi object card, server phải xử lý theo hợp đồng rõ ràng: từ chối field không liên quan hoặc bỏ qua theo schema đã công bố. Không tự động thử nhiều nhánh cho tới khi một nhánh deserialize thành công.

Discriminator chọn một biến thể dữ liệu, không chọn quyền hạn. Một giá trị như admin, superuser hoặc internal không thể nâng quyền người gửi.

## 7. Field type không phải field authorization

Các field như role, permissions, ownerId, tenantId, isAdmin hoặc accountStatus thường có ảnh hưởng bảo mật. Không nhận chúng từ client rồi gán trực tiếp vào entity.

Ví dụ không an toàn:

~~~javascript
const user = await database.findUser(payload.userId);
Object.assign(user, payload);
await database.save(user);
~~~

Nếu payload chứa role hoặc isAdmin, thao tác gán toàn bộ object có thể tạo mass assignment. Client đã tự chọn field và giá trị sẽ ghi vào thuộc tính nội bộ.

Thay vào đó, dùng DTO cho phép đúng field:

~~~javascript
const input = validateProfileUpdate(payload);

const user = await database.findUserForActor(
  validatedUserId,
  authenticatedActor
);

authorize(authenticatedActor, "updateProfile", user);

user.displayName = input.displayName;
user.locale = input.locale;

await database.save(user);
~~~

Ví dụ này chỉ cập nhật các field được endpoint cho phép. Danh tính và quyền đến từ authenticatedActor đã được server xác thực. Nếu nghiệp vụ cho phép quản trị viên đổi role, đó phải là endpoint riêng với authorization rõ ràng và audit.

## 8. Field trùng, field lạ và cấu trúc mơ hồ

### Duplicate JSON keys

Một object JSON có thể chứa key lặp:

~~~json
{
  "role": "user",
  "role": "admin"
}
~~~

JSON ecosystem không thống nhất cách mọi parser xử lý key trùng; có parser giữ giá trị cuối, parser khác có thể giữ giá trị đầu hoặc hành vi riêng. Nếu gateway và backend khác nhau, chúng có thể kiểm tra một giá trị nhưng thực thi giá trị khác.

Với field ảnh hưởng tới định tuyến, authorization, kiểu dữ liệu hoặc policy, nên dùng parser có thể phát hiện và từ chối duplicate keys. Không cố giải quyết bằng cách chọn giá trị đầu/cuối sau khi parser đã loại bỏ thông tin trùng.

### Unknown fields

Schema nên quy định field lạ được từ chối hay bỏ qua. Với request ghi dữ liệu hoặc điều khiển hành vi, từ chối field ngoài hợp đồng thường giúp phát hiện client sai phiên bản và giảm mass assignment. Nếu API cần tương thích mở rộng, hãy chỉ bỏ qua field lạ theo chính sách đã công bố, nhưng tuyệt đối không tự ánh xạ chúng vào model nội bộ.

### Prototype pollution trong JavaScript

JSON object có thể chứa các key đặc biệt như __proto__, constructor hoặc prototype. JSON.parse tạo object theo quy tắc JSON, nhưng nguy cơ có thể xuất hiện ở bước merge, copy hoặc xử lý object sau đó nếu thư viện và code dùng cách không an toàn.

Không deep-merge object không tin cậy vào object cấu hình hoặc object có prototype nhạy cảm. Dùng schema allowlist, tạo object đích mới từ field cho phép, cân nhắc Map hoặc object không prototype khi phù hợp, và dùng thư viện merge được duy trì với bảo vệ prototype pollution. Từ chối key đặc biệt nếu endpoint không có lý do nghiệp vụ để nhận chúng.

## 9. Schema validation ở server

Một schema nên được định nghĩa cùng endpoint và được kiểm soát trong source/configuration nội bộ. Client có thể nhận bản mô tả schema để tạo form hoặc kiểm tra sớm, nhưng server không được lấy schema do client gửi làm căn cứ duy nhất để chấp nhận request.

Ví dụ JSON Schema minh họa:

~~~json
{
  "type": "object",
  "properties": {
    "quantity": {
      "type": "integer",
      "minimum": 1,
      "maximum": 20
    },
    "giftWrap": {
      "type": "boolean"
    },
    "note": {
      "type": ["string", "null"],
      "maxLength": 500
    }
  },
  "required": ["quantity", "giftWrap"],
  "additionalProperties": false
}
~~~

Schema cần được validator thực thi phía server. Cần kiểm tra phiên bản JSON Schema và hành vi của thư viện đang dùng, đặc biệt với format, coercion và default value. Một số validator coi format chỉ là annotation nếu không bật chế độ kiểm tra tương ứng. Một số thư viện có tùy chọn tự chuyển kiểu hoặc tự thêm default; không bật các hành vi này nếu chúng làm thay đổi hợp đồng một cách âm thầm.

### Schema phải khớp với domain model nhưng không phải entity

Request DTO là hợp đồng giao tiếp, còn domain entity là mô hình nội bộ. Hai cấu trúc có thể liên quan nhưng không nên đồng nhất. DTO chỉ chứa field client được phép gửi; domain model có thể chứa owner, trạng thái nội bộ, audit metadata và quyền mà server tự quyết định.

Luồng phù hợp:

~~~text
rawBody
  -> strict JSON parser
  -> endpoint request schema
  -> validated DTO
  -> authentication and authorization
  -> domain command built by server
  -> business rules
  -> persistence
~~~

Không deserialize thẳng request vào entity hoặc class có constructor và setter mang tác dụng phụ. Tạo command nội bộ từ field đã validate giúp kiểm soát rõ dữ liệu nào có thể thay đổi trạng thái.

## 10. Giới hạn tài nguyên và parser

Một JSON document hợp lệ vẫn có thể gây tốn tài nguyên. Kẻ gửi có thể tạo object lồng rất sâu, array cực dài, nhiều key, chuỗi khổng lồ hoặc số lượng lớn field nhỏ.

Đặt giới hạn theo endpoint:

- Byte thực tế của request body.
- Độ sâu lồng object/array.
- Số key mỗi object và tổng số node.
- Số phần tử array.
- Độ dài string và tên key.
- Thời gian parse và validate.
- Số request đồng thời và rate limit.

Không chỉ tin Content-Length; hãy giới hạn số byte thực tế đọc. Parser nên được cập nhật và cấu hình để từ chối cấu trúc vượt ngưỡng trước khi ứng dụng xử lý sâu.

Không dùng regex để parse JSON. Regex không thay thế parser có hiểu biết về string escape, nesting, number và delimiter. Sau parse, schema validator mới kiểm tra kiểu và quy tắc nghiệp vụ.

## 11. Output JSON cũng phải theo hợp đồng

Khi trả JSON, server cần serialize bằng thư viện chuẩn và tạo response DTO chứa đúng field được phép công khai. Không trả nguyên entity nội bộ chỉ vì serializer có thể chuyển nó thành JSON.

Ví dụ, response có thể chứa:

~~~json
{
  "id": "order-123",
  "status": "processing",
  "quantity": 3
}
~~~

Không tự động trả internal role, password hash, access token, secret, debug field hoặc thuộc tính chưa được công bố. JSON serialization bảo đảm cấu trúc JSON hợp lệ; nó không thay authorization hoặc kiểm soát disclosure.

Đặt Content-Type phù hợp, thường là application/json; charset=utf-8. Khi client nhận response, vẫn dùng giá trị theo ngữ cảnh: JSON.parse tạo dữ liệu, nhưng đưa string vào innerHTML vẫn có thể gây XSS. Output encoding HTML/JavaScript cần được thực hiện tại sink tương ứng.

Thông báo lỗi nên chỉ ra field hoặc quy tắc cần sửa mà không tiết lộ stack trace, câu SQL, đường dẫn nội bộ hoặc chi tiết parser. Ghi log có cấu trúc và không lưu bí mật trong payload.

## 12. Ví dụ endpoint JSON an toàn

Pseudocode dưới đây mô tả một endpoint cập nhật hồ sơ:

~~~text
requireMediaType(request, "application/json")
rawBody = readBodyWithByteLimit(request, MAX_BODY_BYTES)

payload = parseJsonStrict(
    rawBody,
    maxDepth = MAX_DEPTH,
    rejectDuplicateKeys = true
)

input = validateAgainstServerSchema(
    payload,
    allowedFields = ["displayName", "locale"],
    rejectUnknownFields = true,
    rejectTypeCoercion = true
)

actor = authenticate(request)
profileId = parseRouteProfileId(request.route.profileId)

profile = loadProfileWithinActorScope(profileId, actor)
authorize(actor, "updateProfile", profile)

command = UpdateProfile(
    displayName = input.displayName,
    locale = input.locale
)

applyBusinessRules(profile, command)
save(profile)

return serializeJson(toPublicProfileResponse(profile))
~~~

Các bước quan trọng:

- Parser và schema do server chọn; client không chọn class hoặc schema.
- Type coercion bị tắt hoặc được định nghĩa rõ.
- Chỉ field công khai trong request schema được ánh xạ vào command.
- ID route được parse và kiểm tra theo hợp đồng.
- Authorization được thực hiện trên tài nguyên thuộc phạm vi actor.
- Response được tạo từ DTO công khai và serialize bằng JSON serializer.

Pseudocode không gắn với một framework cụ thể. Trong triển khai thật, cần dùng API của parser, validator, authentication và persistence tương ứng.

## 13. Lỗi thường gặp và cách sửa

| Lỗi | Vì sao không an toàn | Cách xử lý |
|---|---|---|
| Tin field type do client gửi | Client có thể khai báo bất kỳ kiểu hoặc vai trò nào | Schema phía server xác định kiểu thực tế |
| Tin Content-Type là bằng chứng body hợp lệ | Header chỉ là khai báo định dạng | Parse nghiêm ngặt và validate sau parse |
| Dùng parseInt hoặc coercion ngầm | Có thể chấp nhận một phần chuỗi hoặc đổi ý nghĩa | Kiểm tra kiểu và toàn bộ grammar trước chuyển đổi |
| Deserialize class theo $type/@type | Client có thể chọn class hoặc hành vi không dự kiến | DTO cố định và discriminator allowlist |
| Gán toàn bộ payload vào entity | Mass assignment, sửa role hoặc owner | Map rõ field được phép sang command |
| Chấp nhận duplicate key | Proxy/parser có thể hiểu giá trị khác nhau | Strict parser từ chối key trùng |
| Tự động merge object lồng nhau | Có thể gây prototype pollution hoặc ghi đè cấu hình | Schema allowlist và merge an toàn |
| Dùng schema client gửi | Client có thể nới lỏng hoặc thay schema | Server giữ schema chuẩn trong nội bộ |
| Tin number luôn chính xác | Bigint có thể mất độ chính xác ở JavaScript | Chuỗi thập phân hoặc integer chính xác |
| Deserialize thẳng vào entity | Có thể kích hoạt setter/constructor và cập nhật field nhạy cảm | Request DTO và domain command riêng |

## 14. Checklist thiết kế và code review

- [ ] Endpoint công bố media type và schema JSON được server quản lý.
- [ ] Server kiểm tra Content-Type nhưng vẫn parse body nghiêm ngặt.
- [ ] JSON parser từ chối cú pháp sai, duplicate key và cấu trúc vượt giới hạn.
- [ ] Kiểu thực tế được kiểm tra sau parse; không tin field type hoặc type hint từ client.
- [ ] Missing, null, empty string và giá trị mặc định có ngữ nghĩa rõ ràng.
- [ ] Number, integer, decimal và bigint có miền/độ chính xác được quy định.
- [ ] Không dùng coercion hoặc parse một phần chuỗi ngoài hợp đồng.
- [ ] Polymorphic deserialization tùy ý và default typing không an toàn bị tắt.
- [ ] Discriminator chỉ chọn một nhánh trong allowlist server định nghĩa.
- [ ] Role, permission, owner và tenant do server xác định; không lấy từ field client để cấp quyền.
- [ ] Request DTO tách khỏi entity; chỉ field được phép mới được map vào domain command.
- [ ] Field lạ và key đặc biệt được xử lý theo schema; không deep-merge object không tin cậy.
- [ ] JSON Schema validator có cấu hình rõ về format, coercion và default.
- [ ] Body size, depth, key count, array length, string length và thời gian parse được giới hạn.
- [ ] Response JSON dùng DTO công khai, serializer chuẩn và không lộ secret.
- [ ] Có test cho type mismatch, discriminator giả, duplicate key, bigint, null/missing và prototype pollution.

## Kết luận

Không tin field type chỉ vì client khai báo là nguyên tắc quan trọng khi nhận JSON. Client chỉ gửi dữ liệu; server quyết định schema, kiểu thực tế, nhánh xử lý và quyền hạn. Hãy dùng parser nghiêm ngặt, schema validation phía server, từ chối coercion mơ hồ, giới hạn tài nguyên và ánh xạ DTO sang domain command bằng allowlist. Discriminator chỉ chọn một biến thể đã công bố; nó không được chọn class tùy ý hoặc cấp quyền. JSON serialization giúp tạo response hợp lệ, nhưng authorization, kiểm soát dữ liệu công khai và output encoding tại các sink vẫn phải được thực hiện riêng.
