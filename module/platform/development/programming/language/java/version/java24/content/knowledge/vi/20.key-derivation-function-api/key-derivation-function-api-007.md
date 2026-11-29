# Kiểm tra tham số, xử lý ngoại lệ và đối chiếu test vector với Key Derivation Function API

## 1. Mục tiêu, phạm vi và trạng thái trên JDK hiện đại

**Key Derivation Function (KDF)** lấy **vật liệu khóa đầu vào** (*input keying material*, IKM) và một số tham số để tạo ra **vật liệu khóa mới** dùng cho các mục đích mật mã riêng biệt. Trong Java, API chính là `javax.crypto.KDF`; ví dụ hiện thực tiêu biểu được JDK cung cấp là **HKDF** (*HMAC-based Extract-and-Expand Key Derivation Function*) theo **RFC 5869**.

Bài học thuộc chương **Key Derivation Function API** trong học phần **`JAVA_VERSION_JAVA24`**. Đề tài tập trung vào **kiểm tra tham số đầu vào, phân loại ngoại lệ và đối chiếu test vector**. Mục tiêu là tránh một kiểu lỗi nguy hiểm: mã **biên dịch/chạy được** nhưng tạo khóa khác giao thức hoặc xử lý lỗi bằng cách âm thầm thay sang thuật toán yếu hơn.

Bạn sẽ thực hiện được các việc sau:

1. Xác định **đúng trạng thái API** trên Java 24 và JDK mới.
2. Kiểm tra `IKM`, `salt`, `info`, loại thao tác `Extract`/`Expand` và chiều dài `L` **trước khi** derive.
3. Phân biệt lỗi tạo tham số với lỗi xảy ra **khi provider thực hiện phép KDF**.
4. Dùng **RFC 5869 Appendix A** để kiểm tra độc lập **PRK** (*pseudorandom key*) và **OKM** (*output keying material*).
5. Giữ bí mật của khóa khi ghi log, xử lý exception và thiết kế test.
6. Đưa các bài test thành điều kiện kiểm soát khi nâng cấp JDK/provider.

### 1.1. Phiên bản nào phải bật preview?

| JDK | Trạng thái | Cách sử dụng |
| --- | --- | --- |
| **Java 24** | **JEP 478 — Key Derivation Function API (Preview)** | Bật `--enable-preview` bằng **compiler/runtime JDK 24** |
| **Java 25** | **JEP 510 — Key Derivation Function API**, **đã chuẩn hóa**, API không đổi từ preview | Dùng `javax.crypto.KDF` và `HKDFParameterSpec` **không cần preview** |
| **Java 26–27** | API chuẩn vẫn có trong `java.base` | Áp dụng mô hình và kiểm thử của Java 25+; kiểm tra provider khả dụng tại deployment |

**Định hướng kiến thức còn hiệu lực:** ví dụ đầy đủ bên dưới **ưu tiên JDK 25+**, không biến cờ preview của Java 24 thành yêu cầu của một ứng dụng mới. HKDF và API KDF hỗ trợ thiết kế mã hóa/hybrid cryptography hiện đại, nhưng **KDF không tự trở thành thuật toán mật mã hậu lượng tử** và **không thay thế key exchange, KEM, chữ ký hoặc AEAD**.

## 2. Các thành phần của HKDF và ý nghĩa bảo mật

RFC 5869 định nghĩa mô hình **Extract rồi Expand**:

```text
     IKM (bí mật đầu vào)       salt (có thể công khai)
              │                      │
              └──────────┬───────────┘
                         ▼
                  HKDF-Extract
                         │
                         ▼
             PRK (khóa trung gian)
                         │
       info (nhãn ngữ cảnh) + L (số byte cần xuất)
                         │
                         ▼
                   HKDF-Expand
                         │
                         ▼
             OKM (keying material)
```

Với HMAC-SHA256:

- `HashLen = 32` byte.
- `PRK = HMAC-SHA256(salt, IKM)`, dài **32 byte**.
- `OKM` có `L` byte, với `1 <= L <= 255 × 32 = 8160`.
- `info` là dữ liệu mô tả ngữ cảnh/miền sử dụng, **không nhất thiết bí mật**.
- `salt` thường **không cần bí mật**, nên ưu tiên giá trị độc lập phù hợp giao thức. Nếu không cung cấp salt, RFC quy định mặc định tương đương một chuỗi `HashLen` byte zero.

Ở pha Expand, RFC 5869 định nghĩa:

```text
T(0) = empty
T(1) = HMAC(PRK, T(0) || info || 0x01)
T(2) = HMAC(PRK, T(1) || info || 0x02)
...
OKM  = lấy L byte đầu của T(1) || T(2) || ...
```

Trong đó `||` nghĩa là **nối dãy byte**, không phải toán tử logic Java. Không cần tự cài đặt HMAC/Expand trong ứng dụng: dùng `KDF` của JDK và đối chiếu bằng test vector độc lập.

### 2.1. Bốn tham số dễ bị nhầm

| Tham số | Vai trò | Cần kiểm tra |
| --- | --- | --- |
| **IKM** | Vật liệu khóa ban đầu có đủ entropy từ key exchange/root secret hoặc nguồn mạnh | Nguồn tin cậy, encoding byte đúng, chính sách độ dài/entropy phù hợp giao thức |
| **salt** | Tham số Extract, giúp tăng tính độc lập giữa các lần/trường hợp derive | Đúng bytes, đúng chính sách tạo/lưu/trao đổi; không nhầm với `info` |
| **info** | Domain separation: thuật toán, protocol, role, version, mục đích khóa | Đúng encoding và framing; ngữ cảnh khác phải dẫn tới nhãn khác |
| **L** | **Số byte** của kết quả | `L > 0` và `L <= 255 × HashLen`; phù hợp kích thước khóa đích |

