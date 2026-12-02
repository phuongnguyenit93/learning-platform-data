# Xử lý dữ liệu bị sửa, chữ ký sai và các định dạng khóa

> **Module:** `JAVA_VERSION_JAVA24` · **Chương:** Chữ ký số ML-DSA.
>
> **Mục tiêu:** xác minh chữ ký ML-DSA đúng cách; phân biệt nội dung bị sửa, chữ ký sai và khóa/định dạng khóa không hợp lệ; xử lý lỗi qua Java `Signature` và `KeyFactory`; kiểm thử tương thích PKCS #8 giữa JDK 24 và các bản cập nhật mới mà không dùng giải pháp đã lỗi thời.

**Trạng thái hiện hành (29/11/2026):** **JEP 497 — Quantum-Resistant Module-Lattice-Based Digital Signature Algorithm** đưa **ML-DSA** theo **NIST FIPS 204** vào **JDK 24**. Đây là tính năng **chuẩn** của Java Security API, không cần `--enable-preview`. JDK 24 cung cấp các bộ tham số **ML-DSA-44, ML-DSA-65, ML-DSA-87** qua `KeyPairGenerator`, `KeyFactory`, `Signature` và provider **SUN**. Những API này tiếp tục có ích trên JDK mới, nhưng **định dạng PKCS #8 khi xuất private key** có thay đổi tại các **bản cập nhật JDK 25.0.4 và JDK 26.0.2**, đồng thời có trong JDK 27; cần kiểm tra chính xác vendor/build.

**Quy tắc cốt lõi:** `Signature.verify(signatureBytes)` trả **`true`** chỉ khi chữ ký xác minh đúng cho **chính xác các byte dữ liệu**, đúng public key và đúng thuật toán/parameter set. Nó trả **`false`** khi chữ ký không được xác minh; nhưng có thể **ném `SignatureException`** khi chữ ký sai mã hóa/kiểu hoặc provider không xử lý được. Còn **khóa DER/X.509/PKCS #8 bị hỏng** thường thất bại ngay khi `KeyFactory` đọc khóa, **trước** bước `verify`. Tất cả đều phải được xem là **không xác thực thành công**; không được coi exception là kết quả hợp lệ.

## 1. Phạm vi ML-DSA: chữ ký số, không phải mã hóa hoặc KEM

ML-DSA là **chữ ký số hậu lượng tử** dựa trên bài toán module lattice, chuẩn hóa bởi **FIPS 204**, có các thao tác:

1. **Key generation:** tạo `privateKey` để ký và `publicKey` để xác minh.
2. **Signing:** dùng `privateKey` và các byte thông điệp để tạo `signature`.
3. **Verification:** dùng `publicKey`, thông điệp và `signature` để xác định chữ ký có hợp lệ không.

```text
NGƯỜI KÝ                                         NGƯỜI XÁC MINH
─────────                                         ───────────────
KeyPairGenerator("ML-DSA")
     │
     ├── PrivateKey [GIỮ BÍ MẬT]
     │       │
     │       ▼
     │  Signature.initSign(privateKey)
     │  Signature.update(chính xác message bytes)
     │  Signature.sign() ─────────────── signature ───────┐
     │                                                     │
     └── PublicKey ─────────── [kênh phân phối tin cậy] ───┤
                                                          │
                                  message bytes ──────────┤
                                                          ▼
                                   Signature.initVerify(publicKey)
                                   Signature.update(message bytes)
                                   Signature.verify(signature)
                                              │
                                ┌─────────────┴─────────────┐
                                │                           │
                              true                        false / lỗi
                           chấp nhận                     từ chối
```

**Không nhầm với ML-KEM (JEP 496):** ML-KEM thiết lập **shared secret**; ML-DSA tạo/xác minh **chữ ký**. Cả hai được đưa vào JDK 24 nhưng đảm nhiệm các chức năng mật mã **khác nhau**.

Một chữ ký **không** mã hóa plaintext, không che giấu nội dung và không tạo khóa đối xứng. Nó chỉ chứng minh rằng thông điệp khớp với private key tương ứng với public key đang dùng — **nếu public key đó đã được xác thực và gắn đúng danh tính/ủy quyền**.

## 2. Điều gì bị ràng buộc khi ký?

Ký thông điệp không đồng nghĩa ký “ý nghĩa tự nhiên” của một object Java. `Signature.update(byte[])` xử lý **dãy byte cụ thể**.

Ví dụ:

```text
payload gốc:    {"amount":1000,"currency":"VND"}
payload sửa:    {"amount":9000,"currency":"VND"}

Khác ít nhất một byte
          ↓
Với cùng chữ ký cũ, verify(payload sửa, signature) → false
```

Những thay đổi khác cũng ảnh hưởng chữ ký:

- Thêm/bớt ký tự xuống dòng ở cuối file.
- Đổi `LF` thành `CRLF` nếu bytes thay đổi.
- Đổi thứ tự thuộc tính JSON dù ý nghĩa dữ liệu tương đương.
- Đổi UTF-8 sang bộ mã khác.
- Chuẩn hóa Unicode khác nhau (`NFC`, `NFD`) hoặc đổi cách escape ký tự.
- Thay đổi chữ hoa/chữ thường, khoảng trắng, dấu câu.
- Biến đổi file qua nén, tự động chuyển mã, hoặc thêm BOM.

**Quy tắc:** người ký và người xác minh phải cùng đồng thuận **định dạng serialize và canonicalization**. Nếu một bên ký bytes A nhưng bên kia kiểm tra bytes B, chữ ký phải bị từ chối — đây là thuộc tính bảo mật cần có, không phải lỗi thuật toán.

### 2.1. Chữ ký xác thực dữ liệu, không tự chống replay

Một payload có chữ ký hoàn toàn hợp lệ vẫn có thể bị **phát lại**. Ví dụ yêu cầu thanh toán đã ký có thể được gửi hai lần, cả hai lần `verify` đều trả `true` nếu nội dung không thay đổi.

Với giao thức cần tính mới, phải ràng buộc và kiểm tra thêm:

- `messageId`/nonce hoặc sequence number và cơ chế chống tái sử dụng.
- `issuedAt`, `expiresAt` và chính sách clock skew.
- `audience`, `tenantId`, `purpose`, phiên bản giao thức.
- `keyId` và quyền hạn tương ứng key đã được xác thực.
- Chính sách thu hồi key, cập nhật key và thời điểm chấp nhận chữ ký.

