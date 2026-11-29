# Sinh và chuyển đổi khóa ML-DSA qua KeyPairGenerator và KeyFactory

> **Chương:** Chữ ký số ML-DSA — **JAVA_VERSION_JAVA24**. Bài học hướng dẫn sinh cặp khóa chữ ký số hậu lượng tử **ML-DSA** bằng `KeyPairGenerator`, chuyển đổi giữa đối tượng khóa và các định dạng mã hóa bằng `KeyFactory`, rồi ký/xác minh thông điệp để kiểm tra khóa đã phục hồi. Trọng tâm là API còn được hỗ trợ, tham số thuật toán, định dạng lưu/truyền khóa và tính tương thích giữa các bản JDK.

**Trạng thái cập nhật đến tháng 11/2026:** **JEP 497** đưa ML-DSA vào **JDK 24** như một khả năng **chuẩn của thư viện bảo mật**, dựa trên **NIST FIPS 204** — **không phải preview hoặc incubator**, không dùng `--enable-preview` hay `--add-modules`. JDK 25–27 tiếp tục hỗ trợ. Tuy nhiên, **định dạng xuất private key PKCS#8 đã thay đổi ở các bản cập nhật mới**: JDK 26.0.2, JDK 25.0.4 và JDK 27 hỗ trợ các biến thể `seed`, `expandedKey` và `both` theo **RFC 9881**, đồng thời mặc định dùng `seed`; dữ liệu private key mới **có thể không nhập được bằng JDK 24/25 cũ**. Phải kiểm tra **đúng JDK build**, không chỉ nhìn số major version.

## 1. Mục tiêu học tập

Sau bài, bạn sẽ có khả năng:

1. Giải thích ML-DSA dùng để **ký và xác minh**, khác với ML-KEM dùng để **đóng gói/thiết lập bí mật chung**.
2. Chọn `ML-DSA-44`, `ML-DSA-65` hoặc `ML-DSA-87` bằng `NamedParameterSpec` và `KeyPairGenerator`.
3. Phân biệt tên **họ thuật toán** `"ML-DSA"` với tên **bộ tham số**; không dùng kiểu `initialize(256)` của RSA để lựa chọn ML-DSA.
4. Nhận biết `PrivateKey`, `PublicKey` và cặp khóa `KeyPair`; biết khóa công khai có thể chia sẻ còn khóa bí mật phải bảo vệ.
5. Xuất khóa công khai theo **X.509 SubjectPublicKeyInfo/DER** và khóa bí mật theo **PKCS#8/DER** khi provider cho phép.
6. Dùng `X509EncodedKeySpec`, `PKCS8EncodedKeySpec`, `KeyFactory.generatePublic`, `generatePrivate`, `getKeySpec` và `translateKey`.
7. Kiểm tra round-trip bằng `Signature.getInstance("ML-DSA")`, so sánh thông điệp đúng/sai và thử các trường hợp lỗi.
8. Hiểu thay đổi **seed/expandedKey/both** trong JDK update mới và xây dựng bài kiểm tra tương thích giữa JDK 24/25/26/27.
9. Thiết kế lưu trữ/trao đổi khóa an toàn, có kế hoạch nâng cấp provider, keystore và chứng chỉ.

**Yêu cầu:** Có JDK 24+ với provider ML-DSA, terminal, hiểu khóa bất đối xứng và `byte[]` cơ bản. Các ví dụ chỉ dùng JCA và Java standard library; không cần thư viện bên thứ ba.

## 2. ML-DSA giải quyết việc gì?

**ML-DSA (Module-Lattice-Based Digital Signature Algorithm)** là thuật toán **chữ ký số hậu lượng tử** được NIST chuẩn hóa trong **FIPS 204**, dựa trên các bài toán mạng tinh thể module. Trong hệ thống thực tế, người giữ private key ký **chuỗi byte thông điệp**, còn phía nhận dùng public key tương ứng để kiểm tra.

~~~mermaid
flowchart LR
    A["KeyPairGenerator<br/>ML-DSA-65"] --> B["PrivateKey<br/>giữ bí mật"]
    A --> C["PublicKey<br/>có thể phân phối"]
    B --> D["Signature.initSign<br/>update(message)<br/>sign()"]
    D --> E["message + signature"]
    C --> F["Signature.initVerify<br/>update(message)<br/>verify(signature)"]
    E --> F
    F --> G["true / false"]
~~~

**ML-DSA không làm những việc sau:**

- Không **mã hóa** nội dung thông điệp hoặc giấu dữ liệu.
- Không tự **xác thực nguồn gốc public key**. Nếu kẻ tấn công đổi public key trước khi người nhận kiểm tra, chữ ký giả có thể được chấp nhận bằng khóa của kẻ đó. Cần chuỗi tin cậy/certificate/pinning phù hợp.
- Không thay thế **ML-KEM**: KEM tạo bí mật dùng cho giao thức mật mã, còn ML-DSA ký.
- Không tự trở thành giao thức TLS, mã hóa chứng chỉ, chữ ký JAR hoặc chương trình ký văn bản hoàn chỉnh chỉ vì JCA hỗ trợ primitive.

### Phân biệt thuật toán và bộ tham số

| Tên | Ý nghĩa | Sử dụng trong Java |
|---|---|---|
| `ML-DSA` | Tên **họ thuật toán** theo FIPS 204 | `KeyPairGenerator.getInstance("ML-DSA")`, `KeyFactory.getInstance("ML-DSA")`, `Signature.getInstance("ML-DSA")` |
| `ML-DSA-44` | Bộ tham số mức an toàn NIST category 2 | `NamedParameterSpec.ML_DSA_44` |
| `ML-DSA-65` | Bộ tham số mức an toàn NIST category 3 | `NamedParameterSpec.ML_DSA_65` |
| `ML-DSA-87` | Bộ tham số mức an toàn NIST category 5 | `NamedParameterSpec.ML_DSA_87` |

Chữ số `44/65/87` **không phải độ dài khóa tính bằng bit**. Chúng đặt tên bộ tham số nội bộ và mức an toàn mục tiêu, không nên chuyển sang lời gọi `initialize(44)`/`initialize(65)`/`initialize(87)` theo cách của các thuật toán dựa trên key size.

### Kích thước theo FIPS 204

