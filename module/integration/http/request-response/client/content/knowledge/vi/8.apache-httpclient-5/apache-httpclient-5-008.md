# Cấu hình redirect, xác thực, proxy và TLS

Một HTTP client dùng trong production thường phải đi qua nhiều lớp hạ tầng: server có thể chuyển hướng sang URI khác, endpoint yêu cầu xác thực, mạng doanh nghiệp bắt buộc đi qua proxy và kết nối HTTPS cần xác minh chứng thư. **Apache HttpClient 5** cung cấp các điểm cấu hình riêng cho từng nhu cầu. Nếu gộp mọi thiết lập vào một đoạn code khởi tạo client mà không hiểu phạm vi của chúng, ứng dụng dễ gửi credential sai đích, bỏ qua lỗi TLS hoặc đi theo redirect ngoài dự kiến.

Bài thuộc chương **Apache HttpClient 5** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Nội dung tập trung vào API classic của HttpClient 5: «CloseableHttpClient», «HttpClients.custom()», «RequestConfig», connection manager, «CredentialsProvider», route planner và TLS strategy. Các ví dụ kết hợp «ClientTlsStrategyBuilder.buildClassic()» nên nhắm tới HttpClient **5.5 trở lên**; nếu dự án dùng 5.0–5.4, hãy chọn API TLS tương ứng với phiên bản đó và đối chiếu Javadoc trong dependency.

Sau bài này, bạn có thể:

- Chọn và giới hạn chính sách redirect, hiểu vai trò của «RedirectStrategy».
- Cấu hình xác thực Basic, Digest theo challenge và Bearer token; phân biệt credential của server với credential của proxy.
- Đưa request qua proxy tĩnh hoặc proxy theo cấu hình hệ thống.
- Cấu hình trust store, client certificate và TLS strategy mà vẫn giữ hostname verification.
- Phân biệt timeout chờ pool, connect, TLS handshake và response inactivity.
- Kết hợp các cấu hình thành một client có pool, vòng đời rõ ràng và kiểm thử được.

## 1. Các lớp cấu hình trong Apache HttpClient 5

HttpClient 5 chia cấu hình theo nơi và thời điểm nó có hiệu lực. Hiểu phạm vi trước khi viết code sẽ giúp tránh đặt nhầm timeout hoặc chia sẻ credential giữa những người dùng khác nhau.

~~~text
HttpClients.custom()
      |
      +-- HttpClientBuilder
      |      +-- CredentialsProvider / CookieStore mặc định
      |      +-- Proxy / RoutePlanner
      |      +-- RedirectStrategy / RetryStrategy
      |      +-- ConnectionManager
      |
      +-- PoolingHttpClientConnectionManager
      |      +-- ConnectionConfig: TCP connect, socket, TTL
      |      +-- TlsConfig / TlsSocketStrategy: TLS handshake
      |      +-- Pool limits: tổng kết nối và theo route
      |
      +-- RequestConfig
             +-- chờ lấy connection từ pool
             +-- response timeout
             +-- redirect, cookie spec, auth schemes
~~~

| Thành phần | Phạm vi | Ví dụ |
| --- | --- | --- |
| **HttpClientBuilder** | Cấu hình client và các thành phần dùng chung | Proxy, redirect strategy, credentials provider, cookie store |
| **RequestConfig** | Một lần trao đổi HTTP | Redirect có bật không, số redirect tối đa, response timeout, thời gian chờ pool |
| **ConnectionConfig** | Cấu hình kết nối theo route | Connect timeout, socket timeout, validate idle connection, TTL |
| **TlsConfig** | Bắt tay TLS theo host | Handshake timeout, phiên bản TLS được phép |
| **TlsSocketStrategy** | Cách nâng socket lên kết nối TLS | «DefaultClientTlsStrategy» |
| **CredentialsProvider** | Tra cứu credential theo scope | Credential cho host API hoặc proxy |
| **CookieStore** | Lưu cookie giữa các request của client/context | «BasicCookieStore» |

«RequestConfig» là một config bean bất biến sau khi build. Có thể đặt cấu hình mặc định trên client rồi ghi đè ở request cần hành vi riêng. Cấu hình kết nối và TLS thường được đặt trên connection manager, vì chúng điều khiển cách tạo và quản lý kết nối thay vì chỉ điều khiển một message exchange.

## 2. Redirect: quyết định client có tự đi theo Location không

Server dùng redirect để yêu cầu client tiếp tục ở URI khác. Response redirect thường có header «Location»; client phải quyết định có tự gửi request mới hay trả response đó về cho caller.

Các status thường gặp:

| Status | Ý nghĩa | Điểm cần kiểm tra |
| --- | --- | --- |
| **301 Moved Permanently** | URI chuyển lâu dài | Cache URI mới và method được giữ/đổi theo strategy |
| **302 Found** | URI chuyển tạm thời | Hành vi với POST phụ thuộc strategy và ngữ nghĩa HTTP |
| **303 See Other** | Xem kết quả ở URI khác | Thường chuyển sang GET |
| **307 Temporary Redirect** | Chuyển hướng tạm thời | Giữ method và body theo ngữ nghĩa HTTP |
| **308 Permanent Redirect** | Chuyển hướng lâu dài | Giữ method và body theo ngữ nghĩa HTTP |

