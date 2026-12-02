# Giới hạn stream đồng thời và vòng đời stream

Trong module **`RUNTIME_NETWORK_ENGINE_NETTY`**, chúng ta xây dựng client/server mạng bất đồng bộ với Netty; hiểu `EventLoop`, `Channel`, pipeline handler, codec và transport TCP/UDP; đồng thời rèn kỹ năng quản lý `ByteBuf`, reference counting, backpressure, TLS và kiểm thử `EmbeddedChannel` mà không chặn event loop. Ở chương **HTTP/2 và mở rộng**, bài này tập trung vào hai câu hỏi gắn chặt nhau: **một kết nối HTTP/2 được phép có bao nhiêu stream đồng thời** và **mỗi stream chuyển trạng thái như thế nào từ lúc mở đến khi đóng**.

HTTP/2 cho phép nhiều request/response cùng chia sẻ một TCP connection bằng cách gắn các HTTP/2 frame với từng **stream ID**. Điều đó khắc phục hạn chế HTTP/1.1 phải xếp response theo thứ tự trên cùng connection, nhưng **không làm tài nguyên trở thành vô hạn**. Mỗi stream có trạng thái, headers, flow-control window, timer, request context và có thể giữ ByteBuf hoặc worker task. Server cần thông báo giới hạn stream đồng thời cho peer, client cần tuân thủ giới hạn đã được thông báo, và cả hai phải dọn sạch state khi stream đóng bình thường, bị reset, hết hạn hoặc connection nhận GOAWAY.

**Nguyên tắc cốt lõi:** `SETTINGS_MAX_CONCURRENT_STREAMS` giới hạn số stream **do peer khởi tạo và còn active theo HTTP/2**; nó không đồng nghĩa giới hạn số request queued trong ứng dụng, kích thước data, số TCP connections hay tổng memory. Phải kết hợp stream lifecycle với admission control, HTTP/2 flow control, deadline, bounded work và graceful shutdown.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt TCP connection, HTTP/2 stream và HTTP/2 frame; mô tả HTTP/2 multiplexing.
2. Nêu cách sử dụng stream ID, quyền khởi tạo stream, tính tăng dần và nguyên tắc không tái sử dụng ID.
3. Giải thích các trạng thái `idle`, `reserved`, `open`, `half-closed` và `closed`.
4. Nhận biết chuyển trạng thái qua HEADERS, DATA, END_STREAM, RST_STREAM và PUSH_PROMISE.
5. Phân biệt **END_STREAM một chiều** với **đóng hoàn toàn stream**.
6. Hiểu `SETTINGS_MAX_CONCURRENT_STREAMS`: chiều giới hạn, cách nhận cập nhật SETTINGS và hiệu lực với peer.
7. Thiết kế admission control không mở stream quá khả năng của peer/server.
8. Phân biệt concurrent-stream limit với connection/stream flow-control windows, header limits và frame-size limits.
9. Dùng `Http2FrameCodecBuilder` và `Http2MultiplexHandler` để tạo stream child Channel trong Netty.
10. Xử lý response streaming, reset, timeout, error và cleanup ByteBuf/worker đúng lifecycle.
11. Hiểu GOAWAY/last-stream-ID khi graceful shutdown, retry và reconnect.
12. Kiểm thử concurrency ceiling, HEADERS-only requests, DATA + trailing HEADERS, RST_STREAM và late callbacks.
13. Quan sát active streams, rejected streams, flow-control stalls, queue depth, direct memory và EventLoop lag.
14. Phân biệt protocol compliance với giới hạn tài nguyên ứng dụng ở môi trường production.

## 2. Từ HTTP/1.1 sang HTTP/2 multiplexing

HTTP/1.1 thường dùng một request và response theo thứ tự trên một TCP connection; pipelining vẫn yêu cầu responses không xen nhau. HTTP/2 chia nội dung thành các **binary frames** và gắn chúng với stream ID, nên các frame của nhiều stream có thể xen kẽ trên cùng connection mà receiver vẫn khôi phục được từng message.

```text
Một TCP connection chạy HTTP/2:

  HEADERS(stream=1, :path=/alpha)
  HEADERS(stream=3, :path=/beta)
  DATA(stream=1, "abc")
  HEADERS(stream=3, :status=200)
  DATA(stream=3, "quick", END_STREAM)
  DATA(stream=1, "def", END_STREAM)
  HEADERS(stream=1, :status=200, END_STREAM)

Thứ tự frame trên connection được bảo toàn như bytes TCP,
nhưng các stream 1 và 3 có logic request/response riêng.
```

Đây là timeline minh họa khái niệm; outbound headers/data của hai phía được xen theo hướng truyền thực tế. Không hiểu nó là một phía tự gửi cả request headers và response headers cho cùng stream.

Các điểm quan trọng:

- **Connection**: một TCP connection có một HTTP/2 session, connection-level settings và flow control.
- **Stream**: luồng trao đổi độc lập về state, ID, ordering và flow-control window trong connection.
- **Frame**: đơn vị binary protocol như HEADERS, DATA, SETTINGS, WINDOW_UPDATE, RST_STREAM, PING, GOAWAY.
- HTTP/2 giữ thứ tự DATA/HEADERS **trong từng stream**, nhưng cho phép multiplex giữa các stream.
- Một stream lỗi có thể bị reset mà không nhất thiết đóng toàn TCP connection; lỗi connection-level có thể ảnh hưởng mọi stream.
- HTTP/2 trên TCP vẫn chịu **TCP transport head-of-line blocking** khi packet TCP bị mất; multiplex không loại bỏ mọi dạng head-of-line blocking.

### Ví dụ xử lý song song

Server đang stream response video preview ở stream 1; một request metadata nhỏ tới stream 3. HTTP/2 cho phép server phát frame của stream 3 xen với stream 1, thay vì phải hoàn tất toàn bộ body stream 1 mới phát response stream 3. Tuy vậy, server vẫn phải giới hạn number of active streams và outbound pending bytes.

## 3. Stream ID: định danh duy nhất trong một connection

HTTP/2 stream ID là số nguyên **31-bit không dấu** ở phần stream identifier của frame header. ID 0 được dành cho connection-level frames/operations, không phải một HTTP request stream.

Quy tắc thông thường:

- Client khởi tạo stream dùng ID **lẻ**: 1, 3, 5, 7, ...
- Server-initiated streams theo cơ chế server push cổ điển dùng ID **chẵn**: 2, 4, 6, ...
- Stream ID mới phải **lớn hơn** các stream ID trước đó do cùng phía khởi tạo trên connection.
- Stream ID đã dùng không được sử dụng lại, kể cả sau khi stream đóng.
- ID là **local to connection**, không phải business operation ID hoặc authentication identity.
- Khi không còn ID hợp lệ để tạo stream mới, cần mở connection mới theo protocol/policy thay vì wrap ID.

```text
Connection X:
  client stream IDs: 1, 3, 5, 7...
  stream 1 closed
  next stream vẫn là 9, không quay lại 1

Connection Y sau reconnect:
  client stream ID có thể bắt đầu lại từ 1
  nhưng connection/session identity đã thay đổi.
```

Server push hiện ít dùng và bị nhiều client/hệ sinh thái hạn chế hoặc tắt. Vì vậy khi làm HTTP/2 REST/RPC, phần lớn streams là client-initiated IDs lẻ; không mặc định phát PUSH_PROMISE nếu protocol/browser không hỗ trợ.

### Stream ID không phải request ID nghiệp vụ

Một payment attempt ở stream 5 có thể bị reset rồi retry ở stream 7. Stream ID thay đổi, nhưng **idempotency key** của cùng thao tác nghiệp vụ phải được giữ nguyên nếu cần tránh double execution. Không xây business deduplication bằng stream ID đơn lẻ.

## 4. Các trạng thái của HTTP/2 stream

HTTP/2 định nghĩa state machine chuẩn với những trạng thái chính:

| Trạng thái | Ý nghĩa | Có được tính là active trong max-concurrent limit? |
|---|---|---|
| `idle` | Chưa mở/khởi tạo stream | Không |
| `reserved (local)` | Được reserve phía local cho push theo protocol | Không |
| `reserved (remote)` | Được peer reserve cho push | Không |
| `open` | Hai chiều đều còn có thể trao đổi frame dữ liệu hợp lệ | Có |
| `half-closed (local)` | Local đã kết thúc gửi, peer vẫn có thể gửi | Có |
| `half-closed (remote)` | Peer đã kết thúc gửi, local vẫn có thể gửi | Có |
| `closed` | Stream đã kết thúc cả hai chiều hoặc bị reset/đóng | Không |

Lưu ý rằng `half-closed` vẫn là **active stream** theo cách đếm concurrency của HTTP/2. Một request body đã hoàn tất không có nghĩa stream rời concurrency limit nếu response vẫn đang được gửi.

```mermaid
stateDiagram-v2
  [*] --> idle
  idle --> open: HEADERS without END_STREAM
  idle --> halfClosedRemote: inbound HEADERS + END_STREAM
  idle --> halfClosedLocal: outbound HEADERS + END_STREAM
  open --> halfClosedLocal: local sends END_STREAM
  open --> halfClosedRemote: peer sends END_STREAM
  halfClosedLocal --> closed: peer END_STREAM
  halfClosedRemote --> closed: local END_STREAM
  open --> closed: RST_STREAM / connection error
  halfClosedLocal --> closed: RST_STREAM / connection error
  halfClosedRemote --> closed: RST_STREAM / connection error
  closed --> [*]
```

Sơ đồ trên minh họa luồng request/response thông thường và **bỏ qua nhánh reserved do PUSH_PROMISE** để dễ đọc. Local/remote luôn tính theo endpoint đang nhìn state machine; trạng thái cùng một stream ở client/server có thể là local/remote đảo nhau.

## 5. HEADERS, DATA, END_STREAM: mở và đóng hai chiều

Ví dụ client gửi một GET không có request body:

```text
CLIENT                           SERVER
HEADERS(stream=1,
  :method=GET,
  :path=/items,
  END_STREAM=true)  ---------->
                                  half-closed(remote)
                    <----------   HEADERS(stream=1,
                                    :status=200)
                    <----------   DATA(stream=1, bytes)
                    <----------   DATA(stream=1,
                                    END_STREAM=true)
STREAM CLOSED                   STREAM CLOSED
```

Từ góc nhìn client, sau khi gửi HEADERS có END_STREAM, stream thường ở `half-closed(local)`: client không gửi thêm body, nhưng vẫn **đợi response**. Từ góc nhìn server, stream ở `half-closed(remote)`: request body đã kết thúc, server còn được gửi response.

### POST có request body

```text
Client -> Server:
  HEADERS(stream=3, :method=POST, :path=/upload)
  DATA(stream=3, "part A")
  DATA(stream=3, "part B", END_STREAM=true)

Server -> Client:
  HEADERS(stream=3, :status=201)
  DATA(stream=3, "created", END_STREAM=true)
```

Nếu request có trailing headers, bên gửi có thể đóng chiều của mình bằng một HEADERS frame cuối có END_STREAM. **Không kết thúc request chỉ vì nhìn thấy một DATA chunk nhỏ**; cần kiểm tra END_STREAM.

### END_STREAM không phải TCP FIN

- `END_STREAM` đóng một **chiều của một HTTP/2 stream**.
- `RST_STREAM` đóng stream theo nhánh reset.
- `GOAWAY` báo connection đang hoặc sẽ kết thúc theo HTTP/2.
- TCP FIN/RST ảnh hưởng toàn connection và mọi stream đang tồn tại.

HTTP/2 client có thể tiếp tục mở các stream khác trên cùng TCP connection sau khi stream 1 đóng, miễn connection còn cho phép và concurrency/GOAWAY policy không ngăn.

## 6. Stream bị reset: RST_STREAM khác HTTP status 4xx/5xx

HTTP response `:status=404` hoặc `:status=503` vẫn là **response hợp lệ ở application layer**; stream có thể được đóng bình thường bằng END_STREAM. Ngược lại, RST_STREAM là **HTTP/2 stream-control frame** để kết thúc stream trước khi complete toàn bộ exchange.

Một số error codes thường gặp:

| Error code | Ý nghĩa thường gặp | Diễn giải |
|---|---|---|
| `NO_ERROR` | Kết thúc/reset không gắn lỗi protocol nghiêm trọng | Không xác nhận business success |
| `CANCEL` | Sender không còn cần stream | Remote task có thể vẫn đang xử lý |
| `REFUSED_STREAM` | Stream bị từ chối trước khi được xử lý theo semantics protocol | Có thể liên quan đến retry an toàn nếu đúng contract |
| `ENHANCE_YOUR_CALM` | Endpoint muốn peer giảm tải | Không phải cơ chế rate-limit duy nhất |
| `FLOW_CONTROL_ERROR` | Vi phạm HTTP/2 flow control | Có thể ảnh hưởng stream hoặc connection tùy lỗi |
| `PROTOCOL_ERROR` | Vi phạm quy tắc HTTP/2 | Tùy phạm vi stream/connection error |
| `INTERNAL_ERROR` | Lỗi phía implementation | Không tự khẳng định request side effects chưa xảy ra |

Đừng đồng nhất `RST_STREAM(CANCEL)` với hủy transaction thành công. Nếu server đã ghi DB trước khi nhận reset, side effect có thể vẫn tồn tại. Tương tự, client nhận RST_STREAM không nên retry nghiệp vụ non-idempotent một cách mù quáng.

### Cleanup khi reset

Khi reset hoặc stream child Channel inactive, ứng dụng phải:

1. Ngừng phát data chunks mới cho stream đó.
2. Hủy scheduled timeout và worker work nếu hợp đồng cho phép.
3. Release ByteBuf/Http2DataFrame đang thuộc ownership của ứng dụng.
4. Hoàn tất/fail Promise của request tương ứng **một lần**.
5. Gỡ session/stream context khỏi registry.
6. Giảm application in-flight counter đúng một lần.
7. Không đóng parent TCP connection nếu chỉ một stream cần bị reset, trừ khi lỗi protocol/security ở cấp connection.

## 7. SETTINGS_MAX_CONCURRENT_STREAMS là gì?

`SETTINGS_MAX_CONCURRENT_STREAMS` là setting HTTP/2 mà **một endpoint thông báo cho peer** để giới hạn số stream **peer được phép khởi tạo và đang active đồng thời** trên connection.

Ví dụ:

```text
Server -> Client: SETTINGS_MAX_CONCURRENT_STREAMS = 100

Client được có tối đa 100 client-initiated active streams
trên connection đó, bao gồm:
  OPEN + HALF_CLOSED_LOCAL + HALF_CLOSED_REMOTE

Không tính:
  IDLE, RESERVED, CLOSED
```

Điểm cần nhớ:

- **Giới hạn có hướng.** Server quảng bá limit áp dụng cho client-initiated streams; client quảng bá limit của mình đối với peer-initiated streams, điển hình server push khi được hỗ trợ.
- **Đếm per connection**, không phải per process, per user, tổng requests queued hoặc tổng số client connections.
- Giá trị được trao đổi bằng **SETTINGS frame trên stream 0** và có **ACK** theo protocol.
- Peer phải tuân thủ giá trị được quảng bá, kể cả khi ứng dụng chưa có lỗi tài nguyên.
- Setting có thể được cập nhật trong vòng đời connection; endpoint cần xử lý giá trị mới.
- Khi nhận limit giảm xuống dưới số stream đang active, không giả định phải hủy tất cả stream cũ; thiết kế nên ngừng mở streams mới cho tới khi số active hạ xuống dưới limit hiệu lực.

### Đặt limit 100 có nghĩa tối đa 100 requests trên server?

**Không.** Ví dụ server cho 100 streams/connection nhưng có 2.000 TCP connections: tổng streams có thể lên tới hàng trăm nghìn nếu thiếu quota toàn dịch vụ. Server cần bổ sung maximum connections, per-user/per-IP active streams, bounded workers và memory limits.

Ngoài ra, một stream có thể giữ tài nguyên rất khác nhau: HEADERS-only GET nhanh so với download nhiều GiB và một server-streaming RPC kéo dài. Do đó count-only limit không thay thế byte/time/CPU quotas.

## 8. Default, hướng setting và thay đổi runtime

Ở mức HTTP/2 protocol, `SETTINGS_MAX_CONCURRENT_STREAMS` **không có giới hạn hữu hạn mặc định được áp đặt bởi một giá trị ban đầu trong specification** khi chưa nhận setting từ peer. Tuy nhiên, Netty, gateway, proxy, LB hay service có thể đặt default và policy riêng. Không suy từ spec rằng production server sẽ cho vô hạn streams.

| Thành phần | Ai kiểm soát? | Mục đích |
|---|---|---|
| Local HTTP/2 settings gửi peer | Chính endpoint local | Peer được phép mở bao nhiêu active streams vào local |
| Remote settings đã nhận | Endpoint bên kia | Local được phép mở bao nhiêu active streams hướng tới remote |
| Application admission limit | Ứng dụng | Hạn mức công việc đang xử lý (có thể nhỏ hơn peer limit) |
| Global/tenant quotas | Service/gateway | Chặn một user hoặc nhiều connections dùng quá tải |
| Stream timeout | Application | Ngăn stream giữ resource vô thời hạn |

### Update khi nhiều stream đang active

Giả sử server quảng bá 100 rồi giảm xuống 20 do overload, trong khi client đang có 60 streams active. Không nên tự reset 40 stream chỉ vì đã phát SETTINGS mới; phải kiểm tra semantics của setting và tránh tự tạo errors không cần thiết. Client tạm dừng tạo streams mới cho đến khi số active giảm đủ.

### Không coi SETTINGS ACK là application ACK

SETTINGS ACK xác nhận một SETTINGS frame được xử lý theo HTTP/2 control plane. Nó **không** xác nhận request stream đã được server tiếp nhận nghiệp vụ, response đã hoàn tất hay deadline được đáp ứng.

## 9. Ngưỡng stream đồng thời và tài nguyên thực tế

Xét server có:

```text
500 TCP connections
100 permitted active streams per connection
= tối đa lý thuyết 50.000 active streams

Mỗi stream giữ 32 KiB average state/pending bytes:
50.000 x 32 KiB ≈ 1.56 GiB
```

Đây chỉ là phép ước lượng minh họa; ByteBuf, flow-control windows, headers/HPACK, TLS, worker tasks, socket queues và phần mềm vận hành còn tiêu tốn thêm. Ngược lại, nếu mỗi request chỉ giữ vài trăm bytes, memory ít hơn. Vì vậy cần **đo per-stream state** thay vì dựa vào một con số "100 streams" như bảo đảm an toàn.

### Những giới hạn bổ sung quan trọng

| Giới hạn | Bảo vệ | Có thay SETTINGS_MAX_CONCURRENT_STREAMS không? |
|---|---|---|
| Max TCP connections | Số parent Channels | Không |
| Per-connection active streams | HTTP/2 stream concurrency | Chính setting này |
| Per-tenant/in-flight operations | Fairness và business load | Không |
| Header list size | Header memory/CPU | Không |
| DATA frame size | Kích thước một HTTP/2 DATA frame | Không |
| Stream flow-control window | DATA bytes in transit chưa được consume | Không |
| Connection flow-control window | Aggregate DATA qua streams | Không |
| Pending outbound bytes | Write queue pressure | Không |
| Worker queue capacity | CPU/DB/disk overload | Không |
| Deadline/idle timeout | Resource retention theo thời gian | Không |
| Max body size | Memory/storage/CPU tổng request | Không |

**Stream count, flow control và admission control là ba lớp khác nhau.** Đặt cả ba mới tránh được tình trạng một connection giữ quá nhiều công việc hoặc một stream duy nhất gửi body quá lớn.

