# Các bộ tham số ML-DSA-44, ML-DSA-65 và ML-DSA-87

## 1. Vì sao một thuật toán chữ ký có ba bộ tham số?

**ML-DSA** (*Module-Lattice-Based Digital Signature Algorithm*) là thuật toán chữ ký số dựa trên bài toán mạng mô-đun (*module lattices*) được NIST chuẩn hóa trong **FIPS 204, công bố ngày 13/08/2024**. Thuật toán được thiết kế để chống lại những cuộc tấn công đã biết, kể cả từ đối thủ sở hữu máy tính lượng tử quy mô lớn trong tương lai. Từ **Java 24 (JEP 497)**, HotSpot/JDK cung cấp ML-DSA qua những API mật mã Java quen thuộc: `KeyPairGenerator`, `KeyFactory` và `Signature`.

Chữ ký số giải quyết hai yêu cầu chính: **xác thực nguồn phát** dựa vào public key đáng tin cậy và **phát hiện thay đổi của nội dung đã ký**. Chữ ký **không mã hóa hoặc giữ bí mật thông điệp**. ML-DSA cũng không phải **ML-KEM**: ML-KEM (FIPS 203, JEP 496 của Java 24) dùng để thiết lập bí mật chung, còn ML-DSA dùng để **ký và xác minh**.

Đề bài của chương **Chữ ký số ML-DSA** trong module **JAVA_VERSION_JAVA24** là **“Các bộ tham số ML-DSA-44, ML-DSA-65 và ML-DSA-87”**. Cả ba dùng cùng một họ thuật toán, nhưng thay đổi mức an toàn, kích thước khóa, chữ ký và chi phí triển khai. Chọn bộ tham số là một quyết định **cấp giao thức và vận hành**, không phải chọn theo một con số càng lớn càng tốt.

> **Trạng thái hiện hành, cập nhật 29/11/2026:** JEP 497 đã đưa **ML-DSA thành một khả năng mật mã được hỗ trợ chính thức trong JDK 24**. Đây **không phải preview**, **không cần `--enable-preview`**, và `ML-DSA-44`, `ML-DSA-65`, `ML-DSA-87` tiếp tục là những tên thuật toán/bộ tham số chuẩn trong **JDK 25–27**. Không dùng thuật toán/tên gọi của một bản CRYSTALS-Dilithium tiền chuẩn hóa rồi mặc định rằng byte keys/chữ ký tương thích với **FIPS 204 ML-DSA**.

Sau bài học, bạn có thể:

1. Đọc đúng **các mức an toàn NIST 2/3/5**, phân biệt chúng với con số 44/65/87.
2. So sánh **raw public keys**, **expanded private keys**, **chữ ký** và **32-byte seed** của FIPS 204.
3. Tạo khóa, ký, kiểm tra chữ ký cho cả ba bộ tham số bằng **JCA/JDK 24+**, có thử nghiệm kiểm tra thông điệp bị sửa.
4. Hiểu sự khác nhau giữa **FIPS raw bytes** và khóa được `getEncoded()` theo chuẩn `X.509`/`PKCS#8`.
5. Chọn bộ tham số theo threat model, băng thông, lưu trữ, yêu cầu interoperability và chính sách an toàn, rồi lập kế hoạch nâng cấp.

