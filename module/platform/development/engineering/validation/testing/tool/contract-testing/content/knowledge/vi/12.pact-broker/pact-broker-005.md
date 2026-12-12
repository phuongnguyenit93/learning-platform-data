# Công bố hợp đồng consumer bằng plugin build hoặc Broker CLI

Một bài Pact consumer test có thể chạy thành công và tạo file `checkout-service-catalog-api.json` trong thư mục build, nhưng **provider CI sẽ không tự nhìn thấy file đó**. Muốn các nhóm độc lập kiểm tra tương thích và sử dụng Pact Broker như một nguồn bằng chứng trước khi triển khai, phía consumer cần **công bố (publish) Pact** cùng với **danh tính consumer, phiên bản ứng dụng và thông tin nhánh** được quản lý đúng.

Có hai cách phổ biến để thực hiện việc này trong dự án Java/Spring:

1. **Build plugin**, điển hình Pact Gradle plugin: dùng cấu hình build và task publish được tích hợp vào quy trình Gradle.
2. **Pact Broker CLI**: gọi lệnh publish sau khi Maven/Gradle/JUnit tạo Pact JSON; phương án này thường dễ tái sử dụng giữa các ngôn ngữ và hệ thống CI.

Bài thuộc chương **Pact Broker** của module kiểm thử hợp đồng Java/Spring. Trọng tâm là vòng đời của *consumer contract artifact*: viết interaction, sinh Pact JSON, chọn thư mục đúng, gắn version bất biến, publish, xác minh trạng thái trên Broker và nối vào CI/CD. Ta cũng phân biệt **publish consumer Pact** với **publish provider verification result** và với việc phát hành stub của Spring Cloud Contract.

## 1. Chính xác thì ta đang publish cái gì?

Giả sử:

- **Consumer:** `checkout-service`, ứng dụng Spring Boot xử lý đơn hàng.
- **Provider:** `catalog-api`, HTTP API cung cấp giá sản phẩm.
- **Interaction:** `GET /products/sku-42` trả `200` cùng `sku` và `price`.

Consumer test dùng Pact mock server để kiểm tra **HTTP client thật** của checkout và định nghĩa request/response mà client cần. Khi test hoàn tất đúng cấu hình, Pact JVM tạo một file JSON, ví dụ:

```text
checkout-service/
├── src/test/java/.../CheckoutCatalogPactTest.java
└── build/
    └── pacts/
        └── checkout-service-catalog-api.json
```

Đường dẫn `build/pacts` chỉ là **ví dụ Gradle**. Với Maven, nơi thường gặp là `target/pacts`; thư mục thực tế phụ thuộc phiên bản Pact JVM và `pact.rootDir` nếu được cấu hình. Không nên hardcode đường dẫn publish mà không đối chiếu với output test.

Một Pact JSON có các thành phần logic:

```json
{
  "consumer": {"name": "checkout-service"},
  "provider": {"name": "catalog-api"},
  "interactions": [
    {
      "description": "checkout requests a priced product",
      "request": {
        "method": "GET",
        "path": "/products/sku-42"
      },
      "response": {
        "status": 200,
        "body": {
          "sku": "sku-42",
          "price": {
            "amount": 89.90,
            "currency": "VND"
          }
        }
      }
    }
  ]
}
```

Đây là **JSON minh họa đã lược bỏ** matcher, metadata Pact specification và các trường khác; không phải một Pact file hoàn chỉnh để nạp vào Broker. File thực được sinh từ Pact DSL/test và có thể chứa `matchingRules`, `generators` và cấu trúc khác nhau giữa Pact specification V3/V4.

**Publish** là chuyển artifact hợp đồng này tới Pact Broker và liên kết nó với **một phiên bản cụ thể của checkout-service**. Publish không chạy provider, không thay thế Pact provider verification và không tự tạo kết quả `PASS` cho bất kỳ provider version nào.

## 2. Phân biệt năm bước từ test tới quyết định triển khai

```mermaid
flowchart TD
    A["Consumer Pact JUnit test"] --> B{"Test chạy và PASS?"}
    B -->|Không| X["Không publish như bằng chứng hợp lệ"]
    B -->|Có| C["Pact JSON trong thư mục build"]
    C --> D["Kiểm tra tên cặp, interactions, version và nguồn gốc"]
    D --> E{"Artifact hợp lệ, thuộc build này?"}
    E -->|Không| Y["Fail consumer CI, điều tra"]
    E -->|Có| F["Build plugin hoặc Broker CLI: publish"]
    F --> G["Pact Broker ghi consumer version + Pact content + branch"]
    G --> H["Provider CI tải Pact và verify provider thật"]
    H --> I["Publish provider verification result"]
    I --> J["can-i-deploy theo version và môi trường"]
```

Phân biệt cụ thể:

| Bước | Kết quả có được | Chưa chứng minh điều gì |
|---|---|---|
| Consumer test PASS | Client hoạt động với Pact mock theo interaction được test | Provider thật đã đáp ứng |
| Sinh Pact JSON | Có contract artifact cục bộ | Broker đã nhận |
| Publish consumer Pact | Broker biết kỳ vọng của một consumer version | Provider version nào tương thích |
| Provider verification PASS và publish result | Có bằng chứng provider version đáp ứng Pact được kiểm tra | Các cặp version khác đều tương thích |
| `can-i-deploy` theo môi trường | Đánh giá cặp participant/version liên quan | Bản build đã được deploy thực tế |

Trong thực hành, câu “đã publish Pact” phải được hiểu đúng là **Broker đã nhận và lưu hợp đồng theo consumer version**, không chỉ là job tạo được file hoặc lệnh CLI được in ra log.

## 3. Nguồn Pact chuẩn là consumer test có hành vi thật

Một phương thức `@Pact` tự nó không đủ; JUnit test cần gọi client qua mock server. Ví dụ rút gọn với Pact JVM/JUnit 5:

