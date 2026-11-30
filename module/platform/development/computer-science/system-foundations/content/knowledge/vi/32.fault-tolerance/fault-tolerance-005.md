# Ngữ nghĩa at-most-once, at-least-once và phạm vi bảo đảm exactly-once

Trong hệ phân tán, một yêu cầu có thể được gửi qua mạng nhưng phản hồi bị mất; một message có thể đã được xử lý nhưng ACK chưa tới broker; một worker có thể hoàn tất cập nhật cơ sở dữ liệu rồi bị dừng trước khi ghi nhận tiến độ. Khi hệ thống thử lại, cùng một công việc có thể xuất hiện nhiều lần. Khi hệ thống không thử lại, công việc có thể biến mất mà người gửi không biết.

Ba ngữ nghĩa thường dùng để mô tả cách hệ thống xử lý tình huống này là **at-most-once**, **at-least-once** và **exactly-once**:

- **At-most-once:** một công việc được giao hoặc tạo hiệu ứng không quá một lần; nó có thể không xảy ra lần nào.
- **At-least-once:** hệ thống tiếp tục thử cho tới khi có xác nhận theo quy tắc; công việc có thể được giao hoặc xử lý nhiều lần.
- **Exactly-once:** một công việc logic tạo ra đúng một hiệu ứng được quan sát trong một phạm vi bảo đảm đã xác định, dù thông điệp hoặc thao tác có thể được gửi lại bên dưới.

Bài này thuộc chương **Chịu lỗi** trong lộ trình nền tảng hệ thống máy tính. Người học sẽ phân biệt giao nhận message, thực thi handler và hiệu ứng nghiệp vụ; phân tích các cửa sổ lỗi quanh ACK, commit và retry; thiết kế idempotency key cùng deduplication; hiểu transactional inbox/outbox; và xác định ranh giới mà một hệ thống thực sự có thể bảo đảm exactly-once.

## 1. Vì sao cần ngữ nghĩa giao nhận?

Một lời gọi qua mạng không giống một lời gọi hàm trong cùng tiến trình. Khi client gửi request tới server, có nhiều kết quả có thể xảy ra:

1. Request chưa rời client vì lỗi cục bộ.
2. Request rời client nhưng bị mất trên đường truyền.
3. Server nhận request nhưng dừng trước khi xử lý.
4. Server xử lý xong nhưng response bị mất.
5. Client nhận response nhưng bị dừng trước khi lưu kết quả.

Ở trường hợp 4, client không biết server đã thực hiện thao tác hay chưa. Nếu client gửi lại, server có thể thực hiện lần thứ hai. Nếu client không gửi lại, thao tác có thể đã thành công nhưng client không nhận được kết quả.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: Gửi request
    S->>S: Thực hiện nghiệp vụ
    S--xC: Response bị mất
    Note over C: Client không biết nghiệp vụ đã hoàn tất
    C->>S: Retry request
    S->>S: Có thể thực hiện lại
    S-->>C: Response
~~~

Ngữ nghĩa giao nhận xác định hệ thống ưu tiên điều gì khi không thể biết chắc một thao tác đã được thực hiện: tránh lặp, tránh mất, hay tạo một hiệu ứng logic duy nhất trong một phạm vi cụ thể.

## 2. Phân biệt delivery, processing và effect

Từ exactly-once thường được dùng chung chung, nhưng cần tách ít nhất ba tầng:

- **Delivery (giao nhận):** message được chuyển tới consumer hoặc endpoint bao nhiêu lần?
- **Processing (xử lý):** handler hoặc consumer thực thi logic bao nhiêu lần?
- **Effect (hiệu ứng):** thay đổi nghiệp vụ có thể quan sát được xảy ra bao nhiêu lần?

Ví dụ một message yêu cầu cộng 100 điểm vào tài khoản:

- Broker có thể giao cùng message hai lần.
- Consumer có thể chạy handler hai lần.
- Nếu consumer nhận diện message ID đã xử lý và bỏ qua lần sau, tài khoản chỉ được cộng 100 điểm một lần.

Như vậy, delivery có thể at-least-once, processing có thể nhiều lần, nhưng effect được bảo đảm một lần trong phạm vi giao dịch dữ liệu đã thiết kế.

| Tầng | Câu hỏi cần trả lời | Ví dụ quan sát |
|---|---|---|
| Delivery | Endpoint/consumer nhận message mấy lần? | Broker redelivery sau khi consumer mất kết nối |
| Processing | Handler chạy mấy lần? | Log bắt đầu xử lý có hai lần cùng message ID |
| Effect | Thay đổi nghiệp vụ xảy ra mấy lần? | Số dư chỉ thay đổi một lần |

