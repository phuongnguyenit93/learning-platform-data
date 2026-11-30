# DelimiterBasedFrameDecoder và giới hạn delimiter

> **Chương:** Codec và định khung  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — xây dựng client/server mạng bất đồng bộ bằng Netty, hiểu EventLoop, Channel, pipeline handler, codec và transport TCP/UDP; quản lý ByteBuf, reference counting, backpressure, TLS, kiểm thử EmbeddedChannel và tránh chặn EventLoop.

TCP chỉ cung cấp **một luồng byte có thứ tự**. Một lần đọc socket không tương ứng với một message: một câu lệnh có thể bị chia qua nhiều lần `channelRead`, hoặc nhiều câu lệnh có thể đến chung trong một lần đọc. Nếu business handler xử lý từng buffer nhận được như một message hoàn chỉnh, giao thức sẽ lỗi khi chạy dưới tải hoặc khi network phân mảnh dữ liệu.

`DelimiterBasedFrameDecoder` giải quyết trường hợp giao thức dùng **dấu phân cách (delimiter)** để đánh dấu kết thúc frame, ví dụ ký tự xuống dòng `\n`, cặp `\r\n` hoặc byte NUL `0x00`. Decoder tích lũy dữ liệu TCP, tìm delimiter, phát ra từng frame và kiểm soát kích thước tối đa. Bài học này tập trung vào cách cấu hình đúng `maxFrameLength`, `stripDelimiter` và `failFast`, xử lý nhiều delimiter, phục hồi sau frame quá dài, cùng những giới hạn bảo mật của giao thức dựa trên delimiter.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao TCP cần framing và delimiter framing khác ranh giới packet như thế nào.
2. Cấu hình `DelimiterBasedFrameDecoder` với một hoặc nhiều delimiter.
3. Hiểu `maxFrameLength`, `stripDelimiter`, `failFast` và `TooLongFrameException`.
4. Giải thích cách decoder xử lý delimiter bị chia qua nhiều lần đọc, nhiều frame trong một buffer và frame không có delimiter.
5. Hiểu quy tắc chọn delimiter khi có nhiều delimiter cùng xuất hiện.
6. Đặt decoder, `StringDecoder`, encoder và business handler đúng thứ tự trong `ChannelPipeline`.
7. Quản lý vòng đời delimiter `ByteBuf`, cumulation và output frame theo reference counting.
8. Nhận diện parser differential, delimiter injection, oversized frame và nguy cơ giữ kết nối vô hạn.
9. Kiểm thử fragmentation, coalescing, giới hạn frame và hành vi discard bằng `EmbeddedChannel`.

## 2. Vì sao cần framing trên TCP?

Giả sử ứng dụng gửi hai lệnh:

~~~text
PING\n
HELLO\n
~~~

TCP có thể cung cấp chúng theo nhiều cách:

~~~text
Trường hợp A — một lần đọc:
  "PING\nHELLO\n"

Trường hợp B — bị phân mảnh:
  read #1: "PI"
  read #2: "NG\nHE"
  read #3: "LLO\n"

Trường hợp C — delimiter cũng bị chia:
  read #1: "PING\r"
  read #2: "\nHELLO\r"
  read #3: "\n"
~~~

Không có cách nào dựa vào số lần `channelRead` để biết số lệnh. Decoder phải giữ phần byte chưa đủ frame, đợi delimiter, rồi mới phát một message hoàn chỉnh.

~~~mermaid
flowchart LR
    TCP["TCP byte stream"] --> C["ByteToMessageDecoder<br/>cumulation"]
    C --> D["Tìm delimiter"]
    D -->|Chưa đủ frame| C
    D -->|Đã đủ frame| F["ByteBuf frame"]
    F --> S["StringDecoder / codec"]
    S --> B["Business handler"]
~~~

`DelimiterBasedFrameDecoder` kế thừa `ByteToMessageDecoder`. Lớp cha tích lũy các `ByteBuf` nhận từ transport; decoder con quyết định khi nào một frame đã đủ. Một frame có thể là một phần retained view của cumulation, vì vậy downstream cần tuân theo hợp đồng reference counting.

### Delimiter là dấu kết thúc, không phải dấu phân cách packet

| Khái niệm | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| TCP read | Một buffer chứa 20 byte | Kết quả của một lần đọc; không đại diện message. |
| TCP segment | Segment trên mạng | Chi tiết transport; ứng dụng không nên dựa vào ranh giới này. |
| Frame | `PING` | Đơn vị message của protocol ứng dụng. |
| Delimiter | `\n` hoặc `\r\n` | Chuỗi byte báo kết thúc frame. |

Nếu delimiter cũng có thể xuất hiện trong payload, giao thức cần **escaping**, quoting hoặc một cách framing khác như length-prefix. Nếu không, decoder có thể cắt message sớm hơn ý nghĩa nghiệp vụ.

## 3. DelimiterBasedFrameDecoder làm gì?

Constructor phổ biến:

~~~java
new DelimiterBasedFrameDecoder(
    maxFrameLength,
    stripDelimiter,
    failFast,
    delimiter
);
~~~

| Tham số | Ý nghĩa | Quyết định cần đưa ra |
| --- | --- | --- |
| `maxFrameLength` | Độ dài tối đa của phần frame được giải mã. | Chọn giới hạn theo protocol và ngân sách memory. |
| `stripDelimiter` | Có bỏ delimiter khỏi frame output hay không. | `true` thường thuận tiện cho text/business payload. |
| `failFast` | Khi quá giới hạn, có báo lỗi ngay khi phát hiện hay đợi discard hết frame. | Chọn dựa trên chính sách xử lý lỗi và khả năng tiếp tục protocol. |
| `delimiter(s)` | Một hoặc nhiều `ByteBuf` biểu diễn delimiter. | Phải khớp chính xác bytes trên wire và có lifetime ổn định. |

Các overload rút gọn:

~~~java
// stripDelimiter=true, failFast=true:
new DelimiterBasedFrameDecoder(MAX_FRAME, delimiter);

// Chọn có giữ delimiter:
new DelimiterBasedFrameDecoder(MAX_FRAME, false, delimiter);

// Chọn strip và failFast:
new DelimiterBasedFrameDecoder(MAX_FRAME, true, false, delimiter);

// Nhiều delimiter:
new DelimiterBasedFrameDecoder(MAX_FRAME, true, true, delimiterA, delimiterB);
~~~

`maxFrameLength` phải là số dương; delimiter phải không rỗng. Nếu truyền delimiter rỗng, constructor từ chối cấu hình bằng `IllegalArgumentException`. Các constructor đơn giản mặc định `stripDelimiter=true` và `failFast=true`.

