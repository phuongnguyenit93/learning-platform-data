# Vô hiệu hóa TLS cipher suite bằng pattern trong `jdk.tls.disabledAlgorithms`

> **Chương: Cấu hình bảo mật JDK 24.** Từ **JDK 24**, thay đổi **JDK-8341964 — Mechanism to Disable TLS Cipher Suites by Pattern Matching** cho phép dùng ký tự đại diện `*` trong **tên TLS cipher suite bắt đầu bằng `TLS_`** tại security property `jdk.tls.disabledAlgorithms` của **SunJSSE**. Chẳng hạn `TLS_RSA_*` chặn toàn bộ nhóm TLS cipher suite sử dụng **RSA key exchange tĩnh**; cũng từ JDK 24, các suite `TLS_RSA_*` được **vô hiệu hóa mặc định** theo **JDK-8245545**, vì không có *forward secrecy*. Đây là cải tiến **cấu hình triển khai JSSE**, không phải Java language preview, không cần `--enable-preview`. Tại **29/11/2026**, cơ chế pattern vẫn xuất hiện trong tài liệu **JDK 25 LTS và JDK 27**; khi triển khai dài hạn nên chọn JDK/vendor còn cập nhật bảo mật, đồng thời **kiểm tra cấu hình thực tế của bản build** thay vì sao chép nguyên một danh sách cipher từ Java 24.

## 1. Vì sao phải vô hiệu hóa theo pattern?

Trong TLS, **cipher suite** là tên của một tập thuật toán được dùng theo quy định của phiên bản giao thức. Chẳng hạn:

- `TLS_RSA_WITH_AES_128_GCM_SHA256` — tên suite TLS 1.2 dùng **RSA key exchange tĩnh** và AES-GCM.
- `TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256` — tên suite TLS 1.2 dùng **ephemeral ECDHE key exchange** với RSA authentication; **khác** `TLS_RSA_*`.
- `TLS_AES_128_GCM_SHA256` — tên suite của **TLS 1.3**, không chứa key exchange hoặc chữ ký trong tên suite như TLS 1.2.

Khi cần loại một **nhóm** suite, việc liệt kê từng tên dễ thiếu trường hợp và khó bảo trì. Trước cơ chế mới, một security property như `RSA` lại có thể cấm **quá rộng**, ảnh hưởng cả những cấu phần RSA khác mà ứng dụng vẫn cần. Pattern giúp cấm **đúng các tên suite** có chung tiền tố hoặc phân đoạn.

Ví dụ: `TLS_RSA_*` không đồng nghĩa cấm mọi dạng RSA trong TLS. Cụ thể:

| Tên cipher suite | Khớp `TLS_RSA_*`? | Lý do |
| --- | --- | --- |
| `TLS_RSA_WITH_AES_128_GCM_SHA256` | **Có** | Bắt đầu bằng `TLS_RSA_` |
| `TLS_RSA_WITH_AES_256_CBC_SHA256` | **Có** | Bắt đầu bằng `TLS_RSA_` |
| `TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256` | **Không** | Bắt đầu bằng `TLS_ECDHE_`; RSA ở đây là cơ chế xác thực |
| `TLS_ECDHE_ECDSA_WITH_AES_128_GCM_SHA256` | **Không** | Không khớp tiền tố `TLS_RSA_` |
| `TLS_AES_128_GCM_SHA256` | **Không** | TLS 1.3 suite không có phần `RSA_` ở vị trí đó |

**Mấu chốt:** `TLS_RSA_*` loại nhóm **static RSA key exchange**; nó **không loại tất cả TLS sessions sử dụng RSA certificate**, và cũng **không phải một chính sách vô hiệu hóa toàn bộ RSA trong Java**.

## 2. Phạm vi và hành vi của security property

`jdk.tls.disabledAlgorithms` là **security property** cấu hình các ràng buộc thuật toán đối với đàm phán **TLS/DTLS trong SunJSSE**. Giá trị mặc định được khai báo trong:

```text
<JAVA_HOME>/conf/security/java.security
```

Từ Java 9, đây là vị trí chuẩn trong JDK thông dụng; các vendor có thể áp dụng chính sách/patch riêng. Property có thể chứa **nhiều loại điều kiện** chứ không chỉ cipher suite patterns:

```properties
# Ví dụ mang tính cấu trúc, KHÔNG thay nguyên giá trị của JDK hiện tại:
jdk.tls.disabledAlgorithms=SSLv3, TLSv1, TLSv1.1, \
    RC4, DES, DH keySize < 1024, EC keySize < 224, TLS_RSA_*
```

Chú thích trên **không phải cấu hình hoàn chỉnh an toàn để copy-paste**: bản JDK thực tế có thể cấm thêm DTLSv1.0, MD5withRSA, 3DES, NULL, anonymous, ECDH và các signature schemes/constraints mới.

### Những loại constraint thường thấy

| Loại restriction | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Phiên bản protocol | `TLSv1`, `TLSv1.1`, `SSLv3`, `DTLSv1.0` | Không cho đàm phán protocol đó |
| Thuật toán hoặc thành phần | `RC4`, `3DES_EDE_CBC`, `ECDH` | Loại những lựa chọn phụ thuộc thành phần bị cấm |
| Giới hạn kích thước khóa | `DH keySize < 1024` | Không cho khóa DH nhỏ hơn mức đã chỉ định |
| **Pattern tên suite** từ JDK 24 | `TLS_RSA_*` | Chặn toàn nhóm cipher suite có tên phù hợp |
| Policy mới theo bản vá | Ví dụ `rsa_pkcs1_sha1 usage HandshakeSignature` ở JDK 27 | Kiểm soát thuật toán chữ ký trong ngữ cảnh bắt tay |

**Tính cập nhật quan trọng:** tài liệu Oracle JDK 27 ghi thêm những hạn chế **SHA-1 handshake signatures** so với bảng mặc định JDK 24. Vì vậy không được lấy một danh sách cũ, ghi đè toàn bộ security property trên JDK mới rồi vô tình **cho phép lại** những thuật toán vừa được vendor chặn trong bản vá.

### Tác động của security property đến handshake

Một suite có thể thuộc ba nhóm:

1. **Supported**: JSSE provider triển khai tên suite.
2. **Enabled / not enabled**: cấu hình của application hoặc defaults quyết định các suite nào được đề xuất.
3. **Disabled by security policy**: suite bị ràng buộc `jdk.tls.disabledAlgorithms` loại trừ dù ứng dụng cố yêu cầu.

Khi ứng dụng gọi `SSLSocket.setEnabledCipherSuites(...)` hoặc `SSLParameters.setCipherSuites(...)`, lời gọi **có thể được chấp nhận** với suite mà provider biết, nhưng **suite bị security policy cấm vẫn không được thương lượng khi handshake**. Vì thế **in ra danh sách supported/enabled không đủ chứng minh** một suite còn thực sự được phép dùng.

## 3. Ký pháp wildcard `*` trong JDK 24+

**JDK-8341964** hỗ trợ **một hoặc nhiều dấu sao `*`** trong **tên cipher suite bắt đầu bằng `TLS_`**. Dấu `*` là **wildcard cho một chuỗi ký tự**, **không phải** Java regex và không phải biểu thức Glob của hệ điều hành.

| Pattern | Khớp những tên gì? | Lưu ý |
| --- | --- | --- |
| `TLS_RSA_*` | Các tên bắt đầu bằng `TLS_RSA_` | **Đã nằm trong mặc định JDK 24+ của Oracle/SunJSSE** |
| `TLS_*_CBC_*` | Nhiều tên TLS suite chứa phân đoạn `_CBC_` | Ví dụ chính sách muốn loại nhóm CBC; **phải thử compatibility** |
| `TLS_ECDHE_RSA_WITH_AES_*_CBC_*` | CBC suites dùng ECDHE_RSA và AES | Có **nhiều wildcard**, cần xác minh tên suite thực tế |
| `TLS_AES_*` | Nhiều suite AES của TLS 1.3 | **Quá rộng nếu không chủ định**: có thể làm giảm lựa chọn TLS 1.3 |
| `TLS_*` | Rất nhiều suite có tiền tố TLS_ | **Nguy hiểm**, có thể khiến không còn cipher suite chung |
| `RSA*` | Không bắt đầu bằng `TLS_` | **Không phải pattern tên suite hợp lệ theo cơ chế mới** |
| `TLS_RSA_.*` | Dùng cú pháp quen thuộc của regex | **Không phải cú pháp regex**; dấu chấm không mang nghĩa “mọi ký tự” |

### Không dùng `*` để “khớp” mọi thuật toán khác

Chỉ những **cipher-suite names bắt đầu bằng `TLS_`** được sử dụng wildcard theo cơ chế này. Không được suy rằng có thể tạo biểu thức `SHA*`, `*RSA` hoặc `RSA keySize *` để thay thế parser constraint có sẵn. Các algorithm/key-size/usage constraints vẫn tuân theo **cú pháp riêng của security properties**.

**Pattern matching không phải tên nhóm chuẩn TLS do ứng dụng tự đặt**: chỉ các cipher suites thực sự được JSSE provider hỗ trợ mới có thể tham gia negotiation. Nếu một vendor/JSSE provider khác không đọc property này, JVM flag cũng không bảo đảm chính sách đã được thực thi.

## 4. Vì sao JDK 24 mặc định chặn `TLS_RSA_*`?

Cần tách hai thay đổi trong release notes JDK 24:

| Mã thay đổi | Nội dung | Tác động |
| --- | --- | --- |
| **JDK-8341964** | Hỗ trợ **wildcard pattern** ở `jdk.tls.disabledAlgorithms` | Cho phép viết policy theo nhóm cipher suite |
| **JDK-8245545** | Thêm **`TLS_RSA_*` vào danh sách bị vô hiệu hóa mặc định** | Loại các TLS 1.2 **static RSA key-exchange suites** |

**Lý do bảo mật:** static RSA key exchange không mang lại **forward secrecy**; nếu private key dài hạn của server sau này bị lộ, kẻ tấn công từng ghi lại những phiên TLS cũ có thể giải mã dữ liệu theo mô hình đe dọa tương ứng. Các suite có **ephemeral (EC)DHE** mang lại tính chất khác khi được triển khai và vận hành đúng.

**Đừng giải thích sai tên suite:**

- `TLS_RSA_WITH_AES_128_GCM_SHA256` — RSA dùng cho **trao đổi khóa tĩnh**.
- `TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256` — ECDHE cho trao đổi khóa, RSA **xác thực bằng chữ ký**; không bị `TLS_RSA_*` chặn chỉ vì có chữ `RSA`.
- `TLS_AES_128_GCM_SHA256` — TLS 1.3, key exchange và authentication được thương lượng ở các phần handshake khác, không nằm trong tên cipher suite.

Đây là lý do **không thay pattern `TLS_RSA_*` bằng `RSA`** nếu chính sách chỉ có mục tiêu loại **static RSA key exchange**.

### Hành vi khi peer cũ chỉ có static RSA

Nếu client hoặc server chỉ hỗ trợ những suite thuộc `TLS_RSA_*`, sau JDK 24 có thể gặp:

```text
javax.net.ssl.SSLHandshakeException:
    no cipher suites in common
```

Hoặc thông báo handshake failure khác tùy bên gửi alert, TLS version và JSSE implementation. **Không bỏ restriction để “sửa nhanh” production**: nâng cấp peer để hỗ trợ các suite TLS 1.2 ECDHE + AEAD hoặc TLS 1.3 và xác nhận chứng chỉ/thuật toán phù hợp.

## 5. Ba nhóm điều khiển: disabled, enabled, legacy

Các property và API có **vai trò khác nhau**:

| Công cụ / thuộc tính | Phạm vi | Có vượt được danh sách disabled không? |
| --- | --- | --- |
| **`jdk.tls.disabledAlgorithms`** — security property | Cấm protocol/suites/thuật toán/khóa theo chính sách SunJSSE | **Không**: đây là ràng buộc ưu tiên trong handshake |
| `jdk.tls.client.cipherSuites` — system property | Default enabled suites phía client | **Không** |
| `jdk.tls.server.cipherSuites` — system property | Default enabled suites phía server | **Không** |
| `SSLParameters.setCipherSuites(...)` | Cấu hình suite theo connection/context | **Không** |
| `SSLSocket.setEnabledCipherSuites(...)` | Cấu hình suite theo socket | **Không** |
| `SSLParameters.setAlgorithmConstraints(...)` | Thêm constraints cho một connection | Có thể **hạn chế thêm**, không bỏ policy nền |
| `jdk.tls.legacyAlgorithms` — security property | Thuật toán legacy ít được ưu tiên khi thương lượng | **Không**: disabled vẫn bị cấm |
| `jdk.certpath.disabledAlgorithms` — security property | Quy tắc xác minh certificate path | **Không thay thế** chính sách cipher suite của JSSE |

**Disabled khác “not enabled by default”.** Một cipher suite **supported nhưng chưa enabled** có thể được ứng dụng bật theo API, nếu không bị chính sách cấm. Nhưng một cipher suite đã **disabled by policy** không trở thành hợp lệ chỉ nhờ gọi setter.

**Một TLS/DTLS handshake thành công chưa bảo đảm cấu hình tốt** nếu bạn chỉ nhìn kết nối sống được: phải kiểm tra **TLS version, negotiated cipher suite, authentication, certificate validation và thuật toán ký/nhóm trao đổi khóa** theo chính sách tổ chức.

## 6. Cấu hình ở đâu để không làm yếu policy mặc định?

Cách an toàn là **giữ nguyên mọi constraint mà bản JDK/vendor đang cung cấp**, chỉ **bổ sung** restriction mong muốn. Nếu ứng dụng nhiều nhóm dùng cùng JDK, nên cấu hình theo từng deployment/runtime image thay vì sửa âm thầm một bản cài dùng chung.

### Cách A — Chỉnh `java.security` trong runtime image do ứng dụng sở hữu

Trên bản JDK/runtime image được quản lý riêng, sao lưu và kiểm tra:

```text
<JAVA_HOME>/conf/security/java.security
```

Tìm khóa `jdk.tls.disabledAlgorithms` rồi nối một **phần tử cách bằng dấu phẩy** vào **toàn bộ danh sách hiện có**, ví dụ `TLS_*_CBC_*`, **không bỏ các phần tử mặc định**. Chú ý dấu `\` nối dòng trong Java properties.

**Minh họa ý tưởng, không phải file cấu hình có thể copy nguyên văn:**

```properties
# Trước: toàn bộ giá trị do JDK/vendor phát hành:
jdk.tls.disabledAlgorithms=<GIA_TRI_GOC_DAY_DU_CUA_JDK_DICH>

# Sau: vẫn giữ đầy đủ mọi restriction cũ rồi nối phần tử mới:
jdk.tls.disabledAlgorithms=<GIA_TRI_GOC_DAY_DU_CUA_JDK_DICH>, TLS_*_CBC_*
```

Trong cấu hình thật **chỉ có một giá trị cuối cùng**, không giữ cả hai dòng "trước/sau" làm bản cấu hình. Dấu `<...>` là **placeholder**, phải thay bằng **giá trị đầy đủ từ chính runtime đích**.

**Không xóa các lệnh cấm cũ** (ví dụ `TLS_RSA_*`, `TLSv1` hay các signature-scheme restrictions mới) chỉ để cho một server cũ kết nối. Việc mở lại thuật toán yếu là **một thay đổi chính sách bảo mật riêng** cần được duyệt và thử nghiệm.

### Cách B — Dùng security-properties overlay theo ứng dụng

Có thể nạp file bổ sung lúc khởi động:

```sh
java -Djava.security.properties=file:/opt/myapp/jsse-extra.security -jar app.jar
```

PowerShell trên Windows:

```powershell
& "$env:JAVA_HOME\bin\java.exe" '-Djava.security.properties=file:C:/app/config/jsse-extra.security' -jar .\app.jar
```

**Phải hiểu đúng ý nghĩa:**

- `-Djava.security.properties=file:...` với **một dấu bằng**: nạp **security configuration bổ sung** lên chính sách mặc định.
- Nếu file bổ sung đặt **cùng key** `jdk.tls.disabledAlgorithms` thì giá trị mới **thay thế toàn bộ giá trị cũ**; **không tự nối hai danh sách**.
- Do đó file bổ sung phải chép **toàn bộ restriction gốc của đúng JDK/vendor/patch + pattern bổ sung**. Mỗi khi nâng JDK, phải rà và cập nhật overlay để giữ các lệnh cấm mới.
- `-Djava.security.properties==...` với **hai dấu bằng** nghĩa là **thay thế toàn bộ security configuration**, có nguy cơ làm mất JCA providers và chính sách nền — **không dùng làm mặc định**.
- Không viết nhầm `-Djdk.tls.disabledAlgorithms=TLS_RSA_*`: `jdk.tls.disabledAlgorithms` là **security property**, không được khuyến nghị đặt trực tiếp như một system property thông thường.

**Gợi ý vận hành:** với container hoặc application image, gắn file overlay theo revision JDK/vendor, lưu checksum và kiểm thử policy từ startup. Đừng copy giá trị Java 24 sang Java 27 mà bỏ qua các restrictions bổ sung ở Java 27.

### Cách C — Bổ sung restriction từ Java trước khi khởi tạo JSSE

Trong chương trình **kiểm soát chính xác thời điểm khởi tạo TLS**, có thể nối restriction vào baseline ngay khi JVM bắt đầu chạy:

```java
import java.security.Security;