**Ví dụ:** `L = 32` là **32 byte = 256 bit**, không phải 32 bit. `L = 42` trong test vector RFC **không có nghĩa** đây là chiều dài khóa AES hợp lệ. Nếu sinh khóa AES-128/192/256, chính sách ứng dụng cần yêu cầu đúng **16/24/32 byte**.

**Đừng dùng HKDF trực tiếp với password ít entropy** rồi tưởng nó biến password thành một secret chống brute force. HKDF **không phải password-hardening KDF**; với password người dùng, dùng giải pháp phù hợp như Argon2id/scrypt hoặc PBKDF2 theo tiêu chuẩn/mối đe dọa được đánh giá. Không suy đoán rằng JDK tích hợp sẵn mọi thuật toán đó chỉ vì có lớp `KDF`.

## 3. API hiện hành: tách tạo tham số khỏi derive

Trên **JDK 25+**, những kiểu quan trọng:

```java
import javax.crypto.KDF;
import javax.crypto.SecretKey;
import javax.crypto.spec.HKDFParameterSpec;
import java.security.spec.AlgorithmParameterSpec;
```

Cách dùng điển hình:

```java
// Đoạn minh họa: ikm, salt, info là byte[] đã chuẩn bị đúng giao thức.
KDF kdf = KDF.getInstance("HKDF-SHA256");

AlgorithmParameterSpec spec = HKDFParameterSpec.ofExtract()
    .addIKM(ikm)
    .addSalt(salt)
    .thenExpand(info, 32);

// Trả về khóa với tên thuật toán đích.
SecretKey aesKey = kdf.deriveKey("AES", spec);

// Nếu thực sự cần raw bytes:
byte[] okm = kdf.deriveData(spec);
```

### 3.1. Ba biến thể `HKDFParameterSpec`

| Thao tác | Xây dựng tham số | Kết quả |
| --- | --- | --- |
| **Extract-only** | `HKDFParameterSpec.ofExtract().addIKM(...).addSalt(...).extractOnly()` | PRK với độ dài `HashLen` |
| **Expand-only** | `HKDFParameterSpec.expandOnly(prkKey, info, L)` | OKM từ **PRK đã có** |
| **Extract-then-Expand** | `HKDFParameterSpec.ofExtract().addIKM(...).addSalt(...).thenExpand(info, L)` | OKM trực tiếp từ IKM, salt, info |

`HKDFParameterSpec.Builder` có thể nhận nhiều đoạn IKM hoặc salt qua `addIKM`/`addSalt`; provider sẽ xử lý theo thứ tự được đưa vào. Điều này hữu ích cho giao thức có các thành phần nhãn và vật liệu khóa từ HSM, nhưng **đổi thứ tự các đoạn byte làm thay đổi kết quả**. Builder **không thread-safe**; hãy tạo builder riêng cho mỗi phép derive.

**Chỉ rõ hai kiểu kết quả:**

- `KDF.deriveData(spec)` cho **`byte[]`**. Tài liệu JDK cảnh báo `UnsupportedOperationException` có thể xuất hiện nếu vật liệu dẫn xuất **không được phép trích xuất** (ví dụ provider/hardware).
- `KDF.deriveKey("AES", spec)` cho **`SecretKey`**; chuỗi `"AES"` mô tả **thuật toán sử dụng khóa đầu ra**, **không phải** tên thuật toán HKDF. Không giả định `SecretKey.getEncoded()` luôn trả bytes: một số khóa trên phần cứng là opaque/non-extractable.

## 4. Kiểm tra tham số theo từng lớp

### 4.1. Kiểm tra cấu trúc ở biên ứng dụng

Lớp kiểm tra **nghiệp vụ/giao thức** nên thực hiện trước khi gọi KDF:

1. Tên KDF phù hợp giao thức, ví dụ `HKDF-SHA256`.
2. IKM lấy từ nguồn được xác thực, chưa bị thay thế, có entropy đủ mạnh theo mô hình sử dụng.
3. Salt đúng chính sách; **empty salt** được RFC cho phép, nhưng không nên tự động dùng nếu giao thức đã yêu cầu salt cụ thể.
4. `info` được mã hóa xác định, ví dụ **UTF-8** với nhãn/version/role rõ ràng; không phụ thuộc default charset.
5. Chiều dài đầu ra `L` hợp lệ cho cả HKDF và thuật toán đích.
6. Không vô tình dùng lại cùng `IKM/salt/info/L` cho những mục đích khóa đáng lẽ cần phân tách.

**KDF không thể biết** đây là khóa “server-to-client” hay “client-to-server”, hoặc password có đủ entropy không. Nếu truyền nhầm nhãn `info` nhưng vẫn đúng kiểu byte[], phép derive vẫn có thể **thành công về mặt API** và **sai về mặt giao thức**.

### 4.2. Kiểm tra giới hạn HKDF trước khi gọi provider

Đối với `HKDF-SHA256`:

```java
static void validateOutputBytes(int length) {
    final int hashLen = 32;
    final int max = 255 * hashLen; // 8160 byte
    if (length < 1 || length > max) {
        throw new IllegalArgumentException(
            "HKDF-SHA256 output phải nằm trong [1, 8160] byte"
        );
    }
}
```

Đây là **phương thức hỗ trợ** để đưa vào lớp ứng dụng; không phải một chương trình độc lập. `HKDFParameterSpec.Builder.thenExpand(info, length)` tự kiểm tra `length > 0` khi tạo spec. **Nhưng giới hạn tối đa phụ thuộc hash sẽ được provider kiểm tra khi derive**. Vì thế cần kiểm tra sớm theo hợp đồng app **và** vẫn xử lý `InvalidAlgorithmParameterException` từ provider.

