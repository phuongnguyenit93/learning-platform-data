# Encapsulation, decapsulation và kiểm tra shared secret bằng `javax.crypto.KEM`

> **Trạng thái hiện hành — 29/11/2026.** **ML-KEM** (*Module-Lattice-Based Key-Encapsulation Mechanism*) được chuẩn hóa trong **NIST FIPS 203** và được Java hỗ trợ chính thức từ **JDK 24 qua [JEP 496](https://openjdk.org/jeps/496)**. API chung `javax.crypto.KEM` đã chính thức từ **JDK 21 qua [JEP 452](https://openjdk.org/jeps/452)**; ML-KEM **không phải preview** trên JDK 24, 25, 26 hoặc 27. Bài này ưu tiên **JDK 25 LTS trở lên** để làm ví dụ hiện hành, không dùng `--enable-preview`. Những đoạn mã chạy trên JDK 25+ sử dụng **API chuẩn**, nhưng khi triển khai mật mã thực tế vẫn phải theo giao thức, quản lý khóa và chính sách bảo mật được đánh giá.

## 1. Mục tiêu: hai bên nhận cùng secret mà không gửi secret

Hãy hình dung **Bên nhận (Bob)** cần giao tiếp bảo mật với **Bên gửi (Alice)**:

- Bob tạo **cặp khóa ML-KEM**: public key (*encapsulation key*) có thể gửi đi; private key (*decapsulation key*) phải được giữ bí mật.
- Alice nhận **public key đáng tin cậy của Bob**, rồi gọi **encapsulation**. Phép toán tạo **shared secret** và một thông điệp **encapsulation/ciphertext**.
- Alice gửi **chỉ ciphertext** cho Bob, không gửi secret.
- Bob dùng **private key** của mình để **decapsulation** ciphertext, thu được một shared secret thứ hai.
- Hai bên kiểm tra rằng secret nhận được giống nhau (trong demo). Trong giao thức thật, phải xác nhận khóa an toàn mà **không gửi hoặc in raw secret**.

```text
              BOB / RECEIVER                        ALICE / SENDER
       ┌──────────────────────────┐
       │ Generate ML-KEM key pair │
       │ publicKey, privateKey    │
       └─────────────┬────────────┘
                     │ publish publicKey
                     ├───────────────────────────────────────►
                     │                         KEM.newEncapsulator(publicKey)
                     │                                  .encapsulate()
                     │                              ┌──────────┴─────────┐
                     │                              ▼                    ▼
                     │                          shared_A             ciphertext
                     │                                                   │
                     ◄────────────── send ciphertext only ───────────────┘
                     │
       KEM.newDecapsulator(privateKey)
                    .decapsulate(ciphertext)
                     │
                     ▼
                  shared_B
                     │
                     └──── shared_B == shared_A (đúng với xác suất cực cao)
```

**Điểm cốt lõi:** ML-KEM là **cơ chế thiết lập shared secret**, **không phải** API trực tiếp mã hóa file, không phải chữ ký số, không phải chứng chỉ, và không tự xác thực danh tính của người gửi/nhận. Khi thiết kế giao thức, secret thường được đưa qua **KDF/HKDF** để tạo khóa cho AEAD như AES-GCM; phải bổ sung **xác thực public key và key confirmation** theo yêu cầu sản phẩm.

### Sau bài này, bạn có thể

1. Tạo cặp khóa theo **ML-KEM-512 / 768 / 1024** bằng `KeyPairGenerator`.
2. Sử dụng `KEM.getInstance("ML-KEM")` để tạo `KEM.Encapsulator` / `KEM.Decapsulator`.
3. Phân biệt `KEM.Encapsulated.key()` (secret) với `.encapsulation()` (ciphertext có thể truyền).
4. Kiểm tra hai `SecretKey` bằng cách thích hợp cho **bài demo software provider**, không in raw key material.
5. Hiểu `DecapsulateException` khi ciphertext sai độ dài và **implicit rejection** khi ciphertext sai nội dung nhưng vẫn đúng độ dài.
6. Chọn đúng tham số, kiểm thử interop/provider và không lẫn ML-KEM với ML-DSA hay KDF.

## 2. Ba thuật toán trong FIPS 203 và ánh xạ sang Java

Theo [NIST FIPS 203](https://doi.org/10.6028/NIST.FIPS.203), ML-KEM có ba phép toán:

| FIPS 203 | Java API | Vai trò |
|---|---|---|
| `ML-KEM.KeyGen` | `KeyPairGenerator.getInstance(...).generateKeyPair()` | Bob tạo cặp public/private key cho một parameter set. |
| `ML-KEM.Encaps` | `KEM.newEncapsulator(publicKey).encapsulate()` | Alice dùng public key để tạo shared secret và ciphertext. |
| `ML-KEM.Decaps` | `KEM.newDecapsulator(privateKey).decapsulate(ciphertext)` | Bob dùng private key tương ứng để phục hồi cùng shared secret. |

`javax.crypto.KEM` là một **JCA/JCE engine** chung cho nhiều thuật toán KEM, bao gồm `DHKEM` và `ML-KEM` (tùy provider). `KEM` không tự tạo public/private key; công việc đó thuộc `KeyPairGenerator`. Ngược lại, `KeyPairGenerator` không cung cấp `encapsulate()`.

### Tên thuật toán dễ bị nhầm

```java
// Tạo cặp khóa ML-KEM-768
KeyPairGenerator kpg = KeyPairGenerator.getInstance("ML-KEM-768");

// Tạo KEM engine dùng được với các bộ tham số ML-KEM hợp lệ
KEM kem = KEM.getInstance("ML-KEM");
```

Cũng có thể dùng `KEM.getInstance("ML-KEM-768")` để yêu cầu bộ tham số cụ thể, nhưng **cặp khóa và KEM phải tương thích**. Theo tài liệu **Java Security Standard Algorithm Names**:

- `ML-KEM` là **tên family**; nó hỗ trợ cả ba parameter sets.
- `ML-KEM-512`, `ML-KEM-768`, `ML-KEM-1024` là **tên cụ thể** khi chọn tham số.
- Khóa tạo bởi `KeyPairGenerator.getInstance("ML-KEM-768")` có thể báo `key.getAlgorithm() == "ML-KEM"`, **không nhất thiết** trả về `"ML-KEM-768"`. Tên thuật toán của khóa không tự nói đủ parameter set.
- `KEM.Encapsulated.key()` mặc định trả `SecretKey` tên **`"Generic"`**, không phải `"AES"` hay `"ML-KEM"`; đó là **shared secret** đầu vào cho KDF/giao thức.

Không dùng `Cipher.getInstance("ML-KEM")` vì **ML-KEM không phải cipher transformation** để mã hóa dữ liệu ứng dụng. Không dùng `KeyAgreement.getInstance("ML-KEM")` thay `KEM`.

## 3. Ba bộ tham số và kích thước chính thức

FIPS 203 quy định chính xác ba bộ tham số và **32 byte shared secret** cho cả ba:

| Parameter set | NIST security category | Raw encapsulation/public key | Raw decapsulation/private key | Ciphertext | Shared secret |
|---|---:|---:|---:|---:|---:|
| **ML-KEM-512** | 1 | 800 bytes | 1.632 bytes | 768 bytes | **32 bytes** |
| **ML-KEM-768** | 3 | 1.184 bytes | 2.400 bytes | 1.088 bytes | **32 bytes** |
| **ML-KEM-1024** | 5 | 1.568 bytes | 3.168 bytes | 1.568 bytes | **32 bytes** |

**Bảng là kích thước encoding *raw* theo FIPS 203**, không phải cam kết độ dài `getPublic().getEncoded()` hay `getPrivate().getEncoded()` trong Java. Những phương thức đó có thể trả **X.509 SubjectPublicKeyInfo** hoặc **PKCS#8** có thêm wrapper/metadata, và với HSM thậm chí không xuất được private key.

### Chọn bộ tham số nào?

- **ML-KEM-768** là **mặc định được NIST khuyến nghị** trong FIPS 203, cân bằng giữa chi phí và biên an toàn.
- **ML-KEM-512** có public key/ciphertext ngắn hơn, nhưng mức bảo vệ danh nghĩa thấp hơn; chỉ chọn khi threat model/chính sách cho phép.
- **ML-KEM-1024** có biên an toàn lớn hơn nhưng tăng kích thước khóa/ciphertext và có thể tăng chi phí tính toán.
- **Security category** không phải số bit trực tiếp của `SecretKey`. Cả ba xuất **32 byte** secret; category 1/3/5 phản ánh ước lượng độ khó phá cơ chế ML-KEM theo các mô hình tấn công, không phải `512` hay `1024` bit shared secret.

**Kết luận:** tránh chọn mặc định ngầm chỉ vì code chạy được. Ví dụ chính chọn **ML-KEM-768 tường minh**, để các bên thống nhất bộ tham số và để việc nâng cấp có kiểm soát.

## 4. Vòng đời khóa và các đối tượng của `javax.crypto.KEM`

| Đối tượng | Ai giữ? | Có thể gửi qua mạng? | Nên xử lý thế nào? |
|---|---|---|---|
| `KeyPair.getPublic()` | Bob công bố cho Alice | **Có**, nhưng cần **xác thực tính đúng của khóa**. | Đóng gói/encode theo protocol đã chọn. |
| `KeyPair.getPrivate()` | **Chỉ Bob** | **Không** | Giữ bí mật, bảo vệ/rotation, cân nhắc key store hoặc HSM. |
| `KEM.Encapsulator` | Alice | Không cần gửi object Java | Dùng với public key Bob; mỗi `encapsulate()` tạo kết quả mới. |
| `KEM.Encapsulated.key()` | **Chỉ Alice** | **Không** | Shared secret, không in/log; dẫn xuất khóa phiên khi cần. |
| `KEM.Encapsulated.encapsulation()` | Alice tạo, Bob nhận | **Có** | Ciphertext ML-KEM; kiểm tra độ dài/format và giới hạn input. |
| `KEM.Encapsulated.params()` | Phụ thuộc thuật toán KEM | Nếu protocol yêu cầu | Có thể `null`; **không** được tự giả định luôn chứa ciphertext hay luôn cần gửi. |
| `KEM.Decapsulator` | Bob | Không gửi object Java | Dùng với private key đúng bộ tham số. |
| `KEM.Decapsulator.decapsulate(...)` | Bob nhận kết quả | **Không gửi shared secret** | Trả `SecretKey` dùng cho key derivation. |

`KEM`, `Encapsulator` và `Decapsulator` là những object bất biến; Java API cho phép dùng các phương thức của chúng đồng thời. Tuy nhiên, một lời gọi `encapsulate()` mới sẽ tạo **ciphertext và shared secret mới**, nên không được lấy secret từ lần gọi A rồi gửi ciphertext của lần gọi B.

### Trình tự đúng trong code

```text
Bob:
   KeyPairGenerator -> KeyPair(public, private)
   public -> công bố qua kênh đã xác thực

Alice:
   KEM.getInstance("ML-KEM")
   newEncapsulator(public)
   encapsulate() -> { sharedSecret_A, encapsulationBytes }
   Gửi encapsulationBytes cho Bob

Bob:
   KEM.getInstance("ML-KEM")
   newDecapsulator(private)
   decapsulate(encapsulationBytes) -> sharedSecret_B

Demo/test:
   Kiểm tra sharedSecret_A và sharedSecret_B giống nhau

Protocol thật:
   KDF + xác thực context + key confirmation + AEAD
```

**Không phải Diffie-Hellman đối xứng:** ở KEM, bên giữ public key **encapsulates**, bên giữ private key **decapsulates**. Vai trò này không đồng nghĩa mọi phía đều cần tạo private key cho đúng một lần KEM.

## 5. Ví dụ hoàn chỉnh: encapsulate, decapsulate và so sánh secret

Tạo file **`MLKemRoundTrip.java`** trong thư mục học tập riêng. Mã **JDK 25 LTS trở lên**, không dùng thư viện ngoài, không dùng preview:

```java
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.MessageDigest;
import java.util.Arrays;
import javax.crypto.DecapsulateException;
import javax.crypto.KEM;
import javax.crypto.SecretKey;

public final class MLKemRoundTrip {
    // Dành cho bài test trên software provider có thể export shared secret.
    // Không dùng getEncoded() một cách bắt buộc đối với HSM/non-extractable keys.
    private static boolean sameBytes(SecretKey a, SecretKey b) {
        byte[] left = a.getEncoded();
        byte[] right = b.getEncoded();
        if (left == null || right == null) {
            throw new IllegalStateException(
                    "This test requires extractable software secret keys");
        }
        try {
            return MessageDigest.isEqual(left, right);
        } finally {
            Arrays.fill(left, (byte) 0);
            Arrays.fill(right, (byte) 0);
        }
    }

    public static void main(String[] args) throws Exception {
        // 1. Bob tạo cặp khóa thuộc một bộ tham số xác định.
        KeyPairGenerator generator =
                KeyPairGenerator.getInstance("ML-KEM-768");
        KeyPair bob = generator.generateKeyPair();

        // 2. Alice: nhận public key của Bob qua kênh đáng tin cậy.
        KEM kem = KEM.getInstance("ML-KEM");
        KEM.Encapsulator alice = kem.newEncapsulator(bob.getPublic());
        KEM.Encapsulated message = alice.encapsulate();
        SecretKey aliceSecret = message.key();
        byte[] ciphertext = message.encapsulation();

        // 3. Bob: dùng private key và đúng ciphertext vừa nhận.
        KEM.Decapsulator bobDecapsulator =
                kem.newDecapsulator(bob.getPrivate());
        SecretKey bobSecret = bobDecapsulator.decapsulate(ciphertext);

        // 4. Chỉ in trạng thái, độ dài, không in secret/ciphertext.
        System.out.println("Parameter set: ML-KEM-768");
        System.out.println("Ciphertext bytes: " + ciphertext.length);
        System.out.println("Secret bytes: " + alice.secretSize());
        System.out.println("Same shared secret: "
                + sameBytes(aliceSecret, bobSecret));

        if (!sameBytes(aliceSecret, bobSecret)) {
            throw new AssertionError("KEM round trip failed");
        }
        if (ciphertext.length != 1088
                || alice.secretSize() != 32
                || bobDecapsulator.encapsulationSize() != 1088
                || bobDecapsulator.secretSize() != 32) {
            throw new AssertionError("Unexpected ML-KEM-768 sizes");
        }

        // 5a. Ciphertext sai độ dài: phải bị từ chối ở API boundary.
        byte[] truncated = Arrays.copyOf(
                ciphertext, ciphertext.length - 1);
        try {
            bobDecapsulator.decapsulate(truncated);
            throw new AssertionError("Expected DecapsulateException");
        } catch (DecapsulateException expected) {
            System.out.println("Truncated ciphertext rejected: true");
        }

        // 5b. Ciphertext đúng độ dài nhưng bị thay đổi 1 bit.
        // FIPS 203 có implicit rejection: thường trả secret KHÁC;
        // không được đòi hỏi sẽ luôn ném DecapsulateException.
        byte[] tampered = ciphertext.clone();
        tampered[tampered.length / 2] ^= 1;
        SecretKey alteredSecret = bobDecapsulator.decapsulate(tampered);
        System.out.println("Tampered secret still matches: "
                + sameBytes(aliceSecret, alteredSecret));

        // Dọn các byte arrays trực tiếp do ta giữ được.
        Arrays.fill(ciphertext, (byte) 0);
        Arrays.fill(truncated, (byte) 0);
        Arrays.fill(tampered, (byte) 0);
    }
}
```

Chạy trên **JDK 25 hoặc JDK mới hơn**:

**Bash (Linux/macOS):**

```bash
java -version
javac --release 25 MLKemRoundTrip.java
java MLKemRoundTrip
```

**PowerShell (Windows):**

```powershell
java -version
javac --release 25 MLKemRoundTrip.java
java MLKemRoundTrip
```

Ví dụ đầu ra khi chạy với provider ML-KEM có trong JDK:

```text
Parameter set: ML-KEM-768
Ciphertext bytes: 1088
Secret bytes: 32
Same shared secret: true
Truncated ciphertext rejected: true
Tampered secret still matches: false
```

**Ý nghĩa của từng bước:**

1. **`KeyPairGenerator.getInstance("ML-KEM-768")`** chọn bộ tham số tường minh. Không cần tự viết toán học Module-LWE hay mã hóa Kyber.
2. **`KEM.getInstance("ML-KEM")`** lấy KEM engine. **`newEncapsulator(publicKey)`** nhận đúng loại public key.
3. **`encapsulate()`** sinh kết quả `KEM.Encapsulated` gồm `key()` và `encapsulation()`. Chỉ ciphertext được giả lập truyền tới bên nhận.
4. **`newDecapsulator(privateKey).decapsulate(ciphertext)`** trả shared `SecretKey` mà Bob tính được.
5. **`sameBytes(...)`** kiểm chứng *hai phía có cùng secret* **chỉ trong cùng tiến trình test** với software provider cho phép `getEncoded()`. Giao thức thật không in raw key hoặc gửi hai secret qua mạng để so sánh.
6. Test âm tính tách **sai độ dài** khỏi **sai nội dung nhưng đúng độ dài**, vì hai trường hợp có hành vi khác nhau.

`Arrays.fill` chỉ là **best-effort** để giảm thời gian tồn tại của những bản sao `byte[]` do chương trình quản lý; không thể bảo đảm JVM/provider không còn bản sao nội bộ hoặc đã xóa private key, `SecretKey`, heap dump và dữ liệu ở HSM. Đừng xem đây là cơ chế tiêu hủy khóa đã được chứng minh.

### Có thể tự sinh ciphertext từ cùng encapsulator nhiều lần không?

**Có.** Theo Javadoc `KEM.Encapsulator`, mỗi lần `encapsulate()` sinh một **shared secret và encapsulation message mới**. Điều này cho phép nhiều phiên độc lập nhưng **phải ghép đúng cặp**: không truyền `ciphertext_A` trong khi sử dụng `secret_B`. Nếu cần ràng buộc phiên, hãy lưu **session ID/protocol transcript** theo thiết kế giao thức; không tự dùng raw secret làm session ID.

## 6. Kiểm tra đúng độ dài: `encapsulationSize()` và `secretSize()`

Hai method quan trọng có trên **cả Encapsulator và Decapsulator**:

```java
KEM.Encapsulator alice = kem.newEncapsulator(bob.getPublic());
int expectedMessageBytes = alice.encapsulationSize();
int expectedSecretBytes = alice.secretSize();

KEM.Decapsulator receiver = kem.newDecapsulator(bob.getPrivate());
if (receiver.encapsulationSize() != expectedMessageBytes
        || receiver.secretSize() != expectedSecretBytes) {
    throw new IllegalStateException("KEM parameter mismatch");
}
```

Đoạn trên minh họa một phép kiểm tra bổ sung; biến `kem` và `bob` đã có trong ví dụ mục 5. **Không dùng số 1088 cho mọi ML-KEM**: ML-KEM-512 là 768 byte; ML-KEM-1024 là 1568 byte ciphertext. Dùng metadata `encapsulationSize()` và protocol identifier để biết chính xác mức nào đang được sử dụng.

### Phân biệt raw ML-KEM ciphertext với Java key encoding

```java
byte[] rawCiphertext = message.encapsulation();
byte[] publicKeyEncoding = bob.getPublic().getEncoded();
```

`rawCiphertext.length` theo FIPS 203 là 768, 1088 hoặc 1568 byte. `publicKeyEncoding` trong JDK software provider thường là **X.509 SubjectPublicKeyInfo**, chứa **ASN.1 metadata** và do đó có độ dài **khác** 800, 1184 hoặc 1568 byte của **FIPS raw public key**. Một giao thức phải chọn **một định dạng public key chuẩn**, không chuyển thẳng một blob X.509 vào nơi nhận raw ML-KEM key rồi kỳ vọng tương thích.

Để thử import công khai bằng JCA:

```java
import java.security.KeyFactory;
import java.security.PublicKey;
import java.security.spec.X509EncodedKeySpec;

// publicKeyEncoding lấy từ bob.getPublic().getEncoded()
PublicKey imported = KeyFactory.getInstance("ML-KEM")
        .generatePublic(new X509EncodedKeySpec(publicKeyEncoding));
KEM.Encapsulator remoteSender = KEM.getInstance("ML-KEM")
        .newEncapsulator(imported);
```

Đây là **trích đoạn**, cần context và exception handling như chương trình mục 5. Nó minh họa ranh giới **export/import public key**; **không** export private key cho phía gửi. Bên nhận phải kiểm tra khóa công khai đến từ đúng đối tác qua certificate/trust store hoặc một cơ chế xác thực tương ứng, vì `KeyFactory` chỉ parse định dạng khóa, **không xác thực danh tính**.

## 7. Encapsulated: ba thành phần và cách gửi đúng

Sau lời gọi:

```java
KEM.Encapsulated message = alice.encapsulate();
```

đối tượng trả về gồm:

| Thành phần | Kiểu | Ý nghĩa | Cách sử dụng |
|---|---|---|---|
| `message.key()` | `SecretKey` | Shared secret do phía gửi tính được. | **Giữ kín**, đưa vào KDF/protocol hoặc mô hình key confirmation. |
| `message.encapsulation()` | `byte[]` | Ciphertext ML-KEM. | **Gửi cho receiver** theo giao thức, có kiểm tra độ dài. |
| `message.params()` | `byte[]` hoặc `null` | Tham số KEM bổ sung nếu thuật toán/provider yêu cầu truyền. | Với ML-KEM tiêu chuẩn **không cần spec bổ sung**, thường là `null`; với KEM khác không được giả định điều này. |

Java `KEM.Encapsulated` trả **các bản sao byte[]** khi gọi `encapsulation()`/`params()`, tránh để bên ngoài vô tình sửa nội dung bên trong đối tượng. Nhưng **không có chuyện copy làm dữ liệu ciphertext thành secret**: ciphertext có thể được công khai theo mô hình KEM, còn shared secret phải bảo vệ.

Trong protocol cần có ít nhất metadata xác định **thuật toán/parameter set**, **phiên**, **định dạng public key**, **kích thước payload** và **bộ mã hóa các trường**. Không tin một giá trị length từ input network rồi allocate tùy ý: cần giới hạn chặt theo danh sách algorithm được chấp thuận và kích thước dự kiến.

## 8. Hai loại lỗi khác nhau: sai độ dài và implicit rejection

Đây là điểm dễ gây hiểu lầm nhất khi kiểm thử ML-KEM: **không phải mọi ciphertext bị hỏng đều làm `decapsulate` ném exception**.

### 8.1. Sai độ dài: từ chối bằng `DecapsulateException`

Theo hợp đồng JDK `KEM.Decapsulator.decapsulate(byte[])`, ciphertext có độ dài **khác** `decapsulator.encapsulationSize()` bị từ chối bằng `DecapsulateException`.

```java
// ML-KEM-768 dự kiến đúng 1088 byte.
byte[] tooShort = Arrays.copyOf(ciphertext, ciphertext.length - 1);
try {
    decapsulator.decapsulate(tooShort);
    throw new AssertionError("Expected invalid-length failure");
} catch (DecapsulateException expected) {
    System.out.println("Invalid ciphertext length rejected");
}
```

Đây là **trích đoạn** từ chương trình mục 5; cần biến `ciphertext` và `decapsulator` hợp lệ, cùng `import java.util.Arrays` và `import javax.crypto.DecapsulateException`. Khi nhận dữ liệu từ network, nên **kiểm tra chiều dài tối đa và framing trước khi allocate/parse** để tránh resource exhaustion.

### 8.2. Đúng độ dài nhưng bị sửa: có thể trả secret khác

FIPS 203 dùng **implicit rejection** trong decapsulation. Với một ciphertext có **đúng độ dài** nhưng không phù hợp với encapsulation ban đầu, triển khai có thể **trả một shared secret dẫn xuất khác** thay vì phát tín hiệu lỗi. Mục tiêu là tránh cung cấp một oracle xác định việc giải mã thành công/thất bại qua kết quả trả về.

```text
Ciphertext ban đầu c:
  Alice -> Encaps(c) => shared_A
  Bob   -> Decaps(c) => shared_B     (thường shared_A == shared_B)

Ciphertext c' được sửa nhưng vẫn cùng độ dài:
  Alice -> vẫn giữ shared_A
  Bob   -> Decaps(c') => shared_B'   (thường shared_B' != shared_A)
                                 |
                           có thể KHÔNG ném exception
```

**Không** viết test như sau:

```java
// SAI: không phải mọi ciphertext bị sửa đều ném DecapsulateException!
// assertThrows(DecapsulateException.class,
//         () -> decapsulator.decapsulate(mutatedCiphertext));
```

Thay vào đó, negative test cần phân biệt:

- **Sai độ dài** → yêu cầu API từ chối.
- **Đúng độ dài nhưng sai nội dung** → không giả định exception; với test software provider, xác nhận kết quả **không khớp** shared secret gốc với xác suất áp đảo, hoặc kiểm thử theo vector/reference có kiểm soát.
- **Key khác private key gốc** nhưng cùng parameter set → thường tạo secret khác cho cùng ciphertext; không xem đây là cơ chế xác nhận danh tính.
- **Kết quả không thể trích xuất `SecretKey.getEncoded()`** (HSM) → test nên chuyển sang **key confirmation qua primitive được provider hỗ trợ**, không cưỡng ép export secret.

**Đừng phơi bày một trạng thái “implicit rejection happened”** ra network cho đối phương. FIPS 203 cố ý xử lý kết quả không phù hợp theo cơ chế nhất định để giảm rò rỉ thông tin. Giao thức nên dựa vào **khóa phiên + kiểm tra xác thực**, không dựa vào việc `decapsulate()` có ném exception hay không.

### Vì sao không thấy exception vẫn chưa đủ để kết luận giao thức thành công?

Một lời gọi `decapsulate(ciphertext)` trả về `SecretKey` chỉ nói rằng API đã tính được một giá trị secret từ input. **Nó không xác nhận sender là người đúng**, không chứng minh ciphertext chưa bị thay và không cho biết hai phía đã có cùng key nếu không có bước **key confirmation**.

Khi key sai, cơ chế xác thực thông điệp (*authentication tag*) ở bước AEAD như **AES-GCM** hoặc một phép key-confirmation theo chuẩn giao thức phải phát hiện bất đồng. Đừng gửi chính raw key để “kiểm tra trùng” vì điều đó đánh mất mục tiêu trao đổi khóa.

## 9. Kiểm thử cả ba parameter sets

Để ngăn việc hardcode `1088`/`32` vào mọi trường hợp, tạo test độc lập tên **`MLKemParameterMatrix.java`**. Chương trình chạy trên JDK 25+ và kiểm tra:

- Mỗi parameter set sinh cặp khóa hợp lệ.
- Encapsulation và decapsulation cho ra cùng secret.
- `encapsulationSize`/`secretSize` của cả sender/receiver đúng chuẩn.
- Mỗi lần encapsulation có kết quả riêng; bài test không so sánh ciphertext giữa **hai lần chạy khác nhau** như một golden string.

```java
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.MessageDigest;
import java.util.Arrays;
import javax.crypto.KEM;
import javax.crypto.SecretKey;

public final class MLKemParameterMatrix {
    private record Case(String algorithm, int ciphertextBytes) { }

    private static boolean equalSecrets(SecretKey a, SecretKey b) {
        byte[] x = a.getEncoded();
        byte[] y = b.getEncoded();
        if (x == null || y == null) {
            throw new IllegalStateException(
                    "This matrix test needs extractable software keys");
        }
        try {
            return MessageDigest.isEqual(x, y);
        } finally {
            Arrays.fill(x, (byte) 0);
            Arrays.fill(y, (byte) 0);
        }
    }

    public static void main(String[] args) throws Exception {
        Case[] cases = {
                new Case("ML-KEM-512", 768),
                new Case("ML-KEM-768", 1088),
                new Case("ML-KEM-1024", 1568)
        };

        for (Case test : cases) {
            KeyPair pair = KeyPairGenerator
                    .getInstance(test.algorithm())
                    .generateKeyPair();

            // Cả ba bộ tham số cùng có thể dùng KEM family "ML-KEM".
            KEM kem = KEM.getInstance("ML-KEM");
            KEM.Encapsulator enc = kem.newEncapsulator(pair.getPublic());
            KEM.Decapsulator dec = kem.newDecapsulator(pair.getPrivate());

            if (enc.encapsulationSize() != test.ciphertextBytes()
                    || dec.encapsulationSize() != test.ciphertextBytes()
                    || enc.secretSize() != 32
                    || dec.secretSize() != 32) {
                throw new AssertionError("Unexpected KEM parameters: "
                        + test.algorithm());
            }

            for (int i = 0; i < 3; i++) {
                KEM.Encapsulated output = enc.encapsulate();
                byte[] ciphertext = output.encapsulation();
                if (ciphertext.length != test.ciphertextBytes()) {
                    throw new AssertionError("Wrong ciphertext length");
                }
                SecretKey recovered = dec.decapsulate(ciphertext);
                if (!equalSecrets(output.key(), recovered)) {
                    throw new AssertionError("Secret mismatch: "
                            + test.algorithm());
                }
                Arrays.fill(ciphertext, (byte) 0);
            }

            System.out.printf("%s: PASS (ciphertext=%d, secret=%d)%n",
                    test.algorithm(), test.ciphertextBytes(), 32);
        }
    }
}
```

Chạy:

```bash
javac --release 25 MLKemParameterMatrix.java
java MLKemParameterMatrix
```

Đầu ra khi mọi kiểm thử đạt:

```text
ML-KEM-512: PASS (ciphertext=768, secret=32)
ML-KEM-768: PASS (ciphertext=1088, secret=32)
ML-KEM-1024: PASS (ciphertext=1568, secret=32)
```

**Kiểm thử không chứng minh mật mã an toàn toàn diện.** Chương trình chỉ xác minh round-trip và kích thước với provider đang chạy; nó không thay thế **Known Answer Tests (KAT)** từ bộ kiểm thử chuẩn, đánh giá constant-time/side channels, kiểm tra random generation hoặc chứng nhận FIPS. Khi nâng JDK/provider, cần test trên đúng môi trường đích.

## 10. SecretKey có phải khóa AES ngay sau encapsulation không?

Khi gọi:

```java
KEM.Encapsulated output = encapsulator.encapsulate();
SecretKey kemSecret = output.key(); // thường tên thuật toán "Generic"
```

`kemSecret` là **shared secret 32 byte** từ ML-KEM, không tự là một khóa AES được phân vai trò và ràng buộc với protocol transcript. KEM cung cấp key material; việc tạo **khóa mã hóa**, **khóa MAC**, **IV/nonce**, **key confirmation** hoặc **key separation** cần thêm thiết kế giao thức.

Với **JDK 25 LTS trở lên**, `javax.crypto.KDF` đã chính thức theo **[JEP 510](https://openjdk.org/jeps/510)** và có thể dùng HKDF:

```java
import java.nio.charset.StandardCharsets;
import javax.crypto.KDF;
import javax.crypto.SecretKey;
import javax.crypto.spec.HKDFParameterSpec;

// kemSecret là SecretKey "Generic" nhận từ KEM.
// sessionSalt: byte[] đã được giao thức thống nhất giữa hai bên.
static SecretKey deriveTrafficKey(
        SecretKey kemSecret, byte[] sessionSalt) throws Exception {
    byte[] info = "example-protocol:v1:client-to-server:aes-gcm"
            .getBytes(StandardCharsets.UTF_8);

    var spec = HKDFParameterSpec.ofExtract()
            .addIKM(kemSecret)
            .addSalt(sessionSalt)
            .thenExpand(info, 32);

    return KDF.getInstance("HKDF-SHA256").deriveKey("AES", spec);
}
```

Đây là **trích đoạn phương thức**, không phải giao thức hoàn chỉnh. Nó cho thấy một cách dùng `SecretKey` làm IKM cho KDF mà **không bắt buộc gọi `kemSecret.getEncoded()`**, hữu ích khi provider hỗ trợ xử lý non-extractable secrets. **Không bảo đảm** mọi tổ hợp provider KEM/KDF/HSM đều thực hiện được: phải kiểm thử khả năng tương thích thực tế.

Hai phía cần dùng **cùng IKM (sau KEM), cùng salt, cùng info và cùng output length**, nếu muốn có cùng khóa AES. Trong giao thức thực, `info` phải mang định danh protocol, version, hướng truyền và session context theo thiết kế chuẩn; không thay đổi ngẫu nhiên các label này. **AES-GCM nonce/IV là tham số mã hóa riêng**, không được dùng một lần duy nhất rồi tái sử dụng cho mọi thông điệp chỉ vì đã có KDF.

### So sánh đúng trong demo và xác nhận đúng trong production

| Mục đích | Cách thực hiện | Không được làm |
|---|---|---|
| **Unit test software provider** | `MessageDigest.isEqual(a.getEncoded(), b.getEncoded())` và không log secret. | In/ghi secret bytes để so sánh thủ công. |
| **Interop test với HSM** | Đảm bảo provider có phương thức **key confirmation hoặc crypto operation** trên key không xuất được. | Buộc export key chỉ để giữ nguyên test. |
| **Production key confirmation** | Giao thức xác thực **HMAC/AEAD tag** trên transcript/context đã xác thực, với khóa dẫn xuất theo chuẩn. | Gửi shared secret trực tiếp, so sánh hash secret đơn giản ngoài ngữ cảnh mà không phân tích bảo mật. |
| **Đánh giá khả năng hậu lượng tử** | Chọn tham số ML-KEM theo chính sách, xác thực danh tính, dùng protocol đã được đánh giá. | Tự cho rằng mọi ứng dụng của `KEM` đều an toàn khỏi MITM hoặc được chứng nhận FIPS. |

Theo **NIST SP 800-227 (final tháng 9/2025)**, **key confirmation** là một thành phần hữu ích cho thiết lập khóa, đặc biệt để phát hiện bất đồng do ciphertext bị thay đổi hoặc lỗi truyền. Việc AES-GCM giải mã/xác thực thành công **có thể đóng vai trò key confirmation trong một số giao thức**, nhưng phải ràng buộc đúng **context, thuật toán, danh tính và transcript**; không chỉ thấy một thông điệp “hello” là đủ để chứng minh xác thực đối tác.

## 11. Provider và hỗ trợ thuật toán trên JDK mới

Theo danh sách thuật toán chuẩn Java 25/27, các tên **KEM** là:

- `ML-KEM`: family, hỗ trợ cả ML-KEM-512/768/1024 khi provider hỗ trợ.
- `ML-KEM-512`, `ML-KEM-768`, `ML-KEM-1024`: KEM với bộ tham số cụ thể.
- `DHKEM`: một **KEM khác**, dựa trên Diffie-Hellman, không phải ML-KEM hậu lượng tử.

**SunJCE** của OpenJDK/Oracle JDK 25 hỗ trợ **ML-KEM KEM**, **KeyFactory** và **KeyPairGenerator** tương ứng. Nhưng JCA cho phép thêm provider ngoài (kể cả provider phần cứng), nên **không giả định một runtime image tùy biến hoặc phân phối khác có cùng provider set**.

### Cách kiểm tra provider sau khi đã chọn theo key

```java
KEM kem = KEM.getInstance("ML-KEM");
KEM.Encapsulator enc = kem.newEncapsulator(pair.getPublic());
KEM.Decapsulator dec = kem.newDecapsulator(pair.getPrivate());

System.out.println("Encapsulator provider: " + enc.providerName());
System.out.println("Decapsulator provider: " + dec.providerName());
```

Đây là **trích đoạn**, cần `pair` từ `KeyPairGenerator` và import tương ứng. Theo Javadoc, `KEM.getInstance` có thể **chọn provider trễ** tùy loại public/private key và tham số khi tạo encapsulator/decapsulator. Vì vậy cách lấy `enc.providerName()` hoặc `dec.providerName()` đáng tin cậy hơn việc đoán provider chỉ từ tên `"ML-KEM"`.

**Lưu ý concurrency:** `KEM`, `Encapsulator`, `Decapsulator` là những object immutable theo Javadoc và các method tương ứng được cho phép gọi đồng thời; **mỗi lần encapsulate có kết quả mới**. Điều này khác `KDF` engine trong Java 25, vốn **không mặc nhiên bảo đảm thread-safe**. Đừng suy tính thread-safe của đối tượng này sang các đối tượng mật mã khác như `Cipher` hoặc `KDF`.

### Khi nào chọn provider tường minh?

```java
// Chỉ minh họa cú pháp khi chính sách thật sự yêu cầu provider cụ thể.
KEM fixed = KEM.getInstance("ML-KEM", "SunJCE");
```

Việc chỉ đích danh provider có thể thích hợp nếu hệ thống phải tuân theo chính sách/phần cứng đã đánh giá, nhưng **không nên hardcode `"SunJCE"` trong thư viện dùng chung** khi không cần. Ở HSM, một số private key có thể **không xuất ra ngoài**; khi đó yêu cầu provider hỗ trợ chính loại key đó. Một key được tạo ở provider A không nhất thiết dùng được cho decapsulation ở provider B nếu định dạng/handle không tương thích.

**Sử dụng thuật toán chuẩn ≠ chứng nhận FIPS:** FIPS 203 mô tả ML-KEM; việc runtime Java cung cấp ML-KEM **không tự chứng minh** toàn bộ cryptographic module/system đã được xác nhận tuân thủ FIPS 140, không chứng minh key establishment protocol an toàn và không thay thế đánh giá side-channel hay cấu hình HSM.

## 12. Các lỗi thường gặp trong chương trình ML-KEM

| Lỗi / giả định | Vì sao sai? | Cách xử lý |
|---|---|---|
| “`javax.crypto.KEM` mới được thêm vào Java 24.” | **API KEM đã có từ Java 21 (JEP 452)**; Java 24 thêm **triển khai ML-KEM** theo JEP 496. | Phân biệt **API engine** với **provider/algorithm support**. |
| “ML-KEM của Java 24 vẫn là preview.” | JEP 496 là tính năng **chính thức**, không dùng cờ preview. | Dùng API chuẩn JDK 24+, ưu tiên JDK 25 LTS cho hệ thống mới. |
| “`KEM.getInstance("AES")` dùng để tạo AES session key.” | AES là thuật toán đối xứng, không phải tên KEM. | Dùng `KEM.getInstance("ML-KEM")`, rồi KDF/AES riêng. |
| “`KeyPairGenerator` cho luôn shared secret.” | Nó chỉ tạo public/private key pair. | Dùng encapsulation phía sender và decapsulation phía receiver. |
| “`encapsulation()` là secret cần giữ kín.” | Nó là **ciphertext** được truyền qua kênh công khai. | **Giữ kín `key()`**, chỉ gửi ciphertext. |
| “Dùng một ciphertext bất kỳ đúng độ dài thì decapsulation luôn ném lỗi.” | **Implicit rejection** có thể trả secret khác. | Xác thực ở bước key confirmation/AEAD, không coi thiếu exception là thành công. |
| “Sai độ dài ciphertext cũng nên được decapsulate để xem sao.” | API quy định `DecapsulateException` khi kích thước sai; input network cần giới hạn. | Validate framing/size sớm, xử lý exception và hạn chế allocation. |
| “`getPublic().getEncoded().length` phải bằng 1184 với ML-KEM-768.” | Đó thường là **X.509 encoding**, không phải raw FIPS key. | Phân biệt key encoding/wrapper với raw dimensions. |
| “`SecretKey.getAlgorithm()` phải là `AES` ngay sau `encapsulate()`.” | Secret mặc định tên **`Generic`**. | Dùng KDF/labels để dẫn xuất khóa AES theo protocol. |
| “Chỉ cần `MessageDigest.isEqual` ở hai máy thì hoàn thành xác thực.” | Muốn so sánh bằng cách đó phải tiết lộ secret; không an toàn. | Chỉ dùng trong local unit test; network dùng key confirmation theo protocol. |
| “Mọi provider đều cho `SecretKey.getEncoded()`.” | HSM/private handle có thể không xuất dữ liệu. | Dùng key handle + primitive provider phù hợp, test interop. |
| “Public key Bob lấy ở HTTP nào cũng được.” | Kẻ tấn công có thể thay public key và tạo **MITM/key-substitution**. | Xác thực public key/cert và transcript bằng giao thức được đánh giá. |
| “Dùng lại AES-GCM nonce an toàn vì ML-KEM hậu lượng tử.” | ML-KEM không đổi quy tắc **nonce uniqueness per AES key**. | Quản lý nonce/AEAD riêng, theo giao thức có key separation. |
| “Gọi `encapsulate()` lần hai cho cùng ciphertext kết quả cũ.” | Mỗi lần encapsulate sinh secret và ciphertext mới. | Giữ đúng cặp `(secret, ciphertext)` cho từng lần tạo. |

### Các exception cần phân biệt

| API | Nhóm lỗi chính | Phản ứng hợp lý |
|---|---|---|
| `KeyPairGenerator.getInstance("ML-KEM-768")` | `NoSuchAlgorithmException` nếu thiếu provider/algorithm. | Kiểm tra JDK/provider, dừng với thông báo môi trường không hỗ trợ. |
| `KEM.getInstance("ML-KEM")` | `NoSuchAlgorithmException`. | Không tự hạ cấp sang thuật toán khác. |
| `KEM.newEncapsulator(publicKey)` | `InvalidKeyException` nếu key không hợp lệ/không tương thích. | Từ chối public key, không thử diễn giải bằng algorithm khác tùy tiện. |
| `KEM.newDecapsulator(privateKey)` | `InvalidKeyException` nếu private key không phù hợp. | Kiểm tra key provenance và cấu hình provider. |
| `Decapsulator.decapsulate(ciphertext)` | `DecapsulateException` cho input không hợp lệ như **sai độ dài**. | Từ chối thông điệp, log mã lỗi không nhạy cảm. |
| `Decapsulator.decapsulate` với ciphertext bị sửa nhưng đủ dài | Có thể **trả một secret khác** theo implicit rejection. | Key confirmation/AEAD tag phát hiện bất đồng; không công bố oracle về trạng thái nội bộ. |

**Chú ý:** không catch `GeneralSecurityException` rồi chạy với một khóa mặc định/hardcoded chỉ để phiên kết nối tiếp tục; đó là **fail-open** trong cơ chế thiết lập khóa. Khi key establishment không hợp lệ, từ chối thiết lập phiên hoặc thực hiện một fallback **đã được protocol thương lượng và bảo vệ khỏi downgrade**, không hạ cấp âm thầm.

## 13. Bảo mật giao thức: ML-KEM chưa tự xác thực đối tác

### Public key authentication là điều kiện tiên quyết

Trong mô hình hai bên trao đổi ciphertext, Alice cần **xác thực public key Bob**. Nếu attacker có thể thay public key trên đường truyền:

1. Alice nghĩ mình nhận public key Bob nhưng thực ra nhận key attacker.
2. Alice encapsulate vào key attacker, tạo secret mà attacker giải được bằng private key của mình.
3. Không có authentication/key binding, việc `KEM` chạy không báo lỗi không có nghĩa Alice đang liên lạc với đúng Bob.

Vì thế, giao thức thực phải xác thực public key bằng **certificate/trust chain, chữ ký hoặc một cơ chế xác thực đã được thiết kế**. Bản thân ML-KEM không phải ML-DSA; **ML-DSA** (FIPS 204) là chữ ký số hậu lượng tử có mục đích khác.

### Bảo vệ chống thay đổi ciphertext và downgrade

Ngay cả khi public key đã xác thực, attacker còn có thể sửa ciphertext KEM. Với **implicit rejection**, Bob có thể có một **shared secret khác** mà không nhận exception. Nếu tiếp tục dùng raw secret đó mà không xác nhận, hai phía sẽ không có cùng khóa, hoặc thiết kế protocol có thể vô tình tiết lộ thông tin.

Một giao thức an toàn cần quy định:

- **Algorithm/parameter set negotiation** có xác thực, tránh downgrade từ ML-KEM-768 xuống bộ tham số bị chính sách cấm.
- **Protocol version, identities, context và transcript binding** khi dẫn xuất khóa.
- **Key confirmation** được bảo vệ bằng phép mật mã phù hợp với khóa được dẫn xuất (ví dụ một thông điệp authenticated bằng AEAD), khi giao thức yêu cầu.
- **Không gửi raw shared secret**, không đưa key bytes vào log, exception, URL hay metric.
- **Giới hạn tài nguyên** (payload size, số lần decapsulation, rate limit) để giảm DoS từ input không đáng tin cậy.
- **Thời gian sống private key và key rotation**, tính sẵn sàng và audit của provider, phương án khôi phục dữ liệu có kiểm soát.

**Không tự xây giao thức TLS chỉ từ ví dụ này.** Khi cần kết nối mạng, dùng **TLS 1.3/HPKE hoặc giao thức đã được chuẩn hóa và thư viện đã được kiểm thử**, theo đúng cơ chế PQ/hybrid mà chúng hỗ trợ.

### Hybrid key establishment

Một số giao thức hiện đại kết hợp **ML-KEM** với một thành phần **classical** như X25519 để giảm phụ thuộc hoàn toàn vào một họ primitive khi chuyển đổi hậu lượng tử. Điều này **không** đồng nghĩa có thể nối raw shared secret của hai primitive theo ý muốn rồi dùng làm AES key:

```text
ML-KEM secret ─────┐
                   ├─► protocol-defined hybrid combiner / KDF
X25519 secret ─────┘             │
                                └─► symmetric traffic keys
```

Trật tự, encoding, KDF labels, transcript và downgrade protection phải theo chuẩn của **giao thức hybrid cụ thể**. Không sử dụng `KEM.getInstance("ML-KEM")` đơn lẻ rồi tuyên bố ứng dụng có TLS hybrid được xác thực.

## 14. Kiểm thử vận hành trên JDK 25/27

| Bài kiểm thử | Cách đánh giá | Tiêu chí đạt |
|---|---|---|
| **Round-trip ML-KEM-768** | Chạy `MLKemRoundTrip` với software provider. | Two `SecretKey` trùng nhau; ciphertext 1088 byte, secret 32 byte. |
| **Parameter matrix** | Chạy `MLKemParameterMatrix` trên 512/768/1024. | 3 bộ đều PASS; kích thước ciphertext khớp FIPS 203. |
| **Input sai độ dài** | Truncate một byte. | `DecapsulateException` được bắt; không tạo phiên. |
| **Input bị thay nhưng đúng độ dài** | Flip một bit ciphertext. | Không yêu cầu exception; xác nhận secret không khớp hoặc key confirmation thất bại. |
| **Sai cặp khóa** | Decap ciphertext bằng private key khác cùng parameter set. | Không dùng secret này để chấp nhận phiên; key confirmation/AEAD fail. |
| **Provider khác** | Chạy với JDK/distribution hoặc HSM được hỗ trợ. | Algorithm/key format tương thích; `SecretKey` không bắt buộc export được. |
| **Runtime image `jlink` tối giản** | Dùng executable `image/bin/java` để chạy test. | Provider và module `java.base` khả dụng, khả năng hardware được kiểm chứng nếu cần. |
| **Authentication** | Cố thay public key hợp lệ bằng public key khác trong quy trình phân phối. | Trust/identity validation **từ chối** trước khi thiết lập phiên. |
| **KDF + AEAD integration** | Dẫn xuất cùng traffic key, encrypt/decrypt có tag. | Ciphertext và tag đúng pass; thay ciphertext/KDF context/tag bị từ chối. |
| **DoS/rate limit** | Gửi nhiều message sai length, input lớn và quá nhiều request. | Không cấp phát vô hạn, không overload CPU/heap, không lộ secret trong lỗi. |

### Khi nâng JDK hoặc đổi nhà cung cấp

Thực hiện theo chuỗi **JDK 25 LTS → JDK mới**:

1. Ghi chính xác **vendor, phiên bản JDK/build, OS/CPU**, các security providers và thứ tự của chúng.
2. Kiểm tra `KEM.getInstance("ML-KEM")`, `KeyPairGenerator.getInstance("ML-KEM-768")` và `KeyFactory.getInstance("ML-KEM")` vẫn khả dụng.
3. Chạy matrix test trên ba parameter sets và các negative tests (đặc biệt chiều dài và implicit rejection).
4. Kiểm tra import/export **X.509 public key** và định dạng private key/chứng chỉ **chỉ trong phạm vi được phép**, không log hay lưu private key thô.
5. Chạy **interop** giữa hai endpoint/provider và key confirmation theo protocol thực, không chỉ chạy hai bên trên một JVM.
6. Kiểm tra hiệu năng **key generation**, **encapsulate**, **decapsulate**, heap/RSS, request p95/p99; kích thước ciphertext lớn hơn classical algorithms có thể ảnh hưởng băng thông và handshake.
7. Kiểm tra chính sách **FIPS/crypto validation** trên provider và cấu hình thực tế; không đánh đồng algorithm support với chứng nhận tuân thủ.
8. Có phương án rollback mà không thay đổi mật mã của phiên đã thiết lập một cách không xác thực; **không tạo downgrade path âm thầm**.

**Không đo tốc độ bằng một vòng lặp 10 lần rồi lấy kết quả làm cam kết production.** Chi phí RNG/JIT/GC, hardware acceleration, HSM, network và lượng traffic có thể ảnh hưởng lớn. Dùng phép đo có warm-up, nhiều mẫu, có phiên bản input và mã được ghi nhận.

## 15. Câu hỏi và bài tập tự kiểm tra

1. `javax.crypto.KEM` xuất hiện chính thức từ JDK nào? ML-KEM được Java hỗ trợ từ JDK nào và theo JEP nào? Có cần `--enable-preview` không?
2. Trong mô hình Alice/Bob, ai giữ private key, ai gọi `newEncapsulator` và ai gọi `newDecapsulator`?
3. `KEM.Encapsulated.key()` và `KEM.Encapsulated.encapsulation()` khác nhau thế nào? Thành phần nào có thể gửi cho receiver?
4. Vì sao `KeyPairGenerator.getInstance("ML-KEM-768")` và `KEM.getInstance("ML-KEM")` là hai lệnh khác nhau nhưng có thể dùng cùng nhau?
5. Nêu kích thước raw ciphertext và shared secret của ML-KEM-512, ML-KEM-768 và ML-KEM-1024. Vì sao `publicKey.getEncoded().length` không nhất thiết bằng độ dài public key raw theo FIPS 203?
6. `SecretKey.getAlgorithm()` thường là gì ngay sau `encapsulate()`? Có nên đưa trực tiếp giá trị đó vào `Cipher.getInstance("AES/GCM/NoPadding")` mà không xác định key derivation protocol?
7. Nếu ciphertext 1087 byte gửi cho ML-KEM-768, `decapsulate` nên xảy ra điều gì? Nếu ciphertext vẫn 1088 byte nhưng bị sửa một bit thì sao?
8. Tại sao test local có thể dùng `MessageDigest.isEqual(a.getEncoded(), b.getEncoded())` nhưng không thể dùng bằng cách gửi `a.getEncoded()` lên network?
9. Nếu hai bên decapsulate/encapsulate được hai secret khác nhau nhưng không có exception, giao thức nên dựa vào cơ chế nào để phát hiện?
10. Nếu thêm `KDF.getInstance("HKDF-SHA256")` trên Java 24, trạng thái KDF API lúc đó là gì? Trên JDK 25+ có khác gì?
11. Vì sao public key ML-KEM **phải được xác thực** trước khi dùng? ML-KEM có thay thế chữ ký số ML-DSA hay TLS certificate không?
12. Một ứng dụng cần hybrid ML-KEM+X25519. Vì sao không chỉ nối hai mảng raw secret rồi cắt 32 byte đầu làm AES key?
13. Khi `SecretKey.getEncoded() == null` do HSM, cần thay đổi kiểm thử equal-secret như thế nào?
14. Viết test cho bộ tham số `ML-KEM-1024` và kiểm tra ciphertext 1568 byte, secret 32 byte. Sử dụng `encapsulationSize()`/`secretSize()` thay hardcode sẽ có lợi gì?
15. Một runtime image chỉ có `java.base` chạy được `KEM` trên OpenJDK, nhưng kết nối HSM không hoạt động. Nên kiểm tra provider/module/configuration nào trước khi kết luận thuật toán không được hỗ trợ?

## 16. Tài liệu chuẩn và tham khảo chính thức

- [OpenJDK — JEP 452: Key Encapsulation Mechanism API](https://openjdk.org/jeps/452): **`javax.crypto.KEM` chính thức từ Java 21**, phân biệt API chung với thuật toán ML-KEM.
- [OpenJDK — JEP 496: Quantum-Resistant Module-Lattice-Based Key Encapsulation Mechanism](https://openjdk.org/jeps/496): hỗ trợ **ML-KEM theo FIPS 203 chính thức trong Java 24**.
- [NIST — FIPS 203: Module-Lattice-Based Key-Encapsulation Mechanism Standard](https://doi.org/10.6028/NIST.FIPS.203): **KeyGen/Encaps/Decaps**, ba parameter sets, kích thước ciphertext/shared secret, kiểm tra đầu vào và implicit rejection.
- [NIST — SP 800-227: Recommendations for Key-Encapsulation Mechanisms (Final, September 2025)](https://csrc.nist.gov/pubs/sp/800/227/final): cách dùng KEM an toàn, xác thực, key confirmation, điều kiện giao thức và quản lý khóa.
- [Oracle — `javax.crypto.KEM`, Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/KEM.html): `getInstance`, `newEncapsulator`, `newDecapsulator`, provider selection và thread-safety.
- [Oracle — `KEM.Encapsulator`, Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/KEM.Encapsulator.html): `encapsulate`, `encapsulationSize`, `secretSize` và `providerName`.
- [Oracle — `KEM.Decapsulator`, Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/KEM.Decapsulator.html): `decapsulate`, thông số/exception, thứ tự và độ dài của key material.
- [Oracle — `KEM.Encapsulated`, Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/KEM.Encapsulated.html): `key`, `encapsulation` và `params`.
- [Oracle — `javax.crypto.KEM`, Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/javax/crypto/KEM.html): đối chiếu API vẫn áp dụng ở JDK hiện hành.
- [Oracle — `NamedParameterSpec`, Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/spec/NamedParameterSpec.html): `ML_KEM_512`, `ML_KEM_768`, `ML_KEM_1024`.
- [Oracle — Java Security Standard Algorithm Names, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/security/standard-names.html): tên `ML-KEM`, `ML-KEM-512/768/1024` cho KEM, key pair, và quy tắc `Key.getAlgorithm()`.
- [Oracle — JDK Providers Documentation, JDK 25](https://docs.oracle.com/en/java/javase/25/security/oracle-providers.html): hỗ trợ ML-KEM qua SunJCE, cùng các provider/thuật toán JCA khác.
- [Oracle — Java Cryptography Architecture (JCA) Reference Guide, JDK 25](https://docs.oracle.com/en/java/javase/25/security/java-cryptography-architecture-jca-reference-guide.html): luồng ví dụ KEM, import/export khóa và quản lý engine/provider.
- [OpenJDK — JEP 510: Key Derivation Function API](https://openjdk.org/jeps/510): **`javax.crypto.KDF` chính thức từ Java 25**, tiện dùng HKDF sau ML-KEM.
- [Oracle — `HKDFParameterSpec`, Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/spec/HKDFParameterSpec.html): cách dùng IKM `SecretKey`, salt và info.
- [OpenJDK — JEP 497: Quantum-Resistant Module-Lattice-Based Digital Signature Algorithm](https://openjdk.org/jeps/497): **ML-DSA là chữ ký số**, không phải KEM.

**Ghi nhớ:** `javax.crypto.KEM` là **API chính thức từ Java 21**, còn **ML-KEM được hỗ trợ từ Java 24** qua JEP 496 và tiếp tục có trên JDK 25–27. Bob tạo cặp khóa, Alice **encapsulate bằng public key** để nhận `(sharedSecret, ciphertext)`, và Bob **decapsulate bằng private key** để nhận shared secret tương ứng. Chỉ **ciphertext** được truyền qua mạng; không truyền raw secret. **Sai độ dài** thường bị `DecapsulateException`, còn **sai nội dung đúng độ dài** có thể dẫn tới **implicit rejection và secret khác**. Muốn bảo mật thực, hãy xác thực public key, sử dụng KDF/key confirmation theo giao thức chuẩn và kiểm thử khả năng tương thích với provider/JDK đang triển khai.
