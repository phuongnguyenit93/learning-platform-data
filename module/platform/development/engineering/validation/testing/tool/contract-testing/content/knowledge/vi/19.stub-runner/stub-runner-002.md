# Đóng gói hợp đồng và WireMock mapping thành stubs JAR

Trong **Spring Cloud Contract (SCC)**, provider có thể định nghĩa hợp đồng HTTP bằng Groovy DSL hoặc YAML, chạy các **generated provider tests** để xác minh implementation, rồi tạo **WireMock stub mappings** từ chính các hợp đồng ấy. Khi những mappings được đóng gói vào một Maven artifact có classifier `stubs`, consumer có thể tải artifact bằng **Spring Cloud Contract Stub Runner** để kiểm tra HTTP client mà không cần gọi provider đang chạy.

Trọng tâm của bài học không chỉ là tạo một file JAR. Một **stubs JAR đáng tin** phải giữ được mối liên hệ giữa contract source, các mapping WireMock sinh ra, dữ liệu body kèm theo, tọa độ Maven, provider application version và kết quả xác minh. Nếu consumer sử dụng stub cũ hoặc một JAR chứa mapping khác với source đang review, contract test có thể xanh nhưng không bảo vệ được tích hợp thật.

Bài học thuộc chương **Stub Runner** trong lộ trình thực hành contract testing Java/Spring bằng **Pact, Pact Broker và Spring Cloud Contract**. Nội dung hướng dẫn dòng công việc từ contract DSL đến generated mapping, cấu trúc classifier JAR, kiểm tra artifact, publish Maven repository, tải và chạy stub trong consumer test, quản lý phiên bản và xử lý lỗi CI/CD.

Sau bài này, bạn cần có thể giải thích và thực hiện:

- Phân biệt **contract DSL**, **WireMock mapping**, **response-body fixture** và **stubs JAR**.
- Cấu hình Spring Cloud Contract Maven plugin để tạo provider tests và stub mappings từ cùng contract.
- Hiểu cách Maven gắn `stubs` làm **classifier** chứ không phải đổi tên provider artifact.
- Kiểm tra nội dung archive và các đường dẫn metadata trước khi phát hành.
- Dùng Stub Runner để chạy stub từ classpath, Maven local repository hoặc remote repository.
- Viết consumer test với WebClient/RestClient/Feign client thật, không chỉ gọi WireMock thủ công.
- Thiết kế pipeline bảo đảm stub có phiên bản bất biến, an toàn và truy nguyên được.

---

## 1. Vì sao cần đóng gói thành stubs JAR?

Giả sử `checkout-service` gọi `order-service` qua HTTP. Checkout cần kiểm tra:

~~~http
GET /v1/orders/ORD-42
Accept: application/json
~~~

và kỳ vọng:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
~~~

~~~json
{
  "orderId": "ORD-42",
  "status": "PAID",
  "totalCents": 125000
}
~~~

Nếu consumer test phải khởi động toàn bộ provider cùng database và message broker, mỗi lần chạy test sẽ phụ thuộc môi trường, thời gian khởi động và dữ liệu. Stub Runner giúp consumer nhận một **HTTP server giả lập** với behavior được sinh từ contract provider đã quản lý.

Luồng ý tưởng:

~~~mermaid
flowchart TD
  C["Contract source<br/>Groovy / YAML"] --> P["SCC Maven / Gradle plugin"]
  P --> T["Generated provider tests"]
  P --> W["WireMock mappings + body files"]
  T --> V{"Provider verification"}
  V -->|"Pass"| A["Package + publish"]
  W --> A
  A --> J["Maven stubs JAR<br/>classifier: stubs"]
  J --> R["Spring Cloud Contract Stub Runner"]
  R --> S["WireMock HTTP stub server"]
  S --> U["Consumer production client tests"]
~~~

Hai lớp kiểm tra không thay thế nhau:

1. **Provider generated test** chứng minh implementation đang được test trả response phù hợp contract.
2. **Consumer test với Stub Runner** chứng minh HTTP client và logic consumer xử lý request/response mẫu phù hợp.

Một JAR stub không tự chứng minh provider thật đã pass. Nó là **artifact của kỳ vọng**, cần đi kèm kết quả provider verification có provenance rõ.

## 2. Phân biệt các loại artifact trong workflow

| Thành phần | Ví dụ | Vai trò |
|---|---|---|
| Contract source | `get-paid-order.groovy` | Định nghĩa request/response theo SCC DSL |
| Generated provider test | Java test class dưới build output | Xác minh provider implementation |
| WireMock mapping | JSON với `request` và `response` | Hướng dẫn WireMock trả response cho request khớp |
| Body fixture | `response.json`, `invoice.pdf` | Dữ liệu payload sử dụng bởi contract hoặc mapping |
| Provider application JAR | `order-service-1.8.4.jar` | Ứng dụng triển khai |
| Stubs JAR | `order-service-1.8.4-stubs.jar` | Các stub có thể tiêu thụ độc lập |
| Maven metadata | groupId, artifactId, version, classifier | Xác định và resolve artifact |
| Stub Runner | Test dependency/runner | Tìm artifact, chạy WireMock và expose port |
| Pact JSON | Consumer-generated contract theo Pact | **Không phải** SCC stubs JAR |

**WireMock mapping khác contract DSL.** Contract là nguồn mô tả hành vi có thể sinh cả test lẫn stub; mapping là cấu hình WireMock được converter sinh ra. Không nên sửa mapping generated như thể nó là nguồn hợp đồng chính thức, trừ khi có workflow riêng được thiết kế rõ cho các mapping viết thủ công.

## 3. Maven tọa độ: hiểu đúng classifier stubs

Một provider có Maven coordinates:

~~~text
groupId:    com.acme.platform
artifactId: order-service
version:    1.8.4
packaging:  jar
~~~

Artifact chính thường được nhận diện bởi:

~~~text
com.acme.platform:order-service:1.8.4
~~~

Stubs artifact dùng cùng groupId/artifactId/version nhưng thêm **classifier**:

~~~text
com.acme.platform:order-service:1.8.4:stubs
~~~

Tại repository, file có thể được đặt tên:

~~~text
order-service-1.8.4.jar
order-service-1.8.4-stubs.jar
~~~

`stubs` không phải một version riêng, cũng không cần là một artifactId khác như `order-service-stubs`. Nó là **classifier** của artifact đính kèm (*attached artifact*) trong mô hình Maven thông dụng.

### 3.1. Vì sao vẫn cần version rõ ràng?

Consumer C42 dùng `order-service:1.8.4:stubs` sẽ nhìn thấy behavior được đóng gói tại phiên bản ấy. Nếu sau đó provider thay đổi mapping nhưng vẫn ghi đè JAR `1.8.4-stubs.jar`, build consumer không còn tái tạo được.

Vì vậy:

