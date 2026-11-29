# Đánh giá kích thước khóa, chữ ký và yêu cầu tương thích hệ thống

## 1. Mục tiêu và trạng thái ML-DSA đến tháng 11/2026

Trong chương **Chữ ký số ML-DSA** của module `JAVA_VERSION_JAVA24`, bài này trả lời câu hỏi thực tế: **khi chuyển sang chữ ký hậu lượng tử ML-DSA, kích thước khóa và chữ ký thay đổi bao nhiêu, hệ thống cần điều chỉnh những gì, và phải kiểm tra khả năng tương thích ở đâu?**

Sau bài học, bạn có thể:

1. Tra đúng kích thước **public key, private key mở rộng và chữ ký** của `ML-DSA-44`, `ML-DSA-65`, `ML-DSA-87` theo NIST FIPS 204.
2. Phân biệt kích thước **khóa thô**, **seed bí mật 32 byte**, khóa mã hóa thành **X.509 SubjectPublicKeyInfo / PKCS#8** và chữ ký được **Base64URL** đưa vào JSON/JWS.
3. Đo kích thước thực sự bằng JCA trên JDK 24, ký và xác minh chính xác **byte sequence** của thông điệp với `Signature`.
4. Xác định tác động đến **schema, giới hạn API/header, JWT/JWS, certificate chain, keystore/HSM, message queues, firmware/update packages**.
5. Kiểm tra tương thích **security provider, định danh thuật toán, chuẩn đóng gói, tin cậy public key, khả năng xác minh** và chiến lược nâng cấp.
6. Không nhầm **JEP 497 (ML-DSA cho JCA)** với các thay đổi **ML-KEM** và **TLS 1.3 hybrid key exchange**, hoặc với việc mọi hệ sinh thái PKI/JWT đã hỗ trợ ML-DSA.

> **Trạng thái hiện hành:** **Java 24 — JEP 497** bổ sung triển khai chuẩn của **NIST FIPS 204 — ML-DSA** vào các dịch vụ JCA `KeyPairGenerator`, `KeyFactory` và `Signature` của provider **`SUN`**. Các tên `ML-DSA`, `ML-DSA-44`, `ML-DSA-65`, `ML-DSA-87` đã được mô tả trong Java Security Standard Algorithm Names. Đây là **cryptographic implementation đã được tích hợp**, **không phải preview API hoặc incubator** và không yêu cầu `--enable-preview`. ML-DSA còn được hỗ trợ trong các JDK mới, nhưng tính tương thích của **thư viện ứng dụng, certificate path, TLS, HSM, JWT/JOSE, COSE và thiết bị khách** phải kiểm tra riêng. Các tiêu chuẩn **RFC 9881 (X.509/PKIX, tháng 10/2025)** và **RFC 9964 (JOSE/COSE, tháng 5/2026)** nay đã được ban hành; không dùng các proposal/draft cũ thay cho chúng.

JDK 24 là bản non-LTS đã qua thời hạn cập nhật thông thường. Dự án thực tế nên triển khai trên JDK còn được hỗ trợ và kiểm thử với đúng vendor/build, policy và provider sẽ chạy ở production. Các nhận định về kích thước của FIPS 204 và nhu cầu tương thích là kiến thức **còn áp dụng hiện nay**.

## 2. ML-DSA làm gì và không làm gì?

**ML-DSA — Module-Lattice-Based Digital Signature Algorithm** là thuật toán chữ ký số được thiết kế để chống lại lớp tấn công lượng tử liên quan đến các thuật toán chữ ký truyền thống.

Một chữ ký số gồm:

```text
Signer (người ký)                             Verifier (người xác minh)
------------------                            --------------------------
Private key — GIỮ BÍ MẬT                       Public key đã xác thực
         |                                              ^
         v                                              |
Signature.initSign(privateKey)                 Signature.initVerify(publicKey)
         |                                              |
         v                                              |
Signature.update(message bytes)                Signature.update(message bytes)
         |                                              |
         v                                              |
signature = Signature.sign() ----------+--------> Signature.verify(signature)
                                      |
                    truyền message + signature
                    + metadata định danh khóa/thuật toán
```

Nếu `verify()` trả `true`, điều đó cho biết chữ ký khớp **thông điệp** và **public key được sử dụng**. Nó **chưa tự chứng minh public key thuộc về đúng đối tác**; cần certificate chain, key pinning hoặc cơ chế tin cậy được thiết kế riêng. Chữ ký không che nội dung thông điệp, không tự mã hóa dữ liệu, không tự ngăn replay và không tự tạo shared secret.

| Cơ chế | Để làm gì? | Java API |
|---|---|---|
| **ML-DSA / chữ ký số** | Kiểm tra toàn vẹn và nguồn gốc theo một public key đã tin cậy | `Signature`, `KeyPairGenerator`, `KeyFactory` |
| **ML-KEM / key encapsulation** | Thiết lập một shared secret | `javax.crypto.KEM` |
| **X25519 / key agreement** | Tính shared secret từ private key mỗi bên và public key phía kia | `KeyAgreement` |
| **AES-GCM / mã hóa dữ liệu** | Bảo mật payload và xác minh authentication tag bằng khóa đối xứng | `Cipher` |
| **KDF** | Derive session/traffic keys từ key material | `javax.crypto.KDF` (chuẩn từ JDK 25) hoặc các API phù hợp |

**Không dùng `KeyAgreement.getInstance("ML-DSA")` hay `Cipher.getInstance("ML-DSA")`**. Trong JDK 24, `ML-DSA` thuộc engine `Signature`.

## 3. Các thông số kích thước chuẩn của FIPS 204

FIPS 204 định nghĩa ba bộ tham số. Bảng sau dùng **byte (B)**, không phải bit.

| Parameter set | NIST security category | Public key thô | Private key *mở rộng* | Chữ ký thô |
|---|---:|---:|---:|---:|
| **ML-DSA-44** | 2 | **1.312 B** | **2.560 B** | **2.420 B** |
| **ML-DSA-65** | 3 | **1.952 B** | **4.032 B** | **3.309 B** |
| **ML-DSA-87** | 5 | **2.592 B** | **4.896 B** | **4.627 B** |

