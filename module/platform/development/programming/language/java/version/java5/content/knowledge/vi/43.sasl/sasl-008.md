# wrap, unwrap khi cơ chế hỗ trợ lớp bảo vệ

## 1. Lớp bảo vệ dữ liệu trong SASL

SASL (Simple Authentication and Security Layer) cung cấp khung thương lượng cơ chế xác thực giữa client và server. Một số cơ chế chỉ xác thực danh tính; một số cơ chế còn thương lượng được lớp bảo vệ dữ liệu sau khi handshake hoàn tất.

Hai phương thức `wrap()` và `unwrap()` thực hiện lớp bảo vệ đó:

- `wrap()` nhận dữ liệu ứng dụng dạng byte và tạo SASL token để truyền đi.
- `unwrap()` nhận token từ peer và khôi phục dữ liệu ứng dụng ban đầu sau khi kiểm tra lớp bảo vệ.

Ở chiều client → server, client gọi `SaslClient.wrap()` và server gọi `SaslServer.unwrap()`. Ở chiều server → client, server gọi `SaslServer.wrap()` và client gọi `SaslClient.unwrap()`.

`wrap()`/`unwrap()` không tự gửi dữ liệu qua socket, không tạo frame của giao thức ứng dụng và không thay thế việc quản lý kết nối. Ứng dụng vẫn phải chuyển token nguyên vẹn đến peer và bảo toàn thứ tự dữ liệu.

## 2. Quality of Protection (QOP)

Khả năng dùng lớp bảo vệ phụ thuộc QOP (quality of protection) được hai bên thương lượng khi xác thực:

| QOP | Ý nghĩa | Có thể dùng wrap/unwrap |
| --- | --- | --- |
| `auth` | Chỉ xác thực; không có lớp bảo vệ dữ liệu SASL | Không |
| `auth-int` | Bảo vệ tính toàn vẹn; phát hiện dữ liệu bị sửa đổi | Có |
| `auth-conf` | Bảo vệ tính toàn vẹn và tính bí mật bằng mã hóa | Có |

`auth-int` không mã hóa nội dung. Người quan sát trên đường truyền vẫn có thể đọc payload nếu transport không có lớp mã hóa khác. Nếu dữ liệu cần bí mật, yêu cầu `auth-conf` hoặc dùng một kênh bảo mật như TLS theo thiết kế hệ thống.

`auth-conf` cung cấp cả integrity và confidentiality theo cơ chế SASL đã chọn. Chi tiết thuật toán, kích thước overhead và giới hạn thông điệp phụ thuộc cơ chế SASL cụ thể.

## 3. Cấu hình QOP trước khi tạo SASL session

Java SASL API dùng thuộc tính `Sasl.QOP` để cấu hình danh sách QOP chấp nhận. Danh sách là các giá trị phân cách bằng dấu phẩy, theo thứ tự ưu tiên:

```java
import java.util.HashMap;
import java.util.Map;
import javax.security.sasl.Sasl;

Map<String, String> props = new HashMap<String, String>();
props.put(Sasl.QOP, "auth-conf,auth-int");
```

Ví dụ này thể hiện chính sách chấp nhận bảo vệ dữ liệu, ưu tiên confidentiality trước integrity-only. Cần áp dụng chính sách tương thích ở cả client và server; cơ chế thực tế phải hỗ trợ ít nhất một giá trị chung.

Nếu nghiệp vụ bắt buộc mã hóa ở lớp SASL, chỉ cho phép:

```java
props.put(Sasl.QOP, "auth-conf");
```

Nếu thêm `auth` vào cuối danh sách, hệ thống có thể thương lượng xuống mức chỉ xác thực khi hai bên không có QOP mạnh hơn chung. Đây là một quyết định chính sách, không nên thêm như fallback vô điều kiện.

Không suy ra QOP đã chọn chỉ từ cấu hình đầu vào. Sau khi handshake hoàn tất, phải đọc giá trị thương lượng thực tế bằng `getNegotiatedProperty(Sasl.QOP)`.

## 4. Chỉ wrap/unwrap sau khi handshake hoàn tất