Những trường này phải **nằm trong dữ liệu được ký**, không chỉ là metadata ở bên ngoài mà kẻ tấn công có thể sửa độc lập.

## 3. Ba bộ tham số ML-DSA và kích thước theo FIPS 204

| Parameter set | Mức an toàn NIST | Public key **raw** | Private key **expanded raw** | Signature **raw** |
| --- | --- | ---: | ---: | ---: |
| **ML-DSA-44** | Category **2** | 1.312 byte | 2.560 byte | **2.420 byte** |
| **ML-DSA-65** | Category **3** | 1.952 byte | 4.032 byte | **3.309 byte** |
| **ML-DSA-87** | Category **5** | 2.592 byte | 4.896 byte | **4.627 byte** |

Các số trên là **định dạng raw của FIPS 204**. Public key truyền qua `PublicKey.getEncoded()` thường là **X.509 SubjectPublicKeyInfo (SPKI)**; private key qua `PrivateKey.getEncoded()` thường là **PKCS #8**. Vì các encoding có metadata ASN.1/DER, `getEncoded().length` **không nhất thiết bằng** kích thước raw ở bảng.

Từ những JDK update hỗ trợ **seed encoding**, private key có thể mang hạt giống **32 byte** bên trong cấu trúc PKCS #8 thay vì expanded key dài hàng nghìn byte. **Không** so sánh một PKCS #8 seed với kích thước expanded raw để suy ra dữ liệu bị cắt.

### 3.1. Tên bộ tham số không phải “độ dài signature bit”

`44`, `65`, `87` là tên của **parameter sets**, không có nghĩa khóa/chữ ký có độ dài 44, 65 hoặc 87 byte. Không đặt tên tùy tiện kiểu `"SHA256withML-DSA"` rồi mong provider mặc nhiên hỗ trợ: tên chuẩn của `Signature` là **`"ML-DSA"`** hoặc các tên theo parameter set `"ML-DSA-44"`, `"ML-DSA-65"`, `"ML-DSA-87"`.

Với ứng dụng mới, chọn parameter set theo **chính sách bảo mật, giao thức và đối tác nhận chữ ký**, không dựa vào độ dài chữ ký ít nhất theo mặc định. ML-DSA-65 thường là lựa chọn cân bằng thực tế; một tiêu chuẩn ứng dụng có thể bắt buộc set khác.

## 4. API Java 24: những tên và phương thức còn áp dụng

| API | Mục đích | Ví dụ |
| --- | --- | --- |
| `KeyPairGenerator` | Tạo public/private keys | `getInstance("ML-DSA")` |
| `NamedParameterSpec` | Chọn bộ tham số | `NamedParameterSpec.ML_DSA_65` |
| `Signature` | Ký/xác minh | `Signature.getInstance("ML-DSA")` |
| `KeyFactory` | Khôi phục key từ encoded specs | `KeyFactory.getInstance("ML-DSA")` |
| `X509EncodedKeySpec` | Nhập public key DER/SPKI | `generatePublic(...)` |
| `PKCS8EncodedKeySpec` | Nhập private key DER/PKCS #8 | `generatePrivate(...)` |
| `SignatureException` | Báo lỗi lúc ký/xác minh | Phân biệt với `false` |
| `InvalidKeySpecException` | Báo encoding/key spec không hợp lệ | Không chờ đến bước verify |

Trong JDK 24, ML-DSA được provider **SUN** triển khai. Nhưng code ứng dụng **nên để JCA tự chọn provider**:

```java
KeyPairGenerator generator = KeyPairGenerator.getInstance("ML-DSA");
Signature signer = Signature.getInstance("ML-DSA");
KeyFactory factory = KeyFactory.getInstance("ML-DSA");
```

Tránh luôn cố định `"SUN"` nếu tổ chức đang dùng provider bảo mật khác, HSM hoặc Java runtime không phải Oracle/OpenJDK. Kiểm tra hỗ trợ thực tế bằng `getInstance`/provider info và kiểm thử key interoperability, thay vì suy từ Java version rằng mọi provider đều cung cấp cùng kiểu key và policy.

## 5. Ví dụ Java hoàn chỉnh: dữ liệu bị sửa phải bị từ chối

**Tệp:** `MlDsaIntegrityDemo.java`. Đây là ví dụ học thuật **chạy trên JDK 24** không cần preview, không chứa thư viện ngoài. Nó ký bytes UTF-8, xác minh chữ ký gốc, sau đó thay một byte và xác minh lại.

```java
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.PublicKey;
import java.security.Signature;
import java.security.spec.NamedParameterSpec;
import java.util.Arrays;

public class MlDsaIntegrityDemo {
    private static final String ALGORITHM = "ML-DSA";

    static byte[] sign(byte[] message, KeyPair keys) throws Exception {
        Signature signer = Signature.getInstance(ALGORITHM);
        signer.initSign(keys.getPrivate());
        signer.update(message);
        return signer.sign();
    }

    static boolean verify(PublicKey key, byte[] message, byte[] signature)
            throws Exception {
        Signature verifier = Signature.getInstance(ALGORITHM);
        verifier.initVerify(key);
        verifier.update(message);
        return verifier.verify(signature);
    }

    public static void main(String[] args) throws Exception {
        KeyPairGenerator generator =
                KeyPairGenerator.getInstance(ALGORITHM);
        generator.initialize(NamedParameterSpec.ML_DSA_65);
        KeyPair keys = generator.generateKeyPair();

        byte[] original = "order=42;amount=1000;currency=VND"
                .getBytes(StandardCharsets.UTF_8);
        byte[] signature = sign(original, keys);

        System.out.println("Signature bytes: " + signature.length);
        System.out.println("Original valid: "
                + verify(keys.getPublic(), original, signature));

        byte[] tampered = Arrays.copyOf(original, original.length);
        tampered[tampered.length - 1] ^= 1; // Chỉ sửa 1 byte.
        System.out.println("Tampered valid: "
                + verify(keys.getPublic(), tampered, signature));
    }
}
```

Chạy bằng **JDK 24**:

```bash
java --version
javac --release 24 MlDsaIntegrityDemo.java
java MlDsaIntegrityDemo
```

Đầu ra kỳ vọng với JDK provider hỗ trợ ML-DSA-65:

```text
Signature bytes: 3309
Original valid: true
Tampered valid: false
```

**Vì sao dùng `StandardCharsets.UTF_8`?** Không phụ thuộc default charset của máy hoặc một bước chuyển mã ngoài dự kiến. Tuy nhiên, **UTF-8 một mình chưa giải quyết canonicalization**: dữ liệu JSON, Unicode normalization, trường timestamp và thứ tự map vẫn cần quy tắc serialize chung.

**Vì sao tạo `Signature` riêng khi verify?** `Signature` là **stateful**: `initSign/initVerify`, `update`, `sign/verify` hình thành các trạng thái khác nhau. Tạo object riêng cho từng operation giúp tránh chia sẻ trạng thái giữa các request/thread. Không dùng một `Signature` toàn cục cho nhiều request đồng thời.

### 5.1. Dùng public key không khớp

Ví dụ thêm vào `main`:

```java
KeyPair otherKeys = generator.generateKeyPair();
System.out.println("Different key accepted: "
        + verify(otherKeys.getPublic(), original, signature));
```

Kết quả thông thường là `false`: chữ ký tạo bởi private key của `keys` không khớp public key khác. Đây là một **negative test** có giá trị để chứng minh hệ thống thực sự dùng đúng key của signer đã được xác thực, thay vì chỉ kiểm tra chữ ký có độ dài hợp lệ.

### 5.2. Không yêu cầu hai chữ ký trên cùng bytes phải giống nhau

FIPS 204 hỗ trợ tạo chữ ký với randomness. Provider và cách ký có thể làm hai chữ ký hợp lệ cho **cùng thông điệp và cùng key** có bytes khác nhau. Không viết test kiểu:

```java
// KHÔNG NÊN dùng làm tiêu chí đúng/sai của ML-DSA.
assert Arrays.equals(sign(data, keys), sign(data, keys));
```

Đúng hơn, **xác minh từng chữ ký** bằng public key và kiểm tra `verify(...)` trả `true`. Những test cần xác định bit-for-bit phải dùng **test vectors chính thức**, kiểm soát thuật toán, tham số, randomness và điều kiện provider theo đặc tả.

## 6. Chữ ký bị sửa: `false` hoặc `SignatureException`

Với `Signature.verify(byte[])`, đặc tả Java Security API nêu:

- Trả **`true`** nếu chữ ký hợp lệ.
- Trả **`false`** nếu chữ ký không xác minh được.
- Có thể ném **`SignatureException`** nếu chữ ký sai encoding, sai kiểu hoặc provider không thể xử lý input.

Vì vậy **không được dựa vào một dạng kết quả duy nhất cho mọi byte corruption**. Một chữ ký bị thay một bit, bị cắt ngắn, nối thêm byte hay chứa cấu trúc sai có thể được triển khai từ chối theo nhiều cách.

Đoạn kiểm thử thêm vào chương trình ở mục 5:

```java
import java.security.SignatureException;

// Trong main, đã có original, signature, keys:
byte[] changedSignature = signature.clone();
changedSignature[0] ^= 1;

try {
    boolean accepted =
            verify(keys.getPublic(), original, changedSignature);
    System.out.println("Corrupt signature accepted: " + accepted);
    // Thông thường false; tuyệt đối không được coi true là hợp lệ.
} catch (SignatureException malformed) {
    System.out.println("Corrupt signature rejected by parser");
}
```

Đây là **đoạn trong method** cần import tương ứng, không phải một file độc lập. Nếu một payload đã bị sửa vẫn được hệ thống cho qua, phải xem lại code gọi `verify`, lựa chọn key, dữ liệu thực sự được update và ranh giới xác thực — đó là lỗi nghiêm trọng.

### 6.1. Không che lỗi provider như một kết quả thành công

Ở API HTTP, có thể thống nhất response cho người gọi là **verification failed** cho cả `false` và chữ ký malformed, nhằm hạn chế tiết lộ chi tiết. Nhưng **trong logs nội bộ**, nên phân biệt:

- `INVALID_SIGNATURE`: verify trả `false`.
- `MALFORMED_SIGNATURE`: chữ ký sai encoding/kích thước, `SignatureException`.
- `KEY_FORMAT_ERROR`: public key chưa đọc được.
- `CRYPTO_PROVIDER_ERROR`: thuật toán hoặc provider thiếu/hỏng; có thể là **sự cố cấu hình nghiêm trọng**, không chỉ request sai.

Không dùng `catch (Exception e) { return true; }` và không chuyển sang một thuật toán khác tự động khi ML-DSA verify thất bại. **Fail closed**: không thực hiện tác vụ nhạy cảm trước khi xác thực chữ ký và kiểm tra chính sách về key/issuer.

## 7. Ma trận phân biệt lỗi khi nhận một chữ ký

| Tình huống | Giai đoạn lỗi thường xảy ra | Xử lý đúng |
| --- | --- | --- |
| Message bytes bị sửa, signature gốc | `verify` thường trả `false` | **Từ chối**, không sử dụng payload |
| Signature bytes bị sửa nhưng vẫn đúng độ dài | `verify` trả `false` hoặc có thể ném `SignatureException` | **Từ chối**, không coi bytes đúng độ dài là chữ ký hợp lệ |
| Signature bị cắt/ngắn/nối thêm | Kiểm tra độ dài đầu vào hoặc `verify` xử lý sai format | **Từ chối**; kiểm soát tài nguyên trước crypto |
| Public key đúng format nhưng không đúng signer | `verify` trả `false` | **Từ chối**, kiểm tra trust/keyId |
| Public key DER/SPKI bị hỏng | `KeyFactory.generatePublic` có thể ném `InvalidKeySpecException` | **Từ chối trước verify** |
| Public key thuộc loại thuật toán khác | `KeyFactory` hoặc `Signature.initVerify` từ chối | **Từ chối**, không fallback âm thầm |
| Private key PKCS #8 bị hỏng | `generatePrivate` có thể ném `InvalidKeySpecException` | **Không ký**, báo lỗi quản lý khóa |
| Private key encoding mới không được JDK cũ nhận | `generatePrivate` thất bại dù bytes được tạo hợp lệ ở JDK mới | Chọn encoding compatible có kiểm chứng, không sửa DER thủ công |
| `Signature` chưa `initVerify` hoặc state sai | `SignatureException` hoặc lỗi state | Sửa code; không quy cho người gửi |
| Dữ liệu và chữ ký đều đúng nhưng public key chưa đáng tin | Verify có thể trả **`true`** | **Vẫn không được chấp nhận** nếu chưa xác thực danh tính/quyền |
| Chữ ký đúng của yêu cầu cũ bị phát lại | Verify vẫn trả `true` | Áp dụng anti-replay, nonce/expiration |
| Đổi provider/parameter set không tương thích | `NoSuchAlgorithmException`, `InvalidKeyException`, verify false | Khóa policy và kiểm thử tương thích |