Khi đọc tài liệu sản phẩm hoặc thiết kế hệ thống, hãy hỏi exactly-once đang nói về tầng nào, dữ liệu nào, và trong ranh giới transaction nào.

## 3. At-most-once: không xử lý quá một lần

**At-most-once** bảo đảm một message hoặc thao tác logic không được xử lý nhiều hơn một lần trong phạm vi đã định. Đổi lại, hệ thống chấp nhận khả năng công việc không được xử lý lần nào.

Một cách triển khai phổ biến là ghi nhận message đã tiêu thụ hoặc xác nhận vị trí đọc trước khi thực hiện nghiệp vụ:

1. Consumer lấy message.
2. Consumer commit offset hoặc ACK.
3. Consumer xử lý message.
4. Nếu tiến trình dừng sau bước 2 nhưng trước khi hoàn tất bước 3, message có thể không được giao lại.

~~~mermaid
sequenceDiagram
    participant B as Broker
    participant C as Consumer
    B->>C: Message M
    C->>B: ACK / commit trước xử lý
    B-->>C: Đã ghi nhận
    Note over C: Consumer crash trước khi xử lý M
    Note over B: M không được giao lại theo vị trí đã commit
~~~

Ưu điểm:

- Tránh thực hiện lặp do retry ở tầng giao nhận.
- Có thể giảm chi phí deduplication và xử lý trùng.
- Phù hợp với dữ liệu có thể bỏ qua hoặc thao tác mà lặp lại gây hại và mất một số sự kiện được chấp nhận.

Hạn chế:

- Message có thể mất khỏi luồng xử lý nếu consumer dừng sau ACK/commit nhưng trước khi tạo hiệu ứng.
- Không phù hợp nếu yêu cầu nghiệp vụ là mọi đơn hàng, thanh toán hoặc sự kiện đều phải được xử lý.
- Không thể suy ra rằng dữ liệu đã được xử lý chỉ vì broker đã nhận ACK.

At-most-once không có nghĩa hệ thống luôn thành công đúng một lần. Nó chỉ giới hạn số lần tối đa; số lần thực tế có thể là 0 hoặc 1.

Giới hạn này phải gắn với một đơn vị nhận diện cụ thể, chẳng hạn một broker record hoặc một request ID. Nếu producer phát cùng một ý định nghiệp vụ thành hai message khác ID, at-most-once trên từng record vẫn có thể xử lý mỗi record một lần và tạo hai hiệu ứng. Muốn nhận ra hai record đó là cùng một ý định, hệ thống cần khóa nghiệp vụ hoặc deduplication ở tầng ứng dụng.

## 4. At-least-once: tiếp tục thử cho tới khi được xác nhận

**At-least-once** ưu tiên tránh mất message. Sender hoặc broker giữ message chưa được xác nhận và thử giao lại khi timeout, kết nối đứt hoặc consumer không hoàn tất ACK.

Một trình tự điển hình:

1. Broker giao message M cho consumer.
2. Consumer thực hiện nghiệp vụ.
3. Consumer ACK sau khi xử lý.
4. Nếu consumer crash trước ACK, broker giao lại M.

~~~mermaid
sequenceDiagram
    participant B as Broker
    participant C as Consumer
    B->>C: Message M
    C->>C: Xử lý M và commit hiệu ứng
    Note over C: Crash trước ACK
    B->>C: Giao lại message M
    C->>C: Có thể xử lý M lần nữa
    C->>B: ACK M
~~~

Ưu điểm:

- Giảm nguy cơ mất công việc khi consumer hoặc mạng gặp lỗi.
- Dễ kết hợp với retry, queue bền vững và xác nhận sau xử lý.
- Phù hợp với tác vụ cần hoàn tất, miễn là hệ thống xử lý được message trùng.

Hạn chế:

- Một message có thể được giao nhiều lần.
- Handler có thể chạy lại sau khi đã tạo hiệu ứng nhưng ACK bị mất.
- Nếu thao tác không idempotent, retry có thể tạo hiệu ứng nghiệp vụ trùng.

At-least-once có nghĩa công việc được giao hoặc xử lý một hay nhiều lần theo điều kiện hoạt động và retry của hệ thống. Nó không có nghĩa mọi request sẽ thành công bất kể lỗi vĩnh viễn, hết hạn message, chính sách retry hay việc dead-letter.

