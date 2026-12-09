# JSON, YAML và XML là định dạng biểu diễn, chưa tự xác định mô hình lập trình

JSON, YAML và XML thường được dùng để lưu cấu hình, trao đổi dữ liệu và mô tả tài nguyên. Chúng giúp biểu diễn cấu trúc như đối tượng, danh sách, thuộc tính và giá trị. Tuy nhiên, một tệp có cú pháp JSON, YAML hoặc XML tự nó chưa nói rõ dữ liệu đó phải được hiểu như thế nào, quy tắc nào cần được kiểm tra hay hệ thống phải thực hiện hành động gì.

Cùng một cấu trúc YAML có thể là cấu hình cho một ứng dụng, dữ liệu đầu vào của một chương trình, manifest cho controller hoặc chỉ là tài liệu được lưu trữ. Ý nghĩa đến từ **mô hình dữ liệu, schema, ngôn ngữ miền (DSL) và thành phần diễn giải** sử dụng nội dung đó.

Để hiểu lập trình khai báo, cần tách biệt bốn lớp: định dạng biểu diễn, mô hình dữ liệu, hợp đồng/schema và ngữ nghĩa thực thi. Khi các lớp này được thiết kế rõ, một đặc tả có thể được viết bằng nhiều định dạng khác nhau mà vẫn biểu diễn cùng một ý định; engine mới quyết định cách kiểm tra, lập kế hoạch và thực thi ý định đó.

## 1. Bốn lớp cần phân biệt

Khi một hệ thống đọc tệp cấu hình, có thể hình dung luồng xử lý như sau:

~~~text
JSON / YAML / XML
        |
        v
   Parser
        |
        v
Cấu trúc dữ liệu trong bộ nhớ
        |
        v
Schema và validation
        |
        v
Mô hình miền / DSL
        |
        v
Interpreter / Controller / Engine
        |
        v
Kết quả, trạng thái hoặc tác dụng phụ
~~~

Mỗi lớp giải quyết một câu hỏi riêng:

| Lớp | Câu hỏi | Ví dụ |
|---|---|---|
| Định dạng biểu diễn | Nội dung được viết và phân tích cú pháp ra sao? | JSON object, YAML mapping, XML element |
| Mô hình dữ liệu | Những khái niệm và quan hệ nào được biểu diễn? | Service có tên, số bản sao, image và port |
| Schema/hợp đồng | Dữ liệu có đúng cấu trúc và miền giá trị được phép không? | replicas là số nguyên dương; name bắt buộc |
| Ngữ nghĩa thực thi | Dữ liệu có ý nghĩa gì và engine phải làm gì? | Controller duy trì đúng số bản sao và kiểm tra readiness |

Parser chỉ chuyển văn bản thành cấu trúc dữ liệu. Parser không tự biết replicas: 3 có nghĩa là tạo ba tiến trình, ba máy ảo hay ba bản ghi. Ý nghĩa đó được quy định bởi mô hình và engine nhận cấu hình.

Schema có thể kiểm tra trường bắt buộc, kiểu dữ liệu, miền giá trị và một số quan hệ cấu trúc. Nhưng schema không tự thực hiện thao tác tạo tài nguyên, khởi động dịch vụ hoặc đồng bộ trạng thái. Đó là trách nhiệm của thành phần diễn giải.

## 2. JSON, YAML và XML biểu diễn dữ liệu theo những cách khác nhau

Ba định dạng này có thể biểu diễn các cấu trúc lồng nhau, nhưng mô hình dữ liệu và quy tắc cú pháp của chúng khác nhau.

### 2.1. JSON: object, array và scalar

JSON có các kiểu giá trị cơ bản:

- Object: tập các cặp tên và giá trị.
- Array: danh sách giá trị có thứ tự.
- String: chuỗi ký tự.
- Number: số.
- Boolean: true hoặc false.
- Null: giá trị null.

Ví dụ:

~~~json
{
  "service": {
    "name": "catalog-api",
    "replicas": 3,
    "enabled": true,
    "ports": [8080, 8443]
  }
}
~~~

JSON phù hợp với trao đổi dữ liệu giữa các hệ thống vì cú pháp tương đối nhỏ và có hỗ trợ rộng. Tuy nhiên, JSON không có cú pháp comment chuẩn, không có kiểu ngày tháng riêng và không định nghĩa cách thực thi nội dung. Một chuỗi "2026-12-09" vẫn là chuỗi cho đến khi ứng dụng diễn giải nó thành ngày.

Object trong mô hình JSON là tập cặp tên/giá trị; thứ tự thành viên object không nên được dùng làm ý nghĩa nghiệp vụ. Array có thứ tự, vì vậy thứ tự phần tử có thể quan trọng.

Tên khóa trùng trong cùng một object là nguồn gây mơ hồ. Các parser có thể giữ giá trị đầu, giữ giá trị cuối hoặc xử lý khác nhau. Hợp đồng dữ liệu nên cấm khóa trùng và parser nên phát hiện thay vì dựa vào hành vi không thống nhất.

