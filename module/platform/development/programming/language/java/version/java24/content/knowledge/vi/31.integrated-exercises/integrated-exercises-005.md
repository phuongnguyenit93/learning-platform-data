# Thử nghiệm KDF, ML-KEM và ML-DSA bằng dữ liệu mẫu cùng phép kiểm tra kết quả

> **Chương: Thực hành tổng hợp Java 24.** Bài lab kết hợp **HKDF (Key Derivation Function)**, **ML-KEM (Module-Lattice-Based Key-Encapsulation Mechanism)** và **ML-DSA (Module-Lattice-Based Digital Signature Algorithm)** trong một chương trình Java: tạo khóa, sinh và khôi phục shared secret, dẫn xuất khóa AES, ký/xác minh thông điệp, mã hóa AEAD, thử thay đổi dữ liệu và đối chiếu một **known-answer test vector chính thức của RFC 5869**. Mục tiêu là hiểu đúng **đầu vào/đầu ra, hành vi API, kết quả kiểm tra và giới hạn bảo mật**, không phải tự xây một giao thức truyền thông production từ vài lời gọi crypto.

**Quan trọng về phiên bản:** trong **JDK 24 (03/2025)**, **JEP 478 — KDF API** là **preview** và phải bật `--enable-preview` ở **cả compiler và runtime**; **JEP 496 — ML-KEM** và **JEP 497 — ML-DSA** là **các triển khai chuẩn của JCA/JCE** cho FIPS 203/204, không phải preview. **JDK 25 (09/2025)** đã **final KDF API bằng JEP 510, không thay đổi API**, nên chương trình này cũng phù hợp cho JDK 25+ khi **biên dịch lại bằng release tương ứng mà không cần preview flag**. Tính đến **29/11/2026**, Java 24 là bản non-LTS đã qua vòng cập nhật thông thường; để triển khai lâu dài hãy chọn JDK/vendor còn nhận bản vá, ví dụ **JDK 25 LTS**. Điều kiện preview được nêu ở đây dành riêng cho **lab đúng Java 24**, không phải khuyến nghị giữ preview trong sản phẩm mới.

## 1. Mục tiêu học tập và đầu ra kiểm chứng

Sau bài thực hành, người đọc có thể:

1. Phân biệt **KEM**, **KDF** và **digital signature**: ba loại primitive có mục đích khác nhau.
2. Biết cách gọi `KDF.getInstance("HKDF-SHA256")`, `HKDFParameterSpec`, `KEM.getInstance("ML-KEM")` và `Signature.getInstance("ML-DSA")`.
3. Đối chiếu HKDF với một **bộ dữ liệu chính xác có expected output cố định**, thay vì chỉ in “không có exception”.
4. Xác minh sender/receiver sinh ra **cùng secret** sau encapsulate/decapsulate bằng đúng cặp khóa.
5. Kiểm tra **ciphertext encapsulation ML-KEM-768 dài 1.088 byte** và **shared secret 32 byte**; không nhầm ciphertext với secret.
6. Ký một **transcript có đóng khung rõ ràng** bằng ML-DSA-65 và xác nhận chữ ký **hợp lệ trên nguyên bản, bị từ chối khi sửa một byte**.
7. Dùng HKDF dẫn xuất key cho **AES-256-GCM**, mã hóa thông điệp mẫu và kiểm tra tag thất bại khi ciphertext bị sửa.
8. Nêu được các phần bài tập **chưa cung cấp**: xác thực nguồn public key, replay protection, protocol negotiation, nonce policy toàn hệ thống, hybrid key exchange và chứng nhận compliance.

### Yêu cầu hoàn thành

| Bài kiểm tra | Giá trị được mong đợi | Không được làm |
| --- | --- | --- |
| **HKDF RFC 5869 / Test Case 1** | 42 byte trùng **OKM expected** | Chỉ in một chuỗi hex ngẫu nhiên rồi gọi là PASS |
| **ML-KEM-768** | Encapsulation ciphertext **1.088 byte**; secret **32 byte**; hai bên khớp | Gửi `SecretKey.getEncoded()` qua mạng |
| **ML-KEM invalid size** | `DecapsulateException` khi cắt ngắn ciphertext | Coi ciphertext đúng độ dài là đã xác thực |
| **ML-DSA-65** | `verify(original, signature) == true` | So chữ ký của hai lần ký phải giống nhau |
| **ML-DSA tamper** | `verify(modified, originalSignature) == false` | Chấp nhận thông điệp đã bị thay đổi |
| **HKDF → AES-GCM** | Giải mã đúng plaintext, tag kiểm tra hợp lệ | Dùng cùng nonce với cùng key cho nhiều thông điệp |
| **AES-GCM tamper** | `AEADBadTagException`, không trả plaintext | Bắt exception rồi tiếp tục dùng plaintext |
| **Nhật ký** | Chỉ in status, kích thước, provider name | In private key, shared secret hoặc AES key |

## 2. Sơ đồ kết hợp các primitive

Ba thuật toán nối với nhau theo luồng:

```mermaid
sequenceDiagram
    participant R as Receiver
    participant S as Sender
    R->>R: Tạo ML-KEM-768 key pair (pkR, skR)
    S->>S: Tạo ML-DSA-65 key pair (pkS, skS)
    R-->>S: pkR qua kênh có xác thực
    S->>S: ML-KEM.encapsulate(pkR) -> ct, K
    S->>S: HKDF(K, salt, info) -> AES key
    S->>S: AES-GCM encrypt + AAD -> encryptedData
    S->>S: ML-DSA.sign(skS, transcript) -> signature
    S-->>R: ct, salt, nonce, encryptedData, signature
    R->>R: ML-DSA.verify(pkS, transcript)
    R->>R: ML-KEM.decapsulate(skR, ct) -> K'
    R->>R: HKDF(K', salt, info) -> AES key'
    R->>R: AES-GCM decrypt + verify tag
    Note over S,R: pkS phải được receiver xác thực từ trước
```

**Giải thích ranh giới tin cậy:**

- **Public key ML-KEM** được sender sử dụng để tạo encapsulation. Sender phải **xác thực** public key đó; nếu dùng public key do attacker thay vào, một round-trip vẫn có thể thành công với **sai peer**.
- **ML-KEM ciphertext `ct`** là dữ liệu công khai để truyền. **KEM shared secret `K`** được giữ bí mật; sender không gửi `K` và receiver không cần nhận `K`.
- **HKDF** nhận `K`, `salt` và `info`, dẫn xuất một **khóa dùng cho mục đích xác định** (ở đây AES-256-GCM). HKDF **không thay thế password hashing** hoặc tạo entropy mới từ secret yếu.
- **ML-DSA** chứng minh tính toàn vẹn và nguồn ký **chỉ khi** public key của người ký đã được gắn với danh tính đáng tin cậy. Bài lab giữ public key đó trong cùng process để minh họa, **không có PKI**.
- **AES-GCM** vừa mã hóa vừa kiểm tra tính toàn vẹn của dữ liệu/AAD. Nó **không tự chứng minh danh tính sender** nếu khóa có thể do attacker thiết lập.
- Trong hệ thống thực, nên dùng một protocol/cryptographic suite đã được tiêu chuẩn hóa và đánh giá an toàn, thay vì biến sơ đồ minh họa này thành wire format tự chế.

## 3. Mốc hỗ trợ và cách chạy đúng JDK

| Thành phần | Có trong JDK 24? | Trạng thái JDK 24 | Đến JDK 25/27 |
| --- | --- | --- | --- |
| `javax.crypto.KEM` engine | **Có từ JDK 21** | API chuẩn | Tiếp tục có |
| `ML-KEM` qua `KeyPairGenerator`/`KEM` | **Có — JEP 496** | Provider SunJCE chuẩn | Tiếp tục có, kiểm tra vendor/patch |
| `ML-DSA` qua `KeyPairGenerator`/`Signature` | **Có — JEP 497** | Provider SUN chuẩn | Tiếp tục có, kiểm tra vendor/patch |
| `javax.crypto.KDF` / `HKDFParameterSpec` | **Có — JEP 478** | **Preview** | **Final từ JDK 25, JEP 510** |
| `AES/GCM/NoPadding` | **Có từ trước** | JCE chuẩn | Tiếp tục có |
| TLS 1.3 hybrid ML-KEM | JDK 24 **chưa có JEP 527** trong SunJSSE | Ngoài phạm vi demo | JEP 527 ở JDK 27 và có backport theo vendor/patch |

