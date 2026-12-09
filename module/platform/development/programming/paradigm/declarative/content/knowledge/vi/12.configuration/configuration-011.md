# Khi cấu hình phát triển thành một ngôn ngữ cần hợp đồng rõ ràng

Một file cấu hình ban đầu có thể chỉ là vài cặp tên và giá trị. Khi hệ thống lớn dần, cấu hình bắt đầu có kiểu dữ liệu, cấu trúc lồng nhau, mặc định, tham chiếu, biểu thức, quy tắc tương thích và nhiều môi trường triển khai. Lúc đó, cấu hình không còn là một ghi chú đơn giản: nó trở thành một ngôn ngữ khai báo mà ứng dụng phải đọc, kiểm tra, diễn giải và duy trì theo một hợp đồng rõ ràng.

Một hợp đồng cấu hình tốt trả lời được những câu hỏi như: trường nào được phép xuất hiện, kiểu dữ liệu là gì, trường nào bắt buộc, giá trị nào hợp lệ, mặc định được áp dụng lúc nào, hai nguồn cấu hình kết hợp ra sao, lỗi được báo ở đâu và phiên bản mới có đọc được file cũ không.

Bài viết xem cấu hình như một ngôn ngữ nhỏ trong hệ thống khai báo. Ta sẽ phân biệt cú pháp, schema và ngữ nghĩa; thiết kế kiểu và validation; xử lý defaults, merge, environment và secrets; rồi bàn về versioning, migration, kiểm thử và ranh giới giữa khai báo với thực thi.

## 1. Từ file tham số đến ngôn ngữ cấu hình

Một cấu hình đơn giản:

~~~yaml
service:
  name: catalog
  replicas: 3
  enabled: true
~~~

Thoạt nhìn, đây chỉ là dữ liệu. Nhưng ứng dụng phải biết:

- service là một object có những trường nào.
- name có phải chuỗi không và có được để trống không.
- replicas có phải số nguyên dương không.
- enabled có phải Boolean không.
- Nếu replicas bị bỏ qua thì dùng giá trị nào.
- Trường không được khai báo có bị từ chối hay được bỏ qua.
- Cấu hình có thể tham chiếu biến môi trường hay file secret không.
- Giá trị có ý nghĩa gì đối với runtime.

Những quy tắc này tạo thành hợp đồng của ngôn ngữ cấu hình.

### 1.1. Cấu hình mô tả điều gì?

Trong lập trình khai báo, cấu hình thường mô tả một trong các loại thông tin:

- **Tham số:** timeout, port, số lượng worker.
- **Cấu trúc:** thành phần nào tồn tại và quan hệ giữa chúng.
- **Chính sách:** giới hạn truy cập, retry, retention.
- **Trạng thái mong muốn:** số replica, tài nguyên cần có, tính năng cần bật.
- **Quy tắc xử lý:** điều kiện, mapping hoặc biểu thức mà hệ thống sẽ diễn giải.

Người viết khai báo giá trị hoặc điều kiện; chương trình đọc cấu hình quyết định cách kiểm tra và thực hiện chúng.

### 1.2. Vì sao cần hợp đồng?

Nếu không có hợp đồng, cùng một file có thể được hai phiên bản ứng dụng hiểu khác nhau. Một trường bị viết sai có thể âm thầm bị bỏ qua; một chuỗi có thể bị chuyển thành số theo quy tắc không mong muốn; một default có thể được áp dụng ở nhiều tầng và tạo kết quả khó đoán.

Hợp đồng giúp:

- Xác định đầu vào hợp lệ.
- Phát hiện lỗi sớm và chỉ đúng vị trí.
- Giữ hành vi nhất quán giữa môi trường.
- Tách dữ liệu cấu hình khỏi logic ứng dụng.
- Quản lý thay đổi và tương thích phiên bản.
- Tạo tài liệu và công cụ hỗ trợ từ schema.

## 2. Ba tầng: cú pháp, schema và ngữ nghĩa

Một ngôn ngữ cấu hình nên được xem xét qua ba tầng khác nhau.

### 2.1. Cú pháp (syntax)

Cú pháp quy định cách văn bản được viết và phân tích thành cấu trúc dữ liệu.

Ví dụ YAML:

~~~yaml
server:
  host: 127.0.0.1
  port: 8080
~~~

Parser YAML kiểm tra thụt lề, dấu hai chấm, chuỗi, danh sách và các cấu trúc theo quy tắc YAML. Một file sai cú pháp có thể không được parse thành object.

### 2.2. Schema và kiểu dữ liệu

Schema quy định cấu trúc và giới hạn dữ liệu:

- server phải là object.
- host phải là string.
- port phải là integer.
- port nằm trong khoảng hợp lệ.
- một số trường là bắt buộc.
- trường bổ sung có thể bị từ chối.

Một file có cú pháp YAML hợp lệ vẫn có thể sai schema. Ví dụ port có giá trị là chuỗi văn bản thay vì số nguyên.

### 2.3. Ngữ nghĩa (semantics)

Ngữ nghĩa giải thích giá trị cấu hình có ý nghĩa gì đối với ứng dụng.

Ví dụ:

- port = 8080 nghĩa là ứng dụng lắng nghe trên cổng 8080.
- replicas = 3 nghĩa là hệ thống mong muốn duy trì ba bản sao.
- timeout = 5s nghĩa là một thao tác được phép chờ tối đa năm giây theo định nghĩa của thành phần sử dụng.