### 2.2. YAML: mapping, sequence và scalar

YAML dùng thụt lề để biểu diễn cấu trúc:

~~~yaml
service:
  name: catalog-api
  replicas: 3
  enabled: true
  ports:
    - 8080
    - 8443
~~~

YAML có mapping, sequence và scalar, đồng thời hỗ trợ comment, anchor, alias và một số cách viết thuận tiện cho con người. Vì vậy, YAML thường được chọn cho cấu hình nhiều tầng.

Tính tiện lợi cũng tạo ra những điểm cần chú ý:

- Thụt lề quyết định cấu trúc; trộn tab và space có thể gây lỗi.
- Scalar có thể được parser tự suy luận kiểu.
- Quy tắc suy luận scalar có khác biệt giữa phiên bản YAML và thư viện.
- Anchor và alias có thể tái sử dụng một cấu trúc, nhưng làm nội dung khó đọc nếu lạm dụng.
- Parser có thể khác nhau về cách xử lý khóa trùng hoặc tag tùy biến.

Ví dụ, true thường được hiểu là boolean, trong khi "true" là chuỗi. Một giá trị giống ngày tháng có thể được một parser chuyển thành kiểu ngày và parser khác giữ thành chuỗi, tùy phiên bản và cấu hình. Nếu kiểu dữ liệu quan trọng, nên dùng cú pháp rõ ràng và kiểm tra sau khi parse.

YAML không tự quy định ý nghĩa của khóa replicas, image hay enabled. Những tên này chỉ có nghĩa khi một schema hoặc ứng dụng quy định chúng.

### 2.3. XML: element, attribute, text và namespace

XML biểu diễn dữ liệu dưới dạng cây node. Element có thể chứa attribute, text hoặc các element con:

~~~xml
<service>
  <name>catalog-api</name>
  <replicas>3</replicas>
  <enabled>true</enabled>
  <ports>
    <port>8080</port>
    <port>8443</port>
  </ports>
</service>
~~~

XML có cấu trúc cây rõ ràng, hỗ trợ namespace, attribute, mixed content và các cơ chế schema như XML Schema Definition (XSD). Nó thường xuất hiện trong tích hợp doanh nghiệp, tài liệu có cấu trúc và các giao thức lâu đời.

Một số khác biệt cần hiểu:

- Attribute và child element là hai cách biểu diễn khác nhau; ứng dụng hoặc schema quyết định cách dùng.
- Thứ tự các child element có thể có ý nghĩa, tùy mô hình và schema.
- Namespace phân biệt tên phần tử theo phạm vi, tránh xung đột giữa các vocabulary.
- Text content cần được parse đúng encoding và quy tắc escape.
- DTD và external entity có thể tạo rủi ro bảo mật nếu parser cho phép tải tài nguyên ngoài không cần thiết.

XML cũng không tự định nghĩa cách một phần tử service được triển khai. Nó chỉ biểu diễn cây dữ liệu; ứng dụng nhận XML mới quy định ý nghĩa.

### 2.4. Bảng so sánh

| Đặc điểm | JSON | YAML | XML |
|---|---|---|---|
| Cấu trúc chính | Object, array, scalar | Mapping, sequence, scalar | Element tree, attribute, text |
| Comment | Không có trong cú pháp chuẩn | Có | Comment có |
| Thụt lề | Không quyết định cấu trúc | Quyết định cấu trúc | Không quyết định quan hệ element |
| Namespace | Không có cơ chế namespace chuẩn | Không có cơ chế namespace miền như XML | Có namespace |
| Schema phổ biến | JSON Schema | JSON Schema hoặc schema riêng sau parse | XSD, Relax NG |
| Dùng thường gặp | API, message, document | Cấu hình, manifest | Tích hợp, tài liệu có cấu trúc |
| Ngữ nghĩa thực thi | Do ứng dụng quy định | Do ứng dụng quy định | Do ứng dụng quy định |

Không có định dạng nào tự động làm cho một chương trình trở thành khai báo. Một file YAML chứa danh sách lệnh shell vẫn có thể được một runner thực thi tuần tự; một object JSON mô tả desired state chỉ có ý nghĩa khai báo khi engine hiểu và duy trì trạng thái đích đó.

## 3. Cùng một mô hình có thể được biểu diễn bằng ba định dạng

Giả sử mô hình miền cần mô tả một dịch vụ có:

- Tên catalog-api.
- Ba bản sao mong muốn.
- Image phiên bản 2.4.1.
- Một cổng HTTP 8080.
- Trạng thái bật.

YAML:

~~~yaml
service:
  name: catalog-api
  replicas: 3
  image: registry.example/catalog-api:2.4.1
  enabled: true
  ports:
    - name: http
      number: 8080
~~~

JSON:

~~~json
{
  "service": {
    "name": "catalog-api",
    "replicas": 3,
    "image": "registry.example/catalog-api:2.4.1",
    "enabled": true,
    "ports": [
      {
        "name": "http",
        "number": 8080
      }
    ]
  }
}
~~~

XML:

~~~xml
<service>
  <name>catalog-api</name>
  <replicas>3</replicas>
  <image>registry.example/catalog-api:2.4.1</image>
  <enabled>true</enabled>
  <ports>
    <port>
      <name>http</name>
      <number>8080</number>
    </port>
  </ports>
</service>
~~~

Cả ba ví dụ có thể được chuyển thành cùng một mô hình trong bộ nhớ:

~~~text
ServiceSpec {
    name: "catalog-api"
    replicas: 3
    image: "registry.example/catalog-api:2.4.1"
    enabled: true
    ports: [
        { name: "http", number: 8080 }
    ]
}
~~~

Sau khi parse, engine có thể kiểm tra schema, xác thực image, kiểm tra quyền và so sánh cấu hình với trạng thái hiện tại. Nếu engine được thiết kế theo desired state, nó có thể điều chỉnh số bản sao, cập nhật image hoặc giữ dịch vụ ở trạng thái bật.

Điểm quyết định không phải file được viết bằng YAML hay JSON. Điểm quyết định là ServiceSpec có mô hình miền nào, hợp đồng nào và engine gán ngữ nghĩa gì cho từng trường.

## 4. Định dạng dữ liệu không phải mô hình lập trình

Một mô hình lập trình quy định cách mô tả tính toán, trạng thái hoặc hành vi. Định dạng dữ liệu quy định cách tuần tự hóa và phân tích cấu trúc.

Cùng một file YAML có thể được dùng theo nhiều cách:

~~~yaml
steps:
  - run: compile
  - run: test
  - run: package
~~~

Nếu một runner hiểu steps là danh sách lệnh và chạy từng mục theo thứ tự, file này là đầu vào cho một workflow mang tính tuần tự. YAML chỉ là cách viết dữ liệu; hành vi imperative đến từ runner.

Một file khác:

~~~yaml
desired:
  service:
    replicas: 3
    status: ACTIVE
~~~

Nếu controller so sánh desired với trạng thái hiện tại và liên tục đưa tài nguyên về số bản sao 3, cấu hình này tham gia vào mô hình desired state. Tính khai báo đến từ hợp đồng của mô hình và hành vi controller.

Có thể tóm tắt:

- **Cú pháp** cho biết cách viết.
- **Parser** cho biết cách chuyển văn bản thành cấu trúc.
- **Schema** cho biết cấu trúc nào hợp lệ.
- **DSL hoặc mô hình miền** cho biết các trường biểu đạt khái niệm nào.
- **Interpreter/engine** cho biết cách đánh giá và thực hiện mô hình.

Chỉ nhìn phần mở rộng .json, .yaml hoặc .xml không đủ để kết luận chương trình là declarative hay imperative.

## 5. Schema kiểm tra cấu trúc, nhưng chưa phải toàn bộ ngữ nghĩa

Schema mô tả hợp đồng của dữ liệu. Nó thường xác định trường bắt buộc, kiểu, miền giá trị, cấu trúc lồng nhau và một số quan hệ giữa trường.

Ví dụ JSON Schema rút gọn:

~~~json
{
  "type": "object",
  "required": ["service"],
  "properties": {
    "service": {
      "type": "object",
      "required": ["name", "replicas", "image"],
      "properties": {
        "name": { "type": "string", "minLength": 1 },
        "replicas": { "type": "integer", "minimum": 1 },
        "image": { "type": "string", "minLength": 1 },
        "enabled": { "type": "boolean" }
      },
      "additionalProperties": false
    }
  },
  "additionalProperties": false
}
~~~

Schema trên có thể phát hiện:

- Thiếu service.
- Thiếu name, replicas hoặc image.
- replicas là chuỗi thay vì số nguyên.
- replicas nhỏ hơn 1.
- Có trường không được phép nếu additionalProperties là false.

Nhưng schema này chưa thể chứng minh image tồn tại trong registry, người dùng có quyền triển khai dịch vụ, cluster còn đủ tài nguyên hay service thực sự sẵn sàng.

### 5.1. Các tầng validation

Một hệ thống cấu hình có thể xác thực qua nhiều tầng:

| Tầng | Kiểm tra | Ví dụ |
|---|---|---|
| Parse | Cú pháp có hợp lệ không? | JSON dấu phẩy, YAML indentation, XML tag |
| Structural schema | Kiểu và cấu trúc có đúng không? | replicas là integer |
| Domain validation | Giá trị có hợp lệ theo nghiệp vụ không? | Tên service theo quy ước, port trong phạm vi |
| Cross-field validation | Các trường có nhất quán với nhau không? | TLS bật thì phải có certificate reference |
| Authorization/policy | Người gửi có quyền yêu cầu không? | Tenant chỉ được dùng namespace được cấp |
| Runtime validation | Môi trường có đáp ứng được không? | Image kéo được, tài nguyên còn đủ |
| Reconciliation/health | Trạng thái thực tế đã đạt mục tiêu chưa? | Đủ replica và readiness probe thành công |