### Công cụ cần có

- **JDK 24 đầy đủ** (có `java`/`javac`); không chỉ một JRE hoặc image tối giản thiếu compiler.
- Một terminal với quyền tạo và chạy file Java; không cần Maven/Gradle hay third-party crypto libraries cho ví dụ chính.
- Nếu chạy JDK 25+, **đổi `--release` sang bản JDK đích và biên dịch lại**, không copy class file preview được tạo bởi JDK 24 sang JVM khác.

Lệnh dự kiến cho **JDK 24**:

```sh
java --version
javac --version
javac --enable-preview --release 24 PqcIntegratedLab24.java
java --enable-preview PqcIntegratedLab24
```

Lệnh cho **JDK 25 LTS** (biên dịch lại cùng source):

```sh
javac --release 25 PqcIntegratedLab24.java
java PqcIntegratedLab24
```

Đối với JDK mới hơn, thay `25` bằng release tương ứng theo `javac --help`. **Không** dùng `javac --enable-preview --release 24` khi compiler thực tế là 25/27; preview chỉ được bật cho release của **chính compiler**.

### Vì sao không khuyên giữ Java 24 cho production?

Lợi ích của Java 24 là thấy rõ giai đoạn chuyển giao API và thử đúng JEP. Còn mục tiêu vận hành là có **runtime được cập nhật bảo mật, thư viện JCA được bảo trì và một giao thức có tiêu chuẩn**. **HKDF đã final trong JDK 25**, nên ưu tiên API ổn định cho code mới; ML-KEM/ML-DSA vẫn là các primitive riêng cần lựa chọn theo use case chứ không tự bảo đảm TLS hay certificate interop.

## 4. Dữ liệu mẫu, bộ tham số và cấu trúc kết quả

Bài dùng hai loại dữ liệu để tránh lẫn **test vector xác định** với **mã hóa bất định**:

| Dữ liệu | Nguồn | Có kết quả byte-for-byte cố định? |
| --- | --- | --- |
| **HKDF input vector** | **RFC 5869 Appendix A.1**: 22 byte `0b`, `salt` 13 byte từ `00` đến `0c`, `info` 10 byte từ `f0` đến `f9` | **Có**: OKM 42 byte |
| **ML-KEM key pair** | `SecureRandom` của provider, ML-KEM-768 | **Không**: key khác giữa các lần chạy |
| **ML-KEM encapsulation ciphertext** | `KEM.Encapsulator.encapsulate()` | Không cố định byte, nhưng **kích thước 1.088** |
| **ML-KEM shared secret** | Receiver và sender lấy cùng K trong một phiên | Không cố định byte; **32 byte** |
| **ML-DSA key pair / signature** | ML-DSA-65 và `Signature.sign()` | Không khẳng định chữ ký giống qua mọi lần ký |
| **AES-GCM nonce và salt** | `SecureRandom` | Không cố định byte; test dựa trên tính chất |
| **Plaintext** | Chuỗi UTF-8 mẫu | **Có**: receiver phải khôi phục chính xác |
| **Ciphertext / tag** | AES-GCM với key, nonce và AAD của phiên | Không cố định byte |

### Kích thước FIPS 203/204 để kiểm tra

| Primitive / parameter set | Public key **thô** | Private/decapsulation key **thô** | Encapsulation ciphertext hoặc chữ ký |
| --- | ---: | ---: | ---: |
| ML-KEM-512 | 800 B | 1.632 B | Ciphertext **768 B** |
| **ML-KEM-768** | **1.184 B** | **2.400 B** | Ciphertext **1.088 B** |
| ML-KEM-1024 | 1.568 B | 3.168 B | Ciphertext **1.568 B** |
| ML-DSA-44 | 1.312 B | 2.560 B | Signature **2.420 B** |
| **ML-DSA-65** | **1.952 B** | **4.032 B** | Signature **3.309 B** |
| ML-DSA-87 | 2.592 B | 4.896 B | Signature **4.627 B** |

**Chú ý:** kích thước **raw** theo NIST **không phải** mặc định độ dài `getEncoded()` của Java. Public key Java có thể được đóng gói dưới **X.509 SubjectPublicKeyInfo DER**, private key dưới **PKCS#8 DER**, chứa thông tin thuật toán và encoding metadata. Không viết kiểm thử kiểu `keyPair.getPublic().getEncoded().length == 1184`.

ML-KEM-768 có **shared secret 32 B**. Dữ liệu gửi trong envelope là **ciphertext 1.088 B**, không phải shared secret 32 B. ML-DSA-65 **ký dữ liệu**; không thể dùng ML-DSA để thay cho encapsulation hoặc HKDF. Trong lab, chọn các bộ tham số này rõ ràng để kết quả có thể kiểm tra, không gọi generator không tham số rồi đoán default.

## 5. Bài lab đầy đủ: một file Java, bốn nhóm test

Tạo file **`PqcIntegratedLab24.java`** trong thư mục làm việc. Toàn bộ chương trình chỉ phụ thuộc các package chuẩn của JDK; ngoại trừ việc **KDF API còn preview trên chính JDK 24**, không cần thư viện ngoài.

