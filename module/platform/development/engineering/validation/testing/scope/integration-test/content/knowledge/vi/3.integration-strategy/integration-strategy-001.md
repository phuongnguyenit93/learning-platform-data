# Big bang, top-down, bottom-up và cách tiếp cận kết hợp

## 1. Chiến lược tích hợp quyết định điều gì?

Khi các thành phần đã qua unit test, chúng vẫn có thể thất bại lúc phối hợp: API ánh xạ sai mã lỗi, service truyền sai dữ liệu cho repository, migration database thiếu constraint, message mang sai schema, hoặc client HTTP xử lý timeout không đúng. **Chiến lược kiểm thử tích hợp** là cách chọn **thứ tự ghép các thành phần**, **ranh giới sẽ kiểm chứng ở mỗi bước**, và **cách thay thế những thành phần chưa sẵn sàng**.

Trong chương **Chiến lược tích hợp** của module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, chúng ta xét bốn cách phổ biến:

1. **Big bang:** ghép nhiều thành phần vào cùng một lần rồi kiểm tra luồng tổng thể.
2. **Top-down:** bắt đầu từ điều phối/đầu vào ở tầng cao, lần lượt kết nối các thành phần tầng dưới.
3. **Bottom-up:** kiểm tra các thành phần nền tảng trước, rồi ghép dần lên các tầng điều phối/đầu vào.
4. **Kết hợp (hybrid/sandwich):** phối hợp từ trên xuống và dưới lên, hoặc tích hợp theo từng lát cắt chức năng dựa trên mức rủi ro.

Các chiến lược này nói về **trình tự và cách cô lập lỗi**, không phải bốn loại framework hay bốn mức độ chính xác khác nhau. Dù chọn cách nào, kiểm thử tích hợp đều cần kiểm tra tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài tại những ranh giới có ý nghĩa. JUnit, Spring TestContext, Testcontainers, fixture, transaction và cơ chế cô lập dữ liệu là công cụ hiện thực chiến lược; bản thân công cụ không quyết định chiến lược.

### Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích cách triển khai, lợi ích, chi phí và rủi ro của từng chiến lược.
- Phân biệt **stub** (đóng vai thành phần được gọi) với **driver** (đóng vai thành phần gọi).
- Chọn thứ tự ghép phù hợp với đồ thị phụ thuộc, mức độ sẵn sàng và rủi ro kỹ thuật.
- Thiết kế các điểm kiểm thử với Spring TestContext, JUnit và Testcontainers theo từng giai đoạn.
- Xây dựng cách tiếp cận kết hợp có thể chạy ổn định, dễ chẩn đoán trong CI.

## 2. Một hệ thống ví dụ xuyên suốt

Giả sử nền tảng học tập có use case **ghi danh học viên vào khóa học**. Hợp đồng minh họa:

- `POST /api/enrollments` nhận `learnerId`, `courseId`.
- `EnrollmentService` kiểm tra điều kiện nhận ghi danh và ngăn ghi danh trùng.
- `EnrollmentRepository` lưu enrollment ở trạng thái `ACTIVE` trong PostgreSQL.
- Trong cùng transaction, ứng dụng ghi một sự kiện `EnrollmentCreated` vào bảng outbox.
- `OutboxPublisher` công bố sự kiện tới Kafka sau commit.
- `AccessGrantConsumer` nhận sự kiện và gọi một HTTP API cấp quyền học tập bên ngoài; consumer phải xử lý an toàn nếu nhận lại cùng sự kiện.

```mermaid
flowchart LR
    Client["Client"]
    API["A. REST Controller"]
    Service["B. Enrollment Service"]
    Repo["C. Repository Adapter"]
    Pg[("D. PostgreSQL + Outbox")]
    Publisher["E. Outbox Publisher"]
    Kafka[("F. Kafka")]
    Consumer["G. Access Grant Consumer"]
    External["H. External HTTP API"]

    Client --> API --> Service --> Repo --> Pg
    Service -->|"ghi outbox cùng transaction"| Pg
    Pg --> Publisher --> Kafka --> Consumer --> External
```

Trong bài này, các chữ **A–H** là ký hiệu thành phần để so sánh chiến lược. Đây là kiến trúc minh họa; không hàm ý một hệ thống sản xuất luôn có đúng các thành phần hoặc cùng tên endpoint.

### Hợp đồng nghiệp vụ cần giữ ở mọi chiến lược