## 10. Flow control độc lập với stream count

HTTP/2 có **flow control** cho DATA frames ở cả cấp stream và connection. Hai phía trao đổi cửa sổ thông qua SETTINGS và WINDOW_UPDATE. Không áp dụng flow control này cho HEADERS theo cách DATA window; header compression/size có các bảo vệ khác.

```text
Connection-level flow-control window
        |
        +-- stream 1: available DATA window
        +-- stream 3: available DATA window
        +-- stream 5: available DATA window

Một DATA frame cần còn credit ở cả stream và connection.
```

Ví dụ:

- Server cho phép 100 active streams.
- Stream 1 đang tải tệp 2 GiB nhưng bị client đọc chậm.
- Stream 3 chỉ gửi một response 1 KiB.
- Nếu ứng dụng quản lý đúng windows và outbound scheduling, stream 3 vẫn có cơ hội tiến triển, nhưng connection-level flow control và TCP congestion vẫn có thể là nút thắt.

Không tự giải thích `SETTINGS_INITIAL_WINDOW_SIZE=65535` là “max body 64 KiB”. Window là số DATA bytes có thể in flight trước khi nhận thêm WINDOW_UPDATE; nó **không phải tổng dung lượng body được phép**. Window có thể được replenished nhiều lần trong suốt vòng đời stream.

### Điểm dễ mắc lỗi trong Netty

Nếu handler giữ `Http2DataFrame` quá lâu hoặc không trả/release theo ownership contract, hệ thống có thể không cập nhật flow-control consumption đúng lúc, dẫn đến stall hoặc memory leak. Ngược lại, nếu đọc rất nhanh rồi đưa toàn bộ bytes vào unbounded business queue, HTTP/2 flow-control có thể được giải phóng quá sớm so với tốc độ sink.

Application backpressure nên gắn với **thời điểm tiêu thụ thực sự hoặc bounded handoff**, chứ không chỉ thời điểm `channelRead0` đã chạy.

## 11. Netty: parent Channel và stream child Channel

Trong Netty 4.1, một cách triển khai HTTP/2 dễ tư duy là kết hợp:

- `Http2FrameCodecBuilder`: tạo codec HTTP/2 ở **parent TCP Channel** để encode/decode HTTP/2 frames, quản lý stream state và SETTINGS.
- `Http2MultiplexHandler`: multiplex các HTTP/2 streams thành các **child stream Channels**.
- `Http2StreamChannel`: Channel logic đại diện cho một stream, không phải TCP socket mới.
- `ChannelInitializer` cho stream child: lắp handler riêng theo stream.
- `Http2HeadersFrame`, `Http2DataFrame`, `Http2ResetFrame`: message inbound/outbound tại stream pipeline.
- `Http2StreamFrameToHttpObjectCodec`: lựa chọn khi muốn chuyển đổi stream frames thành một số HTTP object abstractions, thay vì làm việc trực tiếp với Http2*Frame.
- `Http2StreamChannelBootstrap`: API client có thể dùng để mở outbound stream trên parent HTTP/2 connection đã hoạt động.

```mermaid
flowchart TB
    S["TCP Socket / Netty parent Channel"] --> F["Http2FrameCodec"]
    F --> M["Http2MultiplexHandler"]
    M --> A["Http2StreamChannel #1"]
    M --> B["Http2StreamChannel #3"]
    M --> C["Http2StreamChannel #5"]
    A --> HA["Stream handler A"]
    B --> HB["Stream handler B"]
    C --> HC["Stream handler C"]
    M -. "Connection SETTINGS / GOAWAY" .-> F
```

**Một stream child Channel không bằng một TCP connection**. Nhiều child Channels cùng dùng parent transport, bandwidth, connection flow-control window, EventLoop resources và TLS session. Một child lỗi/closed không đồng nghĩa parent TCP Channel sẽ đóng ngay.

### Tách state cấp parent và state cấp stream

| Cấp | Ví dụ state | Cleanup khi nào |
|---|---|---|
| Parent connection | TLS/ALPN, SETTINGS, GOAWAY, connection-level flow control, active stream registry | Parent Channel inactive |
| Child stream | Request method/path, body count, response writer, deadline, cancellation token, per-stream pending ByteBuf | Child stream closed/reset |
| Application/tenant | In-flight quota, DB concurrency, worker queue, retained memory budget | Khi request/task thật sự hoàn tất |
| Business operation | Idempotency key, transaction outcome | Theo domain policy, có thể tồn tại lâu hơn stream |

Khi `channelInactive` của stream child chạy, phải giải phóng state riêng stream. Khi parent Channel inactive, các stream liên quan cũng bị ảnh hưởng; không để Promise/worker của stream cũ tiếp tục gửi response lên parent đã đóng.

## 12. Ví dụ server HTTP/2 Netty: SETTINGS và handler per-stream

Ví dụ sau là **HTTP/2 cleartext prior knowledge (h2c prior knowledge)**, dùng cho lab trên loopback và Java 11+/Netty 4.1.x. Nó không có TLS hoặc HTTP/1.1 Upgrade handshake; client phải nói HTTP/2 ngay từ đầu. Đối với HTTPS production cần cấu hình `SslHandler` + ALPN để negotiate `h2` và xác thực certificate. **Không** dùng h2c public Internet chỉ vì demo đơn giản.

Server:

- Quảng bá `SETTINGS_MAX_CONCURRENT_STREAMS = 64` tới client.
- Mỗi inbound HTTP/2 stream có một handler riêng.
- Nhận `POST /count`; đếm tổng DATA bytes tăng dần với hard cap 1 MiB.
- Nhận request kết thúc bằng END_STREAM qua HEADERS/DATA/trailers.
- Trả response body nhỏ gồm byte count, rồi đóng chiều outbound bằng END_STREAM.
- Không aggregate toàn request body.
- Khi request vượt cap, gửi RST_STREAM ở stream đó mà không chủ động đóng parent connection.

### Mã đầy đủ: Http2ConcurrentStreamServerDemo

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;

import io.netty.handler.codec.http2.DefaultHttp2DataFrame;
import io.netty.handler.codec.http2.DefaultHttp2Headers;
import io.netty.handler.codec.http2.DefaultHttp2HeadersFrame;
import io.netty.handler.codec.http2.DefaultHttp2ResetFrame;
import io.netty.handler.codec.http2.Http2DataFrame;
import io.netty.handler.codec.http2.Http2Error;
import io.netty.handler.codec.http2.Http2FrameCodecBuilder;
import io.netty.handler.codec.http2.Http2Headers;
import io.netty.handler.codec.http2.Http2HeadersFrame;
import io.netty.handler.codec.http2.Http2MultiplexHandler;
import io.netty.handler.codec.http2.Http2ResetFrame;
import io.netty.handler.codec.http2.Http2Settings;
import io.netty.handler.codec.http2.Http2StreamFrame;

import java.nio.charset.StandardCharsets;

public final class Http2ConcurrentStreamServerDemo {
    private Http2ConcurrentStreamServerDemo() {}