## 5. Exactly-once: một hiệu ứng logic trong phạm vi xác định

**Exactly-once** thường được hiểu là mỗi công việc logic tạo ra đúng một hiệu ứng được quan sát, ngay cả khi message được giao hoặc handler chạy lại. Để đạt điều này, hệ thống cần nhận diện các lần gửi lại và đảm bảo việc ghi nhận đã xử lý cùng hiệu ứng nghiệp vụ được commit nhất quán.

Một mô hình đơn giản:

1. Message có ID ổn định.
2. Consumer kiểm tra ID đã được xử lý chưa.
3. Nếu chưa, consumer ghi nhận ID và thực hiện hiệu ứng trong cùng transaction.
4. Nếu đã xử lý, consumer bỏ qua hiệu ứng trùng và trả ACK.

~~~mermaid
flowchart TD
    MSG["Nhận message với ID ổn định"] --> CHECK{"ID đã được commit?"}
    CHECK -->|"Có"| SKIP["Bỏ qua hiệu ứng trùng"]
    CHECK -->|"Chưa"| TX["Mở transaction"]
    TX --> RECORD["Ghi ID vào bảng dedup"]
    RECORD --> EFFECT["Cập nhật dữ liệu nghiệp vụ"]
    EFFECT --> COMMIT["Commit cả hai cùng lúc"]
    COMMIT --> ACK["ACK message"]
    SKIP --> ACK
~~~

Điểm quyết định là **ghi dấu đã xử lý và hiệu ứng nghiệp vụ phải nằm trong cùng một ranh giới nguyên tử**. Nếu ghi dấu trước rồi crash trước hiệu ứng, công việc bị bỏ qua. Nếu tạo hiệu ứng trước rồi crash trước ghi dấu, retry có thể tạo hiệu ứng lần nữa.

Exactly-once không nhất thiết có nghĩa message chỉ được truyền qua mạng đúng một lần. Một hệ thống có thể giao message nhiều lần nhưng tạo một hiệu ứng duy nhất nhờ idempotency và transaction.

## 6. Cửa sổ lỗi giữa xử lý và ACK

Giả sử consumer thực hiện hai thao tác riêng: cập nhật database và ACK broker. Không có transaction chung bao trùm cả hai hệ thống, nên luôn có một khoảng giữa hai thao tác mà crash có thể làm trạng thái không rõ ràng.

| Thứ tự thao tác | Điểm crash | Kết quả có thể xảy ra |
|---|---|---|
| ACK trước, rồi cập nhật DB | Sau ACK, trước DB commit | Message không được giao lại nhưng hiệu ứng bị mất |
| DB commit trước, rồi ACK | Sau DB commit, trước ACK | Broker giao lại; hiệu ứng có thể bị lặp |
| DB commit và ACK đều hoàn tất | Sau cả hai | Thông thường hoàn tất theo mong muốn |

Không thể loại bỏ khoảng lỗi chỉ bằng cách đổi thứ tự hai thao tác. ACK trước ưu tiên at-most-once và có nguy cơ mất; commit trước ưu tiên at-least-once và có nguy cơ trùng. Cần một cơ chế bổ sung như deduplication nguyên tử, transactional messaging hoặc giao thức phối hợp có phạm vi rõ ràng.

## 7. Idempotency: lặp lại mà không lặp hiệu ứng

Một thao tác **idempotent** có cùng hiệu ứng trạng thái nếu thực hiện một hay nhiều lần với cùng đầu vào logic:

\[
f(f(x))=f(x).
\]

Ví dụ đặt trạng thái đơn hàng thành SHIPPED là idempotent nếu lệnh lặp lại không tạo thêm hiệu ứng. Ngược lại, lệnh cộng thêm 100 điểm mỗi lần chạy không idempotent:

\[
balance \leftarrow balance+100.
\]

Lặp lệnh này hai lần làm số dư tăng 200.

Có thể thiết kế thao tác thành idempotent bằng cách:

- Dùng ID thao tác ổn định và lưu kết quả đã thực hiện.
- Dùng unique constraint để ngăn ghi nhận cùng ID hai lần.
- Dùng phép gán trạng thái mong muốn thay vì phép cộng lặp lại khi phù hợp.
- Dùng version hoặc compare-and-set để tránh cập nhật lặp trên cùng phiên bản.
- Đưa việc kiểm tra trùng và thay đổi nghiệp vụ vào cùng transaction.

