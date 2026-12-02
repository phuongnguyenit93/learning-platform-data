# Quản lý phiên bản hợp đồng API và trạng thái vòng đời

> **Học phần:** DEVOPS_BACKSTAGE  
> **Chương:** API Catalog  
> **Mục tiêu:** Mô hình hóa API trong Backstage Software Catalog, phân biệt phiên bản hợp đồng với định danh Catalog, quản lý thay đổi tương thích và không tương thích, liên kết API với component cung cấp/tiêu thụ, và điều phối vòng đời từ experimental đến production, deprecated và ngừng cung cấp.

## 1. API Catalog quản lý điều gì?

API Catalog là cách tổ chức các giao diện mà service hoặc component cung cấp cho những hệ thống khác. Một API entity trong Backstage mô tả hợp đồng có thể tiêu thụ, owner chịu trách nhiệm, System liên quan và trạng thái vòng đời. Phần hợp đồng có thể là OpenAPI, AsyncAPI, GraphQL, gRPC/Protocol Buffers hoặc một định dạng khác mà tổ chức quy ước.

Trong DEVOPS_BACKSTAGE, API Catalog giúp developer trả lời các câu hỏi:

- API nào đang tồn tại và dùng cho mục đích gì?
- Nhóm nào chịu trách nhiệm về hợp đồng?
- Component nào cung cấp API?
- Component nào đang tiêu thụ API?
- API đang ở giai đoạn thử nghiệm, production hay deprecated?
- Phiên bản hợp đồng nào đang được hỗ trợ?
- Consumer cần chuyển sang phiên bản nào khi một API sắp ngừng hoạt động?

Backstage Catalog lưu metadata và quan hệ để khám phá phần mềm. Nó không thay thế API gateway, schema registry, runtime telemetry hay hệ thống phát hành contract. Source of truth của hợp đồng vẫn nên nằm trong Git hoặc registry chuyên dụng; Catalog cung cấp góc nhìn thống nhất và liên kết tới nguồn đó.

## 2. Phân biệt ba loại version thường bị nhầm

Một API trong Backstage có thể xuất hiện nhiều trường mang chữ version, nhưng chúng mô tả các lớp khác nhau:

| Trường | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Entity apiVersion | backstage.io/v1alpha1 | Phiên bản định dạng descriptor của Backstage Catalog |
| Contract version | info.version: 2.1.0 | Phiên bản hợp đồng API được mô tả trong OpenAPI/AsyncAPI |
| API specification version | openapi: 3.1.0 | Phiên bản chuẩn OpenAPI dùng để viết tài liệu hợp đồng |

Ví dụ, apiVersion: backstage.io/v1alpha1 không có nghĩa API nghiệp vụ đang ở phiên bản 1.0. Nó cho biết Catalog phải diễn giải descriptor theo schema API entity của Backstage.

Tương tự, openapi: 3.1.0 là phiên bản của chuẩn OpenAPI. Phiên bản hợp đồng Payments API được khai báo riêng trong info.version, chẳng hạn 2.1.0.

Định danh entity của Catalog lại là bộ ba kind, namespace và name. Ví dụ api:default/payments-api-v2. Đây là khóa nhận diện API entity trong Catalog, không phải chuỗi SemVer của tài liệu OpenAPI.

Không tạo một trường spec.version rồi kỳ vọng Catalog hiểu đó là trường version chuẩn. API entity mặc định có các trường chính spec.type, spec.lifecycle, spec.owner, spec.system (tùy chọn) và spec.definition; contract version nằm trong nội dung definition hoặc metadata mà tổ chức tự quy ước.

## 3. Cấu trúc API entity trong Software Catalog

API entity dùng apiVersion: backstage.io/v1alpha1 và kind: API. Các trường quan trọng:

| Trường | Bắt buộc | Vai trò |
| --- | --- | --- |
| metadata.name | Có | Định danh entity trong namespace |
| metadata.namespace | Không | Namespace; mặc định là default |
| metadata.description | Không | Mô tả API |
| metadata.tags | Không | Từ khóa để tìm kiếm và phân loại |
| metadata.links | Không | Liên kết tới portal, changelog hoặc migration guide |
| spec.type | Có | Định dạng hợp đồng: openapi, asyncapi, graphql, grpc... |
| spec.lifecycle | Có | Trạng thái vòng đời API |
| spec.owner | Có | User hoặc Group chịu trách nhiệm |
| spec.system | Không | System mà API thuộc về |
| spec.definition | Có | Nội dung hợp đồng tương ứng với spec.type |

Ví dụ descriptor:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: payments-api
  description: API xử lý thanh toán và truy vấn giao dịch
  tags:
    - payments
    - public-api
    - rest
  links:
    - url: https://docs.example.com/payments/migration
      title: Migration guide
      type: documentation
spec:
  type: openapi
  lifecycle: production
  owner: group:default/payments
  system: system:default/commerce
  definition:
    $text: ./apis/payments/openapi.yaml
~~~

spec.owner là nhóm chịu trách nhiệm cuối cùng và là đầu mối khi có sự cố hoặc yêu cầu thay đổi. spec.system liên kết API với System nghiệp vụ. Các reference nên dùng dạng đầy đủ như group:default/payments và system:default/commerce trong descriptor để giảm nhầm lẫn namespace.

spec.definition có thể chứa nội dung hợp đồng trực tiếp hoặc dùng $text để nạp nội dung từ file tương đối với descriptor. Cách tham chiếu file giúp contract được review độc lập và có thể được sử dụng bởi công cụ lint/test trong CI.

## 4. Tổ chức hợp đồng trong repository

Với một service có nhiều API hoặc nhiều major version, nên tổ chức file sao cho dễ review và không nhầm nguồn:

~~~text
payments-api/
├── catalog-info.yaml
├── apis/
│   ├── payments/
│   │   ├── v1/
│   │   │   └── openapi.yaml
│   │   └── v2/
│   │       └── openapi.yaml
│   └── events/
│       └── asyncapi.yaml
├── docs/
│   ├── api-overview.md
│   └── migration-v1-to-v2.md
└── .github/
    └── workflows/
        └── api-contract.yml
~~~

Quy ước:

- Đặt mỗi contract gần service hoặc component sở hữu nó.
- Dùng thư mục theo API name và major version khi nhiều major cùng tồn tại.
- Không ghi đè contract cũ khi cần giữ lịch sử hỗ trợ; giữ release/tag hoặc file phiên bản.
- Để catalog-info.yaml khai báo API entity và liên kết tới đúng file definition.
- Dùng pull request để review thay đổi hợp đồng trước khi publish.

Nếu nhiều API entity nằm trong một repository, có thể duy trì nhiều descriptor riêng hoặc nhiều entity document theo quy ước Catalog. Điều quan trọng là mỗi API entity có identity ổn định và definition trỏ đúng contract.

## 5. Đặt contract version trong OpenAPI

Ví dụ OpenAPI 3.x cho Payments API v1:

~~~yaml
openapi: 3.1.0
info:
  title: Payments API
  version: 1.8.2
  description: API xử lý thanh toán
servers:
  - url: https://api.example.com/v1
paths:
  /payments:
    get:
      operationId: listPayments
      summary: Liệt kê giao dịch
      responses:
        '200':
          description: Danh sách giao dịch
          content:
            application/json:
              schema:
                type: array
                items:
                  $ref: '#/components/schemas/Payment'
components:
  schemas:
    Payment:
      type: object
      required:
        - id
        - amount
      properties:
        id:
          type: string
        amount:
          type: number
        currency:
          type: string
~~~

Ở đây:

- openapi: 3.1.0 là phiên bản chuẩn OpenAPI.
- info.version: 1.8.2 là phiên bản contract của Payments API.
- servers.url chỉ ra base URL thực tế mà consumer dùng.
- paths và components mô tả operation, request, response và schema.