| KDF HMAC | `HashLen` | Giới hạn RFC `255 × HashLen` |
| --- | ---: | ---: |
| `HKDF-SHA256` | 32 byte | **8.160 byte** |
| `HKDF-SHA384` | 48 byte | **12.240 byte** |
| `HKDF-SHA512` | 64 byte | **16.320 byte** |

Đây là giới hạn **output của một lần HKDF-Expand**, không phải hạn mức entropy được “sáng tạo” từ input. Yêu cầu càng nhiều byte không làm tăng độ mạnh bí mật của IKM.

### 4.3. `null` và mảng rỗng không cùng một ý nghĩa

| Trường hợp | Hành vi API/chuẩn |
| --- | --- |
| `addIKM((byte[]) null)` | **`NullPointerException`** |
| `addSalt((byte[]) null)` | **`NullPointerException`** |
| `addIKM(new byte[0])` | Đoạn IKM trống được **bỏ qua** trong builder |
| `addSalt(new byte[0])` | Đoạn salt trống được **bỏ qua**; có thể biểu diễn salt RFC rỗng |
| `thenExpand(null, L)` | `info` tùy chọn: provider coi như **info rỗng** |
| `thenExpand(info, 0)` hoặc `length < 0` | **`IllegalArgumentException`** ngay khi dựng spec |
| `expandOnly(null, info, L)` | **`NullPointerException`** vì PRK thiếu |
| `deriveData(null)` | **`NullPointerException`** |

Việc Javadoc cho phép **empty IKM** dưới góc độ API **không đồng nghĩa đó là đầu vào an toàn cho mọi giao thức**. Ứng dụng nên tự từ chối IKM rỗng nếu protocol/key policy đòi vật liệu khóa có entropy.

### 4.4. Giữ dữ liệu đầu vào ổn định

Khi đưa `byte[]` vào `HKDFParameterSpec.Builder.addIKM`/`addSalt`, JDK chuyển chúng thành `SecretKeySpec`, có **sao chép nội dung**. `info` cũng được clone khi xây spec. Điều này tránh việc caller vô tình sửa mảng sau khi dựng spec mà làm thay đổi kết quả.

Tuy nhiên, việc API clone không có nghĩa secret đã bị xóa khỏi mọi nơi trong JVM. Các bản sao vẫn là dữ liệu nhạy cảm; không đưa chúng vào `toString()`, log, stack trace tự dựng hoặc artifact CI. Với thiết kế khóa trong HSM, ưu tiên `SecretKey` không trích xuất khi provider hỗ trợ.

## 5. Xử lý ngoại lệ theo đúng nơi phát sinh

Một luồng KDF có thể lỗi **trước derive** (như length bằng 0) hoặc **trong lúc chọn provider/derive** (như chiều dài vượt giới hạn thuật toán). Phải tách hai nhóm.

| Nơi phát sinh | Ngoại lệ | Nguyên nhân điển hình | Cách xử lý |
| --- | --- | --- | --- |
| `KDF.getInstance("...")` | `NoSuchAlgorithmException` | Không có provider hỗ trợ thuật toán KDF | Báo cấu hình/khả năng crypto không tương thích; không âm thầm downgrade |
| `KDF.getInstance(..., "provider")` | `NoSuchProviderException` | Tên provider không đăng ký | Kiểm tra provider/JDK runtime |
| `HKDFParameterSpec.Builder.addIKM/addSalt` | `NullPointerException` | Byte array/`SecretKey` là `null` | Sửa dữ liệu upstream hoặc trả lỗi input phù hợp |
| `thenExpand(..., L)` | `IllegalArgumentException` | `L <= 0` | Kiểm tra `L` ở application boundary |
| `expandOnly(null,...)` | `NullPointerException` | PRK thiếu | Yêu cầu PRK hợp lệ |
| `deriveData(spec)` | `InvalidAlgorithmParameterException` | `L > 255 × HashLen`, PRK quá ngắn hoặc spec sai thuật toán | Từ chối cấu hình đầu vào; không thử derive với key/salt khác để "cứu" |
| `deriveData(spec)` | `UnsupportedOperationException` | Output không thể trích xuất raw bytes theo provider | Chuyển sang luồng `deriveKey` nếu đúng chính sách/non-extractable |
| `deriveKey(alg, spec)` | `NoSuchAlgorithmException` | Tên **thuật toán khóa đích** rỗng/không hợp lệ | Dùng tên khóa chuẩn như `AES` và kiểm tra ứng dụng |
| `deriveKey(alg, spec)` | `InvalidAlgorithmParameterException` | Spec hoặc kết hợp alg/spec không hợp lệ | Từ chối cấu hình và ghi chẩn đoán không chứa secret |
| `deriveKey(null, spec)` hoặc `deriveData(null)` | `NullPointerException` | Lỗi lập trình/boundary | Không biến thành empty bytes hoặc khóa mặc định |

**Không phụ thuộc hoàn toàn vào subtype exception để phân loại dữ liệu người dùng độc hại:** khi một provider cụ thể bị cấu hình sai hoặc phần cứng khóa trả lỗi, nguyên nhân vận hành có thể khác. Log tối thiểu **operation, tên thuật toán KDF, độ dài dự định, mã lỗi đã phân loại và provider sau khi được chọn**; **không log IKM, salt nhạy cảm, PRK, OKM hay khóa AES**.

### 5.1. Ví dụ xử lý lỗi có chủ đích

```java
// Phương thức minh họa, đặt trong lớp có imports liên quan.
static SecretKey deriveAesKey(byte[] ikm, byte[] salt, byte[] info)
        throws java.security.GeneralSecurityException {
    java.util.Objects.requireNonNull(ikm, "ikm");
    java.util.Objects.requireNonNull(salt, "salt");
    java.util.Objects.requireNonNull(info, "info");
    if (ikm.length == 0) {
        throw new IllegalArgumentException("IKM không được rỗng");
    }

    int keyLength = 32; // 32 byte = AES-256
    var spec = HKDFParameterSpec.ofExtract()
        .addIKM(ikm)
        .addSalt(salt)
        .thenExpand(info, keyLength);
    KDF kdf = KDF.getInstance("HKDF-SHA256");
    return kdf.deriveKey("AES", spec);
}
```