```java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.MessageDigest;
import java.security.PublicKey;
import java.security.SecureRandom;
import java.security.Signature;
import java.security.spec.NamedParameterSpec;
import java.util.Arrays;
import java.util.HexFormat;
import javax.crypto.AEADBadTagException;
import javax.crypto.Cipher;
import javax.crypto.DecapsulateException;
import javax.crypto.KDF;
import javax.crypto.KEM;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.HKDFParameterSpec;

public final class PqcIntegratedLab24 {
    private static final SecureRandom RANDOM = new SecureRandom();

    // Định danh ngữ cảnh demo; KHÔNG tự biến thành protocol production.
    private static final byte[] CONTEXT = (
            "java24-pqc-lab/v1|ML-KEM-768|HKDF-SHA256|"
            + "AES-256-GCM|ML-DSA-65"
    ).getBytes(StandardCharsets.UTF_8);

    private static final byte[] SAMPLE = (
            "Java 24: thong diep mau de kiem tra KEM, KDF va chu ky so."
    ).getBytes(StandardCharsets.UTF_8);

    private PqcIntegratedLab24() { }

    public static void main(String[] args) throws Exception {
        if (args.length != 0) {
            throw new IllegalArgumentException(
                    "Bai lab khong nhan tham so");
        }

        System.out.println("JDK=" + Runtime.version());

        checkRfc5869Vector();
        checkMlKem768();
        checkMlDsa65();
        checkIntegratedEnvelope();

        System.out.println("ALL TESTS PASS");
    }

    private static void require(boolean condition, String message) {
        // Java 'assert' mặc định bị tắt khi thiếu -ea: dùng check chủ động.
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    private static void checkRfc5869Vector()
            throws GeneralSecurityException {
        // RFC 5869 Appendix A.1, test case 1: IKM 22 byte 0x0b.
        byte[] ikm = new byte[22];
        Arrays.fill(ikm, (byte) 0x0b);

        byte[] salt =
                HexFormat.of().parseHex("000102030405060708090a0b0c");
        byte[] info =
                HexFormat.of().parseHex("f0f1f2f3f4f5f6f7f8f9");

        // OKM 42 byte chính thức; chỉ public vector này được in nếu muốn.
        byte[] expected = HexFormat.of().parseHex(
                "3cb25f25faacd57a90434f64d0362f2a"
                + "2d2d0a90cf1a5a4c5db02d56ecc4c5bf"
                + "34007208d5b887185865");

        byte[] actual = KDF.getInstance("HKDF-SHA256").deriveData(
                HKDFParameterSpec.ofExtract()
                        .addIKM(ikm)
                        .addSalt(salt)
                        .thenExpand(info, 42));

        require(actual.length == 42, "HKDF output khong dai 42 B");
        require(MessageDigest.isEqual(expected, actual),
                "HKDF RFC 5869 test vector mismatch");

        System.out.println("HKDF RFC5869-A.1: PASS (42 B)");

        // Best-effort scrub bản sao của dữ liệu thử nghiệm.
        Arrays.fill(actual, (byte) 0);
    }

    private static KeyPair generateKemReceiver()
            throws GeneralSecurityException {
        KeyPairGenerator generator =
                KeyPairGenerator.getInstance("ML-KEM");
        generator.initialize(NamedParameterSpec.ML_KEM_768);
        return generator.generateKeyPair();
    }

    private static KeyPair generateDsaSigner()
            throws GeneralSecurityException {
        KeyPairGenerator generator =
                KeyPairGenerator.getInstance("ML-DSA");
        generator.initialize(NamedParameterSpec.ML_DSA_65);
        return generator.generateKeyPair();
    }

    private static void checkMlKem768()
            throws GeneralSecurityException {
        KeyPair receiver = generateKemReceiver();
        KEM kem = KEM.getInstance("ML-KEM");

        KEM.Encapsulator encapsulator =
                kem.newEncapsulator(receiver.getPublic());
        KEM.Encapsulated encapsulated =
                encapsulator.encapsulate();

        byte[] ciphertext = encapsulated.encapsulation();
        SecretKey senderSecret = encapsulated.key();
        KEM.Decapsulator decapsulator =
                kem.newDecapsulator(receiver.getPrivate());
        SecretKey receiverSecret =
                decapsulator.decapsulate(ciphertext);

        require(ciphertext.length == 1088,
                "ML-KEM-768 ciphertext phai dai 1088 B");
        require(encapsulator.encapsulationSize() == 1088,
                "KEM provider report sai encapsulationSize");
        require(encapsulator.secretSize() == 32,
                "ML-KEM shared secret phai dai 32 B");
        require(decapsulator.secretSize() == 32,
                "Decapsulator secretSize mismatch");

        // Chỉ dùng getEncoded() cho lab với software provider.
        // Non-extractable HSM keys có thể trả null.
        byte[] first = senderSecret.getEncoded();
        byte[] second = receiverSecret.getEncoded();
        require(first != null && second != null,
                "Lab can provider cho phep xuat secret");
        require(first.length == 32 && second.length == 32,
                "KEM shared secret khong dai 32 B");
        require(MessageDigest.isEqual(first, second),
                "ML-KEM sender/receiver secrets khac nhau");

        System.out.println("ML-KEM-768 round-trip: PASS");
        System.out.println("  encapsulation bytes=" + ciphertext.length);
        System.out.println("  secret bytes=" + encapsulator.secretSize());

        // Sai độ dài: KEM API phải từ chối.
        byte[] truncated =
                Arrays.copyOf(ciphertext, ciphertext.length - 1);
        boolean rejected = false;
        try {
            decapsulator.decapsulate(truncated);
        } catch (DecapsulateException expected) {
            rejected = true;
        }
        require(rejected, "Ciphertext sai do dai khong bi tu choi");
        System.out.println("ML-KEM truncated ciphertext: PASS (rejected)");

        Arrays.fill(first, (byte) 0);
        Arrays.fill(second, (byte) 0);
    }

    private static byte[] sign(KeyPair signer, byte[] message)
            throws GeneralSecurityException {
        Signature signature = Signature.getInstance("ML-DSA");
        signature.initSign(signer.getPrivate());
        signature.update(message);
        return signature.sign();
    }

    private static boolean verify(
            PublicKey signerPublic, byte[] message, byte[] signatureBytes)
            throws GeneralSecurityException {
        Signature verifier = Signature.getInstance("ML-DSA");
        verifier.initVerify(signerPublic);
        verifier.update(message);
        return verifier.verify(signatureBytes);
    }

    private static void checkMlDsa65()
            throws GeneralSecurityException {
        KeyPair signer = generateDsaSigner();

        byte[] signature = sign(signer, SAMPLE);
        require(signature.length == 3309,
                "ML-DSA-65 signature khong dai 3309 B");
        require(verify(signer.getPublic(), SAMPLE, signature),
                "ML-DSA khong xac minh chu ky goc");

        byte[] modified = SAMPLE.clone();
        modified[0] ^= 0x01;
        require(!verify(signer.getPublic(), modified, signature),
                "ML-DSA da chap nhan thong diep bi sua");

        KeyPair someoneElse = generateDsaSigner();
        require(!verify(someoneElse.getPublic(), SAMPLE, signature),
                "ML-DSA da chap nhan sai public key");

        System.out.println("ML-DSA-65 sign/verify: PASS");
        System.out.println("  signature bytes=" + signature.length);
        System.out.println("ML-DSA tampered message: PASS (rejected)");
        System.out.println("ML-DSA wrong public key: PASS (rejected)");
    }

    private static SecretKey deriveAes256(SecretKey kemSecret, byte[] salt)
            throws GeneralSecurityException {
        return KDF.getInstance("HKDF-SHA256").deriveKey(
                "AES",
                HKDFParameterSpec.ofExtract()
                        .addIKM(kemSecret)
                        .addSalt(salt)
                        .thenExpand(CONTEXT, 32));
    }

    private static byte[] encrypt(
            SecretKey key, byte[] nonce, byte[] message)
            throws GeneralSecurityException {
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, key,
                new GCMParameterSpec(128, nonce));
        cipher.updateAAD(CONTEXT);
        return cipher.doFinal(message); // ciphertext + GCM tag
    }

    private static byte[] decrypt(
            SecretKey key, byte[] nonce, byte[] ciphertext)
            throws GeneralSecurityException {
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.DECRYPT_MODE, key,
                new GCMParameterSpec(128, nonce));
        cipher.updateAAD(CONTEXT);
        return cipher.doFinal(ciphertext); // kiểm tra GCM tag
    }

    // Đóng khung length-prefix để transcript không nhập nhằng ranh giới.
    private static byte[] transcript(byte[]... fields)
            throws java.io.IOException {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        try (DataOutputStream out = new DataOutputStream(bytes)) {
            for (byte[] field : fields) {
                out.writeInt(field.length);
                out.write(field);
            }
        }
        return bytes.toByteArray();
    }

    private static void checkIntegratedEnvelope() throws Exception {
        // Receiver giữ private key để decapsulate.
        KeyPair receiverKem = generateKemReceiver();

        // Sender giữ ML-DSA private key để ký transcript.
        // Bên nhận PHẢI biết public key này qua kênh xác thực từ trước.
        KeyPair senderDsa = generateDsaSigner();

        KEM kem = KEM.getInstance("ML-KEM");
        KEM.Encapsulated packet = kem
                .newEncapsulator(receiverKem.getPublic())
                .encapsulate();

        byte[] encapsulation = packet.encapsulation();
        byte[] salt = new byte[32];
        byte[] nonce = new byte[12];
        RANDOM.nextBytes(salt);
        RANDOM.nextBytes(nonce);

        SecretKey senderAes = deriveAes256(packet.key(), salt);
        byte[] encrypted = encrypt(senderAes, nonce, SAMPLE);

        // Phiên bản + suite ở CONTEXT được đưa vào transcript đã ký.
        byte[] signedContent = transcript(
                CONTEXT, encapsulation, salt, nonce, encrypted);
        byte[] signature = sign(senderDsa, signedContent);

        // Receiver: kiểm tra chữ ký trước khi decapsulate/decrypt.
        require(verify(senderDsa.getPublic(),
                        signedContent, signature),
                "Chu ky envelope khong hop le");

        SecretKey receivedSecret = kem
                .newDecapsulator(receiverKem.getPrivate())
                .decapsulate(encapsulation);
        SecretKey receiverAes = deriveAes256(receivedSecret, salt);
        byte[] decoded = decrypt(receiverAes, nonce, encrypted);
        require(MessageDigest.isEqual(SAMPLE, decoded),
                "Du lieu sau giai ma khac ban goc");

        System.out.println("KEM + HKDF + ML-DSA + AES-GCM: PASS");
        System.out.println("  plaintext bytes=" + SAMPLE.length);
        System.out.println("  ciphertext+tag bytes=" + encrypted.length);

        // Sửa encrypted payload: chữ ký gốc không còn hợp lệ.
        byte[] alteredCiphertext = encrypted.clone();
        alteredCiphertext[0] ^= 0x01;
        byte[] alteredContent = transcript(
                CONTEXT, encapsulation, salt, nonce, alteredCiphertext);
        require(!verify(senderDsa.getPublic(),
                        alteredContent, signature),
                "Chu ky van hop le sau khi sua ciphertext");
        System.out.println("Envelope tampered signature: PASS (rejected)");

        // Dù bỏ qua lớp chữ ký để test riêng, AES-GCM cũng từ chối.
        boolean badTagDetected = false;
        try {
            decrypt(receiverAes, nonce, alteredCiphertext);
        } catch (AEADBadTagException expected) {
            badTagDetected = true;
        }
        require(badTagDetected,
                "AES-GCM khong phat hien ciphertext bi sua");
        System.out.println("AES-GCM tampered tag: PASS (rejected)");

        // Mẫu dữ liệu không nhạy cảm; không log các key.
        Arrays.fill(decoded, (byte) 0);
    }
}
```

