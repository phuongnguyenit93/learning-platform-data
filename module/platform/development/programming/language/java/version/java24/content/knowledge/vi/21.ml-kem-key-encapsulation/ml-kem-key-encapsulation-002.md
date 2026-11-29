# Phân biệt key encapsulation mechanism với key agreement và mã hóa dữ liệu

## 1. Mục tiêu và trạng thái API trong Java hiện hành

Trong chương **Trao đổi khóa ML-KEM** của module `JAVA_VERSION_JAVA24`, mục tiêu quan trọng nhất là phân biệt ba công việc **thiết lập khóa**, **đồng thuận khóa kiểu Diffie–Hellman**, và **mã hóa thông điệp**. Sau bài này, bạn có thể:

1. Mô tả đúng các vai trò của **Key Encapsulation Mechanism (KEM)**: sinh cặp khóa ở bên nhận, encapsulate ở bên gửi, decapsulate ở bên nhận.
2. Phân biệt đầu ra của KEM là **shared secret** và **encapsulation message (KEM ciphertext)**; không nhầm ciphertext này với dữ liệu ứng dụng đã mã hóa.
3. So sánh KEM với `KeyAgreement` như X25519/ECDH và `Cipher` như AES-GCM trên Java.
4. Dùng các API chuẩn `KeyPairGenerator`, `javax.crypto.KEM`, `KeyAgreement`, `Cipher`, `Mac` để xem luồng dữ liệu đầu cuối trên **JDK 24**, không cần preview.
5. Giải thích vì sao cần **xác thực khóa công khai/danh tính**, **KDF**, **AEAD**, khóa vòng đời hợp lý và một **giao thức trao đổi khóa hoàn chỉnh**.
6. Nhận diện khác biệt giữa **JEP 496 (Java 24, ML-KEM primitive)** và **JEP 527 (Java 27, TLS 1.3 hybrid key exchange)**.

> **Tình trạng đến 29/11/2026:** `javax.crypto.KEM` là API chuẩn từ **Java 21 — JEP 452**. **Java 24 — JEP 496** bổ sung triển khai **ML-KEM** của chuẩn **NIST FIPS 203** qua provider `SunJCE`, với các tên `ML-KEM`, `ML-KEM-512`, `ML-KEM-768`, `ML-KEM-1024`. Đây là **triển khai mật mã có thể dùng thông qua API chuẩn**, không phải preview/incubator. Java 24 đồng thời giới thiệu **KDF API ở trạng thái preview (JEP 478)**; API `javax.crypto.KDF` mới được **chuẩn hóa từ Java 25 (JEP 510)**. **Java 27 — JEP 527** bổ sung hybrid ML-KEM + ECDHE trong **TLS 1.3** của SunJSSE, với nhóm `X25519MLKEM768` được ưu tiên theo mặc định nếu hai phía đều hỗ trợ. **Có ML-KEM API từ Java 24 không có nghĩa TLS của Java 24 tự động dùng ML-KEM.**

Java 24 là một bản non-LTS đã hết vòng cập nhật thông thường. Với sản phẩm mới, chọn JDK còn được vendor hỗ trợ, kiểm tra security provider và thử nghiệm giao thức trên các JDK triển khai. Kiến thức FIPS 203 và việc phân biệt KEM, key agreement, AEAD vẫn áp dụng cho các phiên bản Java hiện hành.

## 2. Ba nhiệm vụ mật mã thường bị gọi chung là “trao đổi khóa”

| Nhiệm vụ | Câu hỏi cần giải quyết | Input chủ yếu | Output | API Java điển hình |
|---|---|---|---|---|
| **KEM — key encapsulation** | Bên gửi làm sao tạo **shared secret** mà bên nhận có private key khôi phục được? | Public key người nhận, randomness; người nhận có private key | Shared secret ở cả hai phía và **encapsulation bytes** được truyền | `KEM`, `KEM.Encapsulator`, `KEM.Decapsulator` |
| **DH-style key agreement** | Hai bên dùng **cặp khóa riêng của mình và public key của bên kia** để thống nhất bí mật chung như thế nào? | Private key bên mình, public key bên kia | Shared secret ở hai phía | `KeyAgreement` + `KeyPairGenerator`, ví dụ X25519 |
| **Mã hóa dữ liệu đối xứng** | Biến **plaintext** thành **ciphertext của ứng dụng** bằng khóa đã thống nhất như thế nào? | Symmetric key, nonce/IV, plaintext, AAD (nếu có) | Encrypted payload và authentication tag | `Cipher` với `AES/GCM/NoPadding` |

**Chúng không thay thế nhau.** KEM và key agreement đều thuộc **key establishment** theo nghĩa rộng. Điểm khác biệt là **kiểu cơ chế**: trong một KEM, một bên encapsulate đến public key của bên kia và gửi encapsulation message; trong giao thức DH hai bên thường đóng góp secret key material và trao đổi public keys rồi tính secret qua `doPhase`. Sau khi có shared secret, một giao thức an toàn thường dùng **KDF** để tạo khóa phù hợp cho **AEAD** hoặc các mục đích khác.

Chúng cũng khác **digital signature**:

- **ML-KEM (FIPS 203 / JEP 496):** thiết lập shared secret, có tính chất chống lại loại tấn công lượng tử đang được tiêu chuẩn hóa.
- **ML-DSA (FIPS 204 / JEP 497):** ký và kiểm tra chữ ký để xác minh nguồn gốc, toàn vẹn của thông điệp.
- **AES-GCM:** mã hóa dữ liệu và phát hiện thay đổi dữ liệu với một khóa bí mật đã có.

Một chương trình chỉ gọi `KEM.encapsulate()` **chưa xác thực danh tính**, **chưa mã hóa payload** và **chưa phải một giao thức an toàn hoàn chỉnh**.

## 3. Luồng dữ liệu của ML-KEM: hai khóa ở đâu?