### Cấu hình redirect bằng RequestConfig

Trong HttpClient 5, xử lý redirect được bật mặc định; giới hạn mặc định là 50 lần và circular redirect bị cấm. «RequestConfig.Builder» cho phép đặt giới hạn thấp hơn và giữ rõ chính sách ngăn vòng lặp:

~~~java
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.core5.util.Timeout;

RequestConfig requestConfig = RequestConfig.custom()
        .setRedirectsEnabled(true)
        .setMaxRedirects(5)
        .setCircularRedirectsAllowed(false)
        .setResponseTimeout(Timeout.ofSeconds(8))
        .build();
~~~

«setMaxRedirects(5)» giới hạn chuỗi redirect; «setCircularRedirectsAllowed(false)» không cho phép quay lại URI đã gặp theo cơ chế phát hiện vòng lặp. Nếu cần tự xử lý «Location», tắt redirect:

~~~java
RequestConfig noAutoRedirect = RequestConfig.custom()
        .setRedirectsEnabled(false)
        .build();

CloseableHttpClient client = HttpClients.custom()
        .setDefaultRequestConfig(noAutoRedirect)
        .build();
~~~

Khi tắt tự động redirect, caller nhận status 3xx và có thể kiểm tra «Location», xác thực scheme/host/port cho URI tiếp theo rồi tạo request mới. Cách này hữu ích khi đích redirect chịu ảnh hưởng từ dữ liệu không tin cậy hoặc khi cần quy tắc allow-list rõ ràng.

### DefaultRedirectStrategy và LaxRedirectStrategy

«HttpClientBuilder» sử dụng «DefaultRedirectStrategy» nếu ứng dụng không cung cấp strategy khác. «LaxRedirectStrategy» nới lỏng quy tắc redirect để hỗ trợ thêm POST và DELETE theo status response. Chỉ chọn Lax khi hợp đồng API xác nhận hành vi đó an toàn.

~~~java
import org.apache.hc.client5.http.impl.LaxRedirectStrategy;

CloseableHttpClient client = HttpClients.custom()
        .setRedirectStrategy(new LaxRedirectStrategy())
        .build();
~~~

Redirect POST không đơn giản là “đi tới URL mới”. Request body có thể phải gửi lại; body dạng stream không repeatable có thể không gửi lại được. Nếu request tạo đơn, thanh toán hoặc gửi thông báo, hãy xác định rõ server đã xử lý request đầu tiên chưa và có cơ chế idempotency hay không.

### Redirect và credential

Redirect sang host hoặc scheme khác có thể khiến client gửi thông tin xác thực tới nơi không mong muốn. Không giả định mọi phiên bản hoặc mọi strategy đều chuyển tiếp header giống nhau. Với redirect ra ngoài authority ban đầu, cần kiểm tra chính sách chuyển tiếp «Authorization», «Cookie» và các header nhạy cảm của phiên bản HttpClient đang dùng.

Các nguyên tắc nên áp dụng:

1. Giới hạn số lần redirect.
2. Chỉ cho phép scheme cần thiết, thường là HTTPS.
3. Kiểm tra host/port đích theo allow-list nếu URL/Location không hoàn toàn tin cậy.
4. Không đưa bearer token hoặc cookie vào URL.
5. Kiểm thử redirect cùng host và khác host, cả khi request có body.

## 3. Xác thực với CredentialsProvider

HttpClient 5 hỗ trợ cơ chế xác thực HTTP theo challenge. Server có thể trả «401 Unauthorized» kèm «WWW-Authenticate»; proxy có thể trả «407 Proxy Authentication Required» kèm «Proxy-Authenticate». Hai luồng này khác nhau: credential của API server không được dùng thay cho credential của proxy.

«CredentialsProvider» lưu credential theo **authentication scope** (host, port, realm và scheme khi có). Client tra cứu credential phù hợp khi xử lý challenge. Không nên lưu credential không giới hạn host nếu ứng dụng truy cập nhiều dịch vụ.

### Basic authentication theo challenge

Ví dụ cấu hình credential cho một API host:

~~~java
import org.apache.hc.client5.http.auth.CredentialsProvider;
import org.apache.hc.client5.http.impl.auth.CredentialsProviderBuilder;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.core5.http.HttpHost;

HttpHost apiHost = new HttpHost("https", "api.example.com", 443);

CredentialsProvider credentialsProvider = CredentialsProviderBuilder.create()
        .add(apiHost, "service-user", password.toCharArray())
        .build();

CloseableHttpClient client = HttpClients.custom()
        .setDefaultCredentialsProvider(credentialsProvider)
        .build();
~~~

