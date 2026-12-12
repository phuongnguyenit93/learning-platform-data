# Giữ mỗi tình huống đủ hẹp để xác định nguyên nhân thất bại

## 1. Vì sao độ hẹp của tình huống quyết định giá trị chẩn đoán?

Trong chương **Thiết kế tình huống** của module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, chúng ta thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài. JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu giúp bộ test chạy ổn định trong CI. Nhưng một test có thể dùng tất cả công cụ ấy mà vẫn khó bảo trì nếu nó gom quá nhiều hành vi khác nhau vào cùng một tình huống.

Xét một test tên `completeOrderJourney()` làm liên tiếp những việc sau:

1. Tạo tài khoản và đăng nhập.
2. Tạo sản phẩm, áp dụng mã khuyến mãi.
3. Gọi API tạo đơn hàng, kiểm tra hàng trong PostgreSQL.
4. Giả lập đối tác thanh toán thành công rồi xác nhận thanh toán.
5. Chờ thông điệp Kafka, kiểm tra consumer cập nhật tồn kho.
6. Giả lập lỗi mạng, gửi lại yêu cầu và kiểm tra kết quả cuối.

Nếu test đỏ vì không thấy event, nguyên nhân có thể là API không tạo order, payment không thành công, transaction không commit, outbox chưa được ghi, publisher lỗi, broker không nhận, consumer chưa chạy, assertion sai correlation ID hoặc timeout quá ngắn. Test đã đụng đến một luồng rộng nhưng **không giúp khoanh vùng nguyên nhân nhanh**.

Mục tiêu thiết kế tốt hơn là:

> **Mỗi tình huống kiểm thử phải trả lời một câu hỏi về hành vi cụ thể, với điểm vào, điều kiện ban đầu, ranh giới tích hợp và bằng chứng đủ rõ để khi thất bại người đọc biết nên điều tra ở đâu trước.**

“Đủ hẹp” không có nghĩa chỉ gọi một method, chỉ viết một assertion hoặc thay toàn bộ phụ thuộc bằng mock. Một tình huống có thể cần HTTP thật, service thật và PostgreSQL thật để chứng minh **một hành vi nghiệp vụ**. Điều cần tránh là ghép nhiều quyết định nghiệp vụ, nhiều loại lỗi và nhiều điểm nối không liên quan thành một chuỗi dài.

## 2. Phân biệt phạm vi tích hợp với số hành vi của một tình huống

Có hai trục khác nhau:

- **Ranh giới tích hợp:** những thành phần thật nào được chạy, ví dụ HTTP → controller → service → PostgreSQL; hoặc consumer → Kafka → database.
- **Độ rộng kịch bản:** test đang yêu cầu bao nhiêu hành vi độc lập được chứng minh, ví dụ “tạo order hợp lệ”, “từ chối order trùng”, “rollback khi lỗi” và “publish event”.

Một test đi qua nhiều lớp vẫn có thể hẹp nếu các lớp đó **cùng phục vụ một kết quả cần chứng minh**. Ngược lại, một test chỉ gọi một adapter vẫn có thể quá rộng nếu nó thực hiện save, update, delete, retry và đo thời gian trong cùng một `@Test`.

```mermaid
flowchart TD
    R["Một yêu cầu nghiệp vụ"] --> Q{"Hành vi nào cần chứng minh?"}
    Q --> A["Tạo đơn hợp lệ"]
    Q --> B["Từ chối request trùng"]
    Q --> C["Rollback khi ghi thất bại"]
    Q --> D["Publish event khi commit"]
    A --> A1["HTTP → Service → PostgreSQL"]
    B --> B1["HTTP → Service → Unique constraint/DB"]
    C --> C1["Service → Transaction → PostgreSQL"]
    D --> D1["Service/Outbox → Broker"]
```

Sơ đồ thể hiện **các tình huống riêng**, không phải bốn bước liên tiếp bắt buộc trong một test. Điểm chung là mỗi tình huống chọn ranh giới thật phù hợp với loại lỗi đang nhắm tới.

