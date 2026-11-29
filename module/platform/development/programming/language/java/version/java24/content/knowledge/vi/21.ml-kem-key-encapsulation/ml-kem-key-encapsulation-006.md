# Định dạng khóa, dữ liệu encapsulation và giới hạn tích hợp giao thức

> **Chương: Trao đổi khóa ML-KEM — Java 24.** **JEP 496 — Quantum-Resistant Module-Lattice-Based Key-Encapsulation Mechanism** đưa **ML-KEM** (theo **NIST FIPS 203**) vào các nhà cung cấp mã hóa chuẩn của **JDK 24** thông qua `KeyPairGenerator`, `KeyFactory` và `javax.crypto.KEM`. Tính năng này **đã chính thức**, không phải preview và không cần `--enable-preview`. Chủ đề của bài là **định dạng public/private key**, sự khác nhau giữa **encapsulation ciphertext** và **shared secret**, cũng như điều gì còn thiếu khi ghép primitive này vào một giao thức mạng an toàn. Tại **29/11/2026**, Java 24 non-LTS đã qua vòng cập nhật thông thường; ưu tiên bản JDK còn được hỗ trợ như **Java 25 LTS** và kiểm tra nhà cung cấp/protocol implementation thực tế. **Lưu ý cập nhật:** RFC 9935 (03/2026) đã chuẩn hóa cách dùng ML-KEM trong X.509/PKCS#8; **JEP 527 trong JDK 27** mới đưa nhóm trao đổi khóa **hybrid hậu lượng tử cho TLS 1.3** vào SunJSSE. **JDK 24 có primitive ML-KEM không đồng nghĩa TLS 1.3 tự chọn ML-KEM**.

## 1. ML-KEM là cơ chế gì?

**ML-KEM** là *Key Encapsulation Mechanism* dựa trên cấu trúc module-lattice (module-LWE), được NIST chuẩn hóa trong **FIPS 203**. Nó được thiết kế để thiết lập **một shared secret 32 byte** giữa hai bên, dùng public key của bên nhận để tạo dữ liệu gửi đi và dùng private key của bên nhận để khôi phục cùng secret.

ML-KEM **không phải**:

- Thuật toán ký số: tính xác thực chữ ký hậu lượng tử là chủ đề **ML-DSA** (FIPS 204, JEP 497), API và key hoàn toàn khác.
- API mã hóa trực tiếp một tệp tùy ý: ML-KEM **không** nhận plaintext và trả về ciphertext của plaintext như `AES/GCM`.
- Một giao thức mạng hoàn chỉnh: nó không tự định nghĩa cách gửi public key, xác thực danh tính, truyền bản tin, chống replay hoặc xác nhận quyền sở hữu secret.
- Một cơ chế chứng minh an toàn tuyệt đối trước mọi máy tính lượng tử tương lai: nó có mức an toàn **được phân tích theo giả định mật mã và tiêu chuẩn hiện hành**.
- “Kyber draft” có thể thay thế byte-for-byte vô điều kiện: **FIPS 203 ML-KEM** và những phiên bản CRYSTALS-Kyber trước chuẩn hóa có khác biệt cần xử lý khi interoperability.

**Khái niệm hai chiều:** phía nhận (receiver) thường giữ **key pair**; phía gửi (sender) chỉ cần **public key** của receiver để encapsulate.

```mermaid
sequenceDiagram
    participant R as Receiver
    participant S as Sender
    R->>R: Sinh ML-KEM key pair (pk, sk)
    R-->>S: Công bố pk qua kênh có xác thực
    S->>S: Encapsulate(pk) => ciphertext ct + shared secret K
    S-->>R: Gửi ct (không gửi K)
    R->>R: Decapsulate(sk, ct) => K'
    Note over S,R: Nếu đúng key/ciphertext thì K = K'
    Note over S,R: K được đưa vào KDF, AEAD và transcript binding
```

Lưu ý chữ “**kênh có xác thực**”: nếu kẻ tấn công thay public key của receiver bằng public key của họ, sender vẫn có thể encapsulate “thành công”, nhưng **đang chia sẻ secret với sai người**. Primitive KEM **không tự kiểm tra danh tính người nhận**.

## 2. Ba parameter sets và kích thước thô theo FIPS 203

FIPS 203 quy định ba bộ tham số:

| Bộ tham số | Mức bảo mật NIST | **Encapsulation key** (public thô) | **Decapsulation key** (private expanded thô) | **Ciphertext encapsulation** | **Shared secret** |
| --- | --- | ---: | ---: | ---: | ---: |
| **ML-KEM-512** | Category 1 | 800 byte | 1.632 byte | **768 byte** | **32 byte** |
| **ML-KEM-768** | Category 3 | 1.184 byte | 2.400 byte | **1.088 byte** | **32 byte** |
| **ML-KEM-1024** | Category 5 | 1.568 byte | 3.168 byte | **1.568 byte** | **32 byte** |

**Đây là kích thước dữ liệu thô của FIPS 203, không phải mặc định độ dài `PublicKey.getEncoded()` hoặc `PrivateKey.getEncoded()` của Java.**

- **Encapsulation key `ek`** là public key thô, để sender encapsulate.
- **Decapsulation key `dk`** là private key thô ở dạng expanded, để receiver decapsulate.
- **Ciphertext `ct`** là **dữ liệu encapsulation** gửi từ sender tới receiver; không phải một tài liệu đã được mã hóa bằng AES.
- **Shared secret `K`** luôn có **32 byte**, dù chọn 512/768/1024; khác biệt độ mạnh nằm ở **bộ tham số cấu trúc lattice**, không phải ở việc tăng chiều dài shared secret.
- **Category 1/3/5** là các mức an toàn mục tiêu của NIST; không nên tự dịch thành “khóa AES-128/192/256” theo cách khẳng định tương đương chính xác cho mọi mô hình tấn công.

Theo FIPS 203, seed private key có dạng **64 byte** dùng để dẫn xuất lại expanded key và public key. Seed **không giống** expanded decapsulation key 1.632/2.400/3.168 byte. Trong giao thức hoặc định dạng lưu trữ, cần biết **đang dùng dạng nào**, không đoán qua một chuỗi bytes.

### Chọn bộ tham số

- **ML-KEM-768** thường là lựa chọn cân bằng và rất phổ biến cho triển khai mới, nhưng phải theo **protocol suite và chính sách bảo mật** của đối tác.
- **ML-KEM-512** có kích thước truyền thấp hơn, đổi lại mức an toàn mục tiêu thấp hơn.
- **ML-KEM-1024** có mức an toàn mục tiêu cao hơn nhưng public key và ciphertext lớn hơn, tăng băng thông, RAM, packet fragmentation và CPU.
- Không thương lượng bộ tham số bằng suy đoán kích thước một buffer. Nên mang **algorithm ID hoặc suite ID được chuẩn hóa** theo protocol.

Đặc biệt với TLS: không được tùy ý “đổi lên ML-KEM-1024” nếu peer không hỗ trợ named group của suite ấy.