Khi server đưa ra challenge Basic và scope khớp, HttpClient có thể tạo Authorization header theo cơ chế xác thực. Basic chỉ mã hóa credential bằng Base64, không tự mã hóa bí mật; chỉ sử dụng qua TLS với certificate được xác minh.

Trong ứng dụng thật, lấy password từ secret manager hoặc cơ chế cấu hình bí mật phù hợp, không hard-code hoặc ghi vào log. Nếu client phục vụ nhiều tenant, dùng provider/context có phạm vi credential tương ứng, không đưa credential của một tenant vào client dùng chung cho tenant khác.

### Bearer token

Với OAuth2 access token hoặc token dạng bearer do hệ thống phát hành, cách thông dụng là gắn header vào request:

~~~java
import org.apache.hc.client5.http.classic.methods.HttpGet;

HttpGet request = new HttpGet("https://api.example.com/v1/profile");
request.setHeader("Authorization", "Bearer " + accessToken);
request.setHeader("Accept", "application/json");
~~~

Bearer token là quyền truy cập dạng possession: ai có token có thể dùng token trong phạm vi quyền được cấp. Vì vậy:

- Không đặt token trong query string.
- Không log Authorization hoặc request headers nguyên vẹn.
- Dùng HTTPS và xác minh certificate.
- Lấy token từ thành phần quản lý vòng đời credential; refresh token không phải trách nhiệm tự động của «CredentialsProvider».
- Khi token hết hạn, xử lý 401 theo hợp đồng xác thực; tránh lặp vô hạn bằng cách refresh rồi gửi lại.

### Phân biệt xác thực server và proxy

Một client có thể cần hai bộ credential:

~~~java
HttpHost apiHost = new HttpHost("https", "api.example.com", 443);
HttpHost proxyHost = new HttpHost("http", "proxy.corp.example", 8080);

CredentialsProvider credentialsProvider = CredentialsProviderBuilder.create()
        .add(apiHost, apiUser, apiPassword.toCharArray())
        .add(proxyHost, proxyUser, proxyPassword.toCharArray())
        .build();
~~~

«CredentialsProviderBuilder.add(HttpHost, username, char[])» gắn credential vào host tương ứng. Khi có challenge, HttpClient chọn credential theo scope. Với proxy HTTPS CONNECT, proxy authentication diễn ra ở bước thiết lập tunnel; authentication tới API server vẫn là một luồng riêng bên trong tunnel TLS.

### Preemptive authentication

Preemptive authentication gửi credential ngay từ request đầu tiên, trước khi nhận challenge. Điều này có thể giảm một vòng trao đổi nhưng tăng rủi ro nếu route/host không được kiểm soát. Chỉ dùng khi cần thiết và khi target host được xác định chặt chẽ. Mặc định nên ưu tiên challenge-based authentication.

## 4. Proxy: định tuyến request qua gateway trung gian

Proxy thường được dùng trong mạng doanh nghiệp để kiểm soát outbound traffic, lọc truy cập hoặc ghi nhận hoạt động. Apache HttpClient 5 hỗ trợ proxy cố định và route planner.

### Proxy cố định bằng setProxy

~~~java
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.core5.http.HttpHost;

HttpHost proxy = new HttpHost("http", "proxy.corp.example", 8080);

CloseableHttpClient client = HttpClients.custom()
        .setProxy(proxy)
        .build();
~~~

«setProxy()» đặt proxy mặc định. Nếu đồng thời cung cấp route planner riêng, route planner có thể quyết định đường đi và ghi đè lựa chọn proxy mặc định. Dùng một cách định tuyến nhất quán để tránh cấu hình khó dự đoán.

Có thể cấu hình rõ ràng bằng «DefaultProxyRoutePlanner»:

~~~java
import org.apache.hc.client5.http.impl.routing.DefaultProxyRoutePlanner;

CloseableHttpClient client = HttpClients.custom()
        .setRoutePlanner(new DefaultProxyRoutePlanner(proxy))
        .build();
~~~

### Dùng proxy hệ thống

Nếu môi trường vận hành quản lý proxy qua system properties hoặc «ProxySelector», có thể dùng:

~~~java
CloseableHttpClient client = HttpClients.custom()
        .useSystemProperties()
        .build();
~~~

«useSystemProperties()» yêu cầu builder lấy các system properties liên quan khi tạo implementation mặc định. Hãy kiểm tra chính xác cấu hình của container/host và «http.nonProxyHosts», «https.proxyHost», «https.proxyPort»… trước khi triển khai. Không giả định cấu hình trình duyệt tự động được áp dụng cho ứng dụng Java.

### Proxy authentication và status 407

Proxy có thể yêu cầu credential riêng. Dùng «CredentialsProvider» với scope của proxy:

~~~java
HttpHost proxy = new HttpHost("http", "proxy.corp.example", 8080);

CredentialsProvider proxyCredentials = CredentialsProviderBuilder.create()
        .add(proxy, proxyUser, proxyPassword.toCharArray())
        .build();

