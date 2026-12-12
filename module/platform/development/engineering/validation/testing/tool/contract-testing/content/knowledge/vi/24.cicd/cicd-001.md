# Pipeline consumer: kiểm thử, tạo hợp đồng và công bố đúng phiên bản

Trong **consumer-driven contract testing**, consumer pipeline có ba trách nhiệm: kiểm tra mã client bằng hợp đồng, tạo Pact artifact từ những interaction mà client thực sự sử dụng, và công bố artifact với **đúng application version cùng branch** lên Pact Broker. Pipeline hoàn tất ba bước này tạo ra một hợp đồng có thể truy nguyên; nó chưa tự chứng minh provider đã đáp ứng hợp đồng.

Với ứng dụng Java/Spring, consumer thường gọi API bằng WebClient, RestClient hoặc OpenFeign. Pact consumer test khởi động **mock server do Pact quản lý**, cấu hình client production trỏ vào mock server đó, rồi kiểm tra request mà client gửi và response mà client nhận. Khi test thành công, Pact ghi lại interaction thành file hợp đồng. CI publish file này lên Broker với định danh bất biến của bản consumer đã chạy test.

Điểm quyết định độ tin cậy là **version phải thuộc đúng source/build đã sinh Pact**. Dùng tên branch như `main` hoặc `latest` làm application version sẽ khiến nhiều lần build khác nhau dùng chung một nhãn. Dùng commit SHA hoặc build ID bất biến, đồng thời công bố branch ở metadata riêng, giúp provider chọn đúng hợp đồng và giúp các bước verification/deployment sau này truy lại được bằng chứng.

Bài này trình bày pipeline consumer từ đầu đến cuối: chuẩn bị dependency và test, viết interaction bằng Pact JVM/JUnit 5, kiểm tra HTTP client thật, quản lý Pact artifact, công bố lên Pact Broker, xử lý pull request và branch, quản lý credentials, sử dụng can-i-deploy ở đúng thời điểm, và điều tra lỗi CI. Phạm vi là thực hành contract testing trong Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract, với trọng tâm **consumer test → Pact artifact → publish versioned contract → deployment gate**.

## 1. Consumer pipeline tạo ra bằng chứng gì?

Một consumer pipeline có thể chạy nhiều loại kiểm thử, nhưng cần phân biệt kết quả:

| Bước | Điều được chứng minh | Điều chưa được chứng minh |
|---|---|---|
| Unit test | Logic nhỏ của consumer hoạt động theo test | HTTP request thực tế có khớp provider contract không |
| Pact consumer test | Client consumer gửi request và xử lý response mẫu đúng interaction đã khai báo | Provider thật đã triển khai response đó |
| Pact artifact generation | Interaction đã được ghi thành contract file | Artifact đã được provider xác minh |
| Publish lên Pact Broker | Broker đã nhận contract gắn với consumer version | Provider tương thích |
| Provider verification | Provider version cụ thể đáp ứng pact được chọn | Version ấy đã được deploy |
| can-i-deploy | Broker có đủ bằng chứng tương thích cho version/environment được hỏi | Security, performance, migration hoặc runtime health |
| Deployment record | Version đã được triển khai vào environment theo workflow ghi nhận | Tất cả contract chưa được publish đều đã được kiểm tra |

**Consumer pipeline chịu trách nhiệm mô tả nhu cầu của consumer một cách trung thực.** Nó không nên tự tạo kết quả provider verification hoặc đánh dấu deployment trước khi thực tế triển khai.

~~~mermaid
flowchart TD
  A["Checkout consumer source<br/>commit C"] --> B["Resolve pinned dependencies"]
  B --> C["Run unit tests"]
  C --> D["Run Pact consumer tests"]
  D --> E["Client production gọi Pact mock server"]
  E --> F["Generate Pact artifact"]
  F --> G["Validate output + attach provenance"]
  G --> H["Publish Pact to Broker<br/>consumer version + branch"]
  H --> I["Provider verification workflow"]
  I --> J["Can-I-Deploy for target environment"]
  J --> K["Deploy exact consumer artifact"]
  K --> L["Record deployment after success"]
~~~

Trong thực tế, provider verification có thể được kích hoạt bằng webhook khi Pact mới được publish, hoặc chạy trong provider pipeline. Consumer pipeline cần lưu artifact và biết kết quả verification đã có hay chưa trước khi cho phép deploy vào môi trường đích.

## 2. Danh tính consumer, version và branch

Pact Broker nhận diện ứng dụng bằng **participant name** và **application version**. Branch là metadata bổ sung giúp Broker hiểu version đến từ dòng phát triển nào.