**Nguồn định lượng:** NIST FIPS 204, **Table 2 — Sizes (in bytes) of keys and signatures of ML-DSA**. RFC 9881 và RFC 9964 tái sử dụng các kích thước này trong ngữ cảnh PKIX/JOSE/COSE.

### 3.1. “44/65/87” không phải độ dài chữ ký hoặc khóa

Các hậu tố `44`, `65`, `87` là **tên parameter sets**, tương ứng các **security categories NIST 2, 3, 5**; chúng **không có nghĩa chữ ký 44, 65, 87 bit** và cũng không thể thay trực tiếp bằng “RSA 2048/3072/4096 bit”.

Độ mạnh bảo mật của chữ ký hậu lượng tử được phân loại theo mô hình NIST, không suy bằng cách so trực tiếp độ dài public key với độ dài modulus RSA.

### 3.2. Private key 32 byte hay hàng nghìn byte — đều có thể đúng

Có **hai cách biểu diễn nội dung khóa riêng** theo FIPS 204 và RFC 9881:

- **Seed bí mật `ξ`**: **32 byte**. Có thể dùng để tái tạo key pair theo thủ tục KeyGen của ML-DSA.
- **Expanded private key**: **2.560 / 4.032 / 4.896 byte** theo bộ tham số.

Sự khác biệt này **không có nghĩa seed chỉ cần bảo vệ như một giá trị nhỏ ít quan trọng**. Nếu seed bị lộ, attacker có thể dựng lại private key và giả mạo chữ ký. Seed và expanded private key cần **cùng mức độ bảo vệ**.

**Cực kỳ quan trọng khi lập sizing:** Các con số *private key* trong bảng FIPS 204 là kích thước **expanded raw private key**. **Không được khẳng định `privateKey.getEncoded().length` luôn bằng các số đó**. Java có thể xuất PKCS#8/ASN.1 chứa seed hoặc dạng khác; hardware/remote provider có thể **không cho xuất private key**, khiến `getEncoded()` trả `null`.

### 3.3. Public key thô khác `getEncoded()` và khác chứng thư X.509

Theo RFC 9881, trong một X.509 certificate, trường `SubjectPublicKeyInfo` có **`AlgorithmIdentifier` và `BIT STRING`** chứa raw ML-DSA public key:

```text
raw ML-DSA-65 public key:                1952 B
         |
         v
SubjectPublicKeyInfo (X.509 DER)
   |-- AlgorithmIdentifier / OID
   `-- BIT STRING (1952 B)
         |
         v
SPKI DER bytes > 1952 B  (phụ thuộc encoding)
         |
         v
X.509 certificate: thêm issuer, subject, validity,
extensions, chữ ký CA, và các cấu trúc khác
         |
         v
TLS certificate chain: có thể gồm nhiều certificates
```

Các byte mà `PublicKey.getEncoded()` cung cấp thường là **X.509 SPKI DER**, **không phải raw `pk` chỉ có đúng 1.952 byte**. Chứng thư ký bằng ML-DSA có **chữ ký lớn** cộng với public key, OID, ASN.1 và những extensions. Tổng kích thước chứng thư và chain **không cố định** theo FIPS 204.

Tương tự, byte array từ `PrivateKey.getEncoded()` nếu được phép xuất thường là **PKCS#8 DER**, không tương đương raw seed hoặc expanded key về mặt định dạng.

## 4. So sánh với chữ ký truyền thống và chi phí thực tế

Để cảm nhận quy mô:

| Thuật toán | Public key thô tham khảo | Chữ ký mỗi lần | Đánh giá |
|---|---:|---:|---|
| **Ed25519** | 32 B | **64 B** | Chữ ký và public key rất nhỏ, nhưng không có bảo đảm hậu lượng tử |
| **RSA-2048** | Modulus 256 B; SPKI DER thêm OID/exponent/ASN.1 | **256 B** | Chữ ký dài bằng modulus; RSA-2048 không chống tấn công lượng tử |
| **ECDSA P-256** | Point không nén thường 65 B | **thường ~70–72 B** ở dạng DER | Chữ ký DER có độ dài biến thiên; không đồng nhất với raw `r || s` 64 B |
| **ML-DSA-44** | **1.312 B** | **2.420 B** | Category 2, nhỏ nhất trong ba bộ ML-DSA |
| **ML-DSA-65** | **1.952 B** | **3.309 B** | Category 3, default của Sun JDK 24 nếu không chọn tham số |
| **ML-DSA-87** | **2.592 B** | **4.627 B** | Category 5, overhead lớn nhất trong ba bộ |

Các số Ed25519/ECDSA/RSA trong bảng chỉ để **so sánh độ lớn chữ ký**, không phải tuyên bố độ mạnh bảo mật tương đương với ba security categories NIST. Public key dạng X.509 của các thuật toán khác cũng có header/encoding overhead.

**Tác động hệ thống:** chữ ký ML-DSA có kích thước **hàng kilobyte**, thay vì vài chục hoặc vài trăm byte. Điều này có thể làm tăng:

- Băng thông của mỗi API response, request hoặc thông điệp queue có chữ ký.
- Dung lượng logs, event stores, audit trails, artifacts và database khi lưu chữ ký lâu dài.
- Kích thước các file metadata, package manifest, signed firmware/update artifacts.
- Dung lượng certificate chain hoặc signed token; chi phí truyền trên mạng di động, edge devices.
- Nhu cầu CPU, độ trễ sign/verify và cache của HSM/keystore — các mục này **không suy trực tiếp từ số byte**, cần benchmark trên provider/thiết bị đích.

## 5. Chi phí Base64URL khi đưa chữ ký vào API/JWS

Chữ ký trả từ `Signature.sign()` là **raw byte array**. Nhiều API JSON, JWT/JWS dùng **Base64URL** để đưa dữ liệu nhị phân thành chuỗi. Độ dài của chuỗi tăng khoảng **4/3**.

Với Base64URL **không padding** (như JWS Compact), số ký tự chính xác là:

| Bộ ML-DSA | Chữ ký byte | Base64URL **không padding** | Base64 tiêu chuẩn **có padding** |
|---|---:|---:|---:|
| ML-DSA-44 | 2.420 | **3.227 ký tự** | 3.228 ký tự |
| ML-DSA-65 | 3.309 | **4.412 ký tự** | 4.412 ký tự |
| ML-DSA-87 | 4.627 | **6.170 ký tự** | 6.172 ký tự |

Các giá trị là **chi phí chữ ký riêng**, chưa tính header, payload, định danh khóa và encoding khác.

Ví dụ, nếu mỗi bản ghi audit có một chữ ký **ML-DSA-65**:

```text
1 bản ghi:           3.309 B raw signature
1.000 bản ghi:   3.309.000 B raw signatures
1.000 bản ghi:   4.412.000 ký tự Base64URL không padding