Khi phát hành thay đổi tương thích, cập nhật info.version theo quy ước SemVer của tổ chức. Không chỉ đổi info.version mà quên thay đổi schema hoặc endpoint thực tế; version phải phản ánh contract đã được review và phát hành.

Nếu API hỗ trợ nhiều deployment environment, có thể khai báo server variables hoặc tài liệu riêng cho môi trường. Không dùng URL Backstage làm base URL API; servers phải trỏ tới API runtime thực tế.

## 6. Tham chiếu contract từ API entity bằng $text

API entity có thể tham chiếu file OpenAPI thay vì nhúng toàn bộ nội dung trong descriptor:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: payments-api-v1
  title: Payments API v1
  description: Hợp đồng REST cho major version 1
spec:
  type: openapi
  lifecycle: production
  owner: group:default/payments
  system: system:default/commerce
  definition:
    $text: ./apis/payments/v1/openapi.yaml
~~~

Catalog thay $text bằng nội dung file được tham chiếu và lưu nó trong spec.definition. Đường dẫn tương đối được phân giải từ thư mục chứa descriptor catalog-info.yaml.

Nếu dùng URL ngoài các SCM integration thông thường, backend có thể cần cấu hình backend.reading.allow cho host/path tương ứng. Chỉ allow các nguồn tin cậy; không cho descriptor tham chiếu tùy ý tới host không được kiểm soát.

Với OpenAPI có nhiều $ref sang file khác, kiểm tra cơ chế bundle/resolve của pipeline và cách descriptor được xử lý. Có thể build một file contract đã bundle để Catalog và consumer tool cùng đọc được một artifact nhất quán.

## 7. Quản lý SemVer và quy tắc tương thích

SemVer có dạng MAJOR.MINOR.PATCH:

| Phần | Khi tăng | Ví dụ |
| --- | --- | --- |
| MAJOR | Có thay đổi không tương thích với consumer | 1.8.2 → 2.0.0 |
| MINOR | Thêm chức năng tương thích ngược | 1.8.2 → 1.9.0 |
| PATCH | Sửa lỗi hợp đồng tương thích ngược | 1.8.2 → 1.8.3 |

Quy tắc cụ thể phải được tổ chức công bố cùng API governance. Một số thay đổi tưởng như tương thích vẫn có thể làm hỏng client được generate hoặc client có validation nghiêm ngặt.

Ví dụ các thay đổi thường được xem là breaking:

- Xóa hoặc đổi tên endpoint, method hay operation.
- Xóa field response mà consumer đang sử dụng.
- Đổi kiểu dữ liệu hoặc ý nghĩa của field.
- Chuyển request parameter tùy chọn thành bắt buộc.
- Thu hẹp tập giá trị enum mà consumer có thể gửi.
- Thay đổi authentication, authorization hoặc error contract theo cách consumer hiện tại không đáp ứng được.
- Đổi semantics của một operation dù schema không đổi.

Các thay đổi thường có thể tương thích:

- Thêm endpoint mới.
- Thêm operation mới.
- Thêm request field tùy chọn.
- Sửa mô tả hoặc ví dụ mà không đổi semantics.
- Sửa lỗi triển khai mà không thay đổi contract công bố.

Cần thận trọng với việc thêm response field hoặc enum value. Client có thể dùng strict schema validation, generated enum hoặc exhaustive switch; vì vậy thêm không phải lúc nào cũng an toàn cho mọi consumer. Kiểm tra chính sách tương thích và loại client mà tổ chức hỗ trợ.

## 8. Chọn chiến lược versioning cho API

Không phải mỗi lần tăng patch/minor đều cần tạo một API entity mới trong Catalog. Backstage khuyến nghị có thể mô hình hóa major version thành các API entity riêng, nhưng không nên tạo entity cho mọi thay đổi minor hoặc patch.

