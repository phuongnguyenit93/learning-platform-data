# Ghi rõ những dependency được thay thế và giới hạn bằng chứng

## 1. Vì sao test tích hợp cần công khai dependency được thay thế?

Trong kiểm thử tích hợp (*integration testing*), một kết quả xanh chỉ có ý nghĩa khi người đọc biết **những thành phần nào thực sự tham gia** và **những thành phần nào được thay bằng test double hoặc môi trường kiểm thử**. Ví dụ, một bài test gọi `OrderService`, ghi bản ghi vào PostgreSQL thật nhưng mock `InventoryGateway` có thể chứng minh rằng service phối hợp đúng với repository và xử lý phản hồi tồn kho đã định trước. Bài test ấy **không thể chứng minh** dịch vụ tồn kho thực đang hoạt động, kết nối HTTP đến dịch vụ ấy thành công hay hợp đồng JSON giữa hai phía đã tương thích.

Đây là một phần cốt lõi của việc xác định **phạm vi và mục tiêu** trong module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`: học thiết kế kiểm thử tích hợp giữa API, service, database, messaging và phụ thuộc bên ngoài bằng JUnit, Spring TestContext, Testcontainers, fixture, transaction và cơ chế cô lập dữ liệu để chạy đáng tin cậy trên CI.

Hãy bắt đầu mỗi bài test bằng hai câu hỏi:

1. **Đường tương tác nào đã được thực thi với thành phần thật?** Ví dụ service → JPA → PostgreSQL, hoặc client → HTTP socket → stub server.
2. **Đường tương tác nào bị thay thế hoặc không được chạm tới?** Ví dụ service → `InventoryGateway` trả giá trị do Mockito cài đặt; không có request tới inventory provider.

Từ đó, viết ra **giới hạn bằng chứng** (*evidence boundary*): điều được assertion và quan sát thực tế hỗ trợ, cùng điều tuyệt đối không nên suy ra. Một test tích hợp có thể rất hữu ích dù thay thế một số dependency, miễn là phần được thay thế được ghi rõ và rủi ro còn lại có kế hoạch kiểm tra ở test khác.

### Mục tiêu sau bài học

- Vẽ được ranh giới hệ thống đang kiểm thử và lập danh sách dependency thực, dependency thay thế.
- Phân biệt **mock, stub, fake, emulator và dịch vụ thật trong môi trường test** theo hành vi kiểm thử.
- Mô tả bằng chứng thu được từ lời gọi Java, `MockMvc`, HTTP socket, database và message broker.
- Viết test JUnit/Spring có khai báo thay thế rõ ràng và assertion kiểm tra ranh giới còn thật.
- Công bố những gì test **chứng minh được**, **chưa chứng minh được**, và test bổ sung nào lấp khoảng trống.
- Giữ hồ sơ bằng chứng đúng khi fixture, transaction, cấu hình CI hoặc cách thay thế dependency thay đổi.

## 2. Bốn khái niệm cần tách bạch

### 2.1. System under test (SUT)

**SUT** là phạm vi hệ thống mà test định kiểm chứng. SUT có thể là một service cùng repository, toàn bộ ứng dụng Spring Boot, hoặc hai service kết nối qua HTTP. Hãy đặt tên bằng thành phần cụ thể, tránh mô tả mơ hồ như “test toàn hệ thống”.

Ví dụ: “`CheckoutService` và `OrderRepository` của ứng dụng đặt hàng, chạy trong một Spring `ApplicationContext`; PostgreSQL container thuộc môi trường phụ thuộc được quan sát.”

### 2.2. Dependency thật

Một dependency **thật** vận hành theo cơ chế triển khai thông thường cần kiểm tra: repository chạy truy vấn JPA/JDBC, PostgreSQL xử lý SQL và constraint, HTTP client thực sự mở kết nối, broker thực sự phân phối message. Dependency thật vẫn có thể chạy trên máy test hoặc trong container, không bắt buộc là instance production.

Gọi PostgreSQL Testcontainers là **database thật trong môi trường test** có độ chính xác cao hơn cách nói “database bị mock”. Tuy nhiên instance, dữ liệu, cấu hình HA, quyền mạng và tải của production vẫn khác môi trường này.

### 2.3. Dependency được thay thế

Một dependency **được thay thế** khi thành phần thực tế dự kiến ở production không tham gia và một cơ chế kiểm thử đảm nhận vai trò của nó. Phân biệt các loại sau:

| Cơ chế | Đặc điểm | Ví dụ | Giới hạn điển hình |
|---|---|---|---|
| **Mock object** | Test lập trình phản hồi và có thể kiểm tra lời gọi | Mockito thay Spring bean `InventoryGateway` | Không thực hiện HTTP client thật; có thể kiểm tra lời gọi phương thức nhưng không chứng minh HTTP request/response. |
| **Stub object** | Cung cấp phản hồi định trước, ít quan tâm số lần gọi | `PaymentClient` test double luôn trả `APPROVED` | Không chứng minh xử lý được các phản hồi hoặc lỗi thực tế chưa mô phỏng. |
| **Fake** | Cài đặt đơn giản nhưng có trạng thái/hành vi riêng | In-memory repository thay cho JDBC repository | Không xác minh SQL, constraint, isolation level và transaction của database production. |
| **HTTP stub server** | Server giả lập API nhưng client dùng mạng thực | WireMock/MockWebServer cho API vận chuyển | Kiểm tra request outbound và cách ứng dụng xử lý response; không xác nhận provider thật tương thích. |
| **Emulator/simulator** | Tái tạo một phần hành vi dịch vụ/phần mềm khác | Local emulator của cloud queue | Độ tương đồng phụ thuộc tính năng emulator và phiên bản dịch vụ. |
| **Container chạy engine thật** | Dùng implementation thật ở môi trường cô lập | PostgreSQL/Kafka/RabbitMQ Testcontainers | Kiểm tra giao thức/engine thật, nhưng chưa bao gồm topology, cấu hình và tải production. |

**Chú ý thuật ngữ:** “stub” đôi khi chỉ cách cài đặt phản hồi, còn “mock” chỉ test double có thể kiểm tra tương tác; một Mockito mock cũng có thể được dùng để stub kết quả. Điều quan trọng trong hồ sơ test là **thứ gì được thay và test đang thực sự chạy qua ranh giới nào**, hơn là tranh luận tên gọi.

### 2.4. Giới hạn bằng chứng

**Giới hạn bằng chứng** là tập kết luận được phép rút ra từ hành động và assertion của test. Một test pass chỉ xác nhận hành vi đã quan sát dưới **đúng dữ liệu đầu vào, cấu hình, phiên bản, môi trường và điều kiện giả lập**. Nó không tự động chứng minh các nhánh lỗi chưa chạy, dịch vụ ngoài thực tế, khả năng chịu tải hoặc mọi trường hợp production.

Ví dụ:

> “Với tồn kho được Mockito trả về là đủ và PostgreSQL 16 trong container, `CheckoutService` tạo bản ghi đơn hàng đúng dữ liệu đã assert và gọi `InventoryGateway` đúng tham số.”

Đây là kết luận có phạm vi. Câu “luồng đặt hàng hoạt động hoàn chỉnh ở production” vượt ra ngoài bằng chứng vừa thu được.

## 3. Vẽ bản đồ dependency trước khi viết assertion

Giả sử ứng dụng nhận lệnh tạo đơn, kiểm tra tồn kho, ghi đơn hàng vào PostgreSQL và có khả năng phát sự kiện `OrderCreated`. Một bài test **chỉ tập trung service + persistence** sử dụng Mockito thay cho inventory:

```mermaid
flowchart LR
    T["JUnit test"] -->|"Java call"| S["CheckoutService: THẬT"]
    S --> R["OrderRepository: THẬT"]
    R -->|"JDBC/TCP thật"| D[("PostgreSQL container: THẬT")]
    S -->|"Method call"| M["InventoryGateway: MOCK"]
    P["Inventory service: KHÔNG CHẠY"]
    M -.-|"Không có request HTTP tới provider"| P
