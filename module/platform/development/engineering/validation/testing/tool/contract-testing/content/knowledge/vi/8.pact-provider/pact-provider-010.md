# Gắn phiên bản provider và công bố kết quả xác minh

Một bài kiểm thử Pact provider có thể chạy thành công trên máy lập trình viên nhưng vẫn chưa trả lời được câu hỏi quan trọng của CI/CD: **phiên bản `catalog-service` sắp triển khai có tương thích với các phiên bản consumer đang hoạt động hay không?** Muốn trả lời, cần biết chính xác provider build nào đã được xác minh, hợp đồng nào được sử dụng và kết quả có được ghi nhận vào Pact Broker bằng định danh phiên bản phù hợp hay chưa.

Trong hệ sinh thái Java/Spring, Pact JVM có thể đọc hợp đồng do consumer tạo, gửi request đến provider Spring Boot thật và công bố kết quả verification lên Pact Broker. Kết quả đó trở thành dữ liệu để các pipeline phát hành dùng `can-i-deploy` kiểm tra khả năng tương thích trước khi triển khai.

Bài học này tập trung vào **gắn provider version** và **publish provider verification results**: chọn định danh version bất biến, cấu hình JUnit Jupiter/Pact JVM, chuyển thông tin từ CI vào test JVM, dùng Pact Broker để quản lý chứng cứ và ngăn các tổ hợp phiên bản không tương thích lọt vào môi trường. Ví dụ xuyên suốt là `order-service` gọi HTTP tới `catalog-service`.

## 1. Vì sao kết quả JUnit màu xanh chưa đủ?

Giả sử `catalog-service` có hai bản build:

- Bản `a73d9e0` vẫn trả response với field `price`.
- Bản `b9182ca` hỗ trợ cả `price` và `priceMinor`.

`order-service` phiên bản cũ chỉ cần `price`, còn phiên bản mới yêu cầu `priceMinor`. Nếu chỉ ghi “provider verification passed”, người phụ trách phát hành không biết bản build nào đáp ứng hợp đồng của phiên bản order mới.

Một chuỗi chứng cứ đáng tin cậy phải nối được:

```mermaid
flowchart LR
    C["Consumer version"]
    P["Nội dung Pact"]
    B["Provider build/version"]
    R["Verification PASS/FAIL"]
    E["Môi trường triển khai"]
    C --> P
    P --> R
    B --> R
    R --> E
```

**Thông tin mất ở một mắt xích sẽ làm suy yếu quyết định triển khai.** Ví dụ JUnit pass nhưng chưa publish thì Broker chưa có chứng cứ. Publish thành công nhưng gắn nhầm version có thể khiến Broker trả lời về build khác. Broker có dữ liệu verify đúng mà không có deployment record cũng có thể đánh giá sai tập phiên bản thực đang chạy ở môi trường đích.

## 2. Phân biệt các định danh của Pact Broker

Trong Pact Broker, những khái niệm sau có quan hệ nhưng không thay thế nhau:

| Khái niệm | Ví dụ | Ý nghĩa |
|---|---|---|
| Pacticipant | `catalog-service` | Tên một ứng dụng hoặc dịch vụ tham gia hợp đồng |
| Consumer version | `c28f4b1` | Phiên bản consumer công bố Pact |
| Provider version | `a73d9e0` | Phiên bản implementation provider đã được kiểm tra |
| Pact content | Các request/response consumer cần | Nội dung hợp đồng cần so khớp |
| Verification result | PASS hoặc FAIL | Provider version có đáp ứng nội dung Pact tương ứng không |
| Branch | `main`, `feature/price-v2` | Nhánh phát triển của phiên bản |
| Environment | `staging`, `production` | Nơi phiên bản được triển khai |
| Deployment record | `catalog-service@a73d9e0` ở production | Sự kiện ghi nhận phiên bản đã triển khai |

Ví dụ:

```text
Consumer pacticipant: order-service
Consumer version:     c28f4b1
Provider pacticipant: catalog-service
Provider version:     b9182ca
Pact:                 GET /api/products/KB-42
Result:               PASS
```

Đây là một kết quả cụ thể: `catalog-service@b9182ca` đã verify hợp đồng do `order-service@c28f4b1` công bố. Nó **không khẳng định** catalog đáp ứng mọi hợp đồng trong tương lai hoặc mọi consumer version hiện có.

Một provider version có thể PASS với Pact cũ và FAIL với Pact mới. Điều này bình thường:

| Pact consumer | Provider `a73d9e0` | Provider `b9182ca` |
|---|---|---|
| Order phiên bản cũ, dùng `price` | PASS | PASS |
| Order phiên bản mới, dùng `priceMinor` | FAIL | PASS |

Tính tương thích là quan hệ giữa các phiên bản và nội dung hợp đồng, không phải thuộc tính “provider luôn đúng” hoặc “consumer luôn đúng”.

## 3. Chọn provider version sao cho truy xuất được build thật

### 3.1. Tiêu chí của một version đáng tin cậy

Một provider version tốt cần:

1. **Ổn định:** không đổi trong suốt vòng đời của cùng một artifact.
2. **Phân biệt được build:** hai artifact có khả năng khác nhau không nên dùng cùng một version.
3. **Truy xuất nguồn gốc:** biết commit, build ID và artifact được kiểm thử.
4. **Dùng thống nhất:** verification, release gate, deployment record cùng tham chiếu một version.
5. **Không phụ thuộc môi trường:** promote cùng artifact từ staging sang production vẫn giữ version.

Có thể dùng commit SHA nếu môi trường build bảo đảm artifact được tạo xác định từ commit đó. Nếu dependency, base image hoặc tham số build có thể thay đổi trong khi commit giữ nguyên, dùng build ID/digest hoặc version kết hợp để tránh đồng nhất hai artifact khác nhau.

Ví dụ:

```text
Git commit:         a73d9e0a7f2
CI build ID:        1042
Provider version:   a73d9e0a7f2-ci1042
Container digest:   sha256:<digest của image đã build>
Branch:             main
Target environment: staging
```

`Branch` và `environment` là metadata riêng; chúng không nên được dùng thay provider version.

### 3.2. Những version không phù hợp

Tránh công bố kết quả verification với:

- `latest`, vì tag này thay đổi khi build mới xuất hiện;
- `main` hoặc `develop`, vì nhiều commit cùng thuộc một branch;
- `local`, `unknown`, chuỗi rỗng, hoặc giá trị mặc định do thiếu biến CI;
- `1.0-SNAPSHOT` nếu nhiều artifact khác nhau sử dụng cùng một giá trị;
- build ID của một repository không phải provider đang kiểm tra;
- release version đã bị sử dụng lại cho artifact khác.

Một cấu hình sai điển hình:

```properties
pact.provider.version=latest
pact.verifier.publishResults=true
```

Nếu nhiều lần verify cùng một version `latest`, kết quả sẽ không còn mô tả chính xác build sắp triển khai. Có thể dùng tag Docker `latest` cho những workflow nhất định, nhưng bản ghi Pact cần một định danh provider version bất biến.

### 3.3. Build once, deploy the same artifact

Quy trình đáng tin cậy là build artifact một lần, verify artifact tương ứng và promote **chính artifact đó** đến môi trường đích. Nếu kiểm thử từ commit A nhưng deploy image được rebuild từ cùng commit với dependency thay đổi, bằng chứng verification có thể không còn đại diện cho thứ được triển khai.

Thông tin version nên xuất hiện nhất quán trong build metadata, tên image/tag bất biến, manifest triển khai và kết quả Pact Broker. Nếu CI dùng digest làm bằng chứng artifact, lưu mapping từ `pact.provider.version` tới digest đó.

## 4. Ví dụ Pact provider verification bằng JUnit Jupiter

Phía `order-service` có Pact yêu cầu `catalog-service` trả response khi gọi:

```http
GET /api/products/KB-42 HTTP/1.1
Accept: application/json
```

Với provider state `product KB-42 exists`, response phải phù hợp:

```json
{
  "sku": "KB-42",
  "priceMinor": 129000,
  "currency": "VND"
}
```

Provider JUnit Jupiter test có thể có cấu trúc:

```java
package com.example.catalog.contract;

import au.com.dius.pact.provider.junit5.HttpTestTarget;
import au.com.dius.pact.provider.junit5.PactVerificationContext;
import au.com.dius.pact.provider.junit5.PactVerificationInvocationContextProvider;
import au.com.dius.pact.provider.junitsupport.Provider;
import au.com.dius.pact.provider.junitsupport.State;
import au.com.dius.pact.provider.junitsupport.loader.PactBroker;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.TestTemplate;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;

@Provider("catalog-service")
@PactBroker
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class CatalogProviderPactTest {

    @LocalServerPort
    int port;

    @Autowired
    ProductFixture fixture;

    @BeforeEach
    void setTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }

    @State("product KB-42 exists")
    void existingProduct() {
        fixture.reset();
        fixture.addProduct("KB-42", 129000, "VND");
    }

    @State("product KB-99 does not exist")
    void missingProduct() {
        fixture.reset();
    }
}
```