| Tình huống | Kết quả quan sát được |
| --- | --- |
| Ghi danh hợp lệ | Trả `201 Created`, có một enrollment `ACTIVE` và một outbox event đã commit. |
| Ghi danh trùng | Trả `409 Conflict`, không thêm enrollment hoặc sự kiện trùng. |
| Lỗi ghi outbox trong transaction | Cả thay đổi enrollment và outbox đều rollback. |
| Broker tạm thời không sẵn sàng | Dữ liệu nghiệp vụ đã commit không mất; outbox giữ thông tin để phát lại. |
| Consumer nhận cùng `eventId` hai lần | Chỉ một hiệu ứng cấp quyền hợp lệ được tạo ra. |
| API bên ngoài timeout | Client áp dụng timeout/retry/chính sách lỗi đã định; không chờ vô hạn. |

Vì các hợp đồng này tồn tại ở những ranh giới khác nhau, **không có một assertion đơn lẻ** — chẳng hạn chỉ kiểm tra HTTP `201` — đủ chứng minh toàn bộ luồng.

## 3. Hai kỹ thuật thay thế quan trọng: stub và driver

Khi ghép dần hệ thống, một thành phần có thể chưa được phát triển hoặc chưa đủ ổn định để chạy cùng test. Ta cần hiểu rõ hai vai trò:

| Kỹ thuật | Thay thế ai? | Nơi sử dụng điển hình | Ví dụ |
| --- | --- | --- | --- |
| **Stub/fake** | Phụ thuộc mà thành phần đang test **gọi xuống/gọi ra** | Top-down và test tại ranh giới cụ thể | `FakeEnrollmentRepository` trả dữ liệu có kiểm soát; WireMock đóng vai server đối tác. |
| **Driver/test harness** | Thành phần **gọi đến** thành phần đang test | Bottom-up | JUnit gọi trực tiếp `EnrollmentRepository` trước khi REST controller tồn tại. |

Một mock có thể đóng vai stub và cho phép kiểm tra lời gọi, nhưng kiểm tra `verify(repository).save(...)` **không** chứng minh database đã commit. Tương tự, driver có thể là một test method của JUnit, một CLI test hoặc một HTTP client thử nghiệm; nó đóng vai bên gọi để kích hoạt thành phần cần kiểm chứng.

**Nguyên tắc:** chỉ thay thế thành phần ở ngoài ranh giới mà bài test đang muốn chứng minh. Nếu mục tiêu là tính đúng đắn của JPA mapping và unique constraint, PostgreSQL cần chạy thật. Nếu mục tiêu là ánh xạ mã HTTP ở controller, service có thể được thay bằng stub.

## 4. Big bang: ghép toàn bộ rồi kiểm thử

### 4.1. Cách triển khai

Đợi các thành phần A–H sẵn sàng, dựng môi trường tích hợp với API, database, Kafka và HTTP service bên ngoài hoặc môi trường tương đương. Sau đó chạy các kịch bản xuyên suốt.

```mermaid
flowchart TB
    A["A. Controller"] --> Merge["Ghép cùng đợt"]
    B["B. Service"] --> Merge
    C["C–D. Persistence"] --> Merge
    E["E–F. Messaging"] --> Merge
    G["G–H. Consumer + HTTP"] --> Merge
    Merge --> Test["Chạy bộ test luồng tổng thể"]
```

Ví dụ: một bài test gửi `POST /api/enrollments`, quan sát bản ghi PostgreSQL, đợi event qua Kafka và xác minh hệ thống cấp quyền học tập nhận yêu cầu. Với dữ liệu đầu vào hợp lệ, luồng có thể cho thấy các thành phần làm việc cùng nhau theo hợp đồng end-to-end.

### 4.2. Ưu điểm

- Mô phỏng được nhiều tương tác đồng thời trong một hệ thống đã lắp ghép.
- Ít phải phát triển driver hoặc stub trung gian nếu toàn bộ phụ thuộc và môi trường đã có sẵn.
- Hữu ích để **xác nhận tích hợp cuối cùng** hoặc chạy một số ít smoke test trước phát hành.

### 4.3. Nhược điểm và rủi ro

- **Phát hiện lỗi muộn:** một thay đổi contract ở C có thể chỉ lộ ra sau khi toàn bộ A–H tích hợp.
- **Khó định vị nguyên nhân:** HTTP `500` có thể bắt nguồn từ controller, transaction, SQL, schema event, broker hoặc hệ thống ngoài.
- **Phụ thuộc môi trường lớn:** đợi broker, database và nhiều service sẵn sàng làm chậm phản hồi của CI.
- **Khó tạo dữ liệu độc lập:** nhiều test có thể cùng sửa enrollment, topic hoặc tài khoản đối tác, gây lỗi không ổn định.
- **Chi phí sửa lỗi tích tụ:** khi nhiều thay đổi cùng xuất hiện, khó xác định commit nào làm hỏng contract.

