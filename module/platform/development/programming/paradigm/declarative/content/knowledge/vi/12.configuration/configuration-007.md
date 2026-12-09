# Kiểm tra schema và báo lỗi cấu hình trước khi chạy

Trong hệ thống khai báo, tệp cấu hình mô tả trạng thái hoặc hành vi mong muốn: dịch vụ cần chạy với tên nào, bao nhiêu bản sao, dùng image nào, mở cổng nào và áp dụng chính sách nào. Engine hoặc ứng dụng đọc cấu hình rồi diễn giải nó để thực hiện công việc. Nếu cấu hình sai, lỗi có thể chỉ xuất hiện khi ứng dụng đã khởi động, tài nguyên đã được tạo một phần hoặc một tác vụ đã bắt đầu.

Kiểm tra cấu hình trước khi chạy giúp phát hiện lỗi sớm, trả thông báo rõ ràng và ngăn một đặc tả không hợp lệ đi vào giai đoạn thực thi. Một quy trình tốt phân biệt cú pháp, schema, quy tắc nghiệp vụ và điều kiện môi trường. Mỗi lớp trả lời một câu hỏi khác nhau; không nên coi việc parser đọc được YAML là bằng chứng cấu hình đã đúng.

## 1. Vì sao cần kiểm tra cấu hình trước khi thực thi?

Hãy xem cấu hình dịch vụ:

```yaml
service:
  name: catalog
  image: registry.example.com/catalog:v2
  replicas: 3
  port: 8080
  strategy: RollingUpdate
```

Ứng dụng có thể mong đợi `replicas` là số nguyên từ 1 đến 20, `port` nằm trong khoảng cổng hợp lệ và `strategy` chỉ nhận một số giá trị được hỗ trợ. Nếu người viết nhập `replicas: three`, parser YAML vẫn có thể đọc giá trị `three` như một chuỗi. Cấu trúc YAML hợp lệ, nhưng kiểu dữ liệu không đúng hợp đồng của ứng dụng.

Nếu không kiểm tra sớm, lỗi có thể xuất hiện ở nhiều thời điểm bất tiện:

- Ứng dụng khởi động rồi mới phát hiện thiếu trường bắt buộc.
- Một controller tạo một phần tài nguyên rồi thất bại khi xử lý trường không hợp lệ.
- Một pipeline triển khai cập nhật một số môi trường nhưng thất bại ở môi trường khác.
- Một tác vụ nền chạy với giá trị mặc định ngoài ý muốn.
- Người vận hành nhận thông báo lỗi chung chung như “invalid configuration” mà không biết trường nào sai.

Kiểm tra trước khi chạy tạo ra một cổng xác nhận: chỉ cấu hình vượt qua các quy tắc cần thiết mới được chuyển sang bước khởi tạo, triển khai hoặc thay đổi trạng thái bên ngoài.

## 2. Các lớp kiểm tra cấu hình

Một quy trình kiểm tra thường có nhiều lớp. Mỗi lớp phát hiện một nhóm lỗi riêng.

| Lớp | Câu hỏi cần trả lời | Ví dụ lỗi |
| --- | --- | --- |
| Phân tích cú pháp | Tệp có thể được đọc thành cấu trúc dữ liệu không? | YAML thụt lề sai, JSON thiếu dấu phẩy. |
| Schema | Cấu trúc, trường, kiểu và giá trị có đúng hợp đồng không? | Thiếu `image`, `replicas` là chuỗi, trường `repilcas` không được biết. |
| Ngữ nghĩa nghiệp vụ | Các trường có nhất quán với nhau và hợp lệ theo quy tắc ứng dụng không? | `minReplicas` lớn hơn `maxReplicas`, chế độ TLS bật nhưng thiếu chứng thư. |
| Chính sách môi trường | Cấu hình có được phép trong môi trường đích không? | Production cho phép debug, image đến từ registry không được phê duyệt. |
| Kiểm tra runtime | Các phụ thuộc bên ngoài có sẵn và có thể sử dụng không? | Không kết nối được database, thiếu quyền hoặc hết quota. |

