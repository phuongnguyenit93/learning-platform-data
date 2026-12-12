# Những điều một integration test thành công có thể và chưa thể chứng minh

## 1. Kết quả “PASS” thực sự có nghĩa gì?

Trong chương **Tổng quan tích hợp** của module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, mục tiêu là học cách thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và các phụ thuộc bên ngoài. JUnit, Spring TestContext, Testcontainers, fixture, transaction và cách cô lập dữ liệu giúp tạo bằng chứng đáng tin cậy trong CI. Tuy nhiên, trước khi viết thêm test, cần hiểu chính xác **bằng chứng mà một test chạy xanh cung cấp**.

Một integration test thành công có thể được phát biểu cẩn trọng như sau:

> Với phiên bản mã, cấu hình, môi trường, dữ liệu đầu vào và các phụ thuộc được thiết lập trong lần chạy này, hành vi thực tế đã thỏa **những điều kiện mà test kiểm tra**.

Đây là một kết luận **có điều kiện và có phạm vi**, không phải chứng nhận rằng toàn bộ hệ thống luôn đúng. Nếu test chỉ gọi `POST /api/orders`, kiểm tra HTTP `201 Created` rồi dừng lại, nó đã quan sát phản hồi HTTP thành công; bản thân việc chạy xanh chưa chứng minh có bản ghi order trong PostgreSQL, có event gửi đến Kafka hay có cơ chế tránh tạo order trùng.

Có thể hình dung mức độ của lời kết luận qua bốn phần:

```text
BẰNG CHỨNG CỦA MỘT TEST
  Phạm vi được chạy:  HTTP → controller → service → repository → database
  Điều kiện thí nghiệm: phiên bản mã + config + fixture + phụ thuộc
  Quan sát:            HTTP status/body, hàng dữ liệu, event, exception...
  Assertion:           điều kiện cụ thể mà test so sánh với quan sát

PASS ⇒ Các assertion đúng trong lần thực thi có điều kiện ở trên.
PASS ⇏ Mọi đường chạy, dữ liệu và môi trường đều đúng.
```

Khi đọc một báo cáo kiểm thử, câu hỏi quan trọng hơn “bao nhiêu test xanh?” là **“test này quan sát ranh giới nào và có assertion nào bảo vệ yêu cầu nào?”**

## 2. Một integration test tốt có thể xác nhận những gì?

Khả năng kết luận phụ thuộc vào **thành phần nào thực sự tham gia** và **điều gì được quan sát**. Một test có thể hỗ trợ các kết luận sau, nếu thiết kế tương ứng:

| Điều có thể xác nhận | Điều kiện để kết luận có cơ sở |
| --- | --- |
| API và các lớp bên trong phối hợp đúng cho một kịch bản | Gửi request qua điểm vào thật, để controller/service/repository thật xử lý, assert response và tác dụng phụ liên quan. |
| Cấu hình tích hợp hoạt động trong môi trường test | Context khởi tạo thành công, datasource/client được kết nối tới phụ thuộc định thử, thao tác thực sự đi qua cấu hình đó. |
| Mapping, schema và câu lệnh SQL dùng được với database được kiểm tra | Dùng database thật như PostgreSQL qua Testcontainers; chạy migration và thực hiện ghi/đọc thực tế. |
| Dữ liệu được lưu với trạng thái đúng | Sau thao tác, truy vấn bằng kết nối độc lập hoặc cơ chế quan sát thích hợp, assert bản ghi và giá trị có ý nghĩa. |
| Giao dịch rollback trong trường hợp lỗi cụ thể | Chủ động gây lỗi đã định, kiểm tra phản hồi và trạng thái dữ liệu **sau** lỗi, bao gồm dữ liệu không được commit. |
| Producer tạo một thông điệp có cấu trúc mong đợi | Quan sát thông điệp ở broker hoặc đầu nhận thực, assert key, header, payload và correlation ID. |
| Consumer xử lý thông điệp trong điều kiện được thử | Đưa message vào broker thật, đợi có giới hạn và assert trạng thái nghiệp vụ mà consumer tạo ra. |
| Một lỗi tích hợp đã biết không tái diễn | Viết test cố định đầu vào và điều kiện dẫn tới lỗi đó, bảo đảm assertion thất bại khi lỗi quay lại. |

