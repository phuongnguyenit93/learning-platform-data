# mTLS, keystore và lựa chọn chứng thư client

## 1. Vì sao một HTTPS client vẫn bị từ chối ở TLS handshake?

Một dịch vụ Java gọi `https://partner.example.invalid/api/orders` qua HTTPS, nhưng đối tác trả lỗi TLS trước khi có HTTP status. Thêm `Authorization: Bearer ...`, tăng timeout hoặc retry không giải quyết được vì endpoint đối tác yêu cầu **mutual TLS (mTLS)**: client phải trình một **chứng thư X.509**, chứng minh quyền sở hữu **private key** tương ứng, đồng thời vẫn phải kiểm tra server certificate.

Một lỗi khó hơn: cùng JVM chứa hai client identities `partner-a` và `partner-b`; A hoạt động, B trả `bad_certificate`. Có thể keystore không thiếu chứng thư, mà `KeyManager` đã **chọn sai alias**, gửi sai certificate chain hoặc key algorithm không được B chấp nhận.

Bài thuộc chương **TLS và proxy** trong module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, có mục tiêu thiết kế HTTP client đáng tin cậy từ URI, header, phương thức và response đến xác thực, timeout, retry, quản lý kết nối, quan sát và kiểm thử các tình huống mạng bất thường. Trọng tâm: **mTLS, keystore/truststore, lựa chọn client certificate**, kết hợp với proxy, SNI, rotation và HTTP client lifecycle.

Sau bài học, bạn sẽ:

1. Phân biệt xác thực server trong HTTPS thông thường với mTLS hai chiều.
2. Hiểu `PrivateKeyEntry`, `trustedCertEntry`, PKCS#12, certificate chain, alias, EKU và trust anchors.
3. Tạo `SSLContext` với `KeyManagerFactory` và `TrustManagerFactory`, không tắt TLS verification.
4. Chọn chứng thư client bằng cấu hình alias cố định hoặc `X509ExtendedKeyManager` khi có nhiều identities.
5. Tích hợp JDK HttpClient, Spring Boot SSL bundles cho RestClient/WebClient, Apache HttpClient 5 và Reactor Netty.
6. Giải thích HTTP CONNECT proxy, TLS interception, SNI/ALPN, pool reuse và certificate rotation.
7. Phân loại TLS failures, bảo vệ private keys, quan sát và kiểm thử.

**Giả định:** Java 17, Spring Boot 3.2–3.5 / Framework 6.x, Apache HttpClient 5.x, Reactor Netty 1.x, Netty 4.1.x. API và mặc định có thể đổi theo phiên bản. `example.invalid` là tên minh họa, không phải hệ thống thật.

**Quy tắc an toàn:** không dùng `trustAll`, `InsecureTrustManagerFactory`, `NoopHostnameVerifier`, custom `X509TrustManager` có `checkServerTrusted` rỗng hoặc cờ tắt hostname verification để “chữa” lỗi mTLS. Các cách này có thể biến sự cố cấu hình thành nguy cơ giả mạo server hoặc rò credential.

## 2. TLS thường và mutual TLS khác nhau thế nào?

HTTPS/TLS thông thường:

- Server trình server certificate chain.
- Client xác minh trust path, hostname, thời hạn và chính sách certificate.
- Client thường **không** cần trình certificate.
- Sau handshake mới gửi HTTP method, URI, headers và body.

Mutual TLS:

- Client **vẫn phải** xác minh server.
- Server yêu cầu client certificate qua TLS `CertificateRequest`.
- Client chọn private key và chuỗi chứng thư phù hợp.
- Client chứng minh mình sở hữu private key khi handshake.
- Server kiểm tra client chain, trust, certificate policy và ánh xạ identity tới tài khoản/quyền.
- Sau handshake thành công, ứng dụng vẫn có thể đòi OAuth2 bearer token, scope hoặc quyền nghiệp vụ.

```mermaid
sequenceDiagram
    participant C as Java HTTP client
    participant S as Partner TLS endpoint
    C->>S: ClientHello (SNI, TLS capabilities)
    S-->>C: Server certificate
    Note over C: Verify server chain + hostname
    S-->>C: CertificateRequest (CAs, signature constraints)
    Note over C: KeyManager chooses client identity
    C->>S: Client certificate + private-key proof
    Note over S: Validate client chain + identity
    C->>S: Handshake completion
    S-->>C: Handshake completion
    C->>S: HTTP request (possibly Bearer)
    S-->>C: HTTP status + response
```

Sơ đồ mang tính khái niệm: thứ tự handshake messages cụ thể khác giữa TLS 1.2 và 1.3. Mấu chốt là **alias được quyết định ở TLS handshake, không nằm trong HTTP header**.

### 2.1. Hai chiều trust riêng

| Bên nào trình certificate | Bên nào xác minh | Java client sử dụng |
|---|---|---|
| **Server** trình server certificate | **Client** kiểm tra hostname/chain | `TrustManager` / truststore |
| **Client** trình client certificate | **Server** kiểm tra chain/identity | `KeyManager` / keystore |
| Caller gửi OAuth access token | Server xác minh token và scope | `Authorization: Bearer`, không thay thế mTLS |

Tình huống sai phổ biến: “Import chứng thư của tôi vào **truststore client** thì server sẽ nhận tôi.” Không: truststore client chỉ quyết định **client tin server nào**. Để server xác thực client, client cần **private key + certificate chain**, và **server** phải trust issuer của client certificate.

## 3. Keystore và truststore: cùng dạng tệp nhưng khác vai trò

### 3.1. Keystore cho client identity

Trong mTLS, `PrivateKeyEntry` thường chứa:

- Private key của client: **bí mật**.
- Leaf X.509 client certificate với public key tương ứng.
- Các intermediate CA certificates tạo thành chain.
- Alias là tên **cục bộ** như `partner-a-2026`.

Alias chỉ được Java/keystore dùng để tham chiếu entry. **Server không nhận alias của PKCS#12**; server nhận certificate chain và cryptographic proof.

### 3.2. Truststore xác minh server

`trustedCertEntry` có thể chứa root CA/intermediate CA hoặc certificate được chấp nhận làm trust anchor. Truststore không cần chứa private key để xác minh server. Không nhập một certificate lấy tùy ý từ network chưa xác minh rồi xem như “CA đáng tin”.

| Artifact | Thường chứa | Sử dụng |
|---|---|---|
| `client-identity.p12` | `PrivateKeyEntry` + client cert chain | `KeyManagerFactory` |
| `partner-trust.p12` | Root CA/trust anchors của server | `TrustManagerFactory` |
| `client.crt` / `chain.pem` | Public certificates | PKI, provisioning |
| `client.key` | Private key | Secret; không commit/log |
| `JKS` | Java keystore legacy format | Cần khi hệ thống cũ dùng |
| `PKCS11` | Provider tới HSM/cryptographic token | Non-exportable key scenarios |

`PKCS12` và `JKS` là định dạng lưu trữ, không mang ý nghĩa “client” hay “server” tự thân. Có thể dùng cùng `KeyStore` Java để load identity và trust, nhưng nên giữ riêng vì access policies khác nhau.

### 3.3. Kiểm tra chain và certificate usage

Client certificate có thể được đối tác yêu cầu:

- Chain phát hành từ CA được đối tác tin cậy.
- Subject/SAN/identity theo hợp đồng; không mặc định CN là tên ứng dụng.
- `NotBefore/NotAfter` hợp lệ.
- `ExtendedKeyUsage` `id-kp-clientAuth`, OID `1.3.6.1.5.5.7.3.2`, nếu server policy yêu cầu.
- `KeyUsage`/signature algorithms phù hợp TLS version và server.
- Revocation policy (CRL/OCSP nếu áp dụng).
- Certificate chain chứa intermediate cần thiết.

Root CA thường đã có trong server truststore; không nhất thiết phải gửi root self-signed trong handshake. Một file `.crt` đơn lẻ **không** đủ cho mTLS nếu thiếu private key khớp. Một certificate signed bởi CA phổ biến **cũng không đảm bảo** partner chấp nhận nếu họ chỉ tin private PKI hoặc ràng buộc identity riêng.

## 4. Client certificate được chọn như thế nào?

Server có thể gửi danh sách acceptable CAs, các kiểu khóa/signature schemes và ràng buộc certificate. Client `KeyManager` tìm entry phù hợp trong keystore:

```text
PKCS12 identity store
  partner-a-client -> PrivateKeyEntry (RSA, CA-A)
  partner-b-client -> PrivateKeyEntry (EC, CA-B)
  legacy-client    -> PrivateKeyEntry (expired)
                   |
TLS CertificateRequest: acceptable CAs / algorithms
                   |
KeyManager chooses alias or returns no suitable identity
                   |
TLS client Certificate + signature proof
```

**Không được giả định entry được thêm đầu tiên sẽ được chọn.** Khi có nhiều identities phù hợp, một KeyManager mặc định có thể chọn alias khác mong muốn nghiệp vụ. Server có thể gửi danh sách CA rỗng/không đầy đủ, làm lựa chọn còn phụ thuộc implementation. Cần tách **mỗi HTTP client/partner** với keystore và alias cụ thể hoặc dùng KeyManager có chính sách selection rõ ràng.

### 4.1. Những tình huống không có alias hợp lệ

- Keystore chỉ có `trustedCertEntry`, không có `PrivateKeyEntry`.
- Key password sai, private key không đọc được.
- Server chấp nhận CA-B nhưng client chỉ có CA-A.
- RSA/EC/signature schemes không khớp.
- Certificate hết hạn hoặc EKU không được chấp nhận.
- Chain sai/thiếu intermediate.
- Lựa chọn alias có điều kiện trả `null`, TLS không gửi certificate; nếu server `needClientAuth` handshake sẽ thất bại.

Không phải mọi lỗi đều có thông báo “client certificate missing”. JDK có thể nhận TLS alert `bad_certificate`, `certificate_required`, `unknown_ca` hoặc `handshake_failure`; phải xác định **bên nào** đã không tin **certificate nào** trước khi sửa.

### 4.2. SNI không đồng nghĩa alias

`Server Name Indication (SNI)` là hostname client gửi trong ClientHello để server chọn **server certificate/virtual host**. Nó không phải tên alias client trong PKCS#12. Một custom KeyManager **có thể** nhìn `SSLEngine.getPeerHost()` hoặc socket để thực hiện map hostname → client alias, nhưng đó là chính sách ứng dụng, không phải mặc định TLS.

## 5. Chuẩn bị PKCS#12 an toàn