Schema validation thường tập trung vào hình dạng và kiểu của dữ liệu. Các quy tắc liên quan nhiều trường, môi trường hoặc tài nguyên bên ngoài có thể cần lớp kiểm tra bổ sung.

### 2.1. Phân tích cú pháp không phải xác thực schema

Parser YAML hoặc JSON chỉ kiểm tra văn bản có phù hợp ngữ pháp của định dạng hay không và chuyển nó thành cấu trúc dữ liệu. Parser không tự biết ứng dụng cần trường `replicas`, không biết số bản sao tối đa là bao nhiêu và không hiểu `RollingUpdate` có phải chiến lược được hỗ trợ hay không.

Ví dụ YAML sau có thể hợp lệ về cú pháp:

```yaml
service:
  name: catalog
  replicas: "three"
  repilcas: 3
```

Nhưng nó có hai lỗi schema: `replicas` có kiểu chuỗi thay vì số nguyên và `repilcas` có thể là lỗi chính tả của một trường không được khai báo.

### 2.2. Schema không thay thế quy tắc nghiệp vụ

Schema có thể xác nhận `minReplicas` và `maxReplicas` đều là số nguyên dương. Tuy nhiên, JSON Schema chuẩn không có từ khóa tổng quát để so sánh trực tiếp giá trị của hai thuộc tính tùy ý như `minReplicas <= maxReplicas`. Quan hệ số học liên trường này thường cần validator nghiệp vụ riêng hoặc một phần mở rộng của công cụ.

Ví dụ, hai trường đều đúng kiểu nhưng cấu hình vẫn mâu thuẫn:

```yaml
autoscaling:
  enabled: true
  minReplicas: 12
  maxReplicas: 4
```

Ứng dụng cần báo rằng giới hạn nhỏ nhất không thể lớn hơn giới hạn lớn nhất. Đây là lỗi quan hệ giữa các giá trị, không phải lỗi cú pháp YAML.

## 3. Schema mô tả hợp đồng cấu hình

Schema là mô tả có cấu trúc về dữ liệu được chấp nhận. Tùy hệ sinh thái, schema có thể định nghĩa:

- Kiểu dữ liệu: object, array, string, number, integer, boolean hoặc null.
- Trường bắt buộc và trường tùy chọn.
- Tập giá trị cho phép (`enum`, `const`).
- Giới hạn số học, độ dài chuỗi và số lượng phần tử.
- Mẫu chuỗi (`pattern`) và định dạng được validator hỗ trợ.
- Cấu trúc lồng nhau và kiểu của từng phần tử.
- Trường bổ sung có được phép hay không.
- Điều kiện giữa các trường và tham chiếu đến định nghĩa khác.

Schema có thể được dùng trong IDE để gợi ý và kiểm tra khi soạn tệp, trong CI để chặn cấu hình sai, hoặc khi ứng dụng khởi động để xác thực cấu hình trước khi sử dụng.

### 3.1. Ví dụ JSON Schema

