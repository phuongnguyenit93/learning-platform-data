# RST_STREAM, GOAWAY và xử lý khi kết nối kết thúc

> **Chương:** HTTP/2 và mở rộng  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — xây dựng client/server mạng bất đồng bộ với Netty; hiểu EventLoop, Channel, pipeline handler, codec, TCP/UDP; quản lý ByteBuf, reference counting, backpressure, TLS, EmbeddedChannel và tránh chặn EventLoop.

Một TCP connection HTTP/2 có thể phục vụ nhiều request đồng thời trên các **stream** khác nhau. Khi một request bị hủy, timeout hoặc sai protocol, ứng dụng thường muốn kết thúc **stream đó**, chứ không phá hủy mọi request khác đang dùng chung kết nối. Ngược lại, khi server cần bảo trì, deploy hoặc phát hiện lỗi khiến connection không còn đáng tin cậy, phải ngừng tiếp nhận streams mới, cố gắng hoàn tất streams đang chạy rồi đóng kết nối đúng cách.

HTTP/2 có hai control frames giải quyết hai phạm vi khác nhau:

- **`RST_STREAM`:** kết thúc ngay **một stream**, mang mã nguyên nhân; không tự yêu cầu đóng toàn bộ connection.
- **`GOAWAY`:** thông báo connection **đang hoặc sẽ kết thúc**, không mở thêm streams trên connection đó; trường **`last-stream-id`** nói tới mức stream nào có thể đã được xử lý để client phân loại retry.

Ngoài ra, TCP có thể đóng **đột ngột mà không gửi được GOAWAY**; HTTP/2 stream cũng có thể kết thúc **bình thường bằng END_STREAM** mà không cần RST_STREAM. Những trường hợp này có tác động khác nhau tới pending futures, ByteBuf, transaction state, retries và connection pool.

Bài này đi sâu vào quy tắc giao thức theo **RFC 9113** và cách xử lý trong **Netty 4.1.x** bằng `Http2FrameCodec`, `Http2MultiplexHandler`, `Http2StreamChannel`, `Http2ResetFrame` và `Http2GoAwayFrame`. Mục tiêu là thực hiện cleanup và retry đúng, không nhầm “socket đã ghi thành công” với “server đã xử lý xong”.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt end-of-stream bình thường, reset một stream, GOAWAY và TCP close.
2. Xác định lỗi nào thuộc **stream** và lỗi nào phá hủy **connection state**.
3. Đọc frame format của RST_STREAM (type 0x03) và GOAWAY (type 0x07).
4. Hiểu các error code quan trọng như `NO_ERROR`, `CANCEL`, `REFUSED_STREAM`, `PROTOCOL_ERROR`, `FLOW_CONTROL_ERROR` và `INTERNAL_ERROR`.
5. Giải thích RST_STREAM **không rollback nghiệp vụ** đã thực hiện ở server.
6. Hiểu last-stream-id trong GOAWAY: đã hoặc **có thể đã** được xử lý, không phải số request thành công.
7. Xác định trường hợp request có thể retry dựa trên GOAWAY hoặc `REFUSED_STREAM` và trường hợp còn mơ hồ.
8. Phân biệt một GOAWAY đầu tiên để báo drain với GOAWAY cuối thu hẹp last-stream-id.
9. Không mở streams mới trên connection đã nhận GOAWAY, nhưng vẫn cho phép streams hợp lệ đang chạy hoàn tất.
10. Giới hạn grace period, per-stream deadline và retry budget.
11. Xử lý parent/child Channel của Netty mà không đóng nhầm sibling streams.
12. Dùng `DefaultHttp2ResetFrame` và `DefaultHttp2GoAwayFrame` theo Netty API, không tự đoán last-stream-id outbound.
13. Quản lý ByteBuf/ReferenceCounted trong DATA và GOAWAY debug data.
14. Dọn futures/timers khi reset, GOAWAY, TCP close, cancellation hoặc handler removal.
15. Kiểm thử state machine, retry classification và frame bytes bằng JUnit/EmbeddedChannel.
16. Nêu những bài kiểm thử integration với nhiều concurrent streams, TLS ALPN và fault injection.

## 2. Nhắc lại: connection, stream và frame

```text
TCP/TLS connection (parent SocketChannel)
   ├── stream 1: HEADERS → DATA ← HEADERS → DATA END_STREAM
   ├── stream 3: HEADERS END_STREAM ← RST_STREAM(CANCEL)
   ├── stream 5: HEADERS END_STREAM ← HEADERS → DATA END_STREAM
   └── control: SETTINGS / PING / GOAWAY
```

Một **parent Channel** là TCP connection. Nhiều **child Http2StreamChannel** cùng dùng parent và được phân biệt bằng stream ID. RST_STREAM và GOAWAY đều nằm trong HTTP/2 framing layer; TCP không có khái niệm tương ứng.

| Sự kiện | Phạm vi | Ảnh hưởng |
| --- | --- | --- |
| DATA/HEADERS có `END_STREAM` | Một **hướng** của một stream | Hướng gửi đó kết thúc; hướng nhận có thể vẫn hoạt động |
| Cả hai hướng có END_STREAM | Một stream | Stream kết thúc bình thường |
| `RST_STREAM` | Một stream | Kết thúc/reset stream được chỉ định |
| `GOAWAY` | Toàn HTTP/2 connection | Ngừng mở streams mới, chuẩn bị drain/close |
| TCP FIN/RST/TLS failure | Parent transport | Tất cả streams trên parent bị tác động |
| HTTP/2 SETTINGS/PING | Toàn connection | Không phải xác nhận hoàn tất một request |

Một request A lỗi không nhất thiết làm request B lỗi. Ngược lại, parent socket đóng thì tất cả child streams còn hoạt động trên parent đều không thể tiếp tục truyền frames.

## 3. Bốn đường kết thúc cần thiết kế riêng

```mermaid
flowchart TD
    X["HTTP/2 stream đang mở"] --> N{"Điều gì xảy ra?"}
    N --> A["HEADERS/DATA END_STREAM hợp lệ"]
    N --> B["RST_STREAM stream-level"]
    N --> C["GOAWAY connection-level"]
    N --> D["TCP/TLS parent close bất ngờ"]
    A --> A1["Hoàn tất bình thường khi cả hai hướng kết thúc"]
    B --> B1["Fail/cancel đúng stream, sibling streams tiếp tục"]
    C --> C1["Stop new streams, đánh giá last-stream-id, drain"]
    D --> D1["Fail tất cả streams chưa hoàn tất, phân loại retry"]
```

**Không** viết một `exceptionCaught` chung với `ctx.channel().parent().close()` cho mọi lỗi; hành vi đó biến một lỗi stream thành outage của cả connection.

### END_STREAM là hoàn tất protocol, không phải RST_STREAM

Một client có thể gửi GET không body bằng `HEADERS(END_STREAM=true)`. Lúc ấy phía client **đã hết request body** nhưng vẫn **chờ response**. Stream ở trạng thái half-closed(local), chưa phải đóng hoàn toàn. Khi server trả response HEADERS/DATA có END_STREAM, client mới biết response stream hoàn tất đúng protocol.

RST_STREAM được dùng khi hủy hoặc báo lỗi trước khi trao đổi có thể hoàn tất bình thường.

## 4. Khi nào là stream error, khi nào là connection error?

Theo RFC 9113, lỗi HTTP/2 được chia thành:

- **Stream error:** vấn đề gắn với một stream, không làm hỏng frame parser/HPACK/connection state của các stream khác.
- **Connection error:** việc tiếp tục xử lý HTTP/2 trên connection không còn an toàn hoặc còn ý nghĩa, ví dụ framing/HPACK/flow-control state ở cấp connection bị lỗi nghiêm trọng.

| Ví dụ | Phạm vi thường gặp | Hành động |
| --- | --- | --- |
| Caller hủy một request | Stream | RST_STREAM với `CANCEL` khi cần |
| Server từ chối trước khi xử lý request | Stream | RST_STREAM với `REFUSED_STREAM` nếu bảo đảm chưa xử lý |
| Một stream gửi dữ liệu sai semantic | Stream hoặc nâng cấp theo policy | Reset stream/HTTP error phù hợp |
| Một request vượt body quota | Stream | 413 hoặc reset stream, dọn state |
| HTTP/2 preface sai | Connection | Protocol error, đóng parent |
| Frame SETTINGS/GOAWAY có stream ID không hợp lệ | Connection | Protocol error, GOAWAY/close theo RFC |
| HPACK decoder state hỏng | Connection | GOAWAY/close, không dùng tiếp |
| TCP socket mất | Connection/transport | Fail streams chưa complete trên parent |
| Deploy hoặc scale down server | Connection lifecycle | GOAWAY `NO_ERROR`, graceful drain |

RFC cho phép endpoint trong một số tình huống xử lý stream error thành connection error; không có nghĩa business nên **mặc định** đóng toàn bộ parent trước khi thử xử lý từng stream.

## 5. Wire format của RST_STREAM

RST_STREAM có **type = 0x03**, payload đúng **4 byte**, chứa HTTP/2 error code 32-bit. Stream ID trong frame header phải chỉ đúng một stream, **không được bằng 0**.

```text
+------------------------------+
| Length = 4          (24 bit) |
| Type = 0x03         (8 bit)  |
| Flags = 0           (8 bit)  |
| R + Stream ID       (32 bit) |
+------------------------------+
| Error Code          (32 bit) |
+------------------------------+
```

Ví dụ reset stream 3 vì caller cancel:

```text
00 00 04       Length = 4
03             Type = RST_STREAM
00             Flags = 0
00 00 00 03    Stream ID = 3
00 00 00 08    Error Code = CANCEL (0x08)
```

Tổng cộng **13 bytes**: 9-byte frame header + 4-byte payload. Không thể dùng RST_STREAM cho stream ID 0; nhận frame RST_STREAM có ID 0 là **connection-level PROTOCOL_ERROR**. Nhận RST_STREAM payload khác 4 bytes là **FRAME_SIZE_ERROR** ở cấp connection.

### RST_STREAM là kết thúc không thể gửi tiếp trên stream

Sau khi phát RST_STREAM, endpoint không được tiếp tục gửi thêm frame thuộc stream đó. Tuy nhiên, có thể vẫn nhận những frames peer **đã đưa vào đường truyền trước khi nhận reset**; implementation phải xử lý hoặc bỏ qua hợp lệ mà không làm hỏng connection state như HPACK/flow control.