Schema tốt giúp loại lỗi sớm nhưng không thay thế kiểm tra runtime hoặc chính sách bảo mật.

### 5.2. JSON Schema và XSD có phạm vi riêng

JSON Schema mô tả cấu trúc và điều kiện của dữ liệu JSON. XSD mô tả cấu trúc XML, kiểu dữ liệu, thứ tự hoặc số lượng element theo quy tắc schema.

Chúng là các ngôn ngữ schema, không phải engine triển khai dịch vụ. Một tài liệu có thể hợp lệ với schema nhưng vẫn không thể thực hiện trong môi trường thật.

Ngoài ra, một hệ thống có thể dùng YAML làm định dạng nhập nhưng chuyển YAML thành JSON trước khi áp dụng JSON Schema. Khi đó, schema xác thực mô hình dữ liệu sau parse; các chi tiết cú pháp YAML như comment hoặc cách viết scalar không còn là một phần của object đã parse.

## 6. DSL tạo ra ngữ nghĩa miền từ dữ liệu

Domain-Specific Language (DSL) là ngôn ngữ được thiết kế cho một miền cụ thể. DSL có thể có cú pháp riêng, hoặc được nhúng trong một định dạng dữ liệu phổ biến.

Ví dụ, một manifest triển khai có thể khai báo:

~~~yaml
apiVersion: platform.example/v1
kind: ServiceDeployment
metadata:
  name: catalog-api
spec:
  replicas: 3
  image: registry.example/catalog-api:2.4.1
  strategy:
    type: RollingUpdate
~~~

Các trường apiVersion, kind, metadata và spec tạo nên vocabulary của một DSL hoặc API resource. YAML chỉ biểu diễn cấu trúc. Schema của phiên bản API quy định trường nào hợp lệ; controller quy định replicas: 3 và RollingUpdate có ý nghĩa vận hành gì.

### 6.1. Cùng một cấu trúc, hai interpreter có thể cho kết quả khác nhau

Giả sử hai ứng dụng cùng đọc:

~~~yaml
cache:
  enabled: true
  ttl: 300
~~~

Ứng dụng A hiểu ttl là giây; ứng dụng B hiểu là mili giây. Cả hai đều parse được YAML và có thể chấp nhận kiểu số, nhưng ngữ nghĩa khác nhau.

Hợp đồng DSL cần quy định đơn vị, phạm vi và cách xử lý giá trị. Nếu không, cấu hình cú pháp đúng vẫn có thể tạo hành vi sai.

### 6.2. Version của DSL/API là một phần ngữ nghĩa

apiVersion hoặc trường version giúp engine chọn đúng schema và cách diễn giải. Khi ý nghĩa trường thay đổi, cần có chiến lược tương thích:

- Giữ nguyên ý nghĩa của trường cũ trong cùng phiên bản.
- Tạo phiên bản mới khi có thay đổi không tương thích.
- Có bước chuyển đổi hoặc migration rõ ràng.
- Xác định cách xử lý trường không còn hỗ trợ.
- Không âm thầm đổi đơn vị hoặc default.

Nếu cùng một tài liệu được đọc bởi hai phiên bản engine có ngữ nghĩa khác nhau, kết quả có thể khác dù nội dung file không đổi.

## 7. Giá trị bị bỏ qua, null, rỗng và mặc định

Một nguồn lỗi phổ biến là coi các trạng thái dữ liệu khác nhau như nhau. Trong cấu hình, các trường hợp sau có thể mang ý nghĩa khác biệt:

- Trường không xuất hiện.
- Trường xuất hiện với null.
- Trường là chuỗi rỗng.
- Trường là danh sách rỗng.
- Trường là object rỗng.
- Trường có giá trị false hoặc 0.

Ví dụ:

~~~yaml
service:
  enabled: false
  replicas: 0
  labels: {}
  ports: []
  description: null
~~~

Không nên tự suy luận rằng các giá trị này tương đương với việc bỏ trường. Engine có thể định nghĩa:

- Bỏ replicas: dùng mặc định 1.
- replicas: 0: yêu cầu không chạy bản sao nào, nếu API cho phép.
- enabled: false: chủ động tắt dịch vụ.
- Bỏ enabled: giữ mặc định hoặc kế thừa từ policy.
- ports: []: yêu cầu không khai báo cổng.
- Bỏ ports: không thay đổi trường hoặc dùng cổng mặc định.
- description: null: xóa mô tả hoặc biểu thị chưa biết, tùy hợp đồng.