Big bang không mặc định xấu; nó có vai trò khi hệ thống nhỏ, ít điểm nối hoặc dùng cho vòng xác nhận tổng thể. Nhưng nếu một luồng có nhiều điểm tích hợp rủi ro cao, chỉ dùng big bang thường khiến việc phát hiện và sửa lỗi quá muộn.

### 4.4. Điều gì cần kiểm tra trong lần chạy big bang?

Không chỉ kiểm tra “request thành công”. Cần có trace/request ID xuyên dịch vụ, log tập trung, assertion về trạng thái dữ liệu sau commit, event ID và kết quả xử lý cuối. Nếu luồng bất đồng bộ, đợi **điều kiện quan sát được** với timeout, thay vì `Thread.sleep` cố định.

## 5. Top-down: ghép từ luồng điều phối xuống hạ tầng

### 5.1. Thứ tự điển hình

Bắt đầu từ API/controller và use case để xác minh luồng điều khiển, dữ liệu request/response và nhánh nghiệp vụ. Các phụ thuộc tầng dưới chưa sẵn sàng được thay bằng stub. Sau đó lần lượt dùng adapter và hạ tầng thật.

```mermaid
flowchart TD
    T1["T1: A + B thật; C–H thay thế theo phạm vi"] --> T2["T2: A + B + C + D PostgreSQL thật"]
    T2 --> T3["T3: E + F Kafka thật; H có thể vẫn là stub"]
    T3 --> T4["T4: G + H tích hợp theo môi trường được kiểm soát"]
```

Trong T1, nếu controller và service đều thực sự chạy thì có thể kiểm tra nghiệp vụ điều phối. Nếu chỉ chạy `@WebMvcTest` với service mock, phạm vi T1 **chỉ chứng minh web adapter**; cần một bài test khác để chứng minh logic của service. Top-down không cho phép suy luận rằng một phụ thuộc đã được kiểm tra chỉ vì stub của nó trả lời đúng.

### 5.2. Ví dụ một bước top-down

Khi adapter HTTP đã tồn tại nhưng repository và database chưa sẵn sàng, có thể kiểm tra request binding và ánh xạ lỗi theo hợp đồng bằng Spring MVC slice test:

```java
// Ví dụ định hướng: giả định controller gọi EnrollmentUseCase
// và DuplicateEnrollmentException được ánh xạ thành HTTP 409.
@WebMvcTest(EnrollmentController.class)
class EnrollmentControllerWebTest {
    @Autowired MockMvc mvc;

    @MockitoBean
    EnrollmentUseCase useCase;

    @Test
    void duplicateEnrollmentMapsToConflict() throws Exception {
        UUID learnerId = UUID.randomUUID();
        UUID courseId = UUID.randomUUID();
        given(useCase.enroll(learnerId, courseId))
            .willThrow(new DuplicateEnrollmentException());

        mvc.perform(post("/api/enrollments")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"learnerId":"%s","courseId":"%s"}
                    """.formatted(learnerId, courseId)))
            .andExpect(status().isConflict());
    }
}
```

Đoạn code giả định interface và exception của ứng dụng đã tồn tại; cần import JUnit, Spring MVC test và Mockito theo dự án. `@MockitoBean` có trong Spring Framework 6.2+ (thường đi với Spring Boot 3.4+); dự án cũ có thể sử dụng `@MockBean`. Đây là **kiểm thử web adapter** nằm trong tiến trình top-down, chưa phải bằng chứng về database thật hay Kafka thật.

### 5.3. Mạnh ở đâu, yếu ở đâu?

**Phù hợp** khi API contract, luồng điều phối, quy tắc nghiệp vụ và phản hồi client là những rủi ro cần kiểm chứng sớm; các nhóm database/messaging hoặc hệ thống bên ngoài chưa hoàn thành. Nó cho phản hồi sớm về hành vi từ góc nhìn người dùng và tránh chờ toàn bộ hệ thống.

**Hạn chế:** nhiều stub có thể tạo cảm giác tích hợp thành công giả. Stub trả về enrollment hợp lệ không chứng minh SQL, transaction hay event serialization đúng. Cần có lịch thay stub bằng kết nối thật, bài contract test để đối chiếu giả định của stub, và một số test xuyên ranh giới sau khi phụ thuộc sẵn sàng.

## 6. Bottom-up: kiểm tra nền tảng trước, ghép dần lên trên

### 6.1. Thứ tự điển hình

Kiểm tra adapter lưu trữ, migration và message serializer bằng driver của JUnit. Sau đó ghép service với repository và transaction, cuối cùng mở ra API và luồng người dùng.