**Lưu ý để code vừa học được vừa không gây hiểu nhầm:**

- Mỗi lần chạy tạo **key pairs, encapsulation, salt và nonce mới bằng randomness của provider/`SecureRandom`**. Vì thế không thể ghi cứng ciphertext, chữ ký hay AES key vào expected output.
- Chỉ **RFC 5869 vector** là kết quả **đúng từng byte**. Nó được dùng để xác nhận API thực hiện đúng `HKDF-SHA256` trước khi kết hợp với KEM.
- `require(...)` là kiểm tra luôn có hiệu lực, khác với từ khóa `assert` có thể bị tắt khi không có `-ea`.
- `Signature.initVerify(...)` nhận **public key ML-DSA**: đó là khóa phải được xác thực khi qua mạng. Trong lab, nó được tạo và giữ trong cùng process nên chưa hề có kiểm tra danh tính ngoài đời.
- `getEncoded()` của shared secret trong phần KEM dùng **duy nhất để kiểm thử trên provider phần mềm JDK**. Với HSM hoặc non-extractable key, `getEncoded()` có thể trả `null` và phải thiết kế test không yêu cầu xuất secret.
- Mảng `Arrays.fill` chỉ được dùng để xóa **một số bản sao** đã có; không bảo đảm scrub mọi bí mật bên trong heap, JVM, GC hoặc provider.
- Chương trình không dùng session replay policy, PKI, HSM, user identities, key rotation hoặc một protocol wire format chính thức; **chưa phải ứng dụng mật mã production**.

## 6. Cách biên dịch, chạy và đối chiếu kết quả

### 6.1. Chạy trên JDK 24

Tại thư mục chứa `PqcIntegratedLab24.java`:

```sh
java --version
javac --version

# KDF/HKDFParameterSpec là PREVIEW trong JDK 24.
javac --enable-preview --release 24 PqcIntegratedLab24.java

# Cần preview flag ở runtime Java 24.
java --enable-preview PqcIntegratedLab24
```

**Không cần** `--add-modules`, `--enable-native-access` hay `--add-opens` chỉ để chạy ML-KEM, ML-DSA và HKDF trong bài. Nếu một policy JCA/provider của tổ chức không cho thuật toán, phải kiểm tra security providers/policies thay vì cố mở module tùy tiện.

**Compiler dự kiến** có thể in ghi chú về preview APIs; thông báo này phù hợp với **JEP 478 của JDK 24**. Đừng tắt warning rồi nghĩ API đã final trong release 24.

### 6.2. Output mẫu — kiểm tra bằng trạng thái, không kiểm tra bytes ngẫu nhiên

Một lần chạy thành công sẽ có các dòng nội dung tương tự:

```text
JDK=24...
HKDF RFC5869-A.1: PASS (42 B)
ML-KEM-768 round-trip: PASS
  encapsulation bytes=1088
  secret bytes=32
ML-KEM truncated ciphertext: PASS (rejected)
ML-DSA-65 sign/verify: PASS
  signature bytes=3309
ML-DSA tampered message: PASS (rejected)
ML-DSA wrong public key: PASS (rejected)
KEM + HKDF + ML-DSA + AES-GCM: PASS
  plaintext bytes=58
  ciphertext+tag bytes=74
Envelope tampered signature: PASS (rejected)
AES-GCM tampered tag: PASS (rejected)
ALL TESTS PASS
```

Chuỗi `SAMPLE` toàn ký tự ASCII nên dài **58 byte** ở UTF-8; output AES-GCM dài **74 byte** vì authentication tag là **128 bit (16 byte)** và `doFinal` nối tag vào ciphertext. Phần `JDK=24...` là minh họa vì số bản vá/build thay đổi. **Không viết expected hex cố định** cho key pair, encapsulation, signature, salt, nonce hay GCM ciphertext.

Nếu một `require(...)` thất bại, chương trình **ném `AssertionError` và không in `ALL TESTS PASS`**. Nếu một thuật toán không có provider hoặc không chấp nhận key, chương trình báo Java security exception; đây là **bằng chứng môi trường chưa đạt điều kiện**, không phải lý do để tự động fallback sang thuật toán khác.

### 6.3. Biên dịch lại trên JDK 25 trở lên

Khi sử dụng **JDK 25**, KDF đã final theo JEP 510:

```sh
javac --release 25 PqcIntegratedLab24.java
java PqcIntegratedLab24
```

Không cần `--enable-preview` **chỉ vì KDF** trên JDK 25. Nếu build thực tế dùng JDK 27, biên dịch lại với `javac --release 27` rồi chạy Java 27. **Đừng mang nguyên class file preview Java 24 (major 68, minor 65535) sang JVM 25/27**: preview artifacts gắn với release chứa API preview. Sau khi biên dịch lại ở 25+, API KDF không còn preview.

Kiểm tra class-file metadata khi cần:

```sh
javap -verbose PqcIntegratedLab24
```

Xem `major version` và `minor version`. Trong Java 24, mã dùng preview API có thể tạo class file **68.65535**; bản biên dịch không preview ở Java 25 có class major **69** và minor **0**. Điều này phản ánh **compiler target**, không phải mức an toàn của thuật toán.

## 7. Phân tích từng phép kiểm tra: điều gì đã được chứng minh?

| Test đã chạy | Thực sự chứng minh | **Chưa** chứng minh |
| --- | --- | --- |
| **RFC 5869 known-answer** | `HKDF-SHA256` tạo đúng OKM cho input vector công khai, cố định | HKDF biến password yếu thành secret mạnh; mọi provider đều được chứng nhận FIPS |
| **KEM round-trip** | Hai lời gọi cùng cặp ML-KEM keys và ciphertext tái tạo cùng shared secret | Người nhận đã được xác thực hoặc có forward secrecy với static key |
| **KEM truncated ciphertext** | API từ chối buffer sai kích thước | Ciphertext cùng chiều dài nhưng bị sửa luôn làm `decapsulate` ném lỗi |
| **ML-DSA verify(true)** | Chữ ký khớp message và public key dùng để xác minh | Public key đó thực sự thuộc người ký được ứng dụng tin cậy |
| **ML-DSA verify(false)** | Một thay đổi trên message làm original signature không còn xác minh được | Hệ thống có chống replay, thu hồi khóa và timestamp policy |
| **AES-GCM round-trip** | Sender/receiver từ KEM + HKDF có AES keys tương thích, giải mã đúng | Giao thức network có authentication, session binding, nonce policy đầy đủ |
| **AES-GCM bad tag** | Thay đổi ciphertext được phát hiện tại tầng AEAD | Tất cả đường xử lý lỗi đều chống side channel hoặc oracle |
| **Program exit PASS** | Code paths của bài lab đạt các assertions | Java/JCA vendor đạt mọi chứng chỉ, compliance, security review |

### 7.1. Vì sao dùng RFC 5869 vector cho KDF?

HKDF về bản chất là hàm **có tính xác định** khi biết input keying material, salt, info và output length. Trong RFC 5869 Appendix A.1:

```text
Hash  = SHA-256
IKM   = 0b (lặp 22 lần)
salt  = 000102030405060708090a0b0c
info  = f0f1f2f3f4f5f6f7f8f9
L     = 42 bytes

PRK (32 bytes):
077709362c2e32df0ddc3f0dc47bba63
90b6c73bb50f9c3122ec844ad7c2b3e5

OKM (42 bytes):
3cb25f25faacd57a90434f64d0362f2a
2d2d0a90cf1a5a4c5db02d56ecc4c5bf
34007208d5b887185865
```

Cả PRK và OKM ở đây là **dữ liệu công khai của tiêu chuẩn**, có thể in để debug vector test. Tuy nhiên, **không áp dụng hành vi in hex** cho derived keys hoặc KEM shared secrets được sinh ngẫu nhiên trong ứng dụng thật.

Trong API:

- `HKDFParameterSpec.ofExtract()` xây đặc tả bước **HKDF-Extract**.
- `addIKM(...)` cung cấp **input keying material**.
- `addSalt(...)` thêm salt. Salt **không phải** secret bắt buộc; nó có thể được truyền trong envelope nếu key schedule cho phép.
- `thenExpand(info, L)` thực hiện bước **HKDF-Expand**, với **info** thể hiện ngữ cảnh/mục đích và output length.
- `KDF.deriveData(...)` trả **raw bytes** để test với known-answer vector; `deriveKey("AES", ...)` trả `SecretKey` để dùng với JCE.

**Không chọn cùng một `info` và cùng material cho các mục đích không tương thích.** Trong protocol thật, dùng **domain separation** và labels/directions được protocol quy định, không chỉ copy một chuỗi tùy ý từ demo.

### 7.2. Vì sao test ML-KEM không dùng expected shared secret cố định?

`KEM.Encapsulator.encapsulate()` dùng entropy để tạo một encapsulation **mới**; shared secret cũng khác giữa các lần chạy. Do đó kiểm thử đúng là:

1. **Số byte** của encapsulation và secret khớp FIPS 203.
2. Decapsulate bằng **private key tương ứng** cho cùng 32 byte secret.
3. Cắt ngắn encapsulation dẫn đến **`DecapsulateException`**.
4. Khi thay đổi ciphertext **mà giữ nguyên chiều dài**, không suy không có exception tức dữ liệu hợp lệ: ML-KEM có **implicit rejection**; bên nhận có thể thu được **một secret khác** và lỗi chỉ lộ khi kiểm tra AEAD/handshake authentication.

**Không lấy một số byte public-key DER làm chuẩn để so với raw FIPS 203**; `X509EncodedKeySpec` và `PKCS8EncodedKeySpec` có cấu trúc ASN.1 bao ngoài và các biến thể encoding. Kiểm thử interoperability phải theo **algorithm IDs/OIDs** của giao thức và provider.

### 7.3. Vì sao không so hai ML-DSA signatures bằng `Arrays.equals`?

Có thể cùng thông điệp và private key nhưng nhiều phép ký vẫn khác nhau theo cách dùng randomness của implementation. **Kết luận bất biến cần kiểm tra là `Signature.verify(...)` đúng trên input nguyên bản** và sai nếu thông điệp bị thay đổi hoặc public key không tương ứng. **Không dùng chữ ký thứ hai để chứng minh chữ ký thứ nhất đúng bằng byte comparison.**

ML-DSA-65 tạo chữ ký FIPS 204 dạng raw **3.309 byte**. Đây **không phải** độ dài của public key X.509 hay private key PKCS#8. Chữ ký cần được gắn với một **định dạng message/transcript** và một **public key đáng tin cậy**; chỉ gọi `Signature.verify` thành công với khóa do attacker tự cung cấp **không mang ý nghĩa xác thực danh tính**.

### 7.4. Tại sao phải kiểm tra cả chữ ký và GCM tag?

Ở bài lab:

- **ML-DSA signature** bảo vệ transcript gồm `CONTEXT`, ML-KEM ciphertext, salt, GCM nonce và encrypted payload. Vì vậy thay đổi một trường sẽ làm **signature verification không còn hợp lệ**.
- **AES-GCM tag** bảo vệ encrypted payload theo derived AES key, nonce và AAD. Ngay cả khi người dùng cố bỏ qua kiểm tra ML-DSA, ciphertext bị sửa vẫn thất bại ở **GCM tag check**.

Hai lớp có mục đích khác nhau. Khi triển khai giao thức thực, **trình tự kiểm tra, thông báo lỗi, quản lý khóa và danh tính** phải được đặc tả cẩn thận để tránh oracle/side channels và logic bỏ qua authentication.

## 8. Bài tập mở rộng có expected result

### Bài A — Kiểm tra HKDF-Extract riêng theo RFC 5869

**Yêu cầu:** ngoài kiểm tra OKM 42 byte, dùng `HKDFParameterSpec.ofExtract()...extractOnly()` để xác minh **PRK 32 byte** của Appendix A.1.

Ví dụ code cho JDK 24 preview (đặt sau khi có `ikm` và `salt` của test ở mục 5):

```java
byte[] prk = KDF.getInstance("HKDF-SHA256").deriveData(
        HKDFParameterSpec.ofExtract()
                .addIKM(ikm)
                .addSalt(salt)
                .extractOnly());

byte[] expectedPrk = HexFormat.of().parseHex(
        "077709362c2e32df0ddc3f0dc47bba63"
        + "90b6c73bb50f9c3122ec844ad7c2b3e5");

require(MessageDigest.isEqual(expectedPrk, prk),
        "HKDF PRK mismatch");
```

**Expected:** 32 byte PRK khớp; sau đó OKM 42 byte vẫn khớp. Dùng vector công khai từ RFC, không đưa production secrets vào assertions.

### Bài B — Thử cả ba parameter sets ML-KEM

| Case | `NamedParameterSpec` | Encapsulation ciphertext | Shared secret |
| --- | --- | ---: | ---: |
| B1 | `ML_KEM_512` | **768 byte** | **32 byte** |
| B2 | `ML_KEM_768` | **1.088 byte** | **32 byte** |
| B3 | `ML_KEM_1024` | **1.568 byte** | **32 byte** |

**Yêu cầu:** chạy lại keygen/encapsulate/decapsulate theo từng bộ tham số, dùng `encapsulationSize()` và `secretSize()` thay vì hardcode một kích thước chung.

**Expected:** ciphertext sizes khác nhau; secrets của cùng phiên khớp; **không** kỳ vọng ML-KEM-1024 có shared secret 128 byte. **Không đổi parameter set âm thầm giữa sender và receiver**.

### Bài C — Thử ba parameter sets ML-DSA

| Case | `NamedParameterSpec` | Raw signature size |
| --- | --- | ---: |
| C1 | `ML_DSA_44` | **2.420 byte** |
| C2 | `ML_DSA_65` | **3.309 byte** |
| C3 | `ML_DSA_87` | **4.627 byte** |

**Yêu cầu:** thay tham số trong `generateDsaSigner()` và xác nhận `verify(message, signature) == true`, `verify(modified, signature) == false`, sai public key phải bị từ chối.

**Expected:** kích thước chữ ký theo FIPS 204, tính xác minh đúng. **Không** so chữ ký giữa hai lần ký để ép tính xác định.

### Bài D — Thay đổi HKDF salt hoặc info

**Yêu cầu:** với một KEM shared secret giữ nguyên trong lab, dẫn xuất hai AES keys có **info khác nhau** (ví dụ `"pqc-lab/client"` và `"pqc-lab/server"`). Chứng minh derived outputs là khác nhau **khi có thể xuất key trong software provider**, hoặc kiểm tra rằng ciphertext mã hóa bằng một key không giải mã hợp lệ bằng key kia.

**Expected:** các derived keys của hai mục đích không được sử dụng thay thế cho nhau. Với AES-GCM, key khác làm tag không xác minh được.

**Giới hạn:** HKDF là KDF, không tự định nghĩa ai là client/server, ai có quyền ký, hay thứ tự messages. Direction labels phải đến từ **protocol spec**.

### Bài E — Đổi một byte trong transcript

**Yêu cầu:** sửa **một byte** của `salt`, `nonce`, `encapsulation`, `CONTEXT` hoặc `encrypted`, nhưng giữ nguyên chữ ký gốc.