```java
@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "catalog-api")
class CheckoutCatalogPactTest {

    @Pact(consumer = "checkout-service")
    RequestResponsePact pricedProduct(PactDslWithProvider builder) {
        return builder
            .given("product sku-42 has a price")
            .uponReceiving("checkout requests a priced product")
                .method("GET")
                .path("/products/sku-42")
                .headers("Accept", "application/json")
            .willRespondWith()
                .status(200)
                .headers("Content-Type", "application/json")
                .body(new PactDslJsonBody()
                    .stringType("sku", "sku-42")
                    .object("price")
                        .decimalType("amount", 89.90)
                        .stringValue("currency", "VND")
                    .closeObject())
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "pricedProduct")
    void checkoutReadsPrice(MockServer mockServer) {
        CatalogClient client = new CatalogClient(mockServer.getUrl());

        ProductDto product = client.getProduct("sku-42");

        assertEquals("VND", product.price().currency());
        assertTrue(product.price().amount().signum() > 0);
    }
}
```

Đây là **mẫu minh họa**: cần imports, DTO, client implementation và dependencies tương ứng. Những điểm phải giữ trước khi publish:

- `@Pact(consumer = "checkout-service")` là **tên participant consumer**, không phải tên repository.
- `@PactTestFor(providerName = "catalog-api")` mô tả provider tương ứng với hợp đồng.
- Pact DSL mô tả expectation về request/response; `@Test` chứng minh HTTP client thực sự gửi request phù hợp.
- `given(...)` là tên provider state để provider verification sử dụng sau này; nó không seed database ở consumer test.
- `decimalType`, `stringType` là matcher; đừng suy từ một giá trị mẫu rằng provider phải trả đúng số `89.90` nếu rule chỉ yêu cầu kiểu.
- Pact file phải được sinh từ suite hiện tại, **không phải bản JSON chỉnh tay** sau test.

Nếu client dùng Spring `RestClient`, `RestTemplate` hay `WebClient`, nguyên tắc giống nhau: cung cấp `mockServer.getUrl()` làm base URL và assert hành vi thực của client.

## 4. Chuẩn bị một thư mục Pact đáng tin trước publish

Một bước publish đúng đường dẫn nhưng sai nội dung vẫn tạo dữ liệu gây hiểu nhầm trên Broker.

### 4.1. Cố định thư mục output

Với Gradle Groovy DSL, có thể truyền system property tới test task:

```groovy
tasks.named('test', Test) {
    useJUnitPlatform()
    systemProperty 'pact.rootDir',
        layout.buildDirectory.dir('pacts').get().asFile.absolutePath
}
```

Với Maven Surefire, một cách minh họa:

```xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-surefire-plugin</artifactId>
  <configuration>
    <systemPropertyVariables>
      <pact.rootDir>target/pacts</pact.rootDir>
    </systemPropertyVariables>
  </configuration>
</plugin>
```

Hai ví dụ không phải cấu hình build hoàn chỉnh. Nếu dự án dùng `contractTest` thay vì `test`, property phải được truyền tới **task thực sự chạy Pact consumer tests**. Trước khi dùng property, đối chiếu cách Pact JVM version của dự án nhận cấu hình output.

### 4.2. Cô lập kết quả từng build

Một workspace tái sử dụng có thể còn Pact JSON của commit trước. Nếu CI chỉ kiểm tra “folder có ít nhất một file”, rồi publish cả folder, nó có thể xuất bản những hợp đồng **không thuộc build hiện tại**.

Nên thiết kế:

1. Mỗi build/job có workspace hoặc Pact output directory riêng.
2. Làm sạch **đúng output directory của job** trước khi chạy test, không xóa file của job khác.
3. Chỉ chạy publish sau khi consumer suite hoàn tất thành công.
4. Kiểm tra những file dự kiến có mặt, participant names đúng và có interaction cần thiết.
5. Tránh nhiều JVM/process cùng ghi một file theo cặp consumer-provider mà không có cơ chế merge/serialization an toàn.

Đặc biệt ở monorepo, `checkout-service` và `shipping-service` không nên ghi đè Pact artifact của nhau trong cùng một folder. Nếu muốn publish nhiều consumer độc lập, nên tách thành các bước publish theo **đơn vị consumer build/version**.

### 4.3. Điều kiện tối thiểu trước publish

| Kiểm tra | Mục tiêu |
|---|---|
| Consumer Pact tests thực sự chạy và PASS | Tránh publish artifact khi test bị skip hoặc fail |
| File Pact mới được tạo và không rỗng | Tránh file cũ hoặc output path sai |
| `consumer.name` đúng ứng dụng đang publish | Đảm bảo Broker gắn participant chuẩn |
| `provider.name` đúng API phía nhận | Đảm bảo provider CI chọn được Pact |
| Interaction list đủ theo use cases | Tránh mất contract do test không chạy |
| Matching rules đúng nhu cầu consumer | Không khóa quá chặt hoặc chấp nhận dữ liệu sai |
| Không có secret/PII trong body/headers | Tránh lộ dữ liệu qua Broker và CI artifact |
| Consumer version/branch đã xác định | Giúp truy vết và chọn Pact theo vòng đời release |

Một file Pact JSON hợp lệ về cú pháp **không đủ** nếu nó thuộc một lần build khác hoặc thiếu nhánh lỗi quan trọng.

## 5. Consumer version: điểm quyết định tính đúng đắn của Broker

Pact Broker nhận diện các ứng dụng bằng **participant name** và quản lý **application versions**. Khi publish, consumer version phải trả lời: “Bản build consumer nào đã tạo ra hợp đồng này?”

Một mô hình đặt tên:

```text
Consumer participant : checkout-service
Consumer version     : c84f2a1  (immutable Git SHA/build identity)
Branch               : feature/add-product-price
Provider participant : catalog-api
Pact artifact        : checkout-service-catalog-api.json
```

Phân biệt:

- **Consumer name:** `checkout-service` — ổn định qua các lần release.
- **Consumer version:** `c84f2a1` — một build bất biến; không nên là chuỗi `latest`.
- **Branch:** `feature/add-product-price` — nhánh tạo build, phục vụ selectors và workflow, không thay version.
- **Provider name:** `catalog-api` — định danh provider logic, không nên là `catalog-api-production` chỉ vì đổi môi trường.
- **Pact specification version:** mô tả định dạng Pact JSON (V3/V4), **không** phải version của checkout.

### 5.1. Vì sao không publish bằng “latest”?

Nếu mọi commit đều publish hợp đồng dưới consumer version `latest` hoặc `main`, Broker không thể phân biệt rõ Pact thuộc build nào. Một bản contract vừa thay đổi nội dung có thể bị gắn vào version cũ, khiến lịch sử và ma trận tương thích khó tin cậy.

**Chính sách tốt:** mỗi consumer application version đại diện một artifact/build bất biến; nếu nội dung Pact thay đổi, publish nó với **version consumer mới**. Không dùng nhãn thời gian dễ tái sử dụng khi đã có Git SHA/build ID ổn định.

### 5.2. Monorepo và rebuild từ một commit

Một Git SHA có thể được dùng cho nhiều consumer trong cùng monorepo, nhưng vẫn cần publish dưới **đúng participant** và bảo đảm SHA định danh binary/contract của participant ấy. Nếu tổ chức rebuild cùng commit với dependency động hoặc profile khác làm thay đổi hành vi, Git SHA đơn lẻ có thể không đủ xác định artifact; có thể dùng release/build ID hoặc artifact digest theo chính sách.

### 5.3. Tránh thay đổi nội dung Pact của một version đã công bố

Giả sử `checkout-service@c84f2a1` đã publish Pact yêu cầu `price.amount` là JSON number. Một job khác sửa matcher rồi publish Pact khác dưới **cùng version**. Dù Broker/CLI xử lý bản ghi trùng ra sao tùy triển khai, điều này phá vỡ giả định “một application version có hợp đồng xác định”.

Quy tắc vận hành: không coi republish nội dung khác dưới cùng version là cách sửa bug. Thay đổi consumer test và sinh **candidate version mới**, rồi provider verify lại theo version mới.

## 6. Phương án A — dùng Pact Gradle build plugin

Gradle plugin phù hợp khi nhóm muốn cấu hình source directory, Broker URL, credentials và task publish **ngay trong build**. Công việc vận hành đơn giản: CI chạy test task trước, kiểm tra artifact, rồi gọi task publish của Pact plugin.

Một cấu hình **minh họa** theo kiểu Pact Gradle plugin:

```groovy
plugins {
    id 'java'
    id 'au.com.dius.pact' version 'YOUR_PACT_GRADLE_PLUGIN_VERSION'
}

pact {
    publish {
        pactDirectory = 'build/pacts'
        pactBrokerUrl = System.getenv('PACT_BROKER_URL')
        pactBrokerToken = System.getenv('PACT_BROKER_TOKEN')
        version = System.getenv('CONSUMER_SHA')
        branch = System.getenv('CONSUMER_BRANCH')
    }
}
```

**Lưu ý phiên bản:** tên plugin, DSL `pact.publish`, thuộc tính `branch`/`pactBrokerToken` và task `pactPublish` phải được đối chiếu với **phiên bản Pact Gradle plugin đã ghim**. Đây là khung trình bày các dữ liệu cần cấu hình, không bảo đảm copy-paste chạy được với mọi major/minor version. Không nhét token thật trực tiếp vào `build.gradle`.

Một trình tự Gradle phổ biến trong CI:

```bash
./gradlew clean test
# Sau đó xác minh thư mục build/pacts và test report.
./gradlew pactPublish
```

Một số dự án dùng `contractTest` riêng thay cho `test`, hoặc cấu hình plugin khác; khi ấy pipeline cần gọi đúng task. **Không mặc định `pactPublish` tự phụ thuộc vào `test`.** Nên thể hiện dependency theo build đã kiểm tra hoặc gọi tuần tự trong CI, tránh publish khi test không chạy.

### 6.1. Cấu hình tốt hơn cho dự án Spring Boot nhiều test task

Một project có thể có:

```text
test            -> unit tests
integrationTest -> tests với database/container
contractTest    -> Pact consumer tests
pactPublish     -> task publish Pact do plugin cung cấp
```

Khi đó cần đảm bảo:

- `pact.rootDir` được truyền vào `contractTest`.
- `pact.publish.pactDirectory` trỏ cùng thư mục output mà `contractTest` sử dụng.
- Task publish chỉ chạy **sau** contract tests PASS.
- Một số module có Pact riêng không vô ý bị quét chung.
- Consumer version và branch đến từ CI, không phải giá trị hardcode `1.0-SNAPSHOT`.
- Khi publish lỗi, pipeline kết thúc không thành công theo chính sách.

Chỉ cần một đoạn cấu hình chệch giữa `build/pacts` và `target/pacts`, plugin có thể không tìm thấy file hoặc lấy Pact stale khác với file consumer test vừa sinh.

### 6.2. Ưu điểm của plugin

- Đồng nhất với cách dự án đã dùng Gradle.
- Configuration nằm gần test tasks và build conventions.
- Dễ tạo reusable convention plugin cho các module Spring.
- Giảm việc CI lặp lại nhiều lệnh CLI và flags.
- Cho phép lựa chọn một bộ version/dependencies được quản lý cùng build.

Đánh đổi là **phụ thuộc vào plugin/version/DSL**. Khi nâng Pact JVM hay Gradle, cần kiểm tra task name, property names, authentication behavior và Pact specification compatibility. Nếu hệ thống có cả Maven, Gradle và non-JVM consumer, chỉ dùng Gradle plugin sẽ khó tạo một hướng publish thống nhất đa nền tảng.