## 3. Các lớp Java 24 phục vụ ML-KEM

JEP 496 thêm **implementation** cho ML-KEM vào **SunJCE**; còn **KEM engine class** `javax.crypto.KEM` đã có từ **JDK 21**. Nhờ vậy code sử dụng các JCA/JCE APIs đã định hình thay vì API độc lập của một thư viện Kyber.

| API | Lệnh điển hình | Mục đích |
| --- | --- | --- |
| `KeyPairGenerator` | `getInstance("ML-KEM")` | Sinh cặp public/private key |
| `NamedParameterSpec` | `ML_KEM_512`, `ML_KEM_768`, `ML_KEM_1024` | Chọn tham số FIPS 203 |
| `KeyFactory` | `getInstance("ML-KEM")` | Chuyển public/private key từ hoặc sang key specs |
| `X509EncodedKeySpec` | `new X509EncodedKeySpec(bytes)` | Nhận public key theo **X.509 SubjectPublicKeyInfo DER** |
| `PKCS8EncodedKeySpec` | `new PKCS8EncodedKeySpec(bytes)` | Nhận private key theo **PKCS#8 DER** |
| `KEM` | `KEM.getInstance("ML-KEM")` | Tạo encapsulator và decapsulator |
| `KEM.Encapsulated` | `key()`, `encapsulation()`, `params()` | Lấy shared secret, ciphertext và optional parameters |
| `KEM.Decapsulator` | `decapsulate(ciphertext)` | Khôi phục shared secret phía receiver |
| `MessageDigest.isEqual` | So sánh hai bản sao secret trong **test** | Không in secret ra log |

Cú pháp dùng family algorithm:

```java
var generator = java.security.KeyPairGenerator.getInstance("ML-KEM");
generator.initialize(java.security.spec.NamedParameterSpec.ML_KEM_768);
var keyPair = generator.generateKeyPair();

var kem = javax.crypto.KEM.getInstance("ML-KEM");
var packet = kem.newEncapsulator(keyPair.getPublic()).encapsulate();
var result = kem.newDecapsulator(keyPair.getPrivate())
                .decapsulate(packet.encapsulation());
```

Có thể yêu cầu algorithm name cụ thể `KeyPairGenerator.getInstance("ML-KEM-768")` theo standard names. Tuy nhiên `keyPair.getPublic().getAlgorithm()` thường trả **family name** `"ML-KEM"`, **không nhất thiết trả `"ML-KEM-768"`**. Do đó **không dùng riêng `getAlgorithm()` để làm suite negotiation**.

### Không cần preview/module tùy chỉnh

```sh
javac --release 24 MlKemFormatsDemo.java
java MlKemFormatsDemo
```

Mẫu trên chỉ dùng API có trong Java 24; không cần `--enable-preview` hoặc incubator module. Nếu chạy trên một JDK 21–23 không có ML-KEM provider tương ứng, `getInstance("ML-KEM")` có thể báo `NoSuchAlgorithmException`.

## 4. Ba dạng dữ liệu phải phân biệt

Một phiên ML-KEM sẽ liên quan ít nhất ba loại bytes:

| Dữ liệu | Nguồn | Có đưa qua mạng? | Có giữ bí mật? |
| --- | --- | --- | --- |
| **Public key** (encapsulation key) | Receiver tạo key pair và công bố | **Có**, nhưng phải gắn với **danh tính đáng tin cậy** | Không |
| **Encapsulation ciphertext** | Sender sinh bằng public key của receiver | **Có**, thường là một phần của handshake/envelope | Không nhất thiết bí mật; **phải được ràng buộc/xác thực theo giao thức** |
| **Shared secret** | Sender `encapsulate` tạo ra; receiver `decapsulate` khôi phục | **KHÔNG** gửi | **Có**; đưa vào KDF/AEAD theo suite |
| **Private key** (decapsulation key) | Receiver sinh và cất giữ | **KHÔNG** phân phối như dữ liệu handshake | **Có**, phải bảo vệ nghiêm ngặt |

`KEM.Encapsulated.encapsulation()` và `KEM.Encapsulated.key()` **không phải cùng một giá trị**. Nếu gửi `key().getEncoded()` cùng bản tin thì đã làm lộ shared secret và phá tính bảo mật của giao thức.

### `params()` không có nghĩa “tham số ML-KEM-768”

`KEM.Encapsulated` có ba trường:

```java
SecretKey secret = packet.key();        // Giữ bí mật, không gửi
byte[] ciphertext = packet.encapsulation(); // Gửi theo protocol
byte[] optionalParams = packet.params();    // Có thể null
```

`params()` là vùng **optional auxiliary parameters** trong API chung `KEM`, **không phải** chỗ bắt buộc mang identifier `ML-KEM-768`. Với ML-KEM, bộ tham số được xác định bởi key/algorithm được chọn theo provider, và protocol phải định nghĩa **suite ID** ở bước thương lượng. Không dựa vào `params() == null` để suy “không cần kiểm tra thuật toán”.

### Một encapsulation khác một key exchange hai chiều

Trong KEM chuẩn, sender tạo một ciphertext và shared secret **cho một receiver public key**. Đây **không phải** thuật toán `KeyAgreement` nơi cả hai bên đơn thuần trao đổi public keys và tính cùng secret theo cùng quy trình. Việc chuyển thành **authenticated key establishment** cần thêm thiết kế về danh tính, transcript và xác nhận khóa.

## 5. Định dạng khóa: raw FIPS 203, X.509/SPKI và PKCS#8

Cần phân biệt **nội dung key thô của thuật toán** với **định dạng đóng gói key để lưu trữ và trao đổi**.

### Public key của receiver

- FIPS 203: encapsulation key thô của ML-KEM-768 là **1.184 byte**.
- Java `PublicKey.getFormat()` trong các provider hỗ trợ export có thể trả **`"X.509"`**, tức **DER SubjectPublicKeyInfo**.
- `PublicKey.getEncoded()` khi ấy trả toàn bộ cấu trúc **SPKI**, gồm **AlgorithmIdentifier/OID** và vùng public key; **số byte lớn hơn 1.184**.
- Khi giao tiếp với code khác, dùng `KeyFactory.generatePublic(new X509EncodedKeySpec(spkiDer))` nếu hai bên thống nhất định dạng X.509 SPKI DER.
- Nếu đối tác chỉ nhận public key **raw** (1.184 byte), **không gửi nguyên `getEncoded()` của Java** rồi coi đó là raw. Cần dùng adapter/định dạng giao thức được chuẩn hóa.

### Private key của receiver