CloseableHttpClient client = HttpClients.custom()
        .setProxy(proxy)
        .setDefaultCredentialsProvider(proxyCredentials)
        .build();
~~~

Trong client dùng cả API credentials và proxy credentials, đăng ký cả hai scope vào cùng provider hoặc dùng context phù hợp. Nếu nhận 407, kiểm tra proxy host/port, scheme xác thực được proxy chấp nhận và credential proxy. Đừng sửa header Authorization của API để xử lý 407.

Với HTTPS qua HTTP proxy, client thường thiết lập tunnel bằng CONNECT rồi thực hiện TLS tới target trong tunnel. Certificate của target vẫn phải được xác minh theo hostname và trust chain. Nếu proxy thực hiện TLS inspection, tổ chức cần cung cấp CA được phê duyệt vào trust store; không dùng trust-all để vượt lỗi.

## 5. TLS: trust store, client certificate và hostname verification

TLS bảo vệ dữ liệu truyền và xác thực danh tính server. Trong HttpClient 5 classic, TLS được cấu hình qua «SSLContext», «TlsSocketStrategy» và connection manager.

### Dùng cấu hình trust mặc định

Nếu server dùng chứng thư được tin cậy bởi trust store mặc định của JVM, HttpClient có thể dùng TLS mặc định:

~~~java
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;

CloseableHttpClient client = HttpClients.custom()
        .build();
~~~

Không cần tạo SSLContext tùy chỉnh nếu không có yêu cầu riêng. Việc giữ mặc định giúp client sử dụng trust configuration đã được quản trị ở JVM/container.

### Trust store riêng cho CA nội bộ

Nếu API dùng CA nội bộ được tổ chức phê duyệt, nạp CA đó vào trust store rồi tạo SSLContext:

~~~java
import java.io.InputStream;
import java.security.KeyStore;
import javax.net.ssl.SSLContext;

import org.apache.hc.core5.ssl.SSLContexts;

KeyStore trustStore = KeyStore.getInstance("PKCS12");
try (InputStream input = trustStoreInputStream) {
    trustStore.load(input, trustStorePassword);
}

SSLContext sslContext = SSLContexts.custom()
        .loadTrustMaterial(trustStore, null)
        .build();
~~~

«trustStoreInputStream» và «trustStorePassword» là dữ liệu do ứng dụng quản lý an toàn. «loadTrustMaterial(trustStore, null)» dùng TrustManager mặc định để xác minh certificate chain theo các CA có trong store. Chỉ đưa CA/chain phù hợp vào trust store; không nhập chứng thư tùy tiện từ một endpoint chưa xác minh.

### Cấu hình TLS strategy cho classic client

Với HttpClient 5.5+, dùng «ClientTlsStrategyBuilder.buildClassic()» để tạo TLS strategy cho classic transport rồi gắn vào «PoolingHttpClientConnectionManagerBuilder». Phương thức «buildClassic()» được bổ sung ở dòng 5.5; không thay nó bằng «build()» deprecated trong code mới:

~~~java
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.client5.http.ssl.ClientTlsStrategyBuilder;
import org.apache.hc.client5.http.ssl.TlsSocketStrategy;
import org.apache.hc.core5.http.ssl.TLS;

TlsSocketStrategy tlsStrategy = ClientTlsStrategyBuilder.create()
        .setSslContext(sslContext)
        .setTlsVersions(TLS.V_1_3, TLS.V_1_2)
        .buildClassic();

PoolingHttpClientConnectionManager connectionManager =
        PoolingHttpClientConnectionManagerBuilder.create()
                .setTlsSocketStrategy(tlsStrategy)
                .build();
~~~

Ví dụ cho phép TLS 1.3 và TLS 1.2. Phiên bản TLS thực tế được thương lượng với server. Không bật giao thức cũ hoặc cipher yếu chỉ để làm cho một endpoint cũ hoạt động; nếu dịch vụ chỉ hỗ trợ TLS yếu, cần xử lý ở cấp dịch vụ và chính sách bảo mật.

### Mutual TLS (mTLS)

Trong mTLS, client cũng chứng minh danh tính bằng certificate. Nạp private key và certificate chain của client từ key store:

~~~java
KeyStore clientKeyStore = KeyStore.getInstance("PKCS12");
try (InputStream input = clientKeyStoreInputStream) {
    clientKeyStore.load(input, keyStorePassword);
}

SSLContext sslContext = SSLContexts.custom()
        .loadTrustMaterial(trustStore, null)
        .loadKeyMaterial(clientKeyStore, keyPassword)
        .build();
~~~

Sau đó dùng SSLContext này với TLS strategy như ví dụ trước. Server vẫn phải được xác minh theo trust store; certificate client chỉ chứng minh danh tính client với server. Quản lý private key, mật khẩu và rotation certificate qua secret/key management phù hợp.

### Không tắt xác minh hostname