Ví dụ, một test gọi API đặt hàng và kiểm tra hàng tương ứng trong PostgreSQL có thể cho thấy **luồng HTTP → ứng dụng → PostgreSQL hoạt động cho dữ liệu thử nghiệm đó**. Nếu Kafka không hiện diện trong luồng hoặc không được quan sát, không thể dùng test ấy làm bằng chứng giao event thành công.

Từ “có thể xác nhận” ở đây không đồng nghĩa chứng minh bằng toán học cho mọi đầu vào. Mỗi lần chạy là một mẫu quan sát. Chất lượng bằng chứng tăng khi môi trường giống nơi triển khai ở những điểm có ảnh hưởng, fixture thực tế, assertion đủ mạnh và test lặp lại ổn định.

## 3. Những điều một test xanh **chưa thể** chứng minh

### 3.1. Không chứng minh những đường đi chưa được chạy

Đường đi thành công của một đơn hàng không chứng minh được các đường đi khi hết hàng, payload sai, thiếu quyền, database timeout, client gửi yêu cầu lặp hay hai request đồng thời. Một input hợp lệ không đại diện cho mọi tổ hợp input, trạng thái ban đầu và lịch thực thi.

Ngay cả một suite lớn cũng chỉ kiểm tra **tập hữu hạn tình huống**. Vì thế, số lượng test xanh không thay cho việc chọn kịch bản rủi ro cao: sai schema, lỗi transaction, race condition, retry, migration hay contract thay đổi.

### 3.2. Không chứng minh mọi phụ thuộc đều tương thích nếu có mock hoặc stub

Ví dụ, dùng WireMock để mô phỏng đối tác thanh toán có thể xác nhận ứng dụng gửi request đúng định dạng và xử lý response đã dựng. Nó **không** xác nhận đối tác thật đang sẵn sàng, chấp nhận request đó, giữ nguyên contract hoặc có cùng chính sách rate limit.

Tương tự, mock repository làm giảm phạm vi còn tương tác giữa service và repository mock. Test như vậy hữu ích cho logic điều phối nhưng không chứng minh Hibernate mapping, SQL hay transaction hoạt động với database thật.

### 3.3. Không bảo đảm hành vi ở production

Testcontainers giúp dùng PostgreSQL hoặc broker thật trong test, nhưng production vẫn có thể khác về phiên bản, cấu hình transaction, dữ liệu lớn, độ trễ mạng, certificate, số kết nối, quyền truy cập, replication hay topology nhiều node.

Chạy xanh trên máy cá nhân hoặc CI chỉ là bằng chứng cho môi trường đã chạy. Muốn tin cậy hơn cần bổ sung contract test, kiểm thử staging, giám sát sau triển khai và các kiểm thử phi chức năng theo rủi ro.

### 3.4. Không chứng minh hiệu năng, khả năng chịu tải hoặc an toàn thông tin

Một request hoàn tất trong integration test không suy ra hệ thống đáp ứng hàng nghìn request mỗi giây hoặc không có deadlock. Việc endpoint trả `201` không chứng minh các role khác không thể gọi endpoint, dữ liệu nhạy cảm được bảo vệ hoặc mọi lỗ hổng đã được loại bỏ.

Các khẳng định này cần thiết kế test riêng: concurrency/load, fault injection, security/authorization và kiểm thử khả năng phục hồi.

### 3.5. Không bảo đảm “exactly once” từ một lần quan sát event

Nếu test phát một message và thấy consumer xử lý đúng một lần, điều đó chỉ xác nhận lần chạy đã quan sát. Nó chưa chứng minh consumer không xử lý trùng khi broker redeliver, khi ack bị mất hoặc sau khi tiến trình bị khởi động lại. Để đánh giá idempotency, phải cố ý đưa trùng message hoặc mô phỏng retry, rồi kiểm tra tác dụng phụ chỉ được ghi một lần.

