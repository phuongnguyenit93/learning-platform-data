# Phát hiện sử dụng mật mã, số ngẫu nhiên và dữ liệu nhạy cảm không an toàn

## Mục tiêu bài học

Trong ứng dụng **Java và Spring**, một lỗi bảo mật có thể nằm ở một dòng mã nhỏ: dùng chế độ mã hóa không bảo vệ tính toàn vẹn, tái sử dụng nonce, tạo mã đặt lại mật khẩu bằng bộ sinh số có thể dự đoán, lưu mật khẩu bằng hàm băm quá nhanh hoặc ghi token truy cập vào log. Những lỗi này không nhất thiết gây lỗi biên dịch, lỗi HTTP hay thất bại ở unit test. Chúng thường chỉ lộ ra khi xem **ngữ nghĩa bảo mật của API**, **nguồn dữ liệu**, **luồng sử dụng** và **quy trình quản lý khóa/bí mật**.

Trong module **DEVSECOPS_SAST_DAST**, người học phân biệt **SAST** (phân tích mã không cần chạy ứng dụng theo luồng thực tế) với **DAST** (kiểm tra ứng dụng đang chạy), lựa chọn kỹ thuật phù hợp, đọc và xác minh cảnh báo, xử lý false positive, rồi đưa **Semgrep**, **CodeQL** và **ZAP** vào CI/CD. Bài này tập trung vào cách dùng SAST để **phát hiện và xác minh** việc sử dụng mật mã, số ngẫu nhiên và dữ liệu nhạy cảm không an toàn trong Java/Spring; kiểm thử động chỉ đóng vai trò bổ sung khi có phạm vi và quyền phù hợp.

Sau bài học, bạn có thể:

1. Nhận diện dấu hiệu sử dụng **thuật toán, mode và tham số mật mã** không phù hợp với mục tiêu bảo mật.
2. Phân biệt **Random/ThreadLocalRandom/Math.random** với **SecureRandom** theo mục đích sử dụng, và nhận ra rủi ro token, OTP, nonce dự đoán được hoặc bị tái sử dụng.
3. Tìm các đường rò rỉ **mật khẩu, token, khóa, thông tin cá nhân** qua mã nguồn, cấu hình, response, log và trace trong Spring.
4. Đọc cảnh báo từ Semgrep/CodeQL, xác minh ngữ cảnh, phân biệt TP/FP và khoảng trống phân tích.
5. Viết rule/fixture kiểm thử và thiết kế quality gate CI/CD mà không đánh đồng **0 finding** với **an toàn tuyệt đối**.

> Các ví dụ chỉ dùng lớp, URL, tài khoản và giá trị giả. Không đưa khóa thật, mật khẩu thật, dữ liệu khách hàng hoặc bản sao log nhạy cảm vào bài thực hành hay báo cáo.

## 1. Phân loại mục tiêu bảo mật trước khi chọn rule

Không có một hàm “mật mã an toàn” cho tất cả tình huống. Đầu tiên phải xác định ứng dụng muốn bảo vệ **điều gì và trước ai**.

| Mục đích | Ví dụ trong Java/Spring | Tính chất cần bảo đảm | Cách làm thường gây rủi ro |
| --- | --- | --- | --- |
| **Mã hóa dữ liệu** | Bảo vệ nội dung tài liệu hoặc thông tin lưu trữ | Bí mật; thường còn cần tính toàn vẹn và xác thực | AES/ECB, tự thiết kế mode, GCM dùng nonce lặp, khóa nhúng trong mã |
| **Lưu mật khẩu người dùng** | Spring Security `PasswordEncoder` | Khó thử đoán ngoại tuyến; salt và chi phí tính toán phù hợp | Plaintext, MD5/SHA-1 hoặc SHA-256 đơn thuần cho mật khẩu |
| **Token bảo mật** | Password reset, phiên, API credential | Khó dự đoán, đủ entropy, có thời hạn và quyền phù hợp | `new Random()`, `Math.random()`, thời gian hệ thống làm seed |
| **Mã OTP** | Xác minh hành động nhạy cảm | Không dự đoán được; hạn dùng, giới hạn thử, chống phát lại | PRNG thường, không rate limit, không hết hạn |
| **Nonce/IV** | AES-GCM | Không tái sử dụng nonce với cùng khóa; đúng định dạng và độ dài | Hằng byte, seed cố định, bộ đếm không được quản lý đúng |
| **Kiểm tra tính toàn vẹn/xác thực** | Chữ ký số, HMAC, AEAD tag | Ngăn sửa đổi và xác thực nguồn theo mô hình tin cậy | Dùng checksum không có khóa thay cho MAC |
| **Xử lý dữ liệu nhạy cảm** | Controller, DTO, logger, actuator, trace | Giới hạn thu thập, tiết lộ, lưu giữ và truy cập | Ghi bearer token, mật khẩu, cookie vào log hoặc response |

Một đoạn `MessageDigest.getInstance("SHA-256")` có thể hoàn toàn hợp lý để tính checksum không dùng làm ranh giới bảo mật, nhưng **không phải giải pháp lưu mật khẩu người dùng**. Ngược lại, `SecureRandom` đúng loại vẫn không bảo đảm một OTP an toàn nếu ứng dụng cho thử không giới hạn hoặc để token có hiệu lực vô thời hạn.

### 1.1. Tách API nguy hiểm khỏi cách sử dụng nguy hiểm

SAST có thể phát hiện chuỗi thuật toán và lời gọi API rất tốt, nhưng kết luận cuối cùng phải xét:

- **Dữ liệu**: mật khẩu, khóa, thông tin thanh toán, nội dung bí mật hay dữ liệu không nhạy cảm?
- **Vai trò của dữ liệu**: giá trị băm dùng để lưu mật khẩu, nhận diện tệp trùng hay ký xác thực?
- **Đối tượng đe dọa**: kẻ xem database, người đọc log, kẻ có thể chỉnh ciphertext, hay người đoán token?
- **Vòng đời khóa/nonce**: tạo, lưu, phân phối, thay, thu hồi và cách bảo đảm không tái sử dụng.
- **Ngữ cảnh chạy**: production, test fixture, mã mẫu không được triển khai hay nhánh có thể truy cập.

Quy tắc chỉ khớp một API có thể là **tín hiệu điều tra** chứ chưa chứng minh kẻ tấn công khai thác được. Tuy vậy, đừng gắn nhãn false positive chỉ vì “chưa tái hiện” trong DAST: nhiều lỗi mật mã không biểu hiện thành một HTTP response dễ quan sát.

## 2. Nhận diện thuật toán và chế độ mã hóa không phù hợp

Java Cryptography Architecture/JCE cung cấp các API như `Cipher`, `MessageDigest`, `Mac`, `Signature` và `KeyGenerator`. Quy tắc SAST thường bắt đầu ở các lời gọi `getInstance(...)` rồi lần theo cấu hình/luồng dữ liệu.

### 2.1. Những dấu hiệu cần đánh giá

