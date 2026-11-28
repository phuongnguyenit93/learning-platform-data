# Publisher deduplication của stream và phạm vi bảo đảm

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích vì sao một bản tin đã được RabbitMQ Stream lưu vẫn có thể bị ứng dụng gửi lại khi mất publisher confirm.
- Mô tả chính xác cách broker dùng **producer name** và **publishing ID** để lọc bản tin gửi trùng.
- Thiết kế cơ chế khôi phục publisher có thứ tự, dùng định danh ổn định và nguồn dữ liệu có thể phát lại.
- Phân biệt bảo đảm chống trùng ở phía stream với **at-least-once**, **exactly-once**, idempotency tại consumer và giao dịch xuyên hệ thống.
- Nhận biết những cấu hình hoặc cách dùng khiến deduplication không còn bảo đảm kết quả mong muốn.

## 1. Vì sao stream cần publisher deduplication?

Trong hệ thống nhắn tin bất đồng bộ với RabbitMQ, producer có thể gửi sự kiện như `OrderCreated` đến stream `orders` và đợi **publisher confirm**. Confirm cho biết broker đã chấp nhận/lưu bản tin, nhưng đường truyền có thể hỏng sau khi broker ghi dữ liệu và trước khi ứng dụng nhận confirm.

Ví dụ:

1. Producer gửi sự kiện `OrderCreated(orderId=123)`.
2. RabbitMQ Stream lưu sự kiện thành công.
3. Kết nối đứt, confirm không đến được producer.
4. Producer không biết bước 2 đã thành công nên gửi lại sự kiện.
5. Nếu không có deduplication, stream có thể lưu cả hai bản sao.

Đây là tình huống **kết quả gửi không chắc chắn**, không đơn thuần là lỗi mạng. Bỏ retry có nguy cơ mất bản tin; retry mà không nhận diện lần gửi cũ có nguy cơ tạo bản trùng. Publisher deduplication của RabbitMQ Stream giải quyết trường hợp lặp lại **cùng một lần phát hành logic**, khi ứng dụng giữ ổn định định danh và thứ tự.

```mermaid
sequenceDiagram
    autonumber
    participant P as Producer
    participant S as RabbitMQ Stream
    P->>S: Publish (producer=orders-writer, id=42)
    S->>S: Lưu bản tin; highest ID = 42
    Note over P,S: Kết nối mất trước khi confirm tới P
    P->>S: Kết nối lại; gửi lại id=42
    S->>S: 42 <= highest ID: lọc bản gửi lại
    S-->>P: Publisher confirm (thành công)
```

**Điểm cần hiểu:** confirm sau lần gửi lại **không có nghĩa** broker vừa thêm một bản tin mới. Broker vẫn gửi confirm cho bản bị lọc để producer có thể kết thúc retry.

## 2. Hai định danh tạo nên cơ chế chống trùng

RabbitMQ Stream dùng cặp **(stream, producer name)** để duy trì trạng thái, và so sánh **publishing ID** của bản tin được gửi bởi producer đó.

| Thành phần | Vai trò | Quy tắc quan trọng |
| --- | --- | --- |
| `stream` | Phạm vi của trạng thái deduplication | Hai stream khác nhau không chia sẻ cùng một giới hạn ID. |
| `producer name` | Định danh logic của nguồn phát trong một stream | Phải ổn định sau restart và chỉ có **một producer đang hoạt động** với tên đó trên stream tại một thời điểm. |
| `publishing ID` | Số thứ tự của lần phát hành logic | Phải **tăng nghiêm ngặt theo thứ tự gửi**; có thể có khoảng trống, không bắt buộc bắt đầu từ 0. |
| `highest publishing ID` | ID lớn nhất broker đã ghi nhận cho cặp (stream, producer name) | Broker so với mốc này, không lưu danh sách tất cả ID từng xuất hiện. |

Theo cách hoạt động được tài liệu RabbitMQ mô tả:

```text
Khi nhận publish(stream, producerName, publishingId):
  limit = highestId(stream, producerName)

  nếu publishingId <= limit:
      không append bản tin
      vẫn gửi publisher confirm
  ngược lại:
      append bản tin vào stream
      cập nhật highestId = publishingId
      gửi publisher confirm
```

Đây là mô hình khái niệm; chi tiết persist, truyền nhận và xử lý lỗi do RabbitMQ thực hiện. Việc chỉ ghi nhận ID lớn nhất giải thích cả khả năng chống trùng lẫn giới hạn quan trọng nhất của tính năng.

### Ví dụ về giới hạn ID

Giả sử broker đã ghi nhận `highest ID = 10` cho producer `orders-writer` trên stream `orders`:

| Lần gửi | Publishing ID | Broker xử lý | Mốc sau khi xử lý |
| --- | ---: | --- | ---: |
| Gửi bản tin tiếp theo | 11 | Lưu và confirm | 11 |
| Retry bản tin 11 | 11 | Lọc, vẫn confirm | 11 |
| Gửi ID 14 (bỏ qua 12, 13) | 14 | Lưu và confirm | 14 |
| Gửi **lần đầu** ID 12 | 12 | **Lọc dù nội dung chưa từng được lưu** | 14 |
| Gửi ID 15 | 15 | Lưu và confirm | 15 |

Khoảng trống `11 → 14` **hợp lệ về mặt quy tắc ID tăng**, nhưng RabbitMQ **không kiểm tra** xem 12 và 13 từng được lưu hay chưa. Nếu ứng dụng gửi 14 trước rồi mới gửi 12 thì dữ liệu 12 có thể mất vĩnh viễn khỏi stream trong khi producer vẫn nhận confirm. Vì thế **thứ tự phát hành thực tế phải phù hợp với thứ tự publishing ID**.

Tương tự, nếu gửi lại ID 11 với payload hoàn toàn khác, broker vẫn lọc theo ID; deduplication **không so sánh nội dung**, không so sánh mã đơn hàng và không sử dụng `messageId` của AMQP như khóa chống trùng.

## 3. Bật và sử dụng deduplication bằng RabbitMQ Stream Java Client

Trong RabbitMQ Stream Java Client, đặt `name(...)` khi tạo producer sẽ bật deduplication cho producer đó. Thư viện có thể tự cấp ID tăng dần; khi cần phục hồi từ một nguồn dữ liệu bền vững, ứng dụng có thể đặt ID tường minh bằng `publishingId(...)`.

Ví dụ dưới đây dùng danh sách sự kiện cố định để minh họa khả năng khởi động lại. Ứng dụng thực tế sẽ đọc sự kiện từ bảng outbox, tệp hoặc một nguồn có thể phát lại theo thứ tự. Giả sử biến `environment` là một `com.rabbitmq.stream.Environment` đã kết nối và stream `orders-stream` đã được tạo:

```java
import com.rabbitmq.stream.Environment;
import com.rabbitmq.stream.Message;
import com.rabbitmq.stream.Producer;

import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

public final class DeduplicatingPublisher {
    public static void publish(Environment environment) throws Exception {
        // Cùng dữ liệu, cùng thứ tự khi ứng dụng khởi động lại.
        List<String> events = List.of(
            "OrderCreated:101",
            "OrderCreated:102",
            "OrderCreated:103"
        );

        try (Producer producer = environment.producerBuilder()
                .stream("orders-stream")
                .name("orders-writer-v1")
                .subEntrySize(1)
                .confirmTimeout(Duration.ZERO)
                .build()) {

            // Mẫu này chủ động sử dụng ID từ 1 để tránh mơ hồ ở ID 0.
            long nextId = Math.max(1L, producer.getLastPublishingId() + 1L);

            for (long id = nextId; id <= events.size(); id++) {
                Message message = producer.messageBuilder()
                    .publishingId(id)
                    .addData(events.get((int) id - 1)
                        .getBytes(StandardCharsets.UTF_8))
                    .build();

                CompletableFuture<Boolean> confirmation =
                    new CompletableFuture<>();
                producer.send(message, status ->
                    confirmation.complete(status.isConfirmed()));

                // Chờ kết quả trước khi chuyển sang ID kế tiếp.
                if (!confirmation.get(30, TimeUnit.SECONDS)) {
                    throw new IllegalStateException(
                        "Publish failed at ID " + id);
                }
            }
        }
    }
}
```

