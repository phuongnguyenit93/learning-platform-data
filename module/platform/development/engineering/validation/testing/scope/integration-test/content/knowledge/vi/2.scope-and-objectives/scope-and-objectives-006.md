# Xác định yêu cầu chức năng và điều kiện lỗi cần kiểm chứng

> **Chương:** Phạm vi và mục tiêu  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`  
> **Trọng tâm:** Xác định chính xác hành vi nghiệp vụ và tình huống lỗi cần kiểm thử khi API, service, database, messaging và phụ thuộc bên ngoài tương tác. Biến các yêu cầu đó thành ca kiểm thử tích hợp có bằng chứng quan sát được, dùng JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để chạy ổn định trong CI.

## Kết quả học tập

Sau bài học, bạn có thể:

1. Phân biệt **yêu cầu chức năng**, **điều kiện lỗi**, **quy tắc bất biến** và **kỳ vọng về xử lý sự cố**.
2. Xây dựng danh mục yêu cầu có mã định danh, nguồn gốc, tiền điều kiện, hành vi và hậu điều kiện rõ ràng.
3. Suy ra ca kiểm thử tích hợp từ các luồng thành công, dữ liệu biên, lỗi nghiệp vụ, lỗi phụ thuộc và lỗi bất đồng bộ.
4. Xác định mỗi ca cần kiểm tra gì ở HTTP response, trạng thái PostgreSQL, sự kiện Kafka và hệ thống ngoài; phân biệt kết quả đã commit với kết quả cuối cùng của quy trình bất đồng bộ.
5. Lập ma trận truy vết yêu cầu → kịch bản → bằng chứng và ưu tiên bộ test chạy trong CI.

## 1. Bắt đầu từ hành vi cần được bảo đảm

**Yêu cầu chức năng** mô tả hệ thống phải làm gì khi nhận đầu vào và trạng thái hợp lệ: tạo đơn hàng, từ chối số lượng vượt giới hạn, lưu giao dịch, phát sự kiện hoặc trả dữ liệu cho người gọi. **Điều kiện lỗi** mô tả tình huống không thể thực hiện luồng bình thường: dữ liệu sai, vi phạm quy tắc nghiệp vụ, database từ chối ghi, phụ thuộc bên ngoài timeout, broker tạm ngừng hoặc thông điệp bị xử lý lặp.

Một integration test có ý nghĩa không chỉ trả lời “phương thức A có gọi B không?”. Nó phải trả lời **sự phối hợp thực sự giữa các phần có tạo ra trạng thái quan sát đúng như hợp đồng không?**

| Yếu tố | Câu hỏi phải trả lời | Ví dụ |
|---|---|---|
| Yêu cầu chức năng | Với đầu vào hợp lệ, kết quả mong đợi là gì? | Tạo đúng một đơn và một sự kiện outbox |
| Quy tắc nghiệp vụ | Điều kiện nào cho phép hoặc cấm thao tác? | `quantity` từ 1 đến 20; `requestId` không tạo đơn trùng |
| Bất biến dữ liệu (*invariant*) | Điều gì luôn phải đúng sau commit? | Đơn đã commit thì có sự kiện outbox tương ứng |
| Điều kiện lỗi | Điều gì có thể hỏng ở đầu vào, xử lý hoặc phụ thuộc? | PostgreSQL ghi outbox thất bại; HTTP provider timeout |
| Chính sách phản ứng | Hệ thống trả lỗi, rollback, retry hay bù trừ thế nào? | Rollback toàn bộ transaction; retry với backoff khi lỗi tạm thời |
| Bằng chứng kiểm thử | Cần quan sát ở đâu để khẳng định kết quả? | HTTP status/body, SQL row, event, trạng thái consumer |

**Lưu ý:** mã HTTP, khoảng retry, ngưỡng timeout, quy tắc trả lời khi request lặp và cơ chế bù trừ là **quyết định hợp đồng của hệ thống**. Bài học sử dụng một hợp đồng giả định để minh họa; khi áp dụng vào dự án, phải đối chiếu đặc tả và hành vi được đội sở hữu phê duyệt, không mặc định mọi API có cùng quy ước.

## 2. Thu thập yêu cầu từ những nguồn có thể kiểm chứng

Không nên suy ra toàn bộ test chỉ từ tên endpoint. Những nguồn thông tin cần đối chiếu gồm:

1. **Use case và acceptance criteria:** người dùng thực hiện gì, kết quả nào được xem là thành công, giới hạn nghiệp vụ ở đâu?
2. **Hợp đồng API:** OpenAPI, schema request/response, mã trạng thái, quy tắc validation, version và cơ chế idempotency.
3. **Domain invariant:** dữ liệu nào phải tồn tại cùng nhau, giới hạn số lượng, trạng thái đơn hợp lệ, điều kiện chuyển trạng thái.
4. **Schema và migration:** khóa ngoại, unique constraint, kiểu dữ liệu, kiểm tra `NOT NULL`, transaction và isolation.
5. **Hợp đồng messaging:** tên topic, event schema, key, `eventId`, thời điểm publish, đảm bảo giao nhận, cơ chế retry và dead-letter.
6. **Hợp đồng phụ thuộc:** khả năng trả lỗi, timeout, rate limit, retryability, hiệu ứng phụ và môi trường sandbox.
7. **Vận hành và sự cố đã từng xảy ra:** lỗi trong log, incident, giới hạn resource, độ trễ và các điều kiện CI có thể ảnh hưởng test.

Nếu hai nguồn mâu thuẫn, ghi **vấn đề cần làm rõ** cùng người sở hữu hợp đồng. Ví dụ tài liệu API bảo `409` khi trùng yêu cầu, nhưng yêu cầu nghiệp vụ lại đòi trả chính đơn cũ: không nên viết assertion dựa trên suy đoán. Một kịch bản chưa có expected outcome được thống nhất chưa phải là test có thể phê duyệt.

### Khuôn mẫu mô tả một yêu cầu có thể kiểm thử

```text
ID: FR-02
Tên: Tạo đơn thành công
Nguồn: Hợp đồng POST /orders và quy tắc giao dịch tạo đơn
Given: requestId chưa tồn tại; sku hợp lệ; quantity trong [1, 20]
When: Client gửi POST /orders
Then: API trả 201 cùng orderId
And: Database có đúng 1 order ứng với requestId
And: Cùng transaction có đúng 1 outbox event OrderCreated
Quan sát tại: HTTP response + PostgreSQL sau commit
Ngoài phạm vi: Kafka đã nhận event hoặc email đã gửi
```

Khuôn mẫu này buộc người viết chỉ ra **đầu vào, trạng thái ban đầu, hành động, kết quả và nơi quan sát**. Dòng “ngoài phạm vi” giúp tránh diễn giải sai một test xanh.

## 3. Ví dụ xuyên suốt: tạo đơn hàng

Giả sử ứng dụng Spring Boot nhận `POST /orders` với `requestId`, `customerId`, `sku`, `quantity`. Ứng dụng kiểm tra dữ liệu, kiểm tra khả dụng của sản phẩm (nếu có), lưu đơn vào PostgreSQL và ghi sự kiện `OrderCreated` vào bảng outbox **trong cùng database transaction**. Một publisher đọc outbox và gửi Kafka; consumer tiếp nhận rồi cập nhật hệ thống thông báo.

```mermaid
flowchart LR
    C[Client] -->|POST /orders| API[Order API]
    API -->|Validation| S[OrderService]
    S -.->|HTTP availability check| INV[Inventory API]
    S -->|transaction| D[(PostgreSQL: orders)]
    S -->|same transaction| O[(PostgreSQL: outbox_events)]
    O -->|read pending| P[OutboxPublisher]
    P -->|OrderCreated| K[(Kafka)]
    K -->|consume| N[Notification Consumer]