Sơ đồ hai bên **Alice (người gửi)** và **Bob (người nhận)**:

```text
BOB / RECEIVER                              ALICE / SENDER
------------------                          --------------------------
KeyPairGenerator("ML-KEM")
     |
     +-- public key -----------------------> Nhận public key của Bob
     |
     +-- private key (GIỮ BÍ MẬT)           KEM.newEncapsulator(publicKey)
                                                  |
                                           encapsulate() tạo:
                                              + K_sender (secret)
                                              + c (encapsulation bytes)
                                                  |
Nhận c <-------------------------------------- chỉ gửi c
     |
KEM.newDecapsulator(privateKey)
     |
decapsulate(c)
     |
K_receiver (secret)

K_sender == K_receiver (khi giao thức/khóa/ciphertext khớp)
      |
      +----> KDF với salt/context  ----> Khóa AES cho mỗi bên
      |
      +----> AES-GCM: bên gửi encrypt, bên nhận decrypt + verify tag
```

**Tuyệt đối không truyền `K_sender` hoặc `K_receiver` qua mạng**. Bên gửi chỉ gửi **`c = encapsulated.encapsulation()`** và những metadata công khai mà giao thức cần, chẳng hạn phiên bản, thuật toán, IV và KDF salt. Bên nhận dùng **private key** để khôi phục secret.

**KEM ciphertext `c` không phải ciphertext của file, JSON hoặc request body.** Nó là một thông điệp mật mã phục vụ **key establishment**. Ngay cả khi tên gọi trong FIPS 203 có chữ *ciphertext*, mục đích của nó không phải mã hóa một chuỗi plaintext tùy ý.

### Tại sao không nên giải thích như “RSA encrypt một khóa AES có sẵn”?

Cách nói phổ biến “KEM mã hóa khóa AES để gửi” có thể giúp hình dung mục tiêu, nhưng **không mô tả chính xác giao diện ML-KEM**. Trong API Java:

- `encapsulate()` **tạo một shared secret mới** và dữ liệu đóng gói đi kèm.
- Bên gửi không chuyển một khóa AES tùy ý do ứng dụng đưa vào như input của `encapsulate()`.
- Bên nhận decapsulate **chính encapsulation bytes đó** để khôi phục shared secret tương ứng.
- Thường nên đưa shared secret qua một KDF để tạo **khóa AES, khóa xác thực, hoặc khóa theo từng hướng**.

Bài toán KEM khác **key wrapping** (`AESWrap`) và khác **public-key encryption** tổng quát. Không tự dùng `Cipher.getInstance("ML-KEM")` để mã hóa payload.

## 4. Ba bộ tham số ML-KEM và cách chọn

NIST **FIPS 203** chuẩn hóa ba parameter sets:

| Bộ tham số | Mức bảo mật NIST | Kích thước public encapsulation key* | Encapsulation message `c`* | Shared secret |
|---|---:|---:|---:|---:|
| **ML-KEM-512** | Category 1 | 800 byte | 768 byte | 32 byte |
| **ML-KEM-768** | Category 3 | 1.184 byte | 1.088 byte | 32 byte |
| **ML-KEM-1024** | Category 5 | 1.568 byte | 1.568 byte | 32 byte |

*Đây là kích thước **dạng nguyên thủy theo FIPS 203**, không phải kích thước của byte array X.509/PKCS#8 từ `PublicKey.getEncoded()`/`PrivateKey.getEncoded()` (có thể có metadata/DER).

Mức **512/768/1024 là tên các bộ tham số ML-KEM**, **không phải** độ dài shared secret bằng bit và cũng không tương ứng trực tiếp với RSA-512/768/1024. Dù chọn bộ nào, shared secret theo FIPS 203 vẫn có **256 bit (32 byte)**.

`ML-KEM-768` là lựa chọn mặc định của triển khai `KeyPairGenerator("ML-KEM")` trong SunJCE của JDK 24–27. Tuy nhiên, khi thiết kế một giao thức, **chọn tường minh parameter set** để tránh hiểu lầm do provider/config khác nhau:

```java
KeyPairGenerator kpg = KeyPairGenerator.getInstance("ML-KEM");
kpg.initialize(NamedParameterSpec.ML_KEM_768);
KeyPair receiverKeys = kpg.generateKeyPair();
```

Các constant `NamedParameterSpec.ML_KEM_512`, `ML_KEM_768`, `ML_KEM_1024` được bổ sung từ **Java 24**. Khả năng cung cấp thuật toán có thể phụ thuộc vendor, provider, image JDK và chính sách bảo mật; kiểm tra trong quá trình triển khai.

**Thực tế lựa chọn:** security level cao hơn có chi phí lớn hơn về public key, private key, encapsulation message và tính toán. Không tự chọn 1024 chỉ vì nó là số lớn nhất; yêu cầu bảo mật và tương thích của protocol là yếu tố chính. Với các giao thức đã được tiêu chuẩn hóa như TLS hybrid, dùng **nhóm có tên được giao thức hỗ trợ**, không tự chế bộ tham số trong handshake.

## 5. Các API Java cần biết

### 5.1. `KeyPairGenerator`: khóa của người nhận

```java
KeyPairGenerator kpg = KeyPairGenerator.getInstance("ML-KEM");
kpg.initialize(NamedParameterSpec.ML_KEM_768);
KeyPair kp = kpg.generateKeyPair();

PublicKey encapsulationKey = kp.getPublic();
PrivateKey decapsulationKey = kp.getPrivate();
```

`PublicKey` cần được **xác thực là thuộc về đúng người nhận**, không chỉ được gửi từ bất kỳ endpoint nào. `PrivateKey` phải được bảo vệ bằng cơ chế quản lý khóa phù hợp (HSM/KeyStore khi provider hỗ trợ, phân quyền, rotation, backup phù hợp với yêu cầu hệ thống).

### 5.2. `KEM`: sinh shared secret và thông điệp đóng gói