| Bộ tham số | Mức an toàn NIST | Public key thô | Private key dạng expanded thô | Chữ ký |
|---|---:|---:|---:|---:|
| `ML-DSA-44` | 2 | 1.312 byte | 2.560 byte | 2.420 byte |
| `ML-DSA-65` | 3 | 1.952 byte | 4.032 byte | 3.309 byte |
| `ML-DSA-87` | 5 | 2.592 byte | 4.896 byte | 4.627 byte |

Các con số này mô tả **dữ liệu thuật toán thô** trong FIPS 204; **không phải độ dài của `PublicKey.getEncoded()` hoặc `PrivateKey.getEncoded()`**, vì SPKI/PKCS#8 chứa thêm thông tin ASN.1, OID và metadata. Theo RFC 9881, private key còn có thể được biểu diễn bằng **seed 32 byte** thay vì expanded key lớn hơn; 32 byte đó **không phải** kích thước toàn bộ file PKCS#8.

**Đánh đổi:** ML-DSA có khóa công khai và chữ ký lớn hơn nhiều thuật toán chữ ký phổ biến trước đây. Cần tính toán giới hạn kích thước gói tin, chứng chỉ, CSR, message queue, database, cache, request body và phí băng thông khi tích hợp.

## 3. Trạng thái Java theo phiên bản

| Môi trường | Tình trạng | Điều cần nhớ |
|---|---|---|
| **JDK 24** | **JEP 497** triển khai ML-DSA chuẩn qua provider `SUN` | API JCA `KeyPairGenerator`/`KeyFactory`/`Signature` dùng trực tiếp; private-key encoding ở dạng tương đương `expandedKey` |
| **JDK 25 bản phát hành đầu** | ML-DSA tiếp tục được hỗ trợ | Kiểm tra bản cập nhật và khả năng import `seed` |
| **JDK 25.0.4 và các bản update hỗ trợ thay đổi** | Hỗ trợ PKCS#8 `seed`, `expandedKey`, `both` theo RFC 9881 | Mặc định `seed` trong các bản phát hành có JDK-8347938 |
| **JDK 26.0.2 và các bản update hỗ trợ thay đổi** | Định dạng private key mới có thể cấu hình | Không chỉ nhìn “JDK 26” mà đoán được chính xác encoding; kiểm tra build |
| **JDK 27** | Tiếp tục ML-DSA; định dạng RFC 9881 là hiện hành | `seed` mặc định, `expandedKey` khi cần tương thích JDK cũ |

**Mốc quan trọng:** Việc chuyển sang `seed` không đồng thời với ngày JEP 497 được đưa vào Java 24. Đó là **thay đổi thư viện bảo mật được tích hợp sau**, được Oracle công bố trong release notes của JDK 25.0.4, JDK 26.0.2 và JDK 27. Một số vendor có thể backport vào những build khác. Khi làm việc với khóa lưu trữ, phải ghi **vendor + full build number + encoding** trong hồ sơ tương thích.

### Không nhầm với các tên thuật toán cũ

ML-DSA dựa trên họ thuật toán từng được nghiên cứu với tên CRYSTALS-Dilithium, nhưng tiêu chuẩn **FIPS 204** có những chi tiết đặc tả và định dạng chuẩn riêng. Không tự coi mọi khóa/chữ ký `Dilithium` từ thư viện cũ là byte tương thích với `ML-DSA` của Java 24.

Tương tự, `ML-KEM-768` thuộc **FIPS 203**, không phải một bộ tham số hợp lệ của `Signature.getInstance("ML-DSA")`.

## 4. KeyPairGenerator: sinh khóa đúng bộ tham số

### 4.1. Mã Java cơ bản

~~~java
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.SecureRandom;
import java.security.spec.NamedParameterSpec;

// Bên trong một phương thức Java:
KeyPairGenerator generator =
        KeyPairGenerator.getInstance("ML-DSA");

generator.initialize(
        NamedParameterSpec.ML_DSA_65,
        new SecureRandom()
);

KeyPair pair = generator.generateKeyPair();
~~~

**Cách đọc từng bước:**

1. `getInstance("ML-DSA")` tìm implementation đã đăng ký với Java Cryptography Architecture.
2. `NamedParameterSpec.ML_DSA_65` chọn **bộ tham số** mục tiêu.
3. `new SecureRandom()` cung cấp nguồn ngẫu nhiên phù hợp cho key generation; không dùng `Random` hoặc seed cố định trong production.
4. `generateKeyPair()` tạo một `PrivateKey` và `PublicKey` tương ứng, không phải một cặp khóa dùng cho ML-KEM.

Nếu không gọi `initialize` cho `KeyPairGenerator.getInstance("ML-DSA")` của provider `SUN`, mặc định là **ML-DSA-65**; nhưng **nên chỉ định tường minh** để kết quả không bị phụ thuộc vào mặc định của provider hoặc cấu hình sản phẩm.

### 4.2. Dùng tên bộ tham số trực tiếp

Các tên chuẩn cũng cho phép:

~~~java
KeyPairGenerator generator =
        KeyPairGenerator.getInstance("ML-DSA-87");

KeyPair pair = generator.generateKeyPair();
~~~

Trong ví dụ đó, generator gắn với bộ tham số 87. Tuy nhiên, một khóa được sinh bởi generator này vẫn thường có:

~~~text
pair.getPublic().getAlgorithm() → "ML-DSA"
~~~

Đây là **tên họ thuật toán** do `Key.getAlgorithm()` trả về, không phải một phương thức kiểm tra đầy đủ bộ tham số. Đừng kết luận khóa dùng bộ tham số `-65` chỉ vì string `getAlgorithm()` trả `"ML-DSA"`. Chọn bộ tham số tường minh khi sinh, và xác minh metadata/định dạng hoặc `AsymmetricKey.getParams()` khi provider hỗ trợ.

### 4.3. Không dùng `initialize(int)` để chọn ML-DSA

~~~java
// KHÔNG coi đây là cách chuẩn chọn ML-DSA-65:
generator.initialize(65);
~~~

`KeyPairGenerator.initialize(int)` có ý nghĩa khác theo từng thuật toán và provider. Các tên bộ tham số `ML-DSA-44`, `ML-DSA-65`, `ML-DSA-87` được công bố qua `NamedParameterSpec`; hãy dùng chúng trong code có ý định rõ ràng.

## 5. Phân biệt KeyPair, PrivateKey và PublicKey

~~~java
KeyPair pair = generator.generateKeyPair();

PrivateKey privateKey = pair.getPrivate(); // Chỉ signer giữ.
PublicKey publicKey = pair.getPublic();    // Verifier cần.
~~~