```

Để các expected outcome không mơ hồ, **hợp đồng ví dụ** quy định:

- `quantity` là số nguyên từ **1 đến 20**; `requestId` là khóa chống tạo trùng trong phạm vi người gọi được định nghĩa.
- Yêu cầu hợp lệ, chưa trùng tạo đơn thành công: `201 Created`, body có `orderId`; database có một order và một outbox event.
- Gửi lại cùng `requestId` và **cùng nội dung nghiệp vụ** trả `200 OK` với `orderId` đã tồn tại, không tạo thêm order/event; gửi lại cùng khóa nhưng nội dung khác trả `409 Conflict`.
- SKU hợp lệ nhưng không khả dụng trả `409 Conflict`, không tạo đơn/event. Phản hồi thất bại từ Inventory API có hợp đồng xử lý riêng, chẳng hạn `503 Service Unavailable` khi phụ thuộc tạm thời không hoạt động.
- Publisher chạy **sau khi** transaction tạo đơn commit. Kafka tạm ngừng không làm mất row outbox đã commit; việc phát sự kiện có thể hoàn thành về sau.
- Consumer phải chống tác dụng phụ lặp bằng `eventId` nếu thiết kế chấp nhận thông điệp được giao hơn một lần.

Các quy tắc trên là **giả định được tuyên bố rõ**, không phải chuẩn bắt buộc cho mọi dịch vụ. Nếu Inventory API thực hiện **giữ chỗ hàng tồn** thay vì chỉ đọc trạng thái, phải bổ sung yêu cầu bù trừ: rollback ở PostgreSQL không tự hủy việc giữ chỗ tại dịch vụ ngoài.

## 4. Liệt kê yêu cầu chức năng thành các điều kiện đo được

Đặt mã yêu cầu ổn định để trace và cập nhật khi hợp đồng thay đổi:

| ID | Yêu cầu | Dữ liệu/tiền điều kiện | Kết quả quan sát cần có |
|---|---|---|---|
| `FR-01` | Kiểm tra request | JSON hợp lệ; quantity từ 1 đến 20 | Chỉ chấp nhận dữ liệu hợp lệ theo schema và quy tắc nghiệp vụ |
| `FR-02` | Tạo đơn | `requestId` mới, SKU hợp lệ | `201`, đúng một order với trường đã ánh xạ và một event outbox |
| `FR-03` | Từ chối khi hết hàng | Inventory trả trạng thái không khả dụng | `409`; không tạo order hoặc event |
| `FR-04` | Tạo đơn idempotent | Cùng `requestId`, payload không đổi | Trả cùng `orderId`; không tăng số order/event |
| `FR-05` | Ghi đơn và outbox nguyên tử | Một transaction trong PostgreSQL | Commit có cả hai; lỗi trong transaction rollback cả hai |
| `FR-06` | Phát sự kiện đã commit | Có outbox event chờ gửi | Kafka nhận payload đúng hợp đồng; trạng thái outbox thay đổi theo cơ chế publisher |
| `FR-07` | Xử lý sự kiện | Consumer nhận `OrderCreated` hợp lệ | Tác dụng phụ mong đợi xảy ra, liên kết được với `orderId`/`eventId` |

### Làm rõ điểm chưa đủ cụ thể

**Không đo được:** “Hệ thống lưu đơn đúng.”  
**Đo được:** “Sau `POST /orders` trả `201`, bảng `orders` có đúng một row với `request_id = X`, `sku = Y`, `quantity = 2`, và bảng `outbox_events` có đúng một row `OrderCreated` gắn với `order_id` đó.”

**Không đo được:** “Retry phải hoạt động.”  
**Đo được:** “Khi Kafka không sẵn sàng trong đợt publish đầu, outbox vẫn giữ event chưa xác nhận; sau khi Kafka hoạt động trở lại, event được publish thành công trong giới hạn chờ của test, không mất payload.”

Hãy phân biệt **ý định nghiệp vụ** (ví dụ: không mất sự kiện) với **cơ chế thực thi** (ví dụ: dùng outbox). Một test cần có bằng chứng về hợp đồng; có thể kiểm tra cơ chế nếu chính cơ chế đó là phần rủi ro cần xác minh.

## 5. Phân loại điều kiện lỗi theo nơi phát sinh

Điều kiện lỗi cần được liệt kê **theo các ranh giới tích hợp**, không chỉ theo kiểu “happy path / unhappy path”. Cùng một mã lỗi có thể xuất phát từ nhiều nguyên nhân, và cùng một nguyên nhân có thể dẫn đến kết quả khác nhau tùy hợp đồng.

| Nhóm lỗi | Ví dụ lỗi được kích hoạt | Phản ứng dự kiến trong hợp đồng ví dụ | Kiểm tra trạng thái và tác dụng phụ |
|---|---|---|---|
| Đầu vào sai | Thiếu `sku`, JSON không parse được | `400 Bad Request` | Không có order/event ứng với request |
| Giá trị biên sai | `quantity = 0` hoặc `21` | `400 Bad Request` | Không ghi dữ liệu; thông báo validation nhất quán |
| Vi phạm nghiệp vụ | SKU hết hàng | `409 Conflict` | Không tạo order/event; không chuyển sang trạng thái thành công |
| Idempotency conflict | Một `requestId` với payload khác | `409 Conflict` | Dữ liệu cũ giữ nguyên; không tạo thêm order/event |
| Tranh chấp đồng thời | Hai request cùng `requestId` chạy gần nhau | Chỉ một order được tạo; response theo hợp đồng | Unique constraint đảm bảo một row; không có event trùng |
| Phụ thuộc HTTP không khả dụng | Inventory trả `503` hoặc timeout | `503` nếu hợp đồng quy định; retry giới hạn nếu thích hợp | Không ghi order/event khi chưa đủ điều kiện nghiệp vụ |
| Phụ thuộc HTTP sai schema | Inventory trả `200` nhưng body không hợp lệ | Ví dụ `502 Bad Gateway` theo hợp đồng | Không coi phản hồi sai là “còn hàng” |
| Ghi database thất bại | SQL constraint hoặc thao tác insert lỗi | Trả lỗi thích hợp, không phản hồi thành công | Transaction rollback; không để order/event nửa vời |
| Ghi outbox thất bại | Insert event lỗi trong transaction tạo đơn | Request thất bại | Không commit order nếu outbox không ghi được |
| Kafka tạm ngừng | Publisher không gửi/không nhận ack | Retry sau commit theo chính sách | Outbox vẫn tồn tại, không báo event đã phát khi chưa xác nhận |
| Consumer nhận lặp | Broker giao lại cùng `eventId` | Idempotent theo quy tắc consumer | Chỉ một tác dụng phụ logic; xử lý lại an toàn |
| Event không hợp lệ | Schema version lạ, thiếu trường bắt buộc | Từ chối/chuyển dead-letter theo chính sách | Không xử lý thành công giả; có trạng thái/lỗi theo dõi được |

Ba loại lỗi phải được phân biệt trong test:

- **Lỗi vĩnh viễn:** request không hợp lệ, thiếu quyền, schema sai không thể tự sửa. Retry cùng request thường không giúp ích; cần trả lỗi rõ ràng hoặc chuyển thông điệp sang luồng xử lý lỗi.
- **Lỗi tạm thời:** timeout, `429`, `503`, broker restart. Có thể retry nhưng phải có giới hạn, backoff, timeout và theo dõi kết quả.
- **Kết quả không rõ ràng:** request tới dependency đã được gửi nhưng client timeout trước khi biết bên kia có commit hay không. Không được tự khẳng định “chưa tạo gì”; cần idempotency key, tra cứu trạng thái hoặc cơ chế đối soát.

**Cẩn trọng với retry:** chỉ retry an toàn khi thao tác idempotent hoặc có cơ chế chống lặp/đối soát. Việc POST lại lệnh giữ chỗ hoặc thanh toán mà không có idempotency có thể gây tác dụng phụ trùng ngay cả khi HTTP client nhận timeout.

## 6. Từ yêu cầu đến kịch bản Given–When–Then

Mỗi kịch bản nên có `scenarioId`, liên kết `requirementId`, dữ liệu riêng và một **oracle** (điều kiện quyết định pass/fail). Một số trường hợp quan trọng:

### SC-01 — Tạo đơn và outbox thành công (`FR-02`, `FR-05`)

**Given** `requestId` chưa tồn tại, SKU hợp lệ, `quantity = 2`, các dependency cần thiết sẵn sàng.  
**When** client gửi `POST /orders`.  
**Then** API trả `201`, body có `orderId`; PostgreSQL có đúng một order gắn với `requestId`, trường dữ liệu đúng; có đúng một `OrderCreated` outbox gắn với `orderId`.  
**Phạm vi chứng minh:** HTTP → ứng dụng → PostgreSQL. Chưa chứng minh Kafka đã nhận event.

### SC-02 — Giá trị biên và validation (`FR-01`)

| `quantity` | Kỳ vọng | Giá trị kiểm chứng |
|---:|---|---|
| `0` | Từ chối | Biên dưới không hợp lệ |
| `1` | Chấp nhận | Biên dưới hợp lệ |
| `20` | Chấp nhận | Biên trên hợp lệ |
| `21` | Từ chối | Biên trên không hợp lệ |
| `null`, chuỗi không parse được | Từ chối | Kiểu dữ liệu/schema |

Với trường hợp từ chối, xác minh **không có dữ liệu mới** liên quan tới `requestId`. Với trường hợp được chấp nhận, cần fixture đảm bảo SKU còn khả dụng; nếu không, lỗi kho hàng có thể che mất yêu cầu cần test là validation.

### SC-03 — Lặp request và tranh chấp (`FR-04`)

**Given** một request hợp lệ đã tạo `orderId = O`.  
**When** gửi lại `requestId` và payload cũ.  
**Then** nhận lại `O`, số order và outbox event của khóa đó vẫn là một.  
**And** khi gửi đồng thời hai request mới với cùng khóa, cuối cùng vẫn chỉ có một order; cách trả lời của hai request phải theo hợp đồng đã thống nhất.

Không chỉ `verify` service gọi `save()` một lần: muốn chứng minh chống trùng thực sự phải quan sát constraint và dữ liệu đã commit, nhất là dưới concurrency.

### SC-04 — Không được commit nửa giao dịch (`FR-05`)

**Given** cơ chế test có thể khiến thao tác ghi outbox thất bại **bên trong transaction**.  
**When** gửi yêu cầu tạo đơn hợp lệ.  
**Then** request thất bại theo hợp đồng, không có row order và không có row outbox cho yêu cầu đó.

Không thể chứng minh atomicity chỉ từ SC-01: hai row cùng xuất hiện khi thành công vẫn chưa chứng minh chúng cùng rollback khi lỗi.

### SC-05 — HTTP provider timeout (`FR-03`, chính sách lỗi phụ thuộc)

**Given** HTTP stub mô phỏng Inventory API chậm quá timeout.  
**When** gửi yêu cầu tạo đơn.  
**Then** API trả lỗi tạm thời theo hợp đồng, không lưu order/event; số lần gọi, retry và backoff không vượt chính sách.  
**Cần kiểm chứng:** client HTTP thật có timeout và mapping exception đúng. Stub HTTP có kiểm soát giúp lặp lại tình huống mà không phụ thuộc dịch vụ thực.

### SC-06 — Broker gián đoạn và consumer xử lý trùng (`FR-06`, `FR-07`)

**Given** outbox có event đã commit, Kafka không khả dụng ở lượt publish đầu.  
**When** publisher thử gửi rồi broker hoạt động trở lại.  
**Then** outbox không mất event trong lúc lỗi; publisher tiếp tục theo chính sách và consumer nhận đúng payload.  
**And** khi cùng `eventId` được tiêu thụ thêm lần nữa, hệ thống không tạo thêm tác dụng phụ logic.

Đây là tình huống **eventual consistency**: phản hồi `201` của API có thể đến trước khi Kafka nhận event. Kỳ vọng “Kafka phải có event ngay tại thời điểm HTTP trả về” sẽ sai nếu kiến trúc dùng outbox bất đồng bộ.

## 7. Lập ma trận truy vết yêu cầu và bằng chứng

Ma trận giúp tránh tình trạng có nhiều test nhưng một yêu cầu quan trọng lại không được kiểm chứng.

| Requirement | Scenario | Ranh giới thật cần chạy | Oracle chính | Ưu tiên ví dụ |
|---|---|---|---|---|
| `FR-01` | `SC-02` | HTTP → validation | Response và không ghi row khi dữ liệu sai | P0 |
| `FR-02` | `SC-01` | HTTP → service → PostgreSQL | `201`, order fields, event row | P0 |
| `FR-03` | `SC-05` + ca hết hàng | HTTP client → HTTP stub | Lỗi đúng hợp đồng, không ghi dữ liệu | P1 |
| `FR-04` | `SC-03` | API → transaction → unique constraint DB | Một order/event cho một khóa; response nhất quán | P0 |
| `FR-05` | `SC-01`, `SC-04` | Service → PostgreSQL | Commit đủ hai row; rollback cả hai khi lỗi | P0 |
| `FR-06` | `SC-06` phần publisher | Publisher → Kafka thật | Event cuối cùng được gửi; outbox không mất | P1 |
| `FR-07` | `SC-06` phần consumer | Kafka → consumer → persistence | Payload và tác dụng phụ đúng; không lặp | P1 |

**P0/P1 là ví dụ phân loại**, không phải mức ưu tiên cố định của mọi dự án. Tăng ưu tiên cho hành vi có hậu quả tài chính, mất dữ liệu, vi phạm bảo mật, không thể khôi phục hoặc đã gây incident. Giảm mức đầu tư cho tổ hợp ít rủi ro khi những điều kiện đó đã được kiểm tra đầy đủ ở tầng phù hợp.

Một yêu cầu có thể cần nhiều loại test: unit test để bao phủ mọi nhánh tính toán, integration test để kiểm chứng persistence/network/serialization, contract test để phát hiện sai lệch provider–consumer, và một số ít end-to-end test cho hành trình nghiệp vụ. **Không suy từ số lượng test rằng độ bao phủ yêu cầu đã đủ.**

## 8. Hiện thực một lát cắt với JUnit, Spring TestContext và Testcontainers

Ví dụ sau kiểm chứng `SC-01` và một phần `SC-02` bằng API thật, service thật và PostgreSQL thật. **Đây là mã mẫu cho một ứng dụng giả định**: dự án cần có endpoint `POST /orders`, schema `orders(id UUID, request_id, sku, quantity)` và `outbox_events(aggregate_id UUID, event_type)`, các migration, các dependency test của Spring Boot/JUnit/Testcontainers và fixture để SKU hợp lệ. Nếu luồng tạo đơn gọi Inventory API, hãy cấu hình một HTTP stub/fixture sẵn sàng cho case thành công trước khi chạy mẫu này.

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
class OrderRequirementsIntegrationTest {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders_it")
            .withUsername("test")
            .withPassword("test");

    @DynamicPropertySource
    static void useContainerDatabase(DynamicPropertyRegistry properties) {
        properties.add("spring.datasource.url", postgres::getJdbcUrl);
        properties.add("spring.datasource.username", postgres::getUsername);
        properties.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired TestRestTemplate client;
    @Autowired JdbcTemplate jdbc;

    @Test
    void fr02_validOrder_createsOrderAndOutbox() {
        String requestId = "it-" + UUID.randomUUID();
        var payload = Map.of(
            "requestId", requestId,
            "customerId", "customer-001",
            "sku", "BOOK-001",
            "quantity", 2
        );

        ResponseEntity<JsonNode> response =
            client.postForEntity("/orders", payload, JsonNode.class);

        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.CREATED);
        assertThat(response.getBody()).isNotNull();
        UUID orderId = UUID.fromString(response.getBody().path("orderId").asText());

        Long orderCount = jdbc.queryForObject(
            "SELECT COUNT(*) FROM orders " +
            "WHERE id = ? AND request_id = ? AND sku = ? AND quantity = ?",
            Long.class, orderId, requestId, "BOOK-001", 2
        );
        Long outboxCount = jdbc.queryForObject(
            "SELECT COUNT(*) FROM outbox_events " +
            "WHERE aggregate_id = ? AND event_type = 'OrderCreated'",
            Long.class, orderId
        );

        assertThat(orderCount).isEqualTo(1L);
        assertThat(outboxCount).isEqualTo(1L);
    }

    @Test
    void fr01_zeroQuantity_returns400WithoutCreatingOrder() {
        String requestId = "it-" + UUID.randomUUID();
        var payload = Map.of(
            "requestId", requestId,
            "customerId", "customer-001",
            "sku", "BOOK-001",
            "quantity", 0
        );

        ResponseEntity<String> response =
            client.postForEntity("/orders", payload, String.class);

        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.BAD_REQUEST);
        Long orderCount = jdbc.queryForObject(
            "SELECT COUNT(*) FROM orders WHERE request_id = ?",
            Long.class, requestId
        );
        assertThat(orderCount).isZero();
    }
}
```

