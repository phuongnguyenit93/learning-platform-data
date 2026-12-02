# Quản lý input keying material, salt, info và ranh giới sử dụng khóa

> **Chương:** Key Derivation Function API · **Module:** `JAVA_VERSION_JAVA24` · **Cập nhật:** 29/11/2026.  
> Bài học tập trung vào cách quản lý ba đầu vào quan trọng của HKDF — **input keying material (IKM)**, **salt** và **info** — để dẫn xuất khóa an toàn, tách mục đích sử dụng, quản lý phiên bản/rotation và tránh lộ khóa. Ví dụ thực hành sử dụng **API KDF chuẩn trên JDK 25 trở lên**, vẫn có trong JDK 27; Java 24 chỉ được nhắc như cột mốc **preview ban đầu**. Nội dung áp dụng cho ứng dụng mới chứ không khuyến khích giữ workaround Java 24 đã lỗi thời.

## 1. Trạng thái Java 24 → 27: dùng đúng API đang được hỗ trợ

Java 24 giới thiệu **JEP 478 — Key Derivation Function API (Preview)** với `javax.crypto.KDF`, `javax.crypto.KDFParameters` và `javax.crypto.spec.HKDFParameterSpec`. Đến **Java 25**, **JEP 510** hoàn thiện API thành **Java SE API chuẩn**, không còn cần bật preview. API này tiếp tục có trong Java 26 và 27.

| Phiên bản JDK | Trạng thái API | Khuyến nghị khi viết mã |
| --- | --- | --- |
| **Java 24 — JEP 478** | Preview lần đầu | Chỉ để tái hiện bài toán/mã cũ; compile/run đúng JDK 24 với `--enable-preview` |
| **Java 25 — JEP 510** | **Final, API chuẩn trong `java.base`** | Dùng trực tiếp; không cần `--enable-preview` |
| **Java 26–27** | **Tiếp tục là API chuẩn** | Dùng `javax.crypto.KDF` và `HKDFParameterSpec`, xác nhận provider và thuật toán khả dụng |
| Ứng dụng còn dùng JDK 21 | Chưa có KDF API này | Chọn giải pháp mã hóa được duy trì phù hợp phiên bản hoặc nâng toolchain/runtime |

**Chọn runtime:** Java 24 là **non-LTS** và không nên trở thành nền tảng cho ứng dụng mật mã mới vào cuối 2026. **Java 25 LTS** là lựa chọn thích hợp khi cần lịch bảo trì dài hạn, đồng thời có thể đối chiếu hành vi trên Java 27.

Ví dụ sau đây sử dụng Java **25 trở lên**:

```text
java -version
javac --version
javac --release 25 DeriveKeysDemo.java
java DeriveKeysDemo
```

`--release 25` kiểm tra source/API ở mốc chuẩn Java 25; nếu triển khai bằng JDK 25 thì runtime đáp ứng được. Không cần `--enable-preview` để dùng KDF API trên Java 25–27. Với Java 24 preview, cờ compile tương ứng là `javac --enable-preview --release 24` và lúc chạy là `java --enable-preview`, **chỉ trên JDK 24**. Class file preview gắn với đúng release và không được mang nguyên binary sang JDK mới mà không biên dịch/nâng cấp.