## 7. Phương án B — dùng Pact Broker CLI

Pact Broker CLI nhận đường dẫn Pact JSON hoặc directory cùng metadata để publish trực tiếp vào Broker. Nó không phụ thuộc việc consumer đã dùng Maven, Gradle hay framework nào để sinh file, nên dễ chuẩn hóa trong CI đa ngôn ngữ.

Ví dụ CI **sau khi test PASS** và file nằm ở `build/pacts`:

```bash
pact-broker publish build/pacts \
  --consumer-app-version "$CONSUMER_SHA" \
  --branch "$CONSUMER_BRANCH" \
  --broker-base-url "$PACT_BROKER_URL" \
  --broker-token "$PACT_BROKER_TOKEN"
```

Ý nghĩa:

| Thành phần | Ý nghĩa |
|---|---|
| `publish build/pacts` | Publish Pact JSON từ thư mục output đã xác nhận |
| `--consumer-app-version` | Version của **consumer** sinh Pact, không phải provider SHA |
| `--branch` | Metadata branch theo cơ chế CLI/Broker hỗ trợ |
| `--broker-base-url` | URL Pact Broker/PactFlow của tổ chức |
| `--broker-token` | Credential có quyền publish, được cấp an toàn bởi CI |

Lệnh trên là ví dụ cho dòng Pact Broker CLI hỗ trợ các flags tương ứng; khi triển khai phải **ghim phiên bản CLI** và kiểm tra cú pháp thực tế của phiên bản đó. Một số hệ thống Broker và CLI cũ có cách quản lý tag/branch hoặc authentication khác, nên không suy đoán các flags luôn khả dụng.

### 7.1. Maven consumer project nên dùng CLI khi nào?

Một quy trình minh họa:

```bash
./mvnw -B clean verify
# Kiểm tra target/pacts do chính suite consumer tạo.
pact-broker publish target/pacts \
  --consumer-app-version "$CONSUMER_SHA" \
  --branch "$CONSUMER_BRANCH" \
  --broker-base-url "$PACT_BROKER_URL" \
  --broker-token "$PACT_BROKER_TOKEN"
```

Đây là một ví dụ dùng **Maven để chạy test** và **CLI để publish**. Không cần thêm một plugin Pact chuyên publish vào `pom.xml` nếu team đã chuẩn hóa CLI. Nếu muốn dùng **Maven Pact plugin** thay CLI, cần chọn đúng mục tiêu publish (nếu phiên bản plugin cung cấp), đúng hệ property và cách truyền credentials; không nên sao chép cấu hình plugin của Pact **provider verifier** rồi giả định nó tự publish Pact **consumer**.

### 7.2. Ưu điểm và hạn chế của CLI

Ưu điểm:

- Tách bước sinh Pact khỏi bước publish.
- Dùng được cho Maven, Gradle, Java, JavaScript hoặc repository đa ngôn ngữ.
- Dễ chạy trong một job publish tập trung.
- Lệnh và metadata publish hiển thị rõ trong CI logs, thuận tiện debug.
- Dễ tạo kiểm tra artifact trước và sau publish.

Hạn chế:

- CI phải cài đặt và ghim CLI version.
- Có thể quên gọi CLI hoặc gọi với path sai.
- Có nhiều flags và environment variables phải quản lý thống nhất.
- Nếu chỉ thấy exit code của CLI mà không kiểm tra artifact/metadata, vẫn có rủi ro publish contract sai nguồn.

**Lựa chọn plugin hay CLI không làm hợp đồng mạnh hơn** nếu chúng publish cùng một Pact nội dung, tên participant và consumer version. Điều quyết định chất lượng là contract test, provenance và vòng kiểm chứng phía provider.

## 8. So sánh plugin và CLI để chọn nhất quán

| Tiêu chí | Build plugin | Broker CLI |
|---|---|---|
| Nơi cấu hình | `build.gradle`/cấu hình plugin | CI job, shell command hoặc action |
| Phụ thuộc vào build tool | Thường cao | Thấp |
| Dễ sử dụng trong Spring Gradle project | Cao | Cao, cần cài CLI |
| Dễ dùng cho Maven + Gradle + non-JVM | Mỗi tool cần plugin/cấu hình tương ứng | Một cách gọi CLI thống nhất |
| Tích hợp task/test lifecycle | Có thể cấu hình trong build | Thường do pipeline điều phối |
| Quản lý version/branch | Plugin DSL/system properties | Command options/environment variables |
| Quản lý secrets | Build/CI env, cần tránh log | CI env, cần tránh leak command |
| Rủi ro chính | Sai DSL/task/version hoặc tự động publish quá sớm | Sai path/options hoặc CLI chưa được cài/ghim |
| Kết quả nếu publish cùng metadata | Pact/version records trên Broker | Pact/version records tương đương |

**Gợi ý chọn:** nhóm chỉ dùng Gradle và đã quản lý convention plugins tốt có thể chọn plugin. Nhóm vận hành nhiều hệ build/ngôn ngữ hoặc muốn publish tập trung thường thấy CLI dễ chuẩn hóa hơn. Dù dùng cách nào, chỉ nên có **một đường publish được xác định là authoritative** cho mỗi consumer build.

Nếu vừa chạy `pactPublish` vừa gọi CLI cho cùng version, hãy xác định lý do; lặp publish có thể gây nhiễu log, xung đột metadata hoặc nhầm lẫn khi hai lệnh quét hai folder khác nhau. Không xem “chạy hai cách cho chắc” là chiến lược mặc định.

## 9. Xây CI pipeline publish theo thứ tự đúng

Tổ chức pipeline nên đặt **test gate → artifact gate → publication gate**.

