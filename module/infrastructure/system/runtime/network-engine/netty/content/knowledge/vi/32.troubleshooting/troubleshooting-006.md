# Thông điệp mất, lặp hoặc sai thứ tự do logic ứng dụng

Trong một ứng dụng client/server dùng Netty, thông điệp có thể bị mất, được xử lý nhiều lần hoặc xuất hiện sai thứ tự dù kết nối vẫn hoạt động. Những biểu hiện này thường xuất hiện khi ứng dụng đưa công việc ra executor khác, gửi lại yêu cầu sau timeout, quản lý trạng thái dùng chung giữa nhiều `Channel`, hoặc xử lý không đúng ranh giới khung dữ liệu.

Bài học thuộc chương **Chẩn đoán sự cố** của module `RUNTIME_NETWORK_ENGINE_NETTY`. Module hướng dẫn xây dựng client/server mạng bất đồng bộ với Netty, hiểu `EventLoop`, `Channel`, pipeline handler, codec và các transport TCP/UDP; đồng thời rèn kỹ năng quản lý `ByteBuf`, reference counting, backpressure, TLS, kiểm thử `EmbeddedChannel` và tránh chặn event loop. Khi điều tra lỗi thông điệp, cần theo dõi toàn bộ đường đi từ lúc gửi, giải mã, đưa vào xử lý, ghi kết quả cho đến khi phía nhận xác nhận đã xử lý.

## 1. Phân biệt lỗi truyền tải và lỗi xử lý

Trước khi sửa code, hãy xác định chính xác “mất”, “lặp” hoặc “sai thứ tự” xảy ra ở giai đoạn nào.

| Biểu hiện | Dấu hiệu cần xác minh | Ví dụ |
|---|---|---|
| Mất thông điệp | Một mã yêu cầu xuất hiện ở điểm gửi nhưng không xuất hiện ở một điểm xử lý hoặc xác nhận tiếp theo | Client gửi yêu cầu `request-42`, nhưng không nhận được phản hồi hay ACK ở tầng ứng dụng |
| Lặp thông điệp | Cùng một yêu cầu logic được xử lý hoặc tạo tác động nghiệp vụ nhiều lần | Client timeout rồi gửi lại `request-42`; server ghi nhận hai lần trừ tiền |
| Sai thứ tự | Các thông điệp thuộc cùng một luồng logic được xử lý, commit hoặc trả lời khác thứ tự quy ước | Yêu cầu có sequence 12 được commit trước sequence 11 |

Đừng dùng một log duy nhất để kết luận. Một yêu cầu có thể đã được giải mã nhưng chưa được đưa vào executor; đã được xử lý nhưng phản hồi chưa được ghi; hoặc đã được commit ở server nhưng ACK bị mất trên đường về. Vì vậy, hãy phân biệt các mốc **nhận byte**, **giải mã thành message**, **bắt đầu xử lý**, **hoàn tất nghiệp vụ**, **ghi phản hồi** và **xác nhận ở phía client**.

### TCP không đồng nghĩa với xử lý đúng một lần

TCP cung cấp một luồng byte tin cậy và có thứ tự trong phạm vi một kết nối. TCP không giữ ranh giới message của ứng dụng. Một lần ghi ở client có thể được đọc thành nhiều phần ở server; nhiều lần ghi cũng có thể được đọc chung trong một lần đọc. Decoder phải ghép đủ frame trước khi chuyển message cho handler.

TCP cũng không bảo đảm server đã xử lý nghiệp vụ chỉ vì client ghi dữ liệu thành công. Nếu server commit xong nhưng kết nối đứt trước khi client nhận ACK, client không thể biết chắc yêu cầu đã được thực hiện hay chưa. Client retry có thể khiến server nhận cùng một yêu cầu logic lần nữa. TCP xử lý việc truyền lại segment ở tầng transport; nó không loại bỏ lần gửi lại do chính ứng dụng tạo ra.