Đây là lý do “gửi reset rồi lập tức xóa mọi liên hệ với bytes trên wire” có thể sai nếu bạn đang viết một parser/codec cấp thấp.

## 6. Các HTTP/2 error codes quan trọng

| Code | Hex | Ý nghĩa điển hình | Gợi ý retry |
| --- | --- | --- | --- |
| `NO_ERROR` | `0x00` | Không có lỗi; dùng cho graceful GOAWAY | Không phải kết quả nghiệp vụ |
| `PROTOCOL_ERROR` | `0x01` | Vi phạm protocol | Thường sửa lỗi cấu hình/protocol |
| `INTERNAL_ERROR` | `0x02` | Lỗi nội bộ không dự kiến | Có thể retry theo idempotency/backoff |
| `FLOW_CONTROL_ERROR` | `0x03` | Vi phạm flow control | Điều tra protocol/flow control |
| `SETTINGS_TIMEOUT` | `0x04` | SETTINGS không được ACK đúng thời hạn | Lỗi connection/protocol |
| `STREAM_CLOSED` | `0x05` | Frame không phù hợp trạng thái stream | Điều tra lifecycle |
| `FRAME_SIZE_ERROR` | `0x06` | Frame size không hợp lệ | Lỗi framing |
| `REFUSED_STREAM` | `0x07` | Stream bị từ chối **trước khi xử lý** | Có thể replay theo RFC nếu peer tuân thủ |
| `CANCEL` | `0x08` | Không cần hoặc muốn hủy stream | Không chứng minh request chưa xử lý |
| `COMPRESSION_ERROR` | `0x09` | HPACK/field compression error | Thường ảnh hưởng connection |
| `CONNECT_ERROR` | `0x0a` | Lỗi kết nối khi dùng CONNECT-related stream | Theo context |
| `ENHANCE_YOUR_CALM` | `0x0b` | Peer cho rằng đang dùng quá nhiều tài nguyên | Giảm tải, backoff |
| `INADEQUATE_SECURITY` | `0x0c` | Security properties không đủ | Sửa TLS/security config |
| `HTTP_1_1_REQUIRED` | `0x0d` | Peer yêu cầu HTTP/1.1 | Fallback có kiểm soát |

Đừng biến mọi error code thành “retry ngay”. `CANCEL`, `INTERNAL_ERROR` và TCP close đều có thể xảy ra **sau khi** server đã xử lý một phần hoặc toàn bộ request.

### REFUSED_STREAM có contract đặc biệt

RFC 9113 quy định `REFUSED_STREAM` được dùng khi endpoint **chưa xử lý** request trên stream ấy. Nếu bất kỳ bytes/request state nào đã được truyền lên application theo nghĩa có thể gây side effect, server **không được** tuyên bố REFUSED_STREAM.

Đây là tín hiệu mạnh hơn `CANCEL`: retry có thể an toàn ở cấp HTTP exchange, kể cả method không idempotent, **nếu peer tuân thủ protocol**. Vẫn phải kiểm soát retry budget, replayable body và nguy cơ vòng lặp.

## 7. CANCEL không hoàn tác giao dịch đã xử lý

Xét POST gây side effect:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: HEADERS stream 5 POST /charge
    C->>S: DATA stream 5 END_STREAM
    Note over S: Đã ghi transaction vào DB
    Note over C: Caller hết deadline
    C->>S: RST_STREAM stream 5 CANCEL
    Note over S: Nhận reset quá muộn để rollback
    S--xC: Response không còn nơi nhận
```

Client timeout/`RST_STREAM(CANCEL)` **không phải** bằng chứng server chưa thực hiện việc tính tiền. Nếu retry POST bằng request khác trên connection khác, cần **idempotency key** và deduplication/transaction semantics ở server.

### Khác nhau giữa ba loại “cancel”

- **Local future.cancel():** caller không còn cần kết quả; có thể chỉ là trạng thái local.
- **HTTP/2 RST_STREAM(CANCEL):** gửi tín hiệu ở protocol nhằm kết thúc stream; peer có thể đã xử lý.
- **Business cancellation:** yêu cầu nghiệp vụ dừng/rollback; cần contract riêng và có thể thất bại nếu side effect đã commit.

Không mặc nhiên đồng nhất ba khái niệm trên.

## 8. Wire format của GOAWAY

GOAWAY có **type = 0x07**, **stream ID trong HTTP/2 frame header phải bằng 0**, payload tối thiểu **8 byte**:

```text
+----------------------------------+
| Length >= 8             (24 bit) |
| Type = 0x07              (8 bit) |
| Flags = 0                (8 bit) |
| R + Stream ID = 0       (32 bit) |
+----------------------------------+
| R + Last-Stream-ID      (32 bit) |
| Error Code             (32 bit) |
| Debug Data             (0..N B) |
+----------------------------------+
```

Ví dụ GOAWAY thành công bình thường với last-stream-id 3 và không có debug data:

```text
00 00 08       Length = 8
07             Type = GOAWAY
00             Flags = 0
00 00 00 00    Frame Stream ID = 0 (connection scope)
00 00 00 03    Last-Stream-ID = 3
00 00 00 00    Error Code = NO_ERROR
```

Tổng **17 bytes** = 9 header + 8 payload. `last-stream-id` có 31 bit, không phải một `ChannelId` hay số thứ tự TCP segment.

### Phân biệt hai loại stream ID trong GOAWAY

- **Frame header Stream Identifier = 0:** GOAWAY luôn tác động đến cả connection.
- **Payload Last-Stream-ID = N:** mức cao nhất **peer-initiated stream** mà bên gửi GOAWAY **đã hoặc có thể đã xử lý**.

Nhầm hai trường này có thể dẫn tới retry sai hoặc ngộ nhận GOAWAY là frame của stream N.

## 9. Last-stream-id thực sự nói gì?

Giả sử client đã mở các streams lẻ 1, 3, 5 và 7. Server gửi:

```text
GOAWAY(lastStreamId=3, NO_ERROR)
```

Suy luận:

| Stream client đã gửi | So với last ID 3 | Có thể kết luận |
| --- | --- | --- |
| 1 | `<= 3` | Server **có thể đã xử lý** |
| 3 | `<= 3` | Server **có thể đã xử lý** |
| 5 | `> 3` | Server **không xử lý** stream đó theo hợp đồng GOAWAY |
| 7 | `> 3` | Server **không xử lý** stream đó theo hợp đồng GOAWAY |

Server có thể đã hoàn tất response stream 1, đang xử lý stream 3 hoặc chưa xử lý nó; last ID chỉ cho biết **giới hạn khả năng xử lý**, không liệt kê thành công hay thất bại.

### Retry logic có thể rút ra

- Request trên stream ID **lớn hơn** last-stream-id của GOAWAY từ peer có thể được gửi lại trên **connection mới** theo đảm bảo HTTP/2: peer đã gửi GOAWAY không xử lý request đó.
- Request trên stream ID **nhỏ hơn hoặc bằng** last-stream-id phải coi kết quả chưa rõ nếu chưa có response hoàn chỉnh; chỉ retry theo quy tắc idempotency hoặc có application idempotency key.
- Request đã nhận đủ response hợp lệ thì **không retry**, bất kể GOAWAY đến sau.
- Request chưa biết stream ID thực sự đã gán/sent hay chưa cần phân loại bằng bằng chứng từ pipeline/codec, không đoán là “chắc chắn chưa gửi”.

### Trường hợp không có GOAWAY

RFC 9113 coi last-stream-id hiệu dụng là **ID cao nhất có thể** nếu connection chết mà không có GOAWAY. Do đó không có tín hiệu nào chứng minh một request in-flight chắc chắn chưa được peer xử lý; phải dựa trên idempotency hoặc chứng cứ đáng tin khác.

## 10. GOAWAY không đóng socket ngay lập tức

GOAWAY cho phép **graceful drain**:

```text
t0: Server đang có streams 1,3,5
t1: Server gửi GOAWAY, ngừng nhận streams mới
t2: Stream 3 hoàn tất
t3: Stream 1 hoàn tất
t4: Stream 5 hoàn tất
t5: Server đóng TCP connection
```

Client nhận GOAWAY phải ngừng mở **streams mới trên chính connection ấy**, nhưng **không được xem mọi stream hiện tại là lỗi ngay**. Những streams đã được chấp nhận hợp lệ có thể tiếp tục nhận DATA, trailers và END_STREAM trước khi parent đóng.

### Hai điều cần phân biệt

- **Draining:** connection không chấp nhận new work; streams cũ vẫn có deadline và cơ hội hoàn tất.
- **Closed:** transport bị đóng, mọi stream chưa hoàn tất buộc phải kết thúc ở local.

Có thể có một GOAWAY `NO_ERROR` để bảo trì, một GOAWAY lỗi protocol để đóng ngay, hoặc parent socket tự chết mà không còn cơ hội phát GOAWAY.

## 11. GOAWAY nhiều lần và tính đơn điệu của last-stream-id

RFC cho phép một endpoint gửi **nhiều GOAWAY** khi điều kiện thay đổi. Last-stream-id của GOAWAY về sau **không được tăng**, vì peer có thể đã quyết định retry các streams nằm ngoài giới hạn trước đó.

Ví dụ:

```text
GOAWAY #1: last = 2147483647, NO_ERROR  (báo trước shutdown)
[đợi một khoảng để peers nhận notice]
GOAWAY #2: last = 9, NO_ERROR           (chốt tập streams có thể xử lý)
[drain streams <=9]
TCP close
```

Nếu đã gửi last=9, về sau không được gửi last=15. Điều này có thể khiến peer đã retry streams 11,13,15 trên connection khác trong khi connection cũ lại xử lý chúng, gây side effect trùng.

### Hai pha graceful GOAWAY

Server có thể gửi GOAWAY đầu tiên với last-stream-id cực đại `2^31-1`, `NO_ERROR` để báo bắt đầu shutdown. Sau một khoảng chờ hợp lý, server gửi GOAWAY tiếp theo với last-stream-id thực tế đã nhận/xử lý, rồi chờ bounded drain.

Chú ý: GOAWAY đầu với last cực đại **chưa giúp chứng minh request nào không xử lý**; cần thông báo cuối với giá trị thấp hơn hoặc một bằng chứng khác.

## 12. Kết nối kết thúc bất ngờ: TCP FIN, RST và TLS failure

Những sự kiện:

- Peer process crash hoặc bị `kill -9`;
- TCP RST hoặc peer đóng đột ngột;
- Load balancer/NAT cắt socket;
- TLS close trước khi các streams END_STREAM;
- Mất đường mạng khiến liveness/idle timer hết;
- Netty EventLoopGroup shutdown trong lúc còn streams.

Chúng có cùng hậu quả chung: không thể tiếp tục gửi/nhận HTTP/2 frames trên parent cũ.

### Điều biết được và chưa biết

Client **biết** connection không còn hoạt động và các response chưa hoàn tất không thể đến trên socket cũ. Client **không biết** server đã nhận bao nhiêu request bytes, đã commit side effect hay đã gửi response nhưng bytes chưa tới caller.

Ngay cả khi Netty `writeAndFlush(HEADERS/DATA)` thành công, nó **không** chứng minh server đã xử lý request. TCP reliable byte stream không thay application confirmation.

### Quy tắc cleanup

Khi parent `channelInactive`:

1. Đánh dấu connection terminal.
2. Từ chối new stream-open requests.
3. Fail toàn bộ pending exchanges chưa hoàn tất, dùng cause phân biệt connection lost.
4. Cancel per-stream timeout, retry/open queue timers.
5. Dọn retained DATA buffers, response aggregator, worker tasks.
6. Bàn giao cho retry coordinator chọn policy ở **connection mới**, không “hồi sinh” parent cũ.
7. Đóng/loại connection trong pool và giảm in-flight counters.

## 13. Quyết định retry là bài toán nhiều chiều

Đừng làm:

```java
if (goAwayReceived || resetReceived || connectionClosed) {
    retryEverything();
}
```

Phải kiểm tra:

- Request đã có response đầy đủ chưa?
- Stream ID có lớn hơn GOAWAY last-stream-id không?
- Reset code có phải `REFUSED_STREAM` và server bảo đảm chưa xử lý không?
- Operation có idempotent hoặc idempotency key không?
- Request body có thể replay lại từ đầu không?
- Deadline/attempt budget và quota còn không?
- Có cần backoff vì `ENHANCE_YOUR_CALM`/overload không?
- Lỗi security/protocol có tái diễn trên connection mới không?

### Bảng policy

| Sự kiện | Khả năng server đã xử lý | Lựa chọn |
| --- | --- | --- |
| Response đủ HEADERS/DATA/END_STREAM | Đã có kết quả | Trả response, không retry |
| `RST_STREAM(REFUSED_STREAM)` hợp lệ | Peer xác nhận **chưa xử lý** | Có thể retry theo budget |
| GOAWAY và `streamId > lastStreamId` | Peer xác nhận **chưa xử lý** | Có thể retry trên connection khác |
| GOAWAY và `streamId <= lastStreamId` | Không biết chắc | Retry nếu idempotent/idempotency |
| `RST_STREAM(CANCEL)` | Có thể đã xử lý | Không auto retry non-idempotent |
| `RST_STREAM(INTERNAL_ERROR)` | Có thể đã xử lý | Cân nhắc retry idempotent có backoff |
| TCP close không GOAWAY | Không biết chắc | Retry theo idempotency, không theo “socket close” |
| `GOAWAY(NO_ERROR)` | Chỉ là kết thúc connection | Không phải business result |
| Lỗi certificate/ALPN/PROTOCOL_ERROR lặp | Khả năng lỗi cấu hình | Fail/alert, tránh retry storm |

### “An toàn replay” khác “đảm bảo nghiệp vụ chính xác”

`REFUSED_STREAM` và GOAWAY ID lớn hơn last ID bảo đảm ở **bên phát tín hiệu** rằng request chưa được xử lý. Với side effects qua nhiều hệ thống, người thiết kế vẫn cần xem mô hình proxy, ủy quyền, idempotency và retry qua nhiều network hops; không dùng HTTP/2 stream ID làm idempotency key lâu dài.

## 14. Idempotency key khác stream ID

Stream ID chỉ duy nhất trong **một connection HTTP/2** và có thể bắt đầu lại sau reconnect. Một POST logic có thể đi qua hai connection:

```text
Connection A: stream 7, POST /orders, Idempotency-Key: op-abc
Connection A: socket close, không biết server commit chưa
Connection B: stream 1, POST /orders, Idempotency-Key: op-abc
```

Để không tạo hai đơn hàng, server cần xử lý `Idempotency-Key` theo caller/tenant scope với cơ chế dedup durable và transaction phù hợp. Không thể dùng stream ID 7 làm khóa global vì client khác/connection khác cũng có stream 7.

### Dedupe logic phải gắn với business commit

```text
BEGIN TRANSACTION
  lookup (tenant, idempotencyKey)
  nếu đã có outcome → trả lại outcome
  nếu chưa → thực hiện mutation + lưu outcome nguyên tử
