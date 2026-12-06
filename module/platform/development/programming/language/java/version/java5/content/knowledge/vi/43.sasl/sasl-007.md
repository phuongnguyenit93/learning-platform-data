# Chất lượng bảo vệ được thương lượng trong SASL

## 1. QOP là gì và vì sao ứng dụng phải quan tâm?

SASL (*Simple Authentication and Security Layer*) là framework để hai phía thương lượng cơ chế xác thực và, nếu cơ chế hỗ trợ, thiết lập lớp bảo vệ dữ liệu sau xác thực. Một phiên SASL có thể chỉ xác thực danh tính, hoặc còn bảo vệ dữ liệu ứng dụng khỏi bị sửa đổi và đọc trộm trên đường truyền.

QOP (*Quality of Protection*) mô tả mức bảo vệ mà SASL security layer cung cấp cho dữ liệu trao đổi sau khi xác thực hoàn tất. Java cung cấp SASL API trong package `javax.security.sasl` từ Java 5; các API này vẫn có trong JDK hiện đại.

Ba mức QOP tiêu chuẩn thường gặp:

- `auth`: chỉ xác thực, không tạo lớp bảo vệ toàn vẹn hay bí mật cho dữ liệu ứng dụng sau xác thực.
- `auth-int`: bảo vệ tính toàn vẹn, giúp phát hiện dữ liệu bị sửa đổi; nội dung không được mã hóa để giữ bí mật.
- `auth-conf`: bảo vệ tính toàn vẹn và tính bí mật; dữ liệu được bảo vệ khỏi sửa đổi và đọc trộm theo cơ chế của SASL mechanism.

QOP không phải tên một thuật toán mã hóa và cũng không phải phiên bản TLS. Cơ chế SASL được chọn mới quyết định cách thực hiện cụ thể. Không phải mechanism hoặc provider nào cũng hỗ trợ mọi mức QOP.

Trong module `JAVA_VERSION_JAVA5`, bài học tập trung vào cách cấu hình mức bảo vệ, hiểu sự khác nhau giữa QOP được yêu cầu và QOP thực tế được thương lượng, rồi áp dụng chính sách trước khi cho phép trao đổi dữ liệu nghiệp vụ.

Sau bài học, bạn có thể:

1. Phân biệt `auth`, `auth-int` và `auth-conf`.
2. Cấu hình `Sasl.QOP` ở client và server.
3. Hiểu vai trò của mechanism/provider trong việc thương lượng QOP.
4. Kiểm tra QOP thực tế sau khi SASL authentication hoàn tất.
5. Dùng `wrap()` và `unwrap()` khi có security layer.
6. Giới hạn kích thước dữ liệu, xử lý framing và lỗi bảo vệ.
7. Xây dựng chính sách không hạ cấp QOP ngoài ý muốn.
8. Phân biệt SASL data protection với TLS, authentication và authorization.

## 2. QOP nằm ở đâu trong phiên SASL?

Một phiên SASL thường có các giai đoạn:

1. Hai phía chọn SASL mechanism có thể sử dụng.
2. Client và server trao đổi challenge/response theo mechanism.
3. Mechanism xác thực danh tính và thương lượng các thuộc tính được hỗ trợ, bao gồm QOP nếu mechanism có hỗ trợ.
4. Khi xác thực hoàn tất, hai phía kiểm tra thuộc tính đã thương lượng.
5. Nếu có security layer, dữ liệu ứng dụng được bảo vệ qua `wrap()` và `unwrap()`.
6. Khi phiên kết thúc, hai phía giải phóng trạng thái SASL.

Sơ đồ tổng quát:

```mermaid
sequenceDiagram
    participant C as SASL Client
    participant S as SASL Server
    participant A as Application Data
    C->>S: Mechanism selection / initial response
    S-->>C: Challenge
    C->>S: Response
    S-->>C: Challenge or completion
    Note over C,S: Authentication and QOP negotiation
    C->>C: Check negotiated QOP
    S->>S: Check negotiated QOP
    A->>C: Plain application bytes
    C->>S: wrap() protected token
    S->>S: unwrap() and verify
    S->>A: Recovered application bytes
```

Chi tiết message phụ thuộc mechanism và giao thức ứng dụng. SASL API cung cấp đối tượng client/server để xử lý exchange; ứng dụng chịu trách nhiệm chuyển các challenge/response qua transport và không gửi application data trước khi xác thực hoàn tất.

