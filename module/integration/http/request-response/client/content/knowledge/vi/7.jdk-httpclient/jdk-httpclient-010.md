# Cấu hình SSLContext, SSLParameters và executor

Một ứng dụng tích hợp gọi API đối tác qua HTTPS. Trong môi trường phát triển, JDK `HttpClient` kết nối thành công; lên staging thì xuất hiện `SSLHandshakeException` vì CA nội bộ chưa được tin cậy. Sau khi cấu hình truststore, ứng dụng lại bị từ chối vì đối tác yêu cầu **chứng chỉ phía client (mTLS)**. Ở thời điểm tải tăng, các lời gọi `sendAsync(...)` còn chậm bất thường vì executor bị chiếm bởi công việc nặng. Ba vấn đề có nguyên nhân khác nhau, dù đều xuất hiện khi sử dụng cùng một HTTP client.

Bài thuộc chương **JDK HttpClient** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Phạm vi là thiết kế HTTP client tin cậy cho ứng dụng tích hợp dịch vụ: URI, header, phương thức và phản hồi, xác thực, timeout, retry, quản lý kết nối, xử lý lỗi, quan sát và kiểm thử tình huống mạng bất thường. Trọng tâm ở đây là cách cấu hình **`SSLContext`, `SSLParameters` và `Executor`** của `java.net.http.HttpClient` (có từ Java 11) một cách có chủ đích.

## 1. Ba thành phần giải quyết ba nhóm vấn đề

| Thành phần | Chức năng chính | Ví dụ cấu hình | Không chịu trách nhiệm |
| --- | --- | --- | --- |
| **`SSLContext`** | Nguồn cấu hình TLS: trust manager để kiểm tra chứng chỉ server, key manager để cung cấp danh tính client khi cần mTLS, nguồn ngẫu nhiên mật mã | `HttpClient.Builder.sslContext(context)` | HTTP status, OAuth token, JSON parser, retry nghiệp vụ |
| **`SSLParameters`** | Chính sách/tham số của kết nối TLS: protocol, cipher suite, nhận diện tên endpoint và một số tùy chọn TLS | `HttpClient.Builder.sslParameters(params)` | Đọc tệp chứng chỉ, tạo trust manager, cấp thread |
| **`Executor`** | Thực thi một số công việc bất đồng bộ/phụ trợ bên trong HTTP client | `HttpClient.Builder.executor(executor)` | Quyết định CA tin cậy, thay thế timeout, tự tạo connection pool theo kích thước thread |

Các lớp liên hệ như sau:

```mermaid
flowchart LR
    A["Mã ứng dụng<br/>HttpRequest + send/sendAsync"] --> H["JDK HttpClient"]
    SC["SSLContext<br/>KeyManager + TrustManager"] --> H
    SP["SSLParameters<br/>TLS policy"] --> H
    EX["Executor<br/>công việc bất đồng bộ"] --> H
    H --> N["TLS / HTTP connection"]
    N --> S["API đối tác"]
```

**Điểm cốt lõi:** TLS bảo vệ và xác thực **kênh kết nối**, còn header như `Authorization: Bearer ...` thực hiện xác thực/ủy quyền ở **cấp HTTP/API** nếu hợp đồng yêu cầu. Một kết nối TLS hợp lệ không chứng minh người dùng được phép xem hoặc sửa mọi tài nguyên.

## 2. Trường hợp thường gặp: dùng TLS mặc định của JDK

Nếu đối tác dùng chứng chỉ TLS được chuỗi CA trong truststore mặc định của Java tin cậy và **không yêu cầu client certificate**, thông thường không cần tạo một `SSLContext` riêng:

```java
import java.net.http.HttpClient;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
    .connectTimeout(Duration.ofSeconds(3))
    .version(HttpClient.Version.HTTP_2)
    .build();
```

Khi không cung cấp `sslContext(...)`, `HttpClient` sử dụng TLS context mặc định theo môi trường JDK. Client thực hiện kiểm tra chuỗi chứng chỉ và tên máy chủ HTTPS theo cơ chế của JDK. `HTTP_2` ở đây là **phiên bản ưu tiên**, không bảo đảm server sẽ dùng HTTP/2; có thể thương lượng hoặc fallback theo cấu hình và khả năng của hai phía.

Nên bắt đầu bằng cấu hình mặc định nếu đủ yêu cầu, vì nó nhận được các chính sách bảo mật từ JDK và tránh phải bảo trì CA/cipher suite riêng không cần thiết.

**Không nên làm để “cho chạy được”:** thay trust manager bằng logic luôn chấp nhận mọi chứng chỉ, bỏ kiểm tra hostname, bật lại TLS cũ hoặc đặt toàn cục cấu hình JSSE chỉ để sửa một kết nối đối tác. Những cách này làm mất khả năng xác thực server và có thể ảnh hưởng tới các kết nối khác trong cùng ứng dụng.

## 3. `SSLContext`: truststore, keystore và mTLS

`SSLContext` là cấu hình cho giao thức TLS ở phía Java. Với một HTTP client HTTPS, hai loại manager quan trọng nhất là:

- **`TrustManager`:** quyết định có tin cậy chuỗi chứng chỉ mà **server trình bày** hay không. Thường được tạo qua `TrustManagerFactory` từ truststore chứa CA/certificate tin cậy.
- **`KeyManager`:** chọn chứng chỉ và private key **của client** để trình bày khi server yêu cầu client authentication. Thường được tạo qua `KeyManagerFactory` từ keystore chứa khóa riêng và chuỗi chứng chỉ client.

`KeyStore` là kiểu kho khóa/chứng chỉ của Java; cùng lớp này có thể lưu nhiều loại mục. **Vai trò truststore hay keystore phụ thuộc cách kho đó được đưa vào TrustManagerFactory hay KeyManagerFactory**, không chỉ phụ thuộc tên tệp.

### 3.1. Phân biệt HTTPS một chiều và mTLS

```mermaid
sequenceDiagram
    participant C as JDK HttpClient
    participant S as API server
    C->>S: Mở TLS, ClientHello
    S-->>C: Chứng chỉ server + chuỗi CA
    Note over C: TrustManager kiểm tra chain<br/>và hostname phải khớp
    opt Server yêu cầu mTLS
        S-->>C: CertificateRequest
        C->>S: Chứng chỉ client và bằng chứng sở hữu khóa
        Note over S: Server kiểm tra chứng chỉ client<br/>và ánh xạ danh tính/quyền
    end
    C->>S: HTTP request trên kênh TLS
    S-->>C: HTTP response
```

Với HTTPS thông thường, client kiểm tra chứng chỉ của server. Với **mutual TLS (mTLS)**, server còn yêu cầu client trình bày danh tính bằng certificate/private key; cần cấu hình `KeyManager`. Việc gắn keystore client **không bảo đảm** server sẽ chấp nhận: chứng chỉ có thể hết hạn, không đúng CA/EKU, bị thu hồi hoặc không được ánh xạ vào tài khoản đối tác.

Đối tác có thể yêu cầu **cả mTLS và Bearer token**. Hai cơ chế xác thực phục vụ mục đích khác nhau và cần được triển khai đúng theo hợp đồng.

### 3.2. Ví dụ tạo `SSLContext` từ PKCS#12

Ví dụ Java 11+ sau cho phép:

1. Dùng **truststore riêng** ở định dạng PKCS#12 khi đối tác sử dụng CA nội bộ.
2. Nếu không truyền đường dẫn truststore, dựa trên **nguồn trust mặc định** của JSSE.
3. Tùy chọn nạp keystore client PKCS#12 khi cần mTLS.

```java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.GeneralSecurityException;
import java.security.KeyStore;
import java.security.SecureRandom;
import javax.net.ssl.KeyManager;
import javax.net.ssl.KeyManagerFactory;
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;

public final class PartnerTls {
    private PartnerTls() {}

    public static SSLContext createContext(
            Path trustStorePath, char[] trustStorePassword,
            Path clientKeyStorePath, char[] clientStorePassword,
            char[] clientKeyPassword)
            throws GeneralSecurityException, IOException {

        TrustManagerFactory trustFactory = TrustManagerFactory.getInstance(
            TrustManagerFactory.getDefaultAlgorithm());

        // Nếu trustStorePath == null, JSSE dùng trust anchors mặc định.
        KeyStore trustedCAs = trustStorePath == null
            ? null : loadPkcs12(trustStorePath, trustStorePassword);
        trustFactory.init(trustedCAs);

        KeyManager[] keyManagers = null;
        if (clientKeyStorePath != null) {
            KeyStore clientKeys = loadPkcs12(
                clientKeyStorePath, clientStorePassword);

            KeyManagerFactory keyFactory = KeyManagerFactory.getInstance(
                KeyManagerFactory.getDefaultAlgorithm());
            keyFactory.init(clientKeys, clientKeyPassword);
            keyManagers = keyFactory.getKeyManagers();
        }

        SSLContext context = SSLContext.getInstance("TLS");
        context.init(
            keyManagers,
            trustFactory.getTrustManagers(),
            new SecureRandom());
        return context;
    }

    private static KeyStore loadPkcs12(Path path, char[] password)
            throws GeneralSecurityException, IOException {
        KeyStore store = KeyStore.getInstance("PKCS12");
        try (InputStream input = Files.newInputStream(path)) {
            store.load(input, password);
        }
        return store;
    }
}
```

Trong ví dụ, các đường dẫn và mật khẩu **được truyền từ cấu hình/bí mật mà ứng dụng quản lý**; không hardcode credential, không commit keystore chứa private key vào repository. Dùng `char[]` giúp tránh lưu mật khẩu thêm trong các literal bất biến; quy trình bảo vệ/giải phóng dữ liệu nhạy cảm vẫn phải tuân thủ kiến trúc bảo mật của hệ thống.

#### Hai cách gọi hàm theo hợp đồng TLS