COMMIT
```

Đây là pseudocode về **business semantics**, không phải tính năng tự động của Netty/HTTP2. Phải kiểm soát TTL của khóa, conflict cùng key khác payload, authentication, response caching và crash recovery.

## 15. Netty 4.x: phân biệt parent và child Channel

Pipeline phổ biến với multiplexing:

```text
parent SocketChannel (TCP/TLS)
    ├── SslHandler (nếu HTTPS + ALPN h2)
    ├── Http2FrameCodec
    └── Http2MultiplexHandler
          ├── child Http2StreamChannel stream 1 → request handler A
          ├── child Http2StreamChannel stream 3 → request handler B
          └── child Http2StreamChannel stream 5 → request handler C
```

Trong cấu hình này:

- `ctx.channel()` trong **stream handler** là child Channel.
- `ctx.channel().parent()` là parent Channel vật lý.
- `ctx.close()` ở child xử lý đóng stream; **không phải đóng TCP socket**.
- `parent.close()` kết thúc connection, ảnh hưởng **tất cả** child streams.
- `Http2FrameCodec` làm framing/protocol state; `Http2MultiplexHandler` điều phối child streams.

### Cẩn thận với trạng thái active

Netty child `Http2StreamChannel` có thể active ngay khi được register vào EventLoop, **trước khi stream HTTP/2 có HEADERS hợp lệ được gửi/nhận**. Không dùng `channel.isActive()` để kết luận một request chắc chắn đã tới peer.

Một stream chỉ thực sự được mở trên HTTP/2 wire khi HEADERS hợp lệ đầu tiên được xử lý thành công; allocation/open child thành công không phải application delivery confirmation.

## 16. API Netty cho RST_STREAM

Netty 4.1 cung cấp:

```java
import io.netty.handler.codec.http2.DefaultHttp2ResetFrame;
import io.netty.handler.codec.http2.Http2Error;

ctx.writeAndFlush(new DefaultHttp2ResetFrame(Http2Error.CANCEL));
```

Đoạn này chạy **bên trong child Http2StreamChannel handler** có `Http2MultiplexHandler` phía parent; Netty gắn frame với stream tương ứng.

Các mã thường dùng:

```java
new DefaultHttp2ResetFrame(Http2Error.CANCEL);
new DefaultHttp2ResetFrame(Http2Error.REFUSED_STREAM);
new DefaultHttp2ResetFrame(Http2Error.PROTOCOL_ERROR);
```

**Chỉ dùng REFUSED_STREAM khi chắc chắn chưa có xử lý request.** Không lấy mã đó làm “lỗi generic giúp client retry nhanh” sau khi server đã gọi business service.

### Đóng child cũng có thể phát CANCEL

JavaDoc của `Http2MultiplexHandler` ghi rằng đóng một child `Http2StreamChannel` có thể làm Netty gửi `Http2ResetFrame(CANCEL)` nếu cần. Nếu muốn một error code cụ thể, gửi `DefaultHttp2ResetFrame(error)` trực tiếp trên child hoặc theo cơ chế `Http2FrameStreamException` của phiên bản Netty.

Không vừa gửi reset lại vừa close child ở nhiều callback cạnh tranh mà không có guard/lifecycle policy rõ; yêu cầu là **hoàn tất đúng một lần** ở tầng ứng dụng và không tiếp tục ghi DATA sau reset.

## 17. API Netty cho GOAWAY: last-stream-id outbound do codec quản lý

Một khác biệt quan trọng so với việc tự viết HTTP/2 wire:

```java
import io.netty.handler.codec.http2.DefaultHttp2GoAwayFrame;
import io.netty.handler.codec.http2.Http2Error;
import io.netty.handler.codec.http2.Http2GoAwayFrame;

Http2GoAwayFrame notice =
    new DefaultHttp2GoAwayFrame(Http2Error.NO_ERROR)
        .setExtraStreamIds(Integer.MAX_VALUE);