### Frame length được tính thế nào?

`maxFrameLength` giới hạn **phần payload trước delimiter**. Nếu `stripDelimiter=false`, frame output có thể dài hơn `maxFrameLength` vì nó chứa thêm delimiter; phần delimiter không được tính vào giới hạn nội dung frame.

Ví dụ `maxFrameLength=4`, delimiter `\n`:

| Dữ liệu nhận | Payload length | Kết quả |
| --- | ---: | --- |
| `AB\n` | 2 | Hợp lệ |
| `ABCD\n` | 4 | Hợp lệ |
| `ABCDE\n` | 5 | Quá giới hạn |
| `\n` | 0 | Frame rỗng, hợp lệ nếu protocol cho phép |

Nếu `stripDelimiter=true`, `ABCD\n` phát frame chứa `ABCD`. Nếu `stripDelimiter=false`, output chứa `ABCD\n` nhưng payload vẫn chỉ dài 4 byte.

**Không nhầm giới hạn với tổng buffer TCP:** một lần đọc có thể chứa nhiều frame hợp lệ và tổng số byte trong lần đọc lớn hơn `maxFrameLength`. Decoder đánh giá từng frame theo delimiter, không coi toàn bộ read buffer là một frame duy nhất.

## 4. Chọn delimiter: LF, CRLF, NUL và chuỗi tùy chỉnh

Một delimiter là **chuỗi byte**, không phải ký tự Java sau khi decode. Các lựa chọn thường gặp:

| Delimiter | Bytes | Trường hợp dùng |
| --- | --- | --- |
| LF | `0x0A` | Text protocol quy định line-feed kết thúc dòng. |
| CRLF | `0x0D 0x0A` | Protocol yêu cầu carriage-return + line-feed. |
| NUL | `0x00` | Một số protocol nhị phân/text cũ dành riêng NUL để kết thúc message. |
| Token tùy chỉnh | Ví dụ `0x1E 0x1F` | Protocol riêng đã quy định chuỗi byte kết thúc. |

Netty có `Delimiters.lineDelimiter()` trả về hai delimiter thường dùng: `\r\n` và `\n`. `Delimiters.nulDelimiter()` trả về delimiter NUL. Các phương thức này hữu ích cho protocol tương ứng, nhưng **không tự quyết định rằng protocol của ứng dụng cho phép mọi kiểu kết thúc dòng**.

### UTF-8 và delimiter ASCII

Nếu payload là UTF-8, delimiter LF `0x0A` vẫn có thể được tìm ở mức byte trước khi decode: byte continuation của UTF-8 nằm trong vùng `0x80..0xBF`, nên không trùng byte LF. Sau khi frame đã tách, `StringDecoder(StandardCharsets.UTF_8)` mới giải mã payload.

Đối với delimiter tùy chỉnh gồm nhiều byte, hãy mã hóa delimiter bằng **đúng charset/protocol encoding** rồi truyền bytes đó cho decoder. Không chuyển payload thành String cho từng lần socket read rồi tìm delimiter trên String; ký tự đa byte có thể bị phân mảnh giữa các lần read.

### Khi nào không nên dùng delimiter framing?

- Payload chứa delimiter tự nhiên và protocol không có escaping.
- Payload nhị phân có thể chứa bất kỳ byte nào, bao gồm NUL/LF.
- Frame có kích thước lớn hoặc cần streaming mà không muốn giữ toàn bộ frame tới delimiter.
- Protocol đã có length field rõ ràng; dùng `LengthFieldBasedFrameDecoder` sẽ phù hợp hơn.
- Protocol yêu cầu CRLF nghiêm ngặt nhưng decoder được cấu hình chấp nhận cả LF độc lập.

## 5. stripDelimiter: giữ hay bỏ dấu kết thúc?

`stripDelimiter=true` (mặc định) trả về frame không chứa delimiter:

~~~java
ByteBuf delimiter = Unpooled.unreleasableBuffer(
    Unpooled.wrappedBuffer(new byte[] { '\n' }));

DelimiterBasedFrameDecoder decoder =
    new DelimiterBasedFrameDecoder(1024, true, true, delimiter);
~~~

Với input `HELLO\n`, downstream nhận `HELLO`. Cách này phù hợp khi delimiter chỉ có vai trò framing.

`stripDelimiter=false` giữ delimiter trong frame output:

~~~java
DelimiterBasedFrameDecoder decoder =
    new DelimiterBasedFrameDecoder(1024, false, true, delimiter);
~~~

Với input `HELLO\n`, downstream nhận `HELLO\n`. Cách này có thể hữu ích khi parser phía sau cần kiểm tra line ending hoặc lưu nguyên dạng wire payload. Tuy nhiên, việc giữ delimiter không thay thế validation: protocol vẫn phải quyết định delimiter nào được chấp nhận.

| Cấu hình | Output của `HELLO\r\n` | Dùng khi |
| --- | --- | --- |
| `stripDelimiter=true` | `HELLO` | Business logic chỉ cần nội dung. |
| `stripDelimiter=false` | `HELLO\r\n` | Parser tiếp theo cần kiểm tra/giữ nguyên kết thúc dòng. |

**Lưu ý:** giữ delimiter làm output frame dài hơn payload theo đúng số byte delimiter. `maxFrameLength` vẫn giới hạn phần trước delimiter.

## 6. failFast: báo lỗi ngay hay sau khi discard?

Khi một frame dài hơn `maxFrameLength`, decoder phải **bỏ phần còn lại của frame đó cho đến delimiter** để có thể tìm điểm bắt đầu frame tiếp theo. `failFast` quyết định thời điểm phát `TooLongFrameException`:

| `failFast` | Thời điểm báo lỗi | Tình trạng discard |
| --- | --- | --- |
| `true` | Ngay khi decoder phát hiện payload vượt giới hạn, dù delimiter chưa tới. | Tiếp tục bỏ bytes của frame quá dài cho tới delimiter. |
| `false` | Sau khi decoder đã đọc tới delimiter và discard xong frame quá dài. | Vẫn bỏ bytes cho tới delimiter, sau đó mới báo lỗi. |

~~~mermaid
sequenceDiagram
    participant Peer
    participant Decoder
    participant Handler as Error handler
    Peer->>Decoder: "ABCDE" (max=4)
    alt failFast=true
        Decoder->>Handler: TooLongFrameException ngay
        Note over Decoder: Tiếp tục discard frame
        Peer->>Decoder: "\n"
        Note over Decoder: Bỏ delimiter, thoát discard
    else failFast=false
        Note over Decoder: Discard bytes, chưa báo lỗi
        Peer->>Decoder: "\n"
        Decoder->>Handler: TooLongFrameException sau discard
    end
    Peer->>Decoder: "OK\n"
    Decoder-->>Handler: Frame "OK"