Trong API cập nhật, sự khác nhau giữa omitted và null đặc biệt quan trọng. Một request bỏ qua trường có thể có nghĩa “không cập nhật trường này”, trong khi null có thể có nghĩa “xóa giá trị hiện tại”.

### 7.1. Default có thể đến từ nhiều tầng

Giá trị mặc định có thể được áp dụng bởi:

- Parser hoặc thư viện chuyển đổi.
- Constructor hoặc model binding.
- Schema hoặc API server.
- Admission/defaulting policy.
- Controller.
- Ứng dụng cuối cùng.

Cần xác định tầng nào sở hữu default. Nếu nhiều tầng cùng đặt mặc định khác nhau, hành vi trở nên khó dự đoán.

Một quy tắc tốt là ghi rõ default trong schema hoặc tài liệu API, kiểm thử sau bước defaulting và hiển thị giá trị hiệu lực khi người vận hành cần kiểm tra.

### 7.2. Không dùng truthiness để thay thế kiểm tra sự hiện diện

Trong một số ngôn ngữ, biểu thức kiểm tra kiểu if value có thể xem false, 0, chuỗi rỗng hoặc danh sách rỗng là falsy. Điều đó không đồng nghĩa trường bị thiếu.

Khi xử lý cấu hình, cần kiểm tra riêng:

- Trường có tồn tại không?
- Giá trị có phải null không?
- Kiểu dữ liệu có đúng không?
- Giá trị có nằm trong miền được phép không?

Nếu không, cấu hình replicas: 0 có thể bị thay bằng default 1 dù người gửi đã khai báo rõ 0.

## 8. Thứ tự, khóa trùng và tham chiếu

### 8.1. Không giả định mapping/object có thứ tự nghiệp vụ

JSON object và YAML mapping được dùng như tập cặp khóa/giá trị. Không nên dựa vào thứ tự khóa để biểu diễn thứ tự thực hiện.

Nếu thứ tự có ý nghĩa, hãy dùng array hoặc sequence:

~~~yaml
pipeline:
  steps:
    - name: build
    - name: test
    - name: package
~~~

Ở đây, thứ tự các phần tử trong steps có thể là một phần của ngữ nghĩa workflow. Engine cần công bố có chạy tuần tự, song song hay theo dependency graph.

Trong XML, thứ tự child element có thể được schema hoặc ứng dụng coi là quan trọng. Vì vậy, cần theo đúng hợp đồng của vocabulary thay vì áp dụng giả định chung từ JSON/YAML.

### 8.2. Khóa trùng cần được phát hiện

Một YAML mapping có thể bị viết nhầm:

~~~yaml
service:
  replicas: 2
  replicas: 5
~~~

Một parser có thể chấp nhận và chọn một giá trị, parser khác có thể từ chối hoặc xử lý khác. JSON cũng có vấn đề tương tự với tên thành viên trùng. Hệ thống cấu hình nên từ chối khóa trùng để tránh kết quả phụ thuộc parser.

### 8.3. Anchor, alias và merge không thay thế mô hình kế thừa

YAML có thể dùng anchor và alias để tái sử dụng cấu trúc:

~~~yaml
defaults: &service_defaults
  enabled: true
  replicas: 2

service_a:
  <<: *service_defaults
  name: service-a
~~~

Đây là cơ chế của YAML parser hoặc extension được hỗ trợ, không phải một chính sách kế thừa miền tổng quát. Cần kiểm tra parser có hỗ trợ merge key hay không và xác định dữ liệu sau khi resolve alias trông như thế nào.

Nếu cần kế thừa cấu hình theo môi trường, cần mô tả quy tắc merge rõ ràng: trường nào ghi đè, danh sách được thay toàn bộ hay nối thêm, null có xóa giá trị kế thừa không và xung đột được báo như thế nào.

### 8.4. Tham chiếu và biến môi trường là quy ước của ứng dụng

Ví dụ:

~~~yaml
database:
  host: DB_HOST_PLACEHOLDER
  password: DB_PASSWORD_REFERENCE
~~~

Placeholder trong ví dụ không phải phép nội suy tự động của YAML. Ứng dụng hoặc template engine phải quy định khi nào thay thế biến, biến nào được phép và điều gì xảy ra khi biến thiếu.

Tương tự, một chuỗi secretRef: db-password chỉ trở thành tham chiếu bí mật khi engine hiểu trường đó. Parser không tự truy cập secret store.

## 9. Cấu hình có thể mô tả dữ liệu, quy tắc hoặc một workflow

Không phải mọi cấu hình đều chỉ là tập giá trị. Một số cấu hình mô tả quy tắc hoặc đồ thị phụ thuộc.

### 9.1. Cấu hình dữ liệu

~~~yaml
database:
  host: db.internal
  port: 5432
  poolSize: 20
~~~

Ứng dụng đọc các giá trị và khởi tạo connection pool. File không tự mở kết nối; chương trình đọc nó mới quyết định.

