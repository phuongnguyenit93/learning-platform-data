# Schema đóng, schema mở và cách xử lý thuộc tính chưa biết

Một schema mô tả cấu trúc và quy tắc hợp lệ của dữ liệu. Tuy nhiên, khi một đối tượng JSON chứa thuộc tính mà phiên bản schema hiện tại không khai báo, hệ thống cần có chính sách rõ ràng: từ chối dữ liệu, chấp nhận và giữ lại thuộc tính, bỏ qua nó, hay gom nó vào một vùng mở rộng có kiểm soát.

Đây là khác biệt giữa **schema đóng (closed schema)** và **schema mở (open schema)**. Schema đóng chỉ chấp nhận tập thuộc tính đã biết theo hợp đồng. Schema mở cho phép một đối tượng chứa thêm thuộc tính ngoài tập đã khai báo. Không có lựa chọn nào luôn đúng cho mọi hệ thống: API nhận lệnh có thể cần strict validation để phát hiện lỗi chính tả; consumer nhận event có thể cần chịu được field mới do producer bổ sung; cấu hình nội bộ thường cần từ chối khóa lạ để tránh typo làm thay đổi hành vi âm thầm.

Một điểm quan trọng: **validation và xử lý dữ liệu là hai bước khác nhau**. JSON Schema có thể kết luận một thuộc tính không được phép, nhưng bản thân JSON Schema không tự xóa thuộc tính khỏi object. Việc parser giữ, bỏ hoặc chuyển đổi dữ liệu phụ thuộc vào thư viện và chính sách của ứng dụng.

## 1. Thuộc tính chưa biết là gì?

Giả sử một API nhận đối tượng người dùng theo hợp đồng:

~~~json
{
  "id": "U-42",
  "name": "An",
  "email": "an@example.test"
}
~~~

Phiên bản schema hiện tại biết ba thuộc tính id, name và email. Một client gửi thêm:

~~~json
{
  "id": "U-42",
  "name": "An",
  "email": "an@example.test",
  "preferredLanguage": "vi"
}
~~~

Nếu schema chưa định nghĩa preferredLanguage, đây là **thuộc tính chưa biết đối với phiên bản schema đó**. Nó không nhất thiết là dữ liệu sai trong toàn hệ thống. Có thể producer đã được nâng cấp trước consumer; client dùng một extension riêng; hoặc người gửi đã gõ nhầm tên trường.

Một thuộc tính có thể chưa biết vì:

- Schema và producer đang ở hai phiên bản khác nhau.
- Client gửi một extension mà server chưa hỗ trợ.
- Dữ liệu đến từ một nguồn bên ngoài có cấu trúc rộng hơn.
- Tên thuộc tính bị viết sai, chẳng hạn emali thay vì email.
- Hệ thống đang triển khai theo từng phần và các service chưa nâng cấp đồng thời.

Do đó, quyết định với thuộc tính chưa biết cần dựa trên loại dữ liệu, ranh giới giao tiếp, chính sách tương thích và mức độ rủi ro.

## 2. Schema đóng và schema mở

### Schema đóng

Schema đóng định nghĩa tập thuộc tính được chấp nhận. Thuộc tính ngoài tập đó làm instance không hợp lệ.

Ví dụ JSON Schema:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "properties": {
    "id": { "type": "string" },
    "name": { "type": "string" },
    "email": { "type": "string", "format": "email" }
  },
  "required": ["id", "name"],
  "additionalProperties": false
}
~~~

Đối tượng có id và name hợp lệ. Đối tượng có thêm preferredLanguage bị từ chối vì schema không khai báo thuộc tính đó. additionalProperties: false chỉ đóng tập property được phép; nó không tự làm id hoặc name trở thành bắt buộc. Việc bắt buộc thuộc tính vẫn do required quyết định.

Trong ví dụ, format: email mô tả định dạng email. Theo JSON Schema 2020-12, format mặc định có thể được dùng như annotation; muốn validator từ chối giá trị không đúng định dạng, cần bật cơ chế format assertion hoặc cấu hình tương ứng của validator.

Schema đóng phù hợp khi:

- Đầu vào là command hoặc request có tác động nghiệp vụ.
- Tên trường sai có thể làm hệ thống bỏ qua ý định của người dùng.
- Cấu hình cần phát hiện khóa gõ nhầm.
- Hợp đồng yêu cầu allow-list thuộc tính rõ ràng.
- Dữ liệu có rủi ro mass assignment hoặc ghi ngoài phạm vi được phép.

