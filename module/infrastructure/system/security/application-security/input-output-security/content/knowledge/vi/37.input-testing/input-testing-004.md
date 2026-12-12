# Test type confusion và unknown field

Kiểm thử input không chỉ xác nhận dữ liệu có đúng định dạng hay không. Ứng dụng còn phải hiểu dữ liệu theo đúng kiểu, đúng cấu trúc và đúng tập trường mà hợp đồng API cho phép. Hai nhóm lỗi thường bị bỏ sót là **type confusion** (nhầm lẫn kiểu dữ liệu) và **unknown field** (trường không được định nghĩa trong schema).

Type confusion xảy ra khi parser, validator hoặc logic nghiệp vụ diễn giải một giá trị khác với ý nghĩa mà hợp đồng yêu cầu. Ví dụ, API cần số nguyên nhưng nhận chuỗi số; cần boolean nhưng nhận chuỗi "false"; cần object nhưng nhận array; hoặc hai thành phần xử lý cùng một JSON theo hai cách khác nhau. Unknown field xuất hiện khi request chứa thuộc tính mà phiên bản schema hiện tại không khai báo. Nếu ứng dụng âm thầm chấp nhận rồi chuyển tiếp các thuộc tính này, dữ liệu có thể kích hoạt hành vi ngoài dự kiến, ghi đè thuộc tính nhạy cảm hoặc tạo ra khác biệt giữa các dịch vụ.

Trong phạm vi kiểm soát dữ liệu vào/ra, cần kiểm thử từ lúc parse request đến khi dữ liệu được đưa vào model, truy vấn, message hoặc response. Mục tiêu là bảo đảm mọi lớp xử lý thống nhất về kiểu và trường được phép, từ chối dữ liệu mơ hồ, đồng thời không phản chiếu input nguy hiểm vào log hoặc error response.

## 1. Type confusion là gì?

Type confusion là tình huống một giá trị được diễn giải theo kiểu hoặc cấu trúc không đúng với hợp đồng dữ liệu. Nó có thể xuất hiện ở nhiều lớp:

- Parser chuyển văn bản thành kiểu dữ liệu theo quy tắc riêng.
- Validator tự động ép kiểu trước khi kiểm tra.
- Framework binding chuyển request thành object và bỏ qua khác biệt giữa kiểu.
- Logic nghiệp vụ giả định kiểu đã được xác thực nhưng nhận dữ liệu chưa qua schema.
- Serializer hoặc consumer khác diễn giải lại cùng payload theo quy tắc khác.

Ví dụ, hợp đồng yêu cầu trường quantity là số nguyên dương. Các payload sau không tương đương nhau:

~~~json
{"quantity": 3}
{"quantity": "3"}
{"quantity": 3.0}
{"quantity": true}
{"quantity": null}
{"quantity": [3]}
{"quantity": {"value": 3}}
~~~

Một số thư viện có thể ép chuỗi "3" thành số 3 hoặc coi 3.0 là số nguyên; thư viện khác từ chối. Trong một số ngôn ngữ, boolean có quan hệ kế thừa hoặc biểu diễn nội bộ gần với số nguyên, dẫn đến kiểm tra kiểu lỏng chấp nhận true như 1. Không nên dựa vào hành vi ngầm định của ngôn ngữ hoặc framework để xác định hợp đồng API.

Những kiểu nhầm lẫn thường gặp:

| Nhóm | Ví dụ | Rủi ro |
|---|---|---|
| String và number | "100" thay cho 100 | Ép kiểu không nhất quán, sai phép so sánh hoặc giới hạn |
| Integer và float | 4.0 thay cho 4 | Làm tròn, tràn số hoặc mất chính xác |
| Boolean và string | "false", "0", "off" | Chuỗi không rỗng có thể bị coi là true |
| Null và missing | null thay cho không gửi trường | Ghi đè dữ liệu bằng null hoặc bỏ qua validation |
| Object và array | [] thay cho {} | Parser/framework xử lý cấu trúc khác dự kiến |
| Scalar và collection | 1 thay cho [1] | Logic chỉ xử lý một phần tử hoặc áp dụng quyền sai |
| Enum và arbitrary string | "ADMIN" hoặc giá trị chưa biết | Nhánh xử lý ngoài dự kiến, bypass mặc định |
| Discriminator và subtype | type=invoice nhưng body theo schema khác | Deserialize sai subtype hoặc gọi logic không phù hợp |
| Số lớn và số nhỏ | 9007199254740993 hoặc số âm | Mất chính xác, overflow, kiểm tra giới hạn sai |

