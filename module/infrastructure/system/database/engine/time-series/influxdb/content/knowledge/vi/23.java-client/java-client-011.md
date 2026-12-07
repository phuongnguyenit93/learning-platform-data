# Cấu hình TLS, timeout, retry và khả năng tương thích JDK

> **Chương:** Java Client  
> **Phạm vi:** Cấu hình kết nối an toàn và độ tin cậy cho Java client InfluxDB: xác minh chứng chỉ TLS, dùng CA riêng, phân biệt server TLS với mTLS, đặt timeout kết nối/đọc/ghi/query, thiết kế retry cho write và chọn JDK phù hợp với client v1, v2 hoặc v3.
>
> **Kết quả cần đạt:** Dùng HTTPS với xác minh hostname/chứng chỉ; cấu hình truststore hoặc CA PEM đúng client; biết giới hạn hỗ trợ mTLS; đặt timeout theo loại thao tác; tránh retry gây ghi trùng hoặc mất dữ liệu; và chọn JDK đáp ứng yêu cầu thư viện lẫn TLS runtime.

## 1. Mô hình bảo mật và độ tin cậy của kết nối

Một kết nối Java đến InfluxDB thường có nhiều lớp độc lập:

1. **TCP connect:** thiết lập socket tới endpoint.
2. **TLS handshake:** thương lượng giao thức, cipher suite và xác minh chứng chỉ server.
3. **Xác thực ứng dụng:** gửi token hoặc thông tin đăng nhập ở tầng HTTP/gRPC.
4. **Request/response:** gửi Line Protocol, nhận kết quả write hoặc đọc query stream.
5. **Retry:** quyết định có gửi lại request khi gặp lỗi tạm thời hay không.

Không nên gộp các lớp này thành một giá trị timeout hoặc một tùy chọn SSL duy nhất.

| Cơ chế | Mục đích | Ví dụ cấu hình |
| --- | --- | --- |
| TLS server authentication | Client xác minh server đang kết nối là endpoint hợp lệ | HTTPS, truststore/JVM trust roots, PEM CA |
| mTLS | Server xác minh danh tính client bằng certificate | Client certificate + private key trong keystore |
| Token authentication | Server xác thực quyền truy cập database/API | Authorization token |
| Connect timeout | Giới hạn thời gian thiết lập kết nối | 5 giây |
| Read/query timeout | Giới hạn thời gian chờ dữ liệu hoặc kết quả query | 30–60 giây |
| Write timeout | Giới hạn thời gian gửi batch/request | 15–30 giây |
| Retry policy | Thử lại lỗi tạm thời trong ngân sách xác định | Exponential backoff, jitter, Retry-After |

TLS không thay thế token. mTLS không thay thế quyền database. Timeout không hủy một write đã được server commit; client có thể chỉ mất response. Vì vậy retry phải tính đến khả năng request đầu đã thành công.

### 1.1. TLS server authentication và mTLS khác nhau

Với TLS thông thường:
- Server gửi certificate.
- Client kiểm tra certificate chain bằng trust store.
- Client xác minh tên host khớp Subject Alternative Name (SAN).
- Sau khi handshake thành công, hai bên dùng kênh mã hóa.

Với mTLS:
- Client cũng gửi certificate của chính nó.
- Server kiểm tra certificate client bằng trust store phía server.
- Private key tương ứng phải được giữ ở client và dùng trong handshake.

Một file CA PEM dùng để tin cậy certificate server không phải là client certificate. Chỉ thêm CA vào truststore không tự bật mTLS.

### 1.2. Các lỗi TLS phổ biến

| Lỗi | Nguyên nhân thường gặp | Hướng kiểm tra |
| --- | --- | --- |
| PKIX path building failed | JVM không tin cậy CA ký certificate server | Kiểm tra chain và truststore |
| Certificate expired/not yet valid | Certificate hết hạn hoặc clock máy sai | Kiểm tra thời hạn certificate và NTP |
| No subject alternative DNS name | Host trong URL không khớp SAN | Dùng hostname đúng với certificate |
| Handshake failure | TLS version/cipher không tương thích hoặc server yêu cầu mTLS | Kiểm tra TLS policy và client certificate |
| Unknown CA | Thiếu root/intermediate CA trong trust chain | Cài đúng CA chain |
| Connection reset trong handshake | Proxy, firewall hoặc server đóng socket | Kiểm tra network và proxy log |

Không khắc phục PKIX bằng cách tắt kiểm tra certificate trong production. Hãy sửa trust chain, hostname hoặc certificate server.

---

## 2. Cấu hình TLS cho InfluxDB 3 Java client

### 2.1. Dùng HTTPS với CA công khai

Nếu server dùng certificate do CA công khai được JDK tin cậy ký, chỉ cần dùng URL HTTPS:

