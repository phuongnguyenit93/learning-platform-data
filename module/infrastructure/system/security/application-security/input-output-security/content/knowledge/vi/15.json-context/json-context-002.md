# Serialize bằng thư viện thay vì ghép chuỗi

JSON là định dạng dữ liệu có cú pháp chặt chẽ. Một chuỗi JSON hợp lệ phải tuân thủ quy tắc về dấu nháy kép, dấu gạch chéo ngược, ký tự điều khiển, số, boolean, null, mảng và object. Khi ứng dụng tự ghép chuỗi để tạo JSON, dữ liệu đầu vào có thể vô tình trở thành một phần của cú pháp. Dấu nháy, backslash hoặc ký tự xuống dòng có thể làm hỏng tài liệu; một chuỗi được kiểm soát có chủ đích có thể làm thay đổi cấu trúc field mà chương trình nhận được.

Cách đúng là xây dựng object hoặc cấu trúc dữ liệu có kiểu, sau đó dùng serializer JSON chuẩn của ngôn ngữ hoặc framework. Serializer chịu trách nhiệm chuyển giá trị thành JSON đúng cú pháp. Khi nhận dữ liệu, dùng parser JSON chuẩn rồi validation theo schema và quy tắc nghiệp vụ. Không dùng JSON serializer thay cho validation, authorization hoặc output encoding ở những context khác như HTML, JavaScript, URL hay SQL.

Bài học này trình bày rủi ro của string concatenation, cách serialize và parse an toàn, các trường hợp kiểu dữ liệu dễ gây sai khác, cách tạo response API, cách quản lý field được phép xuất và quy trình kiểm thử cho dữ liệu không tin cậy.

## 1. JSON là cú pháp dữ liệu, không phải chuỗi tùy ý

Một JSON document có cấu trúc xác định. Giá trị gốc có thể là object, array, string, number, boolean hoặc null. Tên field và giá trị string phải dùng dấu nháy kép; dấu nháy đơn không phải delimiter hợp lệ cho string trong JSON.

Ví dụ JSON hợp lệ:

~~~json
{
  "displayName": "Mia & Sons",
  "active": true,
  "roles": ["reader", "editor"],
  "quota": 12,
  "manager": null
}
~~~

Một số quy tắc quan trọng:

- String dùng dấu nháy kép.
- Dấu nháy kép nằm trong string phải được escape.
- Backslash phải được escape.
- Các ký tự điều khiển U+0000 đến U+001F phải được escape trong string.
- Number không được viết dưới dạng NaN hoặc Infinity.
- JSON không hỗ trợ comment, trailing comma hoặc undefined.
- Object và array phải có dấu phân cách đúng vị trí.
- JSON text cần được encode bằng charset phù hợp, thông thường là UTF-8 khi truyền qua HTTP.

Một chuỗi trông giống JSON chưa chắc là JSON hợp lệ. Ví dụ dùng dấu nháy đơn quanh tên field, thêm comment hoặc để dấu phẩy thừa đều có thể bị parser chuẩn từ chối. Không nên dựa vào việc một công cụ debug vẫn hiển thị được nội dung để kết luận API đang phát ra JSON hợp lệ.

## 2. Vì sao ghép chuỗi tạo ra lỗi và injection?

Giả sử API muốn tạo một object gồm tên hiển thị và trạng thái:

~~~javascript
const body =
  '{"displayName":"' + displayName + '","active":true}';
~~~

Đoạn code này giả định displayName không chứa ký tự ảnh hưởng cú pháp JSON. Nhưng dữ liệu có thể chứa dấu nháy kép, backslash hoặc xuống dòng. Khi đó JSON có thể không parse được hoặc giá trị có thể thoát khỏi vị trí string và làm thay đổi cấu trúc object.

Ví dụ, chuỗi tên hiển thị có nội dung:

~~~text
Mia "Support" & Sons
~~~

