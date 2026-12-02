# Ký và xác minh dữ liệu bằng java.security.Signature

> **Chương:** Chữ ký số ML-DSA · **Module:** `JAVA_VERSION_JAVA24` · **Cập nhật:** 29/11/2026.  
> Bài học triển khai **ML-DSA theo FIPS 204** với Java Cryptography Architecture (JCA): tạo cặp khóa, dùng `java.security.Signature` để ký và xác minh **đúng chuỗi byte**, phát hiện dữ liệu bị sửa, nạp khóa công khai và thiết kế ranh giới tin cậy. Đây là khả năng đã có từ **JDK 24** và tiếp tục sử dụng trên JDK 25–27; bài không giới thiệu API thử nghiệm/di sản đã bị thay thế.

## 1. ML-DSA trong Java 24 và tình trạng hiện nay

**JEP 497 — Quantum-Resistant Module-Lattice-Based Digital Signature Algorithm** đưa ML-DSA vào **JDK 24**. ML-DSA là thuật toán **chữ ký số khóa công khai hậu lượng tử**, được NIST tiêu chuẩn hóa trong **FIPS 204 (08/2024)**. Trong các bản OpenJDK/Oracle JDK hiện hành đến **JDK 27**, provider **`SUN`** cung cấp các implementation `KeyPairGenerator`, `KeyFactory` và `Signature` cho ML-DSA, cùng ba bộ tham số.

| Phiên bản | Khả năng ML-DSA | Ý nghĩa |
| --- | --- | --- |
| **JDK 24** | **JEP 497**, implementation chuẩn FIPS 204 qua JCA | Có thể dùng `Signature.getInstance("ML-DSA")`, không phải preview |
| **JDK 25 LTS** | Tiếp tục hỗ trợ ML-DSA | Lựa chọn hữu ích khi cần bản JDK LTS được cập nhật |
| **JDK 26–27** | Tiếp tục có ML-DSA qua JCA | Vẫn cần kiểm tra provider, interoperability và profile của hệ thống |
| JDK cũ hơn 24 | Không mặc định có implementation JEP 497 | Cần nâng JDK hoặc kiểm chứng provider bên ngoài phù hợp |

**Không cần** `--enable-preview`, `--add-modules jdk.incubator.*` hoặc cờ experimental cho ML-DSA trên JDK 24–27. Các JCA API liên quan ở `java.base`. **JDK 24 là non-LTS**, nên ứng dụng triển khai mới vào cuối 2026 nên chọn JDK còn được bảo trì và test trên **đúng vendor/build của runtime**.

**Ba thứ phải tách rời:**

- **ML-DSA / FIPS 204 / JEP 497**: tạo và kiểm tra **chữ ký số**, phục vụ integrity và xác thực người ký khi đã tin cậy khóa công khai.
- **ML-KEM / FIPS 203 / JEP 496**: tạo **shared secret** qua key encapsulation, không ký thông điệp.
- **KDF/HKDF / JEP 510 (chuẩn từ Java 25)**: dẫn xuất các khóa đối xứng, không xác minh chữ ký hay xác thực chứng thư.

FIPS 204 được công bố ngày **13/08/2024**. NIST công bố danh sách **errata nhỏ** vào tháng 7/2026; khi triển khai một protocol hoặc hệ thống tuân thủ cần đối chiếu **bản FIPS 204 và errata mới nhất**, nhưng điều này không khiến ML-DSA trong Java 24 bị coi là API lỗi thời.