**Expected:** `verify(...) == false`. Trong ứng dụng thật, **từ chối trước khi giải mã**, không cung cấp plaintext khi chữ ký không hợp lệ.

### Bài F — Kiểm tra exception do ciphertext sai độ dài

**Yêu cầu:** cắt một byte ở cuối `KEM.Encapsulated.encapsulation()` và truyền vào `decapsulate`.

**Expected:** `DecapsulateException`. Làm lại với ciphertext bị sửa nhưng **đúng kích thước** và quan sát rằng **không thể dựa vào việc có exception** để kết luận hợp lệ: phải xác minh AEAD/authentication ở cấp giao thức.

### Bài G — Thử tampering ở AES-GCM

**Yêu cầu:** sửa một byte ở giữa ciphertext hoặc vùng cuối là GCM tag, giữ nguyên key/nonce/AAD.

**Expected:** `AEADBadTagException`; **không** có plaintext hợp lệ nào được cung cấp. Không phục hồi dữ liệu đã sai tag bằng cách dùng unauthenticated decryption mode.

### Bài H — Lưu output có cấu trúc, không lưu secrets

**Yêu cầu:** ghi nhận qua test report:

```text
jdk.version
provider.KDF
provider.KEM.encapsulator
provider.KEM.decapsulator
provider.ML-DSA
hkdf.vector.pass
mlkem.roundtrip.pass
mlkem.truncated.pass
mldsa.verify.pass
mldsa.tamper.pass
aesgcm.roundtrip.pass
aesgcm.tamper.pass
```

**Expected:** các field thống nhất qua CI runs theo vendor/patch; không lưu private key, ML-KEM shared secret, derived AES key, random nonce *kèm key* hoặc nguyên dữ liệu thật vào log. Với các test vectors public, có thể lưu expected RFC bytes nhưng **phân biệt chúng với secrets của bài chạy thực**.

## 9. Ma trận kiểm thử tự động và cách đọc lỗi

Để bài lab trở thành **gate kiểm thử**, nên tách “kết quả đúng” và “lỗi do môi trường” thay vì catch mọi exception rồi in `PASS`.

| Test ID | Thành phần | Thao tác | Expected |
| --- | --- | --- | --- |
| **KDF-01** | HKDF | RFC 5869 A.1 với 22 B `0b`, salt/info chuẩn | OKM **42 B** bằng vector |
| **KDF-02** | HKDF | Tách Extract + Expand | PRK **32 B**, OKM **42 B** đúng |
| **KDF-03** | HKDF | Đổi `info` hoặc `salt` | Derived output khác, không dùng lẫn mục đích |
| **KDF-04** | HKDF | Derived key `AES`, output length 32 B | Encrypt/decrypt AES-GCM thành công |
| **KEM-01** | ML-KEM-768 | Encapsulate → decapsulate với đúng key pair | Hai secrets khớp |
| **KEM-02** | ML-KEM-768 | `encapsulationSize()` | **1.088 B** |
| **KEM-03** | ML-KEM-768 | `secretSize()` | **32 B** |
| **KEM-04** | ML-KEM | Cắt ngắn ciphertext | `DecapsulateException` |
| **KEM-05** | ML-KEM | Ciphertext sửa cùng độ dài | **Không kết luận bằng exception**; reject qua authentication |
| **KEM-06** | ML-KEM | Lặp với 512/768/1024 | Ciphertext **768/1.088/1.568 B** |
| **DSA-01** | ML-DSA-65 | Ký và verify message gốc | `true` |
| **DSA-02** | ML-DSA-65 | Sửa byte ở message | `false` |
| **DSA-03** | ML-DSA-65 | Dùng public key người khác | `false` |
| **DSA-04** | ML-DSA | Lặp 44/65/87 | Chữ ký **2.420/3.309/4.627 B** |
| **AEAD-01** | AES-GCM | Encrypt → decrypt cùng key/nonce/AAD | Plaintext khớp |
| **AEAD-02** | AES-GCM | Sửa ciphertext hoặc tag | `AEADBadTagException` |
| **AEAD-03** | AES-GCM | Đổi AAD không đổi ciphertext | Tag fail |
| **BIND-01** | ML-DSA | Thay metadata suite/context trong signed transcript | Signature fail |
| **ENV-01** | Runtime | JDK 24 compile preview + run preview | Khởi động và tất cả PASS |
| **ENV-02** | Runtime | Recompile bằng JDK 25 release 25 | Chạy không cần preview flag |
| **ENV-03** | Provider | Đọc thuật toán/provider thực đang dùng | Phù hợp policy; không fallback âm thầm |
| **SEC-01** | Logging | Rà stdout và tập tin log | Không chứa key material/secret |
| **SEC-02** | Failure handling | Chạy negative tests | Program không đánh dấu “pass” cho dữ liệu sai |

**Nguyên tắc chống false positive:** nếu test đang kỳ vọng `DecapsulateException` hoặc `AEADBadTagException` mà không có exception, test phải **FAIL rõ ràng**, không chạy tiếp rồi in “PASS” trong `finally`. `require(...)` trong ví dụ đã thực hiện điều đó.

### Vì sao không dùng `System.out.println(Arrays.toString(secret))`?

Bởi có được hai shared secrets giống nhau chưa đủ để **được phép công khai chúng**. Trong test software provider có thể so bytes trực tiếp trong bộ nhớ nhưng không cần log. Khi dùng HSM, keys có thể **non-extractable**, nên thiết kế production nên dựa trên **khả năng dùng key để ký/mã hóa hoặc key confirmation**, không đòi xuất `SecretKey.getEncoded()`.

## 10. Phân biệt lỗi API, lỗi mật mã và lỗi tích hợp giao thức

| Quan sát | Nhóm nguyên nhân | Cách xử lý phù hợp |
| --- | --- | --- |
| `javac` báo preview API không được bật | **KDF JDK 24 preview** | Dùng `javac --enable-preview --release 24` hoặc chuyển JDK 25+ |
| Runtime Java 24 từ chối preview class | Thiếu `--enable-preview` | Bật preview **cho JVM 24 khi chạy artifact 24**, không dùng với class preview ở JDK khác |
| JVM 25/27 không chạy preview class Java 24 | Class file preview ràng buộc version | **Biên dịch lại** ở JDK mới theo final API |
| `NoSuchAlgorithmException: ML-KEM` | Provider/JDK không cung cấp thuật toán | Xác nhận JDK 24+ và security providers/policy |
| `NoSuchAlgorithmException: ML-DSA` | Provider không triển khai signature | Kiểm tra JDK và provider thực |
| `NoSuchAlgorithmException: HKDF-SHA256` | KDF implementation không có/không được đăng ký | Xem JDK preview/final state và provider |
| `InvalidAlgorithmParameterException` | KDF spec/length hoặc key parameter set không được hỗ trợ | Chọn đúng HKDF/ML-* spec, theo API contract |
| `InvalidKeyException` khi tạo KEM encapsulator | Sai loại key, key provider không tương thích | Không dùng ML-DSA key làm ML-KEM public key |
| `DecapsulateException` | KEM ciphertext sai kích thước hoặc lỗi decapsulation | Reject input và dừng handshake/protocol |
| Decapsulate ciphertext **bị sửa đúng độ dài** vẫn trả secret | **Implicit rejection** của ML-KEM | Không coi đây là xác thực; AEAD/key confirmation phải từ chối |
| `Signature.verify` trả `false` | Message/signature/key không khớp | Reject; kiểm tra key identity/transcript theo protocol |
| `SignatureException` | Dữ liệu chữ ký malformed hoặc provider từ chối | Không chuyển thành “verify=true”; log an toàn, reject |
| `AEADBadTagException` | Sai key/nonce/AAD hoặc ciphertext/tag bị sửa | Reject toàn bản tin, không cung cấp plaintext |
| `getEncoded() == null` | Provider giữ key không cho export | Dùng crypto operation/key handle, không giả định mọi key exportable |
| Output ký nhiều lần không giống nhau | Randomized/hedged signature mode, random key pairs | Kiểm tra bằng `verify`, **không** so raw signatures giữa các lần |
| Sign/verify PASS nhưng peer giả mạo | Public key người ký chưa được xác thực | Bổ sung PKI/trust store/pinning và identity binding |
| AES-GCM decrypt PASS nhưng protocol có replay | Thiếu session/replay policy | Dùng protocol chuẩn có key schedule, sequence numbers, freshness |
| Java 24 có ML-KEM nhưng TLS không dùng PQ hybrid | KEM primitive **khác** TLS integration | Kiểm tra JSSE/JDK/vendor, named group và handshake |