Nếu nối trực tiếp, dấu nháy trong dữ liệu có thể đóng string JSON sớm. Một input chứa các ký tự cấu trúc JSON cũng có thể khiến parser nhận được những field ngoài dự kiến nếu ứng dụng tự ghép dữ liệu vào đoạn object.

Các lỗi thường gặp khi tự ghép JSON:

1. Quên escape dấu nháy kép trong giá trị.
2. Quên escape backslash, làm thay đổi escape sequence.
3. Để CR/LF hoặc ký tự điều khiển lọt vào string.
4. Ghép số hoặc boolean từ dữ liệu chưa kiểm tra, tạo JSON sai hoặc sai kiểu.
5. Ghép một đoạn JSON con mà không biết đoạn đó đã serialize hay chưa.
6. Nối field tùy chọn bằng logic dấu phẩy thủ công, gây thiếu hoặc thừa dấu phân cách.
7. Tin rằng input validation đã loại hết ký tự đặc biệt và do đó không cần serializer.

Input validation không thể thay thế JSON serialization. Một tên người dùng hợp lệ có thể chứa dấu nháy, dấu ampersand, Unicode hoặc dấu gạch chéo ngược. Những ký tự này không nên bị xóa chỉ để làm cho cách ghép chuỗi hoạt động. Serializer phải biểu diễn chính xác dữ liệu theo cú pháp JSON.

## 3. Xây dựng object rồi serialize

Thay vì ghép từng mảnh text, tạo object có cấu trúc và truyền nó cho serializer:

~~~javascript
const payload = {
  displayName,
  active: true
};

const body = JSON.stringify(payload);
~~~

JSON.stringify xử lý việc đặt dấu nháy kép và escape những ký tự cần thiết trong string. Dữ liệu trở thành một giá trị JSON string hợp lệ theo quy tắc serializer.

Ở tầng HTTP, ưu tiên API của framework tự serialize object:

~~~javascript
app.get("/api/profile", async (request, response) => {
  const profile = await loadProfile(request.user.id);

  response
    .status(200)
    .type("application/json")
    .send(JSON.stringify({
      displayName: profile.displayName,
      active: profile.active
    }));
});
~~~

Nếu framework cung cấp phương thức chuyên dụng như **response.json(object)**, thường nên dùng phương thức đó:

~~~javascript
response.status(200).json({
  displayName: profile.displayName,
  active: profile.active
});
~~~

Không serialize hai lần. Ví dụ, nếu đã gọi JSON.stringify để tạo một JSON text rồi lại truyền chuỗi đó vào một API response tự serialize object, framework có thể phát ra một JSON string chứa toàn bộ JSON text, thay vì phát ra object mong muốn. Chọn một lớp chịu trách nhiệm serialize và tuân theo hợp đồng của framework.

### Ví dụ ở các ngôn ngữ khác

Dùng thư viện chuẩn hoặc serializer được hỗ trợ chính thức:

~~~python
import json

payload = {
    "displayName": display_name,
    "active": True,
}
body = json.dumps(payload, ensure_ascii=False)
~~~

~~~java
ObjectMapper mapper = new ObjectMapper();

ProfileResponse payload = new ProfileResponse(displayName, true);
String body = mapper.writeValueAsString(payload);
~~~

~~~csharp
var payload = new ProfileResponse(displayName, true);
string body = JsonSerializer.Serialize(payload);
~~~

Các API và tùy chọn cụ thể phụ thuộc phiên bản thư viện. Dù dùng ngôn ngữ nào, nguyên tắc vẫn giống nhau: tạo cấu trúc dữ liệu trước, dùng serializer chuẩn sau đó. Không tự viết hàm escape JSON bằng regex hoặc chuỗi replace.

## 4. Serializer làm gì và không làm gì?

Serializer chuyển một giá trị có cấu trúc thành JSON text hợp lệ. Nó xử lý cú pháp biểu diễn, ví dụ:

| Giá trị trong chương trình | JSON text minh họa |
|---|---|
| Chuỗi có dấu nháy | "He said \"hello\"" |
| Chuỗi có backslash | "C:\\docs\\report.txt" |
| Chuỗi có xuống dòng | "first line\nsecond line" |
| Boolean | true |
| Giá trị rỗng | null |
| Mảng chuỗi | ["read","write"] |
| Object lồng nhau | {"profile":{"active":true}} |

Serializer không tự quyết định:

- Người gọi có được xem field đó hay không.
- Giá trị có đúng schema hoặc quy tắc nghiệp vụ hay không.
- Một URL có scheme an toàn hay không.
- Một chuỗi có an toàn khi đặt vào HTML, JavaScript, CSS hoặc SQL hay không.
- Nội dung rich text có được phép chứa element nào hay không.
- Dữ liệu có bí mật cần loại khỏi response hay không.

Ví dụ, JSON serializer sẽ serialize cả field **internalToken** nếu ứng dụng đưa field đó vào object. Serializer không biết field nào là bí mật. Tương tự, serializer có thể biểu diễn một chuỗi chứa HTML hợp lệ trong JSON, nhưng client vẫn phải dùng sink an toàn khi hiển thị chuỗi đó.

Vì vậy, cần tách trách nhiệm:

1. Validation kiểm tra kiểu, cấu trúc, miền giá trị và quy tắc nghiệp vụ.
2. Authorization xác định người gọi được phép truy cập dữ liệu nào.
3. DTO hoặc response schema xác định field nào được phép xuất.
4. JSON serializer chuyển DTO thành JSON text.
5. Client parse JSON và sử dụng giá trị theo đúng context đích.

## 5. Serialize DTO có allowlist field

Không nên serialize toàn bộ object nội bộ hoặc database model chỉ vì nó đã có sẵn. Model có thể chứa password hash, token, quyền nội bộ, cờ quản trị, dữ liệu cá nhân hoặc field chỉ dành cho xử lý backend.

Hãy tạo DTO hoặc response object có các field được phép công bố:

~~~javascript
function toProfileResponse(user) {
  return {
    id: String(user.id),
    displayName: user.displayName,
    avatarUrl: user.avatarUrl,
    createdAt: user.createdAt.toISOString()
  };
}

const responseBody = JSON.stringify(toProfileResponse(user));
~~~

Cách này tạo một allowlist field rõ ràng. Nếu model nội bộ được bổ sung field nhạy cảm trong tương lai, field đó không tự động xuất hiện trong API response.

Tránh cách loại trừ một vài field bí mật rồi serialize phần còn lại. Danh sách denylist dễ bỏ sót field mới. Một DTO chỉ liệt kê field được phép xuất sẽ dễ review và kiểm soát hơn.

Với dữ liệu phụ thuộc quyền:

- Kiểm tra authorization trước khi đọc hoặc đưa field vào DTO.
- Tạo DTO phù hợp với vai trò hoặc quyền truy cập.
- Không dựa vào client để ẩn field đã gửi xuống.
- Không đưa token hoặc thông tin xác thực vào response chỉ để client tiện dùng.
- Kiểm thử response thực tế để bảo đảm không có field ngoài hợp đồng.

## 6. Kiểu dữ liệu và các trường hợp đặc biệt

Serializer có thể có hành vi đặc thù theo kiểu dữ liệu. Cần biết hành vi đó để tránh mất dữ liệu hoặc thay đổi hợp đồng API.

### String và ký tự đặc biệt

JSON string dùng dấu nháy kép. Serializer sẽ escape dấu nháy kép, backslash và các ký tự điều khiển cần thiết. Unicode có thể được ghi trực tiếp dưới dạng UTF-8 hoặc biểu diễn bằng escape Unicode, tùy thư viện và cấu hình.

Không cần chuyển mọi ký tự Unicode thành ASCII chỉ để JSON hợp lệ. Không tự loại dấu tiếng Việt hoặc ký tự hợp lệ. Cần kiểm tra parser ở hai đầu giữ đúng giá trị sau round-trip.

