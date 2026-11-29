# Tùy chỉnh số TLS 1.3 session ticket qua `jdk.tls.server.newSessionTicketCount`

## 1. Mục tiêu và phạm vi áp dụng

**TLS 1.3 session resumption** cho phép client dùng một **resumption ticket** đã được server cấp sau kết nối trước để thiết lập phiên TLS tiếp theo với ít công việc bắt tay hơn. Từ **Java 24**, SunJSSE — triển khai TLS trong các bản OpenJDK/Oracle JDK thông dụng — có **system property `jdk.tls.server.newSessionTicketCount`** để đặt **số thông điệp `NewSessionTicket` mà JSSE server phát cho một phiên TLS 1.3**.

Bài này thuộc chương **Cấu hình bảo mật JDK 24** trong học phần **`JAVA_VERSION_JAVA24`**. Trọng tâm là **cú pháp chính xác của property, giá trị hợp lệ, những gì nó thật sự điều khiển và cách kiểm thử**. Nội dung được đối chiếu với tài liệu JDK 24 và hành vi trên JDK mới; không đề xuất dùng cơ chế TLS legacy để giải quyết một vấn đề của TLS 1.3.

Sau bài học, bạn có thể:

1. Phân biệt **TLS handshake**, **`NewSessionTicket` sau handshake**, **PSK resumption** và việc tái sử dụng TCP/HTTP connection.
2. Cấu hình `-Djdk.tls.server.newSessionTicketCount=N` với **`0 <= N <= 10`**, hiểu **mặc định 1**.
3. Hiểu `N = 0` làm server không phát **ticket mới**, nhưng không thay thế mọi cơ chế xác thực/chính sách phiên.
4. Nhận diện **giá trị không hợp lệ** được SunJSSE **bỏ qua và dùng mặc định** thay vì tự báo lỗi khởi động.
5. Xác định chính xác **TLS termination point**: JVM, reverse proxy/load balancer hay một provider TLS khác.
6. Kiểm thử trên TLS 1.3 bằng `javax.net.debug=ssl,handshake`, đánh giá số lượng ticket và resumption.
7. Chọn cấu hình qua số liệu, không giả định “nhiều ticket = nhanh hơn” hoặc “tắt ticket = chặn mọi session reuse”.

### 1.1. Trạng thái theo phiên bản

| Phiên bản | Trạng thái | Cách hiểu hiện hành |
| --- | --- | --- |
| **Java 24** | **JDK-8328608 — Configurable New Session Tickets Count for TLSv1.3** | Giới thiệu system property `jdk.tls.server.newSessionTicketCount` trong SunJSSE |
| **Java 25–27** | Tính năng tiếp tục tồn tại trong JDK mới | Vẫn có thể đặt `-D...Count=N`, nên xác minh đúng build/provider khi triển khai |
| **Các nhánh JDK LTS có bản cập nhật mới** | Một số vendor/backport cũng mang tính năng này | **Không suy ra từ số major version**; kiểm tra release notes của bản update cụ thể |

Đây **không phải JEP**, **không phải preview API** và **không cần `--enable-preview`**. Nó là **tùy chọn triển khai SunJSSE** được công bố trong **JDK 24 Release Notes**, không phải phương thức chuẩn trong `SSLSocket` hay `SSLContext`.

> **Cảnh báo tên property:** Tên chính xác là **`jdk.tls.server.newSessionTicketCount`** (**có `Count` ở cuối**), theo Oracle JDK 24 Release Notes và mã triển khai SunJSSE. Một số bảng/tóm tắt tài liệu JSSE viết nhầm thành **`jdk.tls.server.newSessionTicket`** — không dùng tên thiếu `Count` để cấu hình số ticket. Java vẫn có thể chấp nhận một system property bất kỳ về mặt cú pháp, nên `System.getProperty(...)` có giá trị **không chứng minh** SunJSSE đã đọc property đó.

## 2. TLS 1.3 session ticket là gì?

### 2.1. Kết nối ban đầu và ticket được gửi sau handshake

TLS 1.3 dùng **resumption PSK (pre-shared key)** cho phiên được nối lại. Sau khi handshake đầu tiên hoàn thành, server có thể gửi **một hoặc nhiều thông điệp `NewSessionTicket`** trên kết nối đã mã hóa. Client lưu các ticket có thể sử dụng cho những handshake sau, nếu cả hai bên và chính sách phiên cho phép.

```text
          Client                                      JSSE TLS 1.3 Server
            |                                                  |
            |--- ClientHello -------------------------------->|
            |<-- ServerHello, EncryptedExtensions, ... -------|
            |<-- Certificate, CertificateVerify, Finished ----|
            |--- Finished ----------------------------------->|
            |                                                  |
            |     Handshake hoàn tất, dữ liệu ứng dụng          |
            |<============ encrypted application data ========>|
            |                                                  |
            |<-- NewSessionTicket #1 (post-handshake) ---------|
            |<-- NewSessionTicket #2 (nếu N >= 2) -------------|
            |                                                  |
   đóng kết nối rồi mở kết nối TLS mới                          |
            |                                                  |
            |--- ClientHello + PSK identity/ticket ----------->|
            |<-- ... resumption handshake, nếu được chấp nhận -|
            |                                                  |
```

Sơ đồ là **mô hình khái niệm**, không phải transcript bắt buộc theo đúng thứ tự từng record: TLS 1.3 cho phép `NewSessionTicket` được gửi sau handshake vào những thời điểm thích hợp; ứng dụng và client cần **thực sự xử lý dữ liệu sau handshake** để nhận nó.

**Đừng nhầm**:

- **TLS 1.3 resumption**: handshake TLS mới có thể dựa vào PSK/ticket đã nhận.
- **HTTP keep-alive hoặc HTTP/2 multiplexing**: nhiều request dùng **cùng kết nối TCP/TLS đang tồn tại**, **không cần** handshake mới, nên không phải phép thử TLS resumption.
- **TLS session ID**: một trường nhìn thấy qua `SSLSession.getId()`; sự bằng nhau/khác nhau của session ID **không phải phép chứng minh duy nhất** cho PSK resumption trên TLS 1.3.
- **0-RTT early data**: cơ chế tùy chọn khác của TLS 1.3, có rủi ro replay. Số lượng ticket **không phải công tắc trực tiếp** bật/tắt early data.