| Dấu hiệu trong mã | Vấn đề cần xem xét | Lưu ý khi phân loại |
| --- | --- | --- |
| `Cipher.getInstance("DES/...")` hoặc `"DESede/..."` | Thuật toán khối cũ và giới hạn thiết kế, không nên chọn cho hệ thống mới | Xác minh có thực sự dùng để bảo vệ dữ liệu hay chỉ đọc dữ liệu legacy |
| `Cipher.getInstance("RC4")` | Stream cipher cũ với điểm yếu đã biết | Ưu tiên loại bỏ trong hệ thống mới |
| `Cipher.getInstance("AES/ECB/PKCS5Padding")` | ECB tiết lộ mẫu khối giống nhau; không cung cấp xác thực | Cần xem dữ liệu, tần suất và lộ trình thay mode |
| `Cipher.getInstance("AES")` | Mode phụ thuộc provider/default; cách viết không chỉ rõ mode/padding | Xác định provider và transformation thực tế; dùng mode tường minh |
| `Cipher.getInstance("AES/CBC/PKCS5Padding")` | CBC không tự cung cấp xác thực thông điệp | CBC không mặc nhiên sai nếu có thiết kế encrypt-then-MAC đúng; cần xem toàn bộ giao thức |
| `Cipher.getInstance("AES/GCM/NoPadding")` | Mode AEAD tốt khi dùng đúng, nhưng có rủi ro nonce lặp, tag không hợp lý | Tên mode **không đủ** để xác nhận triển khai an toàn |
| `MessageDigest.getInstance("MD5")`, `"SHA-1"` | Hàm băm cũ yếu với các mục tiêu chống va chạm | Có thể là checksum phi bảo mật; xem mục đích trước khi kết luận |
| `MessageDigest.getInstance("SHA-256")` cho mật khẩu | Băm quá nhanh, không có cost thích nghi/salt theo scheme lưu mật khẩu | SHA-256 là primitive hữu ích cho mục tiêu khác; rủi ro nằm ở cách dùng |
| Thuật toán hoặc provider được xây từ biến cấu hình | SAST pattern chỉ khớp literal có thể bỏ sót | Cần xem nguồn cấu hình và giá trị runtime được phép |

**Không tự chế thuật toán hay kết hợp primitive không có thiết kế được kiểm chứng.** Với dữ liệu mới, ưu tiên thư viện tin cậy và thiết kế AEAD phù hợp chính sách; với dữ liệu cũ, lập kế hoạch chuyển đổi định dạng, quản lý khóa và khả năng giải mã tương thích.

### 2.2. Ví dụ Java: AES/ECB và AES/GCM

Ví dụ **không phù hợp** nếu dùng để mã hóa dữ liệu bí mật lặp lại:

~~~java
import javax.crypto.Cipher;
import javax.crypto.SecretKey;

class UnsafeEncryption {
    byte[] encrypt(SecretKey key, byte[] plaintext) throws Exception {
        Cipher cipher = Cipher.getInstance("AES/ECB/PKCS5Padding");
        cipher.init(Cipher.ENCRYPT_MODE, key);
        return cipher.doFinal(plaintext);
    }
}
~~~

ECB mã hóa các khối plaintext giống nhau thành ciphertext giống nhau khi dùng cùng khóa, có thể làm lộ cấu trúc dữ liệu; đồng thời không có tag xác thực để phát hiện sửa đổi. Thay mỗi chuỗi `"AES/ECB/..."` bằng `"AES/GCM/..."` **không tự đủ** nếu IV/nonce vẫn cố định hoặc khóa được quản lý sai.

Ví dụ **mẫu mã hóa AEAD** với AES-GCM và nonce mới cho mỗi lần mã hóa:

~~~java
import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import javax.crypto.Cipher;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

final class GcmEncryption {
    private static final int NONCE_BYTES = 12; // 96-bit nonce
    private static final int TAG_BITS = 128;
    private final SecureRandom random = new SecureRandom();

    // key đã được cấp và quản lý bởi cơ chế quản lý khóa phù hợp.
    byte[] encrypt(SecretKey key, byte[] plaintext)
            throws GeneralSecurityException {
        byte[] nonce = new byte[NONCE_BYTES];
        random.nextBytes(nonce);

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, key,
                new GCMParameterSpec(TAG_BITS, nonce));
        byte[] ciphertextAndTag = cipher.doFinal(plaintext);

        // Định dạng minh họa: nonce || ciphertext || tag.
        byte[] result = new byte[nonce.length + ciphertextAndTag.length];
        System.arraycopy(nonce, 0, result, 0, nonce.length);
        System.arraycopy(ciphertextAndTag, 0, result, nonce.length,
                ciphertextAndTag.length);
        return result;
    }
}
~~~

Điều kiện để ví dụ có ý nghĩa:

1. **Khóa bí mật** không xuất hiện trong mã nguồn, log hay tệp cấu hình công khai; quản lý bằng keystore/KMS/secret manager theo chính sách tổ chức.
2. **Nonce không được lặp lại với cùng khóa.** Sinh ngẫu nhiên 96 bit là cách phổ biến, nhưng cần kiểm soát số lần mã hóa dưới một khóa, nguy cơ va chạm và chính sách thay khóa; các hệ thống quy mô lớn có thể cần cơ chế phân bổ nonce phù hợp.
3. **GCM xác thực ciphertext**: khi giải mã, phải kiểm tra tag qua `doFinal` và **không chấp nhận plaintext** nếu kiểm tra thất bại. Khi có AAD, bên mã hóa và giải mã phải dùng cùng AAD.
4. **Định dạng dữ liệu** phải mang nonce và thông tin phiên bản/khóa cần thiết cho giải mã; nonce không cần bí mật nhưng phải được truyền/lưu đúng.
5. **Không tái sử dụng khóa tùy ý** giữa các mục đích, không tự giảm tag hoặc dùng nonce cố định để tạo kết quả “dễ so sánh”.

Đây là ví dụ lớp học về **một khía cạnh** của mã hóa; triển khai production còn cần chính sách quản lý khóa, giới hạn thông điệp, kiểm soát AAD, xử lý lỗi, migration và review chuyên môn.

### 2.3. Một lỗi AES-GCM rất dễ bị bỏ qua

~~~java
import javax.crypto.Cipher;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

class BrokenNonce {
    private static final byte[] FIXED_NONCE = new byte[12];

    byte[] encrypt(SecretKey key, byte[] message) throws Exception {
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, key,
                new GCMParameterSpec(128, FIXED_NONCE));
        return cipher.doFinal(message);
    }
}
~~~

Ví dụ này vẫn ghi **AES/GCM**, nhưng nonce cố định sẽ được dùng lại nếu gọi nhiều lần với cùng khóa. **Nonce reuse trong GCM là lỗi nghiêm trọng** có thể phá vỡ các tính chất bảo mật. Rule chỉ tìm `"AES/ECB"` sẽ không phát hiện ví dụ này; cần kiểm tra tham số đưa vào `GCMParameterSpec`, luồng tạo nonce và vòng đời khóa.

Không suy rằng mọi lời gọi `new byte[12]` là lỗi: một mảng 12 byte **sau đó được điền ngẫu nhiên** có thể là nonce hợp lệ. Rule chỉ thấy constructor mảng mà không theo dõi `random.nextBytes(nonce)` dễ tạo false positive.

## 3. Băm mật khẩu và hàm băm dữ liệu: không đánh đồng

### 3.1. Mẫu lưu mật khẩu không phù hợp

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;

class UnsafePasswordStorage {
    byte[] passwordDigest(String rawPassword) throws Exception {
        return MessageDigest.getInstance("SHA-256")
                .digest(rawPassword.getBytes(StandardCharsets.UTF_8));
    }
}
~~~

SHA-256 là một hàm băm mật mã được dùng hợp lệ trong nhiều hệ thống, nhưng **quá nhanh** để lưu mật khẩu trực tiếp. Một bên lấy được database có thể thử đoán mật khẩu với tốc độ cao; mã này không cung cấp cơ chế cost thích nghi và salt riêng theo phương án lưu mật khẩu.

**Không** khắc phục bằng cách tự chạy SHA-256 hàng nghìn lần theo một số vòng tùy ý hoặc dùng chung một salt cố định. Với mật khẩu người dùng, dùng **password-hashing scheme** được thiết kế cho mục đích này, có cấu hình cost theo khả năng hệ thống và chính sách bảo mật.

### 3.2. Mẫu dùng PasswordEncoder của Spring Security

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.crypto.factory.PasswordEncoderFactories;

@Configuration
class PasswordHashConfiguration {
    @Bean
    PasswordEncoder passwordEncoder() {
        return PasswordEncoderFactories.createDelegatingPasswordEncoder();
    }
}
~~~