| Thuộc tính | Giá trị minh họa | Ý nghĩa |
|---|---|---|
| Consumer participant | `checkout-service` | Tên consumer thống nhất trong Pact |
| Application version | `7d21f0c6...` | Commit SHA đầy đủ của source đã build |
| Branch | `feature/payment-status` | Nhánh source đã sinh Pact |
| Build ID | `ci-1842-attempt-1` | Truy vết lần chạy pipeline |
| Artifact digest | `sha256:...` | Nhận diện chính xác image/JAR nếu đã đóng gói |
| Pact content version | Hash của nội dung pact | Nhận diện nội dung hợp đồng; khác application version |

### 2.1. Application version phải bất biến

Các lựa chọn thường dùng:

- **Git commit SHA đầy đủ:** phù hợp khi một commit tạo ra một kết quả contract xác định.
- **Build ID duy nhất:** phù hợp khi một commit có thể được build với dependency/configuration khác nhau hoặc cần phân biệt các lần build.
- **Release version bất biến:** có thể dùng nếu tag/artifact không bị ghi đè và ánh xạ được tới source commit.

Không dùng `main`, `develop`, `latest`, `SNAPSHOT` tái sử dụng hoặc timestamp đơn độc làm application version. Chúng không nhận diện duy nhất một bản consumer.

Nếu pipeline kiểm tra một merge commit tổng hợp cho pull request, version nên nhận diện **commit thực sự được checkout và test**. Branch metadata vẫn có thể là branch nguồn của pull request. Cần lưu cả SHA của merge result và SHA của source branch nếu pipeline cần giải thích provenance.

### 2.2. Branch không thay thế version

Một branch có thể di chuyển qua nhiều commit:

~~~text
main
  ├── commit C100 -> Pact H1
  ├── commit C101 -> Pact H2
  └── commit C102 -> Pact H3
~~~

Mỗi application version phải riêng biệt. Branch `main` giúp selectors tìm các version liên quan; nó không nói chính xác version nào đã tạo pact.

### 2.3. Cùng một commit nhưng build khác nhau

Nếu cùng commit tạo ra hai Pact artifacts khác nhau do test không xác định, dependency mutable hoặc cấu hình khác, trước hết cần xử lý tính không tái lập. Nếu hai build thật sự có thể tạo hành vi consumer khác nhau, không nên gắn cả hai vào cùng một application version như thể chúng tương đương. Ghi build ID riêng và giữ artifact digest/provenance.

## 3. Consumer test phải chạy client production

Pact consumer test không phải bài kiểm tra chỉ xác nhận JSON mẫu hợp lệ. Nó cần gọi **HTTP client mà ứng dụng thực sự sử dụng**. Ví dụ checkout-service có class client:

~~~java
@Component
class OrderClient {
    private final WebClient webClient;

    OrderClient(WebClient.Builder builder,
                @Value("${orders.base-url}") String baseUrl) {
        this.webClient = builder.baseUrl(baseUrl).build();
    }

    Mono<OrderView> getOrder(String orderId) {
        return webClient.get()
            .uri("/v1/orders/{id}", orderId)
            .accept(MediaType.APPLICATION_JSON)
            .retrieve()
            .bodyToMono(OrderView.class);
    }
}
~~~

`OrderView` là DTO của consumer. Client này được dùng trong production và có thể được cấu hình base URL bằng property. Trong Pact test, chỉ base URL được trỏ sang mock server; cách tạo request, headers, serialization và response deserialization vẫn là code client thật.

Nếu test tự tạo một WebClient mới hoàn toàn khác cấu hình production, nó có thể bỏ qua filter, authentication header, codec hoặc error mapping mà client thật sử dụng. Tốt nhất inject bean client/application service đã cấu hình, chỉ override endpoint bằng URL do Pact mock server cấp.

## 4. Khai báo Pact interaction với Pact JVM và JUnit 5

Một Pact consumer test mô tả provider name, consumer name, provider state, request và response mẫu. Ví dụ HTTP interaction:

~~~java
@ExtendWith(PactConsumerTestExt.class)
class OrderClientPactTest {

    @Pact(consumer = "checkout-service",
          provider = "order-service")
    RequestResponsePact paidOrder(PactDslWithProvider builder) {
        return builder
            .given("order ORD-42 is paid")
            .uponReceiving("a request for a paid order")
            .method("GET")
            .path("/v1/orders/ORD-42")
            .headers(Map.of("Accept", "application/json"))
            .willRespondWith()
            .status(200)
            .headers(Map.of("Content-Type", "application/json"))
            .body(new PactDslJsonBody()
                .stringType("orderId", "ORD-42")
                .stringValue("status", "PAID")
                .integerType("totalCents", 125000))
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "paidOrder")
    void clientReadsPaidOrder(MockServer mockServer) {
        WebClient.Builder builder = WebClient.builder()
            .baseUrl(mockServer.getUrl());

        OrderClient client = new OrderClient(
            builder, mockServer.getUrl());

        StepVerifier.create(client.getOrder("ORD-42"))
            .assertNext(order -> {
                assertThat(order.orderId()).isEqualTo("ORD-42");
                assertThat(order.status()).isEqualTo("PAID");
            })
            .verifyComplete();
    }
}
~~~