Còn phải cộng payload, metadata, storage index,
container records, compression và replication.
```

Trong một **JWS Compact Serialization** theo RFC 7515 và các định danh ML-DSA của **RFC 9964**, chữ ký là phần thứ ba sau hai dấu chấm:

```text
base64url(protected header).base64url(payload).base64url(signature)
```

Vì vậy **JWS dùng ML-DSA-65 không thể có kích thước signature segment chỉ 256 hoặc 512 byte**. Nếu ứng dụng trước đây giả định `Authorization` header, cookie, URL query hoặc JWT có thể nằm trọn trong một buffer nhỏ, phải kiểm tra lại giới hạn:

- Giới hạn **HTTP header line/aggregate**, API gateway, reverse proxy, service mesh và CDN.
- Giới hạn size của **message broker** và database column (ví dụ `VARCHAR(1024)`).
- Giới hạn **embedded/IoT firmware update metadata**, MQTT/UDP packet và protocol application frames.
- Bandwidth, latency, cache key size, logging/redaction, serialization và retention.

Một thông điệp vượt Ethernet MTU phổ biến **không mặc định thất bại**: TCP/TLS có thể chia thành các segment/records. Rủi ro thật là **giới hạn của giao thức, reverse proxy, buffer và thiết bị đích**, nên phải kiểm thử với kích thước thực tế.

**Không khẳng định JWT/JWS library tự động hỗ trợ ML-DSA chỉ vì JDK 24 có `Signature("ML-DSA")`.** RFC 9964 (tháng 5/2026) quy định cách dùng ML-DSA trong **JOSE/COSE**, bao gồm key type `AKP`. Thư viện JOSE phải **thực sự triển khai thuật toán, định dạng khóa và xác minh** theo RFC này.

## 6. Chọn ML-DSA-44, 65 hay 87 như thế nào?

Không có quy tắc rằng lúc nào cũng phải chọn bộ 87. Cần cân bằng **security category bắt buộc, khả năng tương thích và chi phí hệ thống**.

| Câu hỏi | Hướng xem xét |
|---|---|
| Tiêu chuẩn/chính sách yêu cầu security category nào? | Chọn bộ tham số **thỏa yêu cầu**, không dựa chỉ vào hậu tố lớn nhất |
| Mọi verifier có hỗ trợ bộ đó không? | Xác minh JCA/provider, library, HSM, PKI chain và clients |
| Mỗi giây phải ký/xác minh bao nhiêu lần? | Benchmark **sign/s, verify/s, CPU và p95/p99** trên hạ tầng thật |
| Bao nhiêu chữ ký được lưu/truyền mỗi ngày? | Tính từ **chữ ký raw + encoding + metadata + replication** |
| Có giới hạn header, payload, thiết bị hoặc token không? | Kiểm tra **3.227/4.412/6.170 ký tự** nếu đưa chữ ký vào Base64URL không padding |
| Có phải protocol như CMS/X.509/JWS/COSE không? | Theo **RFC profile** của protocol, không tự định nghĩa encoding |
| Cần FIPS/compliance hay HSM cụ thể? | Kiểm tra **chứng nhận module và hỗ trợ vendor**, không coi FIPS 204 = FIPS 140 certification |

`KeyPairGenerator.getInstance("ML-DSA")` không chọn tham số là một nguy cơ đối với khả năng **tái lập cấu hình**. Tài liệu Oracle Java 24 ghi rõ provider `SUN` chọn **`ML-DSA-65` mặc định**, nhưng ứng dụng nên chỉ định **`NamedParameterSpec.ML_DSA_65`** hoặc parameter set mong muốn và ghi rõ trong protocol/config. Không giả định mọi provider của mọi vendor có default giống nhau.

Một dự án cần nâng cấp bảo mật lâu dài có thể thử **ML-DSA-65** làm ứng viên category 3 nếu yêu cầu cho phép, sau đó đánh giá 44 hoặc 87 theo security policy và interoperability. Đừng suy từ bảng byte rằng phương án nào có throughput tốt nhất.

## 7. Thực hành Java 24: đo đúng byte khi tạo khóa, ký và xác minh

Tạo file **`MlDsaSizing24.java`**. Mã dùng các API **chuẩn** JCA từ Java 24, không cần preview, thư viện ngoài hoặc cấu hình provider cố định.

```java
import java.nio.charset.StandardCharsets;
import java.security.KeyFactory;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.SecureRandom;
import java.security.Signature;
import java.security.spec.NamedParameterSpec;
import java.security.spec.X509EncodedKeySpec;
import java.util.Arrays;
import java.util.Base64;

public class MlDsaSizing24 {

    record Variant(
            String name,
            NamedParameterSpec params,
            int rawPublicBytes,
            int expandedPrivateBytes,
            int rawSignatureBytes) {}

    static final Variant[] VARIANTS = {
        new Variant("ML-DSA-44",
                NamedParameterSpec.ML_DSA_44, 1312, 2560, 2420),
        new Variant("ML-DSA-65",
                NamedParameterSpec.ML_DSA_65, 1952, 4032, 3309),
        new Variant("ML-DSA-87",
                NamedParameterSpec.ML_DSA_87, 2592, 4896, 4627)
    };

    static final byte[] MESSAGE =
            "release:v1|artifact-sha256:example|purpose:software-update"
                .getBytes(StandardCharsets.UTF_8);