```java
KEM kem = KEM.getInstance("ML-KEM");

// Người gửi, biết public key thật của Bob:
KEM.Encapsulator sender = kem.newEncapsulator(kp.getPublic());
KEM.Encapsulated result = sender.encapsulate();

SecretKey senderSecret = result.key();
byte[] wireEncapsulation = result.encapsulation();

// Người nhận, có private key Bob và nhận bytes trên:
KEM.Decapsulator receiver = kem.newDecapsulator(kp.getPrivate());
SecretKey receiverSecret = receiver.decapsulate(wireEncapsulation);
```

Các method `KEM.getInstance`, `newEncapsulator`, `encapsulate`, `newDecapsulator`, `decapsulate` là API đã chuẩn hóa; ML-KEM được bổ sung dưới dạng một **algorithm/provider implementation** ở Java 24.

`KEM.Encapsulated` chứa ba thành phần: `key()` (**bí mật**), `encapsulation()` (**thông điệp công khai truyền đi**) và `params()` (metadata tùy thuật toán). Không truyền object `KEM.Encapsulated` hoặc `key()` nguyên trạng cho bên kia; **chỉ serialize những phần protocol thực sự cho phép**.

### 5.3. `KeyAgreement`: không có bước `encapsulate()`

Trong Diffie–Hellman kiểu X25519, hai phía tạo cặp khóa và tính secret từ **private key của mình** và **public key của phía kia**:

```java
KeyPairGenerator kpg = KeyPairGenerator.getInstance("X25519");
KeyPair alice = kpg.generateKeyPair();
KeyPair bob = kpg.generateKeyPair();

KeyAgreement a = KeyAgreement.getInstance("X25519");
a.init(alice.getPrivate());
a.doPhase(bob.getPublic(), true);
byte[] aliceSecret = a.generateSecret();

KeyAgreement b = KeyAgreement.getInstance("X25519");
b.init(bob.getPrivate());
b.doPhase(alice.getPublic(), true);
byte[] bobSecret = b.generateSecret();
```

Đây là **đoạn code minh họa đặt trong một method**. Hai array secret phải bằng nhau khi hai bên có đúng key material, nhưng **không được gửi chúng qua mạng**. Ví dụ X25519 là cơ chế key agreement **truyền thống**, không có tuyên bố chống lại một máy tính lượng tử đủ mạnh. Khi dùng trong giao thức, vẫn cần xác thực public keys và dùng KDF trước khi tạo session keys.

### 5.4. `Cipher`: AES-GCM dùng secret đã tạo

```java
SecretKey aesKey = ...; // Khóa AES lấy từ KDF, không phải public key ML-KEM.
byte[] nonce = new byte[12];
new SecureRandom().nextBytes(nonce);

Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
cipher.init(Cipher.ENCRYPT_MODE, aesKey, new GCMParameterSpec(128, nonce));
cipher.updateAAD(protocolContext);
byte[] applicationCiphertext = cipher.doFinal(plaintext);
```

`applicationCiphertext` mới là **dữ liệu ứng dụng đã mã hóa**, thường bao gồm ciphertext cùng GCM authentication tag. Bên nhận cần **cùng AES key, nonce, AAD** để kiểm tra tag và giải mã. **Nonce GCM phải duy nhất cho mỗi lần mã hóa với cùng khóa**; dùng lại có thể phá bảo mật. `AES/GCM/NoPadding` khác `AES/ECB` và không được thay bằng một mode không xác thực.

## 6. Chương trình đầy đủ trên Java 24: ML-KEM → HKDF → AES-GCM

Bài thực hành tách vai trò **Bob (receiver)** và **Alice (sender)** trong **một tiến trình**, để học API mà không cần tự viết network protocol. Đây **không phải một giao thức mạng đã được audit**: public key đang được trao trực tiếp trong bộ nhớ và chưa có chứng thực từ certificate/signature/PKI.

Tạo file **`MlKemAeadDemo.java`**:

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.SecureRandom;
import java.security.spec.NamedParameterSpec;
import java.util.Arrays;

import javax.crypto.Cipher;
import javax.crypto.KEM;
import javax.crypto.Mac;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.SecretKeySpec;

public class MlKemAeadDemo {

    private static final SecureRandom RNG = new SecureRandom();

    // Domain separation giữa các cách dùng khóa. Giao thức thật phải bind
    // danh tính, phiên bản, thuật toán và transcript của hai phía.
    private static final byte[] KDF_INFO =
            "demo-v1|ML-KEM-768|AES-256-GCM|app-to-receiver"
                    .getBytes(StandardCharsets.UTF_8);

    private static final byte[] AAD =
            "demo-v1|message-type=profile"
                    .getBytes(StandardCharsets.UTF_8);

    // HKDF-SHA256 (RFC 5869): Extract rồi Expand một block (32 byte).
    // Dùng Mac chuẩn để chạy JDK 24 KHÔNG bật preview KDF API.
    static SecretKey deriveAesKey(SecretKey shared, byte[] salt)
            throws GeneralSecurityException {

        byte[] ikm = shared.getEncoded();
        if (ikm == null) {
            throw new GeneralSecurityException(
                    "Non-exportable key: need provider-compatible KDF");
        }

        try {
            Mac extract = Mac.getInstance("HmacSHA256");
            extract.init(new SecretKeySpec(salt, "HmacSHA256"));
            byte[] prk = extract.doFinal(ikm);

            try {
                Mac expand = Mac.getInstance("HmacSHA256");
                expand.init(new SecretKeySpec(prk, "HmacSHA256"));
                expand.update(KDF_INFO);
                expand.update((byte) 1); // HKDF block counter
                byte[] okm = expand.doFinal(); // 32 byte

                try {
                    return new SecretKeySpec(okm, "AES");
                } finally {
                    Arrays.fill(okm, (byte) 0);
                }
            } finally {
                Arrays.fill(prk, (byte) 0);
            }
        } finally {
            Arrays.fill(ikm, (byte) 0);
        }
    }