```mermaid
flowchart TD
    B1["B1: C + D PostgreSQL thật; JUnit làm driver"] --> B2["B2: E + F publisher/broker thật; JUnit làm driver"]
    B2 --> B3["B3: B + persistence/outbox thật"]
    B3 --> B4["B4: A + B + các adapter đã được kiểm chứng"]
```

Thứ tự trong sơ đồ là một ví dụ. Hai nhánh persistence và messaging thường có thể được kiểm tra song song nếu không phụ thuộc nhau; điểm mấu chốt là **xây bằng chứng từ các thành phần nền tảng rồi mới ghép lên luồng điều phối**.

### 6.2. Ví dụ kiểm thử ở tầng nền tảng

Khi chưa có controller, vẫn có thể xác minh PostgreSQL thật bằng Testcontainers và `JdbcTemplate`. Ví dụ minh họa một invariant về unique constraint:

```java
@Testcontainers
@DataJdbcTest
@AutoConfigureTestDatabase(replace = AutoConfigureTestDatabase.Replace.NONE)
class EnrollmentConstraintIT {
    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void postgresProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired JdbcTemplate jdbc;

    @Test
    void oneLearnerCannotEnrollTwiceInSameCourse() {
        UUID learnerId = UUID.randomUUID();
        UUID courseId = UUID.randomUUID();

        // Giả định schema/migration có khóa ngoại, các trường theo ví dụ.
        jdbc.update("INSERT INTO learners(id) VALUES (?)", learnerId);
        jdbc.update("INSERT INTO courses(id) VALUES (?)", courseId);
        jdbc.update("""
            INSERT INTO enrollments(id, learner_id, course_id, status)
            VALUES (?, ?, ?, 'ACTIVE')
            """, UUID.randomUUID(), learnerId, courseId);

        assertThatThrownBy(() -> jdbc.update("""
            INSERT INTO enrollments(id, learner_id, course_id, status)
            VALUES (?, ?, ?, 'ACTIVE')
            """, UUID.randomUUID(), learnerId, courseId))
            .isInstanceOf(DuplicateKeyException.class);
    }
}
```

Đây là ví dụ dựa trên Spring Data JDBC test slice `@DataJdbcTest` (cần dependency tương ứng), Testcontainers, JDBC driver và migration thực tế. Nếu ứng dụng sử dụng JPA, có thể chuyển thành `@DataJpaTest` hoặc test `@SpringBootTest` phù hợp, đồng thời chú ý thời điểm flush. Với nhiều dự án, unique constraint cần được áp đặt bởi migration SQL. Test này chứng minh engine database và schema thực thi bất biến, nhưng **chưa chứng minh** service ánh xạ lỗi thành `409`.

### 6.3. Mạnh ở đâu, yếu ở đâu?

**Phù hợp** khi rủi ro lớn nằm ở migration, constraint, truy vấn SQL, serialization, message broker hoặc các adapter phức tạp. Lỗi được tìm sớm và thường dễ khoanh vùng: một bài test repository thất bại ít có khả năng do controller.

**Hạn chế:** những thành phần tầng dưới có thể chạy đúng riêng lẻ nhưng luồng người dùng vẫn hỏng. Test database thành công chưa chứng minh JSON, validation, transaction do service mở hay mã HTTP phù hợp. Driver tự tạo request cũng có thể bỏ sót điều kiện mà controller thật áp đặt. Cần ghép tới tầng ứng dụng và đầu vào để xác nhận tính đúng đắn tổng thể.

## 7. Cách tiếp cận kết hợp (hybrid/sandwich)

### 7.1. Hai hướng gặp nhau ở ranh giới đã xác định

**Sandwich integration** là biến thể truyền thống: một nhánh đi từ controller/service xuống, nhánh kia đi từ database/messaging lên, rồi kết nối ở lớp giữa. Trên hệ thống có nhiều adapter, cách tiếp cận kết hợp thường mở rộng thêm **vertical slice**: chọn một chức năng rủi ro cao, nối thật những phần cần chứng minh, và thay thế phần nằm ngoài phạm vi.

```mermaid
flowchart TB
    Top["Nhánh trên: API → use case<br/>Request/response và điều phối"]
    Bottom["Nhánh dưới: PostgreSQL, outbox, broker<br/>Schema, transaction, serializer"]
    Seam["Điểm ghép: service ↔ repository/outbox<br/>Hợp đồng dữ liệu + lỗi + transaction"]
    Slice["Lát cắt thật: API → service → PostgreSQL"]
    Event["Kiểm tra riêng: outbox → Kafka → consumer"]
    Top --> Seam
    Bottom --> Seam
    Seam --> Slice
    Seam --> Event
```