Quy trình SASL gồm giai đoạn xác thực và giai đoạn truyền dữ liệu ứng dụng:

1. Client và server tạo SASL session với cơ chế và chính sách tương thích.
2. Hai bên trao đổi challenge/response cho đến khi xác thực hoàn tất.
3. Kiểm tra `isComplete()` và QOP thực tế.
4. Nếu QOP là `auth-int` hoặc `auth-conf`, dùng `wrap()`/`unwrap()` cho dữ liệu ứng dụng.
5. Khi kết thúc session, gọi `dispose()` để giải phóng tài nguyên của SASL context.

Trong quá trình handshake, dữ liệu challenge/response được xử lý bằng `evaluateChallenge()` và `evaluateResponse()`. Không đưa các token handshake qua `unwrap()` như thể chúng là dữ liệu ứng dụng đã được wrap.

`wrap()`/`unwrap()` chỉ hợp lệ sau khi authentication hoàn tất và cơ chế đã thương lượng QOP có lớp bảo vệ. Gọi quá sớm hoặc khi QOP là `auth` có thể làm phát sinh `IllegalStateException`.

## 5. Kiểm tra QOP đã thương lượng

Có thể dùng một hàm kiểm tra chung cho client hoặc server:

```java
import javax.security.sasl.Sasl;
import javax.security.sasl.SaslClient;
import javax.security.sasl.SaslServer;

static String requireSecurityLayer(Object saslSession) {
    String qop;

    if (saslSession instanceof SaslClient) {
        SaslClient client = (SaslClient) saslSession;
        if (!client.isComplete()) {
            throw new IllegalStateException(
                    "SASL client authentication is incomplete");
        }
        qop = (String) client.getNegotiatedProperty(Sasl.QOP);
    } else if (saslSession instanceof SaslServer) {
        SaslServer server = (SaslServer) saslSession;
        if (!server.isComplete()) {
            throw new IllegalStateException(
                    "SASL server authentication is incomplete");
        }
        qop = (String) server.getNegotiatedProperty(Sasl.QOP);
    } else {
        throw new IllegalArgumentException("Unsupported SASL session");
    }

    if (!"auth-int".equals(qop) && !"auth-conf".equals(qop)) {
        throw new IllegalStateException(
                "Negotiated QOP does not provide a SASL security layer");
    }
    return qop;
}
```

Trong ứng dụng thực tế, có thể viết hai helper có kiểu tham số cụ thể để tránh kiểm tra `instanceof`. Điểm quan trọng là xác nhận QOP đã thương lượng, thay vì tin rằng cấu hình yêu cầu ban đầu chắc chắn được chọn.

## 6. Client wrap và server unwrap

Khi client gửi một message ứng dụng, client bảo vệ message bằng `SaslClient.wrap()`:

```java
import javax.security.sasl.Sasl;
import javax.security.sasl.SaslClient;
import javax.security.sasl.SaslException;

static byte[] protectClientMessage(
        SaslClient client, byte[] plaintext)
        throws SaslException {

    if (!client.isComplete()) {
        throw new IllegalStateException("SASL handshake is incomplete");
    }

    String qop = (String) client.getNegotiatedProperty(Sasl.QOP);
    if (!"auth-int".equals(qop) && !"auth-conf".equals(qop)) {
        throw new IllegalStateException("SASL security layer is unavailable");
    }

    return client.wrap(plaintext, 0, plaintext.length);
}
```

Server nhận token đã được truyền qua transport và gọi `SaslServer.unwrap()`:

```java
import javax.security.sasl.Sasl;
import javax.security.sasl.SaslServer;
import javax.security.sasl.SaslException;

static byte[] recoverAtServer(
        SaslServer server, byte[] token)
        throws SaslException {

    if (!server.isComplete()) {
        throw new IllegalStateException("SASL handshake is incomplete");
    }

    String qop = (String) server.getNegotiatedProperty(Sasl.QOP);
    if (!"auth-int".equals(qop) && !"auth-conf".equals(qop)) {
        throw new IllegalStateException("SASL security layer is unavailable");
    }

    return server.unwrap(token, 0, token.length);
}
```