Schema có thể xác nhận timeout là chuỗi hợp lệ, nhưng chỉ tài liệu ngữ nghĩa mới nói rõ đơn vị, phạm vi áp dụng và hành vi khi hết thời gian.

~~~mermaid
flowchart TD
    A["Văn bản cấu hình"] --> B["Parser: kiểm tra cú pháp"]
    B --> C["Dữ liệu có cấu trúc"]
    C --> D["Schema: kiểm tra kiểu và hình dạng"]
    D --> E["Giá trị đã chuẩn hóa"]
    E --> F["Semantic validation"]
    F --> G["Cấu hình hiệu lực"]
    G --> H["Ứng dụng / controller diễn giải"]
~~~

Không nên gộp ba tầng thành một thông báo “config invalid”. Mỗi tầng có nguyên nhân và cách sửa khác nhau.

## 3. Chọn định dạng không đồng nghĩa chọn ngữ nghĩa

YAML, JSON và TOML là các định dạng biểu diễn dữ liệu. Chúng có cú pháp và đặc điểm khác nhau, nhưng bản thân định dạng không tự định nghĩa ý nghĩa nghiệp vụ của trường.

| Định dạng | Đặc điểm | Phù hợp khi |
|---|---|---|
| JSON | Cấu trúc rõ, dễ trao đổi giữa hệ thống, không có comment trong chuẩn JSON cơ bản | API, file cấu hình máy đọc |
| YAML | Dễ đọc, hỗ trợ cấu trúc lồng nhau và comment | Manifest, cấu hình vận hành |
| TOML | Cú pháp gọn cho section và giá trị có kiểu | Cấu hình ứng dụng, công cụ phát triển |
| HCL | Cú pháp biểu đạt cấu hình và biểu thức, hỗ trợ block và argument | Hạ tầng khai báo, DSL cấu hình |

Định dạng quyết định cách biểu diễn. Schema và tài liệu hợp đồng quyết định dữ liệu nào hợp lệ. Runtime quyết định dữ liệu đó được dùng thế nào.

### 3.1. Một giá trị có thể khác kiểu giữa các định dạng

Ví dụ YAML:

~~~yaml
enabled: true
port: 8080
name: catalog
~~~

Trong JSON:

~~~json
{
  "enabled": true,
  "port": 8080,
  "name": "catalog"
}
~~~

Cả hai biểu diễn Boolean, number và string. Tuy nhiên, parser và quy tắc ép kiểu của từng định dạng có thể khác. Không nên dựa vào cách YAML tự phân loại scalar cho những giá trị dễ nhập nhằng; hãy dùng schema và kiểu dữ liệu rõ ràng.

### 3.2. Định dạng có thể hỗ trợ tính năng làm thay đổi bề mặt ngôn ngữ

Một số parser YAML hỗ trợ anchor, alias hoặc tag mở rộng. Một số cấu hình còn có template hoặc biểu thức riêng. Những tính năng này làm tăng sức biểu đạt nhưng cũng tăng độ phức tạp khi review, validate và bảo mật.

Hãy quyết định rõ tính năng nào thuộc hợp đồng được hỗ trợ. Không phải mọi cú pháp mà thư viện parser chấp nhận đều nên được xem là cú pháp hợp lệ của ứng dụng.

## 4. Thiết kế schema: trường, kiểu và tính bắt buộc

Schema là mô tả máy đọc được về hình dạng dữ liệu. Nó có thể xác định:

- Object, array, string, number, integer, Boolean hoặc null.
- Trường bắt buộc.
- Giá trị tối thiểu/tối đa.
- Độ dài chuỗi.
- Tập giá trị cho phép.
- Cấu trúc lồng nhau.
- Mẫu định dạng như email, URI hoặc thời lượng.
- Trường bổ sung có được phép hay không.

Ví dụ JSON Schema ở mức cơ bản:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "additionalProperties": false,
  "required": ["service"],
  "properties": {
    "service": {
      "type": "object",
      "additionalProperties": false,
      "required": ["name", "replicas"],
      "properties": {
        "name": {
          "type": "string",
          "minLength": 1
        },
        "replicas": {
          "type": "integer",
          "minimum": 1,
          "maximum": 20
        },
        "enabled": {
          "type": "boolean",
          "default": true
        }
      }
    }
  }
}
~~~

Schema này mô tả service là object, yêu cầu name và replicas, giới hạn replicas từ 1 đến 20, và ghi metadata default true cho enabled. Theo JSON Schema, keyword default là annotation; validator không bắt buộc tự chèn giá trị này vào dữ liệu. Ứng dụng hoặc bước chuẩn hóa phải chủ động materialize default nếu muốn runtime nhận giá trị true khi trường bị bỏ qua.

### 4.1. Required khác với non-null

Trường bắt buộc phải xuất hiện không đồng nghĩa giá trị null được chấp nhận.

Ví dụ:

~~~json
{
  "type": "object",
  "required": ["region"],
  "properties": {
    "region": {
      "type": "string"
    }
  }
}
~~~

region phải xuất hiện và phải là string. Giá trị null không hợp lệ vì null không phải string. Nếu schema cho phép null, phải khai báo union type hoặc cấu trúc tương ứng theo phiên bản JSON Schema.

### 4.2. Unknown fields: strict hay permissive?

Có hai chính sách thường gặp:

- **Strict:** từ chối trường không được schema khai báo.
- **Permissive:** cho phép trường bổ sung hoặc bỏ qua trường không nhận diện.