YAML là định dạng văn bản; sau khi parse, cấu hình có thể được xác thực theo JSON Schema nếu parser và validator chuyển nó thành mô hình dữ liệu tương thích. Schema dưới đây dùng JSON Schema Draft 2020-12:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://example.com/schemas/service-config.json",
  "type": "object",
  "properties": {
    "service": {
      "type": "object",
      "properties": {
        "name": {
          "type": "string",
          "minLength": 1
        },
        "image": {
          "type": "string",
          "minLength": 1
        },
        "replicas": {
          "type": "integer",
          "minimum": 1,
          "maximum": 20
        },
        "port": {
          "type": "integer",
          "minimum": 1,
          "maximum": 65535
        },
        "strategy": {
          "enum": ["RollingUpdate", "Recreate"]
        }
      },
      "required": ["name", "image", "replicas", "port", "strategy"],
      "additionalProperties": false
    }
  },
  "required": ["service"],
  "additionalProperties": false
}
```

Schema quy định cấu hình phải có object `service`; object này phải có đủ năm trường; `replicas` và `port` phải là số nguyên trong giới hạn; `strategy` chỉ được nhận một trong hai giá trị; trường không được khai báo sẽ bị từ chối.

Tệp YAML ở phần đầu bài đáp ứng các điều kiện này. Nếu đổi `replicas` thành `0`, thêm `repilcas`, hoặc bỏ `image`, validator sẽ trả lỗi tương ứng.

### 3.2. `required` và `additionalProperties`

`required` liệt kê các thuộc tính phải có. Nó không tự quy định kiểu của thuộc tính; kiểu được mô tả trong `properties`.

`additionalProperties: false` từ chối trường không xuất hiện trong schema tại phạm vi object đó. Đây là cách hữu ích để phát hiện lỗi chính tả, ví dụ `repilcas`. Tuy nhiên, khi schema được mở rộng theo nhiều nhánh hoặc dùng các cấu trúc như `allOf`, cần hiểu phạm vi đánh giá của `additionalProperties`; trong JSON Schema Draft 2019-09 trở lên, `unevaluatedProperties` có thể phù hợp hơn cho một số cấu trúc kết hợp.

Không nên bật chế độ từ chối mọi trường lạ mà không có kế hoạch phiên bản. Một cấu hình mới được gửi đến validator cũ có thể bị từ chối dù trường mới hợp lệ trong phiên bản ứng dụng mới. Cần bảo đảm schema và ứng dụng cùng hiểu một phiên bản cấu hình.

### 3.3. Kiểu dữ liệu cần được xác định rõ

Trong YAML, các giá trị có thể được parser chuyển thành kiểu khác nhau tùy cú pháp và quy tắc định dạng. Ví dụ:

```yaml
replicas: 3       # số nguyên
enabled: true     # boolean
timeout: "30"    # chuỗi
```

Nếu ứng dụng mong đợi `timeout` là số nguyên, giá trị có dấu nháy có thể bị validator từ chối vì nó là chuỗi. Nên viết cấu hình với kiểu rõ ràng và không dựa vào ép kiểu ngầm của framework.

### 3.4. `format` và mức độ kiểm tra

JSON Schema có từ khóa `format` cho các giá trị như email, URI hoặc ngày giờ. Tùy validator và cấu hình, `format` có thể chỉ đóng vai trò chú thích hoặc được bật thành kiểm tra khẳng định. Nếu tính hợp lệ của format quan trọng với hợp đồng, cần xác nhận validator đang bật hành vi kiểm tra tương ứng.

Một chuỗi có hình thức giống URL cũng chưa chứng minh địa chỉ đó có thể truy cập. Kiểm tra định dạng là kiểm tra cấu trúc; kiểm tra kết nối thuộc lớp runtime.

## 4. Kiểm tra điều kiện giữa các trường

Nhiều cấu hình có các trường chỉ hợp lệ khi đi cùng nhau. Ví dụ, nếu bật TLS thì phải cung cấp đường dẫn chứng thư và khóa; nếu tắt TLS thì các trường này có thể không cần thiết.

```yaml
service:
  name: catalog
  tls:
    enabled: true
    certificateFile: /etc/service/tls.crt
    privateKeyFile: /etc/service/tls.key