Khi tạo tài khoản, ứng dụng dùng `passwordEncoder.encode(rawPassword)` để tạo giá trị lưu trữ; khi xác thực, dùng `passwordEncoder.matches(submittedPassword, storedHash)` thay vì băm lại rồi so chuỗi tùy ý. `DelegatingPasswordEncoder` cho phép định danh scheme trong chuỗi lưu, giúp quản lý/migration khi chính sách thay đổi.

Lựa chọn như **Argon2id, scrypt, bcrypt hoặc PBKDF2** phụ thuộc chính sách, thư viện hỗ trợ và mức chi phí có thể chấp nhận. Cấu hình mặc định của một phiên bản framework không tự động thỏa mọi yêu cầu bảo mật; phải xác minh scheme/cost đang dùng, vận hành migration và tránh log mật khẩu thô lẫn hash.

### 3.3. Khi MD5/SHA-1 xuất hiện trong mã

Một rule `MessageDigest.getInstance("MD5")` có thể đáng chú ý, nhưng cần biết:

- Nếu dùng làm **chữ ký, kiểm chứng chống sửa đổi của kẻ tấn công, chứng chỉ hoặc xác thực**, MD5/SHA-1 không phù hợp với nhiều mục tiêu chống va chạm hiện đại.
- Nếu dùng để đánh dấu tệp trùng trong một công việc **không mang tính đối kháng**, có thể chỉ là quyết định kỹ thuật cần xem lại, không nhất thiết là lỗ hổng khai thác.
- Nếu dùng làm **hash mật khẩu**, MD5 và cả SHA-256 đơn lẻ đều không phải phương án lưu mật khẩu phù hợp.
- Nếu dùng **HMAC**, phải đánh giá primitive, khóa, giao thức và mục tiêu; **hash không khóa** không tương đương MAC.

SAST nên giúp chỉ ra **vị trí và luồng sử dụng**, còn kết luận TP/FP và mức độ rủi ro phải dựa trên threat model. Không tự gắn “an toàn” cho một thuật toán chỉ vì tên có `SHA`.

## 4. Số ngẫu nhiên: “trông ngẫu nhiên” khác “khó dự đoán”

### 4.1. PRNG thông thường và CSPRNG

| API | Công dụng thường gặp | Dùng cho secret/token/nonce? |
| --- | --- | --- |
| `new java.util.Random()` | Mô phỏng, lấy mẫu, dữ liệu thử không nhạy cảm | **Không** nên dùng khi cần tính khó dự đoán trước kẻ tấn công |
| `ThreadLocalRandom.current()` | Random hiệu năng tốt giữa các thread cho tác vụ thông thường | **Không** phải nguồn random mật mã |
| `Math.random()` | Hành vi ngẫu nhiên không nhạy cảm | **Không** phù hợp sinh bí mật |
| `new SecureRandom()` | Bộ sinh số ngẫu nhiên mật mã của Java | **Phù hợp** khi dùng đúng, với entropy và thuật toán/provider hợp lệ |
| `UUID.randomUUID()` | UUID v4; triển khai JDK dùng PRNG mạnh về mật mã | Không nên **mặc nhiên** coi là yếu; đánh giá entropy, mục đích và vòng đời token theo hệ thống |

**Điều quan trọng:** không thể đánh giá an toàn chỉ qua tên kiểu dữ liệu. Một `SecureRandom` được dùng để tạo mã 4 chữ số với số lần thử không giới hạn vẫn tạo cơ hội đoán. Một UUID dùng làm **định danh đối tượng** không tự trở thành cơ chế phân quyền. Ngược lại, `UUID.randomUUID()` trong JDK không phải ví dụ mặc định của bộ sinh số dự đoán được.

### 4.2. Mẫu tạo token bằng Random không phù hợp

~~~java
import java.util.Random;

class UnsafeResetToken {
    String newResetCode() {
        // Chỉ minh họa lỗi: không dùng PRNG thông thường tạo mã bảo mật.
        int code = new Random().nextInt(1_000_000);
        return String.format("%06d", code);
    }
}
~~~

Mã chỉ có **một triệu khả năng** và dùng PRNG không thiết kế chống dự đoán; nếu thiếu rate limit, TTL, chống phát lại và liên kết với người dùng, rủi ro càng tăng. Không phải mọi mã OTP sáu chữ số đều không thể dùng; chúng chỉ phù hợp với **mô hình xác thực và kiểm soát online** được thiết kế đúng.

### 4.3. Mẫu tạo reset token có entropy cao

~~~java
import java.security.SecureRandom;
import java.util.Base64;

final class ResetTokenGenerator {
    private static final int TOKEN_BYTES = 32;
    private final SecureRandom random = new SecureRandom();

    String newToken() {
        byte[] bytes = new byte[TOKEN_BYTES];
        random.nextBytes(bytes);
        return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(bytes);
    }
}
~~~

Trong ví dụ, token gồm 32 byte ngẫu nhiên (256 bit trước khi mã hóa Base64URL), phù hợp với kiểu reset token khó đoán **nếu sử dụng và quản lý đúng**. Tuy nhiên, thiết kế ứng dụng còn cần:

- Thời hạn ngắn phù hợp, token **chỉ dùng một lần**, gắn với tài khoản và hành động cụ thể.
- Lưu giá trị dẫn xuất phù hợp để kiểm tra token thay vì giữ token thô không cần thiết; dùng so sánh an toàn khi có yêu cầu.
- Giới hạn tốc độ, chống lạm dụng, thu hồi khi sử dụng hoặc khi điều kiện bảo mật thay đổi.
- Tránh ghi token trong log, analytics, referrer hoặc response không cần thiết; kênh chuyển token phải an toàn.
- Kiểm soát khả năng khôi phục tài khoản và cảnh báo khi có hành vi bất thường.

SAST có thể bắt `new Random()` hoặc `Math.random()` đi vào hàm tạo token, nhưng không thể tự chứng minh **rate limiting, TTL hoặc chính sách sử dụng một lần** được thực thi đúng trong mọi đường chạy.

### 4.4. Seed, nonce và test tính lặp lại

Những mẫu đáng xem xét:

~~~java
import java.security.SecureRandom;
import java.util.Random;

class RandomPitfalls {
    int predictableCode() {
        return new Random(12345L).nextInt(1_000_000);
    }

    byte[] dangerousNonceForProduction() {
        // Dù tên là SecureRandom, seed cố định và thiết kế khởi tạo
        // phải được đánh giá; không dùng cách này để bảo đảm nonce mới.
        SecureRandom random = new SecureRandom();
        random.setSeed(12345L);
        byte[] nonce = new byte[12];
        random.nextBytes(nonce);
        return nonce;
    }
}
~~~

**Chú ý ngữ nghĩa Java:** `SecureRandom.setSeed(...)` trên một đối tượng đã khởi tạo **không nhất thiết đặt lại** trạng thái thành chuỗi hoàn toàn xác định; nhiều provider trộn seed thêm vào trạng thái hiện tại. Vì vậy một rule gắn nhãn “SecureRandom.setSeed cố định chắc chắn dự đoán được” có thể **kết luận quá mức**. Dấu hiệu này vẫn đáng review: tự can thiệp seed bằng giá trị thấp entropy không phải phương án nên dựa vào trong production. Đánh giá **provider, cách khởi tạo và nguồn entropy** cụ thể.

Trong **unit test**, một PRNG có seed cố định là cách hợp lệ để lặp lại kết quả khi dữ liệu không mang tính bảo mật. Không lấy fixture test làm bằng chứng production có lỗ hổng nếu không có đường chạy tới runtime thực tế.

## 5. Khóa mã hóa và secret hard-coded trong Java/Spring

Một đoạn mã dùng AES-GCM đúng vẫn có thể không an toàn nếu khóa được lưu trực tiếp trong repository, tái sử dụng giữa các môi trường hoặc lộ qua log.