    public static void main(String[] args) throws Exception {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();
        Channel listener = null;

        try {
            Http2Settings localSettings = new Http2Settings()
                .maxConcurrentStreams(64L)
                .maxHeaderListSize(16 * 1024L);

            ServerBootstrap server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("http2", Http2FrameCodecBuilder
                                .forServer()
                                .initialSettings(localSettings)
                                .build())
                            .addLast("multiplex",
                                new Http2MultiplexHandler(
                                    new ChannelInitializer<Channel>() {
                                        @Override
                                        protected void initChannel(
                                                Channel streamChannel) {
                                            streamChannel.pipeline().addLast(
                                                new CountingStreamHandler()
                                            );
                                        }
                                    }
                                )
                            );
                    }
                });

            // Port 8081, chỉ trên loopback; client dùng h2 prior knowledge.
            listener = server.bind("127.0.0.1", 8081)
                .sync() // Chỉ main chờ, không block EventLoop.
                .channel();

            System.out.println(
                "HTTP/2 h2c prior-knowledge: 127.0.0.1:8081"
            );

            listener.closeFuture().sync();
        } finally {
            if (listener != null) {
                listener.close().syncUninterruptibly();
            }
            workers.shutdownGracefully().syncUninterruptibly();
            boss.shutdownGracefully().syncUninterruptibly();
        }
    }

    public static final class CountingStreamHandler
            extends SimpleChannelInboundHandler<Http2StreamFrame> {

        private static final long MAX_BODY_BYTES = 1024L * 1024;

        private boolean headersSeen;
        private boolean terminal;
        private long receivedBytes;

        @Override
        protected void channelRead0(ChannelHandlerContext ctx,
                                    Http2StreamFrame frame) {
            if (terminal) {
                return;
            }

            if (frame instanceof Http2ResetFrame) {
                // Peer từ bỏ stream; không tiếp tục công việc cũ.
                terminal = true;
                return;
            }

            if (frame instanceof Http2HeadersFrame) {
                onHeaders(ctx, (Http2HeadersFrame) frame);
                return;
            }

            if (frame instanceof Http2DataFrame) {
                onData(ctx, (Http2DataFrame) frame);
            }
            // Base SimpleChannelInboundHandler auto-release DATA frame.
        }

        private void onHeaders(ChannelHandlerContext ctx,
                               Http2HeadersFrame frame) {
            if (!headersSeen) {
                headersSeen = true;
                Http2Headers headers = frame.headers();

                CharSequence method = headers.method();
                CharSequence path = headers.path();

                if (method == null || path == null ||
                        !"POST".contentEquals(method) ||
                        !"/count".contentEquals(path)) {
                    // Đây là policy demo: reset stream sai route.
                    reset(ctx, Http2Error.CANCEL);
                    return;
                }
            } else {
                // HEADERS tiếp theo có thể là trailing headers.
                // Demo chấp nhận trailers và không dùng chúng làm dữ liệu.
                // Production phải validate trailers/header size.
            }

            if (frame.isEndStream()) {
                replyAndFinish(ctx);
            }
        }

        private void onData(ChannelHandlerContext ctx,
                            Http2DataFrame frame) {
            if (!headersSeen) {
                reset(ctx, Http2Error.PROTOCOL_ERROR);
                return;
            }

            ByteBuf payload = frame.content();
            int bytes = payload.readableBytes();

            if (bytes > MAX_BODY_BYTES - receivedBytes) {
                reset(ctx, Http2Error.CANCEL);
                return;
            }

            receivedBytes += bytes;

            if (frame.isEndStream()) {
                replyAndFinish(ctx);
            }
        }

        private void replyAndFinish(ChannelHandlerContext ctx) {
            if (terminal) {
                return;
            }
            terminal = true;

            String content = "receivedBytes=" + receivedBytes + "\n";

            Http2Headers headers = new DefaultHttp2Headers()
                .status("200")
                .add("content-type", "text/plain; charset=utf-8");

            ctx.write(new DefaultHttp2HeadersFrame(
                headers, false
            ));

            ctx.writeAndFlush(new DefaultHttp2DataFrame(
                Unpooled.copiedBuffer(
                    content, StandardCharsets.UTF_8
                ),
                true // END_STREAM: response outbound đã xong.
            )).addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        private void reset(ChannelHandlerContext ctx, Http2Error error) {
            if (terminal) {
                return;
            }
            terminal = true;
            ctx.writeAndFlush(
                new DefaultHttp2ResetFrame(error)
            );
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            System.err.println("HTTP/2 stream error: " + cause);
            if (!terminal) {
                reset(ctx, Http2Error.INTERNAL_ERROR);
            }
            // Không đóng parent TCP Channel khi chỉ stream này lỗi.
        }
    }
}
```

Ở đây `CountingStreamHandler` xử lý body count trong EventLoop theo cách O(1) state và không giữ lại ByteBuf. `SimpleChannelInboundHandler<Http2StreamFrame>` auto-release các frame reference-counted nó tiêu thụ; ứng dụng **không gọi thêm `frame.release()`** trong `channelRead0`. Nếu chuyển frame/body cho worker, ownership phải thay đổi rõ ràng như các bài ByteBuf.

### Lưu ý về phạm vi code

Demo diễn giải **HTTP/2 stream lifecycle và settings**, chưa phải một production-grade HTTP server: chưa có TLS/ALPN, authentication, header/trailer validation đầy đủ, body/request deadline, global quota và graceful drain. Các policy reset/route là lựa chọn đơn giản để dễ quan sát state machine.

Code trên định nghĩa server h2c prior knowledge, không có HTTP/1.1 Upgrade path. Các class và method được minh họa cho Netty 4.1.x; khi chuyển sang phiên bản Netty khác cần đối chiếu API và test tương thích.

## 13. Chạy thử và quan sát nhiều streams

Nếu `curl` được build có hỗ trợ HTTP/2, thử:

```bash
curl --http2-prior-knowledge -i \
  -X POST --data-binary 'abcdef' \
  http://127.0.0.1:8081/count
```

Body hợp lệ:

```text
receivedBytes=6
```

Một số điểm quan sát:

- HTTP/2 headers dùng các pseudo-headers như `:method`, `:path`, `:scheme`, `:authority`.
- HTTP/2 DATA frames không đồng nghĩa với HTTP/1.1 `Transfer-Encoding: chunked`.
- Request có thể hoàn thành trên một HEADERS frame mang END_STREAM khi body rỗng.
- Server phản hồi bằng HEADERS `:status=200` rồi DATA có END_STREAM.
- Mỗi stream child handler giữ `receivedBytes` độc lập; 10 requests đồng thời không cộng vào cùng một biến.
- 64 là limit server **advertise per connection**; một lệnh curl đơn không chứng minh được behavior khi chạm trần.

Để kiểm tra thực sự concurrent streams, cần client giữ N stream cùng active trên **một parent HTTP/2 connection**, không phải chạy N process curl mỗi process mở connection riêng. Khi chạm limit, client phải ngừng mở stream mới hoặc đợi stream cũ đóng; test client phải đọc và tôn trọng SETTINGS phía server.

### HEADERS-only request

Một request `POST /count` với body rỗng có thể gửi HEADERS và END_STREAM cùng frame; handler sẽ gọi `replyAndFinish` với `receivedBytes=0`. Không đòi phải có ít nhất một `Http2DataFrame` mới được hoàn tất request.

### Trailing HEADERS

HTTP/2 có thể dùng trailing HEADERS để kết thúc request body. Với stream có trailing headers, code trên xử lý HEADERS lần thứ hai và nhận `isEndStream()`, nhưng không diễn giải trailers. Production cần validate field names, header list size và semantics của trailers.

## 14. Client mở outbound stream: tôn trọng remote SETTINGS

Ở phía client, trước khi mở request stream mới trên một parent HTTP/2 connection, phải tính đến:

1. Remote-advertised `SETTINGS_MAX_CONCURRENT_STREAMS`.
2. Trạng thái GOAWAY/draining của parent.
3. Quota của ứng dụng/tenant/operation.
4. Deadline còn lại và độ dài queue.
5. Khả năng nhận/ghi data theo flow-control windows.
6. Giới hạn bộ nhớ và in-flight ByteBuf đã được giữ.

Netty cung cấp `Http2StreamChannelBootstrap` để mở stream child. Dưới đây là **mẫu hướng dẫn**, giả định parent đã hoàn tất HTTP/2 setup và bộ giới hạn `admission` được triển khai riêng:

```java
// MINH HỌA: parent, admission và StreamResponseHandler
// là thành phần ứng dụng đã được khởi tạo.
if (!parent.isActive() || !admission.tryReserve()) {
    // Không block EventLoop; queue bounded/reject theo policy.
    rejectOrQueueRequest();
    return;
}

Http2StreamChannelBootstrap bootstrap =
    new Http2StreamChannelBootstrap(parent);

bootstrap.handler(new ChannelInitializer<Channel>() {
    @Override
    protected void initChannel(Channel streamChannel) {
        streamChannel.pipeline().addLast(
            new StreamResponseHandler(admission)
        );
    }
});

bootstrap.open().addListener(opened -> {
    if (!opened.isSuccess()) {
        admission.release();
        failRequest(opened.cause());
        return;
    }

    Http2StreamChannel stream = (Http2StreamChannel) opened.getNow();
    Http2Headers requestHeaders = new DefaultHttp2Headers()
        .method("GET")
        .path("/status")
        .scheme("https")
        .authority("service.example");

    stream.writeAndFlush(
        new DefaultHttp2HeadersFrame(requestHeaders, true)
    );
});
```

Các helper `admission.tryReserve`, `admission.release`, `rejectOrQueueRequest`, `failRequest` và `StreamResponseHandler` được ứng dụng định nghĩa; code này **chưa phải file Java độc lập có thể compile**. Client cần tự implement completion cleanup để `release` quota **đúng một lần** khi stream kết thúc hoặc bị reset, và timeout nếu open/request không thành công.

Địa chỉ/authority `service.example` chỉ minh họa HTTP/2 pseudo-headers. Với h2c prior knowledge trong lab, dùng scheme `http` và authority phù hợp endpoint thực; với HTTPS cần ALPN h2 và trust/certificate validation đúng.

### Không dùng Semaphore.acquire trên EventLoop

Sai:

```java
admissionSemaphore.acquire(); // BLOCKING, không dùng trên EventLoop.
openNewHttp2Stream();
```

Thay bằng non-blocking `tryAcquire()` hoặc một bounded pending queue, rồi resume khi stream inactive và có capacity. Không để một thread EventLoop ngủ/chờ cho tới khi stream khác kết thúc, vì chính EventLoop đó có thể cần xử lý DATA/END_STREAM để giải phóng slot.

## 15. Admission control có ít nhất ba lớp

**Lớp protocol:** Netty và HTTP/2 settings điều tiết peer-initiated active stream count.

**Lớp connection:** ứng dụng có thể đặt limit mềm nhỏ hơn limit protocol, ví dụ không quá 32 expensive streams trên một parent Channel, dù HTTP/2 cho phép 64.

**Lớp service:** tổng tasks/DB queries/bytes trên mọi connections có budget riêng để tránh mỗi connection đều dùng trọn limit.

```text
                         +------------------------+
Incoming HTTP/2 streams -> SETTINGS_MAX_CONCURRENT  |
                         +------------+-----------+
                                      |
                                      v
                        Per-connection app budget
                                      |
                                      v
                       Tenant / global in-flight cap
                                      |
                                      v
                           Bounded worker / sink
```

Không đẩy request vào một queue toàn service vô hạn chỉ vì đã giới hạn concurrent stream count. Queue cũng cần max items, max bytes, max waiting time, fairness policy, cancellation và khi đầy thì reject/fail nhanh.

### Khi capacity hết nên làm gì?

| Trường hợp | Ứng xử hợp lý |
|---|---|
| Client chưa mở stream | Queue bounded trước stream hoặc trả lỗi local |
| Server nhận stream vượt giới hạn protocol | HTTP/2 implementation xử lý theo error semantics của protocol |
| Server có stream hợp lệ nhưng business overload | Có thể trả `:status=429/503` hoặc reset theo policy |
| Streaming request quá lớn | Gửi lỗi application nếu có thể, sau đó ngăn tiếp tục đọc/đóng stream đúng semantics |
| Client đã nhận GOAWAY | Không mở stream mới trên parent draining |
| Request hết deadline khi chờ slot | Fail tại client, không mở stream đã hết hạn |

Đừng tùy tiện gửi `RST_STREAM(REFUSED_STREAM)` sau khi server **đã thực thi** nghiệp vụ có side effects rồi lại hứa client retry chắc chắn an toàn. Error semantics và idempotency phải phản ánh điểm xử lý thực tế.

### Fairness giữa streams

HTTP/2 stream priority thông tin từng có thay đổi theo thời gian/triển khai; ứng dụng không nên coi priority mặc định là bảo đảm fairness hoàn chỉnh. Có thể dùng per-tenant quotas, weighted work queues, hạn chế số stream CPU-heavy hoặc task schedulers riêng để tránh một nhóm request dài chiếm hết worker slots.

## 16. END_STREAM hai chiều và response streaming

Một request có thể kết thúc chiều client trước rất lâu so với response server:

```text
Client: HEADERS + END_STREAM -> gửi request xong
Server: HEADERS(:status=200)
        DATA(chunk1)
        DATA(chunk2)
        ...
        DATA(chunkN, END_STREAM=true)