Ở call site, phân biệt:

```java
// Đoạn minh họa, không phải toàn bộ chương trình.
try {
    SecretKey aesKey = deriveAesKey(ikm, salt, info);
    // Sử dụng aesKey với Cipher đã cấu hình, IV/nonce hợp lệ...
} catch (IllegalArgumentException | NullPointerException e) {
    // Lỗi dữ liệu đầu vào hoặc lập trình: trả mã lỗi phù hợp.
    // Không in toàn bộ thông điệp có thể chứa dữ liệu nhạy cảm.
    throw e;
} catch (java.security.GeneralSecurityException e) {
    // Lỗi thuật toán/provider/tham số crypto: fail closed.
    // Log mã lỗi an toàn và báo vận hành, KHÔNG fallback sang HKDF yếu.
    throw e;
}
```

**Trong API production**, ranh giới xử lý lỗi nên chuyển checked exception thành lỗi nghiệp vụ/cấu hình phù hợp và không trả thông tin nội bộ cho bên ngoài. Ví dụ trên cố ý truyền lại lỗi để không che giấu nguyên nhân.

## 6. Test vector độc lập theo RFC 5869

**Test vector** là bộ **input/output đã biết trước**, được công bố trong đặc tả. Với HKDF, đối chiếu **cả PRK lẫn OKM** quan trọng hơn chỉ kiểm tra “đầu ra có độ dài đúng”.

Nếu chỉ kiểm tra `okm.length == L` thì các lỗi như **đảo salt/info, sai encoding UTF-8, nhầm bit với byte, dùng HMAC-SHA512 thay SHA256 hoặc bỏ giai đoạn Extract** vẫn có thể qua test.

### 6.1. Test case 1 (RFC 5869 Appendix A.1)

| Trường | Dữ liệu |
| --- | --- |
| Hash | **SHA-256** |
| IKM | 22 byte `0b` liên tiếp |
| Salt (hex) | `000102030405060708090a0b0c` |
| Info (hex) | `f0f1f2f3f4f5f6f7f8f9` |
| L | **42 byte** |
| PRK (hex) | `077709362c2e32df0ddc3f0dc47bba6390b6c73bb50f9c3122ec844ad7c2b3e5` |
| OKM (hex) | `3cb25f25faacd57a90434f64d0362f2a2d2d0a90cf1a5a4c5db02d56ecc4c5bf34007208d5b887185865` |

### 6.2. Test case 2 và 3

**Appendix A.2:** IKM, salt và info đều **80 byte**, `L = 82`. Đây là test tốt để bắt lỗi cắt chuỗi input hoặc cố định độ dài một block.

**Appendix A.3:** IKM vẫn là **22 byte `0b`** nhưng **salt và info đều rỗng**, `L = 42`. Đầu ra chuẩn:

```text
PRK = 19ef24a32c717b167f33a91d6f648bdf96596776afdb6377ac434c1c293ccb04
OKM = 8da4e775a563c18f715f802a063c5a31b8a11f5c5ee1879ec3454e5f3c738d2d9d201395faa4b61a96c8
```

**Rất quan trọng:** “salt rỗng” ở RFC **không có nghĩa đưa `null` vào `addSalt`**; có thể bỏ `addSalt` hoặc truyền `new byte[0]`. `info` rỗng có thể truyền `new byte[0]`. So sánh test vector phải dựa trên **bytes**, không so chuỗi hiển thị của `SecretKey`.

## 7. Chương trình test đầy đủ trên JDK 25+

Tạo tệp **`HkdfRfcVectors.java`**. Chương trình chạy ba test vector **SHA-256** đầu tiên của RFC 5869, kiểm tra kết quả Extract, Extract-then-Expand và Expand-only.