**Không che giấu khác biệt môi trường** bằng cách bắt `Exception` rồi tự chuyển về thuật toán cổ điển/ít an toàn hơn. Một yêu cầu về post-quantum security phải có **capability negotiation và downgrade policy được định nghĩa**; nếu peer không hỗ trợ, quyết định từ chối hay fallback phải do protocol/security policy quy định.

## 11. Lưu ý bảo mật trước khi chuyển từ bài tập sang sản phẩm

### 11.1. Ranh giới của KEM, KDF, chữ ký và AEAD

- **ML-KEM** tạo *keying material*, **không phải** mã hóa file/message tùy ý. `encapsulation()` không chứa plaintext.
- **HKDF** dẫn xuất key từ shared secret, không tự thêm entropy và **không phải** thuật toán password hashing cho mật khẩu người dùng. Với mật khẩu, phải dùng KDF được thiết kế riêng và chính sách bảo mật tương ứng (ví dụ Argon2id hoặc PBKDF2 trong phạm vi tiêu chuẩn được phép).
- **ML-DSA** cung cấp chữ ký số, không trao đổi khóa hoặc mã hóa dữ liệu. `verify=true` có ý nghĩa nhận dạng **chỉ khi public key thuộc danh tính tin cậy**.
- **AES-GCM** cung cấp confidentiality và integrity cho ciphertext khi quản lý key/nonce đúng, nhưng không xác nhận nguồn tạo KEM public key.
- **Static ML-KEM recipient key** không tự cung cấp forward secrecy: nếu private key lâu dài bị lộ, các encapsulations trước đó được ghi lại có thể bị decapsulate. Phải xem xét **ephemeral/hybrid key exchange** và xóa/lifetime keys theo protocol.

### 11.2. Nonce và key schedule

Lab sinh **một AES-256 key và một nonce 12 byte cho đúng một thông điệp**; không lặp cùng nonce với cùng AES-GCM key. Khi hệ thống có nhiều phiên/thông điệp, hãy dùng **nonce construction, sequence numbers, key rotation và giới hạn message count** theo protocol được review. Không đơn giản tạo một random nonce mới vô hạn dưới cùng key rồi bỏ qua birthday-bound collision risk.

**HKDF domain separation:** thay `CONTEXT` theo vai trò và ứng dụng, và bind phiên bản/suite/transcript theo đặc tả. Nếu cùng KEM secret được dùng để tạo nhiều key, phải có **labels và thông số theo từng mục đích**, tránh dùng lại `info` làm cùng AES key cho hai chiều.

### 11.3. Kích thước, serialization và provider

- **FIPS raw key sizes khác DER key encodings**. Trong Java, `KeyFactory` có thể dùng `X509EncodedKeySpec`/`PKCS8EncodedKeySpec` nếu provider hỗ trợ; **không cắt offset từ DER** bằng tay.
- Nếu cần trao đổi public keys/certificates giữa các hệ, dùng **RFC 9935 (03/2026)** về ML-KEM trong certificates và các chuẩn liên quan cho ML-DSA; thử interop với đúng JDK/provider/PKI chain.
- Test trong bài dùng **SunJCE/SUN software providers của JDK thông dụng**; khi dùng HSM/PKCS#11 hoặc provider tùy chỉnh, behavior/key export và hỗ trợ algorithm có thể khác.
- **Có implementation FIPS 203/204 không tự đồng nghĩa provider đã được chứng nhận FIPS 140-3**. Compliance đòi module/provider, mode vận hành và giấy chứng nhận riêng.
- Không đo thời gian benchmark từ một lần chạy học tập rồi khẳng định hiệu năng; key generation, signature, KEM, KDF và AEAD phải được đo độc lập cùng load test thực.

### 11.4. Thiết kế giao thức không thể lấy nguyên từ mã minh họa

Bài lab đóng khung transcript bằng **4 byte length prefix** cho từng trường. Đây chỉ là cách loại ambiguity **trong cùng một chương trình**, **không phải wire format đã chuẩn hóa** và không có parser chống DoS cho input mạng.

Khi xây một hệ thống thật cần ít nhất:

1. **Định nghĩa protocol suite/version**, tham số ML-KEM/ML-DSA, HKDF và AEAD.
2. **Xác thực các public keys** trước khi tin cậy: certificate chain, trust store, pinning hoặc trust distribution đã review.
3. **Giới hạn độ dài mọi frame/input trước khi cấp phát**, kiểm tra algorithm IDs và canonical encodings.
4. **Bind transcript, danh tính, vai trò, suite và key IDs** vào authentication và key derivation.
5. **Chống replay và downgrade**, xử lý lỗi đồng nhất, key rotation và revocation.
6. **Giữ bí mật private/shared/derived keys** trong memory/HSM, không đưa vào log/metrics.
7. Dùng **TLS 1.3 có hybrid KEM được hỗ trợ và đã thương lượng** hoặc một protocol chuẩn phù hợp, thay vì tự mang chữ ký + ciphertext trên mạng mà không review.

**Đối chiếu JDK hiện hành:** **JEP 527** tích hợp TLS 1.3 hybrid key exchange vào **SunJSSE JDK 27**, với các nhóm như `X25519MLKEM768` theo **RFC 10024 (08/2026)**; các bản cập nhật LTS có thể backport theo vendor. **JDK 24 có JCA primitive ML-KEM, không đồng nghĩa TLS 1.3 của nó tự đàm phán hybrid.** Khi yêu cầu “post-quantum TLS”, phải xem **named group của kết nối thật**, không chỉ kiểm tra `KEM.getInstance("ML-KEM")`.

## 12. Checklist cho người học và người đánh giá bài tập

- [ ] Kiểm tra đúng **JDK vendor/version/patch** đang chạy bằng `java --version`.
- [ ] Khi dùng **JDK 24**, thêm `--enable-preview --release 24` ở `javac` và `--enable-preview` ở JVM vì KDF.
- [ ] Với **JDK 25+**, biên dịch lại bằng release mới và chạy **không cần preview** chỉ cho KDF.
- [ ] Có test **RFC 5869 Appendix A.1** so đúng 42 byte OKM.
- [ ] Dữ liệu mẫu và test vector công khai được tách khỏi **keys/secrets ngẫu nhiên** của phiên thử nghiệm.
- [ ] Dùng chính xác `NamedParameterSpec.ML_KEM_768` và `ML_DSA_65`, không dựa vào defaults.
- [ ] Đã phân biệt **ML-KEM encapsulation ciphertext** với **shared secret**.
- [ ] ML-KEM round-trip ra **32 byte secret** giống nhau; ciphertext **1.088 byte**.
- [ ] ML-KEM ciphertext sai length bị từ chối; hiểu **implicit rejection** khi sai nội dung đúng length.
- [ ] ML-DSA-65 tạo **3.309 byte signature**, `verify` đúng cho message gốc.
- [ ] Sửa message hoặc dùng sai public key làm `Signature.verify` thất bại.
- [ ] HKDF tạo AES key theo `salt`, `info` và **domain separation**.
- [ ] AES-GCM dùng nonce **12 byte mới cho mỗi lần mã hóa với một key**, tag **128 bit** và AAD nhất quán.
- [ ] Round-trip AES-GCM khôi phục đúng UTF-8 plaintext.
- [ ] Sửa ciphertext hoặc tag khiến **`AEADBadTagException`**; không công bố plaintext khi tag sai.
- [ ] Signed transcript bao gồm **suite/context, ML-KEM ciphertext, salt, nonce và encrypted payload**.
- [ ] Không in key bytes/private keys/derived secrets hoặc signature secret material vào logs.
- [ ] Chương trình có **fail-fast assertions** không phụ thuộc `-ea`, in `ALL TESTS PASS` chỉ khi mọi test đạt.
- [ ] Đã lưu giới hạn của bài lab: thiếu PKI, replay policy, key rotation và protocol interoperability.
- [ ] Nếu triển khai sản phẩm mới, ưu tiên **JDK còn được vá bảo mật và protocol được chuẩn hóa**, không giữ API preview của JDK 24.
- [ ] Đối chiếu FIPS 203/204, RFC 5869, RFC 9935 và tài liệu JCA đúng phiên bản khi cần interop.