```text
1. Checkout đúng Git commit của consumer.
2. Build và chạy consumer Pact tests (không skip).
3. Xác nhận số interaction/test đã chạy theo kỳ vọng.
4. Xác định output directory và các Pact mới sinh.
5. Kiểm tra Pact consumer/provider names, nội dung, secret safety.
6. Tạo immutable CONSUMER_SHA/BUILD_ID và branch metadata.
7. Publish bằng plugin hoặc CLI (chọn một).
8. Xác nhận Broker có Pact gắn với đúng consumer version.
9. Lưu CI artifact/log và thông tin publish để audit.
10. Provider CI nhận thay đổi Pact, verify và publish verification.
```

### 9.1. Ví dụ job CI ở mức cấu trúc

```yaml
jobs:
  publish-consumer-pacts:
    steps:
      - checkout: checkout-service source at exact commit
      - setup: JDK and pinned build tooling
      - run: ./gradlew clean test
      - assert: expected Pact files exist and are from this build
      - assert: consumer version and branch are not empty
      - publish: choose pactPublish OR pact-broker publish
      - verify: Broker has expected consumer version and provider pact
      - archive: Pact JSON, test report, publish metadata
```

Đoạn YAML trên là **pseudo-CI để giải thích trình tự**, không phải cú pháp của GitHub Actions/GitLab/Jenkins có thể chạy trực tiếp. Trong pipeline thật, các bước kiểm tra phải có exit code và fail policy xác định; không để một bước `publish` chạy nhờ cấu hình “always” khi các consumer tests thất bại.

### 9.2. Trường hợp pull request và nhánh chính

Với PR, có thể publish Pact gắn với **consumer candidate version** và branch PR để provider xác minh sớm. Với merge/main build, publish Pact dưới **application version của build main**. Một commit/branch có thể có nhiều job chạy lại, nhưng cùng version phải đại diện cùng artifact/contract theo quy tắc bất biến.

Điều cần tránh:

- Chỉ publish sau khi deploy consumer: provider không còn thời gian phản hồi incompatibility trước deployment.
- Luôn gán branch `main` dù build từ feature branch.
- Dùng số thứ tự pipeline của provider làm consumer version.
- Publish một file cũ vì test job của PR bị skip.
- Cho publish từ fork PR có thể truy cập secret Broker mà không qua kiểm soát quyền.
- Ghi lại version cũ khi hợp đồng vừa thay đổi.

### 9.3. Kiểm soát lỗi publish

Nếu Broker không phản hồi do network, token bị hết hạn hoặc server báo lỗi, build nên phân biệt:

- **Consumer tests PASS nhưng publish FAIL:** yêu cầu retry hoặc xử lý hạ tầng; không tự kết luận contract incompatible.
- **Consumer tests FAIL:** sửa client/Pact DSL; không publish như một thành công giả.
- **Publish PASS nhưng artifact sai:** rủi ro provenance; cần ngăn từ bước kiểm tra và khôi phục bằng quy trình phiên bản thích hợp.
- **Broker chưa có provider verification:** đây là **bằng chứng chưa đủ**, không phải lỗi của lệnh consumer publish.

Bước publish nên là một cổng có lỗi được propagate tới CI; tránh bọc lệnh CLI trong một handler bỏ qua mã lỗi.

## 10. Xác thực và bảo mật khi publish

Pact Broker/PactFlow có thể yêu cầu token hoặc cơ chế username/password tùy cấu hình. Với CI, nên áp dụng:

- Lưu `PACT_BROKER_TOKEN` trong CI secret store, chỉ cấp cho job có quyền publish.
- Không ghi token vào `build.gradle`, `pom.xml`, Pact JSON, README công khai hoặc CI logs.
- Không để command debug in toàn bộ environment variables chứa secret.
- Dùng HTTPS cho Broker URL khi đi qua mạng không tin cậy.
- Phân biệt quyền publish Pact consumer và quyền publish verification provider nếu chính sách tổ chức hỗ trợ.
- Luân chuyển và thu hồi token đúng lúc; không dùng tài khoản cá nhân lâu dài cho release pipeline.
- Không cấp secret publish cho PR fork không đáng tin, trừ khi thiết kế security workflow riêng.

**Pact file cũng có thể rò dữ liệu.** Header `Authorization`, payload có email/địa chỉ thật, access token hoặc customer ID không nên xuất hiện trong example body. Matcher nên dùng dữ liệu giả có cấu trúc đúng, không copy một request production nguyên vẹn vào test.

## 11. Xác nhận Pact đã xuất hiện trên Broker sau publish

Đừng chỉ nhìn log:

```text
BUILD SUCCESSFUL
```

Đây có thể chỉ là trạng thái của Gradle test task. Cần kiểm tra **bằng chứng publish**:

1. Publish step báo thành công và không bị skip.
2. Broker có participant `checkout-service`.
3. Có consumer version bằng đúng `CONSUMER_SHA` của run.
4. Contract liên kết đúng provider `catalog-api`.
5. Hợp đồng vừa publish chứa đúng tập interactions/matching rules mong đợi.
6. Branch metadata được gắn đúng khi toolchain hỗ trợ.
7. Nếu có nhiều provider, kiểm tra từng cặp Pact dự kiến.
8. Kết quả được liên kết với build/CI artifact để truy vết khi cần.

Một “consumer version đã tồn tại” trên Broker **chưa đủ** để kết luận job này publish đúng. Cần đối chiếu contract content/metadata và nguồn build. Có thể kiểm tra qua giao diện Broker hoặc API/CLI được hỗ trợ của phiên bản đang dùng, nhưng không giả định một endpoint API cụ thể khi chưa kiểm tra tài liệu triển khai.

### 11.1. Kiểm tra theo ma trận cặp participant

Giả sử checkout dùng hai API:

```text
checkout-service@c84f2a1
  -> catalog-api
  -> pricing-api
```

Một CI job chỉ publish `checkout-service-catalog-api.json` sẽ khiến Broker thiếu Pact cho `pricing-api` nếu đây là một tích hợp bắt buộc. Đừng kết luận “publish đủ” vì CLI exit 0 trong khi thiếu file dự kiến ngay từ đầu.