Các kết nối TCP khác nhau không có một thứ tự chung. Nếu client gửi hai yêu cầu qua hai `Channel`, thứ tự server quan sát hoặc hoàn tất chúng không được bảo đảm chỉ dựa trên thứ tự client gọi `writeAndFlush`. Với UDP, ứng dụng còn phải tự xử lý khả năng datagram bị mất, lặp hoặc đến sai thứ tự.

## 2. Những nguyên nhân thường gặp trong ứng dụng Netty

### 2.1. Đưa công việc bất đồng bộ ra executor

Thông thường, các sự kiện của một `Channel` được xử lý tuần tự trên `EventLoop` của nó. Điều này giúp handler không phải tự đồng bộ mọi thao tác trạng thái gắn với channel. Tuy nhiên, nếu handler gửi từng yêu cầu sang một thread pool, các tác vụ có thể hoàn tất theo thứ tự khác với thứ tự nhận:

1. `EventLoop` nhận yêu cầu sequence 11 rồi sequence 12.
2. Handler gửi cả hai tác vụ đến worker pool.
3. Tác vụ 12 xử lý nhanh hơn và hoàn tất trước tác vụ 11.
4. Callback của tác vụ 12 ghi phản hồi trước.

Như vậy, thứ tự nhận trên `EventLoop` vẫn đúng nhưng thứ tự hoàn tất hoặc phản hồi đã thay đổi. Nếu nghiệp vụ yêu cầu cập nhật trạng thái theo thứ tự, việc chỉ sắp xếp phản hồi sau cùng cũng chưa đủ: phần xử lý và commit phải được tuần tự hóa theo khóa nghiệp vụ tương ứng.

### 2.2. Chia sẻ trạng thái giữa nhiều Channel

Một handler được đánh dấu `@Sharable` có thể được dùng trong nhiều pipeline. Nếu handler lưu sequence, bộ đệm, trạng thái đăng nhập hoặc hàng đợi riêng của kết nối trong các field mutable dùng chung, các channel có thể ghi đè trạng thái của nhau. Callback từ những channel khác nhau cũng có thể chạy đồng thời.

Hãy phân biệt dữ liệu dùng chung có chủ đích với dữ liệu thuộc riêng một kết nối. Trạng thái theo channel nên được lưu trong đối tượng quản lý vòng đời của channel, chẳng hạn `Channel.attr(...)`, hoặc trong handler instance riêng cho từng channel. Nếu chia sẻ handler, mọi field dùng chung phải có thiết kế đồng thời phù hợp; `@Sharable` không tự làm cho handler thread-safe.

### 2.3. Retry, timeout và reconnect

Timeout chỉ cho biết client chưa nhận được kết quả trong khoảng thời gian chờ. Nó không chứng minh server chưa thực hiện yêu cầu. Nếu client tạo một mã yêu cầu mới mỗi lần retry, server khó nhận ra các lần gửi đó là cùng một thao tác. Nếu kết nối bị đóng rồi yêu cầu đang chờ được phát lại trên kết nối mới, tác động nghiệp vụ vẫn có thể bị lặp.

Một lỗi phổ biến khác là timeout callback và callback hoàn tất cùng chạy: timeout gửi thông báo thất bại, sau đó tác vụ cũ vẫn hoàn tất và gửi thêm phản hồi thành công. Cần có trạng thái kết thúc được cập nhật nguyên tử để chỉ một nhánh được quyền phát kết quả cuối cùng.

### 2.4. Lỗi framing hoặc decoder

Vì TCP là byte stream, decoder phải xử lý được frame đến từng phần và nhiều frame xuất hiện liền nhau. Decoder tự viết có thể gây lỗi nếu đọc hoặc tăng `readerIndex` trước khi có đủ dữ liệu, tính sai độ dài, dùng sai byte order, hoặc phát cùng một message nhiều lần.