    public static void main(String[] args) throws Exception {
        // Bob: tạo khóa ML-KEM-768 và giữ private key.
        KeyPairGenerator kpg = KeyPairGenerator.getInstance("ML-KEM");
        kpg.initialize(NamedParameterSpec.ML_KEM_768, RNG);
        KeyPair bobKeys = kpg.generateKeyPair();

        // Alice: public key của Bob được tin cậy trong demo.
        KEM kem = KEM.getInstance("ML-KEM");
        KEM.Encapsulated result =
                kem.newEncapsulator(bobKeys.getPublic(), RNG)
                   .encapsulate();

        SecretKey senderSecret = result.key();
        byte[] encapsulation = result.encapsulation();

        // Alice tạo các metadata công khai cho KDF/GCM.
        byte[] salt = new byte[32];
        byte[] iv = new byte[12];  // 96-bit nonce
        RNG.nextBytes(salt);
        RNG.nextBytes(iv);

        SecretKey aliceAesKey = deriveAesKey(senderSecret, salt);
        byte[] plaintext =
                "Thong diep ML-KEM -> HKDF -> AES-GCM"
                        .getBytes(StandardCharsets.UTF_8);

        Cipher encrypt = Cipher.getInstance("AES/GCM/NoPadding");
        encrypt.init(Cipher.ENCRYPT_MODE, aliceAesKey,
                new GCMParameterSpec(128, iv));
        encrypt.updateAAD(AAD);
        byte[] encryptedMessage = encrypt.doFinal(plaintext);

        // Trên mạng Alice sẽ gửi: encapsulation, salt, iv,
        // encryptedMessage, protocol version và metadata công khai.
        // KHÔNG gửi senderSecret hoặc aliceAesKey.

        // Bob: decapsulate bằng PRIVATE KEY Bob.
        SecretKey receiverSecret =
                kem.newDecapsulator(bobKeys.getPrivate())
                   .decapsulate(encapsulation);
        SecretKey bobAesKey = deriveAesKey(receiverSecret, salt);

        Cipher decrypt = Cipher.getInstance("AES/GCM/NoPadding");
        decrypt.init(Cipher.DECRYPT_MODE, bobAesKey,
                new GCMParameterSpec(128, iv));
        decrypt.updateAAD(AAD);
        byte[] recovered = decrypt.doFinal(encryptedMessage);

        if (!Arrays.equals(plaintext, recovered)) {
            throw new AssertionError("Payload mismatch");
        }

        System.out.println("KEM algorithm: " + kem.getAlgorithm());
        System.out.println("Encapsulation bytes: " + encapsulation.length);
        System.out.println("AES-GCM decryption succeeded: "
                + new String(recovered, StandardCharsets.UTF_8));
        // Không in secret keys, private key, HKDF output hoặc plaintext
        // nhạy cảm trong ứng dụng thật.
    }
}
```

Biên dịch và chạy **trên đúng JDK 24**:

```bash
java --version
javac --version
javac MlKemAeadDemo.java
java MlKemAeadDemo
```

**Không cần `--enable-preview`**. Bài này cố ý dùng `javax.crypto.Mac` để thực hiện một HKDF-SHA256 nhỏ bằng các API đã ổn định trước JDK 24. `javax.crypto.KDF` và `HKDFParameterSpec` của **JDK 24 còn preview**, vì vậy không dùng API ấy trong ví dụ yêu cầu chạy không bật preview.

Khi chạy thành công với provider SunJCE có ML-KEM, đầu ra có dạng:

```text
KEM algorithm: ML-KEM
Encapsulation bytes: 1088
AES-GCM decryption succeeded: Thong diep ML-KEM -> HKDF -> AES-GCM
```

`1088` là kích thước encapsulation message của **ML-KEM-768 theo FIPS 203**. Số byte của `PublicKey.getEncoded()` có thể khác độ dài raw encapsulation public key do định dạng X.509/DER. Không dùng một giá trị kích thước ứng dụng tự tính để xác định algorithm; protocol cần định danh bộ tham số rõ ràng.

**Vì sao mã được chia thành ba đoạn?**

1. `encapsulate` tạo `senderSecret` và `encapsulation`: đây là **KEM**.
2. `deriveAesKey` dùng HKDF để sinh **AES-256 key từ shared secret**, phân tách mục đích bằng `KDF_INFO`.
3. `Cipher.doFinal` tạo ciphertext và authentication tag của **payload**: đây là **AEAD**.

Bên nhận lặp bước 1 ở dạng `decapsulate` rồi cùng KDF và `Cipher.DECRYPT_MODE`. Nếu dữ liệu payload, AAD hoặc IV bị chỉnh, AES-GCM thông thường báo `AEADBadTagException` trong `doFinal`. Nếu sửa **encapsulation bytes** nhưng giữ độ dài hợp lệ, **không được giả định `decapsulate` luôn ném lỗi**: ML-KEM áp dụng cơ chế **implicit rejection** có thể tạo shared secret khác, sau đó bước AEAD xác thực mới thất bại. Không xem lỗi decapsulate là công cụ đầy đủ để phát hiện tấn công.

### Tại sao ví dụ này không phải production-ready?

- Public key Bob được lấy trực tiếp từ `bobKeys`, **chưa được chứng thực** qua PKI hoặc chữ ký.
- Giao thức chưa ràng buộc đầy đủ **danh tính Alice/Bob, phiên bản, negotiated algorithms, transcript, chống replay, version downgrade**, phân hướng traffic và session rotation.
- Mỗi message ở ví dụ dùng **một encapsulation mới và nonce ngẫu nhiên**. Nếu mở rộng thành session dài, cần **nonce uniqueness tuyệt đối** theo mỗi AES key và quy tắc đổi khóa cụ thể; 12-byte random IV không thay thế thiết kế protocol cho lưu lượng rất lớn.
- Demo dùng `SecretKey.getEncoded()` để đưa nguyên liệu vào HKDF. Provider/hardware key **không exportable** có thể trả `null`. Khi triển khai thật, ưu tiên **KDF API provider-compatible** trên JDK 25+ hoặc cơ chế KDF tương thích khóa của HSM.
- Đoạn mã không thay thế TLS 1.3 hoặc một giao thức đã được đánh giá bảo mật. **Không tự chế giao thức vận chuyển khóa** khi có chuẩn phù hợp.

## 7. So sánh trực tiếp với X25519 `KeyAgreement`

Ví dụ trên JDK 24, **X25519** có hai keypairs độc lập; mỗi bên dùng private key của mình với public key của bên kia. Tạo file **`X25519AgreementDemo.java`**:

```java
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.MessageDigest;
import java.util.Arrays;
import javax.crypto.KeyAgreement;