```

Bảng phạm vi kèm theo sơ đồ:

| Thành phần / ranh giới | Cách triển khai trong test | Trạng thái | Có thể kết luận |
|---|---|---|---|
| `CheckoutService` | Spring bean thật | **Thật** | Nghiệp vụ của service chạy với dữ liệu test. |
| `OrderRepository` / JPA mapping | Spring Data JPA thật | **Thật** | Repository, SQL mapping và thao tác được assert chạy được. |
| PostgreSQL | PostgreSQL Testcontainers; migrations của ứng dụng | **Engine thật, instance test** | Các schema, constraint và truy vấn đã thực thi tương thích với engine/phiên bản test. |
| `InventoryGateway` | Mockito bean trả kết quả giả định | **Thay thế** | Service xử lý kết quả đã lập trình; xác minh được tham số gọi tại interface. |
| HTTP và inventory provider | Không khởi tạo/không gọi | **Ngoài phạm vi** | Không có bằng chứng về serializing request, network, auth hoặc hành vi provider. |
| Event publisher / broker | Không khởi tạo đường xử lý trong kịch bản này | **Chưa kiểm tra** | Chưa có bằng chứng thông điệp được phát hoặc consumer nhận đúng. |

Nếu kịch bản thật của `CheckoutService` bắt buộc phát event, người viết **phải chỉ rõ** publisher đang chạy thật, bị thay thế hay đã vô hiệu hóa bằng test profile. Không được im lặng vì một nhánh “không quan trọng đối với assertion” có thể vẫn gây tác dụng phụ và khiến test khác thất bại.

Một bản đồ ranh giới tốt trả lời được: “Khi test pass, những mũi tên nào trong sơ đồ đã thực sự chạy?”

## 4. Ví dụ JUnit 5 + Spring TestContext: giữ database thật, thay inventory

Giả định ứng dụng có các kiểu `CheckoutService`, `InventoryGateway`, `OrderRepository` và entity `Order`. Service có phương thức `placeOrder(requestId, sku, quantity)`; gateway có phương thức `hasStock(sku, quantity)`. Đây là **ví dụ mẫu** để điều chỉnh theo API của ứng dụng, không phải các lớp đã tồn tại trong một repository cụ thể.

```java
import jakarta.persistence.EntityManager;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.transaction.annotation.Transactional;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.BDDMockito.given;
import static org.mockito.BDDMockito.then;