| Tình huống | Tham số truststore | Tham số keystore client | Ý nghĩa |
| --- | --- | --- | --- |
| Server dùng CA được JDK tin cậy; client không cần mTLS | `null` | `null` | Kiểm tra chứng chỉ server theo trust mặc định |
| Server dùng CA riêng | Tệp truststore + mật khẩu | `null` | Chỉ tin những trust anchors từ kho tùy chỉnh |
| mTLS với server dùng CA mặc định | `null` | Keystore client + mật khẩu | Gửi certificate khi server yêu cầu |
| mTLS với CA riêng | Truststore tùy chỉnh | Keystore client | Client kiểm tra server và server kiểm tra client |

**Cảnh báo về phạm vi tin cậy:** `TrustManagerFactory.init(customKeyStore)` sử dụng trust anchors trong kho được cung cấp; thao tác này **không mặc nhiên cộng thêm** tất cả CA công khai từ JDK. Nếu API vừa dùng CA nội bộ vừa cần CA công khai, phải thiết kế kho tin cậy hoặc logic trust manager được phê duyệt để bao phủ cả hai. Không tạo “composite trust manager” bằng cách bắt exception rồi chấp nhận chứng chỉ vô điều kiện.

Trong ứng dụng một đối tác, nên truyền `SSLContext` vào **đúng HttpClient chuyên dành cho đối tác đó**, thay vì gọi `SSLContext.setDefault(...)` và vô tình thay trust của toàn bộ tiến trình.

### 3.3. Tệp chứng chỉ và định dạng

| Dữ liệu | Nội dung điển hình | Dùng trong đoạn ví dụ |
| --- | --- | --- |
| Truststore `partner-trust.p12` | CA root/intermediate mà client quyết định tin cậy | `TrustManagerFactory` |
| Keystore `partner-client.p12` | Private key + certificate chain của ứng dụng client | `KeyManagerFactory` |
| Certificate PEM `.crt` | Certificate công khai, **không có private key** | Cần nhập/chuyển đổi phù hợp trước khi dùng với ví dụ PKCS#12 |
| PKCS#12 `.p12`/`.pfx` | Có thể chứa cả private key và certificate; tùy cách tạo kho | `KeyStore.getInstance("PKCS12")` |

Đừng nhầm **CA mà client dùng để xác thực server** với **certificate client trình bày cho server**. Nếu chỉ nạp certificate client vào truststore, Java vẫn không có private key để thực hiện mTLS.

## 4. `SSLParameters`: kiểm soát chính sách TLS

`SSLParameters` mô tả các thông số của TLS session. Trong trường hợp thường gặp, **để mặc định** giúp theo chính sách cập nhật của JDK. Nếu đơn vị bảo mật hoặc đối tác yêu cầu danh sách protocol/cipher cụ thể, cần kiểm tra chúng được provider/JDK hỗ trợ và không yếu hơn chính sách hiện hành.

Ví dụ minh họa:

```java
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLParameters;

SSLContext context = SSLContext.getDefault();
SSLParameters parameters = context.getDefaultSSLParameters();

// Chỉ đặt cụ thể khi yêu cầu vận hành/bảo mật đã được xác minh.
parameters.setProtocols(new String[] { "TLSv1.3", "TLSv1.2" });

// Thể hiện chủ ý kiểm tra tên endpoint theo HTTPS.
parameters.setEndpointIdentificationAlgorithm("HTTPS");
```

Đây là ví dụ cú pháp, không có nghĩa mọi TLS provider đều hỗ trợ cả hai protocol trong mọi môi trường. Khi dùng chính sách giới hạn, so sánh với `context.getSupportedSSLParameters()`, kiểm tra chính sách bảo mật của JDK và thử handshake thực tế. Không bật `SSLv3`, `TLSv1` hoặc `TLSv1.1` chỉ để kết nối với server cũ; cần xử lý tương thích qua quá trình được đánh giá bảo mật.

### 4.1. Các thuộc tính thường nhầm lẫn

| Thiết lập | Tác dụng | Lưu ý |
| --- | --- | --- |
| `setProtocols(...)` | Giới hạn protocol TLS mà client đề xuất theo chính sách được áp dụng | Provider/server phải có giao nhau; có thể lỗi handshake |
| `setCipherSuites(...)` | Giới hạn danh sách thuật toán mật mã | Tùy TLS version/provider; thường nên giữ defaults mạnh của JDK |
| `setEndpointIdentificationAlgorithm("HTTPS")` | Chọn cơ chế nhận diện tên endpoint HTTPS trên SSL engine | JDK `HttpClient` đã có kiểm tra hostname cho HTTPS; không dùng cách tắt kiểm tra |
| `setApplicationProtocols(...)` | ALPN, ví dụ `h2` và `http/1.1` | **Không nên tự đặt** trong `HttpClient` vì danh sách ALPN được client xử lý nội bộ và thay đổi của caller có thể bị bỏ qua |
| `setNeedClientAuth(...)` | Thiết lập yêu cầu chứng chỉ client ở **phía server** | **Không thay thế KeyManager** cho outbound JDK HttpClient |
| `setServerNames(...)` | Cung cấp tên SNI theo chính sách TLS | Thông thường để client suy ra từ hostname URI; chỉ tùy biến khi có hợp đồng rõ ràng |