Nguồn: [JEP 478](https://openjdk.org/jeps/478), [JEP 510](https://openjdk.org/jeps/510), [Inside Java — JDK 25 Security Enhancements](https://inside.java/2025/09/24/jdk25-security-enhancements/), [`KDF` Javadoc Java 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/javax/crypto/KDF.html).

## 2. KDF giải quyết vấn đề gì? Phân biệt “sinh khóa” và “dẫn xuất khóa”

**Key Derivation Function (KDF)** nhận một nguồn vật liệu khóa bí mật và các tham số ngữ cảnh để tạo khóa hoặc dữ liệu khóa mới. Nó giúp **tách khóa theo mục đích** thay vì đưa cùng một khóa gốc vào nhiều thuật toán.

Ví dụ một phiên giao tiếp đã tạo ra shared secret qua thỏa thuận khóa hoặc KEM:

```text
    Key agreement / KEM shared secret (IKM)
                    |
              HKDF-Extract  <- salt
                    |
                  PRK
                    |
               HKDF-Expand  <- info = "app/v1/send/aes-gcm"
                    |                -> khóa AES-256 cho chiều gửi
                    |
               HKDF-Expand  <- info = "app/v1/receive/aes-gcm"
                                     -> khóa AES-256 cho chiều nhận
```

**Ba ranh giới không thể thay thế nhau:**

1. **Entropy của IKM:** khóa gốc phải có đủ độ khó đoán; HKDF không thể biến một giá trị bí mật quá yếu thành khóa có entropy lớn một cách thần kỳ.
2. **Tách ngữ cảnh:** `info` khác nhau tạo ra các derived keys được ràng buộc theo mục đích, với giả định IKM phù hợp và thuật toán được dùng đúng.
3. **Quyền sử dụng sau dẫn xuất:** một khóa có nhãn “encrypt” vẫn là dữ liệu bí mật. API KDF **không tự ngăn** phần mềm lạm dụng khóa nếu mã ứng dụng đưa nó sang nơi khác; phải giới hạn quyền bằng thiết kế, provider/KMS, ownership và policies.

### Không nhầm HKDF với các cơ chế khác

| Bài toán | Cơ chế nên xem xét | HKDF có thay thế được không? |
| --- | --- | --- |
| Cần **tạo secret mới** từ nguồn ngẫu nhiên | `SecureRandom`/`KeyGenerator`, hoặc KEM/KeyAgreement theo giao thức | HKDF **không tạo entropy mới** |
| Có một **shared secret chất lượng mật mã** và cần nhiều khóa mục đích khác nhau | HKDF (RFC 5869) | **Phù hợp** |
| Cần lưu **mật khẩu người dùng** an toàn | Password hashing có chi phí như **Argon2id**, scrypt, PBKDF2 theo yêu cầu tuân thủ | **Không** dùng HKDF đơn thuần để lưu mật khẩu |
| Cần chuyển **mật khẩu ít entropy** thành khóa bảo vệ dữ liệu | Password-based KDF có work factor/memory cost phù hợp và giao thức rõ ràng | HKDF **không chống thử mật khẩu hàng loạt** |
| Cần mã hóa/giải mã bản tin | `Cipher` với AEAD như AES-GCM | HKDF chỉ **dẫn xuất khóa**, không mã hóa |
| Cần xác thực thông điệp | `Mac`/AEAD | HKDF không tự cung cấp authentication tag |
| Cần tạo IV/nonce cho mỗi bản tin | Chính sách nonce của AEAD/protocol | `salt` của HKDF **không phải nonce AES-GCM** |

Java 24 còn giới thiệu **ML-KEM (JEP 496)** và **ML-DSA (JEP 497)** cho mật mã hậu lượng tử; HKDF có thể tham gia **key schedule** sau KEM hoặc key agreement. Nhưng **KEM, HKDF, mã hóa và chữ ký là các bước khác nhau**: một shared secret từ KEM không tự có chứng thực danh tính nếu protocol không thiết kế authentication.

## 3. HKDF gồm hai bước: Extract và Expand

RFC 5869 định nghĩa HMAC-based Extract-and-Expand KDF:

```text
Extract: PRK = HMAC-Hash(salt, IKM)

Expand:  OKM = HKDF-Expand(PRK, info, L)
```

Trong đó `Hash` là SHA-256/SHA-384/SHA-512 theo thuật toán đã chọn, `HashLen` là số byte đầu ra digest. `PRK` là **pseudorandom key** trung gian, `OKM` là **output keying material**.

| Dữ liệu | Thường có tính bí mật? | Vai trò | Quy tắc an toàn |
| --- | --- | --- | --- |
| **IKM** | **Có** | Bí mật đầu vào, ví dụ KEM shared secret, DH shared secret, master secret ngẫu nhiên | Đủ entropy; giới hạn nơi lưu và ai được phép đọc |
| **salt** | **Không bắt buộc bí mật** | Tham số Extract để tăng khả năng độc lập/chống phụ thuộc không mong muốn giữa các lần dùng | Chọn ngẫu nhiên khi protocol cho phép; giữ chính xác nếu cần tái dẫn xuất |
| **PRK** | **Có** | Khóa trung gian sau Extract | Bảo vệ ít nhất như master material; không log/export tùy tiện |
| **info** | **Thông thường không bí mật** | Ràng buộc phiên bản, protocol, vai trò, hướng truyền, mục đích, epoch... cho Expand | Mã hóa không mơ hồ, ổn định giữa các bên, khác nhau cho mỗi domain |
| **L** | Không | Độ dài output **theo byte** | Đủ cho thuật toán đích, không tùy ý yêu cầu khổng lồ |
| **OKM / derived key** | **Có** | Đầu ra dùng cho AES, HMAC hoặc khóa con khác | Không dùng lẫn mục đích, hạn chế vòng đời và xử lý leakage |

### Giới hạn chiều dài đầu ra

Với HKDF-Expand, RFC giới hạn **`L ≤ 255 × HashLen`**. Ví dụ **HKDF-SHA256** có `HashLen = 32 byte` nên tối đa **8.160 byte** output trong một lần Expand. Java Javadoc `HKDFParameterSpec` yêu cầu `length > 0` và provider thực thi giới hạn của thuật toán.

Để dẫn xuất **AES-256**, `L = 32`; AES-128 dùng `L = 16`. `deriveKey("AES", spec)` đặt tên thuật toán cho `SecretKey`, nhưng **không tự quyết định độ dài**; chiều dài thực do `thenExpand(info, length)` chọn. Trong khi đó **HKDF-SHA256** có chữ “256” vì **hash dùng HMAC-SHA256**, **không có nghĩa output bắt buộc 256 bit**.

### Extract-only và Expand-only

- **`ofExtract().addIKM(...).addSalt(...).extractOnly()`**: chỉ tạo PRK; thích hợp key schedule có nhiều lần Expand từ cùng một PRK.
- **`HKDFParameterSpec.expandOnly(prk, info, length)`**: tạo một khóa con từ PRK đã có. Javadoc yêu cầu PRK dài ít nhất `HashLen` byte.
- **`ofExtract()...thenExpand(info, length)`**: thực hiện cả hai bước trong một lần dẫn xuất, phù hợp hầu hết ứng dụng.

Đừng bỏ qua Extract chỉ để tiết kiệm một lời gọi nếu không chứng minh được IKM đã là **pseudorandom key có đúng đặc tính** mà RFC yêu cầu. RFC 5869 khuyến cáo không sử dụng PRK trực tiếp làm khóa ứng dụng để tránh bỏ qua domain separation nhờ `info`.

Nguồn: [RFC 5869 — Sections 2–3](https://www.rfc-editor.org/rfc/rfc5869), [`HKDFParameterSpec` Java 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/javax/crypto/spec/HKDFParameterSpec.html).

## 4. Quản lý IKM: nguồn, entropy, lưu trữ và ownership

**IKM là nơi bắt đầu ranh giới bảo mật.** Một HKDF hiện đại không bù được việc IKM là mật khẩu ngắn, token public, giá trị hard-code dễ đoán hoặc được phát tán qua logs.

### 4.1. Chọn IKM đúng nguồn

| Nguồn | Có thể làm IKM cho HKDF không? | Điều kiện |
| --- | --- | --- |
| Random master secret từ `SecureRandom` CSPRNG | **Có** | Sinh và cất trong vùng bảo vệ, đủ entropy, quản lý rotation |
| Shared secret từ X25519/ECDH | **Có** | Kiểm tra peer key, xác thực protocol, không tái dùng sai giao thức |
| Shared secret từ ML-KEM | **Có** | Đúng quy trình decapsulation/encapsulation và xác thực key exchange |
| Key đã ở HSM/KMS hoặc `SecretKey` không thể trích xuất | **Có nếu provider hỗ trợ** | Không ép `getEncoded()`; kiểm thử provider và boundary |
| `UUID.randomUUID()`, timestamp, email, tenantId | **Không nên coi là master secret** | Các giá trị nhận dạng/public không phải entropy bí mật đủ mạnh |
| Password người dùng | **Không dùng HKDF trực tiếp để bảo vệ password** | Cần password KDF chậm (ví dụ Argon2id) và thiết kế tuân thủ |
| Kết quả `SHA-256(password)` | **Không khắc phục vấn đề entropy** | Hash nhanh vẫn cho phép tấn công đoán mật khẩu |

**Hành vi nguồn bí mật quan trọng hơn tên class.** `SecretKey` có thể là raw key trong heap hoặc handle tới HSM. Hãy xác định ai sinh nó, phạm vi tái sử dụng, ai có thể export, ai quản lý rotation và nơi bí mật tồn tại sau khi method trả về.

### 4.2. HKDF builder nhận nhiều phần IKM

Javadoc `HKDFParameterSpec.Builder` cho phép:

```java
HKDFParameterSpec.ofExtract()
    .addIKM(firstComponent)    // byte[] hoặc SecretKey
    .addIKM(secondComponent)   // ghép tiếp theo thứ tự gọi
    .addSalt(salt)
    .thenExpand(info, 32);
```

Điều này đặc biệt hữu ích cho các cấu trúc **labeled HKDF** hoặc IKM có thành phần nằm trong HSM không thể trích xuất. Tuy nhiên:

- **Thứ tự thành phần là một phần của giao thức.** `A || B` khác `B || A`.
- `addIKM(byte[])` tạo một bản sao trong dạng `SecretKeySpec` theo Javadoc; có thể xóa mảng đầu vào sớm nhưng **không chứng minh mọi bản sao trong heap đã bị xóa**.
- Builder **không thread-safe**; không chia sẻ cùng builder qua nhiều thread.
- `addIKM(SecretKey)` không cam kết mọi provider hiểu được mọi non-extractable key. Cần chọn hoặc để JCA tìm provider **có khả năng sử dụng key handle đó**, nếu không derivation sẽ lỗi.
- Với cấu trúc nhiều phần, **đặc tả protocol phải xác định encoding và boundaries**; không mặc định ghép những secret tùy ý là một giải pháp hybrid key exchange đã được phân tích bảo mật.

### 4.3. Vòng đời IKM và việc xóa bí mật

Hành vi tối thiểu trong ứng dụng:

1. Lấy IKM từ nguồn đáng tin cậy (CSPRNG, KEM/KeyAgreement, HSM), không từ cấu hình hard-code hoặc log.
2. Giới hạn scope của biến chứa IKM và những thread/process có quyền tiếp cận.
3. Ưu tiên **`SecretKey`/provider handles** so với xuất raw bytes khi provider cho phép và ranh giới HSM là yêu cầu.
4. Nếu buộc dùng `byte[]` raw, có thể gọi `Arrays.fill(bytes, (byte) 0)` sau khi không cần nữa; đây chỉ là **best effort**. JVM/JCA có thể tạo bản sao và GC không bảo đảm xóa tất cả bản sao lập tức.
5. Không tạo `String` chứa IKM: immutable string khó xóa kiểm soát; không gắn secret vào exception message, log, tracing baggage hay metrics labels.
6. Xác định rotation và thu hồi: khi master key lộ, **mọi khóa con có thể bị ảnh hưởng** trong phạm vi master và input context.

**Tách key bằng `info` là tách về mặt mật mã, không phải phân quyền vận hành.** Một master secret cho hàng nghìn tenants và mọi loại dịch vụ có thể vẫn là **single point of compromise** nếu không tách KMS key, trust domain và access control.

## 5. Salt của HKDF: không bí mật nhưng cần có chính sách

Trong RFC 5869, **salt được đưa vào Extract**, còn `info` được đưa vào Expand. Salt có thể public; thường nên dùng **giá trị ngẫu nhiên, độc lập với IKM** khi protocol cho phép.

```java
byte[] salt = new byte[32];        // 32 byte là lựa chọn tiện cho HKDF-SHA256.
new java.security.SecureRandom().nextBytes(salt);
```

**Vì sao 32 byte?** SHA-256 có `HashLen=32`; RFC gợi ý salt ngẫu nhiên có độ dài xấp xỉ HashLen. Đây không phải độ dài cố định duy nhất hợp lệ; giao thức đích phải xác định chính sách cụ thể.

### 5.1. Salt có phải bắt buộc khác mỗi lần không?

**Không đồng nhất salt HKDF với salt dùng để lưu password.** RFC 5869 cho phép không có salt (sẽ dùng chuỗi zero `HashLen` byte) và cho phép salt **tái sử dụng** trong một số ứng dụng; salt không cần bí mật. Tuy nhiên, **random salt được khuyến cáo khi có thể**, vì tăng độ vững của phân tích bảo mật và giúp tạo ngữ cảnh độc lập giữa các lần Extract.

Ứng dụng nên trả lời rõ:

- Salt được tạo **mỗi phiên kết nối**, **mỗi đợt rotation** hay là tham số **do protocol định nghĩa**?
- Bên gửi và nhận lấy **cùng salt** bằng cách nào? Nếu cần giao tiếp qua mạng, giá trị phải được truyền/đồng bộ đúng giao thức và được xác thực khi cần.
- Nếu phải khôi phục một khóa ở thời điểm sau, ai giữ lại **salt và version**? Salt không bí mật nhưng mất nó có thể khiến không tái dẫn xuất được.
- Salt có được lấy từ `SecureRandom` hoặc transcript của protocol theo đặc tả không? **Không tự thay salt do RFC TLS/HPKE định nghĩa** bằng random tùy tiện.
- Khi IKM thay đổi, protocol quy định salt lấy từ đâu và có cần bảo vệ trước thao túng không?

### 5.2. Những nhầm lẫn nguy hiểm

| Hiểu nhầm | Thực tế |
| --- | --- |
| “Salt bí mật như key.” | Salt của HKDF **thường có thể public**; phải giữ **tính đúng của ngữ cảnh** và tính độc lập theo protocol |
| “Salt 32 byte sẽ biến password yếu thành master secret tốt.” | Không. **HKDF không phải password hashing chậm** |
| “Salt thay cho IV của AES-GCM.” | Sai: HKDF salt dùng trong **Extract**; GCM IV/nonce phải tuân thủ riêng điều kiện không lặp theo khóa |
| “Cùng IKM nhưng salt mới thì có thể tự động bỏ authentication.” | Sai: HKDF không xác thực peer hoặc transcript |
| “Nếu bỏ salt, provider tự tạo random salt.” | Với HKDF theo RFC, vắng salt có **ngữ nghĩa xác định**; đừng giả định được sinh random |
| “Salt có thể chỉnh giữa hai bên mà không đổi gì.” | Không: thay salt sẽ dẫn tới PRK/khóa khác và có thể làm giao thức thất bại |

**Không đưa salt HKDF vào nơi cần giữ bí mật chỉ vì nó là input của phép dẫn xuất**, nhưng vẫn xem nó là metadata có tính toàn vẹn, phiên bản và khả năng tái tạo.

## 6. Info và domain separation: đặt ranh giới sử dụng ngay lúc dẫn xuất

**`info` là input của Expand**, thường public, nhằm buộc output vào **ngữ cảnh ứng dụng**. RFC 5869 ghi rằng `info` phải **độc lập với giá trị của IKM**. `info` không phải “mật khẩu thứ hai” và không bù được một master secret yếu.

Ví dụ nếu một master secret dùng trong giao thức nội bộ:

| Khóa muốn dẫn xuất | Nội dung `info` minh họa | Lý do phải khác |
| --- | --- | --- |
| AES-256-GCM từ client tới server | `app.example/v1/aes-gcm/client-to-server` | Tách theo hướng gửi |
| AES-256-GCM từ server tới client | `app.example/v1/aes-gcm/server-to-client` | Không dùng cùng key cho hai hướng |
| HMAC-SHA256 cho token nội bộ | `app.example/v1/hmac/token` | Tách MAC khỏi encryption |
| AES-256-GCM mã hóa cache | `app.example/v1/aes-gcm/cache` | Không tái dùng khóa giao tiếp |
| Khóa phiên mới | Nhãn như trên + **epoch/session ID** được mã hóa rõ ràng | Tách vòng đời và rotation theo protocol |
| Khóa của tenant khác | Tenant/key domain ID được **mã hóa theo cấu trúc** và kết hợp cách phân quyền KMS | Giảm khả năng lẫn khóa giữa contexts, **không thay thế phân quyền** |

### 6.1. Encode `info` không mơ hồ

Một chuỗi nối đơn giản bằng dấu phân cách có thể gây va chạm nghĩa:

```text
("api|v1", "send")  => "api|v1|send"
("api", "v1|send")  => "api|v1|send"
```

Dù có đổi label, **cùng chuỗi byte `info` vẫn dẫn tới cùng output** cho cùng IKM/salt/L. Hãy dùng encoding chuẩn hóa với **length-prefix** (hoặc CBOR/ASN.1/protocol format đã đặc tả), thống nhất byte order, charset và version. Ví dụ Java thuần:

```java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;

public final class ContextEncoding {
    private static void writeField(DataOutputStream out, String value)
            throws IOException {
        byte[] bytes = value.getBytes(StandardCharsets.UTF_8);
        out.writeInt(bytes.length); // 4 byte big-endian.
        out.write(bytes);
    }

    public static byte[] info(String purpose, String direction, long epoch)
            throws IOException {
        var bytes = new ByteArrayOutputStream();
        try (var out = new DataOutputStream(bytes)) {
            writeField(out, "com.example.billing");
            out.writeInt(1); // Key schedule version.
            writeField(out, purpose);
            writeField(out, direction);
            out.writeLong(epoch);
        }
        return bytes.toByteArray();
    }
}
```

Ví dụ gọi:

```java
byte[] sendInfo = ContextEncoding.info("AES-256-GCM", "client-to-server", 7);
byte[] recvInfo = ContextEncoding.info("AES-256-GCM", "server-to-client", 7);
byte[] macInfo  = ContextEncoding.info("HMAC-SHA256", "internal-tokens", 7);
```

`DataOutputStream.writeInt/writeLong` ghi big-endian; `String.getBytes(UTF_8)` dùng UTF-8 tiêu chuẩn; các trường được length-prefix để phân biệt boundaries. **Khi một protocol có key schedule quy định sẵn**, phải sử dụng đúng label/encoding của protocol (ví dụ TLS 1.3 hoặc HPKE), **không tự thay bằng encoding minh họa trên**.

### 6.2. `info` khác AES-GCM AAD

- **HKDF `info`**: được dùng **khi tạo khóa**, xác định ngữ cảnh khóa; phải nhất quán giữa các bên và giữa các lần khôi phục.
- **AES-GCM `AAD`**: được xác thực **trong từng lần mã hóa**, cùng nonce và dữ liệu bản tin. AAD có thể chứa message headers, sequence number, record type...
- **AES-GCM nonce/IV**: phải **không trùng với cùng khóa**; thường dùng 96 bit theo thiết kế AES-GCM.
- **HKDF salt**: nằm ở bước Extract, không thay các yếu tố trên.

Việc đã dùng salt khác cho hai phiên không có nghĩa **nonce có thể tái dùng tùy tiện** trong một phiên với cùng derived key. Nonce uniqueness phải được kiểm soát độc lập theo AEAD protocol.

## 7. Ví dụ tự chứa trên JDK 25+: cùng IKM, các khóa con khác mục đích

Ví dụ dưới tạo IKM **ngẫu nhiên 32 byte** làm master secret thử nghiệm. Trong giao thức thực, IKM thường đến từ KEM/KeyAgreement hoặc KMS. `info` được mã hóa theo cùng một convention, và code **không in raw bytes của khóa**.

Tạo `DeriveKeysDemo.java`:

```java
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.KDF;
import javax.crypto.SecretKey;
import javax.crypto.spec.HKDFParameterSpec;

public final class DeriveKeysDemo {
    private static byte[] label(String text) {
        return text.getBytes(StandardCharsets.UTF_8);
    }

    public static void main(String[] args) throws Exception {
        byte[] ikm = new byte[32];     // Master key demo, không hard-code.
        byte[] salt = new byte[32];    // Salt KHÔNG phải AES-GCM nonce.
        SecureRandom random = new SecureRandom();
        random.nextBytes(ikm);
        random.nextBytes(salt);

        try {
            KDF hkdf = KDF.getInstance("HKDF-SHA256");

            // Mỗi derived key có purpose/domain khác nhau.
            byte[] sendInfo = label("com.example/v1/aes-256-gcm/client-to-server");
            byte[] recvInfo = label("com.example/v1/aes-256-gcm/server-to-client");
            byte[] macInfo  = label("com.example/v1/hmac-sha256/token");

            SecretKey sendKey = hkdf.deriveKey(
                    "AES",
                    HKDFParameterSpec.ofExtract()
                            .addIKM(ikm)
                            .addSalt(salt)
                            .thenExpand(sendInfo, 32));

            SecretKey receiveKey = hkdf.deriveKey(
                    "AES",
                    HKDFParameterSpec.ofExtract()
                            .addIKM(ikm)
                            .addSalt(salt)
                            .thenExpand(recvInfo, 32));

            SecretKey tokenMacKey = hkdf.deriveKey(
                    "HmacSHA256",
                    HKDFParameterSpec.ofExtract()
                            .addIKM(ikm)
                            .addSalt(salt)
                            .thenExpand(macInfo, 32));

            // Không gọi getEncoded() và không log khóa.
            System.out.println("sendKey algorithm: " + sendKey.getAlgorithm());
            System.out.println("recvKey algorithm: " + receiveKey.getAlgorithm());
            System.out.println("macKey algorithm: " + tokenMacKey.getAlgorithm());
            System.out.println("Đã dẫn xuất 3 khóa có domain khác nhau.");
        } finally {
            Arrays.fill(ikm, (byte) 0); // Best effort: JCA có thể giữ bản sao.
        }

        // Salt không phải bí mật nhưng cần giữ lại nếu phải tái dẫn xuất.
        // Demo không lưu salt vì không có yêu cầu phục hồi khóa.
    }
}
```

```text
javac --release 25 DeriveKeysDemo.java
java DeriveKeysDemo
```

**Lưu ý về ví dụ:**

1. **Một master secret → ba key roles khác nhau**, nhờ các giá trị `info` khác nhau, cùng thuật toán HKDF-SHA256.
2. `"AES"` hoặc `"HmacSHA256"` trong `deriveKey(...)` là **thuật toán của `SecretKey` trả về**, không phải label domain separation. **Chính `info` và độ dài output** tạo nên các context khác nhau.
3. Ví dụ dùng **cùng salt** cho ba derivations trong **một key schedule**; điều này hợp lệ nếu giao thức định nghĩa như vậy. Mở **phiên mới** cần chính sách IKM/salt/epoch rõ ràng.
4. `Arrays.fill(ikm, 0)` không bảo đảm xóa mọi bản sao trong JVM; cách mạnh hơn là bảo vệ master trong HSM/KMS và dẫn xuất theo provider không cho export khi hạ tầng hỗ trợ.
5. Độ dài 32 byte là **256 bit** cho AES-256 hoặc khóa HMAC của demo. Các key lifecycle/permission và AEAD nonce vẫn phải được thực thi ở tầng dùng khóa.
6. Ví dụ không tạo chứng thư, không xác thực peer, không thực hiện encryption và không lưu khóa lâu dài. Nó minh họa **đúng ranh giới key derivation**, không phải một protocol có thể dùng nguyên xi.

**Về xử lý đồng thời:** Javadoc `KDF` ghi rằng các phương thức của instance **không mặc định thread-safe** trừ khi provider có mô tả khác. Với nhiều request/virtual threads, tạo **KDF instance riêng** cho từng thao tác/worker hoặc đồng bộ đúng thay vì chia sẻ singleton `KDF` không kiểm soát.

## 8. Hai giai đoạn riêng: bảo vệ PRK như khóa cấp cao

Nếu protocol cần dẫn xuất nhiều key từ cùng PRK, có thể tách Extract và Expand:

```java
import java.nio.charset.StandardCharsets;
import javax.crypto.KDF;
import javax.crypto.SecretKey;
import javax.crypto.spec.HKDFParameterSpec;

static SecretKey deriveWithSharedPrk(byte[] ikm, byte[] salt)
        throws Exception {
    KDF kdf = KDF.getInstance("HKDF-SHA256");

    // PRK là bí mật và có khả năng dẫn xuất các key khác.
    SecretKey prk = kdf.deriveKey(
            "HmacSHA256",
            HKDFParameterSpec.ofExtract()
                    .addIKM(ikm)
                    .addSalt(salt)
                    .extractOnly());

    byte[] info = "com.example/v1/aes-256-gcm/backup"
            .getBytes(StandardCharsets.UTF_8);

    return kdf.deriveKey(
            "AES",
            HKDFParameterSpec.expandOnly(prk, info, 32));
}
```

Đặt phương thức trên **bên trong một class Java** khi chạy. `extractOnly()` tạo PRK theo HashLen; `expandOnly(prk, info, 32)` dùng PRK cho output của một mục đích đã định. Với **HKDF-SHA256**, PRK dài 32 byte theo RFC.

**Ranh giới PRK rất quan trọng:**

- Nếu kẻ tấn công có PRK và biết `info`, họ có thể tự tính các khóa con cùng key schedule. **Không log/lưu PRK như metadata**.
- Không gửi PRK cho nhiều microservices chỉ để mỗi bên tự rẽ nhánh khóa. Thay bằng phân quyền/provisioning các **khóa con cần thiết** hoặc các KMS operations tương ứng.
- Nếu cần thời hạn khác nhau, thực hiện **key hierarchy rõ ràng**: ví dụ root → environment key → session key; mô tả context và quyền của từng tầng.
- Không lấy PRK trực tiếp làm AES key chỉ vì chiều dài là 32 byte. Mặc dù cả hai có thể dài 32 byte, chúng có **vai trò khác nhau trong phân tích bảo mật**.

Với HSM hoặc provider không cho trích xuất, `addIKM(SecretKey)` và `expandOnly(SecretKey,...)` hỗ trợ mô hình key handles, **nhưng chỉ provider tương thích mới thực hiện được**. `SecretKey.getEncoded()` có thể trả `null` đối với khóa không xuất được; tránh dùng nó làm cách “ép” lấy raw key.

Nguồn: [`HKDFParameterSpec` Java 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/javax/crypto/spec/HKDFParameterSpec.html), [`SecretKey` Java 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/javax/crypto/SecretKey.html).

## 9. Ranh giới sử dụng khóa sau `deriveKey`

Dẫn xuất thành công chỉ là **điểm bắt đầu** của key usage. Sau đó ứng dụng phải ràng buộc thuật toán, mục đích, thời hạn, nơi được dùng và chính sách hủy.

### 9.1. Ma trận trách nhiệm

| Khóa/secret | Chủ thể được sử dụng | Không được dùng cho | Chính sách vòng đời |
| --- | --- | --- | --- |
| **IKM/root** | KDF service hoặc KMS/HSM được phân quyền | Mã hóa payload trực tiếp, log/telemetry | Rotation theo root; hạn chế blast radius |
| **PRK** | Key scheduler nội bộ | Gửi qua API công khai hoặc dùng làm application key | Sống càng ngắn càng tốt; bảo vệ như root |
| **AES send key** | Encoder của chiều **send** | Decoder chiều khác nếu protocol đã tách, HMAC tokens | Theo session/epoch, nonce không trùng |
| **AES receive key** | Decoder của chiều **receive** | Tái dùng bừa cho encryption khác | Theo session/epoch, xác minh context |
| **HMAC token key** | Thành phần MAC/verify được cấp quyền | AES encryption hoặc mục đích signing khác | Rotation + xử lý token hết hạn |
| **Salt/info/version** | Metadata giao thức có kiểm soát toàn vẹn | Được coi là bí mật bảo vệ root | Lưu/trao đổi đủ để khôi phục đúng derivation |

Một key label **không tự là hệ thống ACL**. Nếu một process giữ cả root và mọi derived keys, nó vẫn có khả năng truy cập bí mật rộng. Cần phân tách theo service/tenant, quyền KMS, hạn chế logging và threat model phù hợp.

### 9.2. AES-GCM: khóa khác nhau nhưng nonce cũng phải khác khi dùng cùng khóa

Ví dụ minh họa **sử dụng khóa AES đã dẫn xuất** cho một bản tin. `iv` được tạo **mới cho mỗi lần encrypt**, truyền kèm ciphertext và tag:

```java
import java.security.SecureRandom;
import javax.crypto.Cipher;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

static byte[][] encryptRecord(SecretKey aesKey, byte[] plaintext, byte[] aad)
        throws Exception {
    byte[] iv = new byte[12];         // 96-bit GCM nonce.
    new SecureRandom().nextBytes(iv); // Phải bảo đảm không lặp dưới cùng key.

    Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
    cipher.init(Cipher.ENCRYPT_MODE, aesKey, new GCMParameterSpec(128, iv));
    cipher.updateAAD(aad);
    byte[] ciphertextAndTag = cipher.doFinal(plaintext);

    return new byte[][] {iv, ciphertextAndTag};
}
```

Đặt phương thức trong một class. `aad` là dữ liệu **xác thực nhưng không mã hóa** (ví dụ record type hoặc headers), phải được cung cấp giống nhau khi giải mã. Đoạn code dùng random 96-bit nonce để minh họa; ở hệ thống khối lượng lớn cần **một nonce strategy theo protocol** (ví dụ counter với quản lý trạng thái bền vững), kiểm tra giới hạn số bản tin/khóa và rotation để giảm xác suất trùng lặp.

**Tuyệt đối không tái sử dụng cùng nonce với cùng key AES-GCM**: việc này làm suy yếu nghiêm trọng bảo mật, kể cả khi IKM/salt/info đã được quản lý đúng. `salt` HKDF không thay IV; `info` HKDF không thay AAD; `deriveKey("AES",...)` không tự chọn mode, IV hoặc nonce.

## 10. Provider, key handle và thao tác với bytes nhạy cảm

JCA/JCE có mô hình **provider**. Javadoc `KDF` ghi:

- Nếu không chỉ định provider khi `KDF.getInstance(...)`, JVM có thể **trì hoãn lựa chọn provider** cho đến `deriveKey` hoặc `deriveData` để hỗ trợ loại IKM hiện có, đặc biệt khóa ở phần cứng.
- Gọi `getProviderName()` hoặc `getParameters()` **trước khi derive** có thể khiến provider được chọn sớm và sau đó **không xử lý được non-extractable key**.
- Một khi provider đã được chọn, nó không được tự đổi sang provider khác.
- `KDF` object không mặc định thread-safe; xử lý concurrency theo Javadoc/provider.

### 10.1. Khi nào dùng `deriveKey` và `deriveData`?

| API | Đầu ra | Khuyến nghị |
| --- | --- | --- |
| `kdf.deriveKey("AES", spec)` | `SecretKey` gắn với thuật toán `AES` | **Ưu tiên** khi đối tượng kế tiếp là `Cipher` |
| `kdf.deriveKey("HmacSHA256", spec)` | `SecretKey` cho `Mac` | Phù hợp cho khóa MAC |
| `kdf.deriveData(spec)` | `byte[]` raw output | Chỉ khi protocol hoặc API đích **bắt buộc bytes** và đã có chính sách xử lý raw secrets |

`deriveData` có thể ném `UnsupportedOperationException` nếu derived keying material không thể trích xuất. Đây **không phải lỗi cần khắc phục bằng cách vô hiệu hóa HSM security**. Kiến trúc nên giữ key handle trong provider khi khả thi.

**Kiểm tra output algorithm** không đồng nghĩa kiểm tra access policy hoặc key length. Hãy xác minh thuật toán, key size, provider capabilities, quyền sử dụng và giao thức. Các tên HKDF chuẩn theo Java Security Standard Names gồm **`HKDF-SHA256`, `HKDF-SHA384`, `HKDF-SHA512`**. Nhà cung cấp có thể hỗ trợ thêm thuật toán khác; đừng hard-code suy luận rằng mọi provider đều có đủ chúng.

### 10.2. Xóa và logging

- Không in `SecretKey.getEncoded()`, base64/hex key bytes, `PRK` hoặc IKM vào logs, exceptions, crash reports, audit payloads hay tracing.
- `Arrays.fill` có thể xóa bản sao raw `byte[]` do code sở hữu, nhưng **không bảo đảm xóa bản sao bên trong các provider/object immutable hoặc heap dumps đã tạo**.
- Không dựa vào việc GC thu hồi object làm bằng chứng bí mật bị xóa ngay lập tức.
- Dùng TLS để bảo vệ trao đổi metadata/bản tin, HSM/KMS cho root when possible, quản lý quyền file, core dumps, heap dumps và incident response.
- Với secret key không thể encode, đừng suy từ `getEncoded()==null` rằng “không thể bị lộ”: lộ quyền dùng handle cũng có thể cho phép thao tác mật mã trái phép.

Nguồn: [`KDF` Javadoc Java 27 — Delayed Provider Selection](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/javax/crypto/KDF.html), [Oracle JDK 27 Security Provider Documentation](https://docs.oracle.com/en/java/javase/27/security/oracle-providers.html).

## 11. Test vector RFC 5869: xác minh cấu hình và kết quả thay vì chỉ “chạy được”

Các phép thử cần phân biệt **tính đúng mật mã** khỏi chính sách quyền dùng khóa. RFC 5869 Appendix A có **test vectors chính thức**. Ví dụ *Test Case 1* sử dụng HMAC-SHA256:

- IKM: 22 byte `0b`.
- Salt: `00 01 02 03 04 05 06 07 08 09 0a 0b 0c`.
- Info: `f0 f1 f2 f3 f4 f5 f6 f7 f8 f9`.
- Output length `L = 42 byte`.
- Kết quả OKM được công bố trong RFC.

Tạo `HkdfRfc5869Test.java`:

```java
import java.security.MessageDigest;
import java.util.Arrays;
import java.util.HexFormat;
import javax.crypto.KDF;
import javax.crypto.spec.HKDFParameterSpec;

public final class HkdfRfc5869Test {
    public static void main(String[] args) throws Exception {
        byte[] ikm = new byte[22];
        Arrays.fill(ikm, (byte) 0x0b);

        byte[] salt = HexFormat.of().parseHex(
                "000102030405060708090a0b0c");
        byte[] info = HexFormat.of().parseHex(
                "f0f1f2f3f4f5f6f7f8f9");

        byte[] expected = HexFormat.of().parseHex(
                "3cb25f25faacd57a90434f64d0362f2a"
              + "2d2d0a90cf1a5a4c5db02d56ecc4c5bf"
              + "34007208d5b887185865");

        byte[] actual = KDF.getInstance("HKDF-SHA256").deriveData(
                HKDFParameterSpec.ofExtract()
                        .addIKM(ikm)
                        .addSalt(salt)
                        .thenExpand(info, 42));

        if (!MessageDigest.isEqual(actual, expected)) {
            throw new AssertionError("RFC 5869 test vector mismatch");
        }
        System.out.println("RFC 5869 HKDF-SHA256 Test Case 1: PASS");

        Arrays.fill(ikm, (byte) 0);
        Arrays.fill(actual, (byte) 0);
    }
}
```

```text
javac --release 25 HkdfRfc5869Test.java
java HkdfRfc5869Test
```

Các byte ở đây là **vector kiểm thử công khai**, không phải khóa thật. `MessageDigest.isEqual` tránh dùng so sánh từng byte tự viết phụ thuộc vào vị trí byte khác đầu tiên, nhưng **không vì vậy mà toàn bộ ứng dụng trở nên chống side-channel**. Một phép thử qua RFC chỉ xác minh thuật toán/ví dụ trên provider hiện tại, chưa thay thế kiểm tra phân quyền, lifecycle, nonce và handshake authentication.

### 11.1. Test domain separation và tính xác định

Dùng **IKM/salt cố định chỉ trong test** để xác nhận:

1. **Cùng IKM, salt, info, length** → cùng output (HKDF là deterministic).
2. **Thay info** → output khác với xác suất áp đảo; xác định label cho từng role/hướng.
3. **Thay salt** → output khác với xác suất áp đảo; xác nhận cả hai bên dùng salt đúng.
4. **Thay IKM** → output khác; không tự coi thay IKM là identity authentication.
5. **Thay length** → kích cỡ output đúng. Đối với các độ dài đầu ra khác nhau, phần đầu output HKDF-Expand có thể trùng vì HKDF output là dãy byte được mở rộng; **không lấy thay length làm phương pháp domain separation**.
6. **Chọn length = 0 hoặc lớn hơn giới hạn** → thất bại theo hợp đồng API/provider.
7. **Không có salt** → nếu protocol cho phép, so với RFC zero-salt semantics, không mong provider tự sinh ngẫu nhiên.
8. **Không có info** → có ngữ nghĩa empty info; tránh vô tình quên labels trong đường sản xuất.

## 12. Rotation, persistence, key IDs và khôi phục dữ liệu

KDF là hàm xác định theo input, nên nếu ứng dụng cần giải mã dữ liệu đã lưu sau nhiều tháng, cần có đủ **metadata để xác định đúng root key và các tham số đã dùng**.

Ví dụ record metadata **không chứa raw secret**:

```json
{
  "keyScheduleVersion": 3,
  "masterKeyId": "kms-key-2026-q4",
  "purpose": "record-aes-256-gcm",
  "keyEpoch": 42,
  "hkdfAlgorithm": "HKDF-SHA256",
  "hkdfSaltBase64": "<public-salt-value>",
  "contextEncoding": "length-prefixed-v1",
  "nonceBase64": "<gcm-nonce>",
  "ciphertextBase64": "<ciphertext-and-tag>"
}
```

Các trường trong JSON là **mẫu cấu trúc**, không phải giá trị thật. `nonceBase64` và `hkdfSaltBase64` **khác vai trò**. Metadata này có thể không bí mật nhưng cần **xác thực toàn vẹn hoặc được ràng buộc vào ciphertext/AAD** theo protocol để chống tráo đổi ngữ cảnh.

### 12.1. Khi đổi master key

- Khóa cũ không tự bị thay bằng khóa mới chỉ vì đã tăng `keyEpoch`. Tất cả derived keys phụ thuộc IKM và tham số của **root thực tế**.
- Với dữ liệu mã hóa lưu lâu dài, giữ key version/id và khả năng decrypt có kiểm soát cho dữ liệu cũ, hoặc **reencrypt** theo kế hoạch. Không xóa root cũ trước khi chuyển dữ liệu hoặc hết thời hạn lưu giữ.
- Với khóa phiên ephemeral, kết thúc phiên, đóng key handles và xóa best-effort buffers. Theo dõi session/epoch để hai bên không vô tình dùng khác key schedule.
- Nếu root bị lộ, mọi khóa con của root trong nhiều contexts có thể phải thay: **`info` không hạn chế quyền của người biết root**. Theo dõi blast radius bằng KMS key IDs, service boundaries và incident response.

### 12.2. Lựa chọn bảo mật theo tenant/env

Một `tenantId` hoặc `environment` trong `info` giúp **phân biệt key derivation contexts**, nhưng **không phải bảo vệ tenant thật sự** nếu cùng service vẫn giữ root. Khi cần isolation đáng tin cậy, dùng các root keys/KMS policies theo trust domain, không chỉ đặt tenantId thành một nhãn public.

Thực hành tốt: mỗi consumer chỉ nhận **derived key cho vai trò được phép**, không được nhận PRK/IKM. Một hệ thống khó bị compromise hơn khi **quyền phát sinh khóa và quyền sử dụng khóa** được tách bằng service boundary, provider/HSM và audit.

## 13. Kiểm tra điều kiện triển khai với Java 25–27

### Build và runtime

- **Maven/Gradle:** dùng JDK compiler/toolchain **25 trở lên** cho `javax.crypto.KDF` chuẩn; nếu nhắm Java 25, đặt `--release 25` trong compiler. **Không** bật preview chỉ vì KDF.
- **JPMS:** `KDF` nằm trong **`java.base`**, không phải incubator module; không cần `--add-modules` riêng. Nếu ứng dụng module đã đọc `java.base` thì có thể import `javax.crypto.KDF`.
- **Provider:** `KDF.getInstance("HKDF-SHA256")` có thể ném `NoSuchAlgorithmException` nếu runtime/security policy/provider không hỗ trợ. Khi dùng HSM/PKCS#11 hoặc provider tùy chỉnh, test non-extractable key thực.
- **Concurrency:** không chia sẻ `KDF` và `HKDFParameterSpec.Builder` trên nhiều luồng nếu không có hợp đồng thread-safety; dùng instance/builder theo request hoặc đồng bộ.
- **Java 24 preview:** nếu còn công cụ mã cũ, compile/test trên đúng JDK 24 và lập kế hoạch nâng sang Java 25+; không phát hành binary preview 24 rồi kỳ vọng Java 27 nạp được.

### Quan sát và xử lý lỗi

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| `cannot find symbol KDF` khi compile JDK 21 | KDF API chuẩn chỉ từ Java 25 | Nâng toolchain/runtime hoặc dùng thư viện phù hợp JDK cũ |
| Java 24 báo preview disabled | Quên `--enable-preview` trên **JDK 24** | Nếu có thể, nâng Java 25+, không cần flag |
| Java 27 từ chối class-file preview Java 24 | Preview binary gắn với release 24 | Biên dịch lại source trên JDK 25+ |
| `NoSuchAlgorithmException` | Algorithm/provider chưa hỗ trợ hoặc tên không hợp lệ | Kiểm tra HKDF standard names, chính sách provider |
| `InvalidAlgorithmParameterException` | Dữ liệu HKDF sai length, dạng spec hoặc provider không hỗ trợ key | Validate IKM/salt/L, provider và key format |
| `UnsupportedOperationException` ở `deriveData` | Keying material không được phép xuất raw | Ưu tiên `deriveKey`, dùng provider/HSM phù hợp |
| Hai bên dẫn xuất khác khóa | Khác salt, info encoding, IKM, thuật toán hoặc length | Log **metadata không bí mật**, so version/canonical encoding, không log secret |
| Encrypt/Decrypt AES-GCM lỗi tag | Sai key/nonce/AAD hoặc ciphertext bị sửa | So metadata có xác thực, tách các nguyên nhân; không retry bừa với reused nonce |
| Nhiều consumer có cùng derived key bất ngờ | Reuse info/epoch/salt/IKM hoặc collision khi tự ghép labels | Versioned domain separation, length-prefix encoding và tests |
| Client có thể giải mã bản tin của tenant khác | Nhầm cryptographic separation với authorization | Tách KMS root/ACL và kiểm soát tenant identity trong giao thức |
| Khóa lộ qua log/heap dump | Raw secret được convert sang String/hex hoặc export | Loại bỏ logging, xử lý secret lifecycle, rotate key |
| Cùng instance `KDF` bị dùng giữa nhiều threads | API không bảo đảm thread-safe | Không chia sẻ hoặc có khóa đồng bộ theo provider docs |

**Không đưa salt/IKM/PRK/OKM vào logs để “debug mismatches”.** Đối chiếu **hash of public metadata, key IDs, version numbers và algorithm names**; nếu cần kiểm tra hai đầu có cùng khóa, thiết kế một giao thức xác minh chứng thực bằng key (challenge/response hoặc encrypted test message) thay vì gửi key bytes.

## 14. Checklist thiết kế khóa cho dự án mới

- [ ] Xác nhận **Java 24 JEP 478 preview** và **Java 25 JEP 510 final**; production mới dùng API chuẩn với JDK đang được hỗ trợ.
- [ ] IKM đến từ **nguồn đủ entropy**; không dùng timestamp, account ID, UUID hoặc password yếu làm master secret HKDF.
- [ ] Có owner rõ ràng cho IKM/PRK, storage/KMS policy, key lifecycle và rotation.
- [ ] Nếu IKM là key handle HSM, dùng `addIKM(SecretKey)` theo provider hỗ trợ; tránh `getEncoded`/raw export.
- [ ] Salt được sinh hoặc lấy theo protocol, độc lập với IKM, độ dài/hình thức rõ ràng và được lưu nếu cần derive lại.
- [ ] Không nhầm HKDF salt với **password salt** hoặc **AEAD nonce**.
- [ ] `info` chứa **tên domain/protocol, version, purpose, direction, key epoch/tenant scope nếu cần**, mã hóa canonically, không ghép các chuỗi không có boundaries.
- [ ] Mỗi **crypto role** có label khác nhau (send vs receive, AES vs HMAC, token vs storage).
- [ ] Không lấy **độ dài output** hoặc thuật toán string `"AES"` làm phương pháp tách domain duy nhất.
- [ ] Dùng đúng output length, chẳng hạn 32 byte cho AES-256, tuân thủ `L ≤ 255 × HashLen`.
- [ ] Ưu tiên `deriveKey`/`SecretKey`; `deriveData` chỉ khi bắt buộc và có chính sách xử lý bytes.
- [ ] Không lưu/xuất PRK, IKM hoặc derived keys vào logs/metrics/exception message; clear raw arrays best-effort.
- [ ] AES-GCM có **nonce strategy không trùng theo khóa**, AAD chính xác và authentication checks độc lập với HKDF.
- [ ] Xác thực peer/key agreement/KEM protocol: **HKDF không tự chống MITM**.
- [ ] Có test vector RFC 5869, test domain separation và test restore/rotation theo đúng key schedule version.
- [ ] Kiểm tra provider/cipher/key formats trên JDK thật, kể cả trường hợp key handle non-extractable.
- [ ] Không chia sẻ `KDF`/builder qua virtual threads không có đồng bộ; quản lý scope của secrets.
- [ ] Khi root lộ, đánh giá phạm vi ảnh hưởng **tất cả derived keys** và quy trình rekey/re-encrypt.
- [ ] Với password storage, dùng cơ chế slow password hashing như Argon2id/scrypt/PBKDF2 theo chính sách, không dùng HKDF một bước.

## 15. Câu hỏi ôn tập

**1. Vì sao `salt` thường có thể lưu public, còn IKM phải bí mật?** Salt tăng chất lượng/độc lập của phép Extract nhưng không nhằm cung cấp entropy bí mật; IKM chứa secret entropy cốt lõi của key schedule.

**2. Vì sao thay `info` từ “send” thành “receive” có ích?** Hai key outputs được ràng buộc vào hai context khác nhau, giảm tái sử dụng khóa giữa hai hướng. Tuy vậy, vẫn phải thực thi quyền của mỗi hướng trong code/protocol.

**3. Có thể dùng cùng derived AES-GCM key với nhiều nonce không?** Có, nhưng **mỗi nonce phải không lặp theo cùng key**, với giới hạn lượng dữ liệu và cơ chế rotation của AEAD. HKDF salt không thay quy tắc này.

**4. Một master secret rò rỉ nhưng các `info` labels không rò rỉ; có coi các child keys an toàn không?** Không. `info` thường public và không được dùng làm biện pháp thay thế bảo vệ root; phải đánh giá compromise và rotate theo scope.

**5. `deriveKey("AES", ...thenExpand(info, 32))` tạo AES-256 hay HKDF-SHA256 key?** KDF sử dụng **HKDF-SHA256** để tạo **32 byte output**, rồi trả `SecretKey` mang thuật toán **AES** (256 bit). Hai tên mô tả hai tầng khác nhau.

**6. Nếu hai bên dùng cùng IKM/salt nhưng info encoding khác một byte, liệu derive được cùng khóa?** Không theo tính xác định của HKDF. Phải chuẩn hóa protocol, charset, byte order, field boundaries và version.

**7. Vì sao không đưa password người dùng vào HKDF rồi lưu output làm password hash?** HKDF quá nhanh, không cung cấp work factor/memory-hardness để chống thử password offline. Cần một password hashing algorithm chuyên biệt.

**8. Khi provider trả `getEncoded()==null`, có nên đổi sang provider khác để lấy raw bytes?** Không mặc định. Đây có thể là ranh giới an toàn của HSM; thiết kế nên làm việc với `SecretKey` handles và quyền sử dụng phù hợp.

**9. Nếu `deriveData` trả bytes thành công, đã đủ để bảo vệ khóa chưa?** Chưa. Bytes được tạo trong heap và có thể bị copy/log/export; cần lifecycle/ACL/zeroization best-effort và monitoring.

**10. Java 27 cần `--enable-preview` cho `javax.crypto.KDF` không?** Không. KDF API đã final từ **Java 25**; preview flag chỉ liên quan Java 24 giai đoạn trước.

## Nguồn tham khảo chính thức

1. [JEP 478 — Key Derivation Function API (Preview)](https://openjdk.org/jeps/478): mốc **Java 24** preview.
2. [JEP 510 — Key Derivation Function API](https://openjdk.org/jeps/510): chính thức hóa API trong **Java 25**.
3. [Inside Java — JDK 25 Security Enhancements](https://inside.java/2025/09/24/jdk25-security-enhancements/): xác nhận final, không đổi API từ preview, HKDF trong JDK.
4. [Oracle Javadoc Java 27 — `javax.crypto.KDF`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/javax/crypto/KDF.html): `deriveKey`/`deriveData`, concurrency và delayed provider selection.
5. [Oracle Javadoc Java 27 — `HKDFParameterSpec`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/javax/crypto/spec/HKDFParameterSpec.html) và [`HKDFParameterSpec.Builder`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/javax/crypto/spec/HKDFParameterSpec.Builder.html): IKM/salt theo nhiều phần, extract/expand và giới hạn output.
6. [RFC 5869 — HMAC-based Extract-and-Expand KDF](https://www.rfc-editor.org/rfc/rfc5869): định nghĩa HKDF, vai trò salt/info, test vectors Appendix A.
7. [Oracle JDK 27 — JCA Reference Guide, KDF](https://docs.oracle.com/en/java/javase/27/security/java-cryptography-architecture-jca-reference-guide.html): API usage, HKDF và providers.
8. [Oracle JDK 27 — Providers Documentation](https://docs.oracle.com/en/java/javase/27/security/oracle-providers.html): HKDF-SHA256/SHA384/SHA512 và provider support.
9. [Oracle Java Security Standard Algorithm Names](https://docs.oracle.com/en/java/javase/27/docs/specs/security/standard-names.html): tên KDF, SecretKey và cipher được tiêu chuẩn hóa.
10. [Oracle Java 27 — `SecretKey`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/javax/crypto/SecretKey.html): key handles và khả năng `getEncoded` trả `null`.
11. [OWASP — Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): phân biệt password hashing chuyên dụng với HKDF.
12. [NIST SP 800-38D — GCM/GMAC](https://csrc.nist.gov/pubs/sp/800/38/d/final): yêu cầu bảo mật nonce/IV khi dùng khóa AES-GCM sau dẫn xuất.

> **Ghi nhớ:** Trong HKDF, **IKM là bí mật**, **salt thường không bí mật nhưng phải tuân thủ giao thức**, còn **info ràng buộc mục đích và ngữ cảnh của khóa con**. Hãy tách rõ **Extract → PRK → Expand**, giới hạn quyền tiếp cận PRK/derived keys, dùng labels có version và encoding không mơ hồ, rồi kiểm tra nonce/AEAD, authentication và lifecycle ở nơi sử dụng khóa. Với ứng dụng mới, dùng **KDF API chuẩn từ Java 25 trở lên**, không gắn các flag preview Java 24 vào hướng dẫn sản xuất hiện hành.