public class X25519AgreementDemo {
    public static void main(String[] args) throws Exception {
        KeyPairGenerator generator =
                KeyPairGenerator.getInstance("X25519");
        KeyPair aliceKeys = generator.generateKeyPair();
        KeyPair bobKeys = generator.generateKeyPair();

        KeyAgreement alice = KeyAgreement.getInstance("X25519");
        alice.init(aliceKeys.getPrivate());
        alice.doPhase(bobKeys.getPublic(), true);
        byte[] aliceSecret = alice.generateSecret();

        KeyAgreement bob = KeyAgreement.getInstance("X25519");
        bob.init(bobKeys.getPrivate());
        bob.doPhase(aliceKeys.getPublic(), true);
        byte[] bobSecret = bob.generateSecret();

        try {
            System.out.println("Both derive same secret: "
                    + MessageDigest.isEqual(aliceSecret, bobSecret));
        } finally {
            Arrays.fill(aliceSecret, (byte) 0);
            Arrays.fill(bobSecret, (byte) 0);
        }
    }
}
```

```bash
javac X25519AgreementDemo.java
java X25519AgreementDemo
```

Kỳ vọng:

```text
Both derive same secret: true
```

Sự khác biệt về **hình thức thao tác**:

| Tình huống | ML-KEM | X25519 key agreement |
|---|---|---|
| Tạo keypairs | Bên nhận tạo một keypair cần dùng để decapsulate | Trong ví dụ, **hai bên** tạo mỗi bên một keypair |
| Gửi dữ liệu | Người gửi cần public key người nhận và trả **encapsulation bytes** | Hai bên trao đổi public keys |
| Tính shared secret | `encapsulate()` / `decapsulate()` | `KeyAgreement.init()` / `doPhase()` / `generateSecret()` |
| Shared secret đi qua mạng? | **Không** | **Không** |
| Chống lượng tử theo thuật toán | **ML-KEM** được thiết kế dựa trên bài toán lattice, NIST FIPS 203 | **X25519 thuần** không chống lượng tử ở mức thuật toán |
| Xác thực danh tính? | **Không có tự động** | **Không có tự động** |
| Mã hóa JSON/file/request? | **Không trực tiếp** | **Không trực tiếp** |
| Tiếp theo thường cần gì? | KDF → AEAD + xác thực/giao thức | KDF → AEAD + xác thực/giao thức |

Theo nghĩa rộng, cả hai tạo ra bí mật chung có thể dùng để bảo vệ dữ liệu. Nhưng **không gọi một lời gọi ML-KEM là `KeyAgreement.getInstance("ML-KEM")`**: trên JDK 24, cơ chế ML-KEM nằm dưới `KEM`, không phải engine `KeyAgreement`.

## 8. KEM không đảm bảo danh tính: cần authentication và chống MITM

Một người tấn công có thể thay **public key Bob** bằng public key của chính họ trên đường truyền. Alice sẽ encapsulate đúng cách với **khóa giả**, attacker decapsulate được shared secret và đọc payload nếu giao thức không xác thực public key.

```text
Alice --------------------> Bob
      "Đây là public key Bob"
        |
        X  Attacker thay bằng public key attacker
        |
Alice encapsulate -> attacker tự decapsulate được secret
```

**ML-KEM không tự phân biệt public key hợp lệ của Bob với public key của kẻ giả mạo.** Vì thế trong hệ thống thật cần một hoặc nhiều cơ chế:

- Certificate chain/PKI và xác minh hostname/identity như TLS.
- Chữ ký số trên **public key và transcript** theo giao thức đã được chuẩn hóa; ML-DSA thuộc họ signature, nhưng một hệ thống phải xác minh chuỗi tin cậy và chính sách chứng thư.
- Public-key pinning hoặc một kênh phân phối khóa đã có xác thực.
- Chống **replay**, chống **downgrade** và ràng buộc **thuật toán, tham số, danh tính, phiên** vào KDF/transcript.

**Không dùng checksum hoặc SHA-256 hash không được chứng thực làm thay thế cho xác minh danh tính.** Một attacker có thể gửi kèm hash của public key giả mà vẫn vượt được phép so khớp.

### Forward secrecy cần được thiết kế, không tự xuất hiện

Nếu người nhận giữ một ML-KEM private key **tĩnh** trong nhiều năm và sau này key ấy bị lộ, kẻ đã lưu lại các encapsulation messages trong quá khứ có thể khai thác để khôi phục các shared secrets tương ứng. **ML-KEM riêng lẻ với static receiver key không tự bảo đảm perfect forward secrecy**.

Giao thức cần chính sách **ephemeral keys, xóa khóa và giới hạn vòng đời session**, kết hợp các cơ chế như hybrid key establishment khi phù hợp. Đừng chỉ đổi RSA sang ML-KEM rồi tuyên bố mọi phiên quá khứ đã có forward secrecy.

## 9. ML-KEM và mã hóa dữ liệu: phần AEAD vẫn không thể bỏ

Một giải pháp mã hóa end-to-end thực tế có thể có những lớp sau:

```text
[Public key xác thực của peer]
             |
             v