## 13. Tự kiểm tra: câu hỏi và đáp án ngắn

**1. Vì sao phải bật `--enable-preview` trên JDK 24 nhưng không phải trên JDK 25 cho bài này?**

Vì `javax.crypto.KDF` và `HKDFParameterSpec` được giới thiệu như **preview bởi JEP 478 (Java 24)**, sau đó **final bởi JEP 510 (Java 25)**. Các primitive ML-KEM/ML-DSA **đã được triển khai chính thức trong Java 24**, không phải nguyên nhân phải bật preview.

**2. `KEM.Encapsulated.key()` và `encapsulation()` khác nhau thế nào?**

`key()` là **shared secret** cần giữ kín và dùng với KDF; `encapsulation()` là **ciphertext KEM** phải đưa cho receiver để decapsulate. **Không gửi `key().getEncoded()` qua mạng**.

**3. Vì sao test HKDF so bytes nhưng test ML-DSA phải gọi `verify`?**

HKDF có **known-answer vector xác định** cho bộ input RFC 5869, nên so expected bytes. ML-DSA signatures/key pairs có thể dùng randomness; điều cần kiểm tra là **tính hợp lệ của chữ ký với message và public key**, không phải các lần ký có byte bằng nhau.

**4. Ciphertext ML-KEM bị sửa nhưng `decapsulate` không ném lỗi: có an toàn không?**

ML-KEM có **implicit rejection**. Không thể dùng “không exception” làm bằng chứng peer đã xác thực hoặc ciphertext đúng. Phải kiểm tra **AEAD tag, signature/handshake authentication và key confirmation** theo protocol.

**5. Chữ ký ML-DSA hợp lệ có chứng minh sender là người dùng được phép không?**

Chưa. Receiver cần **public key tin cậy đã được gắn với danh tính**. Nếu tự lấy public key từ dữ liệu attacker gửi, `verify=true` chỉ chứng minh signature khớp khóa ấy.

**6. KDF có thay cho thuật toán hash password không?**

Không. HKDF được thiết kế để dẫn xuất keys từ **input keying material có entropy phù hợp**. Passwords có entropy thấp cần password KDF/chính sách phù hợp, không lấy HKDF một lần làm chuẩn hash password.

**7. Một bài lab chứa KEM, KDF, ML-DSA và AES-GCM có thể đem thẳng lên Internet như một secure protocol không?**

Không. Nó **chưa có** chuẩn wire format, peer authentication, replay protection, session state, key rotation, failure handling, audit và review giao thức.

**8. Có thể kết luận TLS của Java 24 đã sử dụng ML-KEM qua test này không?**

Không. Bài thử **JCA/JCE primitives**; TLS hybrid cần **SunJSSE/provider implementation** hỗ trợ named groups và kiểm tra handshake trên kết nối thật.

## 14. Kết luận

Bài thực hành tạo ra **ba nhóm bằng chứng độc lập**: một **kết quả xác định** từ **HKDF RFC 5869**, các **bất biến và round-trip** của **ML-KEM**, cùng **chữ ký hợp lệ/không hợp lệ** của **ML-DSA**. Khi kết hợp chúng với **AES-GCM**, người học có thể kiểm tra việc giữ bí mật shared secret, dẫn xuất khóa theo ngữ cảnh, xác thực transcript và phát hiện ciphertext bị sửa **mà không cần in ra bất kỳ khóa bí mật nào**.

Kiến thức còn áp dụng hiện nay là **sử dụng JCA/JCE providers, tiêu chuẩn FIPS 203/204, HKDF theo RFC 5869, API KDF đã final ở JDK 25 và kiểm tra lỗi tại các lớp authentication phù hợp**. Không nên giữ dependency vào **preview KDF JDK 24** hay dùng code lab để tự thiết kế một giao thức production.

## Tài liệu tham khảo chính thức

- [JEP 478 — Key Derivation Function API (Preview)](https://openjdk.org/jeps/478) — KDF trong Java 24 là **preview**.
- [JEP 510 — Key Derivation Function API](https://openjdk.org/jeps/510) — **final trong JDK 25**, giữ nguyên API từ preview JDK 24.
- [JEP 496 — Quantum-Resistant Module-Lattice-Based Key-Encapsulation Mechanism](https://openjdk.org/jeps/496) — ML-KEM trong Java 24.
- [JEP 497 — Quantum-Resistant Module-Lattice-Based Digital Signature Algorithm](https://openjdk.org/jeps/497) — ML-DSA trong Java 24.
- [Oracle JDK 24 — KDF](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/javax/crypto/KDF.html) — preview contract, `deriveData`, `deriveKey` và provider selection.
- [Oracle JDK 24 — HKDFParameterSpec](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/javax/crypto/spec/HKDFParameterSpec.html) — `ofExtract()`, `addIKM()`, `addSalt()`, `thenExpand()`.
- [Oracle JDK 24 — KEM](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/javax/crypto/KEM.html) — encapsulator/decapsulator.
- [Oracle JDK 24 — KEM.Encapsulator](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/javax/crypto/KEM.Encapsulator.html) — `encapsulationSize()`, `secretSize()` và `encapsulate()`.
- [Oracle JDK 24 — KEM.Decapsulator](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/javax/crypto/KEM.Decapsulator.html) — `decapsulate()` và `DecapsulateException`.
- [Oracle JDK 24 — NamedParameterSpec](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/security/spec/NamedParameterSpec.html) — các hằng ML-KEM và ML-DSA.
- [Oracle JDK 24 — Security Standard Algorithm Names](https://docs.oracle.com/en/java/javase/24/docs/specs/security/standard-names.html) — algorithm names chuẩn cho KDF/KEM/Signature.
- [Oracle JDK 24 — JDK Providers](https://docs.oracle.com/en/java/javase/24/security/oracle-providers.html) — support ML-KEM, ML-DSA và HKDF providers.
- [Oracle JDK 24 — Preview Features](https://docs.oracle.com/en/java/javase/24/language/preview-language-and-vm-features.html) — compile/run flags cho preview.
- [Oracle JDK 25 — KDF](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/KDF.html) — API đã **final**.
- [Inside Java — JDK 24 Security Enhancements](https://inside.java/2025/04/08/jdk24-security-enhancements/) — JEP 496/497 và cách dùng signatures.
- [Inside Java — JDK 25 Security Enhancements](https://inside.java/2025/09/24/jdk25-security-enhancements/) — xác nhận KDF final ở JDK 25, không thay API.
- [NIST FIPS 203 — ML-KEM](https://csrc.nist.gov/pubs/fips/203/final) — ba parameter sets và kích thước ciphertext.
- [NIST FIPS 204 — ML-DSA](https://csrc.nist.gov/pubs/fips/204/final) — ba parameter sets và kích thước chữ ký.
- [RFC 5869 — HKDF](https://www.rfc-editor.org/rfc/rfc5869.html) — **Appendix A.1** bộ dữ liệu IKM/salt/info, PRK và OKM được dùng trong lab.
- [RFC 9935 — ML-KEM in Certificates](https://www.rfc-editor.org/rfc/rfc9935.html) — biểu diễn key theo PKIX và OIDs (xuất bản 2026).
- [RFC 10024 — Post-Quantum Traditional Hybrid Key Agreement for TLS 1.3](https://www.rfc-editor.org/rfc/rfc10024.html) — các nhóm hybrid TLS 1.3 (2026).
- [JEP 527 — Post-Quantum Hybrid Key Exchange for TLS 1.3](https://openjdk.org/jeps/527) — tích hợp TLS hybrid trong JDK 27.
- [RFC 5116 — Authenticated Encryption with Associated Data](https://www.rfc-editor.org/rfc/rfc5116.html) — mô hình nonce/AAD/AEAD để giải thích các phép kiểm tra GCM.
- [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) — chọn JDK được hỗ trợ và cập nhật bảo mật.