- Release version phải bất biến trong repository.
- Nếu dùng SNAPSHOT trong phát triển, cần hiểu metadata snapshot và chính sách retention; không coi một `1.8.4-SNAPSHOT` mutable là bằng chứng phát hành.
- Pin stub version trong CI/release tests khi cần tính tái lập.
- Lưu source commit và checksum/digest của artifact đã được test.
- Publish provider application và stubs từ **cùng build/contract revision**.

## 4. Contract source nên được tổ chức thế nào?

Một module Spring Boot provider sử dụng Maven có thể tổ chức:

~~~text
order-service/
├── pom.xml
└── src/
    ├── main/java/com/acme/orders/
    │   ├── OrderServiceApplication.java
    │   └── api/OrderController.java
    └── test/
        ├── java/com/acme/orders/contract/
        │   ├── BaseContractTest.java
        │   └── OrderFixture.java
        └── resources/
            └── contracts/
                └── orders/
                    ├── get-paid-order.groovy
                    ├── get-missing-order.groovy
                    ├── create-order.groovy
                    └── bodies/
                        ├── order-request.json
                        └── order-response.json
~~~

Ở đây contract DSL nằm trong nguồn được quản lý theo version. Provider tests và mappings được **sinh trong build output**; consumer không cần đọc source tree khi đã có stubs JAR hợp lệ.

### 4.1. Hợp đồng tối thiểu cho GET order

~~~groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description 'Read a paid order'

    request {
        method GET()
        url '/v1/orders/ORD-42'
        headers {
            accept(applicationJson())
        }
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            orderId: 'ORD-42',
            status: 'PAID',
            totalCents: 125000
        )
    }
}
~~~

Một contract chứa:

- **Request matcher**: GET, path và các headers consumer cần gửi.
- **Response**: status 200, Content-Type và JSON payload.
- **Ví dụ dữ liệu**: một order giả hợp lệ, không lấy từ production.

Khi plugin chuyển đổi contract, provider test và WireMock mapping cần phản ánh cùng tương tác. Không viết một mapping trả 200 nhưng contract lại yêu cầu 404 rồi đóng gói cả hai như thể chúng cùng một contract.

## 5. Generated WireMock mapping trông như thế nào?

Một mapping minh họa cho contract GET ở trên:

~~~json
{
  "request": {
    "method": "GET",
    "urlPath": "/v1/orders/ORD-42",
    "headers": {
      "Accept": {
        "equalTo": "application/json"
      }
    }
  },
  "response": {
    "status": 200,
    "headers": {
      "Content-Type": "application/json"
    },
    "jsonBody": {
      "orderId": "ORD-42",
      "status": "PAID",
      "totalCents": 125000
    }
  }
}
~~~

Đây là **mapping WireMock diễn giải để học**, không phải byte-for-byte output bắt buộc của mọi SCC release. Converter có thể dùng `body` thay cho `jsonBody`, thêm `bodyPatterns`, `priority` hoặc WireMock metadata, và sắp xếp key khác nhau.

Các phần quan trọng:

| Mapping field | Ý nghĩa |
|---|---|
| `request.method` | HTTP method cần khớp |
| `request.url` / `urlPath` / `urlPattern` | Cách so khớp URL |
| `request.headers` | Điều kiện header nếu contract yêu cầu |
| `request.bodyPatterns` | Matching rules cho request body |
| `response.status` | HTTP status mà WireMock trả |
| `response.headers` | Headers của stub response |
| `response.body` hoặc `jsonBody` | Nội dung response inline |
| `response.bodyFileName` | Tham chiếu file response trong WireMock files root |
| `priority` | Ưu tiên nếu nhiều stub có thể khớp |

**WireMock sử dụng mapping để chọn response**, không cần có Java controller thật. Vì vậy một consumer test với Stub Runner pass không tự chứng minh `OrderController` production hoạt động.

## 6. Sinh mapping từ contract thay vì chỉnh tay

Spring Cloud Contract plugin thường cung cấp các bước hoặc goals tương ứng:

- **Convert contract**: đọc Groovy/YAML DSL, chuẩn hóa biểu diễn hợp đồng.
- **Generate provider tests**: tạo Java tests có assertions.
- **Generate stubs**: tạo WireMock mappings.
- **Package stubs artifact**: gắn output vào JAR classifier `stubs` theo lifecycle/plugin integration.

Tên goals, phase và cách gắn lifecycle phụ thuộc bản **Spring Cloud Contract Maven/Gradle plugin**. Đừng mặc định mọi version gắn goal giống nhau hoặc cần gọi từng goal thủ công.

Ví dụ các lệnh dùng để minh họa khi làm dự án thực tế:

~~~bash
./mvnw -B clean verify
./mvnw -B clean package
~~~

Lệnh `verify` có thể đã bao gồm `package` và các goals được plugin bind. Không cần chạy hai lệnh nối tiếp trong CI chỉ để package hai lần. Kiểm tra log của một lần build để biết contract được phát hiện, mapping được tạo và stubs JAR được attach chưa.

### 6.1. Đừng coi “BUILD SUCCESS” là đủ

Sau build, hãy xác nhận:

1. Plugin tìm thấy số lượng contract dự kiến.
2. Generated provider tests được tạo.
3. Generated tests được compile và **thực sự chạy**, không báo `Tests run: 0`.
4. WireMock mappings được sinh.
5. Stubs JAR tồn tại dưới classifier dự kiến.
6. Artifact chứa mapping và các resources cần thiết.
7. Không có contract bị bỏ qua do sai directory hoặc profile.

Nếu không có contract nhưng pipeline vẫn báo success, một JAR rỗng không có giá trị làm bằng chứng tương thích.

## 7. Cấu hình Spring Cloud Contract Maven plugin

Cấu hình provider minh họa:

~~~xml
<properties>
    <spring-cloud-contract.version>4.x.y</spring-cloud-contract.version>
</properties>

<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-starter-contract-verifier</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>

<build>
    <plugins>
        <plugin>
            <groupId>org.springframework.cloud</groupId>
            <artifactId>spring-cloud-contract-maven-plugin</artifactId>
            <version>${spring-cloud-contract.version}</version>
            <extensions>true</extensions>
            <configuration>
                <contractsDirectory>
                    ${project.basedir}/src/test/resources/contracts
                </contractsDirectory>
                <baseClassForTests>
                    com.acme.orders.contract.BaseContractTest
                </baseClassForTests>
                <testFramework>JUNIT5</testFramework>
                <testMode>MOCKMVC</testMode>
            </configuration>
        </plugin>
    </plugins>
</build>
~~~

`4.x.y` ở đây là placeholder về dòng version, **không phải version có thể dùng nguyên văn**. Chọn Spring Cloud Contract version theo release train phù hợp Spring Boot/Java của provider. BOM quản lý dependency không mặc nhiên pin version của Maven plugin; khai báo hoặc quản lý plugin version có chủ đích.