Strict giúp phát hiện lỗi chính tả như replica thay vì replicas. Permissive hữu ích khi nhiều phiên bản hoặc plugin mở rộng cấu hình, nhưng có thể che giấu lỗi đánh máy.

Một cách cân bằng là strict ở phần lõi và cho phép extension có namespace rõ ràng:

~~~yaml
service:
  name: catalog
extensions:
  monitoring.example.com:
    scrape_interval: 15s
~~~

Hợp đồng cần xác định ai được phép định nghĩa extension, cách validate extension và cách tránh xung đột tên.

## 5. Defaults và giá trị tường minh

Default là giá trị hệ thống dùng khi người viết không cung cấp trường. Default giúp cấu hình ngắn gọn nhưng có thể gây bất ngờ nếu được áp dụng không nhất quán.

Ví dụ:

~~~yaml
server:
  host: 0.0.0.0
  port: 8080
~~~

Nếu timeout không được khai báo, ứng dụng có thể dùng 5 giây. Nhưng cần nói rõ:

- Default nằm trong schema, parser, ứng dụng hay controller?
- Default được áp dụng trước hay sau merge?
- Người dùng có thể đặt null để bỏ default không?
- Khi default thay đổi ở phiên bản mới, cấu hình cũ có đổi hành vi không?

### 5.1. Phân biệt absent, null và empty

Ba trạng thái này không nên bị nhập làm một:

| Trạng thái | Ví dụ | Ý nghĩa có thể có |
|---|---|---|
| Absent | Không có trường timeout | Dùng default hoặc kế thừa |
| Null | timeout: null | Không cấu hình, xóa giá trị hoặc không hợp lệ |
| Empty | timeout: "" hoặc list rỗng | Giá trị rỗng có ý nghĩa riêng hoặc không hợp lệ |

Schema và ứng dụng cần định nghĩa rõ từng trường. Ví dụ danh sách middleware rỗng có thể nghĩa là tắt tất cả middleware, trong khi absent có thể nghĩa là dùng danh sách mặc định.

### 5.2. Default có thể làm thay đổi hành vi giữa phiên bản

Nếu phiên bản 1 mặc định timeout 5 giây và phiên bản 2 đổi thành 30 giây, file cấu hình không thay đổi nhưng hành vi runtime thay đổi.

Default vì vậy là một phần của hợp đồng phiên bản. Thay đổi default cần được review như thay đổi hành vi, có ghi chú phát hành và kiểm thử tương thích.

### 5.3. Nên materialize default ở một điểm xác định

Đặc biệt với JSON Schema, keyword default không tự thay đổi instance được validate. Nó cung cấp thông tin cho tài liệu hoặc công cụ; việc chèn giá trị là trách nhiệm của ứng dụng hay một bước xử lý riêng. Một validator có extension tự động chèn default là hành vi riêng của công cụ, không nên giả định mọi validator đều làm như vậy.

Một cách triển khai dễ kiểm soát:

1. Parse dữ liệu gốc.
2. Validate những gì người dùng đã khai báo.
3. Áp dụng default theo một chính sách duy nhất.
4. Tạo cấu hình chuẩn hóa (normalized/effective config).
5. Validate lại các bất biến cần thiết.
6. Chuyển cấu hình chuẩn hóa cho runtime.

Khi đó, các thành phần phía sau không phải tự suy đoán default riêng.

## 6. Validation nhiều tầng

Một cấu hình hợp lệ về cú pháp và schema vẫn có thể sai về nghiệp vụ hoặc môi trường.

### 6.1. Syntax validation

Kiểm tra văn bản có parse được không:

- YAML có thụt lề đúng không?
- JSON có dấu phẩy và dấu ngoặc đúng không?
- TOML có section hợp lệ không?

### 6.2. Schema validation

Kiểm tra cấu trúc và kiểu:

- Trường bắt buộc có xuất hiện không?
- Kiểu dữ liệu có đúng không?
- Số lượng có trong giới hạn không?
- Enum có nằm trong tập giá trị được phép không?
- Trường lạ có bị từ chối không?

### 6.3. Semantic validation

Kiểm tra ý nghĩa và quan hệ giữa trường:

- min_workers không lớn hơn max_workers.
- TLS bật thì certificate và key phải được cung cấp.
- Chế độ read-only không được bật write endpoint.
- Hai cổng không được trùng nếu chúng cùng bind trên một địa chỉ.
- Retry count và backoff phải tương thích.

Ví dụ:

~~~yaml
workers:
  min: 8
  max: 4
~~~

Cả hai giá trị đều là số nguyên dương nên có thể qua schema, nhưng cấu hình sai ngữ nghĩa vì min lớn hơn max.

### 6.4. Environment validation

Một số điều kiện chỉ kiểm tra được khi biết môi trường:

- Region có hỗ trợ loại instance không?
- File certificate có tồn tại và đọc được không?
- Port có bị tiến trình khác sử dụng không?
- Secret reference có tồn tại trong secret store không?
- Tài khoản triển khai có quyền cần thiết không?

Environment validation có thể cần kết nối hệ thống bên ngoài. Vì vậy, cần phân biệt lỗi cấu hình thuần túy với lỗi truy cập, trạng thái dịch vụ hoặc quyền.

~~~mermaid
flowchart TD
    A["Raw configuration"] --> B["Parse"]
    B --> C["Schema validation"]
    C --> D["Apply defaults / normalize"]
    D --> E["Semantic validation"]
    E --> F["Environment checks"]
    F --> G["Effective configuration"]
    G --> H["Runtime"]