- FIPS 203: **expanded decapsulation key** ML-KEM-768 là **2.400 byte**.
- Một key pair có thể được tạo từ một **seed 64 byte**. Seed và expanded key **khác nhau về dạng biểu diễn**.
- Java `PrivateKey.getFormat()` của provider cho phép export có thể trả **`"PKCS#8"`**; `getEncoded()` khi ấy mang cấu trúc DER (PrivateKeyInfo/OneAsymmetricKey) có metadata thuật toán và key material.
- **Không lấy độ dài `privateKey.getEncoded()` để suy nó nhất thiết bằng 2.400 byte**, vì nó có thể chứa seed hoặc expanded key trong các cấu trúc bao ngoài.
- Với HSM/PKCS#11 hoặc provider không cho xuất private key, `getEncoded()` có thể **trả `null`**. Thiết kế thực tế nên dùng **key handle** của provider thay vì ép xuất private key.

### RFC 9935 (03/2026) và định dạng ML-KEM trong X.509

**RFC 9935 — ML-KEM in Certificates** làm rõ các thuật toán, OIDs và biểu diễn khóa theo PKIX:

| Bộ tham số | OID `id-alg-ml-kem-*` | Public key thô trong SPKI |
| --- | --- | ---: |
| ML-KEM-512 | `2.16.840.1.101.3.4.4.1` | 800 byte |
| ML-KEM-768 | `2.16.840.1.101.3.4.4.2` | 1.184 byte |
| ML-KEM-1024 | `2.16.840.1.101.3.4.4.3` | 1.568 byte |

Theo RFC này, trường `AlgorithmIdentifier.parameters` của ML-KEM phải **vắng mặt** (không chèn `NULL` tùy ý), còn public key thô nằm trong `subjectPublicKey` **BIT STRING** của SPKI. Khi private key được đóng gói, RFC mô tả các lựa chọn **seed-only** (64 byte), **expanded-key** hoặc cấu trúc có cả hai, với **ASN.1 tags rõ ràng** để phân biệt.

**RFC 9935 mới hơn ngày phát hành Java 24.** Do đó, ngay cả khi cả hai thư viện tuyên bố hỗ trợ ML-KEM và X.509/PKCS#8, **phải thử nhập/xuất thực tế** giữa JDK 24, JDK 25/27, OpenSSL hoặc HSM: có thể khác phiên bản encoding hoặc các biến thể private-key format được chấp nhận. Không khẳng định mọi thứ tự tương thích chỉ từ tên `"ML-KEM"`.

### Không nhầm PEM với DER

Các chuỗi:

```text
-----BEGIN PUBLIC KEY-----
... base64 ...
-----END PUBLIC KEY-----
```

là **dạng văn bản PEM** bọc một cấu trúc key (thường là DER). `getEncoded()` của Java trả **binary bytes**, không tự thêm dấu header PEM. Trên JDK 24 có thể dùng Base64 và đúng nhãn PEM khi cần giao tiếp với hệ khác, nhưng **không phải mọi dạng PEM/PKCS#8/seed/raw đều như nhau**. JDK 27 có PEM APIs vẫn ở trạng thái preview (JEP 538); không dùng chúng làm điều kiện bắt buộc của ví dụ JDK 24.

## 6. Ví dụ hoàn chỉnh Java 24: round trip khóa và encapsulation

Tạo file **`MlKemFormatsDemo.java`** (một tệp có thể biên dịch/chạy bằng **JDK 24 hoặc mới hơn**, không dùng preview):

```java
import java.security.KeyFactory;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.MessageDigest;
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.spec.NamedParameterSpec;
import java.security.spec.PKCS8EncodedKeySpec;
import java.security.spec.X509EncodedKeySpec;
import java.util.Arrays;
import javax.crypto.DecapsulateException;
import javax.crypto.KEM;
import javax.crypto.SecretKey;

public final class MlKemFormatsDemo {

    public static void main(String[] args) throws Exception {
        // Receiver: sinh key pair ở parameter set được chọn rõ ràng.
        var generator = KeyPairGenerator.getInstance("ML-KEM");
        generator.initialize(NamedParameterSpec.ML_KEM_768);
        KeyPair pair = generator.generateKeyPair();

        // Chỉ minh họa luồng export của provider hỗ trợ xuất khóa.
        byte[] publicDer = pair.getPublic().getEncoded();
        byte[] privateDer = pair.getPrivate().getEncoded();
        if (publicDer == null || privateDer == null) {
            throw new IllegalStateException(
                    "Provider không cho phép xuất một trong các khóa");
        }

        // KeyFactory nạp lại cấu trúc DER — KHÔNG phải raw 1184/2400 bytes.
        KeyFactory factory = KeyFactory.getInstance("ML-KEM");
        PublicKey receiverPublic = factory.generatePublic(
                new X509EncodedKeySpec(publicDer));
        PrivateKey receiverPrivate = factory.generatePrivate(
                new PKCS8EncodedKeySpec(privateDer));

        KEM kem = KEM.getInstance("ML-KEM");

        // Sender: dùng public key của receiver.
        KEM.Encapsulator encapsulator = kem.newEncapsulator(receiverPublic);
        KEM.Encapsulated packet = encapsulator.encapsulate();
        byte[] ciphertext = packet.encapsulation();
        SecretKey senderSecret = packet.key(); // Không gửi ra ngoài.

        // Receiver: dùng private key khôi phục shared secret.
        KEM.Decapsulator decapsulator = kem.newDecapsulator(receiverPrivate);
        SecretKey receiverSecret = decapsulator.decapsulate(ciphertext);

        // Test SunJCE: shared secret có thể export để so sánh.
        byte[] senderBytes = senderSecret.getEncoded();
        byte[] receiverBytes = receiverSecret.getEncoded();
        if (senderBytes == null || receiverBytes == null) {
            throw new IllegalStateException(
                    "Provider không cho phép đọc secret bytes trong demo");
        }

        if (!MessageDigest.isEqual(senderBytes, receiverBytes)) {
            throw new AssertionError("Shared secrets không khớp");
        }

        System.out.println("public format = " + pair.getPublic().getFormat());
        System.out.println("private format = " + pair.getPrivate().getFormat());
        System.out.println("public DER bytes = " + publicDer.length);
        System.out.println("private DER bytes = " + privateDer.length);
        System.out.println("KEM provider = " + encapsulator.providerName());
        System.out.println("encapsulation bytes = " + ciphertext.length);
        System.out.println("expected ct bytes = " + encapsulator.encapsulationSize());
        System.out.println("shared-secret bytes = " + encapsulator.secretSize());
        System.out.println("same shared secret = true");

        // Ciphertext sai độ dài: phản ứng được quy định trong KEM API.
        byte[] truncated = Arrays.copyOf(ciphertext, ciphertext.length - 1);
        try {
            decapsulator.decapsulate(truncated);
            throw new AssertionError("Phải từ chối ciphertext sai độ dài");
        } catch (DecapsulateException expected) {
            System.out.println("truncated ciphertext rejected = true");
        }

        // Best-effort xóa các BẢN SAO trên heap; không bảo đảm scrub mọi copy.
        Arrays.fill(privateDer, (byte) 0);
        Arrays.fill(senderBytes, (byte) 0);
        Arrays.fill(receiverBytes, (byte) 0);
    }
}
```