Javadoc của `HttpClient.Builder.sslParameters(...)` lưu ý rằng một số tham số mà implementation sử dụng nội bộ, **như danh sách application protocols**, không nên do caller thiết lập vì có thể bị bỏ qua. Chọn `HttpClient.Version.HTTP_2` chỉ thể hiện ưu tiên HTTP; client và server vẫn cần thương lượng TLS/ALPN thành công nếu dùng HTTP/2 qua HTTPS.

### 4.2. Kiểm tra hostname khác với tin CA

Hai kiểm tra độc lập:

1. **Chain trust:** chứng chỉ server có chuỗi hợp lệ kết thúc ở trust anchor được client tin cậy?
2. **Endpoint identity:** certificate có chứa DNS name/IP address phù hợp với hostname trong URI HTTPS?

Ví dụ truststore có CA nội bộ hợp lệ nhưng client gọi `https://192.0.2.10` trong khi certificate chỉ có DNS SAN `api.partner.example`. Kết nối có thể thất bại **dù CA đã được tin cậy**. Cần gọi đúng DNS name có trong certificate hoặc yêu cầu đối tác phát hành certificate phù hợp; không bỏ kiểm tra hostname.

Nếu môi trường có HTTPS proxy, mTLS, SNI, network interception hoặc service mesh, phải xác định thực tế TLS được thiết lập giữa những thành phần nào và chứng chỉ nào đang được trình bày. Proxy được cấp phép có thể dùng CA tổ chức; chỉ đưa CA này vào trust khi phù hợp với chính sách bảo mật.

## 5. `Executor` trong `HttpClient`: thực thi bất đồng bộ

`HttpClient.Builder.executor(Executor)` chỉ định executor sử dụng cho các **công việc bất đồng bộ/phụ trợ** của HTTP client. Nếu không chỉ định, JDK dùng executor mặc định theo implementation. Có executor riêng giúp quản lý tài nguyên, đặt tên thread và cô lập một số công việc của một client khỏi những executor khác.

Điều executor **không đảm bảo**:

- Không xác định **số lượng kết nối** đến server; connection reuse, HTTP/2 multiplexing và pool do HTTP stack quản lý.
- Không biến `send(...)` thành non-blocking: `send` vẫn chờ kết quả trên luồng gọi.
- Không thay `connectTimeout`, `HttpRequest.timeout` hoặc deadline nghiệp vụ.
- Không bảo đảm tất cả callback `CompletableFuture` chạy trên executor đã cấu hình: cách chaining `thenApply`, `thenApplyAsync`, các stage hoàn tất trước đó và executor được truyền tường minh đều ảnh hưởng nơi chạy.
- Không tự động lan truyền MDC, trace context hoặc bảo mật dựa trên `ThreadLocal` qua mọi thread.

### 5.1. Vì sao executor có thể gây nghẽn?

Ví dụ cùng một executor chỉ có hai thread được dùng cho hàng trăm tác vụ nặng parse JSON hay truy vấn database. Nếu client hoặc callback chặn thread bằng `join()` chờ kết quả mà việc hoàn tất kết quả cũng cần các thread này, ứng dụng có thể gặp **thread starvation** và tăng latency. Tình huống cụ thể phụ thuộc cách JDK thực thi, nhưng nguyên tắc chung là **không chặn executor phục vụ I/O bằng công việc nặng hoặc chờ vòng phụ thuộc**.

```mermaid
flowchart LR
    A["sendAsync"] --> B["HTTP client / executor"]
    B --> C["Hoàn tất response"]
    C --> D["Chuyển đổi dữ liệu nhẹ"]
    D --> E["Trả kết quả nghiệp vụ"]
    C -. "Tác vụ nặng" .-> F["Executor chuyên cho CPU / DB"]
    F --> E
```

Với xử lý nặng, cân nhắc executor riêng dành cho nghiệp vụ, có giới hạn queue/concurrency và khả năng quan sát. Đừng mặc định cấp thật nhiều thread là cải thiện hiệu suất; quá nhiều thread cũng tạo tranh chấp CPU, bộ nhớ và áp lực downstream.

### 5.2. Ví dụ cấu hình cả TLS và executor

Ví dụ sau dùng **một `HttpClient` tái sử dụng** và một `ExecutorService` riêng cho client. `SSLContext` được tạo trước bởi `PartnerTls.createContext(...)` ở phần 3; body của GET nhỏ nên dùng `BodyHandlers.ofString()` chỉ nhằm minh họa:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLParameters;

public final class PartnerHttpCaller implements AutoCloseable {
    private final ExecutorService executor;
    private final HttpClient client;

