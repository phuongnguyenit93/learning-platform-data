# Đánh giá phần rủi ro còn lại sau mỗi mức tích hợp

> **Chương:** Chiến lược tích hợp  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`  
> **Bối cảnh:** Thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài; vận dụng JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu nhằm tạo bộ test ổn định trong CI.

Một bài test xanh là **bằng chứng cho những điều test thực sự đã quan sát**, không phải lời bảo đảm toàn bộ hệ thống không còn lỗi. Trong chiến lược tích hợp, câu hỏi cần trả lời sau mỗi mức là: **Rủi ro nào đã được giảm bằng bằng chứng mới, rủi ro nào vẫn còn và cần kiểm chứng bằng bước tiếp theo?**

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích **rủi ro còn lại** (*residual risk*) trong kiểm thử tích hợp và phân biệt nó với lỗi đã biết, rủi ro ban đầu và mức độ bao phủ test.
2. Liệt kê các mức kiểm thử từ đơn vị, tích hợp module, persistence, adapter, messaging đến phối hợp xuyên dịch vụ, rồi chỉ rõ phần nào **chưa được chứng minh** ở mỗi mức.
3. Lập sổ đăng ký rủi ro gắn với ranh giới, kịch bản lỗi, bằng chứng, độ tin cậy, người chịu trách nhiệm và hành động tiếp theo.
4. Đánh giá cách JUnit, Spring TestContext, Testcontainers, fixture, transaction và test bất đồng bộ làm giảm hoặc để lại rủi ro.
5. Lựa chọn mức kiểm thử tiếp theo dựa vào mức độ thiệt hại, khả năng lỗi, bằng chứng và chi phí của môi trường CI.
6. Đưa ra quyết định chấp nhận, giảm thiểu hoặc chặn phát hành khi vẫn còn rủi ro sau kiểm thử.

## 1. “Rủi ro còn lại” là gì?

**Rủi ro tích hợp** là khả năng một sai lệch ở nơi các thành phần trao đổi dữ liệu hoặc phối hợp trạng thái gây ra hậu quả không mong muốn. Ví dụ: API trả thành công nhưng ghi thiếu bản ghi, event không được phát, consumer xử lý trùng, hoặc client HTTP retry làm tác dụng phụ bên ngoài lặp lại.

**Rủi ro ban đầu** (*inherent risk*) là rủi ro trước khi xem xét các bằng chứng và biện pháp kiểm soát đang có. **Rủi ro còn lại** là phần rủi ro vẫn có thể xảy ra sau khi đã thực hiện các biện pháp kiểm soát và kiểm thử ở phạm vi xác định. Nó bao gồm:

- **Hành vi chưa được kiểm tra:** test chỉ chạy happy path, chưa kiểm tra rollback, timeout hoặc consumer nhận lại message.
- **Hành vi đã kiểm tra nhưng phạm vi chưa đủ thật:** repository bị mock nên chưa biết constraint SQL có hoạt động; HTTP adapter bị mock nên chưa biết serialization/timeout thực tế.
- **Hành vi được kiểm tra với dữ liệu hoặc môi trường khác thực tế:** PostgreSQL production nhưng test dùng H2; Kafka thật trên CI nhưng cấu hình partition hoặc authentication khác production.
- **Hành vi khó dự đoán hoặc khó tái hiện hoàn toàn:** race condition, mất mạng không đúng thời điểm, node restart, thay đổi schema giữa các bên.
- **Giới hạn của bằng chứng:** test chạy một lần trên một version, data set và topology cụ thể không chứng minh mọi điều kiện trong tương lai.

Lỗi đã được phát hiện nhưng chưa sửa là **vấn đề tồn đọng đã biết**; cần theo dõi riêng và thường làm tăng rủi ro hiện tại. **Số lượng test xanh** hoặc **tỷ lệ coverage** không tự cho biết mức residual risk: coverage cao có thể vẫn bỏ sót lỗi commit, serialization, retry hoặc dữ liệu đồng thời.

### Mô hình tư duy

```mermaid
flowchart LR
    R["Rủi ro ban đầu tại ranh giới"] --> C["Biện pháp kiểm soát + test ở phạm vi đã chọn"]
    C --> E["Bằng chứng: điều đã quan sát và điều kiện chạy"]
    E --> G["Đánh giá: được giảm / chưa rõ / vẫn cao"]
    G --> N["Quyết định: test tiếp, sửa, giám sát, hoặc chấp nhận"]
    N --> R2["Rủi ro còn lại có người sở hữu"]