| Chiến lược | Ví dụ | Khi phù hợp |
| --- | --- | --- |
| Một entity cho một API product | api:default/payments-api, definition có info.version: 1.8.2 | Chỉ một major đang được hỗ trợ hoặc Catalog chỉ cần biểu diễn phiên bản hiện hành |
| Một entity cho mỗi major | payments-api-v1, payments-api-v2 | Hai major cùng tồn tại và consumer cần chọn contract rõ ràng |
| Một entity cho từng patch | payments-api-v1-8-2 | Thường quá chi tiết, không phù hợp để mô hình hóa graph Catalog |

Ví dụ hai major version được hỗ trợ song song:

~~~text
API entities
├── api:default/payments-api-v1
│   ├── contract info.version: 1.8.2
│   └── lifecycle: deprecated
└── api:default/payments-api-v2
    ├── contract info.version: 2.1.0
    └── lifecycle: production
~~~

Mỗi major version có contract riêng, consumer relation riêng và kế hoạch deprecation riêng. Các release minor/patch tiếp tục được ghi trong info.version, Git tag, release note hoặc API registry.

## 9. Phân biệt lifecycle của Catalog và version của contract

spec.lifecycle mô tả trạng thái vòng đời của API entity. Nó không thay thế contract version:

| Lifecycle | Ý nghĩa |
| --- | --- |
| experimental | API đang thử nghiệm, chưa có cam kết ổn định đầy đủ |
| production | API được duy trì và hỗ trợ như một giao diện chính thức |
| deprecated | API ở cuối vòng đời và có thể bị ngừng cung cấp sau này |

Catalog chấp nhận giá trị lifecycle khác theo taxonomy của tổ chức, nhưng ba giá trị trên là các giá trị thông dụng. Hãy định nghĩa ý nghĩa, tiêu chí chuyển trạng thái và trách nhiệm của owner rõ ràng.

Ví dụ một API vẫn có contract version 1.8.2 nhưng lifecycle đã là deprecated. Contract version cho biết schema đang được công bố; lifecycle cho biết trạng thái hỗ trợ của API entity đó.

Backstage không tự chuyển API sang deprecated khi contract đạt một số tuổi nhất định. Catalog cũng không tự chặn request runtime khi lifecycle đổi. Owner và quy trình CI/release phải quản lý transition; API gateway hoặc runtime platform thực thi chính sách ngừng cung cấp.

## 10. Thiết kế quy trình deprecation và sunset

Deprecation cần thời gian chuyển đổi cho consumer. Một quy trình thực tế có thể gồm:

1. **Thông báo:** công bố API/operation sẽ deprecated và lý do.
2. **Chỉ định thay thế:** xác định major version hoặc endpoint mới.
3. **Công bố thời hạn:** nêu ngày dự kiến ngừng hỗ trợ (sunset date).
4. **Hướng dẫn migration:** cung cấp bảng mapping request/response và ví dụ code.
5. **Theo dõi consumer:** xác định component nào còn dùng phiên bản cũ.
6. **Hỗ trợ chuyển đổi:** phối hợp với owner các consumer và cung cấp môi trường thử nghiệm.
7. **Ngừng cung cấp:** chỉ thực hiện sau khi policy, thông báo và điều kiện hỗ trợ được đáp ứng.
8. **Dọn Catalog:** cập nhật hoặc gỡ API entity khỏi nguồn quản lý sau khi API thực sự ngừng và không còn cần hiển thị.

Có thể dùng annotation theo quy ước nội bộ để công bố ngày và API thay thế:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: payments-api-v1
  annotations:
    platform.example.com/sunset-date: '2027-06-30'
    platform.example.com/replaced-by: 'api:default/payments-api-v2'
  links:
    - url: https://docs.example.com/payments/v1-to-v2
      title: Migration guide
      type: documentation
spec:
  type: openapi
  lifecycle: deprecated
  owner: group:default/payments
  system: system:default/commerce
  definition:
    $text: ./apis/payments/v1/openapi.yaml
~~~

Các annotation platform.example.com/sunset-date và platform.example.com/replaced-by là ví dụ metadata do tổ chức tự định nghĩa, không phải annotation chuẩn được Backstage tự hiểu. Có thể dùng chúng để hiển thị qua custom plugin, query hoặc báo cáo governance.