Ở production, certificate/CSR/private key thường do PKI/CA hoặc identity provisioning pipeline được phê duyệt tạo. Nếu đã có file private key và certificate **hợp lệ**, gói vào PKCS#12 trong môi trường bảo vệ secrets:

```bash
openssl pkcs12 -export \
  -inkey client.key \
  -in client.crt \
  -certfile intermediates.pem \
  -name partner-a-client \
  -out client-identity.p12
```

OpenSSL sẽ hỏi mật khẩu export; **không đưa password vào command-line arguments/history hoặc CI logs**. Kiểm tra entries:

```bash
keytool -list -v -storetype PKCS12 \
  -keystore client-identity.p12
```

Cần thấy `Entry type: PrivateKeyEntry`, đúng alias, issuer, validity, fingerprint SHA-256, `Certificate chain length` và EKU theo partner contract. Nếu chỉ có `trustedCertEntry`, bạn **chưa có** private key phục vụ mTLS.

### 5.1. Tạo truststore cho private CA của partner

Trước tiên, lấy CA certificate từ kênh PKI đáng tin và đối chiếu fingerprint **ngoài băng**. Sau đó:

```bash
keytool -importcert \
  -alias partner-server-ca \
  -file partner-server-ca.pem \
  -keystore partner-trust.p12 \
  -storetype PKCS12
```

Nên kiểm tra thông tin certificate trước khi xác nhận import; không copy một cert bất kỳ trích từ kết nối chưa được xác minh và xem nó là trust anchor hợp lệ.

### 5.2. Quản lý secret files và passwords

- Private key và PKCS#12 identity được mount read-only, filesystem permissions tối thiểu.
- Truststore dù không có private key cũng cần **chống sửa trái phép**.
- Password qua secret manager/environment/secret mount, không hardcode.
- Không export private key từ HSM chỉ để tiện cho Spring configuration.
- `char[]` có thể được xóa sau khi dùng, nhưng không bảo đảm không có bản sao nằm trong JVM/provider.
- File do secret manager cập nhật không có nghĩa HTTP client đang chạy tự đổi certificate; xem mục rotation.
- Khi log alias/fingerprint, không log private key, raw password hay access token.

## 6. JSSE: KeyManagerFactory, TrustManagerFactory và SSLContext

Mô hình Java:

```text
identity.p12 ─> KeyManagerFactory ─> KeyManager[]
                                              \
                                               SSLContext ─> HTTP Client
                                              /
partner-trust.p12 ─> TrustManagerFactory ─> TrustManager[]
```

- `KeyManagerFactory` chọn **private key/client certificate**.
- `TrustManagerFactory` kiểm chứng **server certificate**.
- `SSLContext` gắn hai chính sách, tạo TLS engines/sockets cho HTTP transport.

### 6.1. Đọc PKCS#12

```java
static KeyStore readPkcs12(Path file, char[] password)
        throws GeneralSecurityException, IOException {

    KeyStore ks = KeyStore.getInstance("PKCS12");
    try (InputStream in = Files.newInputStream(file)) {
        ks.load(in, password);
    }
    return ks;
}
```

Code lược bỏ imports của `java.io`, `java.nio.file` và `java.security`. Chọn file đã được cấu hình, không mở path tùy ý từ HTTP request input.

### 6.2. Tạo SSLContext cho một partner

```java
static SSLContext createMtlsContext(
        Path identityPath, char[] storePassword,
        char[] privateKeyPassword,
        Path trustPath, char[] trustPassword)
        throws GeneralSecurityException, IOException {

    KeyStore identity = readPkcs12(
        identityPath, storePassword);

    KeyManagerFactory kmf = KeyManagerFactory.getInstance(
        KeyManagerFactory.getDefaultAlgorithm());
    kmf.init(identity, privateKeyPassword);

    KeyStore partnerTrust = readPkcs12(
        trustPath, trustPassword);

    TrustManagerFactory tmf = TrustManagerFactory.getInstance(
        TrustManagerFactory.getDefaultAlgorithm());
    tmf.init(partnerTrust);

    SSLContext ssl = SSLContext.getInstance("TLS");
    ssl.init(
        kmf.getKeyManagers(),
        tmf.getTrustManagers(),
        new SecureRandom());

    return ssl;
}
```

Đây là factory cấp SSLContext từ hai stores độc lập; method này **không** chọn alias cố định. Nếu keystore có nhiều certificates, cần lựa chọn ở mục tiếp theo.

**Lưu ý về trust anchors:** khi `TrustManagerFactory.init(partnerTrust)` dùng truststore riêng, client thường chỉ tin các anchors trong store đó; nó không tự động hợp nhất mọi public CA root của JVM. Nếu partner server dùng public CA đã được JVM tin, có thể chủ động dùng default trust:

```java
TrustManagerFactory tmf = TrustManagerFactory.getInstance(
    TrustManagerFactory.getDefaultAlgorithm());
tmf.init((KeyStore) null);
```

`init(null)` là default JSSE trust material, **không phải trust-all**. Trên JVM có `javax.net.ssl.trustStore` đã cấu hình, default trust có thể bị override. Đừng “sửa” bằng trust manager chấp nhận mọi chain.

### 6.3. Hostname verification là điều kiện độc lập

Xác minh CA chain và xác minh **server hostname** là hai bước cần thiết. High-level JDK `HttpClient` áp endpoint identification cho HTTPS. Với raw `SSLSocket`/`SSLEngine` tự xây, cần cấu hình endpoint identification theo API thích hợp; không mặc định trust chain validation đã tự xác minh SAN.

Nếu gặp `No subject alternative DNS name matching...`, hãy sửa certificate/hostname/DNS/SNI phù hợp, không tắt hostname verification.

## 7. JDK HttpClient: áp SSLContext cho outbound requests

```java
SSLContext ssl = createMtlsContext(
    identityPath, storePassword, keyPassword,
    trustPath, trustPassword);

HttpClient client = HttpClient.newBuilder()
    .sslContext(ssl)
    .connectTimeout(Duration.ofSeconds(2))
    .followRedirects(HttpClient.Redirect.NEVER)
    .build();

HttpRequest request = HttpRequest.newBuilder()
    .uri(URI.create(
        "https://partner.example.invalid/api/orders/42"))
    .header("Accept", "application/json")
    .timeout(Duration.ofSeconds(5))
    .GET()
    .build();

HttpResponse<String> response = client.send(
    request, HttpResponse.BodyHandlers.ofString());

if (response.statusCode() != 200) {
    throw new IOException(
        "Unexpected status: " + response.statusCode());
}
```

`HttpClient.Builder.sslContext(ssl)` ảnh hưởng TLS cho HTTPS connections của instance đó. Để gọi nhiều đối tác với **different client identities**, cách dễ kiểm toán nhất là **mỗi partner một HttpClient với SSLContext riêng** (và connection/pool policy riêng) thay vì một global context chứa tất cả aliases.

Cẩn trọng:

- `connectTimeout` không thay TLS handshake timeout hoặc overall deadline.
- `HttpRequest.timeout` có semantics theo JDK version/BodyHandler; response streaming cần quản lý body lifetime.
- Redirect phải được kiểm soát: tránh gửi identity/token sang trust boundary khác.
- TLS handshake diễn ra khi tạo **TLS connection**, không phải mỗi HTTP request trên một connection đã reuse.
- Nếu proxy/connector của dự án thay đổi transport, cần test chứng thư được trình trên **kết nối thực**.

### 7.1. Không lạm dụng JVM-wide system properties

Các property như `javax.net.ssl.keyStore`, `javax.net.ssl.keyStorePassword`, `javax.net.ssl.trustStore` và `javax.net.ssl.trustStorePassword` là cơ chế cấu hình JSSE-wide; chúng có thể ảnh hưởng clients dùng default SSL context trong cùng process.

Với ứng dụng multi-partner, ưu tiên per-client `SSLContext` hoặc SSL bundle; tránh đặt global keystore chứa nhiều private identities rồi phó mặc cho KeyManager chọn.

## 8. Nhiều chứng thư: fixed alias và selection policy

Khi mỗi service chỉ có một client identity, để một `PrivateKeyEntry` trong keystore có thể đủ. Nếu PKCS#12 có nhiều aliases, cần chính sách minh bạch:

| Chiến lược | Khi phù hợp | Ưu điểm | Hạn chế |
|---|---|---|---|
| Một keystore, một identity cho mỗi client | Partner-specific outbound adapter | Dễ kiểm toán, ít nhầm | Nhiều bundles/client instances |
| Spring Boot bundle `key.alias` | Java client do Boot quản lý | Cấu hình declarative | Có giới hạn theo bundle/transport |
| Custom `X509ExtendedKeyManager` | Cần chọn theo host/engine/issuer | Điều khiển chính xác | Code security-sensitive, test nhiều TLS providers |
| PKCS#11/HSM provider | Private key non-exportable | Hardware-backed policy | Vận hành provider/slot/session |
| JVM global keyStore với nhiều aliases | Dự án legacy | Thiết lập nhanh | Khó kiểm soát alias theo upstream |

**Ưu tiên mặc định:** mỗi trust boundary dùng một client + một fixed identity. Chỉ xây custom key selection khi thật sự có yêu cầu đa identity trong một TLS context và có kiểm thử handshake.

### 8.1. Không chọn alias chỉ dựa vào tên

Server có thể chỉ chấp nhận CA-A và TLS signature scheme phù hợp RSA; việc ép `alias=partner-b` là EC cert CA-B có thể thất bại. Selection phải xét **key type, acceptable issuers, certificate chain, TLS provider constraints và policy ứng dụng**. Alias cố định là yêu cầu chọn identity, không phải bảo đảm server chấp nhận identity đó.

## 9. Chọn alias tường minh với X509ExtendedKeyManager

JSSE có `X509KeyManager` cho TLS socket, và `X509ExtendedKeyManager` bổ sung lựa chọn certificate theo `SSLEngine` — quan trọng vì các HTTP clients bất đồng bộ thường dùng `SSLEngine` chứ không chỉ `SSLSocket`.

| Phương thức | Được gọi theo context nào? | Dùng để làm gì? |
|---|---|---|
| `chooseClientAlias(String[], Principal[], Socket)` | SSL socket client auth | Chọn client alias theo key types/issuers |
| `chooseEngineClientAlias(String[], Principal[], SSLEngine)` | SSLEngine client auth | Chọn client alias theo key types/issuers/engine |
| `getClientAliases(String, Principal[])` | Tra cứu aliases hợp lệ | Kiểm tra tập ứng viên |
| `getCertificateChain(alias)` | Trả chain cho alias | Client gửi certificate |
| `getPrivateKey(alias)` | Cấp private key cho TLS implementation | Chứng minh sở hữu khóa |
| `chooseServerAlias` và `chooseEngineServerAlias` | Server side | Không nên tùy tiện sửa khi wrapper chỉ dành cho client |

