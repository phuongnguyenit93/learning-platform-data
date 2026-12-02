# Tính lũy đẳng khi gửi lại sau mất kết nối

> **Chương:** Kết nối và phục hồi  
> **Học phần:** RUNTIME_NETWORK_ENGINE_NETTY — xây dựng client/server mạng bất đồng bộ bằng Netty, vận dụng EventLoop, Channel, pipeline, codec, backpressure và TLS để phục hồi kết nối an toàn.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao mất kết nối hoặc timeout khiến client không biết một lệnh đã được server thực thi hay chưa.
2. Phân biệt **gửi lại bản tin**, **xử lý lũy đẳng**, **delivery at-least-once** và **hiệu ứng nghiệp vụ đúng một lần**.
3. Thiết kế khóa lũy đẳng, phản hồi nghiệp vụ và kho chống xử lý trùng dùng chung cho nhiều instance server.
4. Tích hợp cơ chế gửi lại vào vòng đời kết nối Netty mà không chặn EventLoop hoặc giữ ByteBuf sai cách.
5. Kiểm thử được các điểm lỗi quan trọng: ACK thất lạc, server crash trước/sau commit, retry đồng thời, payload không khớp và hết thời hạn lưu khóa.

## 1. Bài toán: kết nối mất không đồng nghĩa lệnh thất bại

Giả sử client gửi lệnh tạo đơn hàng tới server Netty. Server nhận lệnh, ghi đơn vào cơ sở dữ liệu và commit thành công. Ngay khi server chuẩn bị trả kết quả, kết nối TCP bị ngắt. Client chỉ thấy timeout.

Từ phía client có hai khả năng không phân biệt được chỉ bằng trạng thái socket:

- Lệnh **chưa tới server** hoặc giao dịch bị rollback: cần gửi lại để hoàn thành.
- Lệnh **đã commit** nhưng kết quả chưa tới client: gửi lại thiếu kiểm soát sẽ tạo thêm đơn hoặc trừ tiền lần nữa.

Netty có thể phát hiện đóng Channel, thất bại khi ghi hoặc timeout, nhưng không thể suy ra trạng thái commit từ các sự kiện mạng đó. Thành công của **ChannelFuture** sau thao tác ghi cũng không phải xác nhận nghiệp vụ đã hoàn tất. Tương tự, TCP ACK chỉ thuộc tầng vận chuyển, không phải cam kết giao dịch ứng dụng.

~~~mermaid
sequenceDiagram
    participant C as Client Netty
    participant S as Server Netty
    participant D as CSDL
    C->>S: CREATE_ORDER, key=K
    S->>D: Ghi đơn + key K trong một transaction
    D-->>S: COMMIT, orderId=O42
    S--xC: RESULT(K, O42) thất lạc
    Note over C: Timeout, reconnect
    C->>S: CREATE_ORDER, key=K (gửi lại)
    S->>D: Tra kết quả đã lưu của K
    D-->>S: O42
    S-->>C: RESULT(K, O42)
~~~

**Nguyên tắc:** Khi trạng thái kết quả chưa rõ, client được phép gửi lại **cùng một yêu cầu logic với cùng khóa lũy đẳng**. Server chịu trách nhiệm đảm bảo hiệu ứng nghiệp vụ không bị lặp và trả lại kết quả nhất quán.

## 2. Hiểu đúng tính lũy đẳng và phạm vi bảo đảm

Một phép xử lý lũy đẳng có tính chất áp dụng nhiều lần vẫn đưa hệ thống về cùng trạng thái như áp dụng một lần. Trong hệ thống phân tán, điều này thường được hiện thực hóa bằng cách nhận biết một **thao tác logic** đã được thực thi, rồi trả lại kết quả cũ cho những lần gửi trùng.

Ví dụ:

| Thao tác | Có lũy đẳng tự nhiên? | Ghi chú |
| --- | --- | --- |
| Đặt trạng thái đơn thành PAID | Có thể | Nếu cùng giá trị và không tái phát hiệu ứng phụ khi đặt lại |
| Tăng số dư thêm 100 | Không | Mỗi lần thực thi tăng thêm 100 |
| Tạo đơn mới với ID ngẫu nhiên | Không | Retry có thể tạo nhiều đơn |
| Tạo đơn với khóa K, kiểm tra kho chống trùng bền vững | Có, theo khóa K | Cùng thao tác logic chỉ tạo một đơn trong thời gian khóa còn hiệu lực |
| Gửi email sau khi tạo đơn | Không tự động | Cần outbox và kiểm soát trùng ở phía phát sự kiện/người nhận |

Phân biệt ba lớp bảo đảm:

- **At-most-once delivery/processing:** có thể mất lệnh, nhưng hạn chế lặp; không phù hợp khi bắt buộc hoàn thành yêu cầu.
- **At-least-once delivery:** client tiếp tục retry cho đến khi nhận được kết quả cuối cùng hoặc chuyển sang đối soát; bản tin có thể được nhận nhiều lần.
- **Idempotent effect:** dù server nhận cùng thao tác nhiều lần, tác động nghiệp vụ được kiểm soát như một lần và trả về kết quả đã ghi nhận.

Không nên tuyên bố **exactly-once end-to-end** chỉ vì dùng Netty, TCP hoặc một khóa request. Tính đúng một lần của **hiệu ứng** chỉ nằm trong ranh giới mà hệ thống có khả năng ghi nhận và chống trùng một cách nguyên tử. Với email, thanh toán qua nhà cung cấp ngoài, broker hoặc các hệ thống khác, cần bổ sung cơ chế lũy đẳng ở từng ranh giới.

## 3. Xác định danh tính của một thao tác logic

Một lệnh cần có định danh **ổn định xuyên suốt mọi lần retry**, kể cả sau reconnect:

~~~json
{
  "type": "COMMAND",
  "requestId": "req-9d28",
  "idempotencyKey": "order-client-4f2a",
  "operation": "CREATE_ORDER",
  "payload": {
    "cartId": "cart-782",
    "shippingAddressId": "addr-31"
  }
}
~~~

Phản hồi khi giao dịch đã commit:

~~~json
{
  "type": "RESULT",
  "requestId": "req-9d28",
  "idempotencyKey": "order-client-4f2a",
  "outcome": "COMMITTED",
  "result": {
    "orderId": "O42"
  }
}
~~~

Vai trò từng trường:

- **requestId** dùng ghép request/reply ở tầng giao thức; có thể giữ nguyên trong các retry để dễ theo dõi.
- **idempotencyKey** xác định thao tác nghiệp vụ duy nhất. Key phải được **tái sử dụng** cho retry của cùng thao tác; thao tác thực sự mới phải dùng key mới.
- **operation + payload** được chuẩn hóa và băm ở server. Cùng key nhưng nội dung khác là lỗi **IDEMPOTENCY_CONFLICT**, không được âm thầm thực hiện thao tác mới.
- **tenantId/userId** phải lấy từ danh tính đã xác thực trên kết nối hoặc token, không lấy làm nguồn tin cậy chỉ vì client tự gửi trong payload.

Có thể chọn một UUID/ULID đủ khó đoán cho mỗi thao tác. Không dùng địa chỉ IP, Channel.id(), số lần reconnect hay timestamp lúc retry làm khóa vì chúng thay đổi theo kết nối. Bộ đếm tuần tự chỉ phù hợp khi xác định rõ phạm vi, khả năng khôi phục sau restart và cách xử lý quay vòng.

Phạm vi unique thường là **(tenant_id, operation_type, idempotency_key)**. Cùng key dưới tenant khác nhau phải được cách ly. Server tự tính payload hash từ một biểu diễn canonical của các trường **có ý nghĩa nghiệp vụ**, gồm operation và phiên bản schema khi cần; tránh băm JSON thô nếu thứ tự trường và khoảng trắng có thể khác nhau. Không tin tuyệt đối hash do client cung cấp.

## 4. Hợp đồng kết quả và trạng thái không chắc chắn

Thiết kế giao thức cần phân biệt kết quả cuối cùng và tình huống chưa kết luận:

| Kết quả | Ý nghĩa | Client làm gì |
| --- | --- | --- |
| COMMITTED | Hiệu ứng đã commit; result có thể được trả lại từ kho chống trùng | Kết thúc thao tác, không retry |
| REJECTED | Từ chối dứt khoát trước khi có hiệu ứng (ví dụ dữ liệu không hợp lệ hoặc key xung đột) | Kết thúc thao tác; sửa yêu cầu bằng thao tác/key mới nếu cần |
| RETRYABLE | Chưa thể cung cấp kết luận cuối cùng, có thể lỗi tạm thời | Retry cùng key theo backoff hoặc truy vấn trạng thái |
| Timeout/mất Channel | Không xác định server đã commit hay chưa | Giữ cùng key; retry hoặc đối soát |
| UNKNOWN (ở client) | Hết ngân sách retry, chưa có câu trả lời đáng tin | Lưu dấu vết, tra cứu theo key, cần đối soát; không tự tạo thao tác mới |

Đừng đánh dấu hoàn tất khi **writeAndFlush** thành công. Chỉ một phản hồi nghiệp vụ cuối cùng, được đối chiếu đúng key và có ngữ nghĩa rõ ràng, mới cho phép xóa yêu cầu khỏi danh sách đang chờ.

Nếu một lỗi server phát sinh sau khi transaction đã commit nhưng trước khi gửi phản hồi, server có thể trả lỗi tạm thời hoặc mất kết nối. Client vẫn gửi lại key cũ; server cần đọc kết quả đã commit từ kho chống trùng.

## 5. Client Netty: giữ pending độc lập với Channel

Channel là một kết nối cụ thể và có thể bị thay thế khi reconnect. Danh sách thao tác đang chờ phải sống ở **phạm vi phiên client ứng dụng**, không bị mất cùng Channel cũ. Đối với yêu cầu cần phục hồi sau khi **tiến trình client** chết, danh sách này còn phải được ghi bền vững trước khi gửi lần đầu.

Ví dụ Java sau giả sử pipeline đã decode frame thành đối tượng **Command/Reply** bất biến, và các lớp codec, TLS, authentication, reconnect được cấu hình riêng:

~~~java
import io.netty.channel.Channel;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

enum Outcome { COMMITTED, REJECTED, RETRYABLE }

record Command(String key, String operation, String payloadJson) {}

record Reply(String key, Outcome outcome, String resultJson) {
    boolean isTerminal() {
        return outcome == Outcome.COMMITTED || outcome == Outcome.REJECTED;
    }
}

final class PendingCommands {
    private record Pending(Command command, CompletableFuture<Reply> future) {}

    // Dùng chung qua mọi Channel tạo ra bởi các lần reconnect.
    private final ConcurrentMap<String, Pending> pending = new ConcurrentHashMap<>();

    CompletableFuture<Reply> register(Command command) {
        Pending candidate = new Pending(command, new CompletableFuture<>());
        Pending previous = pending.putIfAbsent(command.key(), candidate);

        if (previous == null) {
            return candidate.future();
        }
        if (!previous.command().equals(command)) {
            throw new IllegalArgumentException("Cùng key nhưng command khác");
        }
        return previous.future();
    }

    void sendIfReady(Channel channel, Command command) {
        channel.eventLoop().execute(() -> {
            if (channel.isActive() && pending.containsKey(command.key())) {
                channel.writeAndFlush(command);
            }
        });
    }

    // Gọi khi kết nối mới đã sẵn sàng cho protocol ứng dụng.
    void resendOnReadyChannel(Channel channel) {
        channel.eventLoop().execute(() -> {
            if (!channel.isActive()) return;
            for (Pending p : pending.values()) {
                channel.write(p.command());
            }
            channel.flush();
        });
    }

    void onReply(Reply reply) {
        if (!reply.isTerminal()) return;

        Pending p = pending.get(reply.key());
        if (p != null && pending.remove(reply.key(), p)) {
            p.future().complete(reply);
        }
    }
}
~~~

Cách nối vào lifecycle:

1. Khi user phát sinh thao tác mới, tạo key **một lần**, gọi **register**, rồi **sendIfReady** nếu đã có Channel sẵn sàng.
2. Khi Channel bị đóng, **giữ pending**; bộ quản lý reconnect tạo Channel mới với backoff và jitter.
3. Chỉ gọi **resendOnReadyChannel** sau khi TCP kết nối, TLS handshake và xác thực tầng ứng dụng (nếu có) đều hoàn tất.
4. Handler nhận **Reply** gọi **onReply**; khóa chỉ bị xóa khỏi pending khi có kết quả cuối cùng. Các lần phản hồi trùng hoặc đến muộn được bỏ qua an toàn.

Ví dụ này giữ pending trong RAM và chưa triển khai timeout, giới hạn dung lượng, journal bền vững, retry budget hay chính sách xử lý kết quả dứt khoát. Trong sản phẩm thật, các cơ chế đó cần được thêm vào. **Command phải là dữ liệu bất biến**; codec cần tạo frame/ByteBuf mới cho mỗi lần gửi. Tuyệt đối không tái sử dụng ByteBuf đã được Netty release hoặc đã chuyển quyền sở hữu.

Có một race hợp lệ: một ACK hoàn tất đúng lúc tác vụ gửi lại được xếp hàng trên EventLoop. Một lệnh trùng vẫn có thể rời client. Kho chống trùng **phía server** là nơi bắt buộc đảm bảo an toàn, chứ không thể trông chờ registry phía client loại bỏ mọi bản sao.

## 6. Server: ghi nhận khóa và hiệu ứng trong cùng giao dịch

Kho chống trùng bền vững phải dùng chung cho tất cả instance xử lý cùng không gian key. Một **ConcurrentHashMap** trong một handler/instance chỉ lọc được trùng cục bộ; sau restart hoặc khi load balancer đưa retry sang node khác, bản ghi đó không còn.

Một bảng minh họa với PostgreSQL:

~~~sql
CREATE TABLE processed_commands (
    tenant_id      TEXT NOT NULL,
    operation      TEXT NOT NULL,
    idem_key       TEXT NOT NULL,
    request_hash   TEXT NOT NULL,
    state          TEXT NOT NULL,
    result_json    JSONB,
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, operation, idem_key)
);
~~~

Luồng thực thi phía repository (pseudocode, không phải script SQL chạy trực tiếp):

~~~text
BEGIN TRANSACTION
  INSERT processed_commands(tenant, operation, key, hash, state='PROCESSING')
  ON CONFLICT DO NOTHING

  IF insert thành công:
      thực hiện thay đổi nghiệp vụ (ví dụ INSERT orders)
      ghi event vào transactional outbox nếu cần
      UPDATE processed_commands
        SET state='COMMITTED', result_json=<kết quả cuối cùng>
      COMMIT
      RETURN COMMITTED và kết quả đã lưu

  ELSE (key đã tồn tại):
      SELECT request_hash, state, result_json theo tenant + operation + key
      IF hash khác:
          COMMIT / kết thúc đọc
          RETURN REJECTED: IDEMPOTENCY_CONFLICT
      IF state='COMMITTED':
          COMMIT / kết thúc đọc
          RETURN COMMITTED cùng result_json
      IF chưa có kết quả quyết định:
          COMMIT / kết thúc đọc
          RETURN RETRYABLE hoặc chờ theo chính sách
END
~~~

Các điểm bắt buộc:

- **Unique constraint** trên phạm vi key đảm bảo chỉ một transaction giành quyền xử lý. Hai request đồng thời từ hai Channel/instance không được cùng đi vào phần tạo đơn.
- Việc ghi nhận key, thực thi nghiệp vụ, ghi kết quả và (nếu có) ghi outbox phải **commit nguyên tử**. Nếu server crash giữa transaction, tất cả cùng rollback; retry mới được thực thi.
- Trong thiết kế trên, trạng thái PROCESSING chỉ tồn tại **bên trong transaction chưa commit** và không được coi là bằng chứng đã xử lý. Nếu chủ động commit PROCESSING từ trước, phải có lease, takeover, timeout và quy trình recovery riêng.
- Với PostgreSQL ở mức cô lập READ COMMITTED, một **INSERT ... ON CONFLICT DO NOTHING** có thể phải chờ transaction cùng key hoàn tất; sau đó mới phân biệt insert thành công hay trùng. Các loại DB/isolation khác cần thiết kế và kiểm chứng cơ chế tranh chấp tương đương.
- Chỉ gửi **COMMITTED** sau khi commit thành công; không ghi kết quả giả vào cache rồi mới thử ghi nghiệp vụ.
- Khi cùng key được gửi lại sau commit, trả **chính kết quả đã lưu**, gồm ID đơn hoặc trạng thái, không tự tạo kết quả mới.