### 2.2. Nội dung và vòng đời ticket

Một `NewSessionTicket` theo **RFC 8446 `4.6.1** mang các trường khái niệm như `ticket_lifetime`, `ticket_age_add`, `ticket_nonce`, `ticket` và extensions. Phần ticket có thể chứa trạng thái **được mã hóa và xác thực bởi server** hoặc là tham chiếu đến trạng thái phía server, tùy cách JSSE cấu hình.

Client giữ ticket để thử nối lại phiên sau. Ticket **không phải plaintext certificate**, không phải cookie ứng dụng và không đồng nghĩa với việc client đã đăng nhập/được ủy quyền truy cập tài nguyên nghiệp vụ.

Các yếu tố ảnh hưởng khả năng resumption:

1. Client có nhận và lưu `NewSessionTicket` không?
2. Ticket còn trong thời hạn và chưa bị invalidate/evict không?
3. Server còn khóa/trạng thái có thể nhận diện ticket không?
4. Hai lần handshake có tương thích về TLS version, SNI, ALPN, chính sách xác thực và provider không?
5. Kết nối mới thật sự đến **TLS endpoint** có thể xử lý ticket đã cấp không?

Vì vậy **tăng số lượng ticket** không đảm bảo một tỷ lệ resumption hoặc độ trễ cụ thể.

## 3. Cú pháp chính xác của `jdk.tls.server.newSessionTicketCount`

### 3.1. Đây là **Java system property**

Cú pháp đặt lúc **khởi động process server**:

```bash
java -Djdk.tls.server.newSessionTicketCount=2 -jar server.jar
```

Trong PowerShell 5.1, nên quote đối số có dấu chấm và dấu `=` nếu cần:

```powershell
java '-Djdk.tls.server.newSessionTicketCount=2' -jar server.jar
```

**Đặt trên JVM đang kết thúc TLS ở phía server**, không phải tùy tiện trên JVM của client HTTP. Nếu dịch vụ Java chạy sau một proxy thực hiện TLS termination, server JSSE bên trong Java **không phát ticket TLS của kết nối ngoài**; phải cấu hình proxy hoặc TLS terminator thực tế.

Đây là **system property** (dùng `-D` hoặc một cấu hình launcher tương ứng), **không phải security property** đặt trong `conf/security/java.security`. Không dùng `-XX:` cho nó.

### 3.2. Miền giá trị và mặc định

| Giá trị `N` | Ý nghĩa ở SunJSSE TLS 1.3 server | Gợi ý |
| ---: | --- | --- |
| **0** | Không phát ticket resumption **mới** cho phiên đó | Hữu ích khi muốn thử hành vi không phát ticket hoặc có chính sách không cấp vé |
| **1** | Phát một ticket khi điều kiện cho phép | **Giá trị mặc định** |
| **2** | Cấu hình hai ticket | Kiểm thử nhiều ticket/client support nếu có yêu cầu |
| **3–10** | Cấu hình nhiều ticket hơn, **tối đa 10** | Chỉ tăng sau khi đo lợi ích và overhead |
| **-1, 11, chữ, rỗng, ...** | Giá trị không hợp lệ: **rơi về mặc định 1** trong SunJSSE hiện hành | Lỗi cấu hình cần phát hiện sớm |
| **Không đặt property** | Mặc định **1** | Điểm xuất phát hợp lý |

Theo Oracle JDK 24 Release Notes, property này nhận **một số nguyên trong khoảng 0–10**, **mặc định 1**. Mã `SSLConfiguration` trong OpenJDK kiểm tra giá trị, nếu không parse được hoặc nằm ngoài khoảng thì dùng mặc định. **Không viết CI với giả định JVM sẽ từ chối khởi động khi cấu hình `N=11`**; cần tự kiểm tra.

Không hiểu “2 ticket” là “2 TCP connections”, “2 certificate” hoặc “2 phiên HTTP đăng nhập”. Các tickets là **khả năng cho các lần handshake TLS 1.3 tiếp theo**.

### 3.3. Property được đọc khi JSSE khởi tạo

SunJSSE xử lý giá trị property trong quá trình khởi tạo phần cấu hình SSL/TLS. Do vậy:

```java
// Chỉ minh họa đọc system property, KHÔNG phải xác nhận provider dùng nó.
System.out.println(
    System.getProperty("jdk.tls.server.newSessionTicketCount", "(unset)")
);
```

**Không thay đổi liên tục** bằng `System.setProperty(...)` sau khi SSLContext/JSSE đã được khởi tạo rồi kỳ vọng mỗi handshake nhận số mới. Để chắc chắn, **đặt `-D...` trước khi JVM khởi tạo JSSE và khởi động lại tiến trình** mỗi khi đổi giá trị cấu hình.

Nếu chính sách ứng dụng tự xác thực cấu hình trước khi tạo SSLContext, hãy dùng mã như sau:

```java
static int validateTicketCount(String raw) {
    if (raw == null) return 1; // Giá trị mặc định tài liệu SunJSSE
    try {
        int count = Integer.parseInt(raw);
        if (count >= 0 && count <= 10) return count;
    } catch (NumberFormatException ignored) {
        // Ứng dụng phải báo lỗi cấu hình, KHÔNG silently fallback.
    }
    throw new IllegalArgumentException(
        "jdk.tls.server.newSessionTicketCount phải là số nguyên từ 0 đến 10"
    );
}
```

Đây là **validation do ứng dụng chủ động làm**, không phải API riêng của JSSE; nó giúp CI/production **fail fast**, tránh việc Java âm thầm dùng `1` khi configuration provider bị sai.

## 4. So sánh với các cấu hình TLS khác để không dùng sai công tắc

| Tùy chọn | Phạm vi | Không nên nhầm với |
| --- | --- | --- |
| **`jdk.tls.server.newSessionTicketCount`** | **Số NewSessionTicket mà SunJSSE server phát cho TLS 1.3** | Số session cache, timeout, số kết nối TCP |
| `jdk.tls.server.sessionTicketTimeout` | Tuổi thọ session trong cache hoặc stateless resumption tickets, mặc định theo docs **86.400 giây** | **Số lượng** ticket được phát |
| `jdk.tls.server.enableSessionTicketExtension` | Quyết định **kiểu stateful/stateless** của ticket ở phía server trong SunJSSE | Không phải cờ trực tiếp đặt count = 0 |
| `jdk.tls.client.enableSessionTicketExtension` | Điều khiển extension cho client **TLS 1.2 trở về trước** | Không phải cách cấu hình số ticket TLS 1.3 server |
| `SSLSessionContext.setSessionTimeout(int)` | Chỉnh session timeout theo `SSLSessionContext` | Không đổi số ticket mới server phát |
| `jdk.tls.server.protocols` / `SSLParameters.setProtocols(...)` | Phiên bản TLS cho phép khi handshake | Không ép client thực sự tái sử dụng ticket |
| `javax.net.debug=ssl,handshake` | Bật debug TLS handshake/post-handshake | Không thay đổi số ticket |

**Nuance TLS 1.3 quan trọng:** theo Oracle JSSE Guide, `jdk.tls.server.enableSessionTicketExtension=false` không nhất thiết tắt **mọi TLS 1.3 resumption**; nó thay đổi cách **trạng thái ticket được lưu phía server**, trong khi TLS 1.3 dùng **PSK resumption extension**. Nếu muốn thử “không phát ticket mới” cho SunJSSE TLS 1.3, tùy chọn nhắm đúng là **`newSessionTicketCount=0`**.

## 5. Ví dụ tối thiểu: kiểm tra property đã được SunJSSE nhận

**`System.getProperty` chỉ chứng minh option đã đến JVM**. Để xác nhận *SunJSSE* thật sự đọc property, cần khiến JSSE tạo cấu hình, đồng thời bật TLS debug.

Tạo `Tls13TicketConfigProbe.java`:

```java
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLEngine;
import java.security.SecureRandom;