**Lỗi thường gặp:** custom KeyManager chỉ override `chooseClientAlias` nhưng để `chooseEngineClientAlias` trả mặc định `null`. Khi chuyển từ blocking SSL socket sang Netty/JDK HTTP asynchronous engine, certificate có thể không được trình.

### 9.1. Wrapper pin một alias nhưng vẫn xét key types/issuers

Ví dụ minh họa một KeyManager **chọn một alias được cấu hình sẵn**, chỉ khi delegate xác nhận alias đó nằm trong các ứng viên cho key type và acceptable issuers:

```java
public final class FixedAliasKeyManager
        extends X509ExtendedKeyManager {

    private final X509ExtendedKeyManager delegate;
    private final String fixedAlias;

    public FixedAliasKeyManager(
            X509ExtendedKeyManager delegate,
            String fixedAlias) {
        this.delegate = Objects.requireNonNull(delegate);
        this.fixedAlias = Objects.requireNonNull(fixedAlias);
    }

    private boolean isCandidate(
            String[] keyTypes, Principal[] issuers) {

        if (keyTypes == null) {
            return false;
        }
        for (String type : keyTypes) {
            String[] candidates =
                delegate.getClientAliases(type, issuers);
            if (candidates != null &&
                Arrays.asList(candidates).contains(fixedAlias)) {
                return true;
            }
        }
        return false;
    }

    @Override
    public String chooseClientAlias(
            String[] keyTypes, Principal[] issuers, Socket socket) {
        return isCandidate(keyTypes, issuers) ? fixedAlias : null;
    }

    @Override
    public String chooseEngineClientAlias(
            String[] keyTypes, Principal[] issuers, SSLEngine engine) {
        return isCandidate(keyTypes, issuers) ? fixedAlias : null;
    }

    @Override
    public String[] getClientAliases(
            String type, Principal[] issuers) {
        return delegate.getClientAliases(type, issuers);
    }

    @Override
    public X509Certificate[] getCertificateChain(String alias) {
        return delegate.getCertificateChain(alias);
    }

    @Override
    public PrivateKey getPrivateKey(String alias) {
        return delegate.getPrivateKey(alias);
    }

    @Override
    public String[] getServerAliases(
            String type, Principal[] issuers) {
        return delegate.getServerAliases(type, issuers);
    }

    @Override
    public String chooseServerAlias(
            String type, Principal[] issuers, Socket socket) {
        return delegate.chooseServerAlias(type, issuers, socket);
    }

    @Override
    public String chooseEngineServerAlias(
            String type, Principal[] issuers, SSLEngine engine) {
        return delegate.chooseEngineServerAlias(
            type, issuers, engine);
    }
}
```

Imports: `java.net.Socket`, `java.security.Principal`, `java.security.PrivateKey`, `java.security.cert.X509Certificate`, `javax.net.ssl.SSLEngine`, `javax.net.ssl.X509ExtendedKeyManager`, `java.util.Arrays`, `java.util.Objects`.

**Security caveat:** `getClientAliases` và danh sách acceptable issuers là một lớp lọc, **không phản ánh toàn bộ TLS 1.2/1.3 signature schemes hoặc certificate policy**. Vì thế wrapper **không khẳng định** alias chắc chắn được server chấp nhận. Nếu không có candidate, trả `null` thay vì tự đổi sang alias khác. Test handshake với đúng TLS version, crypto provider và server trust policy; cân nhắc thêm logging metadata an toàn trong test.

### 9.2. Bọc KeyManagers trước khi init SSLContext

```java
KeyManager[] managers = kmf.getKeyManagers();
boolean found = false;

for (int i = 0; i < managers.length; i++) {
    if (managers[i] instanceof X509ExtendedKeyManager x509) {
        managers[i] = new FixedAliasKeyManager(
            x509, "partner-a-client");
        found = true;
    }
}

if (!found) {
    throw new GeneralSecurityException(
        "No X509ExtendedKeyManager available");
}

SSLContext ssl = SSLContext.getInstance("TLS");
ssl.init(managers, tmf.getTrustManagers(), new SecureRandom());
```

`kmf` và `tmf` được khởi tạo như mục 6. Đây là mẫu cho **một partner-specific SSLContext**, không gắn một alias duy nhất cho mọi partner trong JVM.

Nếu cần chọn alias theo peer host, một custom KeyManager có thể kiểm tra `SSLEngine.getPeerHost()` hoặc `SSLSocket`, rồi map tới allowlist; nhưng không nên lấy arbitrary hostname từ untrusted user input để chọn một identity có quyền cao. Separate clients/bundles đơn giản và dễ audit hơn.

## 10. Spring Boot SSL bundles: cấu hình mTLS declarative

Từ Spring Boot 3.1+, SSL bundles cung cấp named sets cho key/trust material, JKS/PKCS#12 hoặc PEM, có thể được áp dụng cho HTTP clients hỗ trợ. Cấu hình ví dụ:

```yaml
spring:
  ssl:
    bundle:
      jks:
        partner-a:
          key:
            alias: partner-a-client
          keystore:
            location: file:/run/secrets/partner-a-identity.p12
            password: ${PARTNER_A_KEYSTORE_PASSWORD}
            type: PKCS12
          truststore:
            location: file:/run/secrets/partner-a-trust.p12
            password: ${PARTNER_A_TRUSTSTORE_PASSWORD}
            type: PKCS12

partners:
  a:
    base-url: https://partner-a.example.invalid
```

`spring.ssl.bundle.jks.partner-a.key.alias` chọn alias cho key material, nhưng vẫn phải có `PrivateKeyEntry` hợp lệ và server chấp nhận certificate chain. `key.password` có thể cấu hình riêng nếu private-key entry password khác keystore password và format/provider hỗ trợ.

**Không** dùng `server.ssl.*` để cấu hình **outbound client mTLS**: `server.ssl.*` chủ yếu điều chỉnh embedded HTTP server của ứng dụng. Ở đây cần **client SSL bundle** được áp vào RestClient/WebClient.

### 10.1. Spring Boot SSL bundle khác trust-all

Bundle có identity keystore và truststore cụ thể **vẫn kiểm chứng** server certificate theo trust policy bình thường; nó không phải thủ thuật bỏ qua hostname verification. Nếu chỉ cấu hình truststore mà không có private key/cert, kết nối HTTPS có thể kiểm tra server thành công nhưng **không trình được client certificate** khi upstream yêu cầu mTLS.

### 10.2. SSL bundle không phải hot-reload tự động cho mọi client

Spring Boot có cơ chế reload cho một số SSL bundles/use cases và versions, nhưng **không suy rằng mọi RestClient/WebClient, connection pool hoặc SSLEngine đang sống tự chuyển sang cert mới**. Cần xác minh hỗ trợ reload của backend cụ thể, connection draining và TLS session reuse theo vòng đời client. Mục 20 trình bày rotation.

## 11. RestClient + RestClientSsl

Trong Spring Boot 3.2+:

```java
@Configuration(proxyBeanMethods = false)
class PartnerRestClientConfig {

    @Bean
    RestClient partnerARestClient(
            RestClient.Builder builder,
            RestClientSsl ssl) {

        return builder
            .baseUrl("https://partner-a.example.invalid")
            .apply(ssl.fromBundle("partner-a"))
            .build();
    }
}
```

`RestClientSsl` thuộc `org.springframework.boot.autoconfigure.web.client` (Boot 3.x). Nó áp SSL bundle vào `ClientHttpRequestFactory` của RestClient.

**Cảnh báo cấu hình quan trọng:** theo Spring Boot Javadoc, `RestClientSsl.fromBundle(...)` có thể **thay thế request factory đã cấu hình trước đó**. Nếu bạn đã tự gắn Apache HttpClient connection pool, proxy, timeout hoặc observation vào `ClientHttpRequestFactory`, chỉ thêm `apply(ssl.fromBundle(...))` có thể làm mất những tùy chỉnh đó.

Muốn giữ custom factory/proxy/pool/SSL đồng thời, hãy dùng `ClientHttpRequestFactoryBuilder`/settings được phiên bản Boot hỗ trợ hoặc tự tạo backend transport đầy đủ như mục 13. Không xem sự hiện diện của SSL bundle là bằng chứng timeout/pool/proxy settings vẫn còn nguyên.

### 11.1. Một RestClient cho mỗi mTLS identity

```java
@Bean
RestClient billingRestClient(
        RestClient.Builder builder, RestClientSsl ssl) {
    return builder.clone()
        .baseUrl("https://billing.example.invalid")
        .apply(ssl.fromBundle("billing-mtls"))
        .build();
}

@Bean
RestClient inventoryRestClient(
        RestClient.Builder builder, RestClientSsl ssl) {
    return builder.clone()
        .baseUrl("https://inventory.example.invalid")
        .apply(ssl.fromBundle("inventory-mtls"))
        .build();
}
```

Nếu `billing-mtls` và `inventory-mtls` có separate key aliases, tránh cross-partner identity leakage. Dùng injection `@Qualifier` khi nhiều RestClient beans. `RestClient.Builder` stateful; `clone()` giúp hạn chế cấu hình của một client làm rò sang client khác.

## 12. WebClient + WebClientSsl

Với Spring Boot WebFlux (Boot 3.1+):

```java
@Configuration(proxyBeanMethods = false)
class PartnerWebClientConfig {

    @Bean
    WebClient partnerAWebClient(
            WebClient.Builder builder,
            WebClientSsl ssl) {

        return builder
            .baseUrl("https://partner-a.example.invalid")
            .apply(ssl.fromBundle("partner-a"))
            .build();
    }
}
```

`WebClientSsl` thuộc `org.springframework.boot.autoconfigure.web.reactive.function.client` (Boot 3.x). Nó cấu hình `ClientHttpConnector` để dùng SSL bundle.

**Chú ý:** Spring Boot Javadoc nêu rõ việc áp `WebClientSsl` có thể **thay thế ClientHttpConnector đang cấu hình**. Nếu đã tự gắn `ReactorClientHttpConnector` với custom connection pool, proxy, timeouts và TLS, phải lựa chọn một hướng cấu hình thống nhất thay vì vô tình overwrite connector.