    public static void main(String[] args) throws Exception {
        SecureRandom secureRandom = new SecureRandom();

        for (Variant variant : VARIANTS) {
            // Dùng tên family và set rõ parameters: không lệ thuộc default.
            KeyPairGenerator generator =
                    KeyPairGenerator.getInstance("ML-DSA");
            generator.initialize(variant.params(), secureRandom);
            KeyPair pair = generator.generateKeyPair();

            // Chữ ký trả về từ Signature.sign() là raw signature bytes.
            Signature signer = Signature.getInstance("ML-DSA");
            signer.initSign(pair.getPrivate(), secureRandom);
            signer.update(MESSAGE);
            byte[] signature = signer.sign();

            // Public key mà Java trả về được đóng gói X.509 SPKI.
            byte[] spkiDer = pair.getPublic().getEncoded();
            KeyFactory factory = KeyFactory.getInstance("ML-DSA");
            var importedPublic = factory.generatePublic(
                    new X509EncodedKeySpec(spkiDer));

            Signature verifier = Signature.getInstance("ML-DSA");
            verifier.initVerify(importedPublic);
            verifier.update(MESSAGE);
            boolean correct = verifier.verify(signature);

            // Thay đổi 1 byte thông điệp: chữ ký phải không còn hợp lệ.
            byte[] changed = MESSAGE.clone();
            changed[0] ^= 1;
            Signature changedVerifier = Signature.getInstance("ML-DSA");
            changedVerifier.initVerify(importedPublic);
            changedVerifier.update(changed);
            boolean acceptsChangedMessage =
                    changedVerifier.verify(signature);

            if (!correct || acceptsChangedMessage
                    || signature.length != variant.rawSignatureBytes()) {
                throw new AssertionError("Signature validation failed: "
                        + variant.name());
            }

            String encodedSignature =
                    Base64.getUrlEncoder().withoutPadding()
                            .encodeToString(signature);

            // Không in hoặc truyền PKCS#8 private key bytes.
            // Hardware provider có thể trả null (non-exportable key).
            byte[] pkcs8 = pair.getPrivate().getEncoded();
            String privateStorage =
                    pkcs8 == null ? "non-exportable"
                                  : Integer.toString(pkcs8.length);

            System.out.printf(
                    "%s: FIPS pk=%d B, expanded sk=%d B,"
                    + " sig=%d B, SPKI=%d B, PKCS8=%s,"
                    + " sig.base64url=%d chars, verify=%s%n",
                    variant.name(),
                    variant.rawPublicBytes(),
                    variant.expandedPrivateBytes(),
                    signature.length,
                    spkiDer.length,
                    privateStorage,
                    encodedSignature.length(),
                    correct);

            if (pkcs8 != null) {
                Arrays.fill(pkcs8, (byte) 0);
            }
            Arrays.fill(changed, (byte) 0);
            // Chữ ký và public key không phải secret;
            // ví dụ không xuất giá trị binary vào log.
        }
    }
}
```

### Biên dịch và chạy

Trên **JDK 24 có provider hỗ trợ ML-DSA**:

```bash
java --version
javac --version

javac MlDsaSizing24.java
java MlDsaSizing24
```

`NamedParameterSpec.ML_DSA_44`, `ML_DSA_65`, `ML_DSA_87` đều có từ **JDK 24**. Không cần `--enable-preview`, `--add-modules` hoặc một library khác khi dùng full JDK 24 có provider chuẩn.

**Kết quả xác định theo FIPS 204**, không phụ thuộc chữ ký ngẫu nhiên sinh ra trong mỗi lượt:

| Parameter set | `sig` (byte) | `sig.base64url` (ký tự) | `verify` |
|---|---:|---:|---|
| ML-DSA-44 | **2.420** | **3.227** | `true` |
| ML-DSA-65 | **3.309** | **4.412** | `true` |
| ML-DSA-87 | **4.627** | **6.170** | `true` |

Các số **`SPKI` và `PKCS8` thực tế không được giả định cố định từ bảng FIPS 204**; chúng phụ thuộc encoding/provider. Ví dụ in **độ dài** của mã hóa private key, **không in byte khóa**. Với provider phần cứng non-exportable, thay vì chiều dài có thể hiện `non-exportable`.

### Những điều phép thử này xác nhận

1. Bộ tham số đã thực sự tạo chữ ký có kích thước phù hợp FIPS 204.
2. Có thể **export/import public key dạng X.509 SPKI** qua `KeyFactory` theo provider trong thử nghiệm.
3. Verifier nhận đúng byte của thông điệp trả `true`; thay thông điệp trả `false`.
4. Base64URL làm chữ ký tăng kích thước theo quy tắc encoding.
5. Không thể dựa vào `getEncoded()` của private key để khẳng định “khóa riêng ML-DSA phải dài 4.032 byte”.

**Những điều phép thử KHÔNG xác nhận:** chứng thư do CA phát hành, chuỗi tin cậy X.509, hỗ trợ PKCS#11/HSM, TLS handshake, JWT library, cross-language interoperablity hoặc mức độ bảo vệ private key. Chúng cần các bài kiểm thử tích hợp riêng.

## 8. Thông điệp ký phải có đúng định dạng và ngữ cảnh

**Signature ký lên một dãy byte**, không ký lên “ý nghĩa” trừu tượng của một JSON object hoặc Java record. Ví dụ:

```text
{"amount":100,"currency":"VND"}
{"currency":"VND","amount":100}
```

Hai chuỗi trên có thể biểu diễn dữ liệu cùng ý nghĩa trong một ứng dụng, nhưng **byte khác nhau**; nếu signer ký chuỗi thứ nhất và verifier xác minh chuỗi thứ hai, chữ ký **không hợp lệ**.

Với JSON, cần có định dạng serialization/canonicalization được giao thức quy định hoặc ký đúng raw bytes đã truyền. Nếu dùng JWS, follow RFC 7515 và **RFC 9964**: protected header, thuật toán, key type và payload encoding đã có quy tắc; **không tự phát minh canonicalization** rồi giả định hai ngôn ngữ tương thích.

### Không tự biến HashML-DSA thành ML-DSA bằng cách ký SHA-256(message)

FIPS 204 có **ML-DSA “pure”** và chế độ **HashML-DSA** với quy trình định danh riêng. Nếu ứng dụng chạy:

```java
byte[] digest = java.security.MessageDigest
        .getInstance("SHA-256").digest(message);