@Testcontainers
@SpringBootTest
class CheckoutPersistenceIT {

    // Dependency thật: PostgreSQL đang chạy, nhưng là instance test.
    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("checkout_it");

    @DynamicPropertySource
    static void properties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    // Dependency bị thay thế: KHÔNG gọi Inventory API thật.
    @MockitoBean
    InventoryGateway inventoryGateway;

    // Các bean thật tham gia đường nghiệp vụ được kiểm thử.
    @Autowired CheckoutService checkoutService;
    @Autowired OrderRepository orderRepository;
    @Autowired EntityManager entityManager;

    @Test
    @Transactional
    void placeOrder_persistsData_whenMockedInventoryAllows() {
        String requestId = "it-" + UUID.randomUUID();
        given(inventoryGateway.hasStock("SKU-42", 2))
            .willReturn(true);

        Order created =
            checkoutService.placeOrder(requestId, "SKU-42", 2);

        entityManager.flush();
        entityManager.clear();

        Order stored = orderRepository.findById(created.getId())
            .orElseThrow();
        assertThat(stored.getRequestId()).isEqualTo(requestId);
        assertThat(stored.getQuantity()).isEqualTo(2);
        then(inventoryGateway).should().hasStock("SKU-42", 2);
    }
}
```

**Cách đọc kết quả test:**

1. `@SpringBootTest` nạp Spring TestContext và các bean ứng dụng. `@MockitoBean` thay bean `InventoryGateway` bằng Mockito mock trong context; ứng dụng chỉ nhận phản hồi đã cấu hình ở gateway. `@MockitoBean` thuộc Spring Framework 6.2 trở lên; với stack cũ hơn, cần dùng cơ chế mock bean tương thích.
2. `@Container` và `@DynamicPropertySource` khiến datasource kết nối PostgreSQL Testcontainers. Test chạy qua JPA đến PostgreSQL; nó không dùng repository fake.
3. `flush()` buộc Hibernate gửi thay đổi tới DB trong transaction, `clear()` bỏ first-level persistence cache để truy vấn sau có thể nạp entity từ DB. Điều này kiểm tra persistence tốt hơn assertion ngay trên object vừa tạo.
4. `then(inventoryGateway).should()` chỉ chứng minh **phương thức mock đã được gọi** với tham số đã nêu. Nó không chứng minh số byte HTTP được gửi hay dịch vụ inventory xử lý yêu cầu.
5. `@Transactional` trên bài test thường rollback thay đổi khi test kết thúc nếu service tham gia cùng transaction test (propagation phù hợp, cùng luồng). Nó **không chứng minh commit thành công** và không rollback các transaction mở độc lập hoặc ở luồng khác.

**Tuyên bố bằng chứng đúng:** “Với inventory mock trả đủ hàng, đường service → repository → PostgreSQL 16 hoạt động và lưu các trường đã kiểm tra; service gọi gateway với `SKU-42` và số lượng 2.”

**Những kết luận không hợp lệ:** “HTTP inventory đã được gọi”, “provider luôn có hàng”, “đơn hàng đã commit tới DB sau khi transaction test rollback”, hoặc “API đặt hàng qua HTTP đã được kiểm thử”. Để chứng minh những điều đó cần các bài test khác với ranh giới tương ứng.

### Cần chứng minh transaction commit thật thì làm sao?

Có thể viết test riêng không dựa vào rollback mặc định, quan sát trạng thái qua transaction/connection khác sau khi commit và dọn dữ liệu theo `requestId` trong `finally` hoặc fixture cleanup. Với test gọi HTTP server hay consumer chạy ở luồng khác, `@Transactional` của luồng test **không bao bọc** hoạt động ở phía server/consumer. Trong mọi trường hợp, hãy ghi **ai commit, ai rollback, ai cleanup** vào hồ sơ bằng chứng.

## 5. Cùng một dependency nhưng nhiều kiểu thay thế tạo ra bằng chứng khác nhau

Xét `InventoryGateway`. Những bài test sau cùng có thể pass khi tạo đơn nhưng kiểm tra các ranh giới khác nhau.

| Cấu hình của inventory dependency | Đường thực thi | Bằng chứng được hỗ trợ | Bằng chứng còn thiếu |
|---|---|---|---|
| Mockito thay `InventoryGateway` | Service → mock Java object | Service xử lý kết quả đã giả lập và gọi interface đúng tham số | HTTP client implementation, request JSON, header, timeout, provider thực. |
| HTTP stub server WireMock | Service → HTTP client thật → TCP → WireMock | Serialization, HTTP path/method/header, response parsing và một số timeout/retry đã mô phỏng | Tương thích với deployment và dữ liệu của provider thực. |
| Inventory service thực chạy ở Testcontainers/test stack | Service → network → service thực → DB riêng | Tích hợp liên dịch vụ và những hợp đồng được assert trên phiên bản/cấu hình này | HA, load, routing và cấu hình môi trường production. |
| Inventory API sandbox của đối tác | Service → internet/VPN → sandbox thật | Một số tương tác trên endpoint sandbox ở thời điểm test | SLA, dữ liệu, quyền và hành vi production có thể khác sandbox. |

Đừng gom bốn cách trên vào một nhãn “integration test” rồi suy ra mức độ tin cậy như nhau. Thông tin cần báo cáo là **dependency nào, bị thay thế ở lớp nào và điều gì vẫn chạy thật**.

### Minh họa với HTTP stub server

Giả sử đã khởi động một WireMock server trên cổng ngẫu nhiên và cấu hình URL của Spring HTTP client trỏ tới server đó **trước khi Spring khởi tạo client**. Một stub cho đường `POST /inventory/reserve` có thể được khai báo như sau:

```java
wireMock.stubFor(post(urlEqualTo("/inventory/reserve"))
    .willReturn(aResponse()
        .withStatus(200)
        .withHeader("Content-Type", "application/json")
        .withBody("{\"reserved\":true}")));