### 10.1. Deprecation ở cấp API và cấp operation

Có hai phạm vi cần phân biệt:

- spec.lifecycle: deprecated đánh dấu toàn bộ API entity trong Catalog.
- Trường deprecated: true trong một operation của OpenAPI đánh dấu operation cụ thể đã bị deprecated trong contract.

Ví dụ:

~~~yaml
paths:
  /legacy-payments:
    get:
      operationId: listLegacyPayments
      deprecated: true
      summary: Liệt kê giao dịch theo API cũ
      responses:
        '200':
          description: Danh sách giao dịch
~~~

Một API có thể vẫn ở lifecycle production trong khi một operation riêng đã deprecated. Ngược lại, khi toàn bộ major version sắp ngừng, chuyển API entity sang lifecycle deprecated và cung cấp thông tin migration.

## 11. Liên kết API với component cung cấp và consumer

API entity mô tả hợp đồng; Component entity mô tả phần mềm thực thi hoặc tiêu thụ hợp đồng. Backstage tạo quan hệ từ các field trên Component:

- spec.providesApis: API mà Component cung cấp.
- spec.consumesApis: API mà Component sử dụng.

Ví dụ Component Payments API cung cấp hai major:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-service
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
  system: system:default/commerce
  providesApis:
    - api:default/payments-api-v1
    - api:default/payments-api-v2
~~~

Một component consumer:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: checkout-service
spec:
  type: service
  lifecycle: production
  owner: group:default/checkout
  system: system:default/commerce
  consumesApis:
    - api:default/payments-api-v2
~~~

Catalog tạo các quan hệ providesApi/apiProvidedBy và consumesApi/apiConsumedBy. Nhờ đó, owner có thể tìm component nào cung cấp API và component nào khai báo đang tiêu thụ API đó.

Không khai báo quan hệ tiêu thụ từ API entity này sang API entity khác như thể contract tự gọi contract. Quan hệ tiêu thụ thường thuộc về Component thực hiện request.

## 12. Dùng Catalog graph để điều phối migration

Khi payments-api-v1 chuyển sang deprecated, owner có thể truy vấn các Component có quan hệ consumesApi tới API v1. Từ danh sách đó, tạo kế hoạch migration theo từng consumer team.

Ví dụ bảng theo dõi:

| Consumer | Owner | API đang dùng | Trạng thái migration |
| --- | --- | --- | --- |
| checkout-service | group:default/checkout | v1 | Chuyển sang v2 |
| invoice-service | group:default/billing | v1 | Đang kiểm thử |
| reporting-service | group:default/data | v2 | Đã chuyển |
| mobile-bff | group:default/mobile | v1 | Cần xác nhận release |

Quan hệ Catalog chỉ phản ánh metadata được khai báo và xử lý trong Catalog. Nó không tự chứng minh rằng mọi request runtime đều được ghi nhận, cũng không bảo đảm danh sách consumer đầy đủ nếu một component chưa khai báo consumesApis.

Để quyết định có thể sunset hay chưa, kết hợp:

- Catalog graph để xác định owner và consumer được khai báo.
- API gateway/service mesh telemetry để kiểm tra traffic thực tế.
- Access log hoặc client identity để phát hiện consumer chưa được đăng ký.
- Release/deployment inventory để biết phiên bản client đang chạy.
- Xác nhận của owner consumer theo quy trình migration.

Không ngừng API chỉ vì Catalog không còn consumer relation; hãy kiểm tra traffic và các consumer ngoài Backstage.

## 13. Quản lý version theo định dạng API

Các định dạng có cách thể hiện version khác nhau:

| Định dạng | Vị trí thường dùng | Lưu ý |
| --- | --- | --- |
| OpenAPI | info.version | openapi là phiên bản chuẩn OpenAPI, không phải version contract |
| AsyncAPI | info.version | asyncapi là phiên bản chuẩn AsyncAPI |
| GraphQL | Schema, changelog và release/tag của schema registry | GraphQL thường tiến hóa bằng thêm field/argument và deprecate field cũ |
| gRPC/Protobuf | Package/version namespace, ví dụ payments.v1, cùng release metadata | Tuân theo quy tắc tương thích của Protocol Buffers và gRPC |