Với `ByteToMessageDecoder`, chỉ tiêu thụ dữ liệu khi đã có đủ một frame hoàn chỉnh. Nếu chưa đủ, decoder cần để dữ liệu lại cho lần đọc tiếp theo. Khi có thể, ưu tiên codec chuẩn như `LengthFieldBasedFrameDecoder` kết hợp decoder phù hợp với giao thức thay vì tự xử lý độ dài ở nhiều nơi.

### 2.5. Ghi dữ liệu nhưng không kiểm tra kết quả

`write(...)` đưa dữ liệu vào luồng ghi của channel; dữ liệu có thể chưa được đẩy đi cho đến khi gọi `flush()`. `writeAndFlush(...)` kết hợp hai thao tác. Cả hai đều trả về `ChannelFuture`; nếu bỏ qua future, ứng dụng có thể không phát hiện lỗi ghi do channel đã đóng hoặc transport gặp sự cố.

Một future ghi thành công cũng không chứng minh ứng dụng ở đầu kia đã giải mã, xử lý hoặc commit message. Muốn xác nhận kết quả nghiệp vụ, giao thức cần ACK ở tầng ứng dụng với ý nghĩa rõ ràng.

### 2.6. Hàng đợi ứng dụng quá tải hoặc dùng UDP

Ứng dụng có thể tự làm mất message khi dùng hàng đợi giới hạn rồi âm thầm bỏ phần tử, hoặc nhận thêm công việc dù consumer không theo kịp. Theo dõi `Channel.isWritable()` và các ngưỡng backpressure để điều tiết tốc độ ghi. Hàng đợi công việc cũng cần giới hạn dung lượng và chính sách quá tải rõ ràng: từ chối, retry có giới hạn, hoặc lưu bền vững tùy yêu cầu nghiệp vụ.

Với UDP, không có cơ chế đảm bảo giao nhận và thứ tự tương đương TCP. Nếu ứng dụng cần các thuộc tính đó, giao thức phải định nghĩa sequence, ACK, timeout, retry và cơ chế loại bỏ bản sao. Không nên giả định thứ tự datagram đến giống thứ tự gửi.

## 3. Quy trình chẩn đoán có bằng chứng

### Bước 1: Gắn định danh xuyên suốt vòng đời message

Mỗi yêu cầu nên có một `requestId` ổn định qua các lần retry. Nếu thứ tự có ý nghĩa, thêm `sequence` tăng đơn điệu trong phạm vi một luồng hoặc một khóa nghiệp vụ. Log tối thiểu nên có:

- `requestId`, `sequence` và số lần gửi (`attempt`);
- định danh phiên hoặc kết nối, ví dụ `channel.id().asShortText()` và địa chỉ peer;
- tên giai đoạn đang ghi nhận: `received`, `decoded`, `queued`, `started`, `committed`, `write-complete` hoặc `acked`;
- thời điểm, thread xử lý và kết quả thành công/thất bại.

Giữ cùng `requestId` khi retry để có thể nối các lần thử thành một thao tác logic. Dùng đồng hồ monotonic để đo thời lượng trong tiến trình; timestamp đồng hồ tường giữa nhiều máy có thể lệch nhau và không nên là bằng chứng duy nhất để suy ra thứ tự.

### Bước 2: Tìm ranh giới đầu tiên bị sai

Đối chiếu log ở client và server theo `requestId` và `sequence`. Tìm điểm cuối cùng còn thấy message và điểm đầu tiên không còn thấy nó. Cách này thu hẹp phạm vi điều tra:

| Bằng chứng cuối cùng | Khu vực cần kiểm tra tiếp |
|---|---|
| Client đã tạo yêu cầu nhưng chưa ghi thành công | Trạng thái channel, `ChannelFuture`, lỗi ghi và việc gọi `flush()` |
| Server nhận byte nhưng không tạo được message | Framing, decoder, độ dài frame và xử lý dữ liệu chưa đầy đủ |
| Server đã decode nhưng không bắt đầu xử lý | Hàng đợi, executor, điều kiện từ chối và exception bị bỏ qua |
| Nghiệp vụ đã commit nhưng client không nhận kết quả | Ghi phản hồi, đóng kết nối, ACK và chính sách retry |
| Cùng `requestId` xuất hiện nhiều lần | Retry, replay, deduplication và tính nguyên tử của thao tác nghiệp vụ |
| Sequence hoàn tất khác thứ tự | Offload executor, callback bất đồng bộ, nhiều channel và trạng thái dùng chung |