parent.writeAndFlush(notice);
```

Netty JavaDoc quy định **ứng dụng không tự set trực tiếp last-stream-id của GOAWAY outbound** qua `Http2GoAwayFrame`. Thay vào đó, ứng dụng dùng `setExtraStreamIds(...)`; codec tính last ID phù hợp dựa trên local state/giới hạn. `lastStreamId()` trên object được thiết kế hữu ích cho **GOAWAY inbound** đã được decoder gắn ID; với object outbound mới, giá trị có thể là `-1`.

### Tại sao có extraStreamIds?

Khi thông báo GOAWAY đang bay trên mạng, client có thể đã mở thêm streams trước khi biết connection chuẩn bị đóng. Extra IDs cho phép codec dành một khoảng ID trong tình huống graceful shutdown. Theo Netty API, `setExtraStreamIds(Integer.MAX_VALUE)` là cách được mô tả để hỗ trợ thông báo GOAWAY ban đầu rất rộng cho graceful drain.

Không dùng `extraStreamIds` như một hạn mức requests nghiệp vụ; nó là tham số *tính last-stream-id* của frame GOAWAY.

## 18. Code Netty: client xử lý RST_STREAM trong một child stream

Ví dụ **`ClientReplyHandler`** nhận HEADERS/DATA cho một request, fail đúng promise khi reset, giới hạn body trong RAM, dọn khi child đóng và không đóng parent vì stream-level error.

**File ví dụ:** `ClientReplyHandler.java`, Netty 4.1.x.

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.http2.DefaultHttp2ResetFrame;
import io.netty.handler.codec.http2.Http2DataFrame;
import io.netty.handler.codec.http2.Http2Error;
import io.netty.handler.codec.http2.Http2HeadersFrame;
import io.netty.handler.codec.http2.Http2ResetFrame;
import io.netty.handler.codec.http2.Http2StreamFrame;
import io.netty.util.concurrent.Promise;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.nio.channels.ClosedChannelException;
import java.nio.charset.StandardCharsets;

public final class ClientReplyHandler
        extends SimpleChannelInboundHandler<Http2StreamFrame> {

    private static final int MAX_BODY_BYTES = 64 * 1024;
    private final Promise<String> reply;
    private final ByteArrayOutputStream bytes =
        new ByteArrayOutputStream();
    private boolean gotFinalHeaders;
    private boolean finished;
    private int statusCode;

    public ClientReplyHandler(Promise<String> reply) {
        this.reply = reply;
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx,
                                Http2StreamFrame frame) {
        if (finished) {
            return;
        }

        if (frame instanceof Http2ResetFrame) {
            Http2ResetFrame reset = (Http2ResetFrame) frame;
            fail(ctx, new IOException(
                "HTTP/2 RST_STREAM code=" + reset.errorCode()));
            return;
        }

        if (frame instanceof Http2HeadersFrame) {
            Http2HeadersFrame hf = (Http2HeadersFrame) frame;

            if (hf.headers().status() != null) {
                String raw = hf.headers().status().toString();
                int code;
                try {
                    code = Integer.parseInt(raw);
                } catch (NumberFormatException badStatus) {
                    failAndReset(ctx, "Malformed :status");
                    return;
                }
                if (code >= 200) {
                    gotFinalHeaders = true;
                    statusCode = code;
                } // 1xx informational responses không complete.
            }

            if (hf.isEndStream()) {
                finish(ctx);
            }
            return;
        }

        if (frame instanceof Http2DataFrame) {
            Http2DataFrame df = (Http2DataFrame) frame;
            ByteBuf data = df.content();
            int n = data.readableBytes();

            if (!gotFinalHeaders || n > MAX_BODY_BYTES - bytes.size()) {
                failAndReset(ctx, "Body overflow or missing final headers");
                return;
            }

            byte[] copy = new byte[n];
            data.getBytes(data.readerIndex(), copy);
            bytes.write(copy, 0, copy.length);

            if (df.isEndStream()) {
                finish(ctx);
            }
        }
        // SimpleChannelInboundHandler auto-release inbound DATA.
    }

    private void finish(ChannelHandlerContext ctx) {
        if (finished) return;
        if (!gotFinalHeaders) {
            failAndReset(ctx, "Missing final response headers");
            return;
        }

        finished = true;
        String body = new String(bytes.toByteArray(),
                                 StandardCharsets.UTF_8);
        if (statusCode >= 400) {
            reply.tryFailure(new IOException(
                "HTTP response status=" + statusCode + " body=" + body));
        } else {
            reply.trySuccess(body);
        }
        // END_STREAM không yêu cầu đóng parent.
        // Child sẽ được Netty đóng/dọn theo stream lifecycle.
    }

    private void failAndReset(ChannelHandlerContext ctx, String reason) {
        if (finished) return;
        finished = true;
        reply.tryFailure(new IOException(reason));
        // Ghi reset khi child còn khả dụng, sau đó mới đóng child.
        ctx.writeAndFlush(
            new DefaultHttp2ResetFrame(Http2Error.CANCEL))
            .addListener((ChannelFutureListener) written -> ctx.close());
    }

    private void fail(ChannelHandlerContext ctx, Throwable cause) {
        if (finished) return;
        finished = true;
        reply.tryFailure(cause);
        // Đóng đúng child stream; không ctx.channel().parent().close().
        ctx.close();
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx)
            throws Exception {
        if (!finished) {
            finished = true;
            reply.tryFailure(new ClosedChannelException());
        }
        ctx.fireChannelInactive();
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx)
            throws Exception {
        if (!finished) {
            finished = true;
            reply.tryFailure(new IOException(
                "HTTP/2 reply handler removed"));
        }
    }

    @Override
    public void exceptionCaught(ChannelHandlerContext ctx,
                                Throwable cause) {
        fail(ctx, cause);
    }
}
```

### Điểm chính

- Mỗi stream có **một instance handler và một Promise**.
- RST_STREAM chỉ làm promise của child stream thất bại; sibling streams vẫn có thể chạy.
- Cờ `finished` bảo vệ double completion giữa reset, normal END_STREAM và channelInactive.
- ByteBuf nhận được chỉ được **copy** trong callback; `SimpleChannelInboundHandler` auto-release.
- `MAX_BODY_BYTES` chặn một peer gửi body vô hạn và chiếm RAM.
- Response `:status >= 400` không phải lỗi HTTP/2 framing; ví dụ chọn ánh xạ thành failure của caller theo business API.
- Với body binary/UTF-8 chunks, ví dụ ghép bytes rồi decode sau END_STREAM, không decode từng DATA frame một cách giả định mỗi frame luôn chứa ký tự UTF-8 trọn vẹn.

### Ghi chú về đường lỗi

Đây là **handler dạy học**, không phải thư viện RPC hoàn chỉnh. Nhánh `failAndReset` đã cố ý đánh dấu kết quả terminal, viết `RST_STREAM` khi child còn mở, rồi mới đóng child bằng write listener. Với ứng dụng production cần bổ sung request deadlines, cancellation listener, write-failure handling và chính sách chọn HTTP/2 error code; đừng để một callback khác đóng child trước khi reset được chuyển qua pipeline.

## 19. Pattern hủy stream: gửi RST_STREAM trước khi đóng child

Khi chủ động reset một stream, **không** đóng child trước khi gọi write reset một cách mù quáng: child đã đóng có thể reject outbound frame. Một pattern rõ hơn:

```java
private void abortStream(ChannelHandlerContext ctx,
                         Promise<?> result,
                         Throwable cause,
                         Http2Error error) {
    // Caller bảo đảm method này chạy trên child EventLoop,
    // và chỉ được gọi một lần bằng completion guard.
    result.tryFailure(cause);

    ctx.writeAndFlush(new DefaultHttp2ResetFrame(error))
       .addListener((ChannelFutureListener) written -> {
           // Việc đóng child không đồng nghĩa đóng parent.
           ctx.close();
       });
}
```

Đoạn này là một **helper minh họa**, cần kết hợp state guard trong handler thực tế. Nếu handler đã hoàn tất/child đã inactive thì không gửi lại reset. Với `SimpleChannelInboundHandler`, inbound reference-counted DATA vẫn được auto-release sau callback; không giữ reference để gửi lại.

### Tránh hai nguồn reset

Nếu ứng dụng gọi `ctx.close()` trên child, `Http2MultiplexHandler` có thể tự phát CANCEL khi cần. Nếu đồng thời tự viết RST_STREAM, cần kiểm tra Netty version và trạng thái stream để tránh gửi reset trùng hoặc làm fail write future không cần thiết. Tốt nhất chọn một đường abort thống nhất cho mỗi request.

## 20. Code Netty: stop-new-streams và graceful GOAWAY trên parent

Một skeleton cho server chủ động drain theo hai giai đoạn:

**File ví dụ:** `H2GracefulDrain.java`. Đây là logic **trên parent Channel**, không đặt trong mỗi child handler.

```java
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.handler.codec.http2.DefaultHttp2GoAwayFrame;
import io.netty.handler.codec.http2.Http2Error;
import io.netty.handler.codec.http2.Http2GoAwayFrame;

import java.util.concurrent.TimeUnit;

public final class H2GracefulDrain {
    private H2GracefulDrain() {}

    public static void begin(Channel parent,
                             long settleMillis,
                             long drainMillis) {
        if (settleMillis < 0 || drainMillis <= 0) {
            throw new IllegalArgumentException("Invalid drain budget");
        }

        Runnable start = () -> {
            if (!parent.isActive()) return;

            // Application phải có gate dừng nhận work mới,
            // không chờ codec tự điều tiết business queues.
            Http2GoAwayFrame initial =
                new DefaultHttp2GoAwayFrame(Http2Error.NO_ERROR)
                    .setExtraStreamIds(Integer.MAX_VALUE);

            parent.writeAndFlush(initial)
                .addListener((ChannelFutureListener) sent -> {
                    if (!sent.isSuccess()) {
                        parent.close();
                    }
                });

            // Sau khoảng cho GOAWAY đầu có cơ hội tới client,
            // GOAWAY tiếp theo dùng last-stream-id do codec tính.
            parent.eventLoop().schedule(() -> {
                if (!parent.isActive()) return;
                parent.writeAndFlush(
                    new DefaultHttp2GoAwayFrame(Http2Error.NO_ERROR))
                    .addListener((ChannelFutureListener) sent -> {
                        if (!sent.isSuccess()) parent.close();
                    });
            }, settleMillis, TimeUnit.MILLISECONDS);

            // Deadline cứng: ứng dụng thực tế nên đóng sớm khi
            // active streams == 0, không chỉ đợi timer này.
            parent.eventLoop().schedule(
                parent::close,
                settleMillis + drainMillis,
                TimeUnit.MILLISECONDS);
        };

        if (parent.eventLoop().inEventLoop()) {
            start.run();
        } else {
            parent.eventLoop().execute(start);
        }
    }
}
```

### Đây là skeleton, chưa phải graceful lifecycle manager hoàn chỉnh

Cần bổ sung trong production:

- Gate cấp service để ngừng nhận new streams **ngay trước** GOAWAY; không nhận business work mới chỉ vì frame đang trên đường;
- Active stream counter dựa trên request/stream lifecycle, bao gồm response streaming;
- Close **sớm khi active count = 0** hoặc chờ bounded deadline;
- Retry/generation token tránh schedule hai lần drain;
- Cancel shutdown timers nếu parent đóng trước;
- Xử lý overflow khi cộng settle + drain, caller phải truyền giá trị hợp lý;
- Xử lý `RejectedExecutionException` nếu EventLoop đang shutdown;
- Đợi outbound writes cần thiết hoặc fail chúng khi deadline hết;
- Test GOAWAY thật qua HTTP/2 codec, không tự ấn định last-stream-id trên `DefaultHttp2GoAwayFrame`.

**GOAWAY write future success** chỉ chứng minh frame đã được local outbound xử lý theo Netty; không chứng minh peer đã nhận nó hoặc các requests đã drain xong.

## 21. Netty: nhận GOAWAY và xử lý thông báo ở đúng cấp

`Http2MultiplexHandler` xử lý connection-level frames và thông báo cho child streams về các sự kiện như GOAWAY/RST_STREAM. JavaDoc ghi rằng child có thể nhận thông báo qua **user events**, và connection-level events có thể tiếp tục được propagate qua parent pipeline.

Mô hình nên dùng:

- Một **connection coordinator** sở hữu cờ `draining`, last-stream-id nhận được, pool membership và open-stream queue.
- Mỗi **child stream owner** sở hữu request future, stream ID, deadline, response bytes và cancellation.
- Khi GOAWAY đến, coordinator ngừng mở new streams trên parent và phân loại các request pending theo stream ID.
- Streams đã được chấp nhận hợp lệ có thể tiếp tục nhận response; không fail hàng loạt chỉ vì GOAWAY thông thường.

### Mẫu handler parent nhận GOAWAY

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.handler.codec.http2.Http2GoAwayFrame;
import io.netty.util.ReferenceCountUtil;

final class ParentGoAwayObserver extends ChannelInboundHandlerAdapter {
    private final GoAwayCoordinator coordinator;

    ParentGoAwayObserver(GoAwayCoordinator coordinator) {
        this.coordinator = coordinator;
    }

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        if (!(msg instanceof Http2GoAwayFrame)) {
            ctx.fireChannelRead(msg);
            return;
        }

        Http2GoAwayFrame frame = (Http2GoAwayFrame) msg;
        try {
            // Inbound frame đã được codec điền last-stream-id.
            coordinator.onGoAway(frame.lastStreamId(),
                                  frame.errorCode());
            // Không giữ frame.content() sau khi đã release.
        } finally {
            ReferenceCountUtil.release(frame);
        }
        // Đây là terminal consumer GOAWAY; nếu downstream
        // cũng cần frame, phải forward thay vì release.
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        coordinator.onTransportClosed();
        ctx.fireChannelInactive();
    }
}
```

`GoAwayCoordinator` là **interface/application component tự triển khai**, xem mục 22. Handler phải đứng **sau** codec/multiplex stage ở parent pipeline nơi connection-level GOAWAY được propagate. Cấu hình thật có thể cần bắt `userEventTriggered` tùy nơi gắn listener và Netty version. Không dùng callback ở parent để chạm trực tiếp mutable state của child nếu không điều phối về đúng EventLoop/owner.

### Reference counting của GOAWAY

`Http2GoAwayFrame` là `ByteBufHolder` với `content()` chứa optional debug data. Khi terminal consumer xử lý xong, phải release frame nếu đã nhận ownership. Nếu forward bằng `ctx.fireChannelRead(msg)` thì chuyển ownership downstream, **không release ngay**. Nếu copy debug data để log, dùng giới hạn bytes và loại dữ liệu nhạy cảm.

## 22. Retry classifier: tách quyết định thuần khỏi Netty callbacks

Thay vì nhúng nhiều nhánh retry vào `channelInactive`, hãy dùng một hàm nhỏ để phân loại tín hiệu. Ví dụ sau là **policy helper độc lập**, không mở socket và không retry trực tiếp.

**File ví dụ:** `H2RetryDecision.java`.

```java
public final class H2RetryDecision {
    private H2RetryDecision() {}

    public enum Advice {
        ALREADY_COMPLETED,
        REPLAY_UNPROCESSED,
        RETRY_IF_IDEMPOTENT,
        DO_NOT_RETRY
    }

    // Chỉ áp dụng khi GOAWAY inbound từ đúng peer/connection
    // và streamId đã thật sự được HTTP/2 codec gán.
    public static Advice fromGoAway(int streamId,
                                    int lastStreamId,
                                    boolean alreadyCompleted,
                                    boolean idempotent) {
        if (alreadyCompleted) {
            return Advice.ALREADY_COMPLETED;
        }
        if (streamId <= 0 || lastStreamId < 0) {
            return idempotent
                ? Advice.RETRY_IF_IDEMPOTENT
                : Advice.DO_NOT_RETRY;
        }
        if (streamId > lastStreamId) {
            return Advice.REPLAY_UNPROCESSED;
        }
        return idempotent
            ? Advice.RETRY_IF_IDEMPOTENT
            : Advice.DO_NOT_RETRY;
    }

    public static Advice fromReset(long errorCode,
                                   boolean alreadyCompleted,
                                   boolean idempotent) {
        if (alreadyCompleted) {
            return Advice.ALREADY_COMPLETED;
        }
        if (errorCode == 0x07L) { // REFUSED_STREAM
            return Advice.REPLAY_UNPROCESSED;
        }
        return idempotent
            ? Advice.RETRY_IF_IDEMPOTENT
            : Advice.DO_NOT_RETRY;
    }

    public static Advice fromUnexpectedClose(
            boolean alreadyCompleted, boolean idempotent) {
        if (alreadyCompleted) {
            return Advice.ALREADY_COMPLETED;
        }
        return idempotent
            ? Advice.RETRY_IF_IDEMPOTENT
            : Advice.DO_NOT_RETRY;
    }
}
```

### Điều kiện phải kiểm tra bên ngoài classifier

- `REPLAY_UNPROCESSED` là **đủ điều kiện theo HTTP/2 protocol**, chưa có nghĩa lập tức retry.
- Kiểm tra request body có replay được không (input stream one-shot thường không).
- Deadline, retry count, jitter/backoff và rate/queue quotas.
- Authentication/authorization, target service endpoint và tenant scope.
- Application idempotency nếu upstream/intermediary semantics đòi hỏi.
- Nếu future đã canceled, không retry dù classifier trả `REPLAY_UNPROCESSED`.
- Kết nối mới phải được TLS ALPN/hostname verify phù hợp, không reuse parent đã GOAWAY.

## 23. GOAWAY coordinator nên làm những việc gì?

Một connection coordinator có thể giữ state:

```text
ConnectionState {
    phase: READY | DRAINING | CLOSED
    lastGoAwayStreamId: 2^31 - 1 (ban đầu chưa nhận GOAWAY)
    errorCode: last received
    activeStreams: Map<streamId, StreamExchange>
    pendingOpens: bounded queue
    drainDeadline
    parentChannel
}
```

Khi nhận GOAWAY:

1. Chuyển `READY → DRAINING`; ngăn new opens trên parent.
2. Giữ `lastStreamId` **không tăng** giữa nhiều GOAWAY, áp dụng min khi nhận thông báo giảm.
3. Phân loại streams có ID **lớn hơn** last: request chưa xử lý, có thể retry trên connection mới.
4. Streams ID **<= last** có thể tiếp tục nhận response nếu parent còn mở; không fail vội.
5. Không lạm dụng `REFUSED_STREAM`/`GOAWAY` làm loop retry vô hạn.
6. Quan sát close/timeout và hoàn tất futures đúng một lần.
7. Theo dõi active streams/drain deadline rồi đóng/discard parent khi thích hợp.

### Race khi stream-open đang pending

Client có thể vừa schedule `Http2StreamChannelBootstrap.open()` trong khi GOAWAY đến. Vì child có thể active trước HEADERS thực sự tạo stream ID, coordinator cần:

- Gate new requests **trước khi submit open**;
- Recheck `draining` ngay trước HEADERS write;
- Nếu GOAWAY xảy ra trong khoảng race, để codec/open future phản ánh failure; cleanup child;
- Phân loại retry theo stream ID **đã xác nhận** khi có thể, không đoán ID cho những HEADERS chưa được gửi;
- Không mở stream mới trên parent sau khi đã nhận GOAWAY.

## 24. Hoàn tất đúng một lần: Promise, timeout, reset, close

Một request có thể bị nhiều callback tranh nhau:

```text
t0  gửi HEADERS
t1  ứng dụng schedule deadline timer
t2  nhận DATA response
t3  deadline task đến hạn
t4  nhận RST_STREAM hoặc GOAWAY
t5  parent channelInactive
```

Không muốn promise success/fail hai lần, không muốn retry sau khi caller đã nhận kết quả, không muốn ByteBuf bị release hai lần.

**Mẫu state machine:**

```text
NEW → OPENING → WRITING → WAITING_RESPONSE
                         ├─ END_STREAM → COMPLETED
                         ├─ RST_STREAM → FAILED
                         ├─ TIMEOUT → CANCELLED/FAILED
                         ├─ PARENT_CLOSE → FAILED/RETRY_ELIGIBLE
                         └─ GOAWAY → DRAINING/RETRY_ELIGIBLE

Terminal:
  complete promise once
  cancel timeout
  release retained buffers
  decrement per-connection active count
  stop touching child channel after release/close