Trong ví dụ nền tảng học tập:

1. Nhóm API xác minh validation, response và xử lý lỗi của A–B với stub cho repository.
2. Nhóm persistence kiểm tra C–D bằng PostgreSQL Testcontainers và fixture độc lập.
3. Nhóm messaging kiểm tra E–F bằng Kafka Testcontainers; phía consumer có test riêng với HTTP stub cho H.
4. Khi các hợp đồng khớp, chạy **A–B–C–D thật** để chứng minh API tạo enrollment và outbox trong transaction.
5. Chạy luồng **outbox–Kafka–consumer** với cơ chế chờ theo điều kiện; thêm một số smoke test A–H trên môi trường tích hợp.

Cách này thường tiết kiệm hơn việc khởi động tất cả phụ thuộc trong mọi PR, đồng thời tạo bằng chứng thật ở các điểm có nguy cơ cao.

### 7.2. Điểm ghép là nơi phải có hợp đồng rõ ràng

Với `EnrollmentService ↔ EnrollmentRepository`, cần làm rõ:

- Input/output: ID nào được truyền, dữ liệu nào được trả về, null/optional xử lý ra sao.
- Lỗi: từ lỗi unique constraint chuyển thành lỗi nghiệp vụ nào, HTTP status nào?
- Transaction: enrollment và outbox có thực sự commit/rollback cùng nhau?
- Thời điểm: dữ liệu có thể đọc được sau khi API trả lời hay còn chờ flush/commit?

Với `OutboxPublisher ↔ Kafka ↔ Consumer`, cần làm rõ:

- Topic, event name, key, schema version và cách serialize.
- `eventId` dùng để loại tác dụng lặp; consumer xử lý thử lại thế nào.
- Điều kiện đánh dấu đã publish và xử lý khi broker thất bại giữa chừng.

Chỉ khi test hai phía thống nhất cùng contract thì điểm ghép mới đáng tin. Stub hoặc fake phải thể hiện các trường hợp lỗi có ý nghĩa, không chỉ happy path.

### 7.3. Hybrid là kế hoạch tích hợp theo rủi ro

Không nhất thiết chia số lượng test hoặc thời gian bằng nhau giữa top-down và bottom-up. Ví dụ, nếu bug lịch sử liên tục xuất hiện ở migration và đồng thời ghi danh, ưu tiên PostgreSQL thật ngay từ đầu. Nếu hệ thống dùng API công khai cho nhiều client, kiểm tra JSON, status và backward compatibility sớm. Nếu Kafka là phần mới nhất, đầu tư test schema/consumer và luồng phát lại trước khi chạy end-to-end.

**Điều kiện thành công của hybrid** là có một danh sách điểm ghép, người chịu trách nhiệm về contract, tiêu chí “đã thay stub bằng kết nối thật”, và các bài test xác minh lại trên ranh giới đó.

## 8. Bảng so sánh và cách chọn

| Tiêu chí | Big bang | Top-down | Bottom-up | Hybrid |
| --- | --- | --- | --- | --- |
| Thứ tự | Ghép hầu hết thành phần cùng lúc | Điều phối/đầu vào → phụ thuộc dưới | Hạ tầng/adapter → điều phối/đầu vào | Hai chiều hoặc từng lát cắt |
| Thay thế phổ biến | Ít thay thế nếu tất cả đã sẵn sàng | **Stub** cho phụ thuộc chưa sẵn sàng | **Driver** cho thành phần gọi chưa sẵn sàng | Dùng cả hai tại ranh giới rõ ràng |
| Phát hiện lỗi sớm ở | Chủ yếu khi luồng tổng thể đã dựng | Contract đầu vào, luồng điều phối | SQL, constraint, serializer, adapter | Ranh giới được ưu tiên theo rủi ro |
| Khả năng định vị lỗi | Khó nếu hệ thống lớn | Tốt trong từng bước, kém ở phần bị stub | Tốt ở các tầng nền tảng | Tốt nếu có test độc lập và điểm ghép |
| Chi phí môi trường đầu kỳ | Cao nếu cần tất cả phụ thuộc | Thấp–trung bình | Thấp–trung bình cho từng adapter | Trung bình, đầu tư nhiều mức kiểm tra |
| Rủi ro riêng | Dồn lỗi và phụ thuộc vào cuối | Stub che lỗi hạ tầng | Thiếu xác minh hành vi người dùng | Đòi hỏi quản lý contract và ranh giới |
| Phù hợp nhất | Smoke test cuối, hệ thống rất nhỏ | Luồng API quan trọng, phụ thuộc chưa có | Hạ tầng/adapter phức tạp, migration rủi ro | Nhiều service/phụ thuộc, CI cần phản hồi sớm |