```

Schema có thể dùng điều kiện `if`/`then` để yêu cầu hai trường khi `enabled` là `true`. Dưới đây là phần schema minh họa cho object `tls`:

```json
{
  "type": "object",
  "properties": {
    "enabled": { "type": "boolean" },
    "certificateFile": { "type": "string", "minLength": 1 },
    "privateKeyFile": { "type": "string", "minLength": 1 }
  },
  "required": ["enabled"],
  "if": {
    "properties": {
      "enabled": { "const": true }
    },
    "required": ["enabled"]
  },
  "then": {
    "required": ["certificateFile", "privateKeyFile"]
  },
  "additionalProperties": false
}
```

Schema này kiểm tra sự hiện diện của hai trường khi TLS được bật. Nó chưa xác nhận tệp tồn tại, quyền đọc hợp lệ hay chứng thư còn hạn; các kiểm tra đó cần được thực hiện ở lớp phù hợp và tránh tiết lộ nội dung khóa bí mật trong log.

### 4.1. Khi nào cần validator nghiệp vụ?

Một số quy tắc khó hoặc không phù hợp để biểu đạt chỉ bằng schema:

- `startTime` phải trước `endTime` theo múi giờ nghiệp vụ.
- Hai khoảng thời gian không được chồng lấn.
- Tổng tỷ lệ phân bổ phải bằng 100%.
- Một tên tài nguyên phải duy nhất trong một namespace đang tồn tại.
- Giá trị cấu hình phải phù hợp với quota hoặc năng lực của môi trường đích.

Các quy tắc này có thể cần hàm kiểm tra chuyên biệt, truy vấn dữ liệu tham chiếu hoặc kiểm tra chính sách. Hãy đặt chúng ở lớp validation nghiệp vụ và trả lỗi gắn với trường hoặc nhóm trường liên quan.

## 5. Chuẩn hóa giá trị mặc định trước khi sử dụng

Một schema có thể ghi chú giá trị mặc định bằng từ khóa `default`, nhưng theo đặc tả JSON Schema, `default` là annotation; validator không bắt buộc tự chèn giá trị đó vào dữ liệu.

Ví dụ schema có thể mô tả:

```json
{
  "type": "object",
  "properties": {
    "replicas": {
      "type": "integer",
      "minimum": 1,
      "default": 2
    }
  }
}
```

Ứng dụng muốn dùng mặc định 2 bản sao cần có bước áp dụng mặc định rõ ràng. Có thể thực hiện bằng:

1. Parse cấu hình thành cấu trúc dữ liệu.
2. Chuẩn hóa và điền mặc định theo quy tắc ứng dụng.
3. Xác thực cấu hình sau chuẩn hóa.
4. Chuyển sang kiểu cấu hình nội bộ bất biến để sử dụng.

Thứ tự cụ thể có thể khác nếu schema yêu cầu trường bắt buộc và hệ thống áp dụng mặc định trước validation. Điều quan trọng là mặc định phải được áp dụng một cách xác định, có tài liệu và có kiểm thử. Không nên giả định mọi JSON Schema validator đều tự điền `default`.

## 6. Thông báo lỗi phải giúp người dùng sửa được cấu hình

Một validator có thể phát hiện lỗi chính xác nhưng vẫn tạo trải nghiệm kém nếu chỉ trả “validation failed”. Thông báo nên chỉ ra vị trí, giá trị hoặc quy tắc vi phạm và cách sửa.

Ví dụ cấu hình sai:

```yaml
service:
  name: catalog
  image: registry.example.com/catalog:v2
  replicas: "three"
  port: 70000
  stratgey: RollingUpdate
```

Các lỗi có thể được trình bày như sau:

```text
service.replicas: expected integer, received string "three".
  Fix: set replicas to an integer between 1 and 20.

service.port: value 70000 is greater than the maximum 65535.
  Fix: choose a port between 1 and 65535.

service.strategy: required property is missing.
  Fix: add strategy with an allowed value.

service.stratgey: unknown property.
  Possible correction: strategy.