Đây là ví dụ minh họa trên Spring Boot 3.x, giả định có `ProductFixture` do dự án tự viết. Dependency Pact provider JUnit Jupiter, Spring Boot Test và JUnit Platform cần được cấu hình trong ứng dụng. Với phiên bản Spring khác, package của `LocalServerPort` hoặc cách khởi chạy HTTP server có thể thay đổi.

Ý nghĩa từng thành phần:

- `@Provider("catalog-service")` phải trùng tên provider trong Pact. **Annotation này không phải provider version.**
- `@PactBroker` khai báo nguồn Pact là Broker; thông tin URL, token và selectors được cấu hình phù hợp trong môi trường chạy.
- `@SpringBootTest(RANDOM_PORT)` khởi động provider với HTTP layer thật; `@LocalServerPort` lấy port hiện tại.
- `@BeforeEach` gắn `HttpTestTarget` để Pact phát request vào server.
- `@TestTemplate` và `PactVerificationInvocationContextProvider` tạo các lượt xác minh cho từng interaction; `context.verifyInteraction()` thực hiện so khớp.
- `@State` chuẩn bị dữ liệu cần thiết cho Pact interaction, chẳng hạn tạo sản phẩm có SKU cụ thể.

Provider state phải tạo dữ liệu cô lập và có thể đọc được từ request HTTP. Khi JUnit và HTTP request chạy ở các transaction/thread khác nhau, fixture chưa commit có thể làm API trả `404`. Nếu cùng DB/test fixture được nhiều job dùng chung, tránh race condition và phụ thuộc thứ tự interaction.

## 5. Nguồn Pact ảnh hưởng đến công bố kết quả

Khi thử nghiệm cục bộ, có thể dùng Pact file do consumer test tạo:

```java
@Provider("catalog-service")
@PactFolder("src/test/resources/pacts")
class CatalogProviderPactTest {
    // JUnit target, template và state tương tự.
}
```

Cách này hữu ích để phát hiện mismatch sớm, nhưng không tự cung cấp provenance về consumer version đang triển khai. Khi mục tiêu là công bố verification result gắn đúng contract trên Pact Broker, provider CI thường chọn Pact trực tiếp từ Broker với `@PactBroker` và selectors phù hợp.

Hai khái niệm cần tách bạch:

1. **Lấy Pact ở đâu:** từ folder cục bộ hoặc Broker.
2. **Ghi result ở đâu:** Broker nhận verification result nếu Pact JVM được cấu hình publish và có đủ metadata, kết nối, quyền truy cập.

Không nên nghĩ rằng `@PactBroker` tự động bật publishing. Ngược lại, chỉ bật cờ publish khi dùng file Pact cục bộ cũng chưa bảo đảm kết quả liên kết chính xác tới Pact mà Broker quản lý.

## 6. Cấu hình hai thuộc tính cốt lõi

Với những phiên bản Pact JVM provider 4.x phổ biến, cấu hình publish verification result thường sử dụng:

```properties
pact.provider.version=<provider-version-bất-biến>
pact.verifier.publishResults=true
```

Trong đó:

- `pact.provider.version` nhận diện provider build vừa thực hiện verification.
- `pact.verifier.publishResults` bật cơ chế gửi kết quả xác minh lên Broker.
- Broker URL và credential giúp verifier lấy Pact và gửi result về nơi thích hợp.
- Branch/tag metadata và consumer version selectors được thêm khi quy trình cần quản lý các nhánh, phiên bản đang triển khai hoặc thay đổi đang phát triển.

Tên property và các khả năng cấu hình nâng cao phải được đối chiếu với **phiên bản Pact JVM thực sự được dùng**. Việc giữ một dependency version tương thích trong toàn dự án là điều kiện để cấu hình test có thể lặp lại.

### Không publish nếu thiếu version

Tại máy lập trình viên, có thể chạy Pact verification để thấy lỗi nhưng không công bố result chính thức. Một local run thiếu thông tin build không nên ghi result với version giả vào Broker.

Ngược lại, trong CI, nếu thiếu provider version hoặc không xác thực được nguồn version, quy trình nên **fail rõ ràng** ở bước chuẩn bị metadata thay vì âm thầm publish với `unknown`.

## 7. Đưa cấu hình vào Gradle Test JVM

Một cấu hình Gradle Groovy DSL minh họa:

```groovy
plugins {
    id 'java'
}

dependencies {
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    // Thay YOUR_PACT_VERSION bằng Pact JVM version đã chốt.
    testImplementation 'au.com.dius.pact.provider:junit5:YOUR_PACT_VERSION'
}

tasks.named('test', Test) {
    useJUnitPlatform()

    def brokerUrl = System.getenv('PACT_BROKER_URL')
    def brokerToken = System.getenv('PACT_BROKER_TOKEN')
    def providerVersion = System.getenv('PROVIDER_VERSION')
    def ciRun = System.getenv('CI') == 'true'

    if (brokerUrl) {
        systemProperty 'pactbroker.url', brokerUrl
    }
    if (brokerToken) {
        systemProperty 'pactbroker.auth.token', brokerToken
    }
    if (providerVersion) {
        systemProperty 'pact.provider.version', providerVersion
    }

    // Ví dụ: chỉ công bố khi chạy CI và có metadata đầy đủ.
    def publish = ciRun && providerVersion && brokerUrl && brokerToken
    systemProperty 'pact.verifier.publishResults', publish.toString()
}
```

`YOUR_PACT_VERSION` là placeholder cần thay bằng bản Pact JVM hợp với JDK, JUnit và Spring Boot của dự án. Nếu CI dùng cơ chế Broker authentication không phải token, điều kiện bật publish phải đổi phù hợp; không sử dụng điều kiện trong ví dụ như chính sách bắt buộc cho mọi môi trường.

**Tại sao cấu hình ở task `test`?** Gradle có JVM riêng và có thể fork JVM để chạy test. Truyền `-D...` cho Gradle launcher không đồng nghĩa mọi system property được forward vào test worker. `systemProperty` trên task `Test` giúp định tuyến thông tin đúng nơi Pact verifier chạy.

Ví dụ môi trường CI:

```text
PACT_BROKER_URL=https://broker.example.internal
PACT_BROKER_TOKEN=<secret lấy từ CI>
PROVIDER_VERSION=a73d9e0a7f2-ci1042
CI=true
```

Không commit token vào file Gradle, YAML pipeline hay source code. Secret manager của CI nên cung cấp token với phạm vi quyền phù hợp; tránh in thông tin xác thực trong log.

Với Maven, có thể dùng Maven Surefire/JUnit Platform và truyền những JVM system properties tương đương. Nguyên tắc quan trọng là **Pact verifier phải nhận đúng provider version tại thời điểm test chạy**, không phụ thuộc lựa chọn Gradle hay Maven.

## 8. Kiểm tra kết quả có thật sự được công bố

Mỗi lần provider verification thường đi qua các bước:

```mermaid
sequenceDiagram
    participant CI as Provider CI
    participant B as Pact Broker
    participant S as Provider state
    participant API as Spring Boot provider
    CI->>B: Fetch selected consumer Pact(s)
    B-->>CI: Interactions cần xác minh
    CI->>S: Setup provider state
    CI->>API: HTTP request theo Pact
    API-->>CI: Response thực
    CI->>CI: Verify matching rules
    CI->>B: Publish PASS/FAIL + provider version
    B-->>CI: Xác nhận lưu kết quả
```

Cần kiểm tra đủ **hai loại kết quả**:

- **Test result:** JUnit invocation đã chạy và Pact so khớp response thực.
- **Publication result:** Broker ghi nhận verification result cho đúng provider version và Pact tương ứng.

Có thể xảy ra các tình huống:

| JUnit verification | Publish Broker | Ý nghĩa |
|---|---|---|
| PASS | Thành công | Có bằng chứng tương thích đã được lưu cho version/Pact tương ứng |
| FAIL | Kết quả fail được công bố | Có bằng chứng không tương thích; cần xử lý |
| PASS | Publish thất bại | Test local thành công nhưng Broker chưa có record đáng tin cậy |
| Không chạy interaction | Không có result | Không có bằng chứng verification dù pipeline có thể vô tình xanh |
| PASS | Publish dưới version sai | Broker có record, nhưng nó không đại diện build sắp deploy |

Trong Pact, tùy phiên bản và cấu hình, verifier có thể publish cả verification thất bại để Broker biết một contract chưa tương thích. Một verification FAIL **không biến thành PASS** chỉ vì upload thành công.

Khi pipeline bị lỗi công bố vì Broker không truy cập được, thiếu quyền hoặc sai URL, không nên tiếp tục deploy với suy luận “JUnit đã xanh là đủ”. Release gate cần có chính sách rõ: yêu cầu Broker đã nhận kết quả cho tổ hợp cần triển khai.