**`extensions=true`** cho phép tích hợp lifecycle tương ứng của plugin. Nếu dự án đồng thời khai báo explicit goals/executions, cần kiểm tra để tránh lặp convert/generate hoặc đóng gói nhầm output cũ.

### 7.1. Vì sao baseClassForTests liên quan stubs JAR?

Base class không phải thứ Stub Runner cần để phục vụ HTTP. Nó cần cho **provider verification**. Tuy nhiên hai bước dùng **cùng contract source**, nên nếu generated tests không được chạy đúng, stubs JAR có thể tồn tại mà chưa có bằng chứng provider trả đúng response.

Một base class Spring MVC có thể đăng ký `RestAssuredMockMvc` và chuẩn bị test data. Nó không được đóng gói thành client library cho consumer. Consumer chỉ cần stub artifact và code client của mình.

## 8. Cấu trúc bên trong stubs JAR

Trong mô hình Spring Cloud Contract stub artifact thông dụng, JAR chứa tài nguyên dưới đường dẫn metadata dựa trên **groupId/artifactId/version**:

~~~text
order-service-1.8.4-stubs.jar
└── META-INF/
    └── com.acme.platform/
        └── order-service/
            └── 1.8.4/
                ├── contracts/
                │   └── orders/
                │       ├── get-paid-order.groovy
                │       └── get-missing-order.groovy
                └── mappings/
                    └── orders/
                        ├── get-paid-order.json
                        └── get-missing-order.json
~~~

Đây là **sơ đồ minh họa cấu trúc convention**, không cam kết tên file/thư mục con giống hệt trong mọi release. Một số build còn chứa body files hoặc resource phụ trợ; mapping có thể được phân thư mục khác theo converter.

Các ý quan trọng:

- `contracts/` lưu các hợp đồng gốc hoặc tài nguyên liên quan theo packaging của plugin.
- `mappings/` lưu cấu hình WireMock được sinh.
- Path trong `META-INF` chứa thông tin nhóm/module/version giúp Stub Runner định vị artifact.
- JAR không phải executable Spring Boot application; nó là **resource artifact**.
- Không thể giả định một `order-service-1.8.4-stubs.jar` bất kỳ có đúng layout chỉ vì tên có classifier.

### 8.1. WireMock standalone layout và SCC JAR layout khác nhau

Một WireMock standalone project thường sử dụng:

~~~text
wiremock/
├── mappings/
│   └── get-paid-order.json
└── __files/
    └── order-response.json
~~~

Trong khi stubs JAR do SCC tạo có convention metadata riêng dưới `META-INF/...`. **Đừng lấy nguyên file JAR rồi chạy WireMock standalone bằng giả định root mappings/__files mặc định**. Stub Runner có cơ chế tìm và nạp mappings theo artifact layout; nếu muốn chạy WireMock standalone, cần chuẩn bị đường dẫn files root phù hợp.

### 8.2. Body files và bodyFileName

Một WireMock mapping có thể khai báo:

~~~json
{
  "request": {
    "method": "GET",
    "urlPath": "/v1/orders/ORD-42"
  },
  "response": {
    "status": 200,
    "headers": {
      "Content-Type": "application/json"
    },
    "bodyFileName": "orders/paid-order.json"
  }
}
~~~

Khi dùng `bodyFileName`, WireMock cần đọc được file đúng tại files root mà server được cấu hình. Trong artifact SCC, hãy kiểm tra cách plugin version đóng gói tài nguyên và cách Stub Runner resolve file ấy. Đừng chỉ kiểm tra mapping JSON có mặt rồi bỏ qua file response được tham chiếu.

Nếu converter sinh response body inline, có thể **không có** `bodyFileName` hoặc `__files`. Cấu trúc archive thực tế phải được kiểm tra theo output plugin.

## 9. Kiểm tra archive trước khi publish

Một bước phát hành hợp lý là kiểm tra stubs JAR đúng classifier và có mappings. Câu lệnh ví dụ cho người triển khai thực tế:

~~~bash
jar tf target/order-service-1.8.4-stubs.jar
~~~

Khi đọc danh sách entry, tìm:

~~~text
META-INF/com.acme.platform/order-service/1.8.4/
META-INF/com.acme.platform/order-service/1.8.4/contracts/
META-INF/com.acme.platform/order-service/1.8.4/mappings/
~~~

Chỉ dùng path trên để hình dung; **tên entry thực tế được quyết định bởi artifact/build**. Trong một kiểm tra phát hành, nên xác nhận:

- Không phải JAR rỗng.
- Có mapping cho các interaction quan trọng.
- Có các file body được mapping tham chiếu, nếu dùng file response ngoài.
- Mapping có request method/path/status expected.
- Không có dữ liệu production, token hoặc thông tin bí mật.
- Version trong metadata/filename phù hợp Maven coordinates.
- Archive được tạo từ commit/build mà provider tests vừa kiểm tra.

### 9.1. Kiểm tra mapping bằng nội dung, không chỉ tên file

Một file `get-paid-order.json` có thể tồn tại nhưng vẫn sai URL/status. Kiểm tra phần request/response của mapping quan trọng và đối chiếu contract source.

Nếu mapping yêu cầu `GET /v1/orders/ORD-42` nhưng consumer client gửi `GET /orders/ORD-42`, Stub Runner có thể trả unmatched request 404. Lỗi đó không được giải quyết bằng việc đổi port hoặc publish lại một JAR y hệt.

### 9.2. Đừng kiểm tra thủ công mọi archive trong release lớn

Khi pipeline đã ổn định, có thể tạo **automated artifact assertions**: đếm mappings, kiểm tra JSON hợp lệ, kiểm tra references/body files và thử chạy Stub Runner trong một consumer smoke test. Trong bài học này các câu lệnh chỉ là ví dụ; không cần chạy build để viết tài liệu.

## 10. Tệp mẫu JSON/XML/binary đi cùng mapping

Một contract có thể tham chiếu body file:

~~~groovy
Contract.make {
    request {
        method 'POST'
        url '/v1/orders'
        headers {
            contentType(applicationJson())
        }
        bodyFromFile('create-order-request.json')
    }

    response {
        status CREATED()
        headers {
            contentType(applicationJson())
        }
        bodyFromFile('create-order-response.json')
    }
}
~~~

Cần hiểu ba loại tài nguyên:

1. **Contract DSL** tham chiếu tệp mẫu trong contract source.
2. **Converter** đọc file để sinh generated tests và WireMock mappings.
3. **Stub artifact** cần chứa những resource mà mapping đã sinh thực sự phụ thuộc.

Không nhất thiết mọi file mẫu gốc đều được Stub Runner đọc trực tiếp ở runtime: converter có thể đưa response body inline vào mapping. Nhưng nếu mapping sử dụng `bodyFileName`, file phải có mặt trong layout mà Stub Runner/WireMock có thể tìm được.