### Schema mở

Schema mở cho phép thuộc tính chưa được liệt kê. Trong JSON Schema, nếu không khai báo additionalProperties thì mặc định các thuộc tính chưa được properties hoặc patternProperties mô tả vẫn được chấp nhận.

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "properties": {
    "id": { "type": "string" },
    "name": { "type": "string" }
  },
  "required": ["id", "name"],
  "additionalProperties": true
}
~~~

Với schema này, đối tượng có id, name và preferredLanguage vẫn hợp lệ. additionalProperties: true cho phép thuộc tính thêm có giá trị bất kỳ theo JSON data model.

Schema mở phù hợp khi:

- Consumer cần tiếp nhận field mới do producer bổ sung.
- Đối tượng có vùng metadata hoặc extension.
- Hệ thống trung gian cần chuyển tiếp dữ liệu mà không hiểu mọi field.
- Dữ liệu có cấu trúc thay đổi theo plugin hoặc tenant.

Schema mở không có nghĩa mọi dữ liệu đều an toàn hoặc có ý nghĩa. Ứng dụng vẫn cần quyết định có lưu, hiển thị, chuyển tiếp hay bỏ qua các thuộc tính đó.

## 3. Closed-world và open-world assumption

Hai cách tiếp cận phản ánh hai giả định khác nhau:

| Giả định | Cách hiểu | Hành vi với thuộc tính chưa biết |
|---|---|---|
| Closed-world | Hợp đồng liệt kê đầy đủ những gì được phép. | Từ chối hoặc yêu cầu schema được nâng cấp. |
| Open-world | Hợp đồng mô tả những gì đã biết; dữ liệu có thể có thêm thông tin. | Chấp nhận theo chính sách mở rộng. |

Closed-world giúp bắt lỗi sớm và làm dữ liệu dễ dự đoán. Open-world giúp các thành phần tiến hóa độc lập và giảm phụ thuộc vào việc mọi consumer phải nâng cấp cùng lúc.

Không nên áp dụng một giả định duy nhất cho mọi lớp. Một API public có thể cho phép extension trong một namespace nhưng vẫn đóng các trường điều khiển quyền hoặc thanh toán. Một event consumer có thể bỏ qua field chưa biết nhưng vẫn phải kiểm tra chặt các field dùng để quyết định số tiền hoặc trạng thái giao dịch.

## 4. JSON Schema: additionalProperties

additionalProperties là keyword xác định cách xử lý các property không được khớp bởi properties hoặc patternProperties trong cùng schema object.

Ba cách dùng phổ biến:

| Khai báo | Ý nghĩa |
|---|---|
| Bỏ qua additionalProperties | Thuộc tính bổ sung được phép theo mặc định. |
| additionalProperties: true | Cho phép thuộc tính bổ sung mà không áp thêm schema về giá trị. |
| additionalProperties: false | Không cho phép thuộc tính bổ sung. |
| additionalProperties: { ...schema... } | Cho phép thuộc tính bổ sung nếu giá trị thỏa schema được chỉ định. |

Ví dụ cho phép các thuộc tính bổ sung nhưng yêu cầu mọi giá trị phải là chuỗi:

~~~json
{
  "type": "object",
  "properties": {
    "id": { "type": "string" }
  },
  "required": ["id"],
  "additionalProperties": {
    "type": "string",
    "maxLength": 100
  }
}
~~~

Đối tượng sau hợp lệ:

~~~json
{
  "id": "U-42",
  "nickname": "An",
  "region": "south"
}
~~~

Đối tượng có thuộc tính bổ sung mang giá trị số hoặc object sẽ không hợp lệ:

~~~json
{
  "id": "U-42",
  "retryCount": 3
}
~~~

additionalProperties không chỉ là cờ bật/tắt. Nó có thể định nghĩa hợp đồng kiểu cho phần thuộc tính mở.

## 5. Giới hạn quan trọng của additionalProperties khi dùng composition

additionalProperties chỉ xét các thuộc tính được nhận diện bởi properties và patternProperties trong **cùng schema object**. Nó không tự tổng hợp danh sách thuộc tính đã được khai báo trong một schema khác qua allOf.

Ví dụ dễ gây bất ngờ:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "allOf": [
    {
      "type": "object",
      "properties": {
        "id": { "type": "string" }
      },
      "required": ["id"],
      "additionalProperties": false
    },
    {
      "type": "object",
      "properties": {
        "priority": { "type": "integer" }
      }
    }
  ]
}
~~~