### 5.1. Dấu hiệu cần tìm

| Dấu hiệu | Vấn đề | Phải xác minh thêm |
| --- | --- | --- |
| `new SecretKeySpec("...".getBytes(...), "AES")` | Khóa có thể nằm cố định trong source hoặc binary | Đây là secret thật, giá trị demo hay mã test? Có dùng trong production không? |
| `private static final String JWT_SECRET = "..."` | Bí mật ký token có thể bị lộ trong repository/artifact | Thuật toán ký, môi trường sử dụng, chính sách quản lý và xoay khóa |
| `application.yml` chứa password/key giá trị thật | Secret có thể đi vào Git, CI artifact và image | Repo có quyền truy cập ra sao? Bí mật có được quản lý bên ngoài không? |
| `Cipher.init(..., fixedKey, fixedNonce)` | Tái sử dụng khóa/nonce hoặc khóa yếu | Có lặp lại với cùng khóa không, ai cấp phát nonce, bao nhiêu thông điệp? |
| Ghi nguyên đối tượng `Properties` hoặc cấu hình | Có thể chứa key/password/token | Logging nào đang bật, masking có thực sự hiệu quả không? |

Ví dụ mã **không nên sử dụng** để bảo vệ dữ liệu thật:

~~~java
import java.nio.charset.StandardCharsets;
import javax.crypto.spec.SecretKeySpec;

class HardCodedKeyExample {
    SecretKeySpec key() {
        // Chuỗi hoàn toàn giả và chỉ minh họa lỗi nhúng khóa trong source.
        byte[] bytes = "EXAMPLE_ONLY_KEY".getBytes(StandardCharsets.UTF_8);
        return new SecretKeySpec(bytes, "AES");
    }
}
~~~

Giá trị mẫu không phải khóa có thể dùng trong production và **không được dùng để thực hành mã hóa dữ liệu thật**. Vấn đề là **bí mật không nên được đóng gói cố định trong mã/artefact**; với khóa AES còn phải đúng độ dài và được tạo/phân phối an toàn.

### 5.2. Cấp phát và dùng secret theo đúng vòng đời

Một thiết kế phù hợp thường:

1. Cấp khóa/secret bằng một hệ thống quản lý được tổ chức phê duyệt (KMS, HSM, keystore hoặc secret manager), không lấy giá trị từ một chuỗi có sẵn trong source.
2. Runner/service chỉ được cấp quyền đọc khóa cần thiết theo môi trường và tác vụ.
3. Không in khóa trong exception, debug, cấu hình diagnostic, trace hoặc báo cáo SAST.
4. Có chính sách xoay/thu hồi, định danh phiên bản khóa, backup/khôi phục theo yêu cầu nghiệp vụ.
5. Xem xét khả năng truy cập secret từ bộ nhớ, artifact, biến môi trường, volume và log; **đưa vào biến môi trường không tự giải quyết mọi nguy cơ rò rỉ**.

**Hard-coded key** và **hard-coded password** không phải lúc nào cũng cùng mức tác động; mức ưu tiên cần xét loại dữ liệu, môi trường, quyền truy cập source và đường khai thác. Tuy nhiên, nhãn `test` hoặc `demo` chỉ là lời khai; phải xác nhận bằng cấu trúc triển khai và luồng gọi.

## 6. Dữ liệu nhạy cảm trong controller, DTO, logger và trace

### 6.1. Nơi SAST nên tìm luồng lộ dữ liệu

Trong Spring, dữ liệu nhạy cảm có thể đến từ:

- `@RequestBody` chứa mật khẩu, mã OTP, thông tin tài khoản hoặc số nhận dạng.
- `HttpServletRequest.getHeader("Authorization")`, cookie và session.
- Token trả bởi bộ phận xác thực; private key hoặc access token đọc từ secret manager.
- Entity chứa `passwordHash`, `apiKey`, `refreshToken` hoặc dữ liệu cá nhân.
- Biến môi trường và cấu hình Spring như `@ConfigurationProperties`.

Các **sink** thường gặp:

- `log.info/debug/error(...)`, `System.out.println(...)` và phần gọi `toString()`.
- Exception chứa thông điệp/đối số chi tiết; hệ thống thu thập trace hoặc APM.
- HTTP response serialize cả entity có trường nhạy cảm.
- File xuất tạm, artifact CI, queue message, audit event hoặc cấu hình debug.

SAST data-flow có thể nối source với sink nhưng **không mặc nhiên hiểu mọi custom logger, DTO mapper, Lombok-generated method hoặc framework interceptor**. Cần mẫu kiểm thử đúng framework trong dự án.

### 6.2. Ví dụ log token không an toàn

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RestController;

@RestController
class UnsafeDiagnosticController {
    private static final Logger log =
            LoggerFactory.getLogger(UnsafeDiagnosticController.class);

    @GetMapping("/internal/diagnostic-example")
    String diagnostic(@RequestHeader("Authorization") String authorization) {
        log.info("Authorization header: {}", authorization); // Không an toàn.
        return "ok";
    }
}
~~~

Đây là **ví dụ cần phát hiện**, không phải endpoint nên triển khai. Bearer token có thể cho phép truy cập nếu bị lộ; log thường có phạm vi truy cập và thời gian lưu rộng hơn request.

Một cách giảm rủi ro là **không ghi** token hoặc request body nhạy cảm. Thay vào đó, log các thuộc tính vận hành cần thiết như **request ID, loại thao tác, status code, kết quả phân quyền đã tổng hợp**, không lưu thông tin xác thực thô:

~~~java
// Minh họa một dòng log không chứa token hoặc mật khẩu.
log.info("Password reset requested: requestId={}, outcome={}",
        requestId, outcome);
~~~

Đừng nhầm che vài ký tự đầu/cuối với an toàn tuyệt đối; với token ngắn, thông tin vẫn có thể nhạy cảm. Nếu cần điều tra bảo mật, dùng telemetry đã được phê duyệt, phân quyền và retention phù hợp.

### 6.3. DTO, Lombok và serialization

Một entity chứa `passwordHash` có thể bị lộ khi:

- Log nguyên entity: `log.debug("user={}", user)`.
- Lombok `@Data`/`@ToString` tự tạo chuỗi bao gồm field nhạy cảm tùy cấu hình.
- Controller trả entity trực tiếp và Jackson serialize trường không nên xuất hiện.
- Mapping sang DTO không giới hạn trường hoặc exception body chứa đối tượng đầu vào.

Biện pháp thường dùng:

1. **Tách DTO phản hồi** khỏi entity persistence; response chỉ gồm trường cần thiết, không có passwordHash, secret hoặc token nội bộ.
2. Với Lombok, cấu hình `@ToString.Exclude` hoặc chủ động định nghĩa `toString` không chứa dữ liệu nhạy cảm; lưu ý điều này **không bảo vệ mọi nơi serialize**.
3. Với Jackson, có thể dùng `@JsonIgnore`/view phù hợp, nhưng **không thay thế** thiết kế DTO và kiểm soát log.
4. Rà soát filter/interceptor ghi request/response body, chế độ debug của Spring Security, actuator/observability và tracing.
5. Áp dụng nguyên tắc **minimization**: chỉ thu thập điều cần cho mục đích đã nêu, giới hạn người xem và thời gian lưu.

Một cảnh báo “entity có trường `passwordHash`” chưa đủ để kết luận endpoint lộ trường đó; phải xem object mapper, DTO và đường response thực tế. Ngược lại, ẩn trường khỏi JSON không đảm bảo nó không đi vào log, metrics hoặc exception.

### 6.4. TLS và cấu hình bỏ qua xác minh chứng chỉ

Ngoài thuật toán mã hóa dữ liệu, SAST cần chú ý code tùy biến TLS làm mất xác minh danh tính server:

~~~java
import javax.net.ssl.HostnameVerifier;

class UnsafeTlsExample {
    HostnameVerifier permissiveVerifier() {
        // Sai cho kết nối production: chấp nhận mọi hostname.
        return (hostname, session) -> true;
    }
}
~~~

Các biến thể khác gồm `X509TrustManager` có `checkServerTrusted` không kiểm tra chứng chỉ hoặc cấu hình HTTP client tắt hostname verification. Một số trường hợp xảy ra trong fixture/localhost; cần kiểm tra đường sử dụng thực tế và trạng thái vận hành.

Với Spring HTTP client như `RestClient`, `WebClient` hoặc `RestTemplate`, cách phù hợp thường là **giữ xác minh TLS mặc định**, cấu hình truststore/CA được phê duyệt khi cần, không “chữa” lỗi chứng chỉ bằng cách chấp nhận mọi certificate/hostname. SAST giúp tìm bypass; DAST có thể kiểm tra kết nối và TLS **của endpoint đang chạy** trong phạm vi được phép.

## 7. Thiết kế quy tắc SAST cho Java/Spring

### 7.1. Bắt đầu từ phép kiểm cú pháp có tín hiệu rõ

Một quy tắc **Semgrep** đơn giản có thể bắt trường hợp transformation được ghi literal là AES/ECB:

~~~yaml
# rule minh họa cho Java, cần test với phiên bản Semgrep thực tế.
rules:
  - id: java-aes-ecb-transformation
    languages: [java]
    severity: ERROR
    message: "AES/ECB không bảo vệ cấu trúc và tính toàn vẹn dữ liệu; cần review."
    pattern-either:
      - pattern: Cipher.getInstance("AES/ECB/PKCS5Padding")
      - pattern: Cipher.getInstance("AES/ECB/NoPadding")
~~~

Rule có phạm vi rõ nhưng **hẹp**:

- Bắt lời gọi có literal được liệt kê; có thể không bắt `Cipher.getInstance(mode)` khi `mode` lấy từ cấu hình hoặc biến.
- Không bao phủ mọi chế độ ECB, mọi alias/import hay mọi provider theo ngữ nghĩa đầy đủ.
- Không tự đánh giá liệu code có chạy trong production, dữ liệu có nhạy cảm hay không.
- Không chứng minh mọi cách dùng `AES/GCM` là an toàn.

Một kết quả có thể yêu cầu **review** thay vì tự động khẳng định có thể khai thác. Những bộ quy tắc nhắm rủi ro cao cần xác định severity theo policy và đánh giá trên dữ liệu thật của dự án.

### 7.2. Fixture dương/âm cho rule

Với Semgrep, có thể tạo test fixture với chú thích kỳ vọng `ruleid` và `ok` cho rule ở trên:

~~~java
import javax.crypto.Cipher;

class CipherFixtures {
    void vulnerable() throws Exception {
        // ruleid: java-aes-ecb-transformation
        Cipher.getInstance("AES/ECB/PKCS5Padding");
    }

    void alsoVulnerable() throws Exception {
        // ruleid: java-aes-ecb-transformation
        Cipher.getInstance("AES/ECB/NoPadding");
    }

    void notThisPattern() throws Exception {
        // ok: java-aes-ecb-transformation
        Cipher.getInstance("AES/GCM/NoPadding");
    }
}
~~~

`ok` ở đây có nghĩa **“không được cảnh báo bởi rule AES/ECB này”**, **không có nghĩa** AES-GCM đã được cấu hình hoàn chỉnh an toàn. Một rule khác cần kiểm tra nonce, tag, khóa và key lifecycle.

Thêm mẫu biên:

~~~java
class TransformationFromConfig {
    void check(String transformation) throws Exception {
        // Cần phân tích nguồn giá trị transformation trước khi gắn nhãn.
        javax.crypto.Cipher.getInstance(transformation);
    }
}
~~~

Với `transformation` lấy từ config runtime, rule literal ở trên sẽ không biết chắc giá trị. Đây là **khoảng trống của rule**, không phải bằng chứng “đã được kiểm tra an toàn”.

### 7.3. Vì sao rule dùng một pattern thường chưa đủ?

| Phát hiện mong muốn | Pattern đơn giản | Cần thêm gì để tin vào kết quả? |
| --- | --- | --- |
| AES/ECB literal | Có thể bắt trực tiếp | Xác minh transformation, provider, dữ liệu và môi trường |
| GCM nonce cố định | Tìm mảng hằng hoặc `GCMParameterSpec` | Theo dõi biến nonce, sinh random, vòng đời khóa và khả năng lặp |
| Token từ `Random` | Bắt `new Random()` | Phân biệt token bảo mật với random cho UI/test, theo nguồn–sink |
| Mật khẩu bị băm SHA-256 trực tiếp | Bắt `MessageDigest` với SHA-256 | Xác minh dữ liệu là mật khẩu và đầu ra được lưu/xác thực thế nào |
| Khóa hard-coded | Tìm `SecretKeySpec` với literal | Kiểm tra source thật, môi trường, secret manager, false positive test |
| Header Authorization vào log | Tìm `log.info(... getHeader(...))` | Theo dõi qua biến, SLF4J wrapper, interceptor và sanitization |
| DTO lộ passwordHash | Tìm field nhạy cảm trong response | Hiểu mapper, Jackson, controller, serialization thực tế |
| TLS hostname verifier luôn đúng | Tìm lambda `(host, session) -> true` | Xác minh nó có được gắn vào HTTP client production hay không |

Không gom tất cả vào một rule khổng lồ chỉ dựa trên tên biến. Cần các rule có **mục đích, phạm vi, mức tin cậy và test suite riêng**, có thể kết hợp phân tích taint/data-flow khi động cơ lỗ hổng phụ thuộc đường truyền dữ liệu.

## 8. CodeQL: nhìn xuyên qua lớp helper và framework

**CodeQL** tạo cơ sở dữ liệu biểu diễn chương trình và chạy các truy vấn phân tích. Với Java/Spring, việc đánh giá crypto và sensitive data có thể đòi hiểu:

- Cách `Cipher.getInstance` được gọi qua **utility class** hoặc factory.
- Cách token/secret truyền qua controller, service, repository, logger hoặc client HTTP.
- Nguồn không tin cậy và sink nhạy cảm, kể cả custom wrapper.
- Mô hình hóa Spring annotations, framework libraries, Lombok/generated code và những module cần build.

Quy trình phù hợp:

1. Xác nhận **ngôn ngữ Java**, phiên bản CodeQL và bộ query bảo mật tương thích đã được cài.
2. Tạo database với **đúng commit và scope**, kiểm tra chế độ autobuild/manual/no-build thực tế được phiên bản ngôn ngữ hỗ trợ.
3. Xem build/extraction log và các module được xử lý; không coi database tạo thành công là đảm bảo bao phủ hoàn toàn.
4. Chạy bộ query thích hợp và triage dựa trên **vị trí, dòng dữ liệu, API, nguồn/sink và mô hình**.
5. Thêm custom query/model nếu thư viện nội bộ hoặc abstraction làm mất đường dữ liệu, kèm positive/negative fixtures và regression tests.

Ví dụ lệnh CLI dạng minh họa cho một repository **Java dùng Maven Wrapper** và bản CodeQL có chế độ manual build tương ứng:

~~~sh
# Chỉ trên mã và môi trường được phép; cần xác minh cú pháp theo phiên bản CLI.
codeql database create ./codeql-java-db \
  --language=java \
  --source-root=. \
  --command="./mvnw -B -DskipTests compile"

# Thay <reviewed-query-suite> bằng đường dẫn/định danh suite có thật
# trong phiên bản CodeQL và quy trình của dự án.
codeql database analyze ./codeql-java-db <reviewed-query-suite> \
  --format=sarif-latest --output=codeql-results.sarif