### Tránh test chạy 0 interaction

JUnit có thể không chạy verification do tên provider sai, Pact Broker selector không trả về Pact, class test bị bỏ qua hoặc cấu hình JUnit Platform không đúng.

Hãy theo dõi số interaction được kiểm tra trong JUnit report/verifier output và xác nhận có các Pact được kỳ vọng. Một job trả exit code 0 nhưng không chạy interaction nào **không chứng minh tương thích**.

## 9. Chọn Pact nào: không chỉ hợp đồng ở nhánh mới nhất

Giả sử:

- `order-service@c28f4b1` đang chạy ở production và yêu cầu `price`.
- `order-service@e35a901` trong quá trình phát hành và yêu cầu `priceMinor`.
- `catalog-service@a73d9e0` chỉ có `price`.

Nếu provider pipeline chỉ chọn Pact từ nhánh `main` mới nhất, có thể bỏ qua consumer đang chạy với contract cũ. Nếu chỉ chọn các consumer đã triển khai, có thể chưa phát hiện yêu cầu mới mà consumer sắp phát hành cần.

Pact Broker hỗ trợ chọn consumer versions/Pacts theo branch, phiên bản đang deployed/released, hoặc các quy tắc phù hợp với khả năng của Broker/Pact JVM đang dùng. Một chính sách hợp lý cần làm rõ:

1. Consumer versions nào đang chạy ở môi trường đích?
2. Consumer versions nào sắp được phép triển khai?
3. Có consumer version cũ phải tiếp tục hỗ trợ trong thời gian chuyển tiếp không?
4. Có Pact đang phát triển được đưa vào verification qua WIP/pending policy không?
5. Nếu không có Pact được chọn, job sẽ báo lỗi hay có trường hợp hợp lệ cần ngoại lệ?

Không có một selector mặc định giải quyết mọi tình huống. Quan trọng là **hiểu và kiểm soát tập tương tác đã verify**, thay vì chỉ nhìn màu xanh của pipeline.

## 10. Ý nghĩa của PASS, FAIL và UNKNOWN

Pact Broker cung cấp bằng chứng theo tổ hợp Pact và provider version. Khi đánh giá khả năng triển khai, cần phân biệt:

| Trạng thái | Có nghĩa là gì? | Phản ứng phù hợp |
|---|---|---|
| PASS | Provider version đã verify thành công Pact được hỏi | Có thể dùng làm một phần chứng cứ cho release |
| FAIL | Đã verify nhưng phát hiện mismatch hoặc lỗi | Sửa behavior/fixture/contract theo quy trình rồi verify lại |
| UNKNOWN / thiếu result | Chưa có dữ liệu verification cho tổ hợp cần xét | Không tự suy ra PASS; xác định lý do thiếu và verify nếu cần |

**UNKNOWN không đồng nghĩa FAIL**, nhưng nếu quy trình phát hành yêu cầu bằng chứng tương thích, UNKNOWN cũng là lý do hợp lệ để chặn triển khai cho đến khi có result đúng.

Một Pact mới được consumer publish sau khi provider đã verify Pact cũ có thể cần verification mới. Không có khái niệm “provider đã pass một lần thì mọi Pact tương lai mặc nhiên pass”.

## 11. Từ result sang quyết định triển khai

Mục tiêu cuối là dùng dữ liệu Broker đánh giá version chuẩn bị triển khai với môi trường đích. Với Pact Broker CLI hỗ trợ environments, ví dụ kiểm tra provider version:

```bash
pact-broker can-i-deploy \
  --pacticipant catalog-service \
  --version a73d9e0a7f2-ci1042 \
  --to-environment production
```

Các đối số là ví dụ; tên `catalog-service`, version và environment phải trùng dữ liệu thực trong Broker. Pipeline dùng exit code để quyết định cho phép triển khai. Với kết quả FAIL hoặc chưa có bằng chứng tương thích theo chính sách hiện hành, cần chặn release và hiển thị nguyên nhân.

Khi đúng artifact đã deploy **thành công** tới production, ghi nhận deployment:

```bash
pact-broker record-deployment \
  --pacticipant catalog-service \
  --version a73d9e0a7f2-ci1042 \
  --environment production
```

`record-deployment` cho Broker biết version nào thực sự đang chạy tại một environment. Nó không thay thế provider verification: một version vừa deploy nhưng không có result phù hợp vẫn thiếu bằng chứng kiểm thử.

