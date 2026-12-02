# Tài liệu wire format và tập dữ liệu kiểm chứng

> **Chương:** Giao thức ứng dụng  
> **Module:** RUNTIME_NETWORK_ENGINE_NETTY  
> **Trọng tâm:** Viết đặc tả wire format đủ chính xác để các client/server độc lập triển khai tương thích, đồng thời xây dựng bộ vector byte kiểm chứng encoder, decoder và dữ liệu không hợp lệ.

Một giao thức ứng dụng chỉ thực sự dùng được khi hai đầu kết nối hiểu cùng một chuỗi byte theo cùng một cách. Tên field trong Java, class DTO hay cấu trúc JSON nội bộ không tự định nghĩa giao thức trên mạng. Đặc tả phải nói rõ **thứ tự byte, kích thước field, byte order, cách tính length, ý nghĩa flag, giới hạn, versioning, quy tắc lỗi và ranh giới message**. Nếu tài liệu chỉ nói “gửi request rồi server trả response” nhưng không định nghĩa byte cụ thể, hai implementation vẫn có thể không tương thích.

Bài học thuộc **RUNTIME_NETWORK_ENGINE_NETTY**: xây dựng client/server mạng bất đồng bộ với EventLoop, Channel, pipeline handler, codec và transport TCP/UDP; quản lý ByteBuf/reference counting, backpressure, TLS, kiểm thử EmbeddedChannel và tránh chặn EventLoop. Ta sẽ định nghĩa một protocol nhị phân nhỏ, tạo tập dữ liệu hex có thể kiểm tra bằng mắt, rồi dùng cùng hợp đồng đó trong encoder/decoder Netty.

**Kết quả học tập:**

1. Phân biệt mô hình dữ liệu trong ứng dụng với **wire format** thực sự truyền qua mạng.
2. Viết bảng field có offset, độ dài, byte order, miền giá trị và quy tắc validation.
3. Xác định frame boundary, request/response correlation, flags, version và payload semantics.
4. Tạo vector kiểm chứng hợp lệ, malformed, truncated và nhiều frame nối tiếp.
5. Kiểm thử encoder/decoder byte-for-byte bằng **EmbeddedChannel**.
6. Xử lý ByteBuf ownership, lỗi protocol, timeout, TLS và thay đổi version có kiểm soát.

## 1. Wire format là hợp đồng giữa hai tiến trình

Wire format mô tả **cách biểu diễn dữ liệu trên đường truyền**. Nó độc lập với tên class, tên biến và cách lưu trữ trong bộ nhớ của từng implementation.

Ví dụ cùng một request có thể được biểu diễn trong Java bằng một class:

~~~java
final class DataRequest {
    long requestId;
    byte[] payload;
}
~~~

Nhưng giao thức cần trả lời những câu hỏi cụ thể:

- Request ID nằm ở byte offset nào? Dài bao nhiêu?
- Giá trị số được ghi big-endian hay little-endian?
- Payload length tính riêng payload hay cả header?
- Hai message được nối liền nhau thì decoder xác định điểm kết thúc ở đâu?
- Client dùng version nào? Server xử lý version không hỗ trợ ra sao?
- Những bit flag chưa định nghĩa phải được bỏ qua hay từ chối?
- Payload rỗng có hợp lệ không?
- Response liên hệ với request nào?
- Một frame sai có thể bỏ qua để tiếp tục hay phải đóng Channel?

Nếu các câu trả lời này không thống nhất, hai đầu có thể cùng “đọc đúng” theo code của riêng mình nhưng diễn giải byte khác nhau.

### Một ví dụ sai do không định nghĩa byte order

Giá trị số nguyên 1.024 có thể được ghi:

~~~text
Big-endian:    00 00 04 00
Little-endian: 00 04 00 00
~~~

Nếu client ghi little-endian nhưng server đọc big-endian, server nhận một giá trị khác rất lớn hoặc không hợp lệ. Wire format phải chốt byte order một lần, không phụ thuộc mặc định của máy hoặc ngôn ngữ.

## 2. Phân biệt protocol, message schema và transport

| Thành phần | Câu hỏi được trả lời | Ví dụ |
| --- | --- | --- |
| **Transport** | Byte/message đi qua cơ chế nào? | TCP stream, UDP datagram |
| **Framing** | Tách một message khỏi luồng byte thế nào? | Length-prefix, delimiter, fixed length |
| **Wire format** | Field nào được mã hóa thành byte ra sao? | Magic, version, type, requestId, payloadLength |
| **Message schema** | Payload mang cấu trúc nghiệp vụ gì? | JSON, Protobuf, TLV, bytes opaque |
| **Application semantics** | Hai bên phải hành xử thế nào? | DATA phải được ACK, request ID phải được ghép response |
| **Security profile** | Xác thực và bảo vệ dữ liệu thế nào? | TLS, mTLS, MAC, authorization |

Các lớp này có liên quan nhưng không thay thế nhau. TCP cung cấp byte stream tin cậy theo thứ tự trong một kết nối; TCP không cung cấp ranh giới message. TLS bảo vệ phiên truyền theo cấu hình TLS, nhưng không tự định nghĩa field requestId hoặc semantics của ACK. JSON mô tả payload, nhưng nếu dùng trên TCP vẫn cần framing.

## 3. Đặc tả protocol mẫu NT/1

Ta định nghĩa một protocol học tập tên **NT/1**. Mỗi frame có header cố định 13 byte, theo sau là payload có độ dài được khai báo trong header.

~~~text
+--------+---------+------+----------+----------------+----------------+
| Magic  | Version | Type | Flags    | Request ID     | Payload Length |
| 2 byte | 1 byte  | 1 B  | 1 byte   | 4 bytes        | 4 bytes        |
+--------+---------+------+----------+----------------+----------------+
| Payload (0..4096 bytes)                                             |
+--------------------------------------------------------------------+
~~~

**Tổng frame length = 13 + Payload Length**.

Các quyết định của NT/1:

- Byte order của tất cả số nhiều byte: **big-endian**.
- Magic cố định: **0x4E 0x54**, ký tự ASCII NT.
- Version hiện tại: **0x01**.
- Request ID: unsigned 32-bit, biểu diễn trong Java bằng long; giá trị 0 dành riêng và không hợp lệ trong phiên bản này.
- Payload length: unsigned 32-bit trên wire, nhưng implementation NT/1 chỉ chấp nhận từ 0 đến **4.096 byte** trước khi cast sang int.
- Một frame không có checksum riêng. TCP kiểm tra lỗi truyền ở tầng transport; nếu cần xác thực dữ liệu trước đối thủ, dùng TLS hoặc cơ chế MAC ở tầng ứng dụng.
- TCP cho phép nhiều frame nối tiếp trong một stream; UDP nếu sử dụng NT/1 thì mỗi datagram phải chứa đúng một frame hoàn chỉnh.

### Vì sao không thêm checksum vào NT/1?

Checksum đơn giản có thể phát hiện một số lỗi ngẫu nhiên nhưng không chống sửa đổi có chủ đích. TCP đã có checksum transport, còn TLS cung cấp integrity/authentication record khi được cấu hình đúng. NT/1 giữ wire format nhỏ để tập trung vào version, correlation, length và framing. Nếu một sản phẩm cần checksum ở tầng ứng dụng, phải định nghĩa rõ thuật toán, độ rộng, byte order, phạm vi byte được tính và test vector chuẩn; không tự thêm field giữa hai implementation.

## 4. Bảng offset và độ dài field

Offset tính từ byte đầu tiên của frame, bắt đầu tại 0.

| Field | Offset | Size | Wire representation | Quy tắc |
| --- | ---: | ---: | --- | --- |
| **magic** | 0 | 2 | unsigned 16-bit, big-endian | Phải bằng 0x4E54 |
| **version** | 2 | 1 | unsigned 8-bit | Phải bằng 1 |
| **type** | 3 | 1 | unsigned 8-bit | 0x01, 0x02, 0x03 hoặc 0x7F |
| **flags** | 4 | 1 | bit field | Chỉ bit 0 và bit 1 được định nghĩa |
| **requestId** | 5 | 4 | unsigned 32-bit, big-endian | Khác 0 |
| **payloadLength** | 9 | 4 | unsigned 32-bit, big-endian | 0..4096; giới hạn theo type |
| **payload** | 13 | N | N byte opaque | Đúng payloadLength byte |

~~~text
Byte offset
00 01 | 02 | 03 | 04 | 05 06 07 08 | 09 10 11 12 | 13 ...
MAGIC | VER|TYPE|FLAG| REQUEST ID | PAYLOAD LEN | PAYLOAD
<----- 2 ----><1><1><1><---- 4 ----><---- 4 ----><-- N -->
~~~

**Không dùng signed int để chấp nhận mọi giá trị payloadLength trước khi validate.** Khi đọc unsigned 32-bit từ ByteBuf, Netty trả long qua **getUnsignedInt**. Hãy kiểm tra nó không vượt 4096 rồi mới cast sang int. Nếu cast trước, giá trị lớn có thể biến thành số âm hoặc wrap, gây lỗi cấp phát/đọc ngoài giới hạn.

### Header length cố định không có nghĩa frame length cố định

Header luôn dài 13 byte; frame có tổng độ dài từ 13 đến 4.109 byte. Decoder cần đợi đủ 13 byte trước khi đọc header, sau đó đợi đủ payloadLength byte trước khi phát message.

## 5. Message type và ý nghĩa nghiệp vụ

| Type | Tên | Chiều | Payload | Mục đích |
| ---: | --- | --- | --- | --- |
| 0x01 | **HELLO** | Request | 1..128 byte UTF-8 | Khai báo tên client khi bắt đầu phiên |
| 0x02 | **DATA** | Request | 1..4096 byte opaque | Gửi dữ liệu ứng dụng |
| 0x03 | **ACK** | Response | Rỗng | Xác nhận request đã được chấp nhận/xử lý theo semantics của service |
| 0x7F | **ERROR** | Response | 2..256 byte | Mã lỗi 16-bit + thông điệp UTF-8 |

**ACK trong ví dụ này được định nghĩa là server đã hoàn tất bước xử lý đồng bộ của request trong ứng dụng demo.** Nó không đơn thuần là TCP ACK, cũng không có nghĩa dữ liệu đã được lưu bền vững nếu service không định nghĩa điều đó. Với nghiệp vụ cần durability, ACK chỉ được gửi sau khi commit theo contract đã công bố.

### Quy tắc payload theo type