### Một quy tắc ra quyết định đơn giản

Đừng bắt đầu bằng câu hỏi “chiến lược nào tốt nhất?”. Hãy xem ba dữ kiện:

1. **Đồ thị phụ thuộc:** thành phần nào phụ thuộc ai, đâu là điểm nối khó thay thế?
2. **Rủi ro nổi trội:** lỗi giao diện đầu vào, transaction/database, event/message hay tích hợp bên ngoài gây thiệt hại lớn nhất?
3. **Mức sẵn sàng và chi phí CI:** phần nào chạy thật được hôm nay; phần nào chỉ có stub/contract, và thời gian triển khai/test ra sao?

Ví dụ quyết định:

- **Một tiện ích nhỏ gồm 2–3 module, ít phụ thuộc:** có thể dùng big bang kèm unit test, miễn vẫn đủ khả năng chẩn đoán lỗi.
- **API cho mobile đã cố định, repository đang phát triển:** top-down để khóa contract HTTP trước; thay stub bằng PostgreSQL thật khi có adapter.
- **Nâng cấp schema PostgreSQL hoặc thay Kafka serializer:** bottom-up để bắt lỗi engine và schema trước khi kích hoạt toàn luồng.
- **Nền tảng nhiều service, phụ thuộc ngoài chập chờn:** hybrid, kết hợp test ranh giới thật và ít smoke test toàn luồng.

## 9. Đưa chiến lược vào JUnit, Spring TestContext và Testcontainers

Khung công cụ không ép bạn chọn một chiến lược duy nhất. Với Spring Boot, các test class khác nhau chứng minh những lớp tương tác khác nhau:

| Mục tiêu test | Công cụ gợi ý | Thành phần thực sự được chứng minh |
| --- | --- | --- |
| Top-down: HTTP mapping | `@WebMvcTest`, `MockMvc`, `@MockitoBean` | MVC routing, JSON, validation, error mapping |
| Bottom-up: repository | `@DataJpaTest` / `@DataJdbcTest`, PostgreSQL Testcontainers | SQL/JPA mapping, schema, constraints |
| Bottom-up: messaging | Kafka Testcontainers + producer/consumer thật | Topic, serializer, broker, giao hàng/nhận |
| Hybrid: API-to-DB | `@SpringBootTest`, `@AutoConfigureMockMvc`, PostgreSQL Testcontainers | Controller → service → transaction → database/outbox |
| Hybrid: outbound HTTP | HTTP client adapter thật + WireMock | HTTP request, response, timeout, retry theo contract |
| Big bang smoke | Môi trường tích hợp + HTTP client + quan sát trạng thái | Một số luồng xuyên hệ thống sau triển khai |

**Ví dụ test điểm ghép trong hybrid:** dùng Spring context, API adapter, service và PostgreSQL thật nhưng không yêu cầu broker chạy ngay lúc API trả lời. Thay vì kiểm tra mock `publish()`, test xác minh outbox đã commit:

```java
// Pseudocode kiểm thử tích hợp — các fixture và API phụ thuộc dự án.
@Test
void enrollmentRequestCommitsStateAndOutbox() throws Exception {
    // given: test fixture tạo learnerId và courseId mới trong PostgreSQL
    mvc.perform(post("/api/enrollments")
            .contentType(APPLICATION_JSON)
            .content(enrollmentJson(learnerId, courseId)))
        .andExpect(status().isCreated());

    // then: đọc DB bằng JDBC để xác minh kết quả sau request
    Integer enrollmentCount = jdbc.queryForObject(
        """
        SELECT COUNT(*) FROM enrollments
        WHERE learner_id = ? AND course_id = ? AND status = 'ACTIVE'
        """,
        Integer.class, learnerId, courseId);

    Integer outboxCount = jdbc.queryForObject(
        """
        SELECT COUNT(*) FROM outbox_events
        WHERE aggregate_id IN (
          SELECT id FROM enrollments
          WHERE learner_id = ? AND course_id = ?
        ) AND event_type = 'EnrollmentCreated'
        """,
        Integer.class, learnerId, courseId);

    assertThat(enrollmentCount).isEqualTo(1);
    assertThat(outboxCount).isEqualTo(1);
}
```

Bài này cần fixture và schema khớp dự án, `@SpringBootTest`, `@AutoConfigureMockMvc`, `MockMvc`, `JdbcTemplate` cùng cấu hình datasource trỏ vào PostgreSQL Testcontainers. Đoạn code minh họa phương pháp assertion, không phải một test độc lập có thể biên dịch khi chưa có ứng dụng.