Trong thời gian gửi response:
   client = half-closed(local)
   server = half-closed(remote)
   stream VẪN được tính active.
```

Đây là lý do đếm “request bodies còn nhận” khác đếm “HTTP/2 streams active”. Nếu chỉ giảm active counter khi client gửi END_STREAM, server có thể cho phép mở quá nhiều response streams đang chạy và gây outbound pressure.

### Một chiều stream dừng không đóng TCP connection

Response body có thể được server gửi theo nhiều `Http2DataFrame`. Khi server gửi END_STREAM và client đã gửi END_STREAM, stream chuyển `closed`; parent TCP connection vẫn có thể phục vụ streams khác.

Một `Http2DataFrame` có END_STREAM không nhất thiết chứa dữ liệu khác 0. Tương tự, HEADERS có END_STREAM có thể kết thúc request/response không có body.

### HTTP/2 không dùng Transfer-Encoding: chunked của HTTP/1.1

HTTP/2 DATA frames đã có length ở binary framing và END_STREAM flag. Đừng ghi HTTP/1.1 chunk markers `"5\\r\\nhello..."` vào DATA payload chỉ vì ứng dụng đang “stream”. Nếu cần phát dữ liệu theo phần, write nhiều DATA frames có flow-control management đúng; close chiều gửi bằng END_STREAM.

## 17. RST_STREAM, timeouts và hủy công việc bất đồng bộ

Mỗi stream có thể có deadline riêng, ví dụ:

- Header timeout.
- Request body idle/deadline.
- Business processing deadline.
- Response streaming/write deadline.

Một stream có thể hết hạn mà **không nên đóng parent connection** nếu các stream khác vẫn lành mạnh.

```text
stream 1: response 200 thành công
stream 3: deadline hết hạn -> RST_STREAM(CANCEL)
stream 5: đang streaming bình thường
parent TCP connection: tiếp tục active
```

### Mẫu timer per stream

```java
// PSEUDOCODE trong child stream handler:
ScheduledFuture<?> timeout = ctx.executor().schedule(
    () -> {
        if (!terminal) {
            terminal = true;
            cancelWorkerIfSafe();
            ctx.writeAndFlush(
                new DefaultHttp2ResetFrame(Http2Error.CANCEL)
            );
        }
    },
    5, TimeUnit.SECONDS
);
```

Nhớ cancel timer khi stream kết thúc bình thường hoặc child Channel inactive. Nếu timeout callback vẫn chạy sau completion, nó phải kiểm tra terminal state để tránh reset nhầm.

**RST_STREAM không rollback DB transaction**. Khi client cancel, server có thể đã commit; retry thao tác side-effecting cần idempotency key, operation status query và policy rõ ràng. HTTP/2 stream ID chỉ là correlation trong một connection, không phải business idempotency token.

### Callback đến muộn

Nếu worker hoàn tất sau khi stream bị reset/Channel inactive:

- Không gọi `writeAndFlush` trên child stream đã closed.
- Release mọi ByteBuf output nếu chưa bàn giao.
- Không complete Promise lần thứ hai.
- Không giữ reference tới Channel/request context vô thời hạn.
- Không cho worker thread tự sửa state trên EventLoop nếu state không thread-safe.

Dùng token/generation/per-stream owner executor và `trySuccess`/`tryFailure` khi cần xử lý race.

## 18. GOAWAY và graceful shutdown

`GOAWAY` là connection-level frame để báo peer rằng endpoint đang dừng nhận streams mới trên connection này. Nó **không** giống `RST_STREAM` của một stream và không nhất thiết đóng TCP socket ngay.

GOAWAY có `lastStreamId` chỉ ra stream ID cao nhất từ peer mà endpoint có thể đã xử lý hoặc dự kiến xử lý theo semantics protocol. Client phải phân biệt:

- Streams có ID **lớn hơn** `lastStreamId`: peer nói rằng các streams đó chưa được xử lý; có thể thử lại trên connection khác theo protocol/application semantics.
- Streams có ID **không lớn hơn** `lastStreamId`: **không thể kết luận** đã hay chưa có side effect chỉ từ GOAWAY; cần xử lý outcome unknown, idempotency hoặc query trạng thái.
- Không mở streams mới trên connection đã GOAWAY.
- Đợi các streams đang cho phép tiếp tục hoàn tất trong **grace period bounded**, sau đó đóng connection nếu deadline hết.

### Hai giai đoạn graceful drain

Một chiến lược thường gặp:

```text
RUNNING
   |
   +-- stop admitting new application requests
   |
   v
DRAINING
   | send GOAWAY theo API/protocol
   | không mở streams mới
   | chờ active streams hoàn tất, tối đa drainTimeout
   |
   v
CLOSING
   | reset/abort streams còn lại khi deadline hết
   | close parent TCP Channel
   | shutdown EventLoopGroup sau khi Channels đóng
```

Một số triển khai HTTP/2 dùng nhiều hơn một GOAWAY để giảm race khi bắt đầu drain. Không tự giả định `Channel.close()` ngay sau GOAWAY là graceful: nó có thể làm rớt streams đang phục vụ.

Netty `Http2ConnectionHandler` có các API grace handling/GOAWAY và frame codec hỗ trợ cơ chế này; cách cấu hình/lifecycle phụ thuộc Netty version và kiến trúc frame codec. Nên chọn API đúng của phiên bản đã chốt và kiểm thử client retry/drain trên mạng thật thay vì gửi bytes GOAWAY thủ công.

## 19. Application stream budget riêng với SETTINGS

Server không nên cho mọi business handler xử lý hết 64 streams chỉ vì đã quảng bá limit 64. Một số routes nhẹ như `GET /health` dùng rất ít tài nguyên, còn `GET /report` có thể giữ database cursor, `POST /upload` giữ disk write tasks và `POST /payment` có transaction cần idempotency.

Có thể đặt các tầng:

```text
Protocol limit: SETTINGS_MAX_CONCURRENT_STREAMS = 64
Application per-connection cap: 32 expensive streams
Tenant cap: 80 expensive requests trên mọi connections
Global cap: bounded database/CPU workers, queue, pending bytes
```

Ví dụ một `StreamBudget` được chia sẻ giữa các child stream handlers **trên một parent connection**:

```java
// Chỉ gọi trong EventLoop sở hữu parent/child Channels.
public final class StreamBudget {
    private final int maximum;
    private int active;

    public StreamBudget(int maximum) {
        if (maximum <= 0) {
            throw new IllegalArgumentException("maximum");
        }
        this.maximum = maximum;
    }

    public boolean tryAcquire() {
        if (active >= maximum) {
            return false;
        }
        active++;
        return true;
    }

    public void release() {
        if (active <= 0) {
            throw new IllegalStateException("double release");
        }
        active--;
    }

    public int active() {
        return active;
    }
}
```

`StreamBudget` ở đây **thread-confined**, không phải global thread-safe counter. Nếu chia sẻ quota trên nhiều EventLoops, dùng atomic/coordinator phù hợp. Reserve một lần khi stream được nhận và release một lần tại stream terminal lifecycle.

### Admission guard ở child Channel

```java
// Mẫu thiết kế; bổ sung import Netty tương ứng khi tích hợp.
public final class AdmissionGuard
        extends ChannelInboundHandlerAdapter {

    private final StreamBudget budget;
    private boolean acquired;

    public AdmissionGuard(StreamBudget budget) {
        this.budget = budget;
    }

    @Override
    public void channelActive(ChannelHandlerContext ctx) {
        if (!budget.tryAcquire()) {
            // Chỉ được dùng REFUSED_STREAM nếu chưa xử lý side effect.
            ctx.writeAndFlush(
                new DefaultHttp2ResetFrame(Http2Error.REFUSED_STREAM)
            );
            return;
        }

        acquired = true;
        ctx.fireChannelActive();
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        if (acquired) {
            acquired = false;
            budget.release();
        }
        ctx.fireChannelInactive();
    }
}
```

Đây là mẫu lý giải admission, không phải công thức cho mọi phiên bản Netty: cần kiểm thử thời điểm child stream được gắn stream ID và khả năng phát RST từ lifecycle callback. Với trường hợp business đã bắt đầu chạy, phải dùng error semantics phản ánh đúng thực tế; không gửi REFUSED_STREAM rồi giả định retry luôn an toàn.

**Không release slot ngay khi nhận request END_STREAM.** Khi server vẫn đang stream response, HTTP/2 stream còn active. Dùng `channelInactive` hoặc stream state transition chính xác để giải phóng slot.

## 20. Threading và ByteBuf ownership trong multiplexing

Child stream Channels chia sẻ parent transport và thường cùng EventLoop, nhưng worker tasks bất đồng bộ vẫn có thể đến muộn hoặc giữ buffer.

Nguyên tắc:

1. Không gọi `Thread.sleep()`, `Future.sync()` hay blocking JDBC/filesystem trong EventLoop.
2. Parser/validator nhanh có thể chạy trong stream handler; CPU/IO-heavy work cần bounded executor.
3. `Http2DataFrame` có content `ByteBuf` reference-counted; `SimpleChannelInboundHandler` thường auto-release input sau callback.
4. Nếu worker cần body bytes sau callback, copy/retain và chỉ release đúng một lần ở owner mới.
5. Worker completion quay về `ctx.executor()` để kiểm tra stream state; không sửa mutable stream state đồng thời từ worker.
6. Khi reset/timeout/connection close, cancel task nếu an toàn, giải phóng bytes pending và không write trên child closed.
7. Không tạo worker queue vô hạn dù HTTP/2 flow-control đã kích hoạt.

Mẫu bàn giao body chunk sang worker, **pseudocode chưa hoàn chỉnh**:

```java
ByteBuf owned = dataFrame.content().retainedDuplicate();