Nguồn nền tảng: [NIST FIPS 204](https://csrc.nist.gov/pubs/fips/204/final), [JEP 497](https://openjdk.org/jeps/497), [Oracle JDK 24 — NamedParameterSpec](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/security/spec/NamedParameterSpec.html), [Oracle JDK 24 — JDK Providers](https://docs.oracle.com/en/java/javase/24/security/oracle-providers.html).

## 2. Ba bộ tham số theo FIPS 204

### 2.1. Bảng kích thước và mức an toàn

**Bảng dưới lấy đúng số liệu raw sizes trong Table 2 của NIST FIPS 204.** Đơn vị là **byte**, không phải bit; kích thước private key ở đây là **expanded private key** theo đặc tả, không phải `PKCS#8` hay seed form.

| Thuộc tính | **ML-DSA-44** | **ML-DSA-65** | **ML-DSA-87** |
| --- | ---: | ---: | ---: |
| **NIST security category** | **2** | **3** | **5** |
| Mức an toàn mục tiêu tương đương (xấp xỉ) | AES-128 | AES-192 | AES-256 |
| **Ma trận `(k, ℓ)`** | **(4, 4)** | **(6, 5)** | **(8, 7)** |
| Public key FIPS raw | **1.312 B** | **1.952 B** | **2.592 B** |
| Expanded private key FIPS raw | **2.560 B** | **4.032 B** | **4.896 B** |
| Chữ ký FIPS raw | **2.420 B** | **3.309 B** | **4.627 B** |
| Seed dùng để tái tạo private key (nếu chọn dạng seed) | 32 B | 32 B | 32 B |
| Kích thước `Signature.sign()` với Sun provider theo bộ tham số | 2.420 B | 3.309 B | 4.627 B |

Đối chiếu [FIPS 204, bảng 1–2](https://nvlpubs.nist.gov/nistpubs/fips/NIST.FIPS.204.pdf), [Oracle Standard Algorithm Names JDK 24](https://docs.oracle.com/en/java/javase/24/docs/specs/security/standard-names.html) và [RFC 9964](https://www.rfc-editor.org/rfc/rfc9964.html).

**Cách đọc mức an toàn:** NIST category 2/3/5 là **nhóm yêu cầu độ khó tấn công tham chiếu**, thường được mô tả gần với AES-128/192/256. Nó không có nghĩa các tên `ML-DSA-44`, `ML-DSA-65`, `ML-DSA-87` đại diện cho **khóa 44/65/87 bit** hoặc thông điệp chỉ được dài 44/65/87 byte. Khả năng chống những thuật toán tấn công cụ thể phải được đánh giá theo mật mã học và chính sách hiện hành.

### 2.2. Ý nghĩa của 44, 65, 87

Tên bộ tham số ghi lại **hai giá trị `(k, ℓ)`** liên quan đến kích thước ma trận và các vector đa thức trong ML-DSA:

- **ML-DSA-44:** `k = 4` và `ℓ = 4`.
- **ML-DSA-65:** `k = 6` và `ℓ = 5`.
- **ML-DSA-87:** `k = 8` và `ℓ = 7`.

Các giá trị khác như `η`, `τ`, `β`, `γ₁`, `γ₂` và `ω` cũng thay đổi theo parameter set. **Không** phải chỉ tăng `k`/`ℓ` là có thể tự tạo một bộ `ML-DSA-99` khác; FIPS 204 định nghĩa chính xác **ba bộ chuẩn**. Trong Java, sử dụng `NamedParameterSpec` có sẵn thay vì xây một tập tham số tùy biến không được provider hỗ trợ.

### 2.3. Hai quan sát kỹ thuật quan trọng

1. **Chữ ký lớn hơn khóa công khai.** Với ML-DSA-65, một chữ ký khoảng **3,3 KB**, trong khi raw public key khoảng **1,95 KB**. Nếu ký rất nhiều thông điệp nhỏ, **signature bytes** có thể trở thành phần lớn kích thước bản tin.
2. **Private key có thể biểu diễn bằng seed 32 byte**, nhưng việc có thể tái tạo từ seed **không làm thay đổi** kích thước expanded secret key của FIPS 204. Hình thức lưu trữ private key trong Java/JCA/PKCS#8 phụ thuộc **định dạng và provider**; không áp dụng phép tính “`kp.getPrivate().getEncoded().length == 2_560`” như một hợp đồng API.

## 3. ML-DSA hoạt động theo mô hình chữ ký số nào?

```mermaid
flowchart TD
    P[Chọn parameter set: 44 / 65 / 87] --> K[KeyPairGenerator: private + public key]
    K --> A[Signer giữ private key]
    K --> B[Verifier nhận public key tin cậy]
    A --> S[Signature.update message bytes, rồi sign]
    S --> R[Thông điệp + chữ ký + thuật toán / key ID]
    R --> V[Verifier: Signature.update và verify]
    B --> V
    V --> T{Chữ ký hợp lệ và public key đáng tin?}
    T -->|Có| OK[Xác thực nội dung theo key / protocol]
    T -->|Không| BAD[Từ chối và báo lỗi]
```

**Cùng một bộ tham số ở cả hai phía** là điều kiện cần nhưng chưa đủ. Người xác minh cũng phải dùng **public key thật của người ký**, hiểu **cách mã hóa thông điệp**, kiểm tra mục đích sử dụng khóa và tin cậy vào nguồn phân phối khóa hoặc chứng chỉ.

Trong một ứng dụng sản xuất:

- **Private key** chỉ được giữ bởi signer và là tài sản nhạy cảm.
- **Public key** có thể phân phối qua chứng chỉ, metadata khóa hoặc giao thức có xác thực, nhưng không được tự động tin chỉ vì nhận được một public key trên mạng.
- **Thông điệp đã ký** là chuỗi byte chính xác: khác một byte, thêm dấu xuống dòng, đổi encoding hoặc thay đổi thứ tự các trường đều có thể làm `verify` trả `false`.
- **Thuật toán/bộ tham số** phải được ghi rõ trong protocol metadata hoặc định dạng key; không được chọn mức bảo mật từ input không đáng tin một cách tùy ý.

> **Không nhầm với ML-KEM:** ML-KEM-512/768/1024 là bộ tham số của cơ chế đóng gói khóa, không phải ba bộ ML-DSA. Không thể dùng `KeyPairGenerator.getInstance("ML-KEM")` để thay `Signature.getInstance("ML-DSA")`.

## 4. Cần chọn bộ tham số nào?

### 4.1. Nguyên tắc lựa chọn

| Trường hợp | Bộ tham số đáng cân nhắc | Lý do và giới hạn |
| --- | --- | --- |
| Băng thông/đường truyền rất hạn chế, vẫn cần bảo mật hậu lượng tử theo yêu cầu **category 2** | **ML-DSA-44** | Public key và chữ ký nhỏ nhất trong ba bộ; phải xác nhận policy/giao thức thực sự cho phép |
| Hệ thống cần cân bằng kích thước và mục tiêu an toàn **category 3** | **ML-DSA-65** | Là mức giữa; **SUN provider dùng 65 làm mặc định nếu không initialize**, nhưng sản phẩm vẫn nên chọn tường minh |
| Chính sách tổ chức/yêu cầu tương ứng **category 5**, dữ liệu ký cần bảo vệ lâu dài | **ML-DSA-87** | Mức an toàn mục tiêu cao nhất trong ba bộ; public key, private key và chữ ký lớn nhất |
| Giao thức/cert profile quy định chính xác một bộ tham số | **Theo giao thức**, không tự suy | Mismatch có thể làm chữ ký/chứng chỉ không tương thích; “bảo mật mạnh hơn” không thay được định danh thuật toán |
| Đang dùng RSA/ECDSA/Ed25519 và cần di trú PQC | **Theo roadmap và hỗ trợ hai phía** | Không đổi một field `Signature` rồi coi hệ PKI, JWT và client đã hỗ trợ đầy đủ |

**Không biến bảng trên thành khuyến nghị phổ quát rằng mọi ứng dụng nên chọn ML-DSA-65.** Bộ 65 là một lựa chọn cân bằng thường gặp và là *default của SUN provider khi không chỉ định*, nhưng quyết định cuối phải dựa trên threat model, tiêu chuẩn giao thức, chính sách quản trị khóa, thời gian bảo vệ và khả năng tương tác.

### 4.2. Tính toán tác động lên lưu trữ và wire format

Với **10.000 chữ ký độc lập**, chỉ tính **raw signature bytes của FIPS 204**, chưa gồm envelope, JSON, Base64, metadata, public key hoặc certificate chain:

| Bộ tham số | Chữ ký đơn lẻ | 10.000 chữ ký |
| --- | ---: | ---: |
| ML-DSA-44 | 2.420 B | **24,20 MB** |
| ML-DSA-65 | 3.309 B | **33,09 MB** |
| ML-DSA-87 | 4.627 B | **46,27 MB** |

Đây là **phép nhân minh họa**, không phải benchmark hay số liệu hệ thống thật. Trên wire:

- Mã hóa **Base64url** trong JWT/JOSE làm giá trị chữ ký lớn thêm khoảng một phần ba; kích thước cuối còn phụ thuộc quy tắc bỏ padding.
- Chứng chỉ **X.509** chứa nhiều trường ASN.1, signature và public key được bọc bằng cấu trúc PKIX; không dùng `rawKeySize` để suy trực tiếp kích thước chứng chỉ.
- Với nhiều bản tin được ký riêng, lưu trữ/chuyển tiếp có thể tăng lên hàng MB hoặc GB; cần kiểm tra **HTTP header limits, message queue limits, gateway/proxy, MTU fragmentation**, memory buffers và công suất verify.

### 4.3. Không có một “bộ nhanh nhất” cho mọi CPU

Mức độ mạnh hơn thường làm tăng kích thước và **chi phí phép toán**, nhưng thứ hạng thời gian `sign`/`verify` thực tế phụ thuộc JDK build, provider, CPU vector extensions, số lần warmup, policy ngẫu nhiên, thậm chí key caching. Không tuyên bố ML-DSA-44 luôn nhanh hơn trong tất cả giai đoạn hay ML-DSA-87 “chỉ chậm hơn 10%” khi chưa đo.

**Benchmark nên đo riêng**: tạo khóa/giây, ký/giây, verify/giây, thời gian P95/P99, allocations, CPU, kích thước serialized message và tác động ở một luồng lẫn nhiều luồng. Để đo ở mức vi mô, sử dụng JMH hoặc quy trình benchmark phù hợp; không dùng `System.nanoTime()` trên **một** lần ký để đưa ra kết luận production.

## 5. Java 24: API chuẩn để chọn 44, 65 hoặc 87

Java không yêu cầu dùng một package đặc thù ML-DSA ngoài JCA để chọn bộ tham số:

| Tác vụ | API JDK 24 | Giá trị thường dùng |
| --- | --- | --- |
| Chọn bộ tham số | `java.security.spec.NamedParameterSpec` | `ML_DSA_44`, `ML_DSA_65`, `ML_DSA_87` |
| Sinh cặp khóa | `java.security.KeyPairGenerator` | `getInstance("ML-DSA")` rồi `initialize(spec)` |
| Ký và xác minh | `java.security.Signature` | `getInstance("ML-DSA")`, `initSign`/`initVerify`, `update`, `sign`/`verify` |
| Đọc/khôi phục khóa được mã hóa | `java.security.KeyFactory` | `getInstance("ML-DSA")`, `X509EncodedKeySpec`, `PKCS8EncodedKeySpec` khi provider hỗ trợ |
| Chọn tường minh bộ tham số qua tên thuật toán | JCA Standard Algorithm Names | `"ML-DSA-44"`, `"ML-DSA-65"`, `"ML-DSA-87"` |

**SUN provider** trong JDK 24 cung cấp `KeyPairGenerator`/`KeyFactory`/`Signature` cho `ML-DSA` và ba tên cụ thể; xem [Oracle JDK 24 Providers](https://docs.oracle.com/en/java/javase/24/security/oracle-providers.html). **Không** hardcode tên provider `"SUN"` nếu dự án cần hoạt động trên nhiều nhà cung cấp JVM/HSM: nên chọn qua `getInstance("ML-DSA")`, rồi kiểm tra provider và policy ở môi trường mục tiêu.

### 5.1. Vì sao phải `initialize(NamedParameterSpec...)`?

Trong SUN provider, nếu gọi:

```java
KeyPairGenerator generator = KeyPairGenerator.getInstance("ML-DSA");
KeyPair pair = generator.generateKeyPair(); // SUN provider: mặc định ML-DSA-65
```

thì **SUN dùng ML-DSA-65** khi không có tham số khởi tạo. Nhưng **JCA cho phép provider có default riêng hoặc thay đổi trong tương lai**; để thực thi yêu cầu bảo mật nhất quán, luôn ghi:

```java
KeyPairGenerator generator = KeyPairGenerator.getInstance("ML-DSA");
generator.initialize(NamedParameterSpec.ML_DSA_87);
KeyPair pair = generator.generateKeyPair();
```

Chọn bằng `NamedParameterSpec` ngăn chuyện môi trường mới âm thầm đổi bộ tham số chỉ vì cấu hình provider thay đổi. **Không** truyền số nguyên `44`, `65`, `87` vào `initialize(int keysize)`: tên đó **không phải số bit khóa**.

## 6. Ví dụ độc lập: tạo và xác minh chữ ký của cả ba bộ

File `MldsaParameterSets24.java` dưới đây dùng **JCA chính thức của Java 24**, tạo một cặp khóa riêng cho mỗi bộ, ký đúng một thông điệp, kiểm tra thông điệp gốc hợp lệ và **thông điệp bị sửa** không còn hợp lệ. Nó chỉ in tên bộ tham số, độ dài chữ ký và kết quả xác minh; **không in private keys**.

```java
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.SecureRandom;
import java.security.Signature;
import java.security.spec.NamedParameterSpec;
import java.util.List;

public class MldsaParameterSets24 {
    record Choice(NamedParameterSpec params, int signatureBytes) { }

    public static void main(String[] args) throws Exception {
        byte[] message = "orders:v1:order-42:approved"
                .getBytes(StandardCharsets.UTF_8);
        List<Choice> choices = List.of(
                new Choice(NamedParameterSpec.ML_DSA_44, 2420),
                new Choice(NamedParameterSpec.ML_DSA_65, 3309),
                new Choice(NamedParameterSpec.ML_DSA_87, 4627)
        );

        for (Choice choice : choices) {
            KeyPairGenerator keygen = KeyPairGenerator.getInstance("ML-DSA");
            keygen.initialize(choice.params(), new SecureRandom());
            KeyPair keys = keygen.generateKeyPair();

            Signature signer = Signature.getInstance("ML-DSA");
            signer.initSign(keys.getPrivate());
            signer.update(message);
            byte[] signatureBytes = signer.sign();

            Signature verifier = Signature.getInstance("ML-DSA");
            verifier.initVerify(keys.getPublic());
            verifier.update(message);
            boolean validOriginal = verifier.verify(signatureBytes);

            byte[] modified = message.clone();
            modified[0] ^= 1; // thay đúng 1 bit, chỉ dùng trong bài test
            Signature verifierForModified = Signature.getInstance("ML-DSA");
            verifierForModified.initVerify(keys.getPublic());
            verifierForModified.update(modified);
            boolean validModified = verifierForModified.verify(signatureBytes);

            if (signatureBytes.length != choice.signatureBytes()
                    || !validOriginal || validModified) {
                throw new AssertionError("ML-DSA check failed: "
                        + choice.params().getName());
            }

            System.out.printf(
                    "%s: signature=%d bytes, original=%s, modified=%s%n",
                    choice.params().getName(),
                    signatureBytes.length,
                    validOriginal,
                    validModified);
        }
    }
}
```

**Trên JDK 24:**

```bash
java --version
javac --version
javac --release 24 MldsaParameterSets24.java
java MldsaParameterSets24
```

**Không cần `--enable-preview`**: ML-DSA của JEP 497 là khả năng JCA chính thức từ Java 24. Ví dụ cũng có thể biên dịch trên **JDK 25–27** bằng `javac MldsaParameterSets24.java` và chạy bằng `java MldsaParameterSets24`.

Kết quả logic được kỳ vọng khi JDK có provider ML-DSA tương thích FIPS 204:

```text
ML-DSA-44: signature=2420 bytes, original=true, modified=false
ML-DSA-65: signature=3309 bytes, original=true, modified=false
ML-DSA-87: signature=4627 bytes, original=true, modified=false
```

**Những gì ví dụ chứng minh:** chọn đúng ba bộ, sinh chữ ký chuẩn độ dài, xác minh qua cùng public key và kiểm tra phát hiện nội dung thay đổi. Nó **chưa** chứng minh danh tính người ký khi public key chưa được phân phối qua một **kênh xác thực**, chưa kiểm tra certificate chain và chưa kiểm thử giao thức mạng thực tế.

### 6.1. Chữ ký có phải luôn giống nhau khi ký lại cùng thông điệp?

**Không nên dựa vào sự bằng nhau của hai byte arrays chữ ký**. FIPS 204 có quy tắc về lựa chọn ngẫu nhiên/deterministic trong quá trình ký; hành vi provider, cách sinh randomness và bộ tham số là vấn đề của implementation/giao thức. Tiêu chí đúng trong sản phẩm là **chữ ký được `verify` thành công cho cùng thông điệp và public key**, không phải hai lần `sign` phải có byte giống nhau.

## 7. Ví dụ: truyền public key qua X.509 encoding và xác minh

Trong hệ thống thật, bên kiểm tra chữ ký thường **không giữ object `PublicKey` mà signer đã dùng trong cùng JVM**. Nó nhận byte của khóa công khai theo một định dạng chuẩn, xác minh nguồn đáng tin cậy, rồi khôi phục key bằng `KeyFactory`.

File `MldsaPublicKeyImport24.java` minh họa riêng **ML-DSA-65**:

```java
import java.nio.charset.StandardCharsets;
import java.security.KeyFactory;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.PublicKey;
import java.security.Signature;
import java.security.spec.NamedParameterSpec;
import java.security.spec.X509EncodedKeySpec;

public class MldsaPublicKeyImport24 {
    public static void main(String[] args) throws Exception {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("ML-DSA");
        generator.initialize(NamedParameterSpec.ML_DSA_65);
        KeyPair keys = generator.generateKeyPair();

        byte[] payload = "manifest:v1:artifact-0123"
                .getBytes(StandardCharsets.UTF_8);

        Signature signer = Signature.getInstance("ML-DSA");
        signer.initSign(keys.getPrivate());
        signer.update(payload);
        byte[] signed = signer.sign();

        // SubjectPublicKeyInfo (X.509 DER), KHÔNG phải raw FIPS public key.
        byte[] spki = keys.getPublic().getEncoded();
        if (spki == null) {
            throw new IllegalStateException("Public key is not exportable");
        }

        KeyFactory factory = KeyFactory.getInstance("ML-DSA");
        PublicKey imported = factory.generatePublic(
                new X509EncodedKeySpec(spki));

        Signature verifier = Signature.getInstance("ML-DSA");
        verifier.initVerify(imported);
        verifier.update(payload);
        if (!verifier.verify(signed)) {
            throw new AssertionError("Signature verification failed");
        }

        System.out.printf(
                "ML-DSA-65: signature=%d B, SPKI=%d B, verified=true%n",
                signed.length, spki.length);
    }
}
```

Lệnh dùng trên **JDK 24**:

```bash
javac --release 24 MldsaPublicKeyImport24.java
java MldsaPublicKeyImport24
```

**Không khẳng định `spki.length == 1952`.** Số **1.952 B** ở bảng FIPS 204 là **public key thô**; `X509EncodedKeySpec` bọc nó trong cấu trúc **ASN.1 SubjectPublicKeyInfo**, có algorithm identifier/OID và các trường mã hóa khác. `spki.length` sẽ **lớn hơn** 1.952 B. Tương tự, khóa riêng theo `PKCS8EncodedKeySpec` không có nghĩa `getEncoded()` dài đúng **4.032 B** — nó có thể chứa **seed form** và ASN.1 metadata.

**Đây chỉ là minh họa chuyển đổi định dạng**, không phải quy trình xác thực nguồn key. Trên production, trước khi chấp nhận public key import, phải kiểm tra **chứng chỉ, fingerprint được pin, key registry đã xác thực hoặc trust policy**. Một chữ ký hợp lệ dưới khóa công khai do kẻ tấn công tự đưa cho verifier **không** xác minh được người ký mà hệ thống đang mong đợi.

## 8. Kích thước private key, seed và các lớp mã hóa

Để không mắc lỗi khi thiết kế database schema, HSM API hoặc giao thức trao khóa, cần phân biệt ít nhất **bốn kích thước**:

1. **Raw public key của FIPS 204:** 1.312 / 1.952 / 2.592 byte theo bộ tham số.
2. **Expanded private key của FIPS 204:** 2.560 / 4.032 / 4.896 byte.
3. **Seed đủ để tái tạo cặp khóa:** 32 byte trong dạng seed được tiêu chuẩn/giao thức hỗ trợ.
4. **`PublicKey.getEncoded()` / `PrivateKey.getEncoded()`:** thường là **X.509 SubjectPublicKeyInfo DER** / **PKCS#8 DER**, gồm OID, metadata và có thể các biểu diễn private key khác nhau; **không** mặc định bằng kích thước raw ở bảng FIPS.

```text
Khóa ML-DSA-65 của một signer
    ├─ Raw public key (FIPS 204): 1.952 byte
    ├─ Expanded private key (FIPS 204): 4.032 byte
    ├─ Key generation seed: 32 byte
    ├─ X.509 SubjectPublicKeyInfo: ASN.1 wrapper + public key
    └─ PKCS#8 PrivateKeyInfo: ASN.1 wrapper + representation của secret key

Một chữ ký FIPS 204 ML-DSA-65: 3.309 byte
    └─ Khi truyền qua JOSE/JWS: mã hóa Base64url và thêm JSON metadata
```

**Lưu ý về seed:** seed 32 byte là **bí mật** và có thể tái tạo toàn bộ khóa. Nó **không** phải public key, không phải `salt` vô hại và không nên in/log. Không tự triển khai thuật toán mở rộng seed từ đặc tả nếu JCA/PKCS#8 đã hỗ trợ định dạng chuẩn. Nếu dùng HSM hoặc khóa non-exportable, `getEncoded()` có thể trả `null`: đó là một đặc điểm bảo vệ khóa, không phải lỗi cần “bypass” bằng reflection.

### 8.1. OID và tính tương tác X.509

Các OID cho ML-DSA theo bộ tham số là:

| Bộ | OID (`id-ml-dsa-*`) |
| --- | --- |
| ML-DSA-44 | `2.16.840.1.101.3.4.3.17` |
| ML-DSA-65 | `2.16.840.1.101.3.4.3.18` |
| ML-DSA-87 | `2.16.840.1.101.3.4.3.19` |

Chúng được mô tả trong [RFC 9881 (10/2025)](https://www.rfc-editor.org/rfc/rfc9881.html) và tài liệu **SUN provider của JDK 24**. Khi chuyển đổi chứng chỉ PKIX, dùng library/provider hiểu đúng **OID** và quy tắc `AlgorithmIdentifier`; **không** thay một tên thuật toán trong cấu hình certificate rồi mặc định mọi hệ điều hành/trình duyệt/JVM phiên bản cũ sẽ xác minh được.

## 9. Chọn bộ tham số trong hệ thống thực tế: ba kịch bản

### 9.1. Hệ thống ký bản cập nhật phần mềm

**Bài toán:** một nhà phát hành ký manifest/artifact và máy khách xác minh trước khi cài.

- Lựa chọn 44/65/87 dựa vào **thời gian cần bảo vệ, mức rủi ro và khả năng của phần mềm cập nhật ở phía client**.
- Dùng public key root hoặc certificate chain được phân phối **qua kênh đã xác thực**; thiết kế **key rotation** và **thu hồi/trusted key update**.
- Ký một **manifest có định dạng canonical**, bao gồm digest, version, artifact name, publisher, timestamp/chính sách anti-rollback nếu giao thức cần.
- Chữ ký cỡ 2,4–4,6 KB thường không đáng kể so với gói update lớn, nhưng cần benchmark với thiết bị embedded/IoT có CPU và RAM giới hạn.

**Không** ký một file rồi chỉ kiểm tra `verify` mà bỏ qua việc kiểm tra certificate/fingerprint của signer, hoặc cho phép update cũ ghi đè update mới mà không có cơ chế anti-rollback.

### 9.2. JWT / JWS và API messages

**Bài toán:** gateway truyền nhiều signed messages nhỏ.

- Kích thước chữ ký **có thể lớn hơn toàn bộ JSON payload**; Base64url còn tăng wire size.
- Từ **RFC 9964 (05/2026)**, IETF đã chuẩn hóa cách dùng ML-DSA trong **JOSE và COSE**, gồm các định danh algorithm và biểu diễn keys. Do đó không nên dùng các draft/alg aliases cũ hoặc tự phát minh `"alg":"MLDSA256"`.
- Các framework JWT hiện tại **không nhất thiết tự hỗ trợ ML-DSA chỉ vì JDK hỗ trợ `Signature`**. Cần thử từ issuer → JWKS/COSE key distribution → gateway → services.
- Với một hệ thống ký hàng triệu messages, thêm 889 byte/chữ ký từ ML-DSA-44 lên ML-DSA-65 là chi phí đáng tính; nhưng **không tự hạ security category** chỉ để tiết kiệm dữ liệu nếu policy yêu cầu category cao hơn.

RFC 9964 nêu **`ctx` phải là chuỗi rỗng** trong cách dùng JOSE/COSE được chuẩn hóa. **Không** áp dụng một context string tùy ý ở signer và kỳ vọng consumer JOSE chuẩn xác minh được. Phân biệt **domain separation trong payload/giao thức** với tham số context tùy chọn của FIPS 204.

### 9.3. PKI, chứng chỉ và sản phẩm có tuổi đời dài

**Bài toán:** khóa dùng trong certificate chain, ký firmware hoặc lưu chứng cứ xác thực nhiều năm.

- Kích thước public key, CA signature, leaf certificate và chain có thể tăng đáng kể, ảnh hưởng storage, handshake bandwidth và các giới hạn giao thức.
- Dùng profile **RFC 9881** cho X.509 cùng với chuẩn PKIX và chính sách tin cậy của hệ thống; **có chuẩn OID không đồng nghĩa tất cả TLS/PKI stacks đều đã hỗ trợ**.
- Đối với hệ thống muốn kết hợp thuật toán cổ điển và PQC trong giai đoạn chuyển tiếp, hãy dùng **thiết kế composite/hybrid theo chuẩn và policy tương ứng**, không nối hai chữ ký thành một blob tùy ý rồi gọi đó là một “ML-DSA hybrid signature”.
- Tách rõ **xác thực nguồn** khỏi **bảo mật bí mật**: chuyển chứng chỉ sang ML-DSA không tự chuyển key establishment sang ML-KEM.

Mọi kịch bản đều cần khả năng rollback ứng dụng và chuyển đổi khóa có cấu trúc; không thể rollback bằng cách bỏ qua xác minh chữ ký khi gặp thuật toán mới.

## 10. Các lưu ý mật mã và hạn chế về interoperability

### 10.1. ML-DSA là chữ ký FIPS 204, không đồng nghĩa mọi tên Dilithium cũ

ML-DSA được phát triển từ họ **CRYSTALS-Dilithium**, nhưng FIPS 204 chuẩn hóa **những tham số, quy trình và cách mã hóa cụ thể**. Một key hoặc signature do thư viện “Dilithium2/3/5” tiền chuẩn hóa tạo ra **không được mặc định tương thích byte-for-byte** với `ML-DSA-44/65/87`.

Khi trao đổi giữa JDK 24, OpenSSL, HSM, browser, CA hoặc firmware, hãy kiểm tra **FIPS 204 compliance, tên thuật toán chuẩn, key format, signature encoding và test vectors**. Tránh thay tên chuỗi mà không nâng library và di trú dữ liệu khóa.

### 10.2. Đừng tự thêm `SHA256withML-DSA`

FIPS 204 có biến thể **Pure ML-DSA** và **HashML-DSA** cho các giao thức có prehash. Nhưng `Signature.getInstance("ML-DSA")` không có nghĩa có thể tự làm:

```java
// Ví dụ CỐ Ý KHÔNG KHUYẾN NGHỊ như một phép thay thế FIPS HashML-DSA:
// byte[] digest = MessageDigest.getInstance("SHA-256").digest(message);
// signer.update(digest);
// signer.sign();
```

Đoạn trên sẽ ký **các byte digest như một thông điệp đầu vào**, **không tự chuyển** sang giao thức `HashML-DSA` đã chuẩn hóa. Trong chương trình cần interoperable, ký **đúng byte payload đã canonicalize** bằng API/protocol hỗ trợ biến thể ML-DSA được chỉ định. Java 24 Standard Names nêu `ML-DSA` và ba parameter-set names; không tự giả định mọi provider đều cung cấp `"SHA256withML-DSA"` hoặc context-string API giống OpenSSL.

### 10.3. Danh tính và chính sách khóa quan trọng ngang thuật toán

- **Kiểm tra trust anchor/key ID/certificate chain.** `verify()==true` chỉ khẳng định chữ ký phù hợp với public key và thông điệp được cung cấp; không tự chứng minh public key đó thuộc đúng doanh nghiệp.
- **Không lưu private key trong source repository, log hoặc artifact công khai.** Ưu tiên KMS/HSM/keystore phù hợp, phân quyền sign/verify và audit key usage.
- **Mỗi khóa có mục đích xác định.** Không tái sử dụng cùng private key không kiểm soát cho nhiều loại protocol hoặc tenant; đưa version, tenant/purpose và thông điệp vào **envelope có mã hóa rõ ràng**.
- **Chọn SecureRandom/provider thích hợp.** Không tự cấp seed dự đoán được; hệ thống kiểm soát FIPS cần provider/hardware đáp ứng chứng nhận riêng.
- **Bảo vệ chống replay/rollback ở cấp giao thức.** Chữ ký hợp lệ vẫn có thể là chữ ký của bản tin cũ; thêm timestamp, nonce/counter, expiry và anti-rollback khi cần.
- **Tạo riêng đối tượng `Signature` cho thao tác đồng thời.** Không chia sẻ một instance mutable cho nhiều request/virtual threads mà không đồng bộ.

**“FIPS 204 compliant algorithm” không đồng nghĩa “môi trường triển khai đã được FIPS 140 xác nhận”.** Nếu có yêu cầu pháp lý/chứng nhận, xác minh **cryptographic module/provider** đang được kiểm định và chính sách vận hành, không chỉ kiểm tra tên `ML-DSA` xuất hiện trong JDK.

## 11. Bảng lỗi thường gặp khi dùng ba parameter sets

| Triệu chứng hoặc nhận định | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| “44/65/87 là số bit của khóa” | Hiểu nhầm tên tham số | Nhớ `(k, ℓ) = (4,4)/(6,5)/(8,7)`; security categories là 2/3/5 |
| Sinh khóa bằng `initialize(44)` | Truyền nhầm tên bộ tham số thành keysize integer | Dùng `NamedParameterSpec.ML_DSA_44` hoặc provider algorithm `"ML-DSA-44"` |
| Mã luôn chạy ML-DSA-65 dù muốn 87 | Không `initialize` khi dùng `getInstance("ML-DSA")` trên SUN | Khởi tạo tường minh đúng parameter set |
| Chữ ký ML-DSA-44 dài 2.420 B bị coi là sai vì vượt public key 1.312 B | Nhầm mục đích/kích thước | Bảng FIPS 204: chữ ký lớn hơn public key là bình thường |
| `getEncoded().length` của public key không bằng 1.952 B | Đo độ dài `SubjectPublicKeyInfo` thay vì raw FIPS | Phân biệt DER X.509 wrapper và raw public key |
| Private key `getEncoded()` không bằng 4.032 B | PKCS#8 có metadata và có thể biểu diễn seed | Không ép kích thước raw expanded key lên encoding JCA |
| `NoSuchAlgorithmException` | Runtime trước Java 24, JVM/provider không hỗ trợ hoặc tên thuật toán sai | Kiểm tra `java --version`, provider, `KeyPairGenerator/Signature.getInstance` và Standard Names |
| `InvalidAlgorithmParameterException` | Provider không chấp nhận bộ tham số hoặc `initialize` sai | Dùng `NamedParameterSpec` chuẩn và provider hỗ trợ ML-DSA |
| `InvalidKeyException` khi `initSign`/`initVerify` | Nhầm key type/bộ tham số hoặc provider không hỗ trợ encoding | Dùng private key để ký, public key để xác minh; cùng parameter set và provider tương thích |
| `verify()==false` | Message bytes khác, signature bị thay đổi hoặc dùng sai public key | Kiểm tra encoding/canonicalization/payload và key registry; không “bỏ qua verify” |
| `verify()==true` với public key lấy từ request nhưng vẫn có giả mạo | Public key chưa có trust anchor | Xác minh certificate/fingerprint/key ID ngoài phép toán chữ ký |
| Ký một SHA-256 digest rồi gọi là HashML-DSA | Nhầm prehash application code với biến thể FIPS 204 | Dùng giao thức và API hỗ trợ variant chính xác |
| Dùng `Signature.getInstance("ML-DSA")` mà framework JWT từ chối | JCA algorithm support khác JOSE/JWS provider support | Triển khai theo RFC 9964 và kiểm thử end-to-end |
| Gặp certificate unknown signature algorithm | Consumer PKIX chưa hỗ trợ OID của ML-DSA | Đối chiếu RFC 9881 và khả năng của CA/SDK/trust store |
| Cần FIPS-certified module nên cho rằng JDK có ML-DSA là đủ | Nhầm tiêu chuẩn thuật toán với chứng nhận module | Kiểm tra FIPS 140 validation của cryptographic provider/HSM thực sự |

## 12. Chiến lược benchmark và triển khai

### 12.1. Đo đúng chi phí từng bộ

Một bài benchmark đầy đủ cần giữ nguyên payload và environment giữa ba bộ:

| Metric | Vì sao phải đo |
| --- | --- |
| `KeyPairGenerator.generateKeyPair()` latency | Tạo khóa có thể xảy ra lúc boot/rotate, khác tần suất của ký message |
| `Signature.sign()` throughput/P95 | Ảnh hưởng signer service, CI signing, CA/HSM |
| `Signature.verify()` throughput/P95 | Gateway và clients có thể verify nhiều hơn sign |
| Signature bytes + envelope bytes | Ảnh hưởng bandwidth/size limit của JOSE, COSE, X.509, message queues |
| Peak heap/RSS, allocations, CPU | Quan trọng với embedded, edge gateways và high-concurrency servers |
| Cross-provider verification | Dữ liệu có chạy được giữa JDK, OpenSSL, HSM và services khác không |
| Certificate/JWT/key rotation behavior | Đổi bộ tham số có cần rollout schema/key IDs/cert chain và clients? |

Chạy **mỗi phương án cùng JDK/vendor/build và hardware**, warmup JIT, sử dụng cùng message bytes, số lượng kiểm thử đủ lớn, lặp nhiều lần và báo median/percentiles. Đừng coi thời gian chạy ví dụ `MldsaParameterSets24` là số liệu benchmark: chương trình đó chủ yếu là bài kiểm tra chức năng.

### 12.2. Chuyển từ RSA/ECDSA/Dilithium cũ sang ML-DSA

Một lộ trình triển khai có thể là:

1. **Inventory**: các trường thuật toán trong DB, TLS certificates, JWT headers, firmware manifests, HSM, ca/clients và SDKs.
2. **Chọn profile**: category 2/3/5 theo policy và giao thức; viết rõ `"ML-DSA-44"`, `"ML-DSA-65"` hoặc `"ML-DSA-87"` trong policy.
3. **Hỗ trợ verify trước** ở các consumers, cập nhật trust store/JWK/COSE libraries/certificate parsers, benchmark các giới hạn payload.
4. **Thử nghiệm ký** trên một môi trường cô lập; xác minh từ Java và provider độc lập theo FIPS 204 + RFC phù hợp.
5. **Phân phối public keys/certificates có xác thực**, quản trị private keys và cập nhật key IDs/version; xây dựng khả năng cùng tồn tại nhiều thuật toán trong giai đoạn chuyển tiếp nếu policy cho phép.
6. **Canary**, giám sát `NoSuchAlgorithmException`, `InvalidKeyException`, `verify(false)`, latency, kích thước bản tin và tỷ lệ client thất bại; rollout có điều kiện.
7. **Ngừng thuật toán cũ theo lộ trình** đã phê duyệt, không “hạ xuống verify-all/accept-any-key” để giữ khả năng tương thích.

Không sử dụng `--enable-preview` chỉ để dùng ML-DSA trên Java 24; nó vốn là khả năng chính thức. Khi nâng lên Java 25–27, **API JCA cơ bản và ba parameter-set names vẫn áp dụng**, nhưng phải kiểm thử provider, certificate ecosystem và giao thức thực tế.

## 13. Checklist lựa chọn bộ tham số

1. **Ghi yêu cầu NIST category**: 2, 3 hay 5 — không chọn theo “số bit 44/65/87”.
2. **Đối chiếu FIPS 204**: public keys 1.312/1.952/2.592 B; expanded private keys 2.560/4.032/4.896 B; signatures 2.420/3.309/4.627 B.
3. **Phân biệt raw với key encoding**: `getEncoded()` là X.509/PKCS#8/format provider và không tự có kích thước raw.
4. **Chọn tường minh `NamedParameterSpec`** ở `KeyPairGenerator`; không dựa vào default SUN là ML-DSA-65.
5. **Sử dụng `Signature` đúng byte payload**; không thêm `MessageDigest` phía trước rồi gọi là FIPS HashML-DSA.
6. **Thử test thành công và thất bại**: message gốc, message bị sửa, wrong key, wrong algorithm/parameter set.
7. **Đảm bảo trust**: public key/certificate đã được xác thực; `verify()==true` một mình không xác thực danh tính.
8. **Đánh giá size/performance**: signed JWT/COSE, PKIX/certificate chains, network, storage và verify capacity.
9. **Bảo vệ private key và seed**: key lifecycle, KMS/HSM, rotation/revocation, không log hoặc export không cần thiết.
10. **Kiểm tra interoperability**: FIPS 204 vs Dilithium tiền chuẩn hóa, RFC 9881 và RFC 9964 theo đúng use case.
11. **Kiểm tra provider & compliance**: JDK 24+ thực sự có ML-DSA, chính sách FIPS 140 nếu tổ chức yêu cầu.
12. **Thiết kế upgrade**: phát hành thuật toán/parameter-set ID cùng chữ ký và kiểm thử nhiều JDK/providers.

## 14. Tài liệu chính thức và tiêu chuẩn hiện hành

1. [NIST FIPS 204 — Module-Lattice-Based Digital Signature Standard](https://csrc.nist.gov/pubs/fips/204/final) và [PDF FIPS 204](https://nvlpubs.nist.gov/nistpubs/fips/NIST.FIPS.204.pdf): **bảng 1** `(k,ℓ)`, mức category, **bảng 2** kích thước raw key/signature. Trang NIST có ghi **errata 31/07/2026** cần theo dõi khi triển khai theo đặc tả.
2. [OpenJDK — JEP 497: Quantum-Resistant Module-Lattice-Based Digital Signature Algorithm](https://openjdk.org/jeps/497): tích hợp ML-DSA **chính thức từ Java 24**.
3. [Oracle JDK 24 — Security Standard Algorithm Names](https://docs.oracle.com/en/java/javase/24/docs/specs/security/standard-names.html): tên `ML-DSA`, `ML-DSA-44/65/87` cho `KeyPairGenerator`, `KeyFactory`, `Signature`.
4. [Oracle JDK 24 — NamedParameterSpec](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/security/spec/NamedParameterSpec.html): các hằng `ML_DSA_44`, `ML_DSA_65`, `ML_DSA_87` có từ JDK 24.
5. [Oracle JDK 24 — SUN Provider](https://docs.oracle.com/en/java/javase/24/security/oracle-providers.html): implementations ML-DSA cho `KeyFactory`/`KeyPairGenerator`/`Signature` và **default ML-DSA-65**.
6. [Oracle Java 24 — Signature Javadoc](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/security/Signature.html) và [KeyPairGenerator Javadoc](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/security/KeyPairGenerator.html): vòng đời `initSign/update/sign`, `initVerify/update/verify`, khởi tạo param.
7. [Oracle JDK 27 — Security Standard Algorithm Names](https://docs.oracle.com/en/java/javase/27/docs/specs/security/standard-names.html): kiểm chứng ba bộ ML-DSA vẫn là tên chuẩn trên JDK mới.
8. [IETF RFC 9881 — ML-DSA in X.509 PKI](https://www.rfc-editor.org/rfc/rfc9881.html), **10/2025**: OID, `AlgorithmIdentifier`, key/cert encoding và profile PKIX.
9. [IETF RFC 9964 — ML-DSA for JOSE and COSE](https://www.rfc-editor.org/rfc/rfc9964.html), **05/2026**: algorithm/key IDs và quy tắc sử dụng chữ ký ML-DSA trong JWT/JWS, CBOR/COSE.
10. [Inside Java — JDK 24 Security Enhancements](https://inside.java/2025/04/08/jdk24-security-enhancements/): ví dụ chính thức `KeyPairGenerator.getInstance("ML-DSA")`, `NamedParameterSpec.ML_DSA_65` và `Signature.getInstance("ML-DSA")`.