### 10.1. Binary response

Ví dụ contract trả PDF:

~~~groovy
Contract.make {
    request {
        method GET()
        url '/v1/invoices/INV-42/document'
    }
    response {
        status OK()
        headers {
            contentType('application/pdf')
        }
        bodyFromFileAsBytes('invoice-test.pdf')
    }
}
~~~

Đây là payload byte, không phải JSON. Khi đóng gói stub:

- Giữ nguyên binary content/byte encoding.
- Kiểm tra Content-Type.
- Không sửa PDF bằng text editor làm thay đổi bytes.
- Nếu stub mapping tham chiếu file byte, package phải có file tại files root đúng.
- Dùng tài liệu tổng hợp, không sao chép hóa đơn thật của khách hàng.

Nếu PDF chứa timestamp/metadata động, không nhất thiết nên exact-match toàn bộ bytes ở mọi contract; định nghĩa rõ consumer cần bảo vệ file signature, loại tài liệu hay nội dung nào.

## 11. Contract DSL và matching rules ảnh hưởng WireMock ra sao?

Trong một contract, request body có thể chứa ID động hoặc trường số. Nếu chỉ copy payload cố định thành exact request matcher, stub có thể từ chối request hợp lệ từ client.

Ví dụ request JSON:

~~~json
{
  "customerId": "CUS-TEST-91",
  "quantity": 2
}
~~~

Một matching policy có thể yêu cầu:

- `customerId` là chuỗi theo pattern phù hợp.
- `quantity` là JSON number/integer, không phải `"2"`.
- Method và path phải đúng.
- Header `Content-Type` phải tương thích.
- Những field consumer thực sự gửi được match ở đúng JSON path.

Trong SCC Groovy DSL, matching rules có thể dùng `bodyMatchers` với `jsonPath` theo version hỗ trợ:

~~~groovy
request {
    method 'POST'
    url '/v1/orders'
    headers {
        contentType(applicationJson())
    }
    body(
        customerId: 'CUS-TEST-91',
        quantity: 2
    )
    bodyMatchers {
        jsonPath('$.customerId', byRegex('CUS-[A-Z0-9-]+'))
        jsonPath('$.quantity', byType())
    }
}
~~~

Đây là **ví dụ DSL minh họa**, cần đối chiếu Spring Cloud Contract release mà dự án đang dùng. Converter chuyển matching rules phù hợp sang điều kiện WireMock; generated provider tests cũng áp dụng assertions theo hướng consumer/producer đúng như DSL quy định.

### 11.1. Exact matching và flexible matching

| Phần request/response | Cách match thường phù hợp | Vì sao |
|---|---|---|
| Method GET/POST | Exact | Client cần gửi method đúng |
| Đường dẫn tài nguyên | Exact hoặc path regex có kiểm soát | ID có thể động |
| Error code `ORDER_NOT_FOUND` | Exact | Consumer rẽ nhánh nghiệp vụ |
| Timestamp | Format/type | Giá trị mỗi request thay đổi |
| Quantity | Number/integer | Client dựa vào kiểu số |
| Authorization token | Presence/format test value | Không dùng production token |
| Correlation ID | Regex/type | Không khóa ID mẫu |
| Headers hạ tầng không dùng | Không ràng buộc | Tránh test dễ vỡ |

Nếu matcher quá lỏng, Stub Runner có thể chấp nhận request sai và trả response “đẹp” dù consumer client đang lỗi. Nếu quá chặt, client gửi ID hợp lệ khác ví dụ cũng bị WireMock trả 404. Matcher cần phản ánh **nhu cầu tích hợp thực tế**, không đơn giản làm test xanh.

## 12. WireMock không tự thực hiện mọi logic của provider

Stub mapping chủ yếu mô phỏng **một tập request/response được định nghĩa**. Nó không tự thay thế:

- Business validation phức tạp ngoài contract.
- Database transaction/migration.
- Authentication hoặc authorization thực của provider.
- Distributed cache, retry và circuit breaker.
- Kafka/RabbitMQ delivery semantics.
- Stateful workflow đa bước nếu không được thiết kế riêng.
- Performance, availability hoặc bảo mật production.

Vì vậy:

- Stub Runner test tốt cho HTTP client, serialization/deserialization và error handling.
- Provider generated tests cần chạy implementation thật theo boundary đã chọn.
- Integration/end-to-end tests vẫn cần thiết cho những behavior vượt ra ngoài hợp đồng.
- Nếu mapping cần stateful behavior, phải có workflow/stub extension rõ; không nghĩ một static JSON mapping tự quản lý trạng thái đơn hàng.

## 13. Chuẩn bị provider states và fixture trước khi phát hành

Contract GET /v1/orders/ORD-42 giả định order ở trạng thái PAID. Stub trả response PAID từ mapping, nhưng provider test cần **dữ liệu thật trong test database** để endpoint trả được PAID.

Ví dụ một fixture:

~~~java
@BeforeEach
void setupPaidOrder() {
    testOrderRepository.deleteById("ORD-42");
    testOrderRepository.save(
        new OrderEntity("ORD-42", "PAID", 125000L)
    );
}
~~~

Đây chỉ là ví dụ; thao tác delete/insert chỉ được dùng trong **database cô lập của test**, không gọi production. Cần đảm bảo fixture được commit và request thread đọc được nếu provider test chạy HTTP server thật.

Cần lưu ý:

- **Stub mapping không cần chạy state handler** để trả response tĩnh.
- **Provider test cần fixture** để implementation phát đúng response.
- Pact `@State` provider callbacks không tự áp dụng cho Spring Cloud Contract generated tests.
- Không lấy dữ liệu từ môi trường staging dùng chung để làm điều kiện test.
- Nếu một contract chỉ pass với mock repository nhưng production mapper trả dữ liệu khác, xem lại test boundary.

Một stubs JAR chỉ đáng tin khi contract source, generated provider test và fixture phù hợp với nhau.

## 14. Publish stubs JAR vào Maven repository

Một artifact sau build cần được đưa tới Maven repository mà consumer CI truy cập. Thông thường:

- `mvn install` đặt artifact vào Maven local repository của môi trường build.
- `mvn deploy` phát hành attached artifacts cùng primary artifact theo cấu hình Maven deploy/repository.
- CI release pipeline có thể dùng repository manager nội bộ như Nexus hoặc Artifactory.
- Consumer có thể dùng repository root đã được Stub Runner cấu hình để resolve artifact.

Lệnh tham khảo:

~~~bash
./mvnw -B clean verify
./mvnw -B deploy
~~~

Đây là các lệnh dạy cách dùng, **không cần chạy cả hai liên tiếp** nếu pipeline đã có lifecycle phù hợp; thực tế nên tổ chức build/test/package/publish một lần nhất quán. Đảm bảo plugin đã attach stubs artifact **trước khi deploy**.