try {
    worker.execute(() -> {
        try {
            processChunk(owned);
        } finally {
            owned.release();
        }

        ctx.executor().execute(() -> {
            if (ctx.channel().isActive() && !terminal) {
                onChunkCommitted();
            }
        });
    });
} catch (RejectedExecutionException rejected) {
    owned.release();
    resetStreamForOverload(ctx);
}
```

Các helper `processChunk`, `onChunkCommitted`, `resetStreamForOverload` và executor `worker` do ứng dụng cung cấp. Production phải thêm một writer tuần tự theo stream, bounded pending bytes, xử lý worker/Channel shutdown races và cleanup nếu dispatch kết quả về EventLoop thất bại.

### Flow-control credit khác business completion

Flow-control DATA được HTTP/2 codec và `Http2MultiplexHandler` quản lý theo contract Netty. Không tự phát WINDOW_UPDATE theo mỗi ByteBuf nếu đang dùng high-level API mà không xác định rõ cơ chế tiêu thụ byte. Nếu giải phóng inbound frame nhưng giữ bản copy trong queue chưa xử lý, flow-control có thể cho phép peer gửi tiếp trong khi memory queue vẫn tăng.

Thiết kế đúng cần **quota in-flight bytes và bounded handoff**, có thể kết hợp pause/resume child Channel reads; không giả định `AUTO_READ=false` là hard cap vì decoder/parent đã có bytes đang chờ.

## 21. Half-closed streams, deadlines và state còn tồn tại

Một stream `half-closed(remote)` vẫn có thể đợi database hoặc phát response trong nhiều phút. Nó vẫn chiếm:

- HTTP/2 active stream slot.
- Request trace, principal và context.
- Scheduled timeout, Promise/Future và cancellation token.
- DB cursor/file descriptor hoặc worker task.
- Outbound chunks, headers và queue bytes.
- Một phần connection/stream flow-control management.

Nên có deadline riêng cho request body, business processing và response. Giới hạn stream lifetime còn giúp ngăn peer giữ hàng trăm streams ở trạng thái open/half-closed bằng cách gửi rất ít DATA.

Gửi HEADERS `:status=200` **chưa đóng response** nếu END_STREAM không được set. Một server viết headers rồi quên body end marker sẽ khiến client tiếp tục đợi, giữ slot và gây resource leak.

### Local timeout và remote cancellation

Khi stream riêng hết hạn, có thể gửi `RST_STREAM(CANCEL)` và hủy worker theo chính sách; không cần đóng parent connection nếu các stream còn lại vẫn hợp lệ. Nhưng RST_STREAM **không rollback DB transaction**. Với side effects, sử dụng operation ID/idempotency key và cơ chế query trạng thái khi outcome chưa chắc chắn.

### Callback đến muộn sau reset

Worker có thể hoàn tất sau khi child Channel inactive. Khi đó:

- Không viết thêm HEADERS/DATA lên closed stream.
- Release outbound ByteBuf nếu chưa bàn giao cho pipeline.
- Không complete Promise hai lần.
- Trả application in-flight quota đúng một lần.
- Không giữ reference Channel/trace object lâu sau khi stream kết thúc.

## 22. Kiểm thử stream handler bằng EmbeddedChannel

`EmbeddedChannel` phù hợp để cấp trực tiếp `Http2HeadersFrame`/`Http2DataFrame` cho một business stream handler. Nó kiểm tra state machine và ByteBuf ownership, **không** tự kiểm tra SETTINGS hoặc tạo stream ID thật.

Để test handler của mục 12 từ class riêng, đổi modifier nested class trong demo thành `public static final class CountingStreamHandler` (hoặc đặt test trong cùng class).

```java
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http2.DefaultHttp2DataFrame;
import io.netty.handler.codec.http2.DefaultHttp2Headers;
import io.netty.handler.codec.http2.DefaultHttp2HeadersFrame;
import io.netty.handler.codec.http2.Http2DataFrame;
import io.netty.handler.codec.http2.Http2HeadersFrame;
import io.netty.util.ReferenceCountUtil;

import java.nio.charset.StandardCharsets;

public final class Http2StreamHandlerEmbeddedCheck {
    private Http2StreamHandlerEmbeddedCheck() {}