~~~

**Cả hai chế độ đều có cơ chế discard frame quá dài.** `failFast=true` không có nghĩa decoder ngừng đọc hoặc tự đóng Channel. Việc đóng Channel, ghi log, đếm metric hay tiếp tục nhận frame sau đó là chính sách của application error handler.

### Chọn failFast theo protocol

- **Fail fast + close:** phù hợp khi frame quá dài là vi phạm nghiêm trọng hoặc client có dấu hiệu tấn công. Báo sớm để giảm độ trễ phát hiện, rồi đóng Channel theo policy.
- **Fail fast + tiếp tục discard:** có thể phù hợp khi protocol cho phép bỏ một message lỗi và tiếp tục, nhưng error handler phải hiểu rằng decoder vẫn đang discard frame cũ.
- **Fail after discard:** phù hợp khi muốn chỉ báo lỗi sau khi đã khôi phục được ranh giới frame, nhưng cần giới hạn tài nguyên và timeout để peer không gửi frame không có delimiter mãi.

Nếu error handler đóng Channel ngay khi nhận exception, chế độ `failFast=false` vẫn có thể phù hợp cho policy close; điểm khác biệt là decoder đã bỏ hết frame lỗi trước khi báo.

## 7. Nhiều delimiter: decoder chọn delimiter tạo frame ngắn nhất

`DelimiterBasedFrameDecoder` cho phép truyền nhiều delimiter. Nếu có nhiều delimiter xuất hiện trong buffer, decoder chọn delimiter tạo ra **frame ngắn nhất** (delimiter có vị trí bắt đầu sớm nhất tính từ reader index).

Ví dụ cấu hình hai line ending `\r\n` và `\n`:

~~~text
Input: ABC\nDEF\r\n

Frame 1: ABC       delimiter: \n
Frame 2: DEF       delimiter: \r\n
~~~

Nếu decoder chọn `\r\n` trước chỉ vì đó là delimiter dài hơn, nó có thể coi `ABC\nDEF` là một frame và xử lý sai ranh giới. Quy tắc chọn frame ngắn nhất tránh việc delimiter dài hơn ở phía sau che mất delimiter ngắn xuất hiện trước.

### Delimiters.lineDelimiter()

~~~java
ByteBuf[] lineEndings = Delimiters.lineDelimiter(); // CRLF và LF

DelimiterBasedFrameDecoder decoder =
    new DelimiterBasedFrameDecoder(
        4096,
        true,  // stripDelimiter
        true,  // failFast
        lineEndings
    );
~~~

Đây là lựa chọn tiện lợi khi protocol **cho phép cả LF và CRLF**. Không dùng chỉ vì “text thường có xuống dòng”: một protocol có thể bắt buộc đúng CRLF.

`Delimiters.lineDelimiter()` tạo các `ByteBuf` delimiter mới. Decoder giữ các slice không retain thêm reference; vì vậy không release hoặc mutate delimiter khi decoder còn dùng. Owner tạo delimiter phải release sau khi **mọi decoder tham chiếu nó đã được tháo bỏ**. Với pipeline tạo cho nhiều Channel, dùng các delimiter hằng có lifetime rõ ràng như `ProtocolDelimiters` ở phần dưới.

### Khi cần CRLF nghiêm ngặt

~~~java
DelimiterBasedFrameDecoder strictCrLfDecoder =
    new DelimiterBasedFrameDecoder(
        4096, true, true, ProtocolDelimiters.CRLF);
~~~

Với một delimiter CRLF duy nhất, một LF đứng riêng **không kết thúc frame**. Nếu peer chỉ gửi LF, decoder tiếp tục chờ delimiter CRLF hoặc vượt giới hạn frame. Với giao thức yêu cầu CRLF, cần giữ chính sách này nhất quán trên mọi parser và gateway.

Lưu ý thêm: decoder CRLF chỉ dùng CRLF làm **điểm kết thúc**; nó không tự từ chối một byte LF đơn lẻ nằm bên trong phần payload trước CRLF tiếp theo. Nếu protocol cấm CR/LF bên trong nội dung dòng, hãy validate frame sau khi decode:

~~~java
import io.netty.handler.codec.CorruptedFrameException;

static void validateStrictLine(String line) {
    if (line.indexOf('\r') >= 0 || line.indexOf('\n') >= 0) {
        throw new CorruptedFrameException(
            "CR/LF không được phép xuất hiện bên trong frame");
    }
}
~~~

Đây là validation cho protocol dòng không cho phép CR/LF trong payload; nếu giao thức có escaping hoặc multiline fields thì parser phải giải mã theo quy tắc đó thay vì áp dụng kiểm tra tổng quát này.

### Rủi ro parser differential và delimiter smuggling

Nếu proxy phía trước chấp nhận LF nhưng backend chỉ chấp nhận CRLF (hoặc ngược lại), cùng một byte stream có thể bị chia thành **các frame khác nhau** ở hai tầng. Kẻ tấn công có thể lợi dụng sự khác biệt để làm proxy/backend hiểu số request khác nhau, tương tự các kiểu request smuggling.

Vì vậy:

- Ghi rõ protocol chấp nhận `\n`, `\r\n` hay chỉ một dạng.
- Dùng cùng chính sách framing ở proxy, load balancer, gateway và service.
- Nếu dùng nhiều delimiter, hiểu rõ quy tắc chọn delimiter ngắn nhất.
- Với SMTP hoặc protocol yêu cầu CRLF, không dựa vào cấu hình line decoder dễ dãi rồi hy vọng parser phía sau sẽ từ chối đúng.
- Kiểm thử input có `\n` đơn lẻ, `\r\n`, `\r` đơn lẻ, nhiều delimiter liên tiếp và delimiter xuất hiện trong payload.

Netty lưu ý rằng `LineBasedFrameDecoder` xử lý LF đơn lẻ theo hướng lenient; với protocol đòi CRLF như SMTP, cần xác thực line ending nghiêm ngặt để tránh parser differential. `DelimiterBasedFrameDecoder` với **một delimiter CRLF** là một lựa chọn framing; vẫn cần kiểm tra đầy đủ cú pháp protocol phía sau.

## 8. Giới hạn frame và chống input không giới hạn

Không cấu hình `maxFrameLength` quá lớn chỉ để “tránh lỗi với request dài”. Decoder phải giữ bytes chưa hoàn chỉnh trong cumulation cho tới khi tìm thấy delimiter hoặc đi vào discard mode. Một peer độc hại có thể gửi rất nhiều bytes mà không gửi delimiter.