Ví dụ AsyncAPI:

~~~yaml
asyncapi: 3.0.0
info:
  title: Payment Events
  version: 2.0.1
servers:
  production:
    host: events.example.com
    protocol: kafka
channels:
  paymentCreated:
    address: payment.created
    messages:
      PaymentCreated:
        $ref: '#/components/messages/PaymentCreated'
components:
  messages:
    PaymentCreated:
      payload:
        type: object
        properties:
          paymentId:
            type: string
          amount:
            type: number
~~~

Ví dụ Protobuf có package version:

~~~protobuf
syntax = "proto3";

package payments.v1;

service PaymentService {
  rpc GetPayment(GetPaymentRequest) returns (GetPaymentResponse);
}

message GetPaymentRequest {
  string payment_id = 1;
}

message GetPaymentResponse {
  string payment_id = 1;
  string status = 2;
}
~~~

Không áp dụng máy móc info.version cho mọi định dạng. Hãy xác định trường version chính thức của format, quy tắc release và cách Catalog entity đại diện cho major version.

## 14. Quy trình CI kiểm tra thay đổi hợp đồng API

CI cần kiểm tra contract trước khi cập nhật API entity hoặc phát hành service. Một pipeline có thể gồm:

~~~mermaid
flowchart TD
  PR["Pull request thay đổi contract"]
  Lint["Lint và validate schema"]
  Diff["So sánh với contract đã phát hành"]
  Compat{"Có breaking change?"}
  Bump["Kiểm tra version bump"]
  Review["Owner/API review"]
  Test["Contract & integration tests"]
  Publish["Publish contract/release"]
  Catalog["Cập nhật API entity và quan hệ"]
  Fail["Fail pipeline / yêu cầu major version"]

  PR --> Lint --> Diff --> Compat
  Compat -->|Có| Fail
  Compat -->|Không| Bump --> Review --> Test --> Publish --> Catalog
~~~

Các bước nên có:

1. **Parse/validate:** contract đúng chuẩn OpenAPI/AsyncAPI/GraphQL/Protobuf.
2. **Lint:** kiểm tra naming, operationId, error schema, security và quy ước nội bộ.
3. **Diff:** so sánh contract với bản phát hành trước.
4. **Compatibility check:** phân loại thay đổi breaking/non-breaking theo policy.
5. **SemVer check:** kiểm tra MAJOR/MINOR/PATCH có phù hợp kết quả diff.
6. **Review:** API owner và đại diện consumer review các thay đổi ảnh hưởng.
7. **Test:** chạy contract test, provider test và consumer-driven test nếu có.
8. **Publish:** phát hành contract artifact và changelog.
9. **Catalog update:** cập nhật API entity definition, lifecycle, version metadata và quan hệ.

Một số công cụ có thể được tích hợp như Spectral để lint OpenAPI hoặc công cụ diff chuyên dụng để phát hiện breaking change. Kết quả của công cụ cần được áp dụng theo policy của tổ chức; không coi mọi thay đổi được công cụ đánh dấu là non-breaking đều an toàn với tất cả consumer.

## 15. Quy trình phát hành major version mới

Khi cần breaking change, giữ v1 và v2 song song trong giai đoạn chuyển đổi:

1. Tạo contract v2 và kiểm tra độc lập.
2. Tạo API entity payments-api-v2 với lifecycle experimental.
3. Liên kết v2 với Component cung cấp bằng providesApis.
4. Consumer thử tích hợp và chạy contract test.
5. Khi v2 đáp ứng tiêu chí vận hành, chuyển lifecycle thành production.
6. Đánh dấu v1 là deprecated, thêm migration guide và sunset date.
7. Cập nhật consumesApis của từng Component khi migration hoàn tất.
8. Theo dõi runtime traffic để xác nhận không còn consumer dùng v1.
9. Ngừng v1 theo lịch đã công bố.
10. Gỡ entity v1 khỏi Catalog khi source of truth không còn công bố API đó.

