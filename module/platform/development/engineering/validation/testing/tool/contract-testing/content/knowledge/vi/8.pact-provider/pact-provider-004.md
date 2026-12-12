# Đọc hợp đồng từ thư mục cục bộ hoặc Pact Broker

Ở phía **provider**, contract testing trả lời câu hỏi: *Phiên bản dịch vụ đang được kiểm thử có đáp ứng những tương tác HTTP mà các consumer thực sự cần không?* Với Pact JVM, các tương tác đó nằm trong **Pact file** (thường là JSON) do consumer test sinh ra. Provider verification cần biết **lấy Pact từ đâu**, chạy request lên ứng dụng thực, thiết lập provider state và so sánh response với hợp đồng.

Có hai cách cung cấp nguồn Pact phổ biến: đọc từ **thư mục cục bộ** và lấy từ **Pact Broker**. Cả hai sử dụng cùng nguyên lý xác minh nhưng khác nhau ở nguồn dữ liệu, phạm vi hợp đồng, khả năng quản lý phiên bản và cách tích hợp CI/CD.

Bài học thuộc phần **Pact provider** của module thực hành kiểm thử hợp đồng Java/Spring với Pact, Pact Broker và Spring Cloud Contract. Sau bài này, bạn có thể thiết kế một provider verification test đọc Pact từ đúng nguồn, phân biệt lúc nào dùng thư mục với lúc nào dùng Broker, nhận diện trường hợp không có Pact được chọn và quản lý kết quả xác minh theo phiên bản mà không để dữ liệu test làm sai lệch kết quả.

## 1. Provider verification đọc và sử dụng Pact như thế nào?

Giả sử ứng dụng `checkout-app` là consumer, `order-service` là provider. Consumer test đã ghi nhận tương tác:

```http
GET /orders/O-700 HTTP/1.1
Accept: application/json
```

và kỳ vọng:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "orderId": "O-700",
  "status": "CREATED"
}
```

Khi provider verification chạy, Pact JVM không chỉ đọc một tài liệu để kiểm tra schema tĩnh. Verifier **gửi request thực** tới instance của `order-service` đang chạy và kiểm tra status, header, body theo matching rules trong Pact. Nếu interaction có provider state như `an order O-700 exists`, verifier gọi state handler tương ứng trước khi gửi request.

```mermaid
flowchart TD
    A[Nguồn Pact: thư mục hoặc Broker]
    B[Provider verifier chọn các interactions]
    C[Chuẩn bị provider state nếu có]
    D[Gửi HTTP tới order-service đang chạy]
    E[So status, headers, body với Pact]
    F[Kết quả PASS hoặc FAIL theo từng interaction]
    A --> B --> C --> D --> E --> F