~~~

## 7. Ràng buộc giữa các trường và biểu thức

Schema mô tả tốt kiểu và cấu trúc, nhưng một số điều kiện cần xem xét nhiều trường cùng lúc.

Ví dụ:

~~~yaml
database:
  mode: managed
  host: db.internal
  port: 5432
  tls:
    enabled: true
    ca_file: /etc/app/ca.pem
~~~

Quy tắc nghiệp vụ có thể là:

- Nếu mode là managed, host phải thuộc domain được cho phép.
- Nếu tls.enabled là true, ca_file phải tồn tại.
- Nếu tls.enabled là false trong production, phải có ngoại lệ được phê duyệt.
- Port phải phù hợp loại database.

Các điều kiện này có thể được biểu diễn bằng JSON Schema conditionals, custom validation code hoặc DSL riêng.

### 7.1. Không nên biến schema thành toàn bộ chương trình

Schema nên mô tả cấu trúc, kiểu và những ràng buộc dữ liệu có thể diễn đạt rõ ràng. Quy tắc cần gọi API, kiểm tra quyền hoặc đánh giá trạng thái runtime nên thuộc lớp validation hoặc policy phù hợp.

Nếu nhúng quá nhiều logic vào schema hoặc template, hợp đồng sẽ khó đọc và khó kiểm thử. Hãy giữ mỗi quy tắc ở tầng có đủ dữ liệu và trách nhiệm để đánh giá nó.

### 7.2. Biểu thức làm cấu hình mạnh hơn nhưng phức tạp hơn

Một DSL có thể cho phép:

~~~hcl
replicas = var.production ? 5 : 2
~~~

Ví dụ giả định var.production là đầu vào Boolean đã được khai báo. Biểu thức giúp tái sử dụng và tính toán giá trị. Nhưng nó cũng khiến cấu hình không còn là dữ liệu tĩnh đơn giản. Cần xác định:

- Biểu thức được đánh giá khi nào?
- Có thể truy cập biến hoặc tài nguyên nào?
- Có được gọi hàm có side effect không?
- Kết quả có xác định (deterministic) không?
- Lỗi được báo ở biểu thức hay ở trường đích?
- Có thể xem giá trị sau khi đánh giá trước khi apply không?

## 8. Merge và precedence giữa nhiều nguồn cấu hình

Ứng dụng thường nhận cấu hình từ nhiều nguồn:

- Giá trị mặc định trong chương trình.
- File cấu hình chung.
- File theo môi trường.
- Biến môi trường.
- Tham số dòng lệnh.
- Secret store hoặc hệ thống quản lý cấu hình.

Nếu nhiều nguồn cùng cung cấp một trường, cần quy định nguồn nào ưu tiên.

Ví dụ thứ tự ưu tiên:

\[
Default < BaseFile < EnvironmentFile < EnvironmentVariable < CLI
\]

Thứ tự trên chỉ là một chính sách minh họa. Mỗi ứng dụng phải công bố quy tắc thực tế.

### 8.1. Merge object và replace list

Giả sử file chung:

~~~yaml
server:
  host: 0.0.0.0
  port: 8080
features:
  - search
  - export
~~~

File production:

~~~yaml
server:
  port: 8443
features:
  - search
  - audit
~~~

Nếu merge object đệ quy nhưng thay thế list, kết quả:

~~~yaml
server:
  host: 0.0.0.0
  port: 8443
features:
  - search
  - audit
~~~

Nếu nối list, kết quả lại có thể chứa search, export, search, audit. Hai chính sách cho hành vi khác nhau.

Hợp đồng merge cần xác định riêng cho:

- Scalar: thường lấy giá trị từ nguồn ưu tiên cao hơn.
- Object: thay toàn bộ hay merge đệ quy.
- List: replace, append, prepend hay merge theo khóa.
- Null: xóa, ghi đè hoặc bị từ chối.
- Map theo khóa: cách xử lý khi trùng key.

### 8.2. Merge không phải lúc nào cũng giao hoán

Thông thường A merge B có thể khác B merge A vì nguồn sau có ưu tiên cao hơn. Merge cũng có thể không kết hợp theo cùng một cách khi null hoặc list được xử lý đặc biệt.

Vì vậy, cần quy định thứ tự nguồn rõ ràng và kiểm thử kết quả cuối. Không nên để thứ tự đọc file ngẫu nhiên quyết định cấu hình hiệu lực.

### 8.3. Hiển thị effective configuration

Một công cụ tốt nên có cách hiển thị cấu hình sau khi:

- Parse.
- Áp dụng defaults.
- Merge các nguồn.
- Nội suy biến.
- Chuẩn hóa kiểu.

Effective configuration giúp người vận hành hiểu runtime thực sự nhận giá trị nào. Khi hiển thị, phải che secret và phân biệt giá trị do người dùng khai báo với giá trị mặc định hoặc giá trị được kế thừa.

## 9. Environment variables, interpolation và nguồn bên ngoài

Biến môi trường thường được dùng để thay đổi cấu hình theo môi trường mà không sửa file:

~~~text
APP_PORT=8080
APP_LOG_LEVEL=info
~~~

Ứng dụng có thể ánh xạ chúng thành:

~~~yaml
server:
  port: 8080
logging:
  level: info
~~~

### 9.1. Quy tắc ánh xạ phải rõ ràng