### Ghi nhận triển khai đúng thời điểm

Trình tự:

1. Publish Pact ở phía consumer.
2. Verify provider và publish result với provider version đúng.
3. Chạy `can-i-deploy` cho version sắp triển khai và environment đích.
4. Deploy **artifact đã verify**.
5. Khi deployment thực sự thành công, gọi `record-deployment`.
6. Nếu rollback, cập nhật dữ liệu deployment theo cơ chế và chính sách Broker đang dùng.

Không gọi `record-deployment` khi mới build xong, khi test pass hoặc khi đang chờ approve. Những sự kiện đó chưa chứng minh có một instance của phiên bản đó đã được triển khai thành công.

### Vì sao deployment record là một phần của contract testing?

Nếu consumer mới đã deploy ở production mà Broker không biết, lần `can-i-deploy` của provider có thể đánh giá nhầm tập consumer versions đang chạy. Để gate có ý nghĩa, cần giữ thông tin deployed versions cập nhật cho **cả consumer lẫn provider**.

## 12. Pending và WIP Pact có thể làm màu xanh dễ bị hiểu nhầm

Pact Broker có các cơ chế pending/WIP được dùng trong một số quy trình nhằm tạo điều kiện cho consumer đề xuất hợp đồng mới mà chưa lập tức làm mọi provider build bị chặn.

Khái niệm chính:

- **Pending Pact:** tùy chính sách và lịch sử tương thích, một verification chưa thành công với Pact mới có thể không làm provider pipeline thất bại ngay.
- **WIP Pact:** cho phép đưa thêm Pact đang phát triển vào tập xác minh theo quy tắc chọn phù hợp.
- **Verification result:** vẫn phải phản ánh đúng pass/fail của tương tác, không bị biến thành pass vì có pending policy.

Ví dụ, order mới cần `priceMinor` nhưng catalog hiện chỉ trả `price`. Provider pipeline có thể được phép tiếp tục trong một chế độ pending thích hợp; **điều đó không chứng minh order mới có thể deploy**. Consumer release gate vẫn cần kiểm tra tính tương thích với provider version đang chạy.

Do đó, đừng dùng duy nhất trạng thái thành công của provider pipeline để kết luận rằng **mọi Pact trong Broker đã pass**. Hãy kiểm tra các result thực tế và quyết định `can-i-deploy` của đúng version cần triển khai.

Cú pháp bật pending/WIP và các lựa chọn selector phụ thuộc phiên bản Pact JVM/Broker; khi triển khai, cần chốt chúng trong cấu hình CI và giải thích rõ cho người đọc report.

## 13. Ví dụ breaking change qua hai phiên bản provider

Giả sử consumer mới đổi sang field `priceMinor`, nhưng provider bản cũ trả:

```json
{
  "sku": "KB-42",
  "price": 129000,
  "currency": "VND"
}
```

Pact mới của consumer yêu cầu:

```json
{
  "sku": "KB-42",
  "priceMinor": 129000,
  "currency": "VND"
}
```

Khi verify:

- `catalog-service@a73d9e0` trả body cũ, kết quả FAIL với Pact mới.
- `catalog-service@b9182ca` thêm `priceMinor` nhưng vẫn giữ `price`, có thể PASS với cả consumer cũ và mới nếu các matching rules tương ứng được thỏa.

```mermaid
flowchart TD
    A["Provider a73d9e0"]
    B["Provider b9182ca"]
    C["Consumer Pact cũ: price"]
    D["Consumer Pact mới: priceMinor"]
    E["PASS"]
    F["FAIL"]
    G["PASS cho cả hai"]
    A --> C --> E
    A --> D --> F
    B --> G
```

Khi kết quả của cả hai provider versions được công bố đúng, Broker giúp release gate lựa chọn build phù hợp. Nếu mọi lần publish đều dùng version `latest`, các kết quả bị lẫn định danh và không còn phục vụ quyết định chính xác.

Cách xử lý breaking change không phải sửa tay Pact của consumer để phản ánh response mới của provider khi consumer chưa dùng được nó. Nên giữ response tương thích trong giai đoạn chuyển đổi, cập nhật consumer một cách có kiểm soát và verify những tổ hợp version sẽ thực sự triển khai.

## 14. Lỗi công bố result thường gặp