### Number và độ chính xác

JSON có một loại number, không phân biệt integer và floating-point như nhiều ngôn ngữ lập trình. JavaScript thường biểu diễn number bằng IEEE 754 double precision. Các số nguyên lớn hơn giới hạn an toàn có thể mất độ chính xác khi parse.

Ví dụ, ID hoặc số tài khoản có nhiều chữ số không nên mặc định truyền như JSON number nếu client JavaScript phải giữ nguyên từng chữ số. Hãy cân nhắc biểu diễn chúng dưới dạng string theo hợp đồng API.

~~~javascript
const payload = {
  accountId: "9007199254740993",
  amount: 1250.75
};

const body = JSON.stringify(payload);
~~~

Không chuyển số tiền chính xác cao qua floating-point nếu yêu cầu nghiệp vụ cần độ chính xác thập phân. Có thể dùng integer theo đơn vị nhỏ nhất hoặc chuỗi decimal với schema rõ ràng.

### NaN và Infinity trong JavaScript

JSON không có giá trị NaN hoặc Infinity. Với JSON.stringify, các giá trị này trong object hoặc array thường được serialize thành **null**. Điều đó có thể che giấu lỗi tính toán nếu ứng dụng không validation trước.

~~~javascript
JSON.stringify({
  valid: 12,
  notANumber: NaN,
  infinite: Infinity
});
~~~

Kết quả tương ứng:

~~~json
{"valid":12,"notANumber":null,"infinite":null}
~~~

Hãy kiểm tra **Number.isFinite(value)** trước khi tạo response nếu field phải là số hữu hạn. Không dựa vào serializer để phát hiện lỗi nghiệp vụ.

### undefined, function và symbol

Trong JavaScript:

- Property có giá trị undefined, function hoặc symbol thường bị bỏ khỏi object khi serialize.
- Phần tử array có giá trị undefined, function hoặc symbol thường trở thành null.
- Một property bị bỏ khỏi JSON khác với property có giá trị null.

Sự khác biệt này có thể ảnh hưởng hợp đồng API. Nếu client cần phân biệt “không gửi field”, “field chưa có” và “field được đặt thành null”, hãy định nghĩa rõ schema và tạo DTO có chủ đích.

### BigInt và circular reference

JSON.stringify mặc định ném lỗi khi gặp BigInt. Nó cũng ném lỗi với object có circular reference. Không nên thêm một monkey patch toàn cục để biến mọi BigInt thành string mà không có hợp đồng thống nhất.

Nếu cần truyền BigInt hoặc số nguyên lớn, chuyển đổi có chủ đích sang string ở DTO và ghi rõ định dạng. Nếu object có vòng tham chiếu, chọn một representation không vòng lặp, ví dụ chỉ xuất ID của object liên quan thay vì serialize nguyên object graph.

### Date và toJSON

Trong JavaScript, Date thường được serialize qua phương thức toJSON thành chuỗi ISO 8601. Điều này tiện lợi nhưng cần được quy định trong schema. Một ngày giờ không hợp lệ có thể dẫn đến null hoặc hành vi khác tùy giá trị và API; hãy validation ngày trước khi serialize.

Không giả định mọi object đều là plain data. JSON.stringify có thể gọi **toJSON()**, getter hoặc logic tùy chỉnh trên object. Vì vậy, chỉ serialize DTO/plain object được ứng dụng kiểm soát; tránh serialize trực tiếp object tùy ý do plugin, request hoặc thư viện bên ngoài cung cấp.

## 7. Replacer và tùy biến serializer

Một số serializer cho phép dùng replacer, custom converter hoặc annotation để thay đổi cách biểu diễn field. Các cơ chế này hữu ích khi có hợp đồng rõ ràng, ví dụ chuyển Date thành ISO string hoặc chuyển decimal thành string.