**Một kết quả `true` chỉ xác minh chữ ký mật mã**, không chứng minh người gửi còn đủ quyền, timestamp còn hạn, tài khoản đang hoạt động hay public key thuộc đúng tenant.

## 8. Định dạng khóa: raw, X.509/SPKI và PKCS #8 khác nhau

Ba lớp biểu diễn thường bị nhầm:

1. **ML-DSA raw public/private key** theo FIPS 204: các trường toán học được đóng thành bytes với chiều dài đã quy định.
2. **X.509 SubjectPublicKeyInfo**: một DER/ASN.1 wrapper chứa algorithm identifier/parameter và giá trị public key; thường là encoding của `PublicKey.getEncoded()`.
3. **PKCS #8 PrivateKeyInfo / OneAsymmetricKey**: một DER/ASN.1 wrapper chứa thuật toán và private key representation; thường là encoding của `PrivateKey.getEncoded()`.

```text
PublicKey.getEncoded()
     │
     └── X.509 / SubjectPublicKeyInfo (DER)
           ├── AlgorithmIdentifier: ML-DSA-44/65/87 OID
           └── publicKey BIT STRING: ML-DSA public key raw

PrivateKey.getEncoded()
     │
     └── PKCS #8 / OneAsymmetricKey (DER)
           ├── AlgorithmIdentifier: ML-DSA-44/65/87 OID
           └── privateKey OCTET STRING:
                  private representation theo release/provider
                  (expandedKey trước đây; seed/both có ở bản mới)
```

**PKCS #8 không tự động có nghĩa private key đã được mã hóa bằng password.** Một `PrivateKey.getEncoded()` trả bytes có thể là **private key plaintext được cấu trúc theo DER**. Đừng ghi thẳng chúng vào log, public object storage, source code hay một `*.properties` không có bảo vệ.

### 8.1. ML-DSA OIDs chuẩn

Các algorithm identifiers được quy định trong RFC 9881:

| Bộ tham số | OID |
| --- | --- |
| ML-DSA-44 | `2.16.840.1.101.3.4.3.17` |
| ML-DSA-65 | `2.16.840.1.101.3.4.3.18` |
| ML-DSA-87 | `2.16.840.1.101.3.4.3.19` |

Lưu OID và tên algorithm trong key envelope giúp tránh nhầm `ML-DSA` với `ML-KEM`, `Ed25519` hoặc RSA. **Đừng tự đoán parameter set từ chiều dài DER**: hãy đọc algorithm identifier và xác minh bằng provider.

### 8.2. PEM chỉ là lớp mã hóa văn bản, không phải thuật toán

Nếu cần cấu hình dạng text, phổ biến là bọc **DER Base64** thành PEM:

```text
-----BEGIN PUBLIC KEY-----
...Base64 của DER SubjectPublicKeyInfo...
-----END PUBLIC KEY-----
```

và đối với private key:

```text
-----BEGIN PRIVATE KEY-----
...Base64 của DER PKCS #8...
-----END PRIVATE KEY-----
```

Đó là **những ví dụ marker PEM**, không phải một private key thực tế. `BEGIN PRIVATE KEY` **không đảm bảo nội dung đã được mã hóa**; nếu dùng một định dạng private-key PEM cần bảo mật, phải chọn cơ chế encrypted PKCS #8, keystore hoặc HSM phù hợp. Không sử dụng marker của RSA/EC tùy tiện cho ML-DSA; interoperable encoding phải theo OID/ASN.1 chuẩn và chính sách hệ thống.

## 9. Java `KeyFactory`: đọc lại đúng key đã được mã hóa

Đoạn code sau dùng cặp khóa `keys` đã có từ `KeyPairGenerator`, minh họa round-trip public/private key qua encoding tiêu chuẩn:

```java
import java.security.KeyFactory;
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.spec.PKCS8EncodedKeySpec;
import java.security.spec.X509EncodedKeySpec;

// Ví dụ là một đoạn trong method đã có biến KeyPair keys.
KeyFactory factory = KeyFactory.getInstance("ML-DSA");

byte[] publicDer = keys.getPublic().getEncoded();
byte[] privateDer = keys.getPrivate().getEncoded();

PublicKey importedPublic =
        factory.generatePublic(new X509EncodedKeySpec(publicDer));
PrivateKey importedPrivate =
        factory.generatePrivate(new PKCS8EncodedKeySpec(privateDer));
```

Sau đó, dùng `importedPrivate` ký **một thông điệp mới**, và dùng `importedPublic` để verify; cả hai phải hoạt động trên **cùng provider/phiên bản có hỗ trợ encoding đó**.

Các lưu ý:

- Các khóa được giữ trong **HSM/provider không cho phép export** có thể trả `null` từ `getEncoded()`. Không ép xuất khóa chỉ để đi qua `KeyFactory`.
- `X509EncodedKeySpec` dùng cho **public key SPKI**, không phải X.509 certificate. Xử lý chứng chỉ X.509 là quy trình khác (`CertificateFactory`, certificate path validation).
- `PKCS8EncodedKeySpec` phải nhận DER/private format được hỗ trợ, không phải PEM string còn nguyên header/footer.
- Nếu file được lưu với Base64/PEM, **giải mã Base64 và validate input** rồi mới truyền vào key spec.
- Sau khi xuất `privateDer`, giảm thời gian tồn tại của bytes tạm, hạn chế bản sao và **không** tự coi `Arrays.fill` là bảo đảm đã xóa mọi bản sao trong heap/provider.
- Khi import key từ bên ngoài, **không tin key chỉ vì parse thành công**: phải kiểm chứng nguồn, OID/parameter set, mục đích sử dụng và quyền.

### 9.1. Khóa hỏng và loại exception