~~~java
ClientConfig config = new ClientConfig.Builder()
    .host("https://influx.example.com")
    .token(System.getenv("INFLUX_TOKEN").toCharArray())
    .database("telemetry")
    .build();

try (InfluxDBClient client = InfluxDBClient.getInstance(config)) {
    // Thực hiện write/query tại đây.
}
~~~

JVM dùng trust roots mặc định của runtime. Hostname trong URL phải khớp SAN của certificate.

### 2.2. Dùng CA riêng ở dạng PEM

InfluxDB 3 Java client có tùy chọn **sslRootsFilePath** để chỉ đường dẫn file certificate roots ở định dạng PEM. Ví dụ:

~~~java
ClientConfig config = new ClientConfig.Builder()
    .host("https://influx.internal.example")
    .token(System.getenv("INFLUX_TOKEN").toCharArray())
    .database("telemetry")
    .sslRootsFilePath("/etc/pki/influxdb/internal-ca-chain.pem")
    .disableServerCertificateValidation(false)
    .build();

try (InfluxDBClient client = InfluxDBClient.getInstance(config)) {
    // Thực hiện write/query.
}
~~~

Các điểm cần nhớ:
- File PEM chứa CA cần tin cậy để xác minh server certificate.
- Đường dẫn phải tồn tại và tiến trình Java phải đọc được.
- Certificate server phải gửi đủ intermediate chain theo cấu hình triển khai.
- **disableServerCertificateValidation** mặc định là false; giữ nguyên xác minh certificate.
- Không nhầm file CA với private key hoặc client certificate dùng cho mTLS.

### 2.3. Không đặt query timeout vô hạn ngoài chủ ý

Trong ClientConfig của client v3:
- **writeTimeout** đặt timeout mặc định cho REST Write API.
- **queryTimeout** đặt gRPC deadline mặc định cho Query API.
- Nếu queryTimeout là null, query có thể chờ hoặc chạy vô hạn.
- Thuộc tính **timeout()** cũ đã deprecated từ v1.4.0; dùng writeTimeout() và queryTimeout() rõ nghĩa hơn.

Ví dụ:

~~~java
ClientConfig config = new ClientConfig.Builder()
    .host("https://influx.example.com")
    .token(System.getenv("INFLUX_TOKEN").toCharArray())
    .database("telemetry")
    .sslRootsFilePath("/etc/pki/influxdb/internal-ca-chain.pem")
    .writeTimeout(Duration.ofSeconds(20))
    .queryTimeout(Duration.ofSeconds(45))
    .build();
~~~

Ví dụ chọn 20 giây cho write và 45 giây cho query chỉ là baseline minh họa. Hãy đo thời gian batch, kích thước response và latency thực tế trước khi chọn production values.

### 2.4. Giới hạn về mTLS trong client v3

ClientConfig công khai các thuộc tính CA roots, xác minh certificate server, timeout, proxy và interceptor. API cấu hình này không đưa ra setter chuyên biệt cho client certificate/private key.

Do đó:
- Không coi **sslRootsFilePath** là cấu hình mTLS.
- Nếu hệ thống bắt buộc mTLS, xác minh khả năng cấu hình transport của đúng phiên bản client đang dùng và thử handshake end-to-end trước khi triển khai.
- Nếu transport không hỗ trợ client certificate theo cách được công bố, cân nhắc một gateway/proxy nội bộ có mTLS ở phía client và TLS xác thực đầy đủ tới InfluxDB.
- Không thay mTLS bằng cách tắt server certificate validation.

### 2.5. Không có retry policy chung trong ClientConfig

ClientConfig v3 có timeout riêng cho write/query nhưng không công bố một nhóm builder setting tương đương WriteOptions retry của client v2. Không sao chép API retry của v2 vào client v3.

Nếu ứng dụng cần retry:
- Đặt retry ở lớp gọi client.
- Giới hạn số lần và tổng thời gian retry.
- Tôn trọng Retry-After khi API trả về.
- Chỉ retry lỗi có khả năng tạm thời.
- Thiết kế write idempotent hoặc có cơ chế đối soát khi không biết server đã commit hay chưa.

---

## 3. Cấu hình TLS và timeout cho InfluxDB 2 Java client

### 3.1. Dùng HTTPS với CA mặc định

Với server có certificate công khai hợp lệ, cấu hình endpoint HTTPS:

~~~java
InfluxDBClientOptions options = InfluxDBClientOptions.builder()
    .url("https://influx.example.com")
    .authenticateToken(System.getenv("INFLUX_TOKEN").toCharArray())
    .org("operations")
    .bucket("telemetry")
    .build();

try (InfluxDBClient client = InfluxDBClientFactory.create(options)) {
    // Query hoặc write.
}
~~~

Client sử dụng HTTP transport dựa trên OkHttp. Nếu cần custom trust manager, client options cho phép truyền **OkHttpClient.Builder**.

### 3.2. Đặt connect/read/write timeout