~~~text
maxFrameLength = 1024

Peer gửi: AAAAAAAAA... (không có delimiter)
           |
           +--> Decoder tích lũy tới giới hạn
           |
           +--> Phát TooLongFrameException theo failFast
           |
           +--> Bỏ các bytes tiếp theo cho tới delimiter
           |
           +--> Sau delimiter mới có thể nhận frame kế tiếp
~~~

### Giới hạn cần đặt theo protocol

| Loại message | Ví dụ giới hạn thiết kế | Cách chọn |
| --- | --- | --- |
| Lệnh điều khiển nhỏ | Vài trăm đến vài KiB | Chỉ cho phép field cần thiết, không nhận payload tùy ý. |
| Dòng text có tham số | Vài KiB hoặc theo đặc tả | Tính cả encoding, escaping và metadata. |
| Giao thức trao đổi record | Theo schema/record size | Có thể dùng length-field nếu payload lớn/nhị phân. |
| Upload hoặc streaming lớn | Không gom cả nội dung thành một frame khổng lồ | Thiết kế chunk/streaming với giới hạn từng chunk và tổng dung lượng. |

Các con số trên là **ví dụ sizing**, không phải giá trị mặc định của Netty. Giới hạn phải dựa trên đặc tả và memory budget của ứng dụng.

### failFast không thay thế timeout

Nếu `failFast=true`, decoder báo lỗi ngay khi vượt max, nhưng nếu error handler giữ Channel mở thì decoder vẫn phải discard cho đến delimiter để khôi phục ranh giới. Một peer có thể gửi từng byte rất chậm và giữ kết nối ở discard state. Hãy phối hợp:

- Read/idle timeout hoặc deadline phù hợp.
- Giới hạn số kết nối và số request đồng thời.
- Giới hạn frame length nhỏ nhất có thể đáp ứng protocol.
- Chính sách đóng Channel khi vi phạm frame size nếu protocol không cho phép phục hồi.
- Metric số lần `TooLongFrameException` và thời gian Channel ở discard state.

**Đừng xem discard mode là miễn phí:** decoder có thể không còn giữ toàn bộ bytes quá dài trong cumulation, nhưng Channel vẫn chiếm socket, EventLoop slot và tài nguyên vận hành cho tới khi delimiter tới hoặc kết nối đóng.

## 9. TCP fragmentation, delimiter bị chia và nhiều frame trong một read

`ByteToMessageDecoder` quản lý cumulation để decoder không cần tự giữ các mảnh input. Khi delimiter bị chia giữa hai lần đọc, decoder phải giữ phần suffix có thể là prefix của delimiter để so khớp ở lần sau.

Ví dụ delimiter CRLF:

~~~text
read #1: "HELLO\r"
                    ^ có thể là đầu delimiter
read #2: "\nWORLD\r\n"

Kết quả:
  frame 1 = "HELLO"
  frame 2 = "WORLD"
~~~

Tương tự, một lần read có thể chứa nhiều frame:

~~~text
read #1: "ONE\nTWO\nTHREE\n"

Kết quả decode:
  "ONE"
  "TWO"
  "THREE"
~~~

Không viết code giả định một lần `channelRead` chỉ tạo một frame. `ByteToMessageDecoder` có thể gọi decode lặp lại khi input còn đủ bytes và decoder tiếp tục tiêu thụ dữ liệu.

### Khi stream kết thúc mà chưa có delimiter

Nếu peer đóng TCP khi buffer còn `PARTIAL` mà chưa có delimiter, decoder không được tự xem phần bytes đó là một frame hoàn chỉnh. Việc xử lý cuối stream phụ thuộc contract của decoder/protocol; delimiter-based framing thông thường cần delimiter để kết thúc frame. Ứng dụng phải quyết định đóng Channel, báo request thiếu dữ liệu hoặc ghi nhận premature close.

Không tự append delimiter vào cuối stream chỉ để làm parser “dễ chạy”: điều đó biến dữ liệu bị cắt cụt thành một message có vẻ hợp lệ.

## 10. ByteBuf delimiter và vòng đời reference counting

Delimiter được truyền dưới dạng `ByteBuf`. `DelimiterBasedFrameDecoder` giữ các view của delimiter để so khớp; implementation Netty tạo `slice` từ phần readable bytes của delimiter, **không retain thêm một reference độc lập**. Vì vậy delimiter backing memory phải còn hợp lệ và không bị mutate trong suốt thời gian decoder sử dụng.

### Mẫu delimiter ổn định cho nhiều Channel

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;

final class ProtocolDelimiters {
    private ProtocolDelimiters() { }

    // Buffer nhỏ, bất biến, sống cùng ứng dụng.
    static final ByteBuf LF = Unpooled.unreleasableBuffer(
        Unpooled.wrappedBuffer(new byte[] { '\n' }));

    static final ByteBuf CRLF = Unpooled.unreleasableBuffer(
        Unpooled.wrappedBuffer(new byte[] { '\r', '\n' }));

    static ByteBuf[] lineEndings() {
        return new ByteBuf[] { CRLF, LF };
    }
}
~~~

`unreleasableBuffer` phù hợp cho delimiter hằng nhỏ có vòng đời ứng dụng. Mỗi Channel vẫn phải tạo **một decoder mới**, nhưng decoder có thể tham chiếu các delimiter bytes bất biến dùng chung. Không ghi vào delimiter và không tự release hằng này trong `channelInactive` của từng Channel.

### Tránh delimiter là pooled buffer tạm thời

~~~java
ByteBuf delimiter = ctx.alloc().buffer(1);
delimiter.writeByte('\n');
DelimiterBasedFrameDecoder decoder =
    new DelimiterBasedFrameDecoder(1024, delimiter);
delimiter.release(); // SAI: decoder đang dùng slice của vùng nhớ này.
~~~

Vì decoder không retain thêm reference cho delimiter view, release delimiter gốc về 0 có thể khiến decoder sử dụng vùng nhớ không còn hợp lệ. Nếu cần delimiter tạo động, hãy thiết kế owner có lifetime dài hơn decoder và chỉ release sau khi mọi decoder dùng nó đã được tháo bỏ; thực tế delimiter protocol thường là hằng, nên dùng một buffer immutable có lifetime rõ ràng.

### Output frame và ownership

Khi tìm thấy delimiter, decoder phát frame dựa trên retained slice của cumulation. Vì vậy downstream phải consume/forward/release theo contract:

| Handler tiếp theo | Hành động |
| --- | --- |
| `StringDecoder` | Decoder chuyển ByteBuf thành String; codec quản lý input reference theo hợp đồng của nó. |
| `SimpleChannelInboundHandler<ByteBuf>` | Mặc định auto-release sau callback. |
| `ChannelInboundHandlerAdapter` | Nếu consume mà không forward, tự release; nếu forward, không release thêm. |
| Handler async | Copy hoặc retain trước khi callback kết thúc; worker trả reference của mình ở mọi nhánh. |

Không giữ frame ByteBuf trong field handler rồi dùng sau khi downstream đã release. Nếu cần lưu dữ liệu, copy sang kiểu immutable hoặc giữ retained reference có cleanup rõ ràng.

## 11. Pipeline: frame trước, decode charset sau

Một pipeline text protocol thường có thứ tự:

~~~text
HEAD
  -> [SslHandler]             (nếu TLS)
  -> [DelimiterBasedFrameDecoder]
  -> [StringDecoder UTF-8]
  -> [StringEncoder UTF-8]
  -> [BusinessHandler]
TAIL
~~~

**Inbound:** bytes từ socket đi từ HEAD tới TAIL; TLS giải mã trước, frame decoder tách message, StringDecoder đổi frame thành String rồi business xử lý.

**Outbound:** lệnh ghi từ business đi ngược về HEAD; StringEncoder chuyển String thành bytes, SslHandler mã hóa trước khi gửi socket. `DelimiterBasedFrameDecoder` chỉ là inbound decoder; nó **không tự thêm delimiter vào response**.

### Ví dụ ChannelInitializer

~~~java
import io.netty.channel.ChannelInitializer;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.codec.DelimiterBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import java.nio.charset.StandardCharsets;

final class TextProtocolInitializer extends ChannelInitializer<SocketChannel> {
    @Override
    protected void initChannel(SocketChannel ch) {
        ch.pipeline()
            .addLast("frame", new DelimiterBasedFrameDecoder(
                4096, true, true, ProtocolDelimiters.LF))
            .addLast("stringDecoder",
                new StringDecoder(StandardCharsets.UTF_8))
            .addLast("stringEncoder",
                new StringEncoder(StandardCharsets.UTF_8))
            .addLast("business", new TextBusinessHandler());
    }
}
~~~

`TextBusinessHandler` là handler ứng dụng tự triển khai. Khi phản hồi, business phải ghi chuỗi có delimiter, ví dụ `ctx.writeAndFlush("OK\n")`, hoặc thêm một encoder chuyên trách để luôn đóng gói delimiter. `StringEncoder` chỉ mã hóa String; nó không tự append `\n`.

### Decoder không được chia sẻ giữa các Channel

`DelimiterBasedFrameDecoder` kế thừa `ByteToMessageDecoder`, có state tích lũy bytes, scan offset và discard state. **Tạo một instance decoder cho mỗi Channel.** Không gắn cùng một instance vào nhiều pipeline bằng `@Sharable`. Các delimiter hằng bất biến có thể được chia sẻ; decoder stateful thì không.

## 12. LineBasedFrameDecoder hay DelimiterBasedFrameDecoder?

Nếu protocol chỉ dùng line ending `\n` hoặc `\r\n`, `LineBasedFrameDecoder` thường rõ ý hơn. `DelimiterBasedFrameDecoder` phù hợp khi cần delimiter tùy chỉnh hoặc nhiều lựa chọn delimiter.

| Tiêu chí | `LineBasedFrameDecoder` | `DelimiterBasedFrameDecoder` |
| --- | --- | --- |
| Dấu kết thúc | LF và CRLF | Một hoặc nhiều delimiter tùy chọn |
| Cấu hình delimiter tùy chỉnh | Không | Có |
| Cấu hình max length | Có | Có |
| `stripDelimiter`, `failFast` | Có | Có |
| Use case | Text line protocol | NUL, token kết thúc tùy chỉnh, line endings được chỉ định |
| Rủi ro parser differential | Có thể chấp nhận LF đơn theo cách lenient | Có thể chấp nhận nhiều delimiter và chọn frame ngắn nhất |

Nếu cần **CRLF nghiêm ngặt**, không dùng mặc định line decoder theo cách chấp nhận LF độc lập rồi bỏ qua validation. Hãy cấu hình delimiter CRLF duy nhất hoặc dùng parser protocol có strict validation.

## 13. Khi nào dùng length-field thay vì delimiter?

Delimiter framing đơn giản và dễ đọc với text protocol, nhưng không phù hợp mọi payload:

| Protocol/message | Cơ chế phù hợp |
| --- | --- |
| Dòng lệnh kết thúc bằng newline | Delimiter-based hoặc line-based frame decoder |
| Message kết thúc bằng NUL và payload cấm NUL | Delimiter-based |
| Binary payload có thể chứa mọi byte | Length-field framing |
| Fixed-size record | `FixedLengthFrameDecoder` |
| HTTP | HTTP codec chuyên dụng |
| UDP datagram | Datagram boundary đã là ranh giới packet; parse payload theo protocol, không dùng TCP stream delimiter để tách datagram |

Nếu delimiter có thể xuất hiện trong payload, phải định nghĩa escaping/unescaping rõ ràng. Ví dụ một text protocol có thể escape newline bên trong field; decoder chỉ tách theo newline vật lý, sau đó application parser xử lý escape. Nếu protocol không có quy tắc escaping, chọn length-prefix thường dễ kiểm soát hơn.

## 14. Ví dụ TCP text protocol: frame, decode và business

Ví dụ này dùng:

- LF `\n` làm delimiter.
- `maxFrameLength=4096` byte cho payload của một dòng.
- Bỏ delimiter khỏi frame output.
- Báo lỗi sớm khi dòng vượt giới hạn.
- Decode UTF-8 **sau khi** đã tách frame.

### Cấu hình pipeline

~~~java
import io.netty.channel.ChannelInitializer;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.codec.DelimiterBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import java.nio.charset.StandardCharsets;

final class CommandInitializer extends ChannelInitializer<SocketChannel> {
    @Override
    protected void initChannel(SocketChannel ch) {
        ch.pipeline()
            .addLast("frameDecoder",
                new DelimiterBasedFrameDecoder(
                    4096, true, true, ProtocolDelimiters.LF))
            .addLast("stringDecoder",
                new StringDecoder(StandardCharsets.UTF_8))
            .addLast("stringEncoder",
                new StringEncoder(StandardCharsets.UTF_8))
            .addLast("commandHandler", new CommandHandler());
    }
}
~~~