Nếu có side effect ở hệ thống khác (gửi message tới broker, gọi dịch vụ thanh toán, gửi email), transaction DB **không** tự bao trùm hệ thống ngoài. Dùng transactional outbox để ghi ý định phát sự kiện cùng transaction, rồi publisher retry; phía consumer/đích nhận cũng cần event ID hoặc idempotency key để chống phát sinh hiệu ứng trùng. Với cổng thanh toán, truyền cùng khóa lũy đẳng theo đúng hợp đồng nhà cung cấp và có bước đối soát khi không chắc kết quả.

## 7. Tách I/O mạng và xử lý DB khỏi Netty EventLoop

Handler Netty chỉ nhận bản tin và điều phối tác vụ; truy vấn DB bằng JDBC/blocking client phải nằm trên executor phù hợp, có số luồng và hàng đợi hữu hạn. Không **Future.get()**, **Thread.sleep()** hoặc chạy transaction blocking trong **channelRead0**, vì làm nghẽn EventLoop và tăng độ trễ toàn bộ Channel do EventLoop phục vụ.

Ví dụ server handler với giao diện dịch vụ bất đồng bộ:

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import java.util.concurrent.CompletionStage;

interface CommandService {
    // Triển khai dispatch DB blocking sang executor khác,
    // lưu chống trùng và hiệu ứng nghiệp vụ trong transaction.
    CompletionStage<Reply> executeIdempotently(Command command);
}

final class CommandHandler extends SimpleChannelInboundHandler<Command> {
    private final CommandService service;

    CommandHandler(CommandService service) {
        this.service = service;
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, Command command) {
        service.executeIdempotently(command).whenComplete((reply, error) ->
            ctx.executor().execute(() -> {
                if (!ctx.channel().isActive()) return;

                if (error != null) {
                    // Không suy diễn transaction đã rollback: retry cùng key.
                    ctx.writeAndFlush(
                        new Reply(command.key(), Outcome.RETRYABLE, "TEMPORARY_ERROR")
                    );
                } else {
                    ctx.writeAndFlush(reply);
                }
            })
        );
    }
}
~~~

**CompletionStage** ở đây phải thực sự không chặn EventLoop; chỉ đổi kiểu trả về Future trong khi vẫn truy vấn DB trực tiếp sẽ không giải quyết vấn đề. Hạn chế công việc đang chờ, áp dụng backpressure, rate limit và phản hồi overload phù hợp khi executor/DB pool đầy. Khi kết nối cũ đã đóng, việc không gửi được kết quả không làm mất bản ghi commit: kết nối mới sẽ gửi lại cùng key và tra kho chống trùng.

**SimpleChannelInboundHandler** tự giải phóng inbound message kiểu reference-counted sau callback. Vì thế, trước khi giao việc cho executor khác, cần decode/copy dữ liệu cần dùng sang đối tượng bất biến, hoặc quản lý **retain/release** chính xác; không giữ ByteBuf từ callback rồi sử dụng sau khi nó bị release. Đối với response encode, mỗi lần retry phải tạo bộ đệm ghi mới. Giao thức TCP vẫn cần frame decoder/encoder như LengthFieldBasedFrameDecoder để phân biệt thông điệp trên luồng byte; TLS bảo vệ dữ liệu trên đường truyền nhưng không thay thế khóa chống trùng.

## 8. Chính sách gửi lại, giới hạn lưu key và đối soát

Một chính sách retry thực tế nên có:

- **Điều kiện:** mất kết nối, timeout chờ phản hồi, lỗi tạm thời hoặc kết quả không chắc chắn. Với lỗi validation dứt khoát, không retry cùng request vô hạn.
- **Backoff có jitter:** ví dụ chờ tăng dần 0,5 s, 1 s, 2 s, 4 s và chặn trên ở một mức cấu hình; tránh hàng nghìn client reconnect đồng thời gây retry storm.
- **Giới hạn tải:** số pending tối đa, thời hạn lệnh, dung lượng hàng đợi ghi, số lần retry đồng thời, khả năng ghi ra socket (**Channel.isWritable()**). Nếu chưa writable, hoãn gửi thay vì tích lũy bộ đệm vô hạn.
- **Dấu vết:** log key, loại operation, attempt, trạng thái đã xác nhận và correlation ID; không log toàn bộ token, thông tin nhạy cảm hay payload thanh toán.
- **Kết thúc retry:** khi vượt ngân sách, chuyển **UNKNOWN** sang hàng đợi đối soát hoặc API tra cứu theo key. Không tự chọn key mới vì có thể tạo giao dịch trùng sau đó.

Thời gian lưu bản ghi chống trùng (**retention/TTL**) phải **dài hơn toàn bộ cửa sổ retry và đối soát** của client, kể cả khả năng client offline lâu. Khi TTL kết thúc và bản ghi bị xóa, request cũ có thể bị coi là mới và tái thực thi. Với tiền, đặt hàng, cấp quyền hoặc thao tác có hậu quả lớn, cần thiết kế thời hạn và khóa nghiệp vụ dài hơn, có thể giữ dấu vết lâu dài. TTL không phải bảo đảm an toàn tuyệt đối khi client có thể gửi trễ ngoài dự kiến.

Ngoài idempotency key, có thể dùng **ràng buộc unique nghiệp vụ** (ví dụ một order duy nhất theo checkoutId) như lớp bảo vệ thứ hai. Khóa kỹ thuật và unique nghiệp vụ giải quyết hai dạng lỗi khác nhau; không nên tùy tiện bỏ một trong hai nếu rủi ro yêu cầu cả hai.

## 9. Ma trận tình huống lỗi

| Tình huống | Trạng thái giao dịch | Cách phục hồi an toàn |
| --- | --- | --- |
| Disconnect trước khi server nhận lệnh | Chưa thực hiện | Retry cùng key, server thực hiện lần đầu |
| Server crash khi DB transaction chưa commit | Rollback | Retry cùng key, thực hiện lại đầy đủ |
| Commit xong nhưng ACK thất lạc | Đã có hiệu ứng | Retry cùng key, server trả kết quả lưu sẵn |
| Hai bản gửi cùng key vào hai instance đồng thời | Đang tranh chấp | Unique constraint/transaction chỉ cho một instance xử lý; bản còn lại đọc kết quả |
| Cùng key nhưng payload đã thay đổi | Không hợp lệ theo hợp đồng | Trả IDEMPOTENCY_CONFLICT, không cập nhật theo payload mới |
| Reply trễ đến sau khi retry đã phát | Có thể nhận nhiều reply | Client ghép key và hoàn tất một lần, bỏ qua reply trùng |
| Client restart, pending chỉ nằm trong RAM | Mất khả năng chủ động đối soát | Lưu durable journal trước lần gửi đầu hoặc có API truy vấn thao tác |
| Retry sau khi xóa bản ghi chống trùng | Có thể tái thực thi | Mở rộng retention hoặc có unique key nghiệp vụ lâu dài |
| DB commit nhưng phát event ngoài hệ thống thất bại | DB đã commit, event chưa phát | Transactional outbox + consumer dedup + retry publisher |

## 10. Kiểm thử với Netty và thành phần giao dịch

Với **EmbeddedChannel**, có thể kiểm tra handler/codec và logic gửi lại mà không tạo socket thật. Ví dụ unit test theo ý tưởng (sử dụng lớp **PendingCommands** ở trên, import và assertion framework lược bỏ):