Idempotency không giống deduplication. Idempotency là tính chất của thao tác hoặc API; deduplication là kỹ thuật nhận diện và loại bỏ các lần xuất hiện trùng. Deduplication thường giúp tạo hiệu ứng idempotent cho một luồng message.

## 8. Idempotency key cho API

Với API có thao tác tạo giao dịch, client có thể gửi một **idempotency key** duy nhất cho một ý định nghiệp vụ. Khi retry do timeout, client dùng lại key đó thay vì tạo key mới.

Ví dụ:

~~~http
POST /payments HTTP/1.1
Host: api.example.com
Content-Type: application/json
Idempotency-Key: order-8472-payment-v1

{"order_id":"8472","amount":250000,"currency":"VND"}
~~~

Server lưu key cùng trạng thái và kết quả xử lý. Nếu request cùng key được gửi lại:

- Nếu thao tác đã hoàn tất, server trả lại kết quả đã lưu.
- Nếu thao tác đang xử lý, server có thể trả trạng thái đang xử lý hoặc cho client thử lại sau.
- Nếu request cùng key nhưng payload khác, server nên từ chối hoặc báo xung đột thay vì dùng lại kết quả sai ngữ cảnh.

Key phải đại diện cho một ý định nghiệp vụ ổn định. Client không được tạo key mới cho mỗi lần retry; nếu làm vậy, server sẽ coi mỗi lần gửi là một thao tác mới.

### Lưu ý khi thiết kế key

- Key cần đủ duy nhất trong phạm vi tenant, người dùng hoặc API phù hợp.
- Lưu hash hoặc fingerprint của request để phát hiện cùng key nhưng payload khác.
- Đặt thời hạn lưu key phù hợp với thời gian retry, thời gian xử lý trễ và khả năng replay.
- Lưu kết quả hoặc trạng thái đủ để trả lời retry nhất quán.
- Xử lý hai request đồng thời cùng key bằng unique constraint hoặc khóa nguyên tử.

Nếu xóa key quá sớm, một request cũ được retry hoặc replay sau đó có thể tạo hiệu ứng lần nữa.

## 9. Deduplication trong consumer

Với message broker, mỗi message nên có định danh ổn định, chẳng hạn event ID hoặc command ID. Consumer lưu ID đã xử lý trong một bảng inbox/deduplication.

Ví dụ cấu trúc SQL:

~~~sql
CREATE TABLE processed_messages (
    consumer_name TEXT NOT NULL,
    message_id TEXT NOT NULL,
    processed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, message_id)
);
~~~

Khi xử lý message, consumer bắt đầu transaction, chèn ID vào bảng và cập nhật dữ liệu nghiệp vụ. Nếu khóa chính đã tồn tại, message là bản giao lại và không được áp dụng hiệu ứng lần nữa.

~~~sql
-- Cú pháp minh họa theo PostgreSQL
BEGIN;

INSERT INTO processed_messages (consumer_name, message_id)
VALUES ('billing-projection', 'evt-9f31')
ON CONFLICT DO NOTHING
RETURNING message_id;

-- Ứng dụng kiểm tra kết quả RETURNING:
-- Có một hàng: cập nhật dữ liệu nghiệp vụ trong transaction này.
-- Không có hàng: ID đã tồn tại, bỏ qua hiệu ứng trùng.

COMMIT;
~~~

Đây là mẫu minh họa theo cú pháp PostgreSQL; các hệ quản trị khác có cú pháp lấy số hàng được chèn khác nhau. Ứng dụng phải chỉ cập nhật nghiệp vụ khi nó thực sự giành được quyền xử lý message ID đó. Cả thao tác insert và cập nhật nghiệp vụ phải nằm trong cùng transaction.

Deduplication table phải được lưu bền vững. Một cache trong RAM không đủ nếu process restart hoặc consumer chuyển sang máy khác. Cũng cần quyết định thời gian giữ ID: giữ quá ngắn có thể cho phép replay cũ tạo hiệu ứng lại; giữ vĩnh viễn có thể làm bảng tăng không giới hạn.

## 10. Vì sao dedup và hiệu ứng phải cùng transaction?

Xét hai thao tác:

1. Ghi message ID vào bảng processed_messages.
2. Cộng tiền vào tài khoản.

Nếu hai thao tác không cùng transaction:

- Ghi ID trước, crash trước khi cộng tiền: retry thấy ID tồn tại và bỏ qua; tiền không được cộng.
- Cộng tiền trước, crash trước khi ghi ID: retry cộng tiền lần nữa.

Nếu hai thao tác cùng transaction ACID:

- Hoặc cả ID và hiệu ứng đều commit.
- Hoặc cả hai rollback.
- Khi broker giao lại sau crash, consumer nhìn thấy trạng thái đã commit hoặc chưa commit một cách nhất quán.

~~~mermaid
flowchart TD
    START["Consumer nhận message"] --> BEGIN["BEGIN transaction"]
    BEGIN --> INSERT["INSERT message ID"]
    INSERT --> DUP{"ID đã tồn tại?"}
    DUP -->|"Có"| ROLLBACK["Không tạo hiệu ứng; kết thúc xử lý trùng"]
    DUP -->|"Chưa"| UPDATE["Cập nhật nghiệp vụ"]
    UPDATE --> COMMIT["COMMIT"]
    COMMIT --> ACK["ACK broker"]
    ROLLBACK --> ACK
~~~

ACK thường được gửi sau commit. Nếu process crash sau commit nhưng trước ACK, broker giao lại; lần sau consumer phát hiện ID đã tồn tại và không lặp hiệu ứng. Consumer có thể ACK bản giao lại an toàn.

## 11. Transactional inbox và transactional outbox

**Inbox pattern** lưu message ID đã nhận và hiệu ứng nghiệp vụ trong cùng transaction của database. Nó giúp consumer xử lý message at-least-once mà tránh áp dụng hiệu ứng trùng trong phạm vi database đó.

**Outbox pattern** giải quyết chiều ngược lại: một dịch vụ vừa cập nhật database nghiệp vụ vừa cần phát event. Nếu cập nhật DB rồi gửi message riêng, crash giữa hai bước có thể làm DB đã đổi nhưng event không được gửi, hoặc event đã gửi nhưng DB rollback.

Outbox lưu thay đổi nghiệp vụ và event cần phát trong cùng transaction:

1. Transaction cập nhật đơn hàng.
2. Cùng transaction chèn event vào bảng outbox.
3. Commit cả hai.
4. Một relay đọc outbox và publish event tới broker.
5. Relay đánh dấu event đã gửi hoặc lưu checkpoint.

~~~mermaid
flowchart LR
    APP["Order service"] --> TX["Database transaction"]
    TX --> ORDER["Update orders"]
    TX --> OUTBOX["Insert outbox event"]
    ORDER --> COMMIT["Commit"]
    OUTBOX --> COMMIT
    COMMIT --> RELAY["Outbox relay"]
    RELAY --> BROKER["Message broker"]
    BROKER --> CONSUMER["Consumer + inbox dedup"]
~~~

Outbox bảo đảm thay đổi DB và bản ghi sự kiện được tạo cùng nhau trong một transaction. Relay vẫn có thể publish event nhiều lần nếu broker nhận event nhưng ACK hoặc checkpoint của relay bị mất. Consumer vẫn cần idempotency hoặc inbox deduplication.

Vì vậy, outbox không tự tạo exactly-once delivery trên toàn mạng. Nó giúp đạt **không mất event giữa commit DB và phát event**, còn việc tránh hiệu ứng lặp ở consumer cần một cơ chế tương ứng.

## 12. Phạm vi exactly-once của message broker

Một broker có thể cung cấp các tính năng như producer idempotence, transaction, offset commit và read-committed. Các tính năng đó có thể bảo đảm một số hiệu ứng đúng một lần trong phạm vi broker hoặc pipeline stream processing được hỗ trợ.

Ví dụ một pipeline:

1. Consumer đọc message từ topic A.
2. Xử lý message và tạo output cho topic B.
3. Ghi output và offset đã đọc trong cùng transaction broker.
4. Transaction commit nguyên tử; consumer đọc theo chế độ chỉ thấy transaction đã commit nếu broker yêu cầu cấu hình isolation như vậy.

Nếu worker crash trước commit, transaction chưa hoàn tất có thể bị hủy và input được xử lý lại. Nếu commit thành công nhưng ACK kết quả commit bị mất, client/framework có thể khôi phục trạng thái transaction và offset từ broker, tránh tạo output logic lần thứ hai trong phạm vi transaction được broker bảo vệ khi được cấu hình đúng.

Điểm quan trọng là phạm vi bảo đảm:

- Input và output có nằm trong cùng broker/transaction domain không?
- Offset hoặc checkpoint có được commit cùng output không?
- Consumer có đọc theo isolation level phù hợp để không nhìn thấy dữ liệu transaction chưa commit không?
- Side effect bên ngoài broker có được đưa vào cùng giao dịch hay không?