Chạy bằng **JDK 24**:

```sh
java --version
javac --version
javac --release 24 MlKemFormatsDemo.java
java MlKemFormatsDemo
```

Các dòng expected có thể gồm:

```text
public format = X.509
private format = PKCS#8
encapsulation bytes = 1088
expected ct bytes = 1088
shared-secret bytes = 32
same shared secret = true
truncated ciphertext rejected = true
```

Độ dài **public DER** và **private DER** không được cố định trong expected output; chúng phụ thuộc cách provider đóng gói key. Ngoài ra một provider HSM có thể **không cho export** key hoặc secret, nên code `getEncoded()` của ví dụ **không phải mẫu bắt buộc trong production**.

### Tại sao dùng `MessageDigest.isEqual`?

Ví dụ cần chứng minh hai bên thu được cùng secret nhưng **không in secret ra màn hình**. `MessageDigest.isEqual` là cách so sánh bytes phù hợp cho kiểm thử/đối chiếu. Trong giao thức production, **không cần gửi hai secret qua mạng để so sánh**; thay vào đó dùng **authenticated key confirmation** hoặc AEAD có gắn transcript theo tiêu chuẩn của giao thức.

### Phép kiểm tra sai độ dài không đủ cho ciphertext bị sửa

`KEM.Decapsulator.decapsulate(...)` phải từ chối encapsulation có **kích thước không đúng** bằng `DecapsulateException`. Nhưng với ML-KEM, **ciphertext sai nội dung nhưng vẫn đúng độ dài** có thể đi qua cơ chế **implicit rejection** và cho ra một shared secret **khác** thay vì ném exception.

Đây là **thuộc tính mật mã có chủ đích**, không được gọi là “lỗ hổng bỏ qua ciphertext giả”. Hệ thống cần **AEAD authentication/handshake transcript confirmation** để phát hiện secret của hai bên không khớp. **Không bao giờ viết kiểm tra bảo mật kiểu “`decapsulate` không ném lỗi nghĩa là peer đã xác thực”.**

## 7. Thiết kế wire format: điều gì được gửi và theo thứ tự nào?

Một protocol truyền dữ liệu sau khi encapsulate phải định nghĩa **framing** rõ ràng. Ví dụ minh họa **định dạng khái niệm, KHÔNG phải định dạng IETF chuẩn**:

```text
message {
    protocol_version      // ví dụ 1 byte hoặc varint có giới hạn
    suite_identifier      // xác định ML-KEM-768 và bộ AEAD/KDF đi kèm
    recipient_key_id      // định danh public key được dùng
    encapsulation_length  // độ dài có giới hạn, khớp suite
    encapsulation_bytes   // ciphertext ML-KEM, ví dụ 1088 B cho ML-KEM-768
    aead_nonce            // nonce đúng định dạng của AEAD
    encrypted_payload     // ciphertext dữ liệu + authentication tag
}
```

**Không đặt `sharedSecret` hay `privateKey` vào packet.** Nếu giao thức có phần params, định nghĩa ý nghĩa và length cụ thể; `KEM.Encapsulated.params()` không tự tạo protocol framing.

Một parser cần:

1. **Giới hạn tổng kích thước packet trước khi cấp phát mảng** để tránh DoS.
2. Kiểm tra protocol version và suite identifier **trước khi giải mã**.
3. Chọn đúng public/private key theo **recipient key ID** và chính sách rotation.
4. Kiểm tra encapsulation length bằng size của bộ tham số được thương lượng; `1088` chỉ đúng với **ML-KEM-768**.
5. Không coi độ dài hợp lệ là bằng chứng ciphertext hợp lệ hoặc peer được xác thực.
6. Bind toàn bộ suite/định danh/transcript vào KDF và authentication (AEAD AAD hoặc cơ chế handshake chuẩn).
7. Đảm bảo xử lý truncation/unknown version/unknown key/replay một cách nhất quán, không tạo thông báo lỗi đóng vai trò **decryption oracle**.
8. Sử dụng nonce AEAD **không lặp với cùng khóa**, có quản lý ranh giới session và rotation.

Nếu đã có **TLS 1.3, HPKE hoặc một giao thức IETF áp dụng được**, ưu tiên dùng implementation **được duy trì và kiểm thử** thay vì tự sáng tác wire format kiểu trên.

### Sơ đồ “nhận ciphertext” không giống “nhận secret”

```mermaid
flowchart TD
    A["Wire data: version + suite + key ID"] --> B["Chọn private key tin cậy"]
    C["Wire data: encapsulation ciphertext"] --> D["KEM.decapsulate(sk, ct)"]
    B --> D
    D --> E["Shared secret K (chỉ trong bộ nhớ)"]
    E --> F["KDF: salt + info + transcript"]
    F --> G["Khóa AEAD và key-confirmation"]
    H["Wire data: nonce + encrypted payload"] --> I["Giải mã/kiểm tra AEAD tag"]
    G --> I
    I --> J{"Xác thực thành công?"}
    J -->|Có| L["Nhận plaintext"]
    J -->|Không| R["Reject, không cung cấp plaintext"]
```

**Chú ý:** sơ đồ là **mô hình khối trách nhiệm**. Một thiết kế thật cần policy về authentication, key confirmation, replay/forward secrecy và xác nhận bản transcript trước khi dùng cho dữ liệu nhạy cảm.

## 8. Shared secret là input keying material, không phải giao thức mã hóa

`KEM.Encapsulated.key()` trả một `SecretKey` với thuật toán **`"Generic"`** nếu gọi `encapsulate()` không tham số. `Decapsulator.decapsulate(byte[])` cũng trả `SecretKey` dạng Generic. **Thông thường shared secret được đưa vào một KDF** để dẫn xuất:

- Khóa mã hóa theo **hướng sender → receiver**.
- Khóa cho chiều ngược lại nếu giao thức cần hai chiều.
- Khóa dùng cho key confirmation hoặc export riêng, có **nhãn mục đích (domain separation)**.
- Các session keys và update keys theo cấu trúc **key schedule** được quy định bởi protocol.

**Không dùng cùng một key trực tiếp cho mọi mục đích**. Với AES-GCM, phải có **nonce duy nhất cho từng lần mã hóa dưới cùng một key** và phải xác minh authentication tag trước khi giải phóng plaintext.

### Dùng KDF API **đã final từ Java 25**

Trong **JDK 24**, `javax.crypto.KDF` theo **JEP 478** còn là preview. Trong **JDK 25**, **JEP 510** đưa KDF API thành **tính năng chính thức**. Vì bài ưu tiên hướng dẫn còn áp dụng hiện nay, đây là snippet cho **JDK 25+**, **không phải mã biên dịch bằng `--release 24`**:

```java
import java.security.GeneralSecurityException;
import javax.crypto.KDF;
import javax.crypto.SecretKey;
import javax.crypto.spec.HKDFParameterSpec;

// JDK 25+, method đặt trong một class phù hợp.
// salt và transcriptHash phải được hai bên xác định đúng theo protocol.
static SecretKey deriveAes256(
        SecretKey kemSharedSecret,
        byte[] salt,
        byte[] transcriptHash) throws GeneralSecurityException {

    var derivation = HKDFParameterSpec.ofExtract()
            .addIKM(kemSharedSecret)
            .addSalt(salt)
            .thenExpand(transcriptHash, 32);

    return KDF.getInstance("HKDF-SHA256")
            .deriveKey("AES", derivation);
}
```

`thenExpand(..., 32)` yêu cầu 32 byte output (AES-256). Trong ví dụ, `transcriptHash` chỉ là tên biến gợi ý; **không đủ** để tạo key schedule an toàn nếu protocol chưa quy định định dạng của salt, suite identifier, peer identities, transcript và directional labels. **Không khuyến nghị tự thiết kế một giao thức mạng từ snippet này**. Hãy dùng key schedule của TLS 1.3, HPKE profile hoặc tài liệu protocol đã được audit.

### Còn JDK 24 thì sao?

Khi làm việc chính xác với **JDK 24**, có thể:

- Dùng primitive `KEM` (JEP 496) và một **KDF đã được triển khai/kiểm chứng** trong thư viện hoặc provider phù hợp, không dùng API `KDF` preview cho code cần ổn định lâu dài.
- Hoặc nâng lên **JDK 25+**, dùng `javax.crypto.KDF` final.
- Với giao thức mạng, ưu tiên **TLS stack hỗ trợ các hybrid groups chuẩn**, thay vì ghép tự phát ML-KEM, HKDF và AES.

Không gọi `Cipher.getInstance("ML-KEM")` như thể ML-KEM là một cipher mã hóa nội dung. Để mã hóa data, dùng **AEAD** như `AES/GCM/NoPadding` theo protocol thích hợp.

## 9. Xác thực người nhận, người gửi và chống man-in-the-middle

**Đúng shared secret không đồng nghĩa đã xác thực peer.**

Nếu sender lấy public key từ một nguồn không tin cậy:

```text
Receiver thật: có (pk_R, sk_R)
Attacker:       có (pk_A, sk_A)

Attacker thay pk_R bằng pk_A
Sender encapsulates tới pk_A
Attacker decapsulates bằng sk_A
```

Về mặt mật mã, từng bước KEM có thể **hoàn toàn hợp lệ** — nhưng ứng dụng đã xác lập secret với **attacker**, không phải receiver dự định.

Vì vậy protocol cần ít nhất:

1. **Xác thực public key** của receiver: certificate chain/trust store, pinning đáng tin cậy hoặc phương pháp phân phối có xác thực.
2. **Ràng buộc thuật toán và phiên bản vào transcript** để chống downgrade hoặc thay đổi suite.
3. **Key confirmation**: hai phía chứng minh có cùng derived keys thông qua các bước đã được xác thực, không tiết lộ shared secret.
4. **AEAD authentication** cho ciphertext dữ liệu và associated data liên quan.
5. Chính sách **replay protection, key rotation, lifetimes và revocation**.
6. Khi cần mutual authentication, chứng minh danh tính **sender** theo giao thức, không mong đợi một primitive ML-KEM tự làm.

**ML-KEM là key encapsulation, không phải signature.** Một ML-KEM public key trong X.509 không tự dùng để ký chứng chỉ hoặc thay thế mọi thuật toán xác thực. Với chữ ký hậu lượng tử, xem **ML-DSA (JEP 497/FIPS 204)** và trạng thái hỗ trợ certificate validation của JSSE/provider mục tiêu.

## 10. Forward secrecy, hybrid key exchange và rủi ro “harvest now, decrypt later”

### Một private key lâu dài có thể là điểm yếu vận hành

Khi nhiều phiên mã hóa đều encapsulate cho **cùng một public key ML-KEM tĩnh**, người giữ private key tương ứng có thể decapsulate các ciphertext đã ghi lại. Nếu private key **bị lộ trong tương lai**, dữ liệu các phiên trước đó có thể bị đe dọa.

Do đó, **chỉ triển khai ML-KEM với static recipient key không tự cho forward secrecy**. Việc ứng dụng ghi đè hoặc xóa shared secret sau phiên làm giảm rủi ro trong RAM, nhưng **không khắc phục hậu quả nếu static private key bị lộ**.

### Vì sao TLS dùng hybrid?

**Hybrid key exchange** kết hợp một cơ chế cổ điển như **X25519/P-256 ECDHE** với **ML-KEM**, theo một **key combiner được chuẩn hóa**, nhằm duy trì tính bảo mật nếu ít nhất một thành phần giữ được tính an toàn trong mô hình giao thức cụ thể.

```mermaid
flowchart TD
    E["Ephemeral ECDHE secret"] --> K["Hybrid key combiner / HKDF theo RFC"]
    P["ML-KEM shared secret"] --> K
    T["Transcript + suite + context"] --> K
    K --> S["TLS traffic secrets"]
    S --> A["AEAD bảo vệ application data"]
```

**Không đơn thuần nối hai mảng byte rồi dùng trực tiếp làm khóa AES**, và không tự thiết kế combiner khác RFC. Nguyên tắc của một hybrid protocol gồm key exchange **đúng thứ tự**, domain separation, transcript binding, giải quyết lỗi, xác thực peer và cơ chế tránh downgrade.

### Tiêu chuẩn áp dụng đến hiện giờ

- **FIPS 203 (2024)**: định nghĩa ML-KEM primitive.
- **RFC 9935 (03/2026)**: OIDs và encoding ML-KEM cho X.509/PKCS#8.
- **RFC 10024 (08/2026)**: định nghĩa các **hybrid key agreement groups cho TLS 1.3**, gồm `X25519MLKEM768`, `SecP256r1MLKEM768` và `SecP384r1MLKEM1024`.

Các RFC kể trên **không thay cho việc kiểm tra hỗ trợ trong chính bản JDK/JSSE của bạn**.

## 11. Java 24 so với Java 27: primitive có sẵn khác TLS tích hợp

Đây là điểm **dễ gây hiểu lầm nhất** khi đọc JEP 496.

| Bản Java / thành phần | ML-KEM qua JCA/JCE | Hybrid ML-KEM cho **TLS 1.3 của SunJSSE** |
| --- | --- | --- |
| **JDK 24 khi ra mắt (03/2025)** | **Có**, JEP 496, SunJCE `KeyPairGenerator`/`KeyFactory`/`KEM` | **Chưa được JEP 527 tích hợp**; không tự có hybrid TLS chỉ nhờ `KEM.getInstance` |
| **JDK 25 LTS khi ra mắt (09/2025)** | **Có** | Ban đầu chưa mang JEP 527; các **bản cập nhật được hỗ trợ** có thể được backport |
| **JDK 27 (09/2026)** | **Có** | **JEP 527**, SunJSSE hỗ trợ ba hybrid groups theo RFC 10024 |
| **JDK 25 và các LTS được vá (cuối 2026)** | Theo bản vá và vendor | Oracle thông báo **backport TLS hybrid vào JDK 25 từ 10/2026**; phải xác nhận exact patch/vendor, không suy mọi bản 25.0.x giống nhau |
| **JSSE của bên thứ ba** | Có thể dùng JCA provider khác | **Phụ thuộc implementation**, không tự thừa kế hành vi SunJSSE |