Cần định nghĩa:

- Prefix biến môi trường.
- Cách chuyển tên như APP_SERVER_PORT thành server.port.
- Cách parse số, Boolean, list và duration.
- Cách xử lý biến không tồn tại.
- Cách xử lý chuỗi rỗng.
- Nguồn nào có precedence cao hơn file.

Không nên dựa vào ép kiểu ngầm. Chuỗi "false" phải được parse thành Boolean false theo quy tắc rõ ràng, không được xem là true chỉ vì chuỗi không rỗng.

### 9.2. Interpolation

Một cấu hình có thể tham chiếu biến:

~~~yaml
server:
  port: $APP_PORT
~~~

Interpolation làm rõ cách lấy giá trị từ môi trường, nhưng cần xác định:

- Cú pháp placeholder.
- Có hỗ trợ giá trị fallback không.
- Có cho phép lồng tham chiếu không.
- Xử lý tham chiếu vòng ra sao.
- Giá trị được nội suy trước hay sau schema validation.
- Thông báo lỗi có tiết lộ nội dung biến nhạy cảm không.

Nếu biến môi trường trả chuỗi, ứng dụng cần chuyển kiểu có kiểm soát trước khi xác nhận schema cuối.

## 10. Secrets và dữ liệu nhạy cảm

File cấu hình thường chứa endpoint, tên người dùng, đường dẫn hoặc tham chiếu secret. Không nên lưu mật khẩu, token và private key dạng rõ trong repository.

Ví dụ tham chiếu:

~~~yaml
database:
  host: db.internal
  username: app
  password_ref: secret://production/catalog/database-password
~~~

Ứng dụng hoặc deployment system đọc secret từ secret manager khi cần.

### 10.1. Phân biệt secret reference với secret value

- Secret reference là định danh cho biết lấy secret ở đâu.
- Secret value là nội dung nhạy cảm thực tế.

Schema có thể validate hình dạng reference, nhưng việc secret tồn tại và có thể truy cập thường cần environment validation.

### 10.2. Không để secret rò rỉ qua diagnostics

Khi cấu hình sai, log có thể in toàn bộ object để debug. Điều này dễ làm lộ password hoặc token.

Hãy:

- Đánh dấu trường nhạy cảm trong schema hoặc metadata.
- Redact giá trị khi in effective configuration.
- Không đưa secret vào exception message.
- Giới hạn quyền đọc file cấu hình và artifact.
- Không lưu secret trong plan, cache hoặc report nếu không cần thiết.
- Ưu tiên secret manager và quyền truy cập ngắn hạn.

Việc ẩn secret trong giao diện không thay thế mã hóa, phân quyền và quản lý vòng đời secret.

## 11. Versioning và tương thích cấu hình

Khi cấu hình trở thành hợp đồng, nó cần có chiến lược phiên bản.

Ví dụ:

~~~yaml
apiVersion: platform.example/v2
service:
  name: catalog
  replicas: 3
~~~

Version cho biết cách diễn giải cấu trúc và ngữ nghĩa. Khi phiên bản thay đổi, parser hoặc migration layer có thể chọn đúng schema.

### 11.1. Thay đổi tương thích và không tương thích

| Thay đổi | Tác động có thể có |
|---|---|
| Thêm trường optional có default ổn định | Thường tương thích nếu runtime cũ bỏ qua trường |
| Thêm trường required | Có thể làm file cũ không hợp lệ |
| Đổi tên trường | Có thể phá cấu hình hiện tại |
| Đổi kiểu string thành integer | Có thể làm parser/schema cũ thất bại |
| Đổi default | File không đổi nhưng hành vi thay đổi |
| Đổi semantics của trường | Có thể phá hành vi dù schema vẫn hợp lệ |
| Loại bỏ giá trị enum | Có thể làm cấu hình cũ không còn được chấp nhận |

Tương thích cú pháp không đảm bảo tương thích ngữ nghĩa. Một file vẫn parse được nhưng có thể được diễn giải theo cách khác.

### 11.2. Deprecation

Khi cần bỏ trường cũ:

1. Đánh dấu deprecated và ghi rõ trường thay thế.
2. Cảnh báo khi cấu hình cũ được dùng.
3. Hỗ trợ cả dạng cũ và mới trong một giai đoạn nếu cần.
4. Cung cấp công cụ chuyển đổi.
5. Chỉ loại bỏ sau thời hạn đã công bố.

Deprecation cần có mốc thời gian và hướng dẫn, không nên âm thầm đổi hành vi.

### 11.3. Migration

Migration chuyển cấu hình phiên bản cũ sang cấu trúc mới.

Một migration tốt nên:

- Có phiên bản nguồn và đích rõ ràng.
- Có thể kiểm thử trên dữ liệu đại diện.
- Báo lỗi nếu không thể chuyển đổi an toàn.
- Giữ lại giá trị và ý nghĩa nghiệp vụ.
- Có chế độ preview để người vận hành review kết quả.
- Tránh ghi đè file gốc khi chưa có backup hoặc approval.

## 12. Cấu hình là dữ liệu hay DSL?

Không phải cấu hình nào cũng cần trở thành một ngôn ngữ có biểu thức.

### 12.1. Data-only configuration

Chỉ cho phép cấu trúc dữ liệu như object, list và scalar.

Ưu điểm:

- Dễ parse và validate.
- Dễ sinh schema và tài liệu.
- Dễ so sánh diff.
- Ít rủi ro do thực thi biểu thức.