~~~java
PendingCommands registry = new PendingCommands();
Command request = new Command(
    "order-client-4f2a", "CREATE_ORDER", "{\"cartId\":\"cart-782\"}"
);
registry.register(request);

EmbeddedChannel channel = new EmbeddedChannel();
registry.resendOnReadyChannel(channel);
channel.runPendingTasks();
Command firstSend = channel.readOutbound();

// Giả lập không nhận được ACK và phải gửi lại trên connection sẵn sàng.
registry.resendOnReadyChannel(channel);
channel.runPendingTasks();
Command secondSend = channel.readOutbound();

assertEquals(firstSend.key(), secondSend.key());
assertEquals(firstSend, secondSend);
channel.finishAndReleaseAll();
~~~

Bài test này chứng minh client giữ nguyên key và payload, **chưa chứng minh** chống trùng hiệu ứng nghiệp vụ. Với kho chống trùng, cần thêm integration test trên cùng cơ chế transaction mà production sử dụng:

1. Gửi hai lệnh cùng key/payload vào hai kết nối đồng thời: kỳ vọng một dòng đơn hàng, một bản ghi chống trùng, hai kết quả cùng orderId.
2. Cho commit thành công rồi cố ý bỏ phản hồi: client retry; orderId giữ nguyên và bộ đếm tạo đơn không tăng.
3. Gây lỗi/crash trước commit: transaction rollback; gửi lại hoàn thành đúng một lần.
4. Gửi cùng key nhưng payload khác: trả IDEMPOTENCY_CONFLICT và không thay đổi nghiệp vụ.
5. Retry qua một server instance khác: vẫn đọc được kết quả nhờ kho lưu trữ dùng chung.
6. Đóng Channel khi DB task còn chạy: không rò ByteBuf, không block EventLoop, không mất bản ghi commit.
7. Mô phỏng quá hạn TTL và thử truy vấn/retry: kiểm chứng chính sách giữ khóa và đối soát.

Nên đo **duplicate-hit rate**, **idempotency-conflict rate**, **pending/UNKNOWN requests**, **retry attempts**, độ trễ commit và thời gian chờ khóa DB. Các số đo này giúp phát hiện retry storm, thao tác bị treo hoặc client dùng sai key.

## 11. Bài tập thiết kế

**Đề bài:** Một ứng dụng đặt vé dùng Netty, mỗi thao tác thanh toán có thể làm giảm số ghế trống. Client thường xuyên mất mạng ngay sau khi nhấn nút mua. Hãy thiết kế luồng cho **CONFIRM_BOOKING**, bảo đảm retry không chiếm thêm ghế hoặc thu tiền lần hai.

Yêu cầu của phương án:

- Định nghĩa request/response có key ổn định, payload hash và kết quả cuối cùng.
- Chỉ ra bảng lưu key, unique constraint, transaction ghi booking cùng kết quả; quy định cách xử lý hai retry đồng thời.
- Nêu rõ việc nào chạy trên EventLoop, việc nào phải chuyển sang executor/DB.
- Trình bày cách xử lý mất ACK sau commit, restart client, TTL hết hạn và gọi cổng thanh toán ngoài.
- Viết ít nhất ba ca kiểm thử chứng minh tính an toàn ở các điểm lỗi khác nhau.

**Tiêu chí đạt:** Với mọi lần gửi cùng một thao tác logic còn trong phạm vi bảo đảm, cơ sở dữ liệu chỉ ghi nhận một booking và retry trả cùng kết quả. Khi chưa xác định giao dịch đã commit hay chưa, hệ thống giữ key và có cách đối soát; không tạo thao tác mới chỉ để né timeout.

## Ghi nhớ khi triển khai

Tính lũy đẳng không phải một tính năng tự có của **Netty Channel** hay **TCP reconnect**. Client giữ nguyên định danh thao tác và gửi lại có kiểm soát; server lưu định danh cùng hiệu ứng nghiệp vụ bằng giao dịch nguyên tử; phản hồi chỉ xác nhận thành công sau commit. Khi chuỗi xử lý đi qua broker, cổng thanh toán hoặc dịch vụ ngoài, phải mở rộng thiết kế chống trùng tới các ranh giới đó.