```java
import java.security.GeneralSecurityException;
import java.util.Arrays;
import java.util.HexFormat;
import javax.crypto.KDF;
import javax.crypto.spec.HKDFParameterSpec;
import javax.crypto.spec.SecretKeySpec;

public class HkdfRfcVectors {
    private static final HexFormat HEX = HexFormat.of();

    record VectorCase(
        String name,
        String ikmHex,
        String saltHex,
        String infoHex,
        int length,
        String expectedPrkHex,
        String expectedOkmHex
    ) {}

    static void assertEqual(String label, byte[] expected, byte[] actual) {
        if (!Arrays.equals(expected, actual)) {
            // Không ghi raw secret ở ứng dụng thật.
            throw new AssertionError(
                label + " khác test vector, expected="
                    + expected.length + " bytes, actual="
                    + actual.length + " bytes"
            );
        }
    }

    static void runVector(VectorCase tc)
            throws GeneralSecurityException {
        byte[] ikm = HEX.parseHex(tc.ikmHex());
        byte[] salt = HEX.parseHex(tc.saltHex());
        byte[] info = HEX.parseHex(tc.infoHex());

        // Từ JDK 25, API này là chuẩn, không cần --enable-preview.
        KDF kdf = KDF.getInstance("HKDF-SHA256");

        byte[] prk = kdf.deriveData(
            HKDFParameterSpec.ofExtract()
                .addIKM(ikm)
                .addSalt(salt)
                .extractOnly()
        );
        assertEqual(
            tc.name() + " PRK",
            HEX.parseHex(tc.expectedPrkHex()),
            prk
        );

        byte[] okm = kdf.deriveData(
            HKDFParameterSpec.ofExtract()
                .addIKM(ikm)
                .addSalt(salt)
                .thenExpand(info, tc.length())
        );
        assertEqual(
            tc.name() + " OKM",
            HEX.parseHex(tc.expectedOkmHex()),
            okm
        );

        // Expand riêng từ PRK thu được ở bước Extract.
        byte[] expanded = kdf.deriveData(
            HKDFParameterSpec.expandOnly(
                new SecretKeySpec(prk, "HKDF"),
                info,
                tc.length()
            )
        );
        assertEqual(tc.name() + " Expand-only", okm, expanded);

        System.out.println("PASS " + tc.name());
        // Đối với mã production, có chính sách quản lý vòng đời secret.
        Arrays.fill(ikm, (byte) 0);
        Arrays.fill(prk, (byte) 0);
        Arrays.fill(okm, (byte) 0);
        Arrays.fill(expanded, (byte) 0);
    }

    public static void main(String[] args)
            throws GeneralSecurityException {
        runVector(new VectorCase(
            "RFC 5869 A.1",
            "0b".repeat(22),
            "000102030405060708090a0b0c",
            "f0f1f2f3f4f5f6f7f8f9",
            42,
            "077709362c2e32df0ddc3f0dc47bba63"
                + "90b6c73bb50f9c3122ec844ad7c2b3e5",
            "3cb25f25faacd57a90434f64d0362f2a"
                + "2d2d0a90cf1a5a4c5db02d56ecc4c5bf"
                + "34007208d5b887185865"
        ));

        runVector(new VectorCase(
            "RFC 5869 A.2",
            "000102030405060708090a0b0c0d0e0f"
                + "101112131415161718191a1b1c1d1e1f"
                + "202122232425262728292a2b2c2d2e2f"
                + "303132333435363738393a3b3c3d3e3f"
                + "404142434445464748494a4b4c4d4e4f",
            "606162636465666768696a6b6c6d6e6f"
                + "707172737475767778797a7b7c7d7e7f"
                + "808182838485868788898a8b8c8d8e8f"
                + "909192939495969798999a9b9c9d9e9f"
                + "a0a1a2a3a4a5a6a7a8a9aaabacadaeaf",
            "b0b1b2b3b4b5b6b7b8b9babbbcbdbebf"
                + "c0c1c2c3c4c5c6c7c8c9cacbcccdcecf"
                + "d0d1d2d3d4d5d6d7d8d9dadbdcdddedf"
                + "e0e1e2e3e4e5e6e7e8e9eaebecedeeef"
                + "f0f1f2f3f4f5f6f7f8f9fafbfcfdfeff",
            82,
            "06a6b88c5853361a06104c9ceb35b45c"
                + "ef760014904671014a193f40c15fc244",
            "b11e398dc80327a1c8e7f78c596a4934"
                + "4f012eda2d4efad8a050cc4c19afa97c"
                + "59045a99cac7827271cb41c65e590e09"
                + "da3275600c2f09b8367793a9aca3db71"
                + "cc30c58179ec3e87c14c01d5c1f3434f"
                + "1d87"
        ));

        runVector(new VectorCase(
            "RFC 5869 A.3",
            "0b".repeat(22),
            "",                // salt rỗng
            "",                // info rỗng
            42,
            "19ef24a32c717b167f33a91d6f648bdf"
                + "96596776afdb6377ac434c1c293ccb04",
            "8da4e775a563c18f715f802a063c5a31"
                + "b8a11f5c5ee1879ec3454e5f3c738d2d"
                + "9d201395faa4b61a96c8"
        ));

        System.out.println("All RFC 5869 SHA-256 vectors passed");
    }
}
```

Biên dịch và chạy với **JDK 25 trở lên**:

```bash
java --version
javac HkdfRfcVectors.java
java HkdfRfcVectors
```

Kết quả mong đợi:

```text
PASS RFC 5869 A.1
PASS RFC 5869 A.2
PASS RFC 5869 A.3
All RFC 5869 SHA-256 vectors passed
```

**Vì sao test này đáng tin?** Các byte kỳ vọng lấy từ **RFC 5869**, không được tính bằng chính API đang kiểm tra. So sánh PRK và OKM phát hiện lỗi khác nhau ở hai pha; so sánh với Expand-only xác minh khả năng tách quy trình. Đối với những giá trị công khai của test vector, `Arrays.equals` là đủ để khẳng định tính đúng đắn. Khi phải so sánh **hai bí mật** trong thiết kế giao thức, cân nhắc `MessageDigest.isEqual` và một quy trình chống timing attack phù hợp, không dùng phép so sánh chuỗi `String.equals` tùy tiện.

Việc gọi `Arrays.fill` trong demo giảm thời gian giữ một số byte arrays, **không bảo đảm xóa mọi bản sao** đã có trong provider/JVM. Không coi đây là cơ chế secure memory erasure tuyệt đối.

## 8. Kiểm thử âm: đúng ngoại lệ, đúng giai đoạn

Không chỉ test đường thành công. Một bộ test mạnh cần cố tình đưa tham số không hợp lệ để xác minh API **từ chối** chúng theo hợp đồng.

Tạo file **`HkdfNegativeTests.java`**:

```java
import java.security.InvalidAlgorithmParameterException;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import javax.crypto.KDF;
import javax.crypto.spec.HKDFParameterSpec;
import javax.crypto.spec.SecretKeySpec;

public class HkdfNegativeTests {
    @FunctionalInterface
    interface CheckedAction {
        void run() throws Exception;
    }

    static void expect(
            String label,
            Class<? extends Throwable> expected,
            CheckedAction action) throws Exception {
        try {
            action.run();
        } catch (Throwable e) {
            if (expected.isInstance(e)) {
                System.out.println("PASS " + label);
                return;
            }
            throw new AssertionError(label + ": sai ngoại lệ", e);
        }
        throw new AssertionError(label + ": không ném ngoại lệ");
    }

    public static void main(String[] args) throws Exception {
        var ikm = HexFormat.of().parseHex("0b".repeat(22));
        var kdf = KDF.getInstance("HKDF-SHA256");

        expect("L=0 ở builder", IllegalArgumentException.class,
            () -> HKDFParameterSpec.ofExtract()
                .addIKM(ikm).thenExpand(new byte[0], 0));

        expect("null IKM", NullPointerException.class,
            () -> HKDFParameterSpec.ofExtract()
                .addIKM((byte[]) null));

        expect("null salt", NullPointerException.class,
            () -> HKDFParameterSpec.ofExtract()
                .addSalt((byte[]) null));

        expect("L=8161 ở provider",
            InvalidAlgorithmParameterException.class,
            () -> kdf.deriveData(HKDFParameterSpec.ofExtract()
                .addIKM(ikm).thenExpand(new byte[0], 8161)));

        expect("PRK ngắn ở provider",
            InvalidAlgorithmParameterException.class,
            () -> kdf.deriveData(HKDFParameterSpec.expandOnly(
                new SecretKeySpec(new byte[16], "HKDF"),
                new byte[0], 32)));

        expect("KDF không hỗ trợ", NoSuchAlgorithmException.class,
            () -> KDF.getInstance("HKDF-NONEXISTENT"));

        expect("target algorithm rỗng", NoSuchAlgorithmException.class,
            () -> kdf.deriveKey("", HKDFParameterSpec.ofExtract()
                .addIKM(ikm).thenExpand(new byte[0], 16)));

        expect("null spec", NullPointerException.class,
            () -> kdf.deriveData(null));

        System.out.println("All negative tests passed");
    }
}
```

Chạy:

```bash
javac HkdfNegativeTests.java
java HkdfNegativeTests
```

Các trường hợp trên đã được đối chiếu với API chuẩn trên **OpenJDK 25.0.1**. Về nguyên tắc, `IllegalArgumentException` xuất hiện tại bước dựng spec với `L <= 0`, trong khi yêu cầu `L = 8161` vẫn có thể tạo spec nhưng bị **provider từ chối khi derive**. **Đừng viết test yêu cầu mọi provider thứ ba dùng cùng message text**: hãy bắt **kiểu ngoại lệ có trong contract**, xem log/cause khi điều tra.

**Không nên tạo test yêu cầu một provider khác bắt buộc ném `UnsupportedOperationException` cho raw extraction** nếu bạn không có thiết bị khóa không extractable hoặc provider hỗ trợ trường hợp đó. Javadoc bảo đảm ngoại lệ đó **có thể xảy ra**, không phải sẽ xảy ra với `SunJCE` trong mọi thao tác.

## 9. Dẫn xuất khóa AES trong ứng dụng: ví dụ an toàn hơn

RFC A.1 có `L=42` để kiểm thử thuật toán, nhưng **không phải cấu hình AES**. Khi ứng dụng cần 256-bit AES key từ IKM mạnh, chọn `L = 32` và một nhãn `info` có nghĩa.

Tạo **`HkdfAesKey.java`**:

```java
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.KDF;
import javax.crypto.SecretKey;
import javax.crypto.spec.HKDFParameterSpec;

public class HkdfAesKey {
    public static void main(String[] args) throws Exception {
        SecureRandom random = new SecureRandom();

        // Demo: tạo root keying material ngẫu nhiên, đủ entropy.
        // Production có thể dùng shared secret từ giao thức key exchange.
        byte[] ikm = new byte[32];
        byte[] salt = new byte[32];
        random.nextBytes(ikm);
        random.nextBytes(salt);

        byte[] info = "my-app:v1:encrypt:aes-256"
            .getBytes(StandardCharsets.UTF_8);

        try {
            var spec = HKDFParameterSpec.ofExtract()
                .addIKM(ikm)
                .addSalt(salt)
                .thenExpand(info, 32);

            SecretKey key = KDF.getInstance("HKDF-SHA256")
                .deriveKey("AES", spec);

            // In metadata không bí mật, KHÔNG in key.getEncoded().
            System.out.println("Derived key algorithm: " + key.getAlgorithm());
            System.out.println("Requested key length: 256 bits");
        } finally {
            Arrays.fill(ikm, (byte) 0);
        }
    }
}
```

**Các điểm phải kiểm soát thêm trong production:**

- **Salt và info phải nhất quán** giữa các bên sử dụng cùng protocol; không tạo ngẫu nhiên lại salt khi cần tái tạo cùng khóa mà không lưu/truyền salt theo giao thức.
- **Không dùng lại cùng key cho nhiều mục đích** không liên quan. Đặt nhãn `info` có version, role, hướng truyền và purpose để domain separation.
- Nếu dùng `AES-GCM`, vẫn cần **nonce/IV đúng quy tắc, không được tái sử dụng với cùng key**; HKDF không tự cấp phát nonce hay mã hóa dữ liệu.
- `SecureRandom` ở đây chỉ tạo **IKM demo**. Nếu đã có một session secret từ giao thức, hãy dùng nguồn đó thay vì thay bằng random mới vô cớ.
- `SecretKey` có thể là khóa opaque; hạn chế trích xuất raw bytes trừ khi giao thức/thư viện thực sự cần.

## 10. Provider selection và tính nhất quán khi nâng cấp

`KDF.getInstance("HKDF-SHA256")` dùng cơ chế **JCA providers**. API có chính sách **delayed provider selection**: khi chưa chỉ rõ provider, lựa chọn có thể được hoãn đến khi gọi `deriveKey` hoặc `deriveData`, nhằm chọn provider xử lý được vật liệu khóa (ví dụ khóa trong phần cứng).