```

**Điểm quan trọng:** Pact đọc được không đồng nghĩa provider đã được xác minh. Chỉ khi các interaction được thực thi trên **provider implementation thật** và kết quả được ghi nhận thì ta mới có bằng chứng tương thích. Nếu không tìm được hoặc không chọn interaction nào, một kết quả build “xanh” không nên được diễn giải là API đã tương thích.

## 2. Hai nguồn Pact và sự khác biệt

| Tiêu chí | Thư mục cục bộ | Pact Broker |
|---|---|---|
| Nguồn | Các tệp Pact có sẵn trên đĩa | Hợp đồng đã được consumer công bố lên dịch vụ Broker |
| Cấu hình Pact JVM thường dùng | `@PactFolder(...)` | `@PactBroker(...)` |
| Phụ thuộc mạng | Không cần Broker khi chạy test | Cần kết nối và quyền truy cập Broker |
| Dễ chạy khi | Học tập, debug, kiểm tra một Pact cụ thể, môi trường offline | CI/CD nhiều dịch vụ, nhiều consumer và phiên bản |
| Phạm vi hợp đồng | Phụ thuộc chính xác tệp đang có trong thư mục | Phụ thuộc bộ chọn consumer/version/branch/tag hoặc quy tắc Broker |
| Rủi ro đặc trưng | Tệp cũ, thiếu tệp, copy nhầm, không có metadata version đáng tin | Chọn nhầm version, lỗi xác thực, không chọn Pact nào |
| Theo dõi kết quả theo phiên bản | Không tự động có ma trận triển khai từ tệp local | Có thể công bố verification result với provider version |
| Trước khi deploy | Cần cơ chế khác để chứng minh đúng cặp version | Có thể dùng kết quả Broker, ví dụ `can-i-deploy` khi cấu hình đầy đủ |

**Hai nguồn là hai cách nạp đầu vào**, không phải hai chế độ kiểm thử độ chính xác khác nhau. Một Pact giống nhau, được chạy trên cùng provider state và ứng dụng, phải có cùng ý nghĩa hợp đồng dù đọc từ file local hay từ Broker.

Trong một hệ thống lớn, nguồn local vẫn hữu ích để phát triển hoặc debug một interaction cụ thể; Broker thường phù hợp hơn với pipeline tích hợp giữa các nhóm vì giữ liên hệ giữa **consumer version – Pact – provider verification – provider version**.

## 3. Pact file ở thư mục cục bộ là gì?

Trong luồng consumer-driven, consumer test dùng Pact mock server để xác minh request do client của consumer gửi và tạo Pact file. Ví dụ có thể xuất hiện một tệp mang tên như:

```text
src/test/resources/pacts/
└── checkout-app-order-service.json
```

Đây là **đường dẫn minh họa**, không phải tên thư mục bắt buộc của Pact JVM. Tệp có thể được sinh ở `target/pacts`, `build/pacts` hoặc đường dẫn tùy cấu hình consumer build, sau đó được cung cấp cho provider test theo quy trình của nhóm.

Một cấu trúc Pact JSON đơn giản hóa có thể trông như sau:

```json
{
  "consumer": { "name": "checkout-app" },
  "provider": { "name": "order-service" },
  "interactions": [
    {
      "description": "get an existing order",
      "providerStates": [
        { "name": "an order O-700 exists" }
      ],
      "request": {
        "method": "GET",
        "path": "/orders/O-700"
      },
      "response": {
        "status": 200,
        "body": {
          "orderId": "O-700",
          "status": "CREATED"
        }
      }
    }
  ]
}
```

Ví dụ trên chỉ thể hiện **các thành phần khái niệm**, không phải file đầy đủ được bảo đảm đúng mọi phiên bản Pact specification: Pact thực tế còn có metadata specification, matching rules, generators và các cấu trúc khác. **Không tự soạn hoặc sửa JSON này để thay cho consumer test**; bản hợp đồng đáng tin nên được sinh từ bài test đã chạy qua HTTP client thật của consumer.

### Cần xác nhận gì trước khi dùng Pact local?

1. Tệp có tồn tại đúng nơi mà provider test sẽ đọc không?
2. Tên `provider` trong Pact có khớp `@Provider("order-service")` của lớp xác minh không?
3. Pact có phải **artifact từ phiên bản consumer dự định kiểm thử** không, hay là bản cũ?
4. Tệp có chứa interaction cần xác minh hay chỉ chứa những tình huống còn sót lại?
5. Provider state, HTTP request và matcher có phản ánh consumer test hiện tại không?

Các bước này quan trọng hơn việc chỉ nhìn thấy một file JSON trong thư mục.

## 4. Đọc Pact từ thư mục bằng JUnit 5 và Spring Boot

Pact JVM provider với JUnit 5 thường dùng annotation `@PactFolder` để chỉ ra đường dẫn chứa Pact, kết hợp `@Provider`, `@State` và phương thức `@TestTemplate`.

Ví dụ lớp provider verification cho Spring Boot:

```java
import au.com.dius.pact.provider.junit5.HttpTestTarget;
import au.com.dius.pact.provider.junit5.PactVerificationContext;
import au.com.dius.pact.provider.junit5.PactVerificationInvocationContextProvider;
import au.com.dius.pact.provider.junitsupport.Provider;
import au.com.dius.pact.provider.junitsupport.State;
import au.com.dius.pact.provider.junitsupport.loader.PactFolder;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.TestTemplate;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@Provider("order-service")
@PactFolder("src/test/resources/pacts")
class OrderProviderLocalPactTest {