    public PartnerHttpCaller(SSLContext context) {
        this.executor = Executors.newFixedThreadPool(8);

        SSLParameters tls = context.getDefaultSSLParameters();
        tls.setProtocols(new String[] { "TLSv1.3", "TLSv1.2" });
        tls.setEndpointIdentificationAlgorithm("HTTPS");

        this.client = HttpClient.newBuilder()
            .sslContext(context)
            .sslParameters(tls)
            .executor(executor)
            .connectTimeout(Duration.ofSeconds(3))
            .version(HttpClient.Version.HTTP_2)
            .build();
    }

    public CompletableFuture<HttpResponse<String>> fetchOrder(
            String accessToken) {
        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create(
                "https://api.partner.example/v1/orders/42"))
            .timeout(Duration.ofSeconds(8))
            .header("Accept", "application/json")
            .header("Authorization", "Bearer " + accessToken)
            .GET()
            .build();

        return client.sendAsync(
            request, HttpResponse.BodyHandlers.ofString());
    }

    @Override
    public void close() {
        // Chỉ gọi sau khi các lời gọi async đã hoàn tất hoặc đã
        // được hủy/điều phối dừng theo chính sách ứng dụng.
        executor.shutdown();
    }
}
```

**Những giới hạn của ví dụ:**

1. `Executors.newFixedThreadPool(8)` giúp dễ hiểu nhưng hàng đợi tác vụ của nó **không có giới hạn độ dài**. Trong production, cần xem xét `ThreadPoolExecutor` với queue hữu hạn, quy tắc từ chối và metric tải nếu hệ thống có nguy cơ bị dồn request.
2. Đặt `TLSv1.3`/`TLSv1.2` chỉ phù hợp khi môi trường hỗ trợ và chính sách yêu cầu; nếu không, có thể giữ cấu hình TLS mặc định của JDK.
3. `HttpRequest.timeout` không phải circuit breaker hoặc timeout chung cho nhiều bước nghiệp vụ. `connectTimeout` chủ yếu giới hạn thiết lập kết nối mới, có thể không áp dụng khi sử dụng kết nối đã tái sử dụng.
4. Khi kết quả `sendAsync` thất bại, `CompletableFuture` hoàn tất exceptional; phía gọi cần phân biệt `IOException`/TLS/timeout/HTTP status. HTTP `4xx`/`5xx` có response hợp lệ thường **không** tự biến thành exceptional future chỉ vì status đó.
5. Ví dụ `close()` ở đây đóng **executor do ứng dụng sở hữu**; không coi đây là bằng chứng đã đóng mọi kết nối của `HttpClient` trên Java 11. Các API quản lý vòng đời của `HttpClient` có khác biệt giữa các bản JDK, nên phải tuân thủ phiên bản runtime thực tế và chỉ shutdown sau khi đã xử lý các request đang chạy.

Để dùng `PartnerHttpCaller` ở quy mô ứng dụng, tạo một instance qua DI/singleton, tái sử dụng cho đối tác tương ứng, giám sát executor và thực hiện shutdown có trật tự khi dừng service. Tạo mới `HttpClient` và executor cho **mỗi request** làm mất lợi thế tái sử dụng kết nối và tăng số thread.

### 5.3. Phân biệt `thenApply`, `thenApplyAsync` và executor HTTP

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

ExecutorService cpuExecutor = Executors.newFixedThreadPool(4);
CompletableFuture<HttpResponse<String>> future =
    partnerClient.fetchOrder(accessToken);

CompletableFuture<OrderDto> parsed = future.thenApplyAsync(
    response -> parseAndValidateOrder(response),
    cpuExecutor);
```

Ở đây, `parseAndValidateOrder(...)` là hàm giả định của adapter: nó phải kiểm tra status, content type và schema trước khi trả DTO. `thenApplyAsync(..., cpuExecutor)` đặt rõ executor cho phần parse/validation, tránh giả định callback nặng luôn chạy trong executor thích hợp. Việc ném exception ở callback làm future `parsed` hoàn tất exceptional; không nên nuốt lỗi và trả `null`.

Không gọi `future.join()` ngay trong một công việc đã chiếm hết các thread của executor cần thiết cho việc hoàn tất tương lai. Với mô hình reactive, dùng composition và giới hạn concurrency thay cho chặn luồng.

## 6. Timeout, lỗi TLS và vòng đời kết nối

Ba cấu hình đang học phải phối hợp với timeout nhưng **không thay thế timeout**:

| Cơ chế | Phạm vi | Điều phải kiểm thử |
| --- | --- | --- |
| `HttpClient.Builder.connectTimeout(...)` | Thiết lập **kết nối mới** trong phạm vi API | Endpoint không kết nối được, IPv4/IPv6, proxy |
| `HttpRequest.Builder.timeout(...)` | Giới hạn thời gian của một request theo cơ chế JDK | TLS chậm, server phản hồi chậm, body tải kéo dài |
| Deadline nghiệp vụ | Tổng thời gian cho các bước, bao gồm retry/backoff | Số lần thử không vượt ngân sách đầu-cuối |
| Executor capacity | Khả năng tiến hành công việc async | Tải đột biến, task nặng, hàng đợi đầy, shutdown |
| TLS policy | Chứng chỉ, hostname, protocol, client auth | CA sai, certificate hết hạn, mTLS thiếu, protocol mismatch |