Theo **JDK 27 release notes**:

- `X25519MLKEM768` được **bật mặc định** và ưu tiên khi cả hai peers hỗ trợ.
- `SecP256r1MLKEM768` và `SecP384r1MLKEM1024` **được triển khai**, nhưng không nhất thiết enabled mặc định.
- JSSE có cơ chế cấu hình named groups như property `jdk.tls.namedGroups` hoặc `SSLParameters.setNamedGroups(...)`.
- **Không phải mọi TLS 1.3 connection sẽ dùng hybrid**: peer phải hỗ trợ, extension/nhóm phải được cho phép, chính sách server và client phải cùng thương lượng được group, không bị cản bởi proxy hoặc provider khác.

### Kiểm chứng nhóm đã thương lượng

Trên một JDK/JSSE **có hỗ trợ hybrid**:

```sh
java -Djavax.net.debug=ssl:handshake -jar client.jar
```

Trong **ServerHello** log, tìm group của `key_share`, ví dụ:

```text
"key_share (51)": {
    "server_share": {
        "named group": x25519mlkem768
    }
}
```

Đây chỉ là đoạn log minh họa; nhãn/định dạng cụ thể tùy JDK. **Có ML-KEM provider trong danh sách algorithm không chứng minh TLS handshake đã dùng hybrid.** Ghi nhận **tên group đã negotiate** trên một kết nối thật.

**Bảo mật nhật ký:** TLS debug logs có thể chứa endpoint identifiers, chứng chỉ, tên host và metadata nhạy cảm; chỉ bật trong môi trường test có kiểm soát, không công bố toàn bộ log ra ngoài.

### Trên JDK 24 có dùng TLS được không?

**Có TLS bình thường**, nhưng **không tự có JEP 527 hybrid named groups** trong SunJSSE JDK 24. Nếu cần hybrid ML-KEM ngay trong TLS, dùng **JDK/vendor/patch hỗ trợ thật sự** hoặc TLS provider khác tương thích với RFC 10024. **Không tự “cấy ciphertext ML-KEM” vào payload TLS 1.3** rồi gọi đó là một hybrid handshake an toàn.

## 12. Key lifecycle: tạo, phân phối, lưu, xoay vòng và thu hồi

| Giai đoạn | Yêu cầu chính | Sai lầm cần tránh |
| --- | --- | --- |
| **Key generation** | Provider đáng tin cậy, `SecureRandom` phù hợp, tham số FIPS 203 được policy chấp nhận | Dùng seed hardcode hoặc `new Random()` |
| **Public key distribution** | Xác thực nguồn, định dạng rõ ràng, certificate chain/pinning phù hợp | Chấp nhận public key bất kỳ rồi cho là receiver thật |
| **Private-key storage** | Keystore/HSM, phân quyền, audit và backup/rotation theo chính sách | Ghi `privateKey.getEncoded()` vào log hoặc config plaintext |
| **Import/export** | Dùng đúng DER/raw/seed/expanded format; xác minh OIDs | Cắt cố định vài byte đầu của `getEncoded()` để “lấy raw key” |
| **Encapsulation** | Randomness mới, kiểm tra suite, đủ entropy | Reuse deterministic randomness cho sản xuất |
| **Decapsulation** | Chọn key đúng, giới hạn ciphertext, bảo vệ lỗi | Chỉ kiểm tra không có exception rồi cho là authenticated |
| **Derived session keys** | HKDF/key schedule theo spec, AEAD, nonce độc nhất | Dùng một shared secret cho mọi phiên/hướng/mục đích |
| **Rotation/revocation** | Có key IDs, giữ/thu hồi các private keys theo lifetime, thông báo peer | Xóa key cũ trước khi xử lý các phiên đang hợp lệ |
| **Decommission** | Xóa key handles, quét backups theo policy | Chỉ gọi `Arrays.fill` một lần rồi nghĩ đã xóa mọi bản sao |

**Không bảo đảm “zeroize hoàn toàn” trên JVM chỉ bằng `Arrays.fill`** vì key có thể tồn tại trong provider native state, copies, heap/GC và compiler optimizations. Dùng provider chuyên dụng, HSM hoặc chính sách key management khi yêu cầu bảo mật cao.

## 13. Lỗi Java và lỗi giao thức: đừng gom chúng làm một

Các exception phản ánh những nhóm vấn đề khác nhau:

| Thời điểm | Exception/thất bại thường gặp | Cách xử lý phù hợp |
| --- | --- | --- |
| `KeyPairGenerator.getInstance("ML-KEM")` hoặc `KEM.getInstance("ML-KEM")` | `NoSuchAlgorithmException` | JDK/provider không hỗ trợ hoặc policy đã loại algorithm; **không tự fallback sang thuật toán yếu hơn** |
| `generator.initialize(spec)` | `InvalidAlgorithmParameterException` | Parameter set không được provider/policy hỗ trợ; đối chiếu tên và cấu hình |
| `KeyFactory.generatePublic/Private` | `InvalidKeySpecException` | DER/ASN.1/OID/key format hoặc dữ liệu không hợp lệ; phân biệt raw với SPKI/PKCS#8 |
| `kem.newEncapsulator(publicKey)` hoặc `newDecapsulator(privateKey)` | `InvalidKeyException` | Sai loại key, sai parameter set, key từ provider không tương thích |
| `decapsulate(ct)` với ciphertext sai kích thước | `DecapsulateException` | Từ chối input, không tiếp tục xây session key |
| `decapsulate(ct)` với ciphertext bị sửa **đúng kích thước** | Có thể **không có exception** do implicit rejection | Phải để **AEAD/handshake authentication** phát hiện key mismatch; không trả plaintext không xác thực |
| `Cipher.doFinal(...)` với tag AEAD sai | `AEADBadTagException` | **Reject** message/handshake và không công bố plaintext |
| TLS handshake thiếu hybrid group chung | Có thể negotiation thất bại hoặc chọn group khác theo policy | Kiểm tra `key_share`/enabled groups/peer, **không suy đã dùng post-quantum** |
| Private key bị mất hoặc bị thu hồi | Không thể decapsulate session tương ứng | Chính sách rotation, availability, backup/retention, revoke |
| Giao thức tự làm message framing | Truncation, length overflow, downgrade, replay | Dùng protocol chuẩn, bound metadata vào transcript, hạn mức kích thước |

**Không xây một decryption oracle:** lỗi chi tiết từ private-key operations nên được ghi nhận có kiểm soát ở nội bộ, còn phản hồi mạng phải được thiết kế theo đặc tả để không tiết lộ trạng thái nhạy cảm qua thông báo, thời gian hay nhánh xử lý.