### 9.2. Cấu hình quy tắc

~~~yaml
accessPolicy:
  default: deny
  rules:
    - subject: analyst
      resource: reports
      actions: [read]
~~~

Engine policy hiểu default: deny và danh sách rules là các quy tắc cấp quyền. Nếu chỉ parse YAML mà không có policy engine, đây vẫn chỉ là dữ liệu.

### 9.3. Cấu hình workflow

~~~yaml
tasks:
  build:
    command: compile
  test:
    command: run-tests
    dependsOn: [build]
  package:
    command: package
    dependsOn: [test]
~~~

Một workflow engine có thể biến dependsOn thành dependency graph và quyết định thứ tự chạy. Engine khác có thể bỏ qua trường đó nếu schema không định nghĩa. Ngữ nghĩa phụ thuộc vào interpreter.

### 9.4. Desired state

~~~yaml
service:
  name: catalog-api
  desiredReplicas: 3
  desiredVersion: 2.4.1
~~~

Controller có thể so sánh với trạng thái hiện tại và reconcile. Khác biệt giữa mô tả trạng thái đích và mô tả các bước thực hiện đến từ semantics của controller, không phải từ việc file dùng YAML.

## 10. An toàn khi đọc cấu hình không đáng tin cậy

Cấu hình thường đến từ repository, người dùng, pipeline hoặc hệ thống bên ngoài. Việc parse cấu hình cần được coi là xử lý dữ liệu đầu vào không đáng tin cậy.

Một số nguyên tắc:

- Giới hạn kích thước file, độ sâu lồng nhau và số lượng phần tử.
- Dùng parser an toàn, cập nhật và cấu hình rõ ràng.
- Tắt khả năng thực thi tag hoặc object construction tùy biến nếu không cần.
- Với XML, tắt external entity và external DTD khi không cần để tránh XXE và truy cập tài nguyên ngoài.
- Kiểm soát YAML alias/anchor để tránh cấu trúc mở rộng quá lớn hoặc tiêu tốn tài nguyên.
- Không thực thi shell command chỉ vì một trường văn bản có tên command; chỉ workflow engine có quyền và policy rõ ràng mới nên thực hiện.
- Không đưa secret trực tiếp vào file cấu hình được commit hoặc log.
- Xác thực quyền của người gửi trước khi cho phép engine áp dụng đặc tả.
- Giới hạn những resource kind, provider, plugin hoặc function mà cấu hình được phép gọi.

### 10.1. Parse thành công không đồng nghĩa được phép thực thi

Một tệp có thể đúng cú pháp, đúng schema nhưng chứa yêu cầu vượt quyền. Ví dụ, người dùng không được cấp quyền có thể gửi manifest yêu cầu tạo privileged workload hoặc truy cập namespace khác.

Sau structural validation, hệ thống vẫn cần authorization và policy validation. Đặc tả hợp lệ về mặt cấu trúc không tự động là yêu cầu được phép.

### 10.2. Không để cấu hình trở thành đường thực thi tùy ý

Nếu DSL có trường command, script, template hoặc plugin, cần xem đây là bề mặt thực thi có rủi ro. Engine phải kiểm soát danh sách lệnh, quyền, môi trường, secret và tài nguyên có thể truy cập.

Cần phân biệt cấu hình khai báo các thuộc tính mong muốn với cấu hình chỉ định code sẽ chạy. Một file có thể chứa cả hai loại; phải xác định rõ trường nào chỉ là dữ liệu và trường nào được interpreter thực thi.

## 11. Phiên bản, tương thích và migration cấu hình

Cấu hình thường tồn tại lâu hơn một phiên bản ứng dụng. Khi schema hoặc semantics thay đổi, cần có chính sách tương thích.

Ví dụ:

- Phiên bản 1 hiểu timeout là giây.
- Phiên bản 2 chuyển sang milliseconds.
- Một trường cũ bị đổi tên.
- Giá trị mặc định thay đổi.
- Một trường từng optional trở thành required.
- Một trường không còn được hỗ trợ.

Nếu không có version, cùng một file có thể được diễn giải khác nhau sau khi nâng cấp engine.

### 11.1. Version của định dạng và version của mô hình là khác nhau

JSON, YAML và XML có phiên bản đặc tả riêng. Nhưng ứng dụng còn có version của schema hoặc DSL. Một file YAML hợp lệ theo cú pháp YAML vẫn có thể không hợp lệ với apiVersion của một API.

Cần ghi rõ:

- Phiên bản cú pháp hoặc parser được hỗ trợ nếu có ảnh hưởng.
- Phiên bản schema/API.
- Phiên bản semantics của engine.
- Chính sách xử lý trường không biết.
- Cách migrate tài liệu cũ.

### 11.2. Unknown fields cần có chính sách

Nếu engine bỏ qua trường lạ, typo có thể bị che giấu:

~~~yaml
service:
  replcias: 3
~~~

Người viết định khai báo replicas, nhưng viết sai thành replcias. Nếu schema cho phép trường tùy ý và engine bỏ qua, dịch vụ có thể dùng default ngoài dự kiến.

Trong những vùng cấu hình quan trọng, nên từ chối trường không biết hoặc cảnh báo rõ. Nếu cần extensibility, hãy giới hạn vùng mở rộng bằng namespace hoặc object extensions có hợp đồng riêng.

### 11.3. Migration phải bảo toàn ý nghĩa

Khi chuyển schema, không chỉ đổi tên trường. Cần kiểm tra đơn vị, default, null semantics, thứ tự và cách merge. Nên có bước chuyển đổi có thể kiểm thử, hiển thị diff trước khi áp dụng và hỗ trợ rollback nếu migration tạo cấu hình sai.

## 12. Từ file cấu hình đến engine thực thi

Một pipeline cấu hình đáng tin cậy có thể gồm:

1. **Load:** đọc file hoặc nhận payload.
2. **Parse:** chuyển cú pháp thành object hoặc tree.
3. **Normalize:** chuẩn hóa kiểu, tên, đơn vị và giá trị mặc định.
4. **Validate schema:** kiểm tra cấu trúc và kiểu.
5. **Validate domain:** kiểm tra quy tắc nghiệp vụ và policy.
6. **Build model:** chuyển dữ liệu thành mô hình miền hoặc DSL representation.
7. **Plan:** tính những thay đổi cần thiết hoặc dependency graph.
8. **Review/dry-run:** cho người vận hành xem tác động dự kiến.
9. **Apply/evaluate:** thực hiện hoặc đánh giá theo semantics của engine.
10. **Observe:** kiểm tra trạng thái thực tế, báo lỗi và lưu dấu vết.

Sơ đồ:

~~~text
File / API payload
       |
       v
Parse + Normalize
       |
       v
Schema validation
       |
       v
Domain + Policy validation
       |
       v
Build semantic model
       |
       v
Plan / Dry run
       |
       v
Review / Approval
       |
       v
Engine / Controller
       |
       v
Observed state + Diagnostics
~~~

Không phải hệ thống nào cũng có đủ mọi bước, nhưng việc tách chúng giúp xác định lỗi thuộc cú pháp, schema, nghiệp vụ, quyền hay runtime.

## 13. Liên hệ với SQL, Java Stream, Logic và Desired State

Các mô hình lập trình khai báo có thể sử dụng JSON, YAML hoặc XML làm định dạng đầu vào, nhưng ngữ nghĩa khai báo đến từ mô hình xử lý.

| Mô hình | Phần khai báo | Thành phần diễn giải |
|---|---|---|
| SQL | SELECT, JOIN, WHERE, GROUP BY | Query planner và database engine |
| Java Stream | filter, map, collect | Stream pipeline và runtime |
| Logic rules | Facts và rules | Logic engine hoặc rule engine |
| Constraint solving | Variables, domains, constraints | Constraint solver |
| Desired state | Trạng thái đích và policy | Controller/reconciler |
| Workflow DSL | Tasks và dependencies | Workflow engine |

Ví dụ, một file YAML có thể mô tả danh sách rules. Logic engine sẽ diễn giải chúng thành quan hệ và kết luận. Nếu cùng file được đọc bởi một chương trình chỉ in nội dung, không có suy diễn nào xảy ra.

Tương tự, một file JSON có thể mô tả truy vấn hoặc pipeline. Nó chỉ trở thành một DSL thực sự khi có grammar, schema, semantics và engine được xác định.

## 14. Kiểm thử cấu hình và semantics

Kiểm thử nên xác nhận cả việc parse lẫn ý nghĩa sau khi diễn giải.

### 14.1. Kiểm thử cú pháp và schema

- File JSON/YAML/XML parse được.
- Kiểu dữ liệu được nhận đúng.
- Trường bắt buộc có mặt.
- Trường không biết được xử lý theo chính sách.
- Khóa trùng bị phát hiện.
- Namespace và encoding đúng.
- Giá trị biên và null được xử lý như hợp đồng.

### 14.2. Kiểm thử tương đương giữa các định dạng

Nếu JSON, YAML và XML đều được hỗ trợ cho cùng một mô hình, hãy parse từng tài liệu thành object chuẩn rồi so sánh:

~~~text
normalize(parseJson(jsonDocument))
    == normalize(parseYaml(yamlDocument))
    == normalize(parseXml(xmlDocument))
~~~

So sánh sau normalize cần xét các khác biệt hợp lệ như thứ tự mapping, cách biểu diễn số và default. Không nên chỉ so sánh chuỗi văn bản vì ba định dạng có cú pháp khác nhau.

### 14.3. Kiểm thử semantics

Với cùng một semantic model:

- Engine tạo cùng kế hoạch thay đổi.
- Ràng buộc nghiệp vụ được kiểm tra giống nhau.
- Các giá trị mặc định có hiệu lực như nhau.
- Thứ tự workflow được bảo toàn nếu có ý nghĩa.
- Tác dụng phụ được kiểm soát.
- Phiên bản engine xử lý tài liệu đúng theo version.

### 14.4. Kiểm thử dry-run và runtime

Dry-run nên cho biết tài nguyên nào sẽ được tạo, sửa hoặc xóa; policy nào được áp dụng; dependency nào chưa đáp ứng. Runtime test xác nhận trạng thái thực tế đã hội tụ và những lỗi được báo rõ.

Một cấu hình có thể vượt qua parse và schema nhưng thất bại ở runtime vì thiếu quyền, thiếu tài nguyên hoặc dependency chưa sẵn sàng. Những trạng thái này cần được phân biệt trong báo cáo.

## 15. Những lỗi thường gặp

- **Coi YAML là ngôn ngữ khai báo:** YAML chỉ là định dạng biểu diễn; controller hoặc engine mới quy định ý nghĩa.
- **Coi JSON là data model hoàn chỉnh:** JSON cung cấp các kiểu cơ bản nhưng không biết quy tắc nghiệp vụ của trường.
- **Coi XML Schema là semantics thực thi:** XSD xác thực cấu trúc và kiểu, không tự tạo tài nguyên hoặc chạy workflow.
- **Dựa vào thứ tự khóa mapping:** JSON object và YAML mapping không nên được dùng làm danh sách bước tuần tự.
- **Nhầm omitted, null, empty và default:** các trạng thái này có thể mang ý nghĩa khác nhau.
- **Tin parser suy luận kiểu giống nhau:** thư viện và phiên bản có thể xử lý scalar khác nhau.
- **Bỏ qua khóa trùng:** kết quả có thể phụ thuộc parser.
- **Cho rằng biến môi trường được nội suy tự động:** placeholder chỉ có ý nghĩa nếu ứng dụng quy định.
- **Bỏ qua version schema:** cùng tài liệu có thể bị diễn giải khác sau nâng cấp.
- **Cho phép trường lạ không kiểm soát:** typo có thể bị bỏ qua và dẫn đến default ngoài dự kiến.
- **Parse XML hoặc YAML không an toàn:** entity ngoài, alias hoặc tag tùy biến có thể tạo rủi ro.
- **Thực thi command chỉ dựa trên nội dung file:** cấu hình phải đi qua authorization, policy và giới hạn quyền.
- **Chỉ kiểm tra cú pháp:** file parse thành công chưa chắc hợp lệ nghiệp vụ hoặc thực thi được.

## 16. Quy trình thiết kế một định dạng cấu hình

1. **Xác định mô hình miền.** Liệt kê các đối tượng, thuộc tính, quan hệ và vòng đời.
2. **Chọn định dạng biểu diễn.** Cân nhắc JSON, YAML hoặc XML theo nhu cầu trao đổi, đọc, công cụ và tương thích.
3. **Định nghĩa schema.** Nêu rõ kiểu, trường bắt buộc, miền giá trị, khóa và cấu trúc lồng nhau.
4. **Định nghĩa semantics.** Giải thích từng trường tác động đến trạng thái hoặc quyết định nào.
5. **Quy định null, omitted, empty và default.** Không để parser hoặc ứng dụng tự suy đoán.
6. **Quản lý version và migration.** Bảo đảm tài liệu cũ có cách diễn giải xác định.
7. **Kiểm soát bảo mật.** Giới hạn parser, plugin, command, secret và quyền áp dụng.
8. **Xây pipeline validation.** Tách parse, schema, domain, policy và runtime checks.
9. **Hỗ trợ plan hoặc dry-run.** Hiển thị tác động trước khi apply.
10. **Kiểm thử semantics và vận hành.** Kiểm tra tương đương giữa định dạng, lỗi, retry và trạng thái thực tế.

## 17. Nguyên tắc ghi nhớ

JSON, YAML và XML là các cách biểu diễn dữ liệu. Chúng định nghĩa cú pháp và cấu trúc được parser nhận biết, nhưng không tự xác định mô hình lập trình, quy tắc nghiệp vụ hoặc hành động của hệ thống.

Muốn một tài liệu trở thành cấu hình khai báo có ý nghĩa, cần có mô hình miền, schema, semantics, phiên bản và engine diễn giải. Parser chuyển văn bản thành dữ liệu; schema xác nhận cấu trúc; domain validation kiểm tra quy tắc; controller hoặc engine mới lập kế hoạch và thực thi.

**Định dạng cho biết dữ liệu được viết như thế nào; mô hình và engine cho biết dữ liệu có nghĩa gì và hệ thống phải làm gì với nó.** Tách rõ hai lớp này giúp cấu hình dễ kiểm tra, tương thích và an toàn hơn.