// Sau khi chạy luồng nghiệp vụ qua HTTP client thật:
wireMock.verify(postRequestedFor(urlEqualTo("/inventory/reserve"))
    .withHeader("Content-Type", containing("application/json")));
```

Đây là đoạn minh họa dùng API của WireMock và giả định `wireMock` đã được cấu hình, khởi động. Nếu test **chỉ** dựng stub và không thực hiện luồng gọi inventory, `verify` chưa thể pass. Nếu ứng dụng gọi được WireMock qua socket, test chứng minh **đường HTTP client tới stub**, không chứng minh provider thật chấp nhận payload. Với rủi ro hợp đồng API, bổ sung contract test hoặc sandbox test để kiểm tra chênh lệch schema/phiên bản.

### Messaging: mock publisher hay broker thật?

- Nếu mock `EventPublisher.publish()`, test chỉ kiểm tra service đã gọi phương thức publish với object phù hợp; chưa kiểm tra serializer, broker, offset, acknowledgement hay consumer.
- Nếu chạy Kafka/RabbitMQ bằng Testcontainers, gửi message thực rồi dùng Awaitility chờ consumer xử lý, test có bằng chứng về broker, serializer, subscription và những trường trạng thái đã assert. Vẫn chưa thể suy ra broker production sẽ xử lý mọi lỗi mạng, rebalance hay thông lượng cao.
- Nếu consumer hoặc HTTP server chạy ở một luồng khác, kiểm tra thời điểm commit của fixture trước khi mong chúng đọc được dữ liệu. Chờ **điều kiện quan sát được** với deadline, thay vì dùng `Thread.sleep` cố định.

## 6. Cách viết tuyên bố bằng chứng: từ cấu hình đến kết luận

Một tuyên bố đúng nên có đủ sáu thành phần:

1. **Mục tiêu:** hành vi và rủi ro muốn kiểm tra.
2. **SUT:** các lớp/service nào thực sự được khởi tạo và gọi.
3. **Thật và thay thế:** danh sách dependency, loại double/engine, phiên bản/cấu hình nếu quan trọng.
4. **Kích hoạt và dữ liệu:** đầu vào, fixture, tiền điều kiện và lỗi giả lập.
5. **Quan sát:** assertion, HTTP request, DB query, message, log/correlation ID hoặc contract check.
6. **Giới hạn:** những kết luận chưa được hỗ trợ và test nào chịu trách nhiệm bù đắp.

Ví dụ bản ghi bằng chứng cho `CheckoutPersistenceIT`:

```text
ID: ORD-IT-012
Mục tiêu: Lưu order khi inventory báo đủ hàng.
SUT thật: CheckoutService + OrderRepository + JPA mapping.
Dependency thật: PostgreSQL 16 Testcontainers; migration của ứng dụng.
Dependency thay thế: InventoryGateway bằng @MockitoBean;
                    hasStock("SKU-42", 2) => true.