Các kiểu trên thuộc `java.security`. **`PrivateKey` và `PublicKey` là interface**, không bắt ứng dụng đọc cấu trúc byte nội bộ của lattice hoặc tự xử lý khóa thô.

### `Key.getAlgorithm()` và `Key.getFormat()`

| Lệnh | Điều bạn nên kỳ vọng trong provider JDK thông thường |
|---|---|
| `privateKey.getAlgorithm()` | `"ML-DSA"` (họ thuật toán) |
| `publicKey.getAlgorithm()` | `"ML-DSA"` |
| `publicKey.getFormat()` | `"X.509"`, nghĩa là encoded **SubjectPublicKeyInfo** (SPKI) |
| `privateKey.getFormat()` | `"PKCS#8"`, nghĩa là private key được bọc bằng định dạng PKCS#8 |
| `key.getEncoded()` | Mảng DER nếu provider cho phép export; **có thể trả `null`** cho khóa HSM/khóa opaque |

**Quan trọng:** Chuỗi `"X.509"` ở `publicKey.getFormat()` **không biến public key thành X.509 certificate**. SPKI chứa public key và algorithm identifier; certificate còn có issuer, subject, validity, signature và quy trình xác thực chuỗi tin cậy. Không thể lấy `publicKey.getEncoded()` rồi tự gọi đó là “certificate đã được cấp”.

## 6. KeyFactory: chuyển đổi key object và key specification

`KeyPairGenerator` tạo đối tượng khóa; `KeyFactory` chuyển giữa **opaque key objects** và **key specifications** có thể chứa bytes được mã hóa.

~~~mermaid
flowchart TD
    A["KeyPairGenerator<br/>generateKeyPair()"] --> B["PublicKey"]
    A --> C["PrivateKey"]
    B --> D["X509EncodedKeySpec<br/>SPKI DER"]
    C --> E["PKCS8EncodedKeySpec<br/>PKCS#8 DER"]
    D --> F["KeyFactory.generatePublic"]
    E --> G["KeyFactory.generatePrivate"]
    F --> H["PublicKey nhập lại"]
    G --> I["PrivateKey nhập lại"]
    H --> J["Signature.verify"]
    I --> K["Signature.sign"]
~~~

### Các phép biến đổi phổ biến

| API | Input | Output |
|---|---|---|
| `KeyPairGenerator.generateKeyPair()` | Bộ tham số + nguồn randomness | `KeyPair` |
| `publicKey.getEncoded()` | `PublicKey` | `byte[]` SPKI/DER, nếu export được |
| `privateKey.getEncoded()` | `PrivateKey` | `byte[]` PKCS#8/DER, nếu export được |
| `new X509EncodedKeySpec(bytes)` | SPKI DER | `KeySpec` chứa dạng public key đã mã hóa |
| `new PKCS8EncodedKeySpec(bytes)` | PKCS#8 DER | `KeySpec` chứa dạng private key đã mã hóa |
| `KeyFactory.generatePublic(spec)` | `X509EncodedKeySpec` | `PublicKey` |
| `KeyFactory.generatePrivate(spec)` | `PKCS8EncodedKeySpec` | `PrivateKey` |
| `KeyFactory.getKeySpec(key, specClass)` | Key object | KeySpec tương ứng, nếu provider cho phép |
| `KeyFactory.translateKey(key)` | Key object có thể thuộc provider khác | Key object do provider của factory hỗ trợ |

**Hai chiều khác nhau:** `generatePublic`/`generatePrivate` **nhập dữ liệu** thành đối tượng khóa; `getKeySpec`/`getEncoded` là các cách **xuất biểu diễn** khi provider cho phép. `translateKey` thường dùng khi chuyển **giữa providers/key representations**, không phải thao tác mặc định mỗi lần ký.

### Mã chuyển đổi cơ bản

~~~java
import java.security.KeyFactory;
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.spec.PKCS8EncodedKeySpec;
import java.security.spec.X509EncodedKeySpec;

// Đã có KeyPair pair:
KeyFactory factory = KeyFactory.getInstance("ML-DSA");

byte[] spkiDer = pair.getPublic().getEncoded();
byte[] pkcs8Der = pair.getPrivate().getEncoded();

PublicKey importedPublic =
        factory.generatePublic(new X509EncodedKeySpec(spkiDer));

PrivateKey importedPrivate =
        factory.generatePrivate(new PKCS8EncodedKeySpec(pkcs8Der));
~~~

**Đây là đoạn mã nằm bên trong một phương thức**, chưa có kiểm tra `getEncoded() == null`. Chương trình hoàn chỉnh tiếp theo có các kiểm tra đó.

**Chú ý tính bí mật:** `pkcs8Der` trong ví dụ là **PKCS#8 không tự mã hóa bằng mật khẩu**; nó **chứa vật liệu khóa bí mật**. Việc `PrivateKey.getFormat()` trả về `"PKCS#8"` **không có nghĩa file được mã hóa khi lưu**.

## 7. Chương trình hoàn chỉnh: sinh, nhập lại, ký và xác minh

Tạo **`MLDSAKeyConversion.java`**. Ví dụ dùng chỉ **bộ nhớ**, không tự tạo file chứa private key.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.KeyFactory;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.SecureRandom;
import java.security.Signature;
import java.security.spec.NamedParameterSpec;
import java.security.spec.PKCS8EncodedKeySpec;
import java.security.spec.X509EncodedKeySpec;
import java.util.Arrays;

public class MLDSAKeyConversion {

    private static byte[] sign(PrivateKey key, byte[] message)
            throws GeneralSecurityException {
        Signature signer = Signature.getInstance("ML-DSA");
        signer.initSign(key);
        signer.update(message);
        return signer.sign();
    }

    private static boolean verify(
            PublicKey key, byte[] message, byte[] signature)
            throws GeneralSecurityException {
        Signature verifier = Signature.getInstance("ML-DSA");
        verifier.initVerify(key);
        verifier.update(message);
        return verifier.verify(signature);
    }