Hạn chế:

- Có thể lặp lại dữ liệu.
- Logic điều kiện phức tạp phải đặt trong ứng dụng hoặc sinh file ở bước build.

### 12.2. Configuration DSL

DSL có thể bổ sung:

- Biến và tham chiếu.
- Biểu thức số học hoặc Boolean.
- Hàm dựng sẵn.
- Module và import.
- Điều kiện hoặc vòng lặp.
- Khối tài nguyên và quan hệ phụ thuộc.

Ưu điểm là diễn đạt được mô hình phức tạp và giảm lặp. Đổi lại, DSL cần parser, evaluator, error model, versioning và giới hạn bảo mật rõ ràng.

### 12.3. Ranh giới giữa khai báo và thực thi

Một cấu hình khai báo:

~~~yaml
replicas: 3
image: catalog:2.4
~~~

Mô tả trạng thái cần đạt.

Một script mệnh lệnh:

~~~bash
create-replica
pull-image catalog:2.4
start-container
~~~

Mô tả các bước thực hiện.

Một DSL có thể trộn hai kiểu. Khi cho phép action hoặc function có side effect, cần công bố rõ phần nào chỉ tính giá trị và phần nào thực sự thay đổi hệ thống.

## 13. Determinism và khả năng tái lập

Một cấu hình tốt nên tạo cùng effective configuration khi cùng:

- Nội dung cấu hình.
- Phiên bản schema và evaluator.
- Biến đầu vào.
- Nguồn environment.
- Chính sách default và merge.

Nếu kết quả phụ thuộc thời gian hiện tại, thứ tự file không xác định, biến toàn cục hoặc gọi dịch vụ ngoài, việc tái lập sẽ khó hơn.

### 13.1. Pin phiên bản và nguồn

Để tái lập:

- Pin phiên bản module hoặc provider.
- Ghi nhận schema version.
- Ghi lại commit cấu hình.
- Quản lý biến đầu vào có kiểm soát.
- Không dùng dependency không khóa phiên bản.
- Lưu metadata nguồn nhưng không lưu secret value.

### 13.2. Không nên đánh giá cấu hình bằng dữ liệu thay đổi ngầm

Nếu biểu thức cấu hình gọi API để lấy giá hoặc trạng thái hiện tại, cùng một file có thể cho kết quả khác nhau giữa hai lần chạy. Điều đó có thể phù hợp với một số workflow, nhưng cần xem kết quả đánh giá là artifact riêng và ghi nhận nguồn dữ liệu tại thời điểm chạy.

## 14. Error model và trải nghiệm người dùng

Một hợp đồng cấu hình cần xác định cách báo lỗi.

Thông báo tốt nên có:

- File hoặc nguồn cấu hình.
- Đường dẫn trường, ví dụ service.replicas.
- Giá trị nhận được và kiểu mong đợi nếu an toàn để hiển thị.
- Quy tắc bị vi phạm.
- Gợi ý sửa hoặc liên kết tài liệu.
- Mức độ lỗi: error, warning hoặc deprecation.

Ví dụ:

~~~text
config.prod.yaml: service.replicas
Giá trị nhận được: -1
Yêu cầu: integer trong khoảng 1..20
~~~

Thông báo này hữu ích hơn “invalid configuration” vì chỉ đúng trường và giới hạn.

### 14.1. Nhiều lỗi trong một lần validate

Với file lớn, validator có thể thu thập nhiều lỗi rồi trả cùng lúc. Tuy nhiên, một lỗi parse có thể khiến không thể xác định cấu trúc phía sau; khi đó parser có thể phải dừng hoặc phục hồi.

Nên phân biệt:

- Parse error: không tạo được cấu trúc dữ liệu.
- Schema error: cấu trúc có nhưng sai kiểu/hình dạng.
- Semantic error: quan hệ hoặc quy tắc nghiệp vụ bị vi phạm.
- Environment error: thiếu quyền, file, secret hoặc tài nguyên ngoài.

### 14.2. Warning và error

Một trường deprecated có thể tạo warning nhưng vẫn được chấp nhận trong giai đoạn chuyển tiếp. Một trường sai kiểu hoặc vi phạm invariant bắt buộc nên là error.

Không nên biến mọi cảnh báo thành lỗi ngay lập tức nếu điều đó phá tương thích mà không có lộ trình. Cũng không nên hạ lỗi an toàn nghiêm trọng thành warning chỉ để triển khai tiếp.

## 15. Cấu hình hiệu lực và provenance

Khi nhiều nguồn được merge, người vận hành cần biết mỗi giá trị đến từ đâu.

Ví dụ effective config:

| Trường | Giá trị hiệu lực | Nguồn |
|---|---|---|
| server.port | 8443 | Environment variable |
| server.host | 0.0.0.0 | Base file |
| logging.level | info | Default |
| database.password | Đã redacted | Secret manager |

Thông tin provenance giúp:

- Giải thích vì sao một giá trị có hiệu lực.
- Tìm nguồn ghi đè ngoài dự kiến.
- Review khác biệt giữa môi trường.
- Điều tra lỗi triển khai.

Khi hiển thị provenance, không được in secret value hoặc thông tin truy cập nhạy cảm.

## 16. Kiểm thử hợp đồng cấu hình

Không nên chỉ kiểm tra một file mẫu parse thành công. Cần kiểm thử cả schema, semantics, defaults và khả năng tương thích.

### 16.1. Schema tests