### 12.1. Không dùng một WebClient mang identity A để gọi host B

WebClient có thể nhận absolute URI, dù có `baseUrl`. Không cho phép external input khiến client chứa certificate/private identity A hoặc bearer token A kết nối tới host ngoài allowlist; dù private key không bị gửi, việc client chứng minh identity tới peer không đúng trust boundary vẫn là vấn đề. Tách clients theo upstream và hạn chế redirects.

## 13. Apache HttpClient 5 classic + mTLS

Với Apache HttpClient **5.5+**, tài liệu hướng dẫn dùng `ClientTlsStrategyBuilder` và `PoolingHttpClientConnectionManagerBuilder.setTlsSocketStrategy`. Ví dụ:

```java
SSLContext ssl = createMtlsContext(
    identityPath, storePassword, keyPassword,
    trustPath, trustPassword);

TlsSocketStrategy tls = ClientTlsStrategyBuilder.create()
    .setSslContext(ssl)
    .buildClassic();

PoolingHttpClientConnectionManager manager =
    PoolingHttpClientConnectionManagerBuilder.create()
        .setTlsSocketStrategy(tls)
        .setMaxConnTotal(40)
        .setMaxConnPerRoute(10)
        .build();

CloseableHttpClient apache = HttpClients.custom()
    .setConnectionManager(manager)
    .build();

RestClient restClient = RestClient.builder()
    .baseUrl("https://partner-a.example.invalid")
    .requestFactory(
        new HttpComponentsClientHttpRequestFactory(apache))
    .build();
```

Imports từ `org.apache.hc.client5.http.ssl`, `impl.io`, `impl.classic` và Spring `HttpComponentsClientHttpRequestFactory`. Quản lý `CloseableHttpClient`/connection manager như Spring beans có lifecycle đúng, không tạo lại per request. Bổ sung connect/acquire/response/read timeouts đúng với SLO; code tập trung vào TLS và pool.

**Khác biệt phiên bản:** `buildClassic()` và `setTlsSocketStrategy` là API mới trong dòng Apache 5.x; một vài dự án 5.2/5.3 dùng `SSLConnectionSocketFactoryBuilder`/`setSSLSocketFactory` legacy, hiện đã deprecated ở các bản mới. Dùng đúng BOM, không trộn snippets của Apache HttpClient **4.5** với package/class của **5.x**.

`ClientTlsStrategyBuilder` sử dụng hostname verification policy chuẩn theo default khi chưa override. Không cấu hình `NoopHostnameVerifier` hoặc TrustAllStrategy. Test tên host/SNI/certificate chain thực, vì TLS handshake failure xảy ra trước Spring `retrieve()` nhận status.

### 13.1. Apache pool và danh tính TLS

Một `PoolingHttpClientConnectionManager` giữ TLS sockets để tái sử dụng. Certificate được trình khi **handshake tạo connection**, không phải trên từng `HttpGet`. Nếu bạn thay keystore trên disk nhưng pool vẫn giữ connection cũ, client có thể tiếp tục dùng session cũ. Tạo pool mới/đóng dần pool cũ theo rotation plan; không dùng chung pool cho hai SSLContexts/identities có trust boundary khác nhau.

## 14. Reactor Netty WebClient: cấu hình SslContextBuilder

Reactor Netty dùng Netty `SslContext`, không nhận trực tiếp mọi Java `SSLContext` trong cùng API. Có thể tái sử dụng `KeyManagerFactory`/`TrustManagerFactory` đã tạo từ PKCS#12:

```java
SslContext nettySsl = SslContextBuilder.forClient()
    .sslProvider(SslProvider.JDK)
    .keyManager(kmf)
    .trustManager(tmf)
    .build();

ConnectionProvider provider =
    ConnectionProvider.builder("partner-a-pool")
        .maxConnections(20)
        .pendingAcquireMaxCount(40)
        .build();

HttpClient netty = HttpClient.create(provider)
    .secure(sslSpec -> sslSpec.sslContext(nettySsl));

WebClient client = WebClient.builder()
    .baseUrl("https://partner-a.example.invalid")
    .clientConnector(new ReactorClientHttpConnector(netty))
    .build();
```

`kmf` và `tmf` được khởi tạo từ mục 6; imports Netty `io.netty.handler.ssl.*`, Reactor Netty `reactor.netty.http.client.HttpClient`, `reactor.netty.resources.ConnectionProvider` và Spring `ReactorClientHttpConnector`.

Dùng `SslProvider.JDK` minh họa tương tác với JSSE key managers. Reactor Netty có thể dùng native OpenSSL nếu sẵn có; hỗ trợ `KeyManagerFactory` và hành vi lựa chọn alias có điều kiện tùy Netty/native provider. Test với đúng provider thực tế, TLS 1.2/1.3 và container base image.

Netty cũng cho `SslContextBuilder.forClient().keyManager(certChainFile, privateKeyFile)` khi dùng PEM, nhưng phải bảo vệ private key và chain. Không bật `InsecureTrustManagerFactory` khi server dùng private CA; dùng `trustManager(tmf)` với CA đã xác minh.

### 14.1. SNI, endpoint identification và custom SSL

Reactor Netty mặc định gửi tên host đích làm SNI khi phù hợp; có API `.secure(spec -> spec.serverNames(...))` nếu cần tùy chỉnh SNI. **Không** sửa SNI để né chứng thư server không khớp: URI host, TLS SNI và hostname verification phải nhất quán với trust model của đối tác. Trường hợp client kết nối bằng IP nhưng cần DNS SAN, ưu tiên cấu hình DNS/hostname đúng thay vì bỏ verifier.

## 15. OkHttp: client certificate thuộc SSLSocketFactory

Với OkHttp 4.x/5.x, SSLContext JSSE tạo `SSLSocketFactory` và cần cung cấp một `X509TrustManager` tương ứng:

```java
X509TrustManager x509TrustManager = Arrays.stream(
        tmf.getTrustManagers())
    .filter(X509TrustManager.class::isInstance)
    .map(X509TrustManager.class::cast)
    .findFirst()
    .orElseThrow(() ->
        new IllegalStateException("No X509TrustManager"));

OkHttpClient okHttp = new OkHttpClient.Builder()
    .sslSocketFactory(
        ssl.getSocketFactory(), x509TrustManager)
    .connectTimeout(Duration.ofSeconds(2))
    .readTimeout(Duration.ofSeconds(4))
    .build();
```

`ssl` phải được tạo bằng `KeyManagerFactory` có client private key và `tmf` đúng trust policy; cung cấp **cùng trust manager** mà SSLContext thực tế dùng. Không cấu hình `HostnameVerifier((h, s) -> true)`.

OkHttp cho phép cấu hình `ConnectionPool`; điều kiện giữ identity theo connections đã thiết lập giống những transport khác. `readTimeout` không thay handshake deadline hay business deadline; đo Connect/TLS events bằng `EventListener` khi cần. Với multipart upload, body retryability/idempotency vẫn là vấn đề riêng, không tự an toàn chỉ vì TLS đã xác thực được client.

## 16. Chọn client identity theo partner: so sánh hai cách

### Phương án A: tách client per destination

```text
Partner A URL ─> RestClient A ─> SSL bundle A ─> alias A / CA A
Partner B URL ─> RestClient B ─> SSL bundle B ─> alias B / CA B
Partner C URL ─> WebClient C  ─> SSL bundle C ─> alias C / CA C
```

Ưu điểm: cô lập private keys, trust anchors, proxies, pool, timeouts và metrics. Dễ rotation và giảm nguy cơ gửi certificate A sang B.

### Phương án B: chọn alias động trong cùng context

```text
Shared SSLContext
  ├─ if peer == host-a -> alias A
  ├─ if peer == host-b -> alias B
  └─ other peer -> no client identity
```

Ưu điểm: ít client objects; hỗ trợ trường hợp routing có policy rất động. Rủi ro: phụ thuộc hostname detection/SNI/proxy/SSLEngine, pool reuse, concurrency, callback order và certificate policy. Nếu có mapping dynamic theo tenant, phải chặn bypass/SSRF, không chọn alias dựa trên host/path tùy ý mà không xác thực.

**Khuyến nghị khi triển khai mới:** dùng nhiều explicit partner clients/SSL bundles, chỉ dùng custom selection khi có yêu cầu được tài liệu hóa, với integration tests xác thực server nhận **đúng certificate subject/fingerprint** cho từng partner.

## 17. mTLS qua HTTP proxy: CONNECT tunnel khác TLS termination

Một outbound HTTPS client trong mạng doanh nghiệp có thể buộc dùng **explicit HTTP proxy**. Với HTTPS đích, client thường thiết lập **CONNECT tunnel** tới `partner.example.invalid:443`, sau đó mới bắt đầu TLS handshake **bên trong tunnel**:

```mermaid
sequenceDiagram
    participant C as Java client
    participant P as HTTP proxy
    participant S as Partner mTLS server
    C->>P: CONNECT partner.example.invalid:443 HTTP/1.1
    P-->>C: HTTP/1.1 200 Connection Established
    Note over C,S: TLS handshake xuyên qua tunnel
    C->>S: ClientHello + SNI
    S-->>C: Server cert + CertificateRequest
    C->>S: Client cert + proof (mTLS)
    Note over S: Xác minh client cert
    C->>S: HTTPS GET /api/data
    S-->>C: HTTPS 200 JSON
```

**Kết luận:** proxy CONNECT đơn thuần chuyển tiếp bytes sau khi tunnel được mở; nó **không cần** private key client và không tự thay server certificate trong TLS handshake end-to-end. Client certificate vẫn được trình cho **partner server** ở đầu kia tunnel.

Tuy nhiên, proxy có thể thấy hostname/port trong CONNECT và các thông tin kết nối; TLS SNI có thể lộ tên host trong một số tình huống. Không coi proxy tunnel là ẩn danh hoàn toàn.

### 17.1. JDK HttpClient với HTTP proxy

```java
ProxySelector proxy = ProxySelector.of(
    new InetSocketAddress("proxy.internal.invalid", 8080));

HttpClient client = HttpClient.newBuilder()
    .proxy(proxy)
    .sslContext(partnerSslContext)
    .connectTimeout(Duration.ofSeconds(3))
    .followRedirects(HttpClient.Redirect.NEVER)
    .build();
```

`partnerSslContext` là SSLContext cho mTLS partner. Proxy auth (`407 Proxy Authentication Required`) là vấn đề khác với mTLS partner; `Authenticator`/proxy settings và tunnel behavior phụ thuộc transport/policy. Đừng nhét proxy password vào URL có thể bị log.