- **HELLO:** payload là UTF-8 hợp lệ, 1 đến 128 byte sau encoding; không được rỗng.
- **DATA:** payload là bytes opaque, 1 đến 4.096 byte; ứng dụng không diễn giải UTF-8 mặc định.
- **ACK:** payload phải rỗng.
- **ERROR:** hai byte đầu là errorCode unsigned 16-bit big-endian; phần còn lại là UTF-8 message có thể rỗng. Tổng payload tối đa 256 byte.
- Các payload UTF-8 phải được validate theo UTF-8 strict nếu semantics yêu cầu từ chối byte sequence sai; không giả định mọi decoder String mặc định đều báo lỗi.

## 6. Flags và correlation ID

NT/1 định nghĩa:

| Bit | Mask | Tên | Ý nghĩa |
| ---: | ---: | --- | --- |
| 0 | 0x01 | RESPONSE | Frame là response |
| 1 | 0x02 | FINAL | Response là kết quả cuối cùng của request |
| 2..7 | 0xFC | Reserved | Phải bằng 0 trong version 1 |

Quy tắc:
- HELLO và DATA request phải có **flags = 0x00**.
- ACK và ERROR response phải có **flags = 0x03** (RESPONSE + FINAL).
- Không chấp nhận bit reserved; không âm thầm bỏ qua vì có thể khiến hai phiên bản diễn giải khác nhau.
- ACK/ERROR dùng lại **requestId** của request gốc.
- requestId phải khác 0; client không tái sử dụng ID đang còn in-flight trên cùng session.
- Nếu response có requestId không tồn tại hoặc đã timeout, client xử lý theo policy unmatched response (metric, discard có kiểm soát hoặc đóng session tùy protocol).

### Error code mẫu

| Code | Tên | Ý nghĩa |
| ---: | --- | --- |
| 0x0001 | BAD_REQUEST | Payload hoặc semantics request không hợp lệ |
| 0x0002 | UNSUPPORTED_TYPE | Type không được hỗ trợ |
| 0x0003 | OVERLOADED | Server từ chối vì hết quota/backpressure |
| 0x0004 | INTERNAL_ERROR | Lỗi xử lý nội bộ không tiết lộ chi tiết nhạy cảm |

ERROR không nên gửi stack trace hoặc thông tin nội bộ của server trong payload. Ghi log chi tiết ở server với correlation ID, còn client chỉ nhận mã lỗi và thông điệp an toàn.

## 7. Quy tắc framing trên TCP và UDP

**TCP:** Decoder đọc header 13 byte, lấy payloadLength, rồi chờ đến khi có đủ 13 + payloadLength byte. Sau khi phát một frame, nếu cumulation còn byte, decoder tiếp tục parse frame kế tiếp. Một lần channelRead có thể tạo 0, 1 hoặc nhiều frame.

**UDP:** Mỗi DatagramPacket mang một datagram. Nếu NT/1 chạy trên UDP, datagram phải chứa đúng một frame: số byte trong datagram bằng 13 + payloadLength. Không ghép hai datagram thành một frame và không chấp nhận một datagram chứa nhiều frame nếu spec chưa định nghĩa batch mode. Ngoài max payload 4096, triển khai thực tế nên chọn giới hạn nhỏ hơn để tránh IP fragmentation và cân nhắc MTU/path behavior.

~~~text
TCP stream:
[frame A][frame B][frame C]
     ^ read boundaries có thể ở bất kỳ vị trí nào

UDP:
Datagram 1 = [một frame hoàn chỉnh]
Datagram 2 = [một frame hoàn chỉnh]
~~~

**Không dùng cùng một giả định cho cả hai transport.** Framing TCP cần cumulation; UDP cần validate kích thước và nội dung của từng datagram độc lập.

## 8. Bộ vector hợp lệ chuẩn

Các vector dưới đây là dữ liệu chuẩn để test encoder/decoder. Mỗi byte viết dưới dạng hai ký tự hex, cách nhau bởi dấu cách. Không có checksum trailer trong NT/1.

### V1 — HELLO request

- Version: 1
- Type: HELLO (0x01)
- Flags: 0
- Request ID: 1
- Payload: UTF-8 string **netty** (5 byte)
- Payload length: 5
- Total frame length: 18 byte

~~~text
4E 54 01 01 00 00 00 00 01 00 00 00 05 6E 65 74 74 79
~~~

Diễn giải theo offset:

~~~text
4E 54       magic = NT
01          version = 1
01          type = HELLO
00          flags = none
00 00 00 01 requestId = 1
00 00 00 05 payloadLength = 5
6E 65 74 74 79 = "netty"
~~~

### V2 — DATA request với payload nhị phân

- Type: DATA (0x02), flags 0.
- Request ID: 0x01020304.
- Payload: DE AD BE EF.
- Payload length: 4; total frame length 17 byte.

~~~text
4E 54 01 02 00 01 02 03 04 00 00 00 04 DE AD BE EF
~~~

### V3 — ACK response rỗng

- Type: ACK (0x03).
- Flags: 0x03 (RESPONSE + FINAL).
- Request ID: 0x01020304.
- Payload length: 0; total frame length 13 byte.

~~~text
4E 54 01 03 03 01 02 03 04 00 00 00 00
~~~

### V4 — ERROR response

- Type: ERROR (0x7F).
- Flags: 0x03.
- Request ID: 7.
- Payload: errorCode 0x0003 (OVERLOADED) + UTF-8 **busy**.
- Payload length: 6; total frame length 19 byte.

~~~text
4E 54 01 7F 03 00 00 00 07 00 00 00 06 00 03 62 75 73 79
~~~

### Vector V5 — Hai frame nối tiếp trong một TCP stream

V5 là phép nối V1 và V2, không có delimiter ở giữa:

~~~text
4E 54 01 01 00 00 00 00 01 00 00 00 05 6E 65 74 74 79
4E 54 01 02 00 01 02 03 04 00 00 00 04 DE AD BE EF
~~~

Decoder phải phát **HELLO(requestId=1)** rồi **DATA(requestId=0x01020304)** theo đúng thứ tự. Đây là hai request độc lập, không phải một cặp request/response.

## 9. Vector dữ liệu sai và biên kiểm chứng

Bộ dữ liệu chuẩn cần có cả vector được chấp nhận lẫn vector bị từ chối. Mỗi vector âm phải nêu rõ **lý do từ chối** và tầng nào có đủ thông tin để quyết định.

| ID | Hex bytes | Kết quả mong đợi |
| --- | --- | --- |
| **N1** | 00 54 01 01 00 00 00 00 01 00 00 00 05 6E 65 74 74 79 | Sai magic |
| **N2** | 4E 54 02 01 00 00 00 00 01 00 00 00 05 6E 65 74 74 79 | Version không hỗ trợ |
| **N3** | 4E 54 01 02 80 00 00 00 01 00 00 00 00 | Reserved flag khác 0 |
| **N4** | 4E 54 01 04 00 00 00 00 01 00 00 00 00 | Type không được định nghĩa |
| **N5** | 4E 54 01 02 00 00 00 00 00 00 00 01 41 | Request ID bằng 0 |
| **N6** | 4E 54 01 02 00 00 00 00 01 00 00 10 01 | Payload length = 4.097, vượt max |
| **N7** | 4E 54 01 03 03 00 00 00 01 00 00 00 01 41 | ACK có payload, không hợp lệ |
| **N8** | 4E 54 01 01 00 00 00 00 01 00 00 00 00 | HELLO rỗng, không hợp lệ |
| **N9** | 4E 54 01 02 00 00 00 00 01 00 00 00 04 DE AD | DATA khai báo 4 byte nhưng chỉ có 2 byte khi EOF |

### Vector N10 — Payload ERROR quá dài theo type

ERROR chỉ cho phép payload từ 2 đến 256 byte. Header dưới đây khai báo 257 byte:

~~~text
4E 54 01 7F 03 00 00 00 01 00 00 01 01
~~~

Decoder có thể từ chối ngay khi header đã đủ, không cần đợi 257 byte payload. Đây là ví dụ về **type-specific length validation**: dù 257 nhỏ hơn global max 4096, nó vẫn vượt giới hạn riêng của ERROR.

### Vector N11 — DATA rỗng

~~~text
4E 54 01 02 00 00 00 00 01 00 00 00 00
~~~

Header đúng magic/version/type/flags/requestId, nhưng DATA yêu cầu payload ít nhất 1 byte. Decoder phải từ chối dựa trên semantics của type.

### Vector N12 — HELLO dài hơn 128 byte

Header khai báo payload length 129:

~~~text
4E 54 01 01 00 00 00 00 01 00 00 00 81
~~~

Không cần gửi payload mới phát hiện vi phạm. Giới hạn riêng của type giúp từ chối trước khi giữ hoặc cấp phát nội dung.

### Vector N15 — Unsigned length lớn nhất

~~~text
4E 54 01 02 00 00 00 00 01 FF FF FF FF
~~~

Payload length là **0xFFFFFFFF** (4.294.967.295) theo unsigned 32-bit. Decoder phải đọc thành long, so với MAX_PAYLOAD rồi từ chối trước khi cast sang int. Nếu cast trước, giá trị có thể trở thành -1 và phá vỡ kiểm tra độ dài.

### Vector N13 — Header bị cắt

~~~text
4E 54 01 02 00 00 00
~~~

Chỉ có 7 byte trong khi header cần 13. Khi stream còn mở, decoder giữ lại và chờ; khi Channel đóng, đây là truncated header.

### Vector N14 — Hai frame V1 và V2 nối tiếp

Đây là stream hợp lệ được tạo bằng cách nối nguyên văn V1 và V2:

~~~text
4E 54 01 01 00 00 00 00 01 00 00 00 05 6E 65 74 74 79
4E 54 01 02 00 01 02 03 04 00 00 00 04 DE AD BE EF
~~~

Kết quả phải là HELLO request ID 1, sau đó DATA request ID 0x01020304. Không được chờ một delimiter hoặc gộp hai payload thành một message.

### Bảng kiểm tra độ dài

| Trường hợp | Header đủ? | Payload đủ? | Quyết định |
| --- | --- | --- | --- |
| N13 khi TCP còn mở | Không | Không | Chờ thêm byte |
| N13 khi TCP đóng | Không | Không | Truncated header |
| N9 khi TCP còn mở | Có | Chưa | Chờ thêm byte |
| N9 khi TCP đóng | Có | Không | Truncated payload |
| N6 | Có | Không cần đợi | Từ chối ngay vì vượt max |
| N10 | Có | Không cần đợi | Từ chối theo giới hạn ERROR |
| N11 | Có | Độ dài 0 | Từ chối theo semantics DATA |
| V1 | Có | Có | Phát frame HELLO |
| N14 | Có cho cả hai | Có cho cả hai | Phát hai frame theo thứ tự |

## 10. State machine và quy tắc phiên

Wire format định nghĩa cách đọc byte; protocol còn cần định nghĩa **thời điểm một message hợp lệ trong vòng đời session**.