### Những gì đoạn test có và chưa có

- `@SpringBootTest(RANDOM_PORT)` mở HTTP server và chạy ứng dụng thật; `TestRestTemplate` gửi request qua HTTP. Điều này kiểm tra serialization, validation, service và persistence trong cùng lát cắt.
- `@DynamicPropertySource` chuyển cấu hình datasource sang PostgreSQL do Testcontainers khởi tạo; migration cần chạy trên chính DB đó. Test này có thể bắt sai khác SQL dialect, mapping và constraint mà mock repository không thể bắt.
- Dữ liệu mỗi test có `requestId` riêng, nên assertion không phụ thuộc row do test khác tạo. `FR-01` ở đây mới chứng minh `quantity = 0` và không tạo **order**; để chứng minh “không có outbox event”, schema/event payload cần có trường correlation truy vấn được hoặc có cơ chế quan sát riêng.
- Hai test chưa kiểm tra idempotency, concurrency, rollback khi ghi outbox thất bại, HTTP client tới Inventory, Kafka hay consumer. Những mục đó phải có scenario/test riêng theo ma trận.
- Dùng container tĩnh theo lớp phù hợp với minh họa, nhưng nếu Spring context được cache và dùng lại giữa các lớp sau khi container đã dừng, cần điều chỉnh vòng đời container/context để tránh trỏ tới datasource đã chết.