Đây là ví dụ cấu trúc với Pact JVM consumer JUnit 5; constructor, package import, cách khởi tạo bean và API DSL cụ thể cần khớp phiên bản dependency đang khóa. Nếu `OrderClient` được quản lý bởi Spring, có thể dùng `@SpringBootTest` và cấu hình property động để inject URL của mock server thay vì tự tạo client trong method.

### 4.1. Request matcher bảo vệ đúng nhu cầu consumer

Trong ví dụ:

- Method GET và path /v1/orders/ORD-42 là request mà client phải gửi.
- Accept application/json là header client gửi và provider cần hiểu.
- Response status 200 là nhánh thành công.
- Content-Type application/json giúp client chọn JSON decoder.
- orderId là string, status cần đúng PAID, totalCents là số nguyên.

Không nên exact-match mọi giá trị nếu consumer chỉ cần kiểu. Ví dụ orderId có thể khác theo từng lần gọi, nên matcher kiểu string phù hợp hơn. Nhưng status PAID có thể mang ý nghĩa nghiệp vụ mà consumer cần chính xác, vì vậy matcher exact có ích.

### 4.2. Interaction phải xuất phát từ hành vi client

Đừng thêm một Pact interaction chỉ vì provider có endpoint. Hãy hỏi:

1. Consumer thực sự gọi endpoint nào?
2. Client gửi những header nào?
3. Consumer đọc những response field nào?
4. Consumer có rẽ nhánh theo status hoặc error code không?
5. Có query parameter, pagination, conditional header hoặc authentication nào client dựa vào không?

Contract quá rộng làm provider bị khóa vào chi tiết consumer không dùng. Contract quá lỏng lại bỏ sót breaking change. Pact consumer test là nơi thể hiện nhu cầu thực tế của client.

## 5. Kiểm tra error path và status/header trong cùng consumer pipeline

Consumer pipeline cần chạy cả trường hợp thành công lẫn lỗi mà client xử lý. Ví dụ consumer map 404 thành OrderNotFoundException:

~~~java
@Pact(consumer = "checkout-service",
      provider = "order-service")
RequestResponsePact missingOrder(PactDslWithProvider builder) {
    return builder
        .given("order ORD-404 does not exist")
        .uponReceiving("a request for a missing order")
        .method("GET")
        .path("/v1/orders/ORD-404")
        .willRespondWith()
        .status(404)
        .headers(Map.of("Content-Type", "application/problem+json"))
        .body(new PactDslJsonBody()
            .stringValue("code", "ORDER_NOT_FOUND")
            .integerValue("status", 404))
        .toPact();
}
~~~

Consumer test phải gọi client thật và assert exception/error mapping mà ứng dụng mong đợi. Nếu client dựa vào Retry-After, Location hoặc ETag, cần interaction kiểm tra những header đó. Không đưa header hạ tầng mà consumer không dùng vào pact chỉ để mô tả toàn bộ response.

### 5.1. Consumer contract không phải test provider state

`given("order ORD-42 is paid")` mô tả điều kiện mà provider phải chuẩn bị khi verification. Consumer test không cần truy cập database provider để tạo order. Nó sử dụng mock server và response mẫu để kiểm tra hành vi client.

Provider verification sẽ triển khai state handler ở phía provider. Hai bên có trách nhiệm khác nhau; không để consumer pipeline kết nối vào database provider hoặc staging chỉ để chuẩn bị state.

## 6. Dependency và cấu hình build Java

Với Maven, Pact consumer JUnit 5 dependency thường nằm ở test scope. Ví dụ:

~~~xml
<dependencies>
    <dependency>
        <groupId>au.com.dius.pact.consumer</groupId>
        <artifactId>junit5</artifactId>
        <version>${pact.version}</version>
        <scope>test</scope>
    </dependency>

    <dependency>
        <groupId>io.projectreactor</groupId>
        <artifactId>reactor-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

`pact.version` là placeholder. Pin một version Pact JVM tương thích với Java, JUnit, Spring và Pact Specification mà dự án sử dụng; không để dependency động resolve version khác giữa local và CI. Nếu dự án dùng dependency management/BOM phù hợp, quản lý version tập trung thay vì khai báo rải rác.

Với Gradle:

~~~kotlin
dependencies {
    testImplementation("au.com.dius.pact.consumer:junit5:<pact-version>")
    testImplementation("io.projectreactor:reactor-test")
}

tasks.test {
    useJUnitPlatform()
}
~~~

Tên artifact và cấu hình có thể thay đổi theo dòng Pact JVM. Đối chiếu hướng dẫn đúng version, nhất là khi chuyển từ JUnit 4 sang JUnit 5 hoặc thay đổi Pact Specification.

### 6.1. Thư mục Pact output

Chọn một output directory rõ ràng để CI có thể kiểm tra và publish:

~~~text
Maven:  target/pacts/
Gradle: build/pacts/
~~~

Đường dẫn thực tế tùy Pact JVM configuration và build tool. Cần cấu hình hoặc xác nhận thư mục mà test thực sự sinh file; không publish một thư mục rỗng hoặc một thư mục còn Pact cũ từ build trước.

## 7. Các bước consumer pipeline theo thứ tự

| Bước | Việc thực hiện | Điều kiện tiếp tục |
|---|---|---|
| 1. Checkout | Lấy đúng commit/merge result cần test | Ghi nhận SHA và branch |
| 2. Setup | Cài JDK/Maven hoặc Gradle theo wrapper | Toolchain đúng |
| 3. Resolve | Tải dependency đã pin | Không resolve version mutable |
| 4. Unit tests | Kiểm tra logic nhỏ | Pass |
| 5. Pact tests | Client production gọi Pact mock server | Interaction tests pass |
| 6. Collect | Thu Pact files, test reports và build metadata | File không rỗng, thuộc run hiện tại |
| 7. Publish | Gửi Pact lên Broker | Broker xác nhận nhận artifact |
| 8. Verify coordination | Chờ hoặc nhận provider verification theo workflow | Có kết quả cần thiết cho deployment gate |
| 9. Can-I-Deploy | Kiểm tra version tới environment đích | Success |
| 10. Deploy | Promote đúng consumer artifact | Rollout thành công |
| 11. Record | Ghi deployment version vào Broker | Chỉ ghi sau khi deploy thật |

### 7.1. Không publish nếu Pact test fail

Nếu consumer test fail, Pact artifact của build đó không đại diện cho một test run thành công. Pipeline nên dừng trước bước publish hoặc đánh dấu job thất bại rõ ràng. Không publish một Pact cũ lấy từ cache chỉ để có output.

Một số tổ chức vẫn lưu artifact debug khi test fail để điều tra, nhưng phải phân biệt file debug với Pact được publish làm contract chính thức. Không để pipeline tự động publish file không được tạo bởi run hiện tại.

### 7.2. Kiểm tra Pact artifact trước khi publish

Nên xác nhận:

- Có file pact tương ứng consumer/provider dự kiến.
- File thuộc đúng test run và commit.
- Nội dung JSON hợp lệ theo tooling đang dùng.
- Không có token/PII hoặc dữ liệu production.
- Không có pact stale từ cache.
- Số lượng interaction phù hợp với suite.
- Build version/branch metadata đã được xác định trước khi publish.

Việc kiểm tra file tồn tại không thay thế consumer test. Nó chỉ ngăn publish nhầm artifact hoặc publish một thư mục rỗng.

## 8. Xác định version và branch trong CI

Trước khi chạy test, pipeline nên tính một lần:

~~~text
APPLICATION_VERSION = full Git SHA hoặc immutable build ID
CONSUMER_BRANCH     = branch thực tế của source
BUILD_ID            = CI run identifier
ARTIFACT_DIGEST     = digest của artifact nếu có
~~~

Các giá trị này được truyền cho các bước sau. Không đọc lại `main` ở thời điểm publish để suy version, vì branch có thể đã di chuyển trong lúc job chạy.

### 8.1. Pull request

Pull request có thể được test trên merge commit tổng hợp. Nếu version là SHA của merge result, hãy dùng đúng SHA mà CI checkout. Branch metadata có thể là source branch của PR. Ghi rõ hai giá trị trong build report để biết Pact được sinh từ merge result nào và branch nào.

Với fork PR không được cấp Broker token, vẫn có thể chạy consumer Pact tests và lưu Pact artifact/test report trong CI. Publish chỉ được thực hiện trong workflow có quyền secrets phù hợp. Không nên cấp write token rộng cho mã PR không tin cậy chỉ để publish pact.

### 8.2. Main và release branch

Publish Pact từ branch chính và các branch cần provider xác minh. Broker có thể dùng branch metadata để chọn pact mới nhất trên main, WIP pacts hoặc các phiên bản liên quan. Đảm bảo branch được khai báo đúng và main branch trong Broker được cấu hình nhất quán.

Release tag là metadata release; nó không thay application version bất biến nếu tag có thể bị di chuyển. Dùng commit/build ID làm version, lưu tag riêng nếu cần.

## 9. Công bố Pact lên Pact Broker

Sau khi consumer tests pass và Pact files được thu thập, consumer pipeline publish artifact.

Ví dụ dùng Pact Broker CLI:

~~~bash
pact-broker publish ./target/pacts --consumer-app-version "$APPLICATION_VERSION" --branch "$CONSUMER_BRANCH" --broker-base-url "$PACT_BROKER_BASE_URL" --broker-token "$PACT_BROKER_TOKEN"
~~~