    public static void main(String[] args) {
        EmbeddedChannel stream = new EmbeddedChannel(
            new Http2ConcurrentStreamServerDemo.CountingStreamHandler()
        );

        Object outHeaders = null;
        Object outData = null;

        try {
            stream.writeInbound(new DefaultHttp2HeadersFrame(
                new DefaultHttp2Headers()
                    .method("POST")
                    .path("/count"),
                false
            ));

            stream.writeInbound(new DefaultHttp2DataFrame(
                Unpooled.copiedBuffer(
                    "abc", StandardCharsets.UTF_8
                ), false
            ));

            stream.writeInbound(new DefaultHttp2DataFrame(
                Unpooled.copiedBuffer(
                    "de", StandardCharsets.UTF_8
                ), true
            ));

            outHeaders = stream.readOutbound();
            outData = stream.readOutbound();

            if (!(outHeaders instanceof Http2HeadersFrame) ||
                    !(outData instanceof Http2DataFrame)) {
                throw new AssertionError(
                    "Expected HTTP/2 HEADERS + DATA response"
                );
            }

            Http2HeadersFrame h = (Http2HeadersFrame) outHeaders;
            Http2DataFrame d = (Http2DataFrame) outData;

            if (h.headers().status() == null ||
                    !"200".contentEquals(h.headers().status()) ||
                    !d.isEndStream() ||
                    !"receivedBytes=5\n".equals(
                        d.content().toString(StandardCharsets.UTF_8)
                    )) {
                throw new AssertionError("Unexpected stream response");
            }

            System.out.println("HTTP/2 stream handler test OK");
        } finally {
            ReferenceCountUtil.release(outHeaders);
            ReferenceCountUtil.release(outData);
            stream.finishAndReleaseAll();
        }
    }
}
```

Test này xác minh hai DATA frames có tổng 5 byte và server phát HEADERS `:status=200` rồi DATA END_STREAM. Có thể mở rộng với:

- HEADERS có END_STREAM nhưng không có DATA: kết quả phải `receivedBytes=0`.
- Trailing HEADERS có END_STREAM sau DATA.
- Body vượt 1 MiB: handler phát RST_STREAM, không phát response 200.
- RST_STREAM từ peer trước khi response hoàn tất.
- Hai handler EmbeddedChannel độc lập có hai byte counters riêng.

Vì không có `Http2FrameCodec`/`Http2MultiplexHandler` trong test này, **không suy ra** stream ID, flow-control, SETTINGS và GOAWAY hoạt động đúng trên network.

## 23. Kiểm thử giới hạn 64 streams trên một connection thật

`EmbeddedChannel` ở mục trước không đủ chứng minh server thực thi `SETTINGS_MAX_CONCURRENT_STREAMS=64`. Cần một HTTP/2 client có thể mở nhiều streams **trên cùng một parent TCP connection**, nhận SETTINGS và giữ streams active theo ý muốn.

Một quy trình:

1. Mở parent TCP/TLS hoặc h2c connection, hoàn tất preface/SETTINGS handshake.
2. Xác nhận client đọc SETTINGS do server quảng bá với max concurrent = 64.
3. Mở 64 request streams với HEADERS **chưa có END_STREAM** và chưa gửi DATA, để các stream còn active.
4. Thử tạo stream thứ 65. Client tuân thủ protocol sẽ trì hoãn/reject hoặc queue; nếu cố tình vượt limit, server/codec phải xử lý bằng HTTP/2 error semantics.
5. Kết thúc request của một stream, cho response END_STREAM, xác minh active count giảm.
6. Mở stream mới, kiểm tra stream ID luôn tăng, **không tái sử dụng ID đã đóng**.
7. Giảm remote-advertised limit trong lúc còn streams active; client không mở thêm cho đến khi đủ slots.
8. Gửi GOAWAY trong khi còn active streams; verify drain, retry và last-stream-ID policy.

**Sai lầm test phổ biến:** chạy 65 process `curl` riêng. Chúng có thể mở **65 TCP connections**, mỗi connection chỉ có một HTTP/2 stream, nên không kiểm tra giới hạn per-connection.

### Không giữ stream mãi trong test

Một client có thể gửi HEADERS nhưng không END_STREAM để giữ stream open, song server production nên có request-body timeout. Test cần có bounded deadline và đóng cleanly để tránh để lại resource sau test.

## 24. Ma trận kiểm thử vòng đời stream

| Kịch bản | Điều cần xác minh |
|---|---|
| HEADERS có END_STREAM | Request không có DATA vẫn hoàn tất đúng |
| HEADERS không END_STREAM rồi DATA cuối | Tổng bytes/logic đúng, chuyển sang half-closed |
| HEADERS + DATA + trailing HEADERS END_STREAM | Parser kết thúc khi trailers đến |
| Response HEADERS không END_STREAM | Stream chưa kết thúc; producer vẫn còn trách nhiệm gửi body |
| Response DATA END_STREAM | Đóng chiều outbound, full close khi hai chiều hoàn tất |
| Peer gửi RST_STREAM(CANCEL) | Hủy/dọn state per-stream, không đóng parent |
| Local timeout gửi RST_STREAM | Không write tiếp trên child đã terminal |
| Worker hoàn tất sau stream close | Drop kết quả; không rò ByteBuf |
| Stream ID không hợp lệ/reuse | Codec reject và không ghép nhầm state |
| Mở vượt MAX_CONCURRENT_STREAMS | Không vượt limit; protocol error policy rõ |
| SETTINGS cập nhật khi đang active | Admission policy theo giá trị mới |
| Slow receiver | Outbound queue bounded, không OOM |
| Slow sender | Request deadline/body idle policy |
| Body vượt max bytes | Stream reset hoặc HTTP error theo policy |
| Nhiều HEADERS/CONTINUATION lớn | Header list/HPACK protection |
| Rapid stream reset | Rate limit/churn budget, cleanup không leak |
| Parent channel inactive | Mọi child stream/pending tasks cleanup |
| GOAWAY trong khi có requests | Không mở stream mới; drain và retry đúng |
| Nhiều connections mỗi cái sát limit | Global/tenant cap vẫn hoạt động |
| TLS ALPN h2 negotiation | Chỉ bật HTTP/2 trên kết nối đã negotiate đúng |

### Test phải xem cả phía client lẫn server

Client cho biết stream đã open/close, server cho biết state sau khi decode. Do network latency, tại một thời điểm ngắn hai phía có thể quan sát số active khác nhau do frame chưa được nhận; không đòi metric tức thời hai bên bằng nhau tuyệt đối.

## 25. HTTP/2 abuse: mở/reset stream nhanh và header flood

Multiplexing tiết kiệm connection overhead nhưng tạo thêm bề mặt resource exhaustion. Peer có thể liên tục mở stream rồi gửi RST_STREAM rất nhanh: tại mọi thời điểm số active streams thấp, nhưng server vẫn mất CPU để parse headers, allocate state và cleanup.

Các loại abuse:

- **Rapid reset:** tạo/hủy liên tục để gây CPU/allocator load.
- **Header flood:** HEADERS/CONTINUATION lớn hoặc số header fields bất thường.
- **HPACK pressure:** giải nén dynamic header table và header list size bị lạm dụng.
- **Slow-body streams:** giữ stream open với ít DATA để chiếm slot.
- **Large response consumers:** nhiều stream download chậm khiến outbound pending bytes tăng.
- **Stream churn:** tỷ lệ stream opens/closes cao, gây pressure GC và metrics.
- **Many connections:** peer có thể tuân thủ per-connection limit nhưng vượt quota tổng.
- **Connection/stream window abuse:** cấu hình không cân đối khiến DATA bị stall hoặc memory tăng.
- **Stream ID exhaustion:** ứng dụng cố reuse/wrap ID không đúng.
- **Unauthenticated requests:** stream ID hợp lệ nhưng request không có quyền.

Biện pháp:

1. Quảng bá `SETTINGS_MAX_CONCURRENT_STREAMS` hợp lý.
2. Giới hạn tốc độ tạo và reset streams, không chỉ active count.
3. Giới hạn header list size và HPACK resources; reject malformed/oversized headers.
4. Đặt quotas per-connection, per-user/tenant và global.
5. Giới hạn deadline, in-flight bodies, worker queue và pending response bytes.
6. Không allocate expensive business context trước authentication/admission.
7. Dùng bounded queues + per-route budgets và correct cancellation cleanup.
8. Chọn window/frame settings theo workload, không dùng giá trị lớn chỉ để benchmark đẹp.
9. Theo dõi rapid reset/churn và vá các bản Netty/HTTP/2 stack theo chính sách bảo mật.
10. Không lộ secret/payload trong log hoặc metric labels cardinality cao.

HTTP/2 SETTINGS không phải firewall, authentication hay guarantee chống DoS. Chúng là một lớp điều tiết của protocol.

## 26. Quan sát và đo concurrency

Một dashboard HTTP/2 hữu ích cần phân biệt số connection, số stream active và số business operations còn thực sự xử lý:

| Metric | Ý nghĩa |
|---|---|
| Active parent HTTP/2 connections | Quy mô TCP/TLS sessions |
| Active streams / connection | Mức sử dụng SETTINGS limit |
| Peak active streams | Tìm burst vượt dự kiến |
| Active half-closed streams | Phát hiện response/body giữ lâu |
| Streams opened/closed/reset per second | Tốc độ churn, rapid reset |
| Stream lifetime p50/p95/p99 | Theo dõi requests kéo dài |
| Header decode failures / size violations | Input abuse hoặc client bug |
| Flow-control blocked time | Window stalls |
| Connection and stream window levels | Hiểu pressure DATA |
| Outbound pending bytes | Slow consumers/backpressure |
| Pending application admissions | Queue depth/timeout |
| Worker active/queued/rejected | Quá tải CPU/DB/file sink |
| Deadline exceeded / canceled streams | Phân biệt timeout và client cancel |
| GOAWAY sent/received | Drain/reconnect |
| Parent close with active children | Loss/cancellation impact |
| Direct/heap allocations and RSS | Memory/per-stream footprint |
| EventLoop lag | Phát hiện blocking code |

Không dùng mỗi stream ID hay request ID làm **metric label**, vì cardinality cực lớn; đặt chúng trong log/tracing đã sampling và giới hạn retention. Khi debug, correlating key nên bao gồm parent connection/session + stream ID + business trace ID.

### Active-stream gauge khác completed-request counter

Một stream có thể mở rất lâu và phát response liên tục. Completed requests per second cao không chứng minh active streams thấp; và active streams thấp cũng không chứng minh CPU thấp nếu attacker rapid-reset streams. Đo **concurrency và churn rate cùng lúc**.

## 27. Tuning: chọn giới hạn stream và windows như thế nào?

Không có một giá trị `MAX_CONCURRENT_STREAMS` lý tưởng cho mọi hệ thống. Có thể bắt đầu từ một budget conservative (ví dụ 32–100 streams/connection tùy workload) rồi điều chỉnh bằng benchmark, chứ không mặc định “càng lớn càng nhanh”.

Một tiến trình tuning có kiểm soát:

1. Phân loại requests: HEADERS-only, small body, large upload, long-lived streaming, CPU-heavy, DB-heavy.
2. Đo per-stream memory và số tasks/bytes in flight.
3. Xác định số parent connections và phân bố clients/tenants.
4. Đặt per-connection stream limit và per-tenant/global business limits.
5. Đo latency p50/p95/p99, queue length, reset/error rate, GC và EventLoop lag.
6. Thử các giá trị settings khác nhau dưới cùng workload.
7. Kiểm tra slow client và reset-heavy workloads, không chỉ client nhanh.
8. Kiểm tra flow-control window, outbound bytes và socket/TLS pressure khi tăng stream count.
9. Xác định policy giảm limit runtime và graceful drain.
10. Khóa những limit được duyệt, alert khi saturation cao, rollback nếu có overload.

### Window lớn có luôn tốt?

Không. Flow-control window lớn có thể giúp đường truyền bandwidth-delay product cao, nhưng cho phép nhiều DATA bytes in flight hơn, tăng memory exposure nếu application sink không theo kịp. Giảm window quá nhỏ có thể làm throughput giảm vì cần WINDOW_UPDATE thường xuyên. Tuning phải xem **connection-level và per-stream windows cùng lúc**, không chỉ một tham số.

## 28. Anti-pattern thường gặp

| Anti-pattern | Hậu quả | Cách sửa |
|---|---|---|
| Coi một HTTP/2 stream là một TCP socket | Cleanup/ownership nhầm cấp | Phân biệt parent và child Channels |
| Giải phóng slot ngay khi request END_STREAM | Response vẫn đang active nhưng counter đã giảm | Giữ đến stream closed/terminal đúng |
| Xem `SETTINGS_MAX_CONCURRENT_STREAMS` là global cap | Nhiều connections vẫn quá tải | Per-tenant/global admission |
| Gọi `Semaphore.acquire()` trong EventLoop | Deadlock/starvation | Non-blocking acquire + bounded queue |
| Mở stream khi GOAWAY/draining | Request bị từ chối/mất | Chọn connection mới, drain policy |
| Reuse stream ID sau close | PROTOCOL_ERROR | ID tăng đơn điệu, không reuse |
| Coi HTTP2 stream ID là idempotency key | Retry side effects bị lặp | Business operation ID riêng |
| Nghĩ END_STREAM đóng cả connection | Đóng các stream lành mạnh khác | Hiểu half-closed vs closed |
| Gửi HEADERS 200 rồi quên END_STREAM | Client đợi mãi, active stream leak | DATA/HEADERS cuối có END_STREAM |
| Đóng TCP parent chỉ vì một stream reset | Mất mọi streams khác | Reset child stream đúng phạm vi |
| Coi RST_STREAM(CANCEL) là DB rollback | Side effects vẫn có thể xảy ra | Transaction/idempotency semantics |
| Giữ DATA frames qua async callback không retain | Use-after-release | Ownership rõ, copy/retain |
| Release ByteBuf hai lần | IllegalReferenceCountException | Theo base handler contract |
| Dùng queue worker vô hạn | Memory tăng dù windows hoạt động | Bounded queue/in-flight byte quota |
| Tăng windows vô hạn để tăng throughput | Buffer/flow-control pressure | Benchmark có memory budget |
| Chỉ giới hạn active count mà không rate-limit opens | Rapid-reset CPU DoS | Stream create/reset rate budget |
| Quên cleanup deadline/timer khi child inactive | Timer/Promise leak | Terminal cleanup một lần |
| Worker viết response sau stream close | Unexpected write failure/leak | Callback về EventLoop, check state |
| Nghĩ EmbeddedChannel test server handler đủ test SETTINGS | Không có HTTP/2 connection/frame codec | Integration test one parent N streams |
| Gửi HTTP/1.1 chunked markers trong HTTP/2 DATA | Payload sai | Sử dụng DATA + END_STREAM |
| Dùng h2c public Internet như production TLS | Lộ dữ liệu/không xác thực | TLS + ALPN h2 |
| Dùng PUSH_PROMISE khi client không hỗ trợ | Protocol failures | Feature negotiation, tránh push mặc định |

## 29. Bài tập thực hành

### Bài A — Vẽ stream state machine

Với GET không body, POST có hai DATA frames và POST có trailing HEADERS, xác định trạng thái `open`/`half-closed(local)`/`half-closed(remote)`/`closed` từ góc nhìn client và server tại từng mốc.

### Bài B — Max concurrent 3 trên một connection

Thay `SETTINGS_MAX_CONCURRENT_STREAMS` thành 3. Dùng một Netty HTTP/2 client mở ba streams chưa END_STREAM rồi thử stream thứ tư. Quan sát behavior và verify stream ID tăng liên tục sau khi stream cũ đóng.

### Bài C — Half-closed vẫn active

Cho server phát response body trong 10 giây sau khi client HEADERS+END_STREAM. Đếm active streams theo lifecycle; chứng minh không được giảm counter chỉ vì client đã gửi hết request.

### Bài D — Client admission không blocking

Viết một bounded queue 10 entries và non-blocking capacity limiter 3 streams. Khi một stream đóng, drain đúng một queued request nếu deadline chưa hết. Không dùng `sync()`/`await()` trong EventLoop.

### Bài E — RST_STREAM và worker đến muộn

Tạo worker delay trong test có scheduler kiểm soát; gửi RST_STREAM trước khi worker hoàn tất. Xác minh không có outbound DATA sau reset, không rò ByteBuf và quota được trả một lần.

### Bài F — Flow-control vs body size

Cho phép stream window 64 KiB nhưng gửi request body 1 MiB theo nhiều DATA frames; chứng minh window có thể được bổ sung và **không** phải max body size. Sau đó thêm application body cap 512 KiB.

### Bài G — SETTINGS update runtime

Client đang có 20 active streams, server giảm setting từ 64 xuống 10. Kiểm tra client không mở streams mới cho đến khi active giảm dưới limit mới, trong khi các streams hợp lệ đã mở tiếp tục được xử lý.

### Bài H — Graceful GOAWAY

Server nhận SIGTERM trong khi có 5 streams đang active. Thực hiện draining với deadline, không mở stream mới, cho streams cũ hoàn tất, sau đó close parent. Ghi nhận last-stream-ID và xác định streams nào có thể retry an toàn theo operation semantics.

### Bài I — Rapid reset và stream churn

Trong môi trường lab được phép, mở/reset streams nhanh theo tốc độ có giới hạn và đo CPU, allocations, active stream count, reset rate, GC và EventLoop lag. Thêm rate limit riêng cho stream creation/reset; không tạo traffic vô hạn hoặc tấn công môi trường không được phép.

### Bài J — Header limits và HPACK

Thử request có nhiều headers/long values. Kiểm tra `maxHeaderListSize` và error handling trong frame codec. So sánh kích thước HPACK trên wire với memory sau giải nén headers.

### Bài K — Một StreamBudget per parent

Tạo hai parent HTTP/2 connections, mỗi parent có budget 3. Đếm 6 active streams hợp lệ nhưng thêm global tenant budget 4; verify hai connections không vượt tenant cap.

### Bài L — EmbeddedChannel

Chạy `Http2StreamHandlerEmbeddedCheck`, thêm test HEADERS+END_STREAM không body và DATA vượt 1 MiB. Đảm bảo outbound frames có thứ tự, END_STREAM đúng và test release mọi frame lấy từ outbound.

## 30. Câu hỏi tự kiểm tra

1. **Một TCP HTTP/2 connection có thể có nhiều streams?** Có.
2. **HTTP/2 stream có phải TCP socket riêng?** Không.
3. **Stream ID 0 dùng cho HTTP request?** Không, dùng cho connection-level frames.
4. **Client-initiated stream IDs thường lẻ hay chẵn?** Lẻ.
5. **Có reuse ID sau khi stream closed?** Không.
6. **Một stream ở trạng thái half-closed có tính active?** Có.
7. **END_STREAM luôn đóng cả stream hai chiều?** Không; nó đóng một chiều.
8. **END_STREAM đóng parent TCP Channel?** Không.
9. **HEADERS có END_STREAM có cần DATA?** Không.
10. **Trailers có thể kết thúc request?** Có, bằng HEADERS với END_STREAM.
11. **RST_STREAM khác HTTP 404 ở đâu?** Một bên là protocol reset, một bên là application response status.
12. **SETTINGS_MAX_CONCURRENT_STREAMS do ai quảng bá?** Endpoint nhận peer-initiated streams đặt giới hạn cho peer.
13. **Limit 64 có nghĩa server chỉ xử lý 64 requests tổng?** Không; limit per connection, cần quotas toàn dịch vụ.
14. **Giảm setting khi có nhiều streams active phải reset tất cả?** Không mặc định; hạn chế mở streams mới.
15. **SETTINGS ACK có phải business ACK?** Không.
16. **Flow-control window có phải max body size?** Không.
17. **HTTP/2 có dùng Transfer-Encoding chunked của HTTP/1.1?** Không.
18. **`Http2MultiplexHandler` làm gì?** Tách stream logic ra child stream Channels.
19. **Http2StreamChannel có EventLoop độc lập luôn?** Không; chia sẻ parent transport/executor resources.
20. **Có được gọi blocking Semaphore.acquire() trên EventLoop?** Không.
21. **Khi worker xong sau RST_STREAM?** Drop/no write, cleanup state/ByteBuf.
22. **GOAWAY chỉ reset một stream?** Không, là connection-level draining control.
23. **GOAWAY lastStreamId lớn hơn hay nhỏ hơn có ý nghĩa retry?** Streams lớn hơn lastStreamId chưa được xử lý theo thông báo, có thể retry theo policy; các streams còn lại có thể unknown.
24. **Tăng max streams có luôn tăng throughput?** Không; có thể làm tăng latency/memory.
25. **Chỉ đo active count có phát hiện rapid reset?** Không; cần open/reset rate.
26. **Quên đóng response DATA END_STREAM ảnh hưởng gì?** Stream giữ active, client chờ và resource leak.
27. **Reset stream có rollback transaction?** Không.
28. **`EmbeddedChannel` thuần handler kiểm tra được SETTINGS?** Không.
29. **Server push ID chẵn có phải tính năng mọi client đang dùng?** Không, nhiều clients tắt/hạn chế push.
30. **Vì sao cần TLS/ALPN?** Negotiate h2 an toàn trên HTTPS và xác thực peer theo policy.

## 31. Checklist triển khai HTTP/2 stream lifecycle

- [ ] Hiểu parent TCP Channel khác child HTTP/2 stream Channel.
- [ ] Cấu hình HTTP/2 frame codec và multiplexing đúng thứ tự.
- [ ] TLS + ALPN h2 hoặc h2c prior knowledge chỉ ở môi trường phù hợp.
- [ ] Phân biệt stream ID 0, odd/even và quy tắc monotonic/no reuse.
- [ ] Có state logic cho HEADERS, DATA, END_STREAM, trailing HEADERS và RST_STREAM.
- [ ] Phân biệt half-closed với closed; không release active slot quá sớm.
- [ ] Quảng bá SETTINGS_MAX_CONCURRENT_STREAMS hợp lý cho peer-initiated streams.
- [ ] Client tuân thủ remote SETTINGS và cập nhật khi setting thay đổi.
- [ ] Có application per-connection, per-tenant và global concurrency budgets.
- [ ] Không blocking EventLoop để chờ slot, write, worker hoặc database.
- [ ] Bounded pending queue, bytes in flight và deadlines cho request admission.
- [ ] DATA body có maximum total bytes riêng, không nhầm với flow-control window.
- [ ] HTTP/2 flow-control window cấp stream và connection được quản lý đúng.
- [ ] Header list/HPACK settings đủ chặt, có rate limit stream churn/rapid reset.
- [ ] Có slow sender/receiver và long-lived stream policies.
- [ ] ByteBuf/Http2DataFrame ownership đúng khi đọc, retain, forward, release.
- [ ] Khi reset/timeout/child inactive: cancel task/timer và trả quota đúng một lần.
- [ ] Worker late result không ghi vào stream đã closed hoặc parent không active.
- [ ] GOAWAY được xử lý trong graceful shutdown, không tạo stream mới khi draining.
- [ ] Retry dựa vào HTTP/2 semantics cùng idempotency/business outcome, không chỉ stream ID.
- [ ] EmbeddedChannel test HEADERS-only, DATA, trailers, reset và response END_STREAM.
- [ ] Integration test nhiều streams trên **một** connection, limit update, GOAWAY và parent close.
- [ ] Metrics có active streams, half-closed durations, churn, reset rate, queue, memory, windows và EventLoop lag.

## 32. Tổng kết

**HTTP/2 stream là một phiên trao đổi logic nằm trong một TCP connection, có stream ID và vòng đời riêng.** HEADERS mở stream; DATA truyền nội dung; END_STREAM đóng một chiều; RST_STREAM có thể đóng stream sớm; GOAWAY điều phối việc ngừng nhận streams mới ở cấp connection. Những trạng thái `open` và `half-closed` đều còn tính vào active-stream limit. Vì thế **request đã gửi xong không có nghĩa stream đã hết chiếm tài nguyên** khi response vẫn đang chạy.

`SETTINGS_MAX_CONCURRENT_STREAMS` cho phép endpoint quảng bá giới hạn đối với **streams do peer khởi tạo**, nhưng không thay thế flow-control windows, memory quotas, bounded worker queues, per-tenant admission, deadline hay rate limiting. Trong Netty, `Http2FrameCodecBuilder` và `Http2MultiplexHandler` giúp quản lý parent connection và các child stream Channels; application vẫn phải triển khai lifecycle cleanup, ByteBuf ownership, cancellation và graceful GOAWAY đúng semantics. Kết hợp `EmbeddedChannel` cho stream handlers với integration tests nhiều streams trên một connection, metrics và load testing giúp khai thác multiplexing mà không biến một HTTP/2 connection thành nguồn cạn kiệt tài nguyên.