| Thiết kế | Ranh giới được chạy | Số hành vi được hỏi | Đánh giá |
| --- | --- | --- | --- |
| Gửi một request hợp lệ và kiểm tra response + order đã lưu | HTTP, service, PostgreSQL | Một: tạo order hợp lệ | Hẹp, có thể chẩn đoán. |
| Gửi request trùng và kiểm tra `409` + số order không tăng | HTTP, service, PostgreSQL | Một: bảo vệ tính duy nhất của request | Hẹp; cần fixture order tồn tại sẵn. |
| Tạo order, thanh toán, gửi email, phát event, retry rồi kiểm tra toàn bộ | Nhiều hệ thống/phụ thuộc | Nhiều | Rất khó tách nguyên nhân khi đỏ. |
| Chỉ gọi service với repository mock rồi khẳng định PostgreSQL đã commit | Service + mock | Một, nhưng thiếu phụ thuộc thật | Hẹp về code nhưng **sai ranh giới bằng chứng**. |

Không nên dùng độ hẹp làm lý do xóa những tích hợp cần thiết để phát hiện lỗi mục tiêu. Nếu yêu cầu là “trạng thái đơn hàng được commit sau HTTP request”, dùng DB thật và query kiểm tra sau request là phần cốt lõi của test.

## 3. Cấu trúc của một tình huống dễ chẩn đoán

Trước khi viết code, hãy điền năm thành phần sau:

| Thành phần | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| **Given — trạng thái ban đầu** | Dữ liệu, quyền, cấu hình và phụ thuộc nào phải có sẵn? | Không có order với `requestId` mới, PostgreSQL đã có schema. |
| **When — tác động duy nhất** | Hành động nào kích hoạt hành vi cần kiểm tra? | `POST /api/orders` với `quantity = 2`. |
| **Then — kết quả quan sát** | Bằng chứng công khai hoặc trạng thái bền vững nào thể hiện hợp đồng? | HTTP `201`, order mới có `status = PENDING` và `quantity = 2`. |
| **Ranh giới thật** | Thành phần nào phải thật để assertion có ý nghĩa? | Controller, service, JPA adapter và PostgreSQL. |
| **Lỗi cần khoanh vùng** | Nếu sai, khu vực nào được kiểm tra đầu tiên? | Request mapping, quy tắc tạo order, persistence/commit. |

Ví dụ một mô tả tốt:

> **Given** một `requestId` chưa tồn tại và sản phẩm hợp lệ, **When** gửi `POST /api/orders` với số lượng `2`, **Then** API trả `201` và PostgreSQL có đúng một order `PENDING` tương ứng với `requestId` đó.

Điều kiện “sản phẩm hợp lệ” nên đến từ fixture đã tạo rõ ràng hoặc một sản phẩm chuẩn được quản lý ổn định. Không nên để test bất ngờ thất bại vì sản phẩm từng có trong test khác đã bị xóa.

### Một test có được nhiều assertion không?

**Có.** “Một tình huống, một hành vi” không đồng nghĩa “một `assertThat`”. Để kiểm tra hành vi tạo order, có thể cần xác minh đồng thời HTTP `201`, response chứa mã order và một hàng dữ liệu chính xác đã được ghi. Chúng cùng củng cố **một kết quả nghiệp vụ thống nhất**.

Các assertion bắt đầu làm test quá rộng khi mỗi nhóm phục vụ một câu hỏi độc lập, chẳng hạn cùng lúc kiểm tra giảm tồn kho, định dạng email, retry payment và khả năng xóa order. Khi đó nên tách test theo hành vi.

Quy tắc hữu ích là hỏi: **Nếu assertion này sai, cùng yêu cầu nghiệp vụ và cùng nhóm thành phần đang được điều tra hay không?** Nếu không, cân nhắc tách thành tình huống khác.

## 4. Tách một test quá tải thành các tình huống có tên rõ ràng

Giả sử yêu cầu gồm tạo order, chống yêu cầu lặp, thông báo qua Kafka và rollback khi gặp lỗi. Một cấu trúc kém chẩn đoán có dạng:

```java
@Test
void createOrderEverythingWorks() {
    // Tạo tài khoản, tạo sản phẩm, tạo order.
    // Gửi lại requestId, kiểm tra duplicate.
    // Kích hoạt lỗi database để kiểm tra rollback.
    // Chờ event Kafka và xác minh consumer.
    // Thử timeout của payment client.
    // Sau đó mới assert tất cả kết quả.
}
```

Một thất bại ở bước đầu có thể làm các bước sau không chạy, khiến các lỗi độc lập bị che khuất. Ngay cả khi có nhiều assertion, người đọc khó phân biệt điều kiện tiên quyết hỏng với chức năng đang thử hỏng.

Thay bằng ma trận các tình huống:

| Tình huống riêng | Given tối thiểu | When duy nhất | Then cốt lõi | Ranh giới chính |
| --- | --- | --- | --- | --- |
| `createsValidOrder` | Sản phẩm hợp lệ; ID mới | Tạo order | `201` + order `PENDING` trong DB | API → service → DB |
| `rejectsDuplicateRequestId` | Một order có cùng ID đã tồn tại | Gửi request trùng | `409` theo contract + không có order thứ hai | API → service → DB |
| `rejectsInvalidQuantity` | ID mới; quantity bằng `0` | Tạo order | `400` + không có order mới | API → validation → DB |
| `rollsBackOnPersistenceFailure` | Có cách gây lỗi sau ghi trung gian | Kích hoạt giao dịch lỗi | Response lỗi theo contract + không còn dữ liệu ghi dở | Service → transaction → DB |
| `publishesOrderCreatedEvent` | Order đủ điều kiện; broker thật | Kích hoạt hành vi tạo/publish | Một event với key, payload phù hợp xuất hiện | Application/outbox → broker |
| `consumesDuplicateEventIdempotently` | Event ID và dữ liệu đích đã chuẩn bị | Gửi cùng event hai lần | Chỉ một tác dụng phụ nghiệp vụ được tạo | Broker → consumer → DB |

Mỗi test có thể chạy độc lập và cung cấp **tín hiệu lỗi riêng**. Có thể tái sử dụng helper tạo fixture và Testcontainers để giảm chi phí khởi tạo, nhưng không biến helper thành kịch bản ngầm có nhiều bước không liên quan.

Lưu ý `409`, `400`, `201` và tên event chỉ là **hợp đồng giả định của ví dụ**. Dự án khác có thể dùng idempotent success response, validation error type hoặc status khác. Test phải theo hợp đồng thật của ứng dụng.

## 5. Ví dụ JUnit + Spring TestContext + PostgreSQL Testcontainers

Giả sử ứng dụng Spring Boot có:

- `POST /api/orders` nhận `requestId`, `productId` và `quantity`;
- request hợp lệ trả HTTP `201`, body có `status = PENDING` và lưu hàng trong bảng `orders`;
- request trùng `requestId` trả `409 Conflict` và **không tạo thêm** bản ghi;
- bảng `orders(request_id, product_id, quantity, status)` đã được tạo qua migration, `request_id` là duy nhất;
- không có outbound payment/messaging bắt buộc trên luồng này, hoặc các phụ thuộc đó được cấu hình rõ và nằm ngoài phạm vi hai tình huống.

Hai bài test dưới đây có cùng hạ tầng nhưng kiểm tra **hai hành vi độc lập**. Test thứ hai **ghi fixture order đã tồn tại trực tiếp vào DB**, nhờ đó không phụ thuộc test thứ nhất phải tạo order thành công trước.