QOP chỉ có ý nghĩa khi mechanism hỗ trợ security layer. Một phiên hoàn tất authentication với QOP `auth` không tự động bảo vệ các message ứng dụng tiếp theo.

## 3. Ba mức QOP tiêu chuẩn

| QOP | Xác thực | Toàn vẹn dữ liệu | Bí mật dữ liệu |
| --- | --- | --- | --- |
| `auth` | Có | Không do SASL security layer cung cấp | Không do SASL security layer cung cấp |
| `auth-int` | Có | Có | Không |
| `auth-conf` | Có | Có | Có |

### 3.1. auth — chỉ xác thực

`auth` xác nhận danh tính theo mechanism đã chọn. Sau khi hoàn tất, dữ liệu ứng dụng không được SASL security layer bảo vệ khỏi sửa đổi hoặc đọc trộm.

Mức này có thể phù hợp khi một lớp bảo vệ khác đã bảo vệ toàn bộ transport, ví dụ TLS được cấu hình và xác minh đúng. Tuy nhiên, không được suy luận rằng mọi kết nối dùng `auth` đều đã an toàn; phải đánh giá transport thực tế.

Nếu dữ liệu chứa thông tin nhạy cảm và không có lớp bảo vệ độc lập, `auth` không đáp ứng yêu cầu bí mật hoặc toàn vẹn cho application data.

### 3.2. auth-int — xác thực và toàn vẹn

`auth-int` cung cấp kiểm tra toàn vẹn cho dữ liệu được gửi qua SASL security layer. Bên nhận có thể phát hiện message bị sửa đổi hoặc giả mạo theo cơ chế của mechanism.

Mức này không mã hóa nội dung. Một bên quan sát được lưu lượng vẫn có thể đọc dữ liệu nếu không có lớp mã hóa khác.

Dùng `auth-int` khi yêu cầu toàn vẹn quan trọng nhưng tính bí mật được giải quyết ở tầng khác hoặc dữ liệu không cần giữ kín.

### 3.3. auth-conf — xác thực, toàn vẹn và bí mật

`auth-conf` bổ sung bảo vệ bí mật cho dữ liệu, đồng thời duy trì bảo vệ toàn vẹn. Đây thường là lựa chọn SASL mạnh nhất trong ba giá trị QOP tiêu chuẩn.

Mức này phù hợp khi SASL security layer phải tự bảo vệ application data trên transport không cung cấp mã hóa đáng tin cậy. Hiệu năng và thuật toán thực tế phụ thuộc mechanism/provider, kích thước message và cấu hình.

Không mặc định rằng `auth-conf` luôn thay thế được TLS. TLS còn bảo vệ metadata và toàn bộ kênh transport theo cách riêng; lựa chọn lớp nào cần dựa trên threat model và giao thức.

## 4. QOP được yêu cầu khác QOP thực tế

Ứng dụng thường truyền một danh sách QOP mong muốn qua thuộc tính `Sasl.QOP`. Danh sách này thể hiện các mức được chấp nhận và thứ tự ưu tiên theo contract của SASL API/mechanism.

Ví dụ:

```java
Map<String, Object> props = new HashMap<String, Object>();
props.put(Sasl.QOP, "auth-conf,auth-int");
```

Cấu hình trên biểu thị ứng dụng chấp nhận `auth-conf` và `auth-int` theo thứ tự ưu tiên. Nó không chứng minh phiên cuối cùng đã chọn `auth-conf`.

Kết quả còn phụ thuộc:

- Mechanism được chọn.
- Khả năng của SASL provider ở cả hai phía.
- QOP mà client và server cùng chấp nhận.
- Chính sách và cách lựa chọn của mechanism.
- Các giới hạn khác được thương lượng trong phiên.

Vì vậy, sau khi authentication hoàn tất, ứng dụng phải đọc `Sasl.QOP` từ negotiated properties và so sánh với mức tối thiểu được chính sách cho phép. Không chỉ kiểm tra danh sách đã gửi lúc khởi tạo.

## 5. Cấu hình Sasl.QOP

`Sasl.QOP` là tên property chuẩn trong `javax.security.sasl.Sasl`. Giá trị là danh sách chuỗi QOP, phân tách bằng dấu phẩy; các giá trị chuẩn là `auth`, `auth-int` và `auth-conf`.

Ví dụ chính sách:

| Giá trị property | Ý nghĩa |
| --- | --- |
| `auth-conf` | Chỉ chấp nhận confidentiality |
| `auth-conf,auth-int` | Ưu tiên confidentiality, cho phép integrity |
| `auth-int,auth-conf` | Ưu tiên integrity theo thứ tự khai báo, vẫn chấp nhận confidentiality |
| `auth` | Chỉ authentication |
| Không cấu hình | Cơ chế mặc định của SASL API là `auth` |

Thứ tự danh sách là thông tin ưu tiên cho quá trình lựa chọn theo mechanism. Không coi thứ tự đó là bằng chứng rằng mechanism chắc chắn chọn giá trị đầu tiên; hãy kiểm tra negotiated property.

Nếu hệ thống bắt buộc bảo mật dữ liệu, tránh bỏ trống property rồi dựa vào default `auth`. Cấu hình rõ mức tối thiểu và từ chối phiên không đáp ứng.

## 6. Cấu hình ở SASL client

Client tạo `SaslClient` thông qua `Sasl.createSaslClient()`. Danh sách mechanism thể hiện thứ tự lựa chọn; map properties mang theo chính sách QOP và các tùy chọn khác; `CallbackHandler` cung cấp thông tin cần thiết cho mechanism.

Ví dụ cấu hình client chỉ chấp nhận `auth-conf`:

```java
import java.util.HashMap;
import java.util.Map;
import javax.security.auth.callback.CallbackHandler;
import javax.security.sasl.Sasl;
import javax.security.sasl.SaslClient;
import javax.security.sasl.SaslException;

Map<String, Object> props = new HashMap<String, Object>();
props.put(Sasl.QOP, "auth-conf");

String[] mechanisms = new String[] { "GSSAPI" };

SaslClient client = Sasl.createSaslClient(
        mechanisms,
        authorizationId,
        protocol,
        serverName,
        props,
        callbackHandler);

if (client == null) {
    throw new SaslException(
            "No SASL client mechanism is available");
}
```

`GSSAPI` là tên mechanism dùng trong ví dụ; khả năng triển khai và cấu hình phụ thuộc provider, Kerberos environment và runtime. Ứng dụng không nên giả định mọi JDK cài đặt đều có cùng mechanism hoặc cùng khả năng QOP.

Nếu factory không tìm được mechanism phù hợp, `createSaslClient()` có thể trả về `null`. Đây là lỗi khởi tạo xác thực cần xử lý rõ, không được tự chuyển sang một cơ chế yếu hơn mà không có chính sách cho phép.

## 7. Cấu hình ở SASL server

Server tạo `SaslServer` cho một mechanism cụ thể. Server phải định nghĩa mức QOP được chấp nhận và kiểm tra negotiated property trước khi xử lý application data.

Ví dụ:

```java
import java.util.HashMap;
import java.util.Map;
import javax.security.auth.callback.CallbackHandler;
import javax.security.sasl.Sasl;
import javax.security.sasl.SaslException;
import javax.security.sasl.SaslServer;

Map<String, Object> props = new HashMap<String, Object>();
props.put(Sasl.QOP, "auth-conf");

SaslServer server = Sasl.createSaslServer(
        "GSSAPI",
        protocol,
        serverName,
        props,
        callbackHandler);

if (server == null) {
    throw new SaslException(
            "No SASL server mechanism is available");
}
```

Server cần cấu hình mechanism và credential/trust context phù hợp. QOP property không thay thế callback xác thực hoặc chính sách authorization.

Đối với dịch vụ nhạy cảm, server nên áp dụng chính sách tối thiểu độc lập với client. Không để client tự quyết định rằng `auth` là đủ chỉ vì client muốn tương thích.

## 8. Thương lượng QOP giữa hai phía

Giả sử client và server có các danh sách:

| Phía | Danh sách QOP |
| --- | --- |
| Client | `auth-conf,auth-int` |
| Server | `auth-int,auth-conf` |

Hai phía có phần giao là `auth-conf` và `auth-int`. Mechanism/provider thực hiện lựa chọn theo quy tắc của nó và chính sách đã cấu hình.

Nếu server chỉ cho phép `auth-conf` còn client chỉ có `auth-int`, không có mức chung. Ứng dụng phải xem đây là lỗi thương lượng và từ chối kết nối.

Không tự động thử lại bằng `auth` khi không có mức chung. Hành vi fallback như vậy có thể làm giảm bảo vệ mà người vận hành không nhận ra.