Tuy nhiên, tùy biến không được biến thành bộ lọc bảo mật tự phát:

- Replacer không thay validation schema.
- Custom converter cần test với null, kiểu sai, giá trị biên và dữ liệu độc hại.
- Không bỏ field nhạy cảm bằng một danh sách blacklist dễ lỗi.
- Không tự escape JSON string bằng replace trước khi serializer chạy.
- Không chuyển object lạ thành string tùy tiện rồi coi đó là JSON an toàn.

Nếu dùng replacer để chọn field, vẫn nên tạo DTO rõ ràng. DTO giúp reviewer thấy chính xác response có những gì, trong khi replacer phức tạp có thể làm khó việc kiểm tra field bị bỏ hoặc bị chuyển đổi.

## 8. JSON serialization không phải HTML hoặc JavaScript encoding

Một response JSON độc lập thường được gửi với **Content-Type: application/json**. Browser hoặc client API dùng JSON parser để đọc nội dung. JSON serialization đảm bảo cú pháp JSON, không phải HTML output encoding.

Một lỗi phổ biến là serialize object thành JSON rồi đưa trực tiếp chuỗi JSON vào HTML mà không xem xét HTML parser. JSON hợp lệ không đồng nghĩa với nội dung an toàn khi nhúng trong phần tử script hoặc attribute.

Đặc biệt, nếu JSON được đặt trong phần tử script, chuỗi có thể chứa dấu nhỏ hơn và chuỗi kết thúc phần tử script. HTML parser xử lý phần tử script theo quy tắc riêng trước khi JavaScript gọi JSON.parse. JSON.stringify không nhất thiết escape dấu nhỏ hơn, dấu lớn hơn hoặc ampersand theo yêu cầu của HTML script context.

Ưu tiên:

- Gửi JSON qua HTTP response độc lập với Content-Type đúng.
- Dùng framework bootstrap-data helper đã xử lý HTML script context nếu cần nhúng dữ liệu vào trang.
- Hoặc truyền dữ liệu qua endpoint/API và fetch từ client.
- Không nối JSON.stringify trực tiếp vào source HTML rồi cho rằng JSON hợp lệ là đủ.
- Nếu JSON nằm trong HTML attribute, cần xử lý cả JSON representation lẫn HTML attribute context; tốt hơn là tránh thiết kế lồng ghép này.

Nếu bắt buộc nhúng JSON trong HTML, dùng serializer được thiết kế rõ cho HTML script context, thường cần biểu diễn các ký tự có thể ảnh hưởng parser HTML dưới dạng escape an toàn, ví dụ dấu nhỏ hơn thành dạng Unicode escape. Không tự viết một chuỗi replace thiếu kiểm thử. CSP là lớp phòng vệ bổ sung, không thay thế serialization và context handling đúng.

## 9. Parse JSON đầu vào rồi validation

Khi nhận JSON từ client hoặc hệ thống bên ngoài, dùng parser chuẩn thay vì tự tách chuỗi hoặc regex. Sau parse, kiểm tra schema và quy tắc nghiệp vụ.

~~~javascript
let payload;

try {
  payload = JSON.parse(requestBody);
} catch (error) {
  throw new BadRequestError("Invalid JSON");
}

validateAgainstSchema(payload);

const command = {
  displayName: payload.displayName,
  enabled: payload.enabled === true
};
~~~

Parser xử lý cú pháp JSON. Nó không xác nhận rằng:

- Root value phải là object thay vì array hoặc string.
- Field bắt buộc có mặt.
- Field có đúng kiểu.
- String có độ dài hợp lệ.
- Number nằm trong miền nghiệp vụ.
- Enum có giá trị được phép.
- Người gọi có quyền thực hiện hành động.
- Các field không được phép đã bị loại bỏ hoặc từ chối.

Hãy dùng schema validator phù hợp, giới hạn kích thước body trước khi parse và giới hạn độ sâu/số phần tử khi parser hỗ trợ. Không parse một body không giới hạn vào bộ nhớ rồi mới kiểm tra kích thước.