Cần duy trì **danh sách cặp tích hợp quan trọng** và đối chiếu với thư mục Pact output. Danh sách không nhất thiết hardcode số lượng cố định suốt đời ứng dụng; nó được cập nhật khi architecture/use case thay đổi.

### 11.2. Publish có đồng nghĩa provider verification PASS?

Không. Broker có thể hiển thị Pact mới mà trạng thái compatibility với một provider candidate là **unknown** vì chưa có provider verification result. Điều đó không chứng minh Pact publish sai. Provider CI cần tải Pact phù hợp, chạy provider verification trên build thật, rồi publish result với **provider application version bất biến**.

Consumer CI chịu trách nhiệm **xuất bản kỳ vọng**, provider CI chịu trách nhiệm **chứng minh khả năng đáp ứng**. Hãy giữ hai trách nhiệm tách biệt để debug đúng chỗ.

## 12. Provider version selectors và vai trò của branch

Pact Broker giúp provider lựa chọn những Pact cần verify theo consumer versions, branches, deployments hoặc release policies. Cách publish ảnh hưởng khả năng chọn:

- Consumer name thống nhất giúp provider xác định đúng quan hệ.
- Application version bất biến giúp kết quả verification gắn đúng build.
- Branch metadata hỗ trợ chọn Pact đang phát triển.
- Deployment/release metadata giúp đánh giá những versions hiện còn hoạt động ở môi trường đích.

Ví dụ provider `catalog-api` có thể phải verify cả Pact của consumer phiên bản mới trên feature branch lẫn Pact của phiên bản đang chạy production. Nếu consumer publish bản mới dưới tên `checkout-service-feature` thay vì `checkout-service`, Broker có thể coi đó là **participant khác**, làm sai bức tranh tương thích.

Không dùng branch làm consumer version, không dùng environment làm participant name và không coi việc attach branch metadata là đã triển khai consumer version.

## 13. Sau publish: can-i-deploy và ghi nhận deployment

Khi provider verification results đã được publish, pipeline triển khai có thể hỏi Broker:

```bash
pact-broker can-i-deploy \
  --pacticipant checkout-service \
  --version "$CONSUMER_SHA" \
  --to-environment production \
  --broker-base-url "$PACT_BROKER_URL" \
  --broker-token "$PACT_BROKER_TOKEN"
```

Lệnh minh họa trên đánh giá **ứng viên triển khai consumer** so với provider versions liên quan trong production. Trên provider pipeline có thể hỏi tương tự với `--pacticipant catalog-api` và `--version "$PROVIDER_SHA"`. Kết quả có ý nghĩa khi Broker có đủ dữ liệu Pact, verification results và thông tin môi trường.

Sau khi triển khai thành công, ghi nhận deployment, ví dụ:

```bash
pact-broker record-deployment \
  --pacticipant checkout-service \
  --version "$CONSUMER_SHA" \
  --environment production \
  --broker-base-url "$PACT_BROKER_URL" \
  --broker-token "$PACT_BROKER_TOKEN"
```

Không ghi deployment chỉ vì build/publish/test pass: **record-deployment** phải phản ánh ứng dụng thật đã deploy. Việc publish consumer Pact và việc ghi nhận deployment là các hành động khác nhau.

### 13.1. Tại sao publish Pact chưa đủ để “được deploy”?

Một Pact mới có thể chứa request `GET /products/{sku}/availability` mà provider production chưa hỗ trợ. Consumer test vẫn PASS với Pact mock vì mock trả response đúng contract. Broker lưu Pact mới, nhưng provider verification hoặc `can-i-deploy` có thể báo chưa đủ tương thích.

Đây không phải thất bại của quá trình publish; đây chính là tín hiệu giúp consumer và provider phối hợp trước khi breaking change đi vào production.

## 14. Monorepo, nhiều Pact và nguy cơ publish sai version

Một monorepo:

```text
services/
├── checkout-service/
│   └── build/pacts/checkout-service-catalog-api.json
├── shipping-service/
│   └── build/pacts/shipping-service-orders-api.json
└── billing-service/
    └── build/pacts/billing-service-payment-api.json
```

Nếu CI gom cả ba file vào một folder rồi chạy một lệnh publish với `--consumer-app-version "$CHECKOUT_SHA"`, những Pact của shipping/billing có thể bị gắn với version **không thuộc chúng**, nếu chúng có vòng đời build/deploy riêng.

Nguyên tắc:

1. Phân biệt **consumer participant** theo ứng dụng có vòng đời riêng.
2. Sinh Pact trong scope build/test của từng consumer.
3. Publish theo **version của chính consumer** ấy.
4. Không để một consumer job xóa/overwrite output của consumer khác.
5. Nếu dùng cùng commit SHA cho nhiều module, phải biết SHA đó định danh những artifact nào.
6. Không coi thư mục `pacts` tập hợp ngẫu nhiên là một đơn vị publish duy nhất.

### 14.1. Nhiều interaction cùng cặp consumer-provider

Các `@Pact` methods của `checkout-service` dành cho `catalog-api` có thể hợp thành một Pact JSON theo cặp. Cần kiểm soát ghi file khi test chạy song song: hai JVM độc lập cùng ghi một file trùng tên có thể làm mất interaction hoặc tạo output không hoàn chỉnh tùy version/configuration.

**Cách phòng ngừa:** tách output theo job/process hoặc điều phối test/merge theo cơ chế công cụ hỗ trợ; không copy file trùng tên theo kiểu ghi đè vô điều kiện.

## 15. Publish và khả năng tái lập: artifact chính là sản phẩm của test

Một quy trình đáng tin có tính **provenance** — người kiểm tra có thể lần ngược Pact trên Broker đến build consumer đã sinh nó:

```text
Consumer source commit
    |
    v
CI run ID + toolchain version
    |
    v
Pact consumer tests PASS
    |
    v
Pact JSON artifact (đúng output directory)
    |
    v
Publish bằng plugin/CLI
    |
    v
Broker: consumer name + app version + branch + contract
```