InfluxDB 2 Java client hỗ trợ các tham số connection string:
- **connectTimeout:** thời gian thiết lập kết nối.
- **readTimeout:** thời gian chờ dữ liệu đọc.
- **writeTimeout:** thời gian gửi request.
- Các giá trị trong connection string tính bằng millisecond; cấu hình có thể dùng đơn vị ms, s hoặc m trong file properties theo README.

Ví dụ connection string với các giá trị minh họa:

~~~java
InfluxDBClientOptions options = InfluxDBClientOptions.builder()
    .connectionString(
        "https://influx.example.com" +
        "?connectTimeout=5000" +
        "&readTimeout=30000" +
        "&writeTimeout=15000"
    )
    .authenticateToken(System.getenv("INFLUX_TOKEN").toCharArray())
    .org("operations")
    .bucket("telemetry")
    .build();
~~~

README của client v2 mô tả mặc định connect/read/write timeout là 10.000 ms. Không phụ thuộc vào mặc định cho mọi workload; query lớn, streaming và batch write có đặc điểm thời gian khác nhau.

### 3.3. Tùy chỉnh OkHttp để dùng CA riêng

Khi cần truststore PKCS12/JKS hoặc custom TLS context, tạo OkHttp builder rồi truyền vào client options. Đoạn sau minh họa truststore chứa CA ký certificate server:

~~~java
KeyStore trustStore = KeyStore.getInstance("PKCS12");
try (InputStream in = Files.newInputStream(
        Path.of("/etc/pki/influxdb/truststore.p12"))) {
    trustStore.load(in, System.getenv("TRUSTSTORE_PASSWORD").toCharArray());
}

TrustManagerFactory tmf = TrustManagerFactory.getInstance(
    TrustManagerFactory.getDefaultAlgorithm());
tmf.init(trustStore);

X509TrustManager trustManager =
    (X509TrustManager) tmf.getTrustManagers()[0];

SSLContext sslContext = SSLContext.getInstance("TLS");
sslContext.init(null, new TrustManager[] { trustManager }, new SecureRandom());

OkHttpClient.Builder http = new OkHttpClient.Builder()
    .sslSocketFactory(sslContext.getSocketFactory(), trustManager)
    .connectTimeout(5, TimeUnit.SECONDS)
    .readTimeout(30, TimeUnit.SECONDS)
    .writeTimeout(15, TimeUnit.SECONDS);

InfluxDBClientOptions options = InfluxDBClientOptions.builder()
    .url("https://influx.internal.example")
    .authenticateToken(System.getenv("INFLUX_TOKEN").toCharArray())
    .org("operations")
    .bucket("telemetry")
    .okHttpClient(http)
    .build();
~~~

Đoạn code trên chỉ cấu hình trust của server. Giữ hostname verification mặc định của OkHttp; không thêm HostnameVerifier chấp nhận mọi hostname.

### 3.4. mTLS với custom OkHttp transport

Để dùng mTLS, ngoài truststore cho server còn cần keystore chứa client certificate và private key. Nạp KeyManagerFactory rồi đưa key managers và trust managers vào cùng SSLContext:

~~~java
KeyStore clientKeyStore = KeyStore.getInstance("PKCS12");
try (InputStream in = Files.newInputStream(
        Path.of("/run/secrets/influx-client-identity.p12"))) {
    clientKeyStore.load(in, System.getenv("CLIENT_KEYSTORE_PASSWORD").toCharArray());
}

KeyManagerFactory kmf = KeyManagerFactory.getInstance(
    KeyManagerFactory.getDefaultAlgorithm());
kmf.init(clientKeyStore,
    System.getenv("CLIENT_KEYSTORE_PASSWORD").toCharArray());

SSLContext mtlsContext = SSLContext.getInstance("TLS");
mtlsContext.init(
    kmf.getKeyManagers(),
    tmf.getTrustManagers(),
    new SecureRandom()
);

OkHttpClient.Builder mtlsHttp = new OkHttpClient.Builder()
    .sslSocketFactory(
        mtlsContext.getSocketFactory(),
        trustManager
    )
    .connectTimeout(5, TimeUnit.SECONDS)
    .readTimeout(30, TimeUnit.SECONDS)
    .writeTimeout(15, TimeUnit.SECONDS);

InfluxDBClientOptions mtlsOptions = InfluxDBClientOptions.builder()
    .url("https://influx.mtls.internal")
    .authenticateToken(System.getenv("INFLUX_TOKEN").toCharArray())
    .org("operations")
    .bucket("telemetry")
    .okHttpClient(mtlsHttp)
    .build();
~~~

Ví dụ này cho thấy cách ghép TLS key managers và trust managers ở tầng Java/OkHttp. Certificate client phải được server hoặc proxy tin cậy và được cấp quyền phù hợp. Token vẫn có thể cần thiết cho authorization ở tầng InfluxDB.