Kết quả `unwrap()` là payload ban đầu nếu token hợp lệ và đúng trạng thái session. Nếu integrity check thất bại, token sai định dạng hoặc cơ chế phát hiện lỗi bảo vệ, phương thức có thể ném `SaslException`.

## 7. Chiều server wrap và client unwrap

Lớp bảo vệ hoạt động hai chiều. Khi server trả dữ liệu ứng dụng, server gọi `SaslServer.wrap()`:

```java
import javax.security.sasl.Sasl;
import javax.security.sasl.SaslException;
import javax.security.sasl.SaslServer;

static byte[] protectServerMessage(
        SaslServer server, byte[] plaintext)
        throws SaslException {

    if (!server.isComplete()) {
        throw new IllegalStateException("SASL handshake is incomplete");
    }

    String qop = (String) server.getNegotiatedProperty(Sasl.QOP);
    if (!"auth-int".equals(qop) && !"auth-conf".equals(qop)) {
        throw new IllegalStateException("SASL security layer is unavailable");
    }

    return server.wrap(plaintext, 0, plaintext.length);
}
```

Client nhận token và gọi `SaslClient.unwrap()`:

```java
import javax.security.sasl.Sasl;
import javax.security.sasl.SaslClient;
import javax.security.sasl.SaslException;

static byte[] recoverAtClient(
        SaslClient client, byte[] token)
        throws SaslException {

    if (!client.isComplete()) {
        throw new IllegalStateException("SASL handshake is incomplete");
    }

    String qop = (String) client.getNegotiatedProperty(Sasl.QOP);
    if (!"auth-int".equals(qop) && !"auth-conf".equals(qop)) {
        throw new IllegalStateException("SASL security layer is unavailable");
    }

    return client.unwrap(token, 0, token.length);
}
```

Hai đầu phải sử dụng đúng cặp session đã hoàn tất handshake trên cùng kết nối. Không tạo một SASL session mới để unwrap token được tạo bởi session khác.

## 8. Token SASL và framing của transport

`wrap()` trả về một mảng byte token. Trên TCP, socket chỉ cung cấp luồng byte, không giữ ranh giới message. Ứng dụng cần dùng framing của protocol hiện có hoặc định nghĩa frame riêng để bên nhận biết token bắt đầu và kết thúc ở đâu.

Ví dụ frame đơn giản có tiền tố độ dài 4 byte:

```java
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.io.IOException;

static final int MAX_TOKEN_BYTES = 1024 * 1024;

static void writeToken(
        DataOutputStream output, byte[] token)
        throws IOException {

    if (token == null || token.length > MAX_TOKEN_BYTES) {
        throw new IOException("Invalid SASL token size");
    }

    output.writeInt(token.length);
    output.write(token);
    output.flush();
}

static byte[] readToken(DataInputStream input)
        throws IOException {

    int length = input.readInt();
    if (length < 0 || length > MAX_TOKEN_BYTES) {
        throw new IOException("Invalid SASL token length");
    }

    byte[] token = new byte[length];
    input.readFully(token);
    return token;
}
```

Đây là ví dụ framing do ứng dụng tự định nghĩa, không phải format frame bắt buộc của SASL. Nếu protocol đang dùng đã có length prefix hoặc message boundary, hãy dùng framing của protocol đó thay vì thêm một lớp không cần thiết.

Không dùng ký tự phân cách như newline để tách token nhị phân. Token có thể chứa mọi giá trị byte. Khi đọc từ TCP stream, phải đọc đủ frame trước khi gọi `unwrap()`; một lần `read()` không bảo đảm trả đủ số byte yêu cầu.

Giới hạn kích thước frame trước khi cấp phát mảng giúp tránh input length bất thường làm tiêu thụ bộ nhớ. Giá trị giới hạn cần phù hợp với protocol, cơ chế SASL và giới hạn tài nguyên của ứng dụng.

## 9. Kích thước dữ liệu và giới hạn buffer

Token sau `wrap()` thường lớn hơn plaintext vì có thể chứa header, integrity tag, padding hoặc metadata của cơ chế. Không giả định:

- Kích thước token bằng kích thước plaintext.
- Một message lớn luôn có thể truyền bằng một lần `wrap()`.
- `MAX_TOKEN_BYTES` của ứng dụng tự động bằng giới hạn buffer SASL.

SASL định nghĩa các thuộc tính liên quan đến kích thước như `Sasl.MAX_BUFFER` và `Sasl.RAW_SEND_SIZE`. Sau khi thương lượng, ứng dụng có thể đọc negotiated properties tương ứng để biết giới hạn mà cơ chế đã thống nhất. Tên và ý nghĩa cụ thể cần được hiểu theo hợp đồng JDK/provider đang dùng.

Nếu payload lớn hơn giới hạn raw send của session:

1. Chia dữ liệu ứng dụng thành các message/chunk phù hợp với giới hạn.
2. Gọi `wrap()` riêng cho từng chunk.
3. Đóng gói mỗi token bằng framing của protocol.
4. Bên nhận đọc đủ token rồi gọi `unwrap()` theo đúng thứ tự.
5. Ghép plaintext chunk theo message protocol của ứng dụng.

Không tự cắt một token đã wrap thành nhiều phần rồi gọi `unwrap()` riêng từng phần. Transport có thể chia nhỏ byte stream khi truyền, nhưng bên nhận phải tái tạo nguyên vẹn token trước khi đưa vào SASL.

## 10. Bảo toàn thứ tự và trạng thái session

Các cơ chế có lớp integrity/confidentiality thường duy trì trạng thái theo session, ví dụ sequence number hoặc trạng thái chống replay. Vì vậy:

- Bảo toàn thứ tự token theo chiều gửi.
- Không xử lý `wrap()` đồng thời trên cùng session nếu có thể làm đảo thứ tự message.
- Không gọi `unwrap()` đồng thời hoặc đảo thứ tự token trên cùng session.
- Không dùng SASL client/server context cho nhiều kết nối độc lập.
- Không bỏ qua token lỗi rồi tiếp tục giải mã các token sau như thể session vẫn đồng bộ.

Thiết kế đơn giản và an toàn là tuần tự hóa thao tác bảo vệ/khôi phục trên mỗi SASL session, đồng thời để các kết nối khác có session riêng.

Không coi byte array trả về là dữ liệu có thể chỉnh sửa tùy ý trước khi gửi. Bất kỳ thay đổi nào trên token có thể làm integrity verification thất bại.

## 11. Xử lý lỗi và kết thúc session

Các lỗi thường gặp:

| Tình huống | Kết quả/exception thường gặp | Xử lý |
| --- | --- | --- |
| Handshake chưa hoàn tất | `IllegalStateException` | Hoàn tất authentication trước khi wrap/unwrap |
| QOP là `auth` | Không có security layer; thao tác wrap/unwrap không hợp lệ | Thương lượng QOP có bảo vệ hoặc không gọi các phương thức này |
| Token bị sửa hoặc sai cơ chế | `SaslException` | Từ chối message và xử lý session theo chính sách bảo mật |
| Token bị cắt cụt hoặc frame sai | Lỗi framing hoặc `SaslException` | Xem là lỗi protocol, không đưa payload thiếu vào unwrap |
| Message vượt giới hạn | `SaslException` hoặc lỗi giới hạn của protocol/provider | Chia chunk theo giới hạn đã thương lượng |
| Hai bên dùng session khác nhau | Integrity/decryption thất bại | Đồng bộ vòng đời session và handshake |

Khi gặp lỗi integrity hoặc unwrap, không tự chuyển sang truyền plaintext để cứu kết nối. Việc fallback như vậy làm mất bảo vệ và có thể tạo downgrade path. Tùy protocol, đóng kết nối hoặc đánh dấu session không còn sử dụng được.

Khi kết thúc, gọi `dispose()` trên `SaslClient` hoặc `SaslServer` để giải phóng tài nguyên và trạng thái nhạy cảm mà implementation quản lý. Không tiếp tục dùng session sau khi dispose.

## 12. QOP và chính sách bảo mật

Chọn QOP theo dữ liệu và threat model:

| Nhu cầu | Chính sách |
| --- | --- |
| Chỉ cần xác thực, transport đã được bảo vệ bởi TLS | Có thể dùng `auth` nếu kiến trúc và policy cho phép |
| Cần phát hiện sửa đổi ở SASL layer nhưng có thể đọc nội dung | `auth-int` |
| Cần cả integrity và confidentiality ở SASL layer | `auth-conf` |
| Không chấp nhận downgrade khỏi confidentiality | Chỉ cho phép `auth-conf`; từ chối nếu không thương lượng được |

TLS và SASL security layer có thể cùng xuất hiện trong một kiến trúc. Hãy xác định lớp nào chịu trách nhiệm xác thực peer, mã hóa, integrity và channel binding. Không mặc định rằng `auth-conf` thay thế mọi yêu cầu cấu hình TLS, kiểm tra chứng thư hoặc xác thực endpoint.

Không log plaintext nhạy cảm, token xác thực hoặc toàn bộ token nhị phân trong log ứng dụng. Nếu cần chẩn đoán, ghi kích thước, loại QOP, session identifier không nhạy cảm và trạng thái lỗi theo chính sách.

## 13. Ví dụ luồng dữ liệu hai chiều

Giả sử client và server đã hoàn tất handshake, xác nhận QOP là `auth-conf`, và transport đã có các hàm gửi/nhận frame:

```java
// Client gửi request.
byte[] request = "GET-ACCOUNT".getBytes("UTF-8");
byte[] requestToken = client.wrap(
        request, 0, request.length);
writeToken(clientOutput, requestToken);

// Server nhận và khôi phục request.
byte[] receivedRequestToken = readToken(serverInput);
byte[] receivedRequest = server.unwrap(
        receivedRequestToken, 0, receivedRequestToken.length);

// Server tạo response và wrap.
byte[] response = "ACCOUNT-OK".getBytes("UTF-8");
byte[] responseToken = server.wrap(
        response, 0, response.length);
writeToken(serverOutput, responseToken);

// Client nhận và khôi phục response.
byte[] receivedResponseToken = readToken(clientInput);
byte[] receivedResponse = client.unwrap(
        receivedResponseToken, 0, receivedResponseToken.length);
```

Đây là phần data layer sau handshake; biến client, server, stream và framing phải được tạo từ cùng một kết nối thực tế. Trong code đầy đủ, cần xử lý exception, giới hạn message size, charset protocol và cleanup session.

## 14. Các lỗi thường gặp

| Lỗi | Vì sao sai | Cách xử lý |
| --- | --- | --- |
| Gọi `wrap()` trước khi handshake hoàn tất | Chưa có khóa/trạng thái bảo vệ đã thương lượng | Chỉ dùng sau khi `isComplete()` |
| Nghĩ QOP `auth` cũng có thể wrap | `auth` chỉ xác thực | Kiểm tra negotiated QOP là `auth-int` hoặc `auth-conf` |
| Chỉ cấu hình client QOP | Server có thể không chấp nhận hoặc chọn policy khác | Cấu hình policy tương thích ở hai phía |
| Tin vào QOP đã yêu cầu | Giá trị thực tế có thể khác do negotiation | Đọc `getNegotiatedProperty(Sasl.QOP)` |
| Cho rằng `auth-int` mã hóa payload | Integrity không đồng nghĩa confidentiality | Dùng `auth-conf` hoặc TLS nếu cần bí mật |
| Gửi token mà không có framing | TCP không giữ ranh giới message | Dùng protocol frame hoặc length prefix |
| Dùng delimiter text cho token nhị phân | Byte token có thể chứa delimiter | Dùng framing theo độ dài hoặc framing sẵn có |
| Gọi `unwrap()` trên từng mảnh TCP | Một mảnh đọc không nhất thiết là token đầy đủ | Tái tạo frame rồi mới unwrap |
| Đảo thứ tự token | Có thể làm sai sequence state hoặc message order | Tuần tự hóa trên mỗi session |
| Chia sẻ session giữa nhiều connection | Trạng thái bảo vệ không còn khớp | Mỗi connection có SASL session riêng |
| Bỏ qua lỗi unwrap rồi tiếp tục | Có thể làm mất đồng bộ và che giấu tấn công | Từ chối message, thường đóng session |
| Fallback sang plaintext khi wrap lỗi | Tạo downgrade và mất bảo vệ | Fail closed theo policy |
| Không gọi `dispose()` | Giữ lại tài nguyên/session state | Dispose khi connection kết thúc |