### Từ chối field không được hỗ trợ

API nên có chính sách rõ cho field lạ:

- Từ chối field không được hỗ trợ để phát hiện client gửi sai hợp đồng; hoặc
- Bỏ qua field lạ khi backward compatibility yêu cầu và hành vi đó được ghi rõ.

Không để field lạ âm thầm ghi đè thuộc tính nội bộ khi chuyển payload vào model hoặc ORM. Tạo command/DTO mới từ allowlist field đã biết, thay vì gán toàn bộ object request vào entity.

### Duplicate property names

JSON text có thể chứa tên property lặp lại. Các parser thường giữ một giá trị theo chính sách riêng, thường là giá trị xuất hiện sau, nhưng hành vi và khả năng phát hiện khác nhau giữa thư viện. Điều này có thể gây khác biệt giữa gateway, validator, chữ ký và ứng dụng.

Với field liên quan quyền, thanh toán, định danh hoặc chữ ký, cần quy định chính sách duplicate key rõ ràng. Ưu tiên parser có thể phát hiện và từ chối duplicate names nếu hợp đồng yêu cầu mỗi field chỉ xuất hiện một lần. Không để hai lớp parse cùng một body theo hai cách khác nhau.

## 10. JSON keys đặc biệt và cập nhật object an toàn

JSON cho phép key là string bất kỳ. Một số tên như **__proto__**, **constructor** hoặc **prototype** có thể gây rủi ro khi object đã parse được merge sâu vào object cấu hình hoặc prototype-bearing object.

JSON.parse không tự thực thi JavaScript và không tự động biến chuỗi JSON thành code. Rủi ro thường xuất hiện ở bước sau, khi ứng dụng merge hoặc gán các key không tin cậy vào object khác bằng thư viện hoặc thuật toán không an toàn.

Nguyên tắc:

- Không merge sâu trực tiếp payload không tin cậy vào object cấu hình, session, quyền hoặc model nội bộ.
- Chỉ copy field đã được schema xác nhận.
- Dùng object/map có semantics phù hợp cho key do người dùng kiểm soát.
- Cập nhật từng field theo allowlist.
- Dùng phiên bản thư viện merge đã vá và kiểm thử prototype pollution.
- Không dùng JSON.parse rồi tin rằng mọi key đều phù hợp để gán vào bất kỳ object nào.

Ví dụ chuyển payload thành command bằng field được phép:

~~~javascript
const command = {
  displayName: validateDisplayName(payload.displayName),
  enabled: validateBoolean(payload.enabled)
};

await updateProfile(currentUser.id, command);
~~~

Cách này không cho request tự chọn tên thuộc tính nội bộ hoặc ghi đè field quyền hạn.

## 11. Lỗi và phản hồi khi parse hoặc serialize

Lỗi JSON cần được xử lý có kiểm soát. Không trả stack trace, đường dẫn nội bộ hoặc nội dung payload nhạy cảm cho client.

Đối với request không hợp lệ:

- Trả status phù hợp, thường là 400 cho JSON syntax/schema request không hợp lệ.
- Thông báo ngắn gọn, ổn định và không lộ chi tiết parser nội bộ.
- Log mã lỗi, route class, correlation ID và loại lỗi đã phân loại.
- Không ghi nguyên body, token hoặc thông tin xác thực vào log.
- Escape CR/LF nếu dữ liệu đầu vào xuất hiện trong log để tránh log injection.

Đối với lỗi serialize response:

- Xác định field hoặc kiểu dữ liệu gây lỗi.
- Không âm thầm thay object lỗi bằng chuỗi rỗng hoặc JSON null nếu điều đó làm sai hợp đồng.
- Ghi lỗi nội bộ với correlation ID, không ghi toàn bộ dữ liệu bí mật.
- Có test cho BigInt, circular reference, Date invalid, getter/toJSON và giá trị không hữu hạn.
- Xem xét lỗi serialization như lỗi server cần quan sát, không coi đó là input bình thường.