### Bước 3: Kiểm tra EventLoop, executor và pipeline

Ghi lại thread ở đầu handler, khi gửi công việc sang executor và trong callback hoàn tất. Có thể dùng `ctx.executor().inEventLoop()` để xác nhận đoạn code hiện tại có đang chạy trên executor của channel hay không. Kiểm tra handler nào được gắn với `EventExecutorGroup`, handler nào dùng chung qua `@Sharable`, và trạng thái nào đang được chia sẻ giữa các channel.

Tìm các điểm có thể thay đổi thứ tự: submit vào thread pool, `CompletableFuture`, callback I/O, timer timeout, retry scheduler và các lần ghi phản hồi. Nếu thứ tự nghiệp vụ cần được giữ, hãy xác định rõ thứ tự phải được bảo đảm ở bước **bắt đầu**, **commit** hay **phản hồi**. Ba thứ tự này không tự động giống nhau.

### Bước 4: Kiểm tra kết quả ghi và backpressure

Đăng ký listener cho `ChannelFuture` để ghi nhận lỗi ghi. Ví dụ:

```java
ctx.writeAndFlush(response).addListener(future -> {
    if (!future.isSuccess()) {
        logger.warn("Write failed: channel={}, requestId={}",
                ctx.channel().id().asShortText(), requestId,
                future.cause());
    }
});
```

Không gọi `sync()` hoặc `await()` trên `EventLoop` để chờ future, vì việc chờ có thể chặn chính event loop đang cần xử lý I/O và callback. Khi channel không writable, kiểm tra tốc độ producer, lượng dữ liệu đang chờ và chính sách điều tiết. Đừng xóa message khỏi hàng đợi ứng dụng trước khi đã chuyển quyền sở hữu hoặc ghi nhận trạng thái gửi theo đúng giao thức.

### Bước 5: Đối chiếu tầng mạng với log ứng dụng

Packet capture hoặc công cụ quan sát socket giúp xác nhận byte có đi qua kết nối hay không. Với TCP, retransmission của segment không đồng nghĩa ứng dụng nhận cùng message hai lần: TCP loại bỏ dữ liệu truyền lại trùng trước khi đưa byte stream lên ứng dụng. Nếu cùng thao tác nghiệp vụ xuất hiện hai lần, hãy kiểm tra retry/replay và decoder ở tầng ứng dụng. Với UDP, cần kiểm tra trực tiếp sequence và thời điểm nhận từng datagram.

## 4. Cách khắc phục theo từng yêu cầu

### Giữ thứ tự xử lý trong cùng một luồng

Nếu các yêu cầu của một channel phải được xử lý tuần tự, đưa chúng vào một hàng đợi tuần tự riêng cho channel hoặc một executor có bảo đảm thứ tự. Chỉ chuyển tác vụ đồng bộ sang worker pool theo cách này khi mỗi tác vụ hoàn tất công việc trước khi nhường lượt. Nếu tác vụ trả về ngay rồi tiếp tục xử lý bất đồng bộ ở nơi khác, hàng đợi đó chỉ tuần tự hóa bước khởi chạy chứ không tuần tự hóa thời điểm hoàn tất.

Nếu cho phép xử lý song song nhưng yêu cầu phản hồi đúng thứ tự, gắn sequence vào từng yêu cầu và dùng bộ đệm sắp xếp kết quả. Ví dụ minh họa dưới đây giả định `complete` luôn được gọi trên executor của channel, sequence bắt đầu từ giá trị đã khởi tạo trong `OrderedResponses`, và mỗi sequence đều có một kết quả hoặc một marker hoàn tất:

```java
void handle(ChannelHandlerContext ctx, Request request) {
    long sequence = request.sequence();

    businessPool.execute(() -> {
        Response response;
        try {
            response = service.process(request);
        } catch (Exception error) {
            response = Response.failure(request.requestId(), error);
        }

        Response completed = response;
        ctx.executor().execute(() -> {
            OrderedResponses ordered = ctx.channel()
                    .attr(ORDERED_RESPONSES).get();
            ordered.complete(sequence, completed);
        });
    });
}
```

Phần cốt lõi của bộ đệm có thể biểu diễn như sau:

```java
void complete(long sequence, Response response) {
    pending.put(sequence, response);

    while (pending.containsKey(nextSequence)) {
        ctx.write(pending.remove(nextSequence));
        nextSequence++;
    }

    ctx.flush();
}
```

`pending` có thể là `TreeMap<Long, Response>` và `nextSequence` là sequence kế tiếp được phép phát ra. Trong triển khai thực tế, phải khởi tạo sequence theo giao thức, giới hạn kích thước bộ đệm và xử lý trường hợp thiếu một sequence. Nếu một yêu cầu thất bại, vẫn cần phát kết quả lỗi hoặc marker hoàn tất cho sequence đó; nếu không, mọi kết quả phía sau có thể bị giữ vô hạn. Cần có timeout hoặc cơ chế đồng bộ lại khi phát hiện khoảng trống. Ví dụ này chỉ sắp xếp phản hồi; nếu các thay đổi dữ liệu nghiệp vụ cũng phải đúng thứ tự, hãy tuần tự hóa phần commit theo cùng khóa nghiệp vụ.

### Ngăn tác động nghiệp vụ bị lặp

Sử dụng `requestId` ổn định và cơ chế idempotency ở server. Khóa chống lặp thường kết hợp danh tính chủ thể với `requestId`, tránh hai người dùng khác nhau vô tình dùng chung không gian mã. Việc kiểm tra mã đã tồn tại, chiếm quyền xử lý và lưu kết quả cần có tính nguyên tử phù hợp với transaction nghiệp vụ.

Quy trình điển hình:

1. Client tạo `requestId` một lần và giữ nguyên mã đó trong mọi lần retry.
2. Server atomically ghi nhận yêu cầu đang xử lý hoặc đã xử lý.
3. Nếu đây là lần đầu, server thực hiện nghiệp vụ và lưu kết quả cùng trạng thái idempotency.
4. Nếu yêu cầu đã hoàn tất, server trả lại kết quả đã lưu thay vì thực hiện tác động lần nữa.
5. Nếu cùng yêu cầu đang được xử lý, server áp dụng chính sách đã định nghĩa: chờ kết quả, trả trạng thái đang xử lý hoặc yêu cầu client thử lại sau.

Không triển khai bằng hai bước “đọc xem đã tồn tại chưa” rồi “ghi mới” tách rời mà không có khóa hoặc transaction; hai request đồng thời có thể cùng vượt qua bước kiểm tra. Thời gian lưu bản ghi idempotency phải dài ít nhất bằng cửa sổ retry/replay mà hệ thống cam kết hỗ trợ. Với thao tác có tác động bên ngoài transaction dữ liệu, cần thiết kế outbox, khóa idempotency ở dịch vụ đích hoặc quy trình bù trừ phù hợp.

### Xử lý mất kết nối và ACK

Định nghĩa rõ ACK xác nhận điều gì. ACK sau khi server chỉ nhận byte khác với ACK sau khi đã commit nghiệp vụ. Nếu client cần biết thao tác đã hoàn tất, server chỉ nên phát ACK thành công sau mốc commit đã cam kết. Khi kết nối đứt trước ACK, client retry bằng cùng `requestId`; server dùng idempotency để trả lại kết quả đã có.