Nếu tiêu chí là release audit, nên lưu thêm CI artifact và test reports trong retention policy phù hợp. Bản Pact ở Broker phục vụ compatibility, còn CI artifacts giúp debug và so sánh một lần publish cụ thể.

### 15.1. Lặp publish khi network lỗi

Trong CI có thể cần retry khi Broker tạm unavailable. Tuy nhiên, retry phải sử dụng **cùng artifact, version và metadata đã xác nhận**; không chạy lại build tạo Pact khác nhưng vẫn gắn version cũ mà không kiểm tra.

Nếu một publish request đã thành công nhưng CI chưa nhận response, retry có thể gặp trạng thái “đã tồn tại” tùy Broker/CLI. Không tự động đổi consumer version hay xóa bản cũ để lệnh xanh; phải phân biệt retry idempotent với content/version conflict.

### 15.2. Kiểm soát đường dẫn và working directory

Lệnh `pact-broker publish build/pacts` phụ thuộc working directory. Trong monorepo, CI có thể bắt đầu ở root thay vì thư mục `checkout-service` và đọc nhầm folder. Với Maven, `target/pacts` ở module con thường khác root `target/pacts`.

Nên cung cấp working directory rõ ràng, kiểm tra file trước publish và tránh sử dụng một glob quá rộng quét vào thư mục của job không liên quan.

## 16. Lỗi phổ biến khi publish bằng plugin/CLI

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Test PASS nhưng Broker không có Pact | Chưa chạy task/lệnh publish | Tách publication gate, xác nhận đã thực thi |
| `pactPublish` không tồn tại | Plugin chưa được apply hoặc phiên bản/task name khác | Kiểm tra plugin được chọn và DSL đúng version |
| CLI command not found | Pact Broker CLI chưa được cài/ghim trong runner | Thiết lập toolchain trước publish |
| Thư mục Pact rỗng | Test bị skip, sai `pact.rootDir`, file ở output khác | Kiểm tra test report và directory mapping |
| Publish nhầm Pact cũ | Workspace chưa sạch hoặc path glob quá rộng | Cô lập output của build, kiểm tra artifact mới |
| Pact bị thiếu interaction | Test chưa chạy hoặc parallel write conflict | Đối chiếu use cases và strategy ghi/merge |
| Broker trả `401` | Token thiếu/hết hạn hoặc auth sai | Kiểm tra secret/auth theo chính sách |
| Broker trả `403` | Tài khoản không có quyền publish | Cấp quyền tối thiểu cần thiết |
| Không tìm thấy participant sau publish | Consumer/provider name trong Pact khác dự kiến | Đọc metadata bên trong Pact |
| Có Pact nhưng branch sai | CI truyền branch mặc định/metadata cũ | Lấy branch đúng từ build event |
| Consumer version là `latest` | Version không bất biến, mất provenance | Dùng SHA/build ID rõ |
| Contract mới gắn version cũ | Republish sau khi sửa Pact mà không đổi build identity | Publish dưới version mới |
| CLI publish PASS nhưng provider CI không chọn Pact | Selectors/participant/branch hoặc deployment metadata sai | Kiểm tra selector phía provider |
| `can-i-deploy` UNKNOWN | Thiếu provider verification/deployment evidence | Chạy verification và publish result đúng version |
| Pact chứa token/PII | Test copy dữ liệu thực | Thay fixtures giả, rà secrets và xử lý lộ lọt |
| Hai publish paths chạy cùng lúc | Plugin và CLI dùng khác output/config | Chọn một source of truth, bỏ đường trùng |

### 16.1. Runbook chẩn đoán theo từng lớp

```text
Consumer Pact test có chạy và PASS?
  |
  +-- Không -> sửa JUnit discovery/client/interaction
  |
  +-- Có -> Artifact có mới, đủ và đúng participant?
               |
               +-- Không -> sửa pact.rootDir/suite/fixture/merge
               |
               +-- Có -> Publish plugin/CLI có thực sự chạy thành công?
                            |
                            +-- Không -> sửa CLI/plugin/auth/network
                            |
                            +-- Có -> Broker có consumer version + Pact đúng?
                                         |
                                         +-- Không -> kiểm tra version/branch/path
                                         |
                                         +-- Có -> Provider đã verify + publish result?
                                                      |
                                                      +-- Không -> điều tra provider CI
                                                      |
                                                      +-- Có -> can-i-deploy theo env
```

Không sửa JSON matcher khi lỗi là token `401` hoặc path publish sai. Không đổi participant name chỉ để một selector trên Broker bắt đầu tìm thấy Pact; cần sửa metadata ở nơi thực sự không nhất quán.

## 17. Spring Cloud Contract: publish stub khác publish Pact

Spring Cloud Contract (SCC) có workflow sinh provider verification tests và stub JAR/mappings từ DSL. Các artifact này có thể được phát hành vào Maven repository và tiêu thụ qua Stub Runner.

| Công đoạn | Pact consumer/Broker | Spring Cloud Contract |
|---|---|---|
| Source hợp đồng thường gặp | `@Pact`/Pact DSL từ consumer test | Groovy/YAML contract DSL |
| Consumer artifact | Pact JSON theo consumer-provider pair | Consumer có thể dùng stub mappings/JAR |
| Nơi publish | Pact Broker theo participant/application version | Artifact repository theo Maven coordinates/version |
| Provider verification | Provider tải Pact và verify provider runtime | Generated provider tests từ SCC contracts |
| Release evidence | Broker verification matrix + deployment records | Cần CI/artifact/version workflow riêng |
| Tên task/lệnh | `pactPublish` hoặc `pact-broker publish` | Task/plugin sinh và publish stubs |
| Có thể đổi tên artifact để dùng thay nhau? | Không | Không |