    @LocalServerPort
    int port;

    @Autowired
    OrderContractFixture fixture;

    @BeforeEach
    void setUp(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @State("an order O-700 exists")
    void orderExists() {
        fixture.resetOrders();
        fixture.insertOrder("O-700", "CREATED");
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyPact(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

Đây là **mẫu cấu trúc test**; `OrderContractFixture` là helper tự tạo trong dự án, không phải class của Pact. Lớp test còn cần dependency Spring Boot Test, Pact JVM provider JUnit 5, cơ sở dữ liệu test, các bean nghiệp vụ và cách setup/cleanup phù hợp. `@LocalServerPort` trong ví dụ thuộc các dòng Spring Boot hiện đại; dự án dùng bản khác phải chọn import và cách khởi động server tương ứng.

Cách đọc từng phần:

- `@Provider("order-service")` xác định tên provider trong Pact. Sai tên có thể khiến không chọn được hợp đồng mong muốn.
- `@PactFolder("src/test/resources/pacts")` là **nguồn Pact local**, chứa các tệp do consumer tạo. Đường dẫn cần phù hợp thư mục làm việc của test runner và cách dự án đóng gói tài nguyên.
- `@SpringBootTest(...RANDOM_PORT)` khởi động server Spring thật trên cổng được cấp khi chạy test; đây không phải Pact mock server của consumer.
- `@BeforeEach` đặt `HttpTestTarget` để verifier biết gửi HTTP tới ứng dụng nào.
- `@State` chuẩn bị dữ liệu cho interaction có provider state tương ứng.
- `@TestTemplate` cùng `PactVerificationInvocationContextProvider` cho Pact/JUnit tạo lần xác minh tương ứng với các interaction được nạp.
- `context.verifyInteraction()` thực hiện xác minh response HTTP.

### Vì sao không hard-code cổng 8080?

Trong CI, nhiều ứng dụng hoặc nhiều worker có thể chạy đồng thời. `RANDOM_PORT` giúp tránh xung đột cổng và `@LocalServerPort` truyền đúng cổng đã khởi động cho `HttpTestTarget`. Dùng cổng 8080 cố định vẫn có thể hợp lệ khi test chủ động quản lý một server tại cổng ấy, nhưng phải đảm bảo verifier không vô tình gọi một instance khác đang chạy trên máy.

### Đường dẫn Pact local có thể sai dù file tồn tại

Một đường dẫn tương đối như `src/test/resources/pacts` được giải theo môi trường chạy của framework. Nếu IDE đặt working directory khác Maven/Gradle hoặc tác vụ chạy trong một module con, thư mục tương đối có thể không được tìm thấy. Cần tổ chức artifact và working directory một cách thống nhất; đừng chữa lỗi bằng cách đọc Pact cũ từ một vị trí không liên quan. Nếu test không tìm thấy file hoặc không tạo lượt xác minh nào, phải kiểm tra đầu vào trước khi tuyên bố PASS.

## 5. Pact Broker hoạt động như nguồn hợp đồng trung tâm

Trong một hệ thống có nhiều consumer và provider, copy Pact file thủ công giữa các repository khó đảm bảo đúng phiên bản. **Pact Broker** cung cấp nơi lưu Pact đã được consumer công bố, kết quả xác minh của provider và metadata về phiên bản, branch, môi trường hoặc deployment tùy cấu hình.

```mermaid
flowchart TD
    A[checkout-app consumer CI]
    B[Consumer test tạo Pact]
    C[Pact Broker gắn consumer version]
    D[order-service provider CI]
    E[Chọn các Pact cần xác minh]
    F[Chạy provider verification]
    G[Publish result gắn provider version]
    H[Đánh giá khả năng triển khai]
    A --> B --> C
    C --> E
    D --> E --> F --> G --> H
```

Khi dùng Broker, câu hỏi quan trọng không chỉ là **kết nối đến đâu**, mà còn là **chọn Pact của consumer nào và phiên bản nào**. Một provider có thể phục vụ nhiều consumer. Việc verify một Pact cũ duy nhất có thể bỏ sót thay đổi phá vỡ consumer đang chạy ở production, còn chọn toàn bộ các phiên bản lịch sử có thể tạo công việc và báo động không cần thiết.

Trong pipeline, nhóm thường chọn các hợp đồng liên quan tới consumer đang triển khai, đã phát hành hoặc trên nhánh chính, theo khả năng chọn version/branch/environment của Broker và chiến lược phát hành. Ngữ nghĩa bộ chọn và các tùy chọn pending/WIP phụ thuộc cấu hình Broker cùng phiên bản Pact JVM; cần kiểm tra dữ liệu thực được chọn thay vì giả định rằng annotation `@PactBroker` sẽ tự chọn đúng mọi consumer version.

## 6. Đọc Pact từ Broker bằng Pact JVM JUnit 5

Đối với cùng `order-service`, nguồn Pact local có thể được thay bằng nguồn Broker:

```java
import au.com.dius.pact.provider.junit5.HttpTestTarget;
import au.com.dius.pact.provider.junit5.PactVerificationContext;
import au.com.dius.pact.provider.junit5.PactVerificationInvocationContextProvider;
import au.com.dius.pact.provider.junitsupport.Provider;
import au.com.dius.pact.provider.junitsupport.State;
import au.com.dius.pact.provider.junitsupport.loader.PactBroker;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.TestTemplate;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@Provider("order-service")
@PactBroker(url = "https://broker.example.invalid")
class OrderProviderBrokerPactTest {

    @LocalServerPort
    int port;

    @BeforeEach
    void setUp(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @State("an order O-700 exists")
    void orderExists() {
        // Ví dụ: chuẩn bị order O-700 trong database test.
        // Setup thực tế phải được bổ sung tại đây.
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyPact(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

Đây là **ví dụ cấu trúc** để so sánh nguồn, không phải cấu hình production hoàn chỉnh. `https://broker.example.invalid` là địa chỉ minh họa không truy cập được; dự án phải thay bằng URL của Broker thật và cấu hình xác thực, version selectors, state fixture, ứng dụng Spring, dependency phù hợp. Một số dòng Pact JVM hỗ trợ cấu hình Broker qua system properties và các annotation bổ sung; cần dùng đúng cú pháp của phiên bản thư viện đã khóa.

**Điểm giống nguồn local:** sau khi Pact được nạp, `@Provider`, `@State`, `HttpTestTarget` và `context.verifyInteraction()` thực hiện cùng vai trò. **Điểm khác:** `@PactBroker` khiến verifier truy xuất Pact theo nguồn Broker và chính sách chọn phiên bản, thay vì đọc tập JSON từ thư mục.

Không cần đặt `@PactFolder` và `@PactBroker` trên cùng một lớp rồi mong Pact tự ưu tiên nguồn “đúng hơn”. Để tránh chọn/kiểm tra trùng hoặc không rõ nguồn, nên có **cấu hình hoặc profile riêng** cho local và Broker, hoặc một chiến lược chọn nguồn được thiết kế rõ ràng.

### Kết nối Broker và bảo vệ thông tin xác thực

Broker có thể cần token hoặc credentials; cung cấp chúng qua secret của CI, environment variable, system property hoặc cơ chế cấu hình được bản Pact JVM hỗ trợ. **Không commit token thật vào annotation, Pact file hoặc log test.** URL, thông tin xác thực và cách cấu hình source cần được quản lý cùng quy trình deployment.

Nếu Broker không truy cập được hoặc token không có quyền, provider CI phải hiển thị lỗi tải hợp đồng. Không tự động chuyển sang một Pact JSON cũ ở local rồi kết luận phiên bản mới đã tương thích; fallback như vậy có thể che mất contract mới.

## 7. Chọn đúng các phiên bản Pact trên Broker

Hình dung Broker có dữ liệu sau:

| Consumer | Phiên bản/nhánh | Trạng thái triển khai | Tương tác với order-service |
|---|---|---|---|
| `checkout-app` | `c101` / main | Đang dùng ở production | GET và POST order |
| `checkout-app` | `c118` / feature-refund | Chưa phát hành | Thêm thao tác hoàn tiền |
| `admin-console` | `a42` / main | Đang dùng ở production | Tra cứu và hủy order |

Giả sử `order-service` chuẩn bị deploy bản `p205`. Nếu chỉ lấy Pact `checkout-app` version `c118`, provider có thể bỏ sót tương tác mà `admin-console` đang cần. Nếu chỉ lấy một bản Pact checkout đã được lưu thủ công từ lâu, cũng có thể bỏ sót luồng đang chạy ở production.

Vì vậy, khi cấu hình nguồn Broker, cần xác định:

1. **Consumer nào liên quan tới provider?** Không mặc định chỉ có một consumer.
2. **Các phiên bản consumer nào cần bảo vệ?** Nhánh chính, bản đã deploy/released hay nhóm đang chuẩn bị triển khai, theo chính sách nhóm.
3. **Nhánh/version provider nào đang được xác minh?** Ghi đúng commit hoặc build, không dùng nhãn “latest” mơ hồ.
4. **Kết quả verification có được publish không?** Một test PASS local trong CI chưa tạo dữ liệu tương thích phiên bản trên Broker nếu không công bố.
5. **Bộ chọn có trả Pact nào không?** Nếu số lượt verification bằng 0, không thể kết luận rằng đã chứng minh tương thích.

Trong các triển khai Broker hỗ trợ selectors, pending hoặc work-in-progress Pact, có thể giảm xung đột giữa consumer và provider khi một consumer mới công bố yêu cầu chưa được provider hỗ trợ. **Pending không có nghĩa provider đã tương thích**: lỗi verification vẫn cần được nhìn thấy và xử lý; tùy cấu hình, một lỗi pending có thể không chặn build ngay nhưng không được dùng làm bằng chứng triển khai thành công cho cặp version chưa qua xác minh.

## 8. Nguồn Pact không thay thế provider state và dữ liệu test

Dù Pact được lấy từ local hay Broker, một interaction có `given("an order O-700 exists")` cần một `@State` tương ứng để chuẩn bị dữ liệu cho `order-service`. Nếu không có state hoặc dữ liệu bị rò rỉ giữa các lần chạy, việc nạp Pact thành công chưa đảm bảo test đáng tin.

Ví dụ helper minh họa:

```java
@State("an order O-700 exists")
void prepareExistingOrder() {
    fixture.resetOrders();
    fixture.insertOrder("O-700", "CREATED");
}

@State("order O-404 does not exist")
void prepareMissingOrder() {
    fixture.resetOrders();
    // Đảm bảo ID O-404 không tồn tại.
}
```

Với dữ liệu có ID do database tự sinh, Pact có thể dùng Provider State generator để truyền ID được chuẩn bị vào request khi verifier hỗ trợ. Cần giữ khớp tên state, key và expression giữa Pact với handler. Không buộc interaction GET phải chạy sau interaction POST chỉ để có ID; từng interaction phải **có thể xác minh độc lập**.

Trong Spring Boot, đặc biệt khi provider chạy server HTTP trên cổng thật, transaction của phương thức test không mặc nhiên là transaction của HTTP request. Dữ liệu setup phải được commit/nhìn thấy, và cleanup phải phù hợp ranh giới thực tế. Cũng cần quản lý các dịch vụ phụ thuộc như hệ thống tồn kho hoặc thanh toán bằng test double hoặc môi trường kiểm thử ổn định khi response có thể bị ảnh hưởng từ bên ngoài.

## 9. Công bố kết quả xác minh và liên hệ CI/CD

Việc đọc Pact từ Broker và việc **công bố kết quả verification** là hai bước riêng. Với Pact JVM, pipeline thường cần bật publish verification results và cung cấp **provider version** thật; tên các property, annotation hoặc tham số có thể thay đổi theo phiên bản Pact JVM. Các tùy chọn thường gặp ở những dòng Pact JVM hỗ trợ gồm:

```text
pact.verifier.publishResults = true
pact.provider.version        = <COMMIT_OR_BUILD_ID>
pact.provider.branch         = <PROVIDER_BRANCH>
```

Đây là ví dụ **tên cấu hình**, không phải lệnh đã chạy. Đối chiếu hướng dẫn phiên bản Pact JVM đang dùng để truyền chúng qua Maven/Gradle/system properties hoặc CI environment. Nếu version không phải commit/build thực, dữ liệu compatibility trên Broker có thể dẫn tới quyết định deploy sai.

Luồng tổng thể:

```text
Consumer CI
  -> chạy consumer test với Pact mock server
  -> tạo Pact và publish theo consumer version

Provider CI
  -> chọn Pact phù hợp từ Broker
  -> khởi động order-service và seed test data
  -> verify tất cả interactions đã chọn
  -> publish verification result theo provider version

Deployment gate
  -> kiểm tra cặp phiên bản dự kiến chạy cùng nhau
  -> quyết định có thể triển khai hay không
```

Khi Broker đã được cấu hình đúng về phiên bản, nhánh và môi trường, công cụ như `can-i-deploy` có thể dùng **kết quả compatibility đã ghi nhận** để phát hiện thay đổi phá vỡ tích hợp trước deploy. Chạy provider verification chỉ với local Pact thường **không tự tạo kết quả đó trên Broker**; nó thích hợp cho kiểm tra nhanh nhưng không nên được dùng để thay thế cổng deploy nếu nhóm cần kiểm soát nhiều consumer/version.

### Ví dụ thay đổi phá vỡ tích hợp

Provider thay `GET /orders/O-700` từ response `200` sang `204` nhưng consumer cũ vẫn mong JSON với `orderId`. Khi xác minh đúng Pact của consumer đang chạy, verifier sẽ thấy status/body không khớp và báo lỗi. Nếu provider chỉ đọc một Pact local quá cũ không có interaction GET này, pipeline có thể bỏ qua thay đổi. Vì vậy, **chất lượng lựa chọn nguồn Pact ảnh hưởng trực tiếp đến khả năng phát hiện breaking change**.

## 10. Những lỗi thường gặp theo từng nguồn

| Triệu chứng | Nguồn gây lỗi có khả năng | Hướng xử lý |
|---|---|---|
| Không tìm thấy Pact trong thư mục | Đường dẫn tương đối sai, artifact chưa được đưa vào test | Kiểm tra working directory, vị trí file và bước copy artifact |
| File tồn tại nhưng không xác minh interaction nào | Provider name không khớp, file không chứa interaction liên quan | Xem metadata `provider`, số interaction và kết quả discovery |
| Pact local chạy qua, Broker thất bại | Hai nguồn chứa khác phiên bản hoặc khác tập interactions | Xác định consumer version và Pact được chọn ở mỗi nguồn |
| Broker trả lỗi `401`/`403` | Token thiếu, hết hạn hoặc không đủ quyền | Kiểm tra secret CI, URL, phạm vi quyền |
| Broker không kết nối được | URL, DNS, proxy, TLS hoặc mạng CI | Kiểm tra cấu hình kết nối, không âm thầm dùng Pact cũ |
| Broker trả 0 Pact | Selector/branch/tag/version không khớp dữ liệu đang có | Kiểm tra điều kiện chọn và công bố Pact từ consumer |
| Verifier trả `404` thay vì `200` | Provider state chưa seed, HTTP target sai hoặc data chưa commit | Kiểm tra handler, database, cổng/server và request thực |
| Test có vẻ PASS nhưng không có verification result trên Broker | Chưa bật publish, thiếu provider version hoặc quyền publish | Kiểm tra cấu hình publish và response của Broker |
| Test chạy ở IDE nhưng không chạy trong CI | JUnit Platform, module Pact JVM hoặc build task khác | Kiểm tra test discovery và số interactions thực thi |
| Một Pact cũ gây lỗi sau khi API đổi | Consumer vẫn đang được chọn là active hoặc có stale artifact | Xác minh phiên bản còn được hỗ trợ trước khi bỏ hợp đồng |

Trước khi sửa provider implementation, hãy trả lời ba câu hỏi: **đã nạp đúng Pact chưa, đã xác minh đúng ứng dụng provider chưa, và provider state có đúng không?** Các lỗi đầu vào/môi trường rất dễ bị nhầm thành lỗi API.

## 11. Chiến lược kết hợp local và Broker an toàn

Một quy trình thường hiệu quả là:

- **Trên máy lập trình viên:** dùng một Pact local được sinh từ consumer test để debug một interaction cụ thể. Kiểm tra HTTP target, state handler, request, matcher và response.
- **Trong pull request provider:** ưu tiên xác minh những Pact liên quan từ Broker hoặc từ artifact được kiểm soát rõ phiên bản; cung cấp thông tin về interactions đã chạy.
- **Trong CI nhánh chính:** lấy Pact theo chính sách selector dành cho các consumer đang cần tương thích, verify và công bố kết quả với provider commit/version.
- **Trước triển khai:** dùng cổng tương thích phiên bản, không suy ra “một lần test local thành công” nghĩa là mọi consumer đang chạy đều an toàn.

Nếu cần hỗ trợ môi trường offline, hãy thiết kế quy trình cung cấp **snapshot Pact có nguồn gốc và phiên bản rõ ràng**. Đừng tự động fallback sang bản local không biết tuổi khi Broker bị lỗi. Thất bại khi truy cập Broker là một vấn đề cần hiển thị; một snapshot chỉ có ý nghĩa trong phạm vi cụ thể mà nhóm đã xác nhận.

### Không trộn vai trò của Pact với Spring Cloud Contract

**Pact** theo hướng consumer-driven: consumer test sinh Pact, provider đọc từ local hoặc Broker và chạy verification. **Spring Cloud Contract** thường dùng contract DSL làm nguồn để sinh provider tests và stub phục vụ consumer. Stub có thể được tải theo artifact version từ repository build, nhưng **đó không phải Pact Broker** và không tự có cùng semantics của consumer version selectors hoặc verification results. Dù dùng công cụ nào, cần quản lý đúng nguồn hợp đồng, phiên bản và dữ liệu test.

## 12. Checklist trước khi xác nhận provider verification đã hoàn tất

- [ ] Đã xác định nguồn **local hay Broker**, không để hai nguồn mơ hồ trên cùng suite.
- [ ] Tên `@Provider` trùng provider name trong Pact và đúng ứng dụng đang kiểm thử.
- [ ] Nếu dùng local: thư mục có **Pact mới, đúng phiên bản consumer** và đủ interactions cần bảo vệ.
- [ ] Nếu dùng Broker: URL, authentication, selectors và consumer versions đã được xác nhận.
- [ ] Test JUnit Jupiter đã được phát hiện và **ít nhất những interactions dự kiến** thực sự chạy.
- [ ] `HttpTestTarget` trỏ tới instance Spring provider đang chạy với cổng/đường dẫn đúng.
- [ ] Mỗi `given` có provider state handler cần thiết, dữ liệu được chuẩn bị độc lập và nhìn thấy bởi server.
- [ ] Kết quả verify kiểm tra status, header, body/matcher theo Pact chứ không chỉ kiểm tra ứng dụng khởi động.
- [ ] Nếu cần Broker result: đã bật công bố, cung cấp provider version thật và kiểm tra kết quả được ghi nhận.
- [ ] CI phân biệt **test hoàn tất** với **triển khai được**, dùng các phiên bản liên quan khi đánh giá compatibility.
- [ ] Không commit token, credential hoặc dữ liệu nhạy cảm vào tệp Pact hay cấu hình ví dụ.
- [ ] Khi không có Pact được chọn hoặc Broker lỗi, không tuyên bố khả năng tương thích đã được xác minh.

**Kết luận:** `@PactFolder` và `@PactBroker` là hai cách lấy **đầu vào** cho cùng hoạt động xác minh provider. Thư mục local phù hợp để học và debug nhanh với Pact được kiểm soát; Pact Broker phù hợp để quản lý hợp đồng của nhiều consumer và phiên bản trên CI/CD. Điều tạo ra bằng chứng đáng tin không chỉ là nạp Pact thành công, mà là **chọn đúng hợp đồng, chạy đủ interactions trên provider thật, cô lập provider state và ghi kết quả gắn đúng phiên bản**.