### 14.1. Source commit → artifact → repository

Một publication record nên có:

~~~text
provider:        order-service
groupId:         com.acme.platform
artifactId:      order-service
version:         1.8.4
classifier:      stubs
contractSource:  git-commit-abc123...
providerBuild:   ci-build-1842
stubChecksum:    sha256:<recorded-digest>
verification:    generated-provider-tests=PASS
repository:      internal Maven repository
~~~

Không nhầm Pact Broker participant version với Maven coordinates. SCC stubs artifact được publish qua Maven repository; Pact Broker sử dụng dữ liệu Pact và verification results trong một workflow khác.

### 14.2. Không dùng credentials production trong POM

Maven repository credentials nên ở `settings.xml`/CI secrets phù hợp, không commit password vào `pom.xml`. Consumer cần quyền đọc artifact; provider release job cần quyền ghi với phạm vi tối thiểu.

Nếu artifact chứa request authorization headers, sử dụng **token giả hoặc matcher**, không đưa token production vào contract hay mapping. Stubs JAR được phân phối cho nhiều nhóm nên phải được coi là artifact có thể được người khác inspect.

## 15. Stub Runner lấy stubs JAR từ đâu?

Spring Cloud Contract Stub Runner hỗ trợ các cách tìm stub tùy phiên bản và cấu hình. Những mode phổ biến là:

| Mode | Ý nghĩa | Tình huống |
|---|---|---|
| `CLASSPATH` | Lấy stub có sẵn trên classpath test | Consumer test có dependency stubs JAR trực tiếp |
| `LOCAL` | Resolve từ Maven local repository | Developer đã install artifact local |
| `REMOTE` | Resolve qua configured remote Maven repository | CI dùng artifact đã publish |

Tên `StubsMode`/properties chính xác cần kiểm tra trong version Stub Runner. Không suy rằng `REMOTE` tự biết URL hoặc credentials của Maven repository; phải cấu hình repository root và security tương ứng.

### 15.1. Tọa độ Stub Runner ID

Một ID minh họa:

~~~text
com.acme.platform:order-service:1.8.4:stubs:8091
~~~

Thông thường chuỗi này biểu diễn:

~~~text
groupId:artifactId:version:classifier:port
~~~

Các thành phần cuối có thể được bỏ qua hoặc dùng port động theo cú pháp release hỗ trợ. Cần đối chiếu docs của **Stub Runner version thực tế**.

**Version 1.8.4 xác định stub artifact**, trong khi `8091` là port WireMock chạy trong test; không đưa port vào Maven artifact coordinates.

## 16. Consumer test với Stub Runner ở chế độ REMOTE

Một consumer `checkout-service` muốn tải stub từ internal Maven repository:

~~~xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-contract-stub-runner</artifactId>
    <scope>test</scope>
</dependency>
~~~

Ví dụ Spring Boot/JUnit 5:

~~~java
@SpringBootTest(
    properties = {
        "orders.base-url=http://localhost:8091"
    }
)
@AutoConfigureStubRunner(
    ids = "com.acme.platform:order-service:1.8.4:stubs:8091",
    stubsMode = StubRunnerProperties.StubsMode.REMOTE
)
class CheckoutOrderClientTest {

    @Autowired
    private OrderClient orderClient;

    @Test
    void readsPaidOrderFromStub() {
        OrderView order = orderClient.getOrder("ORD-42");
        assertThat(order.status()).isEqualTo("PAID");
        assertThat(order.totalCents()).isEqualTo(125000L);
    }
}
~~~

Đoạn trên giả định `OrderClient#getOrder` trả `OrderView` đồng bộ và client dùng property `orders.base-url`. Nếu dự án dùng WebClient reactive, test cần `StepVerifier` hoặc cơ chế chờ phù hợp. Annotation imports và syntax có thể khác theo release.

**Bắt buộc cho REMOTE:** cấu hình repository root và credentials bằng properties/CI secrets của Stub Runner theo phiên bản; ví dụ không hard-code endpoint nội bộ hay token. Fixed port 8091 giúp ví dụ dễ đọc nhưng **không phù hợp khi nhiều test suites chạy song song trong cùng runner**; ưu tiên dynamic port và inject resolved URL khi production/test code cho phép.

### 16.1. Consumer test phải dùng client thật

Stub Runner khởi động WireMock, nhưng không tự gọi ứng dụng. Consumer test nên gọi `OrderClient` production, kiểm tra:

- Method/path/header mà client thực sự gửi.
- Jackson/ObjectMapper hoặc codec deserialize JSON.
- Business behavior khi nhận response PAID.
- Mapping exception/status cho 404/409/422.
- Retry/timeout behavior nếu có test riêng.

Nếu test tạo một HTTP request thủ công không đi qua client của ứng dụng, nó có thể bỏ qua filter, serialization hoặc error mapping thực tế.

## 17. CLASSPATH và LOCAL cho developer/test ngắn

### 17.1. CLASSPATH

Khi stubs JAR đã nằm trên test classpath, có thể dùng mode CLASSPATH:

~~~java
@AutoConfigureStubRunner(
    ids = "com.acme.platform:order-service:1.8.4:stubs:8091",
    stubsMode = StubRunnerProperties.StubsMode.CLASSPATH
)
~~~

Để jar có mặt trên classpath, consumer build cần dependency test thích hợp với classifier `stubs` và type `jar` (hoặc cơ chế equivalent). Ví dụ Maven:

~~~xml
<dependency>
    <groupId>com.acme.platform</groupId>
    <artifactId>order-service</artifactId>
    <version>1.8.4</version>
    <classifier>stubs</classifier>
    <type>jar</type>
    <scope>test</scope>
</dependency>
~~~

Cách resolver nhận diện metadata trong classpath phụ thuộc version Stub Runner. Khi lỗi không tìm thấy stub, kiểm tra JAR thực sự có mặt và layout `META-INF/.../mappings` phù hợp; không chỉ nhìn POM đã khai báo dependency.

### 17.2. LOCAL

Với mode LOCAL, consumer có thể dùng stubs artifact đã `mvn install` vào repository local:

~~~java
@AutoConfigureStubRunner(
    ids = "com.acme.platform:order-service:1.8.4:stubs:8091",
    stubsMode = StubRunnerProperties.StubsMode.LOCAL
)
~~~

Một bản install local hữu ích cho developer đang phát triển provider/consumer song song. Nhưng CI phải tránh vô tình dùng JAR cũ trong cache local, nhất là khi version mutable.

### 17.3. So sánh