`CommandHandler` là business handler của ứng dụng. Khi nhận `String command`, handler có thể xử lý rồi phản hồi bằng `ctx.writeAndFlush("OK\n")`. `StringEncoder` không tự thêm LF; delimiter phải được ghi rõ trong response hoặc do một encoder outbound chuyên biệt thêm vào.

### Business handler tối giản

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

final class CommandHandler extends SimpleChannelInboundHandler<String> {
    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String command) {
        if ("PING".equals(command)) {
            ctx.writeAndFlush("PONG\n");
        } else {
            ctx.writeAndFlush("ERR:UNKNOWN_COMMAND\n");
        }
    }

    @Override
    public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
        System.err.println("Protocol error: " + cause);
        ctx.close();
    }
}
~~~

Vì handler nhận `String`, không phải `ByteBuf`, nó không phải tự release buffer frame. `StringDecoder` thực hiện chuyển đổi trước đó. Nếu muốn handler làm việc trực tiếp với `ByteBuf`, phải hiểu ownership của frame retained slice và release hoặc forward đúng contract.

## 15. EmbeddedChannel: kiểm thử fragmentation và nhiều frame

`EmbeddedChannel` cho phép kiểm tra decoder trong bộ nhớ, không cần mở TCP socket. Bài test dưới đây chứng minh:

1. Một frame có thể đến qua hai lần `writeInbound`.
2. Nhiều frame có thể nằm trong một input buffer.
3. Khi `stripDelimiter=false`, delimiter vẫn có trong frame output.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.DelimiterBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import java.nio.charset.StandardCharsets;

public final class DelimiterFramingTest {
    private static final int MAX_FRAME = 32;