```

**Không trừ một con số coverage khỏi rủi ro** một cách máy móc. Test chỉ giúp cập nhật đánh giá khi nó có thể phát hiện kiểu lỗi liên quan và được chạy trên điều kiện đủ đại diện. Một test thất bại, test bị bỏ qua hoặc kết quả chập chờn không được tính là bằng chứng đã giảm rủi ro.

## 2. Xác định “mức tích hợp” bằng ranh giới đã thực thi

Không có một thứ tự mức tích hợp duy nhất bắt buộc cho mọi kiến trúc. Để phục vụ đánh giá ở bài này, dùng thang **L0–L6** dưới đây như một **khung phân tích thực hành**, không phải tên gọi chuẩn của JUnit hay Spring.

| Mức | Phạm vi test điển hình | Điều test xanh có thể hỗ trợ kết luận | Rủi ro còn lại chủ yếu |
|---|---|---|---|
| **L0 — Unit/logic** | Domain service, function, collaborator mock | Quy tắc nghiệp vụ và nhánh logic với fixture đã chọn | Mapping HTTP, SQL/schema, network, broker, commit, cấu hình |
| **L1 — Tích hợp module** | Nhiều bean/module thật trong cùng JVM | Hợp đồng và luồng gọi giữa module, dependency injection, chuyển đổi dữ liệu trong ứng dụng | Persistence thật, giao thức ngoài tiến trình, latency, rollback qua DB |
| **L2 — Persistence** | Spring + repository/JPA/JDBC + database thật qua Testcontainers | SQL dialect, migration, constraint, transaction, mapping dữ liệu ở phạm vi test | HTTP binding, client bên ngoài, publish/consume event, topology đa dịch vụ |
| **L3 — API và adapter** | API thật; HTTP client thật nối tới stub server có kiểm soát; DB thật nếu thuộc lát cắt | Status/body, serialization, validation, HTTP error mapping, timeout/retry và tác dụng phụ cục bộ | Provider thật, cơ chế broker, xử lý event bất đồng bộ, hành vi khi có nhiều instance |
| **L4 — Messaging** | Publisher/consumer thật và broker container | Schema/key/topic, listener, ack/retry, xử lý lặp và kết quả bất đồng bộ đã quan sát | Liên kết toàn bộ workflow, cấu hình production, mạng/hạ tầng có nhiều node |
| **L5 — Xuyên dịch vụ/E2E** | Nhiều service triển khai cùng dependency cần thiết | Một số luồng nghiệp vụ end-to-end và tương tác giữa các tiến trình | Kịch bản hiếm, cấu hình quy mô lớn, thất bại đồng thời, dữ liệu production |
| **L6 — Môi trường phát hành và vận hành** | Staging/prod canary, metric, trace, cảnh báo, rollback | Phát hiện ảnh hưởng khi chạy trên môi trường sát thực tế và phản ứng vận hành | Lỗi hiếm, tải tương lai, thay đổi phụ thuộc, tình huống chưa gặp |

Hai điều cần nhớ:

1. **Các mức không luôn tuần tự.** Có thể kiểm tra HTTP client độc lập trước khi có đầy đủ persistence, hoặc test Kafka adapter độc lập với Orders API. Một mức cao hơn không tự bảo đảm mọi điều kiện của mức thấp đã được kiểm tra.
2. **Độ chân thực phải gắn với ranh giới.** `@SpringBootTest` chỉ nói Spring context được khởi tạo; nếu Kafka client vẫn mock thì bài đó chưa chứng minh publish/consume qua broker. Ngược lại, `@DataJpaTest` chạy với PostgreSQL Testcontainers có thể đem lại bằng chứng persistence mạnh dù chỉ là một lát cắt.

### Ví dụ diễn giải bằng chứng

Khi `OrderService` chạy với `OrderRepository` mock và trả đúng `orderId`, ta có bằng chứng về nhánh logic đã được mô phỏng. **Vẫn có rủi ro** entity mapping sai, thiếu unique constraint, migration lỗi hoặc transaction chỉ commit một trong hai row. Sau khi thêm test với PostgreSQL thật và quan sát được cả order/outbox cùng commit, rủi ro mapping và commit thành công giảm. **Rủi ro rollback khi thất bại vẫn còn**, nếu chưa có test buộc ghi outbox lỗi bên trong transaction.

## 3. Phân rã rủi ro thành các kịch bản có thể kiểm chứng

Một phát biểu “Kafka có rủi ro” quá rộng để chọn test. Hãy mô tả kịch bản theo chuỗi:

> **Điều kiện kích hoạt → Sai lệch tại ranh giới → Hậu quả nghiệp vụ → Biện pháp/bằng chứng → Phần còn lại.**

Ví dụ:

> Broker nhận event nhưng publisher mất ACK → publisher phát lại → consumer có thể tạo hai thông báo → thử lại cùng `eventId` qua broker thật và xác nhận chỉ một bản ghi thông báo → vẫn còn rủi ro khi hai consumer instance xử lý đồng thời trên topology production.

### Nhóm rủi ro cần quét ở mỗi ranh giới

| Nhóm | Câu hỏi phát hiện rủi ro | Ví dụ |
|---|---|---|
| **Hợp đồng dữ liệu** | Kiểu, trường bắt buộc, phiên bản, enum và JSON/event schema có khớp? | Producer gửi `orderId` dưới kiểu số, consumer đợi UUID |
| **Tính toàn vẹn** | Có thể ghi dữ liệu nửa vời, mất tính nguyên tử hoặc vi phạm constraint? | Order đã lưu nhưng outbox event không được tạo |
| **Thời gian và bất đồng bộ** | Có độ trễ, message đến lặp, đến muộn hoặc thứ tự không bảo đảm? | Consumer đọc event khi trạng thái cần thiết chưa sẵn sàng |
| **Lỗi phụ thuộc** | Timeout, từ chối kết nối, `429`, `503`, broker/DB restart gây phản ứng gì? | Retry vô hạn, trả thành công giả, mất thông điệp |
| **Đồng thời** | Nhiều request/consumer xử lý cùng khóa có vi phạm bất biến? | Tạo hai đơn do thiếu unique constraint |
| **Cấu hình/vận hành** | Test có đúng dialect, topic, authentication, migration, isolation, feature flag? | Test xanh trên H2, lỗi với PostgreSQL production |
| **Quan sát/khôi phục** | Khi lỗi, có trace, correlation, cảnh báo và đường phục hồi? | Outbox kẹt nhiều giờ mà không có metric pending age |

Một sổ đăng ký rủi ro nên dùng **mã cố định**. Khi test thay đổi, cập nhật bằng chứng cho rủi ro tương ứng; không xóa rủi ro khỏi sổ chỉ vì một bài test xanh.

## 4. Tình huống xuyên suốt: đặt hàng qua database, Kafka và dịch vụ ngoài

Giả sử hệ thống có luồng sau:

```mermaid
flowchart LR
    Client[Client] -->|POST /orders| API[Orders API]
    API --> S[OrderService]
    S -->|HTTPS| Inv[Inventory API]
    S -->|cùng transaction| DB[(PostgreSQL: orders)]
    S -->|cùng transaction| Out[(PostgreSQL: outbox)]
    Out --> Pub[Outbox Publisher]
    Pub -->|orders.created| Kafka[(Kafka)]
    Kafka --> Consumer[Notification Consumer]
    Consumer --> Notify[(Notifications DB)]