Tránh các cấu hình như «TrustAllStrategy», «NoopHostnameVerifier» hoặc SSLContext chấp nhận mọi certificate trong production. Chúng làm mất khả năng xác minh danh tính server, khiến TLS có mã hóa nhưng không còn bảo đảm đang nói chuyện với đúng máy chủ. Nếu gặp lỗi certificate:

1. Kiểm tra thời hạn, SAN/hostname và chain của chứng thư.
2. Kiểm tra trust store mà JVM/container thực sự sử dụng.
3. Kiểm tra clock của máy và intermediate CA.
4. Nếu có TLS inspection, yêu cầu CA của proxy theo quy trình bảo mật.
5. Không biến lỗi xác minh thành chế độ bỏ qua kiểm tra.

## 6. Kết hợp timeout với redirect, proxy và TLS

Một request có thể chờ ở nhiều giai đoạn:

~~~text
Chờ connection pool
       |
       v
DNS / TCP connect
       |
       v
Proxy CONNECT (nếu có)
       |
       v
TLS handshake
       |
       v
Gửi request / chờ response data
       |
       v
Đọc body và giải mã
~~~

Trong HttpClient 5, các timeout không cùng ý nghĩa:

| Cấu hình | Điều khiển |
| --- | --- |
| «connectionRequestTimeout» | Thời gian chờ thuê connection từ pool |
| «ConnectionConfig.connectTimeout» | Thời gian thiết lập kết nối TCP |
| «ConnectionConfig.socketTimeout» | Thời gian chờ dữ liệu trên socket theo ngữ nghĩa socket timeout |
| «TlsConfig.handshakeTimeout» | Thời gian bắt tay TLS |
| «RequestConfig.responseTimeout» | Khoảng thời gian chờ response data/inactivity theo transport |

Ví dụ cấu hình request:

~~~java
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.core5.util.Timeout;

RequestConfig requestConfig = RequestConfig.custom()
        .setConnectionRequestTimeout(Timeout.ofSeconds(2))
        .setResponseTimeout(Timeout.ofSeconds(8))
        .setRedirectsEnabled(true)
        .setMaxRedirects(5)
        .build();
~~~

Và cấu hình kết nối:

~~~java
import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.core5.util.TimeValue;
import org.apache.hc.core5.util.Timeout;

ConnectionConfig connectionConfig = ConnectionConfig.custom()
        .setConnectTimeout(Timeout.ofSeconds(3))
        .setSocketTimeout(Timeout.ofSeconds(10))
        .setValidateAfterInactivity(TimeValue.ofSeconds(5))
        .setTimeToLive(TimeValue.ofMinutes(10))
        .build();
~~~

Trong các phiên bản HttpClient 5 hiện đại, «RequestConfig.Builder.setConnectTimeout(...)» đã deprecated; đặt connect timeout ở «ConnectionConfig». Không nhầm «responseTimeout» với deadline tổng nghiệp vụ: một response streaming có thể tiếp tục hoạt động trong thời gian dài nếu dữ liệu vẫn đến trong khoảng inactivity cho phép. Hãy có deadline tổng ở tầng gọi khi nghiệp vụ cần giới hạn tổng thời gian, bao gồm redirect, đọc body và retry.

## 7. Cấu hình cookie và trạng thái xác thực

Cookie được lưu trong «CookieStore». Mỗi client có thể dùng một store mặc định, hoặc request context có store riêng.

~~~java
import org.apache.hc.client5.http.cookie.BasicCookieStore;
import org.apache.hc.client5.http.cookie.CookieStore;
import org.apache.hc.client5.http.cookie.StandardCookieSpec;
import org.apache.hc.client5.http.config.RequestConfig;

CookieStore cookieStore = new BasicCookieStore();

RequestConfig requestConfig = RequestConfig.custom()
        .setCookieSpec(StandardCookieSpec.STRICT)
        .build();

CloseableHttpClient client = HttpClients.custom()
        .setDefaultCookieStore(cookieStore)
        .setDefaultRequestConfig(requestConfig)
        .build();
~~~

«STRICT» áp dụng quy tắc cookie chặt chẽ hơn trong xử lý cookie HTTP. Không chia sẻ một CookieStore giữa các người dùng độc lập nếu cookie đại diện cho phiên đăng nhập của từng người. Đặc biệt, ứng dụng multi-tenant cần phân vùng store/context theo danh tính và phạm vi dịch vụ.

Nếu API stateless dùng bearer token, thường không cần cookie store. Có thể tắt quản lý cookie bằng «disableCookieManagement()» để tránh duy trì trạng thái ngoài ý muốn.

## 8. Ví dụ tổng hợp: client có redirect, auth, proxy và TLS

Ví dụ dưới đây kết hợp các cấu hình phổ biến cho **classic client**. Các host, secret và đường dẫn key/trust store là giá trị minh họa, cần thay bằng cấu hình của môi trường thực tế.

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;

import javax.net.ssl.SSLContext;