Cũng không suy đoán QOP từ tên mechanism. Một mechanism có thể có nhiều mức bảo vệ hoặc chỉ hỗ trợ một mức; negotiated property mới là thông tin cần dùng cho quyết định cuối.

## 9. Chỉ đọc negotiated property sau khi authentication hoàn tất

`SaslClient` và `SaslServer` có trạng thái hoàn tất qua `isComplete()`. Chỉ đọc negotiated properties sau khi exchange đã hoàn tất thành công.

Client:

```java
if (!client.isComplete()) {
    throw new IllegalStateException(
            "SASL authentication is not complete");
}

Object negotiatedQop =
        client.getNegotiatedProperty(Sasl.QOP);

if (!"auth-conf".equals(negotiatedQop)) {
    throw new SaslException(
            "Required SASL QOP was not negotiated");
}
```

Server kiểm tra tương tự:

```java
if (!server.isComplete()) {
    throw new IllegalStateException(
            "SASL authentication is not complete");
}

Object negotiatedQop =
        server.getNegotiatedProperty(Sasl.QOP);

if (!"auth-conf".equals(negotiatedQop)) {
    throw new SaslException(
            "Server policy requires auth-conf");
}
```

Nếu property không có hoặc giá trị không nằm trong allowlist, không được diễn giải thành mức bảo vệ mặc định an toàn. Hãy từ chối phiên hoặc xử lý theo một chính sách fallback đã được phê duyệt và kiểm thử.

Nên kiểm tra cả hai phía nếu ứng dụng kiểm soát client lẫn server. Server phải tự bảo vệ chính sách của mình ngay cả khi client tuyên bố đã yêu cầu mức QOP mạnh.

## 10. SASL security layer và wrap/unwrap

Sau khi xác thực hoàn tất, nếu negotiated QOP là `auth-int` hoặc `auth-conf` và mechanism cung cấp security layer, dữ liệu ứng dụng cần đi qua `wrap()` trước khi gửi và `unwrap()` sau khi nhận.

Ví dụ phía client:

```java
byte[] message = applicationMessage;

byte[] protectedToken = client.wrap(
        message,
        0,
        message.length);

// Gửi protectedToken qua transport theo framing của giao thức.
```

Phía nhận:

```java
byte[] protectedToken = readSaslTokenFromTransport();

byte[] plaintext = server.unwrap(
        protectedToken,
        0,
        protectedToken.length);

// Chỉ chuyển plaintext đã được kiểm tra tới application protocol.
```

`SaslServer` cũng cung cấp `wrap()` và `unwrap()` cho chiều dữ liệu ngược lại. Tất cả thao tác phải theo đúng chiều gửi/nhận và trạng thái phiên của từng đối tượng SASL.

Với QOP `auth`, không có SASL security layer bảo vệ application data. Không gọi wrap/unwrap như thể authentication-only đã mã hóa hoặc xác thực toàn vẹn dữ liệu sau handshake.

Nếu wrap/unwrap thất bại, message bị từ chối hoặc token không hợp lệ, xử lý như lỗi bảo mật của phiên. Không chuyển dữ liệu thô chưa được bảo vệ tới tầng nghiệp vụ khi chính sách yêu cầu security layer.

## 11. Framing và transport sau wrap

`wrap()` trả về một token byte đã được SASL mechanism bảo vệ. Transport phải chuyển token này nguyên vẹn tới peer và peer phải đưa đúng token vào `unwrap()`.

TCP là byte stream, không giữ ranh giới message. Một lần socket read có thể chỉ nhận một phần token hoặc nhiều token nối tiếp. Vì vậy, giao thức ứng dụng phải định nghĩa framing rõ ràng, ví dụ độ dài token theo định dạng đã thống nhất.

Quy trình nhận:

1. Đọc phần header framing.
2. Kiểm tra độ dài token theo giới hạn cho phép.
3. Đọc đủ token theo length đã xác thực.
4. Đưa token vào `unwrap()`.
5. Chỉ chuyển plaintext đã giải mã và xác minh cho tầng trên.

Không giả định một lần `wrap()` tương ứng với một TCP packet hoặc một lần `read()`. Không ghép các mảnh token sai thứ tự hoặc bỏ qua byte còn lại.

Nếu giao thức đã quy định framing SASL riêng, tuân thủ chính xác chuẩn đó. Không tự tạo framing mới khi tích hợp vào một protocol hiện hữu.

## 12. Kích thước buffer và giới hạn token

SASL có các property liên quan đến kích thước:

- `Sasl.MAX_BUFFER` mô tả giới hạn buffer nhận được cấu hình/trao đổi theo SASL API.
- `Sasl.RAW_SEND_SIZE` mô tả kích thước tối đa của dữ liệu thô có thể đưa vào security layer để gửi sau khi tính đến overhead của cơ chế bảo vệ.

Ứng dụng nên đọc negotiated property theo kiểu dữ liệu mà provider trả về, áp dụng giới hạn phù hợp và chia dữ liệu lớn thành các phần có kích thước hợp lệ trước khi wrap.

Không gửi một mảng byte vô hạn vào wrap. Cần giới hạn:

- Kích thước plaintext mỗi message.
- Kích thước token sau khi wrap.
- Tổng dữ liệu chờ gửi/nhận.
- Số token đang chờ xử lý.
- Thời gian xử lý và số phiên đồng thời.

Giới hạn của SASL mechanism không thay thế giới hạn request ở HTTP/TCP hoặc giới hạn bộ nhớ của ứng dụng. Khi token lớn hơn ngưỡng giao thức, từ chối hoặc chia message theo framing của protocol thay vì cấp phát tùy ý.

## 13. Chính sách lựa chọn QOP theo độ nhạy dữ liệu

QOP nên được quyết định từ threat model và loại dữ liệu, không phải chỉ từ hiệu năng.

| Tình huống | Chính sách có thể chọn | Lý do |
| --- | --- | --- |
| Dữ liệu nhạy cảm đi qua mạng không tin cậy, không có TLS bảo vệ phù hợp | Bắt buộc `auth-conf` | Cần cả bí mật và toàn vẹn |
| Nội dung không cần bí mật nhưng phải phát hiện sửa đổi | `auth-int` | Có toàn vẹn mà không mã hóa SASL payload |
| TLS đã bảo vệ transport đúng cách, SASL chỉ dùng xác thực danh tính | Có thể dùng `auth` theo threat model | TLS cung cấp bảo vệ kênh độc lập |
| Không có QOP đáp ứng yêu cầu tối thiểu | Từ chối kết nối | Không được âm thầm hạ mức bảo vệ |
| Mechanism/provider không hỗ trợ mức bắt buộc | Chọn mechanism/provider khác đã được phê duyệt hoặc từ chối | Không giả định hỗ trợ |

Bảng này là hướng dẫn thiết kế; tổ chức cần định nghĩa policy cụ thể cho từng protocol và loại dữ liệu.

Không chọn `auth-int` khi yêu cầu là giữ bí mật nội dung mà không có TLS hoặc lớp mã hóa khác. Integrity không đồng nghĩa confidentiality.

## 14. QOP và TLS: hai lớp bảo vệ khác nhau

SASL QOP và TLS có thể cùng xuất hiện trong một kết nối, nhưng bảo vệ ở các lớp khác nhau:

| Thuộc tính | SASL QOP | TLS |
| --- | --- | --- |
| Phạm vi | SASL security layer sau authentication | Kênh transport |
| Xác thực | Theo SASL mechanism | Theo certificate/PSK và cấu hình TLS |
| Toàn vẹn | `auth-int` và `auth-conf` | TLS record protection |
| Bí mật | `auth-conf` | TLS encryption |
| Cấu hình | SASL mechanism và QOP property | SSLContext, certificate, protocol và cipher policy |

Nếu TLS đã bảo vệ transport, ứng dụng có thể chỉ cần SASL authentication tùy kiến trúc. Nhưng phải xác minh TLS thực sự bật, certificate chain được tin cậy, hostname được kiểm tra và không có đường truyền plaintext khác.

Nếu SASL được dùng trên transport không tin cậy, `auth-conf` có thể cung cấp lớp bảo vệ dữ liệu nếu mechanism hỗ trợ và cấu hình đúng.

Không coi QOP `auth` là bằng chứng rằng TLS đang bảo vệ kết nối. Cũng không coi việc chọn `auth-conf` là thay thế cho việc xác minh danh tính server trong một giao thức yêu cầu TLS.

## 15. Chống hạ cấp QOP ngoài ý muốn

Hạ cấp xảy ra khi một phía chấp nhận mức bảo vệ yếu hơn mức chính sách yêu cầu, thường do fallback tự động, cấu hình quá rộng hoặc không kiểm tra kết quả thương lượng.

Các biện pháp:

1. Server cấu hình allowlist QOP theo mức tối thiểu.
2. Client gửi danh sách QOP phù hợp với policy của mình.
3. Sau authentication, cả hai phía kiểm tra `getNegotiatedProperty(Sasl.QOP)`.
4. Từ chối session nếu QOP không đáp ứng mức tối thiểu.
5. Không retry với `auth` chỉ vì `auth-conf` thất bại.
6. Bảo vệ negotiation và transport bằng TLS đã xác minh khi kiến trúc yêu cầu.
7. Dùng channel binding nếu mechanism hỗ trợ và protocol cần liên kết SASL authentication với TLS channel.
8. Ghi nhận mechanism và QOP thực tế để phát hiện cấu hình yếu bất thường.

Channel binding là khả năng phụ thuộc mechanism và provider; không phải mọi SASL mechanism đều hỗ trợ. Không tự ghép dữ liệu TLS vào callback hoặc property tùy tiện rồi gọi đó là channel binding.

Kiểm tra negotiated QOP sau khi hoàn tất là điều kiện bắt buộc, nhưng không thay thế bảo vệ toàn bộ quá trình chọn mechanism và trao đổi challenge/response.

## 16. Authentication, authorization và QOP không thay thế nhau

Ba quyết định khác nhau:

- **Authentication:** peer là ai?
- **Authorization:** danh tính đó được phép làm gì?
- **QOP:** dữ liệu sau xác thực được bảo vệ ở mức nào?

SASL server có thể trả authorization ID qua `SaslServer.getAuthorizationID()` sau khi hoàn tất. Ứng dụng cần ánh xạ danh tính đó sang principal và kiểm tra quyền ở tầng nghiệp vụ.

`auth-conf` không cấp quyền quản trị; `auth-int` không chứng minh người dùng được phép đọc dữ liệu; `auth` cũng không có nghĩa là ứng dụng đã authorization thành công.

Không đưa quyết định cấp quyền vào logic chọn QOP. Mỗi lớp cần policy và test riêng.

## 17. Callback, credential và bảo vệ bí mật xác thực

SASL mechanism có thể yêu cầu username, password, realm, authorization ID hoặc credential khác qua `CallbackHandler`. Callback handler là trách nhiệm của ứng dụng và cần được bảo vệ như thành phần xử lý bí mật.

Thực hành tốt:

- Lấy credential từ secret store hoặc cơ chế cấp phát được kiểm soát.
- Không ghi password, token hoặc challenge nhạy cảm vào log.
- Xóa nội dung PasswordCallback sau khi dùng bằng API thích hợp.
- Không lưu credential trong map properties nếu mechanism có callback chuyên dụng.
- Giới hạn thời gian và quyền truy cập credential.
- Không dùng cơ chế yếu chỉ vì dễ cấu hình.
- Tách xác thực người dùng với authorization ID theo contract.

QOP không làm một credential yếu trở nên mạnh. Cần chọn mechanism hiện hành, cấu hình trust đúng và bảo vệ bí mật xác thực độc lập.

## 18. Vòng đời SASL và quản lý lỗi

`SaslClient` và `SaslServer` là đối tượng có trạng thái. Mỗi đối tượng thuộc về một phiên SASL và phải được dùng theo thứ tự challenge/response của mechanism.

Các nguyên tắc:

- Không dùng đối tượng SASL trước khi tạo thành công.
- Không gọi negotiated property trước khi `isComplete()`.
- Không chuyển application data trước khi xác thực và kiểm tra QOP xong.
- Không chia sẻ một client/server instance giữa nhiều connection hoặc nhiều thread đồng thời.
- Khi authentication hoặc wrap/unwrap lỗi, dừng phiên và xử lý tài nguyên.
- Gọi `dispose()` khi phiên kết thúc để giải phóng tài nguyên mechanism.

Các lỗi có thể xuất hiện dưới dạng `SaslException` hoặc exception từ callback/transport. Phân loại lỗi khởi tạo mechanism, authentication failure, QOP policy mismatch, token integrity failure, framing error và I/O failure.

Không retry vô hạn hoặc hạ QOP tự động khi gặp lỗi. Retry phải có giới hạn và không được thay đổi security policy.

## 19. Ví dụ kiểm tra QOP trước khi mở application data

Ví dụ sau minh họa policy yêu cầu `auth-conf` ở client sau khi exchange challenge/response hoàn tất. Phần transport và vòng lặp mechanism được lược bỏ vì phụ thuộc protocol:

```java
import javax.security.sasl.Sasl;
import javax.security.sasl.SaslClient;
import javax.security.sasl.SaslException;

public final class SaslQopPolicy {
    public static void requireConfidentiality(SaslClient client)
            throws SaslException {

        if (!client.isComplete()) {
            throw new IllegalStateException(
                    "SASL exchange is not complete");
        }

        Object qop = client.getNegotiatedProperty(Sasl.QOP);

        if (!"auth-conf".equals(qop)) {
            throw new SaslException(
                    "SASL session does not meet confidentiality policy");
        }
    }
}
```

Server cần thực hiện kiểm tra tương tự với `SaslServer`. Kiểm tra phải diễn ra trước khi application protocol chấp nhận hoặc xử lý message.

Nếu policy cho phép cả `auth-conf` và `auth-int`, kiểm tra bằng allowlist rõ ràng:

```java
private static boolean isAcceptedQop(Object qop) {
    return "auth-conf".equals(qop)
            || "auth-int".equals(qop);
}
```

Không dùng phép so sánh thứ tự chuỗi hoặc giả định qop có thể sắp xếp theo tên. Policy phải liệt kê chính xác giá trị được chấp nhận.

## 20. Kiểm thử thương lượng và security layer

Bộ test cần kiểm tra cấu hình và kết quả thực tế, không chỉ kiểm tra property đã truyền vào factory.

| Trường hợp | Kỳ vọng |
| --- | --- |
| Client/server cùng cho phép auth-conf | Phiên hoàn tất với negotiated QOP được policy chấp nhận |
| Client yêu cầu auth-conf, server chỉ cho auth-int | Không được mở application session nếu policy yêu cầu auth-conf |
| Server bắt buộc auth-conf, client chỉ hỗ trợ auth | Từ chối phiên |
| Provider không có mechanism | Khởi tạo thất bại rõ ràng |
| Mechanism không hỗ trợ security layer | Không giả định wrap/unwrap có bảo vệ |
| Negotiated QOP là auth | Không gửi dữ liệu nhạy cảm qua SASL layer |
| auth-int | Thay đổi token phải bị phát hiện |
| auth-conf | Nội dung được bảo vệ theo mechanism |
| Token bị cắt hoặc framing sai | Từ chối token, không chuyển plaintext |
| Token quá lớn | Bị từ chối theo giới hạn trước khi cấp phát vô hạn |
| Callback credential sai | Authentication thất bại |
| Nhiều phiên đồng thời | Không dùng chung stateful client/server instance |
| QOP yếu bất ngờ | Ghi nhận policy mismatch và đóng phiên |

Test security layer cần kiểm tra cả hai chiều. Nếu mechanism có provider phụ thuộc hệ điều hành hoặc Kerberos, dùng môi trường integration test phù hợp; không giả lập kết quả QOP bằng cách chỉ set một biến trong test.

Không dùng credential thật trong unit test và không ghi protected token hoặc plaintext nhạy cảm ra log.

## 21. Quan sát và vận hành

Ghi nhận thông tin đủ để biết chính sách nào đang được áp dụng:

- SASL mechanism đã chọn.
- Negotiated QOP.
- Kết quả authentication.
- Kết quả authorization.
- Số lần QOP mismatch hoặc mechanism unavailable.
- Số lỗi wrap/unwrap và framing.
- Kích thước token, thời gian xử lý và số phiên đồng thời trong giới hạn cho phép.

Không log credential, password, secret, challenge/response nhạy cảm hoặc application plaintext. Token đã wrap cũng không nên ghi log tùy tiện vì có thể chứa dữ liệu bảo mật hoặc tạo rủi ro replay/credential exposure theo cơ chế cụ thể.

Metric nên phân biệt lỗi cấu hình và lỗi peer. Ví dụ, QOP mismatch lặp lại sau một lần rollout có thể chỉ ra client/server đang dùng policy không tương thích; không nên tự giảm mức bảo vệ để làm metric đẹp hơn.