// Phải thực hiện TRƯỚC khi tạo SSLContext/JSSE hoặc library TLS caches.
String property = "jdk.tls.disabledAlgorithms";
String baseline = Security.getProperty(property);
if (baseline == null || baseline.isBlank()) {
    throw new IllegalStateException("Không xác định được TLS baseline");
}
Security.setProperty(property, baseline + ", TLS_*_CBC_*");
```

Cách này **giữ nguyên mọi restriction đang có** nhưng **không phải live reconfiguration**: các thư viện có thể đã cache policy. Hãy chạy nó ở startup **trước** khi tạo `SSLContext`, `SSLSocketFactory`, `SSLEngine`, `HttpClient`, hoặc TLS endpoints.

Phân biệt hai API:

```java
Security.getProperty("jdk.tls.disabledAlgorithms");  // Đúng: Security property
System.getProperty("jdk.tls.disabledAlgorithms");    // Không đọc security property
```

Không đổi `Security.setProperty` khi dịch vụ đang vận hành rồi kỳ vọng mọi TLS session lập tức thay chính sách. Khi triển khai, sử dụng restart/canary theo quy trình đã kiểm soát.

## 7. Ví dụ Java 24 hoàn chỉnh: đọc policy và xem cipher suites

Chương trình này:

1. In giá trị security property **thực tế trong JVM đang dùng**.
2. Tùy chọn nối `TLS_*_CBC_*` vào baseline **trước khi JSSE khởi tạo**, không sửa JDK trên ổ đĩa.
3. In supported/default-enabled suites và minh họa tại sao **setter chấp nhận tên suite không chứng minh handshake hợp lệ**.

Tạo **`TlsCipherPolicyProbe.java`**:

```java
import java.security.Security;
import java.util.Arrays;
import java.util.Set;
import java.util.stream.Collectors;
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLEngine;
import javax.net.ssl.SSLParameters;

public final class TlsCipherPolicyProbe {
    private static final String PROPERTY = "jdk.tls.disabledAlgorithms";
    private static final String EXTRA = "TLS_*_CBC_*";

    public static void main(String[] args) throws Exception {
        boolean addCbc = args.length == 1
                && args[0].equals("--add-cbc");

        if (args.length != 0 && !addCbc) {
            throw new IllegalArgumentException(
                    "Chỉ hỗ trợ --add-cbc hoặc không truyền tham số");
        }

        String current = Security.getProperty(PROPERTY);
        if (current == null || current.isBlank()) {
            throw new IllegalStateException(
                    "Không có TLS disabledAlgorithms baseline");
        }

        System.out.println("Before: " + current);

        if (addCbc) {
            Set<String> terms = Arrays.stream(current.split(","))
                    .map(String::trim)
                    .collect(Collectors.toSet());
            if (!terms.contains(EXTRA)) {
                Security.setProperty(PROPERTY, current + ", " + EXTRA);
            }
        }

        // Chỉ đến đây mới khởi tạo TLS/JSSE.
        SSLContext context = SSLContext.getInstance("TLS");
        context.init(null, null, null);

        SSLParameters supported = context.getSupportedSSLParameters();
        SSLParameters defaults = context.getDefaultSSLParameters();

        System.out.println("After: " + Security.getProperty(PROPERTY));
        System.out.println("Provider: " + context.getProvider().getName());
        System.out.println("Supported suites: "
                + supported.getCipherSuites().length);
        System.out.println("Default-enabled suites: "
                + defaults.getCipherSuites().length);

        Arrays.stream(supported.getCipherSuites())
                .filter(name -> name.startsWith("TLS_RSA_"))
                .limit(5)
                .forEach(name ->
                        System.out.println("Supported RSA-name: " + name));

        String candidate = Arrays.stream(supported.getCipherSuites())
                .filter(name -> name.startsWith("TLS_RSA_"))
                .findFirst()
                .orElse(null);

        if (candidate != null) {
            SSLEngine engine = context.createSSLEngine();
            engine.setUseClientMode(true);
            engine.setEnabledCipherSuites(new String[] { candidate });
            System.out.println("Configured engine suite: " + candidate);
            System.out.println("Setter is NOT a handshake proof");
        } else {
            System.out.println("No TLS_RSA_* suite exposed as supported");
        }
    }
}
```

Biên dịch/chạy bằng JDK 24:

```sh
javac --release 24 TlsCipherPolicyProbe.java

# Chỉ đọc policy, supported và default-enabled lists.
java TlsCipherPolicyProbe

# Trong JVM thử nghiệm mới: nối thêm chặn các CBC suites.
java TlsCipherPolicyProbe --add-cbc
```

**Diễn giải:** nếu thấy `TLS_RSA_WITH_AES_128_GCM_SHA256` trong danh sách **supported**, không có nghĩa suite đó được **phép thương lượng**. Ví dụ chỉ thiết lập một `SSLEngine`, **chưa thực hiện handshake**. Phải làm phép thử âm tính/dương tính ở mục tiếp theo.

## 8. Kiểm tra bằng TLS handshake thật

**Bằng chứng cuối cùng** không phải danh sách supported/default mà là **cipher suite được negotiated** hoặc handshake **không thành công** khi peer chỉ cho phép nhóm bị chặn.

### 8.1. Client Java có kiểm tra chứng chỉ và hostname

Tạo **`TlsHandshakeProbe.java`**:

```java
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLParameters;
import javax.net.ssl.SSLSocket;

public final class TlsHandshakeProbe {
    public static void main(String[] args) throws Exception {
        if (args.length != 2) {
            throw new IllegalArgumentException(
                    "Usage: java TlsHandshakeProbe <host> <port>");
        }

        String host = args[0];
        int port = Integer.parseInt(args[1]);

        SSLContext context = SSLContext.getInstance("TLS");
        context.init(null, null, null); // Default trust managers.

        try (SSLSocket socket = (SSLSocket)
                context.getSocketFactory().createSocket(host, port)) {
            socket.setSoTimeout(10_000);

            SSLParameters params = socket.getSSLParameters();
            params.setEndpointIdentificationAlgorithm("HTTPS");
            socket.setSSLParameters(params);

            socket.startHandshake();

            String version = socket.getSession().getProtocol();
            String suite = socket.getSession().getCipherSuite();

            System.out.println("TLS version: " + version);
            System.out.println("Negotiated suite: " + suite);

            if (suite.startsWith("TLS_RSA_")) {
                throw new AssertionError(
                        "Unexpected static RSA key exchange suite");
            }
        }
    }
}
```

Chạy trên **một endpoint thử nghiệm do bạn quản lý**, có chứng chỉ được JDK tin cậy:

```sh
javac --release 24 TlsHandshakeProbe.java

java -Djavax.net.debug=ssl,handshake \
     TlsHandshakeProbe test.example.com 443