## 2. Unknown field là gì và vì sao cần kiểm thử?

Unknown field là thuộc tính không có trong schema hoặc phiên bản hợp đồng mà endpoint đang xử lý. Ví dụ, endpoint cập nhật hồ sơ chỉ cho phép displayName và locale nhưng request gửi thêm isAdmin hoặc accountOwnerId.

~~~json
{
  "displayName": "Lan",
  "locale": "vi",
  "isAdmin": true,
  "accountOwnerId": "other-user"
}
~~~

Nếu ứng dụng bind toàn bộ request vào entity hoặc object persistence, thuộc tính ngoài hợp đồng có thể vô tình được ghi vào model. Đây là một dạng mass assignment/over-posting. Ngay cả khi unknown field không thay đổi dữ liệu trực tiếp, nó vẫn có thể gây ra:

- Khác biệt giữa gateway, API và service phía sau: lớp ngoài bỏ qua trường nhưng lớp trong lại sử dụng.
- Bypass validation: validator kiểm tra các trường đã biết trong khi deserializer hoặc mapper giữ lại thuộc tính khác.
- Ghi đè trường nhạy cảm như owner, role, tenant, status hoặc price.
- Tăng bề mặt tấn công khi phiên bản mới thêm trường mà client cũ hoặc proxy chưa hiểu.
- Che giấu lỗi tích hợp: client gửi sai tên trường nhưng server âm thầm bỏ qua, khiến thao tác không có hiệu lực.
- Tạo dữ liệu không nhất quán khi message được chuyển tiếp qua nhiều phiên bản schema.

Unknown field không phải lúc nào cũng phải bị từ chối. Một số giao thức chủ ý cho phép mở rộng tương thích và yêu cầu consumer bỏ qua trường chưa biết. Điều quan trọng là quyết định đó phải được ghi rõ theo endpoint và phiên bản schema. Trường không biết đến không được tự động trở thành một thuộc tính có hiệu lực.

## 3. Xác định hợp đồng kiểu và chính sách unknown field

Trước khi viết test, xác định schema có thẩm quyền và hành vi mong đợi. Một test không thể kết luận đúng/sai nếu không biết endpoint yêu cầu strict validation hay forward compatibility.

Với mỗi trường, hợp đồng nên ghi:

- Tên trường và vị trí: path, query, header, cookie hay body.
- Kiểu chính xác: string, integer, number, boolean, object, array hoặc enum.
- Trường bắt buộc, tùy chọn, nullable hay chỉ được phép khi có điều kiện.
- Giới hạn độ dài, miền giá trị, số phần tử và độ sâu lồng nhau.
- Quy tắc coercion: có cho phép chuyển chuỗi số thành số hay không; nếu có, chuyển ở lớp nào và theo định dạng nào.
- Quy tắc unknown field: reject, ignore hoặc preserve theo hợp đồng.
- Quy tắc trường lặp, key trùng và tên trường phân biệt hoa thường.
- Quy tắc versioning và cách xử lý discriminator hoặc subtype.
- Quyền cập nhật: trường nào do client được phép thay đổi và trường nào do server quản lý.

Có thể biểu diễn chính sách unknown field như sau:

| Chính sách | Hành vi | Dùng khi |
|---|---|---|
| Reject | Từ chối request nếu có trường không biết | API command/update, dữ liệu nhạy cảm, hợp đồng cần phát hiện client sai |
| Ignore | Bỏ qua trường không biết và tiếp tục | Giao thức yêu cầu forward compatibility và việc bỏ qua được xác định rõ |
| Preserve | Giữ trường mở rộng trong vùng extension có giới hạn | Hệ thống plugin hoặc envelope có extension point được thiết kế rõ |

Reject thường phù hợp với endpoint cập nhật trạng thái hoặc quyền. Ignore có thể phù hợp với event envelope hoặc API công khai cần tương thích phiên bản, nhưng chỉ khi trường bị bỏ qua không ảnh hưởng đến quyết định nghiệp vụ. Preserve chỉ nên áp dụng cho vùng mở rộng riêng, có giới hạn kích thước, namespace, quyền truy cập và cách serialize rõ ràng. Không preserve tùy tiện các thuộc tính cấp cao rồi trộn vào entity nghiệp vụ.

