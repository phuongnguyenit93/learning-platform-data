# Lựa chọn giao thức, thuật toán theo chính sách bảo mật hiện hành

## 1. Vì sao phải có chính sách TLS rõ ràng?

TLS bảo vệ kết nối bằng cách thương lượng phiên bản giao thức, bộ mã hóa, tham số trao đổi khóa và thuật toán chữ ký. Một kết nối chỉ an toàn khi các thành phần này cùng đáp ứng chính sách bảo mật của hệ thống. Chỉ gọi **SSLContext.getInstance("TLS")** không tự chứng minh rằng phiên đang dùng phiên bản TLS hoặc thuật toán mong muốn.

Trong Java, **SSLContext** và **SSLEngine** là API nền tảng để tạo và vận hành kết nối TLS. Ứng dụng cần biết:

- Protocol nào được phép thương lượng.
- Cipher suite nào phù hợp với protocol và provider.
- Cơ chế trao đổi khóa và nhóm mật mã nào được chấp nhận.
- Thuật toán chữ ký và chứng thư nào được phép.
- JDK/provider đang áp dụng những giới hạn thuật toán nào.
- Cách kiểm tra protocol và cipher suite thực tế sau handshake.

**SSLContext** và **SSLEngine** có từ Java 5, nhưng TLS 1.3 chỉ được JSSE hỗ trợ trong JDK 11 trở lên. Vì vậy, bài học tập trung vào chính sách TLS hiện hành và cách cấu hình trên JDK được hỗ trợ; Java 5 là mốc API ra đời, không phải runtime phù hợp để triển khai TLS hiện đại.

## 2. Phân biệt protocol, cipher suite và thuật toán thành phần

Các khái niệm này liên quan nhưng không đồng nghĩa:

| Thành phần | Quyết định điều gì? | Ví dụ |
| --- | --- | --- |
| TLS protocol version | Quy tắc handshake và record protocol | TLS 1.2, TLS 1.3 |
| Cipher suite | Bộ thuật toán bảo vệ dữ liệu ứng dụng và hash liên quan | TLS_AES_128_GCM_SHA256 |
| Key exchange / named group | Cách hai bên thiết lập bí mật chung | ECDHE với X25519 hoặc secp256r1 |
| Signature scheme | Cách ký và xác minh thông điệp handshake/chứng thư | RSA-PSS, ECDSA |
| Certificate path algorithm | Thuật toán và khóa dùng trong chuỗi chứng thư | RSA, EC, SHA-256 |

Với TLS 1.2, tên cipher suite thường cho biết cả key exchange, kiểu xác thực, thuật toán mã hóa và MAC. Ví dụ **TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256** mô tả ECDHE, xác thực RSA và AEAD AES-GCM.

Với TLS 1.3, cipher suite chỉ xác định AEAD và hash của HKDF. Key exchange group và signature scheme được thương lượng riêng. Vì thế không thể suy ra toàn bộ cấu hình xác thực hay trao đổi khóa chỉ từ tên cipher suite TLS 1.3.

## 3. Chọn phiên bản TLS

Đối với hệ thống mới, chính sách thông thường nên cho phép:

- **TLS 1.3**: lựa chọn ưu tiên khi cả hai phía và provider hỗ trợ.
- **TLS 1.2**: phương án tương thích hiện đại khi peer chưa hỗ trợ TLS 1.3.

TLS 1.0 và TLS 1.1 đã bị IETF tuyên bố deprecated. SSLv3 và các phiên bản SSL cũ không còn phù hợp cho triển khai hiện đại. Không bật lại protocol cũ chỉ để làm một peer không được bảo trì kết nối thành công.

TLS 1.3 có handshake được đơn giản hóa, loại bỏ nhiều lựa chọn mật mã cũ và chỉ dùng các cipher suite AEAD. TLS 1.2 vẫn có thể an toàn nếu giới hạn vào cipher suite mạnh, trao đổi khóa có forward secrecy và chữ ký phù hợp.

Chính sách cụ thể có thể nghiêm ngặt hơn, ví dụ chỉ cho TLS 1.3 trong hệ thống nội bộ đã kiểm soát client. Với hệ thống tích hợp nhiều đối tác, có thể cần TLS 1.2 trong thời gian chuyển đổi; ngoại lệ phải có chủ sở hữu, phạm vi và thời hạn xem xét.