## 22. Lỗi thường gặp và cách khắc phục

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Nghĩ auth là không cần authentication | Hiểu sai QOP | auth là authentication-only |
| Nghĩ auth-int mã hóa dữ liệu | Nội dung có thể bị đọc | Dùng auth-conf hoặc TLS nếu cần confidentiality |
| Nghĩ auth-conf là một cipher cụ thể | Bỏ qua mechanism/provider | Đánh giá mechanism và negotiated properties |
| Chỉ cấu hình QOP ở client | Server có thể chấp nhận policy yếu hơn | Đặt policy ở cả hai phía |
| Tin danh sách QOP đã gửi | Phiên có thể chọn mức khác | Kiểm tra negotiated property sau isComplete |
| Bỏ trống QOP dù cần bảo vệ dữ liệu | Có thể nhận default auth | Cấu hình tường minh mức tối thiểu |
| Tự fallback sang auth khi lỗi | Hạ cấp bảo vệ âm thầm | Fail closed khi không có QOP phù hợp |
| Gọi wrap/unwrap với QOP auth | Giả định có security layer | Chỉ dùng security layer khi mechanism đã thương lượng |
| Cho TCP read boundaries quyết định token | Token bị ghép/tách sai | Dùng framing theo protocol |
| Không giới hạn token | Tốn bộ nhớ và CPU | Áp dụng max buffer, raw send size và giới hạn ứng dụng |
| Dùng QOP thay authorization | Cấp quyền sai | Tách authentication, authorization và data protection |
| Chia sẻ SaslClient giữa nhiều connection | Hỏng state hoặc race | Một SASL instance cho mỗi phiên |
| Tin mọi provider hỗ trợ mọi QOP | Lỗi runtime hoặc cấu hình yếu | Kiểm tra provider và test trên runtime triển khai |

## 23. Checklist production

1. Mechanism SASL có được chọn từ provider và allowlist đã phê duyệt không?
2. Client và server có cấu hình QOP tường minh không?
3. Mức QOP tối thiểu có phù hợp độ nhạy dữ liệu không?
4. Có tránh default auth khi policy yêu cầu integrity/confidentiality không?
5. Có kiểm tra negotiated property sau khi isComplete() không?
6. Server có tự xác minh QOP trước khi mở application session không?
7. Có từ chối khi không có QOP chung đáp ứng policy không?
8. Có cấm fallback yếu ngoài ý muốn không?
9. wrap/unwrap có được dùng đúng khi security layer tồn tại không?
10. Transport có framing token đúng protocol không?
11. Có giới hạn token size, raw send size, queue và concurrency không?
12. Credential và callback có được bảo vệ không?
13. Authentication và authorization có được kiểm tra riêng không?
14. TLS, certificate verification và channel binding có được áp dụng khi kiến trúc yêu cầu không?
15. SASL instance có lifecycle riêng theo connection không?
16. Có dispose tài nguyên và đóng phiên khi lỗi không?
17. Test có kiểm tra mismatch, downgrade, token corruption, truncation và provider capability không?
18. Log/metric có ghi negotiated QOP mà không lộ credential hoặc plaintext không?

## 24. Tài liệu tham khảo

- [Java SE 26 API — Sasl](https://docs.oracle.com/en/java/javase/26/docs/api/java.security.sasl/javax/security/sasl/Sasl.html): tên property QOP, buffer và các factory method.
- [Java SE 26 API — SaslClient](https://docs.oracle.com/en/java/javase/26/docs/api/java.security.sasl/javax/security/sasl/SaslClient.html): client exchange, negotiated properties, wrap/unwrap và lifecycle.
- [Java SE 26 API — SaslServer](https://docs.oracle.com/en/java/javase/26/docs/api/java.security.sasl/javax/security/sasl/SaslServer.html): server exchange, authorization ID, negotiated properties và security layer.
- [Java SE 26 API — SaslException](https://docs.oracle.com/en/java/javase/26/docs/api/java.security.sasl/javax/security/sasl/SaslException.html): lỗi SASL.
- [RFC 4422 — Simple Authentication and Security Layer (SASL)](https://www.rfc-editor.org/rfc/rfc4422.html): framework SASL, security layer và quality of protection.
- [RFC 4752 — The Kerberos V5 (“GSSAPI”) SASL Mechanism](https://www.rfc-editor.org/rfc/rfc4752.html): ví dụ mechanism GSSAPI và lớp bảo vệ SASL.

**Ghi nhớ:** `auth` chỉ xác thực; `auth-int` thêm toàn vẹn; `auth-conf` thêm cả toàn vẹn và bí mật. Danh sách `Sasl.QOP` là yêu cầu/ưu tiên, không phải kết quả cuối. Sau khi authentication hoàn tất, phải đọc negotiated QOP ở cả hai phía, từ chối phiên không đạt mức tối thiểu và chỉ dùng wrap/unwrap khi mechanism đã thiết lập security layer.