public class Tls13TicketConfigProbe {
    public static void main(String[] args) throws Exception {
        String key = "jdk.tls.server.newSessionTicketCount";
        System.out.println("requested=" + System.getProperty(key, "(unset)"));

        SSLContext context = SSLContext.getInstance("TLSv1.3");
        context.init(null, null, new SecureRandom());

        // Tạo server-side engine để JVM khởi tạo cấu hình SunJSSE.
        SSLEngine engine = context.createSSLEngine();
        engine.setUseClientMode(false);

        System.out.println("provider=" + context.getProvider().getName());
        System.out.println("serverMode=" + !engine.getUseClientMode());
        // Không có handshake/ticket trong probe này.
    }
}
```

Biên dịch và chạy trên JDK 24+:

```bash
javac Tls13TicketConfigProbe.java

# 1 ticket (mặc định), không đặt property
java -Djavax.net.debug=ssl,handshake Tls13TicketConfigProbe

# Cấu hình rõ 3 tickets
java -Djdk.tls.server.newSessionTicketCount=3 \
     -Djavax.net.debug=ssl,handshake \
     Tls13TicketConfigProbe

# Thử giá trị ngoài miền hợp lệ: JVM vẫn khởi động, dùng mặc định 1
java -Djdk.tls.server.newSessionTicketCount=11 \
     -Djavax.net.debug=ssl,handshake \
     Tls13TicketConfigProbe
```

**Minh họa phần log cần tìm** trong bản SunJSSE phù hợp:

```text
jdk.tls.server.newSessionTicketCount set to 3

jdk.tls.server.newSessionTicketCount defaults to 1
as the property was not between 0 and 10
```

Hai dòng minh họa thuộc **hai lần chạy khác nhau**, không phải cùng một process; tên lớp/số dòng trong debug thay đổi qua JDK/vendor.

**Đã kiểm tra trực tiếp trên OpenJDK 25.0.1:** khi `N=3`, log `SSLConfiguration` xác nhận đã chọn `3`; khi `N=11`, log xác nhận **fallback về 1**. Tuy nhiên **probe không có TCP/TLS handshake**, nên **không thể chứng minh đã phát đúng 3 ticket**. Phần tiếp theo hướng dẫn kiểm thử bằng kết nối TLS 1.3 thực.

## 6. Bài thực hành: server và client TLS 1.3 chạy trên localhost

Bài tập này dùng **`SSLServerSocket`/`SSLSocket` từ JSSE** và một **certificate thử nghiệm**. Nó giúp quan sát `NewSessionTicket` qua TLS debug, **không dùng máy chủ mạng công cộng hoặc secret production**.

### 6.1. Tạo keystore và truststore thử nghiệm

Chạy **chỉ trong thư mục bài thực hành cục bộ**, không đưa khóa riêng vào Git:

```bash
# Tạo khóa EC + certificate tự ký, chỉ dùng cho localhost.
# Mật khẩu ví dụ cố ý đơn giản: KHÔNG dùng trên production.
keytool -genkeypair \
  -alias local-server \
  -keyalg EC -groupname secp256r1 \
  -sigalg SHA256withECDSA \
  -dname "CN=localhost" \
  -ext "SAN=dns:localhost,ip:127.0.0.1" \
  -validity 2 \
  -storetype PKCS12 \
  -keystore dev-server.p12 \
  -storepass changeit \
  -keypass changeit

# Xuất certificate công khai, không xuất private key.
keytool -exportcert \
  -alias local-server \
  -keystore dev-server.p12 \
  -storepass changeit \
  -file dev-server.cer

# Chỉ trong test: tin cậy certificate tự ký này ở client.
keytool -importcert -noprompt \
  -alias local-server \
  -file dev-server.cer \
  -storetype PKCS12 \
  -keystore dev-trust.p12 \
  -storepass changeit
```

**Không sử dụng** trust-all `X509TrustManager`, `HostnameVerifier` luôn trả `true`, hay `-Djavax.net.ssl.trustStore` trỏ đến một truststore “trống” để cho handshake qua. Bài thực hành giữ nguyên kiểm tra trust và hostname: certificate có SAN `127.0.0.1`, client kết nối đến **127.0.0.1**.

### 6.2. Server: `Tls13TicketServer.java`

```java
import java.io.InputStream;
import java.net.InetAddress;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.SecureRandom;
import javax.net.ssl.KeyManagerFactory;
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLServerSocket;
import javax.net.ssl.SSLSocket;