## 4. Cipher suite hiện đại

### 4.1. TLS 1.3

Các cipher suite phổ biến của TLS 1.3:

| Cipher suite | Thuật toán bảo vệ dữ liệu | Hash |
| --- | --- | --- |
| TLS_AES_128_GCM_SHA256 | AES-128-GCM | SHA-256 |
| TLS_AES_256_GCM_SHA384 | AES-256-GCM | SHA-384 |
| TLS_CHACHA20_POLY1305_SHA256 | ChaCha20-Poly1305 | SHA-256 |

Đây là các lựa chọn AEAD. Tên suite không chỉ ra RSA hay ECDSA, cũng không chỉ ra X25519 hay một named group khác; các thành phần đó được thương lượng riêng.

AES-GCM thường tận dụng tốt phần cứng tăng tốc AES. ChaCha20-Poly1305 là lựa chọn hiệu quả trên nền tảng không có tăng tốc AES phù hợp. Việc lựa chọn thực tế còn phụ thuộc hiệu năng, provider, thiết bị và tiêu chuẩn tổ chức.

### 4.2. TLS 1.2

Với TLS 1.2, ưu tiên cipher suite có:

- ECDHE để có forward secrecy.
- AES-GCM hoặc ChaCha20-Poly1305 để mã hóa và xác thực theo AEAD.
- Chữ ký chứng thư RSA hoặc ECDSA với thuật toán hash mạnh, theo chính sách PKI.

Ví dụ suite thường gặp:

| Cipher suite | Thành phần chính |
| --- | --- |
| TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256 | ECDHE, chứng thư RSA, AES-128-GCM |
| TLS_ECDHE_ECDSA_WITH_AES_128_GCM_SHA256 | ECDHE, chứng thư ECDSA, AES-128-GCM |
| TLS_ECDHE_RSA_WITH_AES_256_GCM_SHA384 | ECDHE, chứng thư RSA, AES-256-GCM |
| TLS_ECDHE_ECDSA_WITH_AES_256_GCM_SHA384 | ECDHE, chứng thư ECDSA, AES-256-GCM |
| TLS_ECDHE_RSA_WITH_CHACHA20_POLY1305_SHA256 | ECDHE, chứng thư RSA, ChaCha20-Poly1305 |
| TLS_ECDHE_ECDSA_WITH_CHACHA20_POLY1305_SHA256 | ECDHE, chứng thư ECDSA, ChaCha20-Poly1305 |

Đây là ví dụ để hiểu cách đọc suite, không phải danh sách bắt buộc dùng trên mọi hệ thống. Chứng thư, provider, nền tảng và yêu cầu tuân thủ có thể khiến một số suite không phù hợp hoặc không được hỗ trợ.

### 4.3. Những lựa chọn cần loại bỏ

Không cho phép các nhóm thuật toán yếu hoặc đã lỗi thời trong triển khai mới, chẳng hạn:

- RC4, DES, 3DES và các thuật toán EXPORT.
- Cipher suite NULL hoặc anonymous không xác thực peer.
- RSA key exchange tĩnh không có forward secrecy.
- Các lựa chọn CBC cũ khi có thể dùng AEAD hiện đại.
- Hash MD5 hoặc SHA-1 cho chữ ký mới.
- Khóa hoặc nhóm trao đổi khóa quá ngắn theo chính sách bảo mật hiện hành.

Không cố duy trì một danh sách cấm thủ công trong ứng dụng mà bỏ qua chính sách của JDK. Các thuật toán bị cấm cần được quản lý tập trung qua cấu hình bảo mật và bản cập nhật runtime.

## 5. Trao đổi khóa và named groups

Trong TLS 1.2 và TLS 1.3, ECDHE là cơ chế trao đổi khóa phổ biến để đạt forward secrecy. Mỗi phiên tạo bí mật tạm thời; việc lộ khóa riêng của chứng thư về sau không tự động làm lộ các phiên trước đó nếu quá trình tạo và xóa khóa tạm thời được thực hiện đúng.