Không nên chuyển một tuyên bố exactly-once của broker thành kết luận rằng toàn bộ hệ thống, gồm database, email, thanh toán và API bên thứ ba, cũng exactly-once. Phạm vi được hỗ trợ phụ thuộc sản phẩm, phiên bản, cấu hình và loại connector.

## 13. Vì sao exactly-once xuyên nhiều hệ thống khó?

Giả sử một consumer nhận message, cập nhật database, rồi gọi API thanh toán của nhà cung cấp bên ngoài. Database và API bên ngoài không tham gia cùng một transaction nguyên tử.

~~~mermaid
sequenceDiagram
    participant C as Consumer
    participant D as Database
    participant P as Payment API
    C->>D: Ghi trạng thái PAYMENT_PENDING
    D-->>C: Commit thành công
    C->>P: Charge payment
    P->>P: Trừ tiền thành công
    P--xC: Response bị mất
    Note over C: Không biết payment đã được charge
    C->>P: Retry
    Note over P: Có thể charge lần hai nếu không hỗ trợ idempotency
~~~

Nếu consumer retry, nhà cung cấp có thể trừ tiền lần nữa. Nếu consumer không retry, có thể giao dịch chưa bao giờ được thực hiện. Consumer không thể tự suy ra kết quả từ việc response bị mất.

Các lựa chọn:

- Nhà cung cấp hỗ trợ idempotency key ổn định cho một payment intent.
- Nhà cung cấp có API tra cứu trạng thái giao dịch theo mã tham chiếu.
- Dùng state machine để lưu trạng thái PENDING, CONFIRMED, FAILED và đối soát kết quả chưa rõ.
- Dùng saga/compensation cho quy trình nhiều dịch vụ, chấp nhận rằng các bước có thể được hoàn tác bằng hành động nghiệp vụ bù.

Không có cách tổng quát để bảo đảm một hiệu ứng đúng một lần với một hệ thống bên ngoài không cung cấp idempotency, transaction hoặc khả năng tra cứu trạng thái đáng tin cậy.

## 14. Exactly-once effect không đồng nghĩa exactly-once execution

Một handler có thể chạy hai lần vì message được giao lại. Nếu lần đầu commit thành công nhưng ACK mất, lần thứ hai cần nhận ra công việc đã hoàn tất. Như vậy:

- Execution count có thể lớn hơn 1.
- Delivery count có thể lớn hơn 1.
- Business effect count có thể bằng 1.

Đây thường là cách thực tế để đạt exactly-once effect. Hệ thống không cần ngăn mọi lần thực thi lặp; nó cần làm cho lần lặp không tạo thêm hiệu ứng.

Ví dụ một consumer xử lý sự kiện ORDER_PAID:

1. Nhận event ID evt-123.
2. Transaction ghi evt-123 vào inbox và đổi đơn hàng sang PAID.
3. Commit.
4. ACK bị mất, broker giao lại evt-123.
5. Consumer thấy ID đã có và không đổi trạng thái lần nữa.
6. Consumer ACK bản giao lại.

Handler đã được gọi hai lần, nhưng trạng thái đơn hàng chỉ chuyển sang PAID một lần.

## 15. Retry, timeout và backoff

Retry là cơ chế cần thiết để vượt qua lỗi tạm thời, nhưng retry không tự làm thao tác an toàn. Trước khi retry, cần xác định:

- Lỗi có khả năng tạm thời hay là lỗi nghiệp vụ vĩnh viễn?
- Request có thể đã tạo hiệu ứng dù client không nhận response không?
- Thao tác có idempotent không?
- Có idempotency key hoặc deduplication không?
- Hạn retry và deadline còn bao lâu?

Các kỹ thuật thường dùng:

- **Exponential backoff:** tăng khoảng chờ giữa các lần retry.
- **Jitter:** thêm ngẫu nhiên để nhiều client không retry đồng thời.
- **Retry budget:** giới hạn tổng số lần hoặc tổng thời gian retry.
- **Timeout:** giới hạn thời gian chờ một lần gọi.
- **Circuit breaker:** tạm ngừng gọi dịch vụ đang lỗi để tránh khuếch đại sự cố.
- **Dead-letter queue (DLQ):** chuyển message không xử lý được sau chính sách retry sang vùng cách ly để điều tra.