State machine tối giản của NT/1:

~~~mermaid
stateDiagram-v2
    [*] --> AwaitHello
    AwaitHello --> Active: HELLO hợp lệ
    AwaitHello --> Closed: DATA / ACK / ERROR / invalid frame
    Active --> Active: DATA hợp lệ
    Active --> Closed: duplicate requestId / invalid flags / malformed
    Active --> Closed: EOF hoặc protocol violation
    Closed --> [*]
~~~

Quy tắc session mẫu:

1. Sau khi TCP connect, client phải gửi HELLO đầu tiên trong **5 giây**.
2. HELLO phải có requestId khác 0 và payload UTF-8 hợp lệ.
3. Server trả ACK với cùng requestId sau khi chấp nhận HELLO.
4. Sau HELLO, client có thể gửi DATA; mỗi requestId phải duy nhất trong tập request còn in-flight của session.
5. Server trả ACK sau khi hoàn tất bước xử lý được protocol công bố; nếu quá tải có thể trả ERROR/OVERLOADED.
6. Client chỉ chấp nhận ACK/ERROR khớp requestId đang chờ; response lạ được ghi metric và xử lý theo policy.
7. Nếu client gửi request ID trùng khi request cũ vẫn in-flight, server từ chối hoặc đóng session theo policy đã định nghĩa.
8. Khi timeout, client bỏ pending correlation entry; nếu response đến muộn, không ghép nhầm vào request mới.

### Vì sao requestId không đủ để bảo đảm exactly-once?

Request ID giúp ghép response với request trong một session. Nó không tự ngăn server xử lý lặp khi client reconnect và gửi lại request sau timeout. Nếu DATA tạo tác dụng phụ, protocol cần thêm **idempotency key**, lưu trạng thái request đã commit và quy tắc retry. Không tuyên bố exactly-once chỉ dựa trên một số requestId 32-bit.

### Timeout là một phần của semantics

- **Handshake timeout:** giới hạn thời gian chờ HELLO.
- **Request deadline:** giới hạn thời gian chờ xử lý/response.
- **Idle timeout:** giới hạn thời gian không có hoạt động theo định nghĩa read/write.
- **Frame completion deadline:** giới hạn thời gian từ khi bắt đầu header/frame tới khi đủ byte.

Bốn loại timeout có mục tiêu khác nhau. Một client gửi đều đặn một byte có thể tránh idle timeout nhưng vẫn vi phạm frame completion deadline.

## 11. Lớp message đại diện cho một NT/1 frame

Tách metadata header khỏi payload giúp handler nghiệp vụ không phải tự đọc offset. Vì frame giữ ByteBuf, ví dụ dùng **DefaultByteBufHolder** để quyền sở hữu nội dung được quản lý theo reference counting của Netty.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.DefaultByteBufHolder;

public final class ProtocolFrame extends DefaultByteBufHolder {
    private final int version;
    private final int type;
    private final int flags;
    private final long requestId;

    public ProtocolFrame(int version, int type, int flags,
                         long requestId, ByteBuf content) {
        super(content);
        ProtocolSpec.validateHeader(
            version, type, flags, requestId, content.readableBytes());
        this.version = version;
        this.type = type;
        this.flags = flags;
        this.requestId = requestId;
    }

    public int version() {
        return version;
    }

    public int type() {
        return type;
    }

    public int flags() {
        return flags;
    }

    public long requestId() {
        return requestId;
    }

    @Override
    public ProtocolFrame copy() {
        return replace(content().copy());
    }

    @Override
    public ProtocolFrame duplicate() {
        return replace(content().duplicate());
    }

    @Override
    public ProtocolFrame retainedDuplicate() {
        return replace(content().retainedDuplicate());
    }

    @Override
    public ProtocolFrame replace(ByteBuf content) {
        return new ProtocolFrame(
            version, type, flags, requestId, content);
    }

    @Override
    public ProtocolFrame retain() {
        super.retain();
        return this;
    }

    @Override
    public ProtocolFrame retain(int increment) {
        super.retain(increment);
        return this;
    }

    @Override
    public ProtocolFrame touch() {
        super.touch();
        return this;
    }

    @Override
    public ProtocolFrame touch(Object hint) {
        super.touch(hint);
        return this;
    }

    @Override
    public String toString() {
        return "ProtocolFrame{version=" + version
            + ", type=" + type
            + ", flags=" + flags
            + ", requestId=" + requestId
            + ", payloadLength=" + content().readableBytes()
            + '}';
    }
}
~~~

**ProtocolFrame** là một class độc lập. Nó không copy payload khi tạo; constructor nhận quyền sở hữu ByteBuf được truyền vào theo contract của caller. Nếu caller cần giữ ByteBuf gốc sau khi tạo frame, caller phải **retain/copy** trước và quản lý reference riêng.

## 12. Quy tắc validation dùng chung cho encoder và decoder

Nếu encoder và decoder tự viết hai bộ kiểm tra khác nhau, chúng có thể tạo/nhận những frame không cùng tuân thủ spec. Một class validation dùng chung giúp giữ nhất quán giữa:
- Header được đọc từ mạng.
- Frame được tạo bởi ứng dụng.
- Frame được ghi ra socket.

~~~java
import io.netty.handler.codec.CorruptedFrameException;

final class ProtocolSpec {
    static final int MAGIC = 0x4E54;
    static final int VERSION = 1;
    static final int HEADER_BYTES = 13;
    static final int MAX_PAYLOAD = 4096;

    static final int TYPE_HELLO = 0x01;
    static final int TYPE_DATA = 0x02;
    static final int TYPE_ACK = 0x03;
    static final int TYPE_ERROR = 0x7F;

    static final int FLAG_RESPONSE = 0x01;
    static final int FLAG_FINAL = 0x02;
    static final int RESPONSE_FINAL = FLAG_RESPONSE | FLAG_FINAL;

    private ProtocolSpec() {
    }

    static void validateHeader(
            int version, int type, int flags,
            long requestId, long payloadLength) {

        if (version != VERSION) {
            throw new CorruptedFrameException(
                "Unsupported version: " + version);
        }
        if (requestId <= 0 || requestId > 0xffff_ffffL) {
            throw new CorruptedFrameException(
                "requestId must be unsigned non-zero 32-bit");
        }
        if (payloadLength < 0 || payloadLength > MAX_PAYLOAD) {
            throw new CorruptedFrameException(
                "Payload length outside global limit: " + payloadLength);
        }

        switch (type) {
            case TYPE_HELLO:
                if (flags != 0 || payloadLength < 1
                        || payloadLength > 128) {
                    throw new CorruptedFrameException(
                        "Invalid HELLO flags or payload length");
                }
                break;
            case TYPE_DATA:
                if (flags != 0 || payloadLength < 1
                        || payloadLength > MAX_PAYLOAD) {
                    throw new CorruptedFrameException(
                        "Invalid DATA flags or payload length");
                }
                break;
            case TYPE_ACK:
                if (flags != RESPONSE_FINAL || payloadLength != 0) {
                    throw new CorruptedFrameException(
                        "ACK must be final response with empty payload");
                }
                break;
            case TYPE_ERROR:
                if (flags != RESPONSE_FINAL || payloadLength < 2
                        || payloadLength > 256) {
                    throw new CorruptedFrameException(
                        "Invalid ERROR flags or payload length");
                }
                break;
            default:
                throw new CorruptedFrameException(
                    "Unknown message type: " + type);
        }
    }
}
~~~

Validation phải chạy trước khi cast payload length từ long sang int, trước khi cấp phát và trước khi tiêu thụ header. Các rule UTF-8 của HELLO và ERROR thuộc bước parse payload; decoder framing không nên biến bytes tùy ý thành String rồi âm thầm thay byte sai.

## 13. Decoder Netty: đọc header không dịch chỉ số cho tới khi đủ frame

**ProtocolFrameDecoder** kế thừa **ByteToMessageDecoder**, được tạo riêng cho từng Channel vì cumulation là state của từng luồng byte. Decoder chỉ gọi **skipBytes/readRetainedSlice** khi đã có toàn bộ frame.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.ByteToMessageDecoder;
import io.netty.handler.codec.CorruptedFrameException;

import java.util.List;

public final class ProtocolFrameDecoder extends ByteToMessageDecoder {
    @Override
    protected void decode(ChannelHandlerContext ctx,
                          ByteBuf in, List<Object> out) {
        if (in.readableBytes() < ProtocolSpec.HEADER_BYTES) {
            return;
        }

        int start = in.readerIndex();
        int magic = in.getUnsignedShort(start);
        int version = in.getUnsignedByte(start + 2);
        int type = in.getUnsignedByte(start + 3);
        int flags = in.getUnsignedByte(start + 4);
        long requestId = in.getUnsignedInt(start + 5);
        long payloadLength = in.getUnsignedInt(start + 9);

        if (magic != ProtocolSpec.MAGIC) {
            throw new CorruptedFrameException("Invalid NT/1 magic");
        }

        // Kiểm tra global/type-specific length trước khi cast hoặc chờ body.
        ProtocolSpec.validateHeader(
            version, type, flags, requestId, payloadLength);

        long totalLength = ProtocolSpec.HEADER_BYTES + payloadLength;
        if (in.readableBytes() < totalLength) {
            return; // Header hợp lệ, payload chưa đủ; giữ nguyên readerIndex.
        }

        in.skipBytes(ProtocolSpec.HEADER_BYTES);
        ByteBuf payload = in.readRetainedSlice((int) payloadLength);

        try {
            out.add(new ProtocolFrame(
                version, type, flags, requestId, payload));
        } catch (RuntimeException | Error failure) {
            // Constructor không nhận ownership thành công.
            payload.release();
            throw failure;
        }
    }

    @Override
    protected void decodeLast(ChannelHandlerContext ctx,
                              ByteBuf in, List<Object> out) throws Exception {
        while (in.isReadable()) {
            int oldReaderIndex = in.readerIndex();
            decode(ctx, in, out);

            if (in.readerIndex() == oldReaderIndex) {
                throw new CorruptedFrameException(
                    "Channel closed with an incomplete NT/1 frame");
            }
        }
    }
}
~~~

### Vì sao dùng getUnsignedInt?

Payload length là unsigned 32-bit. **getUnsignedInt** trả về long, do đó các giá trị từ 0 đến 4.294.967.295 vẫn được biểu diễn đúng. Sau khi **validateHeader** xác nhận không quá 4096, mới chuyển sang int để gọi **readRetainedSlice**.

### Vì sao không đọc header bằng readUnsignedShort/readUnsignedInt?