Các named group phổ biến trên nền tảng hiện đại gồm:

- X25519.
- secp256r1 (NIST P-256).
- secp384r1 (NIST P-384).

Một số môi trường tuân thủ tiêu chuẩn riêng có thể yêu cầu nhóm khác. Không tự ép một named group chỉ vì nó có mặt trong một JDK; cần xét provider, peer và chính sách mật mã của tổ chức.

Tránh các nhóm yếu, tham số tự chọn không được kiểm tra hoặc kích thước khóa không đạt yêu cầu. Nếu cấu hình giới hạn nhóm, phải kiểm tra khả năng tương thích của cả client lẫn server.

## 6. Signature scheme và chứng thư

Cipher suite không thay thế chính sách chữ ký. TLS handshake và chứng thư cần thuật toán chữ ký được cả hai bên hỗ trợ và được chính sách chấp nhận.

Các hướng lựa chọn hiện đại thường gồm:

- RSA-PSS với kích thước khóa và hash phù hợp.
- ECDSA với đường cong và hash được provider/chính sách cho phép.
- EdDSA khi JDK, provider, PKI và peer hỗ trợ.

Không dùng chữ ký MD5 hoặc SHA-1 cho cấu hình mới. Kiểm tra cả thuật toán khóa, kích thước khóa, thuật toán chữ ký và đường dẫn chứng thư. Một cipher suite mạnh không thể bù cho chứng thư yếu hoặc trust anchor không đáng tin cậy.

Hai kiểm tra độc lập cần được giữ:

1. Trust manager xác minh chuỗi chứng thư và chính sách PKI.
2. Client xác minh danh tính endpoint/hostname theo giao thức ứng dụng.

Không tắt hostname verification để vượt qua lỗi SAN hoặc tên máy chủ không khớp.

## 7. Cấu hình protocol trên SSLEngine

**SSLEngine** cho phép đọc protocol được hỗ trợ và protocol đang bật:

```java
String[] supported = engine.getSupportedProtocols();
String[] enabled = engine.getEnabledProtocols();

System.out.println(Arrays.toString(supported));
System.out.println(Arrays.toString(enabled));
```

Không đồng nhất hai danh sách. Protocol được hỗ trợ chưa chắc đang bật; protocol đang bật cũng có thể bị giới hạn thêm bởi chính sách thuật toán của provider.

Ví dụ chọn giao thức từ allowlist hiện đại, đồng thời chỉ giữ giao thức đã được runtime bật:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

private static String[] intersect(
        String[] preferred, String[] available) {
    Set<String> availableSet =
            new HashSet<String>(Arrays.asList(available));
    List<String> selected = new ArrayList<String>();

    for (int i = 0; i < preferred.length; i++) {
        if (availableSet.contains(preferred[i])) {
            selected.add(preferred[i]);
        }
    }

    if (selected.isEmpty()) {
        throw new IllegalStateException(
                "No approved TLS protocol is enabled");
    }
    return selected.toArray(new String[selected.size()]);
}

String[] policyProtocols = {
        "TLSv1.3",
        "TLSv1.2"
};

engine.setEnabledProtocols(
        intersect(policyProtocols, engine.getEnabledProtocols()));
```

Đoạn code giữ nguyên giới hạn mà provider hoặc quản trị viên đã áp dụng, đồng thời bỏ protocol ngoài allowlist của ứng dụng. Nếu không còn protocol phù hợp, kết nối bị từ chối theo hướng fail closed.

Nếu chính sách triển khai chỉ cho phép TLS 1.3, allowlist phải chỉ có TLSv1.3. Không thêm TLS 1.2 như phương án dự phòng khi yêu cầu bảo mật hoặc quy định không cho phép.

## 8. Cấu hình cipher suite

**SSLEngine** cung cấp:

```java
String[] supportedSuites = engine.getSupportedCipherSuites();
String[] enabledSuites = engine.getEnabledCipherSuites();