### 3.5. Phiên bản client và hỗ trợ mTLS

Client v2 8.0.0 cho phép cung cấp custom OkHttpClient.Builder. Changelog nhánh 8.1.0 hiện ghi tính năng TLS/mTLS configuration là mục unreleased; không giả định API native của 8.1.0 đã có trong artifact 8.0.0.

Nếu dùng 8.0.0, custom OkHttp transport là điểm cấu hình có thể kiểm soát TLS. Khi nâng lên bản có hỗ trợ TLS/mTLS native, đọc release notes và bỏ cấu hình trùng lặp theo hướng dẫn của phiên bản đó.

---

## 4. Cấu hình TLS và timeout cho InfluxDB 1 Java client

### 4.1. Dùng custom OkHttpClient.Builder

Client v1 cho phép truyền OkHttp builder trực tiếp khi tạo kết nối:

~~~java
OkHttpClient.Builder http = new OkHttpClient.Builder()
    .connectTimeout(5, TimeUnit.SECONDS)
    .readTimeout(30, TimeUnit.SECONDS)
    .writeTimeout(15, TimeUnit.SECONDS)
    .retryOnConnectionFailure(true);

InfluxDB influx = InfluxDBFactory.connect(
    "https://influx-v1.example.com",
    http
);
~~~

Cấu hình này tách thời gian kết nối, đọc và ghi. Nếu không truyền builder, client dùng transport mặc định của nó; ứng dụng production nên cấu hình rõ nếu latency hoặc payload có yêu cầu cụ thể.

### 4.2. Thêm truststore cho CA nội bộ

Client v1 cũng dùng OkHttp. Có thể dùng cùng cách tạo SSLContext từ truststore ở phần client v2, rồi cấu hình:

~~~java
OkHttpClient.Builder http = new OkHttpClient.Builder()
    .sslSocketFactory(sslContext.getSocketFactory(), trustManager)
    .connectTimeout(5, TimeUnit.SECONDS)
    .readTimeout(30, TimeUnit.SECONDS)
    .writeTimeout(15, TimeUnit.SECONDS)
    .retryOnConnectionFailure(true);

InfluxDB influx = InfluxDBFactory.connect(
    "https://influx-v1.internal.example",
    http
);
~~~

Chỉ dùng certificate chain được tổ chức cấp. Giữ hostname verification mặc định. Không sao chép ví dụ SSL có no-op hostname verifier hoặc trust-all manager từ một bài thử nghiệm sang production.

### 4.3. Retry của transport và retry của batch là hai lớp khác nhau

OkHttp option **retryOnConnectionFailure** xử lý một số lỗi kết nối ở tầng HTTP transport. Nó không phải chính sách retry nghiệp vụ cho mọi HTTP status hoặc mọi batch write.

Client v1 có chế độ batch với retry khi write lỗi. Khi bật batching, dữ liệu được gom vào buffer; nếu batch thất bại do network/server overload, client có thể chờ batch interval rồi gửi lại. Buffer có giới hạn; khi đầy, dữ liệu cũ nhất có thể bị loại bỏ theo cấu hình.

Không coi bật retryOnConnectionFailure là bảo đảm mọi điểm đã được ghi. Hãy dùng batch error callback/log và flush/close đúng lifecycle để kiểm tra kết quả.

---

## 5. Timeout: chọn theo loại thao tác

### 5.1. Phân biệt các loại timeout

| Timeout | Bắt đầu đo khi nào | Khi quá hạn |
| --- | --- | --- |
| Connect | Khi mở socket tới server | Không thiết lập được kết nối trong thời gian cho phép |
| TLS handshake | Trong giai đoạn bắt tay TLS | Kết nối bảo mật không hoàn tất; thường chịu ảnh hưởng bởi connect/network timeout của transport |
| Read | Khi chờ byte tiếp theo từ server | Response bị treo hoặc server không gửi thêm dữ liệu trong thời gian giới hạn |
| Write | Khi gửi request body | Client không gửi xong payload trong thời gian cho phép |
| Query deadline | Khi bắt đầu query RPC | Query bị hủy khi đạt deadline |
| Retry budget | Từ lần thất bại đầu tiên đến khi hết thời gian retry | Client ngừng thử lại batch |

Read timeout không nhất thiết là tổng thời gian của một query streaming. Nếu server tiếp tục gửi dữ liệu đều đặn, một response dài có thể chạy lâu hơn read timeout. Query deadline hoặc call timeout mới phù hợp để đặt trần tổng thời gian cho thao tác.

### 5.2. Chọn timeout theo workload

Các giá trị sau chỉ là điểm bắt đầu để benchmark, không phải default chung cho mọi server:

| Workload | Connect | Read/query | Write |
| --- | ---: | ---: | ---: |
| Health check | 2–5 giây | 2–5 giây | Không áp dụng |
| Dashboard ngắn | 5 giây | 10–30 giây | Không áp dụng |
| Query phân tích vừa | 5–10 giây | 30–60 giây | Không áp dụng |
| Batch telemetry | 5 giây | Theo response cần thiết | 15–30 giây |
| Backfill lớn | 10 giây | Theo kích thước partition | Theo batch size |

Không đặt timeout quá thấp đến mức batch bình thường bị timeout rồi retry liên tục. Cũng không đặt timeout vô hạn cho request đồng bộ trong web request thread.

### 5.3. Tính ngân sách tổng thời gian

Nếu một write có:
- Timeout mỗi lần gửi là 15 giây.
- 5 lần retry.
- Backoff tăng dần giữa các lần.

Tổng thời gian có thể lớn hơn 15 giây nhiều lần. Vì vậy:
- Retry budget phải nhỏ hơn hoặc phù hợp với deadline của caller.
- Background writer có thể có ngân sách dài hơn request web đồng bộ.
- Khi ứng dụng shutdown, cần thời gian flush/close đủ để gửi batch đang chờ.
- Không để retry vô hạn giữ buffer và memory vô hạn.

---

## 6. Retry: phân biệt lỗi tạm thời và lỗi vĩnh viễn

### 6.1. Lỗi nên cân nhắc retry

| Lỗi | Hành động gợi ý |
| --- | --- |
| HTTP 429 / server backpressure | Tôn trọng Retry-After; retry có backoff |
| HTTP 5xx | Retry giới hạn nếu request có thể lặp an toàn |
| Connection reset/temporary network error | Retry có giới hạn và jitter |
| DNS/network transient | Retry có giới hạn; đồng thời kiểm tra hạ tầng |
| HTTP 400 do Line Protocol/schema | Không retry nguyên payload; sửa dữ liệu |
| HTTP 401/403 | Không retry; sửa token/quyền |
| TLS certificate invalid | Không retry liên tục; sửa trust chain/hostname/certificate |
| Query syntax error | Không retry; sửa câu query |

Retry một lỗi cấu hình hoặc dữ liệu sai chỉ làm tăng tải và che khuất nguyên nhân.

### 6.2. Exponential backoff và jitter

Exponential backoff tăng thời gian chờ theo số lần thất bại. Jitter thêm độ ngẫu nhiên để nhiều client không cùng gửi lại tại một thời điểm.

Một chiến lược minh họa:
- Lần đầu chờ khoảng 1–2 giây.
- Lần tiếp theo chờ khoảng 2–4 giây.
- Lần tiếp theo khoảng 4–8 giây.
- Giới hạn trần, ví dụ 30 giây.
- Dừng sau số lần hoặc tổng thời gian đã định.

Nếu server trả Retry-After, ưu tiên thời điểm server yêu cầu thay vì tự retry sớm hơn.

### 6.3. Retry không bảo đảm exactly-once

Trường hợp thường gặp:
1. Client gửi batch.
2. Server ghi batch thành công.
3. Response bị mất do network reset.
4. Client nhìn thấy timeout và gửi lại.

Client không biết chắc request đầu đã được commit hay chưa. Retry vì vậy có thể lặp lại write.

Để giảm rủi ro:
- Dùng timestamp ổn định cho cùng một event/measurement.
- Giữ tag set và field identity ổn định.
- Dùng event ID hoặc sequence tag khi nghiệp vụ cần dedup.
- Không retry side effect ngoài InfluxDB mà không có idempotency key.
- Theo dõi số batch bị retry và số write lỗi cuối cùng.

Với InfluxDB, point có cùng measurement/table, tag set và timestamp có semantics hợp nhất field; điều đó có thể giúp retry một số metric write an toàn hơn, nhưng không biến mọi pipeline thành exactly-once. Nếu retry mang payload khác, field có thể bị ghi đè/hợp nhất theo semantics của engine và thứ tự xử lý.

---

## 7. Retry trong từng Java client

### 7.1. InfluxDB 2: WriteOptions cho batched Write API

Client v2 có WriteOptions để điều khiển batch và retry. Các tùy chọn gồm:
- batchSize.
- flushInterval.
- retryInterval.
- jitterInterval.
- maxRetries.
- maxRetryDelay.
- maxRetryTime.
- exponentialBase.
- bufferLimit.
- backpressure strategy.

Ví dụ cấu hình cho WriteApi:

~~~java
WriteOptions writeOptions = WriteOptions.builder()
    .batchSize(1000)
    .flushInterval(1000)
    .retryInterval(5000)
    .maxRetries(5)
    .maxRetryDelay(125000)
    .maxRetryTime(180000)
    .exponentialBase(2)
    .bufferLimit(10000)
    .build();

WriteApi writeApi = client.makeWriteApi(writeOptions);
~~~