Một bài test khác có thể đặt sẵn outbox record, chạy publisher + Kafka container, đợi consumer thử nghiệm nhận đúng `eventId`, key và payload. Cách chia này phản ánh **hai contract có thời điểm quan sát khác nhau**: commit database và công bố message bất đồng bộ.

### Transaction và ranh giới quan sát

Nếu muốn xác minh kết quả commit thực sự, cẩn trọng với `@Transactional` trên test class. Với `MockMvc` trong cùng luồng, transaction của test có thể bao quanh các thao tác ứng dụng và làm test xanh dù commit thật chưa xảy ra. Với server thật chạy thread khác, rollback ở test không nhất thiết dọn được dữ liệu tạo bởi request. Dùng dữ liệu riêng theo test và kiểm tra qua kết nối độc lập khi cần bằng chứng sau commit.

Hãy bổ sung test nhánh lỗi: khi ghi outbox thất bại, cả enrollment và outbox phải rollback; khi ghi danh trùng, unique constraint phải được giữ và adapter trả lỗi nghiệp vụ đúng hợp đồng. Test chỉ assertion `201` không đủ.

## 10. Lộ trình đưa vào CI theo từng bước

Với nền tảng học tập đang tăng số lượng thành phần, có thể áp dụng hybrid làm chiến lược mặc định theo các lớp sau. Đây là **đề xuất thứ tự**, không phải quy tắc bắt buộc.

| Giai đoạn | Bài test | Khi nào chạy | Điều kiện qua |
| --- | --- | --- | --- |
| 1. Phản hồi sớm | Unit test + web adapter/contract test | Mọi commit/PR | Logic và API contract ổn định |
| 2. Thành phần nền tảng | PostgreSQL/Testcontainers, repository, migration | Mọi PR liên quan; ưu tiên đưa vào CI chính | Query, constraint, rollback đúng |
| 3. Điểm ghép | API-to-DB, outbox, Kafka publisher/consumer | PR/CI tích hợp | Tương tác thật tại ranh giới được xác minh |
| 4. Phụ thuộc ngoài | HTTP client với server stub, contract test | PR/CI tích hợp | Request/response/error/timeout đúng contract |
| 5. Xác nhận cuối | Một tập smoke test A–H | Sau triển khai hoặc theo lịch | Các hành trình kinh doanh trọng yếu hoạt động |

Khi một bài test thất bại, thứ tự chẩn đoán giúp giảm thời gian sửa:

1. **Web test đỏ:** kiểm tra routing, DTO, validation, ánh xạ exception.
2. **Database test đỏ:** kiểm tra migration, driver, SQL, index, unique constraint, transaction.
3. **Điểm ghép API-to-DB đỏ nhưng hai test trên xanh:** kiểm tra mapping giữa service và adapter, phạm vi transaction, cách lỗi bị bắt/biến đổi.
4. **Messaging test đỏ:** kiểm tra schema, topic/key, ack, retry, consumer group, idempotency.
5. **Chỉ smoke test đỏ:** kiểm tra cấu hình môi trường, URL, secret, version contract giữa service và khả năng sẵn sàng của phụ thuộc.

Các suy luận này là hướng điều tra ban đầu, không bảo đảm nguyên nhân chỉ nằm ở một tầng.

### Fixture và cô lập dữ liệu

Để test lặp lại được trên máy cá nhân lẫn CI:

- **Mỗi test có dữ liệu riêng**: dùng ID ngẫu nhiên/namespace riêng, tránh phụ thuộc vào thứ tự chạy.
- **Không dùng chung state mutable** giữa các test song song; với Kafka, tách `consumer group`, topic hoặc correlation ID theo bài test.
- **Dùng database engine giống production** ở nơi cần kiểm tra SQL/constraint; không tự động thay PostgreSQL bằng H2 nếu rủi ro là khác biệt engine.
- **Quản lý lifecycle container** tương thích với cache của Spring TestContext; tránh dùng context cache kết nối tới container đã dừng.
- **Chờ bằng điều kiện**, ví dụ Awaitility với timeout có giới hạn khi cần đợi consumer hoặc publisher; tránh `Thread.sleep` cứng.
- **Đưa ra dấu vết dễ đọc**: request ID, event ID, query/assertion thất bại, log service/container. Không ghi secret vào log.

CI phải có Docker hoặc môi trường tương thích cho Testcontainers. Nếu phụ thuộc ngoài không sẵn sàng, không biến mọi PR thành bài kiểm tra trực tiếp với đối tác thật: dùng HTTP stub có contract rõ ràng và có vòng kiểm chứng contract/smoke riêng.