System.out.println(Arrays.toString(supportedSuites));
System.out.println(Arrays.toString(enabledSuites));
```

Provider thường bật sẵn một tập suite đã được lựa chọn theo chính sách của runtime. Nên giữ mặc định an toàn này nếu ứng dụng không có yêu cầu tương thích hoặc tuân thủ cụ thể.

Nếu cần thu hẹp thêm, dùng allowlist đã được kiểm thử và giao với tập đang bật:

```java
String[] preferredSuites = {
        "TLS_AES_128_GCM_SHA256",
        "TLS_AES_256_GCM_SHA384",
        "TLS_CHACHA20_POLY1305_SHA256",
        "TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256",
        "TLS_ECDHE_ECDSA_WITH_AES_128_GCM_SHA256",
        "TLS_ECDHE_RSA_WITH_AES_256_GCM_SHA384",
        "TLS_ECDHE_ECDSA_WITH_AES_256_GCM_SHA384",
        "TLS_ECDHE_RSA_WITH_CHACHA20_POLY1305_SHA256",
        "TLS_ECDHE_ECDSA_WITH_CHACHA20_POLY1305_SHA256"
};

engine.setEnabledCipherSuites(
        intersect(preferredSuites, engine.getEnabledCipherSuites()));
```

Đây là ví dụ lọc thêm trên tập suite đã bật, không phải cấu hình bắt buộc. Nếu kết quả rỗng, không mở rộng tự động sang suite yếu; hãy xem lại JDK/provider và chính sách được triển khai.

Cipher suite phải tương thích với protocol được bật, chứng thư server, signature scheme, named group và khả năng của peer. Việc một suite xuất hiện trong danh sách supported không bảo đảm nó sẽ được thương lượng thành công.

## 9. Dùng SSLParameters để cấu hình đồng bộ

Trên JDK hiện đại, **SSLParameters** gom các tham số cho một kết nối:

```java
SSLParameters parameters = engine.getSSLParameters();
parameters.setProtocols(new String[] {
        "TLSv1.3",
        "TLSv1.2"
});
engine.setSSLParameters(parameters);
```

Ví dụ này minh họa API. Trong production, hãy lọc protocol theo allowlist và tập runtime cho phép như phần trước, thay vì giả định mọi provider đều hỗ trợ cả hai.

**SSLParameters** được bổ sung từ Java 6. Có thể dùng nó để cấu hình protocol, cipher suite, endpoint identification và algorithm constraints. Một số phương thức có từ Java 7 trở lên, chẳng hạn endpoint identification và algorithm constraints; cần kiểm tra phiên bản JDK tối thiểu của ứng dụng trước khi dùng.

Không tạo một SSLParameters mới với giá trị rỗng rồi vô tình xóa các tham số mặc định có ích. Lấy cấu hình hiện tại từ engine, thay đổi đúng phần cần thiết và đặt trở lại.

## 10. Chính sách thuật toán của JDK

JSSE không chỉ dựa vào danh sách protocol và cipher suite do ứng dụng đặt. JDK còn áp dụng các giới hạn thuật toán trung tâm.

Các security property thường cần biết:

| Property | Phạm vi |
| --- | --- |
| **jdk.tls.disabledAlgorithms** | Vô hiệu hóa protocol, cipher, khóa hoặc thuật toán trong TLS |
| **jdk.certpath.disabledAlgorithms** | Giới hạn thuật toán và khóa khi kiểm tra đường dẫn chứng thư |
| **jdk.tls.legacyAlgorithms** | Phân loại thuật toán cũ được ưu tiên thấp và chỉ có thể được dùng khi cần tương thích, tùy provider/chính sách |

Các property này nằm trong cấu hình security của JDK, thường được quản trị qua file **java.security** hoặc cấu hình security bổ sung. Chúng không đơn giản là các system property ứng dụng có thể tùy ý đặt bằng **System.setProperty()**.

Không xóa hoặc nới lỏng danh sách disabled algorithms chỉ để kết nối được với một peer cũ. Nếu có ngoại lệ, phải đánh giá rủi ro, giới hạn phạm vi, có thời hạn và được phê duyệt theo quy trình quản trị bảo mật.

### 10.1. Phân biệt disabled algorithms với cipher suites được bật

**getEnabledCipherSuites()** thể hiện suite được bật trên engine. Nhưng một suite hoặc thuật toán thành phần vẫn có thể bị từ chối bởi algorithm constraints trong quá trình handshake, ví dụ do khóa chứng thư quá ngắn hoặc chữ ký bị cấm.

Vì vậy:

- Ứng dụng đặt allowlist protocol/suite.
- JDK/provider áp dụng disabled algorithms và algorithm constraints.
- Trust manager kiểm tra chuỗi chứng thư.
- Endpoint identification kiểm tra hostname.

Các lớp kiểm soát này bổ sung cho nhau; không có một danh sách cipher suite nào thay thế toàn bộ chính sách.

## 11. AlgorithmConstraints cho chính sách riêng

JDK hiện đại cho phép đặt thêm **AlgorithmConstraints** trên **SSLParameters**. Cơ chế này phù hợp khi ứng dụng có yêu cầu bổ sung chặt hơn chính sách provider.

Ví dụ khái niệm:

```java
SSLParameters parameters = engine.getSSLParameters();
parameters.setAlgorithmConstraints(applicationConstraints);
engine.setSSLParameters(parameters);
```

**applicationConstraints** là implementation do ứng dụng cung cấp, kiểm tra các primitive và thuật toán theo chính sách đã được duyệt. Không viết một bộ lọc tự chế dựa trên so khớp chuỗi đơn giản rồi coi đó là kiểm soát mật mã đầy đủ.

**AlgorithmConstraints** và **SSLParameters.setAlgorithmConstraints()** có từ Java 7. Đây không phải API Java 5. Nếu không có yêu cầu chính sách riêng, giữ các ràng buộc mặc định của JDK thường an toàn và dễ bảo trì hơn.

## 12. Cấu hình named groups và signature schemes

Một số provider cho phép quản trị nhóm trao đổi khóa và thuật toán chữ ký bằng cấu hình riêng của JDK. Ví dụ, named groups có thể được điều khiển qua thuộc tính **jdk.tls.namedGroups** trên các JDK hỗ trợ.

Không nên đặt thuộc tính này chỉ dựa trên một danh sách sao chép từ môi trường khác. Trước khi giới hạn:

1. Kiểm tra JDK/provider có hỗ trợ các group dự định dùng.
2. Xác nhận peer tương thích.
3. Xác nhận chính sách PKI và yêu cầu tuân thủ cho phép.
4. Kiểm thử handshake, chứng thư và hiệu năng trên môi trường đại diện.
5. Có phương án rollback được kiểm soát nếu cấu hình gây gián đoạn.

Signature scheme chịu ảnh hưởng của chứng thư, provider, thuật toán khóa và chính sách bảo mật. Không nhầm việc bật cipher suite AES-GCM với việc đã cho phép chữ ký RSA-PSS hoặc ECDSA.

## 13. Cấu hình client và server nhất quán

Client và server không nhất thiết phải có cùng một danh sách cipher suite, nhưng phải có ít nhất một tổ hợp protocol, suite, key exchange, signature và certificate phù hợp để thương lượng.

Ví dụ cấu hình protocol trên hai engine:

```java
String[] allowedProtocols = {
        "TLSv1.3",
        "TLSv1.2"
};