Theo Javadoc, gọi **`getProviderName()`** hoặc **`getParameters()`** **trước lần derive đầu tiên** có thể khiến một provider được chọn sớm và **không đổi được nữa**; provider đó có thể không hỗ trợ non-extractable IKM của HSM. Vì vậy:

1. Tạo KDF theo algorithm; để provider chọn khi nhận toàn bộ spec/key material nếu không cần ràng buộc cứng.
2. **Không bắt buộc log provider trước khi derive**; nếu cần quan sát, lấy tên sau khi derive hoàn tất.
3. Nếu hệ thống yêu cầu FIPS/HSM/provider cụ thể, cấu hình/chọn provider theo chính sách tổ chức và kiểm thử riêng.
4. **Không giả định `KDF` thread-safe**: Javadoc nói các phương thức không mặc định an toàn cho truy cập đồng thời. Tạo instance riêng cho mỗi luồng/tác vụ hoặc đồng bộ theo contract provider.
5. Chạy lại test vectors và các trường hợp non-extractable khi đổi **JDK, provider, thiết bị khóa, FIPS mode**.

**JDK 25** bổ sung HKDF cho **SunPKCS11** trong một số cấu hình; điều đó **không đồng nghĩa mọi token PKCS#11 đều hỗ trợ đúng cơ chế/key material**. Kiểm thử trên hardware/provider thực tế và không ép raw extraction để “xác minh” một khóa được thiết kế không xuất.

## 11. Chiến lược kiểm thử đầy đủ trong CI/CD

Một chương trình đúng về crypto phải được kiểm chứng ở **cả hai lớp**:

### 11.1. Bộ test chức năng

| Nhóm | Kiểm tra | Kết quả mong đợi |
| --- | --- | --- |
| **RFC known-answer** | A.1 SHA-256 với salt/info có dữ liệu | PRK/OKM khớp byte-for-byte |
| **Dữ liệu dài** | A.2 với IKM/salt/info 80 byte | PRK/OKM khớp RFC |
| **Salt/info trống** | A.3 | PRK/OKM khớp RFC |
| **Phân tách pha** | `extractOnly()` rồi `expandOnly()` | Trùng `thenExpand()` |
| **Boundary** | `L=1`, `L=8160` | Kết quả đúng số byte trên provider có hỗ trợ |
| **Boundary lỗi** | `L=0`, `L=8161` | Từ chối đúng pha và loại exception |
| **Null/encoding** | `addIKM(null)`, `addSalt(null)`, UTF-8, hex sai | Không silently thay bằng zero/key khác |
| **Domain separation** | Cùng IKM/salt nhưng `info` khác | Đầu ra khác theo xác suất mật mã rất cao; kiểm tra known values khi cần |
| **Provider** | `SunJCE`/HSM/PKCS#11 nếu triển khai | Thuật toán, extractability, exception và cấu hình đúng |
| **Security** | Test lỗi không chứa key bytes trong logs/artifacts | Không lộ secret |

### 11.2. Positive test không đủ, cần âm và test tính ổn định

- **Input parser:** nếu nhận hex từ test fixture, `HexFormat.parseHex` phải đúng mọi ký tự; chuỗi hex sai phải làm test **fail**, không được bỏ qua byte lỗi.
- **Provider portability:** cùng RFC vector phải cho cùng bytes, trừ khi provider **không hỗ trợ thuật toán** thì phải fail rõ ràng.
- **Regression:** nếu đổi codec, encoding hoặc thứ tự `addIKM`/`addSalt`, test A.1/A.2 bắt mismatch.
- **Negative:** bắt đúng exception từ builder/provider; không “fix” bằng cách truncate `L` mà không thông báo.
- **Crypto hygiene:** test không in IKM/PRK/OKM hoặc secret được tạo ngẫu nhiên trong runtime; RFC public vector là ngoại lệ dành cho phát triển.
- **Tách môi trường:** một số provider chỉ có trong deployment production; không coi thành công với `SunJCE` là bằng chứng hardware provider chắc chắn tương thích.

**Một test vector công khai có thể chứng minh mã hóa đúng thuật toán**, nhưng **không chứng minh giao thức an toàn hoàn toàn**: còn cần threat model, IKM source, key lifecycle, nonce policy và cơ chế xác thực/ủy quyền.

## 12. Những hiểu lầm thường gặp

### “Đã có `KDF` nên có thể dùng HKDF trực tiếp trên mật khẩu”

**Sai.** HKDF không thêm entropy và không có chi phí chủ đích để chống password guessing như KDF dành cho password. Cần đánh giá password KDF phù hợp.

### “`L=32` là khóa 32 bit”

**Sai.** `L` tính bằng byte. `32 byte = 256 bit`.

### “`thenExpand` tự kiểm tra mọi giới hạn trước khi trả spec”

**Sai.** Builder chặn `L <= 0`, nhưng giới hạn `255 × HashLen` và độ dài PRK có thể được **provider kiểm tra tại `deriveData/deriveKey`**.

### “Salt và info có thể đảo chỗ vì đều là `byte[]`”

**Sai.** Salt tham gia **Extract**, info tham gia **Expand**. Đảo chỗ vẫn có thể trả một byte[] dài đúng nhưng **khác RFC/protocol**.

### “Khóa có `SecretKey.getEncoded()` luôn có dữ liệu”

**Sai.** Khóa trên phần cứng/non-extractable có thể trả `null`; dùng API `deriveKey` và policy bảo vệ khóa thay vì bắt buộc xuất raw bytes.

### “Chỉ cần output 42 bytes là test RFC 5869 A.1 đã pass”

**Sai.** Phải so **từng byte** của PRK và OKM với test vector công khai.

### “Thử KDF yếu hơn nếu `HKDF-SHA256` không có provider”

**Sai.** Không tự động chuyển sang `HKDF-SHA1` hoặc thuật toán khác khi provider thiếu. Phải **fail closed** và sửa cấu hình.