## 15. Bài tập tự kiểm tra

### Bài 1: QOP

QOP nào chỉ xác thực mà không cung cấp SASL security layer?

**Đáp án:** `auth`. `wrap()`/`unwrap()` cần QOP có integrity hoặc confidentiality.

### Bài 2: Integrity và confidentiality

`auth-int` khác `auth-conf` ở điểm nào?

**Đáp án:** `auth-int` bảo vệ tính toàn vẹn; `auth-conf` bảo vệ cả tính toàn vẹn và tính bí mật.

### Bài 3: Chiều client → server

Client dùng phương thức nào để bảo vệ message, server dùng phương thức nào để khôi phục?

**Đáp án:** Client gọi `SaslClient.wrap()`, server gọi `SaslServer.unwrap()`.

### Bài 4: Kiểm tra negotiation

Vì sao phải đọc `getNegotiatedProperty(Sasl.QOP)` sau handshake?

**Đáp án:** Cấu hình là danh sách mong muốn/chấp nhận; QOP thực tế là kết quả thương lượng giữa hai peer và cơ chế.

### Bài 5: Framing

Vì sao không thể giả định một lần `SocketInputStream.read()` trả về trọn token?

**Đáp án:** TCP là byte stream, không bảo toàn ranh giới message. Phải đọc frame đầy đủ theo protocol trước khi unwrap.

### Bài 6: Token lớn

Nếu plaintext lớn hơn `Sasl.RAW_SEND_SIZE`, ứng dụng nên làm gì?

**Đáp án:** Chia dữ liệu ứng dụng thành chunk phù hợp, wrap từng chunk và truyền mỗi token theo framing; không cắt token đã wrap thành các token con.

### Bài 7: Lỗi integrity

Khi `unwrap()` thất bại vì token không hợp lệ, có nên thử parse token như plaintext không?

**Đáp án:** Không. Từ chối dữ liệu và xử lý session theo policy; fallback plaintext có thể tạo lỗ hổng downgrade.

### Bài 8: Session lifecycle

Khi kết nối đóng, API nào dùng để giải phóng SASL client/server context?

**Đáp án:** Gọi `dispose()` trên `SaslClient` hoặc `SaslServer`.

## 16. Tài liệu đối chiếu

- [Java SE 25 API — SaslClient](https://docs.oracle.com/en/java/javase/25/docs/api/java.security.sasl/javax/security/sasl/SaslClient.html): handshake, wrap, unwrap, negotiated properties và dispose.
- [Java SE 25 API — SaslServer](https://docs.oracle.com/en/java/javase/25/docs/api/java.security.sasl/javax/security/sasl/SaslServer.html): server-side wrap/unwrap và lifecycle.
- [Java SE 25 API — Sasl](https://docs.oracle.com/en/java/javase/25/docs/api/java.security.sasl/javax/security/sasl/Sasl.html): QOP, buffer properties và hằng số SASL.
- [RFC 4422 — Simple Authentication and Security Layer (SASL)](https://www.rfc-editor.org/rfc/rfc4422): framework SASL, security layer và quality of protection.
- [RFC 4752 — Security Mechanisms for the Internet Key Exchange Protocol](https://www.rfc-editor.org/rfc/rfc4752): ví dụ cơ chế SASL và cách thương lượng QOP trong một giao thức cụ thể.

**Ghi nhớ:** Chỉ dùng wrap/unwrap sau khi handshake hoàn tất và QOP thực tế là auth-int hoặc auth-conf. Client wrap/server unwrap ở chiều request; server wrap/client unwrap ở chiều response. Token cần framing nguyên vẹn, giới hạn kích thước và bảo toàn thứ tự trên mỗi session. Khi integrity thất bại, fail closed và dispose session khi kết thúc.