```

Đây là cách trình bày minh họa; validator cụ thể có thể dùng JSON Pointer như `/service/replicas`, mã lỗi hoặc cấu trúc khác. Ứng dụng có thể chuyển lỗi kỹ thuật thành thông báo thân thiện mà vẫn giữ mã lỗi và vị trí gốc để debug.

### 6.1. Các thành phần của một lỗi hữu ích

- **Vị trí:** file, đường dẫn trường, dòng và cột nếu parser cung cấp.
- **Quy tắc:** kiểu, giới hạn, giá trị cho phép hoặc quan hệ bị vi phạm.
- **Giá trị liên quan:** chỉ hiển thị khi không chứa bí mật.
- **Cách khắc phục:** gợi ý giá trị hoặc điều kiện hợp lệ.
- **Mã lỗi ổn định:** giúp IDE, CI và ứng dụng xử lý lỗi nhất quán.

### 6.2. Báo nhiều lỗi trong một lần kiểm tra

Nếu an toàn và có thể thực hiện, validator nên tổng hợp nhiều lỗi độc lập để người dùng sửa trong một lượt. Ví dụ, cùng một tệp có thể sai kiểu `replicas`, sai `port` và thiếu `image`.

Tuy nhiên, không phải lúc nào cũng nên tiếp tục sau lỗi. Nếu parser không thể tạo cấu trúc dữ liệu hoặc một lỗi khiến các bước sau không có ý nghĩa, cần dừng tại lớp đó. Nguyên tắc là báo đủ lỗi có thể xác định đáng tin cậy, không tạo thêm lỗi giả do tiếp tục kiểm tra trên dữ liệu đã hỏng.

### 6.3. Không tiết lộ bí mật trong thông báo lỗi

Cấu hình có thể chứa token, mật khẩu, private key hoặc thông tin kết nối. Không ghi nguyên giá trị nhạy cảm vào log, thông báo CI hoặc báo lỗi trả về cho người dùng. Có thể chỉ nêu đường dẫn trường và loại lỗi, ví dụ `database.password: must be provided`, đồng thời che giá trị nếu cần.

## 7. Ví dụ xác thực cấu hình bằng Java

Sau khi parse YAML/JSON thành object Java, có thể dùng Bean Validation để kiểm tra các điều kiện trên kiểu dữ liệu.

```java
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;

public record ServiceConfig(
    @NotBlank String name,
    @NotBlank String image,
    @Min(1) @Max(20) int replicas,
    @Min(1) @Max(65535) int port
) {}
```

Kiểm tra object:

```java
ValidatorFactory factory = Validation.buildDefaultValidatorFactory();
Validator validator = factory.getValidator();

Set<ConstraintViolation<ServiceConfig>> violations =
    validator.validate(config);

if (!violations.isEmpty()) {
    throw new ConfigurationException(formatErrors(violations));
}
```

Ví dụ giả định đã có provider Bean Validation và object `config` được tạo từ dữ liệu đã parse. `formatErrors` là hàm của ứng dụng để chuyển các vi phạm thành thông báo phù hợp. Cần đóng `ValidatorFactory` khi vòng đời ứng dụng yêu cầu; trong ứng dụng dài hạn, validator thường được khởi tạo và quản lý theo vòng đời container.

Bean Validation phù hợp với ràng buộc trên thuộc tính và một số quy tắc liên thuộc tính qua class-level constraint. Nó không thay thế hoàn toàn schema của định dạng cấu hình: schema còn mô tả trường nào được phép xuất hiện, cấu trúc lồng nhau và có thể hỗ trợ IDE trước khi ứng dụng chạy.

## 8. Kiểm tra chính sách theo môi trường

Một cấu hình có thể hợp lệ về schema nhưng không được phép ở môi trường cụ thể.

Ví dụ:

- `debug: true` có thể được phép trong môi trường phát triển nhưng bị cấm ở production.
- Image phải đến từ registry đã phê duyệt.
- Production cần tối thiểu hai bản sao.
- Dịch vụ không được mở cổng quản trị ra mạng công cộng.
- Một tính năng chỉ được bật khi môi trường đã cài thành phần phụ thuộc.

Những quy tắc này thuộc policy validation. Có thể dùng bộ kiểm tra chính sách riêng hoặc một policy engine để mô tả điều kiện được phép. Khi chính sách phụ thuộc môi trường, cần nêu rõ môi trường đích và phiên bản policy được áp dụng.

Không nên nhồi mọi quy tắc môi trường vào một schema chung nếu điều đó khiến schema trở nên khó hiểu hoặc không thể tái sử dụng. Schema xác định cấu trúc hợp lệ; policy xác định cấu hình nào được phép trong ngữ cảnh cụ thể.

## 9. Kiểm tra trước khi áp dụng trạng thái mong muốn

Trong hệ thống desired state, cấu hình là đặc tả trạng thái đích. Controller thường so sánh trạng thái hiện tại với trạng thái mong muốn rồi thực hiện thay đổi để đưa hệ thống về trạng thái đích.

Quy trình nên tách việc xác thực khỏi việc áp dụng:

```text
Tệp cấu hình
     |
     v
Parse YAML / JSON
     |
     v
Normalize và áp dụng defaults
     |
     v