### “Log ngoại lệ toàn bộ sẽ giúp debug an toàn”

**Không luôn đúng.** Một số ứng dụng tự ghép secret bytes vào thông điệp lỗi hoặc request metadata. Log tối thiểu metadata cần thiết, bảo vệ trace, xóa secret khỏi message và log sink.

### “JDK 24 API preview nên chưa thể dùng KDF lâu dài”

**Không còn đúng.** `KDF` đã **chuẩn hóa từ Java 25** (JEP 510); khi nâng cấp ứng dụng mới, ưu tiên API chuẩn.

## 13. Bài tập và câu hỏi kiểm tra

1. **Boundary:** Với `HKDF-SHA256`, tính giới hạn `L` tối đa. `L=0` bị chặn ở builder hay provider? `L=8161` lỗi ở đâu?
2. **RFC:** Cho IKM gồm 22 byte `0b`, salt `000102...0c`, info `f0f1...f9`, `L=42`. Test phải đối chiếu những giá trị nào ngoài chiều dài?
3. **Salt:** Điều gì khác nhau giữa `addSalt((byte[])null)` và không gọi `addSalt`?
4. **API:** Phân biệt `deriveData` và `deriveKey("AES", ...)` với trường hợp hardware key không thể trích xuất.
5. **Trình tự:** Tại sao không nên gọi `getProviderName()` trước khi KDF sử dụng IKM từ HSM?
6. **Tái lập:** Nếu cùng IKM và salt nhưng hai người dùng khác vai trò client/server, cần làm gì với `info` để giảm nguy cơ dùng chung một khóa?
7. **Migration:** Một dự án Java 24 chạy `javac --enable-preview --release 24` để gọi `KDF`. Trên Java 25+, có cần giữ flag không? Vì sao?
8. **Lỗi thuật toán:** Phân biệt `NoSuchAlgorithmException` của `KDF.getInstance("...")` và của `KDF.deriveKey("...",...)`.
9. **Bảo mật:** Vì sao test bằng một known-answer vector công khai vẫn không đủ để kết luận ứng dụng bảo vệ khóa AES khỏi bị lộ?

**Gợi ý đáp án:** (1) `8160` byte, builder chặn `0` còn provider chặn `8161`; (2) so **PRK 32 byte** và **OKM 42 byte**; (3) `null` ném `NullPointerException`, vắng salt là trường hợp RFC cho phép; (4) `deriveKey` tránh yêu cầu raw extraction; (5) delayed provider selection có thể bị khóa sớm; (6) domain-separate info bằng nhãn role/direction/version; (7) không, API đã chuẩn hóa; (8) thiếu KDF provider so với tên khóa đích không hợp lệ.

## 14. Chạy theo JDK và tài liệu chính thức

### Java 24: API preview để đối chiếu lịch sử

Nếu **thực sự đang dùng compiler/runtime JDK 24**:

```bash
javac --enable-preview --release 24 HkdfRfcVectors.java
java --enable-preview HkdfRfcVectors

# Hoặc source-file mode:
java --enable-preview --source 24 HkdfRfcVectors.java
```

**Không dùng `--enable-preview --release 24` với `javac` của JDK 25/26/27**: cờ preview chỉ hỗ trợ đúng mức phiên bản của compiler đang chạy. Với JDK 25+, KDF là **API chuẩn** và không cần preview.

### Java 25 trở lên: mã chuẩn

```bash
java --version
javac HkdfRfcVectors.java HkdfNegativeTests.java HkdfAesKey.java
java HkdfRfcVectors
java HkdfNegativeTests
java HkdfAesKey
```

**Nguồn tài liệu:**

- [OpenJDK JEP 478 — Key Derivation Function API (Preview)](https://openjdk.org/jeps/478): trạng thái preview trong Java 24.
- [OpenJDK JEP 510 — Key Derivation Function API](https://openjdk.org/jeps/510): chuẩn hóa từ Java 25, không thay đổi API chính.
- [Oracle JDK 25 — `javax.crypto.KDF`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/KDF.html): các phương thức `getInstance`, `deriveKey`, `deriveData`, exceptions và delayed provider selection.
- [Oracle JDK 25 — `HKDFParameterSpec`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/spec/HKDFParameterSpec.html) và [`Builder`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/spec/HKDFParameterSpec.Builder.html): cách tạo tham số, kiểm tra `length`, hành vi với input.
- [Oracle JDK 25 — Security Developer's Guide](https://docs.oracle.com/en/java/javase/25/security/security-developer-guide.html): thực hành KDF/HKDF và provider framework.
- [Oracle JDK 26 — `javax.crypto.KDF`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/crypto/KDF.html): xác minh API chuẩn vẫn áp dụng trên JDK mới.
- [RFC 5869 — HMAC-based Extract-and-Expand Key Derivation Function](https://www.rfc-editor.org/rfc/rfc5869.html): thuật toán, giới hạn output và **Appendix A test vectors** (A.1/A.2/A.3).
- [Inside Java — JDK 25 Security Enhancements](https://inside.java/2025/09/24/jdk25-security-enhancements/): xác nhận JEP 510 chuẩn hóa API không đổi và tình trạng hệ sinh thái crypto.

**Ghi nhớ:** Với **JDK 25+**, `javax.crypto.KDF` và `HKDFParameterSpec` là **API chuẩn**. Để derive HKDF đúng, phải kiểm tra **đầu vào có entropy phù hợp, salt/info/byte encoding, output length và khóa đích**, xử lý đúng **exception của builder lẫn provider**, rồi đối chiếu **PRK và OKM theo test vector RFC 5869**. Không bao giờ dùng test pass như lý do để bỏ qua threat model, quản lý secret hoặc fail-closed behavior.