```java
import com.fasterxml.jackson.databind.JsonNode;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import java.util.List;
import java.util.Map;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@Testcontainers
class CreateOrderScenariosIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void usePostgres(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;

    // JUnit mặc định tạo instance riêng cho từng test method.
    private String requestId;

    @Test
    void givenNewId_whenCreate_thenReturn201AndPersistOnePendingOrder() {
        // Given: ID mới, không phụ thuộc dữ liệu test khác.
        requestId = UUID.randomUUID().toString();
        Map<String, Object> body = Map.of(
                "requestId", requestId,
                "productId", "SKU-42",
                "quantity", 2
        );

        // When: đúng một request tạo order.
        ResponseEntity<JsonNode> response =
                http.postForEntity("/api/orders", body, JsonNode.class);

        // Then: response và trạng thái DB cùng mô tả một kết quả.
        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.CREATED);
        assertThat(response.getBody()).isNotNull();
        assertThat(response.getBody().path("status").asText())
                .isEqualTo("PENDING");

        List<Map<String, Object>> rows = jdbc.queryForList(
                """
                select product_id, quantity, status
                from orders where request_id = ?
                """,
                requestId
        );
        assertThat(rows).hasSize(1);
        assertThat(rows.get(0).get("product_id")).isEqualTo("SKU-42");
        assertThat(((Number) rows.get(0).get("quantity")).intValue())
                .isEqualTo(2);
        assertThat(rows.get(0).get("status")).isEqualTo("PENDING");
    }

    @Test
    void givenExistingId_whenCreate_thenReturn409WithoutSecondOrder() {
        // Given: tạo fixture trực tiếp, độc lập với API create.
        requestId = UUID.randomUUID().toString();
        jdbc.update(
                """
                insert into orders(request_id, product_id, quantity, status)
                values (?, ?, ?, ?)
                """,
                requestId, "SKU-42", 2, "PENDING"
        );

        // When: thử đúng tình huống trùng requestId.
        ResponseEntity<JsonNode> response = http.postForEntity(
                "/api/orders",
                Map.of(
                        "requestId", requestId,
                        "productId", "SKU-42",
                        "quantity", 2
                ),
                JsonNode.class
        );

        // Then: response theo contract và không có thêm hàng.
        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.CONFLICT);
        Integer count = jdbc.queryForObject(
                "select count(*) from orders where request_id = ?",
                Integer.class,
                requestId
        );
        assertThat(count).isEqualTo(1);
    }

    @AfterEach
    void removeFixture() {
        if (requestId != null) {
            jdbc.update("delete from orders where request_id = ?", requestId);
        }
    }
}
```

Đây là **mẫu minh họa theo hợp đồng giả định**, cần điều chỉnh model, schema, migration, endpoint và bean cấu hình theo dự án. Các thư viện thường cần gồm `spring-boot-starter-test`, `spring-boot-starter-jdbc` nếu ứng dụng chưa có JDBC, PostgreSQL JDBC driver và các module Testcontainers JUnit Jupiter/PostgreSQL. Ví dụ dùng Java hỗ trợ text block (`"""`), Spring Boot có `TestRestTemplate` và Docker có thể khởi chạy container.

### Vì sao hai test dễ chẩn đoán hơn?

Nếu `givenNewId_whenCreate_thenReturn201AndPersistOnePendingOrder` đỏ ở HTTP status, kiểm tra API/controller/service; nếu HTTP đúng nhưng query rỗng, kiểm tra việc gọi persistence port, transaction commit, mapping và datasource. Nếu bản ghi có nhưng `quantity` sai, điều tra đường truyền field hoặc JPA mapping.

Nếu `givenExistingId_whenCreate_thenReturn409WithoutSecondOrder` đỏ, trọng tâm là xử lý request trùng hoặc constraint duy nhất. Vì fixture được đưa vào DB **trước request**, ta không cần phụ thuộc vào một lời gọi API tạo order khác để chuẩn bị điều kiện.

Hai test vẫn có nhiều assertion nhưng chúng bảo vệ hai **hành vi có tên và ranh giới rõ ràng**. Dữ liệu được nhận diện bằng UUID riêng giúp chúng không phụ thuộc thứ tự chạy.

### Những giới hạn cần nêu rõ

