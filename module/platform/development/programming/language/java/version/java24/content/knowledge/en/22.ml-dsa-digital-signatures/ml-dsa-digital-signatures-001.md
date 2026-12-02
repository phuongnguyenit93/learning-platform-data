# JEP 497: Triển khai chữ ký số ML-DSA kháng lượng tử trong Java 24 và JDK hiện hành

> **Chương:** Chữ ký số ML-DSA  
> **Module:** `JAVA_VERSION_JAVA24` — tìm hiểu các khả năng Java 24 hữu ích khi phát triển trên JDK mới, đặc biệt tính năng mật mã hậu lượng tử, cách đánh giá tính chuẩn hóa, tương thích và nâng cấp.  
> **Mốc đối chiếu:** 29/11/2026. [JEP 497 — Quantum-Resistant Module-Lattice-Based Digital Signature Algorithm](https://openjdk.org/jeps/497) được đưa vào **JDK 24** như hỗ trợ mật mã trong **Java Cryptography Architecture (JCA)**. Đây **không phải preview/incubator** và **không cần `--enable-preview`**. ML-DSA được chuẩn hóa trong **NIST FIPS 204 (2024)**; API JCA và ba bộ tham số ML-DSA-44/65/87 tiếp tục có giá trị ở JDK 25–27. Đáng chú ý, **JDK 27 đổi cách mã hóa khóa riêng PKCS #8 mặc định**, nên phải kiểm thử interoperability khi trao đổi khóa với JVM cũ.

## 1. ML-DSA là gì, JEP 497 giải quyết nhu cầu nào?

**ML-DSA** viết tắt của **Module-Lattice-Based Digital Signature Algorithm** — thuật toán chữ ký số khóa công khai dựa trên bài toán mạng mô-đun (*module lattices*), phát triển từ hướng nghiên cứu **CRYSTALS-Dilithium**. Đây là một phần của lộ trình **post-quantum cryptography (PQC)** nhằm xây dựng chữ ký được tin là kháng lại các cuộc tấn công từ máy tính lượng tử quy mô lớn.

Một chữ ký số có ba thao tác chính:

1. **Sinh cặp khóa**: một **private key** để ký và một **public key** để xác minh.
2. **Ký thông điệp**: chủ thể giữ private key tạo chữ ký ràng buộc với nội dung thông điệp.
3. **Xác minh**: bên nhận dùng public key **đã được tin cậy** và chữ ký để phát hiện nội dung bị sửa hoặc không khớp khóa.

Ví dụ ứng dụng: ký manifest phát hành phần mềm, thông điệp giữa hai dịch vụ, dữ liệu trao đổi giữa hệ thống, bản ghi cần xác minh nguồn gốc hoặc artifact lưu trữ dài hạn. Tuy nhiên, **chữ ký không mã hóa thông điệp**: nội dung có thể vẫn đọc được; cũng **không tự xác thực danh tính** của public key hoặc ngăn replay.

### 1.1. Vì sao cần chữ ký hậu lượng tử?

Các hệ thống chữ ký số phổ biến như RSA, ECDSA và EdDSA dựa trên những bài toán mật mã mà thuật toán lượng tử kiểu **Shor** có thể làm suy yếu khi xuất hiện máy tính lượng tử đủ mạnh và ổn định. ML-DSA dùng giả định toán học khác; **không có bằng chứng rằng nó miễn nhiễm mọi tấn công trong tương lai**, nhưng nó là thuật toán được NIST chuẩn hóa để đáp ứng nhu cầu chữ ký hậu lượng tử.

**JEP 497 làm gì?** Thay vì yêu cầu mỗi ứng dụng tự triển khai phép toán mạng, JDK cung cấp các **engine JCA chuẩn**:

- `KeyPairGenerator`: sinh cặp khóa ML-DSA.
- `KeyFactory`: khôi phục/chuyển khóa từ dạng mã hóa chuẩn.
- `Signature`: ký và xác minh theo ML-DSA.

Các dịch vụ được tích hợp qua provider **`SUN`** trong Oracle/OpenJDK JDK 24 trở lên, giúp code dùng các API `java.security.*` quen thuộc. Đây là thay đổi **thư viện/mật mã của JDK**, không phải một câu lệnh mới của ngôn ngữ Java.

### 1.2. Không nhầm ML-DSA với các cơ chế khác

| Thuật ngữ | Chức năng | Java 24 có gì liên quan? |
|---|---|---|
| **ML-DSA — FIPS 204** | **Chữ ký số**: ký, xác minh, kiểm tra toàn vẹn/xuất xứ theo public key đáng tin. | **JEP 497**, ba bộ tham số ML-DSA-44/65/87. |
| **ML-KEM — FIPS 203** | **Key encapsulation**: thỏa thuận/thiết lập vật liệu khóa cho mã hóa; **không ký**. | **JEP 496**, API và workflow khác. |
| **SLH-DSA — FIPS 205** | Chữ ký hậu lượng tử **dựa trên hash**, thiết kế và trade-off khác ML-DSA. | Không phải thuật toán mà JEP 497 thêm vào. |
| **RSA-PSS, ECDSA, Ed25519** | Các thuật toán chữ ký số cổ điển, đã được dùng rộng rãi. | Không bị JEP 497 xóa bỏ; kế hoạch di trú cần hỗ trợ hệ sinh thái. |
| **AES-GCM/TLS mã hóa** | Bảo mật tính bí mật và toàn vẹn trong kênh mã hóa phù hợp. | Không thể thay bằng ML-DSA; chữ ký và mã hóa giải quyết bài toán khác nhau. |

## 2. Chuẩn NIST FIPS 204 và ba bộ tham số ML-DSA

FIPS 204 được NIST công bố chính thức ngày **13/08/2024**. Chuẩn mô tả thuật toán **sinh khóa, ký và xác minh**, các tham số được phép và biểu diễn dữ liệu mật mã. FIPS 204 hiện có trang errata theo dõi cập nhật; với ứng dụng cần tuân thủ chính sách bảo mật, phải kiểm tra phiên bản văn bản và yêu cầu của tổ chức.

### 2.1. Mức an toàn, kích thước khóa và chữ ký

| Bộ tham số | NIST security category | Public key thô | Private key thô, dạng expanded | Chữ ký |
|---|---:|---:|---:|---:|
| **ML-DSA-44** | **2** | **1.312 byte** | **2.560 byte** | **2.420 byte** |
| **ML-DSA-65** | **3** | **1.952 byte** | **4.032 byte** | **3.309 byte** |
| **ML-DSA-87** | **5** | **2.592 byte** | **4.896 byte** | **4.627 byte** |

Nguồn: **FIPS 204, bảng kích thước khóa/chữ ký**. Các con số là kích thước **vật liệu khóa dạng thuật toán thô** và chữ ký; **không** phải kích thước cố định của `PublicKey.getEncoded()` (X.509/SPKI) hoặc `PrivateKey.getEncoded()` (PKCS #8), vì những encoding đó có thêm metadata, ASN.1/DER và có thể lưu seed thay cho expanded private key trên JDK mới.

**NIST category 2/3/5 không có nghĩa “44/65/87 bit bảo mật”.** Những ký hiệu này đặt tên các bộ tham số, còn category là mức độ kháng tấn công theo tiêu chí đánh giá của NIST. ML-DSA-87 có vật liệu/chữ ký lớn hơn và thường chi phí xử lý cao hơn; **không mặc định dùng bộ mạnh nhất cho mọi message** nếu payload, độ trễ, chứng thư và khả năng tương thích chưa được đánh giá.

### 2.2. Chọn bộ tham số như thế nào?

- **ML-DSA-44**: cân nhắc nếu chính sách chấp nhận category 2 và ưu tiên payload/footprint hơn các mức khác.
- **ML-DSA-65**: category 3, lựa chọn thực hành cân bằng và cũng là **mặc định KeyPairGenerator ML-DSA của provider SUN** nếu không khởi tạo tham số; trong sản phẩm nên **chọn tường minh** để tránh phụ thuộc defaults.
- **ML-DSA-87**: category 5, phù hợp chính sách yêu cầu mức cao hơn, đổi lại public key/chữ ký lớn hơn.

Quyết định cuối cùng cần theo **threat model**, thời hạn bảo vệ chữ ký, quy định doanh nghiệp, yêu cầu interoperability và công cụ quản lý khóa/PKI. Không xây quy tắc “chỉ dựa theo số byte” hoặc tự nâng tham số sau khi có signature: **khóa, chữ ký và bộ tham số phải khớp**.

### 2.3. “Pure ML-DSA” không đồng nghĩa “băm SHA-256 rồi ký”

FIPS 204 phân biệt **ML-DSA** và biến thể **HashML-DSA** có bước prehash được xác định rõ bởi chuẩn. Trong JCA, `Signature.getInstance("ML-DSA")` biểu thị thuật toán ML-DSA được provider triển khai.

**Không tự làm:**

```java
// KHÔNG xem đây là cách thay thế tương đương với ký thông điệp nguyên vẹn.
byte[] digest = java.security.MessageDigest.getInstance("SHA-256")
        .digest(message);
signature.update(digest); // Ký thông điệp "digest", khác ký "message".
```

Nếu ứng dụng cung cấp `digest` cho `Signature.update`, nó ký **chính những byte digest** như một thông điệp; không tự biến thành HashML-DSA chuẩn và không còn cùng thông điệp với bên xác minh dùng `message` gốc. Việc thiết kế protocol prehash/streaming/context phải dựa trên **chuẩn tương ứng và sự hỗ trợ cụ thể của provider**, không tự đặt ra dấu phân cách rồi tuyên bố tương đương FIPS.

## 3. JEP 497 được tích hợp vào Java Security như thế nào?

JCA sử dụng một **service provider interface**: code xin engine bằng **tên thuật toán** và JDK chọn provider có implementation phù hợp.

| JCA engine | Cách dùng ML-DSA | Tác dụng |
|---|---|---|
| **`KeyPairGenerator`** | `KeyPairGenerator.getInstance("ML-DSA")` | Tạo public/private key; chọn bộ tham số bằng `NamedParameterSpec`. |
| **`Signature`** | `Signature.getInstance("ML-DSA")` | `initSign/update/sign` hoặc `initVerify/update/verify`. |
| **`KeyFactory`** | `KeyFactory.getInstance("ML-DSA")` | Chuyển `X509EncodedKeySpec` / `PKCS8EncodedKeySpec` thành đối tượng khóa. |
| **`java.security.spec.NamedParameterSpec`** | `ML_DSA_44`, `ML_DSA_65`, `ML_DSA_87` | Chọn bộ tham số cho key pair. |
| **`java.security.Provider`** | `getProvider()` / `getService(...)` | Kiểm tra implementation nào thực sự được chọn trên JVM. |

Theo [Java Security Standard Algorithm Names](https://docs.oracle.com/en/java/javase/27/docs/specs/security/standard-names.html), các tên như `ML-DSA` và những tên chỉ định bộ tham số `ML-DSA-44`, `ML-DSA-65`, `ML-DSA-87` được ghi nhận cho các dịch vụ thích hợp. **Không** dùng `java.security.spec.DSAParameterSpec` (thuộc DSA cổ điển) để cấu hình ML-DSA; dùng **`NamedParameterSpec.ML_DSA_65`** hoặc một bộ tham số ML-DSA tương ứng.

### 3.1. Sơ đồ thông điệp được ký

```mermaid
flowchart LR
    A["Thông điệp M (byte[] đúng quy ước)"] --> S["Signer: Signature ML-DSA"]
    K["Private key ML-DSA-65"] --> S
    S --> O["Signature bytes"]
    O --> V["Verifier: Signature ML-DSA"]
    A --> V
    P["Public key được tin cậy"] --> V
    V --> R{"verify()?"}
    R -->|"true"| OK["Đúng thông điệp + đúng public key"]
    R -->|"false"| NO["Sai message / key / signature"]
```

Việc `verify()` trả true **chỉ** chứng minh chữ ký hợp lệ với **public key đã cung cấp** và message bytes tương ứng. Nếu kẻ tấn công tự tạo key pair rồi gửi kèm public key mới, phép xác minh vẫn có thể true — nhưng **không chứng minh danh tính mà hệ thống mong đợi**. Public key phải được ràng buộc qua trust store, chứng thư, chính sách phân phối khóa hoặc pinning thích hợp.

## 4. Ví dụ hoàn chỉnh: sinh khóa, ký và xác minh ML-DSA-65

Ví dụ chạy với **JDK 24 trở lên** mà **không có preview flag**. Kết quả gồm xác minh thành công, phát hiện sửa thông điệp, và phát hiện chữ ký từ một khóa không khớp.

Tạo file `MldsaQuickstart.java`:

```java
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.PublicKey;
import java.security.Signature;
import java.security.spec.NamedParameterSpec;
import java.util.Arrays;

public final class MldsaQuickstart {
    private static byte[] sign(byte[] message, java.security.PrivateKey privateKey)
            throws Exception {
        Signature signer = Signature.getInstance("ML-DSA");
        signer.initSign(privateKey);
        signer.update(message);
        return signer.sign();
    }

    private static boolean verify(
            byte[] message, byte[] signature, PublicKey publicKey)
            throws Exception {
        Signature verifier = Signature.getInstance("ML-DSA");
        verifier.initVerify(publicKey);
        verifier.update(message);
        return verifier.verify(signature);
    }

    public static void main(String[] args) throws Exception {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("ML-DSA");
        generator.initialize(NamedParameterSpec.ML_DSA_65);
        KeyPair signerKeys = generator.generateKeyPair();

        byte[] message = "invoice:1024|amount:1500|currency:VND"
                .getBytes(StandardCharsets.UTF_8);

        byte[] signature = sign(message, signerKeys.getPrivate());
        boolean originalValid =
                verify(message, signature, signerKeys.getPublic());

        byte[] tampered = Arrays.copyOf(message, message.length);
        tampered[tampered.length - 1] ^= 1; // đổi một byte
        boolean tamperedValid =
                verify(tampered, signature, signerKeys.getPublic());

        KeyPair otherKeys = generator.generateKeyPair();
        boolean wrongKeyValid =
                verify(message, signature, otherKeys.getPublic());

        System.out.println("Provider = "
                + Signature.getInstance("ML-DSA").getProvider().getName());
        System.out.println("Signature bytes = " + signature.length);
        System.out.println("Original valid = " + originalValid);
        System.out.println("Tampered valid = " + tamperedValid);
        System.out.println("Wrong key valid = " + wrongKeyValid);

        if (!originalValid || tamperedValid || wrongKeyValid) {
            throw new AssertionError("ML-DSA verification test failed");
        }
    }
}
```

Biên dịch và chạy:

```bash
java --version
javac --version
javac --release 24 MldsaQuickstart.java
java MldsaQuickstart
```

Kết quả điển hình trên Oracle/OpenJDK có provider SUN:

```text
Provider = SUN
Signature bytes = 3309
Original valid = true
Tampered valid = false
Wrong key valid = false
```

**Lưu ý khi đọc kết quả:**

- `3309` là kích thước chữ ký **ML-DSA-65 theo FIPS 204**; ký dùng tham số khác sẽ cho chiều dài khác.
- Provider có thể khác `SUN` nếu môi trường đã cài/ưu tiên nhà cung cấp khác; code sử dụng tên thuật toán để JCA chọn implementation.
- Nhiều implementation có thể sử dụng randomness trong quá trình ký, nên **không kiểm thử bằng cách đòi hai chữ ký phải có cùng nội dung byte**. Dùng `verify()` và vector kiểm thử được chuẩn hóa.
- Đối với chữ ký bị sai, `verify(...)` trả `false` theo hợp đồng thông thường; **đầu vào sai cấu trúc, khóa sai loại, provider không hỗ trợ** còn có thể ném exception. Phải xử lý cả hai.
- Demo dùng String cố định để trình bày; một hệ thống thật cần **byte representation canonical**, kiểm tra chống replay và xác thực nguồn public key, được trình bày ở phần sau.

### 4.1. Chọn bộ tham số và provider tường minh

Nếu sản phẩm yêu cầu mức khác, thay:

```java
generator.initialize(NamedParameterSpec.ML_DSA_44);
// hoặc:
generator.initialize(NamedParameterSpec.ML_DSA_87);
```

Không thay riêng `Signature` mà giữ private/public key không tương thích; trong cấu hình `Signature.getInstance("ML-DSA")`, provider dựa vào khóa để xử lý bộ tham số tương ứng.

Provider `SUN` mặc định dùng ML-DSA-65 khi `KeyPairGenerator` không được initialize; **vẫn nên initialize tường minh** theo chính sách bảo mật và metadata của hệ thống. Khi yêu cầu provider cụ thể đã được phê duyệt:

```java
KeyPairGenerator generator =
        KeyPairGenerator.getInstance("ML-DSA", "SUN");
```

Đây là lựa chọn **ràng buộc implementation** của Oracle/OpenJDK. Không hard-code `SUN` trong sản phẩm phải hỗ trợ provider/HSM khác nếu chưa xác nhận khả năng dùng của chúng. JCA tự chọn provider theo thứ tự cấu hình khi gọi overload không có tên provider.

## 5. Tại sao xác minh chữ ký chưa đủ cho một giao thức an toàn?

Giả sử dịch vụ A gửi một bản ghi thanh toán đã ký cho B. Một chữ ký hợp lệ chỉ có nghĩa:

> Những byte mà B xác minh khớp với chữ ký được tạo bởi private key tương ứng với public key B đang sử dụng.

Nó **không tự đảm bảo** B đang dùng public key của dịch vụ A, request chưa từng được xử lý, chính sách tenant hợp lệ hoặc bản ghi chưa hết hạn.

### 5.1. Đừng ký một chuỗi khó phân tích hoặc JSON không canonical

Ví dụ `"user=ab|role=c"` có thể bị phân tích khác nhau nếu trường chứa ký tự phân cách. Với JSON, hai biểu diễn có cùng ý nghĩa nghiệp vụ có thể khác thứ tự field, whitespace, mã hóa số hoặc Unicode normalization.

Một giao thức cần chọn **đúng dãy byte chuẩn** và giữ nhất quán giữa signer và verifier:

1. Định nghĩa **schema version** và thuật toán/bộ tham số được phép.
2. Định nghĩa thứ tự field, UTF-8 normalization, encoding của numbers/timestamps và phân cách rõ ràng.
3. Gắn **application protocol domain**, mục đích sử dụng, tenant/audience và nonce/expiry để tránh dùng chữ ký của context này trong context khác.
4. Bên xác minh phải kiểm tra **expiry, nonce/message ID**, quyền và trust của public key, không chỉ `Signature.verify`.
5. Không lấy raw HTTP body hoặc serialization tùy ý làm hợp đồng nếu những lớp trung gian có quyền chuẩn hóa/chỉnh sửa dữ liệu.

### 5.2. Mẫu canonical message có đóng khung chiều dài

Đây là mẫu độc lập để chuẩn hóa payload cho **giao thức ứng dụng tự định nghĩa**, không phải cách kích hoạt native FIPS 204 context string.

```java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;

public final class CanonicalMessage {
    private static void putUtf8(DataOutputStream out, String value)
            throws IOException {
        byte[] bytes = value.getBytes(StandardCharsets.UTF_8);
        out.writeInt(bytes.length);
        out.write(bytes);
    }

    public static byte[] build(
            String requestId, String audience, String payload)
            throws IOException {
        ByteArrayOutputStream buffer = new ByteArrayOutputStream();
        try (DataOutputStream out = new DataOutputStream(buffer)) {
            out.writeInt(1); // schema version
            putUtf8(out, "payments.authorize.v1"); // domain separation
            putUtf8(out, requestId);
            putUtf8(out, audience);
            putUtf8(out, payload);
        }
        return buffer.toByteArray();
    }
}
```

Trong giao thức thực tế, **thêm expiry và nonce đúng định dạng**, kiểm tra độ dài/giới hạn dữ liệu, nguồn public key và cách parse ở bên nhận. Đoạn mẫu minh họa length-prefixed fields để tránh nhập nhằng khi có ký tự phân cách; nó **không** bao gồm tất cả kiểm tra chống replay hay policy bảo mật của sản phẩm.

## 6. Quản lý và lưu trữ khóa qua `KeyFactory`

Ứng dụng thực tế không nên sinh key pair mới cho **mỗi** request nếu đang xây dựng danh tính ký ổn định. Thông thường private key do quy trình quản lý khóa/KMS/HSM cung cấp, còn public key được phân phối qua cơ chế đáng tin cậy.

JCA hỗ trợ biểu diễn phổ biến:

- **`X509EncodedKeySpec`**: **SubjectPublicKeyInfo (SPKI/X.509)** cho public key.
- **`PKCS8EncodedKeySpec`**: cấu trúc **PKCS #8** chứa private key.

### 6.1. Ví dụ round-trip trong JVM (không ghi secret ra ổ đĩa)

File `MldsaKeyRoundTrip.java`:

```java
import java.nio.charset.StandardCharsets;
import java.security.KeyFactory;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.Signature;
import java.security.spec.NamedParameterSpec;
import java.security.spec.PKCS8EncodedKeySpec;
import java.security.spec.X509EncodedKeySpec;

public final class MldsaKeyRoundTrip {
    public static void main(String[] args) throws Exception {
        KeyPairGenerator gen = KeyPairGenerator.getInstance("ML-DSA");
        gen.initialize(NamedParameterSpec.ML_DSA_65);
        KeyPair pair = gen.generateKeyPair();

        byte[] spki = pair.getPublic().getEncoded();
        byte[] pkcs8 = pair.getPrivate().getEncoded();
        if (spki == null || pkcs8 == null) {
            throw new IllegalStateException("Provider không cho xuất khóa");
        }

        KeyFactory factory = KeyFactory.getInstance("ML-DSA");
        PublicKey publicKey =
                factory.generatePublic(new X509EncodedKeySpec(spki));
        PrivateKey privateKey =
                factory.generatePrivate(new PKCS8EncodedKeySpec(pkcs8));

        byte[] message = "artifact:v1:sha256=demo"
                .getBytes(StandardCharsets.UTF_8);
        Signature signer = Signature.getInstance("ML-DSA");
        signer.initSign(privateKey);
        signer.update(message);
        byte[] signature = signer.sign();

        Signature verifier = Signature.getInstance("ML-DSA");
        verifier.initVerify(publicKey);
        verifier.update(message);
        if (!verifier.verify(signature)) {
            throw new AssertionError("Key round-trip không tương thích");
        }

        System.out.println("SPKI bytes: " + spki.length);
        System.out.println("PKCS#8 bytes: " + pkcs8.length);
        System.out.println("Round-trip: PASS");
    }
}
```

Chạy:

```bash
javac --release 24 MldsaKeyRoundTrip.java
java MldsaKeyRoundTrip
```

**Không dùng chiều dài của `pkcs8` để phán đoán key có cùng mức bảo mật.** PKCS #8 là dạng bao gói ASN.1 và từ JDK 27 có thể lưu **seed** hoặc **expanded key**. Một private key rất nhỏ được encode bằng seed **không có nghĩa** thuật toán ML-DSA-65 đột nhiên giảm strength.

### 6.2. Thay đổi có ảnh hưởng thực tế nhất khi nâng lên JDK 27

Theo [Oracle JDK 27 Release Notes, JDK-8347938](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html), JDK 27 hỗ trợ định dạng private key ML-DSA theo **RFC 9881** (ASN.1 CHOICE bên trong PKCS #8), với các cách biểu diễn:

| Chế độ encoding private key | Nội dung khái niệm | Tình huống |
|---|---|---|
| **`seed`** | Lưu seed đủ để tái tạo vật liệu private key. | **Mặc định JDK 27** khi sinh khóa; giảm kích thước lưu trữ private key nhưng JVM cũ có thể không hiểu. |
| **`expandedKey`** | Lưu vật liệu private key đã mở rộng. | Tương đương kiểu encoding khi ML-DSA được giới thiệu trên **JDK 24**; dùng khi cần tương thích JVM cũ. |
| **`both`** | Chứa cả seed và expanded form. | Có hỗ trợ trong JDK 27; cần chính sách và interoperability kiểm thử riêng. |

Chính sách encoding hiện hành được điều khiển bằng **security property hoặc system property** `jdk.mldsa.pkcs8.encoding`. Giá trị cho phép: `seed`, `expandedKey`, `both` (không phân biệt hoa/thường); nếu cùng tồn tại, **system property ưu tiên** so với security property.

Ví dụ trên **JDK 27** khi cần tạo khóa có encoding tương thích với các phiên bản cũ:

```bash
# JVM chạy bằng JDK 27, đặt property ngay khi khởi động:
java -Djdk.mldsa.pkcs8.encoding=expandedKey MldsaKeyRoundTrip
```

**Quy tắc migration:**

1. **JDK 27 mặc định `seed`**; các release cũ như JDK 24 có thể **không đọc được private key mới** trong biểu diễn này.
2. **JDK 27 có thể đọc** các private key ở cả ba cách biểu diễn được nêu trong tài liệu; vì vậy khóa `expandedKey` từ JDK cũ thường vẫn đọc được.
3. Nếu muốn **xuất khóa mới cho JVM cũ**, cấu hình `jdk.mldsa.pkcs8.encoding=expandedKey` và, khi chuyển khóa đã tồn tại, áp dụng **`KeyFactory.translateKey`** theo hướng dẫn release notes để tạo biểu diễn phù hợp. **Kiểm thử import trong chính JVM cũ.**
4. Phân biệt việc **ký/xác minh chữ ký** với việc **giải mã vật liệu khóa PKCS #8**. Có thể một chữ ký/khóa công khai tương thích giữa hai JVM nhưng private key do JVM mới xuất không import được vào JVM cũ.
5. Giới hạn cách xuất/di chuyển private keys, dùng KMS/HSM hoặc kho khóa được bảo vệ khi phù hợp. **PKCS #8 không tự đồng nghĩa file được mã hóa bằng mật khẩu**: xuất bytes trần có thể làm lộ private key.

**Không dùng mặc định seed mới như một bản nâng cấp trong suốt** cho các dịch vụ còn chạy JDK 24/25/26. Nếu khóa cần chuyển giữa các bản JDK, hãy ghi **source JDK, parameter set, format, provider và policy encoding** vào kiểm thử migration, không chỉ vào README.

## 7. Public key cần được tin cậy — và chữ ký không tự thay thế PKI

Để xác minh chữ ký của đối tác, trước hết phải có cách **ràng buộc một public key với danh tính được cho phép**:

- Chứng thư X.509 có **chuỗi tin cậy** và mục đích sử dụng phù hợp, nếu hệ thống PKI/TLS liên quan **thực sự hỗ trợ ML-DSA**.
- Danh sách public keys được phân phối qua cấu hình bảo mật, pinning hoặc key directory đã xác thực.
- Key identifier tham chiếu tới key record do **trusted key registry** giữ, không phải public key tùy ý do request tự đưa vào.
- Chính sách hiệu lực: rotation, revocation, tenant/role binding, incident response.

Ví dụ sai về mô hình tin cậy:

```java
// KHÔNG ĐỦ cho authentication:
// request mang cả message, signature và publicKey do chính client tự chọn.
boolean valid = verify(message, signature, clientSuppliedPublicKey);
// valid == true không chứng minh client là "payment-service".
```

Sơ đồ chuẩn:

```mermaid
flowchart TD
    R["Request (message, signature, keyId)"] --> K["Resolve keyId qua registry đáng tin"]
    K --> A{"Key còn hiệu lực, đúng tenant/audience?"}
    A -->|"Không"| X["Từ chối"]
    A -->|"Có"| V["Signature.verify đúng message bytes"]
    V --> C{"Cryptographic verification PASS?"}
    C -->|"Không"| X
    C -->|"Có"| P["Kiểm tra authorization, expiry, nonce"]
    P --> O["Chấp nhận hoặc từ chối theo chính sách"]
```

**Có `Signature.getInstance("ML-DSA")` không đồng nghĩa TLS handshake, mọi CA, HSM, Java KeyStore, `keytool`, `jarsigner`, hệ thống trust store và toàn bộ công cụ CI lập tức hỗ trợ ML-DSA.** Mỗi lớp có requirements riêng: algorithm identifiers, X.509 certificate/CSR encoding, trust manager, provider, protocol versions và hỗ trợ peer. Kiểm tra release notes/capabilities của đúng stack trước khi triển khai.

### 7.1. Đừng nhầm định dạng `X509EncodedKeySpec` với chứng thư X.509

`X509EncodedKeySpec` chứa **SubjectPublicKeyInfo**, chỉ cung cấp thông tin public key và OID thích hợp; nó **không** phải chứng thư được CA ký, không có chuỗi chứng thực và không chứng minh issuer/subject. Nếu cần xác minh bằng `X509Certificate`, việc validate chain, certificate policy và key usage là bước **riêng** với `Signature.verify`.

## 8. Quản lý vòng đời private key và tránh tiết lộ bí mật

**Public key có thể được phân phối**; **private key tuyệt đối không được log, commit vào repository hoặc truyền qua request không được bảo vệ**.

Checklist:

1. **Sinh khóa** bằng `KeyPairGenerator`/provider đáng tin, chọn tham số theo chính sách; không tự viết random generator hoặc dùng seed đoán được.
2. **Lưu trữ** private key trong KMS/HSM hoặc kho khóa có bảo vệ, quyền truy cập giới hạn theo vai trò ký.
3. **Kiểm soát xuất khóa**: `PrivateKey.getEncoded()` có thể trả `null` với non-extractable provider keys; đây là tính năng bảo vệ chứ không phải lỗi cần “bypass”.
4. **Không chuyển PKCS #8 raw** thành Base64 rồi coi đó là mã hóa bảo mật. Base64 chỉ là biểu diễn text.
5. **Không chia sẻ đối tượng `Signature` mutable giữa threads**; tạo instance riêng cho mỗi operation hoặc quản lý thread confinement theo hợp đồng provider.
6. **Tách key ID và policy khỏi message**: signer nào có quyền ký loại artifact nào, thời hạn và audience gì?
7. **Rotation và revocation**: giữ khả năng xác minh dữ liệu ký cũ bằng public key tương ứng, nhưng không tiếp tục dùng private key đã thu hồi.
8. **Backup/recovery và interoperability**: kiểm tra cả PKCS #8 seed/expanded encoding, quyền truy cập và khả năng phục hồi trên JVM dự kiến.

### 8.1. Lưu ý về FIPS 204 so với FIPS 140-3

Việc thuật toán **tuân theo FIPS 204** chỉ nói về **đặc tả thuật toán chữ ký**. Nó **không tự chứng minh provider/JVM/KMS đang dùng là một cryptographic module được FIPS 140-3 validated**. Nếu sản phẩm phải đáp ứng yêu cầu tuân thủ pháp lý, xác nhận module, phiên bản và môi trường hoạt động được chứng nhận theo chính sách tổ chức.

## 9. Tương thích giữa JDK và các provider

| Môi trường | Thư viện/API | Điều phải thử |
|---|---|---|
| **JDK 21/23** | Không có ML-DSA SUN implementation từ JEP 497. | Muốn ký/xác minh ML-DSA phải có provider/thư viện tương thích được đánh giá riêng; không compile code dựa vào `NamedParameterSpec.ML_DSA_65` rồi chạy như thể JDK cũ có sẵn. |
| **JDK 24** | JEP 497 thêm ML-DSA trong `SUN` provider; FIPS 204. | Chọn bộ tham số, ký/verify, test encoding, quản lý khóa. |
| **JDK 25–26** | API ML-DSA tiếp tục được hỗ trợ. | Regression, interop với source JDK và provider cụ thể. |
| **JDK 27** | API ML-DSA còn; **PKCS #8 private encoding mặc định đổi sang seed**. | Test nhập/xuất private key giữa JDK cũ và mới; cấu hình `jdk.mldsa.pkcs8.encoding` nếu cần; regression chữ ký. |
| **HSM/cloud KMS/third-party provider** | Có thể khác về mức hỗ trợ parameter sets, key extraction, Signature names. | Tên thuật toán, OID, encoding, latency, rotation, FIPS module status và failure modes. |
| **Hệ sinh thái certificate/TLS** | Không chỉ phụ thuộc JCA Signature. | X.509 path validation, certificate signature algorithms, client/server interoperability, TLS stack/vendor. |

### 9.1. Kiểm tra provider đang được chọn

File `MldsaProviderAudit.java`:

```java
import java.security.KeyFactory;
import java.security.KeyPairGenerator;
import java.security.Provider;
import java.security.Security;
import java.security.Signature;

public final class MldsaProviderAudit {
    public static void main(String[] args) throws Exception {
        KeyPairGenerator gen = KeyPairGenerator.getInstance("ML-DSA");
        KeyFactory factory = KeyFactory.getInstance("ML-DSA");
        Signature sig = Signature.getInstance("ML-DSA");

        System.out.println("KeyPairGenerator provider: "
                + gen.getProvider().getName());
        System.out.println("KeyFactory provider: "
                + factory.getProvider().getName());
        System.out.println("Signature provider: "
                + sig.getProvider().getName());

        for (Provider provider : Security.getProviders()) {
            if (provider.getService("Signature", "ML-DSA") != null) {
                System.out.println("Available Signature provider: "
                        + provider.getName());
            }
        }
    }
}
```

Chạy bằng **JDK 24+**:

```bash
javac --release 24 MldsaProviderAudit.java
java MldsaProviderAudit
```

Nếu `NoSuchAlgorithmException`, kiểm tra **đúng runtime JDK, provider list, cấu hình `java.security` và custom runtime image**. Không giải quyết bằng cách tự thêm thư viện nội bộ JDK không có cam kết hỗ trợ. Nếu hệ thống đòi provider đã được phê duyệt, kiểm tra `getProvider()` và **fail fast** khi provider ngoài chính sách được chọn.

## 10. Kiểm thử interoperability và nội dung bị sửa

Một kiểm thử đơn lẻ `sign → verify` trên cùng process chỉ chứng minh **một đường thành công**. Bài toán thực tế cần ma trận thử:

| Kiểm thử | Kỳ vọng |
|---|---|
| **ML-DSA-44, 65, 87** | Tạo khóa, ký/xác minh được theo đúng bộ tham số; signature length tương ứng FIPS 204. |
| **Đổi một byte trong message** | `verify` trả false hoặc xử lý đầu vào sai hợp lệ theo API; không chấp nhận dữ liệu bị chỉnh. |
| **Thay public key** | Chữ ký của A không verify với public key B. |
| **Thay chữ ký / cắt ngắn** | Bị từ chối (false hoặc exception đối với dữ liệu sai định dạng). |
| **Message UTF-8 và binary** | Hai phía ký/xác minh trên **cùng dãy byte**, không chỉ cùng String hiển thị. |
| **Khóa X.509/SPKI** | Import public key và xác minh lại với provider/stack đích. |
| **Private PKCS #8 JDK 24 → 27** | JDK 27 đọc được định dạng expanded cũ theo tài liệu. |
| **Private PKCS #8 JDK 27 → 24** | Seed encoding mặc định mới có thể **không được JDK 24 chấp nhận**; kiểm tra `expandedKey` khi cần. |
| **Provider khác / HSM** | Đối chiếu OID, key encoding, signature format, restrictions và error handling. |
| **Nhiều threads** | Dùng `Signature` riêng cho mỗi thao tác; không chia sẻ mutable engine. |
| **Kết quả bị replay** | Signature có thể vẫn hợp lệ, nhưng tầng nghiệp vụ từ chối nonce/message ID đã dùng hoặc hết hạn. |
| **Key rotation / revocation** | Key mới dùng để ký; key cũ chỉ xác minh khi chính sách còn cho phép. |
| **Quota/DoS** | Giới hạn message, signature và public key input; không cho request giả đẩy verify cost vô hạn. |

### 10.1. Tại sao không so sánh chữ ký theo byte?

FIPS 204 hỗ trợ các chiến lược liên quan đến randomness và domain; implementation thực tế có thể tạo ra các byte chữ ký khác nhau trên **cùng message và cùng key**. Vì thế test tốt là **verify → true**, **tamper → false** và đối chiếu với **known-answer test vectors** khi kiểm chứng chuẩn; không cố định kết quả `Base64(signature)` như một snapshot test trừ khi setup/thuật toán/nguồn randomness được kiểm soát bởi một phép thử chuẩn hóa.

### 10.2. Chọn canonical encoding có ảnh hưởng dài hạn

Ví dụ JSON khác whitespace nhưng cùng nội dung nghiệp vụ sẽ cho **chữ ký không tương thích** nếu hai phía ký raw bytes khác nhau. Khi ký payload nhiều dịch vụ:

- Đóng băng schema và canonicalization rules, có test vectors qua nhiều ngôn ngữ.
- Đưa version/algorithm/key ID/audience vào phần dữ liệu được xác thực, với quy tắc rõ ràng để tránh algorithm downgrade hoặc replay xuyên protocol.
- Ràng buộc public key trusted theo key ID, tenant và mục đích sử dụng; không để client tự quyết định thuật toán yếu hơn.
- Không dùng `toString()`, serialization mặc định hoặc thứ tự `HashMap` làm định dạng chữ ký.

## 11. Hiệu năng, dung lượng và kế hoạch triển khai

ML-DSA tạo chữ ký lớn hơn nhiều thuật toán chữ ký cổ điển thường gặp. Vì vậy phải tính cả **kích thước gói tin, chứng thư, dữ liệu lưu trữ, bandwidth, CPU ký/xác minh và khả năng cache**.

| Thành phần | Điều nên benchmark |
|---|---|
| **Key generation** | Thời gian sinh khóa, mức dùng SecureRandom, nhu cầu rotation. |
| **Signing** | p50/p95/p99 latency trên message lớn/nhỏ, CPU per signature. |
| **Verification** | CPU và p99 tại gateway hoặc endpoint nhận nhiều request. |
| **Signature payload** | 2.420/3.309/4.627 byte + metadata/protocol packaging, ảnh hưởng MTU, DB columns, event sizes. |
| **Public key distribution** | 1.312/1.952/2.592 byte key thô và overhead certificate/SPKI. |
| **Private key storage** | JDK 27 seed vs expanded encoding, KMS/HSM support, backup và restore. |
| **Cross-platform runtime** | JVM vendor, JDK patch, x86/AArch64, native crypto acceleration. |

Oracle JDK 27 ghi nhận các cải tiến SHA-3 intrinsics trên **x86-64 có AVX-512**, giúp tăng hiệu năng ML-DSA trong các microbenchmarks cụ thể. **Không áp các tỷ lệ microbenchmark đó cho mọi CPU hoặc service**: workload network/DB, payload, provider và CPU khác có thể cho kết quả rất khác. Đo trên môi trường deployment thực, giữ cùng parameter set và mức tải khi so JDK 24/27.

### 11.1. Lộ trình thử nghiệm nên có

```mermaid
flowchart TD
    A["Kiểm kê giao thức chữ ký và key inventory"] --> B["Chọn policy ML-DSA-44/65/87"]
    B --> C["POC trên JDK 24+ dùng JCA"]
    C --> D["Verify tampering + trusted public key"]
    D --> E["Interop SPKI/PKCS#8, JDK 24↔27"]
    E --> F["KMS/HSM/PKI và protocol compatibility"]
    F --> G["Load test CPU/latency/bandwidth"]
    G --> H["Canary, rotation, observability, rollback"]
```

**Không thực hiện “big bang migration”** từ RSA/ECDSA sang ML-DSA nếu clients, certificate authorities, HSM hoặc downstream services chưa hỗ trợ. Thiết kế **algorithm agility** và kế hoạch chuyển đổi giai đoạn: một thời gian có thể cần chấp nhận nhiều loại chữ ký theo chính sách được kiểm soát, hoặc cơ chế chữ ký kép/hybrid ở cấp giao thức **được đặc tả rõ**, không tự nối hai chữ ký rồi giả định an toàn.

## 12. Chẩn đoán lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| `NoSuchAlgorithmException: ML-DSA` | JVM trước 24 hoặc provider không hỗ trợ/đã bị loại khỏi danh sách. | Kiểm tra `java --version`, `getProvider()`, `Security.getProviders()`, đúng JDK 24+. |
| `NamedParameterSpec.ML_DSA_65` không tồn tại | Đang compile bằng API target trước JDK 24. | Dùng JDK 24+ và `javac --release 24` hoặc target mới hơn. |
| `InvalidAlgorithmParameterException` | Dùng `DSAParameterSpec` cổ điển hoặc bộ tham số không phù hợp. | Dùng `NamedParameterSpec.ML_DSA_44/65/87`. |
| `InvalidKeyException` khi ký/xác minh | Khóa sai loại/bộ tham số/provider hoặc private/public key không khớp. | Xác nhận engine, parameter set, public/private key origin và encoding. |
| `verify()` trả false | Message bytes, signature, key hoặc canonicalization không khớp. | So đúng bytes trước khi verify, key ID và signature format. |
| Cùng message nhưng chữ ký khác byte | Implementation có thể dùng randomness. | Kiểm thử bằng `verify`, không yêu cầu signature bytes giống tuyệt đối. |
| Khóa riêng JDK 27 không import được trên JDK 24 | JDK 27 dùng PKCS #8 **seed** mặc định, release cũ chỉ hiểu expanded. | Chọn encoding `expandedKey` khi export cho JDK cũ; test `KeyFactory.generatePrivate`. |
| `getEncoded() == null` | HSM/non-exportable key hoặc provider không hỗ trợ xuất raw encoding. | Sử dụng key handle/provider API phù hợp; không phá chính sách bảo vệ khóa. |
| Dùng `X509EncodedKeySpec` vẫn không có danh tính tin cậy | SPKI chỉ là public key, không phải certificate chain. | Validate CA/trust store hoặc dùng trusted key registry/pinning. |
| Chữ ký hợp lệ cho request bị gửi lại | Signature không có replay protection. | Ràng buộc expiry, nonce/message ID, audience và replay cache. |
| TLS/PKCS#12/keytool không nhận khóa ML-DSA | Không phải thành phần nào cũng hỗ trợ algorithm/OID/format. | Kiểm tra Java release, provider, toolchain, PKI và peer hỗ trợ thực tế. |
| Thời gian verify cao trên gateway | Signature bytes/CPU rate lớn, DoS hoặc bộ tham số quá cao. | Giới hạn input, rate-limit, benchmark và chọn policy. |
| Microbenchmark JDK 27 nhanh hơn nhưng production không đổi | Cải tiến SHA-3 intrinsic phụ thuộc CPU và workload. | Đo production-like p99/CPU, không lấy số AVX-512 làm SLA. |
| Hệ thống “đạt FIPS” chỉ vì dùng JEP 497 | FIPS 204 algorithm != FIPS 140 validated module. | Kiểm tra yêu cầu tuân thủ và chứng nhận provider/module riêng. |

## 13. Kiểm thử và vận hành trong CI/CD

### 13.1. Chuỗi kiểm tra tối thiểu

```text
[ ] Ghi rõ JDK vendor/version, provider và bộ tham số ML-DSA.
[ ] KeyPairGenerator, KeyFactory, Signature đều có implementation.
[ ] Sign/verify PASS cho thông điệp chuẩn (đúng byte[]).
[ ] Tampered message, wrong public key, malformed signature đều bị từ chối.
[ ] Public key lấy từ trust store hoặc registry được kiểm soát, không tin raw request.
[ ] Canonical encoding, schema version, audience, nonce/expiry được đặc tả.
[ ] Đã kiểm tra kích thước key/signature và giới hạn payload.
[ ] PKCS #8/SPKI interop giữa JDK24/25/26/27 và providers liên quan.
[ ] Biết chính sách JDK27 jdk.mldsa.pkcs8.encoding, có migration/backup.
[ ] Private key được quản lý bởi KMS/HSM/keystore phù hợp; không lộ logs.
[ ] Đã test key rotation, revocation, signer policy và retry/replay.
[ ] Load test signing/verifying, CPU, p95/p99, message size.
[ ] Nếu cần TLS/cert chain, đã test với đúng CA/peer/PKI stack.
[ ] Có rollback và cách xác minh signatures cũ sau chuyển đổi.
```

### 13.2. Kiểm thử nhiều bản JDK bằng artifact có thể tái hiện

Ứng dụng dùng APIs `NamedParameterSpec.ML_DSA_*` đòi **JDK 24+**. Có thể biên dịch với:

```bash
javac --release 24 MldsaQuickstart.java
java MldsaQuickstart
```

Trên build machine JDK 27, `--release 24` đảm bảo source/API target 24 cho code có khả năng chạy trên JDK 24, nhưng **không bảo đảm PKCS #8 private key do JDK 27 sinh ra đọc được trên JDK 24**. Phải kiểm thử **runtime** và **dữ liệu đầu vào/đầu ra** tách biệt với source compilation.

Với vật liệu khóa import/export trong production, nên có một fixture matrix kiểm tra:

| Sinh private key ở | Xuất encoding | Import thử ở | Kết quả mong đợi |
|---|---|---|---|
| JDK 24 | expanded form thời kỳ JEP 497 | JDK 27 | Được hỗ trợ theo release notes JDK 27. |
| JDK 27 | mặc định **seed** | JDK 27 | Được hỗ trợ. |
| JDK 27 | mặc định **seed** | JDK 24 | **Không bảo đảm** / thường không import được trên JDK cũ. |
| JDK 27 | cấu hình **expandedKey** | JDK 24 | Đường tương thích được Oracle hướng dẫn; phải test trong môi trường thật. |
| HSM/third-party provider | Có thể không cho export | JDK khác | Xác minh qua provider/HSM workflow; không giả định raw PKCS #8 tồn tại. |

Nếu test thất bại, hãy phân biệt **không parse được khóa** với **chữ ký sai**: hai loại lỗi cần cách xử lý khác. Không tự động tạo key mới trong vòng retry khi gặp lỗi import key đã tồn tại.

## 14. Các câu hỏi tự kiểm tra và bài tập

**Bài 1 — Đúng thuật toán:** ML-DSA dùng để ký hay thiết lập shared secret? Vì sao không thể thay nó bằng ML-KEM trong `Signature.getInstance`? *Gợi ý:* JEP 497 là chữ ký, JEP 496 là key encapsulation.

**Bài 2 — Tham số:** Dùng `NamedParameterSpec.ML_DSA_44`, `ML_DSA_65`, `ML_DSA_87` để tạo ba cặp khóa, ký cùng message và in độ dài chữ ký. Đối chiếu với bảng FIPS 204: **2.420 / 3.309 / 4.627 byte**.

**Bài 3 — Tính toàn vẹn:** Chạy `MldsaQuickstart`, thay một byte message và đổi public key. Giải thích vì sao hai lần verify phải bị từ chối, và vì sao nó vẫn chưa chứng minh danh tính ứng dụng.

**Bài 4 — Encoding:** Chạy `MldsaKeyRoundTrip` trên JDK 24 và JDK 27. Vì sao `pkcs8.length` có thể khác nhau dù đều là ML-DSA-65? *Gợi ý:* JDK 27 mặc định seed, còn encoding thời JDK 24 là expandedKey.

**Bài 5 — Cross-version:** Xuất khóa riêng từ JDK 27 rồi import trên JDK 24. Nếu lỗi, thử `-Djdk.mldsa.pkcs8.encoding=expandedKey` trên JDK 27 và lặp lại. Nêu sự khác biệt giữa **tương thích encoding khóa** và **tính đúng của chữ ký**.

**Bài 6 — Provider:** Dùng `MldsaProviderAudit` in tên provider của ba engine. Nếu JDK24 có provider `SUN` nhưng image tối giản không hỗ trợ, bạn sẽ kiểm tra những cấu hình nào?

**Bài 7 — Giao thức:** Thiết kế một signed event bao gồm domain, audience, timestamp, nonce, message ID và payload canonical bytes. Nêu cách ngăn replay và algorithm downgrade.

**Bài 8 — Security review:** Một service chấp nhận public key do client tự gửi và kiểm tra chữ ký rồi cấp quyền admin. Hãy chỉ ra lỗi mô hình tin cậy và thiết kế lại trusted key lookup.

**Bài 9 — FIPS:** Tại sao “thuật toán tuân FIPS 204” chưa chứng minh “JVM là FIPS 140-3 validated cryptographic module”? Hãy xác định những loại bằng chứng bổ sung cần có.

**Bài 10 — Hiệu năng:** Xây phép thử ký/xác minh theo ML-DSA-44/65/87 dưới tải tăng dần. Đo CPU, p50/p95/p99, payload bytes và chi phí storage; không lấy một run hoặc số benchmark AVX-512 từ máy khác làm kết luận của sản phẩm.

## 15. Tóm tắt áp dụng trên JDK hiện hành

**JEP 497 mở hỗ trợ ML-DSA theo FIPS 204 trong JDK 24 qua JCA chuẩn**. Với JDK 24–27, có thể dùng `KeyPairGenerator.getInstance("ML-DSA")`, chọn một trong ba bộ tham số qua `NamedParameterSpec`, ký bằng `Signature.initSign/update/sign` và xác minh bằng `Signature.initVerify/update/verify`. **Không cần preview flag**, cũng không cần tự cài đặt toán học mạng trong ứng dụng.

Để vận hành an toàn, quan trọng nhất là: **public key phải đáng tin**, thông điệp phải có **canonical bytes**, private key phải được bảo vệ, cần chống replay/đổi thuật toán và phải kiểm thử đầy đủ provider/PKI/KMS. **JDK 27 thay đổi mặc định mã hóa PKCS #8 của khóa riêng sang `seed`**, nên hệ thống trao đổi khóa giữa các JDK phải chuẩn bị tương thích `expandedKey` có kiểm soát hoặc nâng phía đọc khóa. **ML-DSA không thay ML-KEM hay AES/TLS**, và việc dùng FIPS 204 không tự bảo đảm provider đã được chứng nhận theo FIPS 140.

## 16. Nguồn chính thức

1. [OpenJDK — JEP 497: Quantum-Resistant Module-Lattice-Based Digital Signature Algorithm](https://openjdk.org/jeps/497) — phạm vi và quyết định đưa ML-DSA vào Java 24.
2. [Inside.java — JDK 24 Security Enhancements](https://inside.java/2025/04/08/jdk24-security-enhancements/) — SUN provider, JCA API mẫu, ba parameter sets.
3. [NIST — FIPS 204 (final, 13/08/2024)](https://csrc.nist.gov/pubs/fips/204/final) và [bản PDF](https://nvlpubs.nist.gov/nistpubs/FIPS/NIST.FIPS.204.pdf) — thuật toán, mức an toàn, kích thước key/signature, quy tắc ký/xác minh.
4. [Oracle JDK 24 — Java Security Standard Algorithm Names](https://docs.oracle.com/en/java/javase/24/docs/specs/security/standard-names.html) — tên chuẩn ML-DSA, `KeyPairGenerator`, `Signature`, `KeyFactory`.
5. [Oracle JDK 27 — Java Security Standard Algorithm Names](https://docs.oracle.com/en/java/javase/27/docs/specs/security/standard-names.html) — xác nhận tên thuật toán và bộ tham số hiện hành.
6. [Oracle JDK 27 — JDK Providers Documentation](https://docs.oracle.com/en/java/javase/27/security/oracle-providers.html) — provider SUN, mặc định ML-DSA-65, các dịch vụ được hỗ trợ.
7. [Oracle JDK 27 — Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html) — **JDK-8347938**, thay đổi PKCS #8 seed/expandedKey/both; tối ưu SHA-3/ML-DSA trên AVX-512.
8. [RFC 9881 — Internet X.509 Public Key Infrastructure — Algorithm Identifiers for ML-DSA](https://www.rfc-editor.org/rfc/rfc9881.html) — cách biểu diễn public/private keys và OIDs để interoperability.
9. [Oracle Java SE 27 — `KeyPairGenerator`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/KeyPairGenerator.html) — sinh khóa, initialize parameter spec.
10. [Oracle Java SE 27 — `Signature`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/Signature.html) — vòng đời init/update/sign/verify, điều kiện lỗi.
11. [Oracle Java SE 27 — `KeyFactory`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/KeyFactory.html) — import public/private key, `translateKey` và key specifications.
12. [Oracle Java SE 27 — `NamedParameterSpec`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/spec/NamedParameterSpec.html) — `ML_DSA_44/65/87`.
13. [NIST — PQC Standardization Project](https://csrc.nist.gov/projects/post-quantum-cryptography) — bối cảnh lựa chọn thuật toán PQC và các cập nhật chính thức.
14. [Oracle JDK 27 — Security Developer's Guide](https://docs.oracle.com/en/java/javase/27/security/) — kiến trúc JCA/JCE, provider và quản lý khóa.

> **Giới hạn bài học:** Mã Java trên dùng các API chuẩn và là ví dụ cho JDK 24+, nhưng trước khi đưa vào production cần kiểm thử trên đúng JDK/provider/HSM/CA/protocol. Kích thước key thô trong FIPS 204 không đồng nhất với ASN.1 encoding. Bước viết nội dung **STEP 4** không thay thế Content QA chuyên môn STEP 6 hay kiểm thử tương thích và an toàn của sản phẩm.