clientEngine.setEnabledProtocols(
        intersect(allowedProtocols,
                clientEngine.getEnabledProtocols()));

serverEngine.setEnabledProtocols(
        intersect(allowedProtocols,
                serverEngine.getEnabledProtocols()));
```

Trong triển khai thực tế, server có thể cần suite tương ứng với chứng thư RSA hoặc ECDSA đang cài đặt. Client cần trust store và xác minh hostname. Server có thể yêu cầu mTLS nếu nghiệp vụ cần xác thực client bằng chứng thư.

Không giải quyết lỗi handshake bằng cách bật toàn bộ suite hỗ trợ. Hãy đọc alert và log provider, xác định chính xác thành phần không tương thích rồi sửa theo chính sách.

## 14. Kiểm tra cấu hình trước và sau handshake

Trước handshake, ghi nhận protocol và suite được bật:

```java
System.out.println(
        Arrays.toString(engine.getEnabledProtocols()));
System.out.println(
        Arrays.toString(engine.getEnabledCipherSuites()));
```

Sau khi handshake hoàn tất, lấy thông tin phiên đã thương lượng:

```java
SSLSession session = engine.getSession();

System.out.println("Protocol: " + session.getProtocol());
System.out.println("Cipher suite: " + session.getCipherSuite());
```

Thông tin sau handshake mới cho biết protocol và cipher suite thực tế được dùng. Không chỉ dựa vào cấu hình dự kiến hoặc danh sách supported.

Log vận hành nên ghi protocol, cipher suite, phiên bản JDK/provider và kết quả xác minh peer khi cần chẩn đoán. Không ghi private key, mật khẩu, session secret hoặc dữ liệu ứng dụng nhạy cảm.

## 15. Phân tích lỗi thương lượng

Một số nguyên nhân phổ biến:

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Không có protocol chung | Client/server bật tập protocol khác nhau | So sánh enabled protocols và chính sách runtime |
| Không có cipher suite chung | Allowlist hai bên không giao nhau | Kiểm tra suite enabled, protocol và provider |
| Không chọn được certificate | Key manager không có alias/chứng thư phù hợp | Kiểm tra key store, EKU, key usage và signature scheme |
| Chứng thư không được tin cậy | Trust anchor hoặc certificate path không hợp lệ | Kiểm tra trust store và certpath constraints |
| Hostname mismatch | SAN không khớp endpoint | Kiểm tra hostname và endpoint identification |
| Không có group chung | Named groups hai bên không giao nhau | Kiểm tra provider và cấu hình group |
| Signature algorithm bị từ chối | Thuật toán chữ ký hoặc kích thước khóa không đạt policy | Kiểm tra signature scheme và disabled algorithms |
| Một suite hiển thị enabled nhưng handshake vẫn lỗi | Thành phần suite bị algorithm constraints chặn hoặc không tương thích | Kiểm tra security property và log JSSE |

Không hạ cấp protocol hoặc bật thuật toán yếu như bước xử lý đầu tiên. Xác định nguyên nhân ở đúng lớp rồi điều chỉnh peer hoặc cấu hình theo ngoại lệ đã được đánh giá.

## 16. Kiểm thử chính sách TLS

Một bộ kiểm thử nên bao gồm:

- Kết nối thành công với TLS 1.3 khi hai bên hỗ trợ.
- Kết nối thành công với TLS 1.2 nếu chính sách cho phép fallback.
- Từ chối TLS 1.0/1.1 và SSL cũ.
- Từ chối cipher suite ngoài allowlist.
- Từ chối chứng thư không được tin cậy hoặc hết hạn.
- Từ chối hostname không khớp.
- Từ chối chứng thư/khóa/signature scheme bị disabled algorithms chặn.
- Kiểm tra hành vi khi không còn protocol hoặc suite chung.
- Xác minh protocol và cipher suite sau handshake.
- Kiểm tra client/server tương thích với provider và JDK mục tiêu.

Kiểm thử cả hai hướng kết nối khi ứng dụng vừa làm client vừa làm server. Cấu hình server an toàn không tự đảm bảo client outbound cũng xác minh peer đúng.

## 17. Những lỗi thường gặp

| Lỗi | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Nghĩ TLS đồng nghĩa TLS 1.3 | Tên context chỉ định họ protocol | Cấu hình và kiểm tra protocol được bật |
| Chỉ xem supported protocols | Supported không có nghĩa enabled | Kiểm tra cả enabled protocols |
| Cho phép TLS 1.0/1.1 để tương thích | Dùng protocol đã deprecated | Nâng cấp peer hoặc cô lập ngoại lệ có thời hạn |
| Chọn suite mà không xét certificate | RSA/ECDSA và signature scheme có thể không tương thích | Kiểm tra key manager, chứng thư và peer |
| Nghĩ TLS 1.3 suite chứa key exchange | TLS 1.3 tách suite khỏi group/signature | Kiểm tra từng thành phần thương lượng |
| Tự đặt một danh sách cipher suite toàn cục | Provider và workload có thể khác nhau | Giữ mặc định an toàn hoặc dùng allowlist đã kiểm thử |
| Xóa disabled algorithms khi handshake lỗi | Làm suy yếu toàn runtime | Tìm nguyên nhân và sửa peer/cấu hình đúng lớp |
| Chỉ kiểm tra trước handshake | Cấu hình dự kiến không phải kết quả thương lượng | Đọc SSLSession sau handshake |
| Ép named group không được peer hỗ trợ | Hai phía không có key exchange chung | Kiểm tra group/provider và yêu cầu tuân thủ |
| Dùng Java 5 runtime cho TLS hiện đại | Runtime không hỗ trợ TLS 1.3 và đã hết vòng đời | Triển khai trên JDK hiện đại còn được hỗ trợ |

## 18. Bài tập tự kiểm tra

1. Phân biệt protocol version, cipher suite, named group và signature scheme.
2. Vì sao TLS 1.3 cipher suite không thể hiện RSA/ECDSA hay key exchange?
3. Nêu các protocol nên cho phép trong một hệ thống mới.
4. Phân biệt suite TLS 1.2 ECDHE-RSA-AES-GCM với suite TLS 1.3 AES-GCM.
5. Vì sao forward secrecy là thuộc tính quan trọng?
6. Viết đoạn code lọc protocol theo allowlist và tập runtime đang bật.
7. Vì sao không nên bật mọi cipher suite mà provider hỗ trợ?
8. Phân biệt jdk.tls.disabledAlgorithms với jdk.certpath.disabledAlgorithms.
9. AlgorithmConstraints có vai trò gì và được bổ sung từ Java phiên bản nào?
10. Vì sao xác minh certificate chain chưa thay thế hostname verification?
11. Nêu các nguyên nhân khiến handshake không tìm được cipher suite chung.
12. Viết đoạn code đọc protocol và cipher suite thực tế từ SSLSession sau handshake.

## 19. Nguyên tắc áp dụng trong Java hiện đại

- Ưu tiên TLS 1.3; giữ TLS 1.2 khi cần tương thích và chính sách cho phép.
- Không bật SSLv3, TLS 1.0 hoặc TLS 1.1 trong hệ thống mới.
- Ưu tiên AEAD như AES-GCM hoặc ChaCha20-Poly1305 và key exchange có forward secrecy.
- Phân biệt cipher suite, named group, signature scheme và certificate path policy.
- Giữ mặc định an toàn của JDK/provider; chỉ dùng allowlist riêng khi đã kiểm thử tương thích.
- Tôn trọng jdk.tls.disabledAlgorithms và jdk.certpath.disabledAlgorithms; không nới lỏng tùy tiện.
- Xác minh cả certificate chain lẫn hostname theo giao thức.
- Kiểm tra enabled protocols/suites trước handshake và kết quả thực tế qua SSLSession sau handshake.
- Ghi rõ ngoại lệ tương thích, người chịu trách nhiệm và thời hạn loại bỏ.
- Triển khai trên JDK hiện đại còn được hỗ trợ; Java 5 chỉ là mốc xuất hiện của SSLContext/SSLEngine.

## Tài liệu tham khảo

- [Java SE 25 JSSE Reference Guide](https://docs.oracle.com/en/java/javase/25/security/java-secure-socket-extension-jsse-reference-guide.html) — protocol, cipher suite, provider và cấu hình JSSE.
- [Java SE 25 JDK Security Guide](https://docs.oracle.com/en/java/javase/25/security/java-security-overview.html) — chính sách bảo mật và cấu hình thuật toán của JDK.
- [Java SE 25 API – SSLEngine](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/SSLEngine.html) — protocol và cipher suite được hỗ trợ/bật.
- [Java SE 25 API – SSLParameters](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/SSLParameters.html) — cấu hình protocol, cipher suite và algorithm constraints.
- [RFC 8446 – TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446.html) — cipher suite, key exchange, signature scheme và handshake TLS 1.3.
- [RFC 5246 – TLS 1.2](https://www.rfc-editor.org/rfc/rfc5246.html) — cấu trúc cipher suite và thương lượng TLS 1.2.
- [RFC 8996 – Deprecating TLS 1.0 and TLS 1.1](https://www.rfc-editor.org/rfc/rfc8996.html) — lý do loại bỏ TLS 1.0 và TLS 1.1.