~~~

Lệnh chỉ minh họa cách tổ chức phân tích, không phải workflow có thể chạy nguyên xi cho mọi dự án. Phiên bản CodeQL, chế độ build, syntax CLI và query pack có thể thay đổi; đối chiếu `codeql database create --help`/`codeql database analyze --help` cùng tài liệu chính thức tương ứng. Dự án Gradle, Kotlin, nhiều module hay Java có generated code cần cấu hình khác và phải xác nhận database bao phủ đúng source.

### 8.1. Một truy vấn dựa trên API khác một truy vấn dựa trên dữ liệu

Giả sử có `random.nextBytes(buf)`:

- **API-based query** có thể đánh dấu `new Random()` bất cứ nơi nào, nhưng không biết mảng này dùng cho giao diện hay reset token.
- **Data-flow query** có thể đặt `Random.nextInt(...)` làm nguồn nghi vấn và API lưu/gửi token làm sink, giúp giảm nhiễu trong một số trường hợp.
- **Cryptographic misuse query** cần mô hình nonce và khóa để phân biệt nonce mới với nonce bị dùng lại. Một phân tích tĩnh tổng quát thường khó chứng minh tính **duy nhất trên tất cả lần chạy**, đặc biệt khi khóa/nonce đi qua lưu trữ hoặc nhiều instance.

Do đó một kết quả “không có đường source→sink” có thể do **không có lỗi thật** hoặc do thiếu model/coverage. Không dùng sự vắng mặt cảnh báo để chứng minh tính duy nhất của nonce hoặc tính bí mật của key trong production.

## 9. Quy trình đọc và xác minh một finding

~~~mermaid
flowchart TD
    A["Semgrep/CodeQL phát hiện mã đáng ngờ"] --> B["Xác nhận commit, module, rule/query và trạng thái scan"]
    B --> C["Xác định mục tiêu bảo mật của API/dữ liệu"]
    C --> D["Theo nguồn dữ liệu, luồng gọi và nơi sử dụng"]
    D --> E{"Cấu hình, môi trường, đường chạy có thuộc phạm vi rủi ro?"}
    E -->|Không rõ| F["Cần điều tra; bổ sung model hoặc test có kiểm soát"]
    E -->|Có| G{"Có vi phạm điều kiện bảo mật đã xác minh?"}
    G -->|Có| H["TP: ưu tiên, sửa nguyên nhân, tạo regression test"]
    G -->|Không| I["FP/ngoài phạm vi: ghi bằng chứng, suppression hẹp nếu cần"]
    F --> J["Giữ trạng thái needs investigation/coverage gap"]
    H --> K["Quét lại và xác minh biện pháp sửa"]
    I --> K
~~~

### 9.1. Hồ sơ triage tối thiểu

| Trường | Nội dung nên lưu |
| --- | --- |
| Rule ID và engine | Semgrep/CodeQL, query/rule version, cấu hình |
| Commit/build | Phiên bản mã và môi trường chạy tương ứng |
| Vị trí | File, class, method, đoạn mã tối thiểu; không dán secret thô |
| Category | Weak crypto, nonce reuse, predictable token, hard-coded secret, logging sensitive data... |
| Security purpose | Đang bảo vệ dữ liệu/khóa/token/mật khẩu nào? |
| Evidence | Đường gọi, source/sink, cấu hình, API, bằng chứng về truy cập/runtime |
| Verdict | TP, FP, needs investigation, risk accepted, hoặc coverage incomplete |
| Action | Cách sửa, owner, severity, test hồi quy và hạn xử lý |

### 9.2. Những trường hợp dễ phân loại nhầm

| Finding | Có thể là TP khi... | Cần thận trọng khi... |
| --- | --- | --- |
| `MessageDigest("MD5")` | Dùng bảo vệ tính toàn vẹn trước đối thủ hoặc làm password hash | Chỉ là checksum phục vụ nhận diện dữ liệu phi bảo mật; xem hợp đồng rule |
| `new Random()` | Đầu ra dùng làm token bảo mật, OTP, nonce/khóa | Chỉ dùng cho animation, simulation hoặc fixture test |
| `SecureRandom.setSeed(1L)` | Thiết kế tự nạp entropy kém làm suy giảm tính không dự đoán | `setSeed` có thể trộn thêm seed vào trạng thái sẵn có; không tự tuyên bố deterministic |
| `Cipher("AES/GCM/NoPadding")` | Nonce cố định/reuse dưới cùng khóa; tag hoặc key lifecycle sai | Mode GCM tự nó không phải lỗi |
| `AES/CBC` | Không có xác thực và ứng dụng cho sửa ciphertext | Có encrypt-then-MAC đúng và xác minh trước xử lý plaintext |
| `log.info(user)` | `toString` chứa dữ liệu nhạy cảm | DTO đã rút gọn/`toString` không lộ các trường cần bảo vệ |
| `@JsonIgnore passwordHash` | Nếu các đường khác như logs/mapper vẫn lộ | Annotation có thể bảo vệ đường JSON cụ thể; không phải bằng chứng toàn diện |
| TLS hostname verifier `true` | Được gắn vào client kết nối production | Chỉ là mã fixture không deploy, nhưng vẫn cần giới hạn scope |

**FP** là một cảnh báo không đúng theo hợp đồng rule và ngữ cảnh đã xác minh; **risk acceptance** là quyết định quản trị đối với rủi ro có thật. Đừng suppress toàn bộ rule để “giảm nhiễu”: việc này có thể che những lỗi thật ở nơi khác.

### 9.3. Viết hướng xử lý từ nguyên nhân, không chỉ từ chữ ký

Một hướng sửa có chất lượng không dừng ở “đổi sang AES/GCM” hoặc “đổi Random sang SecureRandom”, mà cần đặt điều kiện:

- Với crypto: mode/algorithm, **quản lý khóa**, nonce/IV, tag, AAD nếu có, định dạng ciphertext, test giải mã/tampering và migration.
- Với mật khẩu: scheme chuyên dụng, cost, migration các hash cũ, quản lý mật khẩu thô và chống lộ log.
- Với token: entropy, TTL, scope, one-time use, kiểm soát thử đoán, hash lưu trữ và cơ chế thu hồi.
- Với dữ liệu nhạy cảm: luồng vào/ra, DTO, log redaction, telemetry, quyền xem và retention.
- Với TLS: xác minh chain, hostname và truststore theo chính sách, không bật chế độ bỏ qua cho production.

**Không làm mất bằng chứng**: lưu finding đã rút gọn đủ để review và truy vết, nhưng không đưa token/khóa thật vào artifact CI hoặc ticket công khai.

## 10. Kiểm thử quy tắc và tái hiện trên mẫu giả

Bộ test một rule cần **positive (có lỗi)**, **negative (an toàn với mục tiêu rule)** và **edge case**:

| Nhóm | Ví dụ | Kỳ vọng |
| --- | --- | --- |
| Positive | AES/ECB literal trong Java | Rule AES/ECB báo ở transformation |
| Negative | AES/GCM với API được khai báo rõ | Rule **AES/ECB** không báo; chưa kết luận về nonce |
| Positive | AES/GCM với IV cố định tái sử dụng cùng key | Rule chuyên về nonce reuse cần báo nếu mô hình bao phủ |
| Negative | GCM sinh nonce mới, lưu nonce cùng ciphertext, key quản lý phù hợp | Rule nonce reuse không báo sau khi xác minh |
| Positive | Dùng `Random.nextInt` để tạo reset code | Rule insecure token generation báo khi theo được tới mục đích bảo mật |
| Negative | `Random` trong test/simulation không liên quan bảo mật | Rule theo source→sink bảo mật không báo |
| Positive | Băm password bằng SHA-256 trực tiếp | Rule password storage báo nếu nhận diện luồng mật khẩu |
| Negative | `PasswordEncoder.encode` lưu hash theo chính sách | Rule raw digest không báo |
| Positive | Log nguyên Authorization header | Rule sensitive logging báo |
| Negative | Log requestId/status, không có token | Rule sensitive logging không báo |
| Edge | Cipher transformation qua `@Value`/config | Ghi giới hạn nếu rule literal không theo được |
| Edge | Secret từ KMS nhưng sau đó bị đưa vào debug log | Vẫn cần rule rò rỉ dữ liệu, không mặc nhiên an toàn |