[ML-KEM encapsulation] ----- wire: encapsulation message
             |
             v
[Shared secret key material]  (KHÔNG gửi)
             |
             v
[HKDF + protocol context, salt, session binding]
             |
             v
[Traffic keys: client->server / server->client]
             |
             v
[AES-GCM hoặc ChaCha20-Poly1305]
             |
             v
[Payload ciphertext + auth tag + nonce/AAD metadata]
```

**Vì sao cần KDF?** KDF có thể tạo nhiều khóa **phân tách mục đích**, gắn vào thông tin phiên/protocol và định dạng đúng cho thuật toán tiếp theo. Trên **JDK 24**, một API KDF chuẩn hóa **chưa hoàn tất**: `javax.crypto.KDF` là preview của JEP 478, còn các API `Mac` ổn định đã dùng được để triển khai HKDF theo RFC 5869. Trên **JDK 25+**, `javax.crypto.KDF` là API chuẩn theo JEP 510 và nên được cân nhắc để giảm mã mật mã tự viết.

**Vì sao dùng AEAD?** AES-GCM không chỉ che nội dung mà còn kiểm tra **integrity/authenticity của ciphertext theo khóa chia sẻ**. Tuy nhiên, nếu một attacker đã đánh tráo public key ngay trong key establishment, họ có thể có khóa tương ứng: AEAD lúc ấy **không tự sửa lỗi thiếu xác thực danh tính**.

**Tại sao không dùng cùng khóa ở mọi hướng?** Với một phiên hai chiều, nên derive các traffic keys riêng cho sender/receiver, gắn role, direction, transcript và epoch. Nếu dùng cùng AES key cho nhiều thông điệp, nonce **không được trùng**. Tránh dùng khóa trao đổi lâu dài cho cả mã hóa dữ liệu và MAC không phân tách.

## 10. Tương thích phiên bản: ML-KEM primitive không đồng nghĩa TLS hybrid

| JDK | Tình trạng liên quan ML-KEM/KDF/TLS |
|---|---|
| **JDK 21** | `javax.crypto.KEM` **chuẩn** (JEP 452), nhưng **SunJCE chưa có ML-KEM native của JEP 496** |
| **JDK 24** | JEP 496: SunJCE triển khai ML-KEM; JEP 497: ML-DSA; KDF API JEP 478 **preview** |
| **JDK 25** | JEP 510: `javax.crypto.KDF` **final/chuẩn**. Những bản **update cụ thể của một số vendor** có thể nhận backport hybrid TLS; không suy theo số phiên bản 25.0.0 |
| **JDK 26** | ML-KEM, ML-DSA, KDF tiếp tục có; kiểm tra TLS implementation/build/provider thực tế |
| **JDK 27** | JEP 527: **hybrid TLS 1.3** qua SunJSSE; nhóm `X25519MLKEM768` ưu tiên mặc định khi **hai peers hỗ trợ**, không tùy chỉnh tắt nó |

Từ **JDK 27**, SunJSSE hỗ trợ các nhóm TLS 1.3:

- `X25519MLKEM768`: X25519 ECDHE + ML-KEM-768, **được ưu tiên mặc định**.
- `SecP256r1MLKEM768`: ECDHE `secp256r1` + ML-KEM-768.
- `SecP384r1MLKEM1024`: ECDHE `secp384r1` + ML-KEM-1024.

Hai nhóm còn lại phải được **bật khi phù hợp** theo cấu hình/ưu tiên của provider. Các giao thức sử dụng `SSLParameters.setNamedGroups(...)` hoặc `-Djdk.tls.namedGroups=...` có thể **vô tình vô hiệu hóa nhóm hybrid** nếu dùng danh sách cũ.

Trong một kết nối TLS 1.3 trên JDK 27, có thể xem **nhóm được chọn thực tế** qua:

```bash
java -Djavax.net.debug=ssl:handshake -jar app.jar
```

Kiểm tra `ServerHello` → `key_share` → `named group`; nếu thấy `x25519mlkem768`, hai phía thực sự đã thống nhất nhóm hybrid đó. **Cấu hình JVM hỗ trợ hybrid không bảo đảm kết nối nào cũng đàm phán được**: peer, security provider, TLS version, named groups và proxies/load balancers còn ảnh hưởng.

**Lưu ý bảo mật:** debug TLS có thể phát sinh nhiều log handshake/metadata nhạy cảm. Chỉ bật có kiểm soát và không lưu bí mật/keystore password trong logs. Với ứng dụng Java 24, có sẵn JCA ML-KEM **không làm SunJSSE tự chuyển sang hybrid TLS của JEP 527**; muốn bảo vệ đường truyền nên dùng runtime/provider/protocol version đã triển khai và xác minh hỗ trợ thực tế.

## 11. Dữ liệu nào có thể truyền, dữ liệu nào phải bí mật?

| Loại dữ liệu | Truyền qua mạng? | Ghi chú |
|---|---|---|
| ML-KEM public key của receiver | **Có**, sau khi xác thực danh tính | Đối tượng Java có thể mã hóa X.509/DER qua `getEncoded()`; phải thỏa định dạng giao thức |
| ML-KEM private key của receiver | **Không** | Giữ an toàn, quản lý vòng đời và quyền truy cập |
| `KEM.Encapsulated.encapsulation()` | **Có** | Là KEM ciphertext/encapsulation message, không phải plaintext payload |
| `KEM.Encapsulated.key()` | **Không** | Shared secret của sender |
| `KEM.Decapsulator.decapsulate(...)` result | **Không** | Shared secret của receiver |
| KDF salt, protocol version, named group, transcript ID | **Thường có thể** | Không cần bí mật nhưng phải ràng buộc/authenticate theo giao thức |
| AES-GCM nonce/IV | **Có** | Bắt buộc duy nhất với mỗi key; không cần bí mật |
| AES-GCM ciphertext + tag | **Có** | Receiver kiểm tra tag trước khi tin plaintext |
| AES session/traffic key | **Không** | Derive cục bộ từ shared secret; không serialize ra wire |

### Về `KeyFactory` và encoded public/private key

JDK 24 cũng cung cấp `KeyFactory.getInstance("ML-KEM")`, cho phép tái tạo các key objects từ định dạng mã hóa thích hợp. Ví dụ **chỉ minh họa public key đã được truyền qua kênh xác thực**:

```java
byte[] x509 = bobKeys.getPublic().getEncoded();
KeyFactory factory = KeyFactory.getInstance("ML-KEM");
PublicKey restoredPublic =
        factory.generatePublic(new X509EncodedKeySpec(x509));