```

Hợp đồng minh họa:

- API nhận `requestId`, `customerId`, `sku` và `quantity`; request hợp lệ và còn hàng tạo **đúng một đơn**.
- `orders` và `outbox_events` được ghi **trong cùng transaction PostgreSQL**. Thành công trả `201` với `orderId` sau khi transaction commit.
- Cùng `requestId` với cùng payload không tạo đơn thứ hai. Cùng khóa nhưng payload khác được xử lý theo lỗi xung đột đã định nghĩa.
- Publisher gửi `OrderCreated` **sau commit** và có thể retry khi broker lỗi; phương thức giao nhận có thể dẫn tới phát lại.
- Consumer dùng `eventId` để tránh tác dụng phụ trùng; thông báo là **eventual consistency**, không bắt buộc xuất hiện trước HTTP response.
- Inventory API được gọi qua HTTP; timeout, lỗi tạm thời và tính idempotent phải có chính sách được xác định.

Đây là **hợp đồng giả định cho bài học**, không phải mô tả một repository cụ thể. Khi triển khai, cần đối chiếu với API specification, schema, sự kiện và chính sách retry thực tế.

### Sổ rủi ro ban đầu

| ID | Kịch bản lỗi | Hậu quả nếu xảy ra | Bằng chứng cần để giảm rủi ro |
|---|---|---|---|
| **R1** | HTTP validation hoặc DTO mapping sai | Chấp nhận yêu cầu sai hoặc ghi sai dữ liệu | Request thật, response và row đã lưu |
| **R2** | Ghi order thành công nhưng ghi outbox thất bại | Mất sự kiện về đơn đã tạo | Test commit và failure injection trong cùng transaction DB thật |
| **R3** | Hai request đồng thời cùng `requestId` | Trùng đơn/đơn giao hai lần | Concurrent request + unique constraint DB |
| **R4** | Inventory timeout hoặc trả payload không hợp lệ | Tạo đơn khi chưa xác nhận hàng, hoặc retry gây lỗi | HTTP client thật với stub mô phỏng timeout/response xấu |
| **R5** | Publisher mất ACK và phát lại event | Consumer xử lý hai lần | Kafka thật + replay event + kiểm tra tác dụng phụ cuối |
| **R6** | Kafka ngừng khi order đã commit | Sự kiện gửi chậm/mất, hai hệ thống lệch trạng thái | Tắt/bật broker có kiểm soát, xác nhận outbox giữ event và tiếp tục gửi |
| **R7** | Nhiều instance, cấu hình hoặc triển khai khác CI | Lỗi chỉ xảy ra khi vận hành thực tế | Test xuyên dịch vụ có đại diện + quan sát staging/canary |

**Điểm mấu chốt:** test xanh tại một mức chỉ có thể giảm các rủi ro mà chính bài test đó trực tiếp tạo bằng chứng. Ví dụ `R5` không được giảm nhờ `R2` xanh, vì transaction PostgreSQL không chứng minh hành vi giao lại trên Kafka.

## 5. Đọc mức rủi ro còn lại sau từng tầng bằng ma trận

Với bộ kịch bản vừa liệt kê, giả sử mỗi tầng đã chạy một số bài test **đạt** và có kết quả ổn định. Ma trận sau mô tả **chuyển biến về bằng chứng**, không phải điểm số xác suất:

| Sau mức | Rủi ro đã có thêm bằng chứng | Rủi ro đáng chú ý vẫn còn | Bước hữu ích tiếp theo |
|---|---|---|---|
| **L0** Logic thuần | Một phần điều kiện hợp lệ/không hợp lệ của `R1`, quy tắc idempotency trong code | `R1` mapping HTTP; `R2–R7` chưa qua dependency thật | Tích hợp module và API/DB ở lát cắt nhỏ |
| **L1** Module trong JVM | Luồng bean/module, chuyển đổi domain, exception propagation | SQL/transaction `R2–R3`; HTTP thực `R4`; event `R5–R6`; topology `R7` | Test database thật và Spring context |
| **L2** PostgreSQL thật | Mapping/schema, commit thành công; nếu có test rollback và concurrency thì giảm `R2–R3` | API JSON chưa chắc đúng; `R4–R7` chưa được thực thi | Request qua HTTP, test client timeout |
| **L3** API + HTTP adapter | Request/response và mapping của `R1`; giả lập các lỗi client của `R4` | Provider thật vẫn có thể lệch hợp đồng; `R5–R7` | Test Kafka thật, contract/provider sandbox nếu cần |
| **L4** Broker + consumer | Có thể giảm `R5–R6` nếu test replay, retry, pause/recovery và tác dụng phụ | Chưa bao phủ phối hợp nhiều phiên bản, nhiều instance; `R7` | Một số E2E có chọn lọc, cấu hình sát staging |
| **L5** Nhiều service | Giảm một phần `R7` cho các luồng, phiên bản và cấu hình đã chạy | Race hiếm, lưu lượng thật, thay đổi phụ thuộc, lỗi vận hành | Canary, metric/trace, cảnh báo, rollback diễn tập |
| **L6** Vận hành | Có thêm bằng chứng hoạt động với dữ liệu/tải thực tế và khả năng phát hiện sự cố | Rủi ro không bao giờ bằng 0; bằng chứng có thể cũ sau thay đổi | Giám sát liên tục, cập nhật risk register, test hồi quy có mục tiêu |

Để đọc bảng đúng, phải hỏi thêm: **Tầng đó đã test những failure path nào?** Một suite L2 chỉ có happy path vẫn để nguyên `R2` ở tình huống outbox insert thất bại. Một suite L4 chỉ assert “producer đã gọi send” không cung cấp bằng chứng về broker, consumer hoặc idempotency.

### Đánh giá sau mỗi tầng bằng năm câu hỏi

1. **Phạm vi thật:** Thành phần, tiến trình, database, broker nào chạy thật? Phần nào bị mock/stub?
2. **Điều kiện đã thử:** Chỉ thành công hay có validation lỗi, timeout, rollback, retry, concurrency?
3. **Oracle:** Test đã quan sát đúng điều gì — method call, HTTP body, row sau commit, message nhận được hay tác dụng phụ cuối?
4. **Độ đại diện:** Version PostgreSQL/Kafka, migration, configuration, topology và dữ liệu có giống môi trường mục tiêu đủ để kết luận không?
5. **Chỗ mù:** Kịch bản nào còn chưa được chạy hoặc không thể phát hiện bằng cơ chế assertion hiện tại?

Sau năm câu hỏi, ghi trạng thái từng risk: **đã giảm có bằng chứng**, **chưa đủ bằng chứng**, **cao/cần xử lý**, hoặc **được chấp nhận với điều kiện cụ thể**. Không gán “đã giải quyết” chỉ vì tên test nghe đúng chủ đề.

## 6. Chấm mức ưu tiên mà không tạo cảm giác chắc chắn giả

Một thang định tính đơn giản hỗ trợ quyết định thứ tự test. **Đây là công cụ ưu tiên nội bộ**, không phải mô hình xác suất được hiệu chuẩn.

| Điểm | Mức ảnh hưởng `I` | Khả năng phát sinh `L`, theo phán đoán có căn cứ |
|---:|---|---|
| 1 | Ảnh hưởng nhỏ, dễ sửa hoặc phục hồi | Rất hiếm trong điều kiện dự kiến |
| 2 | Giảm chất lượng một phần chức năng | Khó xảy ra nhưng có đường kích hoạt |
| 3 | Một luồng nghiệp vụ bị gián đoạn | Có thể xảy ra ở tình huống lỗi cụ thể |
| 4 | Mất dữ liệu cục bộ, nhiều người dùng bị ảnh hưởng | Có bằng chứng lỗi từng xảy ra hoặc điều kiện thường gặp |
| 5 | Tổn thất nghiêm trọng, sai giao dịch khó phục hồi | Xảy ra thường xuyên hoặc thiếu cơ chế ngăn chặn trong điều kiện phổ biến |

Có thể dùng `P = I × L` để **xếp thứ tự trong cùng một nhóm**, với điều kiện ghi rõ vì sao chọn điểm. **Tích điểm không phải xác suất thực tế hay số tiền thiệt hại**. Một rủi ro có `I = 5` vẫn cần quan tâm ngay cả khi `L` thấp. Thường khi test đem lại bằng chứng mới, ta cập nhật **đánh giá khả năng lỗi hoặc độ tin cậy**, chứ không tự hạ hậu quả nếu sự cố xảy ra.

Ngoài `I` và `L`, thêm:

- **Độ tin cậy của đánh giá:** cao/trung bình/thấp; “không biết” không được mặc định thành “rủi ro thấp”.
- **Khả năng phát hiện:** nếu sự cố xảy ra, hệ thống có alert/metric hay chỉ khách hàng phát hiện?
- **Khả năng phục hồi:** có replay, reconciliation, rollback/compensation rõ ràng không?
- **Phạm vi bằng chứng:** test/version/configuration nào đã chạy, vào lúc nào và kết quả ra sao?

Ví dụ ghi sổ sau khi chạy một suite:

| Risk | Trước test | Bằng chứng mới | Sau test | Độ tin cậy | Phần còn lại/hành động |
|---|---|---|---|---|---|
| `R2` order/outbox không nguyên tử | Cao | Test PostgreSQL thật: commit đủ hai row; gây lỗi insert outbox trước commit và kiểm tra rollback | Giảm | Cao trong phạm vi một database transaction | Vẫn phải giám sát lỗi migration/schema; bổ sung các nhánh ghi khác |
| `R3` trùng request | Cao | Unit test idempotency logic xanh | Chưa đủ bằng chứng | Thấp | Chạy hai HTTP request đồng thời + unique constraint thật |
| `R4` HTTP timeout | Trung bình/cao | Test HTTP client qua stub có timeout và retry giới hạn | Giảm một phần | Trung bình | Provider thật có thể xử lý request trước timeout; cần idempotency/đối soát |
| `R5` event trùng | Cao | Broker thật và consumer test gửi lại cùng `eventId`, chỉ một hiệu ứng | Giảm | Trung bình | Bổ sung cạnh tranh đồng thời giữa hai consumer instance |

Nếu sau một thay đổi schema, migration hoặc version dependency, bằng chứng cũ không còn phù hợp, phải **đánh giá lại**: không giữ nguyên điểm giảm rủi ro chỉ vì test đã từng xanh trước đây.

## 7. Ví dụ kỹ thuật: đánh giá rủi ro sau mức persistence

Một bài test API → Spring Boot → PostgreSQL thật có thể chứng minh mapping/commit của lát cắt tạo đơn. Ví dụ minh họa dưới đây dùng **JUnit 5**, **Spring TestContext**, **TestRestTemplate** và **PostgreSQL Testcontainers**.

> Đoạn mã là khung cho ứng dụng giả định; cần endpoint `POST /orders`, migration bảng `orders` và `outbox_events`, dependency Spring Boot/Testcontainers tương ứng cùng fixture SKU hợp lệ. Không coi đây là mã độc lập chạy ngay khi chưa có ứng dụng.

```java
import com.fasterxml.jackson.databind.JsonNode;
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