Không trả thông tin nhạy cảm chỉ vì client yêu cầu JSON. JSON là format; quyền truy cập và giảm thiểu dữ liệu vẫn phải được áp dụng trước khi serialize.

## 12. Kiểm thử serializer và parser

Một bộ test tốt cần kiểm tra cả cú pháp, round-trip, schema, field exposure và cách dữ liệu được dùng sau parse.

| Nhóm kiểm thử | Payload hoặc tình huống | Kết quả mong đợi |
|---|---|---|
| Quote | String chứa dấu nháy kép | JSON parse được; giá trị sau parse giống đầu vào |
| Backslash | Path có backslash | Escape đúng; không biến thành escape sequence ngoài ý muốn |
| Control characters | Tab, CR, LF và control code | JSON hợp lệ; giá trị round-trip đúng theo parser |
| Unicode | Tiếng Việt, emoji, combining mark | Không mất hoặc thay đổi dữ liệu ngoài hợp đồng |
| Ampersand/angle bracket | String chứa &, <, > | JSON parse được; client xử lý ở sink riêng |
| Null/optional | null và field không có | Phân biệt đúng theo schema |
| Number boundary | Số nguyên vượt giới hạn an toàn JavaScript | Dùng string hoặc representation chính xác đã định nghĩa |
| Non-finite | NaN, Infinity | Bị validation từ chối nếu field cần số hữu hạn |
| BigInt | Giá trị BigInt | Chuyển đổi theo schema hoặc serializer báo lỗi có kiểm soát |
| Circular reference | Object tham chiếu vòng | DTO loại bỏ vòng lặp hoặc serializer fail rõ ràng |
| Duplicate keys | JSON có cùng tên field nhiều lần | Chính sách duplicate được thực thi nhất quán |
| Unknown fields | Payload có field không được schema hỗ trợ | Bị từ chối hoặc bỏ qua theo hợp đồng |
| Sensitive fields | Model có token/passwordHash | Không xuất field ngoài DTO allowlist |
| Prototype-related keys | Key như __proto__ hoặc constructor | Không gây merge vào object nhạy cảm |
| HTML embedding | JSON chứa chuỗi kết thúc script | Helper script-safe bảo vệ HTML parser hoặc dữ liệu không được nhúng inline |

### Round-trip test

Với dữ liệu phù hợp, serialize rồi parse lại phải cho kết quả tương đương theo hợp đồng:

~~~javascript
const original = {
  displayName: 'Mia "Support" & Sons',
  note: "line one\nline two",
  enabled: true,
  tags: ["reader", "editor"]
};

const jsonText = JSON.stringify(original);
const parsed = JSON.parse(jsonText);

assert.deepEqual(parsed, original);
~~~

Không phải mọi object JavaScript đều có thể round-trip nguyên dạng: Date trở thành string, undefined có thể bị bỏ, BigInt gây lỗi và prototype không được giữ như một object class. Vì vậy, test round-trip nên dùng DTO JSON-compatible và xác nhận representation theo schema.

### Test API contract

Kiểm thử response thực tế:

1. Gọi endpoint với user/role có quyền phù hợp.
2. Kiểm tra Content-Type là application/json.
3. Parse body bằng JSON parser chuẩn.
4. Xác nhận chỉ các field được định nghĩa trong response schema xuất hiện.
5. Kiểm tra các string có quote, backslash, ampersand, angle bracket và Unicode giữ đúng giá trị.
6. Xác nhận client render string bằng sink an toàn, ví dụ textContent.
7. Kiểm tra lỗi request không làm lộ body, token hoặc stack trace.

Không chỉ kiểm tra response body có chứa dấu nháy được escape. Hãy parse JSON và so sánh object kết quả. Source JSON có thể dùng các escape tương đương khác nhau nhưng vẫn biểu diễn cùng một giá trị.