## 11. Sai lầm thường gặp khi chọn chiến lược

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| “Chạy tất cả một lần là đủ” | Khó biết hỏng ở đâu khi nhiều thành phần cùng thay đổi | Thêm test ranh giới nhỏ trước smoke test toàn luồng |
| “Top-down xanh nghĩa là database đúng” | Stub che lỗi SQL, transaction và constraint | Ghép adapter thật và thêm test API-to-DB |
| “Bottom-up xanh nghĩa là API đúng” | Thiếu kiểm tra request/response, validation, exception mapping | Thêm web adapter test và luồng API |
| Stub luôn trả happy path | Không kiểm tra timeout, duplicate, lỗi broker và retry | Mô hình hóa nhánh lỗi theo contract |
| Dùng driver gọi thẳng repository rồi kết luận use case đúng | Bỏ qua quy tắc điều phối của application service | Ghép service và repository để test hành vi |
| Bài test Kafka cần event đến ngay sau HTTP `201` | Test chập chờn vì xử lý bất đồng bộ | Tách assertion commit outbox khỏi publish; đợi điều kiện với timeout |
| Không có tiêu chí kết thúc giai đoạn | Stub tồn tại mãi, điểm ghép không được kiểm tra thật | Ghi rõ contract và test phải qua trước khi bỏ stub |
| Dữ liệu test dùng chung | Xung đột giữa lần chạy, giữa worker CI hoặc giữa test song song | Fixture độc lập, ID riêng và cleanup có kiểm soát |

## 12. Bài thực hành thiết kế chiến lược

Giả sử trong một sprint:

- API ghi danh đã có hợp đồng `201` / `409` nhưng database migration mới.
- Kafka publisher và consumer đang được phát triển bởi hai nhóm.
- API cấp quyền ngoài môi trường test đôi lúc timeout.
- Pipeline CI chỉ đủ thời gian chạy một số ít container cùng lúc.

**Yêu cầu:** chọn trình tự kiểm thử có thể phát hiện lỗi sớm mà vẫn chứng minh luồng nghiệp vụ.

**Một phương án hợp lý theo hybrid:**

1. Viết web adapter test cho request hợp lệ, JSON thiếu trường và duplicate; service được thay thế có kiểm soát để xác minh mã HTTP.
2. Chạy PostgreSQL Testcontainers để kiểm tra migration, unique constraint và repository; tạo riêng bài rollback cho enrollment/outbox.
3. Ghép REST → service → PostgreSQL/outbox bằng Spring TestContext và `MockMvc`; xác minh `201`, `409`, số bản ghi và trạng thái sau commit.
4. Độc lập chạy Kafka Testcontainers để xác minh topic, schema, publisher/consumer và hiệu ứng xử lý lặp; dùng HTTP stub để kiểm tra timeout của đối tác.
5. Nối outbox publisher với consumer trong một bài test riêng; cuối cùng dùng một tập smoke test nhỏ trên môi trường đã triển khai để xác minh luồng A–H.

Điểm kiểm chứng then chốt là **không nhầm phần được stub với phần đã chạy thật**. Việc `@WebMvcTest` thành công chỉ xác minh adapter; việc unique constraint hoạt động trong PostgreSQL chỉ xác minh persistence; bài API-to-DB mới nối hai bằng chứng để xác minh hành vi xuyên qua service và transaction.

### Câu hỏi tự đánh giá

1. Vì sao big bang dễ làm tăng thời gian tìm nguyên nhân lỗi khi có nhiều service?
2. Nếu controller đã có nhưng PostgreSQL chưa sẵn sàng, chiến lược nào cho phép kiểm tra hợp đồng HTTP trước? Phụ thuộc nào cần stub?
3. Nếu nghi ngờ migration tạo sai unique constraint, vì sao nên kiểm tra bottom-up với PostgreSQL thật?
4. Trong test publisher, vai trò của driver và stub có thể là những thành phần nào?
5. Khi hybrid ghép hai nhánh, những contract nào cần được kiểm tra lại ở điểm nối?
6. Vì sao một API test trả `201` chưa chứng minh event đã đến Kafka?

**Kết luận:** big bang cung cấp góc nhìn toàn luồng nhưng lỗi thường đến muộn; top-down bảo vệ hành vi và hợp đồng ở đầu vào sớm; bottom-up kiểm tra nền tảng và adapter trước; hybrid kết hợp các bằng chứng quanh những ranh giới rủi ro nhất. Chọn chiến lược theo đồ thị phụ thuộc, mức sẵn sàng và nguy cơ thực tế, rồi dùng JUnit, Spring TestContext, Testcontainers và fixture độc lập để biến thứ tự tích hợp thành những bài test đáng tin cậy trong CI.
