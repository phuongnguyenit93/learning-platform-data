# Vai trò KDF trong dẫn xuất khóa và phân biệt với mã hóa hoặc băm mật khẩu

## 1. Đặt vấn đề: có bí mật đầu vào không đồng nghĩa đã có khóa cho mọi mục đích

Một ứng dụng bảo mật thường nắm **vật liệu khóa ban đầu** (*input keying material, IKM*): khóa chia sẻ sau một cuộc trao đổi khóa, bí mật có entropy cao do `SecureRandom` sinh, hoặc shared secret từ cơ chế KEM. Ứng dụng lại cần **nhiều khóa riêng**: khóa AES cho dữ liệu, khóa HMAC cho thông điệp, khóa riêng cho chiều gửi/nhận, phiên giao tiếp và các mục đích khác.

Không nên dùng nguyên một chuỗi byte bí mật cho tất cả mục đích. Một **Key Derivation Function (KDF)** biến vật liệu khóa đầu vào cùng các tham số ngữ cảnh thành **vật liệu khóa đầu ra** (*output keying material, OKM*) có kích thước và phạm vi sử dụng phù hợp.

Trong module `JAVA_VERSION_JAVA24`, đây là chủ đề thuộc chương **Key Derivation Function API**. **JEP 478 — Key Derivation Function API (Preview)** đưa `javax.crypto.KDF` vào Java 24. Từ **Java 25 LTS, JEP 510 đã chuẩn hóa API này**, giữ cách dùng HKDF. API tiếp tục có trong **JDK 26 và JDK 27** (đối chiếu ngày **29/11/2026**).

Bài trả lời ba câu hỏi quan trọng:

1. **KDF làm gì?** Dẫn xuất một hoặc nhiều khóa từ bí mật đầu vào với tham số mật mã phù hợp.
2. **KDF không làm gì?** Nó **không tự mã hóa/giải mã dữ liệu**, không tự xác thực dữ liệu và **không tự tăng entropy** của mật khẩu yếu.
3. **Khi nào dùng loại KDF nào?** **HKDF** phù hợp với IKM đã có entropy mật mã; **Argon2id/scrypt/PBKDF2** là những lựa chọn dành cho mật khẩu cần chống đoán offline.

Điểm trọng tâm về an toàn: cùng mang tên “key derivation”, **HKDF và một password KDF không giải quyết cùng một mô hình đe dọa**.

### Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt `KDF`, `Cipher`, `MessageDigest`, `Mac`, `KeyGenerator`, `SecretKeyFactory`.
- Giải thích HKDF **Extract → Expand**, vai trò của **IKM, salt, PRK, info, length**.
- Sử dụng `KDF.getInstance("HKDF-SHA256")` và `HKDFParameterSpec` để dẫn xuất khóa AES trên JDK 25+; biết cờ preview cần cho JDK 24.
- Lựa chọn thuật toán thích hợp cho **key schedule/crypto protocol** so với **password storage** và **password-based encryption**.
- Kiểm thử domain separation, provider, chiều dài khóa, sự tái lập kết quả và các trường hợp lỗi.
- Bảo vệ khóa dẫn xuất khỏi log, lộ trong heap, tái sử dụng sai mục đích hoặc dùng nhầm với nonce.

## 2. Trạng thái API Java theo phiên bản: preview khác final