```

`test.example.com` là **hostname placeholder**: thay bằng test server thực tế; không kỳ vọng hostname minh họa có thể kết nối. Với internal CA, cấu hình **truststore đúng CA**; **không xây “trust-all” TrustManager** để làm test thành công.

Để chứng minh restriction `TLS_*_CBC_*`, hãy bật thêm nó từ **startup của JVM test** và xác nhận cipher suite negotiated không khớp pattern. Handshake thành công ở TLS 1.3 với GCM chỉ chứng minh **kết nối đó** đã chọn suite hợp lệ, chưa chứng minh mọi TLS 1.2/mTLS/legacy peers đều qua được.

### 8.2. Test âm tính với peer chỉ hỗ trợ suite bị chặn

Trong **môi trường cô lập**, một server TLS 1.2 giả lập chỉ cho phép `TLS_RSA_*` là fixture hữu ích để kiểm chứng:

- SunJSSE JDK 24+ mặc định có `TLS_RSA_*` bị disabled, nên **không được negotiate** suite ấy.
- Handshake thường thất bại bằng `SSLHandshakeException`, có thể với thông báo `no cipher suites in common` hoặc TLS alert khác tùy hai phía.
- **Không gỡ restriction trên production** để dựng ca test. Test fixture có thể chạy bằng thư viện/peer kiểm thử riêng, cấu hình và thông tin truy cập hạn chế.

**Đừng dùng ngoại lệ handshake như bằng chứng duy nhất**: thất bại còn có thể do chứng chỉ không đáng tin, hostname mismatch, TLS version, named groups hoặc chữ ký. Phải xem log và cấu hình của cả hai phía.

### 8.3. Bật log JSSE để quan sát đúng

```sh
java -Djavax.net.debug=ssl,handshake -jar app.jar
```

Xem:

- **ClientHello**: TLS versions và suites đề xuất.
- **ServerHello**: phiên bản TLS và suite **đã chọn**.
- Các thông báo **disabled cipher suite / algorithm constraints** nếu có.
- Lỗi `no cipher suites in common`, `handshake_failure` hoặc lỗi certificate validation.

**Bảo vệ log:** JSSE debug có thể chứa endpoint identifiers, chứng chỉ, hostname và handshake metadata. Bật ngắn hạn trên test/staging, hạn chế quyền truy cập và không công khai raw debug logs.

## 9. Các giới hạn khi dùng wildcard trong TLS 1.2 và TLS 1.3

Điểm khó là **tên cipher suite không mô tả cùng một lượng thông tin ở các phiên bản TLS**.

### TLS 1.2

Tên suite có thể bao gồm:

```text
TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256
    ^^^^^  ^^^       ^^^^^^^ ^^^^^^
    KEX    auth      cipher  hash/PRF
```

Chẳng hạn `TLS_RSA_*` chặn **static RSA key exchange**, còn `TLS_ECDHE_RSA_*` có **ECDHE ephemeral** và vẫn có thể sử dụng RSA certificate cho authentication. Vì vậy phải phân biệt **key exchange** và **authentication** trong tên suite.

### TLS 1.3

Ví dụ:

```text
TLS_AES_128_GCM_SHA256
TLS_AES_256_GCM_SHA384
TLS_CHACHA20_POLY1305_SHA256
```

Tên suite TLS 1.3 tập trung vào **symmetric encryption / integrity**, còn key exchange, signature schemes và named groups được xử lý ở phần khác của handshake. Các pattern:

- `TLS_RSA_*` **không tự cấm một TLS 1.3 handshake sử dụng chứng chỉ RSA**.
- `TLS_*_CBC_*` **không nhằm chặn TLS 1.3 GCM/ChaCha20-Poly1305**.
- `TLS_AES_*` có thể chặn các lựa chọn **TLS 1.3 AES-GCM** — rất rộng và có thể khiến client không còn suite chung.
- `TLS_*` có thể chặn cả nhóm TLS 1.2 và TLS 1.3 suites được SunJSSE triển khai — **không dùng làm mẫu policy production**.

Nếu mục tiêu là ngăn **signature scheme yếu**, **key exchange group** không được chấp nhận hoặc **protocol TLS version** cụ thể, đừng cố suy ra mọi thứ từ tên suite; dùng security constraints/JSSE settings tương ứng và xác minh bản JSSE đích.

### Không nhầm “TLS dùng RSA” với “TLS_RSA_*”

Một website TLS 1.3 hoặc TLS 1.2 ECDHE vẫn có thể dùng chứng chỉ **RSA** hợp lệ mà không đàm phán **static RSA key exchange**. Điều này bình thường và không trái với việc JDK 24 chặn `TLS_RSA_*`.

## 10. Kiểm tra tính cập nhật giữa Java 24 và JDK mới hơn

| Mốc/version | Cơ chế liên quan | Cần làm khi áp dụng hiện nay |
| --- | --- | --- |
| Các JDK cũ trước JDK 24 mainline | Chưa có wildcard suite pattern trong bản mainline trước thay đổi JDK-8341964 | **Không copy pattern một cách mù quáng**; bản cập nhật LTS có thể đã backport |
| **JDK 24 (03/2025)** | **JDK-8341964** hỗ trợ một/nhiều ký tự `*` trong suite name bắt đầu `TLS_` | Có thể áp dụng pattern, xác minh SunJSSE provider |
| **JDK 24 (03/2025)** | **JDK-8245545** đưa `TLS_RSA_*` vào mặc định disabled algorithms | Không re-enable static RSA chỉ để qua test |
| **JDK 25 LTS (09/2025)** | Cơ chế pattern tiếp tục tồn tại; mặc định có `TLS_RSA_*` | Ưu tiên JDK/vendor còn vá bảo mật, giữ policy tương ứng phiên bản |
| **JDK 27 (09/2026)** | Pattern vẫn áp dụng, danh sách mặc định còn bổ sung **các chữ ký SHA-1 bị hạn chế ở HandshakeSignature** | **Không ghi đè giá trị JDK 27 bằng baseline JDK 24 cũ** |
| Các bản cập nhật JDK 8/11/17/21 từ vendor | Có thể nhận backport của JDK-8341964/JDK-8245545 | Xác minh patch release/JSSE implementation thay vì đoán theo major version |

**Không coi JDK 24 là lựa chọn production phải dùng chỉ để có wildcard**: dùng bản JDK còn được hỗ trợ và có capability phù hợp. Cũng **không suy rằng tất cả bản 17/21 đều không hỗ trợ pattern**; các bản vá vendor có thể khác.

### Chế độ “hiện hành” thực sự nằm ở binary đang chạy

Một ứng dụng có thể build bằng JDK 27 nhưng **chạy trên JDK 25**, container có thể cài JDK của vendor khác, hoặc native TLS stack có thể hoàn toàn bỏ qua cấu hình SunJSSE. Vì vậy kiểm tra:

- `java --version` của **runtime**.
- `java.home` và file `conf/security/java.security` tương ứng.
- `Security.getProperty("jdk.tls.disabledAlgorithms")` trước khi khởi tạo JSSE.
- Tên provider trong `SSLContext.getProvider().getName()`.
- Kết quả TLS handshake giữa các peers thật và named cipher đã negotiated.
- Thư viện/network stack dùng **SunJSSE** hay **OpenSSL/tcnative/provider khác**.

## 11. Kiểm tra phạm vi của một policy trong hệ thống nhiều lớp

Không phải TLS traffic nào trong hạ tầng cũng do Java process quản lý:

| Kết nối hoặc thành phần | Ai thường làm TLS? | `jdk.tls.disabledAlgorithms` có tác dụng trực tiếp? |
| --- | --- | --- |
| Java `HttpClient` mặc định với SunJSSE | JSSE của JDK | **Có**, trong phạm vi provider |
| Java `HttpsURLConnection` với SunJSSE | JSSE của JDK | **Có** |
| Java `SSLSocket`/`SSLEngine` với SunJSSE | JSSE của JDK | **Có** |
| Netty dùng **JDK SSL provider** | `SSLEngine`/JSSE | **Có**, theo provider |
| Netty dùng **OpenSSL/native provider** | Native OpenSSL | **Không mặc nhiên**; phải cấu hình riêng |
| Reverse proxy/ingress (NGINX/Envoy) | TLS stack của proxy | **Không**; cấu hình trên proxy |
| Load balancer ngoài JVM | TLS termination ngoài Java | **Không** |
| Client bên thứ ba (browser/curl) | TLS implementation của client | **Không**; nó có policy riêng |

Đôi khi **một request đi qua nhiều TLS hops**:

```mermaid
flowchart LR
    C["Browser TLS policy"] --> P["Ingress / LB TLS policy"]
    P --> J["Java service - SunJSSE policy"]
    J --> D["Upstream service - TLS policy riêng"]