Nhiều người mong schema trên chấp nhận cả id và priority. Nhưng schema con thứ nhất không biết priority được khai báo ở schema con thứ hai; nó xem priority là thuộc tính bổ sung và từ chối nó.

Trong JSON Schema 2019-09 và 2020-12, có thể dùng unevaluatedProperties để đóng object sau khi các schema thành phần đã đánh giá các thuộc tính:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "allOf": [
    {
      "$ref": "#/$defs/base"
    },
    {
      "type": "object",
      "properties": {
        "priority": { "type": "integer" }
      }
    }
  ],
  "unevaluatedProperties": false,
  "$defs": {
    "base": {
      "type": "object",
      "properties": {
        "id": { "type": "string" }
      },
      "required": ["id"]
    }
  }
}
~~~

Ở đây, id được schema base đánh giá, priority được schema thứ hai đánh giá. unevaluatedProperties: false từ chối những thuộc tính vẫn chưa được đánh giá sau khi áp dụng các schema liên quan.

Chọn đúng JSON Schema dialect qua $schema và bảo đảm validator hỗ trợ dialect đó. unevaluatedProperties không có trong các draft cũ như draft-07.

## 6. patternProperties: mở theo quy tắc tên

Đôi khi object cần cho phép thêm thuộc tính nhưng chỉ trong một namespace nhất định. patternProperties ánh xạ biểu thức chính quy tới schema của giá trị.

Ví dụ, cho phép các thuộc tính bắt đầu bằng x- và yêu cầu giá trị là chuỗi:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "properties": {
    "id": { "type": "string" }
  },
  "patternProperties": {
    "^x-": {
      "type": "string",
      "maxLength": 200
    }
  },
  "additionalProperties": false
}
~~~

Đối tượng sau hợp lệ:

~~~json
{
  "id": "U-42",
  "x-source": "mobile",
  "x-campaign": "spring"
}
~~~

Thuộc tính debugMode không khớp properties hoặc patternProperties nên bị từ chối.

Lưu ý, regex trong patternProperties không tự động được neo ở đầu và cuối tên. Nếu muốn khớp toàn bộ tiền tố x-, dùng ^x-. Nếu muốn khớp toàn bộ tên theo một mẫu, có thể dùng cả ^ và $.

Một property có thể khớp nhiều patternProperties; khi đó tất cả schema tương ứng đều được áp dụng. Hãy thiết kế pattern không chồng lấn ngoài ý muốn hoặc chủ động kiểm thử các trường hợp chồng lấn.

## 7. propertyNames kiểm tra tên thuộc tính

patternProperties kiểm tra cả tên theo pattern và giá trị của property thông qua schema gắn với pattern. propertyNames chỉ kiểm tra bản thân tên thuộc tính.

Ví dụ, mọi tên thuộc tính bổ sung phải bắt đầu bằng ext-:

~~~json
{
  "type": "object",
  "propertyNames": {
    "pattern": "^(id|name|ext-[a-z0-9-]+)$"
  },
  "properties": {
    "id": { "type": "string" },
    "name": { "type": "string" }
  },
  "additionalProperties": {
    "type": "string"
  }
}
~~~

Ở đây:

- propertyNames kiểm tra tên property.
- properties mô tả kiểu của id và name.
- additionalProperties mô tả kiểu giá trị của các property khác.

Tên ext-source được chấp nhận nếu giá trị là chuỗi. Tên debug hoặc ext- có thể bị từ chối do không khớp pattern. Việc kiểm tra tên và việc kiểm tra giá trị là hai lớp quy tắc riêng.

## 8. Thiết kế vùng extension có kiểm soát

Một cách cân bằng là đóng cấu trúc chính nhưng mở một trường dành riêng cho extension:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "properties": {
    "id": { "type": "string" },
    "name": { "type": "string" },
    "extensions": {
      "type": "object",
      "additionalProperties": {
        "type": "string",
        "maxLength": 200
      }
    }
  },
  "required": ["id", "name"],
  "additionalProperties": false
}
~~~

Đối tượng chính không cho phép field tùy ý ở cấp cao nhất. Nhưng extensions là một map mở, mỗi giá trị phải là chuỗi có độ dài giới hạn.

Ví dụ:

~~~json
{
  "id": "U-42",
  "name": "An",
  "extensions": {
    "crm.segment": "gold",
    "mobile.source": "android"
  }
}
~~~