Đường dẫn `./target/pacts` là ví dụ Maven; Gradle có thể dùng `./build/pacts` hoặc thư mục được cấu hình. Tên option và authentication cần khớp phiên bản Pact Broker CLI. Nếu dùng plugin Maven/Gradle để publish, giữ nguyên ngữ nghĩa: **consumer participant + version bất biến + branch metadata + pact artifacts từ đúng run**.

### 9.1. Publish không đồng nghĩa provider đã verify

Sau lệnh publish:

- Pact Broker biết consumer version đã công bố hợp đồng.
- Provider pipeline có thể được kích hoạt để verify pact.
- Verification result có thể chưa có hoặc đang pending.
- Consumer chưa được tự động deploy vào production chỉ vì publish thành công.

Nếu có webhook contract-requiring-verification-published, provider workflow sẽ nhận sự kiện và chạy verification. Nếu không có webhook, provider pipeline hoặc lịch chạy phải chọn các pact phù hợp.

### 9.2. Không ghi deployment ở bước publish

Consumer publish pact trước hoặc sau build, nhưng chỉ **record-deployment** sau khi ứng dụng thực sự được triển khai thành công. Một consumer version có thể publish contract nhưng không bao giờ deploy; Broker cần phân biệt artifact đã publish với version đang chạy trong environment.

## 10. Credentials và bảo mật trong consumer CI

Pact Broker token là secret. Quy tắc:

- Lưu token trong CI secret store, không trong POM, Gradle file, YAML workflow hoặc Pact file.
- Dùng token có quyền publish cần thiết cho consumer participant; tránh token admin dùng chung nếu không cần.
- Không echo token hoặc in toàn bộ environment variables.
- Che giá trị secret trong log; tránh đặt token trong command line nếu CI có thể ghi lệnh đầy đủ vào log.
- Dùng HTTPS cho Broker.
- Luân chuyển token theo policy và thu hồi token cũ.
- Không đưa authorization header thật vào Pact artifact.
- Với fork PR, không cấp write token cho code không tin cậy.

Ví dụ cấu hình environment:

~~~text
PACT_BROKER_BASE_URL = https://pact.example.internal
PACT_BROKER_TOKEN    = injected by CI secret store
APPLICATION_VERSION  = immutable commit/build ID
CONSUMER_BRANCH      = source branch name
~~~

Các giá trị trên là placeholder, không phải endpoint hay credential thực tế.

Nếu publish thất bại vì token hết hạn hoặc Broker không truy cập được, pipeline phải báo lỗi publish rõ ràng. Không đánh dấu job hoàn tất contract workflow trong khi Broker chưa nhận Pact.

## 11. Ví dụ workflow CI tổng quát

Workflow minh họa dùng Maven Wrapper. Tên biến branch/version cần được ánh xạ từ CI provider cụ thể:

~~~yaml
name: consumer-contract

on:
  pull_request:
  push:
    branches: [main, "release/**"]

jobs:
  pact-consumer:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "21"
          cache: maven

      - name: Run consumer and Pact tests
        run: ./mvnw -B clean verify

      - name: Publish Pact
        if: github.event_name == 'push'
        env:
          PACT_BROKER_BASE_URL: secret-store-value
          PACT_BROKER_TOKEN: secret-store-token
          APPLICATION_VERSION: checked-out-commit-sha
          CONSUMER_BRANCH: source-branch-name
        run: |
          pact-broker publish ./target/pacts --consumer-app-version "$APPLICATION_VERSION" --branch "$CONSUMER_BRANCH" --broker-base-url "$PACT_BROKER_BASE_URL" --broker-token "$PACT_BROKER_TOKEN"
~~~

Đây là ví dụ khung GitHub Actions, cần bổ sung policy thực tế cho fork PR, merge refs, permissions, tool installation và đường dẫn Pact output. Trong workflow PR, SHA có thể là merge commit; nếu branch metadata cần source branch, dùng context phù hợp cho PR thay vì luôn lấy ref của merge. Điều quan trọng là version phải trỏ đúng commit được build và branch metadata phải là branch của consumer.

Không nên cài Pact Broker CLI không pin version trong pipeline phát hành. Hãy pin tool version hoặc dùng image/toolchain được quản lý, để cú pháp publish và hành vi không thay đổi ngoài dự kiến.

## 12. Consumer pipeline và provider verification phối hợp ra sao?

Hai pipeline có thể độc lập:

~~~mermaid
sequenceDiagram
  participant CC as Consumer CI
  participant BR as Pact Broker
  participant PC as Provider CI

  CC->>CC: Run client Pact tests
  CC->>CC: Generate Pact artifact
  CC->>BR: Publish Pact + consumer version/branch
  BR-->>PC: Webhook hoặc pact được chọn trong provider build
  PC->>BR: Fetch pact(s)
  PC->>PC: Verify provider implementation
  PC->>BR: Publish result + provider version/branch
  CC->>BR: can-i-deploy consumer version?
  BR-->>CC: Compatibility result
  CC->>CC: Deploy hoặc block