Schema validation
     |
     v
Semantic validation
     |
     v
Policy validation
     |
     v
Kiểm tra phụ thuộc cần thiết
     |
     v
Chấp nhận đặc tả
     |
     v
Apply / Reconcile desired state
```

Nếu một lớp xác thực thất bại, không chuyển cấu hình đó sang bước có tác dụng phụ. Điều này giúp tránh trạng thái cập nhật dở dang do lỗi có thể phát hiện trước.

### 9.1. Validation không đồng nghĩa với readiness

Một cấu hình vượt qua schema và policy vẫn có thể không triển khai thành công. Ví dụ, image hợp lệ về định dạng nhưng registry không truy cập được; tên database hợp lệ nhưng máy chủ đang tắt; cổng nằm trong giới hạn nhưng đã bị tiến trình khác chiếm.

Do đó, hãy phân biệt:

- **Valid:** cấu hình tuân thủ hợp đồng dữ liệu và quy tắc được kiểm tra.
- **Accepted:** hệ thống chấp nhận đặc tả để xử lý.
- **Applied:** thay đổi đã được gửi hoặc thực hiện.
- **Ready/Converged:** trạng thái thực tế đã đạt điều kiện sẵn sàng hoặc trạng thái đích.

Một controller có thể tiếp tục chạy vòng lặp reconciliation sau khi cấu hình được chấp nhận. Việc controller còn chạy không có nghĩa cấu hình sai; nó có thể đang chờ tài nguyên hoặc tiếp tục theo dõi sai lệch.

### 9.2. Dry-run và preflight

Nếu nền tảng hỗ trợ, chế độ dry-run hoặc preflight có thể kiểm tra cấu hình và dự đoán thay đổi mà không áp dụng chúng. Đây là cách hữu ích trong CI và quy trình review. Tuy nhiên, dry-run chỉ xác nhận những gì công cụ có thể kiểm tra tại thời điểm đó; nó không bảo đảm mọi phụ thuộc sẽ sẵn sàng khi triển khai thật.

## 10. Quản lý phiên bản schema

Schema là một phần của hợp đồng giữa người viết cấu hình và ứng dụng. Khi cấu hình phát triển, cần quản lý tương thích.

### 10.1. Phiên bản cấu hình và phiên bản schema

Có thể thêm trường phiên bản trong cấu hình:

```yaml
apiVersion: platform.example/v1
service:
  name: catalog
  image: registry.example.com/catalog:v2
  replicas: 3
  port: 8080
  strategy: RollingUpdate
