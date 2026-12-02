# JEP 478: Key Derivation Function API ở trạng thái preview

> **Tình trạng cập nhật — 29/11/2026.** [JEP 478 — Key Derivation Function API (Preview)](https://openjdk.org/jeps/478) được giới thiệu trong **Java 24** dưới dạng **preview**. Nhưng đến **Java 25 LTS**, API đã được **chuẩn hóa theo [JEP 510](https://openjdk.org/jeps/510)** và vẫn có trong **JDK 26/27**. Vì yêu cầu của module là chỉ dạy kiến thức **còn áp dụng hiện nay**, các ví dụ dưới đây sử dụng **API chính thức trên JDK 25+**, không thêm `--enable-preview`. Tên bài nhắc trạng thái *lúc JEP 478 xuất hiện*, **không** có nghĩa KDF API vẫn preview ở JDK mới.

## 1. Vì sao Java cần Key Derivation Function API?

Một ứng dụng có thể nhận được **input keying material (IKM)** từ nguồn đã bảo vệ, ví dụ một bí mật chia sẻ qua thuật toán key agreement, key encapsulation mechanism (KEM), hoặc một master secret có entropy đủ mạnh. Từ IKM, ứng dụng cần **dẫn xuất các khóa con** cho nhiều mục đích:

- Khóa **AES-GCM** để mã hóa dữ liệu.
- Khóa **HMAC-SHA256** để xác thực một thông điệp theo giao thức riêng.
- Khóa khác nhau cho chiều truyền **client → server** và **server → client**.
- Một khóa cho từng phiên hoặc từng ngữ cảnh, hạn chế sử dụng trực tiếp IKM gốc ở nhiều nơi.

Nếu tự ghép `MessageDigest`, `Mac`, chuỗi byte và các lần hash mà không tuân thủ một KDF được chuẩn hóa, hệ thống dễ gặp lỗi **domain separation, chiều dài đầu ra, thông số salt/info** hoặc nhầm lẫn giữa các key derivation steps.

**KDF API** cung cấp một *engine class* theo mô hình Java Cryptography Architecture (JCA): ứng dụng chọn một **thuật toán KDF**, truyền **tham số dẫn xuất** phù hợp, nhận về **`SecretKey`** hoặc dãy byte dẫn xuất. Việc triển khai thuật toán được xử lý qua **security providers**, tương tự `Cipher`, `Mac` và `KeyAgreement`.

### KDF nằm ở đâu trong luồng mật mã?

```text
Nguồn IKM có entropy cao
 (KEM / ECDH / master secret đã được tạo an toàn)
              │
              ▼
      HKDF-Extract(IKM, salt)
              │
              ▼
           PRK
     (pseudorandom key)
              │
      ┌───────┴─────────┐
      ▼                 ▼
HKDF-Expand(PRK,    HKDF-Expand(PRK,
 "app:aes:v1",32)    "app:mac:v1",32)
      │                 │
      ▼                 ▼
  khóa AES         khóa HMAC
 (SecretKey)       (SecretKey)
```

**KDF không tạo ra entropy từ hư không.** Nếu IKM dễ đoán, ví dụ mật khẩu `"123456"`, dẫn xuất bằng HKDF không làm đầu vào trở thành bí mật mạnh. **HKDF không phải password hashing/password-stretching**: mật khẩu người dùng cần KDF chuyên dụng làm chậm tấn công offline, như **Argon2id** khi có implementation đáng tin cậy và phù hợp chính sách, hoặc một giải pháp PBKDF2 được cấu hình đúng theo yêu cầu tương thích/chính sách bảo mật.

### Sau bài học, bạn có thể

1. Phân biệt **Java 24 preview JEP 478** với **Java 25+ final JEP 510**.
2. Hiểu vai trò của `javax.crypto.KDF`, `KDFParameters`, `HKDFParameterSpec` và security provider.
3. Biết khi nào dùng `deriveKey("AES", spec)` và `deriveData(spec)`.
4. Thiết kế `IKM`, `salt`, `info` và độ dài đầu ra cho HKDF-SHA256 theo RFC 5869.
5. Biên dịch/chạy ví dụ Java 25+ không cần preview, kiểm tra kết quả qua **test vector RFC 5869**.
6. Phòng tránh việc dùng HKDF sai cho mật khẩu, lộ key material, tái sử dụng cùng ngữ cảnh hoặc nhầm KDF với ML-KEM/ML-DSA.

## 2. Trạng thái qua các phiên bản Java

| JDK | Trạng thái | API và định hướng sử dụng |
|---|---|---|
| **Java 24** | **JEP 478 — Preview** | Giới thiệu KDF API và hỗ trợ HKDF; ứng dụng viết cho đúng JDK 24 preview cần biên dịch/chạy với `--enable-preview`. |
| **Java 25 LTS** | **JEP 510 — Final** | Chính thức hóa KDF API; **không cần preview flag**. Thiết kế và API cơ bản của JEP 478 được giữ nguyên trong lần final này. |
| **Java 26 / Java 27** | **API chính thức, tiếp tục hỗ trợ** | `javax.crypto.KDF` và `HKDFParameterSpec` vẫn có; theo dõi provider và thuật toán theo JDK bản đang chạy. |
| **Java 21 LTS** | Chưa có API chuẩn `javax.crypto.KDF` | Không thể dùng mã nguồn Java 25 gọi `KDF` rồi biên dịch `--release 21`; nếu giữ baseline JDK 21, cần thư viện/giải pháp crypto đáng tin cậy phù hợp riêng. |

**Khuyến nghị sử dụng hiện nay:** nếu ứng dụng đã có baseline **JDK 25 LTS** hoặc mới hơn, dùng `KDF` chính thức. Không chèn `--enable-preview` chỉ vì ví dụ về KDF có nguồn gốc từ JEP 478. Một JDK khác phiên bản có thể đổi provider preference hoặc tích hợp thuật toán mới; nên kiểm thử đúng bản JVM phân phối.

JEP 478 được xây dựng trong bối cảnh mở rộng API mật mã hậu lượng tử, nhưng **JEP 478 không tự triển khai ML-KEM hoặc ML-DSA**. Java 24 cũng có [JEP 496 (ML-KEM)](https://openjdk.org/jeps/496) và [JEP 497 (ML-DSA)](https://openjdk.org/jeps/497), vốn là **hai khả năng khác**. KDF có thể giúp xử lý key material sau quá trình trao đổi/encapsulation, chứ không thay thế primitive trao đổi khóa hoặc chữ ký.

## 3. Các thành phần của KDF API chính thức

Trên JDK 25+, các kiểu quan trọng gồm:

| Kiểu/phương thức | Package | Chức năng |
|---|---|---|
| `KDF` | `javax.crypto` | *Engine class* tạo bằng `KDF.getInstance(algorithm)`; thực hiện dẫn xuất. |
| `KDFParameters` | `javax.crypto` | Interface đại diện cho các **tham số khởi tạo KDF** (khác với tham số của từng lần dẫn xuất). |
| `AlgorithmParameterSpec` | `java.security.spec` | Interface tổng quát của **tham số dẫn xuất** truyền cho `deriveKey`/`deriveData`. |
| `HKDFParameterSpec` | `javax.crypto.spec` | Các tham số chuẩn cho **HKDF-Extract**, **HKDF-Expand** và **Extract-then-Expand**. |
| `HKDFParameterSpec.Builder` | `javax.crypto.spec` | Tạo `Extract` / `ExtractThenExpand`; hỗ trợ `addIKM`, `addSalt`. |
| `SecretKey` | `javax.crypto` | Đại diện khóa bí mật sau khi dẫn xuất, có thể được đưa thẳng vào `Cipher`/`Mac`. |
| `Provider` | `java.security` | Đơn vị triển khai thuật toán; được JCA/JCE chọn theo chính sách provider. |

### Hai kết quả đầu ra khác nhau

```java
KDF hkdf = KDF.getInstance("HKDF-SHA256");

// Có kết quả dạng SecretKey cho thuật toán mà ta dự định dùng.
SecretKey aesKey = hkdf.deriveKey("AES", derivationSpec);

// Khi giao thức thật sự cần dữ liệu dẫn xuất dưới dạng byte[].
byte[] raw = hkdf.deriveData(derivationSpec);
```

Đây là **trích đoạn minh họa**: `derivationSpec` phải được xây dựng trước. `deriveKey("AES", ...)` tạo một `SecretKey` có **tên thuật toán khóa là AES**; nó **không tự thực hiện AES encryption**. `deriveData` trả **raw bytes** và có thể bị provider từ chối bằng `UnsupportedOperationException` nếu key material nằm trong phần cứng/bên thứ ba và **không thể trích xuất**.

**Lưu ý:** `"HKDF-SHA256"` là tên **thuật toán dẫn xuất**, còn `"AES"` là tên **thuật toán của khóa đầu ra**. Không dùng `KDF.getInstance("AES")` hay nhầm `deriveKey("HKDF-SHA256", ...)` với việc chọn AES key.

### Các tên HKDF đã có trong JDK 25+

Theo Java Security Standard Algorithm Names và provider SunJCE, các thuật toán phổ biến:

| Tên cho `KDF.getInstance` | Hash/HMAC dùng trong HKDF | `HashLen` | Giới hạn đầu ra một lần Expand |
|---|---|---|---|
| `HKDF-SHA256` | HMAC-SHA256 | 32 bytes | 255 × 32 = **8.160 bytes** |
| `HKDF-SHA384` | HMAC-SHA384 | 48 bytes | 255 × 48 = **12.240 bytes** |
| `HKDF-SHA512` | HMAC-SHA512 | 64 bytes | 255 × 64 = **16.320 bytes** |

HKDF tuân theo [RFC 5869](https://www.rfc-editor.org/rfc/rfc5869); độ dài `L` là **số byte**, không phải số bit. Ví dụ khóa **AES-256 = 256 bit = 32 byte**, nên tham số cuối `thenExpand(info, 32)`.

**Không hiểu giới hạn 8.160 byte thành “nên sinh một key dài tối đa”.** Mục tiêu là dẫn xuất key material vừa đủ cho giao thức. Nếu cần nhiều khóa con, nên áp dụng **context/domain separation** qua `info` và định dạng protocol rõ, không cắt một chuỗi dài tùy ý rồi mặc định các khóa sử dụng được hoán đổi.

## 4. HKDF theo RFC 5869: Extract và Expand

HKDF gồm hai bước:

1. **Extract:** dùng `salt` và `IKM` để tạo `PRK = HMAC-Hash(salt, IKM)`, với `PRK` dài `HashLen` bytes. Salt là dữ liệu bổ sung, thông thường **không cần giữ bí mật**.
2. **Expand:** sử dụng `PRK`, `info` (nhãn/bối cảnh) và độ dài `L` để tạo **output keying material (OKM)**, có thể dùng làm khóa bí mật.

```text
Input:
  IKM  = secret gốc đủ entropy
  salt = dữ liệu context/salt (nên chọn ngẫu nhiên khi giao thức cho phép)
  info = nhãn chức năng + protocol version + chiều truyền + định danh context
  L    = số byte output cần thiết

Extract:
  PRK = HMAC-Hash(salt, IKM)

Expand:
  OKM = HKDF-Expand(PRK, info, L)

Output:
  SecretKey hoặc byte[] (tùy deriveKey/deriveData)
```

### Vai trò riêng của ba tham số

| Tham số | Nguồn gốc và vai trò | Nguy cơ nếu dùng sai |
|---|---|---|
| **IKM** | Một bí mật có entropy đủ cao, từ key agreement/KEM/master secret. | HKDF không cứu được bí mật quá yếu hoặc đã bị lộ; không tự đưa password dễ đoán vào HKDF. |
| **Salt** | Đầu vào cho bước extract; có thể dùng giá trị ngẫu nhiên đúng theo protocol. | Không nhầm salt với secret; cần **cùng salt** nếu hai phía phải tính cùng khóa. Không tái sinh salt rồi kỳ vọng giải mã được dữ liệu cũ. |
| **Info** | Đặt ngữ cảnh/domain separation cho mỗi khóa con. | Nếu reuse info cho hai mục đích trên cùng IKM/salt/length, có thể vô ý **dẫn xuất cùng khóa**. |
| **Length (L)** | Số **byte** output cần dùng; phải phù hợp thuật toán đích và RFC limit. | Nhầm bit với byte hoặc yêu cầu vượt giới hạn sẽ gây lỗi hoặc chọn độ mạnh khác dự kiến. |

**Không dùng `info` hoặc `salt` làm vật thay thế cho cơ chế xác thực, freshness của protocol hay nonce của AES-GCM.** Đặc biệt, **nonce/IV của AES-GCM là tham số mã hóa riêng**, không phải “đã có salt nên khỏi cần nonce”.

Trong ví dụ học tập, ta dùng `SecureRandom` cho IKM và salt để không đưa mật khẩu thật vào mã nguồn. Trong protocol thực, IKM thường đến từ cơ chế trao đổi khóa đã xác thực; entropy và ranh giới tin cậy phải được chứng minh độc lập.

## 5. Ví dụ đầy đủ trên JDK 25+: HKDF-SHA256 dẫn xuất khóa AES-GCM

Ví dụ này **chạy được trên JDK 25+** và bao gồm các bước: tạo IKM ngẫu nhiên → thêm salt và info → dẫn xuất khóa AES-256 → dùng khóa với `Cipher` → kiểm tra giải mã. Chương trình **không in** IKM, khóa dẫn xuất hoặc ciphertext nhạy cảm.

Tạo tệp **`HkdfAesDemo.java`**:

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.security.spec.AlgorithmParameterSpec;
import java.util.Arrays;
import javax.crypto.Cipher;
import javax.crypto.KDF;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.HKDFParameterSpec;

public final class HkdfAesDemo {
    private static final SecureRandom RNG = new SecureRandom();

    private static byte[] randomBytes(int length) {
        byte[] result = new byte[length];
        RNG.nextBytes(result);
        return result;
    }

    private static SecretKey aesKey(byte[] ikm, byte[] salt)
            throws GeneralSecurityException {
        // Nhãn cố định, có mục đích rõ ràng và không chứa bí mật.
        byte[] info = "demo:v1:aes-gcm:key"
                .getBytes(StandardCharsets.UTF_8);

        AlgorithmParameterSpec spec = HKDFParameterSpec.ofExtract()
                .addIKM(ikm)
                .addSalt(salt)
                .thenExpand(info, 32);   // AES-256: 32 bytes

        KDF kdf = KDF.getInstance("HKDF-SHA256");
        return kdf.deriveKey("AES", spec);
    }

    public static void main(String[] args)
            throws GeneralSecurityException {
        byte[] ikm = randomBytes(32);
        byte[] salt = randomBytes(32);
        byte[] nonce = randomBytes(12); // IV cho một lần AES-GCM encrypt

        try {
            SecretKey key = aesKey(ikm, salt);
            byte[] plaintext = "Xin chào từ Java 25"
                    .getBytes(StandardCharsets.UTF_8);

            Cipher encrypt = Cipher.getInstance("AES/GCM/NoPadding");
            encrypt.init(Cipher.ENCRYPT_MODE, key,
                    new GCMParameterSpec(128, nonce));
            byte[] ciphertext = encrypt.doFinal(plaintext);

            Cipher decrypt = Cipher.getInstance("AES/GCM/NoPadding");
            decrypt.init(Cipher.DECRYPT_MODE, key,
                    new GCMParameterSpec(128, nonce));
            byte[] recovered = decrypt.doFinal(ciphertext);

            System.out.println("KDF = HKDF-SHA256");
            System.out.println("Key algorithm = " + key.getAlgorithm());
            System.out.println("GCM round trip = "
                    + MessageDigest.isEqual(plaintext, recovered));

            // Khác nhãn => key material cho một mục đích khác.
            byte[] macInfo = "demo:v1:mac:key"
                    .getBytes(StandardCharsets.UTF_8);
            AlgorithmParameterSpec macSpec = HKDFParameterSpec.ofExtract()
                    .addIKM(ikm)
                    .addSalt(salt)
                    .thenExpand(macInfo, 32);
            byte[] macMaterial = KDF.getInstance("HKDF-SHA256")
                    .deriveData(macSpec);
            System.out.println("MAC material bytes = " + macMaterial.length);

            // Chỉ cố gắng dọn các byte[] do chương trình trực tiếp giữ.
            Arrays.fill(macMaterial, (byte) 0);
            Arrays.fill(plaintext, (byte) 0);
            Arrays.fill(recovered, (byte) 0);
        } finally {
            Arrays.fill(ikm, (byte) 0);
            Arrays.fill(salt, (byte) 0);
            Arrays.fill(nonce, (byte) 0);
        }
    }
}
```

**Bash (Linux/macOS):**

```bash
java -version
javac --release 25 HkdfAesDemo.java
java HkdfAesDemo
```

**PowerShell (Windows):**

```powershell
java -version
javac --release 25 HkdfAesDemo.java
java HkdfAesDemo
```

Đầu ra dự kiến (không chứa bí mật):

```text
KDF = HKDF-SHA256
Key algorithm = AES
GCM round trip = true
MAC material bytes = 32
```

### Vì sao ví dụ an toàn hơn việc in khóa ra màn hình?

- **IKM/salt:** `new SecureRandom()` tạo giá trị cho lần chạy ví dụ, không hardcode vào source hoặc log. **Salt có thể public**, nhưng IKM là bí mật.
- **`info`:** hai nhãn khác nhau tách ngữ cảnh AES và HMAC. Dùng mã hóa UTF-8 nhất quán, nên thêm version/protocol identifier trong giao thức thật.
- **`deriveKey("AES", ...)`:** trả về `SecretKey` để đưa **trực tiếp** vào `Cipher`, không bắt buộc phải gọi `key.getEncoded()` và tự tạo lại `SecretKeySpec`.
- **`deriveData(...)`:** chỉ dùng khi thật sự cần **raw derived bytes**; ví dụ minh họa độ dài chứ không công bố giá trị.
- **`nonce`:** AES-GCM yêu cầu mỗi lần mã hóa với **cùng một khóa** phải dùng IV/nonce **không tái sử dụng**. Ngẫu nhiên 12 byte phù hợp để minh họa một lần mã hóa; ứng dụng thực cần chính sách quản lý nonce theo số lượng thông điệp và chuẩn giao thức.
- **`Arrays.fill`:** có thể giảm thời gian tồn tại của **một vài bản sao byte[] do ta trực tiếp quản lý**, nhưng **không xóa chắc chắn mọi bản sao** bên trong `SecretKey`, `HKDFParameterSpec`, JVM, JIT hoặc provider. Nếu bảo vệ khóa mức cao, dùng hardware-backed key store/provider phù hợp.

**Giới hạn thực tế:** mỗi lần chạy ở ví dụ đều tạo IKM và salt **mới**, nên không thể lấy khóa từ một lần chạy khác để giải mã ciphertext của lần trước. Trong giao thức sản phẩm phải có cơ chế trao đổi/lưu salt và đảm bảo cả hai phía có **cùng IKM**, cùng protocol labels và tham số, đồng thời **xác thực bên đối tác**. Đừng tự biến ví dụ này thành một protocol mã hóa lưu trữ hoàn chỉnh.

### Vì sao dùng hai đối tượng KDF?

Ví dụ gọi `KDF.getInstance("HKDF-SHA256")` riêng cho việc tạo `SecretKey` và việc dẫn xuất raw data. Theo Javadoc, **`KDF` mặc định không được bảo đảm thread-safe**. Trong thực tế có thể tái sử dụng tuần tự nếu provider cho phép, nhưng dùng các đối tượng riêng giúp ranh giới thao tác rõ hơn và tránh việc vô tình chia sẻ cùng một KDF cho nhiều worker đồng thời.

## 6. Ba cách cấu hình `HKDFParameterSpec`

Interface `HKDFParameterSpec` chuẩn hóa ba dạng thao tác trong RFC 5869:

| Dạng | Tạo tham số | Kết quả/chức năng |
|---|---|---|
| **Extract-only** | `HKDFParameterSpec.ofExtract().addIKM(ikm).addSalt(salt).extractOnly()` | Tạo **PRK** từ IKM và salt. |
| **Expand-only** | `HKDFParameterSpec.expandOnly(prk, info, length)` | Dẫn xuất OKM từ một **PRK đã có**. |
| **Extract-then-Expand** | `HKDFParameterSpec.ofExtract().addIKM(ikm).addSalt(salt).thenExpand(info, length)` | Thực hiện hai bước nối tiếp trong **một lần gọi**. |

Đối với ứng dụng cần một khóa phiên từ IKM và salt, thường chọn **Extract-then-Expand** để giảm khả năng xử lý sai PRK và giữ code ngắn. Hai dạng tách rời có ích khi một giao thức thật sự cần **giữ PRK cho nhiều Expand** hoặc khi một phần IKM nằm trong thiết bị bảo mật.

### Dẫn xuất Extract-only

```java
KDF kdf = KDF.getInstance("HKDF-SHA256");
var extractSpec = HKDFParameterSpec.ofExtract()
        .addIKM(ikm)
        .addSalt(salt)
        .extractOnly();

byte[] prk = kdf.deriveData(extractSpec); // 32 bytes với SHA-256
```

Đây là **đoạn trích**, cần khai báo `ikm`/`salt` (đầu vào đủ entropy) và import các class như trong ví dụ mục 5. `PRK` là **key material bí mật**, không phải dữ liệu public; không nên in vào log hoặc lưu dưới dạng plaintext.

### Dẫn xuất Expand-only

```java
// Nếu prk là byte[] nhận được bằng một bước Extract hợp lệ trước đó:
SecretKey prkKey = new SecretKeySpec(prk, "HmacSHA256");
var expandSpec = HKDFParameterSpec.expandOnly(
        prkKey, "demo:v1:another-purpose"
                .getBytes(StandardCharsets.UTF_8), 32);
SecretKey derived = KDF.getInstance("HKDF-SHA256")
        .deriveKey("AES", expandSpec);
```

`SecretKeySpec` có package `javax.crypto.spec`. Đoạn trên minh họa **quan hệ API**, không nên trích xuất PRK ra `byte[]` nếu provider/HSM có thể xử lý trực tiếp một `SecretKey` không xuất được. `expandOnly` yêu cầu PRK đủ dài (ít nhất `HashLen`), còn `thenExpand` kiểm tra giới hạn `L <= 255 × HashLen` và `L > 0`.

### Hỗ trợ nhiều IKM hoặc salt pieces

`HKDFParameterSpec.Builder` có các overload:

```java
.addIKM(byte[] part)
.addIKM(SecretKey part)
.addSalt(byte[] part)
.addSalt(SecretKey part)
```

Các lệnh có thể được gọi nhiều lần; mục đích là hỗ trợ **input keying material từ nhiều phần** (ví dụ kết hợp phần nằm trong hardware token với phần trong bộ nhớ), giúp tránh xuất bí mật ra `byte[]` không cần thiết. Builder giữ chúng theo thứ tự được thêm và implementation xử lý theo hợp đồng HKDF.

**Không ghép các bí mật từ nhiều nguồn bằng phương thức tự nghĩ ra rồi giả định là hybrid cryptography an toàn.** Nếu triển khai **hybrid KEM/TLS/HPKE**, phải tuân thủ **định dạng/labels và combiner được protocol quy định**, không chỉ gọi `addIKM` theo thứ tự tùy ý.

## 7. Phân biệt `KDFParameters` và `AlgorithmParameterSpec`

Hai kiểu đều liên quan “parameters”, nhưng có vai trò **khác nhau**:

```java
// Cấp 1: tham số khởi tạo engine/provider, nếu thuật toán cần.
KDF kdf = KDF.getInstance("HKDF-SHA256");

// Cấp 2: dữ liệu IKM, salt, info, length cho lần dẫn xuất.
AlgorithmParameterSpec spec = HKDFParameterSpec.ofExtract()
        .addIKM(ikm)
        .addSalt(salt)
        .thenExpand(info, 32);

SecretKey key = kdf.deriveKey("AES", spec);
```

`KDF.getInstance(String, KDFParameters)` (và những overload có provider) dành cho **khởi tạo** những KDF thực sự cần nhóm tham số ban đầu. Ví dụ HKDF phổ biến thường không cần truyền `KDFParameters` riêng; **`HKDFParameterSpec` là `AlgorithmParameterSpec` cho bước derive**, không phải một instance của `KDFParameters` để ép vào `getInstance`.

| Khi nào | API |
|---|---|
| Chọn thuật toán KDF | `KDF.getInstance("HKDF-SHA256")` |
| Chọn provider có chủ đích | `KDF.getInstance(algorithm, provider)` |
| Cấu hình tham số khởi tạo KDF, nếu cần | `KDF.getInstance(algorithm, KDFParameters)` |
| Cấu hình IKM/salt/info và số byte output | `HKDFParameterSpec` / `AlgorithmParameterSpec` |
| Lấy `SecretKey` cho `Cipher`/`Mac` | `kdf.deriveKey("AES", spec)` hoặc tên khóa phù hợp |
| Lấy raw bytes khi giao thức thật sự cần | `kdf.deriveData(spec)` |

Phân tầng rõ giúp tránh lỗi API khi chuyển từ mã preview Java 24 sang API final Java 25+: **đừng “đưa HKDFParameterSpec vào getInstance”** nếu overload yêu cầu `KDFParameters`.

## 8. Kiểm thử liên thông bằng RFC 5869: không chỉ xem độ dài khóa

Một phép thử `deriveData` trả về 32/42 bytes **chưa đủ** để xác minh thuật toán dùng đúng salt, info, hash và thứ tự xử lý IKM. **RFC 5869 Appendix A.1** cung cấp bộ dữ liệu công khai với **PRK** và **OKM** dự kiến cho HKDF-SHA256.

Test vector số 1:

| Tham số | Giá trị test công khai |
|---|---|
| `IKM` | 22 bytes, mỗi byte bằng `0x0b` |
| `salt` | `000102030405060708090a0b0c` |
| `info` | `f0f1f2f3f4f5f6f7f8f9` |
| `L` | 42 bytes |
| `PRK` | `077709362c2e32df0ddc3f0dc47bba6390b6c73bb50f9c3122ec844ad7c2b3e5` |
| `OKM` | `3cb25f25faacd57a90434f64d0362f2a2d2d0a90cf1a5a4c5db02d56ecc4c5bf34007208d5b887185865` |

Chỉ những **hex strings trong test vector** mới được công khai trong ví dụ. Trong hệ thống thực, **không** in hex của PRK/OKM, key hoặc IKM ra stdout, application logs, metrics hay exception messages.

Tạo tệp **`HkdfRfc5869Test.java`**:

```java
import java.security.MessageDigest;
import java.util.Arrays;
import java.util.HexFormat;
import javax.crypto.KDF;
import javax.crypto.spec.HKDFParameterSpec;

public final class HkdfRfc5869Test {
    static void assertSame(String name, byte[] actual, byte[] expected) {
        if (!MessageDigest.isEqual(actual, expected)) {
            throw new AssertionError(name + " does not match RFC 5869");
        }
        System.out.println(name + ": PASS");
    }

    public static void main(String[] args) throws Exception {
        HexFormat hex = HexFormat.of();

        byte[] ikm = new byte[22];
        Arrays.fill(ikm, (byte) 0x0b);
        byte[] salt = hex.parseHex("000102030405060708090a0b0c");
        byte[] info = hex.parseHex("f0f1f2f3f4f5f6f7f8f9");

        byte[] expectedPrk = hex.parseHex(
                "077709362c2e32df0ddc3f0dc47bba63"
                + "90b6c73bb50f9c3122ec844ad7c2b3e5");
        byte[] expectedOkm = hex.parseHex(
                "3cb25f25faacd57a90434f64d0362f2a"
                + "2d2d0a90cf1a5a4c5db02d56ecc4c5bf"
                + "34007208d5b887185865");

        var extract = HKDFParameterSpec.ofExtract()
                .addIKM(ikm).addSalt(salt).extractOnly();
        byte[] prk = KDF.getInstance("HKDF-SHA256")
                .deriveData(extract);
        assertSame("RFC 5869 A.1 PRK", prk, expectedPrk);

        var extractThenExpand = HKDFParameterSpec.ofExtract()
                .addIKM(ikm).addSalt(salt)
                .thenExpand(info, 42);
        byte[] okm = KDF.getInstance("HKDF-SHA256")
                .deriveData(extractThenExpand);
        assertSame("RFC 5869 A.1 OKM", okm, expectedOkm);

        Arrays.fill(prk, (byte) 0);
        Arrays.fill(okm, (byte) 0);
        Arrays.fill(ikm, (byte) 0);
    }
}
```

Biên dịch/chạy:

```bash
javac --release 25 HkdfRfc5869Test.java
java HkdfRfc5869Test
```

Kết quả khi implementation đúng chuẩn:

```text
RFC 5869 A.1 PRK: PASS
RFC 5869 A.1 OKM: PASS
```

**Vì sao kiểm tra cả hai giai đoạn?** Nếu PRK sai, cần xem **IKM/salt/Extract**. Nếu PRK đúng nhưng OKM sai, cần xem **info, length, Expand**. Đây là dạng **known-answer test (KAT)** có giá trị lâu dài khi thay JDK/provider/HSM.

Trong bài kiểm thử tích hợp, nên thêm vector SHA-384/SHA-512 hoặc một trường hợp với IKM/salt/info dài hơn, kiểm tra **cùng dữ liệu đầu vào → cùng kết quả**, **đổi info → kết quả khác**, và exception khi tham số không hợp lệ. Không tự tạo test vector chuẩn từ chính implementation đang kiểm tra: như vậy có thể chỉ kiểm tra rằng lỗi được tái hiện nhất quán.

## 9. JCA/JCE provider: chọn thuật toán chứ không buộc một implementation

Lệnh:

```java
KDF kdf = KDF.getInstance("HKDF-SHA256");
```

yêu cầu một **engine KDF** cho tên thuật toán đã chuẩn hóa. JCA tìm các **security providers** đã đăng ký, ví dụ **SunJCE** trong Oracle/OpenJDK và **SunPKCS11** khi được cấu hình cùng thiết bị PKCS#11 phù hợp.

### Provider selection có thể bị trì hoãn

Theo Javadoc Java 25/27, nếu không truyền provider tường minh, **lựa chọn provider thực tế có thể được trì hoãn** đến lần `deriveKey` hoặc `deriveData`. Mục đích là chọn implementation có khả năng thao tác trên **key material đang dùng**, chẳng hạn một `SecretKey` không thể xuất khỏi phần cứng.

```text
KDF.getInstance("HKDF-SHA256")
          │
          ▼
   Có provider hỗ trợ tên thuật toán?
          │
          ▼
   Chưa nhất thiết chốt provider cuối
          │
          ▼
deriveKey("AES", spec) / deriveData(spec)
          │
          ▼
   Chọn provider tương thích với
   tham số và key material
          │
          ▼
   Trả SecretKey hoặc byte[]
```

**Điểm dễ mắc lỗi:** gọi `kdf.getProviderName()` hoặc `kdf.getParameters()` **trước khi derive** có thể **chốt provider sớm**, làm mất khả năng chuyển sang provider khác hỗ trợ secret nằm trong thiết bị bảo mật. Khi cần logging, hãy lấy tên provider **sau** khi dẫn xuất và chỉ log **tên thuật toán/provider**, không log khóa hay tham số chứa secret.

```java
SecretKey key = kdf.deriveKey("AES", spec);
System.out.println("KDF provider = " + kdf.getProviderName());
```

Đây là **trích đoạn**, cần `spec` là `AlgorithmParameterSpec` hợp lệ. Tên provider thực tế phụ thuộc JDK, thứ tự ưu tiên, policy và phần cứng; **không** đưa một tên provider duy nhất vào phép assert tương thích đa nền tảng.

### Khi nào buộc provider?

```java
KDF kdf = KDF.getInstance("HKDF-SHA256", "SunJCE");
```

Cú pháp này tồn tại nhưng **không phải mặc định khuyến nghị cho thư viện dùng chung**: nó gắn ứng dụng vào một provider cụ thể, có thể không hiện diện ở runtime khác hoặc không hỗ trợ non-extractable key trên HSM.

Chỉ chọn provider tường minh khi:

- Chính sách bảo mật/tuân thủ buộc sử dụng một module/provider đã kiểm toán.
- Ứng dụng có hợp đồng tích hợp phần cứng rõ ràng, kiểm thử lỗi `NoSuchProviderException` và `NoSuchAlgorithmException`.
- Bạn thực sự cần hành vi cụ thể của provider và có phương án triển khai khi provider vắng mặt.

**JDK 25 cũng bổ sung hỗ trợ HKDF-SHA256/SHA384/SHA512 cho SunPKCS11** theo ghi chú bảo mật Java 25, nhưng khả năng dùng với **thiết bị PKCS#11 thực tế phụ thuộc token/driver/cấu hình**. Đừng suy “SunPKCS11 có HKDF” thành “mọi khóa trong HSM đều có thể derive hoặc export”.

### Thread-safety và lifecycle

Theo tài liệu `KDF`, **không được mặc định xem instance là thread-safe**. Nếu nhiều request cần dẫn xuất song song, nên tạo instance riêng cho từng tác vụ hoặc có cơ chế đồng bộ phù hợp với nhà cung cấp; tạo một `static final KDF` rồi gọi từ nhiều thread mà không có hợp đồng concurrency rõ ràng là rủi ro.

Đồng thời, **`HKDFParameterSpec.Builder` không thread-safe**. Không chia sẻ một Builder đang được thêm IKM/salt giữa các request; tạo spec bất biến cho từng thao tác.

## 10. Xử lý lỗi và validate tham số

| Tình huống | Lỗi/biểu hiện thường gặp | Hành động đúng |
|---|---|---|
| `KDF.getInstance("HKDF-SHA999")` không có provider | `NoSuchAlgorithmException`. | Dùng tên thuật toán chuẩn, kiểm tra provider/thuật toán trên JDK đích. |
| `deriveKey("AES", spec)` với spec không hợp lệ | `InvalidAlgorithmParameterException`. | Validate IKM/salt/info/length; không tự fallback sang thuật toán yếu hơn. |
| `thenExpand(info, 0)` | `IllegalArgumentException` khi tạo spec (độ dài không dương). | Giới hạn length từ validation của protocol trước khi gọi builder. |
| HKDF-SHA256 yêu cầu `L > 8160` byte | Không hợp lệ theo giới hạn RFC 5869; provider từ chối khi derive. | Chia lại cấu trúc dẫn xuất theo thiết kế mật mã đã đánh giá, không bỏ qua giới hạn. |
| Provider chỉ có non-extractable output và gọi `deriveData` | Có thể ném `UnsupportedOperationException`. | Dùng `deriveKey` và thao tác tiếp qua `SecretKey`/provider hỗ trợ. |
| `KDF.getInstance(..., "NoSuchProvider")` | `NoSuchProviderException` (với overload tên provider). | Kiểm tra provider registration/config; fail closed nếu provider bắt buộc. |
| `IKM` là password yếu | Có thể dẫn xuất thành công **nhưng không an toàn** trước offline guessing. | Chọn thuật toán password hashing/password KDF có memory/cost và salt phù hợp. |
| `info`/salt thay đổi ngoài ý muốn giữa bên gửi/nhận | Hai bên tạo **key khác nhau**, giải mã hoặc xác thực thất bại. | Định nghĩa binary encoding, versioning và protocol transcript rõ ràng. |

**Không tự xử lý ngoại lệ bằng cách hạ cấp thuật toán.** Ví dụ khi `HKDF-SHA256` không khả dụng, không chuyển sang `MD5`, SHA-1 hoặc một hàm hash tùy ý chỉ để hệ thống tiếp tục chạy. Nếu provider lỗi, ghi thông tin chẩn đoán không nhạy cảm rồi dừng tác vụ bảo mật theo chính sách.

### Validate đầu vào ngay từ ranh giới giao thức

```java
static void validate(byte[] ikm, byte[] salt, byte[] info, int length) {
    if (ikm == null || ikm.length < 32) {
        throw new IllegalArgumentException("IKM does not meet policy");
    }
    if (salt == null || salt.length < 16) {
        throw new IllegalArgumentException("Salt does not meet policy");
    }
    if (info == null || info.length == 0) {
        throw new IllegalArgumentException("Missing domain separation label");
    }
    if (length != 32) {
        throw new IllegalArgumentException("This protocol needs 32 bytes");
    }
}
```

Đây là **policy mẫu cho một protocol tự chọn**, không phải giới hạn mà API `HKDFParameterSpec` bắt buộc. RFC 5869 chấp nhận nhiều độ dài và salt có thể rỗng theo trường hợp; quy tắc “IKM ít nhất 32 byte”, “salt ít nhất 16 byte” **không chứng minh input có entropy cao**. Một bí mật gồm 32 ký tự `'a'` vẫn yếu. Việc validate nguồn gốc và entropy phải là một phần của **thiết kế bảo mật**, không chỉ kiểm tra length.

## 11. Ba nhóm KDF không được đánh đồng

Từ “key derivation” được dùng trong nhiều protocol, nhưng **mục tiêu và giả định bảo mật rất khác nhau**:

| Nhóm | Ví dụ còn phù hợp | Khi nào dùng | Không được suy diễn |
|---|---|---|---|
| **HKDF từ IKM đủ entropy** | `HKDF-SHA256`, `HKDF-SHA384`, `HKDF-SHA512` qua `KDF` | Chia/định dạng key material từ shared secret, KEM/ECDH, master key. | Không chống được brute-force mật khẩu yếu chỉ nhờ hash/HMAC nhanh. |
| **Password-based KDF / password hashing** | Argon2id (thư viện được duyệt), PBKDF2-HMAC-SHA256 (JCA `SecretKeyFactory` khi yêu cầu tương thích) | Lưu password verifier hoặc dẫn xuất từ password có entropy thấp, cần salt và cost/memory parameters. | Không dùng HKDF làm thay thế trực tiếp; `KDF.getInstance("Argon2id")` không mặc nhiên tồn tại trong JDK mặc định. |
| **Trao đổi/encapsulation khóa** | `KeyAgreement` (ví dụ ECDH), `KEM` với ML-KEM khi protocol yêu cầu | Thiết lập một bí mật chung giữa các bên, theo cơ chế xác thực thích hợp. | `KDF` **không tự trao đổi** bí mật qua network, không tạo/chứng thực public key, không phải chữ ký số. |

### KDF API có nghĩa là hỗ trợ mọi KDF?

**Không.** `javax.crypto.KDF` là một **engine extensible**. Một thuật toán cụ thể chỉ dùng được khi **provider được cài và hỗ trợ nó**, cùng tham số đầu vào cần thiết. Trong **JDK 25 SunJCE** có `HKDF-SHA256`, `HKDF-SHA384`, `HKDF-SHA512`; đây **không** phải cam kết rằng một JDK khác sẽ tự có mọi thuật toán password hashing hoặc KDF mới.

Ví dụ **PBKDF2WithHmacSHA256** có thể dùng qua `SecretKeyFactory` trong JDK, còn thuật toán như **Argon2id** cần implementation độc lập đã được duyệt khi không có provider hỗ trợ. Nếu người dùng hỏi cách lưu mật khẩu, phải chọn một **password hashing scheme** và tham số cost theo hướng dẫn bảo mật hiện hành, không dùng mã `HkdfAesDemo` của bài.

### Quan hệ với mật mã hậu lượng tử

Java 24 đưa vào các thuật toán hậu lượng tử quan trọng gồm **ML-KEM** và **ML-DSA** (độc lập với JEP 478). Mô hình một protocol hiện đại có thể là:

```text
ML-KEM / hybrid key establishment
        │
        ▼
Shared secret / IKM
        │   + protocol-defined salt, info, transcript
        ▼
KDF / HKDF
        │
        ▼
Symmetric traffic keys
        │
        ▼
Authenticated encryption (như AES-GCM)
```

Sơ đồ là **vai trò của các primitive**, không phải protocol có thể triển khai an toàn chỉ từ một đoạn code. Khi sử dụng TLS 1.3, HPKE hoặc hybrid KEM, hãy dùng **giao thức/thư viện đã được đánh giá**, vì nhãn, salt, thứ tự ghép shared secrets và transcript binding phải theo chuẩn; không tự thay thế chúng bằng chuỗi `"aes"`/`"mac"` nếu protocol đã quy định định dạng riêng.

## 12. Domain separation, key lifecycle và quản lý dữ liệu

### Vì sao `info` cần được thiết kế như một phần của protocol?

HKDF **deterministic** với cùng thuật toán, IKM, salt, info và length. Nếu vô tình dùng **cùng một tổ hợp tham số** để tạo hai khóa, chúng có thể giống hệt nhau dù ứng dụng định dùng ở hai chức năng riêng.

Giả sử một hệ thống có hai luồng truyền:

```text
Giao thức:     example-protocol/v2
IKM:           shared_secret_đã_xác_thực
salt:          session_salt
info 1:        example-protocol/v2|client-to-server|aes-gcm
info 2:        example-protocol/v2|server-to-client|aes-gcm
L:             32 bytes cho mỗi khóa AES-256
```

Hai nhãn khác nhau là bước **domain separation**. Ứng dụng thực nên dùng encoding có **độ dài/kiểu trường rõ ràng** (length-prefix hoặc format chuẩn), tránh nối các chuỗi mơ hồ như `"ab"+"c"` và `"a"+"bc"` cùng thành một byte sequence. Nếu protocol đã có nhãn/format riêng, phải giữ đúng định nghĩa của protocol đó.

### Các quy tắc vòng đời

1. **Không lưu IKM hoặc derived key trong log:** không in `Arrays.toString(key.getEncoded())`, hex, Base64, debug object với secret fields.
2. **Tối thiểu hóa quyền truy cập:** chỉ thành phần thực sự cần khóa mới được giữ `SecretKey`; ưu tiên sử dụng key handles không trích xuất được khi môi trường hỗ trợ.
3. **Không tự lưu lại cùng một AES-GCM key/nonce pair:** một lần dẫn xuất có thể dùng khóa cho nhiều thông điệp nếu protocol và nonce strategy cho phép, nhưng **nonce phải duy nhất theo khóa**.
4. **Định nghĩa việc tái tạo khóa:** nếu cần giải mã dữ liệu đã lưu, phải bảo vệ master secret/IKM và lưu đủ metadata không bí mật (salt, KDF algorithm, info version, nonce, v.v.) theo policy.
5. **Xem xét key rotation:** thiết kế format nhận biết `key version`/`algorithm` và đường di trú, không tự thay info hay salt của dữ liệu cũ rồi kỳ vọng khóa không đổi.
6. **Xóa bản sao khi có thể:** `Arrays.fill` chỉ là một biện pháp best-effort; trong Java heap không có bảo đảm mọi bản sao secret được xóa ngay. Mức độ bảo vệ cao cần cơ chế provider/HSM và đánh giá threat model.
7. **Đừng dùng key bytes làm ID:** ID và key material là khái niệm khác nhau. Dùng identifier công khai độc lập để tra cứu khóa; không dùng phần đầu khóa làm correlation token nếu không có phân tích bảo mật.

### Không đặt secret trong `info` để “tăng độ an toàn”

`info` là **ngữ cảnh** cho phép tái tạo key theo protocol, thường công khai hoặc xuất hiện trong transcript. Không cần biến `info` thành bí mật; bảo mật chủ yếu đến từ IKM và quá trình trao đổi/giữ IKM đúng cách. Nếu ứng dụng vô tình log `info`, việc đưa secret vào đó sẽ tạo nguy cơ lộ thêm mà **không** giải quyết vấn đề nguồn entropy yếu.

## 13. Kiểm thử khi nâng cấp và chuyển provider

Để đưa KDF vào CI/CD, nên tách **unit tests**, **known-answer tests**, **integration tests** và **security review**.

| Bài kiểm thử | Kết quả kỳ vọng | Khi nào ưu tiên |
|---|---|---|
| RFC 5869 A.1 `PRK` và `OKM` | Đúng tuyệt đối các vector công khai. | Mọi lần đổi JDK/provider hoặc cấu hình crypto. |
| Cùng IKM/salt/info/length | Dẫn xuất cùng key material, không phụ thuộc thời điểm chạy. | Xác thực tính deterministic và khả năng tái tạo khóa. |
| Đổi chỉ `info` | Giá trị output mới phải thay đổi trong test case (khả năng trùng ngẫu nhiên cực nhỏ). | Kiểm tra domain separation có thực sự được truyền vào spec. |
| Đổi chỉ `salt` | Output khác với test input cố định. | Kiểm tra salt đã được đưa vào Extract đúng cách. |
| Độ dài 16/32/42 byte | Output đúng `L`, không cắt nhầm bit/byte. | Kiểm thử AES-128/256 và RFC test vectors. |
| Độ dài `L=0` hoặc `L>8160` với SHA-256 | Tham số bị từ chối theo builder/provider; không silent truncation. | Validation boundaries. |
| Không có provider cho tên thuật toán | Fail closed; error rõ nhưng không tiết lộ bí mật. | Custom JDK, runtime image tối giản, HSM deployments. |
| `deriveKey` với hardware-backed secret | Thành công nếu provider hỗ trợ; không buộc export secret. | HSM/PKCS#11 production. |
| `deriveData` với non-extractable material | Có thể bị từ chối; ứng dụng xử lý đúng. | Chuyển từ software provider sang HSM. |
| Nhiều tác vụ đồng thời | Không chia sẻ mutable `KDF`/Builder thiếu đồng bộ. | Server dùng virtual threads, request fan-out. |
| Tái tạo khóa sau deploy/restart | Đúng với secret/salt/info version đã lưu bảo vệ hợp lệ. | Mã hóa dữ liệu dài hạn. |

**Không lấy “provider name giống nhau” làm điều kiện đủ** để khẳng định tương thích: cùng tên provider có thể thay behavior/tính năng qua patch release, và key type được giữ trong phần cứng có ràng buộc khác phần mềm. Dùng test vectors và end-to-end protocol tests.

### Runtime image tối giản

Nếu ứng dụng dùng `jlink` tạo runtime image, các provider crypto có thể có nguồn ở các module khác nhau. `SunJCE` nằm trong `java.base`, nhưng tích hợp **SunPKCS11** cần module `jdk.crypto.cryptoki` và cấu hình phần cứng phù hợp. Nếu image cắt bỏ module provider hoặc không có cấu hình token, `KDF.getInstance(...)` hoặc lệnh derive có thể không hoạt động như bản JDK đầy đủ.

**Quy trình kiểm tra:** tạo image → chạy **`HkdfRfc5869Test` bên trong runtime image** → kiểm tra provider cần thiết → chạy integration với hardware/device nếu có. Không chỉ kiểm tra `java --list-modules` mà bỏ qua thực thi dẫn xuất thực tế.

### Khác biệt trong điều kiện FIPS hoặc hardware-backed secrets

Trong hệ thống có yêu cầu FIPS/PKCS#11, thuật toán “có mặt trong JDK” **không tự đồng nghĩa** được phê chuẩn trong **chính chế độ/cấu hình** của hệ thống bạn. Tính tuân thủ phụ thuộc provider, phiên bản, module/thiết bị và quy trình đánh giá; phải kiểm tra với đội bảo mật và tài liệu của provider được chọn. Không tự fallback từ hardware key sang software key nếu chính sách yêu cầu non-extractable secrets.

## 14. Sai lầm thường gặp

| Suy nghĩ/đoạn code | Vấn đề | Cách xử lý |
|---|---|---|
| “`KDF` vẫn preview trong JDK 27 vì bài nói JEP 478 preview.” | Nhầm trạng thái Java 24 với hiện tại; **JEP 510 đã final ở Java 25**. | Dùng API JDK 25+, không cần `--enable-preview`. |
| “`KDF.getInstance("AES")` để sinh AES key.” | `AES` là thuật toán khóa đích, **không phải tên KDF**. | Dùng `getInstance("HKDF-SHA256")` rồi `deriveKey("AES", spec)`. |
| “`HKDFParameterSpec` truyền vào `getInstance(String,KDFParameters)`.” | `HKDFParameterSpec` mô tả tham số **derive**, không phải `KDFParameters` khởi tạo engine. | Truyền vào `deriveKey`/`deriveData`. |
| “HKDF làm mật khẩu yếu trở thành khóa mạnh.” | HKDF nhanh và không tăng entropy; tấn công offline vẫn có thể đoán password. | Dùng password hashing / password KDF được thiết kế riêng. |
| “Salt và nonce của AES-GCM là một thứ.” | Salt là đầu vào Extract; nonce/IV thuộc AEAD encryption. | Quản lý nonce riêng và tránh tái sử dụng với cùng key. |
| “Đổi tên thuật toán output `"AES"` thành `"HmacSHA256"` là đủ để có domain separation.” | Key algorithm label **không thay thế `info`**; cùng IKM/salt/info có thể cho cùng bytes. | Đặt nhãn `info` khác nhau theo usage và protocol. |
| “`deriveData` luôn xuất được secret bytes.” | Provider/HSM có thể không cho xuất key material. | Dùng `deriveKey` và thao tác trong provider. |
| “Đọc provider trước derive chỉ để logging, không ảnh hưởng gì.” | Có thể chốt provider **sớm**, sai với key material non-extractable. | Khi cần, gọi `getProviderName` **sau derive**. |
| “Dùng một `static KDF` cho mọi thread chắc chắn an toàn.” | Javadoc **không bảo đảm thread-safe** nếu implementation không nói rõ. | Tách instance theo task hoặc đồng bộ theo hợp đồng provider. |
| “In derived bytes giúp debug dễ hơn.” | Có nguy cơ **lộ khóa** vào log/telemetry/traces. | Dùng RFC public test vectors, log thuật toán/độ dài/trạng thái, không log secret. |
| “KDF API có sẵn nghĩa là hệ thống có ML-KEM/Argon2/TLS hybrid tự động.” | KDF là một engine riêng; thuật toán/primitive khác cần provider, protocol và API tương ứng. | Kiểm tra từng khả năng và dùng protocol/library phù hợp. |

## 15. Câu hỏi và bài tập

1. JEP 478 thuộc JDK nào và **đã trở thành final** qua JEP nào? Biên dịch `KDF` trên Java 25 có cần `--enable-preview` không?
2. Hãy phân biệt `KDF.getInstance("HKDF-SHA256")` và `kdf.deriveKey("AES", spec)`. Hai chuỗi tên thuật toán có vai trò gì?
3. Trong HKDF, IKM, salt, info và L đảm nhiệm vai trò gì? Tham số nào cần đủ entropy?
4. Vì sao `thenExpand(info, 32)` tạo 256 bit key material mà không phải 32 bit? Giới hạn HKDF-SHA256 `L` là bao nhiêu byte?
5. Một người dùng nhập password dễ đoán; tại sao không dùng trực tiếp `HKDF-SHA256` để lưu password hash? Nêu cách tiếp cận phù hợp hơn.
6. Từ ví dụ `HkdfAesDemo`, đổi nhãn `info` cho khóa mã hóa giữa chiều truyền client→server và server→client, giữ nguyên IKM/salt. Làm sao kiểm tra outputs không bị trùng?
7. Chạy `HkdfRfc5869Test`; thay đổi duy nhất 1 byte của `salt`. Kết quả PRK/OKM sẽ còn khớp RFC A.1 không? Vì sao?
8. Khi `deriveData` bị từ chối với non-extractable key, nên làm gì? Vì sao không tự xuất khóa từ HSM rồi nhập vào JVM chỉ để “cho chạy được”?
9. Phân biệt `KDFParameters` và `AlgorithmParameterSpec` qua hai thời điểm khởi tạo engine và dẫn xuất.
10. Trong server đa luồng hoặc virtual threads, vì sao không chia sẻ một `KDF`/`HKDFParameterSpec.Builder` tùy ý?
11. Nêu ba phép kiểm tra bắt buộc khi nâng runtime từ JDK 25 lên JDK 27 hoặc chuyển sang provider PKCS#11.
12. Tại sao `Arrays.fill(secret, (byte)0)` không phải bằng chứng đã xóa được tất cả bản sao key material khỏi JVM?

## 16. Tài liệu chính thức và chuẩn liên quan

- [OpenJDK — JEP 478: Key Derivation Function API (Preview)](https://openjdk.org/jeps/478): mốc lịch sử **Java 24**, lần đầu đưa KDF API ra preview.
- [Oracle — Significant Changes in JDK 24](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-24.html): xác nhận KDF API trong Java 24 là **preview**, phân biệt với các thuật toán ML-KEM/ML-DSA được bổ sung cùng release.
- [OpenJDK — JEP 510: Key Derivation Function API](https://openjdk.org/jeps/510): chuẩn hóa **KDF API từ Java 25**.
- [Inside Java — JDK 25 Security Enhancements](https://inside.java/2025/09/24/jdk25-security-enhancements/): xác nhận **final without API changes**, HKDF và vai trò trong các cơ chế mã hóa tương lai.
- [Oracle — `javax.crypto.KDF`, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/KDF.html): `getInstance`, `deriveKey`, `deriveData`, delayed provider selection và thread-safety.
- [Oracle — `javax.crypto.KDF`, JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/javax/crypto/KDF.html): xác nhận KDF vẫn là **API chính thức**, phương thức và hợp đồng còn áp dụng trên JDK mới.
- [Oracle — `javax.crypto.KDFParameters`, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/KDFParameters.html): tham số khởi tạo engine KDF.
- [Oracle — `HKDFParameterSpec`, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/spec/HKDFParameterSpec.html): các dạng Extract, Expand, Extract-then-Expand.
- [Oracle — `HKDFParameterSpec.Builder`, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/spec/HKDFParameterSpec.Builder.html): `addIKM`, `addSalt`, `extractOnly` và `thenExpand`; quy định giới hạn `L`.
- [Oracle — Java Cryptography Architecture (JCA) Reference Guide, JDK 25](https://docs.oracle.com/en/java/javase/25/security/java-cryptography-architecture-jca-reference-guide.html): mô hình engine/provider và quy trình derivation.
- [Oracle — Java Security Standard Algorithm Names, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/security/standard-names.html): tên chuẩn `HKDF-SHA256`, `HKDF-SHA384`, `HKDF-SHA512` và `SecretKey` algorithms.
- [Oracle — JDK Providers Documentation, JDK 25](https://docs.oracle.com/en/java/javase/25/security/oracle-providers.html): thuật toán SunJCE, module `java.base` và lý do không buộc provider nếu không cần.
- [RFC 5869 — HMAC-based Extract-and-Expand Key Derivation Function](https://www.rfc-editor.org/rfc/rfc5869): đặc tả HKDF, Extract/Expand, giới hạn đầu ra và **Appendix A.1 test vector** của bài.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106): tham chiếu cho nhu cầu password hashing/memory-hard derivation, **không** phải thuật toán được JDK `KDF` mặc định tự cung cấp.
- [OpenJDK — JEP 496: Quantum-Resistant ML-KEM](https://openjdk.org/jeps/496) và [JEP 497: Quantum-Resistant ML-DSA](https://openjdk.org/jeps/497): hai primitive hậu lượng tử độc lập với KDF.

**Ghi nhớ:** **JEP 478 là preview chỉ ở thời điểm Java 24**; **JEP 510 đã chuẩn hóa KDF API trong Java 25** và JDK 27 tiếp tục hỗ trợ. `KDF.getInstance("HKDF-SHA256")` chọn thuật toán dẫn xuất, `HKDFParameterSpec` xác định **IKM + salt + info + chiều dài**, rồi `deriveKey("AES", spec)` trả về `SecretKey` cho thuật toán đích. HKDF cần **IKM đủ entropy**, không phải password hashing; `info` phục vụ domain separation, còn salt không thay thế nonce của AES-GCM. Muốn dùng an toàn trên JDK mới, hãy kiểm thử RFC 5869, kiểm soát provider, bảo vệ key material và tránh tự xây giao thức mật mã từ những đoạn mã minh họa.