Ý nghĩa của các phần quan trọng:

- `name("orders-writer-v1")` giữ định danh logic qua restart; không tạo tên ngẫu nhiên mỗi lần chạy.
- `publishingId(id)` gắn lần gửi với vị trí sự kiện trong nguồn có thể phát lại. **Không trộn** ID do client cấp tự động với ID tự chỉ định cho cùng producer.
- `getLastPublishingId()` hỏi mốc đã ghi nhận cho named producer, giúp quyết định vị trí tiếp tục. Với cách đánh số từ **1**, mốc `0` là trường hợp an toàn để bắt đầu từ ID 1.
- `subEntrySize(1)` tránh chế độ sub-entry batching, vì chế độ này không bảo đảm deduplication theo từng bản tin như ví dụ.
- `confirmTimeout(Duration.ZERO)` tắt cơ chế báo timeout confirm nền của thư viện, phù hợp với ý tưởng kiên trì retry. Giới hạn 30 giây ở `confirmation.get(...)` trong ví dụ chỉ để chương trình minh họa không chờ vô hạn; **timeout không chứng minh bản tin chưa được lưu**.
- Chờ confirm từng bản tin giúp bài thực hành giữ thứ tự đơn giản. Hệ thống cần thông lượng cao có thể gửi tuần tự nhiều bản tin chưa confirm, nhưng phải quản lý lỗi và retry sao cho ID thấp không bị vượt qua và bỏ sót.

> **Lưu ý về ví dụ:** Code minh họa dừng khi nhận negative confirm hoặc timeout. Hệ thống production cần cơ chế khởi động lại/đọc lại nguồn bền vững và tiếp tục gửi bằng **đúng ID cũ** cho sự kiện chưa xác nhận; không được coi lỗi timeout là lý do cấp ID mới cho cùng sự kiện. Cũng không được xóa dữ liệu nguồn trước khi biết trạng thái phát hành đã an toàn.

### Trường hợp để client tự cấp ID

Nếu chỉ cần chống trùng các lần retry trong vòng đời/recovery của một producer, có thể đặt tên producer và không tự gọi `publishingId(...)`. Tuy nhiên, khi cả tiến trình bị khởi động lại, ứng dụng vẫn phải bảo đảm **tái tạo được đúng các bản tin và thứ tự** nếu muốn tiếp tục một luồng dữ liệu không mất bản tin. Trường hợp có outbox hoặc tệp sự kiện, gắn ID với vị trí bền vững là cách dễ kiểm soát và kiểm thử hơn.

## 4. Khôi phục sau lỗi: chọn vị trí tiếp tục

Giả sử ứng dụng lưu các sự kiện trong outbox có `sequence` tăng dần và chỉ có một writer cho stream:

1. Tạo producer với **tên y hệt** lần chạy trước.
2. Hỏi `producer.getLastPublishingId()` để nhận ID lớn nhất broker đã ghi.
3. Tìm sự kiện tiếp theo trong nguồn bền vững, theo `sequence > lastPublishingId`; đọc theo thứ tự tăng.
4. Gửi `publishingId = sequence` và xử lý confirm. Nếu kết quả không chắc chắn, thử lại cùng bản tin/cùng ID hoặc khởi động lại và tra mốc broker.
5. Không bỏ qua sự kiện có thứ tự thấp đang lỗi rồi tiếp tục sự kiện cao hơn.