| Biểu hiện | Nguyên nhân thường gặp | Kiểm tra và hướng xử lý |
|---|---|---|
| JUnit xanh nhưng Broker không có result | Chưa bật publish, không dùng nguồn Broker, lỗi auth | Kiểm tra `pact.verifier.publishResults`, URL/token, log verifier |
| Result nằm dưới `unknown` | Biến CI chưa được truyền vào test JVM | Kiểm tra `PROVIDER_VERSION` và cấu hình `systemProperty` |
| Result có version A nhưng image deploy là B | Dùng sai commit, rebuild hoặc manifest sai | Đối chiếu artifact digest, commit, build ID |
| Test không verify interaction nào | Tên provider sai, selector trống, JUnit không phát hiện class | Đọc report và số interaction thực chạy |
| Result PASS cho Pact cũ, consumer mới bị lỗi | Provider chưa verify Pact mới, selector thiếu branch/version mới | Kiểm tra publication ở consumer và selectors |
| `401/403` khi publish | Broker token sai/hết hạn/thiếu quyền | Cấp lại secret và giới hạn scope |
| Timeout khi kết nối Broker | URL/proxy/TLS hoặc Broker chưa sẵn sàng | Kiểm tra network, trust store, khả năng retry có kiểm soát |
| `can-i-deploy` trả UNKNOWN | Thiếu verification result hoặc deployment record | Truy xuất đúng tổ hợp version/environment |
| CI xanh dù có pending mismatch | Chính sách pending cho phép provider pipeline xanh | Kiểm tra result và consumer release gate |
| Provider verification thất bại ngẫu nhiên | Provider state không cô lập hoặc data chưa commit | Sửa fixture, transaction và mức chạy song song |

Hai câu hỏi chẩn đoán hữu ích nhất là: **bài test đã chạy trên Pact nào?** và **kết quả đã được publish dưới provider version nào?** Câu trả lời giúp phân biệt lỗi behavior, lỗi chọn hợp đồng và lỗi metadata.

## 15. Giữ an toàn và độ tin cậy của quy trình

### Metadata phải đến từ CI đáng tin cậy

Lấy commit/build version từ checkout và quá trình build thực tế; tránh cho job tùy ý nhập tên một provider version đã tồn tại để ghi đè bằng chứng cho artifact khác.

### Token không xuất hiện trong log

Bí mật Broker đến từ CI secret store. Không commit token vào file properties hoặc script, không bật logging tiết lộ URL kèm credential và không in toàn bộ environment. Runner nên có quyền tối thiểu để đọc Pact và ghi kết quả cần thiết.

### Chặn im lặng khi không có Pact

Nếu provider được kỳ vọng hỗ trợ các consumer đang hoạt động mà selector tải về 0 interaction, pipeline cần báo tình huống đó rõ ràng. “Zero tests executed, exit code 0” không phải tín hiệu tương thích đáng tin cậy.

### Giữ provider state ổn định

Provider verification chỉ có giá trị nếu response phản ánh behavior thật của build được kiểm tra. State phải chuẩn bị dữ liệu có thể đọc được từ HTTP request, không dùng DB production, không phụ thuộc thứ tự interaction và không dựa vào mock làm thay toàn bộ endpoint.

### Cùng version khi promote môi trường

Bằng chứng từ staging vẫn ứng với cùng artifact được promote; môi trường mới được thể hiện bằng deployment record. Nếu artifact khác đi, cần version mới và verification tương ứng.

## 16. So sánh với Spring Cloud Contract

Cả Pact và Spring Cloud Contract đều có thể hỗ trợ kiểm thử ranh giới trong Java/Spring, nhưng cơ chế artifact và kết quả khác nhau.

| Khía cạnh | Pact JVM provider + Pact Broker | Spring Cloud Contract |
|---|---|---|
| Nguồn contract | Consumer tạo Pact; provider lấy từ file/Broker | Contract DSL thường được duy trì bên provider |
| Provider test | Pact verifier đọc và phát lại các tương tác | Plugin thường sinh bài test provider |
| Consumer-side test | Pact mock server và consumer test | Stub được sinh, có thể publish và chạy với Stub Runner |
| Bằng chứng phiên bản | Provider verification result gắn provider version/Pact trong Broker | Artifact/stub version và kết quả test theo chính sách CI |
| Release gate | Có thể dùng `can-i-deploy` và deployment records | Cần gate phù hợp với artifact/test do tổ chức quản lý |

Sinh stub thành công với Spring Cloud Contract không tự động tạo Pact verification result. Publish result vào Pact Broker cũng không tự sinh stub Spring Cloud Contract. Nếu một nhóm dùng cả hai công cụ, cần xác định nguồn hợp đồng chính và tránh các artifact không đồng bộ.