- Query JDBC sau HTTP response quan sát trạng thái DB tại thời điểm đó. Không tự suy ra event Kafka đã được gửi, đối tác thanh toán thật đã chạy hay mọi tình huống transaction đều đúng.
- `@SpringBootTest(RANDOM_PORT)` tạo request ở luồng server riêng. Đặt `@Transactional` trên test **không tự động rollback** những thay đổi được commit bởi server; cần cleanup/fixture isolation. Ví dụ chủ động dọn theo `requestId` trong `@AfterEach`.
- Nếu bảng có bảng con, khóa ngoại hoặc side effect khác, cleanup phải xử lý đúng quan hệ; trong CI song song nên dùng database/schema hoặc khóa dữ liệu được cô lập hợp lý.
- Test “trùng ID” chỉ mô tả request **tuần tự với dữ liệu đã tồn tại**. Nó **chưa** chứng minh không tạo trùng dưới race condition khi hai request cùng đến đồng thời; phải có tình huống concurrent riêng.
- Mã trên không chứng minh mức cô lập transaction/isolation hay rollback trong trường hợp lỗi; khi đó cần test phù hợp ở ranh giới transaction.

## 6. Dùng fixture để giữ tình huống độc lập

Một nguồn gây mơ hồ phổ biến là **Given quá dài**. Test “từ chối request trùng” mà phải tạo người dùng, mua hàng, thanh toán, gửi email và hoàn tất một order bằng nhiều API trước đó sẽ phụ thuộc mọi bước chuẩn bị. Khi bước chuẩn bị lỗi, test không còn trả lời được câu hỏi về duplicate.

Nên ưu tiên:

1. **Fixture tối thiểu:** chỉ tạo dữ liệu thực sự cần cho điều kiện ban đầu; bỏ trường không liên quan nếu schema cho phép.
2. **Điểm dựng dữ liệu thích hợp:** gọi API khi quy tắc tạo dữ liệu chính là điều cần thử; dùng repository/JDBC/fixture factory khi chỉ cần dựng trạng thái có sẵn.
3. **Định danh riêng:** ID ngẫu nhiên/correlation ID riêng cho mỗi test, kiểm tra đúng dữ liệu của lần chạy ấy.
4. **Cleanup có thể dự đoán:** xóa dữ liệu riêng của test hoặc dùng container/schema riêng; không xóa dữ liệu do test khác sở hữu.
5. **Cấu hình được cố định:** migration, timezone, clock giả khi cần, feature flag và phiên bản image rõ ràng.

Trường hợp dựng fixture bằng SQL trực tiếp sẽ bỏ qua validation và domain invariant. Điều này chấp nhận được **khi fixture biểu diễn trạng thái hợp lệ thực sự tồn tại trong production**. Nếu SQL tạo trạng thái không thể xảy ra, test có thể kiểm tra một tình huống nhân tạo và đưa ra kết luận sai. Khi fixture cần nhiều quan hệ và quy tắc, hãy dùng builder hoặc factory đảm bảo invariant thay vì lặp lại chuỗi thao tác UI/API không liên quan.

### Transaction và rollback có ảnh hưởng tới độ hẹp thế nào?

Một test đặt `@Transactional` rồi gọi repository, query trong cùng transaction và đọc thấy dữ liệu không có nghĩa dữ liệu đã commit. Test có thể rollback khi kết thúc, còn production phụ thuộc ranh giới transaction của service hoặc message handler.

Nếu câu hỏi là **“khi bước ghi thứ hai thất bại, không còn bản ghi ghi dở”**, tạo một tình huống chuyên biệt:

```text
Given: một request với dữ liệu hợp lệ, cơ chế gây lỗi ở bước ghi thứ hai
When:  kích hoạt use case trong ranh giới transaction thật
Then:  nhận lỗi đúng contract; từ một quan sát sau khi transaction đóng,
       không tìm thấy dữ liệu của bước ghi thứ nhất bị lưu dở.
```

Không gộp cùng test ấy với kiểm tra thành công, gửi Kafka, retry thanh toán hoặc dọn dữ liệu phức tạp. Ghi rõ lỗi được kích hoạt ở đâu; không dùng lỗi ngẫu nhiên từ môi trường làm dữ liệu thử.