Nếu ứng dụng phát ID 42, broker lưu nhưng confirm thất lạc, sau restart `lastPublishingId` trả 42; ứng dụng có thể bắt đầu ở 43. Nếu cần phát lại 42 để giải quyết một trạng thái chưa rõ, broker sẽ lọc 42 và confirm. Nếu broker chưa lưu 42, mốc sẽ vẫn là 41 và ứng dụng phải phát lại 42 từ nguồn bền vững.

**Điều kiện nền tảng:** `sequence` phải tương ứng với **duy nhất một sự kiện logic**, nguồn phải còn khả năng đọc lại sự kiện chưa xác nhận, và nguồn không được đổi thứ tự hoặc thay nội dung cho một ID đã sử dụng. Nếu dùng khóa chính tăng của database làm ID nhưng truy vấn chỉ chọn bản ghi “đã sẵn sàng” và khiến ID lớn gửi trước bản ghi ID nhỏ còn pending, cơ chế có thể lọc mất bản ghi nhỏ. Phải thiết kế thứ tự xuất bản chặt chẽ, kể cả khi có nhiều luồng giao dịch tạo outbox.

## 5. Phạm vi bảo đảm: chống trùng ở đâu, và không giải quyết điều gì?

| Khía cạnh | Điều RabbitMQ Stream deduplication giúp thực hiện | Giới hạn cần tự xử lý |
| --- | --- | --- |
| Retry do mất confirm | Với cùng producer name và publishing ID, bản đã ghi sẽ không bị append thêm lần nữa. | Retry phải giữ nguyên ID và payload logic; confirm bị thất lạc vẫn là trạng thái không chắc chắn. |
| Thứ tự gửi | ID tăng đúng thứ tự cho phép broker nhận diện lần gửi cũ. | Broker không kiểm tra tất cả ID thiếu; gửi ID cao trước có thể làm mất ID thấp. |
| Phạm vi áp dụng | Mốc được theo dõi theo **producer name trên từng stream**. | Producer khác tên hoặc stream khác có mốc riêng; hai producer cùng tên chạy đồng thời là cách dùng sai. |
| Độ bền khi khôi phục | Producer có thể tra mốc broker và tiếp tục từ nguồn phát lại được. | Nguồn gửi phải bền vững; cấu hình an toàn dữ liệu và tình trạng sẵn sàng của stream vẫn quan trọng. |
| Consumer | Stream tránh thêm bản sao trong tình huống retry publisher đúng quy tắc. | Consumer có thể đọc lại cùng offset sau restart; side effect DB/HTTP vẫn có thể lặp. |
| Hệ thống liên quan | Có thể là một thành phần của pipeline xử lý effectively-once. | **Không tự tạo giao dịch exactly-once xuyên RabbitMQ, database và dịch vụ ngoài.** |

Deduplication ở đây là **publisher-side stream deduplication**, không phải tính năng lọc mọi message giống nhau trên toàn RabbitMQ. Nó cũng không phải cơ chế của quorum queue hay dead-letter exchange, và không thay thế consumer acknowledgement, publisher confirms hoặc chiến lược xử lý lỗi.

### At-least-once, chống trùng và effectively-once

- **At-least-once**: ứng dụng tiếp tục gửi lại bản tin chưa được xác nhận để tránh bỏ mất. Đổi lại có thể có nhiều lần thử gửi.
- **Deduplication ở stream**: broker lọc lần thử lại đã ghi nhận bằng producer name + publishing ID; trong phạm vi điều kiện của cơ chế, một sự kiện logic chỉ được append một lần.
- **Effectively-once ở một pipeline read-process-write**: nếu mỗi bước xử lý từ source stream phát **một** kết quả ra target stream, dùng offset nguồn làm publishing ID, gửi theo thứ tự và chỉ có một publisher mang tên cố định, có thể đồng bộ trạng thái tiến độ với kết quả đã ghi trên target stream. Sau crash, mã xử lý có thể chạy lại, nhưng kết quả trên target stream không bị trùng trong mô hình này.
- **Exactly-once trên toàn hệ thống**: đòi hỏi phân tích thêm các side effect khác. Nếu hàm xử lý vừa ghi target stream vừa gọi API trừ tiền, RabbitMQ không thể tự bảo đảm API đó chỉ chạy một lần. Hãy dùng idempotency key, ràng buộc unique, transaction/outbox/inbox hoặc cơ chế nghiệp vụ phù hợp.