### 3.6. Không chứng minh test đáng tin cậy nếu assertion quá yếu

Một test không có assertion có ý nghĩa vẫn có thể xanh. Chẳng hạn, `assertThat(response).isNotNull()` không chứng minh server trả đúng status hay dữ liệu; kiểm tra chỉ “không ném exception” có thể bỏ lọt sai lệch nghiệp vụ. Ngược lại, test phụ thuộc vào thứ tự chạy, thời gian chờ cố định hay dữ liệu dùng chung có thể đỏ ngẫu nhiên dù sản phẩm không lỗi.

**Độ tin cậy của kết luận** luôn bị giới hạn bởi độ tin cậy của môi trường, dữ liệu và bộ assertion.

## 4. Phạm vi thực tế thay đổi theo cách dựng test

Hai bài test có cùng tên `shouldCreateOrder()` nhưng sử dụng hạ tầng khác nhau có thể cung cấp bằng chứng rất khác:

| Cách dựng test | Có thể kết luận | Không nên kết luận |
| --- | --- | --- |
| Service thật + repository mock | Service gọi repository với dữ liệu dự kiến trong tình huống được dựng. | SQL, mapping và commit vào PostgreSQL đúng. |
| `@SpringBootTest` + H2 in-memory | Luồng tích hợp hoạt động với cấu hình và SQL tương thích H2. | SQL đặc thù PostgreSQL hoặc migration production hoạt động tương tự. |
| Spring Boot + HTTP thực + PostgreSQL Testcontainers | Request đi qua các lớp thật và dữ liệu được lưu/đọc trên PostgreSQL trong tình huống thử. | Kafka, đối tác HTTP hay production cluster hoạt động nếu chúng chưa tham gia. |
| HTTP client thật + WireMock | Client serialize request và xử lý các response được stub đúng như assertion. | Dịch vụ đối tác thật chấp nhận request hoặc đang hoạt động. |
| Producer/consumer thật + broker Testcontainers | Gửi/nhận và xử lý thông điệp được thử thành công trên broker đó. | Không bao giờ trùng event, không bao giờ mất message hoặc đạt throughput production. |
| Test từ giao diện người dùng qua nhiều hệ thống | Luồng end-to-end được thử hoạt động trong môi trường được dựng. | Mọi tích hợp và mọi tình huống lỗi đều đúng. |

Lưu ý: tên annotation không tự chứng minh đường đi. `@SpringBootTest` chỉ mô tả cách tạo Spring context. Một `@MockBean`/`@MockitoBean`, profile thay datasource, hàng đợi giả hoặc bean thay thế có thể làm ranh giới test ngắn hơn nhiều so với tên gọi “integration test”.

## 5. Ví dụ: từ “API trả 201” đến bằng chứng dữ liệu đã lưu

Giả sử dịch vụ có hợp đồng:

- `POST /api/orders` nhận `requestId`, `productId` và `quantity`.
- Với yêu cầu hợp lệ, API trả `201 Created` và `status = PENDING`.
- Ứng dụng lưu đúng một hàng vào bảng `orders(request_id, status, quantity)`.

Một test chỉ assert `201` sẽ bỏ lọt lỗi “API trả thành công nhưng không lưu dữ liệu”. Ví dụ sau dùng **JUnit 5**, **Spring Boot Test** và **PostgreSQL qua Testcontainers** để quan sát cả HTTP và trạng thái cơ sở dữ liệu:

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
class CreateOrderIntegrationTest {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void configureDatabase(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired
    TestRestTemplate http;

    @Autowired
    JdbcTemplate jdbc;

    private String requestId;

    @Test
    void createOrder_returnsCreatedAndPersistsOrder() {
        // Given: requestId riêng cho lần chạy này.
        requestId = UUID.randomUUID().toString();
        Map<String, Object> request = Map.of(
                "requestId", requestId,
                "productId", "SKU-42",
                "quantity", 2
        );

        // When: đi qua cổng HTTP thật của ứng dụng.
        ResponseEntity<JsonNode> response =
                http.postForEntity("/api/orders", request, JsonNode.class);

        // Then: API đáp ứng contract được chọn.
        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.CREATED);
        assertThat(response.getBody()).isNotNull();
        assertThat(response.getBody().path("status").asText())
                .isEqualTo("PENDING");

        // Và PostgreSQL có đúng một hàng với dữ liệu dự kiến.
        List<Map<String, Object>> rows = jdbc.queryForList(
                "select status, quantity from orders where request_id = ?",
                requestId
        );
        assertThat(rows).hasSize(1);
        assertThat(rows.get(0).get("status")).isEqualTo("PENDING");
        assertThat(((Number) rows.get(0).get("quantity")).intValue())
                .isEqualTo(2);
    }