Cách này giúp tránh biến toàn bộ object thành túi thuộc tính tùy ý. Ứng dụng có thể quy định namespace, giới hạn số lượng extension, quyền ghi và cách lưu trữ riêng cho vùng này.

Nếu extension có cấu trúc khác nhau theo loại, có thể dùng object con theo namespace hoặc schema riêng theo extension type. Không nên cho phép mọi giá trị là bất kỳ JSON nào nếu hệ thống không có nhu cầu thực sự.

Quy tắc đóng/mở áp dụng riêng cho từng object schema. Đóng object cha không tự động đóng mọi object lồng bên trong; nếu một object con cũng cần strict validation, schema của object con phải khai báo additionalProperties: false hoặc một chính sách bổ sung tương ứng.

## 9. Validation không tự xóa thuộc tính lạ

JSON Schema là ngôn ngữ mô tả và kiểm tra instance. Một validator thông thường trả về kết quả hợp lệ hoặc danh sách lỗi; nó không có trách nhiệm sửa object đầu vào.

Ví dụ, schema có additionalProperties: false sẽ báo instance không hợp lệ nếu có debugMode. Nó không tự xóa debugMode rồi trả object đã làm sạch.

Phân biệt:

| Công đoạn | Trách nhiệm |
|---|---|
| Parsing | Chuyển JSON text thành cấu trúc dữ liệu. |
| Validation | Kiểm tra cấu trúc có thỏa schema hay không. |
| Binding/deserialization | Chuyển cấu trúc dữ liệu thành object có kiểu. |
| Normalization | Chuẩn hóa giá trị, tên hoặc biểu diễn theo quy tắc. |
| Projection/filtering | Chọn field cần giữ hoặc loại bỏ field khác. |
| Persistence | Lưu dữ liệu đã được chấp nhận theo mô hình lưu trữ. |

Nếu muốn loại bỏ thuộc tính chưa biết, ứng dụng phải thực hiện filtering hoặc dùng tính năng riêng của parser/binder. Không nên cho rằng chỉ cần thêm additionalProperties: false là object tự được làm sạch.

## 10. Bốn chính sách phổ biến với thuộc tính chưa biết

### Từ chối (reject)

Validator báo lỗi và request không được xử lý.

Phù hợp với:

- Command API.
- Cấu hình vận hành.
- Payload có tác động đến quyền, tiền hoặc trạng thái.
- Hợp đồng cần phát hiện typo sớm.

Ưu điểm là lỗi hiển thị rõ tại ranh giới. Nhược điểm là consumer cũ có thể bị ảnh hưởng khi producer bổ sung field mới.

### Chấp nhận và giữ lại (preserve)

Parser hoặc model lưu các thuộc tính chưa biết vào một map hoặc cây JSON, rồi có thể chuyển tiếp hoặc ghi lại.

Phù hợp với:

- Gateway trung gian.
- Event envelope.
- Metadata extension.
- Hệ thống plugin.
- Dịch vụ lưu trữ rồi chuyển tiếp payload.

Ưu điểm là không làm mất thông tin chưa hiểu. Nhược điểm là dữ liệu lạ có thể đi sâu vào hệ thống nếu không giới hạn namespace, kích thước, kiểu và quyền.

### Chấp nhận nhưng bỏ qua (ignore/drop)

Parser chấp nhận payload nhưng không đưa thuộc tính chưa biết vào object nghiệp vụ.

Phù hợp với:

- Consumer chỉ cần một phần event.
- Client tương thích với field mới mà không sử dụng field đó.
- Hệ thống đọc dữ liệu rộng nhưng chỉ chiếu ra một mô hình nội bộ nhỏ.

Ưu điểm là giảm coupling với producer. Nhược điểm là thông tin bị mất khi serialize lại hoặc chuyển tiếp.

### Chấp nhận trong vùng mở rộng (collect)

Ứng dụng thu thập field chưa biết vào một vùng riêng, ví dụ extensions hoặc metadata. Đây là lựa chọn trung gian giữa reject và preserve toàn bộ object.

Phù hợp khi cần extensibility nhưng muốn giới hạn nơi chứa field tùy biến. Có thể áp dụng schema riêng cho extension name, value type, số lượng và kích thước.

## 11. Jackson: reject, ignore hoặc collect trong Java

JSON Schema quyết định instance có thỏa schema hay không. Khi bind JSON thành Java object, Jackson có chính sách riêng về property không có field/setter tương ứng.