| Tiêu chí | CLASSPATH | LOCAL | REMOTE |
|---|---|---|---|
| Cần Maven dependency stubs trong classpath | Có | Không nhất thiết | Không nhất thiết |
| Nguồn thường dùng | Test dependencies | Local Maven repository | Repository manager |
| Dễ tái hiện CI | Tốt nếu pin dependency | Phụ thuộc cache/install | Tốt nếu artifact bất biến và repo ổn |
| Credential remote repo | Không khi artifact đã resolve | Thường không | Có thể cần |
| Rủi ro chính | Dependency/classifier/layout sai | JAR local stale | Auth/network/repository metadata |

Đừng nhầm **classpath mode** với “đọc contracts source directory”. Stub Runner cần mapping/resources trong artifact hoặc layout được hỗ trợ, không tự generate provider tests từ Groovy DSL mỗi lần consumer chạy.

## 18. Dynamic port và tránh xung đột CI

Ví dụ sử dụng port cố định 8091 để giải thích API. Trong CI có nhiều suite song song, hai Stub Runner instances có thể cùng bind port đó và fail.

Một số phiên bản hỗ trợ chọn cổng động thông qua ID/configuration và lấy URL bằng API tìm stub, ví dụ ý tưởng:

~~~java
@Autowired
StubFinder stubFinder;

// Truy vấn URL/port của stub "order-service"
// rồi inject vào client test.
~~~

Phải xác nhận tên method/annotation và format ID theo release. Có thể cấu hình consumer client bằng dynamic property thay vì hard-code `http://localhost:8091`.

Hãy phân biệt ba version/identity:

- **Stub artifact version:** `1.8.4` trong Maven coordinates.
- **WireMock listening port:** `8091` hoặc cổng động.
- **Consumer application version:** commit/build của checkout-service đang chạy test.

Ba thông tin này phục vụ ba mục đích khác nhau. Cổng WireMock không nằm trong artifact được publish, và thay port không tạo ra stub version mới.

## 19. Nhiều provider và nhiều stubs JAR

Một consumer có thể gọi `order-service`, `inventory-service` và `payment-service`. Consumer test có thể cần nhiều stub artifacts:

~~~text
com.acme.platform:order-service:1.8.4:stubs
com.acme.platform:inventory-service:2.1.0:stubs
com.acme.platform:payment-service:3.0.2:stubs
~~~

Đừng chọn ngẫu nhiên `latest` cho tất cả rồi gọi đó là một môi trường ổn định. Hãy chọn version có chủ đích, ghi vào dependency lock/provenance và kiểm tra service nào là dependency bắt buộc của từng test.

Khi hai stub mappings cùng có URL tương tự trên cùng một WireMock instance, cần biết cách Stub Runner phân tách artifacts/ports và xử lý mapping priorities. Có thể cấp một server cho mỗi provider hoặc một cấu hình nhiều mappings theo API của tool, tránh tạo kết quả khớp nhầm.

### 19.1. Stub ID không phải tên HTTP host production

Một consumer client có thể gọi URL production dạng `https://orders.example.com`, nhưng Stub Runner chạy localhost với cổng test. Test cần **inject base URL**, không sửa code client production để hard-code localhost. Điều này giúp business client logic vẫn là code thực, còn endpoint là dependency của môi trường.

## 20. Khi contract thay đổi: giữ stubs và provider đồng bộ

Giả sử contract `get-paid-order.groovy` được mở rộng bằng field `currency`:

**Trước:**

~~~json
{
  "orderId": "ORD-42",
  "status": "PAID"
}
~~~

**Sau:**

~~~json
{
  "orderId": "ORD-42",
  "status": "PAID",
  "currency": "VND"
}
~~~

Một quy trình đúng:

1. Sửa contract source.
2. Cập nhật provider implementation/fixture nếu cần.
3. Generate lại provider tests và WireMock mappings.
4. Chạy generated provider tests; kiểm tra status/header/body.
5. Đóng gói stubs JAR từ mapping vừa sinh.
6. Phát hành một artifact version mới, không ghi đè release version cũ.
7. Consumer nâng dependency hoặc stub selection có chủ đích.
8. Consumer chạy client tests với stub version mới.
9. CI lưu provenance của provider và consumer versions.

**Sửa response.json/mapping trực tiếp trong stubs JAR mà không sửa contract source là mất đồng bộ nguồn sự thật.** Consumer có thể test dữ liệu mà provider tests chưa từng kiểm tra.

### 20.1. Breaking change và thứ tự triển khai

Nếu provider xóa field `status` mà consumer đang dùng, stub version mới có thể làm consumer test fail. Đó là tín hiệu cần đánh giá thay đổi hợp đồng, không phải lỗi cần che bằng cách sửa client test trả giả một field khác.

Có thể dùng expand-and-contract:

- Provider hỗ trợ dạng cũ và mới trong giai đoạn chuyển tiếp.
- Consumer test với stub thể hiện interface mới.
- Provider verification cho contract mới pass.
- Consumer triển khai sau khi provider hỗ trợ.
- Bỏ behavior cũ khi không còn consumer cần nó.

Spring Cloud Contract stubs JAR hỗ trợ **versioned test artifacts**; nó không tự tính Pact Broker Matrix hoặc tự đưa ra kết quả `can-i-deploy` cho các participant Pact.

## 21. Pact Broker khác stubs JAR workflow ra sao?

Pact và Spring Cloud Contract cùng thuộc hệ contract testing nhưng sử dụng cách quản lý artifact khác nhau.

| Khía cạnh | Spring Cloud Contract + Stub Runner | Pact JVM + Pact Broker |
|---|---|---|
| Nguồn hợp đồng | Groovy/YAML DSL hoặc contract dependency | Consumer test tạo Pact artifact |
| Provider test | Generated tests do SCC plugin sinh | Pact provider verifier đọc Pact |
| Test double consumer | Stub Runner tải WireMock mappings | Pact mock server từ consumer interaction |
| Artifact được publish | Stubs JAR có Maven classifier `stubs` | Pact JSON và verification result trong Broker |
| Versioning | Maven artifact version + contract source revision | Participant version, branch, pact content version |
| Nơi lưu | Maven repository | Pact Broker |
| Deploy compatibility gate | Cần governance/CI phù hợp | Pact Broker `can-i-deploy` dựa Matrix |

Không publish một stubs JAR lên Pact Broker rồi kỳ vọng Broker hiểu WireMock mappings. Không dùng Pact `@State` annotation như thể Spring Cloud Contract generated test tự gọi state handlers của Pact. Nếu tổ chức dùng cả hai công cụ, mỗi flow phải giữ **version, report và governance riêng**.

## 22. Thiết kế CI/CD từ contract đến publish

Một provider pipeline có thể được mô tả như sau:

~~~mermaid
flowchart TD
  A["Checkout provider commit"] --> B["Resolve pinned JDK/Maven/SCC"]
  B --> C["Convert contracts"]
  C --> D["Generate provider tests"]
  C --> E["Generate WireMock mappings"]
  D --> F["Run provider tests"]
  E --> G["Package stubs JAR"]
  F --> H{"Provider verification pass?"}
  G --> I["Inspect artifact contents + provenance"]
  H -->|"Không"| J["Fail job + store reports"]
  H -->|"Có"| I
  I --> K["Publish immutable provider + stubs artifacts"]
  K --> L["Consumer resolves stubs version"]
  L --> M["Stub Runner + real client test"]
~~~

Trong thực tế có thể thêm unit tests, security, integration tests, image build và deploy gates. Điều quan trọng là **không publish mapping artifact chưa qua provider contract verification nếu chính sách release yêu cầu verification**.

### 22.1. Các gate nên có

- Source commit được ghi nhận.
- SCC/plugin/JDK/build tool versions được pin.
- Contract directory đúng và có số contract mong đợi.
- Generated tests và mappings được tạo từ cùng commit.
- Test count không bằng 0 khi module phải có contract.
- Provider tests pass trên implementation đúng.
- Stubs JAR classifier có mappings và body resources hợp lệ.
- Maven coordinates/version bất biến.
- Consumer test dùng artifact phiên bản được chỉ định.
- Pipeline lưu test reports/mismatch và checksum nếu fail.
- Secrets không xuất hiện trong JAR, logs hoặc POM.

### 22.2. Lưu report để debug

Khi consumer test trả 404 từ WireMock, cần biết:

~~~text
consumer-build: checkout-ci-2251
consumer-version: <consumer-commit>
provider-artifact: com.acme.platform:order-service:1.8.4:stubs
stub-artifact-checksum: sha256:<digest>
stub-mode: REMOTE
wiremock-port: <resolved-port>
request: GET /v1/orders/ORD-42
expected-mapping: orders/get-paid-order.json
result: UNMATCHED_REQUEST
~~~

Từ đó có thể xác định client gửi sai URL/method/header, mapping không có trong JAR, hoặc Stub Runner đã tải nhầm version. Một dòng “connection refused” không đủ để kết luận contract sai.

## 23. Các lỗi thường gặp khi đóng gói

| Triệu chứng | Nguyên nhân có thể | Điều cần kiểm tra |
|---|---|---|
| Không có `-stubs.jar` sau build | Plugin không chạy, goal chưa bind hoặc classifier chưa attach | Maven plugin config và build log |
| Có JAR nhưng không có mapping | Contract directory rỗng/sai, convert/generate bị skip | Contract discovery và archive entries |
| File mapping đúng nhưng WireMock trả 404 | Client method/path/header/body không khớp | Request journal và mapping conditions |
| Local test pass nhưng CI fail | Dùng stub local stale hoặc dependency version khác | Cache, classifier, checksum |
| Stub Runner không resolve artifact | Group/artifact/version/classifier sai | Maven coordinates và repository root |
| REMOTE trả 401/403 | Maven repository auth hoặc quyền thiếu | CI secret, Maven settings và repository policy |
| CLASSPATH không thấy stub | JAR không nằm trên test classpath hoặc layout sai | Test dependencies và META-INF entries |
| Response body file missing | `bodyFileName` tham chiếu tài nguyên không được package | Archive layout và WireMock files root |
| Mapping JSON invalid | File chỉnh thủ công hoặc converter/output lỗi | JSON syntax và source contract |
| Consumer nhận body cũ | Stub version cũ hoặc release artifact bị ghi đè | Version pin, Maven metadata, digest |
| Request POST khớp sai stub | body matcher quá rộng, priority trùng | WireMock request patterns/priority |
| Consumer port conflict | Fixed port đang được suite khác dùng | Dynamic port và isolation |
| JSON field kiểu sai | Fixture/mapping hoặc provider serializer sai | JSON token type và matcher |
| Provider verification fail nhưng stub test pass | Stub mô phỏng hợp đồng nhưng implementation không đáp ứng | Generated provider test report |
| CI thành công với zero tests | Plugin/test runner không chạy đúng | Surefire/Gradle test count |
| Stubs artifact chứa secret | Fixture dùng token/dữ liệu thật | Synthetic data, redaction và review |
| Một mapping hoạt động riêng, nhiều mapping không | Priority/overlap hoặc request matcher mơ hồ | Matching rules và WireMock journal |

### 23.1. Phân loại lỗi theo giai đoạn

1. **Contract discovery**: plugin không tìm được Groovy/YAML.
2. **Conversion**: contract hoặc body file không hợp lệ.
3. **Generation**: generated tests/mappings không sinh được.
4. **Provider verification**: implementation không khớp contract.
5. **Packaging**: JAR sai layout, thiếu mapping hoặc file.
6. **Publication**: classifier/version/repository không đúng.
7. **Resolution**: Stub Runner không tải đúng artifact.
8. **Startup**: WireMock port hoặc environment lỗi.
9. **Matching**: request consumer không khớp mapping.
10. **Consumer behavior**: client không xử lý response như mong đợi.

Không nên đổi JSON matcher để “chữa” một lỗi repository credential, hoặc đổi Maven version để “chữa” client đang gửi sai path. Xác định đúng lớp sẽ tiết kiệm đáng kể thời gian điều tra.

## 24. Những sai lầm thiết kế cần tránh

### 24.1. Publish stub từ contract chưa qua provider test

Nếu consumer tải được JAR và test pass nhưng provider không đáp ứng hợp đồng, stub trở thành **lời hứa chưa được kiểm chứng**. Dùng provider generated tests như release gate phù hợp; lưu report và source version.

### 24.2. Dùng classifier sai

Một dependency `com.acme.platform:order-service:1.8.4` thường tải **application JAR**, không phải stubs JAR. Nếu muốn lấy stub, phải khai báo classifier `stubs` hoặc dùng Stub Runner ID đúng format.

### 24.3. Coi WireMock server là provider thật

Stub Runner chạy WireMock, không chạy Spring Boot provider application. Nó không kiểm tra JPA mappings, database migration, security config, production controller implementation hoặc message broker thật.

### 24.4. Để một JAR lớn chứa mọi giao tiếp nội bộ

Nên đóng gói stub theo provider/module/version rõ ràng. Một JAR tổng hợp tất cả provider có thể khó quản lý version riêng, làm consumer phụ thuộc vào API không dùng và khó rollback.

### 24.5. Dùng bản `+` hoặc `latest` trong CI release

Dynamic version selectors có thể tiện phát triển nhưng làm test không tái lập. Pin stub artifact version khi kiểm tra một consumer release. Nếu muốn kiểm thử sớm với bản mới, thực hiện job riêng có report/provenance minh bạch.

### 24.6. Chia sẻ mutable WireMock state giữa suites

Nếu nhiều test reset mappings hoặc đổi scenario state trên cùng server, test có thể phụ thuộc thứ tự. Mỗi suite nên có WireMock instance/namespace độc lập hoặc reset có kiểm soát. Static default port làm tăng race khi CI song song.