import org.apache.hc.client5.http.auth.CredentialsProvider;
import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.cookie.BasicCookieStore;
import org.apache.hc.client5.http.impl.auth.CredentialsProviderBuilder;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.client5.http.ssl.ClientTlsStrategyBuilder;
import org.apache.hc.client5.http.ssl.TlsSocketStrategy;
import org.apache.hc.core5.http.Header;
import org.apache.hc.core5.http.HttpEntity;
import org.apache.hc.core5.http.HttpHost;
import org.apache.hc.core5.http.io.entity.EntityUtils;
import org.apache.hc.core5.ssl.SSLContexts;
import org.apache.hc.core5.http.ssl.TLS;
import org.apache.hc.core5.util.TimeValue;
import org.apache.hc.core5.util.Timeout;
import org.apache.hc.client5.http.classic.methods.HttpGet;

public final class PartnerHttpClientExample {
    public static void main(String[] args) throws Exception {
        HttpHost apiHost =
                new HttpHost("https", "api.example.com", 443);
        HttpHost proxyHost =
                new HttpHost("http", "proxy.corp.example", 8080);

        // Dùng trust store mặc định trong ví dụ.
        SSLContext sslContext = SSLContexts.createDefault();
        TlsSocketStrategy tlsStrategy = ClientTlsStrategyBuilder.create()
                .setSslContext(sslContext)
                .setTlsVersions(TLS.V_1_3, TLS.V_1_2)
                .buildClassic();

        ConnectionConfig connectionConfig = ConnectionConfig.custom()
                .setConnectTimeout(Timeout.ofSeconds(3))
                .setSocketTimeout(Timeout.ofSeconds(10))
                .setValidateAfterInactivity(TimeValue.ofSeconds(5))
                .setTimeToLive(TimeValue.ofMinutes(10))
                .build();

        PoolingHttpClientConnectionManager connectionManager =
                PoolingHttpClientConnectionManagerBuilder.create()
                        .setTlsSocketStrategy(tlsStrategy)
                        .setDefaultConnectionConfig(connectionConfig)
                        .setMaxConnTotal(100)
                        .setMaxConnPerRoute(20)
                        .build();

        RequestConfig requestConfig = RequestConfig.custom()
                .setConnectionRequestTimeout(Timeout.ofSeconds(2))
                .setResponseTimeout(Timeout.ofSeconds(8))
                .setRedirectsEnabled(true)
                .setMaxRedirects(5)
                .setCircularRedirectsAllowed(false)
                .build();

        CredentialsProvider credentialsProvider =
                CredentialsProviderBuilder.create()
                        .add(apiHost, apiUser(), apiPassword().toCharArray())
                        .add(proxyHost, proxyUser(),
                                proxyPassword().toCharArray())
                        .build();

        try (CloseableHttpClient client = HttpClients.custom()
                .setConnectionManager(connectionManager)
                .setDefaultRequestConfig(requestConfig)
                .setDefaultCredentialsProvider(credentialsProvider)
                .setDefaultCookieStore(new BasicCookieStore())
                .setProxy(proxyHost)
                .disableAutomaticRetries()
                .build()) {

            HttpGet request = new HttpGet(
                    "https://api.example.com/v1/partner/profile");
            request.setHeader("Accept", "application/json");

            String body = client.execute(request, response -> {
                int status = response.getCode();
                Header contentTypeHeader =
                        response.getFirstHeader("Content-Type");
                String contentType = contentTypeHeader == null
                        ? "" : contentTypeHeader.getValue();

                HttpEntity entity = response.getEntity();
                String responseBody = entity == null
                        ? ""
                        : EntityUtils.toString(entity,
                                StandardCharsets.UTF_8);

                if (status < 200 || status >= 300) {
                    throw new IOException(
                            "Partner API trả HTTP " + status);
                }
                if (!contentType.startsWith("application/json")) {
                    throw new IOException(
                            "Content-Type không phải JSON");
                }
                return responseBody;
            });

            System.out.println("Đã nhận " + body.length() + " ký tự");
        }
    }

    // Chỉ là placeholder: production lấy secret từ secret manager.
    private static String apiUser() { return "service-user"; }
    private static String apiPassword() { return "API_SECRET"; }
    private static String proxyUser() { return "proxy-user"; }
    private static String proxyPassword() { return "PROXY_SECRET"; }
}
~~~

Một số điểm trong ví dụ:

- TLS dùng trust mặc định; nếu cần CA nội bộ hoặc mTLS, thay «SSLContext» theo phần trước.
- Credential API và proxy được đăng ký theo hai host khác nhau.
- Redirect bị giới hạn ở 5 lần và không cho vòng lặp.
- Pool giới hạn tổng kết nối và kết nối theo route.
- «disableAutomaticRetries()» để ví dụ không tự gửi lại request ngoài chính sách nghiệp vụ. Nếu bật retry, phải cấu hình strategy phù hợp với method, khả năng repeatable của entity và deadline.
- Response handler đọc/tiêu thụ entity ngay trong callback, rồi trả String; không trả stream sống ra ngoài callback.
- «CloseableHttpClient» được đóng khi phạm vi sử dụng kết thúc. Trong ứng dụng server, thường quản lý client như bean dùng chung và đóng lúc ứng dụng shutdown, không tạo/đóng client cho từng request.