    public static void main(String[] args) throws Exception {
        KeyPairGenerator generator =
                KeyPairGenerator.getInstance("ML-DSA");
        generator.initialize(
                NamedParameterSpec.ML_DSA_65,
                new SecureRandom()
        );
        KeyPair original = generator.generateKeyPair();

        // Xuất hai định dạng wrapper chuẩn nếu provider cho phép.
        byte[] publicDer = original.getPublic().getEncoded();
        byte[] privateDer = original.getPrivate().getEncoded();

        if (publicDer == null || privateDer == null) {
            throw new IllegalStateException(
                    "Provider không cho xuất một hoặc cả hai khóa");
        }

        KeyFactory factory = KeyFactory.getInstance("ML-DSA");
        PublicKey restoredPublic = factory.generatePublic(
                new X509EncodedKeySpec(publicDer)
        );
        PrivateKey restoredPrivate = factory.generatePrivate(
                new PKCS8EncodedKeySpec(privateDer)
        );

        byte[] message = "order:2026-11:receipt-001"
                .getBytes(StandardCharsets.UTF_8);

        byte[] signature = sign(restoredPrivate, message);
        boolean valid = verify(restoredPublic, message, signature);

        // Thử sai dữ liệu: cùng chữ ký, nhưng thông điệp đã đổi.
        byte[] modified = message.clone();
        modified[0] ^= 1;
        boolean acceptedModified = verify(
                restoredPublic, modified, signature
        );

        if (!valid || acceptedModified) {
            throw new AssertionError("ML-DSA round-trip thất bại");
        }

        System.out.println("Key algorithm: "
                + restoredPublic.getAlgorithm());
        System.out.println("Public format: "
                + restoredPublic.getFormat());
        System.out.println("Private format: "
                + restoredPrivate.getFormat());
        System.out.println("Round-trip verify: " + valid);
        System.out.println("Modified message accepted: " + acceptedModified);
        System.out.println("Signature size: " + signature.length + " bytes");

        // Best effort: xóa các mảng DER private mà ta sở hữu.
        Arrays.fill(privateDer, (byte) 0);
    }
}
~~~

### Biên dịch và chạy

Trên **JDK 24 hoặc mới hơn**:

~~~shell
java --version
javac MLDSAKeyConversion.java
java MLDSAKeyConversion
~~~

Không cần `--enable-preview`, `--add-modules` hoặc `--add-exports` để dùng ML-DSA trong JDK 24.

Kết quả dự kiến trên provider JDK mặc định:

~~~text
Key algorithm: ML-DSA
Public format: X.509
Private format: PKCS#8
Round-trip verify: true
Modified message accepted: false
Signature size: 3309 bytes
~~~

**Vì sao chữ ký dài 3309 byte?** Chương trình đã chọn `ML-DSA-65`; FIPS 204 quy định chữ ký của bộ tham số này là 3309 byte. Đây **không phải** độ dài private key hoặc SPKI DER.

**Vì sao không in bytes private key?** `privateDer` chứa bí mật, còn `signature` có thể được gửi công khai khi giao thức đã quy định. Code dùng `Arrays.fill(privateDer, 0)` chỉ giảm thời gian một buffer do ứng dụng quản lý còn chứa bí mật, **không bảo đảm xóa sạch các bản sao bên trong provider, heap hoặc JVM**. Với môi trường nghiêm ngặt, dùng HSM/keystore có lifecycle phù hợp.

**Không nên so sánh hai mảng chữ ký để chứng minh keys giống nhau**: tùy thuật toán/provider/chế độ ký, chữ ký hợp lệ có thể sử dụng randomness. Bằng chứng đúng là **`Signature.verify()`** trả `true` cho thông điệp gốc và `false` cho thông điệp đã sửa.

## 8. Đổi bộ tham số: 44, 65 và 87

Chương trình sau giúp kiểm tra mỗi bộ tham số bằng **đường API đã chuẩn hóa**.

Tạo **`MLDSAParameterSets.java`**:

~~~java
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.Signature;
import java.security.spec.NamedParameterSpec;

public class MLDSAParameterSets {
    private static void check(NamedParameterSpec parameters,
                              int expectedSignatureBytes)
            throws Exception {
        KeyPairGenerator generator =
                KeyPairGenerator.getInstance("ML-DSA");
        generator.initialize(parameters);
        KeyPair pair = generator.generateKeyPair();

        byte[] message = "message-for-ML-DSA"
                .getBytes(StandardCharsets.UTF_8);

        Signature signer = Signature.getInstance("ML-DSA");
        signer.initSign(pair.getPrivate());
        signer.update(message);
        byte[] signature = signer.sign();

        Signature verifier = Signature.getInstance("ML-DSA");
        verifier.initVerify(pair.getPublic());
        verifier.update(message);

        if (!verifier.verify(signature)
                || signature.length != expectedSignatureBytes) {
            throw new AssertionError("Lỗi bộ tham số " + parameters.getName());
        }

        System.out.println(parameters.getName() + ": PASS, signature="
                + signature.length + " bytes");
    }

    public static void main(String[] args) throws Exception {
        check(NamedParameterSpec.ML_DSA_44, 2420);
        check(NamedParameterSpec.ML_DSA_65, 3309);
        check(NamedParameterSpec.ML_DSA_87, 4627);
    }
}
~~~

Chạy:

~~~shell
javac MLDSAParameterSets.java
java MLDSAParameterSets
~~~

Đầu ra kỳ vọng:

~~~text
ML-DSA-44: PASS, signature=2420 bytes
ML-DSA-65: PASS, signature=3309 bytes
ML-DSA-87: PASS, signature=4627 bytes
~~~

**Quy tắc chọn:** Mức an toàn cao hơn đi kèm khóa/chữ ký lớn hơn, có thể tốn CPU, RAM và băng thông hơn. Chọn theo threat model, thời hạn bảo mật, chuẩn giao thức, khả năng liên thông và chính sách tổ chức; không dùng `ML-DSA-87` trong mọi trường hợp chỉ vì “lớn nhất”.

## 9. KeyFactory.getKeySpec và KeyFactory.translateKey

### 9.1. Xuất biểu diễn qua `getKeySpec`

Nếu khóa có thể export và provider hỗ trợ, bạn có thể lấy thông tin key spec từ đối tượng thay vì gọi thẳng `getEncoded()`:

~~~java
import java.security.KeyFactory;
import java.security.spec.PKCS8EncodedKeySpec;
import java.security.spec.X509EncodedKeySpec;

// Đã có KeyPair pair:
KeyFactory factory = KeyFactory.getInstance("ML-DSA");

X509EncodedKeySpec publicSpec =
        factory.getKeySpec(
                pair.getPublic(), X509EncodedKeySpec.class);

PKCS8EncodedKeySpec privateSpec =
        factory.getKeySpec(
                pair.getPrivate(), PKCS8EncodedKeySpec.class);

byte[] spkiDer = publicSpec.getEncoded();
byte[] pkcs8Der = privateSpec.getEncoded();
~~~