- Trường bắt buộc bị thiếu.
- Trường sai kiểu.
- Giá trị nằm ngoài min/max.
- Enum không hợp lệ.
- Trường không nhận diện.
- Object/list rỗng hoặc null.

### 16.2. Semantic tests

- min lớn hơn max.
- TLS bật nhưng thiếu certificate.
- Hai cổng xung đột.
- Retry/backoff không hợp lệ.
- Tham chiếu tài nguyên không tồn tại theo mô hình kiểm tra.

### 16.3. Defaults và merge tests

- Absent có nhận default không?
- Null có xóa giá trị hay bị từ chối?
- Environment variable có ghi đè file không?
- List được replace hay append?
- Thứ tự merge có xác định không?
- Effective config có đúng provenance không?

### 16.4. Compatibility tests

- File phiên bản cũ có còn đọc được không?
- Migration có bảo toàn ý nghĩa không?
- Trường deprecated có cảnh báo đúng không?
- Default mới có làm thay đổi hành vi ngoài dự kiến không?
- Phiên bản runtime/schema khác nhau có bị từ chối rõ ràng không?

### 16.5. Golden tests

Có thể lưu bộ cấu hình đầu vào cùng effective configuration mong đợi. Khi schema, default hoặc merge thay đổi, so sánh output để phát hiện thay đổi hành vi.

Với dữ liệu có secret, golden fixture chỉ nên chứa placeholder hoặc giá trị giả.

## 17. Bảo mật khi đọc và diễn giải cấu hình

Cấu hình có thể đến từ người dùng, repository hoặc hệ thống bên ngoài. Không nên tin mọi đầu vào.

Các rủi ro:

- YAML tag hoặc tính năng parser mở rộng kích hoạt hành vi ngoài dự kiến.
- File tham chiếu có thể đọc đường dẫn ngoài thư mục cho phép.
- Interpolation có thể làm lộ biến môi trường.
- DSL có thể cho gọi hàm hoặc truy cập tài nguyên không được phép.
- Cấu hình quá lớn hoặc lồng quá sâu có thể gây tiêu thụ tài nguyên.
- Secret bị in vào log, error hoặc artifact.

Biện pháp:

- Chọn parser và chế độ an toàn phù hợp.
- Giới hạn kích thước, độ sâu và số lượng phần tử.
- Allowlist hàm và nguồn tham chiếu.
- Kiểm soát quyền đọc file và secret store.
- Redact dữ liệu nhạy cảm.
- Validate trước khi thực thi.
- Không cho cấu hình không tin cậy gọi tùy ý shell hoặc code.

## 18. Tổ chức cấu hình theo môi trường

Một ứng dụng có thể dùng cấu hình nền và lớp ghi đè:

~~~text
config/
  base.yaml
  development.yaml
  staging.yaml
  production.yaml
~~~

Base chứa giá trị chung. File môi trường chỉ chứa khác biệt cần thiết.

Ví dụ:

~~~yaml
# base.yaml
server:
  port: 8080
logging:
  level: info
~~~

~~~yaml
# production.yaml
logging:
  level: warn
~~~

Effective config sau merge có port 8080 và logging level warn nếu chính sách merge object là đệ quy.

### 18.1. Tránh nhân bản toàn bộ cấu hình

Nếu mỗi môi trường sao chép toàn bộ file, các giá trị chung dễ lệch nhau. Hãy giữ phần chung ở một nơi và chỉ ghi đè khác biệt.

Tuy nhiên, không nên tạo quá nhiều tầng include/overlay khiến người vận hành không thể biết giá trị cuối cùng. Số tầng và thứ tự cần được giới hạn, tài liệu hóa và có lệnh xem effective config.

### 18.2. Môi trường không phải nơi chứa logic nghiệp vụ tùy tiện

Không nên dùng tên môi trường để che giấu các quy tắc nghiệp vụ khác nhau nếu chúng cần được quản lý như policy. Hãy phân biệt:

- Giá trị triển khai: endpoint, replica, resource limit.
- Chính sách nghiệp vụ: điều kiện phê duyệt, giới hạn quyền.
- Secret: dữ liệu nhạy cảm.

Tách các loại này giúp kiểm soát quyền và review đúng người.

## 19. Quy trình thiết kế một hợp đồng cấu hình

Một quy trình có thể đi theo thứ tự:

1. Liệt kê người dùng và thành phần đọc cấu hình.
2. Xác định các trường và kiểu dữ liệu.
3. Đánh dấu required, optional, nullable và default.
4. Định nghĩa enum, min/max, format và cấu trúc lồng nhau.
5. Xác định unknown field policy và extension points.
6. Viết semantic invariants giữa các trường.
7. Quy định nguồn cấu hình, precedence và merge.
8. Định nghĩa cách tham chiếu environment và secrets.
9. Xác định versioning, deprecation và migration.
10. Thiết kế error model, diagnostics và provenance.
11. Viết test cho valid, invalid, defaults, merge và compatibility.
12. Tích hợp validation vào build, CI và runtime.

~~~mermaid
flowchart TD
    A["Nhu cầu cấu hình"] --> B["Thiết kế fields và types"]
    B --> C["Schema"]
    C --> D["Semantic rules"]
    D --> E["Defaults, merge, sources"]
    E --> F["Version và migration"]
    F --> G["Tests và diagnostics"]
    G --> H["Validate trong CI/runtime"]
    H --> I["Effective config có provenance"]
~~~

## 20. Ví dụ tổng hợp: hợp đồng cấu hình dịch vụ