signer.update(digest);
byte[] signature = signer.sign();
```

thì chữ ký được tạo cho **32 byte digest**, **không tự động tương đương** với lời gọi chuẩn HashML-DSA hoặc chữ ký pure trên `message`. Bên kiểm tra phải đồng ý chính xác dữ liệu được ký, và profile giao thức phải chấp nhận cách đó.

Đối với **PKIX/X.509**, **RFC 9881 quy định pure ML-DSA và không cho dùng HashML-DSA trong chứng thư/CRL theo profile ấy**. Đừng chọn một biến thể pre-hash không được profile hỗ trợ để giảm chi phí streaming.

### Phân tách mục đích sử dụng

Nếu cùng khóa ký **phần mềm cập nhật**, **biên nhận thanh toán** và **API token**, signer/verifier cần ràng buộc rõ **purpose, version, issuer, recipient, timestamp/expiry, key id và message type** để tránh một chữ ký hợp lệ của ngữ cảnh A được phát lại trong B.

Việc đưa các trường vào bản tin **chưa đủ nếu chúng không nằm trong phần bytes được ký** hoặc không được ràng buộc trong protected metadata. Tránh “alg=none”, algorithm substitution và cho client tùy chọn thuật toán nằm ngoài danh sách được policy tin cậy.

## 9. Tương thích public key, private key và provider

### Những lớp giao diện khác nhau

| Lớp | Mục tiêu tương thích | Điều phải xác minh |
|---|---|---|
| **FIPS 204 raw** | Độ dài và encoding toán học của ML-DSA | Bộ tham số 44/65/87, raw pk/sk/signature, test vectors |
| **JCA `Signature`** | Engine ký/xác minh của Java | `Signature.getInstance("ML-DSA")` và key tương ứng |
| **JCA `KeyPairGenerator` / `KeyFactory`** | Sinh và parse khóa | `NamedParameterSpec`, X.509 SPKI, PKCS#8, provider |
| **PKIX X.509 (RFC 9881)** | Khóa/chữ ký trong certificate/CRL | OID, `AlgorithmIdentifier` parameters, DER, certificate path |
| **JOSE/COSE (RFC 9964)** | JWS/JWK/COSE keys và chữ ký | `alg`, key type `AKP`, Base64URL, CBOR, library support |
| **Keystore/HSM/PKCS#11** | Lưu khóa và thao tác ký non-exportable | Vendor firmware, provider service, key import/export, policy |
| **TLS/certificate ecosystem** | Xác minh chain và handshake thực | JSSE, CA, browsers, proxies, TLS certificate signature schemes |
| **Storage/queue/protocol** | Truyền, lưu và index signed objects | Max lengths, pagination, fragmentation, records, retention |

**`Signature.getInstance("ML-DSA")` chạy thành công không chứng minh X.509/TLS/JWT/HSM trong hệ thống đã hỗ trợ.** Hãy kiểm tra từng tầng và phiên bản cụ thể.

### `KeyFactory` và chuyện đóng gói

Java có API tạo public key từ **X.509 SPKI**:

```java
KeyFactory factory = KeyFactory.getInstance("ML-DSA");
PublicKey publicKey = factory.generatePublic(
        new X509EncodedKeySpec(encodedSpki));
```

Đoạn trên cần imports `java.security.KeyFactory`, `java.security.PublicKey` và `java.security.spec.X509EncodedKeySpec`. Nếu muốn nhập private key từ PKCS#8, Java cung cấp `PKCS8EncodedKeySpec`, nhưng **không đồng nghĩa mọi HSM/provider cho phép xuất hoặc nhập seed/private key**. Không đưa khóa riêng vào telemetry, error reports, logs, test snapshots hoặc môi trường kiểm thử không được kiểm soát.

Việc parse public key thành công **không chứng minh đã xác thực chủ sở hữu khóa**. Muốn tin chữ ký, cần kiểm tra khóa trong trust store, certificate chain hoặc một kênh phân phối khóa đã xác thực.

### Thuật toán và provider

Oracle JDK 24 tích hợp `ML-DSA` qua provider **`SUN`**, không phải mặc định “một thuật toán của mọi provider”. Không nên khóa provider trong mã khi không có lý do tương thích, ví dụ `Signature.getInstance("ML-DSA", "SUN")` có thể làm ứng dụng không dùng được nhà cung cấp/HSM khác.

Một cách kiểm tra hỗ trợ cơ bản:

```java
import java.security.Provider;
import java.security.Security;