Không đổi metadata.name của payments-api-v1 thành payments-api-v2 khi đó là major API khác. Tạo entity mới giúp giữ lịch sử quan hệ và cho phép hai major tồn tại cùng lúc.

## 16. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| API entity không xuất hiện | Descriptor sai kind/apiVersion hoặc thiếu field bắt buộc | Kiểm tra kind: API, spec.type, lifecycle, owner và definition |
| API definition rỗng | $text sai đường dẫn hoặc backend không đọc được file | Kiểm tra path tương đối và SCM integration |
| API viewer không hiển thị endpoint đúng | Thiếu servers hoặc base URL | Khai báo OpenAPI servers hoặc AsyncAPI servers |
| Catalog hiển thị nhầm version | Nhầm openapi với info.version hoặc nhầm apiVersion descriptor | Kiểm tra đúng lớp version |
| Hai major version ghi đè nhau | Dùng chung metadata.name | Tạo entity name riêng cho mỗi major |
| Catalog có quá nhiều entity | Tạo entity cho từng patch/minor | Giữ patch/minor trong contract release, chỉ tách major khi cần |
| Consumer không hiện trong API relation | Component chưa khai báo consumesApis | Cập nhật descriptor consumer |
| Component không hiện là provider | Component thiếu providesApis | Cập nhật descriptor provider |
| API chuyển deprecated nhưng traffic vẫn còn | Catalog lifecycle không điều khiển runtime | Dùng telemetry và quy trình sunset |
| API bị xóa nhưng lại xuất hiện | Source descriptor/provider vẫn còn quản lý entity | Cập nhật source of truth và xử lý Location/provider |
| Version tăng nhưng contract không đổi đúng | Không có compatibility check trong CI | Thêm diff, SemVer policy và contract tests |
| Consumer không biết cách chuyển version | Thiếu migration guide và thông tin thay thế | Thêm link migration, owner và sunset date |

## 17. Bài thực hành: quản lý Payments API v1 và v2

### Mục tiêu

Tạo hai API entity trong Catalog, quản lý lifecycle song song và migration của consumer.

### Bước 1 — Tạo hai contract

- apis/payments/v1/openapi.yaml có info.version: 1.8.2 và server /v1.
- apis/payments/v2/openapi.yaml có info.version: 2.0.0 và server /v2.
- Ghi rõ thay đổi breaking trong changelog v2.

### Bước 2 — Tạo API entity

Descriptor v1:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: payments-api-v1
spec:
  type: openapi
  lifecycle: production
  owner: group:default/payments
  system: system:default/commerce
  definition:
    $text: ./apis/payments/v1/openapi.yaml
~~~

Descriptor v2:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: payments-api-v2
spec:
  type: openapi
  lifecycle: experimental
  owner: group:default/payments
  system: system:default/commerce
  definition:
    $text: ./apis/payments/v2/openapi.yaml
~~~

### Bước 3 — Khai báo provider và consumer

Component Payments Service cung cấp cả hai API:

~~~yaml
spec:
  providesApis:
    - api:default/payments-api-v1
    - api:default/payments-api-v2
~~~

Component Checkout đang dùng v1:

~~~yaml
spec:
  consumesApis:
    - api:default/payments-api-v1
~~~

### Bước 4 — Chuyển lifecycle

Sau khi v2 vượt qua contract test và production readiness review:

- Chuyển v2 từ experimental sang production.
- Chuyển v1 từ production sang deprecated.
- Thêm annotation sunset date và link migration guide cho v1.
- Thông báo cho owner của các Component đang consume v1.

### Bước 5 — Xác minh migration

- Tìm các Component có quan hệ consumesApi tới v1.
- Xác nhận từng owner đã cập nhật descriptor.
- Đối chiếu Catalog với API gateway traffic.
- Chỉ ngừng v1 khi đạt điều kiện sunset của tổ chức.
- Cập nhật source descriptor và gỡ entity cũ khỏi Catalog khi phù hợp.