Đoạn này **không phải chương trình độc lập** và **xuất thêm một bản private key trong bộ nhớ**. Chỉ sử dụng `getKeySpec(..., PKCS8EncodedKeySpec.class)` khi thật sự cần export; trong trường hợp ứng dụng chỉ ký và không xuất khóa, giữ `PrivateKey` trong provider/HSM thường an toàn hơn.

### 9.2. Dịch khóa giữa các provider

~~~java
KeyFactory targetFactory = KeyFactory.getInstance("ML-DSA");
// foreignKey: Key object đến từ provider khác, giả sử tương thích.
var translated = targetFactory.translateKey(foreignKey);
~~~

`translateKey` yêu cầu provider đích hiểu được nguồn khóa. Khi cả hai provider hỗ trợ ML-DSA nhưng dùng biểu diễn private khác nhau, việc dịch **có thể** cần truy cập key material. Nếu khóa là **non-extractable** trong HSM, dịch ra provider phần mềm có thể không được phép; đây thường là **hành vi bảo mật đúng**.

**Không nhầm:** `translateKey` **không phải** `generatePrivate`. Nếu đã có file PKCS#8 DER, đường tự nhiên là `generatePrivate(new PKCS8EncodedKeySpec(bytes))`; nếu đã có **Key object** của provider khác, `translateKey` mới là thao tác đáng cân nhắc.

### 9.3. Không mặc định có mọi KeySpec chuyên biệt

JCA `KeyFactory` hỗ trợ nhiều kiểu `KeySpec` tùy thuật toán và provider. Với ML-DSA trong bài này, **`X509EncodedKeySpec` và `PKCS8EncodedKeySpec` là đường liên thông chính**. Không ép cast khóa ML-DSA thành `DSAPrivateKey`/`DSAPublicKey` cổ điển: chữ `DSA` trong `ML-DSA` **không biến nó thành thuật toán DSA truyền thống** với `p, q, g, x, y`.

## 10. Định dạng SPKI/PKCS#8 và OID

### 10.1. Khóa công khai — SubjectPublicKeyInfo

`PublicKey.getEncoded()` trả về DER của một cấu trúc **SubjectPublicKeyInfo (SPKI)** khi `getFormat() == "X.509"`. Nó bao gồm:

- **AlgorithmIdentifier**, thường chứa OID tương ứng bộ tham số `ML-DSA-44/65/87`.
- **SubjectPublicKey**, chứa bytes khóa công khai theo biểu diễn được chuẩn mã hóa quy định.

Ví dụ:

~~~text
PublicKey (ML-DSA-65)
    └── X.509 / SubjectPublicKeyInfo (DER)
           ├── AlgorithmIdentifier: id-ML-DSA-65
           └── subjectPublicKey: public-key bytes
~~~

SPKI **không phải chứng chỉ X.509**. Khi cần chứng chỉ thật, phải có issuer, subject, thời hạn, quy tắc cấp phát, chữ ký của CA và validation logic. JDK hỗ trợ khóa ML-DSA **không tự bảo đảm** tất cả công cụ PKI trong một hệ thống đã hỗ trợ chứng chỉ ML-DSA.

### 10.2. Khóa bí mật — PKCS#8

`PrivateKey.getEncoded()` trả về **PKCS#8 DER** khi provider hỗ trợ export. Cấu trúc ngoài có:

- Thông tin phiên bản.
- **PrivateKeyAlgorithmIdentifier** nhận diện ML-DSA và bộ tham số.
- Trường chứa private key theo biểu diễn được chuẩn hóa.
- Có thể có metadata/attributes tùy cấu trúc.

**PKCS#8 thuần không tự bảo vệ bí mật bằng mật khẩu hoặc encryption.** Cơ chế **EncryptedPrivateKeyInfo**, keystore, HSM/KMS và access control là bước riêng. Không tự lưu private DER vào Git, stdout, chat, log, Docker image hoặc object store công khai.

## 11. Thay đổi quan trọng từ JDK 25/26 đến JDK 27: seed và expandedKey

Đây là phần có thể làm **hỏng migration dù code `KeyPairGenerator` và `KeyFactory` không đổi**.

### 11.1. Ba biểu diễn private key theo RFC 9881

RFC 9881 định nghĩa dạng PKCS#8 có trường **ASN.1 CHOICE**:

| Giá trị cấu hình | Bên trong private key | Đặc điểm |
|---|---|---|
| `seed` | **Seed 32 byte** (ξ) | Có thể tái sinh expanded private key; nhỏ, được RFC 9881 khuyến nghị để lưu trữ hiệu quả. |
| `expandedKey` | **Expanded private key** theo FIPS 204 | Tương tự biểu diễn mặc định ở các bản JDK 24/25 cũ; dung lượng lớn hơn. |
| `both` | Cả seed và expanded key | Dung lượng lớn hơn; hữu ích khi cần mang cả hai dạng và kiểm tra nhất quán. |

**Không đồng nhất:** “seed 32 byte” là phần khóa **bên trong** cấu trúc; một file PKCS#8 DER ở chế độ `seed` vẫn có ASN.1 wrapper và **không dài đúng 32 byte**. Tương tự, `expandedKey` của `ML-DSA-65` chứa **4.032 byte dữ liệu khóa thô**, nhưng toàn bộ PKCS#8 lớn hơn.

Theo RFC 9881, **không thể khôi phục seed từ expanded private key** nếu seed đã bị bỏ. Do đó, việc “chuyển” một khóa cũ chỉ có expanded form thành seed mới **không phải luôn khả thi**. Tránh hứa rằng mọi private key cũ có thể được nén lại thành 32 byte.

### 11.2. Thay đổi giữa các JDK build

Tài liệu Oracle về **JDK-8347938** xác nhận:

- Các phiên bản bắt đầu với ML-DSA trong **JDK 24** sử dụng encoding tương đương `expandedKey`.
- **JDK 25.0.4**, **JDK 26.0.2** và **JDK 27** thêm khả năng nhận/ghi cả ba dạng theo RFC 9881; mặc định khi tạo khóa mới chuyển sang `seed`.
- JDK mới **đọc được** khóa expanded từ các bản cũ.
- JDK cũ **không nhất thiết đọc được** private key `seed` do JDK mới tạo.
- Các vendor có thể backport thay đổi vào update release khác; dùng **version/build kiểm thử thực tế**, không dựa vào bảng major version một mình.

### 11.3. Chọn định dạng tương thích với JDK cũ