Các hàm read làm dịch readerIndex. Nếu đã đọc header nhưng payload chưa đủ rồi return, lần decode tiếp theo sẽ đọc từ vị trí giữa frame. Dùng get ở offset tuyệt đối để kiểm tra trước; chỉ khi đủ frame mới tiêu thụ chính xác 13 byte header và payload.

### Ownership của payload

- **readRetainedSlice** giữ quyền sử dụng payload khi cumulation được decoder quản lý/release.
- Khi **ProtocolFrame** được thêm vào out, downstream nhận ownership của holder.
- Nếu tạo holder thất bại trước khi thêm out, decoder release payload vừa retain.
- Decoder không release cumulation thủ công.
- Handler downstream consume thì release; nếu forward hoặc offload thì phải bàn giao/retain theo contract.

## 14. Encoder Netty: tạo đúng 13 byte header

Encoder phải ghi field theo đúng offset đã công bố. Dùng các API write của ByteBuf theo big-endian mặc định; không dùng writeIntLE hoặc đảo byte thủ công.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.MessageToByteEncoder;

public final class ProtocolFrameEncoder
        extends MessageToByteEncoder<ProtocolFrame> {

    @Override
    protected void encode(ChannelHandlerContext ctx,
                          ProtocolFrame frame, ByteBuf out) {
        ByteBuf payload = frame.content();
        int payloadLength = payload.readableBytes();

        // Revalidate vì content có thể đã thay đổi sau constructor.
        ProtocolSpec.validateHeader(
            frame.version(), frame.type(), frame.flags(),
            frame.requestId(), payloadLength);

        out.writeShort(ProtocolSpec.MAGIC);
        out.writeByte(frame.version());
        out.writeByte(frame.type());
        out.writeByte(frame.flags());
        out.writeInt((int) frame.requestId());
        out.writeInt(payloadLength);
        out.writeBytes(
            payload, payload.readerIndex(), payloadLength);
    }
}
~~~

**MessageToByteEncoder** quản lý message được encoder chấp nhận và release holder sau khi encode theo contract của lớp. Caller đã bàn giao **ProtocolFrame** vào outbound pipeline thì không release holder thêm trong listener. Nếu encode ném exception, Netty hoàn tất write Future theo đường lỗi; holder vẫn được xử lý theo contract của encoder.

### Vì sao dùng readableBytes thay vì capacity?

Payload có thể là slice/duplicate với capacity lớn hơn vùng byte hiện đang được dùng. Wire format phải ghi đúng **readableBytes()** và copy byte từ **readerIndex()**. Dùng capacity có thể gửi byte chưa ghi hoặc dữ liệu nằm ngoài phần payload logic.

## 15. Handler nghiệp vụ và pipeline mẫu

Handler dưới đây minh họa state machine đơn giản:
- Chấp nhận HELLO đúng một lần.
- Sau HELLO, chấp nhận DATA.
- Trả ACK với cùng requestId.
- Không chấp nhận ACK/ERROR do client gửi vào server ở chiều request.
- HELLO phải là UTF-8 hợp lệ.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

import java.nio.charset.CharacterCodingException;
import java.nio.charset.CharsetDecoder;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

public final class ProtocolApplicationHandler
        extends SimpleChannelInboundHandler<ProtocolFrame> {
    private boolean helloAccepted;

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, ProtocolFrame frame) {
        if (frame.type() == ProtocolSpec.TYPE_HELLO) {
            if (helloAccepted) {
                sendError(ctx, frame.requestId(), 0x0001,
                    "HELLO already completed");
                return;
            }

            String clientName = decodeUtf8Strict(frame.content());
            if (clientName == null) {
                sendError(ctx, frame.requestId(), 0x0001,
                    "Invalid UTF-8 in HELLO");
                return;
            }

            helloAccepted = true;
            System.out.println("HELLO from " + clientName);
            sendAck(ctx, frame.requestId());
            return;
        }

        if (frame.type() == ProtocolSpec.TYPE_DATA) {
            if (!helloAccepted) {
                sendError(ctx, frame.requestId(), 0x0001,
                    "HELLO required before DATA");
                return;
            }

            // Thay bằng xử lý nghiệp vụ không blocking.
            // ACK có nghĩa demo đã xử lý xong bước đồng bộ này.
            processData(frame.content());
            sendAck(ctx, frame.requestId());
            return;
        }

        // ACK/ERROR là response; server demo không nhận chúng như request.
        ctx.close();
    }

    private static String decodeUtf8Strict(ByteBuf bytes) {
        CharsetDecoder decoder = StandardCharsets.UTF_8.newDecoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT);
        try {
            return decoder.decode(bytes.nioBuffer(
                bytes.readerIndex(), bytes.readableBytes())).toString();
        } catch (CharacterCodingException invalid) {
            return null;
        }
    }

    private static void processData(ByteBuf payload) {
        // Demo chỉ đọc; không giữ payload sau khi callback return.
        long checksum = 0;
        for (int i = payload.readerIndex(); i < payload.writerIndex(); i++) {
            checksum += payload.getUnsignedByte(i);
        }
        System.out.println("Processed bytes, sum=" + checksum);
    }

    private static void sendAck(ChannelHandlerContext ctx, long requestId) {
        ProtocolFrame ack = new ProtocolFrame(
            ProtocolSpec.VERSION,
            ProtocolSpec.TYPE_ACK,
            ProtocolSpec.RESPONSE_FINAL,
            requestId,
            Unpooled.EMPTY_BUFFER);

        ctx.writeAndFlush(ack)
            .addListener((ChannelFutureListener) future -> {
                if (!future.isSuccess()) {
                    future.channel().close();
                }
            });
    }

    private static void sendError(
            ChannelHandlerContext ctx, long requestId,
            int errorCode, String message) {
        byte[] text = message.getBytes(StandardCharsets.UTF_8);
        ByteBuf payload = Unpooled.buffer(2 + text.length);
        payload.writeShort(errorCode);
        payload.writeBytes(text);

        ProtocolFrame error = new ProtocolFrame(
            ProtocolSpec.VERSION,
            ProtocolSpec.TYPE_ERROR,
            ProtocolSpec.RESPONSE_FINAL,
            requestId,
            payload);

        ctx.writeAndFlush(error)
            .addListener(ChannelFutureListener.CLOSE);
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        System.err.println("Protocol error: " + cause);
        ctx.close();
    }
}
~~~

**processData** là hàm minh họa đồng bộ, chỉ đọc payload trong callback. Nếu xử lý DB, HTTP hoặc CPU nặng, cần offload sang executor có giới hạn; khi đó phải giữ/copy payload theo reference-count ownership, giới hạn in-flight bytes và trả kết quả về executor của Channel. Không chặn EventLoop bằng Future.sync().

### Pipeline TCP

~~~java
child.pipeline()
    .addLast("frameDecoder", new ProtocolFrameDecoder())
    .addLast("frameEncoder", new ProtocolFrameEncoder())
    .addLast("application", new ProtocolApplicationHandler());
~~~

Inbound đi từ decoder tới application. Outbound từ application đi ngược qua encoder rồi tới transport. **Thứ tự này có chủ đích**: encoder phải nằm trước application trong chiều outbound (vì outbound đi từ Tail về Head).

### Server bootstrap rút gọn

~~~java
EventLoopGroup boss = new NioEventLoopGroup(1);
EventLoopGroup workers = new NioEventLoopGroup();

try {
    ServerBootstrap bootstrap = new ServerBootstrap()
        .group(boss, workers)
        .channel(NioServerSocketChannel.class)
        .childHandler(new ChannelInitializer<SocketChannel>() {
            @Override
            protected void initChannel(SocketChannel channel) {
                channel.pipeline()
                    .addLast("frameDecoder", new ProtocolFrameDecoder())
                    .addLast("frameEncoder", new ProtocolFrameEncoder())
                    .addLast("application", new ProtocolApplicationHandler());
            }
        });

    Channel server = bootstrap.bind("127.0.0.1", 9001)
                              .sync().channel();
    server.closeFuture().sync();
} finally {
    boss.shutdownGracefully().syncUninterruptibly();
    workers.shutdownGracefully().syncUninterruptibly();
}
~~~

Đoạn bootstrap là phần thân minh họa trong main method; cần import các class Netty bootstrap, transport, channel và EventLoop tương ứng. **sync() chỉ được gọi từ thread khởi động**, không gọi trong callback EventLoop.

**Giới hạn của handler demo:** DATA được xử lý đồng bộ nên ví dụ không giữ một bảng requestId đang in-flight và không thực thi handshake deadline 5 giây. Server production xử lý bất đồng bộ cần giới hạn số request/bytes đang chờ, theo dõi requestId còn hoạt động, từ chối ID trùng và dọn entry khi response write hoàn tất, timeout hoặc Channel đóng. Timer HELLO cũng phải được hủy khi HELLO thành công hoặc session kết thúc.

## 16. Helper chuyển vector hex thành byte[] và kiểm tra encoder

Tập vector hex phải được chuyển thành byte[] bằng một hàm test helper thống nhất. Hàm không được tự bỏ qua ký tự hex sai, vì một lỗi đánh máy trong test data phải làm test fail ngay.

~~~java
final class Nt1TestVectors {
    private Nt1TestVectors() {
    }

    static byte[] hex(String text) {
        String normalized = text.replaceAll("\\s+", "");
        if ((normalized.length() & 1) != 0) {
            throw new IllegalArgumentException("Hex must contain pairs of digits");
        }

        byte[] result = new byte[normalized.length() / 2];
        for (int i = 0; i < result.length; i++) {
            int high = Character.digit(normalized.charAt(i * 2), 16);
            int low = Character.digit(normalized.charAt(i * 2 + 1), 16);
            if (high < 0 || low < 0) {
                throw new IllegalArgumentException("Invalid hex at byte " + i);
            }
            result[i] = (byte) ((high << 4) | low);
        }
        return result;
    }
}
~~~

Các test bên dưới gọi trực tiếp **Nt1TestVectors.hex(...)**; nếu muốn viết ngắn hơn, có thể static import phương thức này trong cùng package.