~~~

Consumer pipeline không cần đợi provider verification trong mọi loại build. PR build có thể chỉ cần feedback nhanh từ consumer tests và publish khi được phép. Nhưng **deployment gate** phải có đủ verification result cho các provider versions liên quan ở environment đích.

Nếu provider verification chạy bất đồng bộ sau khi consumer publish, có thể dùng một bước promotion riêng để chờ kết quả hoặc chạy can-i-deploy trước deploy. Không dùng sleep cố định rồi giả định kết quả đã xuất hiện; truy vấn Broker và xử lý trạng thái chưa đủ bằng chứng.

## 13. can-i-deploy trong consumer deployment pipeline

Trước khi deploy consumer version C102 vào production, pipeline cần kiểm tra provider versions đang được ghi nhận trong production có tương thích với pact của C102 hay không.

Ví dụ:

~~~bash
pact-broker can-i-deploy --pacticipant checkout-service --version "$APPLICATION_VERSION" --to-environment production --broker-base-url "$PACT_BROKER_BASE_URL" --broker-token "$PACT_BROKER_TOKEN"
~~~

Cú pháp tùy Pact Broker CLI version. Cần bảo đảm:

- Pact của đúng consumer version đã publish.
- Provider verification result đã được publish.
- Provider deployment records phản ánh version đang chạy trong production.
- Participant names và environment thống nhất.
- Pipeline kiểm tra exit code và output theo CLI version.

**Không chạy can-i-deploy ngay sau publish rồi mặc định nó phải pass.** Provider có thể chưa verify pact mới; lúc đó kết quả unknown/not deployable là đúng. Consumer pipeline cần chờ provider workflow hoặc dừng promotion cho tới khi có bằng chứng.

### 13.1. Phân biệt kết quả

| Kết quả | Hành động |
|---|---|
| Compatible / success | Có thể qua contract gate; vẫn cần các gate phát hành khác |
| Not compatible / failure | Dừng deploy và xem pact/verification mismatch |
| Unknown / thiếu dữ liệu | Dừng hoặc yêu cầu xử lý ngoại lệ có audit; không coi là pass |
| Broker/CLI/network error | Retry có giới hạn hoặc dừng gate; không biến lỗi hạ tầng thành compatibility success |

Đừng dùng continue-on-error cho mọi trạng thái. Nếu tổ chức có manual override, phải lưu version, environment, artifact digest, người phê duyệt, lý do và thời hạn.

### 13.2. Record deployment sau rollout

Sau khi consumer artifact được triển khai thành công, pipeline có thể ghi:

~~~bash
pact-broker record-deployment --pacticipant checkout-service --version "$APPLICATION_VERSION" --environment production --broker-base-url "$PACT_BROKER_BASE_URL" --broker-token "$PACT_BROKER_TOKEN"
~~~

Không record deployment khi chỉ mới build hoặc publish pact. Nếu rollout thất bại hoặc rollback, cập nhật dữ liệu Broker theo trạng thái triển khai thực tế và semantics của workflow đang dùng.

## 14. Tổ chức branch và selectors cho consumer

Consumer có thể có main, release và feature branches. Mỗi branch tạo Pact version riêng; provider cần chọn đúng tập hợp theo chính sách.

| Branch | Có nên publish? | Mục đích |
|---|---|---|
| Main | Thường có | Contract mới nhất của dòng phát triển chính |
| Release branch | Theo policy | Hợp đồng của bản chuẩn bị phát hành |
| Feature branch | Khi provider cần feedback sớm | Cho phép provider verify thay đổi đang phát triển |
| Fork PR | Tùy quyền secrets | Chạy test; publish chỉ trong workflow đáng tin |
| Local developer branch | Thường không publish tự động lên Broker dùng chung | Tránh làm nhiễu dữ liệu và version records |

Provider selectors có thể chọn main branch, deployed/released versions hoặc WIP pacts tùy cấu hình. Consumer pipeline cần công bố branch metadata đúng để Broker chọn được version. Không dùng branch name làm version; không publish mọi local build lên Broker production nếu không có mục tiêu rõ.

### 14.1. Khi đổi tên branch hoặc participant

Đổi branch name cần cập nhật metadata và cấu hình main branch trên Broker. Đổi consumer participant name là thay đổi lớn hơn: Pact cũ và mới có thể được xem như hai participant khác nhau. Cần có kế hoạch chuyển tiếp, selectors và deployment records; không đổi tên trong code rồi kỳ vọng Broker tự nối lịch sử.

## 15. Tích hợp Spring Cloud Contract trong cùng hệ sinh thái

Một tổ chức có thể dùng Pact cho một số consumer-driven HTTP interactions và **Spring Cloud Contract (SCC)** cho contract khác. Consumer pipeline SCC thường tải stub artifact được provider tạo từ contract DSL, chạy Stub Runner và kiểm tra client thật.