Đặt `connectTimeout` không đảm bảo mọi kết nối đều thất bại đúng ở mốc đó trong mọi tình huống TLS/proxy; cần kiểm tra riêng **request timeout** và deadline phía ứng dụng. Không đồng nhất `HttpConnectTimeoutException`, `HttpTimeoutException` và `SSLHandshakeException`: chúng cho biết các nhóm sự cố khác nhau.

### 6.1. Cách phân loại ngoại lệ

| Quan sát | Nguyên nhân khả dĩ | Cách xử lý khởi đầu |
| --- | --- | --- |
| `SSLHandshakeException`, lỗi xây chuỗi CA | Không tin CA, chứng chỉ hết hạn/sai chuỗi | Kiểm tra truststore, CA và chain, không tắt validation |
| Lỗi hostname/certificate identity | DNS/IP trong URI không khớp SAN của certificate | Sửa hostname hoặc chứng chỉ, không bỏ hostname verification |
| Server từ chối sau bước yêu cầu client certificate | Thiếu/sai client keypair, CA/EKU, sai ánh xạ danh tính | Kiểm tra `KeyManager` và cấu hình mTLS phía đối tác |
| TLS alert về protocol/cipher | Không có protocol/cipher suite tương thích | So sánh chính sách cả hai bên; không mặc định hạ cấp bảo mật |
| `HttpConnectTimeoutException` | Thời gian kết nối mới vượt giới hạn | Kiểm tra DNS, proxy, mạng, routing và connect timeout |
| `HttpTimeoutException` | Request vượt timeout được cấu hình | Kiểm tra thời gian xử lý, body, deadline và tải hệ thống |
| `RejectedExecutionException` hoặc task bị dồn | Executor quá tải/đang shutdown (tùy implementation) | Điều chỉnh concurrency và vòng đời; không retry vô hạn |
| `401`/`403` qua HTTP response hoàn chỉnh | Credential/API permission không hợp lệ | Xử lý token/quyền theo hợp đồng; thường không phải lỗi TLS |

Không dựa vào **chuỗi thông điệp exception cố định** vì JDK, TLS provider và proxy có thể thay đổi thông điệp. Ưu tiên phân loại theo type/cause chain và ghi lại metadata an toàn cho vận hành.

### 6.2. TLS handshake thất bại không phải tín hiệu retry vô hạn

Lỗi CA không được tin, hostname sai hoặc client certificate không hợp lệ thường **không tự sửa được** sau vài lần retry. Thử lại liên tục làm tăng tải và che khuất cấu hình sai. Chỉ cân nhắc retry khi bằng chứng cho thấy lỗi thực sự tạm thời (ví dụ gián đoạn mạng), có giới hạn và phù hợp idempotency.

Nếu TLS thất bại trước khi request HTTP được gửi, server thường chưa xử lý HTTP request ở kết nối thất bại đó. Nhưng nếu lỗi xuất hiện **sau khi HTTP request đã đi qua một kết nối TLS hợp lệ**, chẳng hạn connection reset khi đợi response, không thể kết luận server chưa thực hiện thao tác POST. Quyết định retry vẫn phải theo hợp đồng nghiệp vụ.

### 6.3. Certificate rotation và truststore đang chạy

Tệp truststore/keystore được load vào `SSLContext` theo logic ứng dụng; sửa tệp trên đĩa **không tự động cập nhật** context và những kết nối TLS đang tồn tại. Khi đối tác luân chuyển certificate/client key:

1. Cập nhật vật liệu tin cậy/khóa qua cơ chế quản lý bí mật đã phê duyệt.
2. Tạo `SSLContext` và `HttpClient` mới với cấu hình đã kiểm chứng khi cần.
3. Chuyển request mới sang client mới, cho request cũ hoàn tất và dừng tài nguyên cũ theo khả năng runtime.
4. Quan sát handshake failure, số kết nối đang dùng, request timeout và dấu hiệu phụ thuộc keystore cũ.

Nên kiểm thử giai đoạn chồng lấn chứng chỉ cũ và mới để giảm gián đoạn. Không sửa keystore trong khi một upload lớn đang dựa vào nó rồi giả định mọi kết nối sẽ sử dụng ngay credential mới.

## 7. Bảo mật: những cách cấu hình cần tránh