**Transaction quan trọng:** `@Transactional` trên phương thức test Spring thường rollback **test-managed transaction**. Với HTTP chạy ở server thread khác như ví dụ `RANDOM_PORT`, transaction phía server không nằm trong transaction của test; rollback ở test thread **không** xóa được row phía server đã commit. Cần fixture/correlation ID riêng và cleanup có kiểm soát, hoặc database riêng theo test/suite. Test lỗi ghi outbox phải kích hoạt lỗi **trước lúc commit** và kiểm tra không còn order/event tương ứng.

## 9. Mô phỏng lỗi mà vẫn giữ đúng ranh giới tích hợp

Chọn loại test double theo **điều gì muốn xác minh**, không chỉ vì setup nhanh:

| Mục tiêu | Nên giữ thật | Có thể kiểm soát bằng | Giới hạn bằng chứng |
|---|---|---|---|
| Persistence, mapping, constraint, transaction | Spring repository + PostgreSQL | Dữ liệu fixture; cơ chế gây lỗi trong giao dịch | Không chứng minh broker hoặc provider ngoài |
| HTTP client timeout/`503`/malformed JSON | HTTP client + serialization/timeout thật | WireMock hoặc HTTP stub server | Không chứng minh provider sản xuất hoạt động |
| Kafka producer/consumer, schema, ack, retry | Kafka broker, serializer, listener thật | Kafka Testcontainers và test producer/consumer | Không kiểm chứng toàn bộ luồng hệ thống nếu các adapter khác được stub |
| Quy tắc nghiệp vụ thuần túy | Logic service | Mock collaborator ở unit test | Không chứng minh SQL/network/serialization |