## 13. Logging, tracing và dữ liệu nhạy cảm

JSON logging có cấu trúc giúp tách field khỏi message text, nhưng không có nghĩa mọi giá trị đều được phép ghi. Dùng serializer/logger chuẩn để tạo record, không ghép JSON log bằng tay.

Một log event có thể có cấu trúc:

~~~javascript
logger.info({
  event: "profile.updated",
  requestId,
  actorId: currentUser.id,
  result: "success"
});
~~~

Không ghi password, session token, API key, cookie, authorization header hoặc payload đầy đủ nếu không có lý do và kiểm soát rõ. Với dữ liệu cần điều tra, giảm thiểu hoặc che giá trị nhạy cảm; giới hạn quyền truy cập và thời gian lưu.

Không nhúng raw JSON request vào một chuỗi log rồi giả định serializer ngoài cùng sẽ giải quyết mọi vấn đề. Structured logger nên nhận object/field riêng. Nếu cần ghi một phần body để điều tra, phải áp dụng giới hạn kích thước, redaction theo schema và chính sách dữ liệu.

## 14. Quy trình triển khai và checklist

Quy trình đề xuất:

1. Parse request bằng parser JSON chuẩn, giới hạn kích thước body trước khi parse.
2. Validate schema, kiểu dữ liệu, độ dài, miền giá trị và quy tắc nghiệp vụ.
3. Kiểm tra authorization trước khi truy xuất hoặc thay đổi dữ liệu.
4. Tạo DTO/command từ allowlist field đã biết; không mass-assign request object.
5. Dùng serializer JSON chuẩn hoặc API response của framework.
6. Đặt Content-Type đúng và tránh serialize hai lần.
7. Nếu JSON phải được nhúng trong HTML, dùng helper chuyên dụng cho HTML script context hoặc chọn kênh truyền dữ liệu khác.
8. Ở client, parse JSON bằng parser chuẩn và render từng field theo sink thích hợp.
9. Dùng structured logging, redaction và correlation ID.
10. Chạy unit, round-trip, schema, API contract và regression tests.

Checklist:

- [ ] Không ghép chuỗi thủ công để tạo JSON.
- [ ] Tạo object/DTO có cấu trúc rồi dùng serializer chuẩn.
- [ ] Chỉ xuất field được phép; không serialize toàn bộ model nội bộ.
- [ ] Validation và authorization diễn ra trước khi tạo response.
- [ ] Có schema rõ cho null, field thiếu, number, date, ID và enum.
- [ ] Kiểm tra NaN/Infinity, BigInt, undefined, circular reference và toJSON/getter.
- [ ] Không mass-assign JSON request vào entity hoặc object quyền hạn.
- [ ] Có chính sách duplicate key, unknown key và key đặc biệt.
- [ ] Giới hạn kích thước và độ sâu request trước hoặc trong khi parse.
- [ ] Dùng Content-Type application/json cho JSON response.
- [ ] Không coi JSON serialization là HTML/JavaScript/URL encoding.
- [ ] JSON nhúng trong HTML dùng serializer an toàn cho script context.
- [ ] Không serialize hai lần hoặc tự decode/encode chuỗi JSON tùy tiện.
- [ ] Log JSON dùng structured logger và loại bỏ dữ liệu bí mật.
- [ ] Có round-trip, schema, API contract và browser sink tests.

Serialize bằng thư viện thay vì ghép chuỗi giúp ứng dụng giữ đúng ranh giới giữa dữ liệu và cú pháp JSON. Hãy tạo object/DTO có field được phép, kiểm tra kiểu và quyền trước khi xuất, dùng serializer chuẩn đúng một lần, rồi để client parse và xử lý dữ liệu theo context đích. Cách làm này giảm lỗi cú pháp, JSON injection và rò rỉ field ngoài hợp đồng, đồng thời giúp API ổn định khi dữ liệu chứa quote, backslash, Unicode hoặc ký tự điều khiển.