| Cách làm | Nguy cơ | Thực hành đúng |
| --- | --- | --- |
| `X509TrustManager` chấp nhận mọi certificate | Kết nối có thể bị giả mạo/man-in-the-middle | Dùng CA/truststore được xác nhận |
| Tắt hostname verification | Certificate hợp lệ của host khác có thể bị chấp nhận | Gọi URI đúng tên trong SAN; bảo toàn xác minh endpoint |
| Thiết lập truststore toàn cục chỉ cho một đối tác | Làm thay đổi trust của service khác trong tiến trình | Dùng `SSLContext` theo `HttpClient` |
| Đưa private key/client `.p12` vào repository | Lộ danh tính mTLS của ứng dụng | Quản lý bí mật và quyền file chặt chẽ |
| Bật protocol/cipher yếu để “sửa handshake” | Giảm bảo mật của toàn kết nối | Giải quyết tương thích với đối tác và chính sách an toàn |
| Tự can thiệp ALPN của `HttpClient` | Phá thương lượng HTTP/2 hoặc cấu hình bị bỏ qua | Để client quản lý ALPN; kiểm tra negotiated protocol |
| Dùng executor của HTTP client cho tác vụ blocking nặng | Thread starvation, timeout và hàng đợi tăng | Tách công việc nặng và giới hạn concurrency |
| Log header `Authorization` hoặc private key | Rò credential trong telemetry | Chỉ log metadata, nguyên nhân lỗi và correlation ID |

**Không nên** làm ngơ lỗi TLS bằng cách fallback từ HTTPS sang HTTP không mã hóa. Với API chứa token, dữ liệu cá nhân hoặc thông tin giao dịch, việc downgrade có thể làm lộ dữ liệu và vi phạm hợp đồng.

## 8. Kiểm thử cấu hình trên đường truyền thật

Đối với `SSLContext`/`SSLParameters`, test chỉ mock `HttpClient.send(...)` không xác minh được CA, SAN, client certificate, TLS negotiation hay proxy. Nên dùng **HTTPS test server** với certificate do CA thử nghiệm tạo ra, đồng thời thử với staging được phép của đối tác. Test không nên phụ thuộc một CA public có thể xoay vòng ngoài kiểm soát.

| Kịch bản | Kỳ vọng |
| --- | --- |
| Certificate server hợp lệ, CA được trust | TLS handshake thành công, HTTP response đọc được |
| CA nội bộ không có trong truststore client | Handshake thất bại; không tự chấp nhận certificate |
| CA đúng nhưng hostname trong URI khác SAN | Handshake/endpoint validation thất bại |
| Server certificate hết hạn hoặc chưa hiệu lực | Không thiết lập HTTPS như kết nối tin cậy |
| Server yêu cầu mTLS, client không có keypair | Kết nối bị từ chối hoặc không thể hoàn tất auth |
| Client certificate hợp lệ, server tin CA client | mTLS handshake thành công theo chính sách server |
| Client certificate sai CA, hết hạn hoặc thiếu quyền | Bị từ chối; không nhầm thành lỗi JSON |
| Client/server không có protocol TLS chung | Handshake thất bại, không fallback vô điều kiện sang TLS yếu |
| Server hỗ trợ HTTP/2 qua ALPN | `response.version()` phản ánh phiên bản HTTP đã thương lượng |
| Server chỉ hỗ trợ HTTP/1.1 | HTTP client có thể fallback khi API/config cho phép |
| HTTPS qua proxy doanh nghiệp được phép | Kết nối phù hợp trust/proxy policy; không chuyển token tới origin sai |
| Executor ít thread và tải cao | Latency, queue, task completion và shutdown được giám sát |
| `sendAsync` đang chạy khi shutdown | Không đóng tài nguyên trước khi xử lý/điều phối request dở |
| Kết nối mới timeout và request timeout | Phân loại đúng exception, không retry vô hạn |
| Server reset sau khi nhận POST body | Không tự kết luận server chưa xử lý; kiểm tra idempotency/đối soát |
| Thay đổi truststore/keypair giữa vòng đời | Client mới dùng cấu hình mới; client cũ được thu hồi có kiểm soát |

### 8.1. Một test với `response.version()`

```java
// Ví dụ minh họa sau khi HTTPS test server được cấu hình đúng.
HttpRequest request = HttpRequest.newBuilder()
    .uri(URI.create("https://tls-test.internal.example/health"))
    .timeout(Duration.ofSeconds(5))
    .GET()
    .build();

HttpResponse<Void> response = client.send(
    request, HttpResponse.BodyHandlers.discarding());

HttpClient.Version negotiated = response.version();
// Assert HTTP_2 hoặc HTTP_1_1 dựa trên cấu hình test server.
// Đừng mặc định set .version(HTTP_2) luôn cho response HTTP_2.
```

Ở bài test thực, certificate, CA, hostname và truststore phải nằm trong **fixture được kiểm soát**, hoặc staging có môi trường DNS/TLS phù hợp. Việc chỉ kiểm tra `response.version()` không chứng minh hoàn toàn chính sách mTLS; cần kiểm thử riêng trường hợp thiếu/sai client certificate.

### 8.2. Gợi ý quan sát khi vận hành

Ghi nhận những trường không làm lộ bí mật:

```text
partner=shipping-api
method=GET
route=/v1/orders/{id}
tls_error_kind=none
http_version=HTTP_2
http_status=200
elapsed_ms=186
retry_attempt=1
trace_id=<trace-id>
```

Khi handshake thất bại, `http_status` có thể **không có giá trị**, vì chưa nhận được HTTP response. Dùng `tls_error_kind=certificate_untrusted`, `hostname_mismatch` hoặc `protocol_negotiation` nếu đã phân loại đúng; tránh ghi raw certificate/private key/token. Với executor, theo dõi active threads, queue length, rejected tasks (nếu dùng bounded executor), thời gian chờ và số request bất đồng bộ chưa hoàn tất.