### Các bước cần làm cho test timeout HTTP

1. Dựng HTTP stub với endpoint và body đúng hợp đồng Inventory API.
2. Cấu hình URL của HTTP client trong Spring TestContext trỏ tới stub; chọn timeout test có giá trị được kiểm soát.
3. Cho stub cố tình trả `503` hoặc trì hoãn quá timeout; xác định liệu client có retry, số lần retry tối đa và thời điểm ngừng.
4. Gửi request qua Orders API; assert status/mã lỗi đúng hợp đồng, không tạo order/outbox.
5. Verify request được gửi tới stub đúng path/header/body; riêng các case retry phải quan sát được số lần gọi.

Để kiểm tra **mất kết nối sau khi bên kia đã nhận request**, stub nên mô phỏng phản hồi thất bại sau khi ghi nhận request. Tình huống này khác lỗi kết nối trước khi gửi: kết quả ở phía provider có thể **chưa biết**, do đó assertion không được mặc định rằng tác dụng phụ không xảy ra.

### Các bước cần làm cho test messaging

1. Tạo outbox event có `eventId` và `orderId` riêng; khởi chạy Kafka qua Testcontainers.
2. Cho publisher thật gửi sự kiện; xác minh schema/key và consumer thực sự xử lý event.
3. Dùng polling có timeout (ví dụ Awaitility) để đợi side effect; không dùng `Thread.sleep` cố định rồi đọc kết quả.
4. Gửi lại cùng `eventId` để kiểm tra idempotency ở **tác dụng phụ cuối**, không chỉ kiểm tra consumer được gọi một lần.
5. Thử lỗi tạm thời và event hỏng; xác minh retry/dead-letter theo chính sách của hệ thống, tránh loop vô hạn hoặc test treo CI.