~~~mermaid
flowchart TD
    SEND["Thực hiện thao tác"] --> RESULT{"Kết quả"}
    RESULT -->|"Thành công"| DONE["Hoàn tất"]
    RESULT -->|"Lỗi tạm thời"| RETRY{"Còn retry budget?"}
    RETRY -->|"Có"| WAIT["Backoff + jitter"]
    WAIT --> SEND
    RETRY -->|"Không"| DLQ["DLQ / báo lỗi / đối soát"]
    RESULT -->|"Lỗi nghiệp vụ vĩnh viễn"| FAIL["Không retry mù quáng"]
~~~

Không retry mọi lỗi 4xx hoặc mọi lỗi database giống nhau. Ví dụ lỗi xác thực, dữ liệu không hợp lệ hoặc vi phạm quy tắc nghiệp vụ thường cần sửa đầu vào; retry không làm chúng tự biến mất. Lỗi timeout lại có thể là kết quả không xác định, nên idempotency quan trọng.

## 16. Ordering và delivery semantics là hai vấn đề riêng

At-most-once, at-least-once và exactly-once nói về số lần giao nhận hoặc hiệu ứng. Chúng không tự bảo đảm thứ tự message.

Ví dụ hai event cho cùng tài khoản:

1. Đặt số dư thành 100.
2. Đặt số dư thành 50.

Nếu event thứ hai được xử lý trước rồi event thứ nhất xử lý sau, trạng thái cuối có thể thành 100 dù thứ tự nghiệp vụ mong muốn là 50. Ngay cả khi mỗi event chỉ tạo hiệu ứng một lần, thứ tự vẫn có thể sai.

Để quản lý ordering, có thể dùng:

- Sequence/version number theo entity.
- Partition key để các event cùng entity đi cùng một partition có thứ tự.
- Kiểm tra version trước khi áp dụng event.
- Buffer event tới khi nhận đủ thứ tự hoặc phát hiện gap.
- Dùng timestamp nghiệp vụ chỉ khi có quy tắc xử lý clock skew rõ ràng.

Deduplication xử lý event trùng; ordering xử lý event đến sai thứ tự. Hệ thống thường cần cả hai.

## 17. Thiết kế một consumer an toàn khi redelivery

Một consumer at-least-once có thể theo quy trình:

1. Nhận message có message ID ổn định.
2. Bắt đầu transaction database.
3. Thử insert message ID vào inbox với unique constraint.
4. Nếu ID đã tồn tại, không áp dụng hiệu ứng; commit/hoàn tất xử lý trùng.
5. Nếu ID mới, kiểm tra điều kiện nghiệp vụ và cập nhật dữ liệu trong cùng transaction.
6. Commit transaction.
7. Chỉ sau commit mới ACK broker.

Pseudocode:

~~~text
onMessage(message):
    begin database transaction

    inserted = insert inbox(message.consumer, message.id)
               if not exists

    if inserted:
        apply business change(message.payload)

    commit database transaction
    acknowledge broker message
~~~

Nếu process crash trước commit, database rollback và broker có thể giao lại. Nếu crash sau commit nhưng trước ACK, broker giao lại nhưng unique constraint ngăn hiệu ứng trùng. Nếu ACK thành công, message không cần giao lại theo cơ chế broker.

Để an toàn, insert inbox và business change phải cùng database transaction. Nếu business change gọi một dịch vụ ngoài, transaction database không thể tự bao trùm side effect đó; cần idempotency key, outbox/saga hoặc cơ chế phối hợp riêng.

## 18. Lựa chọn ngữ nghĩa theo loại công việc

| Công việc | Ngữ nghĩa thường cân nhắc | Lý do |
|---|---|---|
| Telemetry có thể mất một số mẫu | At-most-once hoặc best-effort | Giảm tải; không cần xử lý lại mọi mẫu |
| Log hoặc event cần lưu đầy đủ | At-least-once + consumer idempotent | Ưu tiên không mất, chấp nhận dedup |
| Cập nhật số dư, ghi sổ kế toán | At-least-once delivery + transactional dedup | Cần hiệu ứng nghiệp vụ duy nhất và audit |
| Tạo payment qua API ngoài | Retry với idempotency key và đối soát | Response có thể mất sau khi nhà cung cấp đã thực hiện |
| Pipeline xử lý stream trong cùng broker | Transactional exactly-once nếu phạm vi broker hỗ trợ | Có thể commit input offset cùng output |
| Gửi email | At-least-once có thể gây email trùng; at-most-once có thể mất email | Cần quyết định ưu tiên và kiểm soát bằng ID/nhà cung cấp |
| Cập nhật trạng thái cache | Idempotent write hoặc at-most-once tùy dữ liệu | Có thể tái tạo từ nguồn chính |