public class Tls13TicketServer {
    public static void main(String[] args) throws Exception {
        char[] password = "changeit".toCharArray(); // Chỉ dùng local demo
        KeyStore store = KeyStore.getInstance("PKCS12");
        try (InputStream in =
                 Files.newInputStream(Path.of("dev-server.p12"))) {
            store.load(in, password);
        }

        KeyManagerFactory kmf = KeyManagerFactory.getInstance(
            KeyManagerFactory.getDefaultAlgorithm()
        );
        kmf.init(store, password);

        SSLContext context = SSLContext.getInstance("TLSv1.3");
        context.init(kmf.getKeyManagers(), null, new SecureRandom());

        System.out.println("TLS provider=" + context.getProvider().getName());
        System.out.println("ticketCount requested=" +
            System.getProperty(
                "jdk.tls.server.newSessionTicketCount", "(unset)"
            ));

        try (SSLServerSocket listener = (SSLServerSocket)
                context.getServerSocketFactory().createServerSocket(
                    8443, 10, InetAddress.getByName("127.0.0.1"))) {
            listener.setEnabledProtocols(new String[] {"TLSv1.3"});
            System.out.println("Listening on 127.0.0.1:8443");

            // Phục vụ 3 kết nối, đủ cho client thử reuse session ticket.
            for (int n = 1; n <= 3; n++) {
                try (SSLSocket socket = (SSLSocket) listener.accept()) {
                    socket.setEnabledProtocols(new String[] {"TLSv1.3"});
                    socket.setSoTimeout(10_000);
                    socket.startHandshake();
                    System.out.println("server handshake " + n + ": " +
                        socket.getSession().getProtocol());

                    // Trao đổi data để phía client có cơ hội xử lý
                    // thông điệp post-handshake NewSessionTicket.
                    socket.getOutputStream().write(42);
                    socket.getOutputStream().flush();
                    socket.getInputStream().read(); // Đọc 1 byte xác nhận
                }
            }
        }
    }
}
```

**Chú ý:** server giới hạn 3 kết nối nên kết thúc sau khi client hoàn thành. Port 8443 chỉ dành cho localhost; không chạy demo này như một dịch vụ TLS mở Internet. Chương trình **không báo số tickets đã gửi bằng Java API công khai**, vì vậy cần xem TLS debug log hoặc instrumentation phù hợp.

### 6.3. Client: `Tls13TicketClient.java`

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.SecureRandom;
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLParameters;
import javax.net.ssl.SSLSocket;
import javax.net.ssl.TrustManagerFactory;

public class Tls13TicketClient {
    public static void main(String[] args) throws Exception {
        KeyStore trust = KeyStore.getInstance("PKCS12");
        try (InputStream in =
                 Files.newInputStream(Path.of("dev-trust.p12"))) {
            trust.load(in, "changeit".toCharArray());
        }

        TrustManagerFactory tmf = TrustManagerFactory.getInstance(
            TrustManagerFactory.getDefaultAlgorithm()
        );
        tmf.init(trust);

        // Dùng CÙNG một SSLContext để client có cơ hội cache tickets.
        SSLContext context = SSLContext.getInstance("TLSv1.3");
        context.init(null, tmf.getTrustManagers(), new SecureRandom());

        for (int n = 1; n <= 3; n++) {
            try (SSLSocket socket = (SSLSocket)
                    context.getSocketFactory().createSocket(
                        "127.0.0.1", 8443)) {
                socket.setEnabledProtocols(new String[] {"TLSv1.3"});

                // Quan trọng: kiểm tra certificate đúng địa chỉ server.
                SSLParameters params = socket.getSSLParameters();
                params.setEndpointIdentificationAlgorithm("HTTPS");
                socket.setSSLParameters(params);
                socket.setSoTimeout(10_000);

                socket.startHandshake();
                System.out.println("client handshake " + n + ": " +
                    socket.getSession().getProtocol());

                int reply = socket.getInputStream().read();
                if (reply != 42) {
                    throw new IllegalStateException("Wrong server reply");
                }
                socket.getOutputStream().write(7);
                socket.getOutputStream().flush();
            }
        }
    }
}
```

**Vì sao dùng lại `SSLContext`?** JSSE có thể giữ session/ticket trong session cache gắn với context. Nếu mỗi lần tạo context mới, client khó có cơ hội dùng lại ticket ở handshake tiếp theo. Trong production, session resumption còn phụ thuộc server, ALPN/SNI, chính sách authentication và lifecycle của ticket.

### 6.4. Biên dịch và chạy ở hai terminal

```bash
# Trong thư mục chứa 2 file Java + keystore/truststore demo:
javac Tls13TicketServer.java Tls13TicketClient.java

# Terminal 1: chạy server. Chạy trước client.
java -Djdk.tls.server.newSessionTicketCount=2 \
     -Djavax.net.debug=ssl,handshake \
     Tls13TicketServer 2> server-2.log

# Terminal 2: mở terminal khác, sau khi thấy "Listening...":
java -Djavax.net.debug=ssl,handshake \
     Tls13TicketClient 2> client-2.log
```

Nếu đang dùng **Windows PowerShell**:

```powershell
# Terminal 1
javac Tls13TicketServer.java Tls13TicketClient.java
java '-Djdk.tls.server.newSessionTicketCount=2' '-Djavax.net.debug=ssl,handshake' Tls13TicketServer 2> server-2.log

# Terminal 2 (chạy sau khi server listening)
java '-Djavax.net.debug=ssl,handshake' Tls13TicketClient 2> client-2.log
```

Khi hai chương trình khớp keystore và truststore, server và client dự kiến in **ba lần `TLSv1.3`**. Nếu nhận `Connection refused`, kiểm tra server đã chạy và port chưa bị chiếm; nếu `SSLHandshakeException` hoặc `PKIX path building failed`, kiểm tra **truststore, certificate SAN và endpoint identification**. Không tắt certificate validation để ép test qua.

### 6.5. Kiểm tra ticket trong debug log

Trên Linux/macOS:

```bash
# Tìm log phát ticket phía SERVER:
grep -n "NewSessionTicket" server-2.log

# Tìm log nhận ticket phía CLIENT:
grep -n "NewSessionTicket" client-2.log

# Tìm thêm dấu hiệu PSK resumption trong các handshake sau:
grep -n "pre_shared_key\|PreSharedKey\|resum" client-2.log
```