## 7. Với messaging, một tình huống cần có một điểm quan sát chính

Test bất đồng bộ hay bị biến thành kịch bản quá tải vì phải chờ nhiều thứ: publisher, broker, consumer, database, email. Trước tiên hãy quyết định muốn kiểm tra phần nào:

| Câu hỏi | Khi nào nên tách thành test riêng? | Điểm quan sát chính |
| --- | --- | --- |
| Producer có phát event đúng không? | Khi rủi ro ở serialization, key, header, topic | Message trên broker thật. |
| Consumer có xử lý event không? | Khi rủi ro ở deserialization, mapping, ghi DB | Trạng thái DB hoặc tác dụng phụ do consumer tạo. |
| Redelivery có gây tác dụng phụ trùng không? | Khi consumer cần idempotent | Sau khi gửi trùng cùng event ID, tác dụng phụ tồn tại đúng một lần. |
| Outbox được commit cùng order không? | Khi cần bảo toàn atomicity ở database | Hàng order và hàng outbox trong cùng transaction. |
| Hệ thống có retry khi broker tạm lỗi không? | Khi kiểm tra resilience và backoff | Tần suất/điều kiện retry có thể quan sát, kết quả sau khi phục hồi. |

Ví dụ test consumer nên có một `eventId` riêng, publish message vào broker thật, rồi chờ đến khi **điều kiện nghiệp vụ** đúng:

```java
// Ví dụ ý tưởng: fixture và broker thật đã được cấu hình.
kafkaTemplate.send("order-created", eventId, payload).get();

await().atMost(Duration.ofSeconds(10)).untilAsserted(() -> {
    Integer count = jdbc.queryForObject(
            "select count(*) from processed_events where event_id = ?",
            Integer.class,
            eventId
    );
    assertThat(count).isEqualTo(1);
});
```

Đoạn trích giả định có `KafkaTemplate`, Awaitility, bảng `processed_events` và consumer thật. `get()` chỉ chờ producer send hoàn tất theo hợp đồng client, không chứng minh consumer đã chạy; assertion bên trong `untilAsserted` mới quan sát tác dụng phụ của consumer. Cần timeout hữu hạn; không dùng `Thread.sleep(5000)` làm đồng bộ cố định.

Nếu test đỏ vì timeout, ghi lại event ID và trạng thái broker/consumer để phân biệt “không publish”, “consumer chưa nhận”, “consumer xử lý lỗi” với “assert sai dữ liệu”. Tránh trộn thêm thông báo email hoặc nghiệp vụ thanh toán vào cùng test consumer.

## 8. Ma trận giúp tách nguyên nhân thất bại

Một test dễ chẩn đoán không yêu cầu mọi lỗi đều có **duy nhất một** nguyên nhân. Nhiều lỗi có thể tạo cùng triệu chứng. Mục tiêu là thu hẹp **nhóm nguyên nhân có khả năng**, có dữ liệu quan sát đủ rõ để tiếp tục điều tra.

| Triệu chứng | Bằng chứng cần nhìn tiếp | Nhóm nguyên nhân hợp lý |
| --- | --- | --- |
| HTTP `500` trong test tạo order hợp lệ | Response body/log theo correlation ID, nguyên nhân exception | Wiring, validation không mong đợi, service, DB connection/constraint. |
| HTTP `201` nhưng DB không có order | Query đúng datasource và request ID, transaction log, mapping | Ghi chưa được gọi, async path, rollback/commit, query sai nguồn dữ liệu. |
| DB có order nhưng `quantity` sai | Request payload, DTO mapping, domain object, SQL/JPA mapping | Mất field hoặc chuyển đổi dữ liệu sai. |
| Trùng request mà trả `201` tạo thêm row | Unique constraint, logic idempotency, số row trước/sau | Thiếu kiểm tra trùng, thiếu constraint hoặc xử lý race. |
| Không thấy Kafka event sau timeout | Outbox row, publisher log, broker topic/key, consumer group | Không tạo event, sai topic, producer lỗi, consumer/điểm quan sát sai. |
| Test chạy đơn lẻ xanh, chạy suite đỏ | Fixture collision, clock, transaction, shared container, parallel execution | Rò rỉ trạng thái, thứ tự chạy, tranh chấp tài nguyên. |