Trên các **bản JDK đã hỗ trợ JDK-8347938**, bạn có thể cung cấp system property ngay khi khởi động:

~~~shell
java -Djdk.mldsa.pkcs8.encoding=expandedKey MLDSAKeyConversion
~~~

Property:

~~~text
jdk.mldsa.pkcs8.encoding
~~~

nhận một trong ba giá trị `seed`, `expandedKey`, `both`, không phân biệt chữ hoa/thường theo release notes. Một **security property** cùng tên cũng tồn tại; nếu có **system property `-D...`**, nó **ưu tiên hơn** security property.

**Nhiệm vụ thực tế của property:** Điều khiển encoding dùng khi **tạo key mới** qua `KeyPairGenerator` và khi **dịch key** qua `KeyFactory.translateKey` trong bản JDK hỗ trợ. Nó **không tự động sửa một file PKCS#8 đã xuất từ trước**. Khi migration khóa giữa providers hoặc bản JDK, có thể cần dịch khóa đúng theo hướng dẫn provider/Oracle, sau đó **xuất lại và thử import trên JDK đích**.

> **Đừng áp dụng property này như một “fix” cho JDK 24 cũ**: bản đó không có cơ chế lựa chọn `seed/both` theo RFC 9881. Cách an toàn là tạo `expandedKey` bằng JDK hỗ trợ, thử đọc lại bằng JDK cũ trong môi trường kiểm thử; nếu định dạng/phần mềm không tương thích thì giữ đường tạo khóa phù hợp cho đến khi nâng cấp được toàn bộ hệ thống.

### 11.4. Quy trình kiểm tra cross-version

~~~mermaid
flowchart TD
    A["Sinh khóa trên JDK nguồn<br/>ghi version và encoding"] --> B["Xuất SPKI DER + PKCS#8 DER<br/>bảo vệ private key"]
    B --> C["Nhập SPKI với KeyFactory<br/>trên JDK đích"]
    C --> D["Nhập PKCS#8 với KeyFactory<br/>trên JDK đích"]
    D --> E{"Import thành công?"}
    E -->|"Không"| F["Kiểm tra seed / expandedKey,<br/>provider, OID, version"]
    E -->|"Có"| G["Sign bằng private key nhập<br/>Verify bằng public key nhập"]
    G --> H{"Kết quả true?"}
    H -->|"Không"| F
    H -->|"Có"| I["Đánh dấu tương thích<br/>kèm metadata thử nghiệm"]
~~~

**Không chỉ so độ dài file PKCS#8** để kết luận có `seed` hay `expandedKey`. Định dạng ASN.1 phải được phân tích theo tag/chính sách của RFC 9881; độ dài có thể bị ảnh hưởng bởi wrapper/attributes. Trong ứng dụng, ưu tiên để `KeyFactory` của provider đúng phiên bản thực hiện decode.

### 11.5. Lưu ý cập nhật chứng chỉ và công cụ ký

Việc JDK 24 hỗ trợ `KeyFactory`/`Signature` cho ML-DSA **không đồng nghĩa** mọi chức năng cao hơn hỗ trợ cùng thời điểm. Ví dụ, **JDK 26** bổ sung khả năng ký/xác minh JAR bằng ML-DSA trong `JarSigner`/`jarsigner` theo RFC 9882. Nếu đang xây dựng PKI hoặc chuỗi cung ứng phần mềm, phải kiểm tra **đúng công cụ và bản JDK**, không suy luận từ API ký byte thô sang hỗ trợ sản phẩm đầu cuối.

## 12. Kiểm tra provider thực tế

Trên HotSpot/Oracle/OpenJDK JDK 24+, ML-DSA nằm trong provider **`SUN`** theo thông báo phát hành; tuy nhiên cấu hình provider của doanh nghiệp có thể thay đổi, hoặc một HSM/PKCS#11 provider có thể hỗ trợ khác.

Kiểm tra nhà cung cấp JDK:

~~~shell
java --version
java -XshowSettings:properties -version
~~~

Ví dụ lấy tên provider đã được chọn:

~~~java
import java.security.KeyFactory;
import java.security.KeyPairGenerator;
import java.security.Signature;

// Trong một phương thức có throws GeneralSecurityException:
System.out.println(
        KeyPairGenerator.getInstance("ML-DSA").getProvider().getName()
);
System.out.println(
        KeyFactory.getInstance("ML-DSA").getProvider().getName()
);
System.out.println(
        Signature.getInstance("ML-DSA").getProvider().getName()
);
~~~

**Điều nên xác minh ở staging:**

- Provider có đúng `KeyPairGenerator`, `KeyFactory` và `Signature` cho ML-DSA hay không.
- Có hỗ trợ bộ tham số `44/65/87` hay chỉ một số bộ.
- Có cho xuất `PublicKey.getEncoded()` và `PrivateKey.getEncoded()` hay không.
- Có import được SPKI/PKCS#8 nhận từ nơi khác, đặc biệt dạng `seed`/`expandedKey` hay không.
- Có hỗ trợ khóa opaque/non-extractable từ HSM, hardware-backed keys hoặc token không.
- Khi triển khai có FIPS boundary/phê duyệt cụ thể, provider và phiên bản đang chạy đã được xác nhận theo chính sách hay chưa. Việc thuật toán tuân FIPS 204 **không đồng nghĩa toàn bộ provider/configuration đã được FIPS-validated**.

**Lỗi `NoSuchAlgorithmException`** khi gọi `getInstance("ML-DSA")` không được chữa bằng cách hạ thuật toán xuống DSA cũ, thêm `--enable-preview`, hoặc tự parse một định dạng chưa xác minh. Hãy kiểm tra JDK/runtime/provider list, tên thuật toán và chính sách bảo mật trước.

## 13. Lưu trữ và trao đổi khóa an toàn

### Khóa công khai

- Có thể phân phối `SubjectPublicKeyInfo`/DER hoặc đưa public key vào certificate/CSR đúng chuẩn.
- Phải xác thực nguồn gốc khóa (certificate chain, pinned key, trusted directory hoặc ký metadata).
- Nên ghi metadata: bộ tham số, fingerprint theo một hash phù hợp, version định dạng và thời hạn sử dụng.
- **SPKI không phải certificate**; việc `KeyFactory.generatePublic` thành công **không chứng minh** nguồn gốc của public key đáng tin.

### Khóa bí mật