| Nội dung | Pact consumer pipeline | SCC consumer pipeline |
|---|---|---|
| Nguồn contract | Consumer test tạo Pact | Contract DSL/artifact được quản lý theo SCC |
| Mock/stub | Pact mock server | Stub Runner và stub mappings |
| Artifact publication | Pact Broker publish Pact theo consumer version | Maven repository publish stub artifact theo version |
| Provider verification | Provider Pact verifier | Generated provider tests từ SCC plugin |
| Deployment gate | Pact Broker can-i-deploy | CI governance tương ứng với nguồn contract/artifact |

Không publish SCC stub như thể nó là Pact artifact. Không coi việc consumer test với Stub Runner pass là provider verification đã có trong Pact Broker. Nếu dùng cả hai, phải giữ provenance và versioning riêng cho từng workflow.

## 16. Cấu trúc pipeline theo môi trường

Có thể chia thành ba cấp:

**Pull request pipeline**
- Checkout merge result hoặc source revision đã chọn.
- Chạy unit tests và Pact consumer tests.
- Lưu Pact/test reports làm artifact của job.
- Không cấp Broker write token cho fork không tin cậy.
- Có thể publish Pact khi policy và quyền truy cập cho phép.

**Main/release pipeline**
- Build từ commit xác định.
- Chạy đầy đủ test và tạo Pact.
- Publish Pact với immutable version và branch metadata.
- Kích hoạt hoặc chờ provider verification.
- Chạy can-i-deploy trước khi deploy environment.
- Promote đúng consumer artifact đã test.
- Record deployment sau khi rollout thành công.

**Scheduled/reconciliation pipeline**
- Có thể kiểm tra các version/branch cần được publish hoặc dọn theo retention policy.
- Đối chiếu deployment records với runtime inventory.
- Không tự ý thay application version hoặc xóa deployment records để làm gate xanh.

Không nhất thiết mọi dự án phải có ba workflow riêng. Điều quan trọng là PR feedback, contract publication, deployment gate và deployment record có trách nhiệm rõ ràng.

## 17. Chẩn đoán lỗi consumer pipeline

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Consumer test pass nhưng không có Pact file | Pact method không được chọn hoặc output path khác | Kiểm tra JUnit invocation và Pact output directory |
| Pact file cũ được publish | Build cache hoặc thư mục output không được làm sạch | Publish artifact sinh từ đúng run |
| Pact publish bị 401/403 | Token sai/hết hạn/quyền participant thiếu | Kiểm tra CI secret và Broker permissions |
| Publish thành công nhưng provider không verify | Webhook/selector/provider pipeline chưa chạy | Kiểm tra provider workflow và pact selection |
| Can-I-Deploy báo unknown | Chưa có provider verification hoặc deployment records | Chờ/bổ sung đúng bằng chứng |
| Can-I-Deploy fail | Có provider mismatch với version liên quan | Đọc Matrix và interaction mismatch |
| Provider verify nhầm pact branch | Consumer branch metadata sai hoặc selector sai | Kiểm tra branch được publish |
| Cùng version có nhiều Pact khác nhau | Version mutable hoặc test không deterministic | Dùng SHA/build ID và làm ổn định test |
| Local pass, CI fail | JDK, dependency, timezone, env hoặc mock server khác | Pin toolchain và cấu hình test rõ |
| PR fork không publish | Secret không được cấp theo policy | Lưu artifact, publish từ trusted workflow |
| Test không gọi client production | Test dựng HTTP request riêng | Inject application client thật |
| Job xanh dù không chạy test | Test bị skip hoặc test count bằng 0 | Kiểm tra Surefire/Gradle test report |
| Consumer deploy trước provider verify | Gate không đợi kết quả Broker | Chạy can-i-deploy trước promotion |
| Broker token xuất hiện trong log | Command/env bị in hoặc debug verbose | Mask secret, giảm log, rotate token nếu lộ |

### 17.1. Khi Pact test pass nhưng provider mismatch

Đây không phải mâu thuẫn. Consumer test chỉ xác nhận client khớp với **mock response do consumer định nghĩa**. Provider verification mới xác nhận provider implementation thực tế trả response tương thích.

Nếu provider verification fail:
1. Đọc interaction và mismatch cụ thể.
2. Xác định consumer có thực sự phụ thuộc field/status/header ấy không.
3. Nếu contract đúng, provider cần sửa implementation.
4. Nếu consumer expectation sai, cập nhật client và Pact consumer test.
5. Publish Pact mới với consumer version mới.
6. Chạy lại provider verification và deployment gate.

Không sửa Pact artifact trực tiếp trên Broker để làm kết quả xanh; sửa source consumer test rồi publish version hợp lệ.

## 18. Checklist review consumer pipeline