Không có một ngữ nghĩa tốt nhất cho mọi hệ thống. Hãy xét chi phí mất công việc, chi phí hiệu ứng trùng, khả năng phục hồi và giá trị nghiệp vụ.

## 19. Đo lường và vận hành

Một hệ thống có retry và dedup cần theo dõi:

- Số message giao lần đầu và số lần redelivery.
- Số lần retry theo nguyên nhân và độ trễ.
- Số duplicate message bị loại bỏ.
- Số transaction rollback và commit.
- Số message trong DLQ và tuổi message cũ nhất.
- Số idempotency key đang ở trạng thái xử lý.
- Tỷ lệ request timeout nhưng kết quả nghiệp vụ chưa xác định.
- Độ trễ từ lúc nhận tới lúc ACK.

Không nên chỉ đo số ACK thành công. ACK có thể được gửi trước khi hiệu ứng nghiệp vụ được commit, tùy thứ tự triển khai. Metric cần phản ánh ranh giới thực sự mà hệ thống muốn bảo đảm.

Khi phát hiện duplicate, cần phân biệt:

- Redelivery bình thường sau crash hoặc timeout.
- Producer gửi cùng event nhiều lần.
- Client tạo key mới cho cùng một ý định.
- Broker hoặc connector replay khi khôi phục.
- Consumer dedup store bị xóa hoặc hết thời hạn lưu.

## 20. Những nhầm lẫn thường gặp

1. **Cho rằng at-most-once nghĩa là luôn thành công một lần:** nó cho phép 0 hoặc 1 lần.
2. **Cho rằng at-least-once không có duplicate:** retry sau khi ACK bị mất có thể giao lại message đã xử lý.
3. **Cho rằng exactly-once nghĩa là message chỉ đi qua mạng một lần:** message có thể được gửi hoặc xử lý lại nhưng hiệu ứng được deduplicate.
4. **Cho rằng ACK broker nghĩa nghiệp vụ đã commit:** điều này phụ thuộc thứ tự ACK và transaction của consumer.
5. **Cho rằng idempotency key chỉ cần duy nhất theo từng HTTP request:** retry cùng một ý định phải dùng lại key.
6. **Cho rằng deduplication trong RAM đủ bền:** restart hoặc failover có thể làm mất dấu đã xử lý.
7. **Cho rằng ghi dedup trước hoặc sau nghiệp vụ là đủ:** hai thao tác cần cùng transaction để tránh cửa sổ lỗi.
8. **Cho rằng outbox bảo đảm broker chỉ nhận event một lần:** relay có thể publish lại; consumer vẫn cần dedup.
9. **Cho rằng exactly-once của broker bao trùm database và API ngoài:** bảo đảm chỉ có trong transaction domain được hỗ trợ.
10. **Cho rằng exactly-once bảo đảm ordering:** thứ tự cần sequence/version hoặc cơ chế riêng.
11. **Cho rằng retry luôn cải thiện độ tin cậy:** retry không kiểm soát có thể khuếch đại quá tải và tạo hiệu ứng trùng.
12. **Cho rằng TCP ACK hoặc HTTP 200 là xác nhận commit nghiệp vụ:** phải xác định ACK/response đó được gửi ở bước nào.

## 21. Ghi nhớ

At-most-once giới hạn một công việc không được xử lý quá một lần nhưng có thể mất. At-least-once ưu tiên không mất công việc bằng cách retry, nên message hoặc handler có thể xuất hiện nhiều lần. Exactly-once có ý nghĩa khi xác định rõ tầng và ranh giới: delivery, processing hay business effect.

Trong hệ thống thực tế, cách phổ biến để tạo exactly-once effect là kết hợp at-least-once delivery với message ID ổn định, idempotency, deduplication bền vững và transaction bao trùm cả dấu đã xử lý lẫn thay đổi nghiệp vụ. Inbox và outbox giúp thu hẹp khoảng lỗi giữa database và broker, nhưng không tự biến mọi dịch vụ bên ngoài thành một transaction phân tán duy nhất.

Khi tích hợp API ngoài, cần idempotency key, tra cứu trạng thái hoặc quy trình đối soát/compensation. Ordering, retry, timeout, DLQ và durability cần được thiết kế riêng. **Một tuyên bố exactly-once chỉ có giá trị khi nêu rõ hiệu ứng nào được bảo đảm, trong ranh giới nào, trong thời hạn nào và dưới những giả định lỗi nào.**