- Ưu tiên keystore/HSM/KMS có policy bảo vệ, audit và lifecycle phù hợp.
- Khi cần export, sử dụng một **cơ chế mã hóa/bọc khóa an toàn** và quản lý khóa giải mã riêng. `PKCS8EncodedKeySpec` không phải “encrypted private key”.
- Không ghi private bytes vào file tạm chỉ để debug, không gửi trong JSON API, không commit vào Git, không log Base64/hex.
- Nếu ứng dụng yêu cầu không xuất được private key, `getEncoded() == null` là tình huống hợp lệ; không ép provider phần mềm thay thế chỉ để có byte[].
- Dữ liệu bí mật tạo ra qua `getEncoded()` có thể bị copy; `Arrays.fill` chỉ **best effort**, không phải bảo đảm zeroization.
- Ghi nhớ `seed` là một bí mật ngắn **đủ tái sinh toàn bộ private key**: nó cần mức bảo vệ nghiêm ngặt tương đương expanded key.

### Tiêu chí về độ tin cậy

Chữ ký ML-DSA chứng minh rằng chữ ký phù hợp với **public key được đưa vào verify**; nó không tự xác thực người ký. Muốn có danh tính người ký, cần một cơ chế binding đáng tin giữa public key và danh tính hoặc thiết bị.

## 14. Những lỗi và giả định thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| `NoSuchAlgorithmException: ML-DSA` | JDK quá cũ, thiếu provider hoặc policy loại algorithm | Dùng JDK 24+ hỗ trợ, kiểm tra provider/algorithm names. |
| `InvalidAlgorithmParameterException` lúc `initialize` | Sai `NamedParameterSpec` hoặc provider không hỗ trợ bộ tham số | Dùng `ML_DSA_44`/`ML_DSA_65`/`ML_DSA_87` của JDK 24+. |
| `InvalidKeySpecException` khi nhập private PKCS#8 trên JDK cũ | File `seed` mới từ JDK 25 update/JDK 26 update/27 chưa được JDK cũ hỗ trợ | Dùng `expandedKey` trên JDK có JDK-8347938, kiểm thử trên JVM đích. |
| Nhập public DER bằng `PKCS8EncodedKeySpec` | Nhầm private/public wrapper | Public → `X509EncodedKeySpec`; private → `PKCS8EncodedKeySpec`. |
| `getEncoded() == null` | Khóa opaque, hardware-backed, provider không cho export | Tiếp tục dùng key qua provider; không cố xuất bí mật. |
| `Signature.verify` trả `false` | Thông điệp, chữ ký, public key hoặc bộ tham số không phù hợp | Kiểm tra byte-level encoding, khóa đúng và bản ghi giao thức. |
| `Signature.initVerify` từ chối khóa | Khóa không phải ML-DSA hoặc provider không tương thích | Dùng đúng `KeyFactory`/provider và bộ tham số. |
| `Signature.getInstance("SHA256withML-DSA")` không có | Tự ghép tên theo thói quen RSA/ECDSA | Dùng `"ML-DSA"` hoặc tên bộ tham số đúng JCA; xem provider docs. |
| `PublicKey.getAlgorithm()` chỉ là `"ML-DSA"` | Đây là tên **họ thuật toán**, không phải bộ tham số | Ghi nhận bộ tham số ngay khi tạo; xác minh OID/params khi import. |
| `Signature` của cùng message cho bytes khác | Quy trình ký có thể bao gồm randomness | Dùng `verify` kiểm tra; không so sánh chữ ký thô giữa các lần ký. |
| Size của `public.getEncoded()` khác 1952 dù dùng ML-DSA-65 | Đó là SPKI DER, có wrapper | Không áp kích thước FIPS thô lên file DER hoàn chỉnh. |
| Chương trình in private key ra Base64 | Nhầm “encoded” với “encrypted” | Ngừng log, thu hồi/rotate khóa nếu đã lộ, áp dụng quản lý secret. |
| Tưởng ML-DSA thay cho ML-KEM | Trộn chữ ký và KEM | ML-DSA ký; ML-KEM đóng gói bí mật, không ký. |
| Chạy `java --enable-preview` để “bật ML-DSA” | Nhầm JEP 497 với preview feature | ML-DSA chuẩn từ Java 24, không cần preview. |
| JDK 27 tạo seed nhưng JDK 24 không đọc | Thay đổi định dạng PKCS#8 theo RFC 9881 | Dùng encoding tương thích và chạy cross-version import test. |
| FIPS 204 có nghĩa provider được FIPS validated | Nhầm chuẩn thuật toán với chứng nhận implementation | Xác minh chứng nhận và phạm vi policy/provider riêng. |

## 15. Bộ kiểm thử trước khi đưa vào sản phẩm

### 15.1. Kiểm thử vòng đời khóa

1. Sinh `KeyPair` cho từng bộ tham số 44/65/87; kiểm tra algorithm/provider.
2. Lấy `getEncoded()` từ public/private nếu provider cho phép.
3. Import `X509EncodedKeySpec` và `PKCS8EncodedKeySpec` qua `KeyFactory.generatePublic/Private`.
4. Ký bằng private nhập lại, verify bằng public nhập lại.
5. Verify lại với một byte message thay đổi: phải **false**.
6. Ký bằng private key của cặp A, verify bằng public key của cặp B: phải **false**.
7. Với HSM, test tình huống `getEncoded() == null` và thao tác `Signature` trên key object trực tiếp; **không** yêu cầu private export để test.

### 15.2. Kiểm thử tính tương thích của PKCS#8

| Máy tạo private key | Máy nhập private key | Kết quả cần xác minh |
|---|---|---|
| JDK 24, expandedKey | JDK 24 | Import và ký/xác minh thành công |
| JDK 24, expandedKey | JDK 27 | Import và ký/xác minh thành công |
| JDK 27, seed mặc định | JDK 24 | Dự kiến **không tương thích**; phải phát hiện bằng test |
| JDK 27, `expandedKey` | JDK 24 | Kiểm thử import/verify trên JDK đích; đường tương thích được Oracle khuyến nghị |
| JDK 25.0.4 hoặc JDK 26.0.2 | JDK cũ trước thay đổi | Kiểm tra giá trị property/encoding và chạy test thực tế |

Đừng thay thế kết quả kiểm thử bằng giả định “Java mới hơn thì khóa nào cũng tương thích” hoặc “cùng tên ML-DSA thì mọi ASN.1 encoding giống nhau”.

### 15.3. Kiểm thử chứng chỉ/giao thức