for (Provider provider : Security.getProviders()) {
    Provider.Service s = provider.getService("Signature", "ML-DSA");
    if (s != null) {
        System.out.println(provider.getName() + " supports ML-DSA Signature");
    }
}
```

Đây là đoạn minh họa **đặt trong một method**. Nó chỉ cho thấy provider có khai báo service, **chưa chứng minh có thể thực hiện sign/verify với mọi định dạng khóa và HSM slot**. Hãy kiểm tra bằng thao tác thực, test keys và provider settings tại nơi triển khai.

## 10. Yêu cầu tương thích cho chứng thư, TLS và hệ thống ký số

### X.509/PKIX đã có chuẩn hiện hành, nhưng hạ tầng còn phải triển khai

**RFC 9881 (tháng 10/2025)** chuẩn hóa định danh ML-DSA cho **certificates và CRLs**:

- `id-ml-dsa-44`: OID `2.16.840.1.101.3.4.3.17`.
- `id-ml-dsa-65`: OID `2.16.840.1.101.3.4.3.18`.
- `id-ml-dsa-87`: OID `2.16.840.1.101.3.4.3.19`.

Theo RFC 9881, `AlgorithmIdentifier` của ML-DSA theo profile **không mang parameters ASN.1 tùy ý**. Trong `keyUsage`, khóa ML-DSA dành cho chữ ký (`digitalSignature`, `contentCommitment/nonRepudiation`, `keyCertSign`, `cRLSign`) và **không dành cho `keyEncipherment`, `dataEncipherment` hoặc `keyAgreement`**.

Một chứng thư X.509 cần kiểm tra **trên từng bên sử dụng**:

1. CA hỗ trợ tạo/chứng thực ML-DSA theo đúng OID/DER và policy.
2. Trust store và path validator của verifier có thể đọc, kiểm tra các thuật toán chữ ký ML-DSA trong chain.
3. Các giới hạn size của TLS handshake, mTLS, proxy, CDN, smart card, OCSP/CRL, HSM và certificate management system vẫn cho phép.
4. Policy chuyển đổi thuật toán, `keyUsage`, `extendedKeyUsage`, validity, revocation và key rollover được kiểm thử.
5. Các lớp non-Java như browser, mobile clients, load balancers, VPN/proxies cũng hỗ trợ, không chỉ backend Java.

### ML-DSA khác hybrid ML-KEM trong TLS

**JDK 27 — JEP 527** bổ sung **hybrid key exchange ML-KEM + ECDHE** cho **TLS 1.3**, chẳng hạn nhóm `X25519MLKEM768` khi cả hai peers hỗ trợ. Đây là **key establishment**, **không phải chữ ký ML-DSA**.

Vì vậy, ứng dụng chạy JDK 27 có thể dùng hybrid ML-KEM trong TLS nhưng **chứng thư TLS vẫn ký bằng một thuật toán khác**, tùy hỗ trợ của các bên và policy. Không suy từ JEP 527 rằng toàn bộ certificate chain, CertificateVerify và mọi client đã hỗ trợ chữ ký ML-DSA.

### JOSE/COSE ngày nay có RFC 9964

**RFC 9964 (tháng 5/2026)** định nghĩa cách dùng ML-DSA trong **JOSE** và **COSE** với **AKP** và định danh các thuật toán ML-DSA-44/65/87. Đây là cơ sở tương thích **hiện hành** thay vì các drafts. Nhưng bản RFC được công bố **không tự nâng cấp thư viện Java JWT, API gateway hay SDK của đối tác**.

Nếu dùng JWS/JWT/COSE, cần test:

- Tên algorithm/parameter set được serialize đúng, key type `AKP`, `kid` và rules của standard.
- Signature segment giữ nguyên byte qua JSON/Base64URL/CBOR, không được cắt bớt.
- Thư viện ký của service A và thư viện xác minh của service B **thực sự đồng ý** về format.
- Từng middleware xử lý header/token đủ lớn; reject vô lý nếu size vượt limit cần được cập nhật có kiểm soát.
- Trust store/allow-list buộc public key của **đúng issuer** và algorithm được phép; không chấp nhận key do request tự cung cấp mà chưa xác thực.

## 11. Kế hoạch nâng cấp hệ thống có nhiều clients

Không nên đổi tất cả chữ ký sang ML-DSA chỉ trong một deploy khi các bên có release cadence khác nhau. Một trình tự thực tế:

```text
Kiểm kê thuật toán/signature đang dùng
                  |
                  v
Rà security category và protocol/RFC đích
                  |
                  v
Đo byte: raw key, SPKI, PKCS#8, signature, JWS, certificate chain
                  |
                  v
Kiểm tra provider/HSM/PKI/JWT SDK/clients và limits
                  |
                  v
Ký thử trong môi trường kiểm thử bằng khóa thử
                  |
                  v
Cross-provider + cross-language + tamper/replay + cert-chain tests
                  |
                  v
Canary / dual verification / policy-based key rotation
                  |
                  v