import java.util.Map;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class OrderPersistenceRiskIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders_it")
            .withUsername("it")
            .withPassword("it");

    @DynamicPropertySource
    static void registerDatasource(DynamicPropertyRegistry properties) {
        properties.add("spring.datasource.url", postgres::getJdbcUrl);
        properties.add("spring.datasource.username", postgres::getUsername);
        properties.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;

    @Test
    void orderAndOutboxAreCommittedTogetherOnSuccess() {
        String requestId = UUID.randomUUID().toString();
        var request = Map.of(
            "requestId", requestId,
            "customerId", "customer-a",
            "sku", "book-001",
            "quantity", 2
        );

        ResponseEntity<JsonNode> response =
            http.postForEntity("/orders", request, JsonNode.class);

        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.CREATED);
        assertThat(response.getBody()).isNotNull();
        UUID orderId = UUID.fromString(response.getBody().path("orderId").asText());

        Integer orderRows = jdbc.queryForObject(
            "SELECT COUNT(*) FROM orders WHERE id = ? AND request_id = ?",
            Integer.class, orderId, requestId
        );
        Integer eventRows = jdbc.queryForObject(
            "SELECT COUNT(*) FROM outbox_events " +
            "WHERE aggregate_id = ? AND event_type = 'OrderCreated'",
            Integer.class, orderId
        );

        assertThat(orderRows).isEqualTo(1);
        assertThat(eventRows).isEqualTo(1);
    }
}
```

### Kết luận hợp lệ và giới hạn sau test này

**Có thể giảm rủi ro:**

- HTTP request đi qua web layer, serialization, service, repository và PostgreSQL thật; hai bảng có dữ liệu sau response thành công.
- Truy vấn SQL quan sát **trạng thái lưu trữ**, tránh chỉ `verify(save)` trên mock.
- Nếu migration của ứng dụng thực sự chạy trong test context, có thêm bằng chứng cho schema/mapping trên phiên bản PostgreSQL test.

**Vẫn còn:**

- Hai row xuất hiện cùng nhau ở happy path **chưa chứng minh rollback** khi một insert lỗi. Cần gây lỗi insert outbox trong cùng transaction và kiểm tra không còn order của `requestId` đó.
- Một request thành công **chưa chứng minh chống trùng khi chạy đồng thời**; cần unique constraint, hai client gọi gần đồng thời và đếm row theo khóa.
- Bảng outbox có event **không chứng minh Kafka đã nhận**. Kafka ngừng, publisher mất ACK hoặc consumer phát lại phải được test riêng.
- Test không mô phỏng được mọi cấu hình production, độ trễ hay sự cố hạ tầng; nếu Inventory API đang được mock, HTTP adapter thật vẫn chưa được chứng minh.

### Điểm tinh tế về transaction

Trong Spring TestContext, `@Transactional` trên phương thức test thường tạo transaction của **test thread** và rollback sau test. Với `@SpringBootTest(RANDOM_PORT)`, request HTTP chạy ở server thread với transaction riêng, có thể commit độc lập. Vì thế **rollback của test thread không tự xóa dữ liệu HTTP đã ghi**. Test nên có `requestId` duy nhất, dữ liệu cô lập và cleanup hoặc database riêng phù hợp.

Trong các suite chia sẻ Spring context, container khai báo `static @Container` thường dừng sau lớp test. Nếu context được cache rồi tái sử dụng với datasource trỏ tới container đã dừng, test lớp sau có thể thất bại. Chọn vòng đời container và Spring context nhất quán để bằng chứng không bị sai lệch do setup.

### Kiểm tra thật tình huống rollback

Thiết kế test `R2-failure` theo trình tự:

1. Tạo `requestId` mới, fixture hợp lệ.
2. Dùng cơ chế tiêm lỗi có kiểm soát khiến **insert outbox thất bại trước khi transaction commit**; chẳng hạn fixture khiến một constraint thực tế của bảng outbox bị vi phạm, nếu phù hợp với schema.
3. Gọi API thật, assert response thất bại theo hợp đồng, và query PostgreSQL bằng connection/transaction độc lập sau khi request hoàn tất.
4. Xác minh **không** có order **và** outbox event cho request này.
5. Ghi rõ nguyên nhân lỗi và kiểm tra để chắc chắn test thực sự đi tới đường ghi outbox. Nếu request thất bại từ validation trước đó, test **không** chứng minh rollback của insert.

Đừng gây lỗi ở bước publish Kafka **sau khi** transaction PostgreSQL đã commit rồi kỳ vọng row order rollback. Với outbox pattern, hành vi đúng khi broker lỗi thường là **giữ event đã commit để gửi lại**.

## 8. Đánh giá rủi ro còn lại sau HTTP adapter và messaging

### L3 — HTTP provider được mô phỏng bằng protocol stub

Giả sử `OrderService` gọi Inventory API. Dùng **HTTP client thật** trỏ tới WireMock hoặc stub server để kiểm tra:

- Request method/path/header/body có đúng hợp đồng không?
- `200` với payload hợp lệ được parse và ánh xạ đúng không?
- `400/409` được phân biệt với `429/503` theo chính sách lỗi nghiệp vụ/tạm thời không?
- Timeout có giới hạn, retry không vô hạn, response lỗi không bị hiểu nhầm thành “còn hàng” không?
- Trường hợp provider đã nhận request nhưng client mất response có được xử lý như **kết quả chưa xác định** không?

Sau những test này, rủi ro HTTP serialization/timeout của **adapter** giảm. Tuy nhiên **provider thật** vẫn có thể có khác biệt về schema, auth, TLS, rate limit và hành vi tải cao. Bài test hợp đồng giữa các bên hoặc một số bài sandbox kiểm tra tương thích có thể cần thiết theo mức ảnh hưởng.

Nếu Inventory API là thao tác **giữ chỗ kho** có tác dụng phụ, cần kiểm tra idempotency và cơ chế bù trừ: rollback database cục bộ không hoàn tác thao tác đã thành công ở dịch vụ ngoài.

### L4 — Broker thật chưa đồng nghĩa với workflow đã hoàn thành

Với Kafka Testcontainers, producer, serializer, broker và consumer thật, kiểm tra những kết quả sau:

| Kịch bản | Bằng chứng cần có | Rủi ro vẫn còn sau khi PASS |
|---|---|---|
| Publish event thành công | Topic nhận đúng key, schema/version và event payload | Chưa biết consumer có tạo kết quả đúng |
| Consumer nhận event | Thấy tác dụng phụ cuối cùng tương ứng `eventId` | Chưa biết xử lý trùng/race có an toàn |
| Broker mất kết nối | Outbox vẫn giữ event chưa xác nhận và gửi lại được | Chưa chắc chịu được mọi kiểu lỗi/partition mạng |
| Giao lại event | Hai lần nhận cùng `eventId` nhưng chỉ một tác dụng phụ logic | Chưa chắc an toàn khi hai consumer instance xử lý song song |
| Payload không hợp lệ | Luồng lỗi/dead-letter hoặc rejection đúng chính sách | Chưa bao phủ mọi version/schema evolution |

Vì messaging bất đồng bộ, assertion phải chờ **theo điều kiện với timeout**, thay vì cố định `Thread.sleep` rồi đọc row. Ví dụ minh họa khi consumer có repository:

```java
await().atMost(Duration.ofSeconds(15)).untilAsserted(() -> {
    assertThat(notificationRepository.countByEventId(eventId)).isEqualTo(1L);
});
```

Đây là một đoạn assertion rời, cần Awaitility cùng fixture, broker và consumer thực tế. Giá trị `15` giây chỉ dùng để minh họa **giới hạn chờ của test**, không phải cam kết SLA. Kiểm tra idempotency cần thêm bước **đã phát lại cùng `eventId`** và bảo đảm consumer có đủ cơ hội xử lý lần phát lại; chỉ đếm một row trước khi message thứ hai được xử lý có thể cho kết quả xanh giả.

Ngoài ra, kiểm tra **trạng thái publisher/outbox** cùng tác dụng phụ consumer. Nếu outbox đánh dấu đã gửi trước khi broker xác nhận, một test chỉ quan sát consumer thành công trong điều kiện bình thường vẫn bỏ sót nguy cơ mất event khi lỗi chen giữa.

## 9. Độ tin cậy của bằng chứng và rủi ro chính test

Kiểm thử có thể bị lỗi hoặc cho tín hiệu sai. Đánh giá rủi ro còn lại phải tính tới **chất lượng oracle và khả năng tái lập**:

| Dấu hiệu test | Vì sao đánh giá rủi ro bị sai | Cách cải thiện |
|---|---|---|
| Chỉ assert `2xx` | Side effect lưu sai hoặc mất event không bị phát hiện | Query database, kiểm tra event/consumer outcome theo mục tiêu |
| Verify mock thay vì chạy dependency liên quan | Không thực thi giao thức, SQL, broker, transaction | Thay đúng ranh giới cần kiểm chứng bằng dependency thật |
| Dùng H2 để kết luận PostgreSQL | Dialect/constraint/isolation khác nhau | PostgreSQL Testcontainers và migration thực |
| `Thread.sleep` ngẫu nhiên trong test Kafka | Race khiến test vừa false positive vừa flaky | Poll có timeout, correlation ID và trạng thái hoàn tất rõ ràng |
| Fixture/tài nguyên dùng chung | Test trước làm thay đổi dữ liệu của test sau | Unique ID, schema/topic/group riêng hoặc cleanup có kiểm soát |
| Bỏ qua test flaky trong CI | Rủi ro trở thành vô hình | Đánh dấu thiếu bằng chứng, sửa nguyên nhân, theo dõi flaky rate |
| Môi trường test khác production đáng kể | Bằng chứng không đại diện cho ranh giới cần bảo đảm | Ghi rõ chênh lệch, bổ sung test phù hợp/staging/canary |
| Assertion sau request chưa commit | Trạng thái quan sát bị hiểu nhầm | Xác định thread/transaction/commit boundary rõ ràng |

Để lưu được bằng chứng, mỗi kết quả quan trọng nên có: **scenario ID, risk ID, git revision/build, thời điểm chạy, version image/schema, môi trường, trạng thái pass/fail/skip, log correlation và người đánh giá**. Một báo cáo “100% test passed” nhưng 40% kịch bản rủi ro cao đang `@Disabled` **không** đồng nghĩa rủi ro được giảm.

### Rủi ro có thể tăng trở lại

Rủi ro còn lại không giảm một chiều. Sau khi đổi contract, migration, library, retry policy, topology hoặc traffic pattern, test cũ có thể không còn đại diện. Khi đó cần **mở lại** các rủi ro bị ảnh hưởng, xác định test nào phải chạy lại và xem cần thêm kịch bản hay không. Nếu test thất bại vì môi trường CI thiếu tài nguyên, chưa thể kết luận sản phẩm lỗi, nhưng cũng **chưa có bằng chứng PASS** cho hành vi đang đánh giá.

## 10. Chọn mức kiểm thử tiếp theo bằng giá trị giảm rủi ro

Việc “cứ thêm E2E test” thường tốn kém và làm chậm phản hồi mà chưa chắc giải quyết chỗ mù quan trọng. Chọn bước tiếp theo theo thứ tự:

1. **Chỉ ra rủi ro còn cao nhất** theo hậu quả, mức tiếp xúc, khả năng phục hồi và độ tin cậy của bằng chứng hiện có.
2. **Đặt giả thuyết lỗi cụ thể**: chẳng hạn “khi outbox insert lỗi, order vẫn được commit”.
3. **Chọn ranh giới tối thiểu đủ thật** để làm lộ lỗi: Spring + PostgreSQL thật cho transaction, HTTP stub cho timeout client, Kafka thật cho serializer/ack/replay.
4. **Định nghĩa oracle trước khi code**: row nào phải có/không có, trạng thái nào phải đạt, trong giới hạn bao lâu.
5. **Ước lượng chi phí CI và độ ổn định**: startup container, fixture, network, parallelism, log; tránh test quá rộng nếu cùng rủi ro được kiểm tra chắc chắn hơn ở tầng nhỏ.
6. **Cập nhật risk register sau khi chạy** bằng kết quả thực tế. Nếu test phát hiện lỗi, sửa rồi kiểm tra lại; nếu test bỏ qua, giữ nguyên trạng thái thiếu bằng chứng.

### Ví dụ quyết định sau một buổi review

Giả sử suite hiện có: unit test 300 ca xanh, PostgreSQL repository test 20 ca xanh, 2 ca HTTP happy path xanh; chưa có negative transaction, Kafka và concurrent request.

| Lựa chọn tiếp theo | Rủi ro được nhắm tới | Vì sao hữu ích | Quyết định ví dụ |
|---|---|---|---|
| Thêm 100 unit tests cho DTO mapping đã ổn định | Một phần `R1` | Có giá trị nếu xuất hiện nhánh mới, nhưng ít thêm bằng chứng cho lỗi commit | Sau |
| Test rollback outbox với PostgreSQL thật | `R2` — mất event | Hậu quả dữ liệu nghiêm trọng; môi trường hiện đã có | **Làm trước** |
| Test hai request cùng `requestId` | `R3` — trùng đơn | Kiểm tra unique constraint và race đang chưa có bằng chứng | **Làm sớm** |
| Kafka producer/consumer + replay | `R5–R6` | Xác minh lỗi mới tại broker và delivery | **Làm tiếp** |
| Một E2E 12 service không có assertion trạng thái cuối | Khó xác định | Tốn chi phí, oracle yếu | Thiết kế lại phạm vi trước |

Thứ tự này dựa trên **ví dụ về rủi ro và bằng chứng**, không phải ưu tiên cố định của mọi tổ chức. Một hệ thống thanh toán hoặc dữ liệu y tế có thể cần đặt trọng số thiệt hại và yêu cầu xác thực khác.

## 11. Cổng quyết định trước khi đưa thay đổi qua CI và phát hành

Mỗi mức tích hợp nên kết thúc bằng một **quyết định có điều kiện**, không chỉ một nhãn xanh/đỏ. Mẫu dưới đây giúp đội phát triển và QA trao đổi có căn cứ:

```mermaid
flowchart TD
    A["Chạy test ở mức được chọn"] --> B{"Bằng chứng hợp lệ, đầy đủ?"}
    B -->|Không| C["Sửa test/môi trường hoặc ghi thiếu bằng chứng"]
    B -->|Có| D{"Có lỗi sản phẩm quan trọng?"}
    D -->|Có| E["Tạo issue, sửa lỗi, chạy lại"]
    D -->|Không| F["Cập nhật từng risk ID"]
    F --> G{"Còn risk vượt ngưỡng chấp nhận?"}
    G -->|Có| H["Bổ sung test/kiểm soát hoặc chặn phát hành"]
    G -->|Không| I["Ghi người chấp nhận + điều kiện giám sát"]