Các giá trị thời gian trong WriteOptions là millisecond. Bộ giá trị trong ví dụ thể hiện retry tối đa 5 lần, delay tối đa 125 giây và tổng retry budget 180 giây; hãy điều chỉnh theo SLA và năng lực ingest.

Một số default được API công bố:
- batchSize 1000.
- flushInterval 1000 ms.
- retryInterval 5000 ms.
- jitterInterval 0.
- bufferLimit 10.000.
- Backpressure strategy mặc định DROP_OLDEST.

Đặc biệt chú ý DROP_OLDEST: nếu buffer đầy, dữ liệu cũ có thể bị loại bỏ để nhận dữ liệu mới. Nếu không chấp nhận mất metric, phải giám sát buffer/backpressure, chọn chiến lược phù hợp và có durable queue ở tầng ingest.

Khi hoàn tất ứng dụng, flush/close WriteApi và đóng client theo lifecycle. Nếu dùng WriteApi blocking, kiểm tra cách xử lý lỗi đồng bộ; không giả định mọi kiểu Write API đều dùng cùng retry behavior.

### 7.2. InfluxDB 2: Retry-After và giới hạn retry

WriteOptions dùng Retry-After do server trả về nếu có. Retry interval cấu hình là thời gian chờ thay thế khi server không cung cấp header này.

Không tăng maxRetries vô hạn. Tăng retry có thể làm:
- Batch tồn đọng lâu hơn.
- Buffer chiếm thêm bộ nhớ.
- Tăng độ trễ telemetry.
- Tạo burst sau khi server hồi phục.

Giới hạn retry theo tổng thời gian và buffer capacity; phát metric cho số lần retry, số batch bị bỏ và thời gian flush.

### 7.3. InfluxDB 1: batch retry

Client v1 có BatchOptions và cơ chế batch write. Hướng dẫn client mô tả hai kiểu xử lý:
- One-shot: báo lỗi cho ứng dụng khi batch thất bại.
- Retry-on-error: chờ batch interval rồi gửi lại batch khi lỗi có thể tạm thời.

Ví dụ bật batching:

~~~java
InfluxDB influx = InfluxDBFactory.connect(
    "https://influx-v1.example.com",
    http
);

influx.enableBatch(
    BatchOptions.DEFAULTS
        .actions(1000)
        .jitterDuration(500)
);
~~~

Batch buffer có giới hạn. Với queue tích lũy các write đang chờ, mặc định dropActionsOnQueueExhaustion là false nên lệnh write có thể bị block để chờ chỗ trống; nếu bật tùy chọn này, write mới có thể bị drop và droppedActionHandler được gọi. Riêng retry buffer chứa các point của batch thất bại cũng có giới hạn; nếu buffer retry đầy, các point cũ nhất có thể bị loại bỏ. Theo dõi lỗi/backpressure và gọi close/flush đúng lifecycle để tránh mất dữ liệu đang nằm trong buffer.

### 7.4. InfluxDB 3: retry ở lớp ứng dụng

Client v3 ClientConfig hiện cung cấp writeTimeout/queryTimeout và TLS roots nhưng không công bố một nhóm setting retry tổng quát giống WriteOptions của v2.

Với client v3:
- Bọc write operation bằng retry policy ở tầng ứng dụng nếu nghiệp vụ yêu cầu.
- Retry HTTP 429 khi đã chờ Retry-After.
- Retry một số lỗi 5xx hoặc lỗi kết nối tạm thời với backoff và jitter.
- Không retry lỗi 400, 401, 403 hoặc certificate validation.
- Giữ timestamp/point identity ổn định và xử lý khả năng server đã commit nhưng response bị mất.
- Kiểm tra writeAcceptPartial; nếu batch chấp nhận partial write, response lỗi có thể không có nghĩa toàn bộ batch chưa được ghi.

Không sao chép API WriteOptions của client v2 sang client v3. Hãy đối chiếu public API và release notes đúng version trước khi thêm retry.

---

## 8. Khả năng tương thích JDK và TLS

### 8.1. Ma trận JDK theo client

| Client | Baseline được công bố | Ghi chú |
| --- | --- | --- |
| InfluxDB 3 Java | Java 17; README công bố tương thích đến Java 25 | Apache Arrow yêu cầu mở JDK internals; JDK 25 cần thêm cờ theo README |
| InfluxDB 2 Java 7.x/8.x | Java 17+ | Dòng 7.0.0 bỏ hỗ trợ JDK 8 và 11 |
| InfluxDB 1 Java 2.25 | Java 8+ | JDK cũ cần bản cập nhật bảo mật và TLS provider phù hợp |

Không suy ra rằng client v3 chạy trên Java 26 chỉ vì Java 25 được công bố tương thích. Khi nâng JDK, kiểm tra release notes của client, Apache Arrow, gRPC, OkHttp và các thư viện TLS.

### 8.2. JDK ảnh hưởng đến TLS như thế nào?