## 4. Ma trận test type confusion

Tạo test matrix từ schema thay vì chỉ thử vài chuỗi ngẫu nhiên. Với một trường có kiểu mong đợi, thử các nhóm giá trị sau:

| Kiểu mong đợi | Giá trị hợp lệ | Giá trị cần thử từ chối hoặc xử lý rõ |
|---|---|---|
| String | "hello" | 1, true, null, [], {}, chuỗi quá dài |
| Integer | 0, 1, -1 nếu miền cho phép | "1", 1.5, true, null, số vượt giới hạn |
| Number | 1, 1.25 | "1.25", NaN/Infinity nếu parser hỗ trợ, số quá lớn |
| Boolean | true, false | "false", "true", 0, 1, null, [] |
| Object | {"name":"A"} | [], "text", 1, null, object lồng sâu |
| Array | ["a","b"] | {}, "a", 1, null, array quá dài |
| Enum | Một giá trị đã khai báo | Khác chữ hoa/thường, giá trị gần đúng, giá trị mới |
| Date/time | Chuỗi đúng định dạng và timezone theo hợp đồng | Timestamp số, ngày không tồn tại, timezone thiếu hoặc không hợp lệ |

Với mỗi giá trị, kiểm tra ba kết quả:

1. **Validation:** request được chấp nhận hay từ chối đúng theo schema?
2. **Interpretation:** nếu được chấp nhận, giá trị sau parse có đúng kiểu và đúng giá trị không?
3. **Side effect:** database, queue, file hoặc thao tác nghiệp vụ có bị thay đổi ngoài dự kiến không?

Ví dụ, nếu hợp đồng chỉ chấp nhận integer JSON, chuỗi "1" phải bị từ chối. Nếu hợp đồng cho phép coercion, test phải chứng minh chỉ có dạng chuỗi được quy định mới chuyển đổi, ví dụ không nhận khoảng trắng, dấu phẩy hàng nghìn hoặc ký pháp số không được hỗ trợ. Không để các lớp khác nhau tự quyết định ép kiểu.

## 5. Test null, missing, empty và default riêng biệt

Bốn trạng thái này thường bị gộp nhầm:

~~~json
{}
{"nickname": null}
{"nickname": ""}
{"nickname": " "}
~~~

- **Missing:** trường không xuất hiện. Có thể có nghĩa là giữ nguyên giá trị cũ trong PATCH hoặc dùng default khi tạo mới.
- **Null:** trường có mặt và giá trị null. Có thể có nghĩa là xóa giá trị, nhưng chỉ khi schema cho phép nullable.
- **Empty string:** chuỗi rỗng; không tương đương null.
- **Whitespace:** chuỗi chỉ chứa khoảng trắng. Có thể được coi là rỗng sau canonicalization, nhưng quy tắc phải rõ ràng.

Kiểm thử theo từng operation. Trong PUT, hợp đồng có thể yêu cầu object đầy đủ và trường bắt buộc phải có. Trong PATCH, missing thường có nghĩa là không thay đổi, còn null có thể yêu cầu xóa trường. Nếu backend tự áp default khi trường bị thiếu hoặc null mà không phân biệt, một request cập nhật có thể xóa dữ liệu ngoài ý muốn hoặc khôi phục giá trị mặc định.

Bảng test gợi ý cho PATCH:

| Payload | Kết quả mong đợi nếu nickname nullable |
|---|---|
| {} | Không thay đổi nickname |
| {"nickname": null} | Xóa nickname |
| {"nickname": ""} | Lưu chuỗi rỗng nếu hợp đồng cho phép; nếu không thì validation error |
| {"nickname": "   "} | Theo quy tắc trim/validation đã công bố |
| {"nickname": 7} | Từ chối sai kiểu |

Test cần đọc lại trạng thái sau request để xác minh side effect, không chỉ kiểm tra response code.

## 6. Test unknown field và mass assignment

Đối với endpoint tạo hoặc cập nhật object, thử thêm trường không nằm trong schema ở nhiều cấp:

~~~json
{
  "displayName": "Lan",
  "profile": {
    "bio": "Hello",
    "isVerified": true
  },
  "isAdmin": true,
  "tenantId": "tenant-other"
}
~~~

Kiểm thử:

- Unknown field ở root object.
- Unknown field lồng trong object con.
- Trường gần giống tên hợp lệ, ví dụ displayname thay cho displayName.
- Khác chữ hoa/thường, dấu gạch dưới hoặc alias không được công bố.
- Trường nhạy cảm thường do server quản lý như role, ownerId, tenantId, verified, balance hoặc status.
- Trường unknown trong phần tử array.
- Trường unknown kết hợp với giá trị đúng kiểu của trường hợp lệ.
- Nhiều trường unknown, tên trường rất dài hoặc cấu trúc lồng sâu.
- Unknown field có giá trị object/array lớn để kiểm tra giới hạn tài nguyên.

Không chỉ quan sát response. Hãy kiểm tra dữ liệu đã lưu, event phát ra, audit log và trạng thái quyền sau request. Nếu chính sách là ignore, test phải chứng minh trường bị bỏ qua hoàn toàn và không được chuyển tiếp sang service phía sau. Nếu reject, test phải chứng minh request không tạo side effect một phần.

Ví dụ test cần xác minh thuộc tính isAdmin không thể được cập nhật qua payload public:

~~~python
def test_update_profile_rejects_server_managed_fields(client, user, db):
    response = client.patch(
        "/api/profile",
        json={
            "displayName": "Lan",
            "isAdmin": True,
            "tenantId": "another-tenant",
        },
    )

    assert response.status_code == 422
    db.refresh(user)
    assert user.is_admin is False
    assert user.tenant_id == "tenant-current"
~~~

Mã trên giả định API có chính sách reject unknown field và response dùng 422. Nếu hợp đồng chọn ignore, thay assertion response bằng kết quả thành công phù hợp, nhưng vẫn phải xác nhận isAdmin và tenantId không đổi. Không dùng entity database trực tiếp làm schema nhận input; tạo request DTO hoặc allowlist các trường client được phép sửa.

## 7. Test parser, duplicate key và khác biệt giữa các lớp

Một JSON object có thể chứa cùng một key nhiều lần:

~~~json
{"role": "user", "role": "admin"}
~~~

Một số parser lấy giá trị đầu, một số lấy giá trị cuối, một số từ chối hoặc giữ danh sách. Nếu API gateway, WAF, validator và backend chọn cách khác nhau, cùng một request có thể được kiểm tra như role=user nhưng xử lý như role=admin.

Kiểm thử duplicate key ở các vị trí nhạy cảm như role, tenant, amount, destination và discriminator. Nếu parser đã loại duplicate trước khi validator nhận dữ liệu, cần kiểm thử ở lớp parse thô hoặc cấu hình parser để phát hiện xung đột. Không dựa vào thứ tự key của JSON để quyết định quyền.

Ngoài duplicate key, cần thử:

- Content-Type không khớp body.
- JSON có encoding không hợp lệ hoặc BOM theo chính sách parser.
- Query parameter lặp, ví dụ role=user&role=admin.
- Header lặp hoặc tên header có khác biệt về casing theo protocol.
- Một giá trị được gửi đồng thời trong query và body.
- Gateway chuẩn hóa một kiểu nhưng backend lại parse theo kiểu khác.
- Numeric value vượt giới hạn hoặc mất chính xác khi qua JavaScript number, database decimal hoặc ngôn ngữ khác.
- Unicode normalization hoặc ký tự tương tự khiến hai tên trường nhìn giống nhau nhưng có byte khác.

Các lớp ở biên phải có quy tắc thống nhất. Nếu một giá trị có nhiều cách diễn giải, từ chối request thay vì chọn cách diễn giải thuận tiện nhất.

## 8. Test polymorphism, discriminator và deserialization

Một số API nhận nhiều subtype trong cùng một endpoint, ví dụ payment method có thể là card hoặc bank transfer. Trường discriminator như type quyết định schema con được dùng.

~~~json
{
  "type": "card",
  "cardNumber": "4111111111111111",
  "amount": 100
}
~~~

Kiểm thử các trường hợp:

- Discriminator thiếu, null, sai kiểu hoặc có giá trị chưa biết.
- Discriminator hợp lệ nhưng payload chứa trường của subtype khác.
- Discriminator là "card" nhưng object thiếu trường bắt buộc của card.
- Có hai trường discriminator hoặc alias xung đột.
- Subtype lồng nhau không được phép hoặc quá sâu.
- Payload có tên class/type do client điều khiển, nếu framework hỗ trợ polymorphic deserialization.
- Phiên bản schema mới gửi subtype mà consumer cũ không hỗ trợ.