### Bỏ qua property chưa biết

Có thể cấu hình ở class:

~~~java
import com.fasterxml.jackson.annotation.JsonIgnoreProperties;

@JsonIgnoreProperties(ignoreUnknown = true)
public class UserRequest {
    public String id;
    public String name;
}
~~~

Hoặc cấu hình ObjectMapper bằng DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES = false. Cách cấu hình toàn cục ảnh hưởng nhiều kiểu dữ liệu, nên cần cân nhắc phạm vi và ranh giới tin cậy.

### Giữ property chưa biết trong map

~~~java
import com.fasterxml.jackson.annotation.JsonAnyGetter;
import com.fasterxml.jackson.annotation.JsonAnySetter;
import com.fasterxml.jackson.annotation.JsonProperty;
import java.util.LinkedHashMap;
import java.util.Map;

public class ExtensibleUser {
    @JsonProperty
    private String id;

    @JsonProperty
    private String name;

    private final Map<String, Object> extensions =
        new LinkedHashMap<>();

    @JsonAnySetter
    public void addExtension(String key, Object value) {
        extensions.put(key, value);
    }

    @JsonAnyGetter
    public Map<String, Object> extensions() {
        return extensions;
    }
}
~~~

@JsonAnySetter nhận các property chưa được ánh xạ vào field cụ thể. @JsonAnyGetter có thể đưa map đó trở lại khi serialize. Ví dụ dùng Object để minh họa; nếu cần giữ cấu trúc JSON chính xác hơn, có thể dùng JsonNode và giới hạn kiểu/độ sâu/kích thước theo hợp đồng.

### Từ chối property chưa biết

Có thể giữ cấu hình FAIL_ON_UNKNOWN_PROPERTIES bật và không khai báo any-setter. Khi binder gặp property không ánh xạ được, nó báo lỗi theo cấu hình Jackson.

Đừng nhầm việc Jackson ignoreUnknown với JSON Schema additionalProperties: true. Một cái là chính sách binding của thư viện; cái kia là quy tắc validation của schema. Ứng dụng có thể validate bằng JSON Schema trước rồi mới bind bằng Jackson, và hai chính sách cần thống nhất.

## 12. Allow-list và mass assignment

Một rủi ro quan trọng khi chấp nhận field chưa biết là **mass assignment**: ứng dụng bind trực tiếp payload bên ngoài vào domain entity hoặc object có nhiều thuộc tính nhạy cảm.

Ví dụ, client chỉ được sửa displayName:

~~~json
{
  "displayName": "An"
}
~~~

Nếu endpoint bind payload vào entity User có thêm role, accountStatus hoặc isAdmin, một client có thể thử gửi các field đó:

~~~json
{
  "displayName": "An",
  "isAdmin": true,
  "accountStatus": "ACTIVE"
}
~~~

Nếu binder cho phép gán các field nhạy cảm, người gửi có thể thay đổi dữ liệu ngoài quyền được cấp.

Biện pháp:

- Dùng request DTO riêng với allow-list field được phép cập nhật.
- Không bind trực tiếp request vào domain entity.
- Validate cả tên field và giá trị ở ranh giới.
- Kiểm tra authorization theo từng thao tác, không dựa vào việc field có trong payload.
- Dùng schema đóng cho command có tác động nhạy cảm.
- Nếu cần extension, đặt chúng trong namespace riêng và không ánh xạ thẳng vào field điều khiển.

Schema mở không tự tạo lỗ hổng, nhưng việc chấp nhận và ánh xạ thuộc tính chưa biết mà không có chính sách rõ có thể tạo ra lỗ hổng.

## 13. Tương thích khi producer bổ sung field

Giả sử producer phát hành phiên bản mới và thêm thuộc tính optional:

~~~json
{
  "eventId": "E-100",
  "orderId": "O-100",
  "priority": "HIGH"
}
~~~

Consumer cũ có schema đóng sẽ từ chối event mới. Consumer cũ có schema mở có thể chấp nhận event và bỏ qua priority. Consumer có vùng extension có thể giữ lại priority để chuyển tiếp.

Đây là lý do event schema thường cần chính sách tương thích khác với command schema:

- Command thường biểu đạt ý định cụ thể và cần phát hiện field không hợp lệ.
- Event là dữ liệu đã xảy ra; consumer có thể chỉ quan tâm một phần và cần chịu được field mới.
- Configuration có thể cần strict mode để typo không âm thầm bị bỏ qua.
- Gateway hoặc event relay có thể cần preserve để không làm mất thông tin của producer.