Chú ý: một trường hợp **không match rule** chỉ là âm tính **cho rule đó**. Một mẫu AES/GCM có nonce cố định có thể âm tính với rule tìm ECB nhưng dương tính với rule kiểm tra nonce; kết luận phải ghi rõ rule và điều kiện.

### 10.1. Cách kiểm thử Semgrep

~~~text
security-rules/
  java-aes-ecb.yml
  java-aes-ecb.java    # fixture có chú thích ruleid/ok
~~~

Ví dụ CLI trong môi trường phát triển được phép:

~~~sh
# Cú pháp test mode cần kiểm tra theo phiên bản Semgrep đang cài.
semgrep --test --config ./security-rules

# Quét bình thường chỉ để xem phát hiện và thông tin diagnostics.
semgrep scan --config ./security-rules/java-aes-ecb.yml ./src
~~~

Ở chế độ test rule, xem expected vs actual theo từng fixture; ở chế độ scan thực tế, xem số tệp/rule được xử lý và lỗi parser. **Parser lỗi, tệp bị bỏ qua hoặc rule không tải** phải được báo như lỗi kiểm thử/coverage gap, không tính thành true negative.

### 10.2. Cách kiểm thử CodeQL

Với CodeQL, viết chương trình mẫu Java có ca positive và negative, query test/golden result và chạy `codeql test run` theo cấu trúc pack/CLI phiên bản đang dùng. Khi query mở rộng để theo qua helper như `TokenService.createCode()` → `NotificationService.sendReset(...)`, phải thêm fixture cho luồng liên thủ tục và kiểm tra:

- Query có thực sự trích xuất mã Java/Spring và generated classes liên quan không?
- Source, sink, wrapper và sanitizer có được mô hình hóa đúng không?
- Kết quả thêm/bớt so với golden là TP/FP/FN hay chỉ thay đổi vị trí báo?
- Test thất bại ở bước build/extraction có bị tính nhầm là “không có finding” không?

Không tự cập nhật golden expected cho bằng actual mà chưa xem semantic diff. Tránh việc quy tắc vô tình mất recall sau khi giảm cảnh báo sai.

## 11. Tích hợp Semgrep, CodeQL và ZAP trong CI/CD

Quy trình bảo mật tốt tách **kiểm thử rule**, **quét mã**, **xác minh phát hiện** và **kiểm thử động**:

~~~mermaid
flowchart LR
    A["PR/Commit"] --> B["Kiểm thử rule Semgrep/CodeQL bằng mẫu có nhãn"]
    B --> C["SAST mã Java/Spring trên đúng commit"]
    C --> D{"Scan và coverage hợp lệ?"}
    D -->|Không| E["SCAN_FAILED/COVERAGE_INCOMPLETE; sửa pipeline"]
    D -->|Có| F["Triage crypto/random/secrets/data leakage"]
    F --> G["Sửa nguyên nhân, tạo unit/integration regression"]
    G --> H["Staging: DAST ZAP và test hành vi có phạm vi cho phép"]
    H --> I["Đánh giá rủi ro, lưu bằng chứng và quyết định release"]
    E --> I
~~~

### 11.1. Hai tầng quét phù hợp với chi phí

**Tầng pull request:** chạy rule có tín hiệu rõ và test rule nhằm phản hồi nhanh, đặc biệt khi PR thêm `Cipher`, `SecureRandom`, `PasswordEncoder`, `RestClient/WebClient` hoặc log xử lý dữ liệu nhạy cảm. Chặn merge theo chính sách đối với finding đã đánh giá tin cậy và nghiêm trọng; phần chưa xác minh được đưa vào triage có owner.

**Tầng định kỳ/trước release:** chạy bộ query sâu hơn (data-flow, custom library models), kiểm tra full scope và những phần mã cũ, đối chiếu nhiều module. Ghi parser/extraction errors, paths excluded, rule/query version, scan time và cả findings chưa giải quyết.

Không tự coi scan delta ở PR là thay thế toàn bộ full scan: helper mã hóa hoặc logger thay đổi có thể tác động tới caller không đổi.

### 11.2. Vai trò bổ sung của DAST/ZAP

ZAP có thể quan sát ứng dụng đang chạy và hỗ trợ kiểm tra TLS/HTTP, xử lý cookie, header, phản hồi chứa dữ liệu nhạy cảm hoặc các vấn đề có biểu hiện ở endpoint. Nhưng **ZAP không chứng minh nội bộ dùng đúng nonce AES-GCM, thuật toán password hashing hoặc nguồn SecureRandom** chỉ từ việc API trả 200.

Khi muốn xác minh một finding SAST qua runtime:

1. Chỉ kiểm tra staging hoặc target đã được **ủy quyền**; bảo đảm đúng build/commit.
2. Dùng dữ liệu test tổng hợp, tránh token/mật khẩu thật; xác định phương pháp và giới hạn request.
3. Thu bằng chứng vừa đủ, kiểm soát việc lưu request/response, proxy history và log.
4. Nếu không tái hiện, phân tích điều kiện gọi, feature flag, cách API vận hành hoặc giới hạn của DAST; **không tự động kết luận SAST là FP**.
5. Sau thử nghiệm, dọn dữ liệu/tài khoản và trả môi trường về trạng thái được chấp thuận.

### 11.3. Phân biệt các trạng thái trong report

| Tình trạng | Ý nghĩa |
| --- | --- |
| **SCAN_COMPLETED_NO_FINDINGS** | Không có finding trong những file/rule đã thực sự quét |
| **FINDING_NEEDS_TRIAGE** | Có dấu hiệu cần xác minh về mặt crypto, random hoặc dữ liệu nhạy cảm |
| **CONFIRMED_FINDING** | Đã có bằng chứng phù hợp để xử lý như vấn đề bảo mật |
| **FALSE_POSITIVE** | Cảnh báo không đúng theo ngữ cảnh và hợp đồng rule, có bằng chứng |
| **SCAN_FAILED** | Build/extraction/parser/query lỗi; cần sửa và chạy lại |
| **COVERAGE_INCOMPLETE** | Có mã, framework, luồng hoặc rule chưa được đánh giá |
| **NOT_APPLICABLE / NOT_EXECUTED** | Bước kiểm tra không áp dụng/không chạy; ghi rõ lý do |

Một pipeline không được tự bỏ qua lỗi setup rồi ghi “0 vulnerabilities”. Nên lưu **source commit, language/build mode, rule/query version, tỷ lệ tệp/module được phân tích, lỗi, report, bằng chứng triage và owner của phần chưa kiểm thử**.

### 11.4. Nguyên tắc bảo vệ CI và báo cáo

- Không in secret trong log debug của build, Gradle/Maven, scanner hay steps upload artifact.
- Giới hạn quyền đọc report: finding có thể chứa đường dẫn nội bộ, snippet mã hoặc dữ liệu nhạy cảm.
- Secret từ CI không được đưa vào file fixture hoặc paste vào ticket để tái hiện.
- Ghim tool/rule/query pack và xác minh cập nhật trước khi thay đổi quality gate.
- Tách **false positive suppression** khỏi **risk acceptance**; suppression có lý do, owner và thời hạn xem lại.
- Với một finding liên quan secret bị lộ thật, cần xem xét **thu hồi/rotate** qua quy trình được phép; việc chỉ xóa chuỗi khỏi Git commit mới không bảo đảm secret cũ đã mất hiệu lực.