Trên PowerShell:

```powershell
Select-String -Path server-2.log -Pattern 'NewSessionTicket'
Select-String -Path client-2.log -Pattern 'NewSessionTicket'
Select-String -Path client-2.log -Pattern 'pre_shared_key','PreSharedKey','resum'
```

Các log có thể có dấu hiệu kiểu:

```text
Produced NewSessionTicket message
Consuming NewSessionTicket message
pre_shared_key
```

**Không bảo đảm chính xác những chuỗi này ở mọi JDK/vendor.** Một số bản JSSE ghi trace nhiều dòng, có thể in cả nội dung nhị phân của ticket, certificate chain hoặc thông tin phiên. **Không đưa nguyên log `javax.net.debug` lên hệ thống log công khai**, vì nó có thể chứa dữ liệu nhạy cảm và metadata đủ giúp phân tích giao tiếp TLS.

**Phương pháp đo đúng:** server phục vụ **3 TLS connections** nên `N = 2` có thể dẫn đến **nhiều hơn 2 dòng `NewSessionTicket` trong toàn bộ log**. Phải **phân nhóm theo từng handshake/connection**, không lấy tổng số dòng trên toàn file so trực tiếp với `N`. TLS record và post-handshake messages có thể được gửi/nhận ở những thời điểm khác nhau; nên giữ kết nối và trao đổi application data để client có cơ hội đọc tickets.

### 6.6. Chạy đối chiếu `N = 0, 1, 2, 3`

Lần lượt **khởi động lại server** và **chạy lại client bằng process mới** trong bốn vòng (chỉ một server trên port 8443 mỗi lúc):

```bash
# Ví dụ lần chạy KHÔNG cấp ticket mới:
java -Djdk.tls.server.newSessionTicketCount=0 \
     -Djavax.net.debug=ssl,handshake Tls13TicketServer 2> server-0.log

# Sau đó chạy client từ terminal thứ hai.
java -Djavax.net.debug=ssl,handshake \
     Tls13TicketClient 2> client-0.log
```

Làm tương tự với `1`, `2` và `3`, đổi tên log tương ứng. Mỗi lần **cần khởi động server mới**, vì property được xử lý trong pha JSSE initialization. **Khởi động client mới** cũng giúp loại bỏ tickets/cache giữa các kịch bản. Việc thử `N=0` là một phép kiểm tra **không cấp ticket mới**, không phải tuyên bố mọi cached resumption ticket cũ trên thế giới đã bị thu hồi.

| Kịch bản | Mong đợi ở server JSSE TLS 1.3 | Kiểm thử thêm |
| --- | --- | --- |
| **N=0** | Không phát `NewSessionTicket` mới cho handshake đủ điều kiện | Các kết nối thường vẫn handshake đầy đủ |
| **N=1** | Một ticket mới mỗi session đủ điều kiện | Client có thể sử dụng ticket cho handshake sau |
| **N=2** | Hai tickets mới mỗi session đủ điều kiện | Client có thể nhận/lưu nhiều tickets |
| **N=3** | Ba tickets mới mỗi session đủ điều kiện | Đo overhead thêm và khả năng thực tế của client |

Đây là **mục đích cấu hình**, không phải lời hứa rằng một client bất kỳ sẽ luôn **nhận, lưu hoặc sử dụng chính xác N tickets**. Phân tích cụ thể sẽ phụ thuộc protocol, JSSE provider, version và thao tác đóng kết nối.

## 7. Kiểm tra lỗi cấu hình: không để SunJSSE fallback âm thầm

### 7.1. Invalid values không nhất thiết làm JVM thất bại

Theo OpenJDK `SSLConfiguration`, các giá trị ngoài miền hoặc không parse được khiến SunJSSE dùng mặc định **1**. Ví dụ:

```bash
# KHÔNG HỢP LỆ: sẽ fallback 1 trong SunJSSE, không phải "11 tickets".
java -Djdk.tls.server.newSessionTicketCount=11 \
     -Djavax.net.debug=ssl,handshake Tls13TicketConfigProbe

# KHÔNG HỢP LỆ: không thể parse số nguyên.
java -Djdk.tls.server.newSessionTicketCount=many \
     -Djavax.net.debug=ssl,handshake Tls13TicketConfigProbe
```

**Trên OpenJDK 25.0.1**, việc khởi tạo JSSE với `11` đã được kiểm tra và sinh debug line có nghĩa:

```text
jdk.tls.server.newSessionTicketCount defaults to 1
as the property was not between 0 and 10
```

Đừng dùng giá trị ngoài khoảng như cách “vô hiệu hóa số ticket” hoặc trông đợi một `IllegalArgumentException` lúc startup. Nếu chính sách của hệ thống yêu cầu `N=0` hoặc `N=2`, cấu hình sai làm fallback `1` có thể thay đổi hành vi mà dashboard không phát hiện ngay.

### 7.2. Một bước validate dễ đưa vào CI

Ứng dụng có thể xác minh property **trước khi khởi tạo bất kỳ JSSE context nào**:

```java
public final class TicketConfigGuard {
    public static void main(String[] args) {
        String raw = System.getProperty(
            "jdk.tls.server.newSessionTicketCount"
        );
        int count = raw == null ? 1 : Integer.parseInt(raw);
        if (count < 0 || count > 10) {
            throw new IllegalArgumentException(
                "Ticket count must be between 0 and 10");
        }
        System.out.println("Requested TLS 1.3 ticket count: " + count);
    }
}
```

Đoạn trên **ném `NumberFormatException`** nếu input không phải số nguyên; đó là một kiểu `IllegalArgumentException` có thể báo lỗi cấu hình rõ ràng thay vì silently fallback. Khi tích hợp production, nên ghi rõ tên cấu hình/giá trị số (không phải key material), **fail fast** và chỉ cho phép những giá trị được nhóm bảo mật phê duyệt.

**Cẩn trọng:** kiểm tra `System.getProperty` không xác nhận TLS được termination ở JVM và không xác nhận provider chọn SunJSSE. Phải kết hợp với **TLS handshake test** và kiểm tra **`SSLContext.getProvider()`**.

### 7.3. Tên property thiếu `Count` rất dễ bị bỏ sót