### Ma trận kiểm thử

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| API descriptor có đủ field bắt buộc | Entity được Catalog xử lý |
| info.version tăng patch | Không tạo entity Catalog mới |
| Phát hành major v2 | Có entity API riêng nếu cần hai major cùng tồn tại |
| Breaking change nhưng chỉ bump minor | CI từ chối theo SemVer policy |
| Component khai báo providesApis | Catalog tạo quan hệ provider |
| Component khai báo consumesApis | Catalog tạo quan hệ consumer |
| V1 chuyển deprecated | Catalog thể hiện trạng thái deprecated |
| Consumer còn traffic v1 | Chưa thực hiện sunset |
| Tất cả consumer đã chuyển và traffic về 0 | Có thể xem xét ngừng v1 theo quy trình |

## 18. Checklist quản lý phiên bản và lifecycle API

- [ ] Mỗi API có một API entity với kind: API.
- [ ] spec.type, spec.lifecycle, spec.owner và spec.definition được khai báo.
- [ ] spec.system được khai báo nếu API thuộc một System.
- [ ] Phân biệt apiVersion của descriptor, contract version và specification version.
- [ ] Contract có version theo format và quy ước release.
- [ ] OpenAPI có servers; AsyncAPI có servers phù hợp runtime.
- [ ] Contract source được quản lý trong Git hoặc registry có version.
- [ ] API entity tham chiếu đúng contract file.
- [ ] Major version có entity riêng khi cần được khám phá và hỗ trợ song song.
- [ ] Minor/patch không tạo entity Catalog mới nếu không có nhu cầu graph rõ ràng.
- [ ] Component provider khai báo providesApis.
- [ ] Component consumer khai báo consumesApis.
- [ ] CI lint, validate, diff và kiểm tra SemVer.
- [ ] Breaking change có API owner và consumer review.
- [ ] Lifecycle experimental/production/deprecated có tiêu chí chuyển rõ ràng.
- [ ] API deprecated có migration guide, replacement và sunset date.
- [ ] Runtime telemetry được kiểm tra trước khi ngừng API.
- [ ] Không dùng Catalog lifecycle như cơ chế chặn request runtime.
- [ ] Source of truth được cập nhật trước khi xóa API entity.

## Tài liệu tham khảo

- [Backstage — Descriptor Format of Catalog Entities](https://backstage.io/docs/features/software-catalog/descriptor-format/): cấu trúc API entity, spec.type, spec.lifecycle, spec.owner, spec.definition và $text.
- [Backstage — Creating the Catalog Graph](https://backstage.io/docs/features/software-catalog/creating-the-catalog-graph/): khuyến nghị mô hình major API versions và quan hệ giữa Component với API.
- [Backstage — Well-known Relations](https://backstage.io/docs/features/software-catalog/well-known-relations/): providesApi, apiProvidedBy, consumesApi, apiConsumedBy và partOf.
- [Backstage — Entity References](https://backstage.io/docs/features/software-catalog/references/): định danh entity theo kind, namespace và name.
- [Backstage — The Life of an Entity](https://backstage.io/docs/features/software-catalog/life-of-an-entity/): ingestion, processing và stitching của Catalog.
- [OpenAPI Specification](https://spec.openapis.org/oas/latest.html): định nghĩa hợp đồng HTTP API.
- [AsyncAPI Specification](https://www.asyncapi.com/docs/reference/specification/latest): định nghĩa hợp đồng message-driven API.
- [Semantic Versioning](https://semver.org/): quy tắc MAJOR, MINOR và PATCH.

> **Lưu ý phiên bản:** API entity hiện dùng backstage.io/v1alpha1. Trường và hành vi của API viewer phụ thuộc phiên bản Backstage và plugin được cài. Hãy kiểm tra schema Catalog, contract tooling và API gateway policy của tổ chức trước khi áp dụng quy trình production.