```

### EventLoop confinement

Dùng EventLoop của child/parent để serialize state mutations; nếu business worker hoàn tất ở thread khác, gọi `ctx.executor().execute(...)` để cập nhật child state. `ConcurrentHashMap` không tự giải quyết race giữa timeout, response, reset và cancellation; vẫn cần identity/generation guard và cleanup exactly once.

### Timer cũ không được hủy request mới

Nếu retry dùng một stream mới, timer của stream cũ không được xóa state của stream mới. Key pending state bằng **connection identity + stream identity + logical request generation** khi cần, hoặc giữ timer/Promise riêng trên owner child Channel.

## 25. GOAWAY và connection pool

Với HTTP/2, connection pool thường có:

- Nhiều **parent connections** tới một origin (theo TLS/ALPN/host policy);
- Mỗi parent có nhiều **concurrent child streams**;
- Hạn mức streams/connection từ SETTINGS + capacity policy;
- Pending request queue có deadline;
- Connection-level health, GOAWAY/drain state và rebalancing.

Khi một parent nhận GOAWAY:

1. Ngừng chọn parent ấy cho new requests.
2. Chuyển new requests sang parent khác hoặc tạo connection mới.
3. Cho streams đang hợp lệ hoàn tất theo bounded drain.
4. Đóng/discard parent khi không còn streams active hoặc hết deadline.
5. Không trả parent vào danh sách **healthy ready** chỉ vì TCP socket vẫn active.

### Không nhầm ChannelPool với HTTP/2 stream pool

Một `FixedChannelPool` giới hạn số borrowed **Channel** TCP, không tự hiểu `SETTINGS_MAX_CONCURRENT_STREAMS` hay HTTP/2 stream-level concurrency. Pool parent và scheduler stream cần phối hợp; một borrowed parent có thể đang phục vụ nhiều requests. Không `release(parent)` theo từng stream như HTTP/1.1 request đơn lẻ nếu không có ownership contract phù hợp.

## 26. Graceful shutdown cấp service: thứ tự khuyến nghị

Một service nhận HTTP/2 traffic nên dùng trình tự:

1. Chuyển service thành **stopping**: health/readiness gate từ chối nguồn work mới.
2. Ngừng khởi tạo streams mới từ những producers nội bộ.
3. Với các parent đang mở, gửi **GOAWAY NO_ERROR** ban đầu để báo drain.
4. Cho một khoảng settle để peers nhận thông báo, sau đó gửi GOAWAY cuối với last-stream-id có thể xác định.
5. Cho các streams đã xử lý một **grace period bounded**; áp per-stream deadlines.
6. Khi active streams = 0, đóng parent sớm; nếu hết deadline, cancel/reset streams còn lại và đóng parent.
7. Hoàn tất/fail mọi pending Promise, cancel timers và đóng shared resources.
8. Shutdown EventLoopGroup theo thứ tự ownership (sau khi đóng Channels và xử lý callbacks).
9. Đóng TLS/resolver/worker pools thuộc service theo lifecycle tương ứng.
10. Ghi metrics/trace để biết số request hoàn tất, canceled, retried hoặc fail vì server drain.

### Không blocking trên EventLoop

`parent.closeFuture().sync()` hay `eventLoopGroup.shutdownGracefully().sync()` có thể hợp lý ở **main/lifecycle thread** khi đã ngừng xử lý; tuyệt đối tránh gọi chúng từ `channelRead0`, `userEventTriggered`, timer callback hoặc bất kỳ EventLoop handler nào.

### Không dùng fixed sleep làm một state machine

Ví dụ skeleton dùng timers để minh họa hai pha, nhưng production phải theo dõi active stream count, response completions, acknowledgements về shutdown và điều kiện đóng sớm. Sleep một khoảng bất kỳ rồi đóng socket có thể cắt request chưa xong.

## 27. Phân biệt GOAWAY error với error của request

`GOAWAY(NO_ERROR)` nói rằng **connection đang kết thúc bình thường**, không nói response của stream 1 là 200 hay 500. Tương tự:

- `RST_STREAM(PROTOCOL_ERROR)` không đồng nghĩa HTTP response `400 Bad Request`;
- `RST_STREAM(INTERNAL_ERROR)` không đồng nghĩa HTTP response `500 Internal Server Error`;
- `GOAWAY(ENHANCE_YOUR_CALM)` là tín hiệu HTTP/2 về tài nguyên/overload ở connection, không phải API business response;
- `HEADERS(:status=404) + END_STREAM` là response HTTP hoàn chỉnh **hợp lệ ở protocol**, dù status là lỗi nghiệp vụ.

Thiết kế error model nên có:

```java
enum FailureLayer {
    HTTP_RESPONSE,       // Có HTTP status hợp lệ.
    STREAM_RESET,        // RST_STREAM + code.
    CONNECTION_GOAWAY,   // GOAWAY + last ID + code.
    TRANSPORT_CLOSE,     // Không còn socket.
    TLS_FAILURE,         // TLS/ALPN/verification.
    LOCAL_TIMEOUT,       // Deadline tại client.
    LOCAL_OVERLOAD       // Queue/stream quota.
}
```

Một exception type duy nhất `IOException("request failed")` cho mọi tầng khiến retry classifier và observability khó chính xác.

## 28. Quy tắc ByteBuf và ReferenceCountUtil khi shutdown

Các `Http2DataFrame` thường mang `ByteBuf` và implement `ReferenceCounted`. `Http2GoAwayFrame` cũng là `ByteBufHolder` chứa debug data tùy chọn.

| Đối tượng | Ai sở hữu khi nào? | Cleanup |
| --- | --- | --- |
| Inbound DATA tới `SimpleChannelInboundHandler<Http2StreamFrame>` | Handler tiêu thụ trong callback | Base handler auto-release |
| Inbound DATA tới `ChannelInboundHandlerAdapter` | App handler/consumer | Explicit release hoặc forward ownership |
| Outbound DATA đã `writeAndFlush` | Netty outbound pipeline | Không release buffer sau khi chuyển ownership |
| Retained DATA cho worker async | Worker/application | Release đúng một lần dù timeout/cancel |
| Inbound GOAWAY debug data | Terminal consumer hoặc downstream | Release frame sau xử lý/forward |
| Pending aggregated response | Per-stream owner | Clear khi success/reset/close |
| Pending GOAWAY retry metadata | Connection coordinator | Copy primitive/immutable fields, không giữ frame ByteBuf |

Nếu một worker đang giữ retained slices và parent đóng, chỉ gọi `ctx.close()` không làm các reference ngoài pipeline tự mất. Cần cleanup worker tasks và buffers theo owner. Netty leak detector hỗ trợ phát hiện, nhưng **không** thay thế lifecycle design.

### Không log toàn bộ debugData

GOAWAY debug data phục vụ chẩn đoán, không có semantic protocol bắt buộc. Peer có thể cung cấp bytes tùy ý, chứa dữ liệu nhạy cảm hoặc không phải UTF-8. Giới hạn bytes log, sanitize và tránh để remote peer làm tăng log volume vô hạn.

## 29. TLS, ALPN và GOAWAY trong HTTPS

Với `https://` dùng HTTP/2:

```text
TCP connect
  ↓
TLS handshake + ALPN "h2"
  ↓
HTTP/2 preface/SETTINGS
  ↓
HEADERS/DATA across streams
  ↓
GOAWAY hoặc RST_STREAM
  ↓
TLS/TCP close
```

Không gửi HTTP/2 GOAWAY khi TLS handshake chưa thiết lập/ALPN không chọn `h2`; đây không phải frame hợp lệ trên HTTP/1.1 pipeline. Còn TLS close bất ngờ trong lúc HTTP/2 response chưa END_STREAM là **response incomplete**, không thể đánh dấu success chỉ vì TLS đã đóng.

### Session resumption không “cứu” stream cũ

Khi tạo TCP/TLS connection mới, dù TLS session resumption thành công, HTTP/2 stream IDs, HPACK state, flow-control windows và pending requests của connection cũ **không** chuyển sang connection mới. Retry phải tạo streams mới và dùng application correlation/idempotency nếu cần.

### h2c

HTTP/2 prior knowledge trên cleartext TCP cũng dùng GOAWAY/RST_STREAM theo cùng semantic HTTP/2. TLS không bắt buộc để các control frames tồn tại, nhưng **bảo vệ dữ liệu và xác thực peer** phải được giải quyết riêng. Đừng dùng h2c public không có trust boundary phù hợp.

## 30. Metrics và logging khi reset/GOAWAY

| Metric gợi ý | Ý nghĩa |
| --- | --- |
| `h2.stream.reset.count{code}` | Số stream resets theo error code |
| `h2.stream.timeout.count` | Requests timeout theo service/method |
| `h2.goaway.received{code}` | Số GOAWAY inbound và lý do |
| `h2.goaway.sent{code}` | Số GOAWAY outbound |
| `h2.goaway.last_stream_id` | Last ID nhận được theo connection |
| `h2.connection.drain.duration` | Thời gian từ GOAWAY tới close |
| `h2.connection.active_streams` | Số stream còn hoạt động |
| `h2.connection.unexpected_close` | Parent đóng khi vẫn có streams |
| `h2.request.retry{reason}` | Retry do REFUSED_STREAM/GOAWAY/transport |
| `h2.request.retry_rejected` | Retry không đủ điều kiện |
| `h2.pending_stream_open` | Hàng chờ mở streams |
| `h2.stream.response_bytes` | Content bytes giữ/đã nhận |
| `h2.connection.outbound_queued_bytes` | Áp lực memory/backpressure |

Không tạo cardinality cao bằng cách gắn stream ID trực tiếp vào metric labels. Dùng request/stream IDs trong trace/log có sampling, gắn connection-scoped ID để phân biệt nhiều stream 1 trên các connections khác nhau.

### Diễn giải chỉ số

- Nhiều `REFUSED_STREAM`: peer quá tải, concurrent stream limit hoặc admission policy.
- Nhiều `CANCEL`: caller timeout/cancellation, downstream chậm hoặc client đóng request.
- GOAWAY `NO_ERROR` tăng khi deploy/scale-down: có thể là expected.
- GOAWAY `PROTOCOL_ERROR` tăng: kiểm tra codec interoperability/HPACK/framing.
- Unexpected transport closes tăng: điều tra proxy, TLS, idle timeout, network và EventLoop stalls.

## 31. EmbeddedChannel: kiểm thử child stream khi RST_STREAM

`EmbeddedChannel` có thể inject trực tiếp `Http2StreamFrame` vào handler mà không cần socket. Test này kiểm tra **logic Promise/cleanup**, không thể chứng minh Netty HTTP/2 wire codec đã encode/decode RST_STREAM đúng trên parent.

**File:** `ClientReplyHandlerTest.java`, JUnit Jupiter.

```java
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http2.DefaultHttp2Headers;
import io.netty.handler.codec.http2.DefaultHttp2HeadersFrame;
import io.netty.handler.codec.http2.DefaultHttp2ResetFrame;
import io.netty.handler.codec.http2.Http2Error;
import io.netty.util.concurrent.Promise;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class ClientReplyHandlerTest {

    @Test
    void streamResetFailsOnlyItsOwnPromise() {
        EmbeddedChannel a = new EmbeddedChannel();
        EmbeddedChannel b = new EmbeddedChannel();

        try {
            Promise<String> resultA = a.eventLoop().newPromise();
            Promise<String> resultB = b.eventLoop().newPromise();

            a.pipeline().addLast(new ClientReplyHandler(resultA));
            b.pipeline().addLast(new ClientReplyHandler(resultB));

            a.writeInbound(new DefaultHttp2HeadersFrame(
                new DefaultHttp2Headers().status("200"), false));
            b.writeInbound(new DefaultHttp2HeadersFrame(
                new DefaultHttp2Headers().status("200"), false));

            a.writeInbound(
                new DefaultHttp2ResetFrame(Http2Error.CANCEL));

            assertTrue(resultA.isDone());
            assertFalse(resultA.isSuccess());
            assertFalse(resultB.isDone());
            assertTrue(b.isActive()); // Sibling logic không bị ảnh hưởng.
        } finally {
            a.finishAndReleaseAll();
            b.finishAndReleaseAll();
        }
    }

    @Test
    void completedResponseDoesNotBecomeFailureAfterClose() {
        EmbeddedChannel ch = new EmbeddedChannel();
        Promise<String> result = ch.eventLoop().newPromise();

        try {
            ch.pipeline().addLast(new ClientReplyHandler(result));
            ch.writeInbound(new DefaultHttp2HeadersFrame(
                new DefaultHttp2Headers().status("200"), true));

            assertTrue(result.isSuccess());
            assertEquals("", result.getNow());

            ch.close();
            assertTrue(result.isSuccess()); // Không đổi result terminal.
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

### Test giới hạn gì?

- A/B ở đây là **hai EmbeddedChannel độc lập**, chỉ chứng minh handler không chia mutable state.
- Không có **parent Http2FrameCodec/Http2MultiplexHandler** thật; `b.isActive()` không chứng minh sibling stream vẫn sống trên cùng TCP connection khi hỏng thật.
- Code trên không chứng minh GOAWAY propagation, HPACK, stream ID, TLS hoặc race giữa cancel và flow control.
- Cần integration test với **một parent HTTP/2 thực và hai child streams** để xác nhận isolation.

## 32. Unit test retry classifier với last-stream-id

**File:** `H2RetryDecisionTest.java`. Đây là test **logic thuần**, không cần socket.

```java
import org.junit.jupiter.api.Test;