### 17.2. HTTPS proxy tạo hai TLS trust boundaries

Nếu proxy endpoint bản thân sử dụng HTTPS, có thể có:

1. **Outer TLS** từ Java client đến HTTPS proxy.
2. CONNECT tunnel được thương lượng qua connection tới proxy.
3. **Inner TLS** từ Java client đến partner server.

TLS identities, CA trust và hostname verification cho **proxy** và **partner** là **hai chính sách riêng**. Không giả định một SSLContext có mTLS cert cho partner cũng là client identity đúng cho proxy. Thư viện HTTP có thể hỗ trợ HTTPS proxy khác nhau và cần cấu hình riêng cho từng TLS hop.

### 17.3. TLS-intercepting proxy thì sao?

Một corporate proxy/inspection gateway có thể **chấm dứt TLS**, tạo một TLS session với client và TLS session khác với partner. Khi đó:

- Chứng thư **server mà client nhìn thấy** có thể do enterprise proxy CA ký.
- Client mTLS certificate có thể được trình cho **proxy**, chứ không còn đi end-to-end tới partner.
- Partner nhìn thấy **client identity của proxy** (nếu proxy dùng mTLS outbound), không tự thấy private-key proof của Java client.
- Việc gửi `X-Client-Cert`/`X-Forwarded-Client-Cert` dạng header không tương đương mTLS end-to-end và phải nằm trong mô hình trust gateway được thiết kế chính thức.

Nếu partner bắt buộc mTLS end-to-end, TLS inspection có thể **không tương thích**. Cần cấu hình TLS passthrough/bypass đã được security/network teams phê duyệt hoặc thiết kế explicit delegation, không vô hiệu certificate checks để qua proxy.

## 18. mTLS tại ingress/service mesh/gateway

Ứng dụng Java đôi khi gọi một local sidecar hoặc service mesh proxy bằng HTTP nội bộ; sidecar thiết lập mTLS tới peer. Trong mô hình này:

```text
Java app --(local transport)--> sidecar A == mTLS ==> sidecar B --> target service
```

Certificate nằm trong sidecar/mesh, không nhất thiết trong keystore Java. Điều này **không sai** nếu trust boundaries, workload identity và mạng nội bộ được bảo vệ đúng. Nhưng phải phân biệt:

- **Application-level mTLS:** Java process sở hữu private key và handshake TLS tới target.
- **Mesh mTLS:** sidecar/agent sở hữu key và xác thực workload theo control plane.
- **Gateway termination:** edge proxy xác thực client certificate; backend tin gateway trên một kênh được bảo vệ.

### 18.1. Xác thực identity sau TLS termination

Nếu gateway xác thực client cert rồi truyền subject/fingerprint qua một header:

- Gateway phải **xóa/ghi đè** mọi header tương tự do client bên ngoài gửi.
- Kênh gateway → backend phải được xác thực/bảo vệ.
- Backend chỉ tin identity assertions từ gateway được allowlist, không từ Internet.
- Ưu tiên cơ chế identity propagation được ký/mTLS-protected và có anti-spoofing.
- Không dùng chuỗi CN trong header thô làm toàn bộ phân quyền.

TLS handshake xác thực một certificate; quyết định **certificate này được quyền làm gì** vẫn thuộc hệ thống authorization.

## 19. TLS session reuse và connection pool quyết định khi nào cert được chọn

`KeyManager.chooseEngineClientAlias` thường được gọi trong TLS handshake của một connection mới, không phải trên mỗi HTTP request.

| Trạng thái | Alias selection thường xảy ra? | Ý nghĩa |
|---|---|---|
| Tạo TLS connection mới | Có, nếu server yêu cầu client certificate | KeyManager có cơ hội chọn identity |
| Reuse HTTP/1.1 keep-alive connection | Không handshake mới | Giữ TLS identity của connection |
| HTTP/2 mở stream mới trên connection cũ | Không handshake riêng theo stream | Nhiều requests dùng cùng TLS peer identity |
| TLS session resumption | Có cơ chế rút ngắn handshake; certificate exchange khác | Không giả định luôn reselect/resent client cert |
| Certificate file trên disk đã đổi | Không tự đổi connection đang hoạt động | Phải áp dụng rotation plan |
| Proxy thay đổi giữa calls | Có thể tạo TLS route/hop mới | Cần đúng context cho mỗi TLS boundary |

**Một HTTP/2 connection có thể phục vụ nhiều streams**. Không chọn client cert A cho stream 1 rồi cert B cho stream 2 trên cùng connection đã xác thực bằng identity A. Nếu partner/tenant cần identity khác, tách HTTP clients/connections theo mTLS identity và trust boundary.

### 19.1. Chứng thư client không phải HTTP request header

Không thể “đổi cert” chỉ bằng:

```http
X-Client-Certificate-Alias: partner-b
```

Đây chỉ là một header ứng dụng, server không nên tin nó làm bằng chứng sở hữu private key. Chọn cert phải diễn ra trước hoặc trong TLS connection negotiation; nếu cần client identity khác cho request kế tiếp, thường phải tạo connection đúng SSL context.

## 20. Certificate rotation không chỉ là đổi file PKCS#12

Chứng thư client có thời hạn và có thể bị thu hồi/đổi CA. Một kế hoạch rotation không gây gián đoạn nên có:

1. **Theo dõi NotAfter/NotBefore** và cảnh báo trước nhiều tuần/ngày theo SLA.
2. **Chuẩn bị identity mới** có key pair riêng, leaf certificate, intermediate chain và alias tường minh.
3. **Đối tác tin identity/issuer mới trước** hoặc có overlap window hợp lệ; xác nhận allowlist/certificate mapping.
4. Mount/provision keystore mới qua secret manager, xác minh permissions/password/fingerprint.
5. **Khởi tạo SSLContext/SSL bundle và HTTP client/pool mới** nếu backend không hỗ trợ reload đúng semantics.
6. Chuyển traffic dần, tạo TLS connections mới bằng cert mới và kiểm tra partner thấy đúng identity.
7. Drain/close connection pool cũ có hạn, để các in-flight requests hoàn tất theo deadline.
8. Thu hồi/loại bỏ cert cũ khi cutover đã được xác minh, cập nhật monitoring.
9. Dọn private key/material cũ theo data retention và bảo mật.
10. Kiểm thử rollback về identity được đối tác tin trong overlap window nếu có.

### 20.1. Vì sao overwrite file chưa đủ?

- `SSLContext` đã được khởi tạo từ `KeyManager[]` có thể giữ key material đã load.
- Pool đang giữ TLS connections đã handshake.
- TLS session caching/resumption có thể không trao đổi cert theo cách bạn kỳ vọng.
- Native SSL provider có lifecycle riêng.
- Spring Boot SSL bundle reload support không đồng nghĩa **mọi outbound connectors** sẽ tự rebuild.

Không đưa hai private keys vào keystore rồi phó mặc chọn alias theo thứ tự may rủi. Đặt alias/policy rõ và test rotation trên backend thật.

### 20.2. Revocation không đồng nghĩa cắt ngay mọi connection

Một certificate bị revoke có thể ngăn **handshakes mới** nếu server có revocation checking phù hợp, nhưng các TLS connections **đã xác thực** có thể tiếp tục hoạt động tới khi đóng hoặc server có thêm cơ chế cưỡng bức. Đừng coi xóa file private key local là bảo đảm identity đã bị thu hồi ở mọi nơi; cần phối hợp CA, server session policy, gateway và connection draining.

### 20.3. HSM/PKCS#11

Khi private key không được export:

- Dùng JSSE provider/`KeyStore.getInstance("PKCS11")` với config/slot/credentials phù hợp.
- `KeyManagerFactory` có thể được khởi tạo từ provider-backed key material.
- Chọn certificate/alias tuân theo HSM provider, policy ký và concurrency.
- Kiểm tra startup, secret rotation, token unplug/slot failover và shutdown.
- Không export private key ra PEM chỉ để dùng ví dụ mTLS đơn giản hơn.

Cần test với crypto provider/FIPS mode thực tế vì không phải mọi JDK/native SSL combination hỗ trợ cùng APIs hoặc algorithms.

## 21. Timeout và retry khi TLS handshake lỗi

TLS handshake có thể thất bại **trước HTTP status**, nhưng không phải lỗi nào cũng tạm thời.

| Tình huống | Đặc điểm | Retry? |
|---|---|---|
| Sai trust CA | `PKIX path building failed` hoặc tương đương | Không; sửa trust policy/cert |
| Hostname mismatch | SAN không khớp URI host | Không; sửa hostname/cert |
| Client private key password sai | Khởi tạo KeyManager lỗi | Không; sửa secret/config |
| Client cert expired/unauthorized | Server reject certificate | Không retry nguyên trạng |
| TLS version/sig algorithm mismatch | `handshake_failure` hoặc `protocol_version` | Không hạ bảo mật tùy tiện |
| Proxy CONNECT bị 407 | Proxy authentication | Xử lý proxy credential, không nhầm mTLS |
| Connect timeout | Chưa thiết lập TCP | Có thể transient; bounded retry |
| Network reset giữa handshake | Chưa chắc lỗi vĩnh viễn | Có thể retry ít lần với deadline |
| Resource Server 401/403 sau mTLS | HTTP-level auth/authorization | Xử lý OAuth/policy riêng |
| Resource Server 503 sau mTLS | Upstream overload | Bounded HTTP retry nếu operation an toàn |

**Không** catch `SSLHandshakeException` rồi tự động tạo `SSLContext` trust-all để thử lại. Điều đó chuyển một cảnh báo tấn công/cấu hình thành kết nối không xác thực.

### 21.1. Handshake timeout khác connect timeout

TCP `connectTimeout` chỉ bảo vệ thiết lập TCP connection. TLS handshake cần deadline/timeout của TLS transport: Reactor Netty có handshake timeout config; Apache/OkHttp/JDK có các chính sách I/O/request/call timeout tương ứng với semantics từng backend.

Một overall business deadline phải bao gồm cả pool acquire, TCP connect, proxy CONNECT, TLS handshake, HTTP response, body decode và retry. Đừng cộng các timeout độc lập rồi coi đó là SLA được bảo đảm.

### 21.2. HTTP POST sau TLS handshake