## 14. Ma trận kiểm thử chính xác theo bộ tham số và định dạng

| Ca test | Input/thao tác | Kết quả mong muốn |
| --- | --- | --- |
| ML-KEM-512 | Keygen, encapsulate, decapsulate | Ciphertext **768 B**, shared secret **32 B**; hai phía khớp |
| ML-KEM-768 | Như trên | Ciphertext **1.088 B**, secret **32 B** |
| ML-KEM-1024 | Như trên | Ciphertext **1.568 B**, secret **32 B** |
| Public key DER roundtrip | `getEncoded()` → `X509EncodedKeySpec` → `KeyFactory` | KEM tiếp tục chạy đúng |
| Private key DER roundtrip | `getEncoded()` → `PKCS8EncodedKeySpec` → `KeyFactory` | Receiver decapsulate đúng (khi provider cho export) |
| Raw vs DER | So kích thước SPKI/PKCS#8 với kích thước FIPS 203 | Không được coi hai dạng tương đương byte-for-byte |
| Key bị tráo | Sender dùng public key không khớp private key receiver | Không tạo được cùng shared secret/AEAD verification thất bại |
| Ciphertext bị cắt | Bớt một byte | `DecapsulateException` |
| Ciphertext bị sửa đúng kích thước | Thay một byte bất kỳ nhưng giữ length | **Không dựa vào exception**; downstream AEAD/tag/handshake phải reject |
| Sai suite | Wire `ML-KEM-512` nhưng server chọn `ML-KEM-768` | Reject theo protocol/suite policy |
| Không có key provider | Chạy trên runtime không hỗ trợ ML-KEM | Báo rõ capability gap, không tự downgrade |
| Non-exportable key | HSM/provider `getEncoded() == null` | Dùng key handle, không cố xuất private key |
| Cross-vendor export/import | Java với OpenSSL/provider khác | OID/DER/seed/expanded form và ciphertext cùng FIPS 203 phải interoperable |
| NIST test vectors | Sử dụng known-answer/ACVP vectors phù hợp | Keygen/Encap/Decap đúng theo FIPS 203 và implementation mục tiêu |
| TLS JDK 27 | Kết nối peer hỗ trợ `X25519MLKEM768` | Đọc `key_share` đã negotiate đúng named group |
| TLS chỉ JDK 24 | Dùng SunJSSE thuần JDK 24 | Không coi `KEM.getInstance` là bằng chứng có hybrid TLS |
| Replay | Phát lại message có cùng ciphertext/nonce | Bị chặn theo replay/session policy của protocol |
| Load test | Tải đại diện, nhiều kết nối, băng thông giới hạn | Latency, CPU, kích thước handshake và packet fragmentation nằm trong budget |

### Test ciphertext sai **cùng độ dài** nên viết thế nào?

Không dùng quy tắc:

```java
// KHÔNG ĐÚNG: lỗi mật mã có thể không hiện thành exception ở đây.
if (kem.newDecapsulator(privateKey).decapsulate(ciphertext) != null) {
    // "Đã xác thực peer" — kết luận sai!
}
```

Thay vào đó, **kiểm thử toàn bộ protocol**: sửa ciphertext nhưng không sửa authenticated data/tag tương ứng; xác nhận **AEAD/tag/handshake confirmation thất bại** và không có plaintext được trả về. Với một protocol hybrid, cũng thử trường hợp sửa algorithm ID hoặc transcript để bảo đảm anti-downgrade.

## 15. Đo hiệu năng và chi phí truyền dữ liệu

ML-KEM có ciphertext/public key lớn hơn những lựa chọn ECC truyền thống. Trước khi chọn suite cần đo **tổng thể** thay vì chỉ đo `encapsulate()`:

- **CPU**: keygen, encapsulation, decapsulation, KDF, AEAD và certificate verification.
- **Độ dài bắt tay**: public key/SPKI + ciphertext + certificate/metadata, **khác với kích thước primitive thô**.
- **Băng thông và fragmentation**: TCP/TLS records, QUIC datagrams, MTU và retransmissions.
- **Memory**: buffers cho DER, ciphertext và handshake state; khóa lưu trong provider/HSM.
- **Latency p95/p99**: hiệu ứng RTT, packet loss, TLS peer selection và handshake fallback.
- **Provider/JDK/vendor patch**: có thể có khác biệt tốc độ và cách xử lý key encodings.
- **Bảo mật vận hành**: khả năng giữ private key trong HSM, key rotation, logging và audit.
- **Ngân sách năng lượng/cấu hình thấp**: thiết bị nhúng hoặc gateway có memory/CPU giới hạn.

Không có cơ sở nói “ML-KEM-1024 luôn tốt hơn” cho mọi yêu cầu. Nếu protocol dùng ML-KEM-768, thay đổi suite chỉ một phía **làm mất khả năng tương tác**; nâng cấp phải theo chính sách đôi bên.

## 16. Những nhầm lẫn cần tránh khi nâng JDK

| Nhận định | Thực tế đến cuối 2026 |
| --- | --- |
| “JDK 24 ML-KEM là preview.” | **Sai**: **JEP 496 là tính năng chính thức** |
| “`javax.crypto.KEM` chỉ có từ JDK 24.” | **Sai**: KEM engine có từ **JDK 21**; JEP 496 bổ sung **ML-KEM provider** |
| “`KEM.Encapsulated.key()` là ciphertext để gửi.” | **Sai**: đây là **shared secret phải giữ kín** |
| “`encapsulation()` chứa dữ liệu ứng dụng đã mã hóa.” | **Sai**: đây là **KEM ciphertext**, không phải AES ciphertext |
| “Public key raw ML-KEM-768 dài 1.184 byte nên `getEncoded()` cũng 1.184 byte.” | **Sai**: SPKI/DER có cấu trúc bao ngoài |
| “Private key ML-KEM-768 luôn xuất ra đúng 2.400 byte.” | **Sai**: expanded raw khác seed/PKCS#8; có provider không cho export |
| “ML-KEM-1024 shared secret dài 1.024 bit.” | **Sai**: FIPS 203 **32 byte** cho cả ba parameter sets |
| “Dữ liệu encapsulation đúng length chắc chắn hợp lệ về mặt ứng dụng.” | **Sai**: implicit rejection; AEAD/authentication mới là bước xác thực |
| “ML-KEM tự cung cấp xác thực danh tính và forward secrecy cho static key.” | **Sai**: cần protocol design, authentication và ephemeral/hybrid key exchange |
| “JDK 24 có ML-KEM nên TLS 1.3 của nó tự dùng X25519MLKEM768.” | **Sai**: **JEP 527 triển khai trong JDK 27**, được backport có chọn lọc |
| “Bất kỳ JDK 25 nào cũng không có TLS hybrid.” | **Không chính xác đến cuối 2026**: các bản cập nhật của một số vendor đã backport |
| “Một trong các khóa của protocol nên được in ra log để debug.” | **Không an toàn**: log key/secret phá tính bảo mật |
| “Có thể tự nối ECDHE secret + ML-KEM secret rồi dùng làm AES key.” | **Không nên**: dùng **key schedule/combiner chuẩn của giao thức** |

