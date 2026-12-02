# Dẫn xuất `SecretKey` hoặc dữ liệu khóa với chiều dài phù hợp

## 1. Bài toán: từ bí mật ban đầu đến khóa đúng mục đích, đúng kích thước

Một giao thức mật mã thường có **input keying material (IKM)**, chẳng hạn bí mật dùng chung thu được từ một bước key agreement/key encapsulation, và cần tạo **khóa đối xứng dùng cho từng mục đích cụ thể**. Ví dụ, từ cùng một bí mật phiên, ứng dụng cần một khóa **AES-256** để mã hóa và một khóa **HMAC-SHA-256** độc lập để xác thực bản tin. Việc cắt, nối hay hash trực tiếp các byte bí mật mà không có đặc tả thường dẫn tới dùng lại khóa sai mục đích hoặc tạo khóa có chiều dài không hợp lệ.

**Key Derivation Function API** trong `javax.crypto.KDF` cung cấp một giao diện chung để yêu cầu provider mật mã **dẫn xuất khóa có gắn tên thuật toán (`SecretKey`)** hoặc **dữ liệu khóa ở dạng `byte[]`**. JDK tích hợp **HKDF** theo [RFC 5869](https://www.rfc-editor.org/rfc/rfc5869), với tên thuật toán như `HKDF-SHA256`. HKDF kết hợp **IKM**, **salt**, **info** và **chiều dài đầu ra tính bằng byte**.

Đây là bài học trong chương **Key Derivation Function API**, module **JAVA_VERSION_JAVA24**, với đề mục **“Dẫn xuất SecretKey hoặc dữ liệu khóa với chiều dài phù hợp”**. Trọng tâm là chọn `deriveKey` hay `deriveData`, quy đổi độ dài bit/byte, giới hạn HKDF, các rủi ro khi sử dụng và lộ trình áp dụng trên JDK mới.

> **Mốc phiên bản áp dụng hiện nay (29/11/2026):** **JEP 478 — Key Derivation Function API (Preview)** đưa `KDF` và `HKDFParameterSpec` vào **Java 24 ở mức preview**: phải biên dịch/chạy với `--enable-preview`. **JEP 510** đưa **API chính thức vào Java 25**, không thay đổi thiết kế API so với bản preview của Java 24. API tiếp tục tồn tại trên **JDK 26–27** và **không cần preview** trên những bản đó. Chỉ dùng cờ preview khi xây dựng/chạy **mẫu riêng cho JDK 24**, không khuyến nghị giữ dự án mới trên bản preview cũ.

| Java | Trạng thái `javax.crypto.KDF` | Cấu hình biên dịch/chạy |
| --- | --- | --- |
| **Java 24** | **JEP 478 — Preview** | `javac --enable-preview --release 24`; `java --enable-preview` |
| **Java 25** | **JEP 510 — API chính thức** | `javac` và `java` bình thường |
| **Java 26, Java 27** | **API chuẩn tiếp tục được hỗ trợ** | Không cần `--enable-preview` chỉ vì sử dụng KDF |

**Sau bài này**, bạn có thể giải thích công dụng của HKDF, chọn kích thước phù hợp cho AES/HMAC, viết mã Java 24 có thể chạy với `--enable-preview`, phân biệt `SecretKey` và raw bytes, xác minh bằng test vector RFC 5869 và đánh giá bảo mật khi chuyển sang JDK 25+.

Nguồn chính: [JEP 478](https://openjdk.org/jeps/478), [JEP 510](https://openjdk.org/jeps/510), [Javadoc KDF Java 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/javax/crypto/KDF.html), [Javadoc HKDFParameterSpec Java 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/javax/crypto/spec/HKDFParameterSpec.html), [JDK 25 Security Enhancements](https://inside.java/2025/09/24/jdk25-security-enhancements/).

## 2. HKDF hoạt động thế nào: Extract và Expand

HKDF là **HMAC-based Extract-and-Expand Key Derivation Function** được chuẩn hóa trong RFC 5869. Có hai giai đoạn có ý nghĩa khác nhau:

1. **Extract:** nhận IKM và salt; tính **pseudorandom key (PRK)** với độ dài bằng đầu ra hash/HMAC. Với `HKDF-SHA256`, PRK dài **32 byte**.
2. **Expand:** nhận PRK, thông tin ràng buộc ngữ cảnh `info` và yêu cầu độ dài `L` byte; tạo **output keying material (OKM)** dài đúng `L`, miễn là `L` nằm trong giới hạn của HKDF.

```mermaid
flowchart TD
    A[IKM: bí mật ban đầu] --> E[HKDF-Extract]
    B[Salt: ngẫu nhiên hoặc do giao thức xác định] --> E
    E --> P[PRK: khóa giả ngẫu nhiên]
    P --> X[HKDF-Expand]
    C[Info: protocol / version / purpose] --> X
    D[Length L: số BYTE cần sinh] --> X
    X --> O[OKM: dữ liệu khóa dài L byte]
    O --> K[deriveKey: SecretKey gắn thuật toán]
    O --> R[deriveData: byte array thô]
```

### 2.1. Ba tham số dễ hiểu nhầm

| Thành phần | Vai trò bảo mật | Quy tắc thực tế |
| --- | --- | --- |
| **IKM** | Bí mật chứa entropy, ví dụ key agreement secret hoặc root secret đáng tin cậy | Phải đến từ nguồn/giao thức được thiết kế đúng; không dùng chuỗi password yếu rồi kỳ vọng HKDF làm nó mạnh lên |
| **Salt** | Làm giai đoạn Extract độc lập hơn với hoàn cảnh, bổ sung tính an toàn về phân phối đầu vào | Thường **không cần bí mật**; nếu giao thức cho phép, tạo ngẫu nhiên bằng `SecureRandom`. Muốn hai bên cùng dẫn xuất phải dùng **cùng salt** |
| **Info** | **Domain separation**: ràng buộc key vào giao thức, phiên bản, hướng truyền và mục đích | Đặt nhãn tường minh, ổn định, khác nhau cho mỗi mục đích; encode bằng UTF-8 hoặc encoding do giao thức xác định |

**HKDF không tạo entropy mới.** Nếu IKM có ít entropy, đầu ra 32 byte **không tự trở thành** bí mật mạnh 256 bit. Độ dài `L` là **kích thước đầu ra**, không phải một phép đo trực tiếp độ mạnh của bí mật gốc.

**Ví dụ domain separation:** Cùng IKM và salt, hai chuỗi `info` sau phải khác nhau:

```text
myapp:v1:client-to-server:aes-256-gcm
myapp:v1:server-to-client:aes-256-gcm
```

Trong ứng dụng khác có thể thêm nhãn `encryption` / `authentication` hoặc key usage ID. Không nối nhiều trường với dấu phân cách có thể xuất hiện trong dữ liệu người dùng mà không có escaping/length-prefix: ví dụ `"a:b" + ":" + "c"` có thể trùng với `"a" + ":" + "b:c"`. Giao thức cần quy định encoding không nhập nhằng.

## 3. Hai phương thức đầu ra: `deriveKey` và `deriveData`

Trong JDK 24 (và các JDK sau), điểm vào chính là:

```java
import javax.crypto.KDF;
import javax.crypto.SecretKey;
import javax.crypto.spec.HKDFParameterSpec;
import java.security.spec.AlgorithmParameterSpec;

KDF kdf = KDF.getInstance("HKDF-SHA256");

AlgorithmParameterSpec spec = HKDFParameterSpec.ofExtract()
        .addIKM(ikm)
        .addSalt(salt)
        .thenExpand(info, 32);

SecretKey aesKey = kdf.deriveKey("AES", spec);
// Hoặc: byte[] raw = kdf.deriveData(spec);
```

Ở đây `ikm`, `salt` và `info` là các `byte[]` do code gọi cung cấp. Số `32` **là số byte**, tạo **256 bit** vật liệu khóa.

| API | Trả về | Nên dùng khi | Điểm cần kiểm tra |
| --- | --- | --- | --- |
| `kdf.deriveKey("AES", spec)` | `SecretKey` với algorithm name `AES` | Dùng trực tiếp với `Cipher`, không cần xuất raw bytes | `spec` phải chỉ định **đúng số byte AES hỗ trợ**; tên `AES` không tự thay `L` |
| `kdf.deriveKey("HmacSHA256", spec)` | `SecretKey` cho HMAC | Dùng với `Mac`, tránh tạo/giữ byte array thô nếu không cần | Chiều dài khóa phải theo mục đích và security policy |
| `kdf.deriveData(spec)` | `byte[]` | Giao thức thực sự yêu cầu dữ liệu khóa ở dạng octets hoặc thao tác tiếp với output | Người gọi quản lý số byte, lưu trữ, vòng đời và việc xóa dữ liệu nhạy cảm |

**Không có API “`deriveKey` tự chọn 256 bit theo tên `AES`”.** Trong cách dùng HKDF, độ dài đầu ra nằm ở `thenExpand(info, length)` hoặc `expandOnly(prk, info, length)`. `deriveKey` quyết định **kiểu đối tượng và tên thuật toán của khóa dẫn xuất**, chứ không có nhiệm vụ tự thiết kế kích thước phù hợp cho ứng dụng.

### 3.1. Khi nào tránh `getEncoded()`?

Một `SecretKey` có thể đến từ provider hoặc thiết bị phần cứng **không cho phép xuất nội dung bí mật**. Khi đó, `key.getEncoded()` có thể trả `null`. Vì thế, **đừng gọi `getEncoded()` chỉ để chứng minh `deriveKey` đã thành công**; và đừng biến khóa thành `byte[]` nếu `Cipher` hay `Mac` đã có thể dùng `SecretKey` trực tiếp. Với `deriveData`, output cố ý là byte array và bạn phải chịu trách nhiệm bảo vệ nó.

### 3.2. Sơ đồ chọn hướng trả kết quả

```text
Đã có IKM hợp lệ + salt + info + độ dài L (byte)?
    │
    ├── Muốn dùng trong Cipher/Mac/JCA
    │     └── KDF.deriveKey("AES" / "HmacSHA256", spec)
    │             └── giữ dưới dạng SecretKey
    │
    └── Giao thức yêu cầu chuỗi byte khóa
          └── KDF.deriveData(spec)
                └── quản lý byte[], phân phối/lưu trữ/xóa an toàn
```

## 4. Chọn đúng chiều dài: bit, byte, giới hạn HKDF

### 4.1. Bit và byte phải được quy đổi chính xác

```text
lengthBytes = keyLengthBits / 8

AES-128: 128 bit / 8 = 16 byte
AES-192: 192 bit / 8 = 24 byte
AES-256: 256 bit / 8 = 32 byte
```

| Mục đích đầu ra | Độ dài thông dụng | Tham số `L` minh họa | Ghi chú |
| --- | --- | --- | --- |
| **AES-128** | 128 bit | **16** byte | Thuật toán AES nhận 16/24/32 byte; 16 không có nghĩa HKDF-SHA128 |
| **AES-192** | 192 bit | **24** byte | Chọn theo khả năng cipher/provider và giao thức |
| **AES-256** | 256 bit | **32** byte | `deriveKey("AES", ...)` + `thenExpand(info, 32)` |
| **ChaCha20** | 256 bit | **32** byte | Nếu JCA/provider và giao thức yêu cầu ChaCha20, dùng tên thuật toán phù hợp |
| **HMAC-SHA-256 key** | Thường chọn 256 bit | **32** byte trong ví dụ | HMAC hỗ trợ nhiều độ dài khóa; 32 byte là lựa chọn thực tế thường gặp, không phải “digest output length bắt buộc cho mọi HMAC” |
| **Dữ liệu khóa thô cho giao thức** | Do đặc tả giao thức quyết định | Ví dụ **42** hoặc **48** byte | Chỉ chọn nếu các bên đã thống nhất ngữ nghĩa và cách chia vật liệu |

**Không nhầm với những kích thước khác:** AES-GCM thường dùng **nonce 12 byte (96 bit)** và **authentication tag 16 byte (128 bit)**; các giá trị đó **không phải** chiều dài AES key. Ví dụ AES-256-GCM vẫn cần **32 byte khóa**, dù nonce 12 byte và tag 16 byte. Nonce GCM phải **không trùng lặp đối với cùng khóa**; nó được quản lý riêng theo giao thức, không nên tùy tiện dùng một phần khóa HKDF làm nonce cố định.

### 4.2. Giới hạn của RFC 5869

HKDF-Expand yêu cầu:

\[
1 \leq L \leq 255 \times \mathrm{HashLen}
\]

Với các thuật toán SunJCE có trên các JDK hiện hành:

| HKDF | HashLen | L tối đa theo RFC 5869 |
| --- | ---: | ---: |
| `HKDF-SHA256` | 32 byte | **8.160 byte** |
| `HKDF-SHA384` | 48 byte | **12.240 byte** |
| `HKDF-SHA512` | 64 byte | **16.320 byte** |

`HKDFParameterSpec.Builder.thenExpand(info, length)` yêu cầu `length > 0`. Giá trị không dương bị từ chối ngay trong builder (ví dụ `IllegalArgumentException`); giá trị quá `255 × HashLen` hoặc tham số không phù hợp bị provider từ chối khi dẫn xuất (thường là `InvalidAlgorithmParameterException`).

**Đừng chọn thuật toán hash chỉ để “nặn ra khóa rất dài”.** HKDF dùng tạo số lượng hữu hạn khóa/ngữ cảnh có cấu trúc; nếu cần lượng lớn random stream hoặc key schedule đặc biệt, hãy dùng thiết kế/giao thức được chuẩn hóa phù hợp. Output dài hơn không tăng entropy của IKM.

### 4.3. `extractOnly` không nhận `L`

`HKDFParameterSpec.ofExtract().addIKM(...).addSalt(...).extractOnly()` tạo **spec cho bước Extract**, nên độ dài PRK **được quyết định bởi hash**, không phải giá trị `L` do caller chọn. Ví dụ `HKDF-SHA256` cho PRK 32 byte, `HKDF-SHA512` cho PRK 64 byte. Để chọn độ dài cuối cùng, dùng **Extract-then-Expand** hoặc `expandOnly` với PRK phù hợp.

## 5. Ví dụ Java 24 — Dẫn xuất `SecretKey` AES-256 và sử dụng với AES-GCM

Ví dụ sau tạo IKM và salt bằng `SecureRandom`, dẫn xuất khóa AES-256 theo nhãn `info` và **dùng trực tiếp `SecretKey` với `Cipher`**. Không in khóa hoặc cố xuất `getEncoded()`. Phần AES-GCM chỉ có **một lần mã hóa** để minh họa độ dài khóa, nonce và tag là các tham số **khác nhau**.

Tạo `DerivedAesKey24.java`:

```java
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.Cipher;
import javax.crypto.KDF;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.HKDFParameterSpec;

public class DerivedAesKey24 {
    public static void main(String[] args) throws Exception {
        SecureRandom random = new SecureRandom();
        byte[] ikm = new byte[32];   // Bí mật ngẫu nhiên cho demo; không phải password
        byte[] salt = new byte[32];  // Salt được lưu/truyền theo giao thức
        byte[] nonce = new byte[12]; // Nonce riêng của AES-GCM
        random.nextBytes(ikm);
        random.nextBytes(salt);
        random.nextBytes(nonce);

        try {
            byte[] info = "demo:v1:encryption:aes-256-gcm"
                    .getBytes(StandardCharsets.UTF_8);

            KDF hkdf = KDF.getInstance("HKDF-SHA256");
            SecretKey aesKey = hkdf.deriveKey(
                    "AES",
                    HKDFParameterSpec.ofExtract()
                            .addIKM(ikm)
                            .addSalt(salt)
                            .thenExpand(info, 32));  // 32 BYTE = 256 bit

            byte[] message = "Thông điệp minh họa"
                    .getBytes(StandardCharsets.UTF_8);

            Cipher encrypt = Cipher.getInstance("AES/GCM/NoPadding");
            encrypt.init(Cipher.ENCRYPT_MODE, aesKey,
                    new GCMParameterSpec(128, nonce)); // tag 128 BIT
            byte[] ciphertextAndTag = encrypt.doFinal(message);

            Cipher decrypt = Cipher.getInstance("AES/GCM/NoPadding");
            decrypt.init(Cipher.DECRYPT_MODE, aesKey,
                    new GCMParameterSpec(128, nonce));
            byte[] recovered = decrypt.doFinal(ciphertextAndTag);

            System.out.println("Key algorithm: " + aesKey.getAlgorithm());
            System.out.println("HKDF output requested: 32 bytes");
            System.out.println("Round trip: "
                    + Arrays.equals(message, recovered));
        } finally {
            Arrays.fill(ikm, (byte) 0);
            Arrays.fill(salt, (byte) 0);
            Arrays.fill(nonce, (byte) 0);
        }
    }
}
```

Trên **JDK 24**, dùng cờ preview:

```bash
java --version
javac --version
javac --enable-preview --release 24 DerivedAesKey24.java
java --enable-preview DerivedAesKey24
```

Kết quả logic:

```text
Key algorithm: AES
HKDF output requested: 32 bytes
Round trip: true
```

**Giải thích bảo mật:**

- `SecureRandom` tạo IKM và salt cho demo. Trong ứng dụng thật, IKM thường đến từ **bí mật do giao thức key establishment cung cấp**, không nhất thiết từ một mảng random độc lập mỗi lần chạy.
- Salt **không nhất thiết bí mật** nhưng hai bên muốn dẫn xuất cùng khóa phải có **IKM, salt, info, thuật toán HKDF và L giống nhau**; không chỉ cần cùng password/request ID.
- `new GCMParameterSpec(128, nonce)` có **128 là số bit của tag**. `nonce.length == 12`, còn **khóa AES được yêu cầu 32 byte qua HKDF**.
- Nếu mã hóa nhiều thông điệp bằng cùng `aesKey`, hệ thống phải quản lý nonce **duy nhất cho mỗi lần mã hóa**, bao gồm khi restart/retry. Ví dụ này không phải một giao thức quản lý nonce đầy đủ.
- `Arrays.fill` giảm thời gian raw arrays có giá trị rõ ràng trong bộ nhớ, nhưng **không bảo đảm xóa tất cả bản sao trên heap, trong provider hoặc bên ngoài JVM**. Với dữ liệu sản phẩm, cân nhắc key management/KMS/HSM và giới hạn logging/dumps.

Trên **JDK 25, 26 hoặc 27**, API đã chính thức: cùng source có thể biên dịch/chạy bằng `javac DerivedAesKey24.java` và `java DerivedAesKey24` mà **không cần preview**. Tên lớp có hậu tố `24` để phân biệt ví dụ của module, không có nghĩa thiết kế đã bị loại bỏ.

## 6. Ví dụ Java 24 — Dẫn xuất raw `byte[]` với `deriveData`

Trong một số giao thức, tầng transport/crypto library muốn nhận **octets** thay vì một `SecretKey`. Khi ấy `deriveData` là API phù hợp hơn; phải tự quản lý độ dài và vùng nhớ chứa bí mật.

Tạo `DerivedBytes24.java`:

```java
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.KDF;
import javax.crypto.spec.HKDFParameterSpec;

public class DerivedBytes24 {
    public static void main(String[] args) throws Exception {
        byte[] ikm = new byte[32];
        byte[] salt = new byte[32];
        SecureRandom random = new SecureRandom();
        random.nextBytes(ikm);
        random.nextBytes(salt);

        byte[] output = null;
        try {
            // Mục đích riêng, không trùng nhãn AES trong ví dụ trước.
            byte[] info = "demo:v1:protocol-export:context-1"
                    .getBytes(StandardCharsets.UTF_8);
            int outputLengthBytes = 48; // giao thức minh họa đòi 48 octets

            KDF hkdf = KDF.getInstance("HKDF-SHA256");
            output = hkdf.deriveData(
                    HKDFParameterSpec.ofExtract()
                            .addIKM(ikm)
                            .addSalt(salt)
                            .thenExpand(info, outputLengthBytes));

            if (output.length != outputLengthBytes) {
                throw new IllegalStateException("Unexpected HKDF length");
            }
            System.out.println("Derived raw bytes: " + output.length);
            // Chuyển trực tiếp cho thành phần giao thức đáng tin cậy;
            // không log, không chuyển thành String hay base64 để debug.
        } finally {
            if (output != null) {
                Arrays.fill(output, (byte) 0);
            }
            Arrays.fill(ikm, (byte) 0);
            Arrays.fill(salt, (byte) 0);
        }
    }
}
```

Chạy trên **Java 24**:

```bash
javac --enable-preview --release 24 DerivedBytes24.java
java --enable-preview DerivedBytes24
```

Kết quả:

```text
Derived raw bytes: 48
```

Tình huống **có thể** dùng `deriveData`: giao thức định nghĩa một trường xuất khóa có đúng 48 octets. **Không tự ý chia 48 byte thành nhiều khóa** nếu giao thức không định nghĩa cách chia: hãy đặt nhãn `info` khác nhau và **dẫn xuất độc lập** khi cần nhiều khóa, hoặc tuân theo key schedule của giao thức chuẩn.

### 6.1. Dẫn xuất khóa MAC riêng biệt, không dùng lại khóa AES

Nếu cần HMAC-SHA256 cùng với AES, dẫn xuất **hai khóa riêng** với nhãn domain khác nhau:

```java
// Đoạn mã đặt trong phương thức có ikm và salt hợp lệ, throws Exception.
KDF hkdf = KDF.getInstance("HKDF-SHA256");

SecretKey aes = hkdf.deriveKey("AES",
        HKDFParameterSpec.ofExtract().addIKM(ikm).addSalt(salt)
                .thenExpand("app:v1:enc".getBytes(StandardCharsets.UTF_8), 32));

SecretKey mac = hkdf.deriveKey("HmacSHA256",
        HKDFParameterSpec.ofExtract().addIKM(ikm).addSalt(salt)
                .thenExpand("app:v1:mac".getBytes(StandardCharsets.UTF_8), 32));
```

Đây là **đoạn minh họa gắn vào code đã có imports**, không phải file độc lập. Cần import `KDF`, `SecretKey`, `HKDFParameterSpec` và `StandardCharsets`. Trong thiết kế thực tế, **AES-GCM đã cung cấp authenticated encryption** nên thường **không cần HMAC riêng cho cùng ciphertext**; ví dụ này minh họa **key separation** cho một giao thức có cả hai mục đích, không khuyến nghị tự thiết kế cơ chế encrypt-then-MAC.

## 7. `extractOnly` và `expandOnly`: khi nào dùng thay `thenExpand`?

`HKDFParameterSpec` hỗ trợ **ba hình thức** trong RFC 5869:

| Spec | Vai trò | Output |
| --- | --- | --- |
| `ofExtract().addIKM(...).addSalt(...).extractOnly()` | Chỉ thực hiện **HKDF-Extract** | PRK có độ dài **HashLen**, không có `L` tùy ý |
| `expandOnly(prk, info, L)` | Chỉ thực hiện **HKDF-Expand** khi đã có PRK hợp lệ | `L` byte, giới hạn `255 × HashLen` |
| `ofExtract().addIKM(...).addSalt(...).thenExpand(info, L)` | Thực hiện **Extract + Expand** liền nhau | `L` byte — nên dùng cho phần lớn ví dụ dẫn xuất khóa cuối |

Ví dụ hai bước chỉ phục vụ trường hợp giao thức đã định nghĩa rõ cách lưu/chuyển PRK:

```java
// Mã minh họa trong phương thức có ikm, salt, info, throws Exception.
byte[] prkBytes = KDF.getInstance("HKDF-SHA256").deriveData(
        HKDFParameterSpec.ofExtract()
                .addIKM(ikm).addSalt(salt).extractOnly());
try {
    // Không sử dụng bản sao PRK ngoài phạm vi cần thiết.
    javax.crypto.SecretKey prk =
            new javax.crypto.spec.SecretKeySpec(prkBytes, "HKDF");
    byte[] okm = KDF.getInstance("HKDF-SHA256").deriveData(
            HKDFParameterSpec.expandOnly(prk, info, 32));
    try {
        // Sử dụng okm theo giao thức ...
    } finally {
        Arrays.fill(okm, (byte) 0);
    }
} finally {
    Arrays.fill(prkBytes, (byte) 0);
}
```

Mã này cần `import java.util.Arrays;` và các imports `KDF`/`HKDFParameterSpec` tương ứng. Nó minh họa **hình dạng API**, không phải hướng dẫn lưu PRK trên disk. **Nếu không có lý do giao thức bắt buộc tách hai pha, ưu tiên `thenExpand(...)`**: ít code và ít cơ hội tạo bản sao PRK/secret material.

Javadoc cho phép `addIKM(SecretKey)` / `addSalt(SecretKey)` và gọi các hàm đó nhiều lần để cung cấp các phần keying material; đặc biệt hữu ích khi provider hỗ trợ **khóa không thể xuất nội dung** ở thiết bị mật mã. Điều này không có nghĩa mọi provider đều hỗ trợ mọi kiểu `SecretKey`: kiểm tra `NoSuchAlgorithmException` và `InvalidAlgorithmParameterException` thực tế.

## 8. Kiểm tra bằng test vector RFC 5869: tránh “code chạy được nhưng dẫn xuất sai”

Với mật mã, việc kiểm tra **độ dài** chưa đủ; phải đối chiếu **byte output** với **test vector chuẩn**. RFC 5869 Appendix A.1 cung cấp vector HKDF-SHA256 với `L=42`, IKM dài 22 byte chứa `0x0b`, salt `000102...0c`, info `f0f1...f9`.

Tạo `HkdfRfcVector24.java`:

```java
import java.security.MessageDigest;
import java.util.Arrays;
import java.util.HexFormat;
import javax.crypto.KDF;
import javax.crypto.spec.HKDFParameterSpec;

public class HkdfRfcVector24 {
    public static void main(String[] args) throws Exception {
        byte[] ikm = new byte[22];
        Arrays.fill(ikm, (byte) 0x0b);
        byte[] salt = HexFormat.of().parseHex(
                "000102030405060708090a0b0c");
        byte[] info = HexFormat.of().parseHex(
                "f0f1f2f3f4f5f6f7f8f9");

        byte[] expected = HexFormat.of().parseHex(
                "3cb25f25faacd57a90434f64d0362f2a" +
                "2d2d0a90cf1a5a4c5db02d56ecc4c5bf" +
                "34007208d5b887185865");

        byte[] actual = KDF.getInstance("HKDF-SHA256").deriveData(
                HKDFParameterSpec.ofExtract()
                        .addIKM(ikm)
                        .addSalt(salt)
                        .thenExpand(info, 42));

        if (actual.length != 42
                || !MessageDigest.isEqual(actual, expected)) {
            throw new AssertionError("RFC 5869 vector mismatch");
        }
        System.out.println("RFC 5869 A.1 OK: " + actual.length + " bytes");
        // Vector này công khai và chỉ dùng cho kiểm thử, không phải secret.
    }
}
```

Chạy trên **Java 24**:

```bash
javac --enable-preview --release 24 HkdfRfcVector24.java
java --enable-preview HkdfRfcVector24
```

Kết quả nếu provider thực hiện đúng RFC 5869:

```text
RFC 5869 A.1 OK: 42 bytes
```

**Chỉ với test vector công khai**, có thể kiểm tra hex output khi debug. Không copy thói quen in raw bytes từ test vào code dùng IKM và khóa bí mật thật. Với một provider/hardware khác, nên chạy test vector chuẩn và integration test xác nhận đúng giao thức, không chỉ kiểm tra `getAlgorithm()` hoặc độ dài mảng.

## 9. Provider, concurrency và vòng đời khóa

### 9.1. Provider selection có thể được trì hoãn

`KDF.getInstance("HKDF-SHA256")` sử dụng cơ chế **JCA provider**. Nếu không chỉ định provider, theo Javadoc Java 24, việc chọn provider cụ thể có thể **trì hoãn tới lúc `deriveKey` hoặc `deriveData`**, nhằm tìm provider phù hợp cả thuật toán, tham số và key material (đặc biệt trường hợp khóa phần cứng không xuất được).

Đừng gọi `getProviderName()`/`getParameters()` trước khi dẫn xuất chỉ để log tên provider nếu điều đó **ép chọn provider sớm** và có thể cản trở lựa chọn hỗ trợ IKM thực tế. Khi bắt buộc dùng HSM/FIPS provider, cấu hình và kiểm thử thuật toán/provider rõ ràng, không giả định cứ có tên `HKDF-SHA256` là tất cả implementation đều hỗ trợ một key type.

### 9.2. Không chia sẻ tùy tiện một `KDF` giữa nhiều threads

Javadoc `KDF` nêu các phương thức **không được mặc định bảo đảm thread-safe**. Trong web server dùng platform hoặc virtual threads, mỗi tác vụ có thể tạo `KDF` riêng, hoặc áp dụng cơ chế đồng bộ theo hợp đồng provider. **Không dùng cùng một instance không đồng bộ** để tối ưu vi mô khi chưa kiểm chứng thread safety; `HKDFParameterSpec.Builder` cũng không thread-safe.

### 9.3. Bảo vệ vật liệu bí mật

- **Không log** IKM, PRK, OKM, `SecretKey.getEncoded()`, raw secrets dưới dạng hex/base64 hoặc đưa vào URL/exception message.
- **Giữ lifetime ngắn** cho mảng chứa IKM/OKM; dùng `Arrays.fill` trong `finally` khi phù hợp, nhưng biết rằng Java heap/GC/provider có thể lưu các bản sao khác.
- **Tránh `String` chứa khóa bí mật** vì immutable và không có cơ chế xóa có kiểm soát; dùng các API key/container mật mã theo mô hình hệ thống.
- **Tách khóa theo mục đích** bằng `info`, không dùng một AES key cho các protocol directions hoặc khác công dụng chỉ vì tất cả đều có 32 byte.
- **Quản lý salt/parameters** trong key schedule: muốn tạo lại đúng khóa cần dùng đúng IKM, salt, info, hash và length; salt không phải mật khẩu và không có tác dụng nếu bí mật nguồn đã bị lộ.
- **Kiểm thử key rotation và versioning**: thêm nhãn version/protocol vào `info` hoặc thông điệp giao thức, không đổi silently giữa các services rồi làm hai bên dẫn xuất khóa khác nhau.

### 9.4. Vì sao HKDF không phải password hashing?

HKDF được thiết kế cho **keying material có entropy thích hợp**. Một **mật khẩu do con người chọn** thường không đủ entropy, và HKDF không được thiết kế với chi phí CPU/RAM cao để cản brute force. Không thay Argon2id/scrypt/PBKDF2 (với tham số và threat model phù hợp) bằng:

```java
// MÃ CỐ Ý SAI VỀ THIẾT KẾ BẢO MẬT:
// byte[] ikm = password.getBytes(StandardCharsets.UTF_8);
// KDF.getInstance("HKDF-SHA256").deriveKey("AES", ...);
```

API `KDF` có thể mở rộng cho các thuật toán khác qua providers, nhưng **không suy ra OpenJDK 24–27 mặc định cung cấp Argon2id qua `KDF.getInstance("Argon2id")`**. Với password-derived encryption keys, dùng **password KDF chuyên dụng** và quản lý salt/work factor theo hướng dẫn mật mã hiện hành; nếu hệ thống yêu cầu, dùng `SecretKeyFactory`/provider phù hợp.

**HKDF cũng không tự làm hệ thống chống lượng tử.** Trong Java 24 có các thuật toán post-quantum như ML-KEM/ML-DSA và các khả năng bảo mật khác; HKDF có thể tham gia **key schedule sau bước KEM/key agreement** khi giao thức quy định, nhưng an toàn hậu lượng tử đến từ **cả giao thức và nguồn shared secret**, không đến từ việc gọi `KDF` riêng lẻ.

## 10. Bảng lỗi và hướng chẩn đoán

| Dấu hiệu | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| `cannot find symbol: KDF` hoặc cảnh báo preview trên JDK 24 | Chưa bật `--enable-preview` hoặc dùng JDK trước 24 | Kiểm tra `java/javac --version`; biên dịch `--enable-preview --release 24`, runtime `--enable-preview` |
| Biên dịch Java 25+ nhưng vẫn dùng flag preview cho API KDF | Dùng lại lệnh lịch sử không cần thiết | Bỏ preview nếu chỉ dùng KDF đã chuẩn hóa |
| `NoSuchAlgorithmException` cho `KDF.getInstance(...)` | Tên thuật toán sai, security provider không hỗ trợ hoặc runtime/JDK không phù hợp | Dùng `HKDF-SHA256`/384/512 theo provider; kiểm tra danh sách provider và policy |
| `IllegalArgumentException` ở `thenExpand(..., 0)` | Độ dài output phải **lớn hơn 0** | Chọn L phù hợp tính bằng **byte** |
| `InvalidAlgorithmParameterException` trong `deriveData/deriveKey` | HKDF parameters không hợp lệ, output vượt `255 × HashLen` hoặc provider từ chối key material | Kiểm tra IKM, PRK, salt, info, L, HMAC algorithm và provider |
| Khóa AES bị từ chối khi dùng `Cipher.init` | Chọn L không phải 16/24/32 byte, sai thuật toán/provider/policy | Dẫn xuất 16/24/32 byte theo đúng chế độ AES |
| `SecretKey.getEncoded() == null` | Khóa không thể export hoặc provider không cung cấp encoding | Giữ `SecretKey` và dùng `Cipher`/`Mac` trực tiếp |
| Hai service dẫn xuất khóa khác nhau | Không khớp IKM, salt, info, L, algorithm, encoding hoặc thứ tự fields | Chuẩn hóa key schedule/protocol version, dùng RFC vectors và integration tests |
| Cùng IKM dẫn xuất lại cùng key cho hai mục đích | Dùng trùng `salt/info/L` | Thiết kế domain separation rõ ràng cho từng usage và direction |
| AES-GCM lỗi xác thực `AEADBadTagException` | Key, nonce, ciphertext/AAD/tag không khớp hoặc dữ liệu bị sửa | Kiểm tra message framing, nonce uniqueness, AAD và tham số cùng khóa; không tự bỏ qua tag |
| KDF code chạy trên một thread nhưng lỗi bất thường dưới tải | Chia sẻ `KDF`/Builder không thread-safe hoặc provider đặc thù | Tạo instance per task hay đồng bộ phù hợp; kiểm thử provider thực tế |
| Mã hóa dùng khóa dẫn từ password yếu | HKDF không phải password-hardening KDF | Chọn password KDF chuyên dụng, tham số chống brute force phù hợp |

## 11. Checklist triển khai và kiểm thử trên JDK mới

1. **Xác định đúng JDK:** Java 24 preview JEP 478; Java 25+ chuẩn JEP 510. Không giữ hướng dẫn preview khi chạy bản chính thức.
2. **Xác định IKM:** đến từ SecureRandom/key agreement/KEM hoặc root secret hợp lệ; không cho rằng 32 byte output tạo được 256 bit entropy từ password yếu.
3. **Chọn `HKDF-SHA256`/`SHA384`/`SHA512`** theo giao thức/provider, tính `HashLen` và `L_max = 255 × HashLen`.
4. **Chọn `L` bằng byte:** AES-128/192/256 tương ứng 16/24/32; không truyền `256` cho AES-256 vào `thenExpand`.
5. **Chọn API output:** `deriveKey("AES", spec)` khi dùng JCA; `deriveData(spec)` chỉ khi giao thức cần raw bytes.
6. **Tách mục đích:** `info` khác nhau cho key usage, protocol version và hai chiều truyền; encoding không nhập nhằng.
7. **Đúng salt:** ghi/truyền theo giao thức, tạo ngẫu nhiên khi thích hợp; không yêu cầu salt là secret.
8. **Kiểm soát key lifecycle:** không log keys/PRK/OKM; dùng `try/finally` dọn raw arrays khi khả thi, hiểu giới hạn của Java heap.
9. **Kiểm tra test vectors:** chạy RFC 5869 A.1, unit tests cho L=16/24/32, các giá trị 0/vượt giới hạn, và negative tests cho provider không hỗ trợ.
10. **Kiểm thử thuật toán thật:** dùng `SecretKey` trong `Cipher`/`Mac`, kiểm tra key length theo use case, nonce/tag/AAD đúng protocol; không chỉ assert `getAlgorithm()`.
11. **Hỗ trợ nhiều runtimes:** kiểm tra provider selection, hardware key support, chính sách bảo mật/FIPS, không giả định mọi `SecretKey` có `getEncoded()`.
12. **Dẫn xuất lại có kiểm soát:** với cùng IKM/salt/info/L/algorithm phải tái lập output; khi nâng JDK/provider, so sánh test vectors và kết quả integration.

## 12. Tài liệu chính thức và nguồn còn áp dụng

1. [OpenJDK — JEP 478: Key Derivation Function API (Preview)](https://openjdk.org/jeps/478): quyết định đưa KDF API vào **Java 24 ở mức preview**.
2. [Oracle JDK 24 — Javadoc `javax.crypto.KDF`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/javax/crypto/KDF.html): chữ ký `getInstance`, `deriveKey`, `deriveData`; provider selection và thread-safety.
3. [Oracle JDK 24 — Javadoc `HKDFParameterSpec`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/javax/crypto/spec/HKDFParameterSpec.html), [`Builder`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/javax/crypto/spec/HKDFParameterSpec.Builder.html): `ofExtract`, `addIKM`, `addSalt`, `extractOnly`, `thenExpand`, `expandOnly` và giới hạn `L`.
4. [Oracle JDK 24 — Java Cryptography Architecture Reference Guide](https://docs.oracle.com/en/java/javase/24/security/java-cryptography-architecture-jca-reference-guide.html): ví dụ tạo AES key và phân biệt `deriveData` / `deriveKey`.
5. [RFC 5869 — HMAC-based Extract-and-Expand Key Derivation Function](https://www.rfc-editor.org/rfc/rfc5869): ngữ nghĩa Extract/Expand, giới hạn `255 × HashLen`, salt/info và các test vectors Appendix A.
6. [OpenJDK — JEP 510: Key Derivation Function API](https://openjdk.org/jeps/510) và [Inside Java — JDK 25 Security Enhancements](https://inside.java/2025/09/24/jdk25-security-enhancements/): **mốc API chính thức Java 25, giữ nguyên API preview Java 24**.
7. [Oracle JDK 25 — Javadoc `KDF`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/KDF.html), [Oracle JDK 27 — Javadoc `HKDFParameterSpec`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/javax/crypto/spec/HKDFParameterSpec.html): xác minh API và giới hạn vẫn áp dụng hiện nay.
8. [Oracle Java Security Standard Algorithm Names](https://docs.oracle.com/en/java/javase/27/docs/specs/security/standard-names.html): tên `HKDF-SHA256`/`HKDF-SHA384`/`HKDF-SHA512`, `AES`, `HmacSHA256` và các thuật toán JCA khác.
9. [Oracle Java Security Developer's Guide — SunJCE Provider](https://docs.oracle.com/en/java/javase/26/security/security-developer-guide.html): thuật toán HKDF mà SunJCE cung cấp; xác nhận provider hỗ trợ theo release.