## 9. Tình huống thực hành

**Bối cảnh:** `ShippingPartnerAdapter` cần gọi `https://api.shipping.example` qua HTTPS. Development sử dụng CA công khai, staging đi qua gateway với CA nội bộ, còn production yêu cầu mTLS và Bearer token. Ứng dụng có khoảng vài trăm request đồng thời; `sendAsync` dùng một client tái sử dụng.

**Câu hỏi 1: Có cần custom SSLContext trong development không?**

Không nhất thiết. Nếu server dùng certificate được JSSE mặc định tin cậy và không yêu cầu client keypair, client mặc định thường đủ.

**Câu hỏi 2: Nạp chứng chỉ client vào truststore có đáp ứng mTLS không?**

Không. mTLS phía client cần **private key + certificate chain** qua `KeyManager`; truststore phục vụ xác minh server.

**Câu hỏi 3: Chứng chỉ server do CA nội bộ ký đã được trust, nhưng hostname không khớp SAN. Có nên tắt hostname verification?**

Không. Cần dùng hostname đúng trong URI hoặc sửa certificate/định tuyến của môi trường. Trust CA không thay thế kiểm tra tên endpoint.

**Câu hỏi 4: Đặt `HttpClient.Version.HTTP_2` có ép server chỉ dùng HTTP/2 không?**

Không. Đó là phiên bản ưu tiên; thực tế được quyết định sau khi thương lượng giao thức. Kiểm tra `HttpResponse.version()` và endpoint kiểm thử.

**Câu hỏi 5: Dùng executor 8 thread có nghĩa client chỉ mở 8 kết nối không?**

Không. Executor phục vụ công việc bất đồng bộ, còn quản lý kết nối là trách nhiệm riêng của HTTP stack; HTTP/2 có thể ghép nhiều stream trên một kết nối.

**Câu hỏi 6: Đối tác trả `401` sau handshake thành công là lỗi gì?**

Đó là **HTTP response**, có thể liên quan credential/authorization ở tầng API; không tự coi là lỗi truststore/mTLS, dù hợp đồng vẫn có thể dùng mTLS kết hợp Bearer token.

**Câu hỏi 7: Đối tác đổi CA ở production; chỉ thay file .p12 tại đường dẫn cũ có đủ không?**

Không thể mặc định như vậy. `SSLContext` đã khởi tạo không tự load lại file; cần quy trình làm mới context/client và điều phối kết nối cũ.

## 10. Checklist cấu hình và vận hành

### TLS và danh tính

- [ ] Đã xác định đối tác dùng CA công khai hay CA nội bộ, có yêu cầu mTLS không.
- [ ] Đã chọn đúng truststore cho **chứng chỉ server**, keystore có **private key/client certificate** cho mTLS.
- [ ] Đã xác minh DNS/SAN, thời hạn certificate, trust chain và cấu hình SNI/proxy liên quan.
- [ ] Không dùng trust-all manager, không tắt hostname verification, không downgrade sang TLS yếu.
- [ ] Nếu tùy biến `SSLParameters`, đã kiểm tra protocol/cipher được JDK/provider/server hỗ trợ.
- [ ] Không tự can thiệp ALPN khi `HttpClient` cần thương lượng HTTP/2.
- [ ] Credential/PKCS#12 được quản lý an toàn, có kế hoạch certificate rotation.

### Executor và độ tin cậy

- [ ] Một `HttpClient` được tái sử dụng phù hợp với vòng đời service/đối tác.
- [ ] Đã phân biệt executor của HTTP client với connection pool và CPU/DB executor của ứng dụng.
- [ ] Có giới hạn concurrency/queue và phương án khi executor quá tải.
- [ ] Không block executor bằng các `join()` có nguy cơ chờ vòng phụ thuộc.
- [ ] Đã thiết lập connect timeout, per-request timeout và deadline nghiệp vụ.
- [ ] Đã kiểm thử TLS handshake failure, lỗi hostname, mTLS, timeout, HTTP/1.1/2 và shutdown.
- [ ] Retry dựa trên loại lỗi, idempotency và ngân sách thời gian; lỗi chứng chỉ cố định không retry vô hạn.
- [ ] Đã quan sát đúng lỗi TLS/transport, status HTTP nếu có, executor và trace mà không làm lộ credential.

**Ghi nhớ:** **`SSLContext`** xác định *đặt niềm tin vào CA nào và dùng danh tính client nào*; **`SSLParameters`** xác định *chính sách kết nối TLS*; **`Executor`** điều phối *công việc bất đồng bộ của JDK `HttpClient`*. Cấu hình tin cậy giữ nguyên kiểm tra chứng chỉ/hostname, cô lập trust theo đối tác, dùng executor đúng mục đích, phối hợp timeout và retry, đồng thời kiểm thử lỗi TLS và tình huống tải cao trên đường truyền thật.