Một cấu hình mong muốn:

~~~yaml
apiVersion: platform.example/v1
service:
  name: catalog
  enabled: true
  replicas: 3
  resources:
    cpu: 500m
    memory: 512Mi
  health:
    path: /health
    timeout: 3s
database:
  host: db.internal
  port: 5432
  username: catalog
  password_ref: secret://production/catalog/db-password
~~~

Hợp đồng có thể quy định:

| Trường | Kiểu | Quy tắc |
|---|---|---|
| apiVersion | String/enum | Phải là phiên bản được hỗ trợ |
| service.name | String | Bắt buộc, không rỗng |
| service.enabled | Boolean | Default true |
| service.replicas | Integer | Từ 1 đến 20 |
| resources.cpu | Quantity | Phải dương và parse được |
| resources.memory | Quantity | Phải dương và parse được |
| health.path | String | Phải là path hợp lệ |
| health.timeout | Duration | Phải dương |
| database.host | String | Bắt buộc nếu database được bật |
| database.port | Integer | Trong khoảng cổng hợp lệ |
| database.password_ref | Secret reference | Không phải secret value |

Semantic validation có thể bổ sung:

- Nếu service.enabled là true, replicas phải lớn hơn 0.
- CPU và memory phải nằm trong giới hạn môi trường.
- Database được bật thì host, port, username và secret reference phải có.
- Health timeout không được lớn hơn timeout của tầng gọi nếu điều đó vi phạm policy.
- apiVersion phải có migration hoặc parser tương ứng.

Quy trình nạp:

1. Parse YAML.
2. Validate schema.
3. Áp dụng default cho enabled.
4. Chuẩn hóa quantity và duration.
5. Validate quan hệ giữa các trường.
6. Resolve secret reference theo quyền của workload.
7. Kiểm tra các điều kiện môi trường cần thiết.
8. Tạo effective config có provenance và redaction.
9. Chuyển cho runtime hoặc controller.

Đây là hợp đồng có thể kiểm thử, review và version hóa. File YAML chỉ là một cách biểu diễn đầu vào của hợp đồng đó.

## 21. Những sai lầm thường gặp

- **Chỉ parse mà không validate schema:** dữ liệu đúng cú pháp nhưng sai kiểu vẫn lọt vào runtime.
- **Dùng default ngầm ở nhiều tầng:** khó giải thích giá trị hiệu lực.
- **Bỏ qua unknown fields:** lỗi chính tả bị che giấu.
- **Merge list không có quy tắc:** kết quả thay đổi theo thư viện hoặc thứ tự nguồn.
- **Trộn secret với cấu hình thường:** dễ rò rỉ qua log và artifact.
- **Không version hóa:** file cũ bị hiểu khác khi ứng dụng nâng cấp.
- **Đưa quá nhiều logic vào template:** khó test và khó tái lập.
- **Để config tạo side effect tùy ý:** review cấu hình không còn dự đoán được tác động.
- **Không hiển thị effective config:** người vận hành không biết runtime thực sự nhận gì.
- **Không kiểm thử migration:** thay đổi schema có thể làm mất ý nghĩa dữ liệu cũ.

## 22. Bài tập tự kiểm tra

### Bài 1: Cú pháp, schema và ngữ nghĩa

Một file YAML parse thành công nhưng port là chuỗi "eight thousand". Hãy xác định tầng nào phải phát hiện lỗi và vì sao.

### Bài 2: Required, null và absent

Với trường timeout, hãy định nghĩa ba hành vi khi trường absent, null và chuỗi rỗng. Chọn một chính sách nhất quán và giải thích.

### Bài 3: Merge

Cho base config có hai middleware và production config có một middleware. Hãy tính kết quả theo chính sách replace list và append list. Nêu chính sách nào dễ dự đoán hơn cho trường hợp này.

### Bài 4: Semantic validation

Viết ít nhất ba invariant giữa các trường cho cấu hình database có TLS, host, port và credential reference.

### Bài 5: Versioning

Phiên bản 1 dùng trường replicas, phiên bản 2 đổi thành instances và đổi default từ 2 sang 4. Hãy xác định thay đổi nào ảnh hưởng cú pháp, schema và ngữ nghĩa; đề xuất lộ trình migration.

### Bài 6: Secrets

Một validator in toàn bộ effective config khi gặp lỗi. Hãy xác định nguy cơ và đề xuất cách redaction, provenance và kiểm thử.

### Bài 7: Data-only hay DSL?

Một cấu hình cần tính replicas theo môi trường và tham chiếu tài nguyên khác. Hãy cân nhắc data-only với DSL, chỉ ra chi phí và giới hạn của từng lựa chọn.

## 23. Ghi nhớ

Cấu hình trở thành một ngôn ngữ khi nó có cú pháp, kiểu, schema, ngữ nghĩa, defaults, quy tắc kết hợp và vòng đời phiên bản. Một file parse thành công chưa chắc hợp lệ; một file qua schema chưa chắc đúng nghiệp vụ; một cấu hình hợp lệ chưa chắc phù hợp môi trường.

Hãy xác định hợp đồng từ đầu vào đến effective configuration: kiểu và trường được phép, absent/null/default, merge và precedence, nguồn biến, secret reference, versioning, diagnostics và kiểm thử. Giữ việc diễn giải có thể tái lập, kiểm soát side effect và cho người vận hành biết chính xác giá trị runtime sẽ sử dụng.