```java
import java.security.KeyFactory;
import java.security.PublicKey;
import java.security.spec.InvalidKeySpecException;
import java.security.spec.X509EncodedKeySpec;

static PublicKey parsePublicKey(byte[] der) throws Exception {
    try {
        return KeyFactory.getInstance("ML-DSA").generatePublic(
                new X509EncodedKeySpec(der));
    } catch (InvalidKeySpecException invalid) {
        // Key DER/SPKI sai, OID không hợp lệ hoặc provider từ chối.
        throw new SecurityException("Invalid ML-DSA public key", invalid);
    }
}
```

Đây là **một method minh họa** trong class có imports tương ứng. Ngoài `InvalidKeySpecException`, việc thiếu thuật toán/provider gây `NoSuchAlgorithmException`; đó thường là lỗi cấu hình runtime và không nên bị gom vô điều kiện vào “người dùng gửi sai chữ ký”.

Một public key parse được vẫn **không được tự coi là trusted**. Để ký/xác minh chứng từ tài chính hoặc phần mềm, key phải được lấy từ một nguồn đã xác thực, gắn keyId/issuer và policy thích hợp.

## 10. Thay đổi PKCS #8 quan trọng trên các bản cập nhật JDK mới

**Điểm tương thích dễ bị bỏ sót:** khi ML-DSA xuất hiện trong **JDK 24**, private key PKCS #8 của implementation có encoding tương đương **`expandedKey`**. Các bản cập nhật JDK sau đó triển khai cấu trúc ASN.1 CHOICE của **RFC 9881 §6**, hỗ trợ:

- **`seed`**: biểu diễn ngắn chứa 32-byte seed để tạo lại private key.
- **`expandedKey`**: biểu diễn private-key expanded dài, thích hợp với legacy readers ban đầu.
- **`both`**: có cả seed và expanded representation theo định dạng chuẩn.

**Theo release notes Oracle hiện hành**, cập nhật này xuất hiện ở **JDK 25.0.4**, **JDK 26.0.2**, và trong **JDK 27**; đồng thời có kế hoạch/backport cho các runtime khác được vendor hỗ trợ. **Không nên nói thay đổi chỉ ra mắt ở JDK 27.** Kiểm tra bản cập nhật đầy đủ của JDK và vendor thay vì dựa riêng vào số major 25, 26 hoặc 27.

Khi JDK/provider hỗ trợ encoding mới, default PKCS #8 xuất từ `KeyPairGenerator` đổi thành **`seed`**. Bản JDK mới **đọc được** dạng expanded cũ, nhưng JDK cũ chưa có support cho `seed` **có thể từ chối** private key được xuất từ JDK update mới. Định dạng encoding ảnh hưởng **export/import**, **không** đổi ngữ nghĩa ký/xác minh bằng key object đã nạp.

### 10.1. Thuộc tính `jdk.mldsa.pkcs8.encoding`

Trên những bản JDK **đã có cập nhật này**, có thể chọn encoding khi tạo/xuất private key:

```bash
# Chỉ khi cần tương thích với hệ thống cũ đọc expandedKey.
java -Djdk.mldsa.pkcs8.encoding=expandedKey -jar signer.jar
```

Các giá trị hợp lệ là **`seed`**, **`expandedKey`**, **`both`** (không phân biệt hoa/thường). Thuộc tính có thể là **security property** hoặc **system property**; nếu cả hai tồn tại, **system property ưu tiên**. Nếu không cấu hình, default ở những bản JDK cập nhật là `seed`.

**Không chép cờ này sang JDK 24 rồi nghĩ rằng JDK 24 hỗ trợ cả ba representation.** Với runtime cũ, property có thể không được hiểu. Khi interop cần tương thích, hãy tạo artifact từ môi trường đã hỗ trợ property hoặc dùng API trên đúng provider rồi chạy kiểm thử round-trip.

### 10.2. Dùng `KeyFactory.translateKey` khi cần re-encode

Release notes Oracle hướng dẫn dùng `KeyFactory.translateKey` để chuyển key object sang encoding đã được cấu hình, thay vì tự chỉnh các bytes DER:

```java
import java.security.KeyFactory;
import java.security.PrivateKey;

// Trên JDK update có hỗ trợ jdk.mldsa.pkcs8.encoding.
// Set property trước khi tạo/xuất key, ví dụ từ java -D...
KeyFactory factory = KeyFactory.getInstance("ML-DSA");

PrivateKey translated =
        (PrivateKey) factory.translateKey(originalPrivateKey);
byte[] pkcs8ForExport = translated.getEncoded();
```

`originalPrivateKey` là private key đã có trong method, lấy từ nguồn được phép. Cần test `pkcs8ForExport` với **runtime cũ thật** trước khi phát hành; không suy từ `getFormat().equals("PKCS#8")` rằng hai phiên bản dùng cùng ASN.1 representation.

### 10.3. Ma trận tương thích cần kiểm thử

| Phía xuất private key | Encoding mặc định/được chọn | Phía nhập private key | Rủi ro |
| --- | --- | --- | --- |
| JDK 24 / bản chưa có update encoding mới | Expanded legacy | Cùng dòng JDK | Thường tương thích |
| JDK 24 / cũ | Expanded | JDK đã có RFC 9881 update | **Thường đọc được** (backward compatibility) |
| JDK 25.0.4+, 26.0.2+ hoặc JDK 27 có update | `seed` mặc định | JDK 24 / bản cũ chưa hỗ trợ | **Có thể thất bại import** |
| JDK mới có update, property `expandedKey` | Expanded | JDK cũ tương thích | Có thể interop, **phải test** |
| Provider/HSM khác | Implementation-specific hoặc không export | Runtime/provider khác | Phải xem format/policy cụ thể |

**Đừng trộn mốc cập nhật với mọi build:** sự có mặt của thuộc tính/phần triển khai phụ thuộc **JDK update release và vendor/backport**. Nếu các bên phải chia sẻ private key (thường nên hạn chế), cần một **hợp đồng key format được version hóa** và bài thử import thực tế.

## 11. Ký và xác minh với các encoding đúng chưa đủ để bảo mật

Một attacker có thể gửi public key của chính họ kèm một chữ ký hợp lệ. `Signature.verify` vẫn trả **`true`** nếu hệ thống dùng public key **do chính attacker đưa vào**. Vì thế:

1. **Public key phải được xác thực** qua PKI/certificate, một registry tin cậy, hoặc key-pinning được kiểm soát.
2. **Issuer, keyId và tenantId** phải được kiểm tra bằng policy của server; không lấy thông tin trong payload chưa xác thực làm nguồn tin cậy để chọn quyền.
3. **Thu hồi/rotation**: lưu mapping keyId → danh tính, version, hạn hiệu lực và trạng thái bị thu hồi; tránh nhận khóa đã vô hiệu.
4. **Nội dung ký phải ràng buộc mục đích**. Một chữ ký dùng để duyệt báo cáo không được dùng lại để duyệt thanh toán nếu payload thiếu domain separation.
5. **Chống replay**: thời hạn, nonce, sequence number và lưu trạng thái replay cần được kiểm tra sau khi verify.
6. **Audit**: ghi keyId, fingerprint của public key đã xác thực và kết quả; không log private key, raw PKCS #8 hay thông điệp nhạy cảm.

Một SignedEnvelope có thể chứa:

```text
SignedEnvelope:
    version       = 1
    purpose       = "purchase-order"
    tenantId      = "tenant-A"
    keyId         = "key-2026-11"
    issuedAt      = 2026-11-29T00:00:00Z
    expiresAt     = 2026-11-29T00:05:00Z
    nonce         = <unique bytes>
    payload       = <canonical bytes>
    algorithm     = "ML-DSA-65"
    signature     = <2420/3309/4627 bytes theo parameter set>

Signature input = canonical, unambiguous serialization
                  của các trường cần ràng buộc
                  (trừ field signature itself)
```

Các trường là **mô hình minh họa**, không phải một RFC hay format wire chuẩn. Nếu xây giao thức thực tế, ưu tiên envelope/protocol đã được chuẩn hóa và đánh giá bảo mật. Dùng **length-prefix framing/canonical encoding** để không thể nhập nhằng giữa các trường, thay vì nối chuỗi bằng delimiter có thể xuất hiện trong dữ liệu.

## 12. Tránh lỗi canonicalization trong JSON, Unicode và streaming

**Đề bài thường gặp:** signer tạo JSON từ một `Map`; verifier parse rồi serialize lại. Thứ tự trường, định dạng số, escape characters hoặc Unicode normalization có thể khác:

```json
{"amount":1000,"currency":"VND"}
```

và:

```json
{"currency":"VND","amount":1000}
```

Hai object có thể có cùng ý nghĩa nghiệp vụ nhưng **dãy byte khác nhau**. Khi ký raw JSON, xác minh phải dùng **đúng bytes đã ký**, hoặc cả hai phải dùng một chuẩn **JSON Canonicalization Scheme** được chỉ định rõ trong giao thức.

### 12.1. Đối với streaming file lớn

`Signature.update(...)` có thể nhận dữ liệu từng chunk. Không nhất thiết phải đưa toàn bộ file vào RAM:

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.Signature;

static void updateFromFile(Signature signature, Path path)
        throws Exception {
    // signature đã initSign(...) hoặc initVerify(...).
    try (InputStream in = Files.newInputStream(path)) {
        byte[] buffer = new byte[8192];
        int count;
        while ((count = in.read(buffer)) != -1) {
            if (count > 0) {
                signature.update(buffer, 0, count);
            }
        }
    }
}
// Sau đó gọi signature.sign() hoặc signature.verify(sigBytes).
```

Đây là **method minh họa cần đặt trong một class**: caller phải khởi tạo đúng trạng thái của `Signature`, truyền đường dẫn hợp lệ và gọi `sign()` hoặc `verify()` sau khi update xong. Cần bảo đảm file không bị thay đổi giữa lúc kiểm tra và lúc sử dụng (**TOCTOU**), giới hạn kích thước tài liệu, và ràng buộc file name/type/version nếu giao thức yêu cầu. Không đọc file để verify rồi mở lại một đường dẫn không tin cậy để thực hiện tác vụ dựa trên kết quả đó.

### 12.2. Vì sao không tự pre-hash rồi ký như một protocol tương đương?

FIPS 204 có các biến thể và cơ chế xử lý thông điệp, nhưng:

```java
Signature signer = Signature.getInstance("ML-DSA");
signer.update(MessageDigest.getInstance("SHA-256").digest(payload));
```

**không tự động tương đương** với một biến thể pre-hash được chuẩn hóa. Nó ký một chuỗi **32-byte digest như một thông điệp khác**, với các thuộc tính domain separation và interoperability khác. Chỉ dùng tiền băm bên ngoài nếu giao thức đã chỉ định chính xác việc đó và verifier dùng cùng định nghĩa. Với `Signature.getInstance("ML-DSA")` trong ví dụ chuẩn, **ký/xác minh chính nội dung theo hợp đồng ứng dụng**, không tự thêm `SHA256withML-DSA`.

## 13. Kiến trúc xử lý lỗi an toàn cho dịch vụ

Có thể tổ chức logic theo thứ tự:

```text
HTTP / message nhận được
       │
       ├── [1] Giới hạn kích thước, xác thực cấu trúc envelope
       │
       ├── [2] Xác định policy algorithm/parameter set
       │        + trusted keyId / issuer / tenant
       │
       ├── [3] Đọc public key tin cậy (X.509/SPKI)
       │        └── sai format → REJECT
       │
       ├── [4] Tạo exact/canonical signed bytes
       │
       ├── [5] Signature.initVerify + update + verify
       │        ├── true → tiếp tục
       │        ├── false → REJECT
       │        └── malformed/error → REJECT, xử lý incident nếu cần
       │
       ├── [6] Kiểm tra expiration/nonce/replay/authz
       │        └── fail → REJECT
       │
       └── [7] Chỉ lúc này mới thực thi thao tác nhạy cảm
```

Tầng API có thể trả **cùng thông báo chung** cho yêu cầu không xác thực, nhưng log nội bộ nên có **mã lỗi không nhạy cảm** để vận hành phân biệt forged payload với sự cố KeyFactory/provider. Giới hạn tốc độ để tránh CPU exhaustion từ flood chữ ký lớn.

### 13.1. Ví dụ helper fail-closed

```java
import java.security.PublicKey;
import java.security.Signature;
import java.security.SignatureException;