## 17. Checklist vận hành trước khi bật phát hành tự động

- [ ] Tên `@Provider` khớp đúng pacticipant mà consumer công bố.
- [ ] Pact provider verification chạy qua HTTP layer thực và có provider state ổn định.
- [ ] JUnit Jupiter đã chạy các interaction cần thiết; kiểm tra số test thực tế.
- [ ] Nguồn Pact là Broker đúng môi trường và selectors đúng consumer versions.
- [ ] CI tạo `PROVIDER_VERSION` bất biến từ build/commit/artifact cần verify.
- [ ] Gradle/Maven truyền `pact.provider.version` vào JVM của verifier.
- [ ] `pact.verifier.publishResults` chỉ bật khi có version hợp lệ và quyền Broker.
- [ ] Token/URL Broker lấy từ secret/environment tin cậy.
- [ ] Kết quả PASS/FAIL xuất hiện trong Broker dưới đúng provider version và Pact.
- [ ] Pipeline phân biệt PASS, FAIL và thiếu bằng chứng; không coi UNKNOWN là PASS.
- [ ] Trước deploy, chạy `can-i-deploy` cho đúng version và environment.
- [ ] Deploy đúng artifact đã verify; ghi nhận deployment chỉ sau khi thành công.
- [ ] Nếu dùng pending/WIP, người vận hành hiểu sự khác biệt giữa pipeline xanh và verification PASS.
- [ ] Có cách truy ngược kết quả verification về commit, build ID và artifact digest.

## 18. Bài tập suy luận

### A. Provider publish kết quả với `latest`

Hai commit provider khác nhau đã được verify nhưng đều dùng `pact.provider.version=latest`. Vì sao nguy hiểm?

**Giải thích:** Broker không phân biệt chắc chắn result nào thuộc build nào; khi deploy một artifact cụ thể, không có mapping đáng tin cậy tới verification của chính artifact đó. Cần thay bằng định danh version bất biến và bảo đảm version xuất hiện thống nhất ở test và deployment.

### B. 20 bài test provider pass nhưng `can-i-deploy` trả UNKNOWN

Có nên bỏ qua gate vì tất cả test xanh?

**Giải thích:** Không. Phải kiểm tra những Pact đã được chạy, xem result có công bố thành công dưới provider version đúng không, và Broker có biết consumer versions đang deploy ở môi trường đích không. Test xanh chỉ là một phần trong chuỗi chứng cứ.

### C. Consumer tạo Pact mới và provider đang dùng pending policy

Provider pipeline xanh nhưng verification với yêu cầu mới về `priceMinor` vẫn FAIL. Có thể deploy consumer mới chưa?

**Giải thích:** Chưa thể kết luận được triển khai an toàn. Pending có thể giảm tác động của Pact mới tới provider pipeline, nhưng không tạo ra bằng chứng tương thích. Consumer release gate cần kiểm tra phiên bản provider có khả năng đáp ứng Pact mới.

### D. Publish result thành công nhưng artifact đã rebuild

Provider verification dùng image A. Bước deploy tự rebuild image B từ cùng commit, với dependency khác một chút. Có thể dùng result của A cho B không?

**Giải thích:** Không nên mặc định. Kết quả gắn với behavior của build A; cần deploy chính artifact đã verify hoặc xác thực tính tương đương và tạo version/verification phù hợp nếu build thay đổi.

### E. Deployment đã thành công nhưng quên ghi `record-deployment`

Điều gì có thể xảy ra với lần phát hành sau?

**Giải thích:** Broker có thể không biết version provider thực sự đang chạy trong môi trường; `can-i-deploy` của một consumer sắp phát hành có thể đánh giá thiếu hoặc sai dữ liệu. Cần đồng bộ deployment record đúng lúc và có cơ chế xử lý rollback.

## Kết luận

**Gắn phiên bản provider** biến việc Pact verification chạy xanh thành bằng chứng truy xuất được đến **một build cụ thể**. **Công bố kết quả xác minh** đưa bằng chứng đó lên Pact Broker để các service và pipeline khác đánh giá khả năng tương thích theo những phiên bản thực sự liên quan.

Chuỗi thực hành cần nhớ là: consumer publish Pact → provider verify implementation thật → publish verification result cùng `pact.provider.version` bất biến → dùng `can-i-deploy` trước khi phát hành → deploy đúng artifact → ghi nhận deployment thành công. Thiếu version, thiếu result hoặc thiếu deployment record đều có thể làm một pipeline xanh không bảo vệ được hệ thống trước breaking change.