import static H2RetryDecision.Advice.*;
import static org.junit.jupiter.api.Assertions.*;

class H2RetryDecisionTest {

    @Test
    void goAwaySeparatesDefinitelyUnprocessedFromAmbiguous() {
        assertEquals(REPLAY_UNPROCESSED,
            H2RetryDecision.fromGoAway(
                5, 3, false, false));

        assertEquals(DO_NOT_RETRY,
            H2RetryDecision.fromGoAway(
                3, 3, false, false));

        assertEquals(RETRY_IF_IDEMPOTENT,
            H2RetryDecision.fromGoAway(
                1, 3, false, true));

        assertEquals(ALREADY_COMPLETED,
            H2RetryDecision.fromGoAway(
                5, 3, true, false));
    }

    @Test
    void refusedStreamIsStrongerThanCancel() {
        assertEquals(REPLAY_UNPROCESSED,
            H2RetryDecision.fromReset(
                0x07L, false, false)); // REFUSED_STREAM

        assertEquals(DO_NOT_RETRY,
            H2RetryDecision.fromReset(
                0x08L, false, false)); // CANCEL

        assertEquals(RETRY_IF_IDEMPOTENT,
            H2RetryDecision.fromReset(
                0x08L, false, true));
    }

    @Test
    void unexpectedCloseDoesNotProveNonProcessing() {
        assertEquals(DO_NOT_RETRY,
            H2RetryDecision.fromUnexpectedClose(
                false, false));

        assertEquals(RETRY_IF_IDEMPOTENT,
            H2RetryDecision.fromUnexpectedClose(
                false, true));
    }
}
```

Đối với application có HTTP verbs, `idempotent` phải được xác định theo semantics thực tế và business side effects: `GET` thường safe, `PUT`/`DELETE` có thể idempotent theo HTTP semantics nhưng có caveats về side-effect metadata hoặc backend implementation. Đừng cho phép retry vô hạn chỉ vì có idempotency key.

## 33. Test binary RST_STREAM/GOAWAY frame headers

Để luyện đọc 9-byte frame header, có thể parse bytes mẫu bằng `ByteBuf`. Đây **không** phải codec HTTP/2 sản xuất và không xử lý full frame state machine.

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class Http2TerminationFrameHeaderTest {

    @Test
    void parsesResetStream3Cancel() {
        ByteBuf b = Unpooled.wrappedBuffer(new byte[] {
            0,0,4,    // Length = 4
            3,        // RST_STREAM
            0,        // flags
            0,0,0,3,  // stream 3
            0,0,0,8   // CANCEL
        });

        try {
            assertEquals(4, b.readUnsignedMedium());
            assertEquals(3, b.readUnsignedByte());
            assertEquals(0, b.readUnsignedByte());
            assertEquals(3, b.readInt() & 0x7fffffff);
            assertEquals(8L, b.readUnsignedInt());
        } finally {
            b.release();
        }
    }

    @Test
    void parsesGoAwayLastStream3NoError() {
        ByteBuf b = Unpooled.wrappedBuffer(new byte[] {
            0,0,8,    // Length = 8
            7,        // GOAWAY
            0,        // flags
            0,0,0,0,  // frame stream ID = 0
            0,0,0,3,  // last-stream-id = 3
            0,0,0,0   // NO_ERROR
        });

        try {
            assertEquals(8, b.readUnsignedMedium());
            assertEquals(7, b.readUnsignedByte());
            assertEquals(0, b.readUnsignedByte());
            assertEquals(0, b.readInt() & 0x7fffffff);
            assertEquals(3, b.readInt() & 0x7fffffff);
            assertEquals(0L, b.readUnsignedInt());
        } finally {
            b.release();
        }
    }
}
```

Trong TCP, 13-byte RST_STREAM hoặc 17-byte GOAWAY có thể bị chia thành nhiều lần socket read. Decoder `Http2FrameCodec` phải chịu được fragmentation; test parse bytes thủ công chỉ kiểm tra layout, không phải khả năng xử lý split/coalesce.

## 34. Integration test: hai streams trên một parent

Test thực với `Http2FrameCodecBuilder` và `Http2MultiplexHandler` nên có các scenario:

| Kịch bản | Input/hành động | Kỳ vọng |
| --- | --- | --- |
| Client cancel A | RST_STREAM A khi B đang chạy | A fail, B trả response bình thường |
| Peer reset A | `REFUSED_STREAM` | Retry eligibility theo classifier |
| Peer reset A sau side effect | `CANCEL` | Không tự retry POST nguy hiểm |
| Server GOAWAY last=3 | Client có 1,3,5 | 5 được retry theo protocol; 1/3 cần xét |
| GOAWAY đầu MAX rồi final 3 | Hai thông báo | Không reopen trên parent, cập nhật last ID giảm |
| Server drain bình thường | Có active streams | Chờ END_STREAM trước TCP close |
| Parent TCP RST | Nhiều streams pending | Fail all, không tự tin đã chưa xử lý |
| Response hoàn tất trước GOAWAY | Stream A đã terminal | Không retry A |
| GOAWAY không có debug data | Data length 0 | Không truy cập ByteBuf đã release |
| GOAWAY debug data lớn | Peer gửi nhiều bytes | Log bounded, không OOM |
| TLS ALPN h2 | Certificate hợp lệ | Đúng HTTP/2 pipeline |
| TLS/ALPN failure | Không chọn h2 | Không gửi GOAWAY HTTP/2 vào HTTP/1.1 |
| Child DATA đang retained | Cancel/parent close | Release exactly once |
| Client đang mở stream khi GOAWAY đến | Race | Không leak child/open future |
| Max concurrent streams | SETTINGS nhỏ | Bounded queue/rejection |
| Flow-control stall | Không đủ WINDOW_UPDATE | Không unbounded outbound queue |
| Server restart | GOAWAY rồi reconnect | Stream IDs, HPACK state mới |
| Timeout per stream | A timeout, B còn chạy | Parent không bị đóng vì A |
| Deadline shutdown | Có stream không bao giờ hoàn tất | Close parent sau bounded drain |
| Lỗi HPACK connection | Connection error | GOAWAY/close và fail all |

### Không coi EmbeddedChannel là test toàn giao thức

Một `EmbeddedChannel(new ClientReplyHandler(...))` chỉ test logic per-stream. Muốn xác minh GOAWAY vs RST_STREAM **đúng trên wire**, phải chạy với HTTP/2 codec/peer thực hoặc một fixture kiểm soát binary frames và TCP fragmentation. Cần kiểm tra TLS handshake/ALPN, socket close, load balancer, reconnect và thực thi business retry trong điều kiện mất kết nối.

## 35. Khi nào nên thử lại, khi nào nên dừng?

Một retry policy tốt trả lời đúng từng câu hỏi:

1. Request đã complete/cancel chưa?
2. Đây là stream reset hay connection GOAWAY/close?
3. Error code là gì và có contract chưa xử lý (`REFUSED_STREAM`) không?
4. Nếu GOAWAY, stream ID của request có **lớn hơn last-stream-id** không?
5. Trên connection cũ, request đã được gửi/chấp nhận ở mức nào?
6. Caller có muốn chờ tiếp không? Deadline còn bao nhiêu?
7. Request body có phát lại được không (streaming source có thể không)?
8. HTTP method/business operation có idempotent không?
9. Có idempotency key bền theo tenant nếu cần không?
10. Còn retry attempts/connection capacity không?
11. Có cần backoff/jitter trước khi mở thêm connection không?
12. Lỗi security/protocol có nên fail fast thay vì retry không?

### Ví dụ cụ thể

**Tình huống A:** GET /profile trên stream 5; GOAWAY last=3. GET chưa được xử lý bởi peer gửi GOAWAY, nên có thể chuyển sang parent khác nếu request chưa complete và deadline còn.

**Tình huống B:** POST /orders trên stream 3; GOAWAY last=3, response chưa đủ. Không biết server đã commit chưa; không retry non-idempotent nếu không có dedup key/contract.

**Tình huống C:** POST /orders stream 7; server trả `REFUSED_STREAM` trước khi xử lý. Theo protocol có thể retry, nhưng vẫn cần replayable request body, deadline, quota.

**Tình huống D:** Client gửi RST_STREAM(CANCEL) vì UI rời trang. Server có thể đã chạy xử lý; caller đã cancel thì không tự retry.

**Tình huống E:** Parent bị TCP RST khi stream 1 đang chờ response, không GOAWAY. Không đủ bằng chứng request chưa thực thi; nếu chỉ là GET idempotent thì retry có giới hạn, còn thao tác có side effect cần chính sách riêng.