Đừng dùng một lệnh `mvn deploy` để publish stub JAR rồi kết luận Pact Broker đã có consumer contract. Ngược lại, file `checkout-service-catalog-api.json` từ Pact không tự động là WireMock stub có thể chạy bằng SCC Stub Runner.

Nếu tổ chức sử dụng đồng thời Pact và SCC, hãy quản lý **nguồn chân lý** và vòng đời artifact riêng, tránh mô tả cùng một API ở hai nơi nhưng không đối chiếu được thay đổi.

## 18. Bài thực hành: quyết định có publish hay không

### Tình huống A — test pass, Pact còn từ build trước

```text
JUnit consumer test result: PASS
Actual tests run: 0 (all contract tests skipped)
build/pacts/checkout-service-catalog-api.json: exists from yesterday
Consumer version: c84f2a1
```

**Không publish.** Job có dấu hiệu không thực sự chạy contract tests; file là artifact stale. Sửa test task/discovery, làm sạch output của job và sinh lại Pact mới, rồi kiểm tra interactions trước publish.

### Tình huống B — CLI publish thành công nhưng sai version

```text
Actual checkout build: c84f2a1
CLI argument: --consumer-app-version c84f2a0
Result: publish succeeded
```

**Không coi job đạt publication gate.** Broker đã ghi Pact dưới version khác build. Cần sửa pipeline metadata và publish đúng version sau khi kiểm tra provenance; không chỉ để log xanh.

### Tình huống C — consumer Pact publish đúng, provider verification UNKNOWN

```text
Pact: checkout-service@c84f2a1 -> catalog-api
Publish: success
Provider verification for candidate catalog-api@p99: missing
```

Consumer publication thành công. Trạng thái compatibility vẫn **UNKNOWN** với candidate provider, không phải consumer publish fail. Provider CI phải verify contract trên `p99` và publish verification result để hệ thống có bằng chứng.

### Tình huống D — Gradle plugin và CLI cùng publish

```text
Gradle plugin: publishes build/pacts using c84f2a1
Broker CLI: publishes target/pacts using c84f2a1
Second directory contains an older contract
```

Không nên để hai đường publish với cùng identity mà nội dung khác nhau. Xác định output chính thức từ consumer tests, loại bỏ đường publish trùng và xử lý conflict theo quy trình version hóa. Không sửa Pact JSON trực tiếp ở Broker để “chọn bản đúng”.

### Tình huống E — PR từ fork không có Broker token

```text
Consumer Pact tests: PASS
Pact artifact: available
Secret PACT_BROKER_TOKEN: unavailable in untrusted PR
```

Đây là quyết định an ninh CI có chủ đích, không nên lách bằng token hardcode. Có thể giữ test/artifact ở PR, sau đó publish từ trusted workflow hoặc môi trường được cấp quyền theo quy trình tổ chức. Cần phân biệt **không được phép publish** với **contract không hợp lệ**.

## 19. Checklist triển khai publish consumer Pact

- [ ] Đã xác định đúng consumer/provider participant names và phạm vi hợp đồng.
- [ ] Consumer Pact test dùng client thật với Pact mock, không chỉ dựng JSON bằng tay.
- [ ] JUnit task/suite thực sự chạy; trường hợp 0 tests/0 interactions bị phát hiện.
- [ ] Output directory Pact nhất quán giữa test và publish.
- [ ] Artifacts mới được tạo từ build này, không lẫn với lần chạy trước.
- [ ] Mỗi file Pact có những interaction/matcher cần thiết theo use case.
- [ ] Không publish những headers/body chứa token, PII hoặc secret thật.
- [ ] Đã chọn một publish mechanism chính: Gradle plugin hoặc Broker CLI.
- [ ] Plugin/CLI versions được ghim và tùy chọn cấu hình được kiểm tra theo version.
- [ ] Task/lệnh publish chỉ chạy sau khi consumer contract tests PASS.
- [ ] Consumer application version bất biến, đúng build/artifact đã tạo Pact.
- [ ] Branch được gắn bằng metadata, không dùng branch làm version.
- [ ] Không gắn environment vào participant name.
- [ ] Monorepo publish đúng Pact và version của từng consumer deployable.
- [ ] CI credentials được cấp qua secret store, quyền tối thiểu và không lộ qua logs.
- [ ] Publish errors/HTTP failures làm publication gate không đạt.
- [ ] Sau publish, đã xác nhận Pact, participants, version, branch và interactions trên Broker.
- [ ] CI lưu Pact JSON/test report/metadata để truy vết lần publish.
- [ ] Provider CI nhận Pact, verify với version tương ứng và publish verification result.
- [ ] `can-i-deploy` được dùng với participant/version/environment đích khi có đủ evidence.
- [ ] Deployment được ghi nhận sau khi thực sự triển khai thành công.
- [ ] Không nhầm việc publish SCC stub artifact với publish Pact consumer contract.

## Kết luận

**Công bố hợp đồng consumer bằng build plugin hoặc Pact Broker CLI** là bước biến Pact JSON sinh từ một consumer test thành **yêu cầu tích hợp có version và có thể chia sẻ giữa các nhóm**. Gradle plugin thuận tiện khi workflow gắn chặt với build; Broker CLI linh hoạt cho Maven, Gradle và hệ thống đa ngôn ngữ. Hai cách tương đương về mục tiêu khi cùng publish đúng contract, participant và consumer version.

Một quy trình đáng tin không dừng ở `pactPublish` hoặc `pact-broker publish` báo thành công. Nó phải bảo đảm **consumer tests đã chạy → Pact file mới, đủ interaction → metadata version/branch đúng → Broker đã nhận đúng hợp đồng → provider verification cung cấp bằng chứng tương thích → release gate kiểm tra theo môi trường**. Cách tổ chức này cho phép đội Java/Spring phát hiện breaking changes trước triển khai, thay vì chỉ có một thư mục `pacts` hoặc một dòng `BUILD SUCCESS` tạo cảm giác an toàn giả.