```

Đoạn này cần imports `java.security.KeyFactory`, `java.security.PublicKey` và `java.security.spec.X509EncodedKeySpec`. **Không dùng `KeyFactory.generatePublic` như một bước xác thực danh tính**: nó chỉ parse/validate key encoding theo provider, chứ không chứng minh bytes thuộc về Bob. Private key có thể sử dụng định dạng PKCS#8 trong các provider hỗ trợ, nhưng không nên xuất private key nếu không có nhu cầu và kiểm soát lưu trữ tương xứng.

## 12. Lỗi và hiểu lầm thường gặp

| Vấn đề | Giải thích và cách sửa |
|---|---|
| `NoSuchAlgorithmException: ML-KEM` | JDK cũ, provider không hỗ trợ, security configuration đã thay đổi hoặc custom runtime không còn provider cần thiết. Kiểm tra `java --version`, docs và provider. |
| `KeyAgreement.getInstance("ML-KEM")` thất bại | **Sai API**: dùng `KEM.getInstance("ML-KEM")`. |
| `Cipher.getInstance("ML-KEM")` thất bại | **Sai mục đích**: dùng ML-KEM cho key establishment, `AES/GCM/NoPadding` cho payload. |
| `KeyPairGenerator.getInstance("ML-KEM")` cho tên `key.getAlgorithm()` là `"ML-KEM"` dù bộ tham số 768 | Đây là **family algorithm name**, parameter set được lưu trong key/được chọn lúc tạo. Không đoán thông số chỉ từ `getAlgorithm()`. |
| Thử gọi KEM trên Java 21 rồi kỳ vọng SunJCE có ML-KEM | `KEM` API đã có từ Java 21, nhưng **implementation ML-KEM thuộc JDK 24**. |
| Dùng `javax.crypto.KDF` không bật preview trên JDK 24 | KDF API mới **preview ở JDK 24**, **final trên JDK 25+**. Ví dụ của bài dùng `Mac` ổn định. |
| `decapsulate()` trả `SecretKey` nhưng không decrypt được payload | Kiểm tra đúng receiver private key, encapsulation bytes, KDF salt/info, IV, AAD và ciphertext/tag. |
| Tự sửa một byte encapsulation rồi kỳ vọng luôn có `DecapsulateException` | KEM có **implicit rejection**; một ciphertext cùng độ dài nhưng sai có thể dẫn đến **secret khác**, và lỗi lộ ra ở AEAD xác thực. |
| Đưa `encapsulation()` vào AES như plaintext của người dùng | Nhầm **KEM ciphertext** với **application ciphertext**. |
| Gửi `result.key().getEncoded()` qua mạng | Làm lộ shared secret, phá mục đích KEM; chỉ truyền `encapsulation()`. |
| Dùng một IV/nonce GCM hai lần với cùng key | Rủi ro nghiêm trọng đối với confidentiality/integrity; phải thiết kế quy tắc nonce uniqueness. |
| Công bố “ML-KEM đã xác thực người nhận” | ML-KEM **không xác thực danh tính**; cần PKI, chữ ký hoặc phương pháp xác thực tương đương. |
| Công bố “ML-KEM trên Java 24 đã bật post-quantum TLS” | **Sai phiên bản/tầng giao thức**: JEP 527 hybrid TLS 1.3 ở Java 27, có backports theo vendor/update. |
| Coi `ML-KEM-1024` là shared secret 1024-bit | Ba bộ tham số vẫn xuất shared secret 256-bit theo FIPS 203. |
| Dùng static ML-KEM private key lâu dài và tin luôn có PFS | Không tự có forward secrecy; cần thiết kế ephemeral/hybrid/key rotation và protocol. |
| Tin rằng tất cả provider xử lý nonexportable key hoặc encoded format như nhau | Provider/HSM có khả năng khác nhau; kiểm tra supported services và sử dụng KDF tương thích. |

## 13. Bài tập thực hành

1. Vẽ sơ đồ hai phía Alice/Bob, đánh dấu **public key, private key, encapsulation bytes, shared secret, AES key, IV, encrypted payload**. Gạch chân đúng các giá trị được gửi qua mạng.
2. Chạy `MlKemAeadDemo` bằng JDK 24; tìm ba lời gọi của **KEM**, **HKDF** và **AES-GCM**. Vì sao `encapsulation.length` có thể là 1088 trong khi shared secret chỉ 32 byte?
3. Thay `NamedParameterSpec.ML_KEM_768` bằng `ML_KEM_512`, rồi `ML_KEM_1024`; so sánh độ dài `encapsulation()` và kiểm tra AES-GCM vẫn giải mã thành công.
4. Chạy `X25519AgreementDemo` và so sánh với ML-KEM: bên nào có private/public key, phía nào gửi encapsulation bytes, phương thức API nào được gọi?
5. Thử làm thay đổi một byte của **AES-GCM ciphertext** trước khi gọi `doFinal` ở receiver và quan sát exception xác thực.
6. Thử làm thay đổi một byte của **KEM encapsulation** nhưng giữ nguyên độ dài. Vì sao `decapsulate` có thể không ném lỗi ngay, nhưng AES-GCM lại từ chối ciphertext do khóa không trùng?
7. Mô phỏng attacker thay public key trước encapsulation. Tại sao Alice vẫn có thể mã hóa thành công nhưng không còn gửi được dữ liệu bí mật cho Bob?
8. Trên JDK 24, kiểm tra lý do bài này không cần `--enable-preview`. Nếu đổi sang KDF API JEP 478 trên chính JDK 24 thì cần chuẩn bị gì? Còn JDK 25+?
9. Trên JDK 27 và peer phù hợp, thu handshake log của TLS 1.3 và xác định `ServerHello` có đàm phán `x25519mlkem768` hay không. Nếu không, kiểm tra named groups, peer, provider và runtime build.
10. Đề xuất một checklist bảo mật cho ứng dụng trước khi phát hành: authentication, transcript binding, KDF context, AEAD nonce/keys, forward secrecy, audit, versioning và interop.

## 14. Checklist thiết kế ứng dụng và nâng cấp

- [ ] Phân biệt đúng KEM, DH-style key agreement, KDF, AEAD và digital signature.
- [ ] Biết **API `KEM` chuẩn từ JDK 21**, **ML-KEM implementation chuẩn được bổ sung trong JDK 24 (JEP 496)**.
- [ ] Có thể dùng `KeyPairGenerator("ML-KEM")`, `NamedParameterSpec.ML_KEM_768`, `KEM.getInstance("ML-KEM")` đúng API.
- [ ] Hiểu `encapsulate()` trả **shared secret + encapsulation message**, receiver dùng private key để decapsulate.
- [ ] Không bao giờ truyền private key/shared secret/AES key qua mạng.
- [ ] Không nhầm `ML-KEM-768` với shared secret dài 768 bit.
- [ ] Biết `KeyAgreement("X25519")` là cơ chế riêng, không phải API ML-KEM.
- [ ] Sau KEM cần KDF phân tách mục đích và AEAD (ví dụ AES-GCM) với nonce không được trùng theo key.
- [ ] Public key peer cần được **xác thực**; KEM đơn lẻ không cung cấp xác thực hoặc forward secrecy.
- [ ] Hiểu ML-KEM ciphertext bị sửa có thể dẫn tới **implicit rejection**, không nhất thiết throw khi length hợp lệ.
- [ ] Biết **JDK 24 KDF API preview (JEP 478)**; **JDK 25 KDF API final (JEP 510)**.
- [ ] Biết hybrid TLS 1.3 với `X25519MLKEM768` là **JEP 527 / JDK 27** hoặc bản backport được vendor công bố; hỗ trợ API ML-KEM không tự bảo đảm TLS handshake dùng nó.
- [ ] Có test interop/provider/JDK, xác minh param sets, serialization, handshake và bảo mật của giao thức.
- [ ] Tuân thủ **NIST FIPS 203** và **NIST SP 800-227** khi thiết kế, thay vì tự chế protocol chỉ từ code demo.

## Nguồn chính thức và hiện hành

1. [OpenJDK — JEP 496: Quantum-Resistant Module-Lattice-Based Key Encapsulation Mechanism](https://openjdk.org/jeps/496) — triển khai ML-KEM trên JDK 24.
2. [Oracle Java 24 — JDK Security Enhancements](https://inside.java/2025/04/08/jdk24-security-enhancements/) — ML-KEM/ML-DSA, KDF preview và ví dụ JCA.
3. [Oracle Java 24 — `KEM` API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/javax/crypto/KEM.html) — `KEM`, `Encapsulator`, `Encapsulated`, `Decapsulator`.
4. [Oracle Java 24 — KEM.Decapsulator](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/javax/crypto/KEM.Decapsulator.html) — `decapsulate`, `encapsulationSize`, `secretSize`, ngoại lệ.
5. [Oracle Java 24 — `NamedParameterSpec`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/security/spec/NamedParameterSpec.html) — `ML_KEM_512`, `ML_KEM_768`, `ML_KEM_1024`.
6. [Oracle Java 24 — Standard Algorithm Names](https://docs.oracle.com/en/java/javase/24/docs/specs/security/standard-names.html) — tên chuẩn ML-KEM, X25519, AES và KEM.
7. [Oracle Java 24 — JDK Providers](https://docs.oracle.com/en/java/javase/24/security/oracle-providers.html) — `SunJCE` ML-KEM, mặc định param set và khuyến nghị không hardcode provider.
8. [Oracle Java 24 — JCA Reference Guide](https://docs.oracle.com/en/java/javase/24/security/java-cryptography-architecture-jca-reference-guide.html) — KEM, KeyAgreement, AES-GCM và quản lý khóa.
9. [NIST FIPS 203 — ML-KEM Standard](https://csrc.nist.gov/pubs/fips/203/final) — ba parameter sets và định nghĩa encapsulate/decapsulate.
10. [NIST SP 800-227 — Recommendations for KEMs](https://csrc.nist.gov/pubs/sp/800/227/final) — authentication, KDF, công dụng và thiết kế an toàn của KEM.
11. [OpenJDK — JEP 452: Key Encapsulation Mechanism API](https://openjdk.org/jeps/452) — API `KEM` chuẩn từ JDK 21.
12. [OpenJDK — JEP 478 (KDF Preview)](https://openjdk.org/jeps/478) và [JEP 510 (KDF API)](https://openjdk.org/jeps/510) — phân biệt KDF preview của Java 24 và API final trên Java 25.
13. [Oracle Java 25 — `javax.crypto.KDF`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/KDF.html) — API derivation chuẩn từ Java 25.
14. [Oracle Java 27 — JSSE Reference Guide](https://docs.oracle.com/en/java/javase/27/security/java-secure-socket-extension-jsse-reference-guide.html) — hybrid key exchange, `jdk.tls.namedGroups`, TLS 1.3.
15. [Oracle JDK 27 — Release Notes về JEP 527](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html) — các hybrid groups được hỗ trợ và `X25519MLKEM768` mặc định khi hai peers hỗ trợ.