- Hệ thống có được cấu hình **OID và parameter set** đúng chuẩn RFC 9881 không?
- Thành phần xác minh phía nhận có hỗ trợ **public key, signature encoding và certificate path** tương ứng không?
- Nếu dùng JOSE/COSE, có dùng tiêu chuẩn ML-DSA phù hợp (chẳng hạn **RFC 9964**) hay chỉ tự đặt tên header?
- Giới hạn kích thước request, CSR, certificate, key store hoặc queue đã được cập nhật chưa?
- Các bản JDK và công cụ `jarsigner`, TLS/PKIX/HSM có cùng mức hỗ trợ cần thiết không?

## 16. Bài tập thực hành

1. **Sinh khóa:** Dùng `KeyPairGenerator.getInstance("ML-DSA")` và `NamedParameterSpec.ML_DSA_65`. Vì sao không dùng `initialize(65)`?
2. **Đổi bộ tham số:** Chạy `MLDSAParameterSets`, quan sát chữ ký 2420/3309/4627 byte; giải thích vì sao mức an toàn và kích thước thay đổi.
3. **Round-trip:** Chạy `MLDSAKeyConversion` và trình bày sự khác nhau giữa `generatePublic`, `generatePrivate` và `translateKey`.
4. **Public DER:** Tạo `X509EncodedKeySpec` từ `public.getEncoded()` rồi verify một chữ ký. Tại sao SPKI không phải certificate?
5. **Private DER:** Tạo `PKCS8EncodedKeySpec` từ `private.getEncoded()` chỉ **trong bộ nhớ**, rồi ký. Giải thích tại sao không được lưu raw PKCS#8 vào Git.
6. **Tampering:** Sửa một byte trong message; xác minh vì sao `verify` trả false. Không khẳng định chữ ký giải quyết vấn đề xác thực public key.
7. **Đổi khóa:** Sinh cặp A/B, ký bằng private A và verify bằng public B. Giải thích kết quả.
8. **Provider:** Kiểm tra `getProvider()` và khả năng `getEncoded()`. Nếu HSM trả `null`, hệ thống nên xử lý thế nào?
9. **Seed/expanded:** Trên JDK có JDK-8347938, thử `-Djdk.mldsa.pkcs8.encoding=expandedKey` và mặc định. So độ dài file, nhưng **không dùng độ dài để decode ASN.1**.
10. **Cross-JDK:** Kiểm tra import khóa sinh bằng JDK 27 vào JDK 24, ghi nhận tên/bản JDK và định dạng; đề xuất kế hoạch migration an toàn.
11. **Kích thước:** Vì sao public key raw ML-DSA-65 là 1952 byte nhưng SPKI DER có thể dài hơn? Vì sao private key seed 32 byte không có nghĩa file PKCS#8 dài 32 byte?
12. **Thiết kế production:** Một dịch vụ ký tài liệu dùng ML-DSA và cần lưu private key trong HSM. Hãy lập checklist bảo vệ key, xác thực public key, kiểm thử restore và cập nhật provider.

**Tiêu chí hoàn thành:** Bạn sinh đúng các bộ tham số ML-DSA, xuất/nhập key bằng những `KeySpec` chuẩn khi provider cho phép, chứng minh round-trip bằng `Signature.verify`, nhận diện đúng sự thay đổi PKCS#8 của JDK mới và biết bảo vệ private key trong môi trường sản phẩm.

## 17. Tài liệu tham khảo chính thức

1. OpenJDK, [JEP 497: Quantum-Resistant Module-Lattice-Based Digital Signature Algorithm](https://openjdk.org/jeps/497) — ML-DSA được thêm vào JDK 24 theo FIPS 204.
2. Oracle/Inside Java, [JDK 24 Security Enhancements](https://inside.java/2025/04/08/jdk24-security-enhancements/) — xác nhận provider `SUN` có `KeyPairGenerator`, `KeyFactory`, `Signature` và các bộ tham số.
3. Oracle, [Java Security Standard Algorithm Names — Java 24](https://docs.oracle.com/en/java/javase/24/docs/specs/security/standard-names.html) — tên `ML-DSA` và `ML-DSA-44/65/87` cho JCA.
4. Oracle, [`NamedParameterSpec` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/security/spec/NamedParameterSpec.html) — `ML_DSA_44`, `ML_DSA_65`, `ML_DSA_87`.
5. Oracle, [`KeyPairGenerator` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/security/KeyPairGenerator.html) — khởi tạo generator và sinh `KeyPair`.
6. Oracle, [`KeyFactory` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/security/KeyFactory.html) — `generatePublic`, `generatePrivate`, `getKeySpec`, `translateKey`.
7. Oracle, [`Signature` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/security/Signature.html) — ký, xác minh và kiểm tra dữ liệu.
8. Oracle, [JDK 25.0.4 Release Notes](https://www.oracle.com/java/technologies/javase/25-0-4-relnotes.html) — backport hỗ trợ PKCS#8 seed/expanded/both.
9. Oracle, [JDK 26 Consolidated Release Notes](https://www.oracle.com/java/technologies/javase/26all-relnotes.html) — JDK 26.0.2 có `jdk.mldsa.pkcs8.encoding` và mặc định `seed`.
10. Oracle, [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html) — định dạng PKCS#8 hiện hành và khả năng tương thích JDK cũ.
11. IETF, [RFC 9881: Algorithm Identifiers for ML-DSA in X.509 PKI](https://www.rfc-editor.org/rfc/rfc9881) — SPKI, PKCS#8 ASN.1 CHOICE `seed/expandedKey/both` và OID.
12. NIST, [FIPS 204: Module-Lattice-Based Digital Signature Standard](https://csrc.nist.gov/pubs/fips/204/final) — thuật toán, các mức an toàn và kích thước khóa/chữ ký.
13. IETF, [RFC 9964: ML-DSA for JOSE and COSE](https://www.rfc-editor.org/rfc/rfc9964) — ngữ cảnh triển khai chữ ký trong các định dạng ứng dụng.

> **Ghi nhớ:** `KeyPairGenerator` **sinh khóa**, `KeyFactory` **chuyển giữa key object và key spec**, `Signature` **ký/xác minh**. **ML-DSA được hỗ trợ chuẩn từ Java 24**, nhưng **định dạng private key PKCS#8 có thể khác nhau giữa bản update**; kiểm tra `seed/expandedKey/both` và thử nhập khóa trên đúng runtime đích. Private key luôn là bí mật, còn public key cần được xác thực nguồn gốc trước khi tin vào chữ ký.