static boolean isValidSignature(
        PublicKey trustedKey, byte[] payload, byte[] signatureBytes)
        throws Exception {
    // Chỉ dùng khi đã có trustedKey sau bước key validation.
    if (payload == null || signatureBytes == null) {
        return false;
    }

    Signature verifier = Signature.getInstance("ML-DSA");
    verifier.initVerify(trustedKey);
    verifier.update(payload);

    try {
        return verifier.verify(signatureBytes);
    } catch (SignatureException malformed) {
        // Trường hợp chữ ký sai định dạng: xác thực thất bại.
        // Ghi metric không chứa dữ liệu nhạy cảm nếu cần.
        return false;
    }
}
```

Helper này **không** nên nuốt `NoSuchAlgorithmException`, `InvalidKeyException` hoặc lỗi provider bất thường rồi tự động fallback sang verify “lỏng hơn”. Những exception khác được **đẩy ra** để service xử lý như lỗi cấu hình hoặc lỗi vận hành. Dùng phương thức đã tách bạch với chức năng **authenticate trusted key** và **authorize request**, không coi boolean `true` là đủ để cấp quyền.

## 14. Tương thích JDK 24–27, provider và deployment

| Vấn đề | JDK 24 | JDK 25/26/27 hoặc update mới | Điều cần làm |
| --- | --- | --- | --- |
| `Signature.getInstance("ML-DSA")` | Có từ JEP 497 | Tiếp tục hỗ trợ trong JDK có implementation | Test provider thực tế |
| `NamedParameterSpec.ML_DSA_44/65/87` | Có | Có | Khóa policy theo parameter set |
| `PublicKey.getEncoded()` | SPKI/X.509 | SPKI/X.509 | Interop và trust policy |
| `PrivateKey.getEncoded()` | PKCS #8 expanded tương đương | Bản cập nhật mới hỗ trợ RFC 9881, default seed | Test legacy reader và thuộc tính encoding |
| `KeyFactory.generatePrivate` | Đọc format được runtime đó hỗ trợ | Có thể đọc seed/expanded/both nếu update đã có | Không coi mọi build cùng major như nhau |
| `Signature.verify` | boolean/exception theo API | Semantics API tiếp tục | Fail closed ở mọi nhánh |
| Chứng chỉ/PKI hỗ trợ ML-DSA | Không tự suy từ Signature engine | Phụ thuộc provider/CA/clients/standards | Test chain validation và real peer support |
| Tối ưu SHA-3/ML-DSA | Tùy CPU/JDK build | JDK 27 tăng tốc AVX-512 cho một số workload | Benchmark theo hardware, không copy phần trăm |

**Đặc biệt:** việc tồn tại `Signature("ML-DSA")` **không chứng minh** mọi `keytool`, `jarsigner`, X.509 certificate chain, TLS handshake, HSM hoặc thư viện cũ đều đã chấp nhận ML-DSA. Từng tầng còn có thuật toán, providers, chuẩn giao thức và chính sách riêng.

JDK 24 không phải LTS. Khi phát triển mới hoặc deploy lâu dài, nên chọn runtime được vendor duy trì với bản vá bảo mật; ví dụ bài thực hành dùng JDK 24 để hiểu JEP 497, còn triển khai phải đối chiếu **update release và provider trên chính runtime được chọn**.

## 15. Bộ kiểm thử đáng có trong CI

### 15.1. Chữ ký và nội dung

1. Tạo `KeyPair` cho **ML-DSA-44/65/87**; ký rồi verify đúng thông điệp → `true`.
2. Thay **một byte** trong thông điệp đã ký → verify không được `true`.
3. Thay một byte trong chữ ký → `false` hoặc `SignatureException`, **không chấp nhận**.
4. Cắt một byte hoặc nối một byte vào chữ ký → bị từ chối.
5. Verify bằng public key khác cùng parameter set → bị từ chối.
6. Verify chữ ký với parameter set/algorithm không phù hợp → bị từ chối hoặc lỗi rõ ràng.
7. Thử cùng thông điệp nhiều lần, **không** yêu cầu signatures bit-for-bit giống nhau; mỗi chữ ký phải verify thành công.
8. Thay đổi whitespace, Unicode normalization, JSON field order ở payload → đúng theo chính sách exact bytes/canonicalization đã đặc tả.
9. Thử payload rất lớn theo streaming API và giới hạn tài nguyên.

### 15.2. Khóa và encoding

1. Round-trip **public key X.509/SPKI** bằng `X509EncodedKeySpec`, thử trên các JDK/provider đích.
2. Round-trip **private key PKCS #8** bằng `PKCS8EncodedKeySpec`, rồi ký và verify bằng public key tương ứng.
3. Sửa/giảm bytes DER → `KeyFactory` phải từ chối hoặc không tạo ra một key tin cậy.
4. Thử key thuộc OID khác (ML-KEM/RSA) → không được dùng để verify ML-DSA.
5. Thử key export từ **JDK 24**, nhập trên **JDK update mới**; ghi nhận compatibility.
6. Thử private key default **`seed`** từ **25.0.4+/26.0.2+/27** và import vào JDK 24 chưa có update → xác minh nguy cơ fail.
7. Với thuộc tính `jdk.mldsa.pkcs8.encoding=expandedKey`, thử export/translate và import trên JDK cũ; test bằng **runtime cũ thật**.
8. Với provider/HSM không exportable, bảo đảm hệ thống hoạt động mà **không** cần `getEncoded()`.
9. Kiểm tra **quyền truy cập, mã hóa khi lưu, backup/restore, rotation** và không log private bytes.

### 15.3. Hệ thống và chính sách

1. Public key được lấy từ **registry/certificate đáng tin**, không từ payload chưa được xác thực.
2. Chữ ký hợp lệ nhưng `keyId` đã revoke hoặc sai tenant → **từ chối**.
3. Chữ ký đúng nhưng `expiresAt` đã qua → **từ chối**.
4. Replay cùng nonce/messageId → **từ chối** theo chính sách.
5. Cùng payload dưới hai `purpose` khác nhau → không dùng lại chữ ký.
6. Một thư viện parse envelope sai format → fail closed, không đánh dấu thành công.
7. Provider không tồn tại hoặc runtime khác version → health check fail rõ, không fallback vô kiểm soát.
8. Quan sát p95/p99 verify time, signature/public-key sizes, throughput, CPU và heap theo workload thật.

## 16. Thực hành và câu hỏi tự đánh giá

**Bài 1 — kiểm tra dữ liệu bị sửa.** Chạy `MlDsaIntegrityDemo` trên JDK 24+, xác nhận `Original valid: true` và `Tampered valid: false`. Thử sửa một byte đầu/cuối, rồi đổi Unicode normalization.

**Bài 2 — chữ ký bị hỏng.** Lật một bit trong `signature`, cắt ngắn 1 byte và nối thêm 1 byte; với mỗi trường hợp ghi nhận `false` hay `SignatureException`, luôn thống nhất kết quả nghiệp vụ **rejected**.

**Bài 3 — thử nhầm public key.** Tạo cặp khóa ML-DSA-65 thứ hai, ký bằng key A nhưng verify với key B. Giải thích vì sao việc chỉ dùng public key do người gửi cung cấp là thiết kế không có xác thực danh tính.

**Bài 4 — KeyFactory.** Xuất public key SPKI và private key PKCS #8 từ `KeyPair`, nhập lại qua `KeyFactory`. Cố giải mã public DER bằng `PKCS8EncodedKeySpec` hoặc private DER bằng `X509EncodedKeySpec` và xử lý lỗi đúng.

**Bài 5 — parameter sets.** Thử ML-DSA-44/65/87, đo kích thước signature và so bảng FIPS 204. Giải thích vì sao `PrivateKey.getEncoded().length` có thể không bằng số raw expanded.

**Bài 6 — update compatibility.** Với JDK 24, JDK 25.0.4+/26.0.2+ và JDK 27, xác định default PKCS #8 private-key encoding; thử `jdk.mldsa.pkcs8.encoding=expandedKey` và `KeyFactory.translateKey` trên bản hỗ trợ để xuất key tương thích ngược.

**Bài 7 — verify signed JSON.** Thiết kế canonical bytes cho một `SignedEnvelope` có `version`, `purpose`, `tenantId`, `expiresAt`, `nonce` và `payload`; cố tình đổi thứ tự thuộc tính và kiểm tra hành vi.

**Bài 8 — quyết định hệ thống.** Một dịch vụ cập nhật firmware nhận ML-DSA signature hợp lệ nhưng `keyId` đã bị thu hồi. Quyết định có được cài firmware không? Những kiểm tra nào nằm **ngoài** `Signature.verify`?

**Bài 9 — lỗi production.** Dịch vụ nâng từ JDK 24 lên JDK 26.0.2, export private key theo default mới và một worker cũ không import được. Phân tích root cause, đề xuất cách giữ key protection khi tương thích và kiểm thử trước rollout.

**Bài 10 — chứng minh không cần preview.** Biên dịch chương trình bằng `javac --release 24`, chạy không có `--enable-preview`. Trình bày vì sao đây là khả năng chuẩn của JEP 497, khác với một số API preview khác được thảo luận trong module Java 24.

## 17. Tài liệu chính thức, cập nhật và phạm vi áp dụng

1. [OpenJDK JEP 497 — Quantum-Resistant Module-Lattice-Based Digital Signature Algorithm](https://openjdk.org/jeps/497): ML-DSA được tích hợp như tính năng chuẩn từ JDK 24.
2. [NIST FIPS 204 — Module-Lattice-Based Digital Signature Standard](https://csrc.nist.gov/pubs/fips/204/final): thuật toán, các bộ tham số 44/65/87, kích thước public/private keys và signatures.
3. [Oracle JDK 24 — Java Security Standard Algorithm Names](https://docs.oracle.com/en/java/javase/24/docs/specs/security/standard-names.html): tên `ML-DSA`, `ML-DSA-44/65/87`, OID và các engine JCA.
4. [Oracle JDK 24 — `Signature` API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/security/Signature.html): `initSign/initVerify/update/sign/verify`; `verify` có thể trả `false` hoặc ném `SignatureException`.
5. [Oracle JDK 24 — `NamedParameterSpec` API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/security/spec/NamedParameterSpec.html): các hằng `ML_DSA_44`, `ML_DSA_65`, `ML_DSA_87`.
6. [Oracle JDK 24 — Providers](https://docs.oracle.com/en/java/javase/24/security/oracle-providers.html): provider SUN hỗ trợ ML-DSA và mặc định key generator ML-DSA-65.
7. [Oracle JDK 25.0.4 Release Notes](https://www.oracle.com/java/technologies/javase/25-0-4-relnotes.html) và [JDK 26.0.2 Release Notes](https://www.oracle.com/java/technologies/javase/26-0-2-relnotes.html): **các bản cập nhật** chuyển private-key PKCS #8 mặc định sang `seed`, thêm thuộc tính `jdk.mldsa.pkcs8.encoding`.
8. [Oracle JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html): tiếp tục hỗ trợ `seed/expandedKey/both`, nêu hậu quả compatibility; cùng các tối ưu SHA-3 ảnh hưởng ML-DSA trên CPU AVX-512.
9. [RFC 9881 — Algorithm Identifiers for ML-DSA](https://www.rfc-editor.org/rfc/rfc9881.html): X.509/SPKI, PKCS #8, ASN.1 CHOICE private-key forms và thuật toán OIDs.
10. [Oracle JDK 24 — `KeyFactory` API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/security/KeyFactory.html), [`X509EncodedKeySpec`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/security/spec/X509EncodedKeySpec.html), [`PKCS8EncodedKeySpec`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/security/spec/PKCS8EncodedKeySpec.html): nhập/xuất khóa và xử lý lỗi định dạng.
11. [NIST — Post-Quantum Cryptography Project](https://csrc.nist.gov/projects/post-quantum-cryptography): theo dõi tiêu chuẩn mật mã hậu lượng tử và khuyến nghị chuyển đổi.

**Ghi nhớ:** Với **ML-DSA trên JDK 24+**, thay đổi **một byte thông điệp** hoặc chữ ký phải dẫn tới **không xác minh thành công**. `Signature.verify` có thể trả **`false` hoặc báo `SignatureException`**, còn DER key sai phải được phát hiện tại `KeyFactory`/khởi tạo khóa. **X.509/SPKI** thường dùng cho public key, **PKCS #8** cho private key; từ các **bản cập nhật** JDK 25.0.4/26.0.2 và JDK 27, private PKCS #8 mặc định đổi sang **`seed`**, nên cần kiểm thử tương thích ngược nếu có phần mềm cũ. Quan trọng hơn cả, chữ ký chỉ được chấp nhận khi **public key đã đáng tin, message bytes đúng, chính sách ủy quyền và chống replay đều đạt**.