Theo dõi lỗi, chi phí và compatibility; có rollback plan
```

### Giai đoạn 1: inventory và thiết kế dữ liệu

Ghi rõ:

- Những nơi tạo/kiểm tra chữ ký: JWT, webhook, software artifacts, audit, PDF, certificates, firmware, messaging, backups.
- Public key lấy ở đâu, ai xác thực, cách xác định `kid`, thời hạn key và certificate chain.
- Raw signature được nhúng ở đâu; có cột `VARCHAR(1024)`, Redis key, 2 KB buffer, HTTP header 4–8 KB, hay kích thước bản tin bị cố định không?
- Private key được quản lý bởi **software JCA, PKCS#12, cloud KMS, HSM/PKCS#11**, khả năng dùng ML-DSA và import/export.
- Tỷ lệ yêu cầu có chữ ký, thông lượng đỉnh, điều kiện phân phối offline và yêu cầu audit/retention.

### Giai đoạn 2: thử tương thích kỹ thuật

- Trên **JDK 24**, xác minh chữ ký ML-DSA bằng API JCA. Trên JDK còn được hỗ trợ để chạy production, lặp lại với cùng test vectors và security provider thực tế.
- Với hệ thống lai, kiểm tra **Ed25519/RSA/ECDSA cũ và ML-DSA mới** theo **policy**. Không hạ cấp im lặng khi đối tác từ chối ML-DSA; downgrade phải là hành vi được cho phép và quan sát.
- Nếu cần công khai nhiều keys trong thời gian chuyển đổi, dùng version/key id tường minh, hỗ trợ nhiều verifier có kiểm soát và ngừng tin khóa cũ theo kế hoạch.
- Nếu hệ thống cần chứng thư, thử **certificate chain thật**, không chỉ `Signature.verify` với public key được copy trực tiếp từ signer.
- Nếu dùng JWS/COSE, thử **tập công cụ độc lập** và RFC 9964; các thư viện không nhận `AKP` có thể cần nâng cấp.

### Giai đoạn 3: capacity, bảo mật và rollback

| Yếu tố | Cách đo/tiêu chí |
|---|---|
| **Băng thông** | Bytes mỗi request và tổng bytes/s tăng bởi chữ ký/khóa/chứng thư |
| **Database/queue** | Record size, index/schema limits, retention, replication, compaction |
| **CPU** | Sign/s, verify/s, latency p95/p99, số cores và HSM slot limits |
| **Memory** | Peak heap, buffer allocations, native provider memory, HSM sessions |
| **PKI/TLS** | Certificate chain length, client acceptance, handshake size, failures |
| **Identity/authentication** | Đúng issuer, trust chain, key pinning, revocation, policy |
| **Availability** | Các client cũ thất bại ở đâu, tỷ lệ request reject, cách rollback |
| **Compliance** | FIPS 204 algorithm, validation của module, key custody, audit evidence |

Một bản JDK có thuật toán **theo FIPS 204** **không tự chứng minh JDK hoặc cryptographic module có chứng nhận FIPS 140**. Nếu sản phẩm yêu cầu FIPS-mode/HSM/CMVP, phải đối chiếu **certificate/validation thực tế** và cấu hình phù hợp; không tuyên bố đạt chỉ dựa trên API.

## 12. Performance: kích thước và tốc độ là hai trục độc lập

Không thể lấy chữ ký dài 4.627 byte suy ra thời gian verify nhất định. Tốc độ còn phụ thuộc:

- Nền tảng x86-64/ARM64, CPU instructions, JIT và provider.
- Bộ tham số ML-DSA-44/65/87.
- Kích thước thông điệp, cách streaming/hashing và cấp phát buffer.
- HSM/cloud KMS network latency, rate limits, session pooling và policy.
- Số lần verify trên mỗi request, certificate chain length, batch size và caching.

Đánh giá đúng nên theo hai bước:

**Bước 1 — correctness & interoperability:** ký/xác minh các payload và chứng thư với hai implementation độc lập, chạy thử các lỗi signature/parameter/key-id/encoding. **Bước 2 — benchmark:** cố định CPU/JDK/provider và input, có warm-up, lặp nhiều lần, dùng JMH cho microbenchmark khi phù hợp và đo throughput ứng dụng thực. Không đưa số phần trăm “ML-DSA chậm hơn RSA” nếu thiếu môi trường và phép đo.

Đối với các payload lớn, cập nhật dữ liệu thành nhiều phần bằng `Signature.update(byte[])`, `Signature.update(ByteBuffer)` hoặc streaming có kiểm soát. Nhưng phải ký **đúng toàn bộ bytes của thông điệp** theo profile. Không tự chuyển thành HashML-DSA rồi mong verifier pure ML-DSA chấp nhận.

## 13. Xử lý lỗi và các hiểu lầm thường gặp

| Nhầm lẫn hoặc lỗi | Phân tích đúng | Hướng khắc phục |
|---|---|---|
| “ML-DSA-65 có khóa 65 byte.” | `65` là tên bộ tham số; public key thô 1.952 byte | Dùng bảng FIPS 204, không đoán từ hậu tố |
| “ML-DSA private key luôn 4.032 byte.” | Đó là **expanded raw key** của ML-DSA-65, seed có thể 32 byte | Phân biệt seed/expanded/PKCS#8/HSM handle |
| “`getEncoded()` của public key có đúng 1.952 byte.” | Thường là X.509 SPKI DER thêm ASN.1/OID | Đo encoding thực, không trộn raw/SPKI |
| “Chữ ký ML-DSA trong JWT chỉ dài 3.309 ký tự.” | ML-DSA-65 **3.309 byte** tương đương **4.412 ký tự** Base64URL không padding | Nâng giới hạn token/header/DB phù hợp |
| “Dùng `-XX:+UseZGC` hoặc ML-KEM sẽ có ML-DSA.” | GC và KEM khác chữ ký số | Dùng `Signature.getInstance("ML-DSA")` |
| “JDK 24 ML-DSA là preview.” | JEP 497 là triển khai chuẩn JCA, không cần preview | Không thêm `--enable-preview` vô cớ |
| `NoSuchAlgorithmException: ML-DSA` | JDK/provider thiếu service, cấu hình JCA khác, image tùy biến hoặc JDK quá cũ | Kiểm tra `java --version`, provider services và runtime image |
| `InvalidKeyException`/`InvalidKeySpecException` | Sai parameter set/algorithm, encoding/provider không tương thích | Đồng bộ `ML-DSA-44/65/87`, dùng X.509/PKCS#8 đúng chuẩn |
| “`verify` true xác minh người gửi là Bob.” | Chỉ xác minh theo **public key đã cung cấp**, không xác thực nguồn gốc khóa | Tin cậy certificate chain hoặc pinned key của Bob |
| “Hash SHA-256 trước rồi `Signature("ML-DSA")` là HashML-DSA.” | Hai chế độ có semantics khác nhau | Theo FIPS 204 và profile; RFC 9881 dùng pure ML-DSA |
| “ML-DSA thay thế ML-KEM.” | Chữ ký và key encapsulation có mục tiêu khác nhau | Dùng đúng primitive và protocol |
| “RFC 9881/9964 có nghĩa mọi browser/JWT lib đã hỗ trợ.” | Công bố RFC không tự cập nhật client/hạ tầng | Test từng thư viện, provider và hệ điều hành |
| “`Signature.sign()` phải sinh cùng bytes mỗi lần.” | ML-DSA cho phép cơ chế signing có randomness/hedging; không nên dựa vào chữ ký lặp | So bằng `verify`, không so hai chữ ký byte-for-byte |
| “Dùng mã từ Dilithium pre-standard là tương thích FIPS 204.” | **ML-DSA và Dilithium trước chuẩn không mặc nhiên tương thích** | Dùng định danh, vector kiểm thử và encoding FIPS 204 |
| “FIPS 204 trong JDK nghĩa là FIPS 140 certified.” | Chuẩn thuật toán khác chứng nhận cryptographic module | Kiểm tra CMVP/FIPS validation thực tế |
| “Cần chọn 87 vì chữ ký càng dài càng mạnh cho mọi trường hợp.” | Phải theo security policy và hỗ trợ hệ thống; 87 đắt băng thông hơn | Đối chiếu category/capacity và benchmark |
| “Không có `getEncoded()` từ HSM là lỗi ML-DSA.” | Non-exportable private key có thể **không** trả bytes | Thiết kế signing service làm việc qua key handle |
| “TLS hybrid ML-KEM JDK 27 đồng nghĩa chữ ký TLS đã là ML-DSA.” | Hybrid KEM là **key exchange**, không tự bật ML-DSA certificate signatures | Test TLS certificate chain/CertificateVerify riêng |

## 14. Bài tập và tiêu chí kiểm tra

### Bài tập

1. Từ FIPS 204, tính kích thước public key, expanded private key và signature cho cả ba bộ tham số. Vì sao **32-byte private seed** không mâu thuẫn với bảng FIPS?
2. Chạy `MlDsaSizing24` trên JDK 24; ghi **signature bytes, SPKI DER bytes, PKCS#8 length (hoặc non-exportable) và Base64URL length**. Đối chiếu những con số nào **cố định theo FIPS** và những con số nào phụ thuộc provider.
3. Chọn ML-DSA-65: mỗi ngày cần lưu 1 triệu chữ ký, không nén, không tính payload. Tính raw storage khoảng **3,309 GB theo hệ thập phân** (3.309.000.000 byte) và chuỗi Base64URL không padding khoảng **4,412 tỷ ký tự**. Sẽ phát sinh thêm chi phí nào?
4. Giả sử hai segment Base64URL của protected header và payload dài tổng cộng 600 ký tự, signature là ML-DSA-87. JWS Compact dài khoảng **6.772 ký tự, bao gồm hai dấu chấm phân tách** (600 + 6.170 + 2). Một API gateway giới hạn header tổng 4 KiB có phù hợp không?
5. So sánh `ML-DSA-65` và Ed25519 về độ dài chữ ký trong một message queue giới hạn 2 KiB. Tại sao thông điệp chứa một chữ ký ML-DSA-65 có thể vượt giới hạn ngay cả khi payload rỗng?
6. Thử thay một byte của message trong `MlDsaSizing24` và quan sát `verify()` là `false`. Nếu thay public key bằng một keypair khác, điều gì xảy ra?
7. Thiết kế một record JSON minh họa có `version`, `alg`, `kid`, `payload`, `signature`; nếu muốn tuân thủ JWS, tại sao không tự serialize record đó mà phải dùng RFC 7515 + RFC 9964?
8. Đối chiếu X.509 certificate profile RFC 9881: các OID ML-DSA-44/65/87, `keyUsage` và vì sao `HashML-DSA` không được dùng trong PKIX profile ấy.
9. Lập compatibility matrix cho ba backend Java, một mobile SDK cũ và một HSM: provider, algorithm, key format, PKIX, JWT, signature size limits, error handling và rollback.
10. Thiết kế bài thử hệ thống với **1.000 verification/s**, p99 và giới hạn RAM/băng thông. Chỉ chốt bộ tham số sau khi đo provider và workload thực tế.

### Checklist hoàn thành

- [ ] Biết ML-DSA là **digital signature**, không phải KEM, mã hóa dữ liệu hoặc key agreement.
- [ ] Nắm bảng FIPS 204: chữ ký **2.420 / 3.309 / 4.627 byte**.
- [ ] Biết public key thô **1.312 / 1.952 / 2.592 byte** và expanded private key **2.560 / 4.032 / 4.896 byte**.
- [ ] Phân biệt expanded private key với seed **32 byte**, PKCS#8 và non-exportable HSM key.
- [ ] Không lấy raw public key size làm độ dài `getEncoded()` dạng X.509 SPKI.
- [ ] Tính được Base64URL không padding: **3.227 / 4.412 / 6.170 ký tự**.
- [ ] Chạy được `KeyPairGenerator`, `Signature`, `KeyFactory` và biết `NamedParameterSpec.ML_DSA_44/65/87` có từ Java 24.
- [ ] Hiểu `ML-DSA-65` là default của `SUN` khi không initialize rõ, nhưng **nên chọn tường minh**.
- [ ] Xác minh đúng thông điệp bytes, có trust binding cho public key, chống replay/downgrade khi protocol yêu cầu.
- [ ] Không nhầm pure ML-DSA với HashML-DSA.
- [ ] Biết **RFC 9881** cho PKIX và **RFC 9964** cho JOSE/COSE đã được ban hành.
- [ ] Không giả định ML-DSA API đồng nghĩa HSM, X.509 path validation, JWT hoặc TLS tự tương thích.
- [ ] Có kế hoạch benchmark, nâng schema/limits, security audit, key rotation và rollback.
- [ ] Ưu tiên JDK còn được hỗ trợ; phân biệt **JEP 497** với **ML-KEM JEP 496/TLS hybrid JEP 527**.

## Tài liệu chính thức và còn hiệu lực

1. [NIST FIPS 204 — Module-Lattice-Based Digital Signature Standard](https://csrc.nist.gov/pubs/fips/204/final) — **Table 2**, kích thước và security categories.
2. [Bản PDF FIPS 204 của NIST](https://nvlpubs.nist.gov/nistpubs/fips/NIST.FIPS.204.pdf) — phần 4, trang 16, bảng kích thước raw keys/signatures và seed 32 byte.
3. [OpenJDK — JEP 497: Quantum-Resistant Module-Lattice-Based Digital Signature Algorithm](https://openjdk.org/jeps/497) — ML-DSA chuẩn hóa trong Java 24.
4. [Inside Java — JDK 24 Security Enhancements](https://inside.java/2025/04/08/jdk24-security-enhancements/) — các API `KeyPairGenerator`, `KeyFactory`, `Signature`, ba parameter sets.
5. [Oracle Java 24 — JDK Providers Documentation](https://docs.oracle.com/en/java/javase/24/security/oracle-providers.html) — provider `SUN`, default ML-DSA-65 và standard services.
6. [Oracle Java 24 — Security Standard Algorithm Names](https://docs.oracle.com/en/java/javase/24/docs/specs/security/standard-names.html) — algorithm identifiers và các tên bộ tham số.
7. [Oracle Java 24 — NamedParameterSpec](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/security/spec/NamedParameterSpec.html) — hằng số `ML_DSA_44`, `ML_DSA_65`, `ML_DSA_87`.
8. [Oracle Java 24 — Signature](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/security/Signature.html) — ký và xác minh đúng message bytes.
9. [RFC 9881 — ML-DSA in Internet X.509 PKIX](https://www.rfc-editor.org/rfc/rfc9881.html) — OIDs, public/private encoding, keyUsage, pure ML-DSA và PKIX.
10. [RFC 9964 — ML-DSA for JOSE and COSE](https://www.rfc-editor.org/rfc/rfc9964.html) — key type `AKP`, signature/keys, algorithm names và encoding.
11. [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515.html) — cấu trúc JWS Compact Serialization và Base64URL.
12. [Oracle Java 27 — Security Standard Algorithm Names](https://docs.oracle.com/en/java/javase/27/docs/specs/security/standard-names.html) — đối chiếu ML-DSA trên JDK mới.
13. [Oracle Java 27 — JSSE Reference Guide](https://docs.oracle.com/en/java/javase/27/security/java-secure-socket-extension-jsse-reference-guide.html) — TLS với cryptographic providers và negotiated groups.
14. [OpenJDK — JEP 527: Post-Quantum Hybrid Key Exchange for TLS 1.3](https://openjdk.org/jeps/527) — **hybrid KEM** trên Java 27, không phải ML-DSA signature.