### Thêm field optional

Thêm một field optional thường ít rủi ro với consumer permissive. Nhưng với consumer đóng, thay đổi này có thể làm validation thất bại. Vì vậy, additive change chỉ thực sự tương thích nếu chính sách unknown fields của consumer cho phép.

### Thêm field required

Producer bắt đầu yêu cầu field mới có thể làm consumer cũ không gửi field đó. Thay đổi này thường phá tương thích ngược. Cần mặc định hợp lý, version mới hoặc rollout theo giai đoạn.

### Xóa hoặc đổi tên field

Consumer cũ có thể vẫn phụ thuộc field cũ. Thay đổi nên đi qua giai đoạn deprecation: thêm field mới, phát song song khi cần, nâng cấp consumer, đo việc sử dụng field cũ rồi mới loại bỏ.

## 14. Schema evolution theo chiến lược expand và contract

Một quy trình triển khai an toàn thường chia thành các bước:

1. **Expand:** thêm field mới theo cách consumer cũ có thể chịu được, thường là optional hoặc có default.
2. **Deploy consumer:** cập nhật consumer để hiểu field mới nhưng vẫn đọc dữ liệu cũ.
3. **Deploy producer:** bắt đầu phát field mới sau khi consumer đã sẵn sàng.
4. **Migrate:** chuyển dữ liệu cũ hoặc cập nhật producer để field mới luôn có mặt nếu cần.
5. **Observe:** theo dõi lỗi validation, tỷ lệ field cũ/mới và consumer chưa nâng cấp.
6. **Contract:** chỉ loại bỏ field cũ sau khi không còn consumer phụ thuộc.

Không nên bật schema đóng nghiêm ngặt ở mọi consumer trước khi có chiến lược rollout cho field mới. Ngược lại, không nên mở mọi field vô hạn chỉ để tránh lỗi triển khai; điều đó có thể che giấu lỗi producer và làm yếu hợp đồng.

## 15. Unknown field và các định dạng schema khác

JSON Schema không phải định dạng duy nhất có chính sách với field chưa biết. Các hệ sinh thái khác có cách tiếp cận riêng:

| Hệ sinh thái | Cách xử lý phổ biến | Lưu ý |
|---|---|---|
| JSON Schema | additionalProperties, patternProperties, unevaluatedProperties | Quy định validation; không tự mutate instance. |
| Jackson | reject, ignore hoặc any-setter | Là chính sách deserialization/serialization. |
| Protocol Buffers | Field chưa biết có thể được giữ trong unknown fields khi parse binary message | Chuyển qua JSON hoặc object trung gian có thể làm mất thông tin; cần kiểm tra đường đi thực tế. |
| Avro | Reader schema có thể bỏ qua field của writer mà nó không khai báo; field mới phía reader cần default nếu writer cũ không có | Schema resolution phụ thuộc writer schema và reader schema. |

Điểm chung là schema evolution cần hợp đồng giữa producer và consumer, nhưng semantics cụ thể khác nhau. Không nên giả định hành vi của JSON Schema áp dụng cho Avro, Protobuf hoặc Jackson.

### Protocol Buffers

Protobuf dùng field number trong wire format. Một parser cũ gặp field number chưa biết có thể giữ chúng dưới dạng unknown fields khi làm việc với binary message, giúp round-trip qua một số đường parse/serialize mà không làm mất field mới. Nhưng nếu chuyển message qua JSON, DTO hoặc một phép ánh xạ chỉ hiểu các field đã biết, thông tin unknown có thể bị mất. Cần kiểm thử đúng pipeline serialization thực tế.

### Avro

Avro giải quyết schema evolution qua writer schema và reader schema. Field có trong writer schema nhưng không có trong reader schema thường được reader bỏ qua. Field có trong reader schema nhưng không có trong writer schema cần default ở reader schema để có thể resolve. Vì vậy, tính tương thích phụ thuộc chiều đọc và quy tắc default, không chỉ phụ thuộc việc schema có mở hay đóng.

## 16. Unknown field trong cấu hình vận hành

Cấu hình thường cần chính sách khác với event. Ví dụ:

~~~yaml
server:
  port: 8080
  shutdown: graceful
~~~

Nếu người vận hành gõ sai:

~~~yaml
server:
  porrt: 8080
~~~