Đặc biệt, **publishing ID không phải offset của bản tin mới trên target stream**. ID phục vụ deduplication của producer và không tự động là một phần payload consumer đọc được. Nếu consumer cần biết ID nghiệp vụ, hãy chủ động ghi vào `messageId` hoặc application properties của message.

## 6. Các tình huống phá vỡ kỳ vọng

**Hai instance dùng chung một producer name.** Instance A gửi ID 100, trong khi instance B đang chuẩn bị gửi ID 98. Khi 100 được ghi trước, 98 sẽ bị lọc. Tên producer phải là một danh tính có **một owner đang hoạt động**; khi failover cần bảo đảm instance cũ ngừng phát trước khi instance mới tiếp quản.

**Nhiều thread phát không giữ thứ tự.** Dù ID được tạo tuần tự, việc message 8 đến broker trước message 7 vẫn khiến 7 bị lọc. Với stream Java client và publisher deduplication, tài liệu khuyến nghị chỉ một thread thực hiện phát hành cho một named producer.

**Đổi producer name sau restart.** `orders-writer-v2` không dùng lại mốc của `orders-writer-v1`. Nếu phát lại các sự kiện cũ với tên mới, broker có thể append thêm bản sao.

**Dùng lại ID cho sự kiện khác.** Nếu ID 20 trước đó biểu diễn `OrderCreated:101`, sau restart ID 20 không thể được tái dùng để biểu diễn `OrderCreated:999`. Broker chỉ nhìn ID, nên sự kiện mới có thể bị lọc.

**Bật sub-entry batching và giả định chống trùng từng message.** Stream Java Client lưu ý deduplication **không được bảo đảm** khi `subEntrySize > 1`. Cần phân biệt sub-entry batching với batching nhiều message trong một publishing frame: việc batching frame thông thường vẫn có thể dùng với `subEntrySize(1)`.

**Thay đổi đời sống stream.** Trạng thái publisher gắn với stream cụ thể. Không được giả định xóa và tạo lại stream sẽ giữ nguyên lịch sử deduplication; cần một phương án khôi phục dữ liệu và định danh phù hợp khi tái tạo stream.

**Nhầm publisher confirm với hoàn thành nghiệp vụ.** Confirm chỉ thuộc giai đoạn publish vào RabbitMQ. Nó không chứng minh consumer đã chạy xong hoặc dữ liệu đã được ghi sang hệ thống đích.

### Nếu đích là super stream

Super stream gồm nhiều partition là các stream riêng. Trạng thái deduplication về bản chất vẫn được quản lý theo từng partition/stream và producer name. Java Stream Client cung cấp hỗ trợ named producer cho super stream, nhưng thuật toán khôi phục và vị trí tiếp tục cần xét **cách phân phối ID qua các partition**; đừng suy rằng `getLastPublishingId()` trên super stream tương đương mốc của một stream đơn. Thiết kế và kiểm thử theo tài liệu chính xác của phiên bản client đang dùng.

## 7. Bài thực hành kiểm chứng

**Chuẩn bị:** RabbitMQ đã bật stream protocol/plugin, một stream thử nghiệm `orders-stream`, và ứng dụng Java Stream Client. Dùng một producer tên `lab-orders` với ID tự chỉ định; quan sát dữ liệu từ consumer bắt đầu ở offset đầu stream.