```

Thay đổi `jdk.tls.disabledAlgorithms` trong Java service chỉ tác động lên **TLS được JVM/provider đó xử lý**, không áp đặt lên các thành phần termination/peers bên ngoài. Nếu một endpoint bị lỗi, xác định **hop và phía đàm phán** trước khi sửa.

## 12. Những lỗi cấu hình thường gặp

| Triệu chứng | Nguyên nhân có thể xảy ra | Cách kiểm tra và sửa |
| --- | --- | --- |
| Chạy `-Djdk.tls.disabledAlgorithms=...` nhưng policy không đổi | Nhầm **system** với **security** property | Đọc `Security.getProperty`; dùng overlay hoặc `Security.setProperty` đúng lúc |
| Ghi file overlay với **chỉ** `TLS_*_CBC_*` | Giá trị mới **ghi đè** tất cả hạn chế mặc định | Khôi phục/giữ trọn baseline của JDK đích rồi nối pattern |
| Vô tình dùng `-Djava.security.properties==...` | Thay toàn bộ cấu hình bảo mật | Dùng **một dấu bằng** và file overlay đã kiểm thử |
| Thêm `TLS_RSA_*` nhưng legacy TLS 1.2 peer hỏng | Peer chỉ có static RSA suites | Nâng cấp peer dùng ECDHE/TLS 1.3; không gỡ mặc định tùy tiện |
| `TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256` vẫn kết nối | `TLS_RSA_*` **không khớp** với ECDHE_RSA | Đúng theo thiết kế, không phải bypass |
| TLS 1.3 vẫn dùng RSA certificate | `TLS_RSA_*` chặn static RSA KEX, **không chặn RSA signature tự thân** | Xem `ServerHello` và certificate/sig scheme |
| Setter bật suite nhưng handshake thất bại | Suite được support nhưng **bị policy cấm** hoặc không có peer tương thích | Đọc debug log, không kết luận setter override policy |
| Vẫn thấy suite bị cấm trong `getSupportedCipherSuites()` | Supported không đồng nghĩa được phép negotiated | Test handshake thực, xem disabled policy |
| Sau nâng từ JDK 24 lên 27, suite yếu dùng lại được | File overlay ghi đè restrictions mới của JDK 27 | Diff/rebase toàn bộ baseline với bản JDK mới |
| Đặt `Security.setProperty` sau khi framework khởi tạo TLS | JSSE có thể đã cache constraints | Thiết lập từ startup/JVM mới và thử lại |
| Java process không ảnh hưởng TLS ingress | TLS do proxy/OpenSSL thực hiện | Áp dụng policy vào đúng tầng TLS termination |
| Handshake fail dù không khớp pattern | Chứng chỉ, truststore, named groups, signatures, TLS versions | Phân tích full logs/certificate path và peer config |
| Cấu hình `TLS_*` làm toàn bộ TLS hỏng | Pattern quá rộng | Thu hẹp constraint; test các suites mạnh và giữ baseline |
| HTTPS test “thành công” vì dùng TrustManager bỏ xác minh | Test đã bỏ bước authentication | Dùng truststore đúng CA và hostname verification |

### Tại sao không sửa bằng cách bật cipher yếu?

Thành công khi bắt tay không phải tiêu chí duy nhất. Nếu một peer chỉ hỗ trợ static RSA/TLS 1.0, lựa chọn an toàn hơn là:

1. Nâng cấp hoặc thay endpoint để hỗ trợ **TLS 1.2 ECDHE + AEAD**, ưu tiên **TLS 1.3** khi hai phía cho phép.
2. Phân loại hệ thống thực sự còn cần giao tiếp với peer đó; xác định owner, SLA và thời hạn thay thế.
3. Nếu phải cô lập hệ thống không thể nâng cấp, thảo luận với security architect về segmentation/gateway và compensating controls; **không khuyến nghị gỡ `TLS_RSA_*` toàn hệ thống**.
4. Thử lại xác thực certificate/hostname, mTLS nếu có và các policy mới sau vá JDK.

## 13. Ma trận kiểm thử trước khi triển khai

| Test case | Kỹ thuật | Tiêu chí thành công |
| --- | --- | --- |
| Baseline security property | `Security.getProperty` với JDK vendor/patch đích | Mặc định giữ đầy đủ các restrictions, có `TLS_RSA_*` nếu thuộc cấu hình Oracle/SunJSSE từ 24 |
| Cú pháp wildcard | Thêm `TLS_*_CBC_*` đúng cách | Property phản ánh restriction bổ sung trước JSSE startup |
| Exact suite name | So `TLS_RSA_WITH_AES_128_GCM_SHA256` với `TLS_RSA_*` | Nằm trong nhóm bị chặn |
| Prefix distinction | So `TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256` | **Không** bị chặn chỉ vì `TLS_RSA_*` |
| TLS 1.3 connection | Thử peer hỗ trợ TLS 1.3 và GCM/ChaCha20 | Có negotiated suite hợp lệ |
| TLS 1.2 ECDHE | Thử peer có ECDHE + AEAD | Còn kết nối được nếu không có constraint khác |
| TLS 1.2 static RSA only | Fixture cô lập có `TLS_RSA_*` | Handshake bị từ chối |
| Disabled-vs-supported | In danh sách và gọi setter | Không coi setter là bằng chứng được phép handshake |
| Application SSLContext | Dùng socket/engine thật | Có cipher và protocol đã thương lượng |
| Overlay một dấu bằng | `-Djava.security.properties=file:...` | Giá trị key được ghi đè có kiểm soát và giữ baseline |
| Overlay double-equals | **Không chạy trong production** | Policy review loại cấu hình thay toàn bộ security |
| Cross-vendor/patch | Khởi động JVM khác trong test | Restriction/behavior được xác minh cho đúng build |
| TLS provider khác | Thử OpenSSL/native hoặc custom JSSE | Xác nhận đã đặt policy trên đúng provider |
| mTLS/certificates | Test truststore, signer, client auth | Chứng chỉ/hostname/algorithm constraints còn hợp lệ |
| Proxy và ingress | Test từng TLS hop | Không kỳ vọng Java property cấu hình external LB |
| Regression & performance | Load test, handshake p99, lỗi kết nối | Không có outage ngoài dự tính, log và metrics đầy đủ |
| Nâng JDK mới | Cập nhật overlay từ baseline mới | Không vô tình re-enable cipher/sig scheme bị cấm |

**Không sử dụng một bản cấu hình “đủ chạy” trên developer machine để kết luận production an toàn.** Đường đi qua proxy, chính sách TLS của server, certificate trust, JDK vendor và load balancer đều có thể khác.

## 14. Chẩn đoán khi có `SSLHandshakeException`

Một lỗi `SSLHandshakeException` không tự chứng minh vấn đề nằm ở pattern. Quy trình kiểm tra:

1. Xác định **JVM client hay server**, provider, JDK major/patch và TLS termination hop.
2. Kiểm tra security property hiện tại và **SSLParameters** của đúng connection.
3. Xem `ClientHello` và `ServerHello`; nếu không có ServerHello, xem điểm dừng và alert.
4. Phân loại nguyên nhân: **không có cipher chung**, protocol bị cấm, certificate/trust path, key size, signature scheme, named group, SNI hoặc hostname verification.
5. Nếu được cho là pattern `TLS_RSA_*`, xác minh peer **có hỗ trợ ECDHE+AEAD/TLS 1.3** hay không.
6. Không bỏ qua xác thực hostname/certificate để “chứng minh cipher đã chạy”.
7. Sửa đúng peer/dependency/provider, cập nhật security controls và chạy lại integration tests.

**Một TLS connection thật có thể lỗi vì CertPath dù cipher suite hoàn toàn hợp lệ**. `jdk.certpath.disabledAlgorithms` và `jdk.tls.disabledAlgorithms` có trách nhiệm liên quan nhưng khác nhau; không thay một giá trị để vô tình tắt cả chính sách khác.

## 15. Các ngộ nhận thường gặp

| Nhận định | Sự thật |
| --- | --- |
| “Pattern là regex, có thể viết `TLS_RSA_.*`.” | **Sai**: ký tự đại diện của thay đổi này là `*` |
| “Wildcard có thể dùng cho bất kỳ tên thuật toán nào.” | **Sai**: chỉ tên **TLS cipher suite bắt đầu `TLS_`** |
| “`TLS_RSA_*` chặn tất cả RSA certificates.” | **Sai**: chặn **static RSA key-exchange cipher suites**, không phải mọi ECDHE_RSA |
| “JDK 24 phải thêm `TLS_RSA_*` vào cấu hình.” | Oracle/SunJSSE JDK 24 **đã thêm mặc định**; chỉ bổ sung nếu policy vendor thiếu và tổ chức yêu cầu |
| “Có `SSLParameters.setCipherSuites` là vượt được policy.” | **Sai**: JSSE có thể nhận setter nhưng handshake vẫn loại suite bị disabled |
| “`getSupportedCipherSuites` là danh sách chắc chắn sẽ thương lượng.” | **Sai**: supported khác enabled và disabled by policy |
| “Bật `-Djdk.tls.disabledAlgorithms=...` là xong.” | **Sai**: là **security property**, cần cấu hình đúng cách |
| “File overlay tự động nối values cùng một key.” | **Sai**: duplicate key **thay thế toàn bộ giá trị** |
| “Giữ bản baseline JDK 24 khi lên JDK 27 là đủ.” | **Sai**: có thể xóa mất SHA-1 signature restrictions mới |
| “Dùng pattern để cấm RSA key exchange sẽ tự tắt TLS 1.3.” | **Sai**: `TLS_RSA_*` không phải tên suite TLS 1.3 |
| “Mọi TLS session của Java app dùng SunJSSE.” | **Sai**: provider hoặc proxy/native OpenSSL có chính sách riêng |
| “Tắt `TLS_RSA_*` phá HTTPS hiện đại nên phải mở lại.” | Với TLS 1.3/ECDHE+AEAD thông thường **không cần static RSA**; test peer thật |
| “Wildcard là preview feature cần `--enable-preview`.” | **Sai**: là cải tiến cấu hình **đã phát hành từ JDK 24** |

## 16. Checklist cấu hình bảo mật bền vững

- [ ] Chạy trên **JDK/vendor còn cập nhật**; không giữ JDK 24 non-LTS làm đích production mặc định.
- [ ] Đối chiếu **JDK-8341964** (pattern matching) với **JDK-8245545** (tắt `TLS_RSA_*` mặc định).
- [ ] Phân biệt **SunJSSE Security property** và **JVM System property**.
- [ ] Pattern dùng đúng `*`, chỉ áp dụng với tên suite bắt đầu bằng `TLS_`.
- [ ] Chặn các nhóm cần thiết **có chọn lọc**, không dùng `TLS_*` vô điều kiện.
- [ ] Kiểm tra pattern không vô tình chặn **TLS 1.3 GCM** hoặc các suite mạnh cần cho SLO.
- [ ] Khi dùng overlay, **sao chép toàn bộ baseline của chính JDK/vendor/patch** rồi nối phần tử mới.
- [ ] Không dùng double-equals `java.security.properties==...` trừ khi có quy trình quản trị security config đầy đủ.
- [ ] Thực hiện thay đổi **trước khi JSSE/SSLContext khởi tạo** và restart JVM khi rollout.
- [ ] Nếu dùng `Security.setProperty`, không suy tác dụng tức thời lên contexts đã cache.
- [ ] Không nhầm ***static RSA KEX*** với RSA **certificate authentication**.
- [ ] Không dựa vào danh sách supported/enabled hay setter thay cho **handshake tests**.
- [ ] Có test TLS 1.2 ECDHE, TLS 1.3 và các peer legacy được phép giao tiếp.
- [ ] Có negative test cấm suite mong muốn trong môi trường cô lập.
- [ ] Có **hostname/certificate validation**, không dùng TrustManager “trust all”.
- [ ] Kiểm tra provider SunJSSE vs OpenSSL/native, proxy/ingress và các TLS hops khác.
- [ ] Theo dõi `SSLHandshakeException`, TLS protocol/cipher đã negotiated và lỗi certificates trong telemetry.
- [ ] Review toàn bộ property mỗi khi cập nhật JDK để không vô hiệu hóa các restrictions mới.
- [ ] Có owner, rollout/canary/rollback plan và phê duyệt của bộ phận bảo mật cho thay đổi crypto policy.

**Kết luận:** JDK 24 cho phép **cấm nhóm TLS cipher suites bằng `*` tại `jdk.tls.disabledAlgorithms`**, thay vì phải viết từng tên hoặc dùng một thuật toán quá rộng. Nhưng pattern chỉ là **một lớp của chính sách TLS**; hiệu lực thực nằm ở **SunJSSE handshake**, phụ thuộc provider, TLS version, certificate validation và security baseline đang chạy. Cách dùng đúng hiện nay là **giữ nguyên những restrictions của JDK được vá, thêm pattern có chủ đích, xác minh bằng handshake và cập nhật chính sách cùng vòng đời JDK**, không tìm cách mở lại `TLS_RSA_*` vì một endpoint lỗi thời.

## Tài liệu tham khảo chính thức và cập nhật

- [Oracle — JDK 24 Release Notes](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html) — **JDK-8341964** wildcard patterns và **JDK-8245545** vô hiệu hóa mặc định `TLS_RSA_*`.
- [OpenJDK JDK-8341964 — Mechanism to Disable TLS Cipher Suites by Pattern Matching](https://bugs.openjdk.org/browse/JDK-8341964) — issue gốc của cú pháp wildcard.
- [OpenJDK JDK-8245545 — Disable TLS_RSA Cipher Suites](https://bugs.openjdk.org/browse/JDK-8245545) — thay đổi mặc định để tránh static RSA key exchange.
- [Inside Java — JDK 24 Security Enhancements](https://inside.java/2025/04/08/jdk24-security-enhancements/) — diễn giải hai cải tiến TLS và những cập nhật bảo mật trong JDK 24.
- [Oracle Java 24 — JSSE Reference Guide](https://docs.oracle.com/en/java/javase/24/security/java-secure-socket-extension-jsse-reference-guide.html) — phân biệt disabled, enabled, supported/legacy, config và handshake.
- [Oracle Java 27 — JSSE Reference Guide](https://docs.oracle.com/en/java/javase/27/security/java-secure-socket-extension-jsse-reference-guide.html) — kiểm tra chính sách mới, default TLS restrictions và tình trạng trên JDK mới.
- [Oracle Java 27 — The Security Properties File](https://docs.oracle.com/en/java/javase/27/security/security-properties-file.html) — cấu hình `java.security` và bản chất security properties.
- [Oracle Java 24 — Security](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/security/Security.html) — `Security.getProperty` và `Security.setProperty`.
- [Oracle Java 24 — SSLContext](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/javax/net/ssl/SSLContext.html) — tạo context, provider, supported/default SSLParameters.
- [Oracle Java 24 — SSLParameters](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/javax/net/ssl/SSLParameters.html) — cipher suites, endpoint identification, algorithm constraints.
- [Oracle Java 24 — SSLSocket](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/javax/net/ssl/SSLSocket.html) — handshake và negotiated SSLSession.
- [Oracle Java 24 — java Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html) — `-Djava.security.properties` và TLS debug options.
- [Oracle / ops.java — Disabling and Restricting Cryptographic Algorithms](https://ops.java/security/articles/disabling-crypto-algorithms/) — security property vs system property, file overlay và default/override semantics; review 02/2026.
- [RFC 9325 — Recommendations for Secure Use of TLS and DTLS](https://www.rfc-editor.org/rfc/rfc9325.html) — tránh các cơ chế TLS yếu, bao gồm static RSA key exchange.
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446.html) — cipher suite naming và TLS 1.3 handshake model.
- [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) — chọn JDK còn nhận cập nhật bảo mật.