Không chạy: Inventory HTTP provider, HTTP controller, message broker.
Fixture: requestId duy nhất, SKU-42, quantity=2.
Quan sát: findById sau flush/clear; requestId, quantity;
          verify mock hasStock("SKU-42", 2).
Kết luận được phép: đường service → JPA → PostgreSQL ghi được dữ liệu
                  đã assert khi gateway cung cấp kết quả định trước.
Không suy ra: kết nối/contract inventory, HTTP API, broker, commit production.
Test bổ sung: InventoryClient HTTP + WireMock; API RANDOM_PORT;
              consumer + broker Testcontainers; contract test.
Cleanup: @Transactional rollback trong cùng luồng test; kiểm soát
         riêng mọi side effect bất đồng bộ.
```

Dùng ngôn từ có mức độ chính xác tương xứng:

| Tránh tuyên bố | Viết thay bằng |
|---|---|
| “Luồng đặt hàng end-to-end thành công” | “Service tạo được đơn trên PostgreSQL Testcontainers khi inventory mock cho phép.” |
| “Đã test tích hợp inventory” | “Đã test tương tác tại Java interface `InventoryGateway`; chưa đi qua HTTP.” |
| “Đã test database production” | “Đã thực hiện SQL trên PostgreSQL trong container với schema/migration test.” |
| “Đã test message được gửi” khi publisher là mock | “Đã xác minh gọi `publish()` với dữ liệu mong đợi; chưa qua broker.” |
| “Rollback test đảm bảo dữ liệu luôn sạch” | “Rollback áp dụng cho transaction test cùng luồng; side effect độc lập cần cleanup khác.” |
| “Mock trả HTTP 200 nên network ổn” | “Case thành công với phản hồi giả lập đã pass; chưa có bằng chứng cho timeout hoặc lỗi mạng.” |

**Một bài test thất bại cũng cần đọc đúng ranh giới.** Nếu mock trả giá trị sai, lỗi có thể nằm ở fixture/stubbing, không chứng minh provider thực sai. Nếu test kết nối PostgreSQL container không được, đó có thể là vấn đề Docker/startup của CI; không tự kết luận nghiệp vụ ghi dữ liệu sai. Kết luận cần dựa vào vị trí lỗi và thông tin đã quan sát.

## 7. Quy trình thiết kế bảng dependency và evidence ledger

Dùng **evidence ledger** (sổ bằng chứng) ngắn, đặt cạnh test hoặc trong mô tả suite để người review hiểu khi nào kết quả xanh đáng tin. Không cần công cụ riêng; bảng Markdown được cập nhật cùng thay đổi code là đủ.

| Trường cần ghi | Câu hỏi mà reviewer cần được trả lời |
|---|---|
| Test ID / mục tiêu | Rủi ro nghiệp vụ hoặc tích hợp nào đang được bảo vệ? |
| SUT và entry point | Test gọi trực tiếp service, `MockMvc` hay HTTP cổng thật? |
| Dependency thật | Bean nào, database/broker/client nào thực sự được khởi chạy? |
| Dependency thay thế | Bean/interface nào bị `@MockitoBean`, stub, fake hoặc emulator thay? |
| Độ trung thực của thay thế | Có đi qua TCP, serialization, schema và giao thức thực không? |
| Fixture và trạng thái dữ liệu | Dữ liệu nào được cấp, từ đâu, có cô lập test chạy song song không? |
| Điều kiện lỗi được mô phỏng | Đã có 400/500/timeout/duplicate/retry hay chỉ happy path? |
| Assertions/quan sát | Assertion kiểm tra kết quả ở lớp nào? Có đo được side effect không? |
| Cleanup/transaction | Ai rollback, ai commit, thứ gì còn tồn tại sau test? |
| Giới hạn và test bù | Điều gì chưa biết và kịch bản nào sẽ chứng minh phần thiếu? |

### Quy trình thực hiện theo thứ tự

**Bước 1 — Chọn rủi ro.** Ví dụ: “Thay đổi schema có thể làm ghi đơn hàng sai ở PostgreSQL.” Rủi ro này yêu cầu repository và engine PostgreSQL thực, chưa nhất thiết cần inventory provider thật.

**Bước 2 — Vẽ ranh giới.** Liệt kê lời gọi từ test đến assertion: test → service → repository → DB. Đánh dấu đường đi phụ như inventory HTTP hoặc messaging.

**Bước 3 — Quyết định thay thế có lý do.** Chỉ thay inventory khi bài test đang tập trung persistence và độ ổn định của provider không phải mục tiêu. Chọn response mock đủ đa dạng để không vô tình chỉ kiểm tra nhánh thành công.

**Bước 4 — Lập fixture và cô lập.** Dùng request ID duy nhất; bảo đảm database sạch hoặc transaction rollback có phạm vi phù hợp; không dựa vào trạng thái test trước.

**Bước 5 — Quan sát đúng lớp.** Nếu kiểm tra SQL, truy vấn lại DB sau flush/clear hoặc bằng connection thích hợp; nếu kiểm tra HTTP, verify request tại stub server; nếu kiểm tra messaging, quan sát broker/consumer sau khi xử lý.

**Bước 6 — Viết kết luận và khoảng trống.** Nêu rõ mock nào đã quyết định kết quả và thành phần thực nào chưa được chạy. Gán test bổ sung có thể thực hiện được cho từng khoảng trống có rủi ro đáng kể.

**Bước 7 — Cập nhật khi thay đổi code.** Nếu từ mock inventory chuyển sang WireMock, bằng chứng tăng từ mức Java method lên HTTP request/response giả lập; cập nhật ledger. Nếu đổi PostgreSQL thành H2, giới hạn bằng chứng cũng phải đổi theo.

## 8. Các ngộ nhận dễ khiến kết quả xanh bị diễn giải quá mức

### 8.1. Mock tại lớp thấp nhất nhưng lại tuyên bố đã kiểm tra toàn bộ tích hợp

Nếu mock `OrderRepository` và xác minh `save()` được gọi, test không chứng minh SQL, schema, transaction hay ràng buộc unique thực tế. Đây có thể là test hữu ích cho logic orchestration nhưng **không** thay thế test persistence.

**Khắc phục:** giữ repository/DB thật ở bài test nhằm phát hiện lỗi schema, mapping hoặc transaction; chỉ thay dependency không thuộc rủi ro chính.

### 8.2. Dùng database khác engine production mà không nêu rõ

H2 hoặc in-memory fake có thể cho phép truy vấn vốn lỗi trên PostgreSQL, hoặc xử lý khác về JSON type, constraint, locking, timestamp và isolation. Một bài test pass trên H2 không chứng minh tương thích PostgreSQL.

**Khắc phục:** khi rủi ro là persistence, dùng database cùng engine trong Testcontainers và chạy migration thật; ghi rõ version/config. H2 vẫn có ích cho test nhẹ nếu tuyên bố phạm vi phù hợp.

### 8.3. Stub luôn trả thành công

Stub “luôn 200 OK” loại bỏ khả năng phát hiện timeout, lỗi JSON, HTTP 429/503, retry sai và idempotency. Test pass chỉ phản ánh happy path đã lập trình.

**Khắc phục:** thiết kế các scenario cần thiết theo rủi ro, đặc biệt nhánh từ chối nghiệp vụ, lỗi tạm thời, response thiếu field và duplicate event. Mỗi trường hợp cần assertion quan sát hệ quả.

### 8.4. Assertion chỉ kiểm tra interaction

`verify(gateway).send(...)` hữu ích nhưng không cho biết service đã lưu đúng DB hay consumer đã xử lý đúng message. Ngược lại, assertion trên entity ngay sau `save()` có thể chỉ đọc object đang nằm trong persistence context.

**Khắc phục:** chọn assertion theo mục tiêu: row đã lưu, status HTTP thực, message được nhận, trạng thái sau consumer; kết hợp interaction assertion khi cần khẳng định đối số ở ranh giới mock.

### 8.5. Không ghi rõ scope transaction và cleanup

Test `@Transactional` trực tiếp gọi service cùng luồng thường được rollback. Nhưng test HTTP với `RANDOM_PORT` hoặc consumer async có transaction riêng; chúng có thể commit dữ liệu mà transaction test không hề dọn.

**Khắc phục:** ghi phương án cleanup cho từng resource (DB, topic, queue, object storage), bảo đảm chạy cả khi assertion lỗi; không coi rollback phía JUnit là công cụ dọn toàn bộ hệ thống.

### 8.6. Coi Testcontainers là production đầy đủ

Engine thật trong container là bằng chứng mạnh về giao thức và behavior cốt lõi, nhưng các cài đặt production như cluster size, network policy, TLS, replication, retention, RBAC, secrets và latency có thể khác.

**Khắc phục:** khai báo môi trường đã test, dùng smoke/contract hoặc staging test có mục tiêu cụ thể để kiểm tra cấu hình triển khai; tránh biến mọi kiểm tra chức năng thành test đa service nặng.

## 9. Bài thực hành: ghi evidence ledger cho ba kiểu test

**Bối cảnh:** hệ thống đặt hàng có `OrdersController`, `CheckoutService`, `OrderRepository`, PostgreSQL, `InventoryHttpClient` và Kafka event `OrderCreated`. Một nhóm có ba bài test:

- **Case A:** gọi trực tiếp `CheckoutService`; `InventoryHttpClient` bị Mockito thay; repository + PostgreSQL Testcontainers là thật; assertion DB có order đúng trạng thái.
- **Case B:** gọi `POST /orders` tới ứng dụng trên cổng ngẫu nhiên; `InventoryHttpClient` thật trỏ đến WireMock; repository + PostgreSQL container là thật; assertion HTTP 201, DB có order và WireMock ghi nhận request tồn kho.
- **Case C:** consumer thật đọc sự kiện từ Kafka Testcontainers; repository + PostgreSQL container là thật; assertion bảng projection được cập nhật bằng Awaitility; producer thực của ứng dụng **không** được gọi trong case này vì test phát event trực tiếp.

### Yêu cầu

1. Với từng case, ghi entry point, dependency thật, dependency thay, fixture, assertion và cleanup.
2. Xác định ít nhất hai kết luận **không thể suy ra** từ mỗi case.
3. Đề xuất test bổ sung để xác minh hợp đồng inventory provider thực và đường producer → broker.
4. Giải thích vì sao một test `@Transactional` ở Case B không bảo đảm rollback DB của request HTTP.

### Hướng giải mẫu rút gọn

| Case | Bằng chứng được hỗ trợ | Chưa chứng minh | Test bù |
|---|---|---|---|
| A | Service + repository ghi đúng vào PostgreSQL với kết quả inventory do mock định trước | HTTP inventory, controller, Kafka | HTTP WireMock/contract; API test; broker test |
| B | HTTP server nhận request; client gửi HTTP đến WireMock; repository ghi DB; response có trạng thái đã assert | Inventory provider thật; Kafka đã phát/consume; toàn bộ production topology | Contract/sandbox inventory; producer và consumer qua Kafka |
| C | Consumer thực xử lý message đọc qua Kafka test và cập nhật projection | Producer ứng dụng có phát đúng event; Kafka production topology | Producer → Kafka container và kiểm tra payload; smoke theo cấu hình triển khai |

**Điểm cần nhớ trong Case B:** transaction của test client và transaction xử lý HTTP ở server khác luồng nên rollback phía test không thu hồi được dữ liệu do server commit. Cần cleanup theo ID hoặc cô lập database/schema được cấp cho test. Với Case C, phải chờ xử lý bất đồng bộ hoàn tất rồi mới khẳng định trạng thái cuối và cleanup.

## 10. Checklist khi review integration test

Trước khi chấp nhận kết luận từ một test xanh, người review nên xác minh:

- [ ] SUT và entry point của test được mô tả cụ thể.
- [ ] Danh sách dependency **thật**, **bị thay thế**, **không chạy** được ghi rõ.
- [ ] Mọi `@MockitoBean`, mock/stub server, fake, emulator hoặc test profile thay implementation đều được nêu cùng hành vi giả lập.
- [ ] Các kết nối thật được xác minh ở mức phù hợp: SQL/JDBC, HTTP socket, broker; không suy ra “qua mạng” chỉ từ việc gọi interface Java.
- [ ] Assertion quan sát đúng kết quả cần chứng minh; test không chỉ kiểm tra mock invocation khi mục tiêu là persistence/network.
- [ ] Phiên bản/config dependency quan trọng, fixture và cách cô lập dữ liệu được xác định.
- [ ] Transaction, async và cleanup được ghi đúng phạm vi để test chạy ổn định, kể cả khi chạy song song trên CI.
- [ ] Tuyên bố kết quả nêu rõ điều **đã chứng minh** và **chưa thể suy ra**.
- [ ] Những khoảng trống có rủi ro thực tế được gắn với test bổ sung: HTTP client contract, broker, staging hoặc smoke.

### Câu hỏi tự kiểm tra

**1. Mock một `PaymentGateway` nhưng kiểm tra đủ business branch có gọi là integration test không?** Có thể là test tích hợp của các thành phần **còn thật** trong SUT; không được khẳng định đã kiểm tra gateway/payment provider thực. Cần ghi rõ phạm vi bằng chứng.

**2. WireMock có chứng minh API đối tác hiện đang chạy đúng không?** Không. Nó chứng minh client gửi/nhận HTTP đúng theo kịch bản stub; cần contract test hoặc test với provider/sandbox để đánh giá tương thích thực.

**3. Tại sao một PostgreSQL container vẫn cần được khai báo trong bảng dependency?** Vì tuy dùng engine thật, đây là **instance và cấu hình test**; chưa chứng minh cấu hình/khối lượng dữ liệu production.

**4. Khi test Kafka consumer pass, có thể nói producer đang phát đúng sự kiện không?** Không nếu test tự gửi message vào broker; producer chưa tham gia đường thực thi.

**5. Vì sao mọi kết quả pass đều cần giới hạn bằng chứng?** Vì test kiểm tra tập hành vi hữu hạn dưới cấu hình cụ thể; nêu ranh giới giúp nhóm biết điều gì đã được bảo vệ và nơi nào vẫn cần kiểm tra.

**Kết luận:** Ghi rõ dependency được thay thế là một phần của thiết kế kiểm thử tích hợp, không phải chú thích phụ. Mỗi lần dùng mock, stub, fake hay Testcontainers, hãy nói **thành phần nào hoạt động thật, ranh giới nào được đi qua, assertion quan sát được gì và giới hạn nào còn tồn tại**. Khi đó JUnit/Spring TestContext cung cấp bằng chứng chính xác, còn fixture, transaction và cô lập dữ liệu giúp bằng chứng ấy có thể tái tạo ổn định trong CI.