### Test V1: encoder phải tạo đúng wire bytes

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.ByteBufUtil;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class ProtocolWireVectorTest {
    @Test
    void encodesHelloExactlyAsV1() {
        EmbeddedChannel channel =
            new EmbeddedChannel(new ProtocolFrameEncoder());

        ProtocolFrame hello = new ProtocolFrame(
            1, 0x01, 0, 1,
            Unpooled.copiedBuffer("netty", StandardCharsets.UTF_8));

        try {
            assertTrue(channel.writeOutbound(hello));
            ByteBuf encoded = channel.readOutbound();
            assertNotNull(encoded);
            try {
                assertArrayEquals(
                    Nt1TestVectors.hex("4E 54 01 01 00 00 00 00 01 00 00 00 05 "
                      + "6E 65 74 74 79"),
                    ByteBufUtil.getBytes(encoded));
            } finally {
                encoded.release();
            }
            assertNull(channel.readOutbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    @Test
    void encodesDataExactlyAsV2() {
        EmbeddedChannel channel =
            new EmbeddedChannel(new ProtocolFrameEncoder());

        ProtocolFrame data = new ProtocolFrame(
            1, 0x02, 0, 0x01020304L,
            Unpooled.wrappedBuffer(new byte[] {
                (byte) 0xDE, (byte) 0xAD, (byte) 0xBE, (byte) 0xEF
            }));

        try {
            assertTrue(channel.writeOutbound(data));
            ByteBuf encoded = channel.readOutbound();
            assertNotNull(encoded);
            try {
                assertArrayEquals(
                    Nt1TestVectors.hex("4E 54 01 02 00 01 02 03 04 00 00 00 04 "
                      + "DE AD BE EF"),
                    ByteBufUtil.getBytes(encoded));
            } finally {
                encoded.release();
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    @Test
    void encodesEmptyAckExactlyAsV3() {
        EmbeddedChannel channel =
            new EmbeddedChannel(new ProtocolFrameEncoder());

        ProtocolFrame ack = new ProtocolFrame(
            1, 0x03, 0x03, 0x01020304L, Unpooled.EMPTY_BUFFER);

        try {
            assertTrue(channel.writeOutbound(ack));
            ByteBuf encoded = channel.readOutbound();
            assertNotNull(encoded);
            try {
                assertArrayEquals(
                    Nt1TestVectors.hex("4E 54 01 03 03 01 02 03 04 00 00 00 00"),
                    ByteBufUtil.getBytes(encoded));
            } finally {
                encoded.release();
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

### Test V4: ERROR response và mã lỗi big-endian

Payload ERROR gồm hai byte mã lỗi và phần UTF-8 message:

~~~java
@Test
void encodesOverloadedErrorExactlyAsV4() {
    EmbeddedChannel channel =
        new EmbeddedChannel(new ProtocolFrameEncoder());

    ByteBuf payload = Unpooled.buffer(6);
    payload.writeShort(0x0003);
    payload.writeBytes("busy".getBytes(StandardCharsets.UTF_8));

    ProtocolFrame error = new ProtocolFrame(
        1, 0x7F, 0x03, 7, payload);

    try {
        assertTrue(channel.writeOutbound(error));
        ByteBuf encoded = channel.readOutbound();
        assertNotNull(encoded);
        try {
            assertArrayEquals(
                Nt1TestVectors.hex("4E 54 01 7F 03 00 00 00 07 00 00 00 06 "
                  + "00 03 62 75 73 79"),
                ByteBufUtil.getBytes(encoded));
        } finally {
            encoded.release();
        }
    } finally {
        channel.finishAndReleaseAll();
    }
}
~~~

**Điểm cần xác minh:** mã lỗi **0x0003** được ghi thành **00 03**. Nếu ghi little-endian sẽ thành **03 00** và test vector bắt lỗi.

## 17. Test decoder đọc lại vector chuẩn

Encoder và decoder phải tương thích, nhưng chỉ test round-trip nội bộ chưa đủ: nếu cả hai cùng mắc một lỗi byte order, round-trip vẫn có thể pass. Vì vậy, test decoder cần dùng **vector hex độc lập** đã được ghi trong tài liệu.

~~~java
@Test
void decodesV1FromCanonicalBytes() {
    EmbeddedChannel channel =
        new EmbeddedChannel(new ProtocolFrameDecoder());

    try {
        assertTrue(channel.writeInbound(Unpooled.wrappedBuffer(
            Nt1TestVectors.hex("4E 54 01 01 00 00 00 00 01 00 00 00 05 "
              + "6E 65 74 74 79")));

        ProtocolFrame frame = channel.readInbound();
        assertNotNull(frame);
        try {
            assertEquals(1, frame.version());
            assertEquals(0x01, frame.type());
            assertEquals(0, frame.flags());
            assertEquals(1L, frame.requestId());
            assertEquals("netty",
                frame.content().toString(StandardCharsets.UTF_8));
        } finally {
            frame.release();
        }
        assertNull(channel.readInbound());
    } finally {
        channel.finishAndReleaseAll();
    }
}
~~~

### Test V5: hai frame nối tiếp

V5 trong bộ dữ liệu là hai request độc lập V1 và V2 được nối liền. Decoder phải phát hai holder theo thứ tự:

~~~java
@Test
void decodesTwoConcatenatedFramesInOrder() {
    EmbeddedChannel channel =
        new EmbeddedChannel(new ProtocolFrameDecoder());

    ByteBuf stream = Unpooled.wrappedBuffer(Nt1TestVectors.hex(
        "4E 54 01 01 00 00 00 00 01 00 00 00 05 "
      + "6E 65 74 74 79 "
      + "4E 54 01 02 00 01 02 03 04 00 00 00 04 "
      + "DE AD BE EF"));

    try {
        assertTrue(channel.writeInbound(stream));

        ProtocolFrame hello = channel.readInbound();
        ProtocolFrame data = channel.readInbound();
        assertNotNull(hello);
        assertNotNull(data);
        try {
            assertEquals(0x01, hello.type());
            assertEquals(1L, hello.requestId());
            assertEquals("netty",
                hello.content().toString(StandardCharsets.UTF_8));

            assertEquals(0x02, data.type());
            assertEquals(0x01020304L, data.requestId());
            assertArrayEquals(
                new byte[] {(byte) 0xDE, (byte) 0xAD,
                            (byte) 0xBE, (byte) 0xEF},
                ByteBufUtil.getBytes(data.content()));
        } finally {
            hello.release();
            data.release();
        }
        assertNull(channel.readInbound());
    } finally {
        channel.finishAndReleaseAll();
    }
}
~~~

Đây là test **coalescing**. Một lần writeInbound chứa hai frame, nhưng decoder phải phát hai message tách biệt. Thứ tự không được đảo và payload không được nhập vào nhau.

## 18. Kiểm thử fragmentation và coalescing với EmbeddedChannel

Một frame V1 dài 18 byte. Test dưới đây chia frame thành ba mảnh ở các vị trí không trùng ranh giới field:

- Mảnh 1: 4 byte, header chưa đủ.
- Mảnh 2: 5 byte, cumulation có 9 byte, vẫn chưa đủ header 13 byte.
- Mảnh 3: phần còn lại, hoàn thành header và payload.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.util.Arrays;

import static org.junit.jupiter.api.Assertions.*;

class ProtocolFragmentationTest {
    @Test
    void decodesFrameSplitAcrossHeaderAndPayload() {
        byte[] wire = Nt1TestVectors.hex(
            "4E 54 01 01 00 00 00 00 01 00 00 00 05 "
          + "6E 65 74 74 79");

        EmbeddedChannel channel =
            new EmbeddedChannel(new ProtocolFrameDecoder());

        try {
            assertFalse(channel.writeInbound(Unpooled.wrappedBuffer(
                Arrays.copyOfRange(wire, 0, 4))));
            assertFalse(channel.writeInbound(Unpooled.wrappedBuffer(
                Arrays.copyOfRange(wire, 4, 9))));
            assertTrue(channel.writeInbound(Unpooled.wrappedBuffer(
                Arrays.copyOfRange(wire, 9, wire.length))));

            ProtocolFrame frame = channel.readInbound();
            assertNotNull(frame);
            try {
                assertEquals(1L, frame.requestId());
                assertEquals("netty",
                    frame.content().toString(StandardCharsets.UTF_8));
            } finally {
                frame.release();
            }
            assertNull(channel.readInbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

Các buffer fragment được chuyển ownership vào pipeline qua **writeInbound**; không release lại ở test. Frame nhận qua **readInbound** thuộc test và phải release sau assertion.

## 19. Kiểm thử malformed vectors N1–N15

Các vector header lỗi phải bị từ chối ngay khi header đủ, không cần cấp phát payload. Mỗi test tạo một EmbeddedChannel mới để trạng thái decoder sau exception không ảnh hưởng test kế tiếp.

~~~java
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.DecoderException;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class ProtocolInvalidVectorTest {
    private static void assertHeaderRejected(String vector) {
        EmbeddedChannel channel =
            new EmbeddedChannel(new ProtocolFrameDecoder());
        try {
            assertThrows(DecoderException.class, () ->
                channel.writeInbound(Unpooled.wrappedBuffer(Nt1TestVectors.hex(vector))));
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    @Test
    void rejectsWrongMagic() {
        assertHeaderRejected(
            "00 54 01 01 00 00 00 00 01 00 00 00 05 "
          + "6E 65 74 74 79");
    }

    @Test
    void rejectsUnsupportedVersion() {
        assertHeaderRejected(
            "4E 54 02 01 00 00 00 00 01 00 00 00 05 "
          + "6E 65 74 74 79");
    }

    @Test
    void rejectsReservedFlags() {
        assertHeaderRejected(
            "4E 54 01 02 80 00 00 00 01 00 00 00 00");
    }

    @Test
    void rejectsUnknownType() {
        assertHeaderRejected(
            "4E 54 01 04 00 00 00 00 01 00 00 00 00");
    }

    @Test
    void rejectsZeroRequestId() {
        assertHeaderRejected(
            "4E 54 01 02 00 00 00 00 00 00 00 00 01 41");
    }

    @Test
    void rejectsOversizedPayloadFromHeader() {
        assertHeaderRejected(
            "4E 54 01 02 00 00 00 00 01 00 00 10 01");
    }

    @Test
    void rejectsAckWithNonEmptyPayload() {
        assertHeaderRejected(
            "4E 54 01 03 03 00 00 00 01 00 00 00 01 41");
    }

    @Test
    void rejectsEmptyHello() {
        assertHeaderRejected(
            "4E 54 01 01 00 00 00 00 01 00 00 00 00");
    }

    @Test
    void rejectsErrorPayloadAboveTypeLimit() {
        assertHeaderRejected(
            "4E 54 01 7F 03 00 00 00 01 00 00 01 01");
    }

    @Test
    void rejectsEmptyData() {
        assertHeaderRejected(
            "4E 54 01 02 00 00 00 00 01 00 00 00 00");
    }

    @Test
    void rejectsHelloAbove128Bytes() {
        assertHeaderRejected(
            "4E 54 01 01 00 00 00 00 01 00 00 00 81");
    }

    @Test
    void rejectsUnsignedLengthBeforeCastingToInt() {
        assertHeaderRejected(
            "4E 54 01 02 00 00 00 00 01 FF FF FF FF");
    }
}
~~~

Vector N9/N13 khác với các test trên: header có thể hợp lệ nhưng body/header chưa hoàn chỉnh. Khi stream còn mở, decoder phải chờ; chỉ khi Channel kết thúc mới kết luận truncated.

## 20. Kiểm thử payload đúng giới hạn tối đa

Test boundary phải chứng minh payload đúng 4.096 byte được chấp nhận và tạo frame tổng cộng 4.109 byte. Vector N6/N15 chứng minh giá trị vượt giới hạn bị từ chối ngay từ header.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.util.Arrays;

import static org.junit.jupiter.api.Assertions.*;

class ProtocolMaximumPayloadTest {
    @Test
    void acceptsExactly4096PayloadBytes() {
        byte[] payload = new byte[ProtocolSpec.MAX_PAYLOAD];
        Arrays.fill(payload, (byte) 0x5A);

        EmbeddedChannel encoder =
            new EmbeddedChannel(new ProtocolFrameEncoder());
        EmbeddedChannel decoder =
            new EmbeddedChannel(new ProtocolFrameDecoder());

        ProtocolFrame data = new ProtocolFrame(
            ProtocolSpec.VERSION,
            ProtocolSpec.TYPE_DATA,
            0,
            1,
            Unpooled.wrappedBuffer(payload));

        try {
            assertTrue(encoder.writeOutbound(data));
            ByteBuf wire = encoder.readOutbound();
            assertNotNull(wire);
            assertEquals(ProtocolSpec.HEADER_BYTES + payload.length,
                wire.readableBytes());

            // Ownership của wire được chuyển sang decoder.
            assertTrue(decoder.writeInbound(wire));
            ProtocolFrame decoded = decoder.readInbound();
            assertNotNull(decoded);
            try {
                assertEquals(ProtocolSpec.MAX_PAYLOAD,
                    decoded.content().readableBytes());
                assertArrayEquals(payload,
                    io.netty.buffer.ByteBufUtil.getBytes(decoded.content()));
            } finally {
                decoded.release();
            }
        } finally {
            encoder.finishAndReleaseAll();
            decoder.finishAndReleaseAll();
        }
    }
}
~~~

## 21. Kiểm thử truncated frame khi TCP đóng

~~~java
@Test
void rejectsTruncatedPayloadOnEndOfStream() {
    EmbeddedChannel channel =
        new EmbeddedChannel(new ProtocolFrameDecoder());

    // DATA requestId=1, khai báo 4 byte nhưng chỉ có DE AD.
    ByteBuf partial = Unpooled.wrappedBuffer(Nt1TestVectors.hex(
        "4E 54 01 02 00 00 00 00 01 00 00 00 04 DE AD"));

    try {
        assertFalse(channel.writeInbound(partial));
        assertThrows(DecoderException.class, channel::finish);
    } finally {
        channel.finishAndReleaseAll();
    }
}

@Test
void rejectsTruncatedHeaderOnEndOfStream() {
    EmbeddedChannel channel =
        new EmbeddedChannel(new ProtocolFrameDecoder());

    try {
        assertFalse(channel.writeInbound(Unpooled.wrappedBuffer(
            Nt1TestVectors.hex("4E 54 01 02 00 00 00"))));
        assertThrows(DecoderException.class, channel::finish);
    } finally {
        channel.finishAndReleaseAll();
    }
}
~~~

Trong một số cấu hình EmbeddedChannel/Netty, lỗi ở decodeLast có thể được ghi nhận qua pipeline exception handler thay vì thoát trực tiếp từ lời gọi finish. Nếu phiên bản test harness đang dùng xử lý exception theo cách đó, thêm handler bắt **CorruptedFrameException** và assert lỗi được quan sát. Điều cần xác minh là **không phát frame giả**, Channel kết thúc và cumulation được giải phóng.

## 22. Kiểm thử type-specific semantics và UTF-8

Decoder framing xác thực header và độ dài; nó không nên tự giả định mọi payload bytes là UTF-8. Lớp nghiệp vụ cần kiểm tra nội dung theo type.

~~~java
@Test
void helloPayloadMustBeValidUtf8() {
    ByteBuf invalidUtf8 = Unpooled.wrappedBuffer(
        new byte[] {(byte) 0xC3, (byte) 0x28});

    CharsetDecoder decoder = StandardCharsets.UTF_8.newDecoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT);

    try {
        assertThrows(CharacterCodingException.class, () ->
            decoder.decode(invalidUtf8.nioBuffer()));
    } finally {
        invalidUtf8.release();
    }
}
~~~

Trong test production, đặt release vào finally để vẫn dọn buffer khi assertion fail. Test này minh họa payload HELLO; DATA là bytes opaque nên không bắt buộc UTF-8. ERROR có errorCode 2 byte trước phần message UTF-8.

Các kiểm tra semantics khác:
- HELLO chỉ hợp lệ ở trạng thái **AwaitHello**.
- DATA chỉ hợp lệ sau HELLO.
- ACK/ERROR chỉ hợp lệ theo chiều response và phải khớp requestId đang pending ở client.
- ERROR phải có ít nhất 2 byte để chứa errorCode.
- Request ID không được trùng với một request còn in-flight trong cùng session.
- Response đến sau timeout không được ghép vào một request mới đã tái sử dụng ID.

## 23. Versioning và khả năng tương thích

NT/1 dùng version byte bằng 1. Một protocol thực tế cần quy định **cách client/server phản ứng khi version không khớp** và cách thay đổi wire format mà không khiến client cũ diễn giải sai.

### Quy tắc tương thích đề xuất

- **Thay đổi không ảnh hưởng wire bytes:** có thể thêm implementation nội bộ, tối ưu allocator hoặc thay cấu trúc class mà không đổi version.
- **Thêm message type mới:** client/server cũ phải có quy tắc rõ với type chưa biết. NT/1 hiện tại từ chối unknown type và đóng session; nếu muốn forward compatibility, cần thiết kế capability/ignore semantics từ đầu.
- **Thêm flag:** không tái sử dụng bit reserved trong cùng version khi client cũ bắt buộc reject reserved bits. Cần version mới hoặc negotiation có quy tắc tương thích.
- **Đổi độ dài/kích thước field, byte order hoặc ý nghĩa field:** là thay đổi wire-breaking, phải dùng version mới.
- **Nới giới hạn payload:** cần bảo đảm server cũ không từ chối dữ liệu mà client mới gửi; đây cũng là thay đổi cần capability negotiation hoặc version policy.
- **Thay payload schema:** có thể dùng version riêng trong payload hoặc nâng protocol version, nhưng chỉ chọn một cơ chế nhất quán.

### Version mismatch

NT/1 version 1 từ chối mọi version khác bằng **CorruptedFrameException** và đóng Channel. Không gửi ERROR theo version 1 khi chưa biết peer có hiểu cách diễn giải response hiện tại hay không. Nếu muốn thương lượng version, hãy định nghĩa một handshake preamble/negotiation message có format ổn định qua các version.

### Không thay đổi ý nghĩa field cũ

Không dùng lại một type hoặc flag đã phát hành cho ý nghĩa mới. Hai implementation có thể cùng parse thành công nhưng thực hiện hành vi khác nhau, đây là lỗi tương thích nguy hiểm hơn lỗi parse rõ ràng.

## 24. Request ID, pending Promise và response correlation trong Netty

Ở client, mỗi request cần một ID duy nhất trong tập request đang chờ. Có thể lưu **requestId → Promise<ProtocolFrame>** trên executor của Channel. Future ghi và Promise response biểu diễn hai sự kiện khác nhau:

- **writeFuture:** Netty đã hoàn tất thao tác ghi theo contract của transport.
- **responsePromise:** client nhận được ACK/ERROR hợp lệ có requestId tương ứng.
- Write thành công không chứng minh server đã commit nghiệp vụ.
- Timeout response không chứng minh server chưa xử lý request; outcome có thể chưa xác định.

Ví dụ phác thảo client-side correlation:

~~~java
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.util.concurrent.Promise;

import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;

final class PendingRequests {
    private final Map<Long, Promise<ProtocolFrame>> pending =
        new HashMap<>();

    Promise<ProtocolFrame> register(
            ChannelHandlerContext ctx, long requestId, long timeoutMillis) {
        Promise<ProtocolFrame> promise = ctx.executor().newPromise();
        if (pending.putIfAbsent(requestId, promise) != null) {
            throw new IllegalStateException("Duplicate in-flight requestId");
        }

        ScheduledFuture<?> timeout;
        try {
            timeout = ctx.executor().schedule(() -> {
                Promise<ProtocolFrame> current = pending.remove(requestId);
                if (current != null) {
                    current.tryFailure(new java.util.concurrent.TimeoutException(
                        "Response deadline exceeded"));
                }
            }, timeoutMillis, TimeUnit.MILLISECONDS);
        } catch (RejectedExecutionException stopping) {
            pending.remove(requestId, promise);
            promise.tryFailure(stopping);
            return promise;
        }

        promise.addListener(done -> timeout.cancel(false));
        return promise;
    }

    void onResponse(ProtocolFrame response) {
        Promise<ProtocolFrame> promise =
            pending.remove(response.requestId());
        if (promise == null) {
            // Response lạ hoặc đến muộn: metric/discard theo policy.
            return;
        }
        ProtocolFrame retained = response.retain();
        if (!promise.trySuccess(retained)) {
            retained.release();
        }
    }

    void onWriteFailure(long requestId, Throwable cause) {
        Promise<ProtocolFrame> promise = pending.remove(requestId);
        if (promise != null) {
            promise.tryFailure(cause);
        }
    }

    void failAll(Throwable cause) {
        for (Promise<ProtocolFrame> promise : pending.values()) {
            promise.tryFailure(cause);
        }
        pending.clear();
    }
}
~~~

Đây là lớp minh họa: tất cả phương thức truy cập map phải chạy trên **cùng executor** của handler hoặc được đồng bộ hóa. Nếu response được chuyển vào Promise bằng **response.retain()**, bên nhận Promise phải release ProtocolFrame khi xử lý xong. Cần xử lý thêm trường hợp register thành công nhưng lệnh write không được phát do exception đồng bộ, Channel inactive hoặc executor shutdown; mọi nhánh phải remove pending entry và hủy timer.

### Tạo request ID

Một bộ đếm 32-bit có thể tăng tuần tự nhưng phải tránh 0 và không tái sử dụng ID còn in-flight. Khi wrap từ 0xFFFFFFFF về 1, client phải kiểm tra ID ứng viên chưa tồn tại trong pending map. Với hệ thống có nhiều process hoặc request sống qua reconnect, requestId không phải idempotency key toàn cục; có thể cần session ID hoặc một định danh nghiệp vụ riêng.

## 25. UDP: một datagram phải chứa đúng một frame

NT/1 có thể chạy trên UDP nếu mỗi datagram chứa đúng một frame hoàn chỉnh. Decoder TCP không được gắn trực tiếp lên DatagramChannel vì ByteToMessageDecoder dựa trên stream cumulation.

Ví dụ kiểm tra một DatagramPacket trước khi phát payload vào parser:

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.socket.DatagramPacket;
import io.netty.handler.codec.CorruptedFrameException;
import io.netty.buffer.ByteBuf;

final class Nt1DatagramHandler
        extends SimpleChannelInboundHandler<DatagramPacket> {
    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, DatagramPacket packet) {
        if (packet.content().readableBytes() < ProtocolSpec.HEADER_BYTES) {
            return; // Datagram thiếu header: drop và metric.
        }

        int index = packet.content().readerIndex();
        ByteBuf content = packet.content();
        int magic = content.getUnsignedShort(index);
        int version = content.getUnsignedByte(index + 2);
        int type = content.getUnsignedByte(index + 3);
        int flags = content.getUnsignedByte(index + 4);
        long requestId = content.getUnsignedInt(index + 5);
        long payloadLength = content.getUnsignedInt(index + 9);
        if (magic != ProtocolSpec.MAGIC) {
            throw new CorruptedFrameException("Invalid NT/1 datagram magic");
        }
        ProtocolSpec.validateHeader(
            version, type, flags, requestId, payloadLength);
        long expected = ProtocolSpec.HEADER_BYTES + payloadLength;

        if (packet.content().readableBytes() != expected) {
            throw new CorruptedFrameException(
                "Datagram must contain exactly one complete frame");
        }

        // Retain payload để frame downstream sống sau autoRelease packet.
        ByteBuf payload = content.retainedSlice(
            index + ProtocolSpec.HEADER_BYTES, (int) payloadLength);
        ProtocolFrame frame;
        try {
            frame = new ProtocolFrame(
                version, type, flags, requestId, payload);
        } catch (RuntimeException | Error failure) {
            payload.release();
            throw failure;
        }
        ctx.fireChannelRead(frame);
    }
}
~~~

Handler này kiểm tra header/length trước khi cast và yêu cầu đúng một frame trên mỗi datagram. Payload được phát dưới dạng retained slice; downstream nhận ownership của ProtocolFrame còn SimpleChannelInboundHandler tự release DatagramPacket inbound sau callback. Một handler production vẫn cần rate limit, giới hạn datagram theo MTU, metric malformed packet và chính sách exception phù hợp với UDP.

UDP còn có giới hạn MTU và khả năng mất/trùng/đảo thứ tự datagram. Với payload lớn, cân nhắc TCP hoặc protocol fragmentation có sequence/reassembly, giới hạn số mảnh và deadline. Không tự chia datagram thành nhiều packet mà không định nghĩa reassembly wire format.

## 26. Security profile: TLS không thay thế validation

Wire format là đầu vào không tin cậy dù chạy bên trong TLS. Client được xác thực vẫn có thể gửi bug hoặc payload quá lớn; vì vậy luôn validate:

- Magic, version, type, flags và requestId.
- Payload length toàn cục và giới hạn theo type trước allocation.
- UTF-8 strict, schema payload, field count, nesting depth và tổng decoded size.
- State machine: HELLO trước DATA, response đúng chiều và requestId hợp lệ.
- Rate, concurrency, timeout, frame completion deadline và byte budget.

### TLS và pipeline

~~~text
TCP socket
   -> SslHandler
   -> ProtocolFrameDecoder
   -> ProtocolFrameEncoder
   -> ApplicationHandler
~~~

**SslHandler** thường đặt trước frame decoder ở inbound để giải mã TLS records thành plaintext bytes trước khi framing. Outbound đi ngược qua encoder rồi SslHandler để mã hóa trước khi ra socket. Thứ tự cụ thể phải được kiểm tra theo pipeline và vị trí addLast; test TLS handshake và dữ liệu lỗi cần được thực hiện trên transport thật.

TLS bảo vệ confidentiality/integrity trong phiên theo cấu hình; nó không tự định nghĩa requestId/correlation, ngăn replay ở cấp nghiệp vụ, thay thế authorization, chặn memory exhaustion do client hợp lệ gửi quá nhiều request hoặc xác nhận ý nghĩa commit của ACK.

## 27. Kiểm thử UDP: đúng một frame trên mỗi datagram

Với UDP, test phải xác minh ranh giới datagram và quyền sở hữu holder. Handler ở mục 24 phát một ProtocolFrame xuống pipeline bằng retained payload, sau đó SimpleChannelInboundHandler tự release DatagramPacket inbound.

~~~java
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.channel.socket.DatagramPacket;
import io.netty.handler.codec.CorruptedFrameException;
import org.junit.jupiter.api.Test;

import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class Nt1DatagramTest {
    @Test
    void parsesOneCompleteFrameFromOneDatagram() {
        InetSocketAddress local =
            new InetSocketAddress("127.0.0.1", 9001);
        InetSocketAddress remote =
            new InetSocketAddress("127.0.0.1", 45000);

        EmbeddedChannel channel =
            new EmbeddedChannel(new Nt1DatagramHandler());

        DatagramPacket packet = new DatagramPacket(
            Unpooled.wrappedBuffer(Nt1TestVectors.hex(
                "4E 54 01 01 00 00 00 00 01 00 00 00 05 "
              + "6E 65 74 74 79")),
            local, remote);

        try {
            assertTrue(channel.writeInbound(packet));

            ProtocolFrame frame = channel.readInbound();
            assertNotNull(frame);
            try {
                assertEquals(1L, frame.requestId());
                assertEquals("netty",
                    frame.content().toString(StandardCharsets.UTF_8));
            } finally {
                frame.release();
            }
            // Sau khi downstream trả retained slice, owner inbound cũng đã release.
            assertEquals(0, packet.refCnt());
            assertNull(channel.readInbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    @Test
    void rejectsDatagramContainingTrailingBytes() {
        EmbeddedChannel channel =
            new EmbeddedChannel(new Nt1DatagramHandler());
        byte[] frame = Nt1TestVectors.hex(
            "4E 54 01 01 00 00 00 00 01 00 00 00 05 "
          + "6E 65 74 74 79");
        byte[] withTrailing = java.util.Arrays.copyOf(
            frame, frame.length + 1);

        try {
            assertThrows(CorruptedFrameException.class, () ->
                channel.writeInbound(new DatagramPacket(
                    Unpooled.wrappedBuffer(withTrailing),
                    new InetSocketAddress("127.0.0.1", 9001),
                    new InetSocketAddress("127.0.0.1", 45000))));
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

Test thứ hai minh họa chính sách từ chối trailing byte và assert **CorruptedFrameException**. Datagram không được âm thầm bỏ byte thừa rồi coi phần đầu là một frame hợp lệ.

## 28. Kiểm thử state machine của application handler

Codec test chứng minh byte được parse đúng; nó không chứng minh ứng dụng tuân thủ thứ tự HELLO/DATA hoặc trả ACK/ERROR đúng requestId. Dùng EmbeddedChannel với encoder và application handler để kiểm tra semantics:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class ProtocolSessionTest {
    @Test
    void helloThenDataProducesCorrelatedAcks() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new ProtocolFrameEncoder(),
            new ProtocolApplicationHandler());

        ProtocolFrame hello = new ProtocolFrame(
            1, ProtocolSpec.TYPE_HELLO, 0, 10,
            Unpooled.copiedBuffer("client-a", StandardCharsets.UTF_8));

        ProtocolFrame data = new ProtocolFrame(
            1, ProtocolSpec.TYPE_DATA, 0, 11,
            Unpooled.wrappedBuffer(new byte[] {1, 2, 3}));

        try {
            assertFalse(channel.writeInbound(hello));
            ByteBuf helloAck = channel.readOutbound();
            assertNotNull(helloAck);
            try {
                assertArrayEquals(
                    Nt1TestVectors.hex(
                        "4E 54 01 03 03 00 00 00 0A 00 00 00 00"),
                    io.netty.buffer.ByteBufUtil.getBytes(helloAck));
            } finally {
                helloAck.release();
            }

            assertFalse(channel.writeInbound(data));
            ByteBuf dataAck = channel.readOutbound();
            assertNotNull(dataAck);
            try {
                assertArrayEquals(
                    Nt1TestVectors.hex(
                        "4E 54 01 03 03 00 00 00 0B 00 00 00 00"),
                    io.netty.buffer.ByteBufUtil.getBytes(dataAck));
            } finally {
                dataAck.release();
            }
            assertNull(channel.readOutbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    @Test
    void dataBeforeHelloReturnsBadRequest() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new ProtocolFrameEncoder(),
            new ProtocolApplicationHandler());

        ProtocolFrame data = new ProtocolFrame(
            1, ProtocolSpec.TYPE_DATA, 0, 22,
            Unpooled.wrappedBuffer(new byte[] {0x41}));

        try {
            assertFalse(channel.writeInbound(data));
            ByteBuf error = channel.readOutbound();
            assertNotNull(error);
            try {
                assertArrayEquals(
                    Nt1TestVectors.hex(
                        "4E 54 01 7F 03 00 00 00 16 "
                      + "00 00 00 1C "
                      + "00 01 "
                      + "48 45 4C 4C 4F 20 72 65 71 75 69 72 65 64 20 "
                      + "62 65 66 6F 72 65 20 44 41 54 41"),
                    io.netty.buffer.ByteBufUtil.getBytes(error));
            } finally {
                error.release();
            }
            assertFalse(channel.isActive());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

Trong test thứ hai, ERROR payload gồm mã BAD_REQUEST **00 01** và thông điệp UTF-8 **HELLO required before DATA**. Header có payload length 28 byte (2 byte error code + 26 byte message). Response giữ requestId 22 của request bị từ chối. Test xác minh ứng dụng gửi lỗi rồi đóng Channel sau khi write hoàn tất.

Không ghi password/token hoặc payload nhạy cảm thô vào log. Dùng correlation ID, loại lỗi, kích thước và trạng thái để quan sát an toàn.

## 29. Tổ chức tập dữ liệu kiểm chứng độc lập

Một tập test vector tốt phải độc lập với implementation được kiểm tra. Nếu encoder tạo byte và decoder của cùng codebase đọc lại byte đó, hai lỗi đối xứng có thể triệt tiêu nhau và test round-trip vẫn pass. Vì vậy, vector chuẩn cần được review độc lập, ghi rõ từng byte và giữ ổn định qua các lần refactor.

### Cấu trúc một record kiểm chứng

| Thuộc tính | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **vectorId** | Mã duy nhất, không tái sử dụng | NT1-V1 |
| **protocolVersion** | Version của wire format | 1 |
| **transport** | TCP stream hay UDP datagram | TCP |
| **direction** | Request, response hoặc server-to-client | Client request |
| **wireHex** | Byte sequence chính xác | V1 |
| **chunks** | Cách chia byte khi test stream | [4, 5, 9] |
| **expectedFrames** | Type, flags, requestId, payload length và payload | HELLO, id=1 |
| **expectedOutcome** | Accept, reject, wait-more hoặc truncated | Accept |
| **expectedError** | Lỗi protocol cụ thể nếu bị từ chối | CorruptedFrameException |
| **ownershipExpectation** | Message nào phải release/forward | Test release decoded holder |
| **notes** | Giải thích ranh giới hoặc mục tiêu | Header bị chia sau byte 4 |

Không bắt buộc lưu test data dưới dạng JSON; bảng Markdown, file hex, fixture Java hoặc resource test đều có thể dùng. Điều quan trọng là mọi implementation sử dụng **cùng byte sequence và cùng expected outcome**, không tự sinh expected bytes từ encoder đang được kiểm tra.

### Quy tắc viết hex vector

- Viết chữ hoa, mỗi byte đúng hai chữ số hex.
- Dùng dấu cách hoặc xuống dòng để phân nhóm; whitespace không thuộc wire bytes.
- Ghi rõ độ dài tổng frame và payload.
- Không đặt dấu phân cách giữa hai frame trong TCP stream nếu protocol không có delimiter.
- Với vector malformed, nêu rõ byte/field gây lỗi.
- Với vector truncated, ghi số byte thực nhận và số byte cần có.
- Với vector fragmentation, ghi chunk boundaries theo offset, không chỉ ghi “gửi thành nhiều lần”.
- Không dùng ellipsis trong vector được đưa vào automated test; vector phải đầy đủ hoặc mô tả rõ là header-only.

### Bộ vector NT/1 hiện có

| ID | Loại | Kỳ vọng | Dùng để kiểm tra |
| --- | --- | --- | --- |
| V1 | HELLO request | Accept | Encoder/decoder canonical bytes |
| V2 | DATA request | Accept | Big-endian requestId và binary payload |
| V3 | ACK response | Accept | Response flags và payload rỗng |
| V4 | ERROR response | Accept | Error code big-endian và UTF-8 message |
| V5/N14 | Hai frame TCP nối tiếp | Hai frame theo thứ tự | Coalescing |
| N1 | Sai magic | Reject | Header validation |
| N2 | Sai version | Reject | Version policy |
| N3 | Reserved flag | Reject | Không bỏ qua bit chưa định nghĩa |
| N4 | Unknown type | Reject | Type registry |
| N5 | requestId=0 | Reject | Correlation ID |
| N6 | Payload 4097 byte | Reject | Global max |
| N7 | ACK có payload | Reject | Type-specific length |
| N8 | HELLO rỗng | Reject | Payload semantics |
| N9 | Body thiếu ở EOF | Truncated | Cumulation/close |
| N10 | ERROR payload 257 byte | Reject | Type-specific max |
| N11 | DATA rỗng | Reject | Payload semantics |
| N12 | HELLO 129 byte | Reject | Type-specific max |
| N13 | Header 7 byte ở EOF | Truncated | Partial header |
| N15 | Length 0xFFFFFFFF | Reject | Unsigned length trước cast |

### Tách test encoder, decoder và semantics

- **Encoder test:** object → exact byte sequence. So sánh byte-for-byte với vector độc lập.
- **Decoder test:** vector độc lập → fields/payload mong đợi. Không chỉ test bằng output của encoder cùng module.
- **Framing test:** cùng một vector nhưng chia thành nhiều chunk; hoặc nối nhiều vector trong một stream.
- **Validation test:** vector sai → lỗi cụ thể, không phát message và cleanup đúng.
- **Session test:** frame hợp lệ nhưng sai thứ tự state hoặc correlation → response/error phù hợp.
- **Transport test:** socket TCP/UDP thật, TLS, slow peer và close giữa frame.

## 30. Kiểm thử tương thích giữa nhiều implementation

Khi client và server được viết bằng các ngôn ngữ hoặc phiên bản khác nhau, cần test **cross-implementation**. Một Java encoder không nên là nguồn duy nhất tạo vector cho Java decoder; hãy có một bộ fixture chuẩn được review và được tiêu thụ bởi tất cả implementation.

### Ma trận tương thích gợi ý

| Client | Server | Kiểm tra |
| --- | --- | --- |
| Java Netty 4.1 | Java Netty 4.1 | Baseline |
| Java Netty | Implementation ngôn ngữ khác | Big-endian, unsigned length, UTF-8 |
| Client version 1 | Server version 1 | Tương thích chuẩn |
| Client version 1 | Server version mới | Hành vi backward compatibility đã công bố |
| Client version mới | Server version 1 | Từ chối/negotiation rõ ràng |
| TCP client | TCP server | Fragment/coalescing và EOF |
| UDP client | UDP server | Một frame mỗi datagram, trailing bytes bị từ chối |
| TLS client | TLS server | Handshake, certificate, record framing và protocol framing |

### Differential testing

Có thể chạy cùng một vector qua nhiều decoder và so sánh:
- Frame count và thứ tự.
- Version/type/flags/requestId.
- Payload length và bytes.
- Lỗi cụ thể cho vector malformed.
- Trạng thái Channel sau protocol violation.

Nếu một implementation chấp nhận N3 (reserved flag) trong khi implementation khác từ chối, đó là **protocol divergence** cần giải quyết bằng spec/version policy. Không nên sửa test để mọi implementation cùng pass theo hành vi hiện tại nếu hành vi đó trái wire contract.

### Golden vectors phải được review độc lập

Đối với field số, có thể tính expected bytes bằng tay cho các giá trị nhỏ hoặc bằng một reference implementation tối giản độc lập. Đối với payload phức tạp, lưu byte sequence đã review cùng tài liệu schema. Khi thay đổi spec:
1. Tạo version mới hoặc ghi rõ thay đổi tương thích.
2. Bổ sung vector mới.
3. Giữ vector cũ để kiểm tra backward compatibility.
4. Cập nhật expected outcomes cho từng implementation.
5. Không âm thầm sửa vector cũ để che regression.

## 31. Checklist review wire format và bộ vector

Trước khi phát hành protocol hoặc codec, kiểm tra:

1. Có định nghĩa rõ transport, framing và wire format không?
2. Magic/version/type/flags/requestId/payloadLength có offset và độ dài chính xác không?
3. Byte order của mọi field nhiều byte có được chốt không?
4. Length tính payload hay cả header? Max length có gồm header không?
5. Unsigned length được đọc vào kiểu đủ rộng và validate trước khi cast/allocation không?
6. Mỗi type có payload min/max và semantics riêng không?
7. Reserved bits, unknown type, unknown version có policy rõ không?
8. Request ID có correlation rule, wrap/reuse và timeout semantics không?
9. ACK có định nghĩa chính xác điều gì đã hoàn tất không?
10. UTF-8, binary payload, error code và các field phụ có encoding rõ không?
11. TCP fragmentation/coalescing, frame dở dang và EOF có test không?
12. UDP có quy tắc một frame mỗi datagram và giới hạn MTU không?
13. Encoder test so sánh exact bytes với vector độc lập không?
14. Decoder test dùng vector độc lập thay vì chỉ round-trip encoder không?
15. Có vector hợp lệ, malformed, oversize, truncated, reserved flag và unsigned overflow không?
16. ByteBuf ownership được release/forward/retain đúng trong mọi nhánh không?
17. Có test state machine, request correlation và response đến muộn không?
18. Có test cross-version, cross-language và transport thật không?
19. Có TLS, authentication, authorization, rate limit, timeout và backpressure phù hợp không?
20. Có log/metric an toàn để chẩn đoán lỗi mà không ghi payload nhạy cảm hoặc chặn EventLoop không?

## 32. Tài liệu tham khảo và kết luận

- [Netty 4.1 — ByteToMessageDecoder](https://netty.io/4.1/api/io/netty/handler/codec/ByteToMessageDecoder.html): cumulation, decode, decodeLast và xử lý TCP stream.
- [Netty 4.1 — MessageToByteEncoder](https://netty.io/4.1/api/io/netty/handler/codec/MessageToByteEncoder.html): chuyển message thành ByteBuf outbound và vòng đời message được encoder chấp nhận.
- [Netty 4.1 — ByteBufHolder](https://netty.io/4.1/api/io/netty/buffer/ByteBufHolder.html): holder, content, copy/duplicate và reference counting.
- [Netty 4.1 — EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html): kiểm thử inbound/outbound pipeline trong bộ nhớ.
- [Netty 4.1 — LengthFieldBasedFrameDecoder](https://netty.io/4.1/api/io/netty/handler/codec/LengthFieldBasedFrameDecoder.html): length-prefix framing và giới hạn frame.
- [Netty 4.1 — SslHandler](https://netty.io/4.1/api/io/netty/handler/ssl/SslHandler.html): TLS handshake và mã hóa/giải mã record trong pipeline.
- [Netty — Reference-counted objects](https://netty.io/wiki/reference-counted-objects.html): ownership, retain/release và phát hiện leak.
- [RFC 9293 — Transmission Control Protocol (TCP)](https://www.rfc-editor.org/rfc/rfc9293): TCP byte stream, sequencing và transport semantics.
- [RFC 768 — User Datagram Protocol (UDP)](https://www.rfc-editor.org/rfc/rfc768): datagram transport và ngữ nghĩa UDP.

Các ví dụ dùng API Netty **4.1.x** và Java hiện đại; khi triển khai cần đồng bộ phiên bản các module Netty, JUnit Jupiter và runtime Java theo dự án. Các đoạn code minh họa wire contract và test design; worker chưa chạy Gradle hoặc thực thi test theo phạm vi STEP 4.

**Ghi nhớ:** Wire format là hợp đồng byte-level giữa các tiến trình. Một đặc tả tốt nêu rõ **offset, size, byte order, length, type, flags, version, requestId, payload semantics và lỗi**; một bộ test tốt có **golden vectors độc lập** cho byte hợp lệ, byte sai, fragmentation, coalescing, truncated và boundary. Với Netty, hãy dùng cùng validation cho encoder/decoder, kiểm tra unsigned length trước cast/allocation, giữ readerIndex khi frame chưa đủ và chuyển ByteBuf ownership đúng một lần. **Write Future không đồng nghĩa nghiệp vụ đã commit**, TCP không giữ ranh giới message và TLS không thay thế validation. Chỉ khi wire contract, state machine, test vectors và quy tắc tài nguyên được thống nhất, các client/server độc lập mới có thể giao tiếp ổn định qua nhiều phiên bản và transport.