Ví dụ assertion cho consumer bất đồng bộ (giả định đã có fixture, Kafka và repository tương ứng):

```java
await().atMost(Duration.ofSeconds(15)).untilAsserted(() -> {
    assertThat(notificationRepository.countByOrderId(orderId)).isEqualTo(1L);
});
```

`15` giây ở đây chỉ là giới hạn chờ minh họa. Ngưỡng thực tế phải dựa trên đặc tính CI và chính sách thời gian của hệ thống; điều kiện mong đợi không đạt trước timeout thì test phải thất bại, kèm đủ thông tin chẩn đoán.

## 10. Ưu tiên kịch bản để bộ test vừa đủ sâu vừa ổn định

Khi số tổ hợp đầu vào và lỗi lớn, không nhất thiết tạo tích Descartes của mọi input với mọi dependency failure. Chọn test theo **rủi ro tại ranh giới**, giá trị phát hiện lỗi và độ khó khôi phục trạng thái.

Gợi ý thứ tự ưu tiên:

1. **Bảo toàn dữ liệu:** commit/rollback, unique constraint, idempotency, không mất outbox event.
2. **Hợp đồng có thể quan sát:** API success/error, schema, mapping qua HTTP/SQL/event.
3. **Phụ thuộc dễ lỗi:** timeout, retry/backoff, rate limit, broker mất kết nối, consumer xử lý trùng.
4. **Biên và tổ hợp đặc biệt:** giá trị nhỏ nhất/lớn nhất, trạng thái giao dịch không hợp lệ, payload null/malformed, cạnh tranh đồng thời.
5. **Kịch bản khôi phục:** restart publisher, phát lại event, reconciliation khi không biết giao dịch từ xa thành công hay thất bại.