## 36. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Đóng parent khi một child stream lỗi | Tất cả sibling requests thất bại | Reset/close đúng child |
| Coi END_STREAM là RST_STREAM | Biến kết thúc bình thường thành failure | Phân biệt normal vs abrupt |
| Coi GOAWAY là close ngay | Hủy streams còn đang drain | Stop new streams, tiếp tục xử lý hợp lệ |
| Nhận GOAWAY mà vẫn mở stream trên cùng parent | Protocol error/new requests thất bại | Đánh dấu DRAINING và chuyển parent |
| Hiểu last-stream-id là số request đã thành công | Retry sai | “Đã hoặc có thể đã xử lý” |
| Hiểu stream ID trong GOAWAY frame header khác 0 | Sai frame scope | GOAWAY frame header ID luôn 0 |
| Coi GOAWAY NO_ERROR là business success | False success | Chờ HTTP response/END_STREAM |
| Coi RST_STREAM CANCEL là chưa xử lý | Side effect bị làm hai lần | Không retry non-idempotent mặc định |
| Dùng REFUSED_STREAM sau khi đã commit | Peer retry và nhân đôi side effect | Chỉ dùng nếu chắc chắn chưa xử lý |
| Retry mọi POST sau TCP reset | Duplicate transaction | Idempotency key/transaction |
| Reuse stream ID sau reconnect làm global key | Nhầm exchanges | Key theo connection/request generation |
| Cho GOAWAY last ID tăng ở lần gửi tiếp | Phá retry guarantee | Last ID chỉ giữ nguyên/giảm |
| Tự set outbound GOAWAY lastStreamId bằng field giả | Sai API Netty | `setExtraStreamIds` + codec |
| Đóng child trước khi ghi RST_STREAM theo code tùy tiện | Reset write fail | Write/close theo một abort path |
| Gửi reset nhiều lần từ timeout và exception | Race/double cleanup | Guard exactly-once |
| Sau reset vẫn ghi DATA | Protocol error | Đánh dấu terminal, stop producer |
| Không cancel per-stream timers | Memory leak/retry sau close | Cancel timers mọi terminal path |
| Giữ ByteBuf sau SimpleChannelInboundHandler | Use-after-release | Copy hoặc retain/release |
| Release GOAWAY frame rồi còn đọc debug data | Illegal ref count | Copy primitives/bytes trước release |
| Quên release inbound GOAWAY terminal consumer | ByteBuf leak | ReferenceCountUtil.release |
| Dùng GOAWAY để rollback business | Sai contract | Business cancellation/idempotency |
| CloseFuture sync trong EventLoop | Deadlock hoặc chặn nhiều streams | Listener, asynchronous shutdown |
| Không giới hạn grace period | Shutdown treo | Bounded drain deadline |
| Chỉ dùng max parent sockets làm capacity | Một parent có vô số pending | Streams/bytes/queue quotas |
| Coi write future success là server commit | False delivery assumption | HTTP response/business ACK |
| Chỉ test một stream | Không phát hiện ảnh hưởng sibling | Integration nhiều streams |
| Coi EmbeddedChannel child test là wire test | Bỏ sót codec/ALPN issues | Test parent HTTP/2 thật |
| Retry protocol error vô hạn | Retry storm | Fail fast, điều tra cấu hình |
| Bỏ qua GOAWAY debugData rate limit | Log injection/memory pressure | Bounded sanitized logging |

## 37. Bài tập thực hành

### Bài A — Xác định phạm vi lỗi

Vẽ parent TCP connection với streams 1,3,5. Thử RST_STREAM(CANCEL) trên stream 3, GOAWAY trên parent, TCP RST parent. Với từng event, ghi streams nào còn có thể hoàn tất và futures nào phải fail.

### Bài B — Phân tích bytes RST_STREAM

Cho frame:

```text
00 00 04 03 00 00 00 00 05 00 00 00 07
```

Xác định type, length, flags, stream ID và error code. Giải thích vì sao `REFUSED_STREAM` khác `CANCEL` khi retry.

### Bài C — Phân tích bytes GOAWAY

Cho frame:

```text
00 00 08 07 00 00 00 00 00 00 00 00 03 00 00 00 00
```

Xác định header stream ID, payload last-stream-id và NO_ERROR; cho biết client streams 1,3,5 nên xử lý khác nhau thế nào.

### Bài D — Retry và idempotency

Client gửi POST /orders trên stream 3, GOAWAY last=3. Viết chính sách khi có/không có idempotency key. Khi server dùng `REFUSED_STREAM` đúng protocol, giải thích vì sao retry khác.

### Bài E — Bảo toàn sibling stream

Dùng Netty parent/child thực, mở 3 streams. Reset stream 3; kiểm tra stream 1 và 5 vẫn nhận response. Đo channelInactive parent để chứng minh không đóng TCP.

### Bài F — Draining hai pha

Server gửi GOAWAY initial last max, sau 100 ms gửi final GOAWAY last thực tế. Client ngừng new opens ngay sau initial; kiểm tra last ID không tăng và requests ngoài last được chuyển sang connection mới.

### Bài G — Parent socket chết

Mở 100 streams có response streaming, đóng TCP parent đột ngột. Xác minh đúng 100 terminal outcomes/futures, không còn timeout tasks, worker references hay retained DATA sau shutdown.

### Bài H — GoAwayRetryPolicy

Bổ sung metrics và retry budget cho `H2RetryDecision`: max attempts=3, overall deadline, backoff+jitter. Khi caller cancel sau lần 1, không được retry dù decision cho phép.

### Bài I — GOAWAY debug data

Nhận GOAWAY chứa debugData 1 MiB. Thiết kế giới hạn log 256 bytes, sanitize, không giữ ByteBuf lâu và không gây tăng memory khi nhiều peers gửi cùng lúc.

### Bài J — TLS ALPN

Dựng server HTTPS HTTP/2 và một client chỉ hỗ trợ HTTP/1.1. Xác minh ALPN mismatch được xử lý tại TLS/protocol negotiation, không cố gửi RST_STREAM/GOAWAY trên HTTP/1.1 connection.

### Bài K — Shutdown Kubernetes/service deployment

Thiết kế trình tự readiness off → GOAWAY → drain → TCP close → EventLoopGroup shutdown. Tính grace period phù hợp p99 request latency, request deadline và platform termination deadline.

### Câu hỏi tự đánh giá

1. RST_STREAM và GOAWAY khác nhau ở phạm vi nào?
2. END_STREAM có kết thúc cả hai hướng của stream không?
3. Khi client gửi RST_STREAM, server chắc chắn chưa xử lý request chứ?
4. RST_STREAM có wire frame length/payload bao nhiêu?
5. RST_STREAM có được dùng stream ID 0 không?
6. REFUSED_STREAM đảm bảo điều gì khác CANCEL?
7. GOAWAY frame header stream ID phải bằng bao nhiêu?
8. GOAWAY payload có những trường bắt buộc nào?
9. Last-stream-id nói “đã xử lý” hay “đã hoặc có thể xử lý”?
10. Khi nhận GOAWAY last=3, stream 5 có thể retry không?
11. Khi nhận GOAWAY last=3, stream 3 có chắc an toàn retry POST không?
12. Nếu connection chết không có GOAWAY, có biết request chưa xử lý không?
13. Vì sao GOAWAY có thể gửi nhiều lần?
14. Last-stream-id qua các GOAWAY được phép tăng không?
15. Ý nghĩa initial GOAWAY last=2^31-1 là gì?
16. Vì sao không đóng parent ngay khi GOAWAY NO_ERROR đến?
17. Dùng Netty child `ctx.close()` có đóng TCP parent không?
18. Child active có bảo đảm HEADERS đã được gửi lên wire không?
19. Trong Netty, outbound GOAWAY last-stream-id được cấu hình thế nào?
20. `Http2GoAwayFrame` có cần release debug data không?
21. Vì sao parent close ảnh hưởng nhiều pending streams?
22. Vì sao stream ID không thay idempotency key?
23. Khi request streaming body không replayable, retry cần lưu ý gì?
24. `writeAndFlush` success có chứng minh server commit không?
25. Những state/timers nào cần cleanup sau reset/close?
26. Vì sao event-loop confinement giúp tránh double completion?
27. Một EmbeddedChannel child test chứng minh điều gì, không chứng minh điều gì?
28. Vì sao shutdown không nên `sync()` trên EventLoop?
29. Flow-control queue còn pending có cần xử lý khi GOAWAY không?
30. Những metrics nào giúp phân biệt overload GOAWAY với network close?

## 38. Ghi nhớ

**RST_STREAM kết thúc một stream, GOAWAY thông báo dừng một connection, TCP/TLS close làm mọi stream trên parent chịu tác động.** Không trộn ba phạm vi này. END_STREAM là cơ chế kết thúc **bình thường theo từng hướng**, không phải lỗi reset.

**GOAWAY last-stream-id là mốc “đã hoặc có thể đã xử lý”**: request trên stream ID lớn hơn mốc có thể retry theo bảo đảm HTTP/2; ID nhỏ hơn/bằng vẫn có thể đã gây side effect. `REFUSED_STREAM` chỉ dùng khi peer bảo đảm chưa xử lý và có thể replay, trong khi `CANCEL`/mất kết nối không có bảo đảm đó. Không tự retry mọi non-idempotent request; cần idempotency key và retry budget.

Trong Netty 4.1, dùng `DefaultHttp2ResetFrame` trên **child Http2StreamChannel**, `DefaultHttp2GoAwayFrame` trên **parent Channel** với `setExtraStreamIds` khi cần graceful shutdown, và để codec quản lý last-stream-id outbound. Khi parent drain, stop new streams, cho streams hợp lệ hoàn tất trong deadline, fail pending on transport close, cancel timers và release retained ByteBuf. Kiểm thử cả stream-level state machine bằng `EmbeddedChannel` lẫn multiplexing/wire/TLS bằng HTTP/2 integration tests.

## 39. Tài liệu tham khảo

- RFC 9113 — HTTP/2 `5.4 Error Handling`, `6.4 RST_STREAM`, `6.8 GOAWAY`, `8.7 Request Reliability`: https://www.rfc-editor.org/rfc/rfc9113.html
- Netty 4.1 `Http2MultiplexHandler`: https://netty.io/4.1/api/io/netty/handler/codec/http2/Http2MultiplexHandler.html
- Netty 4.1 `Http2FrameCodec`: https://netty.io/4.1/api/io/netty/handler/codec/http2/Http2FrameCodec.html
- Netty 4.1 `Http2GoAwayFrame`: https://netty.io/4.1/api/io/netty/handler/codec/http2/Http2GoAwayFrame.html
- Netty 4.1 `DefaultHttp2GoAwayFrame`: https://netty.io/4.1/api/io/netty/handler/codec/http2/DefaultHttp2GoAwayFrame.html
- Netty 4.1 `Http2ResetFrame`: https://netty.io/4.1/api/io/netty/handler/codec/http2/Http2ResetFrame.html
- Netty 4.1 `DefaultHttp2ResetFrame`: https://netty.io/4.1/api/io/netty/handler/codec/http2/DefaultHttp2ResetFrame.html
- Netty 4.1 `Http2StreamChannelBootstrap`: https://netty.io/4.1/api/io/netty/handler/codec/http2/Http2StreamChannelBootstrap.html
- Netty 4.1 `Http2ConnectionHandler`: https://netty.io/4.1/api/io/netty/handler/codec/http2/Http2ConnectionHandler.html

Các đoạn code dùng họ API Netty **4.1.x** và được trình bày để học protocol/lifecycle. Khi triển khai thật, phải đối chiếu bản Netty đang chạy, tích hợp retry/idempotency/timeout/stream-quota, kiểm thử GOAWAY trên parent thật và không dùng ví dụ dạy học thay thế QA chuyên môn, security review hoặc kiểm thử triển khai.