Một binder permissive có thể bỏ qua porrt, khiến ứng dụng chạy với giá trị mặc định mà người vận hành không nhận ra. Với cấu hình ảnh hưởng bảo mật, timeout, giới hạn tải hoặc routing, đây là lỗi nguy hiểm.

Khuyến nghị:

- Bật kiểm tra unknown key ở cấu hình quan trọng nếu framework hỗ trợ.
- Phát warning hoặc error có vị trí cụ thể.
- Dùng namespace extension riêng cho plugin hoặc vendor.
- Kiểm tra cấu hình ở CI trước khi deploy.
- Không ghi secret hoặc toàn bộ giá trị nhạy cảm vào error report.

Một số hệ thống cần cho phép extension của plugin. Có thể đóng phần cấu hình lõi nhưng mở một map pluginOptions, trong đó mỗi plugin có schema riêng.

## 17. Giới hạn tài nguyên khi cho phép object mở

Chấp nhận unknown fields không đồng nghĩa chấp nhận payload không giới hạn. Một object mở có thể chứa:

- Rất nhiều property.
- Tên property cực dài.
- Chuỗi hoặc số rất lớn.
- Object lồng sâu.
- Mảng có số phần tử lớn.
- Các cấu trúc lồng nhau gây tốn CPU và bộ nhớ khi parse hoặc validate.

Một schema mở cần được kết hợp với giới hạn ở parser, gateway và ứng dụng:

- Giới hạn tổng kích thước request body.
- Giới hạn số property trên mỗi object.
- Giới hạn độ sâu nesting.
- Giới hạn độ dài tên và giá trị.
- Giới hạn số phần tử mảng.
- Giới hạn tổng thời gian validation và parsing.
- Giới hạn số lượng extension được lưu.

JSON Schema chuẩn có các keyword như maxProperties, maxLength và maxItems. Không có keyword chuẩn phổ quát tên maxDepth để giới hạn độ sâu lồng nhau; giới hạn này thường cần được áp dụng ở parser hoặc tầng tiếp nhận dữ liệu.

Không nên cho phép object tùy ý rồi lưu nguyên vẹn vào database mà không có quota hoặc retention policy.

## 18. Thiết kế error khi gặp thuộc tính chưa biết

Khi từ chối unknown field, lỗi cần giúp người gửi sửa được:

~~~json
{
  "code": "UNKNOWN_PROPERTY",
  "path": "/porrt",
  "message": "Thuộc tính porrt không được hỗ trợ. Có phải bạn muốn dùng port?"
}
~~~

Lỗi tốt nên có:

- Mã lỗi ổn định để client xử lý.
- JSON Pointer hoặc đường dẫn đến property.
- Tên property không hợp lệ.
- Thông tin schema/version nếu cần.
- Gợi ý gần đúng nếu có thể xác định an toàn.

Không nên đưa toàn bộ payload vào error response hoặc log. Property name có thể do người dùng kiểm soát và có thể chứa nội dung nhạy cảm hoặc chuỗi gây rối log. Cần escape và giới hạn độ dài khi hiển thị.

Nếu policy là ignore hoặc preserve, hệ thống vẫn có thể ghi metric về unknown property để theo dõi mức độ lệch phiên bản. Không nên log mỗi giá trị lạ nguyên văn nếu payload có dữ liệu nhạy cảm.

## 19. Kiểm thử schema mở và schema đóng

Kiểm thử không chỉ gồm một instance hợp lệ. Cần kiểm tra các biên và các trường hợp tiến hóa.

| Trường hợp | Schema đóng | Schema mở | Schema có vùng extension |
|---|---|---|---|
| Field đã khai báo, đúng kiểu | Chấp nhận | Chấp nhận | Chấp nhận |
| Field đã khai báo, sai kiểu | Từ chối | Từ chối | Từ chối |
| Field lạ ở cấp cao nhất | Từ chối | Chấp nhận theo policy | Từ chối |
| Extension hợp lệ trong vùng riêng | Tùy schema | Chấp nhận nếu được mở | Chấp nhận |
| Extension sai kiểu | Từ chối nếu có schema | Chỉ bị ràng buộc nếu schema bổ sung quy định | Từ chối |
| Tên field gõ sai | Từ chối | Có thể được chấp nhận | Từ chối ở cấp chính |

Các nhóm kiểm thử nên có:

- Field không biết ở cấp cao nhất.
- Field không biết trong object lồng nhau.
- Field khớp pattern và không khớp pattern.
- Một property khớp nhiều patternProperties.
- Schema kết hợp allOf, anyOf, oneOf và unevaluatedProperties.
- Field mới được producer thêm nhưng consumer chưa nâng cấp.
- Parser ignore, preserve hoặc reject theo đúng cấu hình.
- Serialize lại dữ liệu có unknown field để kiểm tra có mất thông tin không.
- Payload quá lớn, quá sâu hoặc có quá nhiều extension.
- Cấu hình sai tên khóa phải tạo diagnostic đúng.

### Contract test giữa producer và consumer

Có thể lưu các payload đại diện cho từng phiên bản producer và chạy chúng qua schema/consumer của các phiên bản đang được hỗ trợ. Kiểm thử này phát hiện thay đổi phá tương thích trước khi triển khai.

Với event, cần kiểm tra consumer cũ đọc event mới có field bổ sung. Với command, cần kiểm tra field ngoài hợp đồng bị từ chối. Với gateway, cần kiểm tra unknown field được chuyển tiếp nguyên vẹn nếu đó là yêu cầu.

## 20. Chọn chính sách theo loại dữ liệu

| Loại dữ liệu | Chính sách thường phù hợp | Lý do |
|---|---|---|
| Command API thay đổi trạng thái | Schema đóng | Bắt typo và field không được phép. |
| Event consumer | Mở có kiểm soát hoặc bỏ qua field lạ | Hỗ trợ producer tiến hóa độc lập. |
| Gateway chuyển tiếp payload | Preserve | Không làm mất thông tin mà gateway không hiểu. |
| Cấu hình vận hành | Đóng hoặc strict warning/error | Phát hiện khóa gõ sai. |
| Plugin metadata | Vùng extension có schema | Cho phép mở rộng nhưng giới hạn namespace. |
| Dữ liệu phân tích/telemetry | Mở có giới hạn | Schema có thể tiến hóa, nhưng cần quota và kiểm soát dữ liệu. |
| Lệnh thanh toán/phân quyền | Đóng và allow-list | Giảm nguy cơ mass assignment. |

Đây là mặc định tham khảo, không phải quy tắc tuyệt đối. Quyết định cuối cùng cần dựa trên khả năng tương thích, quyền sở hữu dữ liệu, mức độ nhạy cảm và hành vi khi gặp field chưa biết.

## 21. Quy trình thiết kế schema với unknown properties

1. **Xác định ranh giới dữ liệu:** đây là command, event, config, metadata hay payload trung gian?
2. **Xác định consumer:** ai validate, ai deserialize, ai lưu và ai chuyển tiếp?
3. **Chọn giả định:** closed-world, open-world hay chỉ mở một namespace?
4. **Khai báo field đã biết:** kiểu, required, default và constraint.
5. **Định nghĩa unknown policy:** reject, preserve, ignore hay collect.
6. **Nếu mở, giới hạn phần mở:** additionalProperties schema, patternProperties, propertyNames hoặc extension object.
7. **Nếu dùng composition:** hiểu phạm vi additionalProperties và cân nhắc unevaluatedProperties ở dialect phù hợp.
8. **Tách validation khỏi transformation:** xác định nơi parser/binder lọc hoặc giữ dữ liệu.
9. **Đánh giá bảo mật:** mass assignment, quyền, dữ liệu nhạy cảm, kích thước và độ sâu.
10. **Lập kế hoạch schema evolution:** thêm, deprecate, migrate và xóa field theo rollout.
11. **Kiểm thử producer-consumer:** payload cũ/mới, field lạ, serialization round-trip và lỗi.
12. **Quan sát:** đo unknown field, lỗi schema và consumer lệch phiên bản mà không lộ payload nhạy cảm.

## Ghi nhớ

Schema đóng từ chối thuộc tính ngoài hợp đồng; schema mở cho phép thuộc tính chưa biết theo chính sách đã chọn. Trong JSON Schema, additionalProperties áp dụng trong phạm vi schema object hiện tại, patternProperties mở theo quy tắc tên, propertyNames kiểm tra tên, còn unevaluatedProperties giúp đóng object sau khi các schema thành phần đã đánh giá thuộc tính. Validation không tự xóa dữ liệu: reject, preserve, ignore và collect là những chính sách xử lý riêng của parser hoặc ứng dụng. Hãy chọn chính sách theo loại dữ liệu, bảo vệ command và cấu hình bằng allow-list khi cần, mở rộng event có kiểm soát, và kiểm thử tương thích giữa các phiên bản producer/consumer.