## 17. Checklist tích hợp an toàn

- [ ] Có mục tiêu ứng dụng rõ ràng: **key establishment**, không nhầm với signatures hay data encryption.
- [ ] Chọn một trong **ML-KEM-512/768/1024** theo suite/security policy, không suy từ key length.
- [ ] Phân biệt **raw FIPS 203** với **DER X.509 SPKI** và **DER PKCS#8**; không cắt DER bằng offset đoán.
- [ ] Kiểm tra provider hỗ trợ `KeyPairGenerator`, `KeyFactory` và `KEM` trên **đúng JDK/vendor/patch**.
- [ ] Dùng nguồn randomness đáng tin cậy; không hardcode seed hoặc secrets.
- [ ] Public key được **xác thực**; private key dùng key management/HSM theo yêu cầu.
- [ ] Chỉ truyền **encapsulation ciphertext**, không truyền shared secret/private key.
- [ ] Định nghĩa và kiểm tra **suite, version, key ID và ciphertext length** trong protocol.
- [ ] Gắn thuật toán, danh tính và transcript vào **KDF/AEAD key schedule** đã được kiểm chứng.
- [ ] Dùng AEAD và **kiểm tra tag**; không suy sự hợp lệ từ việc `decapsulate` không ném lỗi.
- [ ] Có nonce management, key rotation, replay/downgrade protection.
- [ ] Cần forward secrecy thì dùng protocol/hybrid KEM + ephemeral exchange đúng tiêu chuẩn.
- [ ] Không mặc định **SunJSSE JDK 24** đã có hybrid TLS; đối chiếu **JEP 527**, bản cập nhật JDK 25 và JSSE provider.
- [ ] Thử interoperability với **RFC 9935**, OpenSSL/Java/HSM, cả seed và expanded PKCS#8 nếu cần.
- [ ] Chạy known-answer tests, ciphertext-mutation tests, failure handling và packet-size/DoS tests.
- [ ] Kiểm thử handshake trên kết nối thật, kiểm tra named group đã thương lượng.
- [ ] Không log key material, private-key exports, shared secrets hoặc session traffic keys.
- [ ] Chạy trên JDK còn được vá bảo mật và review thay đổi crypto provider theo mỗi patch release.

**Kết luận:** **ML-KEM của Java 24 (JEP 496)** cung cấp primitive chuẩn để hai bên tạo **shared secret 32 byte**, trong đó sender gửi **encapsulation ciphertext** có độ dài quy định bởi parameter set và receiver sử dụng **private key** để decapsulate. Nhưng **mã hóa/cấp khóa cho giao thức an toàn đòi hỏi nhiều hơn một lời gọi `KEM`**: key formats chuẩn, nhận dạng peer, KDF/AEAD, phiên bản/suite, chống replay/downgrade và kiểm thử đa triển khai. Với TLS hybrid hiện hành, xem **JEP 527/RFC 10024** cùng chính xác bản JDK/JSSE đang triển khai, thay vì giả định Java 24 đã tự tích hợp.

## Tài liệu tham khảo chính thức

- [JEP 496 — Quantum-Resistant Module-Lattice-Based Key-Encapsulation Mechanism](https://openjdk.org/jeps/496) — ML-KEM trong Java 24; `KeyPairGenerator`, `KeyFactory` và `KEM`.
- [NIST FIPS 203 — Module-Lattice-Based Key-Encapsulation Mechanism Standard](https://csrc.nist.gov/pubs/fips/203/final) — ba parameter sets, kích thước `ek`/`dk`/ciphertext và shared secret 32 byte.
- [Java SE 24 — KEM](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/javax/crypto/KEM.html) — cách tạo encapsulator/decapsulator, provider selection.
- [Java SE 24 — KEM.Encapsulated](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/javax/crypto/KEM.Encapsulated.html) — phân biệt `key()`, `encapsulation()`, `params()`.
- [Java SE 24 — KEM.Encapsulator](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/javax/crypto/KEM.Encapsulator.html) — `encapsulate()`, `encapsulationSize()`, `secretSize()`.
- [Java SE 24 — KEM.Decapsulator](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/javax/crypto/KEM.Decapsulator.html) — `decapsulate(...)` và `DecapsulateException`.
- [Java SE 24 — NamedParameterSpec](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/security/spec/NamedParameterSpec.html) — các hằng `ML_KEM_512`, `ML_KEM_768`, `ML_KEM_1024`.
- [Java SE 24 — Security Standard Algorithm Names](https://docs.oracle.com/en/java/javase/24/docs/specs/security/standard-names.html) — tên algorithm/parameter/encoding.
- [Java SE 24 — Java Cryptography Architecture Reference Guide](https://docs.oracle.com/en/java/javase/24/security/java-cryptography-architecture-jca-reference-guide.html) — luồng key establishment và cách quản lý JCA providers.
- [Inside Java — JDK 24 Security Enhancements](https://inside.java/2025/04/08/jdk24-security-enhancements/) — ML-KEM và ML-DSA trong JDK 24.
- [RFC 9935 — ML-KEM in Certificates (03/2026)](https://www.rfc-editor.org/rfc/rfc9935.html) — SPKI, PKCS#8/OneAsymmetricKey, OIDs và seed/expanded key formats.
- [RFC 10024 — Post-Quantum Traditional Hybrid Key Agreement for TLS 1.3 (08/2026)](https://www.rfc-editor.org/rfc/rfc10024.html) — ba TLS 1.3 hybrid groups.
- [JEP 527 — Post-Quantum Hybrid Key Exchange for TLS 1.3](https://openjdk.org/jeps/527) — tính năng TLS JDK 27.
- [Oracle — JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html) — `X25519MLKEM768` được bật mặc định trong SunJSSE, cách xác minh `key_share`.
- [Oracle — Post-Quantum Cryptography in LTS JDK Releases](https://blogs.oracle.com/java/post-quantum-cryptography-in-long-term-support-jdk-releases) — lịch backport chọn lọc vào các bản JDK LTS được hỗ trợ.
- [JEP 510 — Key Derivation Function API](https://openjdk.org/jeps/510) — `javax.crypto.KDF` final trong JDK 25.
- [Java SE 25 — KDF](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/KDF.html) — HKDF như key derivation engine chuẩn.
- [Java SE 25 — HKDFParameterSpec.Builder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/spec/HKDFParameterSpec.Builder.html) — dẫn xuất khóa với `addIKM`, `addSalt` và `thenExpand`.
- [RFC 9180 — Hybrid Public Key Encryption](https://www.rfc-editor.org/rfc/rfc9180.html) — nguyên tắc KEM + KDF + AEAD và authentication modes.
- [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) — chọn JDK còn được bảo trì.