**Nguồn:** [JEP 497](https://openjdk.org/jeps/497), [Inside Java — JDK 24 Security Enhancements](https://inside.java/2025/04/08/jdk24-security-enhancements/), [NIST FIPS 204](https://csrc.nist.gov/pubs/fips/204/final), [Oracle JDK 27 Providers](https://docs.oracle.com/en/java/javase/27/security/oracle-providers.html).

## 2. Mô hình ký và xác minh: chữ ký không phải mã hóa

Một cặp khóa ML-DSA gồm:

- **PrivateKey**: chỉ người ký (hoặc HSM/KMS được ủy quyền) sử dụng; nếu lộ, kẻ tấn công có thể tạo chữ ký giả mạo.
- **PublicKey**: đưa cho người xác minh; cần được ràng buộc vào **danh tính tin cậy** thông qua certificate chain, trusted registry hoặc pinning có quy trình xác minh.

Người ký dùng private key và **bytes của thông điệp** để tạo chữ ký. Người nhận lấy public key hợp lệ, **cùng bytes** và chữ ký để kiểm tra.

```mermaid
flowchart LR
    A["Dữ liệu gốc"] --> B["Mã hóa bytes có quy tắc"]
    C["PrivateKey ML-DSA (bí mật)"] --> D["Signature.initSign + update + sign"]
    B --> D
    D --> E["Chữ ký byte[]"]
    B --> F["Thông điệp bytes truyền tới người nhận"]
    E --> G["Signature.initVerify + update + verify"]
    F --> G
    H["PublicKey được tin cậy"] --> G
    G --> I{"verify trả true?"}
    I -- "Có" --> J["Kiểm tra thêm identity/policy/replay/expiry"]
    I -- "Không" --> K["Từ chối dữ liệu"]
```

**`verify(...) == true` chỉ chứng minh** chữ ký hợp lệ theo **khóa công khai được cung cấp** và **chuỗi byte đã cập nhật**. Nó **không tự chứng minh** public key thuộc về ai, certificate chưa hết hạn, người gửi được phép thực hiện hành động, thông điệp chưa bị phát lại (*replay*), hoặc nội dung là đúng về nghiệp vụ.

**Chữ ký số không mã hóa nội dung**: dữ liệu và public key có thể công khai; để bảo mật nội dung cần cơ chế mã hóa phù hợp, chẳng hạn AEAD với khóa từ một protocol trao đổi khóa.

## 3. Bộ tham số ML-DSA-44, ML-DSA-65 và ML-DSA-87

**ML-DSA-44/65/87** là các **parameter sets** của cùng họ thuật toán FIPS 204. Các hậu tố **44, 65, 87 không phải kích thước khóa tính bằng bit hoặc độ dài chữ ký**.

| Bộ tham số | Mức an toàn NIST | Public key dạng raw theo FIPS (byte) | Chữ ký raw (byte) |
| --- | --- | ---: | ---: |
| **ML-DSA-44** | Level 2 | 1.312 | 2.420 |
| **ML-DSA-65** | Level 3 | 1.952 | 3.309 |
| **ML-DSA-87** | Level 5 | 2.592 | 4.627 |

Đây là **kích thước biểu diễn raw FIPS 204**; public key xuất bằng `PublicKey.getEncoded()` theo **X.509 SubjectPublicKeyInfo (SPKI)** chứa thêm cấu trúc ASN.1/algorithm identifier nên **lớn hơn** con số raw. Chữ ký từ provider ML-DSA tuân thủ encoding chữ ký do FIPS 204 định nghĩa, không phải ASN.1 DER chứa cặp số nguyên kiểu một số thuật toán ECDSA.

**Lựa chọn phổ biến:** `ML-DSA-65` là điểm khởi đầu hợp lý cho nhiều ứng dụng cần mức Level 3; trong provider `SUN`, nếu `KeyPairGenerator.getInstance("ML-DSA")` được sử dụng **không gọi initialize**, mặc định là **ML-DSA-65** theo tài liệu Oracle. Tuy nhiên, **nên gọi initialize với `NamedParameterSpec` tường minh** để giao thức không phụ thuộc mặc định provider.

- `NamedParameterSpec.ML_DSA_44`
- `NamedParameterSpec.ML_DSA_65`
- `NamedParameterSpec.ML_DSA_87`

Không chọn chỉ bằng kích thước: phải xét **chính sách tổ chức**, tuổi thọ chữ ký, băng thông, chi phí xác minh, nhu cầu hỗ trợ của HSM/certificate stack và khả năng tương thích đối tác. **Không** thay `ML-DSA-65` thành `ML-DSA-87` giữa hai đầu mà không quy định cách đàm phán/nhận diện tham số.

**Nguồn:** [FIPS 204](https://csrc.nist.gov/pubs/fips/204/final), [Java 27 NamedParameterSpec](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/spec/NamedParameterSpec.html), [Oracle JDK 27 Standard Names](https://docs.oracle.com/en/java/javase/27/docs/specs/security/standard-names.html), [RFC 9964 — ML-DSA JOSE/COSE](https://www.rfc-editor.org/rfc/rfc9964.html).

## 4. Quy trình chuẩn của java.security.Signature

`Signature` là API JCA tổng quát cho chữ ký số. Đối với ML-DSA, chọn algorithm name `"ML-DSA"` hoặc tên cụ thể `"ML-DSA-65"` khi provider hỗ trợ.

| Bước | Người ký | Người xác minh | Ý nghĩa |
| --- | --- | --- | --- |
| Lấy engine | `Signature.getInstance("ML-DSA")` | `Signature.getInstance("ML-DSA")` | Đòi provider hỗ trợ FIPS 204 |
| Khởi tạo | `initSign(privateKey)` | `initVerify(publicKey)` | Ràng buộc đúng vai trò khóa |
| Cấp thông điệp | `update(bytes)` | `update(sameBytes)` | Phải **đúng cùng sequence byte** |
| Kết thúc | `byte[] sig = sign()` | `boolean ok = verify(sig)` | Ký tạo bytes; verify kiểm tra |
| Hậu kiểm | Lưu metadata/key ID theo chính sách | Kiểm tra trust, role, policy, replay | `verify==true` chưa đủ để chấp nhận hành động |

`Signature.update` có overload nhận `byte[]`, `byte[]` với offset/length, và `ByteBuffer`. Có thể gọi nhiều lần cho các đoạn liên tiếp; thứ tự ghép các đoạn phải **giống hệt** giữa ký và xác minh.

### 4.1. Các lỗi dùng sai API thường gặp

- **Không gọi `initSign`/`initVerify`** trước `update` hoặc `sign`/`verify` có thể gây `SignatureException`.
- **Gọi `initSign` với public key** hoặc `initVerify` với private key là sai role/kiểu API.
- **Ký chuỗi Unicode mà verifier sử dụng encoding khác**: khác bytes, `verify` trả `false`.
- **Sửa một byte, một dấu cách, thứ tự khóa JSON hay xuống dòng** sau ký: chữ ký không còn ứng với dữ liệu đã ký.
- **Dùng `SHA256withML-DSA`** như một tên JCA tự sáng tạo: đây **không phải tên ML-DSA chuẩn** trong Oracle algorithm names. Không đổi thông điệp thành hash SHA-256 rồi gọi `"ML-DSA"` với giả định đó là HashML-DSA.
- **So sánh hai chữ ký bằng `Arrays.equals` để kiểm tra tính đúng**: không nên. Kết quả có thể phụ thuộc randomization của provider; tính đúng được xác nhận bằng `verify`.
- **Chia sẻ một instance `Signature` cho nhiều request hoặc thread**: `Signature` giữ trạng thái của thông điệp hiện tại, không được dùng như singleton không đồng bộ. Tạo instance riêng theo từng phép ký/xác minh.

**Nguồn:** [Java 27 Signature Javadoc](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/Signature.html), [Java 27 Standard Algorithm Names](https://docs.oracle.com/en/java/javase/27/docs/specs/security/standard-names.html).

## 5. Ví dụ chạy được: tạo khóa, ký, xác minh, thử sửa nội dung và đổi khóa

File **`MldsaSignVerifyDemo.java`** dưới đây chỉ sử dụng **Java API chuẩn đã có từ JDK 24**. Nó ký **payload bytes đã có domain prefix**, kiểm tra cả thông điệp bị sửa và khóa công khai không khớp. Không cần preview flag.

```java
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.Signature;
import java.security.spec.NamedParameterSpec;
import java.util.Arrays;

public class MldsaSignVerifyDemo {
    private static byte[] contextBytes(String payload) {
        // Demo: prefix cố định để không ký nhầm thông điệp của giao thức khác.
        // Giao thức thực nên dùng format có version + length-prefix rõ ràng.
        return ("com.example.orders/v1\n" + payload)
                .getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] sign(PrivateKey key, byte[] bytes) throws Exception {
        Signature signer = Signature.getInstance("ML-DSA");
        signer.initSign(key);
        signer.update(bytes);
        return signer.sign();
    }

    private static boolean verify(PublicKey key, byte[] bytes, byte[] signature)
            throws Exception {
        Signature verifier = Signature.getInstance("ML-DSA");
        verifier.initVerify(key);
        verifier.update(bytes);
        return verifier.verify(signature);
    }

    public static void main(String[] args) throws Exception {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("ML-DSA");
        generator.initialize(NamedParameterSpec.ML_DSA_65);
        KeyPair signerKeys = generator.generateKeyPair();

        byte[] message = contextBytes("order=42;amount=120000;currency=VND");
        byte[] signature = sign(signerKeys.getPrivate(), message);

        if (!verify(signerKeys.getPublic(), message, signature)) {
            throw new AssertionError("Chữ ký hợp lệ phải được xác minh");
        }
        System.out.println("Original message: PASS");
        System.out.println("Signature size: " + signature.length + " bytes");

        byte[] tampered = message.clone();
        tampered[tampered.length - 1] ^= 1;
        if (verify(signerKeys.getPublic(), tampered, signature)) {
            throw new AssertionError("Dữ liệu sửa một byte phải bị từ chối");
        }
        System.out.println("Tampered message: REJECTED");

        KeyPair differentKeys = generator.generateKeyPair();
        if (verify(differentKeys.getPublic(), message, signature)) {
            throw new AssertionError("Public key không khớp phải bị từ chối");
        }
        System.out.println("Wrong public key: REJECTED");

        byte[] alteredSignature = Arrays.copyOf(signature, signature.length);
        alteredSignature[0] ^= 1;
        boolean accepted;
        try {
            accepted = verify(signerKeys.getPublic(), message, alteredSignature);
        } catch (java.security.SignatureException e) {
            // Provider có thể từ chối chữ ký bị hỏng về định dạng.
            accepted = false;
        }
        if (accepted) {
            throw new AssertionError("Chữ ký bị thay đổi phải bị từ chối");
        }
        System.out.println("Modified signature: REJECTED");
    }
}
```

Chạy bằng **JDK 24, 25 hoặc mới hơn** có provider ML-DSA:

```text
java -version
javac MldsaSignVerifyDemo.java
java MldsaSignVerifyDemo
```

**Kỳ vọng:** lần xác minh nguyên bản thành công; message, public key, signature bị sửa sẽ bị từ chối. Trên `ML-DSA-65` theo FIPS 204, chữ ký raw dài **3.309 byte** (ứng dụng in `signature.length`). Các chương trình demo không ghi **`PrivateKey.getEncoded()`** ra console hay tệp.

### Vì sao cố ý không dùng `initSign(key, new SecureRandom())` trong mã ngắn?

`Signature.initSign(PrivateKey, SecureRandom)` là một overload hợp lệ nếu cần truyền nguồn random theo hợp đồng provider. Mã sử dụng `initSign(key)` cho phép provider chọn cơ chế ký đúng cấu hình. **Không suy** từ việc gọi overload nào rằng mọi provider tạo chữ ký deterministic hoặc randomized giống nhau, và không dựa vào tính ngẫu nhiên của signature bytes như nguồn entropy của giao thức.

FIPS 204 có các quy tắc riêng về randomness và variant; nếu cần đáp ứng profile pháp lý/certification cụ thể, kiểm tra provider, FIPS validation/module boundary và protocol. **Có implementation theo FIPS 204 không tự đồng nghĩa toàn bộ sản phẩm/JVM đã được FIPS 140-3 chứng nhận.**

## 6. Ký dữ liệu có cấu trúc: chính xác cái gì đang được ký?

Trong hệ thống API/event processing, thông điệp thường chứa JSON, metadata, timestamps hoặc các trường định danh. **Chữ ký xác thực bytes**, không xác thực “ý nghĩa trông có vẻ tương đương”.

Ví dụ hai chuỗi sau có thể được parser hiểu là cùng JSON:

```json
{"orderId":42,"status":"paid"}
```

```json
{ "status": "paid", "orderId": 42 }
```

Nhưng **khác bytes**. Nếu ký serialization thứ nhất rồi verifier tự serialize object thành chuỗi thứ hai, `verify` sẽ thất bại.

### 6.1. Chọn một giao thức canonical serialization

Một hệ thống nên quy định rõ:

- **Charset:** UTF-8; không dùng `String.getBytes()` theo charset mặc định.
- **Version:** đưa version của message/key schedule vào **dữ liệu được ký**, không chỉ vào metadata không xác thực.
- **Field boundaries:** length-prefix hoặc canonical JSON/CBOR theo chuẩn; tránh nối `"id=1"+"23"` với `"id=12"+"3"`.
- **Trạng thái bên ngoài payload:** algorithm, keyId, timestamp, audience, permission, expiry và transactionId phải được **ràng buộc an toàn** vào bytes được ký hoặc một envelope được đặc tả.
- **Không thay đổi bytes sau ký:** line endings, Unicode normalization, JSON number formatting, whitespace và thứ tự trường phải được thống nhất.
- **Không xác minh một object rồi xử lý object khác:** chống kiểu lỗi *verify one thing, execute another*.

Một ví dụ có length-prefix dùng Java chuẩn:

```java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;

static byte[] encodeSignedEnvelope(
        String domain, String keyId, long timestampMillis, byte[] payload)
        throws IOException {
    var output = new ByteArrayOutputStream();
    try (var data = new DataOutputStream(output)) {
        writeUtf8Field(data, domain);
        data.writeInt(1);                  // Protocol version.
        writeUtf8Field(data, "ML-DSA-65");
        writeUtf8Field(data, keyId);
        data.writeLong(timestampMillis);
        data.writeInt(payload.length);
        data.write(payload);
    }
    return output.toByteArray();
}

static void writeUtf8Field(DataOutputStream out, String text)
        throws IOException {
    byte[] value = text.getBytes(StandardCharsets.UTF_8);
    out.writeInt(value.length);           // Big-endian, không mơ hồ.
    out.write(value);
}
```

Đặt các phương thức này **trong một class** để chạy. Với input không tin cậy, cần giới hạn độ dài từng field/payload trước khi allocate hoặc decode, và dùng đúng cùng encoding khi tạo lại bytes để verify.

**Điểm quan trọng:** Ví dụ này là *application-level domain separation* bằng prefix **nằm trong bytes được ký**. Nó **không phải** cách cấu hình tham số `ctx` nội bộ của FIPS 204. Các tên JCA `ML-DSA` / `ML-DSA-65` của provider JDK được sử dụng theo profile được hỗ trợ; không giả định chúng hỗ trợ `HashML-DSA` hoặc context parameter tùy ý. Nếu dùng JOSE/COSE/X.509, phải tuân thủ encoding/domain rules của **chuẩn giao thức đó**, không áp tùy tiện format minh họa lên trên.

### 6.2. Tại sao keyId phải đi kèm chính sách tin cậy?

Dữ liệu truyền qua mạng có thể chứa `keyId="billing-signer-2026"`. Nhưng nếu người gửi **tự chọn cả keyId và public key** mà verifier tin luôn, kẻ tấn công có thể:

1. Tự tạo cặp ML-DSA mới.
2. Ký nội dung giả mạo bằng private key của mình.
3. Gửi public key tương ứng cùng chữ ký.
4. Khiến một verifier ngây thơ nhận `verify==true` và coi chữ ký là của công ty.

**Giải pháp:** Verifier chọn public key từ **trusted registry/cert chain đã xác minh** theo keyId nằm trong danh sách cho phép, đánh giá issuer, key usage, signature algorithm/param set, key validity, authorization của signer cho loại hành động đó. Public key được kèm trong envelope chỉ là **candidate key**, chưa là trusted key.

## 7. Xử lý thông điệp lớn bằng update nhiều lần

`Signature.update(...)` có thể nhận nhiều đoạn bytes liên tiếp; không bắt buộc tải toàn bộ tệp hàng gigabyte vào heap. Code dưới đây minh họa ký **chuỗi byte có version prefix** và stream file. Hai phía phải cập nhật **đúng cùng bytes theo đúng thứ tự**.

```java
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.Signature;

public final class MldsaFileSignatures {
    private static final byte[] DOMAIN =
            "com.example.artifacts/v1\n".getBytes(StandardCharsets.UTF_8);

    private static void updateFromFile(Signature engine, Path path)
            throws IOException, java.security.SignatureException {
        byte[] buffer = new byte[64 * 1024];
        try (InputStream in = Files.newInputStream(path)) {
            int n;
            while ((n = in.read(buffer)) != -1) {
                if (n > 0) engine.update(buffer, 0, n);
            }
        }
    }

    public static byte[] signFile(Path path, PrivateKey key) throws Exception {
        Signature signer = Signature.getInstance("ML-DSA");
        signer.initSign(key);
        signer.update(DOMAIN);
        updateFromFile(signer, path);
        return signer.sign();
    }

    public static boolean verifyFile(
            Path path, PublicKey key, byte[] signature) throws Exception {
        Signature verifier = Signature.getInstance("ML-DSA");
        verifier.initVerify(key);
        verifier.update(DOMAIN);
        updateFromFile(verifier, path);
        return verifier.verify(signature);
    }
}
```

**Những rủi ro còn lại với file streaming:**

- File có thể thay đổi **trong quá trình đang đọc**, tạo chữ ký cho dữ liệu không nhất quán. Để có snapshot nhất quán, sử dụng file bất biến, atomic rename, content-addressed storage hoặc cơ chế khóa/snapshot của hệ thống file.
- Đọc file **một lần để verify, một lần để xử lý** có thể gây lỗi **time-of-check/time-of-use (TOCTOU)** nếu file đã bị thay. Chỉ xử lý bản bytes/file snapshot đã xác minh.
- Input rất lớn có rủi ro DoS; giới hạn size, bytes read, timeout, client throttling và dùng resource quotas.
- Không tự hash file bằng SHA-256 rồi gọi `Signature.update(digest)` như thể đó là cùng thuật toán ML-DSA trên file gốc. Khi đó **thông điệp được ký là digest**, không phải file; HashML-DSA theo FIPS 204 có encoding/domain rules riêng. Chỉ làm pre-hash khi có **protocol được chuẩn hóa và provider triển khai đúng**.

## 8. Public key encoding và xác minh bên nhận

Người ký thường phát hành public key dưới dạng **X.509 SubjectPublicKeyInfo (SPKI)** do `getEncoded()` cung cấp. Java `KeyFactory` có thể dựng lại `PublicKey` từ `X509EncodedKeySpec`.

Ví dụ **chỉ dùng public key**, không cần export private key:

```java
import java.security.KeyFactory;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.PublicKey;
import java.security.Signature;
import java.security.spec.NamedParameterSpec;
import java.security.spec.X509EncodedKeySpec;

public class MldsaPublicKeyRoundTrip {
    public static void main(String[] args) throws Exception {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("ML-DSA");
        generator.initialize(NamedParameterSpec.ML_DSA_65);
        KeyPair pair = generator.generateKeyPair();

        byte[] spki = pair.getPublic().getEncoded();
        if (spki == null) {
            throw new IllegalStateException("Provider không xuất SPKI");
        }

        PublicKey restored = KeyFactory.getInstance("ML-DSA")
                .generatePublic(new X509EncodedKeySpec(spki));

        byte[] data = "verified artifact bytes"
                .getBytes(java.nio.charset.StandardCharsets.UTF_8);

        Signature signer = Signature.getInstance("ML-DSA");
        signer.initSign(pair.getPrivate());
        signer.update(data);
        byte[] sigBytes = signer.sign();

        Signature verifier = Signature.getInstance("ML-DSA");
        verifier.initVerify(restored);
        verifier.update(data);
        if (!verifier.verify(sigBytes)) {
            throw new AssertionError("Không xác minh được bằng public key khôi phục");
        }
        System.out.println("Public key SPKI round-trip: PASS");
    }
}
```

```text
javac MldsaPublicKeyRoundTrip.java
java MldsaPublicKeyRoundTrip
```

**`X509EncodedKeySpec` không phải chứng thư X.509.** Nó chứa **public key + algorithm identifier**, không có issuer, certificate chain hoặc chính sách tin cậy. Một `Certificate` dạng X.509 phải được xác minh riêng bằng PKIX trust store/chain validation, validity, key usage, revocation theo profile và yêu cầu ứng dụng trước khi dùng làm bằng chứng danh tính.

JCA cũng có `Signature.initVerify(Certificate)`; phương thức này có thể kiểm tra một số ràng buộc key usage của certificate, nhưng **không thay `CertPathValidator`**, không tự khẳng định certificate được cấp bởi CA tin cậy. Đối với chứng thư ML-DSA, [RFC 9881](https://www.rfc-editor.org/rfc/rfc9881.html) quy định algorithm identifiers cho public key và chữ ký; việc thư viện PKI/CA/consumer có hỗ trợ profile đó cần kiểm thử end-to-end.

### 8.1. Khóa riêng: tránh export để sao chép không kiểm soát

- `PrivateKey.getEncoded()` **có thể** trả về encoded private key trong một số provider, nhưng không phải thao tác cần có để ký; những bytes đó phải coi là dữ liệu bí mật cấp cao.
- Với HSM/KMS/PKCS#11, khóa có thể **không trích xuất được**; kiểm tra provider hỗ trợ ML-DSA thực tế, không giả định mọi token đã có cơ chế FIPS 204.
- Kiểm tra policy tạo khóa, exportability, phân quyền ký, backup/restore, key rotation, key destruction, audit và rate limits.
- Không lưu raw private key trong mã nguồn, test fixture công khai, environment variables/logs nếu có lựa chọn vault/HSM thích hợp.
- Với keystore file được hỗ trợ bởi provider, giới hạn quyền file, dùng key-store password/OS secret store đúng cách, và kiểm tra khả năng load **cả private/public key lẫn cert chain** trên JDK đích.

Lưu ý độ dài public key trong bảng FIPS 204 là **raw format**. `spki.length` thường lớn hơn, và `PrivateKey.getEncoded()` có thể khác biểu diễn raw/seed FIPS. Không dựa vào chiều dài encoded key để suy bộ tham số một cách không kiểm chứng; lấy algorithm identifier hoặc metadata đã xác thực.

## 9. Kiểm thử trường hợp âm (negative tests) là bắt buộc

Chỉ test `verify==true` trên dữ liệu tự ký là **chưa đủ**. Trước khi cho phép thanh toán, cài đặt phần mềm hay chấp nhận sự kiện đã ký, nên kiểm tra:

| Test | Dữ liệu/điều kiện | Kết quả mong đợi |
| --- | --- | --- |
| **Happy path** | Cùng public key và cùng bytes | `verify==true` |
| **Sửa payload** | Flip một byte trong thông điệp | `verify==false` |
| **Sửa signature** | Flip một byte chữ ký | `false` hoặc lỗi input/provider theo hợp đồng |
| **Sai public key** | Keypair khác cùng ML-DSA-65 | `verify==false` |
| **Sai key parameter set** | Đưa key khác set hoặc tên signature không tương thích | Có thể `InvalidKeyException`; phải **fail closed** |
| **Sai encoding** | UTF-8 so với normalization/line ending khác | `verify==false` |
| **Sai domain/version** | Payload đúng nhưng prefix khác | `verify==false` |
| **Truncated signature** | Chữ ký bị cắt | `false` hoặc `SignatureException` tùy provider |
| **Metadata/expiry** | Chữ ký đúng nhưng đã hết hạn hoặc audience sai | **Ứng dụng từ chối**, dù crypto verify có thể true |
| **Replay** | Chữ ký và bytes hợp lệ được gửi lại | **Ứng dụng từ chối** nếu nonce/sequence đã dùng |
| **Trusted key** | Một key hợp lệ nhưng không thuộc trust store/role | **Từ chối**, không chấp nhận chỉ vì `verify==true` |
| **Provider missing** | JDK/ảnh runtime không có ML-DSA provider | `NoSuchAlgorithmException`; fail closed |

### 9.1. Phải xử lý lỗi tách biệt khỏi kết quả false

`Signature.verify(byte[])` trả **boolean** khi phép kiểm tra kết thúc bình thường. Dữ liệu sai thông thường khiến kết quả **false**; lỗi trạng thái, dạng chữ ký không hợp lệ hoặc implementation/provider có thể gây exception. **Không** được bắt mọi `Exception` rồi gán `true` hoặc bỏ qua lỗi để tiếp tục xử lý.

```java
static boolean trustedVerify(
        java.security.PublicKey trustedKey, byte[] message, byte[] signature)
        throws java.security.GeneralSecurityException {
    // trustedKey đã được chọn qua trust-policy trước khi vào đây.
    java.security.Signature verifier =
            java.security.Signature.getInstance("ML-DSA");
    verifier.initVerify(trustedKey);
    verifier.update(message);
    return verifier.verify(signature);
}
```

Phương thức trên đặt trong class. Ở tầng API, exception được ghi nhận với **loại lỗi**, request ID và lý do chung, **không log private key, raw signed tokens nhạy cảm hoặc dữ liệu bí mật**. Lỗi provider/algorithm không có cơ chế “fallback tự động chấp nhận”.

### 9.2. Không tái sử dụng instance Signature giữa các phiên/request

`Signature` có state: uninitialized → signing/verifying → update → sign/verify. Dùng một instance trong cache/singleton rồi hai virtual threads cùng gọi `update` là một lỗi khó phát hiện: dữ liệu có thể bị trộn, dẫn đến chữ ký sai hoặc hành vi không xác định.

**Quy tắc rõ ràng:** mỗi phép ký/xác minh tạo instance `Signature.getInstance(...)` mới, hoặc dùng một cơ chế pooling có lifecycle và synchronization được kiểm thử rất kỹ; trong đa số ứng dụng, dùng instance riêng đơn giản và an toàn hơn.

## 10. Xác thực nguồn khóa và ranh giới giao thức

Để ứng dụng thực sự có tính **authenticity**, cần cả **cryptographic verification** lẫn **trust binding**:

```mermaid
flowchart TD
    A["Nhận payload, signature, keyId, algorithm"] --> B["Đọc format có giới hạn kích thước"]
    B --> C["Tra keyId trong registry tin cậy hoặc validate PKIX"]
    C --> D{"Key đủ quyền cho loại dữ liệu này?"}
    D -- "Không" --> E["Reject"]
    D -- "Có" --> F["Kiểm tra algorithm/param set trong policy"]
    F --> G["Tạo đúng bytes được ký"]
    G --> H["Signature.initVerify + update + verify"]
    H --> I{"Kết quả true?"}
    I -- "Không / exception" --> E
    I -- "Có" --> J["Kiểm tra expiry, nonce/replay, audience, permission"]
    J --> K{"Chấp nhận theo chính sách?"}
    K -- "Có" --> L["Thực hiện hành động trên đúng payload đã xác minh"]
    K -- "Không" --> E
```

### 10.1. Signature không chống replay nếu thông điệp không có fresh data

Một thông điệp hợp lệ **có thể bị gửi lại**. Chữ ký vẫn đúng cho bytes cũ. Ứng dụng nhạy cảm nên quy định:

- **timestamp/expiry** được đưa vào bytes được ký và kiểm tra clock-skew.
- **transactionId/nonce/sequence number** được đưa vào bytes được ký, có trạng thái chống phát lại (replay cache hoặc idempotency store).
- **audience, purpose và tenant/service ID** được đưa vào payload đã xác thực.
- **Quy tắc key rotation/revocation**: không tiếp tục chấp nhận khóa đã bị thu hồi chỉ vì chữ ký cũ vẫn đúng toán học.
- **Không nhầm ML-DSA domain separation với authorization**: prefix dữ liệu là một phần giúp cách ly giao thức, nhưng không thay hệ thống quyền truy cập.

### 10.2. Hybrid/composite signatures không phải “thêm một Signature.setParameter”

Trong quá trình chuyển đổi hậu lượng tử, một số hệ thống chọn **hai chữ ký** (ví dụ chữ ký truyền thống và ML-DSA) hoặc **composite signatures** theo một profile nhất định. Không thể đơn giản:

```text
Signature.getInstance("ML-DSA").update(data)
Signature.getInstance("SHA256withRSA").update(data)
```

rồi coi đó là một giao thức hybrid chuẩn chỉ vì cả hai thuật toán tồn tại. Phải xác định:

- Có bắt buộc **cả hai** chữ ký hợp lệ hay chỉ một (tránh downgrade)?
- Làm thế nào để gắn cả hai vào **cùng message transcript**, danh tính và key IDs?
- Định dạng wire (CMS, JOSE, COSE, X.509) có hỗ trợ hay không?
- Chính sách nhận dạng, expiry, thu hồi và chống replay được kiểm tra như thế nào?

Đến năm 2026, đã có [RFC 9964 (JOSE/COSE ML-DSA)](https://www.rfc-editor.org/rfc/rfc9964.html), [RFC 9881 (X.509 ML-DSA)](https://www.rfc-editor.org/rfc/rfc9881.html) và [RFC 9882 (CMS ML-DSA)](https://www.rfc-editor.org/rfc/rfc9882.html). Với hệ thống thực tế hãy ưu tiên **chuẩn giao thức được ứng dụng/đối tác hỗ trợ**, không phát minh định dạng riêng khi không cần.

## 11. Kích thước chữ ký và chi phí vận hành

So với Ed25519/ECDSA hoặc RSA có kích thước nhỏ hơn, **ML-DSA signatures lớn**: khoảng **2,4 KB / 3,3 KB / 4,6 KB** theo parameter set. Điều này tác động đáng kể khi có hàng triệu chữ ký mỗi ngày.

**Ví dụ dung lượng lý thuyết:**

```text
1.000.000 chữ ký ML-DSA-65 × 3.309 byte
    = 3.309.000.000 byte (xấp xỉ 3,08 GiB)
```

Con số trên **chỉ là bytes chữ ký raw**, chưa có envelope, public key, certificate chain, HTTP headers, Base64 (thường tăng dung lượng) và metadata. Vì vậy phải cân nhắc:

- **Băng thông và storage** (JWT/JOSE/COSE, log, audit records, offline artifacts).
- **Thời gian ký/xác minh** trên JVM/provider/CPU đích; đo ở steady state và với kích cỡ dữ liệu thực.
- **Kích thước public key và cert chain** nếu phải gửi kèm nhiều lần.
- **Tỷ lệ cache public keys/lookup** và chi phí parse định dạng ASN.1/JSON/CBOR.
- **Giới hạn max message/signature size** để tránh DoS hoặc cấp phát memory không kiểm soát.
- **Provider/hardware hỗ trợ** và cách quản lý private key.

Không có một kết luận “ML-DSA-44 luôn nhanh nhất và nên dùng” nếu threat model/compatibility yêu cầu Level 3/5. Chọn bộ tham số theo chính sách, **sau đó** benchmark.

## 12. Build, runtime, providers và khả năng tương thích

### 12.1. Kiểm tra JDK có algorithm hay không

```text
java -version
javac -version
```

Với API Java chuẩn, `java.security.KeyPairGenerator.getInstance("ML-DSA")`, `Signature.getInstance("ML-DSA")` và `KeyFactory.getInstance("ML-DSA")` sẽ tìm provider trong JCA configuration. Nếu provider không hỗ trợ, nhận `NoSuchAlgorithmException`; không cố thay bằng tên không được chuẩn hóa hoặc bỏ xác minh.

Mã kiểm tra tại startup:

```java
import java.security.KeyFactory;
import java.security.KeyPairGenerator;
import java.security.Signature;

public class MldsaCapabilityCheck {
    public static void main(String[] args) throws Exception {
        System.out.println("KeyPairGenerator provider: "
                + KeyPairGenerator.getInstance("ML-DSA").getProvider().getName());
        System.out.println("Signature provider: "
                + Signature.getInstance("ML-DSA").getProvider().getName());
        System.out.println("KeyFactory provider: "
                + KeyFactory.getInstance("ML-DSA").getProvider().getName());
    }
}
```

Trong JDK của Oracle/OpenJDK, provider **SUN** cung cấp ML-DSA. Tuy nhiên Java có **pluggable providers**, vì thế không hard-code `"SUN"` vào `getInstance` nếu không có yêu cầu tích hợp rõ ràng. Với HSM/FIPS-mode, cấu hình provider có thể khác; chính sách ký, validation và khả năng nạp key handles phải kiểm tra độc lập.

### 12.2. Khi dùng jlink/jpackage

Các engine JCA trong bản OpenJDK/Oracle JDK liên quan `java.base`, nhưng custom runtime có thể lược bỏ providers/modules khác cần cho app (TLS/PKCS#11, X.509/LDAP, logging). Hãy kiểm tra:

```text
image/bin/java --list-modules
image/bin/java MldsaCapabilityCheck
```

Nếu sử dụng `jpackage`, integration test ứng dụng **trong đúng runtime image phân phối**, không chỉ chạy bằng JDK đầy đủ trên máy build. Kích thước chữ ký/cert chain và cách trao đổi khóa công khai phải được test qua giao thức thực.

### 12.3. Certificate/toolchain chưa chắc hỗ trợ toàn bộ profile

Có `Signature ML-DSA` **không chứng minh** mọi CA, browser, TLS stack, PKCS#11 token, code-signing platform hoặc verifier độc lập đã hỗ trợ ML-DSA. ML-DSA là thuật toán ký; quy trình phát hành/xác thực certificate còn phụ thuộc **X.509 profile, trust stores, OIDs, chain policy và sự chấp thuận của phía nhận**.

Vì vậy, khi triển khai ML-DSA lên hệ thống có đối tác, xác minh **end-to-end interoperability** với các phiên bản cụ thể của certificate libraries, protocol stacks và HSM/KMS trước khi cắt đường tương thích cũ.

## 13. Sự cố thường gặp

| Hiện tượng | Nguyên nhân cần xem | Cách xử lý |
| --- | --- | --- |
| `NoSuchAlgorithmException: ML-DSA` | JDK cũ, image không có provider, policy khác | Xác nhận JVM/vendor/config và providers; không fail-open |
| `InvalidAlgorithmParameterException` khi tạo keypair | Sai `NamedParameterSpec` hoặc provider không hỗ trợ set | Chọn ML-DSA-44/65/87 chính xác theo supported params |
| `InvalidKeyException` lúc `initSign`/`initVerify` | Key sai algorithm, bị hỏng, provider không chấp nhận key handle | Phân biệt private/public, loại key và tham số; test provider |
| `verify(...) == false` sau chuyển đổi JSON | Payload được serialize khác bytes | Chốt canonical serialization, charset, boundaries |
| `verify(...) == false` khi chuyển file Windows/Linux | Newline `CRLF/LF` hoặc bytes khác | Ký tệp theo bytes ổn định; tránh chuyển đổi sau ký |
| Chữ ký hợp lệ với public key của người lạ | Verifier nhận key kèm dữ liệu mà không kiểm tra trust | Tra trusted key/PKIX, kiểm tra signer authorization |
| Chữ ký cũ được chấp nhận nhiều lần | Thiếu expiry/nonce/replay tracking | Đưa metadata chống replay vào bytes được ký |
| Chữ ký dài hơn vài KB | Đặc tính của ML-DSA | Xem FIPS sizes, Base64/ASN.1 envelope overhead |
| `SignatureException` hoặc lỗi trạng thái | Chưa init hoặc dùng instance chung nhiều luồng | Mỗi phép ký/verify instance riêng, xử lý lỗi rõ |
| Chữ ký giữa hai lần sign không giống nhau | Provider có thể dùng randomness | Không so bytes signatures; xác minh bằng `verify` |
| Ký SHA-256 digest nhưng bên kia ký file nguyên bản | Đã ký **hai messages khác nhau** | Dùng cùng protocol, không tự tạo HashML-DSA |
| Public key xuất SPKI nhưng bên nhận mong raw key 1952 B | Nhầm key encoding | Thống nhất X.509 SPKI hoặc đúng wire format |
| TLS/CA không chấp nhận certificate ML-DSA | Ecosystem/profile chưa hỗ trợ | Kiểm thử PKIX/protocol, chính sách transition |
| Private key xuất hiện trong logs/heap dump | Trích xuất `PrivateKey.getEncoded()` hoặc logging object quá mức | Giới hạn export, rotate key, xử lý incident |
| App chạy trên JDK 24 nhưng fail ở runtime khác | Version/provider, platform hoặc settings khác | Ghi JDK/vendor/build, test chính xác môi trường |
| FIPS compliance bị từ chối | Chỉ có thuật toán theo FIPS chưa đủ certification | Kiểm chứng boundary của cryptographic module và chính sách |

## 14. Checklist đưa ML-DSA vào dịch vụ thực

- [ ] Xác nhận ML-DSA được cung cấp từ **JDK 24 (JEP 497)**, không preview; hệ thống mới dùng **JDK được cập nhật**.
- [ ] Chọn bộ tham số rõ ràng bằng `NamedParameterSpec.ML_DSA_44/65/87` và ghi tên trong protocol policy.
- [ ] Sinh private key bằng provider/CSPRNG tin cậy, quản lý trong vault/HSM/KMS phù hợp, không ghi vào logs/telemetry.
- [ ] Verifier có nguồn **trusted public key** hoặc PKIX validation đầy đủ; không tin public key gửi kèm chữ ký.
- [ ] Quy định **chính xác bytes** được ký: charset, serialization, version, audience, purpose, keyId, expiry, nonce và length-prefix.
- [ ] Sử dụng `Signature.getInstance("ML-DSA")` → `initSign/initVerify` → `update` → `sign/verify`; không lạm dụng tên SHA256withML-DSA.
- [ ] Mỗi phép ký/xác minh có instance `Signature` độc lập; không chia sẻ singleton cho nhiều virtual threads.
- [ ] Dùng `Signature.update` trên bytes thực; tránh prehash tùy tiện nếu không theo profile được hỗ trợ.
- [ ] Kiểm thử dữ liệu sửa, signature sửa, khóa không khớp, khác parameter set, truncated signature, encoding khác.
- [ ] Kiểm tra authorization, replay/expiry/nonce **sau** crypto verification trước khi chấp nhận nghiệp vụ.
- [ ] Đảm bảo không xảy ra **TOCTOU** giữa bytes đã verify và bytes được xử lý.
- [ ] Quy định key rotation/revocation và khả năng kiểm tra chữ ký cũ (trusted timestamp/long-term validation nếu cần).
- [ ] Đo kích thước chữ ký/cert chain và tải verify ở số lượng request thực tế; đặt giới hạn input-size.
- [ ] Kiểm tra toàn tuyến certificate/JOSE/COSE/CMS/HSM dựa trên RFC tương ứng, không chỉ JCA happy path.
- [ ] Với yêu cầu compliance, xác nhận **FIPS 140 validation và policy**, không suy từ chữ “FIPS 204”.
- [ ] Theo dõi bản cập nhật **FIPS 204/errata**, JDK update và provider security advisories.
- [ ] Có audit logging **không lộ private key hoặc dữ liệu nhạy cảm**, nhưng ghi key ID, algorithm, version và kết quả an toàn.

## 15. Câu hỏi ôn tập

**1. ML-DSA có dùng để mã hóa thông điệp không?** Không. ML-DSA dùng để ký và xác minh; nội dung không được giữ bí mật nhờ chữ ký.

**2. Vì sao `Signature.verify(...) == true` chưa đủ để tin người ký?** Vì một public key do kẻ tấn công cung cấp cũng có thể xác minh chữ ký do họ tạo. Cần ràng buộc khóa vào danh tính tin cậy và kiểm tra quyền của danh tính đó.

**3. Có cần `--enable-preview` để ký ML-DSA trên JDK 27 không?** Không. JEP 497 là hỗ trợ thuật toán chuẩn qua JCA từ JDK 24.

**4. `"ML-DSA-65"` có nghĩa chữ ký dài 65 byte không?** Không. Theo FIPS 204 chữ ký raw dài **3.309 byte**; bộ tham số có mức NIST Level 3.

**5. Điều gì sẽ xảy ra nếu bên ký dùng UTF-8 còn verifier dùng charset/normalization khác?** Bytes khác, chữ ký không khớp; phải thống nhất định dạng bytes.

**6. Có nên băm bằng SHA-256 trước rồi `Signature.update(digest)` vì file lớn?** Không mặc định. Khi đó đã ký digest, không phải cùng message với cách ký file gốc; HashML-DSA có quy tắc riêng. Với file lớn, có thể cấp nhiều khối bytes qua `update` theo đúng hợp đồng.

**7. `X509EncodedKeySpec` có xác thực danh tính public key không?** Không. Nó dựng lại public key từ SPKI; PKIX chain/trust validation là bước độc lập.

**8. Vì sao phải giới hạn signature length và message size ở API công khai?** Vì chữ ký ML-DSA lớn và input do bên không tin cậy gửi có thể gây DoS nếu cấp phát/parse không giới hạn.

**9. Vì sao không so hai chữ ký của cùng message để kết luận tính đúng?** Vì việc randomization có thể làm signature bytes khác nhau. Cần dùng `verify`.

**10. Cần làm gì khi đổi/thu hồi key ký?** Cập nhật key registry/PKIX, policy chấp nhận chữ ký cũ, thời hạn hiệu lực, audit và kiểm thử khả năng không chấp nhận khóa đã bị thu hồi cho dữ liệu mới.

## Tài liệu tham khảo chính thức

1. [JEP 497 — Quantum-Resistant Module-Lattice-Based Digital Signature Algorithm](https://openjdk.org/jeps/497) — ML-DSA được bổ sung trong **JDK 24**.
2. [Inside Java — JDK 24 Security Enhancements](https://inside.java/2025/04/08/jdk24-security-enhancements/) — ví dụ chính thức `KeyPairGenerator`, `Signature`, bộ tham số.
3. [NIST FIPS 204 — Module-Lattice-Based Digital Signature Standard](https://csrc.nist.gov/pubs/fips/204/final) — đặc tả ML-DSA và errata tháng 7/2026.
4. [Oracle JDK 27 — JDK Providers Documentation](https://docs.oracle.com/en/java/javase/27/security/oracle-providers.html) — provider SUN hỗ trợ `ML-DSA`/`ML-DSA-44`/`ML-DSA-65`/`ML-DSA-87`; mặc định ML-DSA-65.
5. [Java 27 — `java.security.Signature`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/Signature.html) — init, update, sign, verify, exceptions và certificate overload.
6. [Java 27 — `java.security.spec.NamedParameterSpec`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/spec/NamedParameterSpec.html) — hằng số parameter sets từ JDK 24.
7. [Java 27 — Security Standard Algorithm Names](https://docs.oracle.com/en/java/javase/27/docs/specs/security/standard-names.html) — tên thuật toán JCA chuẩn, các biến thể ML-DSA.
8. [Java 27 — `KeyPairGenerator`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/KeyPairGenerator.html) và [`KeyFactory`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/KeyFactory.html) — sinh khóa và khôi phục public key.
9. [RFC 9881 — ML-DSA in X.509 Certificates](https://www.rfc-editor.org/rfc/rfc9881.html), [RFC 9882 — ML-DSA in CMS](https://www.rfc-editor.org/rfc/rfc9882.html) — interoperability với PKI/CMS.
10. [RFC 9964 — ML-DSA for JOSE and COSE](https://www.rfc-editor.org/rfc/rfc9964.html) — tên thuật toán/encoding và kích thước raw trong giao thức web.
11. [Oracle JDK 27 — Java Cryptography Architecture (JCA) Reference Guide](https://docs.oracle.com/en/java/javase/27/security/java-cryptography-architecture-jca-reference-guide.html) — provider architecture, trust và APIs.

> **Ghi nhớ:** Chữ ký ML-DSA trên Java 24–27 dùng **`java.security.Signature` tiêu chuẩn**, không phải API preview. Chuỗi thao tác là **tạo khóa theo bộ tham số → `initSign` → `update` đúng bytes → `sign` → bên nhận `initVerify` → `update` cùng bytes → `verify`**. Kết quả toán học chỉ có ý nghĩa bảo mật khi public key đã được **xác thực danh tính**, dữ liệu có canonical encoding và ứng dụng kiểm tra authorization, expiry và replay.