```bash
# SAI: tên xuất hiện thiếu hậu tố trong một số bảng/tóm tắt tài liệu.
java -Djdk.tls.server.newSessionTicket=3 -jar server.jar

# ĐÚNG: tên được Oracle JDK 24 Release Notes và mã SunJSSE sử dụng.
java -Djdk.tls.server.newSessionTicketCount=3 -jar server.jar
```

Java chấp nhận nhiều tên `-D` không biết trước như những giá trị system properties thông thường; do đó **lệnh sai vẫn có thể khởi động**. Phần cấu hình TLS sẽ **không nhận đúng yêu cầu 3 tickets** khi chỉ đặt tên sai.

Kiểm tra trước khi deploy:

```text
Expected key: jdk.tls.server.newSessionTicketCount
Expected range: integer 0..10
Default: 1
Provider: SunJSSE (verify)
TLS termination: Java JVM (verify)
TLS version: TLSv1.3 (verify)
```

## 8. Tác động hiệu năng và bảo mật: khi nào chỉnh số ticket?

### 8.1. Vì sao có thể muốn nhiều hơn một ticket?

Trong TLS 1.3, client có thể lưu và sử dụng tickets cho **những kết nối tương lai**. Việc cấp nhiều ticket có thể hữu ích trong các client/workload có nhiều khả năng reconnect hoặc sử dụng các vé theo chính sách một lần. Tuy nhiên, lợi ích phụ thuộc:

- Client có cache/consume được nhiều tickets không?
- Cùng TLS termination point hoặc cùng cụm server có chấp nhận ticket cũ không?
- Session ticket lifetime và session cache có phù hợp không?
- Số lượng handshakes mới so với số request dùng kết nối sẵn có là bao nhiêu?
- Chi phí full TLS 1.3 handshake, CPU crypto và TLS handshake latency thực tế là bao nhiêu?

**Không** kết luận `N=10` chắc chắn tối ưu, bởi mỗi ticket bổ sung cũng tiêu tốn **bytes trên wire, thời gian tạo/giải mã, bộ nhớ/metadata ở client** và có thể có những chi phí quản trị phiên.

### 8.2. Vì sao có thể chọn `0`?

Một hệ thống có chính sách không muốn **phát ticket TLS 1.3 mới** có thể chọn:

```bash
java -Djdk.tls.server.newSessionTicketCount=0 -jar server.jar
```

Điều này hữu ích khi thử bắt buộc các kết nối mới **không có ticket được cấp từ phiên trước trong phép thử ấy**, hoặc khi cần giảm việc phát resumption credentials. Nhưng **không nên suy diễn**:

- “Mọi TLS session đã tồn tại bị đăng xuất”: **không đúng**, kết nối đang mở vẫn có thể tiếp tục.
- “Mọi ticket cũ lập tức vô hiệu”: **không được bảo đảm**, ticket/cached state cũ phải được quản lý riêng.
- “Bảo vệ dữ liệu ứng dụng không cần authn/authz”: **không đúng**.
- “Mọi implementation TLS/server ở ngoài JVM đều tuân theo”: **không đúng**.
- “Tắt session ticket chắc chắn cải thiện bảo mật toàn diện”: **không thể kết luận chỉ từ một flag**.

Quản lý ticket signing/encryption keys, thời gian tồn tại, nguy cơ replay và chiến lược vô hiệu hóa phải được thiết kế phù hợp với hạ tầng TLS thực tế.

### 8.3. Không nhầm resumption với authentication hoặc authorization

Một ticket giúp tăng tốc TLS resumption, không tự cấp quyền đọc đơn hàng, xem file hoặc thanh toán. Nếu user bị thu hồi quyền sau khi ticket được cấp, **ứng dụng vẫn phải kiểm tra quyền ở tầng nghiệp vụ** trên từng request theo chính sách hiện hành.

Với mTLS, chính sách về client certificate và khả năng resume cần test riêng; đừng kết luận rằng đổi `N` là đủ để buộc mọi kết nối sau phải thực hiện lại **toàn bộ** bước xác thực mà protocol/application yêu cầu.

## 9. Bối cảnh triển khai: property có thật sự tác dụng không?

### 9.1. Java trực tiếp kết thúc TLS

```text
User/Browser ── TLS 1.3 ──> Java/SunJSSE server
                               |
                               └─ -Djdk.tls.server.newSessionTicketCount=2
```

Trong mô hình này, property có thể tác động đúng **server-side TLS handshake**. Cần bảo đảm ứng dụng sử dụng **SunJSSE**, không tùy chọn chuyển sang native TLS provider bên thứ ba.

### 9.2. TLS termination ở proxy hoặc load balancer

```text
User/Browser ── TLS ──> Load balancer/Proxy ── HTTP ──> Java service
                               |
                               └─ Ticket TLS của kết nối ngoài nằm ở đây
```

Đặt `-D...Count=2` trên **Java service** không làm load balancer phát thêm tickets. Nếu **proxy→Java** cũng chạy TLS, đó là **một kết nối TLS riêng**: phải xác định muốn cấu hình phía nào.

Các ví dụ phổ biến là TLS do nginx, Envoy, cloud LB hoặc native OpenSSL provider xử lý. **Không gán tùy chọn SunJSSE cho một TLS stack không dùng SunJSSE** và mong có hiệu lực.

### 9.3. Cụm nhiều server

Ở môi trường có nhiều replica, session ticket phát bởi replica A chỉ hữu ích nếu endpoint nhận handshake kế tiếp **có thể hiểu/giải mã ticket** theo kiến trúc của provider. Việc cấp **10 tickets** từ A không giải quyết được vấn đề **ticket keys không được chia sẻ/đồng bộ** hoặc traffic đi sang proxy khác.

Đo resumption rate **trên đúng TLS terminator** và từng nhóm client. Không suy ra từ metric application-level session hoặc từ tốc độ endpoint mà không quan sát TLS layer.

## 10. Hướng dẫn benchmark và quan sát

### 10.1. Những số liệu cần thu thập