### 24.7. Dùng dữ liệu production trong fixture

Stub JAR có thể được nhiều nhóm tải và lưu trong cache/artifact. Không để token, PII, payment reference thật hoặc response chứa dữ liệu khách hàng. Dùng synthetic IDs và matcher phù hợp.

## 25. Bài tập thực hành: order-service và checkout-service

### Bài tập A — Tạo stubs JAR

Cho provider Spring Boot `order-service` với endpoint GET /v1/orders/{id} và POST /v1/orders.

Yêu cầu:

1. Tạo Groovy/YAML contract cho GET paid order.
2. Tạo contract riêng cho GET missing order với response 404.
3. Cấu hình SCC Maven plugin và verifier test dependency.
4. Viết `BaseContractTest` chuẩn bị fixture test database.
5. Sinh generated provider tests và chạy chúng trên provider.
6. Sinh WireMock mappings và đóng gói classifier `stubs`.
7. Kiểm tra archive có ít nhất hai mapping tương ứng.
8. Xác định source commit, artifact version và checksum.
9. Publish vào repository nội bộ theo đúng release policy.

**Kết quả cần kiểm tra:** stubs JAR không được rỗng; 200 và 404 có request matchers, status/headers/body đúng kỳ vọng; provider tests pass.

### Bài tập B — Dùng Stub Runner trong consumer

Cho `checkout-service` có OrderClient dùng WebClient/RestClient.

Yêu cầu:

1. Thêm Stub Runner test dependency.
2. Cấu hình stubs mode phù hợp.
3. Pin `com.acme.platform:order-service:1.8.4:stubs`.
4. Khởi động stub server qua Stub Runner.
5. Inject base URL vào **OrderClient production**.
6. Test happy path: response PAID được deserialize đúng.
7. Test error path: 404 được map thành lỗi ứng dụng phù hợp.
8. Chạy consumer tests với artifact đúng version, không gọi provider staging.

**Kết quả cần kiểm tra:** client thật gửi request được WireMock match và xử lý cả response thành công lẫn lỗi.

### Bài tập C — Khắc phục lỗi stub 404

Stub Runner khởi động thành công, nhưng consumer nhận 404:

~~~text
Expected mapping:
  GET /v1/orders/ORD-42
  Accept: application/json

Actual consumer request:
  GET /orders/ORD-42
  Accept: application/json
~~~

Phân tích:

- Artifact có được tải và mapping có tồn tại không?
- Request path của consumer có thiếu prefix `/v1` không?
- Có cần sửa client base path hoặc contract để phản ánh API thật không?
- Có nên thêm matcher cho mọi path để test xanh không?

**Hướng xử lý:** nếu public API đúng là `/v1/orders/...`, sửa client/config tạo request sai. Đừng nới mapping thành match mọi URL; điều đó che breaking change.

## 26. Checklist trước khi merge hoặc phát hành stubs JAR

### Contract và generation

- [ ] Contract Groovy/YAML nằm trong source được version hóa.
- [ ] Contract directory được plugin phát hiện.
- [ ] Request/response/status/headers mô tả đúng nhu cầu consumer.
- [ ] JSON type, null, array/object và error code được xử lý có chủ đích.
- [ ] Dữ liệu ví dụ là synthetic, không chứa secret/PII.
- [ ] Matching rules không quá chặt hoặc quá lỏng.
- [ ] Generated provider tests được compile và thực sự chạy.
- [ ] Provider verification pass trước release theo policy.

### Packaging và artifact

- [ ] WireMock mappings được sinh từ cùng contract revision.
- [ ] Stubs JAR dùng đúng groupId/artifactId/version/classifier `stubs`.
- [ ] Archive có META-INF mappings và contracts theo layout của SCC version.
- [ ] Mọi response `bodyFileName` đều có file kèm theo nếu cần.
- [ ] Không nhầm provider application JAR với stubs JAR.
- [ ] Artifact version bất biến và có checksum/provenance.
- [ ] Publish đúng repository; secrets được bảo vệ.

### Consumer và CI

- [ ] Stub Runner mode CLASSPATH/LOCAL/REMOTE phù hợp.
- [ ] Consumer pin đúng stub artifact version.
- [ ] Consumer test gọi WebClient/RestClient/Feign code thật.
- [ ] Base URL trỏ tới stub server, không staging/production.
- [ ] Tránh fixed port conflict khi test chạy song song.
- [ ] Có test success và error/status/header paths quan trọng.
- [ ] Consumer không dựa vào mutable cache/JAR local stale.
- [ ] CI lưu test report, artifact identity và mapping mismatch khi fail.
- [ ] Không coi stub test pass là thay thế provider verification hoặc deploy gate.
- [ ] Có quy trình nâng stub version khi provider contract thay đổi.

## 27. Tài liệu chính thức cần đối chiếu theo phiên bản

- [Spring Cloud Contract — Stub Runner](https://docs.spring.io/spring-cloud-contract/reference/project-features-stubrunner.html)
- [Spring Cloud Contract — Producer side](https://docs.spring.io/spring-cloud-contract/reference/producer.html)
- [Spring Cloud Contract — Maven plugin](https://docs.spring.io/spring-cloud-contract/reference/project-features-maven.html)
- [Spring Cloud Contract — Contract DSL](https://docs.spring.io/spring-cloud-contract/reference/project-features-contract.html)
- [WireMock — Stubbing](https://wiremock.org/docs/stubbing/)
- [WireMock — Response templating and body files](https://wiremock.org/docs/response-templating/)
- [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Pact Broker — Can I deploy?](https://docs.pact.io/pact_broker/can_i_deploy)

Các ví dụ và convention cần đối chiếu với **Spring Boot, Spring Cloud Contract, WireMock, JUnit, Maven/Gradle và Stub Runner versions đang pin**. Đặc biệt: tên goal, cấu trúc archive, matcher DSL, property repository root và Stub Runner ID có thể khác giữa các dòng release.

---

**Kết luận:** Đóng gói contract và WireMock mappings thành **stubs JAR classifier `stubs`** biến một tập tương tác HTTP đã quản lý thành dependency test có thể phát hành và tải lại theo Maven coordinates. Nhưng JAR chỉ đáng tin nếu contract source, generated provider tests, mapping/body resources và artifact version cùng thuộc **một build có thể truy nguyên**. Consumer dùng Stub Runner để khởi động WireMock và kiểm tra **client thật**; provider vẫn phải chạy generated tests trên implementation thật. Khi kiểm soát layout `META-INF`, classifier, repository, matcher, dữ liệu mẫu, version và CI gates, nhóm Java/Spring có thể phát hiện lỗi tích hợp sớm mà không cần phụ thuộc provider đang chạy trong mọi lần consumer test.