JDK cung cấp:
- TLS provider và thuật toán mật mã.
- Trust store mặc định.
- Certificate parsing và hostname verification.
- Chính sách cipher/protocol.
- Security properties.

Một client Java mới vẫn có thể thất bại nếu runtime dùng JDK quá cũ với CA root hết hạn, cipher suite yếu hoặc TLS protocol không tương thích với server.

Đối với Java 8:
- Dùng bản cập nhật JDK 8 còn được nhà cung cấp hỗ trợ.
- Kiểm tra TLS 1.2 và CA roots đã được cập nhật.
- Không hạ security properties chỉ để kết nối với server cũ.
- Lập kế hoạch nâng JDK nếu ứng dụng phải dùng TLS policy hiện đại.

### 8.3. JDK 25 và Apache Arrow trong client v3

README client v3 hiện yêu cầu JVM argument:

~~~bash
java \
  --add-opens=java.base/java.nio=ALL-UNNAMED \
  -jar application.jar
~~~

Với JDK 25, README còn yêu cầu:

~~~bash
java \
  --add-opens=java.base/java.nio=ALL-UNNAMED \
  --sun-misc-unsafe-memory-access=allow \
  -jar application.jar
~~~

Đặt các cờ này ở cấu hình launcher/container/service của ứng dụng. Không dùng cờ này để vô hiệu hóa xác minh TLS; đây là yêu cầu truy cập JDK internals cho Arrow.

---

## 9. Quy trình kiểm tra kết nối và retry trong môi trường test

### Bước 1 — Xác nhận endpoint và certificate

- Dùng URL HTTPS đúng hostname trong certificate SAN.
- Kiểm tra certificate còn hạn và chain đầy đủ.
- Xác định CA công khai hay CA nội bộ.
- Nếu dùng mTLS, kiểm tra client certificate, private key và trust policy của server.

### Bước 2 — Kiểm tra truststore

- Với v3, cấu hình PEM bằng sslRootsFilePath nếu cần CA riêng.
- Với v2/v1, dùng JVM truststore hoặc custom OkHttp SSLContext.
- Không bật disableServerCertificateValidation.
- Không dùng no-op HostnameVerifier.

### Bước 3 — Đặt timeout riêng

Chọn connect/read/write/query timeout theo workload. Đặt query deadline cho client v3 vì mặc định queryTimeout null có thể cho query chạy vô hạn.

### Bước 4 — Mô phỏng lỗi

Trong môi trường test:
- Tạm thời chặn endpoint để kiểm tra connect timeout.
- Tạo query đủ lâu để kiểm tra query deadline.
- Giảm write timeout để quan sát write failure.
- Gửi batch lớn hoặc mô phỏng HTTP 429 để kiểm tra retry.
- Ghi nhận batch có thể đã được server nhận trước khi client timeout.

Không chạy thử bằng cách làm hỏng TLS hoặc tắt xác minh certificate trên production.

### Bước 5 — Xác minh dữ liệu sau retry

- Query lại các point trong khoảng thời gian test.
- So sánh số point và timestamp.
- Kiểm tra duplicate event ID nếu có.
- Kiểm tra batch buffer còn dữ liệu chờ hay đã bị drop.
- Đối chiếu log server và client để xác định write nào thành công.

---

## 10. Thực hành: Kết nối InfluxDB 3 với CA riêng và timeout rõ ràng

Giả sử dịch vụ Java 17 kết nối InfluxDB 3 Core nội bộ:
- Endpoint: https://influx.internal.example.
- Server dùng certificate do CA nội bộ ký.
- File CA được mount tại /etc/pki/influxdb/internal-ca-chain.pem.
- Write timeout 20 giây.
- Query deadline 45 giây.

Tạo cấu hình:

~~~java
ClientConfig config = new ClientConfig.Builder()
    .host("https://influx.internal.example")
    .token(System.getenv("INFLUX_TOKEN").toCharArray())
    .database("telemetry")
    .sslRootsFilePath("/etc/pki/influxdb/internal-ca-chain.pem")
    .disableServerCertificateValidation(false)
    .writeTimeout(Duration.ofSeconds(20))
    .queryTimeout(Duration.ofSeconds(45))
    .build();

try (InfluxDBClient client = InfluxDBClient.getInstance(config)) {
    // Write/query test point tại đây.
}
~~~

### Tiêu chí hoàn thành

- [ ] Phân biệt TLS server authentication với mTLS.
- [ ] Biết dùng HTTPS và xác minh hostname.
- [ ] Biết cấu hình CA PEM cho client v3.
- [ ] Biết dùng custom OkHttp transport cho client v2/v1.
- [ ] Biết truststore và keystore khác nhau.
- [ ] Đặt connect/read/write/query timeout riêng.
- [ ] Biết queryTimeout null của client v3 có thể không giới hạn thời gian.
- [ ] Phân biệt retry transport và retry batch.
- [ ] Biết WriteOptions của client v2.
- [ ] Biết batch retry của client v1.
- [ ] Thiết kế retry bounded với backoff/jitter và tôn trọng Retry-After.
- [ ] Không giả định retry là exactly-once.
- [ ] Chọn JDK đúng baseline của client.
- [ ] Kiểm tra Arrow JVM flags khi dùng client v3.