Tình huống càng hẹp và tên test càng mô tả đúng hành vi, thông tin lỗi của CI càng gần với vị trí cần sửa.

## 9. Quy tắc viết tên và tổ chức test để hỗ trợ điều tra

Tên test tốt phản ánh **điều kiện quan trọng, hành động và kết quả**:

```java
// Thường khó hiểu khi CI báo đỏ
void testOrder();
void testHappyPathAndErrors();
void shouldWork();

// Diễn đạt đúng một hành vi
void givenValidOrder_whenCreate_thenPersistPendingOrder();
void givenDuplicateRequestId_whenCreate_thenRejectWithoutNewRow();
void givenInvalidQuantity_whenCreate_thenReturn400WithoutPersisting();
void givenDatabaseFailure_whenCreate_thenRollbackOrderWrite();
void givenDuplicateEvent_whenConsume_thenApplyBusinessEffectOnce();
```

Không cần đưa mọi chi tiết kỹ thuật vào tên: “PostgreSQL 16.2”, “container khởi tạo lúc 07:00”, “entity manager clear” thường thuộc phần setup hoặc report. Tên nên giữ ổn định theo hợp đồng nghiệp vụ, còn thông tin môi trường được cung cấp khi chẩn đoán lỗi.

Một cách tổ chức hợp lý cho suite:

```text
integration/
  persistence/
    JpaOrderAdapterIT
  api/
    CreateOrderScenariosIT
    OrderValidationIT
  messaging/
    OrderEventProducerIT
    OrderEventConsumerIT
  transactions/
    OrderRollbackIT
```

Đây chỉ là sơ đồ tổ chức ví dụ, không cần đổi cấu trúc dự án đang có nếu cách đặt hiện tại đã rõ và quản lý tốt. Những test cần cùng container có thể chia sẻ cơ chế provision phù hợp, miễn dữ liệu nghiệp vụ không bị chia sẻ ngoài ý muốn.

### Tránh assertion khó phân tích

```java
// Khó hiểu: kết quả sai có thể nằm ở bất kỳ tầng nào.
assertThat(response.toString() + rows + events)
        .contains("PENDING");

// Rõ hơn: xác định từng bề mặt quan sát của cùng hành vi.
assertThat(response.getStatusCode()).isEqualTo(HttpStatus.CREATED);
assertThat(rows).hasSize(1);
assertThat(rows.get(0).get("status")).isEqualTo("PENDING");
```

Lỗi assertion thứ hai và thứ ba cho biết dữ liệu DB sai theo các cách khác nhau. Nếu cả response và database là kết quả của một hành vi “tạo order thành công”, chúng có thể cùng nằm trong một test; nếu việc publish email là yêu cầu khác, hãy có test riêng.

## 10. Khi nào **không** nên tách nhỏ hơn nữa?

Tách tình huống có giá trị khi giúp chẩn đoán và bảo vệ hợp đồng. Tách quá mức có thể làm mất bằng chứng về sự phối hợp thật:

- Nếu test chỉ xác nhận controller trả `201` với service mock, nó không bảo vệ đường đi đến PostgreSQL. Muốn xác nhận “HTTP tạo order và lưu DB”, phải đi qua cả ranh giới cần thiết.
- Nếu chỉ kiểm tra repository lưu được một record, nó không chứng minh service truyền đúng quantity hoặc đặt transaction phù hợp.
- Nếu producer test xác minh event đúng nhưng không có test nào kiểm tra service **thực sự kích hoạt** producer sau khi commit, có thể bỏ lọt lỗi dây nối giữa các lớp.