| Phiên bản | JEP / trạng thái | Hướng dẫn thực tế |
| --- | --- | --- |
| **JDK 24** | [JEP 478](https://openjdk.org/jeps/478), **Preview** | `javax.crypto.KDF`, `javax.crypto.KDFParameters`, `javax.crypto.KDFSpi` và `HKDFParameterSpec` cần `--enable-preview` khi biên dịch/chạy. |
| **JDK 25 LTS** | [JEP 510](https://openjdk.org/jeps/510), **Final** | API KDF thành Java SE chính thức; **không cần `--enable-preview`**. |
| **JDK 26** | API chuẩn tiếp tục được hỗ trợ | Giữ cách dùng `KDF`/`HKDFParameterSpec` và kiểm tra provider theo môi trường. |
| **JDK 27** | API chuẩn và implementation HKDF vẫn hiện hành | Có thể dùng `HKDF-SHA256`, `HKDF-SHA384`, `HKDF-SHA512` ở provider JDK phù hợp; không dùng hướng dẫn preview JDK 24 để triển khai mới. |

**KDF API chuẩn từ JDK 25** là một thay đổi quan trọng so với JDK 24. Đừng ghi “KDF hiện vẫn preview” trên JDK 27 và cũng đừng nhầm KDF với **Key Encapsulation Mechanism API** (`javax.crypto.KEM`): KEM thiết lập/chuyển giao shared secret, còn KDF dẫn xuất các khóa sử dụng tiếp theo từ shared secret đó.

JDK 24 triển khai thử nghiệm **HKDF theo RFC 5869**. JDK 25 final **không thay đổi thiết kế API** so với preview trước đó. Tuy nhiên, một ứng dụng biên dịch bằng JDK 24 kèm preview không nên được coi là binary hỗ trợ mọi JDK tiếp theo; hãy **biên dịch lại bằng JDK 25+** nếu muốn phụ thuộc API chuẩn.

### 2.1. Các lệnh cần phân biệt

Trên **JDK 24**, với file ví dụ ở mục 6:

```bash
javac --enable-preview --release 24 HkdfDerivationDemo.java
java --enable-preview HkdfDerivationDemo
```

Trên **JDK 25, 26 hoặc 27**:

```bash
javac --release 25 HkdfDerivationDemo.java
java HkdfDerivationDemo
```

`--release 25` yêu cầu compiler JDK 25 trở lên và kiểm soát API/bytecode cho baseline Java 25. Không thể dùng `javac --release 24` mà không bật preview để truy cập một API chỉ là preview trong Java 24. Nếu mục tiêu sản phẩm bắt buộc JDK 21, **`javax.crypto.KDF` chưa tồn tại**: cần thư viện HKDF có đánh giá bảo mật phù hợp hoặc đổi minimum runtime; không thể chỉ copy một class vào `javax.crypto` rồi coi là API chuẩn.

## 3. Bảng phân biệt KDF, mã hóa, hash, MAC và password hashing

Các thuật ngữ rất dễ bị gọi chung là “mã hóa”, nhưng kết quả và mục đích bảo mật khác nhau.

| Cơ chế | Đầu vào | Kết quả | Chức năng chính |
| --- | --- | --- | --- |
| **KDF (ví dụ HKDF)** | IKM bí mật + salt/context/length | Khóa hoặc byte keying material | **Dẫn xuất** khóa cho mục đích mới. |
| **Mã hóa đối xứng (AES-GCM)** | Plaintext + khóa AES + nonce/IV | Ciphertext + authentication tag | Bảo vệ **bí mật** và **tính toàn vẹn** dữ liệu khi dùng AEAD đúng cách. |
| **Băm thông thường (SHA-256)** | Bytes bất kỳ | Digest có kích thước cố định | Fingerprint/kiểm tra tính toàn vẹn **không có khóa**; không tạo bí mật từ dữ liệu công khai. |
| **MAC/HMAC** | Thông điệp + khóa bí mật | Authentication tag | Chứng thực thông điệp **giữa các bên biết cùng khóa**. |
| **Password hashing / password KDF** | Mật khẩu entropy thấp + salt + chi phí tính toán | Password verifier/derived bytes | Làm **chậm và tốn chi phí** các cuộc thử đoán mật khẩu offline. |
| **KEM / key agreement** | Key pair, encapsulation hoặc các tham số trao đổi khóa | Shared secret | Hai bên thiết lập hoặc trao đổi vật liệu bí mật ban đầu; thường **chưa phải key cuối của AES**. |

**Ví dụ luồng triển khai đúng:**

```mermaid
flowchart LR
    A["Key agreement / KEM / bí mật ngẫu nhiên"] --> B["IKM có đủ entropy"]
    B --> C["HKDF Extract + Expand<br/>salt + info"]
    C --> D["Khóa AES riêng"]
    C --> E["Khóa HMAC riêng"]
    D --> F["Cipher AES-GCM<br/>plaintext + nonce"]
    F --> G["Ciphertext + tag"]
    E --> H["Mac HMAC<br/>message + key"]
    H --> I["Authentication tag"]
```

Các bước có thể kết hợp theo một **giao thức mật mã đã được phân tích**, không phải tự lắp ghép tùy ý. Ví dụ AES-GCM đã là **authenticated encryption** (vừa mã hóa vừa kiểm tra tag) nên không tự động cần thêm HMAC cho cùng ciphertext; nếu giao thức quy định cả hai, phải dùng **khóa tách biệt và thứ tự xử lý xác định**.

### 3.1. Vì sao `MessageDigest.getInstance("SHA-256")` không thay thế KDF?

`SHA-256` là hash **công khai, không có secret key**. `SHA-256(secret)` có thể tạo digest, nhưng không tự mang tất cả thuộc tính của **HKDF Extract/Expand**: kiểm soát nguồn entropy, salt, domain separation, nhiều khóa đầu ra độc lập và phân tích bảo mật theo RFC 5869.

Không tự đặt công thức:

```java
// KHÔNG KHUYẾN NGHỊ thiết kế giao thức như sau:
byte[] key = java.security.MessageDigest.getInstance("SHA-256")
        .digest("user-password".getBytes(java.nio.charset.StandardCharsets.UTF_8));
```

Vì `"user-password"` là mật khẩu dễ đoán, một attacker có hash/verifier hoặc ciphertext có thể thử vô số password candidate rất nhanh. Với password storage, cả cách `SHA-256(password)` lẫn `SHA-256(salt || password)` đều không thay thế một **password hashing function có work factor**.

## 4. HKDF theo RFC 5869: Extract rồi Expand

**HKDF — HMAC-based Extract-and-Expand Key Derivation Function** dùng HMAC để biến IKM thành vật liệu khóa phù hợp cho các mục đích tiếp theo. Nó thường được dùng khi có một shared secret từ Diffie-Hellman, KEM hoặc keying material đủ mạnh.

Hai bước:

```text
                   IKM (bí mật đầu vào đủ entropy)
                              |
                              v
     salt (không cần giữ kín) + HKDF-Extract
                              |
                              v
                 PRK (pseudorandom key)
                              |
                       info + length
                              |
                              v
                        HKDF-Expand
                              |
                              v
                  OKM (output keying material)
                              |
                     SecretKey AES / HMAC / ...
```

### 4.1. Vai trò từng tham số

| Tham số | Ý nghĩa và thực hành |
| --- | --- |
| **IKM** | Vật liệu bí mật đầu vào, ví dụ 32 byte từ `SecureRandom` hoặc shared secret KEM. **Entropy đầu vào phải đủ mạnh** theo protocol; KDF không tự sinh entropy thiếu. |
| **salt** | Dữ liệu hỗ trợ **Extract**, thường là bytes ngẫu nhiên/giá trị do protocol quy định, không nhất thiết bí mật. RFC 5869 khuyến nghị dùng salt khi có thể. |
| **PRK** | Pseudorandom key đầu ra của Extract, có độ dài bằng độ dài digest HMAC; đối với HKDF-SHA256 là **32 byte**. |
| **info** | Context/domain-separation bytes cho Expand: tên protocol, version, key role, chiều gửi/nhận, tenant/session ID đã mã hóa rõ ràng, v.v. **Không nên dùng cùng info cho các vai trò cần khóa khác nhau**. |
| **length** | **Số byte** đầu ra yêu cầu; `32` nghĩa là khóa AES-256 32 byte = 256 bit, không phải 32 bit. |
| **OKM** | Khóa/bytes cuối cùng để cấp cho một thuật toán mật mã khác; phải bảo mật như secret. |

Công thức mức khái niệm:

```text
PRK = HMAC-Hash(key = salt, message = IKM)

OKM = HKDF-Expand(PRK, info, L)
L <= 255 * HashLen   // ràng buộc RFC 5869
```

Với **HKDF-SHA256**, `HashLen = 32 byte`, nên một lần Expand có độ dài tối đa **8160 byte**; khóa AES-256 sử dụng `L = 32`. Chỉ yêu cầu đúng độ dài mà thuật toán đích chấp nhận, không tăng độ dài vô ích rồi coi rằng độ mạnh khóa tự tăng vô hạn.

### 4.2. Salt HKDF khác salt băm mật khẩu

- Với **HKDF**, salt được dùng trong Extract để cải thiện tính độc lập/độ vững của quá trình dẫn xuất; salt **có thể được tái sử dụng trong một số protocol** khi được thiết kế đúng, không bắt buộc có tính duy nhất theo từng người dùng như password storage.
- Với **password hashing**, salt phải **riêng cho mỗi password verifier**, nhằm ngăn việc dùng bảng tính sẵn và tránh các mật khẩu giống nhau sinh cùng verifier.
- Cả hai loại salt thường **không cần giữ bí mật**. Nhưng secret nằm ở **IKM** hoặc **password**, và không được suy rằng salt có thể cứu input entropy thấp.
- `info` không phải một biến thể của `salt`: salt điều khiển **Extract**, còn info định danh **mục đích của Expand**. Không trộn hai vai trò để tiết kiệm tham số.

Theo [RFC 5869](https://www.rfc-editor.org/rfc/rfc5869), HKDF không có cơ chế cố ý làm chậm các thử đoán; do đó **không được dùng HKDF như thuật toán lưu/verifier mật khẩu**.

### 4.3. Domain separation: cùng secret nhưng khóa khác vai trò

Nếu cùng IKM và salt:

```text
info = "example:v1:aes-gcm:sender"    -> AES key A
info = "example:v1:aes-gcm:receiver"  -> AES key B
info = "example:v1:hmac:metadata"     -> HMAC key C
```

Các chuỗi ở đây chỉ là **nhãn minh họa**; giao thức thật phải thống nhất một cách mã hóa **không mơ hồ, bao gồm length/version** và có khả năng chống collision ngữ nghĩa khi ghép nhiều trường.

**HKDF là deterministic** với cùng thuật toán, IKM, salt, info và length: hai lần gọi với cùng input cho cùng output. Thay `info` hoặc `salt` đúng cách sẽ thay output, nhưng output khác nhau **không tự đồng nghĩa chứng minh độc lập mật mã tuyệt đối** nếu đầu vào/protocol bị thiết kế sai.

## 5. API `javax.crypto.KDF`: những loại và phương thức chính

Từ **JDK 25+**, package `javax.crypto` có engine `KDF` giống triết lý Java Cryptography Architecture (JCA): ứng dụng chọn **tên thuật toán**, JVM chọn implementation từ các **security provider** tương ứng.

| Kiểu/phương thức | Chức năng |
| --- | --- |
| `KDF.getInstance("HKDF-SHA256")` | Lấy engine KDF sử dụng HMAC-SHA-256; Java 25+ không cần preview. |
| `KDF.getInstance(..., provider)` | Chỉ định provider khi cần tuân thủ crypto module/hardware policy cụ thể. |
| `KDFParameters` | Tham số cấu hình **engine khi khởi tạo** (tùy thuật toán); không nhầm với tham số của **lần dẫn xuất**. |
| `HKDFParameterSpec.ofExtract()` | Bắt đầu builder cho HKDF Extract hoặc ExtractThenExpand. |
| `addIKM(byte[]/SecretKey)` | Thêm một hoặc nhiều thành phần IKM, gồm key trên thiết bị mật mã không cho export bytes. |
| `addSalt(byte[]/SecretKey)` | Thêm salt dùng trong Extract. |
| `thenExpand(info, length)` | Tạo `HKDFParameterSpec.ExtractThenExpand` để dẫn xuất OKM hoàn chỉnh. |
| `extractOnly()` | Chỉ thực hiện Extract, phù hợp khi protocol quản lý PRK tách biệt. |
| `HKDFParameterSpec.expandOnly(prk, info, length)` | Chỉ Expand từ PRK đã có **đúng chất lượng/độ dài**. |
| `kdf.deriveKey("AES", derivationSpec)` | Trả **`SecretKey`** được gắn tên thuật toán `AES`. |
| `kdf.deriveData(derivationSpec)` | Trả **`byte[]`** raw keying material; cẩn trọng tránh xuất bytes ra log/heap không cần thiết. |

**Phân biệt `"HKDF-SHA256"` và `"AES"`:** `"HKDF-SHA256"` chỉ thuật toán **dẫn xuất**; `"AES"` là tên **thuật toán của khóa đầu ra**. Gọi `deriveKey("AES", ...)` **không hề mã hóa dữ liệu**. Muốn mã hóa, phải dùng `Cipher` trong một bước riêng và thiết kế nonce, authentication tag, AAD theo protocol.

### 5.1. Danh sách thuật toán có sẵn không vô hạn

Trong Oracle/OpenJDK 27, **SunJCE** cung cấp các tên KDF như **`HKDF-SHA256`, `HKDF-SHA384`, `HKDF-SHA512`**. Không giả định `KDF.getInstance("Argon2id")` hoặc `KDF.getInstance("PBKDF2")` luôn có provider mặc định.

`javax.crypto.KDF` là **khung mở rộng cho các KDF**; phiên bản API tồn tại không bảo đảm mọi thuật toán password hashing đều được bundled. Khi ứng dụng yêu cầu Argon2id, hãy sử dụng implementation/library đã được kiểm định và kiểm tra hỗ trợ runtime cụ thể.

### 5.2. Lựa chọn provider và thread safety

Theo Javadoc:

- Nếu không chỉ định provider, `KDF` có thể **chọn provider muộn**, tới khi `deriveKey` hoặc `deriveData` biết vật liệu khóa thực tế. Điều này hữu ích với `SecretKey` lưu trên thiết bị phần cứng/HSM.
- Gọi `getProviderName()` hoặc `getParameters()` **trước lần derive** có thể khiến provider bị chốt sớm và không chấp nhận key material sẽ dùng sau đó.
- **`KDF` không mặc nhiên thread-safe**. Nếu nhiều request chạy đồng thời, mỗi request tạo `KDF` riêng, hoặc đồng bộ theo hướng dẫn implementation, thay vì để singleton mutable chia sẻ không kiểm soát.
- Khi input/output có dạng `SecretKey` không export được, `getEncoded()` có thể trả `null`. `deriveData` cũng có thể không được hỗ trợ nếu chính sách không cho trích xuất material. Đừng thiết kế mọi luồng crypto bắt buộc lấy raw key bytes ra heap.

## 6. Ví dụ độc lập: dẫn xuất khóa AES-256 bằng HKDF-SHA256

Bài thực hành sử dụng **IKM ngẫu nhiên 32 byte** do `SecureRandom` tạo, **salt ngẫu nhiên 32 byte**, và `info` nêu rõ mục đích. Code tạo **`SecretKey`**, kiểm tra kích thước yêu cầu và mô tả sự tái lập kết quả **mà không in khóa bí mật**.

Tạo file **`HkdfDerivationDemo.java`**:

```java
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.security.spec.AlgorithmParameterSpec;
import java.util.Arrays;
import javax.crypto.KDF;
import javax.crypto.SecretKey;
import javax.crypto.spec.HKDFParameterSpec;

public final class HkdfDerivationDemo {
    private static final SecureRandom RANDOM = new SecureRandom();

    private static AlgorithmParameterSpec spec(
            byte[] ikm, byte[] salt, String purpose, int sizeBytes) {
        byte[] info = purpose.getBytes(StandardCharsets.UTF_8);
        return HKDFParameterSpec.ofExtract()
                .addIKM(ikm)
                .addSalt(salt)
                .thenExpand(info, sizeBytes);
    }

    public static void main(String[] args) throws Exception {
        // IKM có entropy cao; không thay bằng password người dùng.
        byte[] ikm = new byte[32];
        byte[] salt = new byte[32];
        RANDOM.nextBytes(ikm);
        RANDOM.nextBytes(salt);

        try {
            KDF hkdf = KDF.getInstance("HKDF-SHA256");

            // Derive 32 bytes, tạo key dùng cho AES-256.
            SecretKey aesKey = hkdf.deriveKey(
                    "AES", spec(ikm, salt, "sample:v1:aes-gcm:data", 32));

            System.out.println("Derived algorithm: "
                    + aesKey.getAlgorithm());
            System.out.println("Configured AES bits: 256");

            // Chỉ để test HKDF deterministic và context separation.
            // Không log/hiển thị byte[] này trong ứng dụng thật.
            byte[] first = hkdf.deriveData(
                    spec(ikm, salt, "sample:v1:check", 32));
            byte[] same = hkdf.deriveData(
                    spec(ikm, salt, "sample:v1:check", 32));
            byte[] other = hkdf.deriveData(
                    spec(ikm, salt, "sample:v1:another-check", 32));

            try {
                System.out.println("Same parameters => same output: "
                        + Arrays.equals(first, same));
                System.out.println("Different info => different output: "
                        + !Arrays.equals(first, other));
                System.out.println("HKDF output bytes: " + first.length);
            } finally {
                Arrays.fill(first, (byte) 0);
                Arrays.fill(same, (byte) 0);
                Arrays.fill(other, (byte) 0);
            }
        } finally {
            // Best effort: xóa bản raw input còn do chính app nắm giữ.
            // SecretKey/HKDFParameterSpec/JVM có thể tạo internal copies.
            Arrays.fill(ikm, (byte) 0);
            Arrays.fill(salt, (byte) 0);
        }
    }
}
```

Trên **JDK 25+**, chạy:

```bash
javac --release 25 HkdfDerivationDemo.java
java HkdfDerivationDemo
```

Trên **đúng JDK 24**, API này vẫn preview:

```bash
javac --enable-preview --release 24 HkdfDerivationDemo.java
java --enable-preview HkdfDerivationDemo
```

Đầu ra kỳ vọng:

```text
Derived algorithm: AES
Configured AES bits: 256
Same parameters => same output: true
Different info => different output: true
HKDF output bytes: 32
```

Một output khác cho `info` khác là kết quả xác suất gần như chắc chắn với hàm mật mã và đầu vào ngẫu nhiên; về mặt toán học vẫn có khả năng trùng output cực nhỏ, nên test không thể được xem là **chứng minh hình thức không collision**. Các phép thử chính cần đối chiếu **test vectors** theo RFC 5869, không chỉ so sánh vài boolean.

**Lưu ý an toàn và tính đúng:**

- `aesKey` là một **SecretKey**. Không in `aesKey.getEncoded()`, không đưa vào JSON/log; `getAlgorithm()` không phải dữ liệu bí mật.
- `Configured AES bits: 256` là thông tin cấu hình dựa trên `thenExpand(..., 32)`, không phải kết quả kiểm tra độ mạnh entropy của input.
- `salt` thường được giữ lại/trao đổi theo protocol nếu cả hai bên cần tái tạo cùng key; nhưng **IKM, PRK, OKM phải bí mật**.
- Việc zeroize `byte[]` là **best effort**, không xóa các bản sao có thể tồn tại trong `SecretKeySpec`, engine/provider, JIT hoặc snapshot bộ nhớ.
- Nếu ứng dụng có thể dùng HSM/non-extractable key, ưu tiên API truyền `SecretKey` và kết quả `SecretKey` thay vì liên tục chuyển sang byte arrays.

## 7. Tại sao HKDF không phải hàm mã hóa?

**Mã hóa** biến plaintext thành ciphertext sử dụng khóa và các tham số khác, với khả năng giải mã được bằng khóa phù hợp. **KDF** chỉ tạo ra khóa, **không có plaintext/ciphertext trong hợp đồng derive**.

Dẫn xuất khóa rồi mã hóa là **hai bước độc lập**:

```java
// Cách sử dụng sau khi đã có SecretKey aesKey từ KDF:
import javax.crypto.Cipher;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;
import java.security.SecureRandom;

// Trong một method:
byte[] iv = new byte[12];              // GCM thường dùng nonce 96 bit
new SecureRandom().nextBytes(iv);       // Tạo nonce mới cho MỖI lần encrypt
Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
cipher.init(Cipher.ENCRYPT_MODE, aesKey, new GCMParameterSpec(128, iv));
byte[] ciphertextAndTag = cipher.doFinal(plaintext);
```

Đây là **đoạn tích hợp**, không phải một file Java tự chứa: `aesKey` và `plaintext` phải được cung cấp bởi ứng dụng. `Cipher.doFinal` thực hiện mã hóa, còn `KDF.deriveKey` trước đó chỉ tạo secret key.

Các nguyên tắc không được bỏ qua:

1. **Không tái sử dụng nonce/IV với cùng khóa AES-GCM.** Việc tái sử dụng có thể phá vỡ tính bảo mật và xác thực nghiêm trọng. Nonce thường phải có tính duy nhất theo khóa, không chỉ “trông có vẻ ngẫu nhiên”.
2. Chọn **AEAD** như `AES/GCM/NoPadding`, không dùng `AES/ECB/PKCS5Padding` cho dữ liệu cần bảo mật.
3. Phải lưu/truyền nonce cùng ciphertext theo protocol; nonce **không phải khóa** và thường không cần giữ kín.
4. Thực hiện verify **authentication tag** khi giải mã; thông báo hỏng tag phải xử lý như lỗi xác thực, không trả dữ liệu chưa kiểm chứng.
5. Nếu dùng **AAD**, phải cung cấp cùng AAD ở hai đầu và đưa vào giao thức một cách rõ ràng.
6. Rotation/version của khóa, nonce policy và quản lý KMS/HSM là phần của **quản trị khóa**, không được KDF giải quyết tự động.

### 7.1. Vì sao `deriveKey("AES", spec)` chưa “mã hóa bằng AES”?

`deriveKey` trả một đối tượng chứa/tham chiếu tới secret key với tên thuật toán `AES`. Nó không biết thông điệp sẽ mã hóa, không chọn mode/IV, không sinh ciphertext, không đưa ra authentication tag. **Key derivation ≠ encryption** dù cả hai có chữ “crypto”.

## 8. Vì sao HKDF không dùng để lưu/kiểm tra mật khẩu?

Mật khẩu do con người đặt có **entropy thấp**, dễ xuất hiện trong dictionary hoặc dự đoán theo hành vi. Ví dụ attacker có một bản sao cơ sở dữ liệu lưu verifier; họ có thể thử hàng triệu/một lượng lớn mật khẩu offline nếu verifier được tính quá nhanh.

**HKDF được thiết kế để xử lý IKM bí mật đã có đủ entropy**, không có tham số làm chậm bằng hàng trăm nghìn vòng hoặc tốn bộ nhớ cỡ hàng chục MiB. Theo RFC 5869, HKDF có thể **tập trung entropy sẵn có** nhưng **không tạo ra entropy từ mật khẩu yếu**.

Các công thức sai:

```text
LƯU MẬT KHẨU — SAI:
    passwordHash = SHA-256(password)
    passwordHash = SHA-256(salt || password)
    passwordHash = HKDF-SHA256(password, salt, info)
    passwordHash = Base64(password)
    passwordHash = AES_encrypt(password, hardcodedKey)
```

- **SHA-256** thường quá nhanh cho password verifier; salt thêm vào nhưng không làm phép đoán đắt đáng kể.
- **HKDF-SHA256** cũng tính nhanh, không có bộ nhớ/iteration cost để chống đoán offline.
- **Base64** chỉ mã hóa biểu diễn, không phải thuật toán bảo mật.
- **Mã hóa có thể đảo ngược** không phải giải pháp lưu verifier password thông thường; nếu mất khóa giải mã, plaintext passwords lộ ra.
- **Mật khẩu có salt ngẫu nhiên nhưng quá trình xử lý vẫn rất nhanh** vẫn dễ bị tấn công đoán offline bằng GPU.

### 8.1. Chọn thuật toán cho password storage hiện nay

Theo [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html), lựa chọn hiện đại:

| Thuật toán | Khi phù hợp | Ý nghĩa tham số |
| --- | --- | --- |
| **Argon2id** | **Ưu tiên** cho hệ thống lưu mật khẩu mới khi có implementation được duy trì/kiểm định. | Memory cost, iterations, parallelism; chống brute-force nhờ chi phí thời gian và bộ nhớ. |
| **scrypt** | Phương án memory-hard khi không có Argon2id phù hợp. | `N`, `r`, `p` quyết định thời gian/bộ nhớ. |
| **PBKDF2-HMAC-SHA256** | Khi cần dùng API chuẩn JDK hoặc đáp ứng yêu cầu tuân thủ cụ thể như FIPS, chọn work factor phù hợp. | Iterations + salt riêng + số bit đầu ra. |
| **bcrypt** | Chủ yếu khi duy trì hệ thống đang có hoặc theo ràng buộc tương thích. | Work factor và giới hạn độ dài input; không mặc định là lựa chọn tốt nhất cho hệ thống mới. |
| **HKDF / SHA-256 trực tiếp** | **Không** dùng như password verifier. | Không có work/memory-hardening phù hợp với mật khẩu entropy thấp. |

Tại thời điểm đối chiếu, OWASP nêu một cấu hình tối thiểu tham khảo cho **Argon2id: 19 MiB, 2 iterations, parallelism 1**, và với **PBKDF2-HMAC-SHA256: ít nhất 600.000 iterations** khi có yêu cầu FIPS hoặc dùng PBKDF2. Những giá trị này **không phải bất biến vĩnh viễn**: cần cập nhật khuyến nghị, benchmark độ trễ xác thực trên hạ tầng thực tế, kiểm tra nguy cơ denial-of-service và chính sách tuân thủ.

Với hệ thống mới, **không chọn PBKDF2 chỉ vì Java có `javax.crypto.KDF`**. PBKDF2 truyền thống trên JDK được truy cập qua **`SecretKeyFactory.getInstance("PBKDF2WithHmacSHA256")`**, còn HKDF qua `KDF.getInstance("HKDF-SHA256")`; hai API cung cấp các primitive cho **hai bài toán khác nhau**.

## 9. Ví dụ độc lập: password verifier bằng PBKDF2 trên JDK ổn định

Đoạn sau minh họa **cách kiểm tra mật khẩu**, không dẫn xuất khóa phiên từ shared secret. Đầu vào là `char[]` người dùng cung cấp, salt riêng, iteration count được lưu cùng verifier, và phép so sánh constant-time cho các hash đầu ra có cùng chiều dài.

Tạo file **`PasswordVerifierDemo.java`** (chạy **JDK 21+**, không dùng API preview):

```java
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.SecretKeyFactory;
import javax.crypto.spec.PBEKeySpec;

public final class PasswordVerifierDemo {
    private static final int ITERATIONS = 600_000;
    private static final int BITS = 256;
    private static final SecureRandom RANDOM = new SecureRandom();

    static byte[] deriveVerifier(
            char[] password, byte[] salt, int iterations) throws Exception {
        PBEKeySpec spec = new PBEKeySpec(password, salt, iterations, BITS);
        try {
            return SecretKeyFactory
                    .getInstance("PBKDF2WithHmacSHA256")
                    .generateSecret(spec)
                    .getEncoded();
        } finally {
            spec.clearPassword();
        }
    }

    public static void main(String[] args) throws Exception {
        // DEMO. Trong ứng dụng thật lấy char[] từ input an toàn.
        char[] password = new char[] {'e','x','a','m','p','l','e','!'};
        byte[] salt = new byte[16];
        RANDOM.nextBytes(salt);

        byte[] storedVerifier = null;
        byte[] candidateVerifier = null;
        try {
            storedVerifier = deriveVerifier(password, salt, ITERATIONS);

            // Khi đăng nhập, lấy salt + iterations + verifier
            // đã lưu, dẫn xuất lại từ mật khẩu được nhập.
            candidateVerifier = deriveVerifier(password, salt, ITERATIONS);

            boolean matches = MessageDigest.isEqual(
                    storedVerifier, candidateVerifier);
            System.out.println("Password matches: " + matches);
        } finally {
            Arrays.fill(password, '\0');
            if (storedVerifier != null) {
                Arrays.fill(storedVerifier, (byte) 0);
            }
            if (candidateVerifier != null) {
                Arrays.fill(candidateVerifier, (byte) 0);
            }
        }
    }
}
```

Biên dịch và chạy:

```bash
javac --release 21 PasswordVerifierDemo.java
java PasswordVerifierDemo
```

Kết quả kỳ vọng:

```text
Password matches: true
```

**Trong thực tế, không xóa `storedVerifier` khỏi DB:** code xóa `byte[]` trong RAM khi kết thúc demo để giảm lưu vết. Một bản ghi password verifier cần lưu **algorithm ID, version, cost parameters, salt riêng và verifier bytes**, không lưu plaintext. Khi người dùng đăng nhập, ứng dụng dẫn xuất từ password nhập vào cùng thông số đã lưu rồi so sánh theo cách hạn chế timing leak.

**Chú ý an toàn thực tế:**

- `MessageDigest.isEqual` là primitive so sánh bytes phù hợp; vẫn cần kiểm soát timing của **toàn workflow** (user-not-found, thông báo lỗi, rate limit), tránh user enumeration.
- Một password như `example!` **không an toàn**, chỉ dùng làm input demo; triển khai cần chính sách mật khẩu hiện đại/MFA/phòng brute force.
- Không sử dụng giá trị salt toàn cục cho mọi user; tạo salt mới bằng CSPRNG **cho mỗi verifier**, lưu salt cùng verifier.
- Giới hạn concurrent password-hashing jobs, kích thước input và tài nguyên để chống denial-of-service; Argon2id có memory cost nên càng cần capacity planning.
- Hỗ trợ **rehash khi đăng nhập thành công** nếu cost/algorithm cũ không đáp ứng chuẩn hiện tại. Không thể lấy lại mật khẩu từ verifier để “mã hóa lại”.
- `char[]` chỉ giúp app có thể xóa vùng password input do mình nắm giữ; không chứng minh mọi bản sao trong framework/JVM đã biến mất.

### 9.1. Password-based encryption (PBE) là bài toán thứ ba

Một người có thể dùng password để **dẫn xuất khóa AES bảo vệ file**. Khi đó cần:

1. Password KDF có **salt riêng và work/memory cost đủ mạnh** (Argon2id/scrypt/PBKDF2 phù hợp môi trường).
2. Dùng derived key cho **mã hóa xác thực** như AES-GCM với nonce đúng.
3. Lưu salt, tham số KDF, nonce, version và ciphertext/tag theo định dạng mở rộng được.
4. Hiểu rằng **mật khẩu yếu vẫn cho phép tấn công đoán offline**, dù dùng password KDF mạnh; nên khuyến khích passphrase đủ mạnh.

PBE khác password storage: PBE tạo **khóa có thể giải mã dữ liệu**, còn password verifier giúp kiểm tra người dùng mà **không cần khôi phục mật khẩu**. Không được dùng HKDF trực tiếp trên password rồi cho rằng “vì có AES-GCM nên không thể thử đoán password”.

## 10. KDF và mật mã hậu lượng tử: vị trí trong key exchange

JDK 24 còn đưa các thuật toán hậu lượng tử như **ML-KEM (JEP 496)**, **ML-DSA (JEP 497)** vào provider JDK. Trong một giao thức, KEM giúp hai bên hình thành shared secret, sau đó **HKDF** dẫn xuất khóa phiên từ shared secret và context.

```mermaid
flowchart TD
    A["ML-KEM / key agreement khác"] --> B["Shared secret (IKM)"]
    B --> C["HKDF Extract + Expand"]
    D["Salt + transcript/context + key roles"] --> C
    C --> E["Traffic AES/AEAD keys"]
    C --> F["Other protocol keys"]
    E --> G["Cipher và authenticated channel"]
```

**Phân biệt rõ:**

- **KEM/key agreement** giải quyết việc tạo/trao đổi bí mật giữa hai bên; **KDF không giải quyết authentication của bên kia**.
- **HKDF không tự là thuật toán hậu lượng tử**. Mức an toàn trước đối thủ lượng tử của toàn giao thức phụ thuộc primitive, kích thước khóa, protocol và cách kết hợp input.
- **ML-DSA** là digital signature, không phải hàm dẫn xuất khóa.
- Trong các chuẩn như TLS 1.3/HPKE, key schedule, labels, transcript hashes và thông số derive phải theo **protocol specification**, không chỉ đặt `info = "my-app"` rồi xem là tương đương một key schedule tiêu chuẩn.
- **Không tùy tiện concatenate các shared secret cổ điển và hậu lượng tử** mà không theo một hybrid key exchange construction đã được thiết kế và phân tích.

Ứng dụng nên dùng **TLS library hoặc KEM/HPKE implementation được hỗ trợ**, thay vì tự phát minh giao thức phân phối khóa. API `KDF` hữu ích vì tạo một giao diện JCA chung cho những bước dẫn xuất được tiêu chuẩn hóa trong các giao thức này.

## 11. Quản lý khóa dẫn xuất: rotation, nonce và giới hạn hiển thị dữ liệu

### 11.1. Domain separation không thay cho rotation

Một bí mật gốc có thể sinh các khóa chức năng khác nhau, nhưng nếu **IKM bị lộ**, một attacker có thể dẫn xuất lại những khóa có thể suy ra từ nó và các tham số công khai. Cần đặt **lifetime/rotation** cho IKM, quản lý version trong `info`, phân phối salt/context đúng cách và hủy khóa cũ khi hết thời hạn.

| Thành phần | Thường cần giữ bí mật? | Cách quản lý |
| --- | --- | --- |
| **Password plaintext** | **Có** | Không lưu; chỉ dùng tạm trong memory khi xác thực, kiểm soát logging. |
| **Shared secret / IKM** | **Có** | KMS/HSM/secret store, ít quyền truy cập, rotation, audit. |
| **PRK / OKM / `SecretKey`** | **Có** | Tránh serialize, log, heap dump và raw export trừ khi cần. |
| **HKDF salt** | Thường **không** | Phải khớp khi hai bên cần dẫn xuất cùng key; lưu/trao đổi theo protocol. |
| **HKDF info** | Thường **không** | Phiên bản/nhãn/role rõ ràng, không mơ hồ, không chứa secret không cần thiết. |
| **AES-GCM nonce** | **Không** | Không tái sử dụng với cùng key; lưu cùng ciphertext, chọn policy đảm bảo tính duy nhất. |
| **Password salt + verifier** | Salt không bí mật; verifier **nhạy cảm** | Lưu có phân quyền, theo dõi truy cập, không xem verifier là plaintext. |
| **Password hash parameters** | Không | Lưu algorithm, work factor, version để verify và rehash đúng. |

### 11.2. Không dùng lại một derived key cho nhiều mục đích

Một lỗi thiết kế phổ biến:

```text
KDF(secret, salt, info="shared") -> k

AES key = k
HMAC key = k    // tránh tái sử dụng cùng byte key khi không có phân tích
```

Thay vào đó:

```text
KDF(secret, salt, info="protocol/v1/aes-gcm") -> key_A
KDF(secret, salt, info="protocol/v1/hmac")    -> key_M
```

Điều này là **domain separation**, một lợi ích quan trọng của HKDF Expand. Nếu giao thức có send/receive directions, thêm nhãn role tương ứng. Các nhãn phải được **đồng nhất giữa hai đầu** nếu cần tính ra cùng khóa cho cùng hướng.

### 11.3. Bảo mật dữ liệu nhạy cảm trong Java

- Hạn chế `String` cho passwords/keys nếu có thể, vì `String` immutable và khó xóa nội dung khỏi memory.
- Ưu tiên dùng `SecretKey` để truyền tới `Cipher`/`Mac`, không gọi `getEncoded()` chỉ để xem key đã sinh.
- Cân nhắc provider có hỗ trợ **non-extractable keys** cho môi trường cần hardware protection; kiểm tra API/provider compatibility.
- `Arrays.fill(byte[], 0)` có thể xóa bản raw bytes do chương trình nắm giữ nhưng **không đảm bảo zeroize mọi bản sao**, không phải biện pháp thay thế HSM/secret management.
- Không gửi IKM, PRK, OKM, password/verifier qua logs, tracing tags, exception messages hoặc metrics labels.
- Nếu chạy nhiều tác vụ song song, mỗi tác vụ tạo `KDF` riêng trừ khi provider tài liệu hóa thread safety; tránh truyền `HKDFParameterSpec.Builder` mutable giữa thread.
- Cẩn trọng với dump/diagnostics trong môi trường có bí mật; giới hạn quyền của heap dumps, crash dumps và profiling artifacts.

## 12. Kiểm thử KDF và phân biệt lỗi thuật toán với lỗi protocol

### 12.1. Các ca kiểm thử tối thiểu

| Kiểm thử | Thiết lập | Kỳ vọng |
| --- | --- | --- |
| **Vector chuẩn RFC 5869** | Dùng test vector IKM, salt, info, length cố định của RFC | OKM **khớp byte-for-byte** với vector; quan trọng hơn phép thử ngẫu nhiên. |
| **Deterministic** | Cùng thuật toán/IKM/salt/info/length | Cùng OKM. |
| **Domain separation** | Thay `info` cho AES và HMAC | Kết quả khác theo thiết kế; không dùng chung key. |
| **Salt effect** | Giữ IKM/info, đổi salt | Output thay đổi với xác suất gần như chắc chắn. |
| **Output length** | HKDF-SHA256 `length=16`, `32`, v.v. | Đúng **số byte** đã yêu cầu, trong giới hạn RFC. |
| **Out-of-range** | `length=0` hoặc `length > 8160` với SHA256 | Provider/spec từ chối theo hợp đồng; không silently truncate key. |
| **Missing/unknown algorithm** | `KDF.getInstance("not-an-algorithm")` | `NoSuchAlgorithmException`. |
| **Provider availability** | Chạy trên JDK vendor khác hoặc HSM provider | Kiểm chứng provider hỗ trợ tên thuật toán và key material; fallback có kiểm soát. |
| **Opaque key** | Non-extractable `SecretKey` từ hardware provider | Không yêu cầu `getEncoded()` hoặc `deriveData` nếu không hỗ trợ. |
| **Concurrency** | Nhiều tác vụ derive với các `KDF` instances riêng | Kết quả không bị lẫn context/secret. |
| **Password hashing** | Cùng password với **hai salt riêng** | Hai verifiers khác nhau; verify đúng khi dùng salt/params lưu tương ứng. |
| **Password storage** | Thử thay HKDF/SHA-256 thành verifier | **Bị từ chối ở code review**; dùng Argon2id/scrypt/PBKDF2 phù hợp. |
| **AES-GCM integration** | Derive AES key, encrypt/decrypt với nonce duy nhất; sửa ciphertext/tag | Plaintext khôi phục đúng; dữ liệu bị sửa phải bị từ chối xác thực. |

**KDF không tự bảo đảm protocol security**. Mã dẫn xuất có thể pass unit tests nhưng vẫn sai nếu nhãn `info` không phân biệt hướng truyền, trao đổi salt sai, input không được xác thực hoặc một khóa bị tái sử dụng cho nhiều loại dữ liệu.

### 12.2. Test với giá trị cố định khác production

Để so sánh byte-for-byte, test có thể sử dụng IKM/salt/info **cố định** từ [RFC 5869 Appendix A](https://www.rfc-editor.org/rfc/rfc5869#appendix-A). Nhưng **không được copy IKM test vector vào production**; đó là dữ liệu công khai, không phải bí mật ngẫu nhiên.

Trong production, IKM phải đến từ nguồn thiết lập khóa an toàn và được kiểm tra security assumptions. Một chuỗi dài 32 byte mà mọi byte đều bằng 0 **không có 256 bit entropy** chỉ vì dài 32 byte.

### 12.3. Khi nào cần kiểm tra FIPS/provider?

Nếu ứng dụng chịu ràng buộc FIPS hoặc HSM:

1. Xác định **provider và version đã được chứng nhận/phê duyệt** cho môi trường, không suy từ tên API chung `KDF`.
2. Đảm bảo key material/derivation không bị chuyển ra khỏi boundary được yêu cầu.
3. Kiểm tra mode/config của provider, không chỉ `KDF.getInstance` có trả instance.
4. Đánh giá `deriveData` và `getEncoded` có phù hợp chính sách non-extractability không.
5. Kiểm tra tài liệu và validation của thuật toán, giao thức và phương thức password hashing theo yêu cầu tuân thủ thực tế.

## 13. Các sai lầm phổ biến cần loại bỏ

| Nhận định sai | Cách hiểu đúng |
| --- | --- |
| “KDF là mã hóa dữ liệu.” | KDF **dẫn xuất khóa**; `Cipher` mã hóa dữ liệu theo mode/nonce phù hợp. |
| “`deriveKey("AES", ...)` đã tạo ciphertext.” | Nó chỉ trả `SecretKey` gắn thuật toán AES. |
| “HKDF có hash SHA-256 nên dùng lưu password an toàn.” | HKDF **không có work/memory-hardening**; password hashing dùng Argon2id/scrypt/PBKDF2. |
| “Thêm salt vào SHA-256(password) là đủ.” | Salt hữu ích nhưng **không thay thế** thuật toán password hashing có cost đủ cao. |
| “HKDF làm mật khẩu yếu thành khóa 256-bit mạnh.” | **Không tăng entropy**; output 32 byte không đồng nghĩa input có 256-bit entropy. |
| “`info` và `salt` có thể dùng thay nhau.” | Salt vào **Extract**; info vào **Expand** để domain separation. |
| “Salt của HKDF phải bí mật.” | Thường **không**; vật liệu bí mật là IKM/PRK/OKM. |
| “Salt HKDF bắt buộc duy nhất theo user như salt password.” | Không. Hai cơ chế có các threat models khác nhau; thực hiện theo protocol. |
| “Đổi info chỉ thêm comment, key không đổi.” | Info tham gia thuật toán Expand; thay info thường tạo **key khác**. |
| “KDF sinh nonce AES-GCM nên nonce có thể tái sử dụng.” | Nonce có giao thức **tính duy nhất với cùng key** riêng; KDF không tự quản lý nonce. |
| “Dùng `String password` rồi HKDF giống PBKDF2.” | Không. Password entropy thấp cần password-specific KDF có work factor. |
| “`getEncoded()` luôn trả byte[] của mọi SecretKey.” | Key trong HSM/provider có thể **không extractable**. |
| “Một singleton `KDF` mặc nhiên dùng concurrent an toàn.” | Javadoc không bảo đảm thread safety trừ khi implementation nói khác. |
| “KDF API vẫn preview ở Java 27.” | **JEP 510 final từ Java 25**; Java 27 là API chuẩn. |
| “Java 24 dùng KDF không cần flag.” | **JEP 478 preview ở JDK 24**; cần `--enable-preview` đúng compile/run. |
| “Mỗi JVM có Argon2id KDF sẵn trong `KDF.getInstance`.” | Standard engine không bảo đảm provider Argon2id được cài. |
| “Dùng KDF thay TLS/KEM protocol được.” | KDF chỉ một bước; còn cần xác thực, trao đổi khóa, transcript/labels, AEAD và replay protection theo giao thức. |

## 14. Checklist triển khai và bài tập

### Checklist trước khi đưa vào sản phẩm

- [ ] Chọn **JDK 25+** nếu muốn dùng `javax.crypto.KDF` final, trừ khi có lý do duy trì JDK 24 preview.
- [ ] Phân loại đầu vào: **IKM có entropy cao** hay **mật khẩu entropy thấp**. Không dùng HKDF làm verifier.
- [ ] Chọn thuật toán/provider được hỗ trợ: `HKDF-SHA256`/`HKDF-SHA384`/`HKDF-SHA512` theo protocol.
- [ ] Quy định salt, info, output length, version và purpose theo một specification có thể kiểm tra.
- [ ] Dùng nhãn **domain separation** khác nhau cho các vai trò, chiều truyền hoặc phiên bản.
- [ ] Đánh giá khóa dẫn xuất dùng cho AES/HMAC/AEAD; không đưa một byte key vào nhiều vai trò.
- [ ] Không xuất secret raw bytes ra logs, JSON, exceptions, metrics hoặc nơi không kiểm soát.
- [ ] Với AES-GCM, bảo đảm **nonce unique per key** và xác minh tag khi decrypt.
- [ ] Với password storage, dùng Argon2id/scrypt/PBKDF2 có cost phù hợp, salt riêng và migration policy.
- [ ] Kiểm tra HSM/provider: non-extractable keys, delayed provider selection, concurrency.
- [ ] Unit-test với **RFC 5869 vectors** và integration-test với protocol thực; không chỉ thử output length.
- [ ] Lập kế hoạch key rotation, thất lạc/thu hồi root secret, thẩm quyền truy cập KMS/HSM và incident response.

### Bài tập thực hành

1. Trong `HkdfDerivationDemo`, thay `info` từ `"sample:v1:check"` thành `"sample:v1:other"`. Giải thích vì sao kết quả đổi nhưng IKM và salt không đổi.
2. Tạo hai khóa `AES` và `HmacSHA256` từ cùng IKM bằng **hai `info` khác nhau**. Kiểm tra tên thuật toán và chiều dài theo protocol; không in bytes.
3. Chạy ví dụ trên **JDK 24 preview** và **JDK 25+ final**, ghi chính xác lệnh `javac/java` cần thiết; giải thích khác biệt compatibility.
4. Sử dụng một **RFC 5869 test vector** có IKM/salt/info/OKM cố định; so sánh `deriveData` với output chuẩn.
5. Thử `thenExpand(info, 0)` và `thenExpand(info, 8161)` với HKDF-SHA256; xác định API từ chối ở builder hay derive operation, không tự giả định một loại exception cho mọi trường hợp.
6. Giải thích vì sao `SHA-256(password + salt)` và `HKDF(password, salt)` đều không thích hợp để lưu password dù đã có salt.
7. Thử `PasswordVerifierDemo` với hai salt khác nhau, cùng password. Kiểm tra verifier khác nhau; ghi metadata cần lưu và chính sách rehash khi tăng work factor.
8. Thiết kế **key schedule của một protocol giả định** gồm khóa gửi, khóa nhận, mã hóa và xác thực; chỉ dùng để học, không tự triển khai production protocol khi chưa qua crypto review.
9. Lập test matrix cho provider JDK và HSM với `getProviderName()`, `deriveKey`, non-extractable secret; vì sao không gọi `getProviderName()` quá sớm?
10. Mô tả chuỗi **KEM → HKDF → AES-GCM** và ba điều không được nhầm: KEM không đồng nghĩa KDF, KDF không đồng nghĩa Cipher, AES-GCM không thay cơ chế xác thực đối tác trong key exchange.

## 15. Nguồn chính thức và kết luận

- [OpenJDK JEP 478 — Key Derivation Function API (Preview)](https://openjdk.org/jeps/478): trạng thái **JDK 24 preview**, mục đích API và các phương thức dẫn xuất.
- [OpenJDK JEP 510 — Key Derivation Function API](https://openjdk.org/jeps/510): **JDK 25 final**, hỗ trợ HKDF và tương thích nguồn với preview JDK 24.
- [Oracle JDK 24 — `javax.crypto.KDF`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/javax/crypto/KDF.html): ghi chú preview và cách dùng `KDF.getInstance`, `deriveKey`.
- [Oracle JDK 25 — `javax.crypto.KDF`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/KDF.html): API final và lưu ý provider/thread safety.
- [Oracle JDK 27 — `javax.crypto.KDF`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/javax/crypto/KDF.html): động tác derive, provider selection và concurrency hiện hành.
- [Oracle JDK 27 — `HKDFParameterSpec`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/javax/crypto/spec/HKDFParameterSpec.html), [`Builder`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/javax/crypto/spec/HKDFParameterSpec.Builder.html): `ofExtract`, `addIKM`, `addSalt`, `thenExpand`, `extractOnly`, `expandOnly`.
- [RFC 5869 — HMAC-based Extract-and-Expand Key Derivation Function](https://www.rfc-editor.org/rfc/rfc5869): chuẩn HKDF, khái niệm salt/IKM/info, giới hạn độ dài, entropy và test vectors.
- [Oracle JDK 27 — Security Providers](https://docs.oracle.com/en/java/javase/27/security/oracle-providers.html): những tên KDF cụ thể trong SunJCE, hỗ trợ HKDF-SHA256/384/512.
- [Oracle JDK 25 — JCA Reference Guide](https://docs.oracle.com/en/java/javase/25/security/java-cryptography-architecture-jca-reference-guide.html): sự khác nhau giữa các engine/provider KDF, `Cipher`, `SecretKeyFactory`, `Mac`.
- [OWASP — Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): Argon2id, scrypt, PBKDF2, salt, work factor, rehash và các lỗi lưu mật khẩu.
- [OpenJDK JEP 496 — Quantum-Resistant ML-KEM](https://openjdk.org/jeps/496): ví dụ nguồn shared secret đầu vào của KDF trong hệ thống mật mã hậu lượng tử.

**Ghi nhớ:** **KDF dẫn xuất khóa**, **Cipher mã hóa/giải mã dữ liệu**, còn **password hashing bảo vệ password verifier** trước tấn công đoán offline. **HKDF-SHA256** theo RFC 5869 dùng **IKM có đủ entropy**, `salt` và `info` để tạo khóa riêng từng mục đích qua **Extract → Expand**; nó **không tạo entropy từ mật khẩu yếu và không thay Argon2id/scrypt/PBKDF2**. `javax.crypto.KDF` chỉ **preview trên JDK 24 (JEP 478)** nhưng **final từ JDK 25 (JEP 510)** và tiếp tục sử dụng trên JDK 27. Trong sản phẩm, giữ key material bí mật, tách context, kiểm thử với RFC vectors, quản lý key rotation/nonce và chọn provider theo yêu cầu bảo mật cụ thể.