Nếu lỗi xảy ra **trước khi gửi request bytes**, retry attempt có thể ít rủi ro side effect hơn. Nhưng từ một exception wrapper chung không luôn biết chính xác đã gửi bao nhiêu bytes. Với POST/PATCH cần idempotency key, body replayability và reconciliation khi outcome không chắc chắn. mTLS chỉ xác thực connection, không tạo tính idempotent cho lệnh nghiệp vụ.

## 22. Quan sát TLS mà không làm lộ credentials

Metrics/logs hữu ích:

| Tín hiệu | Câu hỏi trả lời |
|---|---|
| TLS handshake attempts/failures | Chứng thư/trust có đang lỗi? |
| Handshake latency p50/p95/p99 | AS/proxy/TLS bottleneck ở đâu? |
| TLS version/cipher/ALPN | Hai bên thương lượng như thế nào? |
| SNI/target hostname thuộc allowlist | Đúng endpoint không? |
| Client cert expiry days remaining | Sắp cần rotation? |
| Client cert fingerprint **được kiểm soát** | Đúng identity version? |
| Alias selected (test/diagnostic only) | KeyManager có chọn alias dự định không? |
| Proxy CONNECT status và latency | Proxy có chặn trước TLS không? |
| Pool active/idle/pending | Connection reuse hay bão hòa? |
| HTTP response status và timeout phase | Lỗi nằm ở TLS hay HTTP? |
| Rotation rollout state | Pod nào đang dùng cert cũ/mới? |
| TLS session/connection churn | Handshake storms khi pool tái tạo? |

Không ghi private keys, passwords, bearer tokens hoặc toàn bộ TLS debug transcript vào centralized logs. Certificate subject/SAN có thể chứa tenant/workload identity nhạy cảm; fingerprint tuy public-derived nhưng vẫn có thể dùng liên kết hệ thống, nên chỉ xuất hiện ở scope log/metric cho phép.

### 22.1. JSSE debug trong môi trường hạn chế

Khi cần điều tra JDK JSSE có thể bật:

```text
-Djavax.net.debug=ssl,handshake,keymanager,trustmanager
```

Chỉ dùng trong **test/staging có kiểm soát**, có thời hạn và chính sách redaction, vì output có thể chứa certificate identities, handshake metadata và nhiều thông tin nhạy cảm. Không bật `javax.net.debug=all` rộng trong production.

### 22.2. Không đưa raw alias/subject vào high-cardinality metrics

Nên dùng các nhãn hữu hạn như `upstream=partner-a`, `error_type=unknown_ca`, `cert_generation=current`, `transport=reactor-netty` thay vì raw Subject DN/SAN/URI/private hostname phát sinh tùy ý. Cần correlation ID/trace span ở tầng application nhưng không gắn token/password.

## 23. Phân loại lỗi: đọc đúng phía từ chối

| Dấu hiệu | Khả năng cao | Bước kiểm tra |
|---|---|---|
| `UnrecoverableKeyException` khi startup | Sai private-key password hoặc key entry hỏng | Kiểm tra keystore vs key password và entry |
| `Keystore was tampered with, or password was incorrect` | Store password/format/path không đúng | Kiểm tra file, format, secret mount |
| `PKIX path building failed` phía client | Client không tin server chain | Truststore, intermediate, CA, SNI |
| `No subject alternative DNS name matching` | Hostname mismatch server certificate | URI hostname, DNS/SAN, proxy |
| `Received fatal alert: unknown_ca` | Peer không tin chain của phía đã trình cert | Xác định từ server/client logs và chain nào |
| `Received fatal alert: bad_certificate` | Peer reject cert hoặc chain/policy | Alias, issuer, EKU, expiry, mapping |
| `certificate_required` hoặc client cert missing | Client không trình cert được | Server CertificateRequest, KeyManager selection |
| `handshake_failure` | Tổng quát: version/cipher/key/cert | TLS provider debug, policy/cert details |
| Proxy `407` | Proxy yêu cầu xác thực | Proxy credentials/CONNECT, không sửa truststore bừa |
| HTTPS HTTP `401/403` | TLS đã qua, HTTP auth/authorization lỗi | Bearer/scope/permissions |
| Lỗi chỉ khi đổi sang HTTP/2 | Pool/ALPN/SSLEngine/provider khác | Test mTLS engine alias + HTTP/2 |
| Chỉ lỗi sau rotation | Connection cũ/mới và cert version lẫn nhau | Rollout/pool drain/peer allowlist |

**Lưu ý quan trọng:** một alert TLS `unknown_ca` hoặc `bad_certificate` có thể liên quan certificate **của client hay server** tùy bên phát alert. Không chỉ nhìn exception string từ một phía rồi sửa truststore ở phía ngược lại. Kết hợp timestamp của server handshake logs và certificate fingerprint (được phép log) để xác định.

## 24. Ví dụ tình huống thực tế

### 24.1. Hai đối tác, một keystore, sai alias

**Triệu chứng:** Partner A nhận request; Partner B từ chối với `bad_certificate`. JVM có hai `PrivateKeyEntry` đúng.

**Chẩn đoán:** Partner B chỉ chấp nhận CA-B nhưng KeyManager có thể chọn alias CA-A hoặc B certificate chain không khớp yêu cầu. Kiểm tra `chooseEngineClientAlias`/`chooseClientAlias`, acceptable issuers, EKU và server-side fingerprint.

**Giải pháp:** tách hai SSL bundles/clients, set alias rõ. Nếu dùng custom KeyManager, kiểm tra tập candidates theo key type/issuers và test với đúng TLS provider.

### 24.2. RestClient hoạt động, WebClient không trình cert

**Triệu chứng:** Apache-backed RestClient qua SSLContext hoạt động; cùng JVM chuyển sang Reactor Netty WebClient bị `certificate_required`.

**Chẩn đoán:** Netty `SSLEngine` path không dùng cùng `KeyManager`, hoặc wrapper chỉ override `chooseClientAlias` mà không override `chooseEngineClientAlias`; cũng có thể connector bị `WebClientSsl.apply` thay thế.

**Giải pháp:** kiểm tra WebClient connector, `SslContextBuilder.keyManager`, custom extended key manager và provider. Test server quan sát leaf certificate thực sự được trình.

### 24.3. Qua CONNECT proxy thì chạy, qua inspection proxy thì lỗi

**Triệu chứng:** Direct mTLS và HTTP CONNECT tunnel hoạt động; khi proxy chấm dứt TLS thì upstream báo thiếu client identity.

**Chẩn đoán:** Java client chỉ xác thực tới proxy; partner nhìn thấy identity của proxy hoặc không thấy cert client end-to-end.

**Giải pháp:** network/security team cấu hình pass-through hoặc thiết kế delegated identity chính thức; không forward một header cert không được xác thực.

### 24.4. Cert mới được mount nhưng đối tác vẫn thấy cert cũ

**Triệu chứng:** Secret mount chứa cert mới; partner log cho biết peer certificate serial cũ.

**Chẩn đoán:** HTTP pool đang reuse TLS sessions hoặc SSLContext đã load key material cũ.

**Giải pháp:** new SSLContext/SSL bundle application, new client/pool, drain old connections, kiểm tra session resumption và mTLS handshake mới. Không chỉ restart một bean configuration rồi mặc định toàn bộ sockets đổi cert.

### 24.5. Tăng connect timeout không sửa handshake failure

**Triệu chứng:** Server trả alert `unknown_ca` tức thì; dev tăng connect timeout từ 1s lên 30s.

**Chẩn đoán:** Lỗi trust/identity là **deterministic validation failure**, không phải chờ TCP.

**Giải pháp:** kiểm tra certificate chain hai phía, alias, trust anchor và CA allowlist. Không retry lặp cùng cert không hợp lệ.

## 25. Kiểm thử mTLS phải dùng TLS server thật

Unit test `SSLContext != null` chỉ chứng minh khởi tạo context, **không** chứng minh server nhận đúng client certificate.

### 25.1. Test harness cần có

- Test CA riêng cho **server** và **client** (có thể hai CA khác nhau).
- Server leaf certificate với **DNS SAN khớp hostname** test.
- Server TLS truststore chỉ tin client CA phù hợp.
- Client keystore chứa ít nhất 2 aliases từ client CAs khác nhau.
- Client truststore chỉ tin test server CA.
- Server yêu cầu `needClientAuth=true`, không chỉ `wantClientAuth=true`.
- Endpoint HTTPS có thể đọc `SSLSession.getPeerCertificates()`, ghi subject/serial/fingerprint trong fixture test.
- HTTP client thực được cấu hình bằng RestClient/Netty/JDK/OkHttp theo lựa chọn bài.
- Fixture tách biệt production PKI và không commit private keys production.

### 25.2. Java HttpsServer yêu cầu client certificate

Ví dụ skeleton trong test Java 17, lược bỏ phần tạo CA/keystores:

```java
HttpsServer server = HttpsServer.create(
    new InetSocketAddress("localhost", 0), 0);

server.setHttpsConfigurator(new HttpsConfigurator(serverSslContext) {
    @Override
    public void configure(HttpsParameters params) {
        SSLParameters sslParams =
            getSSLContext().getDefaultSSLParameters();
        sslParams.setNeedClientAuth(true);
        params.setSSLParameters(sslParams);
    }
});

server.createContext("/identity", exchange -> {
    HttpsExchange https = (HttpsExchange) exchange;
    Certificate[] peerCerts =
        https.getSSLSession().getPeerCertificates();

    X509Certificate leaf = (X509Certificate) peerCerts[0];
    String subject = leaf.getSubjectX500Principal().getName();

    byte[] body = subject.getBytes(StandardCharsets.UTF_8);
    exchange.getResponseHeaders().set(
        "Content-Type", "text/plain; charset=utf-8");
    exchange.sendResponseHeaders(200, body.length);
    try (OutputStream out = exchange.getResponseBody()) {
        out.write(body);
    }
});

server.start();
```

`serverSslContext` phải chứa **server private key/certificate** và TrustManager tin **client CA**. Đoạn này dùng test fixture, cần imports `com.sun.net.httpserver.*`, certificate types, server close/shutdown, helper tạo keys và assertions. Đừng dùng self-signed wildcard certificates tùy tiện ngoài môi trường test.

### 25.3. Các assertions quan trọng