Với mỗi bài test CI, ghi rõ **điều kiện để chạy** (container runtime, migration, topic), **dữ liệu riêng**, **timeout hợp lý**, **cách truy vết lỗi** (requestId/eventId trong log) và **phạm vi có thể chạy song song**. Ưu tiên kiểm tra theo correlation key thay vì đếm mọi row trong database hoặc mọi message trên topic dùng chung.

Trong hệ thống bất đồng bộ, test cần chờ tới trạng thái cuối **theo điều kiện**, tránh assert ngay sau publish. Trong hệ thống HTTP, timeout phải được cấu hình rõ; trong hệ thống database, kiểm tra constraint/transaction phải dựa trên PostgreSQL thật nếu production dùng PostgreSQL. Những lựa chọn đó giảm việc “xanh local, đỏ CI” do chênh môi trường, thời gian và trạng thái dùng chung.

## 11. Bài thực hành: thiết kế phạm vi cho một tính năng mới

**Bài toán:** người dùng gửi `POST /payments` với `idempotencyKey`, `orderId`, `amount`; dịch vụ ghi yêu cầu thanh toán vào PostgreSQL, gọi cổng thanh toán qua HTTP và phát sự kiện `PaymentCompleted` khi xác nhận thành công. Cổng thanh toán đôi khi timeout sau khi đã xử lý yêu cầu.