Với message cần bảo đảm không mất khi tiến trình dừng đột ngột, hàng đợi trong bộ nhớ và `ChannelFuture` là chưa đủ. Cần lưu bền vững trạng thái gửi/nhận hoặc dùng message broker phù hợp, cùng quy tắc retry và xác nhận. Giao thức cũng cần quy định thời hạn lưu, thứ tự phát lại và cách xử lý message đã quá hạn.

## 5. Kiểm thử để tái hiện và ngăn lỗi quay lại

Các bài kiểm thử nên cố ý tạo điều kiện làm lộ race condition thay vì chỉ gửi nhiều message rồi hy vọng lỗi xuất hiện.

- **Decoder:** Dùng `EmbeddedChannel` để đưa một frame thành nhiều mảnh, nhiều frame trong một buffer và frame có độ dài không hợp lệ. Xác minh mỗi frame hợp lệ tạo đúng một message và dữ liệu chưa đủ không bị tiêu thụ sớm.
- **Thứ tự hoàn tất:** Cho tác vụ sequence 11 chậm hơn sequence 12 bằng latch hoặc executor kiểm soát được. Kiểm tra thứ tự commit và thứ tự phản hồi theo đúng cam kết giao thức.
- **Retry và chống lặp:** Gửi hai lần cùng `requestId`, kể cả khi lần đầu đã commit nhưng phản hồi bị mô phỏng là thất lạc. Xác minh tác động nghiệp vụ chỉ xảy ra một lần và kết quả trả về nhất quán.
- **Race timeout:** Cho timeout và callback hoàn tất xảy ra gần như đồng thời. Xác minh chỉ một kết quả cuối cùng được phát cho client.
- **Reconnect:** Ngắt kết nối sau khi server commit nhưng trước khi client nhận ACK, sau đó gửi lại yêu cầu trên channel mới. Xác minh idempotency hoạt động xuyên qua hai kết nối.
- **UDP:** Mô phỏng datagram mất, lặp và đảo thứ tự; xác minh sequence, ACK, retry và cửa sổ loại bỏ bản sao.

`EmbeddedChannel` phù hợp để kiểm thử handler và codec trong pipeline. Nó không mô phỏng đầy đủ độ trễ, mất gói, đóng socket hoặc hành vi của mạng thật. Với lỗi phụ thuộc kết nối, hãy bổ sung kiểm thử loopback hoặc môi trường tích hợp có khả năng tạo độ trễ, ngắt kết nối và mất gói có kiểm soát.

## 6. Checklist khi xử lý sự cố

- [ ] Có `requestId` ổn định qua các lần retry và `sequence` nếu giao thức cần thứ tự.
- [ ] Đã xác định message biến mất hoặc đổi thứ tự ở mốc nhận, decode, xử lý, commit, ghi hay ACK.
- [ ] Decoder xử lý đúng frame phân mảnh, nhiều frame liền nhau và dữ liệu chưa đầy đủ.
- [ ] Đã kiểm tra executor, callback bất đồng bộ, handler `@Sharable` và trạng thái dùng chung.
- [ ] Mọi lần ghi quan trọng đều quan sát `ChannelFuture`; chính sách flush và backpressure đã rõ.
- [ ] Retry dùng lại mã yêu cầu và thao tác nghiệp vụ có cơ chế idempotency nguyên tử.
- [ ] Quy tắc sequence, ACK, reconnect và phát lại được định nghĩa rõ cho TCP hoặc UDP.
- [ ] Có kiểm thử cho thứ tự hoàn tất, retry, timeout race và mất kết nối ở đúng thời điểm.

Khi kết thúc điều tra, cần chỉ ra được message sai ở ranh giới nào, bằng chứng nào xác nhận nguyên nhân, và kiểm thử nào chứng minh bản sửa giải quyết được lỗi. Điều đó giúp phân biệt lỗi transport, lỗi framing và lỗi điều phối công việc trong ứng dụng Netty, đồng thời tránh sửa nhầm bằng cách chỉ tăng timeout hoặc retry nhiều lần hơn.