1. Client A trình đúng certificate subject/fingerprint A khi gọi endpoint yêu cầu CA-A.
2. Client B trình đúng B; dùng B cert gọi server chỉ tin A phải thất bại **trước HTTP response**.
3. Một client không có KeyManager/private key phải fail khi server `needClientAuth`.
4. Client có cert hợp lệ nhưng truststore **không tin server** phải fail với chain validation.
5. Hostname mismatch phải fail dù CA hợp lệ.
6. TLS 1.2 và TLS 1.3 (nếu được hỗ trợ) phải có outcome theo policy.
7. SSLEngine/Netty path và SSLSocket/classic path phải chọn đúng alias.
8. Proxy CONNECT passthrough vẫn cho server thấy correct client cert.
9. TLS-terminating proxy không được giả làm end-to-end mTLS.
10. Rotation phải chuyển sang cert mới khi new client/pool thực hiện handshake, các connections cũ được drain.
11. HTTP status 403 sau TLS success **không** bị phân loại nhầm handshake failure.
12. Không log private key/token trong bất kỳ test failure output nào.

### 25.4. Test alias selection độc lập

Với `FixedAliasKeyManager`, giả lập delegate `X509ExtendedKeyManager` có danh sách aliases theo key types/issuers:

| Server request | Alias target | Kết quả mong đợi |
|---|---|---|
| RSA, CA-A | RSA client A/CA-A | `chooseClientAlias` trả A |
| EC, CA-B | RSA client A/CA-A | Trả `null` |
| RSA, CA-B | RSA client A/CA-A | Trả `null` |
| RSA, issuers null | RSA client A | Có thể trả A nếu delegate cho phép |
| SSLEngine path | Alias A | `chooseEngineClientAlias` chạy đúng |
| Keystore không có target | Alias không tồn tại | Trả `null` và test fail có lý do |

Đây là unit test cho selection policy, không thay được TLS integration test vì signature schemes/provider có thể ràng buộc thêm ngoài `getClientAliases`.

## 26. Quy trình chẩn đoán một lỗi mTLS từ đầu đến cuối

Khi production báo `SSLHandshakeException`, hãy xử lý theo thứ tự giảm nhiễu thay vì thử thay mọi cấu hình cùng lúc.

### Bước 1 — Xác nhận chính xác route và TLS terminator

- URL có đúng `https://hostname:port` không?
- Request chạy direct, qua HTTP CONNECT proxy, HTTPS proxy hay corporate TLS inspection?
- Partner xác thực certificate ngay tại origin hay tại gateway/ingress?
- SNI là hostname nào? Có reverse proxy/load balancer chọn virtual host đúng không?
- Có sự khác biệt giữa dev, staging, production DNS, CA bundle và proxy không?

Một CONNECT proxy bị lỗi 407 **trước** TLS handshake có thể khiến người vận hành tưởng partner không chấp nhận certificate, trong khi client chưa từng tiếp xúc endpoint TLS của partner.

### Bước 2 — Kiểm tra identity store ngoại tuyến

Dùng `keytool -list -v` với PKCS#12 được mount:

- Có `PrivateKeyEntry` đúng alias không?
- Chứng thư còn hiệu lực theo UTC không?
- Client leaf cert có EKU `clientAuth` theo contract không?
- Chain có đúng intermediate CA/issuer không?
- Private key password khác store password không?
- File có bị thay đổi/quyền file khác giữa container và host không?
- Ứng dụng thực sự dùng đúng secret path của pod hiện tại không?

Không dump `client.key` và không đưa keystore password lên command line để chữa lỗi nhanh.

### Bước 3 — Kiểm tra trust theo chiều client → server

- Server certificate có SAN trùng hostname trong URI không?
- Truststore của Java client có đúng root/intermediate CA không?
- `TrustManagerFactory` dùng partner truststore hay JVM default?
- SNI/ALPN/TLS provider chọn server certificate có khác dự định không?
- Có interception proxy khiến client nhìn thấy enterprise CA cert không?

Nếu `PKIX path building failed` **trên client**, đừng vội sửa server truststore cho client certificate; thông thường client đang không tin **server certificate** mà nó vừa thấy.

### Bước 4 — Kiểm tra chiều server → client

- Server có gửi `CertificateRequest` không, ở TLS endpoint nào?
- Client KeyManager chọn alias nào, nếu có?
- Server công bố acceptable CAs/signature schemes nào?
- Server nhận đúng leaf client certificate nào?
- Server có trust CA của client, cho phép subject/SAN/workload identity, và không từ chối vì EKU/expiry không?

Nếu partner nói “không thấy client cert”, phải xác định code có cấu hình `KeyManagerFactory` vào đúng SSLContext/Netty SslContext hay không; thêm partner CA vào **truststore client** không tạo ra private key.

### Bước 5 — Test với công cụ độc lập, không đánh đổi bảo mật

Trong **môi trường test được cho phép**, một OpenSSL client có thể kiểm tra endpoint:

```bash
openssl s_client \
  -connect partner.example.invalid:443 \
  -servername partner.example.invalid \
  -cert client.crt \
  -key client.key \
  -CAfile partner-server-ca.pem \
  -verify_hostname partner.example.invalid \
  -verify_return_error
```

Đây là phép thử TLS handshake với PEM material, **không mô phỏng chính xác KeyManager/alias selection của JVM**. Cần đảm bảo chain client được cung cấp đúng nếu có intermediates, key file được bảo vệ và không chạy công cụ này với credentials production ở máy thiếu tin cậy.

Nếu OpenSSL thành công nhưng JDK client thất bại, tập trung vào Java keystore, alias selection, JSSE provider, SSLContext binding, proxy config và hostname/SNI thay vì đổ lỗi CA mà không có bằng chứng.

### Bước 6 — Đo lại khi đã sửa

Khi mTLS thành công, xác nhận thêm HTTP status/authorization, pool/acquire time, response latency và retry behaviors. TLS thành công **không tự đảm bảo** JSON response hợp lệ, HTTP 200 hoặc quyền nghiệp vụ.

## 27. Kiến trúc mTLS cho nhiều đối tác trong một dịch vụ

### 27.1. Sơ đồ đề xuất

```mermaid
flowchart TD
    A["Integration service"] --> B["Partner A adapter"]
    A --> C["Partner B adapter"]
    B --> D["RestClient A + pool A"]
    C --> E["WebClient B + pool B"]
    D --> F["SSL bundle A: alias A + trust A"]
    E --> G["SSL bundle B: alias B + trust B"]
    F --> H["Partner A TLS endpoint"]
    G --> I["Partner B TLS endpoint"]
    J["Secret manager + PKI"] --> F
    J --> G
    K["Metrics + rotation coordinator"] -. "Observe/drain" .-> D
    K -. "Observe/drain" .-> E
```

Các adapter có trách nhiệm:

- **Base URL/allowlist:** không cho user chọn arbitrary TLS peer.
- **Certificate scope:** một mTLS identity đúng đối tác và quyền.
- **Transport:** TLS, proxy, pool, acquire/connect/handshake/read timeout.
- **HTTP semantics:** method, URI, header, response, idempotency và retry.
- **Observability:** phân biệt handshake failure với HTTP 401/403/429/5xx.
- **Lifecycle:** rebuild/rotate SSLContext + pool, drain connections, release response bodies.
- **Security:** không dùng cùng client identity cho các tenants/upstreams trái policy.

Một certificate có thể được chia sẻ giữa nhiều logical APIs **chỉ khi** đó là identity scope đã được PKI/đối tác phê duyệt; không chia sẻ vì “tiết kiệm một keystore”.

### 27.2. Những giới hạn còn tồn tại khi mTLS thành công

mTLS xác thực TLS peer/workload; nó không thay:

- OAuth2 bearer token hoặc API authorization.
- Bulkhead, concurrency quota, rate limiter hoặc retry budget.
- HTTP connection pooling/timeout/cancellation.
- Content-Type, JSON schema validation hoặc error decoder.
- Certificate revocation/session termination khi lộ private key.
- Chống SSRF/redirect sang host ngoài trust boundary.

### 27.3. Fail closed và rollback

Nếu một identity mới chưa được partner chấp nhận, nên **ngừng gửi sai identity** và chuyển về identity cũ còn hợp lệ trong overlap window đã được phê duyệt. Không fallback sang client certificate với quyền rộng hơn hoặc tắt TLS verification. Nếu private key bị compromise, phải phối hợp CA revoke, gateway policy và đóng kết nối hiện có; không chỉ “thay alias” trên client.

## 28. Những hiểu lầm phổ biến

1. **“Keystore và truststore là cùng một việc.”** Sai: client identity và server trust khác nhau.
2. **“File certificate .crt đủ để mTLS.”** Sai: phải có matching private key.
3. **“Import client cert vào client truststore thì partner tin mình.”** Sai: server phải tin client certificate.
4. **“Alias trong PKCS#12 được gửi lên server.”** Sai: server thấy cert chain/proof, không thấy tên alias.
5. **“PrivateKeyEntry nào được thêm trước sẽ được chọn.”** Không có bảo đảm đó.
6. **“Chọn alias đúng thì handshake chắc chắn thành công.”** Không: còn issuer, signature, EKU, trust, hostname và policy.
7. **“SNI là client certificate alias.”** Sai: SNI cho server virtual-host selection.
8. **“Hostname verification là một phần tùy chọn vì đã có truststore.”** Sai: xác thực server hostname là bắt buộc.
9. **“Một SSLContext dùng truststore private CA tự tin luôn cả public CA roots.”** Không: thường thay thế trust anchors.
10. **“Trust-all chỉ nguy hiểm trên production, dùng vào staging để sửa cũng không sao.”** Nó che lỗi PKI; tránh và cấu hình test CA đúng.
11. **“`javax.net.ssl.keyStore` là per HTTP client.”** Sai: cấu hình JVM/system có thể ảnh hưởng nhiều clients.
12. **“RestClientSsl áp sau custom request factory vẫn giữ nguyên factory.”** Không bảo đảm: Boot có thể thay request factory.
13. **“WebClientSsl áp vào custom ReactorClientHttpConnector không ảnh hưởng connector.”** Không bảo đảm: có thể thay connector.
14. **“SSLContext Java có thể đưa nguyên vào mọi Netty SSL API.”** Không: Netty có `SslContext`/builder và provider riêng.
15. **“Chỉ cần override chooseClientAlias là đủ cho Netty.”** Không: `SSLEngine` cần `chooseEngineClientAlias`.
16. **“HTTP/2 stream mới sẽ tự chọn client cert mới.”** Sai: streams dùng TLS connection identity đang có.
17. **“Overwrite file .p12 đổi ngay cert trên mọi existing connections.”** Sai: context/pool/session lifecycle.
18. **“Proxy CONNECT luôn terminate TLS.”** Không: CONNECT tunnel thông thường chuyển bytes.
19. **“Proxy TLS inspection giữ nguyên mTLS end-to-end.”** Thường không; có hai TLS hops và identity mới.
20. **“Header X-Client-Cert là bằng chứng sở hữu private key.”** Không nếu không qua một trusted gateway boundary.
21. **“HTTP 403 nghĩa là TLS handshake lỗi.”** Không: 403 là HTTP layer sau khi kết nối.
22. **“bad_certificate chỉ có thể do client truststore.”** Không: peer có thể đang từ chối cert client.
23. **“Tăng TCP connect timeout sẽ sửa unknown_ca.”** Không: trust failure là lỗi xác thực.
24. **“mTLS giúp POST retry an toàn.”** Không: idempotency độc lập.
25. **“Cert đã bị revoke thì mọi socket cũ tự ngắt tức thì.”** Không bảo đảm.
26. **“Dùng HSM thì không phải kiểm tra alias/provider.”** Vẫn cần selection, signature, slot/PKCS#11 tests.