```

`apiVersion` mô tả phiên bản hợp đồng cấu hình mà ứng dụng hiểu. Nó khác với `$schema` trong JSON Schema, vốn xác định phiên bản đặc tả JSON Schema dùng để diễn giải chính tệp schema.

### 10.2. Thay đổi tương thích và không tương thích

Một số thay đổi thường dễ tương thích hơn:

- Thêm trường tùy chọn có mặc định hợp lý.
- Thêm một giá trị enum mới nếu mọi consumer có thể xử lý giá trị đó an toàn.
- Nới một giới hạn mà ứng dụng cũ vẫn xử lý đúng.

Một số thay đổi có thể phá tương thích:

- Đổi tên hoặc xóa trường.
- Đổi kiểu từ chuỗi sang số nguyên.
- Thêm trường bắt buộc mà cấu hình cũ chưa có.
- Thu hẹp miền giá trị hoặc bỏ một giá trị enum đang được sử dụng.
- Thay đổi ý nghĩa mặc định.

Tính tương thích còn phụ thuộc cách consumer xử lý trường lạ và giá trị không nhận diện. Cần kiểm tra cả schema lẫn mã ứng dụng.

### 10.3. Chiến lược nâng cấp

Một quy trình nâng cấp an toàn có thể gồm:

1. Giới thiệu schema mới và bộ chuyển đổi từ phiên bản cũ nếu cần.
2. Cho ứng dụng đọc phiên bản cấu hình được hỗ trợ.
3. Phát cảnh báo cho cấu hình cũ trước khi loại bỏ hỗ trợ.
4. Chuyển đổi cấu hình và kiểm tra kết quả bằng schema mới.
5. Chỉ xóa đường tương thích khi các consumer đã chuyển đổi.

Không nên âm thầm diễn giải lại một trường cũ với ý nghĩa mới; điều đó có thể làm thay đổi trạng thái hệ thống mà không tạo lỗi rõ ràng.

## 11. Đưa kiểm tra schema vào CI và quy trình phát triển

Kiểm tra cấu hình nên được thực hiện càng gần nơi người viết tạo hoặc sửa cấu hình càng tốt.

Các điểm tích hợp thường gặp:

- **IDE/editor:** dùng schema để gợi ý trường, kiểu và giá trị được phép ngay khi soạn.
- **Pre-commit:** kiểm tra cú pháp và schema trước khi commit.
- **CI:** xác thực mọi tệp cấu hình thay đổi, chặn merge hoặc phát hành khi có lỗi.
- **Startup validation:** ứng dụng kiểm tra cấu hình cuối cùng trước khi mở cổng, tạo worker hoặc kết nối với hệ thống ngoài.
- **Deployment preflight:** kiểm tra schema, policy và một số điều kiện môi trường trước khi áp dụng.

Ví dụ lệnh cụ thể phụ thuộc công cụ được chọn. Dù dùng JSON Schema validator, công cụ kiểm tra YAML hay bộ xác thực của nền tảng, pipeline nên trả exit code khác 0 khi cấu hình không hợp lệ và đưa ra vị trí lỗi có thể hành động.

### 11.1. Kiểm tra đúng phiên bản schema

CI cần biết mỗi tệp cấu hình thuộc phiên bản nào và dùng đúng schema tương ứng. Nếu dùng schema mới nhất cho mọi tệp mà không xét `apiVersion`, có thể từ chối cấu hình cũ hợp lệ hoặc chấp nhận một trường mà ứng dụng đích không hiểu.

### 11.2. Kiểm tra nhiều môi trường

Nếu có cấu hình base và phần override cho development, staging, production, cần xác thực cấu hình sau khi hợp nhất theo đúng thứ tự precedence. Kiểm tra riêng từng tệp nguồn không đủ nếu kết quả hợp nhất mới là cấu hình ứng dụng thực sự nhận được.

### 11.3. Tránh phụ thuộc vào máy của người viết

Dùng cùng phiên bản validator, schema và quy tắc chuẩn hóa trong IDE, CI và môi trường chạy. Nếu mỗi môi trường áp dụng default hoặc ép kiểu khác nhau, một cấu hình có thể vượt qua kiểm tra ở máy cá nhân nhưng thất bại khi triển khai.

## 12. Kiểm thử schema và bộ xác thực

Schema cũng là mã có thể có lỗi. Cần kiểm thử cả schema lẫn cấu hình.

### 12.1. Bộ cấu hình hợp lệ

Chuẩn bị cấu hình đại diện cho các chế độ được hỗ trợ: tối thiểu, đầy đủ, tùy chọn được bật/tắt và các phiên bản tương thích. Xác nhận validator chấp nhận chúng.

### 12.2. Bộ cấu hình không hợp lệ

Mỗi quy tắc quan trọng nên có ít nhất một ví dụ vi phạm:

- Thiếu trường bắt buộc.
- Sai kiểu dữ liệu.
- Giá trị ngoài giới hạn.
- Giá trị không nằm trong enum.
- Có trường lạ.
- Vi phạm quan hệ giữa các trường.
- Vi phạm policy theo môi trường.

Kiểm tra rằng validator từ chối cấu hình và thông báo chỉ ra đúng đường dẫn cùng quy tắc.

### 12.3. Kiểm thử tương thích schema

Khi thay schema, chạy lại bộ cấu hình cũ và mới. Xác nhận thay đổi không vô tình loại cấu hình đang được hỗ trợ. Nếu có bước migration, kiểm tra rằng đầu ra của migration vượt qua schema đích và giữ nguyên ý nghĩa nghiệp vụ.

### 12.4. Kiểm thử lỗi không làm phát sinh tác dụng phụ

Với kiểm thử tích hợp, dùng cấu hình sai và xác nhận ứng dụng dừng trước khi tạo tài nguyên, mở listener hoặc thực hiện cập nhật bên ngoài. Đây là kiểm tra quan trọng cho yêu cầu “báo lỗi cấu hình trước khi chạy”.

## 13. Những hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu chính xác hơn |
| --- | --- |
| YAML parse thành công nghĩa là cấu hình đúng. | Parser chỉ kiểm tra cú pháp; schema và các lớp sau kiểm tra hợp đồng. |
| Schema xác nhận được mọi quy tắc nghiệp vụ. | Quy tắc liên trường, môi trường và tài nguyên ngoài có thể cần validator riêng. |
| `default` trong JSON Schema luôn tự điền giá trị. | `default` là annotation; ứng dụng hoặc validator có cấu hình riêng mới áp dụng giá trị. |
| Trường lạ luôn nên được bỏ qua. | Từ chối trường lạ có thể phát hiện lỗi chính tả; cần quản lý phiên bản để không phá tương thích. |
| Cấu hình hợp lệ chắc chắn triển khai thành công. | Schema không chứng minh phụ thuộc bên ngoài sẵn sàng hoặc đủ quyền. |
| Dry-run bảo đảm triển khai thật thành công. | Dry-run chỉ kiểm tra những gì công cụ có thể xác nhận tại thời điểm chạy. |
| Có lỗi thì chỉ cần trả “invalid config”. | Thông báo cần vị trí, quy tắc và gợi ý sửa phù hợp. |
| Ghi toàn bộ cấu hình vào log giúp debug dễ hơn. | Cấu hình có thể chứa bí mật; cần che hoặc loại giá trị nhạy cảm. |

## 14. Quy trình thiết kế kiểm tra cấu hình

Khi xây dựng hệ thống đọc cấu hình khai báo, hãy xác định rõ:

1. **Định dạng và parser:** YAML, JSON, TOML hay định dạng khác; xử lý duplicate key và lỗi cú pháp ra sao?
2. **Schema:** trường nào bắt buộc, kiểu gì, miền giá trị nào, trường lạ có được phép không?
3. **Mặc định và chuẩn hóa:** giá trị mặc định được áp dụng ở đâu, có xác định và kiểm thử được không?
4. **Ngữ nghĩa liên trường:** những điều kiện nào cần kiểm tra ngoài schema?
5. **Policy:** quy tắc nào phụ thuộc môi trường hoặc quyền hạn?
6. **Runtime preflight:** phụ thuộc bên ngoài nào cần kiểm tra trước khi apply?
7. **Báo lỗi:** đường dẫn, mã lỗi, thông điệp, gợi ý sửa và bảo vệ bí mật được xử lý thế nào?
8. **Phiên bản:** schema nào áp dụng cho từng cấu hình và cách nâng cấp ra sao?
9. **Tích hợp:** IDE, CI, startup và deployment có dùng cùng quy tắc không?
10. **Ranh giới tác dụng phụ:** xác thực thất bại có chắc chắn ngăn việc apply hoặc khởi chạy không?

## Kết luận

Kiểm tra schema trước khi chạy giúp biến cấu hình thành một hợp đồng có thể xác thực thay vì chỉ là tệp văn bản mà ứng dụng hy vọng đọc đúng. Parser xác nhận cú pháp; schema kiểm tra cấu trúc, kiểu và giới hạn; validator nghiệp vụ kiểm tra quan hệ giữa các trường; policy kiểm tra điều kiện theo môi trường; runtime preflight kiểm tra các phụ thuộc cần thiết.

Thông báo lỗi cần chỉ ra vị trí và cách sửa, đồng thời bảo vệ giá trị bí mật. Schema và ứng dụng phải được quản lý phiên bản cùng nhau, còn các giá trị mặc định cần được áp dụng một cách tường minh. Khi mọi lớp kiểm tra hoàn tất trước bước apply hoặc khởi chạy, hệ thống có thể từ chối cấu hình sai sớm, tránh tác dụng phụ không cần thiết và giúp người vận hành sửa đúng vấn đề.