    @AfterEach
    void cleanUp() {
        if (requestId != null) {
            jdbc.update("delete from orders where request_id = ?", requestId);
        }
    }
}
```

**Giả định của ví dụ:** ứng dụng có endpoint/schema vừa nêu, đã cấu hình migration hoặc cơ chế tạo schema tương ứng, và phụ thuộc test gồm `spring-boot-starter-test`, `org.testcontainers:junit-jupiter` cùng module PostgreSQL của Testcontainers. Đây là một mẫu để điều chỉnh theo domain, chưa phải mã có thể dán vào bất kỳ dự án nào mà chạy ngay.

Ví dụ chủ ý dùng `RANDOM_PORT` để request đi qua HTTP server, dùng `JdbcTemplate` truy vấn PostgreSQL theo `requestId` duy nhất và dọn dữ liệu sau test. Nó tránh việc một bản ghi cũ hoặc test khác làm assertion đỗ oan. Với schema có bảng con hay quan hệ khóa ngoại, fixture cleanup phải xử lý đúng quan hệ dữ liệu; trong hệ thống thực tế nên có chiến lược reset/cô lập dữ liệu thống nhất cho toàn suite.

**Có thể phát biểu sau khi test PASS:**

> Với cấu hình và dữ liệu thử này, endpoint tạo order đã trả `201`, trạng thái response là `PENDING` và PostgreSQL trong container chứa đúng một hàng được xác định bởi `requestId`, có `status`/`quantity` như mong đợi.

**Chưa thể phát biểu:** “Mọi order đều được lưu đúng”, “đã có event gửi đến broker”, “không thể tạo trùng khi retry”, “mọi trường hợp lỗi đều rollback”, hoặc “production chắc chắn hoạt động”.

Trong mô hình HTTP thật ở trên, request được xử lý qua một luồng server riêng. Không nên giả định đặt `@Transactional` trên phương thức test sẽ rollback tất cả ghi dữ liệu trong request; transaction của luồng test và transaction server không tự động là một. Muốn chứng minh rollback, hãy tạo lỗi có kiểm soát và quan sát dữ liệu **sau** khi request lỗi.

## 6. Biến một phát biểu mạnh thành bộ bằng chứng phù hợp

Để tăng phạm vi kết luận, thêm các test theo **yêu cầu quan sát được**, không chỉ thêm các tên test:

| Muốn có cơ sở phát biểu | Kịch bản / phép kiểm tra cần bổ sung |
| --- | --- |
| “Order được lưu thành công” | Gửi HTTP request, assert response và đọc bản ghi từ database thật. |
| “Dữ liệu không lưu dở khi lỗi” | Tạo lỗi sau bước ghi trung gian, assert transaction rollback và không còn dữ liệu không hợp lệ. |
| “Request lặp không tạo hai order” | Gửi lại cùng idempotency key/request ID, assert response theo contract và số bản ghi/tác dụng phụ chỉ là một. |
| “Event được publish” | Tích hợp broker thật, đọc thông điệp ở topic/queue đích và assert key, payload, header. |
| “Consumer xử lý được event” | Gửi message thật vào broker, chờ kết quả có giới hạn, xác minh dữ liệu hoặc trạng thái do consumer thay đổi. |
| “Consumer an toàn trước redelivery” | Gửi trùng cùng event ID, assert chỉ một tác dụng phụ nghiệp vụ tồn tại. |
| “Client phản ứng đúng với lỗi đối tác” | Dựng response `429`/`500`/timeout có kiểm soát, assert retry/backoff/fallback theo contract; dùng môi trường đối tác thật khi cần kiểm chứng tương thích. |
| “Người không có quyền không tạo order” | Gửi request có token/role không hợp lệ qua ranh giới xác thực thật, assert bị từ chối và không sinh dữ liệu. |
| “Hệ thống chịu tải mục tiêu” | Chạy kiểm thử tải với mức concurrent user, workload, dữ liệu và ngưỡng latency/error-rate rõ ràng. |

Đặc biệt với xử lý bất đồng bộ, tránh dùng `Thread.sleep(5000)` làm bằng chứng ổn định. Thay bằng chờ có điều kiện và timeout hữu hạn, ví dụ Awaitility đợi đến khi bản ghi sự kiện xuất hiện:

```java
await().atMost(Duration.ofSeconds(10)).untilAsserted(() -> {
    assertThat(eventRepository.findByEventId(eventId)).hasSize(1);
});
```

Ví dụ này chỉ có ý nghĩa nếu `eventRepository` là nguồn quan sát thật liên quan đến contract và bản ghi được tạo bởi consumer đang kiểm tra. Điều kiện chờ giúp giảm flakiness nhưng **không** chứng minh hệ thống luôn xử lý dưới 10 giây ở mọi môi trường. Nếu muốn xác nhận “không có bản ghi trùng”, phải thiết kế riêng phép quan sát sau khi đưa message trùng hoặc mô phỏng redelivery.

## 7. Các nguồn tạo “ảo giác an toàn” dù CI báo xanh

1. **Assert sai thứ cần chứng minh.** Chỉ kiểm tra status HTTP nhưng kết luận đã commit database; chỉ kiểm tra method mock được gọi nhưng kết luận message đã đến broker.
2. **Thay thành phần thật bằng test double mà không nhận ra.** Một profile có thể dùng H2, bean mock hoặc fake client; phải biết ranh giới thực sự được kích hoạt.
3. **Dữ liệu test làm sai lệch quan sát.** Bản ghi còn từ test trước, key cố định hoặc fixture chia sẻ có thể khiến câu truy vấn trả “đúng” dù hành vi lần này sai.
4. **Test tự rollback che mất lỗi transaction.** Đọc dữ liệu bên trong cùng transaction test không tương đương xác minh dữ liệu đã commit; với HTTP riêng luồng, rollback của test không bao phủ mọi tác dụng phụ.
5. **Assert trước khi hệ bất đồng bộ hoàn tất.** Query quá sớm làm test đỏ ngẫu nhiên; ngủ cố định quá dài vừa chậm vừa không đáng tin.
6. **Bỏ qua lỗi trong đường phụ.** API trả `201` trong khi publish event thất bại hoặc outbox không ghi được, nếu test không kiểm tra tác dụng phụ đó.
7. **Môi trường test khác điểm rủi ro ở production.** Khác DB engine, phiên bản schema, cấu hình isolation hay auth có thể làm CI xanh trong khi triển khai lỗi.
8. **Phụ thuộc thứ tự và tài nguyên dùng chung.** Chạy đơn lẻ xanh nhưng chạy song song thì lỗi; chất lượng bằng chứng thấp vì điều kiện chạy không được kiểm soát.

Sửa các nguồn sai lệch này thường làm giá trị của 10 test hiện có tăng hơn việc thêm 100 test chỉ lặp lại cùng một assertion yếu.

## 8. Cách diễn đạt kết quả kiểm thử có trách nhiệm

Khi báo cáo cho kỹ sư khác hoặc người ra quyết định, hãy ghi rõ **phạm vi, quan sát, điều kiện và giới hạn**. So sánh:

| Diễn đạt dễ gây hiểu nhầm | Diễn đạt có thể bảo vệ bằng bằng chứng |
| --- | --- |
| “Đặt hàng đã hoạt động hoàn hảo.” | “Luồng tạo order với payload hợp lệ đã trả `201` và lưu đúng một record trong PostgreSQL Testcontainers.” |
| “Tích hợp thanh toán đã được xác nhận.” | “Client gọi endpoint mô phỏng theo contract hiện tại và xử lý response `200`, `400`, `500` trong các case đã dựng.” |
| “Kafka xử lý exactly once.” | “Khi gửi cùng event ID hai lần trong test, consumer chỉ tạo một bản ghi nghiệp vụ theo assertion của kịch bản đó.” |
| “Test transaction đều xanh nên không thể mất dữ liệu.” | “Kịch bản lỗi có kiểm soát đã rollback các thay đổi trong DB được quan sát; các trường hợp crash và lỗi phân tán cần thử riêng.” |
| “CI xanh nên triển khai không có rủi ro.” | “Suite tích hợp trong CI đã qua trên image, config và fixture được công bố; rủi ro production ngoài phạm vi test vẫn cần theo dõi.” |

Với mỗi test, có thể dùng mẫu lập luận:

> **Trong** môi trường [cấu hình, dependency, version], **khi** thực hiện [đầu vào và thao tác], **thì** quan sát được [response/trạng thái/event] thỏa [assertion]. **Test này chưa bao phủ** [đường lỗi, phụ thuộc hoặc điều kiện chưa thử].

Cách viết này giúp test trở thành tài liệu sống về hành vi đã kiểm chứng, đồng thời làm lộ những khoảng trống cần ưu tiên.

## 9. Checklist trước khi tin một integration test xanh

- **Ranh giới:** request thật đi qua những thành phần nào? Thành phần nào bị mock/stub hoặc bị tắt?
- **Môi trường:** test chạy với DB/broker, schema, version, profile và configuration nào?
- **Assertion:** có kiểm tra kết quả nghiệp vụ và tác dụng phụ phù hợp, hay chỉ kiểm tra status/không có exception?
- **Transaction:** kết quả đang đọc từ transaction của test hay từ trạng thái đã commit?
- **Dữ liệu:** fixture có hợp lệ, nhận diện được dữ liệu của lần chạy, và được dọn/cô lập khi chạy song song?
- **Bất đồng bộ:** có đợi theo điều kiện với timeout hợp lý và xác minh đúng đầu nhận?
- **Kịch bản lỗi:** đã thử input sai, timeout, retry, rollback, redelivery hoặc duplicate theo rủi ro?
- **Kết luận:** câu phát biểu sau test có vượt ra ngoài dữ liệu đã thực sự quan sát không?

### Bài tập suy luận

Giả sử test `createOrder()` tạo Spring context, mock `PaymentClient`, gửi request HTTP, thấy `201` và kiểm tra order đã lưu trong PostgreSQL Testcontainers. Hãy đánh giá ba phát biểu:

1. **“Đã kiểm tra được dữ liệu order lưu trong PostgreSQL ở kịch bản hợp lệ.”** Có cơ sở, nếu assertion đọc đúng bản ghi mới tạo và schema/test data được kiểm soát.
2. **“Đã kiểm tra được hệ thống thanh toán thật chấp nhận giao dịch.”** Chưa có cơ sở, vì `PaymentClient` đang bị mock.
3. **“Đã bảo đảm không tạo đơn trùng khi retry.”** Chưa có cơ sở, vì chưa gửi request lặp và chưa kiểm tra idempotency.

Hãy bổ sung một test khác gửi lại cùng `requestId` hai lần, rồi assert số bản ghi và response theo contract. Sau đó mới có bằng chứng cụ thể hơn cho **trường hợp retry được thử**, vẫn chưa bao phủ mọi hình thái concurrency và lỗi phân tán.

## Kết luận

Một integration test thành công là **bằng chứng thực nghiệm có giới hạn nhưng rất hữu ích**: một tương tác thật đã thỏa những assertion có ý nghĩa, trong điều kiện được kiểm soát. Giá trị của test đến từ việc xác định đúng ranh giới tích hợp, dùng phụ thuộc phù hợp, quan sát trạng thái thật và viết kết luận không vượt quá phép thử. Khi các giới hạn được nêu rõ, test xanh giúp nhóm quyết định chính xác hơn nên tin vào đâu và cần kiểm thử tiếp điều gì.