## 12. Tình huống thực hành

### Tình huống A — AES/GCM vẫn bị cảnh báo

Nhóm chuyển từ ECB sang GCM, nhưng code vẫn tạo `byte[12]` cố định dùng lại dưới cùng key. Một thành viên đề nghị đóng issue vì scanner ECB không còn finding.

**Yêu cầu:** phân tích vấn đề và tiêu chí đóng issue.

**Gợi ý:** rule ECB không bao phủ nonce reuse. Cần thiết kế nonce duy nhất theo key, xác nhận tag, vòng đời khóa, dữ liệu ciphertext có nonce và cơ chế giải mã từ chối tag sai. Sau sửa, thêm test hồi quy cho trường hợp nonce cố định.

### Tình huống B — MD5 dùng để nhận diện file trùng

SAST báo `MessageDigest.getInstance("MD5")` trong tác vụ tính dấu vân tay để gom file trùng. Giá trị không dùng cho xác thực, chữ ký hay chống sửa đổi từ bên ngoài.

**Yêu cầu:** có thể đánh dấu FP không?

**Gợi ý:** cần đối chiếu **hợp đồng của rule**. Nếu rule nhắm “dùng MD5 cho an ninh”, đây có thể là ngoài phạm vi sau khi xác minh; nếu rule chung “mọi MD5” thì đúng là có sử dụng MD5 nhưng mức rủi ro cần được phân tích riêng. Cần lưu lý do, ảnh hưởng nếu kẻ tấn công chủ động tạo va chạm và yêu cầu tương lai.

### Tình huống C — Random dùng ở hai nơi

Cùng một lớp `Random` được dùng để xáo trộn danh sách gợi ý sản phẩm và sinh reset code. Rule `new Random()` tạo hàng chục cảnh báo ở cả hai nơi.

**Yêu cầu:** làm gì để giảm FP mà không tăng FN?

**Gợi ý:** xác định source/sink bảo mật, viết mẫu dương cho reset code và mẫu âm cho xáo trộn không bảo mật. Xây data-flow hoặc rule có ngữ cảnh; không suppress mọi lời gọi `Random`.

### Tình huống D — SecureRandom nhưng OTP bị đoán

Ứng dụng dùng `SecureRandom.nextInt(1_000_000)` để tạo OTP sáu chữ số, nhưng OTP có hiệu lực 24 giờ, không giới hạn số lần nhập và có thể tái sử dụng.

**Yêu cầu:** SAST báo “đã dùng SecureRandom” có đủ để kết luận an toàn không?

**Gợi ý:** chưa. Cần TTL, ràng buộc account/action, giới hạn thử, one-time use, cách lưu và audit. SAST theo API không thể tự chứng minh mọi chính sách nghiệp vụ; bổ sung kiểm thử tích hợp/động trong phạm vi được phép.

### Tình huống E — Dữ liệu nhạy cảm bị log gián tiếp

Controller không ghi password trực tiếp nhưng dùng `log.info("request={}", requestDto)`. DTO có Lombok `@Data` và trường `password`; log tập trung có thể được nhiều bộ phận xem.

**Yêu cầu:** xác minh nguồn lộ và phương án sửa.

**Gợi ý:** kiểm tra `toString` được tạo và cấu hình logger; tránh log object nhạy cảm, log event metadata thay thế. Dùng DTO phản hồi an toàn và rà soát toàn bộ đường log/serialization; `@JsonIgnore` không đủ để bảo vệ `toString`.

### Tình huống F — 0 finding trên module quan trọng

CodeQL job báo xanh, nhưng module Spring xử lý token không được extract vì build Gradle thất bại; Semgrep chỉ quét Java source ở một thư mục khác.

**Yêu cầu:** nên báo cáo trạng thái như thế nào?

**Gợi ý:** `COVERAGE_INCOMPLETE` hoặc `SCAN_FAILED` theo bước và chính sách, nêu module thiếu, lỗi build, người chịu trách nhiệm và kế hoạch khắc phục. Không viết “không có vấn đề crypto/token”; chạy lại ở đúng commit và kiểm tra observed scope.

## 13. Checklist rà soát Java/Spring

### Mật mã và quản lý khóa

- [ ] Xác định mục đích: mã hóa, lưu mật khẩu, checksum, ký, MAC hay token.
- [ ] Không dùng thuật toán/mode yếu hoặc mặc định không rõ trong bối cảnh bảo mật nhạy cảm.
- [ ] Với AES-GCM: kiểm tra nonce duy nhất theo khóa, tag/AAD, quản lý phiên bản và cách giải mã lỗi.
- [ ] Không nhúng khóa/secret production vào source, image, config hoặc log.
- [ ] Có vòng đời cấp phát, rotate/revoke và phân quyền truy cập khóa thích hợp.
- [ ] Password hash dùng scheme chuyên dụng, cost và migration phù hợp; không SHA-256 đơn lẻ.

### Số ngẫu nhiên và token

- [ ] Token/secret/nonce lấy từ CSPRNG được cấu hình đúng, không dùng `Random`/`Math.random` cho mục tiêu bảo mật.
- [ ] Không seed bằng thời gian/giá trị hằng khi nguồn entropy bảo mật yêu cầu mạnh.
- [ ] Token đủ entropy, có TTL, scope, one-time use, kiểm soát thử đoán và thu hồi.
- [ ] Không đánh giá `UUID.randomUUID()` bằng giả định PRNG yếu; xem runtime/JDK và mục đích.

### Dữ liệu nhạy cảm và ứng dụng Spring

- [ ] Controller/service/logger không ghi password, hash, bearer token, cookie hoặc khóa.
- [ ] `toString`, Lombok, Jackson mapper, DTO, exception và HTTP response được rà soát.
- [ ] Debug filter, actuator, trace/APM và artifact CI không đưa dữ liệu nhạy cảm đến người không cần biết.
- [ ] HTTP client giữ xác minh TLS hostname/chứng chỉ; ngoại lệ test không vào production.
- [ ] Các finding được xác minh theo nguồn–sink, bản build và điều kiện thực tế.

### Chất lượng SAST và CI/CD

- [ ] Semgrep/CodeQL chạy trên đúng commit, bộ rule/query và phiên bản đã ghi.
- [ ] Module Java/Spring cần kiểm tra được parse/extract; lỗi setup không bị tính là negative.
- [ ] Có positive, negative và edge fixtures cho ECB, nonce, PRNG, password hash, log data và TLS.
- [ ] TP/FP/needs investigation, suppression, risk acceptance và coverage gap được phân biệt.
- [ ] Có owner, mức ưu tiên, bằng chứng sửa, regression test và lịch quét lại.
- [ ] DAST/ZAP chỉ dùng để xác minh runtime trong phạm vi có ủy quyền, không thay SAST cho misuse bên trong mã.

## Ghi nhớ

**Phát hiện lỗi mật mã trong Java/Spring đòi hỏi hiểu mục đích bảo mật, không chỉ dò tên API.** ECB, nonce GCM cố định, password hash quá nhanh, token từ PRNG không an toàn, khóa nhúng trong source và log chứa dữ liệu nhạy cảm đều là những dấu hiệu đáng kiểm tra, nhưng mức độ thực tế phụ thuộc luồng dữ liệu, cấu hình và vòng đời bí mật. Sử dụng Semgrep để tìm mẫu cú pháp và CodeQL để hỗ trợ phân tích chương trình/luồng dữ liệu, bổ sung test có nhãn và review ngữ cảnh, rồi đưa kết quả cùng **giới hạn bao phủ** vào CI/CD. ZAP có thể cung cấp bằng chứng hành vi ở ứng dụng đang chạy, nhưng một HTTP response bình thường không chứng minh mã hóa, randomness hoặc xử lý secret ở bên trong đã an toàn.