| Chỉ số | Vì sao cần |
| --- | --- |
| Số full TLS 1.3 handshakes | Chi phí bắt tay không có PSK resumption |
| Số resumption/PSK handshakes thành công | Mục tiêu tối ưu thực sự, không chỉ số tickets phát |
| TLS handshake latency p50/p95/p99 | Độ trễ của phần thiết lập TLS |
| CPU TLS termination | Thay đổi công việc crypto và tạo tickets |
| Bytes handshake/post-handshake | Chi phí truyền nhiều tickets |
| Tỷ lệ reconnect và connection reuse | Một ứng dụng chủ yếu dùng keep-alive có thể ít hưởng lợi |
| Memory/session cache và ticket lifetime | Chi phí phía client/server, điều kiện reuse |
| TLS errors, negotiation failures | Bảo đảm thay đổi không gây lỗi tương thích |

Đo dưới **cùng JDK build, provider, certificate, TLSv1.3, traffic, CPU limit và client pool**. Thay đổi **chỉ N** trong mỗi lần test nếu muốn phân lập tác động của property.

### 10.2. Vì sao không dựa vào `SSLSession.getId()`?

`SSLSession` là API tổng quát cho TLS sessions; trong TLS 1.3, cache, PSK và session tickets có chi tiết triển khai riêng. So sánh hai `getId()` và nhận “trùng” hoặc “khác” **không phải phép kiểm chứng độc lập đầy đủ** rằng server đã chấp nhận **PSK resumption**.

Ưu tiên xem **TLS handshake transcript** và dấu hiệu `pre_shared_key` từ JSSE debug, hoặc dùng metric của **TLS terminator** nếu nó xuất được handshake-resumption events. Không dựa vào đếm dòng debug duy nhất vì format thay đổi qua phiên bản.

### 10.3. Một test thành công chưa đủ chứng minh resumption luôn xảy ra

Ngay cả khi `N=2`, client có thể:

- Không đọc thông điệp post-handshake trước khi đóng kết nối.
- Có cache bị xóa, timeout hoặc policy không cho reuse.
- Kết nối tới endpoint khác không giải được ticket cũ.
- Negotiation bị thay đổi khiến server từ chối ticket.

Vì thế, đánh giá tính năng bằng nhiều lần kết nối với **một client context có session cache**, xử lý data sau handshake, và xác nhận server **thật sự chấp nhận PSK**. Không coi “không thấy resumption một lần” là “property không hoạt động”.

## 11. Lỗi thường gặp và cách xử lý

| Dấu hiệu | Nguyên nhân có thể | Bước kiểm tra |
| --- | --- | --- |
| Có `System.getProperty` nhưng số ticket không đổi | Đặt **sai tên**, thiếu `Count`; JSSE đã init trước khi đặt | Kiểm tra exact key, đặt `-D` lúc startup, bật debug |
| `N=11` nhưng không có exception | SunJSSE fallback về mặc định `1` | Validate cấu hình ở ứng dụng/CI, tìm debug fallback |
| `N=0` nhưng client vẫn có session/cached state cũ | Cờ chỉ ngăn **phát ticket mới**, không xóa trạng thái trước đó | Dùng fresh client process/cache và kiểm tra ticket lifetime |
| Server log có nhiều hơn `N` dòng `NewSessionTicket` | Nhiều TLS handshakes/connections, có thể phát lại ticket mỗi session | Nhóm log theo handshake/connection |
| Client không thấy `Consuming NewSessionTicket` | Không đọc post-handshake data, đóng socket quá sớm, client khác implementation | Giữ socket mở, truyền data, xem hai phía |
| Server được cấu hình `N=2` nhưng browser không resume | Cache/client policy, timing, SNI/ALPN, endpoints khác nhau | Quan sát PSK negotiation, TLS terminator thực |
| JVM config không tác động traffic ngoài | TLS kết thúc ở reverse proxy/LB | Cấu hình đúng TLS terminator |
| TLS 1.2 không đổi hành vi | Property dành cho **TLS 1.3** | Kiểm tra `getSession().getProtocol()`, không ép TLS 1.2 để test |
| `SSLHandshakeException` / `PKIX` | Truststore/certificate/SAN không đúng | Sửa TLS authentication, không tắt xác thực |
| `Address already in use` trên localhost:8443 | Server cũ chưa đóng hoặc port bị chiếm | Đóng server trước khi chạy cấu hình mới |
| Debug output quá lớn hoặc chứa thông tin nhạy cảm | `javax.net.debug` sinh transcript chi tiết | Chỉ bật trong test, bảo vệ logs và hạn chế retention |
| Property hoạt động ở JDK 24 nhưng không ở server khác | JDK update/vendor/provider khác nhau hoặc native TLS stack | Kiểm chứng runtime thật, release notes và provider |

## 12. Checklist vận hành và triển khai

```text
[ ] java --version/vendor xác nhận bản JDK có hỗ trợ property
[ ] Cấu hình đúng jdk.tls.server.newSessionTicketCount (CÓ Count)
[ ] N là số nguyên 0..10; nếu không đặt thì hiểu mặc định 1
[ ] Xác định TLS termination point thực tế (JVM hay proxy/LB)
[ ] Xác minh JSSE provider bằng SSLContext.getProvider()
[ ] Đặt -D...Count=N trước khi JSSE khởi tạo; restart khi đổi
[ ] Xác minh giao thức được negotiate là TLSv1.3
[ ] Chạy smoke test N=0, N=1, N=2 (và các giá trị cần dùng)
[ ] Dùng TLS debug trong test; không công khai log nhạy cảm
[ ] Quan sát Produced/Consuming NewSessionTicket theo từng connection
[ ] Kiểm tra PSK resumption thực sự, không chỉ đếm tickets
[ ] Kiểm thử reconnect/connection reuse và multi-replica TLS termination
[ ] Đánh giá p95/p99 handshake latency, CPU, bytes, errors
[ ] Có test invalid config để tránh fallback âm thầm
[ ] Đảm bảo authn/authz nghiệp vụ độc lập với resumption
[ ] Giữ khả năng rollback theo môi trường và JDK vendor
```

## 13. Bài tập tư duy và thực hành

### Bài 1 — Xác định các giá trị

Cho `-Djdk.tls.server.newSessionTicketCount=N` với `N` lần lượt là `0, 1, 2, 10, 11, -1`. Những giá trị nào hợp lệ và khi không hợp lệ SunJSSE chọn giá trị nào?

**Đáp án:** `0,1,2,10` hợp lệ; `11,-1` không hợp lệ nên fallback về **`1`** trên SunJSSE hiện hành.