Do đó, chiến lược hợp lý có **một số tình huống tích hợp xuyên suốt** cho những hành vi quan trọng, song song với các test adapter và component hẹp để khoanh vùng lỗi. Không cần viết một mega-test làm tất cả, cũng không cần thay toàn bộ test bằng unit test ngắn.

Có thể dùng nguyên tắc:

> **Giữ đủ lớp thật để kiểm tra điều cần tin cậy; giữ đủ ít hành vi để khi sai có thể truy nguyên nhân.**

## 11. Checklist trước khi đưa tình huống lên CI

- [ ] Tên test nói rõ **một hành vi** và kết quả mong đợi.
- [ ] `Given` chỉ chứa những điều kiện bắt buộc để kích hoạt hành vi ấy.
- [ ] `When` có một tác động chính, không phải chuỗi nghiệp vụ không liên quan.
- [ ] Các assertion xác minh một hợp đồng nhất quán và có thông báo lỗi dễ đọc.
- [ ] Ranh giới API/service/database/broker/client thật hoặc stub được công bố rõ.
- [ ] Fixture dùng ID riêng, độc lập thứ tự test, không phụ thuộc dữ liệu thừa từ test trước.
- [ ] Transaction và cách đọc dữ liệu không khiến test đỗ giả vì state chưa commit.
- [ ] Với bất đồng bộ, có chờ theo điều kiện, timeout giới hạn và ID dùng để truy vết.
- [ ] Cleanup không đụng dữ liệu của test khác; có chiến lược chạy song song khi cần.
- [ ] Nếu test đỏ, từ tên và assertion có thể chỉ ra **vùng cần điều tra trước**.

## 12. Bài tập phân rã tình huống

Cho một test ban đầu:

> “Đăng nhập, tạo order, thanh toán, gửi event, đợi consumer, kiểm tra tồn kho rồi thử thanh toán lại để chắc chắn không trùng”.

Hãy thiết kế lại thành các test độc lập. Một phương án:

1. **Order creation:** request hợp lệ → `201` và một order trong DB.
2. **Payment authorization:** order ở trạng thái đủ điều kiện → cổng thanh toán được gọi đúng contract; khi cần tương thích thực, test sandbox riêng.
3. **Event publication:** order chuyển trạng thái theo contract → event có key, payload đúng xuất hiện trên broker.
4. **Consumer effect:** message hợp lệ → trạng thái tồn kho thay đổi đúng một lần.
5. **Duplicate payment:** payment identifier đã tồn tại → hệ thống không thực hiện tác dụng phụ thanh toán thứ hai.

Với mỗi test, viết Given, When, Then và ranh giới thật. Nếu test “duplicate payment” phải đi lại toàn bộ chu trình đăng nhập–tạo order–thanh toán, hãy thử dựng trực tiếp trạng thái “đã thanh toán” bằng fixture hợp lệ. Chỉ dùng toàn chu trình làm setup nếu chính việc nối các bước là điều đang được kiểm chứng.

**Câu hỏi tự kiểm tra:** Nếu `Consumer effect` thất bại trong khi `Event publication` vẫn xanh, khả năng tìm lỗi đã thu hẹp ở đâu? Bạn có thể ưu tiên consumer, deserialize, transaction ghi tồn kho hoặc phép quan sát của test, thay vì bắt đầu từ controller và service tạo order. Đây chính là giá trị chẩn đoán của việc tách tình huống.

## Kết luận

Một integration test tốt không nhất thiết ngắn về số dòng hay số thành phần thật. Nó cần **đủ hẹp về hành vi** để mỗi lần thất bại mang ý nghĩa rõ: dữ liệu ban đầu đã biết, hành động có chủ đích, ranh giới thật được mô tả và kết quả được quan sát chính xác. Tách các nhánh thành công, validation, duplicate, transaction và messaging thành tình huống riêng giúp CI báo lỗi có ích, giảm phụ thuộc thứ tự và dễ tái hiện. Đồng thời, giữ những lớp tích hợp thật cần thiết để các test vẫn chứng minh được sự phối hợp của hệ thống thay vì chỉ kiểm tra mock.