---

## 11. Checklist production

### TLS và certificate

- [ ] Endpoint dùng HTTPS.
- [ ] Hostname khớp SAN.
- [ ] Certificate server còn hạn và chain đầy đủ.
- [ ] CA nội bộ được thêm đúng truststore/PEM.
- [ ] mTLS có client certificate/private key riêng nếu server yêu cầu.
- [ ] Không tắt certificate validation hoặc hostname verification.
- [ ] Token được lưu trong secret manager/environment, không hard-code.

### Timeout

- [ ] Connect timeout phù hợp network path.
- [ ] Read timeout đủ cho response/stream.
- [ ] Write timeout phù hợp batch size.
- [ ] Query deadline được đặt cho query có thể chạy lâu.
- [ ] Tổng retry budget không vượt deadline của caller.
- [ ] Shutdown có thời gian flush/close batch.

### Retry và độ tin cậy

- [ ] Retry chỉ áp dụng lỗi tạm thời.
- [ ] Tôn trọng Retry-After.
- [ ] Có max retries và max retry time.
- [ ] Có exponential backoff và jitter.
- [ ] Theo dõi buffer overflow/backpressure.
- [ ] Có cách phát hiện write lỗi cuối cùng.
- [ ] Retry được thiết kế theo idempotency và khả năng server đã commit.
- [ ] Không retry TLS/configuration/auth/schema errors vô hạn.

### JDK và runtime

- [ ] JDK build/runtime đáp ứng baseline client.
- [ ] JDK có security updates và trust roots mới.
- [ ] Client v3 có Arrow JVM flags đúng phiên bản.
- [ ] Kiểm thử TLS với runtime giống production.
- [ ] Kiểm tra compatibility trước khi nâng JDK hoặc client.

**Ghi nhớ:** TLS xác minh kênh và danh tính server; mTLS bổ sung certificate của client; token cấp quyền ở tầng InfluxDB. Timeout cần tách connect, read, write và query deadline. Retry cần giới hạn, có backoff/jitter và tính đến việc server có thể đã ghi dữ liệu trước khi response bị mất. Cuối cùng, JDK là một phần của cấu hình TLS và compatibility, không chỉ là compiler version.

## Tài liệu tham khảo chính thức

1. [InfluxDB 3 Java Client — ClientConfig.java](https://github.com/InfluxCommunity/influxdb3-java/blob/main/src/main/java/com/influxdb/v3/client/config/ClientConfig.java) — sslRootsFilePath, disableServerCertificateValidation, writeTimeout và queryTimeout.
2. [InfluxDB 3 Java Client — README](https://github.com/InfluxCommunity/influxdb3-java) — JDK 17–25 và yêu cầu JVM cho Apache Arrow.
3. [InfluxDB 2 Java Client — InfluxDBClientOptions.Builder](https://influxdata.github.io/influxdb-client-java/apidocs/com/influxdb/client/InfluxDBClientOptions.Builder.html) — OkHttp custom transport, connection string và timeout options.
4. [InfluxDB 2 Java Client — WriteOptions](https://influxdata.github.io/influxdb-client-java/apidocs/com/influxdb/client/WriteOptions.html) — batch, retry, backpressure và các giới hạn retry.
5. [InfluxDB 2 Java Client — WriteOptions.Builder](https://influxdata.github.io/influxdb-client-java/apidocs/com/influxdb/client/WriteOptions.Builder.html) — retryInterval, maxRetries, maxRetryDelay, maxRetryTime và exponentialBase.
6. [InfluxDB 2 Java Client — Changelog](https://github.com/influxdata/influxdb-client-java/blob/master/CHANGELOG.md) — Java 17 baseline từ 7.0.0 và trạng thái TLS/mTLS ở nhánh 8.1.0.
7. [InfluxDB 2 Java Client — Reactive README](https://github.com/influxdata/influxdb-client-java/blob/master/client-reactive/README.md) — timeout mặc định, WriteOptions retry và backpressure.
8. [InfluxDB 1 Java Client — InfluxDBFactory 2.25 API](https://javadoc.io/static/org.influxdb/influxdb-java/2.25/org/influxdb/InfluxDBFactory.html) — tạo kết nối với custom OkHttpClient.Builder.
9. [InfluxDB 1 Java Client — Manual](https://github.com/influxdata/influxdb-java/blob/master/MANUAL.md) — batch write và retry-on-error.
10. [InfluxDB 1 Java Client — README](https://github.com/influxdata/influxdb-java) — phạm vi client v1 và yêu cầu Java.