### Bài 2 — Tìm typo

Một tài liệu nội bộ ghi `-Djdk.tls.server.newSessionTicket=3`. Vì sao JVM vẫn chạy mà TLS server không phát ba tickets như mong muốn?

**Đáp án:** thiếu hậu tố **`Count`**; đây là system property sai tên, JVM không nhất thiết báo lỗi khi ứng dụng đặt một system property tùy ý.

### Bài 3 — Phân biệt TLS/HTTP

Một browser gửi 100 request qua một kết nối HTTP/2 đã mở. Liệu `newSessionTicketCount=10` có làm 100 request đó tái handshake TLS 10 lần không?

**Đáp án:** không; **reusing an existing connection** khác với **TLS session resumption ở kết nối mới**.

### Bài 4 — Tắt ticket mới

Sau khi cấu hình `N=0`, có thể tuyên bố “mọi user đã đăng xuất, mọi ticket cũ hết hiệu lực” không?

**Đáp án:** không. Tùy chọn không phát **ticket mới**, không nhất thiết thu hồi ticket/cache hiện có hay logout session ứng dụng.

### Bài 5 — Hai cấu hình dễ nhầm

Phân biệt `newSessionTicketCount`, `sessionTicketTimeout` và `enableSessionTicketExtension`.

**Gợi ý:** số tickets mới, thời hạn session/ticket, và cơ chế lưu trạng thái ticket server-side — ba trách nhiệm khác nhau.

### Bài 6 — Tại sao ba handshake in nhiều tickets?

Trong ví dụ, server chấp nhận 3 kết nối và `N=2`. Bạn đếm 6 dòng `NewSessionTicket`. Đây có phải lỗi không?

**Đáp án:** không nhất thiết. `N` áp dụng **cho mỗi session/handshake đủ điều kiện**, không phải tổng số tickets trong log của cả process. Cần phân nhóm theo connection.

### Bài 7 — Cấu hình không có tác dụng

Một service Spring chạy HTTP nội bộ sau ingress nginx kết thúc TLS từ browser. Team đặt `-Djdk.tls.server.newSessionTicketCount=3` trên JVM của service. Bạn sẽ kiểm tra gì?

**Gợi ý:** property thuộc **SunJSSE server endpoint**; traffic từ browser được nginx xử lý nên phải cấu hình/đo ở nginx hoặc load balancer thực tế.

### Bài 8 — Benchmark công bằng

Hãy thiết kế thí nghiệm so sánh `N=0,1,2,3` với TLS 1.3, cùng provider/client context/certificates/CPU và cùng tỷ lệ reconnect. Nêu ít nhất 5 chỉ số, trong đó có **resumption thực sự**, không chỉ số ticket được phát.

### Bài 9 — Kiểm thử lỗi cấu hình

JDK log cho thấy `jdk.tls.server.newSessionTicketCount defaults to 1 as the property was not between 0 and 10` dù deployment muốn `2`. Cần thay code TLS hay sửa configuration trước?

**Gợi ý:** kiểm tra startup options, nguồn cấu hình, chính tả `Count`, các flags trùng nhau và giá trị `N`; nên fail fast tại config boundary.

## 14. Tài liệu chính thức và đối chiếu hiện hành

- [Oracle — JDK 24 Release Notes, JDK-8328608](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html): **nguồn chuẩn xác cho tên `jdk.tls.server.newSessionTicketCount`**, miền **0–10**, mặc định **1**.
- [Oracle — Consolidated JDK 24 Release Notes](https://www.oracle.com/java/technologies/javase/24all-relnotes.html): cùng thay đổi dưới nhóm `security-libs/javax.net.ssl`.
- [Oracle JDK 24 — JSSE Reference Guide](https://docs.oracle.com/en/java/javase/24/security/java-secure-socket-extension-jsse-reference-guide.html): `SunJSSE`, cấu hình TLS 1.3, PSK resumption, `NewSessionTicket`, timeout và stateless/stateful tickets. **Lưu ý bảng property có chỗ thiếu hậu tố `Count`; ưu tiên tên từ Release Notes và triển khai SunJSSE**.
- [Oracle JDK 27 — JSSE Reference Guide](https://docs.oracle.com/en/java/javase/27/security/java-secure-socket-extension-jsse-reference-guide.html): đối chiếu hành vi TLS 1.3/resumption trên JDK mới, kiểm chứng các system properties liên quan.
- [OpenJDK — `SSLConfiguration` source](https://github.com/openjdk/jdk/blob/master/src/java.base/share/classes/sun/security/ssl/SSLConfiguration.java): xử lý `jdk.tls.server.newSessionTicketCount`, miền hợp lệ và fallback về default.
- [RFC 8446 — The Transport Layer Security (TLS) Protocol Version 1.3](https://www.rfc-editor.org/rfc/rfc8446.html): `4.6.1 New Session Ticket Message` và `2.2 Resumption and Pre-Shared Key`.
- [Oracle — `javax.net.debug` và JSSE debugging](https://docs.oracle.com/en/java/javase/24/security/java-secure-socket-extension-jsse-reference-guide.html): kiểm tra TLS handshake/post-handshake logs; tránh dùng debug như phép đo throughput production.
- [Red Hat OpenJDK 21.0.11 Release Notes](https://docs.redhat.com/en/documentation/red_hat_build_of_openjdk/21/html/release_notes_for_red_hat_build_of_openjdk_21.0.11/rn_openjdk-21011-features_openjdk): ví dụ **backport** property lên một nhánh JDK LTS, nhắc rằng vendor/update version cũng quan trọng.

**Tổng kết:** `jdk.tls.server.newSessionTicketCount` là **system property của SunJSSE** để điều chỉnh **số TLS 1.3 `NewSessionTicket` phát từ server cho mỗi session**, xuất hiện từ **Java 24** (và có thể được backport). Mặc định **1**, chấp nhận **0–10**; `0` nghĩa là không cấp tickets mới, còn input không hợp lệ **fallback về 1** trong SunJSSE hiện hành. Tên property **phải có `Count`**. Hãy cấu hình ở **đúng TLS terminator**, xác minh provider/phiên bản, đọc cả **server và client debug**, đo **PSK resumption thực tế** và tiếp tục thực hiện authn/authz như một trách nhiệm độc lập.