    static EmbeddedChannel newLineChannel(boolean stripDelimiter) {
        return new EmbeddedChannel(
            new DelimiterBasedFrameDecoder(
                MAX_FRAME, stripDelimiter, true, ProtocolDelimiters.LF),
            new StringDecoder(StandardCharsets.UTF_8)
        );
    }

    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    static void testFragmentedAndCoalesced() {
        EmbeddedChannel ch = newLineChannel(true);
        try {
            ch.writeInbound(Unpooled.copiedBuffer(
                "HEL", StandardCharsets.UTF_8));
            check(ch.readInbound() == null,
                "Chưa có delimiter thì chưa được phát frame");

            ch.writeInbound(Unpooled.copiedBuffer(
                "LO\nNEXT\n", StandardCharsets.UTF_8));
            check("HELLO".equals(ch.readInbound()), "Sai frame đầu");
            check("NEXT".equals(ch.readInbound()), "Sai frame thứ hai");
            check(ch.readInbound() == null, "Không được tạo frame dư");
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    static void testDelimiterSplitAcrossReads() {
        EmbeddedChannel ch = new EmbeddedChannel(
            new DelimiterBasedFrameDecoder(
                MAX_FRAME, true, true, ProtocolDelimiters.CRLF),
            new StringDecoder(StandardCharsets.UTF_8)
        );
        try {
            ch.writeInbound(Unpooled.copiedBuffer(
                "HELLO\r", StandardCharsets.UTF_8));
            check(ch.readInbound() == null,
                "CR chưa đủ thành delimiter CRLF");

            ch.writeInbound(Unpooled.copiedBuffer(
                "\n", StandardCharsets.UTF_8));
            check("HELLO".equals(ch.readInbound()),
                "Decoder phải ghép được delimiter bị phân mảnh");
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    static void testKeepDelimiter() {
        EmbeddedChannel ch = newLineChannel(false);
        try {
            ch.writeInbound(Unpooled.copiedBuffer(
                "OK\n", StandardCharsets.UTF_8));
            check("OK\n".equals(ch.readInbound()),
                "stripDelimiter=false phải giữ LF");
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    public static void main(String[] args) {
        testFragmentedAndCoalesced();
        testDelimiterSplitAcrossReads();
        testKeepDelimiter();
        System.out.println("Delimiter framing: PASS");
    }
}
~~~

`StringDecoder` trả `String`, nên test không phải release object nhận từ `readInbound()`. Nếu bỏ `StringDecoder` và đọc trực tiếp `ByteBuf`, test phải release từng buffer lấy ra, kể cả khi assertion thất bại.

## 16. EmbeddedChannel: maxFrameLength, failFast và discard recovery

Test sau ghi nhận `TooLongFrameException` thay vì đóng Channel ngay, để chứng minh decoder có thể bỏ frame lỗi và xử lý frame hợp lệ tiếp theo. Đây là test cho **chính sách recovery**; production có thể chọn đóng Channel khi frame quá dài.

~~~java
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.DelimiterBasedFrameDecoder;
import io.netty.handler.codec.TooLongFrameException;
import io.netty.handler.codec.string.StringDecoder;
import java.nio.charset.StandardCharsets;

public final class FrameLimitTest {
    static final class ErrorRecorder extends ChannelInboundHandlerAdapter {
        Throwable lastError;

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
            lastError = cause; // Test giữ Channel mở để kiểm tra recovery.
        }
    }

    static void check(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    static void testFailFast(boolean failFast) {
        ErrorRecorder errors = new ErrorRecorder();
        EmbeddedChannel ch = new EmbeddedChannel(
            new DelimiterBasedFrameDecoder(
                4, true, failFast, ProtocolDelimiters.LF),
            new StringDecoder(StandardCharsets.UTF_8),
            errors
        );

        try {
            // 5 bytes, vượt max=4 nhưng chưa có delimiter.
            ch.writeInbound(Unpooled.copiedBuffer(
                "12345", StandardCharsets.UTF_8));

            if (failFast) {
                check(errors.lastError instanceof TooLongFrameException,
                    "failFast=true phải báo ngay khi vượt max");
            } else {
                check(errors.lastError == null,
                    "failFast=false chưa báo khi frame chưa kết thúc");
            }

            // Delimiter kết thúc frame quá dài; decoder discard phần này.
            ch.writeInbound(Unpooled.copiedBuffer(
                "6\n", StandardCharsets.UTF_8));
            check(errors.lastError instanceof TooLongFrameException,
                "Frame quá dài phải được báo lỗi");

            // ErrorRecorder không đóng Channel: frame tiếp theo vẫn được xử lý.
            ch.writeInbound(Unpooled.copiedBuffer(
                "OK\n", StandardCharsets.UTF_8));
            check("OK".equals(ch.readInbound()),
                "Decoder không phục hồi sau oversized frame");
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    static void testExactLimit() {
        EmbeddedChannel ch = new EmbeddedChannel(
            new DelimiterBasedFrameDecoder(
                4, true, true, ProtocolDelimiters.CRLF),
            new StringDecoder(StandardCharsets.UTF_8)
        );
        try {
            ch.writeInbound(Unpooled.copiedBuffer(
                "1234\r\n", StandardCharsets.UTF_8));
            check("1234".equals(ch.readInbound()),
                "Frame đúng maxFrameLength phải hợp lệ");
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    public static void main(String[] args) {
        testFailFast(true);
        testFailFast(false);
        testExactLimit();
        System.out.println("Frame length / failFast: PASS");
    }
}
~~~

**Cách đọc test:**

- `failFast=true`: exception được ghi nhận khi input `12345` đến, dù chưa có LF.
- `failFast=false`: chưa báo lỗi cho tới khi `6\n` kết thúc frame và decoder discard xong.
- Cả hai chế độ đều loại bỏ frame quá dài; `OK\n` tiếp theo được tách thành frame mới vì test cố tình không đóng Channel trong `exceptionCaught`.
- `testExactLimit` chứng minh payload dài đúng 4 byte được chấp nhận; cả hai byte CRLF đều không tính vào payload limit.

Trong server thật, error handler có thể chọn đóng Channel ngay sau `TooLongFrameException`. Khi đó không có frame tiếp theo được xử lý, dù decoder đã có cơ chế discard.

## 17. Kiểm thử nhiều delimiter và parser policy

Với hai delimiter CRLF và LF, decoder chọn delimiter tạo frame ngắn nhất:

~~~java
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.DelimiterBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import java.nio.charset.StandardCharsets;

public final class MultipleDelimiterTest {
    public static void main(String[] args) {
        EmbeddedChannel ch = new EmbeddedChannel(
            new DelimiterBasedFrameDecoder(
                64, true, true, ProtocolDelimiters.lineEndings()),
            new StringDecoder(StandardCharsets.UTF_8)
        );
        try {
            ch.writeInbound(Unpooled.copiedBuffer(
                "ABC\nDEF\r\n", StandardCharsets.UTF_8));

            if (!"ABC".equals(ch.readInbound())) {
                throw new AssertionError("Sai frame trước LF");
            }
            if (!"DEF".equals(ch.readInbound())) {
                throw new AssertionError("Sai frame trước CRLF");
            }
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
~~~

Test này chứng minh cơ chế lựa chọn delimiter; nó **không** khẳng định chấp nhận đồng thời LF/CRLF là đúng cho mọi protocol. Hãy viết test riêng cho các byte sequence không hợp lệ mà protocol cần từ chối, đặc biệt khi nhiều hệ thống parse cùng một stream.

## 18. Các lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân | Cách sửa |
| --- | --- | --- |
| Business handler nhận chuỗi bị chia đôi | Decode String trước khi frame TCP hoàn chỉnh. | Đặt `DelimiterBasedFrameDecoder` trước `StringDecoder`. |
| Một lần đọc chứa nhiều command nhưng chỉ xử lý một | Giả định một `channelRead` tương ứng một message. | Dùng ByteToMessageDecoder và xử lý nhiều frame trong một input. |
| Frame không bao giờ được phát | Peer chưa gửi delimiter đúng byte sequence. | Kiểm tra encoding, CRLF/LF/NUL và protocol contract. |
| Dòng CRLF bị giữ ký tự `\r` | Chỉ cấu hình LF và `stripDelimiter=true`. | Dùng cả CRLF hoặc delimiter phù hợp với protocol. |
| Dòng LF đơn bị chấp nhận ngoài ý muốn | Dùng `Delimiters.lineDelimiter()` hoặc `LineBasedFrameDecoder` lenient. | Dùng CRLF duy nhất và validate frame nếu protocol nghiêm ngặt. |
| `TooLongFrameException` | Payload vượt `maxFrameLength`. | Đặt max theo protocol, giới hạn payload và xử lý exception có chủ đích. |
| Memory tăng khi peer không gửi delimiter | Frame chưa hoàn tất hoặc nhiều Channel giữ cumulation. | Giới hạn max frame, timeout và số kết nối; đóng peer vi phạm. |
| Sau oversized frame, các frame sau bị lệch | Error handler đóng Channel hoặc decoder chưa discard tới delimiter. | Chọn policy close/recover rõ ràng; hiểu `failFast`. |
| Delimiter xuất hiện trong payload làm frame bị cắt | Protocol không escape/reserve delimiter. | Dùng escaping hoặc length-field framing. |
| Test refCnt/leak cảnh báo | Output frame retained slice không được downstream consume/release. | Release khi consume hoặc forward đúng ownership. |
| Một decoder dùng chung cho nhiều Channel gây lỗi | `ByteToMessageDecoder` giữ cumulation/discard state theo Channel. | Tạo decoder mới trong mỗi `ChannelInitializer.initChannel`. |
| Thay đổi nội dung delimiter làm decoder sai | Delimiter buffer bị mutate trong khi decoder giữ slice. | Dùng delimiter bất biến có lifetime ổn định. |
| Dùng delimiter pooled rồi release ngay sau constructor | Decoder giữ non-retained slice của delimiter. | Giữ backing buffer sống tới hết lifetime decoder; dùng hằng unpooled immutable. |
| Response không có delimiter | `StringEncoder` chỉ mã hóa, không thêm dấu kết thúc. | Ghi rõ `\n`/`\r\n` hoặc thêm outbound delimiter encoder. |
| UTF-8 bị lỗi khi có ký tự đa byte | Decode từng socket read trước framing hoặc charset không thống nhất. | Frame ở mức byte trước, rồi decode bằng charset protocol. |
| Decoder báo lỗi sớm nhưng Channel vẫn tồn tại | `failFast` chỉ phát exception, không tự close Channel. | Error handler quyết định close hay recover. |

## 19. Bài tập thực hành

1. **Fragmentation:** gửi `HELLO\n` thành ba mảnh `HE`, `LL`, `O\n` vào `EmbeddedChannel`. Xác nhận chỉ một frame `HELLO` được phát.
2. **Coalescing:** gửi `A\nB\nC\n` trong một lần `writeInbound`. Đọc đủ ba frame và không có frame dư.
3. **stripDelimiter:** chạy test với `stripDelimiter=true` và `false`, so sánh output bytes.
4. **Giới hạn chính xác:** đặt `maxFrameLength=8`. Kiểm tra 8 byte payload được chấp nhận, 9 byte bị từ chối; thử delimiter nhiều byte để xác nhận giới hạn không tính delimiter.
5. **failFast:** lặp test với `true`/`false`, ghi lại thời điểm exception và kiểm tra decoder discard đúng frame quá dài.
6. **Recovery:** sau oversized frame, gửi một frame hợp lệ. Thử hai error policy: tiếp tục Channel và đóng Channel.
7. **Nhiều delimiter:** cấu hình LF và CRLF, thử `ABC\nDEF\r\n`, `ABC\r\nDEF\n` và delimiter lặp liên tiếp.
8. **Strict CRLF:** chỉ cấu hình CRLF, gửi LF đơn và kiểm tra parser không âm thầm coi nó là kết thúc hợp lệ. Thêm validator cho CR/LF nằm trong payload nếu protocol cấm.
9. **Delimiter injection:** gửi payload có newline nằm trong field. Thiết kế escaping hoặc chuyển sang length-prefix để không tạo frame ngoài ý muốn.
10. **Memory ownership:** nhận frame ByteBuf trực tiếp từ decoder, consume/release đúng. Thử cố tình quên release trong test rồi bật leak detector để quan sát.
11. **Timeout:** mở Channel nhưng không gửi delimiter; sau deadline đóng Channel và đo số buffer/cumulation còn được giữ.
12. **TLS:** đặt `SslHandler` trước frame decoder và xác nhận delimiter được tìm trên plaintext đã giải mã, không phải TLS ciphertext.

## 20. Câu hỏi tự đánh giá

1. **Vì sao TCP cần frame decoder?** TCP là byte stream, không bảo đảm một lần đọc tương ứng một message.
2. **`DelimiterBasedFrameDecoder` có xử lý delimiter bị chia qua hai lần read không?** Có; `ByteToMessageDecoder` tích lũy dữ liệu và decoder đợi đủ delimiter.
3. **`maxFrameLength` tính cả delimiter không?** Không; giới hạn áp dụng cho phần payload trước delimiter.
4. **`stripDelimiter=true` làm gì?** Bỏ delimiter khỏi frame output.
5. **`failFast=true` có tự đóng Channel không?** Không; nó báo `TooLongFrameException` sớm, application quyết định close/recover.
6. **`failFast=false` có giữ toàn bộ frame quá dài trong memory tới delimiter không?** Decoder discard phần dữ liệu vượt giới hạn khi tiếp tục nhận, rồi báo lỗi khi delimiter tới.
7. **Khi có nhiều delimiter, decoder chọn thế nào?** Chọn delimiter tạo frame ngắn nhất.
8. **`Delimiters.lineDelimiter()` chấp nhận gì?** CRLF và LF; chỉ dùng khi protocol chấp nhận cả hai.
9. **Vì sao parser differential nguy hiểm?** Proxy và backend có thể chia cùng byte stream thành frame khác nhau.
10. **`DelimiterBasedFrameDecoder` có được đánh dấu `@Sharable` không?** Không; nó kế thừa ByteToMessageDecoder có state/cumulation theo Channel.
11. **Có thể release delimiter ByteBuf ngay sau khi tạo decoder không?** Không; decoder giữ slice không retain backing memory độc lập.
12. **`StringEncoder` có tự thêm newline không?** Không; phải ghi delimiter trong message hoặc dùng encoder riêng.
13. **Khi nào dùng LengthFieldBasedFrameDecoder?** Khi payload nhị phân/tùy ý hoặc protocol có length prefix, delimiter không an toàn.
14. **UDP có cần delimiter để xác định packet boundary không?** Không; datagram đã có ranh giới gói, nhưng payload vẫn cần parser theo protocol.
15. **Frame quá dài nhưng error handler không đóng Channel thì sao?** Decoder discard tới delimiter và có thể tiếp tục với frame sau; policy phải được thiết kế rõ.

**Tiêu chí hoàn thành:** Bạn cấu hình được delimiter đúng với protocol, hiểu giới hạn frame và failFast, xử lý đúng fragmentation/coalescing, biết chọn một hay nhiều delimiter mà không tạo parser differential, đặt codec đúng pipeline và kiểm thử được oversized frame, discard/recovery cùng ownership của output ByteBuf.

## 21. Tài liệu tham khảo chính thức

- [Netty 4.2 — `DelimiterBasedFrameDecoder`](https://netty.io/4.2/api/io/netty/handler/codec/DelimiterBasedFrameDecoder.html): constructors, nhiều delimiter, `maxFrameLength`, `stripDelimiter` và `failFast`.
- [Netty 4.2 — mã nguồn `DelimiterBasedFrameDecoder`](https://netty.io/4.2/xref/io/netty/handler/codec/DelimiterBasedFrameDecoder.html): cách decoder giữ delimiter view, discard oversized frame và phát retained frame.
- [Netty 4.2 — `Delimiters`](https://netty.io/4.2/api/io/netty/handler/codec/Delimiters.html): delimiter CRLF/LF và NUL có sẵn.
- [Netty 4.2 — `LineBasedFrameDecoder`](https://netty.io/4.2/api/io/netty/handler/codec/LineBasedFrameDecoder.html): line ending, max length và lưu ý LF lenient.
- [Netty 4.2 — `ByteToMessageDecoder`](https://netty.io/4.2/api/io/netty/handler/codec/ByteToMessageDecoder.html): cumulation, decode loop, lifecycle và yêu cầu không chia sẻ decoder.
- [Netty 4.2 — `TooLongFrameException`](https://netty.io/4.2/api/io/netty/handler/codec/TooLongFrameException.html): lỗi khi frame vượt giới hạn.
- [Netty 4.2 — `StringDecoder`](https://netty.io/4.2/api/io/netty/handler/codec/string/StringDecoder.html) và [`StringEncoder`](https://netty.io/4.2/api/io/netty/handler/codec/string/StringEncoder.html): chuyển đổi giữa ByteBuf và String.
- [Netty 4.2 — `EmbeddedChannel`](https://netty.io/4.2/api/io/netty/channel/embedded/EmbeddedChannel.html): kiểm thử decoder/pipeline trong bộ nhớ.
- [Netty 4.2 — `ByteBuf`](https://netty.io/4.2/api/io/netty/buffer/ByteBuf.html) và [`ReferenceCounted`](https://netty.io/4.2/api/io/netty/util/ReferenceCounted.html): lifetime của frame và delimiter buffer.

> **Ghi nhớ:** `DelimiterBasedFrameDecoder` tách TCP byte stream thành frame theo delimiter; `maxFrameLength` bảo vệ giới hạn payload, `stripDelimiter` quyết định có giữ dấu kết thúc và `failFast` quyết định lúc báo lỗi frame quá dài. Chọn delimiter nhất quán với protocol, kiểm tra parser differential, giữ delimiter buffer sống và bất biến, đồng thời tạo một decoder riêng cho mỗi Channel.