Đây là ví dụ tổng hợp để học cấu hình, không phải cấu hình production dùng nguyên trạng. Cần lấy secret từ nơi quản lý bí mật, kiểm tra host allow-list, giới hạn body, cấu hình pool theo tải thực và đo timeout.

## 9. Những lỗi cấu hình thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Để redirect mặc định nhưng không giới hạn số lần | Chuỗi chuyển hướng quá dài hoặc ngoài ý muốn | Đặt max redirects, tắt redirect hoặc dùng strategy riêng |
| Dùng LaxRedirectStrategy cho mọi request | POST/DELETE có thể được gửi lại khi redirect | Chỉ bật khi API cho phép và body có thể phát lại an toàn |
| Chia sẻ credential provider cho nhiều tenant | Credential có thể được dùng sai scope | Phân vùng provider/context theo danh tính và host |
| Gắn Bearer token vào query | Token có thể lọt vào log và hệ thống trung gian | Dùng Authorization header qua HTTPS |
| Dùng credential API để xác thực proxy | Nhận 407 hoặc lộ credential sai đích | Đăng ký credential theo proxy host/port riêng |
| Bật trust-all hoặc tắt hostname verification | Mất xác thực server, dễ bị MITM | Cài CA đúng vào trust store và giữ hostname verification |
| Dùng «RequestConfig.setConnectTimeout()» ở phiên bản đã deprecated | Cấu hình không theo API hiện hành | Đặt connect timeout trong «ConnectionConfig» |
| Không đặt connectionRequestTimeout | Request có thể chờ pool lâu khi quá tải | Đặt thời gian chờ thuê connection và theo dõi pool |
| Không đóng client/manager | Giữ socket, thread và tài nguyên | Đóng client khi ứng dụng kết thúc |
| Retry tự động POST không kiểm tra idempotency | Có thể tạo giao dịch trùng | Dùng retry strategy theo hợp đồng và idempotency key |

## 10. Kiểm thử redirect, authentication, proxy và TLS

Không nên kiểm thử chỉ bằng một endpoint thành công. Hãy mô phỏng các tình huống sau bằng mock server, proxy thử nghiệm hoặc môi trường tích hợp riêng:

| Tình huống | Điều cần xác minh |
| --- | --- |
| GET trả 301/302/307/308 | Client có theo redirect đúng policy và giới hạn không |
| Redirect vượt max hoặc vòng lặp | Client dừng với lỗi phù hợp |
| POST gặp redirect | Method/body có được giữ hoặc đổi theo strategy và hợp đồng không |
| Redirect sang host khác khi có Authorization | Credential không bị gửi sang authority ngoài allow-list |
| Server trả 401 Basic challenge | Credential provider chọn đúng scope |
| Token Bearer hết hạn | 401 được phân loại, refresh theo policy và không lặp vô hạn |
| Proxy yêu cầu 407 | Dùng proxy credentials, không nhầm với API credentials |
| Proxy CONNECT HTTPS | Tunnel và TLS tới target hoạt động, certificate được xác minh |
| CA không nằm trong trust store | TLS handshake thất bại đúng cách |
| Hostname không khớp certificate | Hostname verification từ chối kết nối |
| mTLS thiếu client certificate | Server từ chối handshake theo chính sách |
| Pool hết connection | Connection request timeout được kích hoạt |
| Server ngừng gửi response data | Response/socket timeout hoạt động theo cấu hình |
| Server đóng connection idle | Pool phục hồi và request kế tiếp hoạt động |
| Cookie của hai người dùng | Cookie store/context không rò trạng thái giữa người dùng |

Khi quan sát, nên ghi nhận status, thời lượng, route/host đã chuẩn hóa, request ID, loại lỗi và số lần redirect/retry nếu có. Không log password, Authorization, Proxy-Authorization, Cookie, Set-Cookie hoặc nội dung TLS key material.

## 11. Checklist trước khi đưa cấu hình vào production

1. **Redirect:** có giới hạn số lần, strategy phù hợp, allow-list scheme/host và quy tắc credential rõ ràng?
2. **Authentication:** credential provider được scope theo host/port; proxy credential tách riêng; bearer token chỉ nằm trong header?
3. **Proxy:** route planner có đúng môi trường; proxy auth và CONNECT được kiểm thử?
4. **TLS:** trust store chứa CA được phê duyệt; hostname verification được bật; client key material được bảo vệ?
5. **Timeout:** đã đặt connection request, connect, socket, TLS handshake và response timeout theo SLA?
6. **Pool:** tổng kết nối và per-route limit phù hợp tải, connection manager được quản lý vòng đời?
7. **Cookie:** store được phân vùng đúng người dùng/tenant; cookie policy phù hợp?
8. **Retry:** có kiểm soát retry tự động, idempotency và khả năng repeatable của request body?
9. **Observability:** có request ID, status, latency, loại lỗi và số redirect mà không lộ secret?
10. **Testing:** có test cross-host redirect, 401/407, TLS trust failure, hostname mismatch và pool exhaustion?