### Test
- [ ] Consumer Pact tests chạy trong JUnit/Test engine mà dự án đã pin.
- [ ] Test gọi client production (WebClient/RestClient/Feign), không tạo request thủ công thay thế client.
- [ ] Mock server URL được inject đúng và không gọi staging/production.
- [ ] Có interaction cho happy path và các error/status/header mà consumer dùng.
- [ ] Matcher chặt ở giá trị nghiệp vụ, linh hoạt ở ID/timestamp động.
- [ ] Test count và Pact output được xác nhận; không có test bị skip ngoài ý muốn.

### Artifact và version
- [ ] Pact files được sinh từ đúng test run.
- [ ] Không publish file cũ từ cache.
- [ ] Application version là full commit SHA hoặc immutable build ID.
- [ ] Branch được publish riêng với version.
- [ ] Consumer name nhất quán trong annotations, Broker và CI.
- [ ] Pact artifact có thể truy về commit/build và không chứa PII/secret.
- [ ] Dependency Pact JVM và build tool được pin.

### Broker và release
- [ ] Broker URL/token đến từ secret store.
- [ ] Publish chỉ chạy sau khi Pact consumer tests pass.
- [ ] Lỗi publish làm pipeline báo lỗi rõ ràng.
- [ ] Provider verification được kích hoạt hoặc có workflow theo dõi.
- [ ] Can-I-Deploy chạy với đúng consumer version và environment đích.
- [ ] Unknown/failure không bị biến thành pass bằng continue-on-error.
- [ ] Deploy đúng artifact đã test.
- [ ] Record deployment chỉ sau rollout thành công.
- [ ] Rollback cập nhật deployment records theo trạng thái thật.

## 19. Tình huống thực hành: checkout-service phát hành thay đổi mới

checkout-service thêm yêu cầu đọc trường `currency` từ order-service.

**Commit C100**
- Consumer client chưa đọc currency.
- Pact H1 yêu cầu orderId và status.
- Provider production P18 đã verify H1.
- C100 đang được ghi nhận trong production.

**Commit C101**
- Client bắt đầu dùng currency.
- Pact H2 thêm currency với matcher string.
- Consumer test C101 pass với Pact mock server.
- CI publish H2 với version C101 và branch main.
- Provider P18 chưa hỗ trợ currency, nên provider verification H2 fail.

Consumer pipeline không được kết luận C101 có thể deploy chỉ vì consumer test pass. Nó cần provider verification thành công cho H2 trên provider versions liên quan trong production. Trong khi đó, provider có thể xử lý H2 như pending trong provider changed pipeline tùy cấu hình, nhưng verification result vẫn phải phản ánh failure.

Sau khi order-service P19 thêm currency:
1. Provider verification H2/P19 pass và publish result.
2. Provider P19 qua can-i-deploy tới production.
3. P19 được deploy và record.
4. Consumer C101 chạy can-i-deploy tới production.
5. Nếu mọi provider version liên quan đã hỗ trợ H2, consumer C101 có thể qua contract gate.
6. Deploy đúng artifact C101 và record deployment sau rollout.

Tình huống này cho thấy **consumer test pass là điều kiện để công bố nhu cầu**, không phải bằng chứng provider đã đáp ứng nhu cầu.

## 20. Tài liệu tham khảo theo công cụ

- [Pact JVM — Consumer JUnit 5](https://docs.pact.io/implementation_guides/jvm/consumer/junit5)
- [Pact — Consumer testing](https://docs.pact.io/consumer)
- [Pact Broker — Publishing pacts](https://docs.pact.io/pact_broker/publishing_and_retrieving_pacts)
- [Pact Broker — Can I deploy?](https://docs.pact.io/pact_broker/can_i_deploy)
- [Pact Broker — Branches](https://docs.pact.io/pact_broker/branches)
- [Spring Cloud Contract — Consumer side](https://docs.spring.io/spring-cloud-contract/reference/consumer.html)
- [Spring Cloud Contract — Stub Runner](https://docs.spring.io/spring-cloud-contract/reference/project-features-stubrunner.html)

Tài liệu chính thức và API có thể thay đổi theo Pact JVM, Pact Broker CLI, Spring Cloud Contract, Maven/Gradle và JUnit version. Khóa version trong dự án và đối chiếu tài liệu của đúng release trước khi áp dụng cú pháp cụ thể.

**Kết luận:** Consumer pipeline đáng tin phải chạy **client production** với Pact mock server, tạo Pact artifact từ interaction mà consumer thực sự cần, rồi publish artifact với **application version bất biến và branch chính xác**. Publish thành công chỉ cho biết Broker đã nhận hợp đồng; provider verification và deployment records là các bằng chứng tiếp theo. Trước khi deploy consumer, chạy can-i-deploy với đúng version/environment và xử lý unknown hoặc failure như trạng thái cần điều tra. Khi CI giữ được liên kết giữa source commit, test run, Pact artifact, provider verification và deployment, các nhóm Java/Spring có thể phát hành độc lập mà vẫn kiểm soát được breaking changes.