```

Một báo cáo ngắn cho reviewer có thể có dạng:

```text
Build: checkout-api / commit abc123
Đã chạy: L2 PostgreSQL + L3 HTTP adapter + L4 Kafka adapter
R2: Giảm — có PASS cho commit và rollback khi insert outbox lỗi
R3: Chưa đủ bằng chứng — chưa chạy concurrent request
R5: Giảm một phần — replay tuần tự PASS; multi-consumer race chưa test
R6: Cao — publisher recovery test FAILED khi broker restart
Quyết định: Không phát hành tính năng event-driven hiện tại
Hành động: Sửa recovery, kiểm tra lại, bổ sung alert pending-outbox-age
Chủ sở hữu: Order team / Messaging team
```

Nếu tổ chức chấp nhận một rủi ro còn lại, phải ghi **ai chấp nhận, trong phạm vi nào, trong bao lâu, dựa trên bằng chứng nào, điều kiện nào khiến phải xem xét lại**. Ví dụ chỉ bật tính năng cho nhóm nhỏ, có cảnh báo và cơ chế tắt nhanh. Chấp nhận rủi ro là quyết định quản trị kỹ thuật có người chịu trách nhiệm, không phải thao tác tự động khi CI xanh.

### Nối test với quan sát vận hành

Một số lỗi rất khó tái hiện đầy đủ trong CI. Bù bằng chỉ số có ý nghĩa với ranh giới:

- **Orders/outbox:** số outbox event chưa gửi, tuổi bản ghi chờ lâu nhất, số lỗi publish, độ trễ commit → publish.
- **Messaging:** số lần retry, dead-letter, lag consumer, số event trùng bị chặn, thời gian tới tác dụng phụ cuối.
- **HTTP dependency:** timeout rate, `429/5xx`, số lần retry, request không xác định kết quả, circuit-breaker state.
- **API và dữ liệu:** tỉ lệ lỗi theo route, conflict idempotency, số transaction rollback, dữ liệu mất đồng bộ được phát hiện qua reconciliation.

Chỉ số và ngưỡng phải dựa trên kỳ vọng nghiệp vụ và đặc tính hệ thống. Metric có thể **phát hiện** sự cố, nhưng không tự ngăn ngừa mất dữ liệu; cần quy trình xử lý và phục hồi khi cảnh báo xuất hiện.

## 12. Bài thực hành: đánh giá lại sau ba vòng tích hợp

**Bối cảnh:** hệ thống đặt vé có API tạo booking, ghi `bookings` và `outbox_events` trong PostgreSQL, phát `BookingCreated` qua Kafka và consumer giữ chỗ ở hệ thống ghế. Mục tiêu nghiệp vụ là không tạo hai booking cho cùng idempotency key, không mất event của booking đã commit và không giữ chỗ trùng khi message được giao lại.

Nhóm đã chạy:

- **Vòng A:** 80 unit tests xanh; repository và Kafka client đều là mock.
- **Vòng B:** 12 test với PostgreSQL Testcontainers xanh cho CRUD và unique constraint; chưa thử rollback khi outbox insert thất bại.
- **Vòng C:** API test qua HTTP và 6 Kafka tests xanh cho publish/consume bình thường; không có timeout, replay event hay broker restart.

### Nhiệm vụ

1. Viết ít nhất **5 risk ID**, mỗi ID có trigger, hậu quả và mức ảnh hưởng. Tách lỗi transaction, idempotency, HTTP contract, publish/consume và recovery.
2. Sau từng vòng **A/B/C**, nêu bằng chứng nào thực sự mới; risk nào giảm, risk nào chưa đủ bằng chứng. Giải thích tại sao 80 unit tests không chứng minh PostgreSQL transaction.
3. Chọn **ba kịch bản ưu tiên tiếp theo**. Với mỗi kịch bản, ghi ranh giới thật, fixture, điều kiện lỗi, oracle, cách cô lập và giới hạn kết luận.
4. Một Kafka test dùng `Thread.sleep(1000)` rồi assert consumer đã tăng counter. Chỉ ra nguy cơ false positive/flaky và viết lại oracle sử dụng polling có timeout theo `eventId`.
5. Viết một báo cáo phát hành ngắn: risk nào cần chặn nếu failure path chưa đạt, risk nào có thể chấp nhận có điều kiện; nêu người quyết định, metric giám sát và cách rollback.

### Một phương án lập luận tham khảo

| Rủi ro | Sau A | Sau B | Sau C | Test tiếp theo có giá trị |
|---|---|---|---|---|
| Trùng booking cùng khóa | Chỉ có logic giả lập | Giảm một phần nhờ unique constraint | Chưa chứng minh hai request HTTP đồng thời | Chạy concurrent API requests, query đúng một booking |
| Booking commit không có outbox | Chưa có bằng chứng thật | CRUD xanh, nhưng rollback failure path chưa kiểm chứng | Không thay đổi đáng kể nếu chỉ happy path | Gây lỗi insert outbox và kiểm tra rollback |
| Kafka giao lại event gây giữ ghế hai lần | Chưa có bằng chứng | Chưa có bằng chứng | Publish/consume thường xanh, replay chưa có | Publish lại cùng `eventId`, xác minh một hold |
| Broker restart làm mất event | Chưa có bằng chứng | Outbox tồn tại khi ghi thành công | Happy path không chứng minh recovery | Khởi động lại broker có kiểm soát và xác minh event được gửi lại |
| Mapping HTTP payload sai | Unit có kiểm tra logic | DB mapping có thể được kiểm tra | API test có thể giảm nếu assert body và row | Bổ sung boundary cases và negative response |

Phương án này cho thấy **tăng mức tích hợp không tự giảm mọi rủi ro**: ví dụ sau vòng C, sự tồn tại của nhiều Kafka happy-path tests không thay thế ca broker restart hoặc event replay.

## 13. Checklist đánh giá residual risk sau mỗi mức

- [ ] Đã ghi rõ mức test, version, cấu hình, dữ liệu, ranh giới **chạy thật** và dependency được stub/mock.
- [ ] Mỗi risk ID có trigger, hậu quả, chủ sở hữu và bằng chứng tương ứng.
- [ ] Test đã quan sát trạng thái **sau commit** hoặc tác dụng phụ cuối, tùy mục tiêu; không chỉ đếm mock calls.
- [ ] Đã phân biệt happy path, validation, transaction failure, timeout, retry, concurrency, duplicate message và recovery.
- [ ] Với transaction, đã xác định thread/transaction boundary và có test failure path phù hợp.
- [ ] Với messaging, đã kiểm tra giới hạn chờ, correlation/event ID, khả năng phát lại và idempotency.
- [ ] Fixture, topic, consumer group và dữ liệu test đủ cô lập khi chạy lại hoặc song song trong CI.
- [ ] Test skipped/flaky/failed được đánh dấu **thiếu bằng chứng hoặc còn rủi ro**, không quy đổi thành PASS.
- [ ] Đã cập nhật risk register khi schema, dependency, topology hoặc logic thay đổi.
- [ ] Có quyết định tiếp theo: bổ sung kiểm thử, sửa lỗi, đưa vào giám sát, chấp nhận có điều kiện hoặc chặn phát hành.

**Kết luận:** Chiến lược tích hợp hiệu quả là một chuỗi **giảm bất định bằng bằng chứng có phạm vi rõ ràng**. Sau mỗi mức, điều quan trọng không phải “đã chạy bao nhiêu test”, mà là **rủi ro nào giờ có thể đánh giá tự tin hơn, rủi ro nào vẫn có thể gây thiệt hại và bước kiểm chứng nào đáng đầu tư nhất tiếp theo**.