Chỉ ánh xạ discriminator qua allowlist cố định sang kiểu đã đăng ký. Không cho client cung cấp tên class, module hoặc tên kiểu runtime để deserializer tự nạp. Với subtype không biết, trả lỗi có mã ổn định và không phản chiếu nguyên payload. Nếu hợp đồng hỗ trợ extension, đưa extension vào vùng dữ liệu riêng thay vì biến nó thành subtype tùy ý.

## 9. Schema validation và ví dụ cấu hình strict

JSON Schema có thể xác định kiểu, miền giá trị, thuộc tính bắt buộc và chính sách trường lạ. Ví dụ:

~~~json
{
  "type": "object",
  "additionalProperties": false,
  "required": ["displayName", "age"],
  "properties": {
    "displayName": {
      "type": "string",
      "minLength": 1,
      "maxLength": 80
    },
    "age": {
      "type": "integer",
      "minimum": 0,
      "maximum": 130
    },
    "marketingOptIn": {
      "type": "boolean"
    }
  }
}
~~~

Với schema này, object chỉ có các trường được khai báo; unknown field bị từ chối bởi **additionalProperties: false**. Trường age phải là integer JSON trong miền từ 0 đến 130. Không bật chế độ coercion nếu hợp đồng không cho phép. Một số validator có tùy chọn tự ép kiểu hoặc tự xóa trường không biết; cần cấu hình và test hành vi đó rõ ràng.

Nếu schema dùng composition như allOf, oneOf hoặc anyOf, chính sách unknown field cần được kiểm tra cẩn thận. Một schema con có thể từ chối trường được schema khác khai báo nếu additionalProperties được đặt ở sai cấp. Hãy viết test cho từng nhánh hợp lệ và không hợp lệ, thay vì chỉ kiểm tra một ví dụ.

Đối với object có extension point, khai báo rõ vùng mở rộng:

~~~json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "eventType": { "type": "string" },
    "extensions": {
      "type": "object",
      "maxProperties": 10,
      "additionalProperties": {
        "type": ["string", "number", "boolean"]
      }
    }
  },
  "required": ["eventType"]
}
~~~

Ví dụ này vẫn giới hạn kiểu và số lượng extension; hệ thống không cho phép unknown field tự do ở root. Cần giới hạn kích thước và độ sâu của extension trong validator hoặc parser nếu schema không diễn đạt đầy đủ giới hạn tài nguyên.

## 10. Kiểm thử với nhiều lớp ứng dụng

Type confusion và unknown field thường xuất hiện ở ranh giới giữa các thành phần. Một test unit cho validator không chứng minh toàn bộ API an toàn.

| Lớp | Điều cần kiểm tra |
|---|---|
| HTTP parser / framework | Content-Type, JSON parsing, duplicate key, giới hạn body |
| API gateway / WAF | Quy tắc query/header, coercion, normalization và khác biệt với backend |
| Request schema | Kiểu chính xác, required, nullable, enum, unknown field |
| DTO / model binding | Không bind trường server-managed; không giữ thuộc tính lạ ngoài ý muốn |
| Business logic | Kiểu và invariant được giả định có thực sự được bảo đảm |
| Database | Không ghi giá trị sai kiểu, overflow hoặc thuộc tính ngoài quyền |
| Message producer/consumer | Schema version, unknown field và subtype tương thích |
| Response serializer | Không trả raw input, object nội bộ hoặc diagnostic nhạy cảm |

Thiết kế integration test cho đường đi hoàn chỉnh: gửi HTTP request thật, qua middleware và validator, thực hiện operation, sau đó đọc trạng thái từ database hoặc kiểm tra message phát ra. Kiểm tra response body, header và log để bảo đảm lỗi không phản chiếu input thô.

## 11. Property-based testing và fuzzing

Test case viết tay hữu ích nhưng khó bao phủ hết tổ hợp kiểu, độ sâu và tên trường. Property-based testing sinh nhiều input dựa trên chiến lược, còn fuzzing tìm đầu vào làm parser hoặc validator lỗi bất thường.

Một số property nên kiểm tra:

- Với mọi giá trị không thuộc kiểu schema, validator phải từ chối hoặc xử lý theo coercion được công bố.
- Với mọi trường unknown trong chế độ reject, request phải thất bại trước side effect.
- Với chế độ ignore, thay đổi giá trị unknown không được làm thay đổi kết quả nghiệp vụ.
- Với mọi request lỗi, response không chứa marker input được gửi vào.
- Parse rồi serialize dữ liệu hợp lệ không được thay đổi ý nghĩa các trường quan trọng.
- Các lớp gateway và backend phải đưa ra cùng quyết định cho tập request được hỗ trợ.

Ví dụ property test khái niệm:

~~~python
@given(unknown_value=arbitrary_json_value())
def test_unknown_field_never_changes_role(client, user, unknown_value):
    response = client.patch(
        "/api/profile",
        json={
            "displayName": "Lan",
            "isAdmin": unknown_value,
        },
    )

    assert response.status_code in (200, 422)
    user.refresh_from_db()
    assert user.is_admin is False
~~~

Ví dụ trên giả định chính sách có thể reject hoặc ignore unknown field. Property quan trọng là thuộc tính quyền không đổi trong mọi trường hợp. Trong test suite thực tế, nên cố định expected status theo policy của endpoint và tạo fixture độc lập để tránh test phụ thuộc trạng thái.

Fuzzing parser cần có timeout, giới hạn bộ nhớ và môi trường cô lập. Lưu lại seed của input làm lỗi để tái hiện. Không đưa payload fuzz nguyên dạng vào log hoặc báo cáo công khai; ghi fingerprint, loại lỗi và seed trong kho test được kiểm soát.

## 12. Error response và logging cho input sai kiểu

Lỗi validation phải giúp client biết cách sửa nhưng không phản chiếu giá trị gây lỗi. Ví dụ response phù hợp:

~~~json
{
  "code": "INVALID_REQUEST",
  "errors": [
    {
      "field": "age",
      "code": "EXPECTED_INTEGER"
    },
    {
      "field": "body",
      "code": "UNKNOWN_FIELD"
    }
  ],
  "requestId": "req_a81k3"
}
~~~

Không trả các dạng như "age=abc không hợp lệ" nếu giá trị có thể chứa bí mật hoặc nội dung tấn công. Không đưa toàn bộ object lỗi từ validator vào response vì object đó có thể chứa input, schema nội bộ hoặc stack trace.

Log có thể ghi request ID, route template, mã lỗi, tên trường đã biết, loại dữ liệu nhận được ở mức tổng quát và phiên bản schema. Tránh ghi raw body, token, mật khẩu hoặc toàn bộ tên khóa do client tự đặt. Nếu tên trường unknown được ghi để điều tra, cần giới hạn độ dài, escape ký tự điều khiển và không dùng trực tiếp làm label metric.

## 13. Checklist kiểm thử trước khi phát hành

- [ ] Schema quy định kiểu chính xác, required, nullable, default và coercion cho từng trường.
- [ ] Test string/number/integer/float/boolean/object/array/enum và giá trị ngoài miền.
- [ ] Missing, null, empty string và whitespace được kiểm thử riêng.
- [ ] Unknown field ở root, nested object và array được xử lý đúng policy reject/ignore/preserve.
- [ ] Trường server-managed như role, owner, tenant, balance và status không thể bị mass assignment.
- [ ] Duplicate JSON key, query parameter lặp, header lặp và xung đột giữa body/query được kiểm tra.
- [ ] Discriminator và polymorphic subtype chỉ ánh xạ đến kiểu đã đăng ký.
- [ ] Gateway, validator, model binding và backend có cách diễn giải thống nhất.
- [ ] Test xác minh không có side effect một phần khi request bị từ chối.
- [ ] Test kiểm tra response, header và log không phản chiếu input hoặc lộ dữ liệu nhạy cảm.
- [ ] Có property-based test hoặc fuzzing cho parser/schema quan trọng, với giới hạn tài nguyên.
- [ ] Lỗi validation có mã ổn định và không trả exception, schema nội bộ hoặc raw payload.
- [ ] Schema/version change có test tương thích giữa producer và consumer.

Một bộ test tốt biến hợp đồng kiểu và trường thành hành vi có thể quan sát: dữ liệu hợp lệ được hiểu đúng, dữ liệu mơ hồ bị từ chối, trường ngoài hợp đồng không thể thay đổi trạng thái nhạy cảm và lỗi không làm lộ input. Kiểm tra xuyên suốt parser, validator, model binding và side effect giúp phát hiện type confusion cùng unknown field trước khi chúng trở thành lỗi bảo mật hoặc regression trong production.