1. **Ca bình thường:** gửi lần lượt ID 1, 2, 3 với nội dung khác nhau. Xác nhận consumer đọc được ba bản tin.
2. **Ca gửi lại:** gửi lại ID 2 với nội dung mới `second-attempt`. Kiểm tra producer nhận confirm nhưng consumer **không** thấy bản tin được append thêm.
3. **Ca mất confirm giả lập:** sau khi gửi ID 4, giả lập ứng dụng không ghi nhận confirm; tạo producer lại với cùng tên, gửi lại ID 4. Kỳ vọng broker lọc bản lặp. Đây là mô phỏng trạng thái “không chắc chắn”; không được dựa vào việc tắt kết nối ở một thời điểm bất kỳ để khẳng định message đã được ghi.
4. **Ca sai thứ tự (chỉ dùng trong lab):** gửi ID 10, sau đó gửi lần đầu ID 9. Kỳ vọng ID 9 bị lọc dù trước đó chưa hề có bản tin mang ID 9.
5. **Ca đổi tên:** phát lại ID đã sử dụng bằng producer tên khác. Quan sát ID đó có thể trở thành message mới trong cùng stream vì mốc producer name độc lập.
6. **Ca restart:** tạo producer với tên cố định, gọi `getLastPublishingId()`, đối chiếu với ID lớn nhất đã ghi và tiếp tục từ nguồn phát lại được.

Ghi lại **số message thật sự xuất hiện trong stream**, ID đã thử gửi và kết quả confirm; chỉ nhìn callback confirm sẽ không phân biệt được lần lưu mới với lần broker lọc duplicate. Dùng stream lab riêng để không làm sai lệch dữ liệu nghiệp vụ.

## 8. Checklist triển khai

- [ ] Mỗi cặp (stream, producer name) có đúng một producer đang phát tại một thời điểm.
- [ ] Producer name ổn định qua restart và không tái sử dụng cho chuỗi sự kiện logic khác.
- [ ] Publishing ID tăng nghiêm ngặt **theo thứ tự broker nhận**, và mỗi ID gắn với một sự kiện logic cố định.
- [ ] Nguồn sự kiện có thể đọc lại sau crash; mọi lần retry dùng lại ID cũ.
- [ ] Không tiếp tục qua bản tin lỗi rồi gửi ID cao hơn, trừ khi đó là khoảng trống có chủ đích và không còn bản tin ID thấp cần xuất bản.
- [ ] Xử lý publisher confirm, negative confirm, mất kết nối và timeout theo trạng thái chưa chắc chắn; bảo vệ outbox cho đến khi an toàn.
- [ ] Nếu yêu cầu deduplication từng message, giữ `subEntrySize(1)` và kiểm thử các tối ưu hóa batching.
- [ ] Consumer và mọi thao tác ngoài stream vẫn có cơ chế idempotency riêng.
- [ ] Có kiểm thử restart, chuyển owner, gửi lại cùng ID và gửi sai thứ tự trước khi đưa vào vận hành.

## Câu hỏi tự kiểm tra

1. Tại sao broker vẫn trả confirm khi nhận lại publishing ID đã tồn tại?
2. Vì sao chuỗi ID `1, 2, 5` được chấp nhận, nhưng gửi `3` sau `5` có thể làm mất dữ liệu?
3. Điều gì xảy ra nếu sau restart ứng dụng đổi producer name nhưng phát lại toàn bộ outbox?
4. Một consumer vừa ghi database vừa gọi API ngoài; publisher deduplication có bảo đảm API chỉ gọi một lần không? Vì sao?
5. Vì sao cần đồng thời **nguồn dữ liệu có thể phát lại**, **publisher confirms**, **định danh ổn định** và **trật tự gửi**?

## Tài liệu tham khảo

- [RabbitMQ — Streams and Super Streams: Deduplication of Published Messages](https://www.rabbitmq.com/docs/streams#deduplication-of-published-messages)
- [RabbitMQ Stream Java Client — Message Deduplication](https://rabbitmq.github.io/rabbitmq-stream-java-client/stable/htmlsingle/#message-deduplication)
- [RabbitMQ — Effectively-Once Stream Processing](https://www.rabbitmq.com/docs/stream-effectively-once-processing)
- [RabbitMQ Blog — Message Deduplication with RabbitMQ Streams](https://www.rabbitmq.com/blog/2021/07/28/rabbitmq-streams-message-deduplication)