**Yêu cầu thực hiện:**

1. Viết tối thiểu **5 yêu cầu chức năng** có ID, tiền điều kiện và hậu điều kiện có thể quan sát; bổ sung các bất biến “không thu tiền hai lần” và “event chỉ được công bố khi có xác nhận phù hợp”.
2. Liệt kê tối thiểu **8 điều kiện lỗi**, trong đó phải có invalid amount, trùng idempotency key, DB ghi thất bại, provider `4xx`, provider `5xx`, timeout **trước/sau khi gửi request**, Kafka ngừng và xử lý event lặp.
3. Với mỗi điều kiện, nêu hành vi dự kiến: trả lỗi, rollback, truy vấn trạng thái, retry, bù trừ hoặc đưa vào hàng đợi xử lý sau; không giả định rollback database có thể hoàn tác giao dịch ở provider.
4. Chọn **4 kịch bản integration test** có ranh giới thật cần chạy và bằng chứng tại API/DB/HTTP stub/Kafka; trình bày ma trận requirement → scenario.
5. Nêu cách tạo `idempotencyKey`/`eventId` riêng cho từng test, cleanup và polling có timeout để không tạo kết quả chập chờn trong CI.

### Tiêu chí đánh giá bài thực hành

Một thiết kế đạt yêu cầu khi người khác có thể đọc scenario và xác định chính xác **fixture nào cần dựng, phụ thuộc nào giữ thật, lỗi nào phải gây ra, trạng thái nào phải kiểm chứng, khi nào kết luận PASS/FAIL**. Nếu “timeout từ cổng thanh toán” được xử lý bằng cách gọi lại lệnh charge vô điều kiện, cần sửa thiết kế vì chưa giải quyết nguy cơ thu tiền lặp khi kết quả lần trước không rõ ràng.

## 12. Checklist trước khi đưa kịch bản vào bộ test tích hợp

- [ ] Yêu cầu có ID, nguồn gốc và expected outcome đã thống nhất.
- [ ] Đã xác định thành công, lỗi đầu vào, lỗi nghiệp vụ và lỗi phụ thuộc cho từng ranh giới quan trọng.
- [ ] Quy tắc bất biến/atomicity/idempotency có bằng chứng kiểm chứng độc lập.
- [ ] Kịch bản nêu rõ Given–When–Then, fixture, điều kiện lỗi được kích hoạt và oracle pass/fail.
- [ ] Đã phân biệt trạng thái **commit cục bộ**, **phát event** và **xử lý bất đồng bộ cuối cùng**.
- [ ] Đã nêu dependency giữ thật và dependency được stub, cùng giới hạn mà test không chứng minh.
- [ ] Có truy vết từ requirement đến test, độ ưu tiên theo rủi ro và người chịu trách nhiệm hợp đồng.
- [ ] Test có dữ liệu/correlation riêng, timeout có giới hạn, cleanup và log đủ chẩn đoán trong CI.

**Ý chính:** Một bộ integration test tốt bắt đầu bằng **yêu cầu và điều kiện lỗi có thể bác bỏ bằng bằng chứng**, sau đó mới chọn framework và môi trường. Khi biết chính xác hành vi, điểm commit, ranh giới phụ thuộc và trạng thái cần quan sát, chúng ta mới viết được test phản ánh rủi ro thật của ứng dụng.