### Câu hỏi tự kiểm tra

1. «RequestConfig.setRedirectsEnabled(true)» có giới hạn số lần redirect không? Thiết lập nào giới hạn số lần?
2. Khi nào nên chọn «LaxRedirectStrategy», và rủi ro lớn nhất khi dùng nó với POST là gì?
3. Vì sao credential cho API server và credential cho proxy phải có scope riêng?
4. «CredentialsProvider» giải quyết vấn đề gì so với việc tự gắn Basic Authorization header?
5. Khi nhận HTTP 407, nên kiểm tra luồng xác thực nào?
6. «setProxy(HttpHost)» và «setRoutePlanner(...)» có thể tác động lẫn nhau như thế nào?
7. Vì sao cấu hình trust store đúng vẫn cần hostname verification?
8. Trong mTLS, trust store và key store của client phục vụ hai vai trò nào?
9. «connectionRequestTimeout» khác «connectTimeout» ở điểm nào?
10. Vì sao không nên bật automatic retry vô điều kiện cho POST tạo đơn?

**Đáp án gợi ý:** (1) Không; dùng «setMaxRedirects()». (2) Khi API thực sự yêu cầu tự động redirect thêm POST/DELETE; có thể phát lại thao tác hoặc body. (3) Hai authority và hai challenge khác nhau; tránh gửi bí mật sai đích. (4) Tra credential theo authentication scope và hỗ trợ challenge. (5) Proxy authentication, «Proxy-Authenticate» và credential proxy. (6) Route planner có thể quyết định route và ghi đè proxy mặc định. (7) Trust chain chỉ xác nhận CA; hostname verification xác nhận certificate dành cho đúng host. (8) Trust store xác minh server; key store cung cấp client certificate/private key. (9) Một cái chờ connection từ pool, cái còn lại thiết lập TCP connection mới. (10) Timeout không chứng minh server chưa xử lý; có thể tạo giao dịch trùng.

## Tài liệu tham khảo chính thức

- [Apache HttpClient 5 — Configuration Guide](https://hc.apache.org/httpcomponents-client-5.6.x/configuration.html): các tầng cấu hình network I/O, connection, TLS và request.
- [Apache HttpClient 5 — Migration to classic APIs](https://hc.apache.org/httpcomponents-client-5.6.x/migration-guide/migration-to-classic.html): connection manager, TLS strategy, timeout, pool và vòng đời client.
- [HttpClientBuilder Javadoc 5.4.4](https://hc.apache.org/components/httpcomponents-client-5.4.x/5.4.4/httpclient5/apidocs/org/apache/hc/client5/http/impl/classic/HttpClientBuilder.html): proxy, credentials provider, cookie store, redirect và retry strategy.
- [RequestConfig.Builder Javadoc 5.4.4](https://hc.apache.org/components/httpcomponents-client-5.4.x/5.4.4/httpclient5/apidocs/org/apache/hc/client5/http/config/RequestConfig.Builder.html): redirect, authentication, proxy scheme và response timeout.
- [PoolingHttpClientConnectionManagerBuilder Javadoc 5.4.4](https://hc.apache.org/components/httpcomponents-client-5.4.x/5.4.4/httpclient5/apidocs/org/apache/hc/client5/http/impl/io/PoolingHttpClientConnectionManagerBuilder.html): pool, TLS strategy và giới hạn kết nối.
- [ClientTlsStrategyBuilder Javadoc](https://hc.apache.org/httpcomponents-client-5.6.x/current/httpclient5/apidocs/org/apache/hc/client5/http/ssl/ClientTlsStrategyBuilder.html): tạo TLS strategy cho classic và async transport.
- [DefaultRedirectStrategy Javadoc](https://hc.apache.org/httpcomponents-client-5.6.x/5.6/httpclient5/apidocs/org/apache/hc/client5/http/impl/DefaultRedirectStrategy.html) và [LaxRedirectStrategy Javadoc](https://hc.apache.org/httpcomponents-client-5.6.x/5.6/httpclient5/apidocs/org/apache/hc/client5/http/impl/LaxRedirectStrategy.html): chiến lược redirect mặc định và mở rộng.

Cấu hình redirect, xác thực, proxy và TLS phải được xem như một phần của hợp đồng bảo mật và vận hành của HTTP client. Khi mỗi chính sách có phạm vi rõ ràng, credential được giới hạn đúng host, certificate được xác minh và request có timeout hữu hạn, ứng dụng tích hợp sẽ dễ kiểm thử và an toàn hơn khi mạng hoặc dịch vụ gặp sự cố.