## 29. Checklist mTLS trước production

- [ ] Xác định đúng TLS terminator: origin, CONNECT proxy, inspection gateway hay service mesh.
- [ ] Có sơ đồ client/server trust boundaries và private key owner.
- [ ] PKCS#12/JKS/PEM material từ CA/PKI được phê duyệt, không dùng key tùy tiện.
- [ ] Identity store có `PrivateKeyEntry`, matching private key, chain đầy đủ.
- [ ] Client cert đúng subject/SAN, EKU, KeyUsage, validity, issuer và policy partner.
- [ ] Truststore client có CA server đúng, được xác minh fingerprint ngoài băng.
- [ ] Hostname verification và SNI vẫn đúng, không dùng trust-all/NoopHostnameVerifier.
- [ ] Chọn alias tường minh nếu keystore chứa nhiều identities.
- [ ] Với async JSSE, custom KeyManager hỗ trợ `chooseEngineClientAlias`.
- [ ] Đã test server acceptable CAs, RSA/EC/signature schemes và TLS versions.
- [ ] Chọn separate SSLContext/HTTP client/pool theo từng upstream identity khi phù hợp.
- [ ] Spring Boot SSL bundle được áp vào đúng outbound RestClient/WebClient, không chỉ `server.ssl`.
- [ ] Apply SSL bundle không vô tình ghi đè proxy/pool/timeout/connector custom.
- [ ] Apache HC5 và Reactor Netty dùng đúng API/version của BOM.
- [ ] Có TLS/proxy handshake timeout và business deadline; không retry deterministic certificate failures.
- [ ] Bật redirects theo allowlist, không chuyển identity/token qua host lạ.
- [ ] Client cert/private keys, passwords và truststores được mount/quản lý với least privilege.
- [ ] HSM/PKCS#11 được kiểm tra provider/capacity khi có.
- [ ] Có dashboard NotAfter, handshake errors, cert generation và pool state.
- [ ] Có rotation overlap window, rollout new SSLContext + pool, drain old connections.
- [ ] Có quy trình revocation, incident response và không giữ old connections vô hạn.
- [ ] Test mTLS thành công và thất bại với **TLS server thật**, `needClientAuth=true`.
- [ ] Test wrong alias, missing private key, CA mismatch, hostname mismatch, expired cert.
- [ ] Test HTTP/2 multiplexing, proxy CONNECT, TLS termination và rotation.
- [ ] Không log secret, private key, bearer token hay full handshake debug ở production.
- [ ] Sau mTLS, vẫn kiểm tra HTTP authorization, retries/idempotency và response body lifecycle.

## 30. Câu hỏi tự kiểm tra

1. mTLS khác HTTPS thông thường ở các bước handshake nào?
2. Một PKCS#12 chứa leaf client certificate nhưng không có private key có đủ không?
3. `PrivateKeyEntry` khác `trustedCertEntry` thế nào?
4. Vì sao server không thấy tên alias của keystore?
5. Cần kiểm tra EKU `clientAuth`, SAN, validity và chain ở đâu?
6. `KeyManagerFactory` và `TrustManagerFactory` chịu trách nhiệm gì?
7. Vì sao khởi tạo `TrustManagerFactory` bằng custom truststore có thể làm mất default public roots?
8. Chọn client certificate theo acceptable issuers/key types có nghĩa gì?
9. Tại sao custom KeyManager phải override cả socket và engine client selection?
10. Một SSLContext có cert A và B nhưng server B chỉ chấp nhận CA-B; cách nào giảm lựa chọn sai?
11. Spring Boot `spring.ssl.bundle.jks.partner-a.key.alias` giải quyết vấn đề gì?
12. `RestClientSsl.fromBundle` có thể tác động gì tới custom request factory?
13. `WebClientSsl.fromBundle` có thể ảnh hưởng gì tới custom Connector?
14. JDK HttpClient nhận SSLContext bằng API nào?
15. Netty dùng Java SSLContext nguyên bản hay Netty SslContextBuilder?
16. Apache HttpClient 5.5+ có builder nào dùng cho classic TLS strategy?
17. SNI khác client alias selection ở đâu?
18. HTTP CONNECT proxy có terminate TLS end-to-end theo mặc định không?
19. Corporate TLS inspection thay đổi mTLS trust boundary ra sao?
20. Vì sao không thể thay cert của một HTTP/2 stream mà giữ TLS connection cũ?
21. Nếu certificate mới đã ở secret mount nhưng server thấy serial cũ, kiểm tra gì?
22. `PKIX path building failed` phía Java client thường ám chỉ phía nào không được tin?
23. Vì sao HTTP 403 sau mTLS không phải lỗi certificate handshake?
24. Với TLS alert `bad_certificate`, cần thêm logs/metadata nào để xác định nguyên nhân?
25. Tại sao private-key compromise cần revocation và connection draining, không chỉ đổi file?
26. Thiết kế test với hai CAs và hai client certificates để chứng minh đúng alias được trình.
27. Hãy đề xuất một cấu hình cho 3 partner có các CA/identity/proxy khác nhau.
28. Hãy viết quy trình rotation cert không downtime, gồm overlap, reload và xác nhận handshake.
29. Vì sao retry POST vẫn đòi idempotency ngay cả khi client mTLS đã thành công?
30. Bạn sẽ đặt metric nào để phát hiện cert expiry, handshake storms và lỗi CONNECT proxy?

## 31. Tài liệu tham khảo chính thức

- **Oracle Java 17 — JSSE Reference Guide:** SSLContext, KeyManager/TrustManager, X509ExtendedKeyManager và TLS debug. https://docs.oracle.com/en/java/javase/17/security/java-secure-socket-extension-jsse-reference-guide.html
- **Java SE 17 — KeyManagerFactory Javadoc:** khởi tạo key managers từ keystore/private key. https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/net/ssl/KeyManagerFactory.html
- **Java SE 17 — TrustManagerFactory Javadoc:** trust material và JSSE defaults. https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/net/ssl/TrustManagerFactory.html
- **Java SE 17 — X509ExtendedKeyManager Javadoc:** `chooseEngineClientAlias` và `chooseClientAlias`. https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/net/ssl/X509ExtendedKeyManager.html
- **Java SE 17 — KeyStore Javadoc:** PKCS12, `PrivateKeyEntry` và `trustedCertEntry`. https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/KeyStore.html
- **Java SE 17 — keytool manual:** inspect/import keys/certificates. https://docs.oracle.com/en/java/javase/17/docs/specs/man/keytool.html
- **OpenSSL 3 — pkcs12:** export/import PKCS#12. https://docs.openssl.org/3.0/man1/openssl-pkcs12/
- **OpenSSL 3 — s_client:** TLS client handshake diagnostics. https://docs.openssl.org/3.0/man1/openssl-s_client/
- **Spring Boot 3.5 — SSL bundles:** named JKS/PKCS12/PEM bundles, key aliases, manager/trust material. https://docs.spring.io/spring-boot/3.5/reference/features/ssl.html
- **Spring Boot 3.5 — Calling REST Services:** RestClient SSL and request factory configuration. https://docs.spring.io/spring-boot/3.5/reference/io/rest-client.html
- **Spring Boot 3.5 — RestClientSsl API:** áp bundle có thể thay request factory. https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/autoconfigure/web/client/RestClientSsl.html
- **Spring Boot 3.5 — WebClientSsl API:** áp bundle có thể thay connector. https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/autoconfigure/web/reactive/function/client/WebClientSsl.html
- **Apache HttpClient 5.6 — Migration to classic APIs:** `ClientTlsStrategyBuilder`, pooling và TLS settings. https://hc.apache.org/httpcomponents-client-5.6.x/migration-guide/migration-to-classic.html
- **Apache HttpClient 5.6 — ClientTlsStrategyBuilder API:** `setSslContext`, `buildClassic`. https://hc.apache.org/httpcomponents-client-5.6.x/current/httpclient5/apidocs/org/apache/hc/client5/http/ssl/ClientTlsStrategyBuilder.html
- **Reactor Netty — HTTP Client Reference:** SSL, SNI, pooling, proxy và timeouts. https://projectreactor.io/docs/netty/release/reference/http-client.html
- **Netty 4.1 — SslContextBuilder:** `forClient`, `keyManager`, `trustManager`, providers. https://netty.io/4.1/api/io/netty/handler/ssl/SslContextBuilder.html
- **RFC 8446 — TLS 1.3:** CertificateRequest, client certificate selection và handshake. https://www.rfc-editor.org/rfc/rfc8446
- **RFC 5280 — PKIX X.509 Certificate/CRL Profile:** KeyUsage, EKU `clientAuth`, chain validation. https://www.rfc-editor.org/rfc/rfc5280
- **RFC 9110 — HTTP Semantics:** CONNECT tunneling, HTTP requests/responses, proxies. https://www.rfc-editor.org/rfc/rfc9110
- **RFC 9113 — HTTP/2:** multiplexing và stream lifecycle. https://www.rfc-editor.org/rfc/rfc9113

**Ghi nhớ:** mTLS client cần **private key + certificate chain trong keystore** để chứng minh danh tính và **trust anchors trong truststore** để xác minh server. `KeyManager` quyết định **client alias khi TLS handshake**, không phải HTTP header; `X509ExtendedKeyManager` cần xử lý cả `SSLSocket` và `SSLEngine`. Với nhiều đối tác, ưu tiên **client/SSL bundle riêng cho từng trust boundary**, kiểm soát SNI/proxy, xoay vòng context và pool đúng lifecycle, không bao giờ tắt certificate/hostname verification để né lỗi cấu hình.
