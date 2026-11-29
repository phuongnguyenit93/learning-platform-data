# JEP 496: Triển khai ML-KEM kháng lượng tử trong JDK 24

> **Module:** `JAVA_VERSION_JAVA24` · **Chương:** Trao đổi khóa ML-KEM.
>
> **Mục tiêu:** hiểu vì sao ML-KEM xuất hiện trong JDK 24, mô hình encapsulation/decapsulation, ba bộ tham số FIPS 203, API Java bảo đảm tương thích phiên bản, cách đưa shared secret vào thiết kế mã hóa đúng, các giới hạn xác thực và những thay đổi liên quan trên JDK mới.

**Trạng thái hiện hành (29/11/2026):** **JEP 496 — Quantum-Resistant Module-Lattice-Based Key-Encapsulation Mechanism** bổ sung **triển khai ML-KEM chuẩn hóa theo NIST FIPS 203** vào **JDK 24**. Ba bộ tham số **ML-KEM-512**, **ML-KEM-768**, **ML-KEM-1024** được cung cấp qua JCA/JCE, gồm `KeyPairGenerator`, `KeyFactory` và `javax.crypto.KEM`. Đây là **tính năng chuẩn**, **không phải preview** và **không cần `--enable-preview`**. Hỗ trợ tiếp tục có trên các JDK mới hơn; khả năng hiện diện ở các bản LTS cũ có thể khác theo **vendor/backport**.

**Giới hạn cần nắm:** ML-KEM giúp hai bên tạo một **shared secret** dù chỉ truyền **public key** và **encapsulation message** qua kênh không bảo mật. ML-KEM **không** tự mã hóa dữ liệu ứng dụng, **không** cung cấp chữ ký số/xác thực danh tính, và việc có thuật toán trong JDK **không** có nghĩa mọi kết nối TLS tự động chuyển sang hậu lượng tử. **JDK 27 mới tích hợp hybrid key exchange ML-KEM vào SunJSSE TLS 1.3 (JEP 527)**; cần phân biệt hai mốc này khi thiết kế và triển khai.

## 1. Bài toán: thiết lập khóa trước nguy cơ máy tính lượng tử

Trong nhiều giao thức hiện tại, hai bên cần tạo một khóa đối xứng chung để mã hóa dữ liệu bằng AES-GCM hoặc một cơ chế AEAD khác. Khó khăn là hai bên chưa có một secret chung khi bắt đầu kết nối.

Cách truyền thống dùng RSA key transport hay thỏa thuận khóa ECDH có những giả định toán học mà máy tính lượng tử đủ mạnh, nếu xuất hiện, có thể phá vỡ. Dữ liệu nhạy cảm được ghi lại **hôm nay** có thể bị giải mã **sau này** (*harvest now, decrypt later*) nếu kẻ tấn công lưu được transcript và tương lai phá được phần trao đổi khóa.

**ML-KEM** là cơ chế *Key Encapsulation Mechanism* dựa trên bài toán **module lattice**, được chuẩn hóa trong **FIPS 203** nhằm chống lại lớp tấn công lượng tử đã biết. Tên ML-KEM là tên chuẩn NIST; tài liệu cũ có thể gọi tiền thân là CRYSTALS-Kyber, nhưng **không mặc nhiên coi mọi định dạng và implementation Kyber thử nghiệm là tương thích bit-for-bit với FIPS 203**.

Điểm thiết kế thực tế:

- Khi chuyển sang ML-KEM, chúng ta bảo vệ **quá trình thiết lập secret**, không thay thế toàn bộ AES-GCM, mTLS, PKI, KDF, kiểm soát phiên hay hệ thống quản lý khóa.
- Sử dụng ML-KEM đúng giúp giảm rủi ro trước một loại máy tính lượng tử trong tương lai, **không chứng minh một hệ thống đã hoàn toàn “quantum-safe”**.
- Một giao thức production phải có **xác thực public key**, **ràng buộc transcript/ngữ cảnh**, cơ chế **KDF** và **mã hóa/xác thực dữ liệu**, chứ không chỉ một lời gọi `KEM.encapsulate()`.

## 2. Phân biệt KEM với trao đổi khóa và mã hóa thông thường

**KEM** gồm ba thao tác chuẩn:

1. **Key generation** — bên nhận tạo cặp khóa bất đối xứng `(pk, sk)`.
2. **Encapsulation** — bên gửi dùng `pk` để sinh ngẫu nhiên `sharedSecret` và `encapsulation` (còn gọi là *KEM ciphertext*).
3. **Decapsulation** — bên nhận dùng `sk` và `encapsulation` để khôi phục **cùng sharedSecret**.

```text
   BÊN NHẬN (Receiver)                         BÊN GỬI (Sender)
   ──────────────────                          ────────────────
   KeyGen ML-KEM
     ├── publicKey (pk) ────────────────────────> nhận pk đã xác thực
     └── privateKey (sk) [giữ bí mật]                   │
                                                       │ Encapsulate(pk)
                                                       ├── sharedSecret A [giữ bí mật]
                                                       └── encapsulation / KEM ciphertext
                   <───────────────────────────────────────┘
     │
   Decapsulate(sk, encapsulation)
     └── sharedSecret B [giữ bí mật]

   sharedSecret A == sharedSecret B
               │
               ▼
       KDF có salt/info/context
               │
               ▼
       Khóa AEAD (ví dụ AES-GCM)
               │
               ▼
     Bảo vệ dữ liệu và transcript giao thức
```

| Thành phần | Có thể gửi qua mạng? | Ý nghĩa |
| --- | --- | --- |
| `publicKey` | Có, **nhưng phải xác thực nguồn** | Để bên gửi encapsulate |
| `privateKey` | **Không** | Chỉ bên nhận dùng decapsulate |
| `encapsulation` | Có | Thông điệp KEM để bên nhận khôi phục secret |
| `sharedSecret` | **Không** | Input cho KDF hoặc key schedule; không log/xuất công khai |
| `salt`, `info` của KDF | Thường có thể công khai tùy thiết kế | Ràng buộc khóa với phiên/giao thức và bối cảnh cụ thể |
| Ciphertext của AEAD | Có | Dữ liệu đã được mã hóa/xác thực bằng khóa phát sinh |

Điểm khác biệt với *KeyAgreement*: trong KEM, **bên encapsulate tạo ra shared secret và thông điệp encapsulation** bằng public key của bên nhận; bên nhận dùng private key để khôi phục. Không mô tả `KEM` như một `Cipher` mã hóa trực tiếp toàn bộ plaintext.

## 3. JEP 496 đã thêm những gì vào Java 24?

`javax.crypto.KEM` là API **đã được giới thiệu từ JDK 21 (JEP 452)**, nên **lớp KEM không phải thành phần mới của JEP 496**. Điều mới ở **JDK 24** là implementation ML-KEM trong provider **SunJCE** và các thuật toán/parameter set tương ứng qua các engine JCA/JCE.

| Engine Java | Vai trò ML-KEM | Tên cần chú ý |
| --- | --- | --- |
| `java.security.KeyPairGenerator` | Sinh public/private key | `"ML-KEM"`, hoặc `"ML-KEM-512"`, `"ML-KEM-768"`, `"ML-KEM-1024"` |
| `java.security.spec.NamedParameterSpec` | Chọn bộ tham số khi khởi tạo key generator | `ML_KEM_512`, `ML_KEM_768`, `ML_KEM_1024` |
| `javax.crypto.KEM` | Tạo encapsulator hoặc decapsulator | `KEM.getInstance("ML-KEM")` |
| `KEM.Encapsulator` | Sinh shared secret + encapsulation | `encapsulate()` |
| `KEM.Decapsulator` | Khôi phục shared secret từ encapsulation | `decapsulate(byte[])` |
| `KEM.Encapsulated` | Kết quả phía gửi | `key()`, `encapsulation()`, `params()` |
| `java.security.KeyFactory` | Decode/translate public/private keys | `"ML-KEM"` và encoded key specs phù hợp |

JEP 496 sử dụng các **standard algorithm names** của Java Security. Có thể yêu cầu trực tiếp `KeyPairGenerator.getInstance("ML-KEM-768")`; để làm rõ cấu hình và thuận lợi khi triển khai, bài này chọn `KeyPairGenerator.getInstance("ML-KEM")` + `NamedParameterSpec.ML_KEM_768`.

**Không cố định provider khi không cần:** nên gọi `getInstance("ML-KEM")` thay vì luôn chỉ định `"SunJCE"`. Provider mặc định được chọn theo JCA/JCE provider configuration; ứng dụng triển khai với FIPS provider, HSM hoặc runtime đặc thù phải kiểm tra provider thực tế có hỗ trợ engine và key representation tương ứng.

### 3.1. Đây là tính năng chuẩn, không phải preview

Trên JDK 24:

```bash
java --version
javac --version
javac --release 24 MlKemDemo.java
java MlKemDemo
```

Không cần `--enable-preview` cho **ML-KEM**. Đừng nhầm với **KDF API**: `javax.crypto.KDF` ở **JDK 24** thuộc **JEP 478 preview**, còn `KEM` và ML-KEM đều dùng được theo đường API chuẩn. **JDK 25 (JEP 510)** chuẩn hóa KDF API, nên cách viết tầng dẫn xuất khóa có thể khác tùy runtime; không mang ví dụ preview của JDK 24 sang JDK khác mà không kiểm tra.

## 4. Ba bộ tham số FIPS 203

NIST định nghĩa ba parameter sets có mức an toàn và kích thước khác nhau:

| Bộ tham số | Mức an toàn NIST | Public/encapsulation key raw (byte) | Private/decapsulation key raw (byte) | Encapsulation ciphertext (byte) | Shared secret (byte) |
| --- | --- | ---: | ---: | ---: | ---: |
| **ML-KEM-512** | Category 1 | 800 | 1.632 | 768 | 32 |
| **ML-KEM-768** | Category 3 | 1.184 | 2.400 | 1.088 | 32 |
| **ML-KEM-1024** | Category 5 | 1.568 | 3.168 | 1.568 | 32 |

**Các cột raw** theo FIPS 203, **không phải độ dài `PublicKey.getEncoded()` hoặc `PrivateKey.getEncoded()`** của Java. Những API này thông thường cung cấp cấu trúc **X.509 SubjectPublicKeyInfo** hoặc **PKCS #8** với metadata/ASN.1 overhead; đặc biệt định dạng PKCS #8 private key còn có thay đổi mặc định từ JDK 27. **Không** lấy `getEncoded().length` rồi so trực tiếp với các con số raw để kết luận provider sai.

**Tên 512/768/1024 không biểu thị số bit của shared secret**; shared secret của ba sets đều có độ dài **32 byte**. Mức an toàn Category 1/3/5 là phân loại của NIST, không thể suy giản đơn thành “512-bit”, “768-bit” hay “1024-bit security”.

### 4.1. Chọn parameter set nào?

- **ML-KEM-512:** key/message nhỏ hơn, thấp nhất trong ba mức an toàn được FIPS 203 chuẩn hóa; chỉ chọn khi đáp ứng chính sách bảo mật và mô hình đe dọa.
- **ML-KEM-768:** cân bằng mức an toàn và chi phí, được dùng trong nhiều triển khai **hybrid TLS 1.3** hiện hành (ví dụ `X25519MLKEM768`).
- **ML-KEM-1024:** mức an toàn cao hơn, đổi lại key/ciphertext và lượng tính toán lớn hơn; phù hợp nếu chính sách yêu cầu.

Chọn theo **chính sách bảo mật, chuẩn giao thức, khả năng tương thích đối tác và benchmark**. Không tự quyết định “luôn dùng lớn nhất vì chắc chắn tốt nhất” nếu điều đó khiến handshake, MTU, memory hoặc hạ tầng mạng không đáp ứng được.

## 5. Ví dụ Java hoàn chỉnh: tạo và khôi phục shared secret

Đoạn code sau **biên dịch với JDK 24** mà không dùng preview. Mọi thao tác diễn ra trong **một process để minh họa**; thực tế sender và receiver có thể ở hai máy khác nhau. Chương trình **không in khóa bí mật**.

**Tệp:** `MlKemDemo.java`

```java
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.MessageDigest;
import java.security.spec.NamedParameterSpec;
import java.util.Arrays;
import javax.crypto.KEM;
import javax.crypto.SecretKey;

public class MlKemDemo {
    public static void main(String[] args) throws Exception {
        // Receiver: tạo cặp khóa ML-KEM-768.
        KeyPairGenerator generator =
                KeyPairGenerator.getInstance("ML-KEM");
        generator.initialize(NamedParameterSpec.ML_KEM_768);
        KeyPair receiverKeys = generator.generateKeyPair();

        // Sender: chỉ cần public key đã được xác thực của receiver.
        KEM kem = KEM.getInstance("ML-KEM");
        KEM.Encapsulator sender =
                kem.newEncapsulator(receiverKeys.getPublic());
        KEM.Encapsulated message = sender.encapsulate();

        // Chỉ gửi encapsulation bytes, không gửi shared secret.
        byte[] transmitted = message.encapsulation();
        SecretKey senderSecret = message.key();

        // Receiver: dùng private key để khôi phục secret.
        KEM.Decapsulator receiver =
                kem.newDecapsulator(receiverKeys.getPrivate());
        SecretKey receiverSecret = receiver.decapsulate(transmitted);

        byte[] a = senderSecret.getEncoded();
        byte[] b = receiverSecret.getEncoded();
        try {
            if (!MessageDigest.isEqual(a, b)) {
                throw new IllegalStateException("Shared secrets differ");
            }
            System.out.println("KEM algorithm: " + kem.getAlgorithm());
            System.out.println("Encapsulation bytes: " + transmitted.length);
            System.out.println("Shared secret bytes: " + a.length);
            System.out.println("Both sides agree: true");
        } finally {
            // Xóa các BẢN SAO bytes mà ví dụ này đang nắm giữ.
            Arrays.fill(a, (byte) 0);
            Arrays.fill(b, (byte) 0);
        }
    }
}
```

Biên dịch và chạy **bằng cùng JDK 24**:

```bash
javac --release 24 MlKemDemo.java
java MlKemDemo
```

Với provider chuẩn, có thể thấy:

```text
KEM algorithm: ML-KEM
Encapsulation bytes: 1088
Shared secret bytes: 32
Both sides agree: true
```

Giá trị **1.088 byte** tương ứng bộ tham số **ML-KEM-768**. Chương trình chỉ kiểm tra **hai bên cùng nhận được một secret**; nó **không** chứng minh có xác thực peer, bảo mật kênh, hay xử lý chống replay. `MessageDigest.isEqual` dùng để so sánh bytes trong bài thử; trong giao thức production không truyền shared secrets ra ngoài để so sánh.

**Vì sao có `Arrays.fill`?** `getEncoded()` tạo bytes trên heap; xóa những bản sao tạm khi xong là thực hành có ích nhưng **không bảo đảm** xóa mọi bản secret từng tồn tại trong JVM/provider/GC memory. Muốn bảo đảm key protection phải chọn provider/HSM, key handling và threat model phù hợp. Không chuyển secret sang `String`, không log `getEncoded()` và không lưu key trực tiếp trong metric/tracing.

### 5.1. Thay đổi parameter set

Một cách rõ ràng:

```java
var generator = KeyPairGenerator.getInstance("ML-KEM");
generator.initialize(NamedParameterSpec.ML_KEM_512);
// hoặc NamedParameterSpec.ML_KEM_768 / ML_KEM_1024
```

Hoặc dùng tên thuật toán cụ thể nếu provider hỗ trợ:

```java
var generator = KeyPairGenerator.getInstance("ML-KEM-1024");
var pair = generator.generateKeyPair();
```

SunJCE JDK 24 mặc định dùng **ML-KEM-768** nếu `KeyPairGenerator("ML-KEM")` chưa được khởi tạo bằng parameters, nhưng code ứng dụng nên **chọn tường minh** để kết quả không dựa vào mặc định của provider hoặc nhầm lẫn chính sách.

## 6. Vì sao KEM không thay thế xác thực và mã hóa dữ liệu?

KEM cho shared secret A/B giống nhau nếu public/private key và encapsulation tương ứng. Nhưng **bất cứ ai biết public key cũng có thể tạo một encapsulation mới và biết shared secret tương ứng của chính họ**. Vì vậy KEM tự nó **không chứng minh sender là ai**.

Một thiết kế ứng dụng an toàn phải xử lý:

1. **Xác thực public key** (PKI, certificate, key pinning, authenticated channel hoặc một cơ chế tin cậy rõ ràng); nếu không, man-in-the-middle có thể đưa public key khác.
2. **Key derivation** bằng KDF chuẩn có context separation, salt/label/transcript binding để sinh khóa phiên với mục đích cụ thể.
3. **Mã hóa và xác thực dữ liệu** bằng AEAD như AES-GCM với IV/nonce đúng quy tắc.
4. **Replay/session binding**: nonce, session IDs, transcript hash và key rotation tùy giao thức.
5. **Error handling**: malformed messages, cắt ghép payload, thất bại giải mã; không giả định mọi ciphertext bị sửa sẽ luôn gây exception tại bước KEM.
6. **Hybrid design** nếu chính sách yêu cầu duy trì cả bảo đảm từ thuật toán cổ điển và ML-KEM.

```text
               [authenticated receiver public key]
                           │
                  ML-KEM encapsulate
                           │
                shared secret + ct_kem
                           │
               KDF + transcript/context
                           │
                      AEAD key
                           │
          AES-GCM encrypt(payload, unique nonce)
                           │
   gửi ct_kem + nonce + ciphertext + authentication tag
```

Nếu kẻ tấn công sửa `ct_kem`, receiver có thể nhận secret **khác** (với một số đầu vào ML-KEM đúng kích thước nhưng không khớp) mà không nhất thiết có `DecapsulateException` ngay lập tức. **Phát hiện sự không khớp bằng xác thực ở tầng giao thức/AEAD**, không lấy “decapsulation không ném lỗi” làm bằng chứng ciphertext hợp lệ/peer đã được xác thực.

## 7. Dẫn xuất khóa đúng cách: lưu ý riêng giữa JDK 24 và JDK 25+

`KEM.Encapsulated.key()` và `KEM.Decapsulator.decapsulate(...)` trả `SecretKey` của KEM, với thuật toán **`"Generic"`** cho overload không tham số. Nó được dùng làm **input keying material**, không mặc nhiên là khóa AES-GCM đã được gắn với session protocol.

Về mặt thiết kế, có thể dùng **HKDF-SHA256** để dẫn xuất một khóa AEAD:

```text
IKM  = ML-KEM shared secret (32 bytes)
salt = public per-session salt (đúng yêu cầu giao thức)
info = protocol label || version || handshake transcript / identities
OKM  = HKDF-SHA256(IKM, salt, info, keyLength)
AES key = OKM (kích thước đúng policy)
```

**Trạng thái API:** trên **JDK 24**, lớp `javax.crypto.KDF` là **preview** (JEP 478). Không trộn nó vào ví dụ ML-KEM **chuẩn không preview** ở mục 5; nếu thật sự dùng `KDF` trên JDK 24 phải biên dịch/chạy với `--enable-preview`, còn trên **JDK 25+** API đã chuẩn (JEP 510).

Ví dụ minh họa **trên JDK 25+** để dẫn xuất AES-256 từ bytes `ikm` do KEM trả về:

```java
import javax.crypto.KDF;
import javax.crypto.SecretKey;
import javax.crypto.spec.HKDFParameterSpec;

static SecretKey deriveAesKey(
        byte[] ikm, byte[] salt, byte[] context)
        throws Exception {
    KDF kdf = KDF.getInstance("HKDF-SHA256");
    var params = HKDFParameterSpec.ofExtract()
            .addIKM(ikm)
            .addSalt(salt)
            .thenExpand(context, 32);
    return kdf.deriveKey("AES", params);
}
```

Đoạn này là một **method minh họa trong class có import tương ứng**, không phải file Java độc lập. Trong production, `salt`, `context`, thuật toán AEAD và cách kết hợp transcript cần được chỉ định bởi **giao thức chuẩn đã được phân tích**. Không tự thiết kế giao thức chỉ từ việc ghép ví dụ KEM và HKDF.

## 8. Tái tạo public/private key từ dữ liệu encoded

Trong hệ thống thực, public key được phân phối qua API, certificate, registry, hoặc bản tin giao thức; private key phải nằm trong kho bí mật thích hợp. Java có thể dùng `KeyFactory` để khôi phục key object từ encoded forms.

Ví dụ **chỉ cho phép chia sẻ public key**:

```java
import java.security.KeyFactory;
import java.security.PublicKey;
import java.security.spec.X509EncodedKeySpec;

// Receiver đã tạo pair và xuất public key có định dạng X.509/SPKI.
byte[] publicKeyBytes = pair.getPublic().getEncoded();

// Sender nhận bytes từ nguồn được xác thực.
KeyFactory factory = KeyFactory.getInstance("ML-KEM");
PublicKey restored =
        factory.generatePublic(new X509EncodedKeySpec(publicKeyBytes));
```

Đoạn này là **một phần của method đã có biến `pair`**, không biên dịch độc lập. Public key có thể công khai, nhưng phải **xác thực nguồn** trước khi dùng `restored` để encapsulate.

Phía nhận, trường hợp cần lưu private key qua JCA encoding:

```java
import java.security.KeyFactory;
import java.security.PrivateKey;
import java.security.spec.PKCS8EncodedKeySpec;

// Chỉ minh họa format: KHÔNG ghi plain privateKeyBytes vào log hoặc file.
KeyFactory factory = KeyFactory.getInstance("ML-KEM");
PrivateKey restoredPrivate = factory.generatePrivate(
        new PKCS8EncodedKeySpec(privateKeyBytes));
```

Trong ví dụ, `privateKeyBytes` là một biến đã có sẵn chứa private key PKCS #8 được bảo vệ bằng cơ chế lưu trữ an toàn. **PKCS #8 chỉ định dạng serialization, không tự mã hóa hay bảo vệ bí mật**. Khi lưu private key, phải dùng keystore/khóa mã hóa, HSM hoặc cơ chế bảo vệ phù hợp và đặt chính sách access/rotation/audit.

### 8.1. Tương thích PKCS #8 thay đổi trong JDK 27

Một thay đổi **rất đáng lưu ý khi nâng cấp ML-KEM**: JDK 27 hỗ trợ encoding private key mới theo **RFC 9935**, bao gồm `seed`, `expandedKey` và `both`. Đối với **ML-KEM private key**, JDK 24–26 mặc định sử dụng dạng tương đương **`expandedKey`**, còn **JDK 27 mặc định đổi sang `seed`**.

Hệ quả:

- JDK 27 **đọc được** private keys được tạo bằng dạng cũ.
- Bản JDK cũ **có thể không đọc được** ML-KEM private keys được JDK 27 encode với default mới.
- Nếu cần trao đổi key với runtime JDK 24–26, JDK 27 cung cấp thuộc tính **`jdk.mlkem.pkcs8.encoding`** (security property hoặc system property) với giá trị `expandedKey`.
- Có thể dùng `KeyFactory.translateKey` để tạo representation có encoding phù hợp theo property được đặt; cần test round-trip giữa các JDK và provider.

Ví dụ đặt **system property** trong tiến trình JDK 27 khi cần phát hành private key compatible với runtime cũ:

```bash
# Chỉ dùng khi có nhu cầu tương thích PKCS #8 với JDK cũ.
java -Djdk.mlkem.pkcs8.encoding=expandedKey -jar app.jar
```

Không đặt thuộc tính chỉ để “bật ML-KEM”; nó liên quan **encoding private key**, không chọn độ mạnh thuật toán hay bản chất của encapsulation. Với một định dạng key của hệ thống, nên lưu metadata algorithm, parameter set, encoding version, provider và tập hợp runtime được hỗ trợ.

## 9. ML-KEM và TLS: JEP 496 khác JEP 527

Một ứng dụng có thể gọi `KEM.getInstance("ML-KEM")` trên **JDK 24** mà **JSSE/TLS của JDK 24 vẫn chưa tự đàm phán ML-KEM trong TLS 1.3**. JEP 496 cung cấp **cryptographic primitive**, không tự bổ sung một TLS named group.

**Từ JDK 27, JEP 527 — Post-Quantum Hybrid Key Exchange for TLS 1.3** tích hợp ML-KEM và ECDHE vào **SunJSSE**:

| TLS 1.3 named group | Thành phần cổ điển | Thành phần hậu lượng tử |
| --- | --- | --- |
| **X25519MLKEM768** | ECDHE X25519 | ML-KEM-768 |
| **SecP256r1MLKEM768** | ECDHE secp256r1 | ML-KEM-768 |
| **SecP384r1MLKEM1024** | ECDHE secp384r1 | ML-KEM-1024 |

Trong cấu hình mặc định **JDK 27 SunJSSE**, `X25519MLKEM768` là named group được ưu tiên và cung cấp theo mặc định. **Hybrid chỉ được đàm phán nếu hai đầu cùng hỗ trợ và chấp nhận nhóm tương ứng**; khi server/peer chưa hỗ trợ, kết nối có thể chọn nhóm cổ điển theo chính sách. Không mô tả “JDK 27 = mọi kết nối TLS chắc chắn dùng PQC”.

Nếu ứng dụng dùng `javax.net.ssl`, `HttpClient` với SunJSSE, kiểm tra:

- `jdk.tls.namedGroups` hoặc `SSLParameters.setNamedGroups(...)` có đang ghi đè mặc định và **loại hybrid group ra không**?
- TLS termination có xảy ra tại load balancer/proxy dùng thư viện khác không?
- Client/server có cùng hỗ trợ hybrid group và TLS 1.3 không?
- Hạ tầng mạng có xử lý gói handshake lớn hơn do ML-KEM public keys không?
- Giao thức vẫn có **xác thực certificate/peer** phù hợp chứ?

Quan sát thử với JDK 27:

```bash
java -Djavax.net.debug=ssl:handshake -jar tls-client.jar
```

Trong log handshake, tìm **named group `x25519mlkem768` ở `ServerHello.key_share`**, không chỉ tìm chuỗi trong `ClientHello`: client **đề xuất** chưa chứng minh server **đã chọn**. Cần bảo vệ/giới hạn log TLS vì có thể chứa thông tin nhạy cảm.

**Quan trọng:** hỗ trợ TLS hybrid có thể đã được **backport** cho một số JDK LTS được vendor duy trì. Do đó, khi làm ứng dụng production hãy kiểm tra **phiên bản update, vendor và JSSE provider thực tế** thay vì chỉ suy từ Java major version. Không xây một handshake tùy biến nếu sản phẩm đã có giao thức TLS đã được kiểm chứng đáp ứng yêu cầu.

## 10. ML-KEM không phải ML-DSA, RSA hay “mã hóa bất kỳ”

| Công nghệ | Công dụng | Có trong JDK 24? | Nhận xét |
| --- | --- | --- | --- |
| **ML-KEM (FIPS 203, JEP 496)** | Tạo shared secret qua encapsulation | **Có** | Cần KDF + authenticated protocol để bảo vệ phiên |
| **ML-DSA (FIPS 204, JEP 497)** | Chữ ký số hậu lượng tử | **Có** | API `Signature` và key generation, không phải KEM |
| **DHKEM (RFC 9180)** | KEM dựa trên Diffie-Hellman cổ điển | Có trong KEM API/provider thích hợp | Không mặc nhiên kháng lượng tử |
| **AES-GCM** | AEAD mã hóa và kiểm tra toàn vẹn dữ liệu | Có | Không tự thiết lập khóa giữa hai bên |
| **HKDF-SHA256** | Sinh khóa con từ keying material | KDF API preview JDK 24, chuẩn JDK 25+ | Cần salt/info/context được quy định đúng |
| **Hybrid ECDHE + ML-KEM trong TLS 1.3** | Kết hợp trao đổi khóa cổ điển và hậu lượng tử | **SunJSSE JDK 27/JEP 527**, không phải chỉ JEP 496 | Tùy hỗ trợ hai peer và provider |

**Chú ý về chứng nhận:** implementation hỗ trợ thuật toán **FIPS 203** không tự động đồng nghĩa runtime/provider đó đã được **FIPS 140-3 validated** trong mọi môi trường triển khai. Nếu tổ chức cần chứng nhận pháp lý hoặc HSM, phải kiểm chứng **module crypto/provider và cấu hình cụ thể**.

## 11. Không nên giả định lỗi ciphertext nào cũng làm decapsulation thất bại

Về phía giao thức, cần phân biệt:

- **Độ dài `encapsulation` sai**: `KEM.Decapsulator.decapsulate(...)` có thể ném `DecapsulateException` theo hợp đồng JCA khi message size không hợp lệ.
- **Ciphertext đúng kích thước nhưng bị sửa**: ML-KEM sử dụng cơ chế xử lý thất bại bảo vệ khỏi một số kiểu tấn công; decapsulation có thể tạo ra một shared secret **khác** và **không nhất thiết phát sinh exception** ở tầng KEM.
- **Sai private key hoặc không cùng parameter set**: KEM có thể không khởi tạo được hoặc sinh secret không phù hợp; các bước authenticated key confirmation/AEAD cần phát hiện sự không khớp.
- **Public key giả mạo**: hai bên vẫn có thể tạo ra secret, nhưng kẻ tấn công có thể đóng vai bên nhận nếu public key không được xác thực.

Vì vậy không dùng tiêu chí duy nhất `decapsulate` không ném exception làm bằng chứng **sender đã được xác thực**, và không tự xây protocol chỉ bằng cách so sánh secret bytes qua mạng.

### 11.1. Xử lý lỗi có cấu trúc

```java
import javax.crypto.DecapsulateException;
import javax.crypto.KEM;

// Một đoạn trong receiver đã có kem, privateKey và encapsulation.
try {
    var decapsulator = kem.newDecapsulator(privateKey);
    var key = decapsulator.decapsulate(encapsulation);
    // Dùng key trong KDF / authenticated key schedule.
} catch (DecapsulateException badMessage) {
    // Thông điệp KEM không hợp lệ ở tầng API.
    // Không tiết lộ chi tiết nhạy cảm ra response public.
    throw new SecurityException("Invalid key encapsulation", badMessage);
}
```

Ví dụ trên chưa xử lý mọi exception từ provider/key setup và không phải một file Java độc lập. Trong production, thống nhất error behavior, kiểm tra kích thước message trước khi cấp phát quá lớn, giới hạn tốc độ, và chống lộ thông tin qua log/thời gian phản hồi theo threat model.

## 12. Kiểm thử đúng: từ API đến hệ thống

### 12.1. Functional / API tests

1. Chạy vòng `KeyPairGenerator` → `encapsulate` → `decapsulate` với cả **512/768/1024** và xác minh hai secrets bằng nhau.
2. Kiểm tra `encapsulation.length` lần lượt là **768/1088/1568 byte**; kiểm tra shared secret là **32 byte**.
3. Với cùng receiver public key, hai lần `encapsulate` phải tạo material mới từ randomness; không mặc định hai encapsulations giống nhau.
4. Dùng `KeyFactory` round-trip public key `X509EncodedKeySpec` và private key `PKCS8EncodedKeySpec` trên các JDK mục tiêu.
5. Thử ciphertext thiếu bytes hoặc không đúng kích thước và xử lý `DecapsulateException`.
6. Thử sửa ciphertext cùng độ dài; xác minh **tầng AEAD/key confirmation** phát hiện secret mismatch, không đợi KEM luôn ném lỗi.
7. Kiểm tra provider thực tế với `sender.providerName()`, `receiver.providerName()` nếu cần troubleshooting. Không gắn cứng tên provider trừ khi chính sách yêu cầu.

### 12.2. Interoperability tests

- **JDK 24 ↔ JDK 25/26/27:** public key được encode bởi bên A có decode ở bên B không? Ciphertext có được decapsulate đúng không?
- **JDK 27 private-key PKCS #8:** kiểm thử encode **`seed`** và **`expandedKey`** khi tương tác với JDK 24–26; đừng để việc đổi default làm hỏng backup/restore.
- **JSSE JDK 27:** kiểm tra named group **được negotiate**, không chỉ enabled; test peer chưa hỗ trợ và custom `jdk.tls.namedGroups`.
- **JDK LTS có bản vá/backport:** xác nhận support từ provider và release notes cụ thể, không suy rằng tất cả JDK 21/17 đều có hoặc đều không có ML-KEM.
- **Security provider khác:** cùng standard names không đồng nghĩa mọi provider có cùng module validation, key storage, speed hoặc FIPS mode.

### 12.3. Performance / vận hành

| Chỉ số | Vì sao cần |
| --- | --- |
| Keypair generation time | Có thể tạo theo vòng đời certificate/session; phụ thuộc workload |
| Encapsulation/decapsulation latency p50/p95/p99 | Ảnh hưởng handshake hoặc request setup |
| Kích thước public key/ciphertext/handshake | Có thể tăng network packets, fragmentation, middlebox sensitivity |
| CPU theo OS/architecture | SHA-3 và CPU intrinsics/AVX-512 ảnh hưởng hiệu năng theo JDK build |
| SecureRandom latency và entropy | Cần kiểm tra phù hợp môi trường production |
| Memory/heap/GC | Key/message và provider operations có chi phí bộ nhớ |
| TLS negotiated groups và handshake errors | Cho biết quantum-resistant key exchange **thực sự** được sử dụng hay fallback |

Oracle JDK 27 có cải thiện **SHA-3 intrinsics** trên một số CPU x86_64 với AVX-512, giúp ML-KEM/ML-DSA nhanh hơn ở các benchmark tương ứng. **Không suy rằng mọi CPU/JDK mới nhanh lên cùng tỷ lệ**; đo với vendor/build/hardware thực tế.

## 13. Cấu hình, nâng cấp và quản lý khóa trong production

Một quy trình chuyển đổi thực tế:

1. **Lập danh sách giao thức và vòng đời secret**: TLS giữa services, message queue, file encryption, API gateway, certificate chain, HSM, backup và key rotation.
2. **Chọn threat model và chính sách PQC**: bảo vệ dữ liệu nhạy cảm dài hạn trước *harvest now, decrypt later*; xác định có cần hybrid bắt buộc không.
3. **Xác minh runtime/provider**: `java --version`, `KeyPairGenerator.getInstance("ML-KEM")`, `KEM.getInstance("ML-KEM")`, hỗ trợ bộ tham số và điều kiện FIPS/HSM.
4. **Chọn bộ tham số theo giao thức**: không tự ghép `ML-KEM-512` vào giao thức đòi `ML-KEM-768` mà không có negotiation/design.
5. **Dùng protocol đã chuẩn hóa** khi có thể: từ JDK 27, SunJSSE hỗ trợ TLS 1.3 hybrid; ứng dụng cần xác minh TLS termination và peer support thay vì tự tạo handshake.
6. **Thiết kế key protection**: private key không đi vào logs hoặc plaintext config; đặt permissions, rotation, backup/restore và audit.
7. **Kiểm thử mã hóa khóa liên phiên bản**: đặc biệt thay đổi PKCS #8 `seed` / `expandedKey` mặc định trên JDK 27.
8. **Theo dõi lỗi và triển khai từng bước**: handshake failures, negotiated groups, p99 latency, CPU, bandwidth; có chiến lược rollback được cấp quyền.
9. **Duy trì bản JDK được hỗ trợ**: JDK 24 không phải LTS; ưu tiên release/vendor có vá bảo mật và khả năng PQC cần thiết.

**Không đồng nhất “ML-KEM được tích hợp” với “toàn bộ stack đã an toàn trước lượng tử”**. Chữ ký certificates (RSA/ECDSA/ML-DSA), DNS/TLS terminators, hệ thống trust, vận hành keys và dữ liệu lưu trữ đều ảnh hưởng tới kế hoạch PQC.

## 14. Các nhận định sai thường gặp

| Nhận định sai | Cách hiểu đúng |
| --- | --- |
| “`javax.crypto.KEM` ra mắt trong JDK 24.” | KEM API có từ **JDK 21**; **ML-KEM implementation** được bổ sung ở JDK 24 |
| “ML-KEM chỉ là một tính năng preview.” | **JEP 496 là chuẩn**; `--enable-preview` không cần cho ML-KEM |
| “ML-KEM mã hóa trực tiếp file hoặc HTTP body.” | ML-KEM tạo **shared secret + encapsulation**; AEAD/KDF xử lý dữ liệu |
| “Chỉ cần public key là đã xác thực đối tác.” | Public key phải được **xác thực** bằng trust chain hoặc cơ chế tương ứng |
| “Dùng ML-KEM nghĩa là TLS 1.3 mặc nhiên hậu lượng tử ở JDK 24.” | **TLS hybrid SunJSSE** được đưa vào từ **JDK 27/JEP 527** (hoặc bản backport có kiểm chứng) |
| “ML-KEM-1024 là shared key 1024-bit.” | Shared secret của các sets đều **32 byte**, tên set không phải độ dài secret |
| “`PKCS8EncodedKeySpec` tự mã hóa private key.” | Đó là **encoding**, cần bảo vệ khóa bằng biện pháp riêng |
| “Ciphertext bị sửa chắc chắn ném `DecapsulateException`.” | Không phải mọi sửa đổi đều gây exception; phải có AEAD/key confirmation |
| “JDK 27 private key encoded dạng mới luôn đọc được trên JDK 24.” | JDK 27 đổi default sang **seed**; cần định dạng compatible và thử round-trip |
| “Có FIPS 203 nghĩa là mọi provider đã FIPS 140-3 validated.” | Hỗ trợ algorithm và chứng nhận module crypto là hai vấn đề khác nhau |
| “Đổi tên CRYSTALS-Kyber thành ML-KEM là bảo đảm mọi bytes tương thích.” | Phải xác minh **FIPS 203**, encoding, provider và protocol interop |
| “Sao chép shared secret ra log để debug là chấp nhận được.” | Không log secret/private key; dùng metrics, fingerprints không nhạy cảm và authenticated tests |

## 15. Bài tập thực hành

**Bài 1 — chạy ví dụ chuẩn JDK 24.** Biên dịch `MlKemDemo.java` với `--release 24` **không** bật preview, xác nhận encapsulation **1.088 byte** và secret **32 byte** cho ML-KEM-768.

**Bài 2 — so sánh tham số.** Chạy lần lượt `NamedParameterSpec.ML_KEM_512`, `ML_KEM_768`, `ML_KEM_1024`; ghi ciphertext sizes và kiểm tra shared secret length không đổi. So sánh với bảng FIPS 203.

**Bài 3 — lỗi và security.** Thay `encapsulation` bằng mảng có độ dài sai, bắt `DecapsulateException`. Sau đó sửa một byte mà vẫn giữ độ dài, giải thích tại sao authentication ở tầng giao thức vẫn cần thiết.

**Bài 4 — mã hóa khóa.** Khôi phục public key từ `X509EncodedKeySpec` bằng `KeyFactory` và chạy encapsulate. Nếu có môi trường test JDK 27, kiểm tra khác biệt `PrivateKey.getEncoded()` giữa `seed`/ `expandedKey` và khả năng decode trên JDK 24.

**Bài 5 — KEM vs KDF.** Trình bày vì sao `KEM.Encapsulated.key()` không thể thay thế toàn bộ HKDF + key schedule. Trên JDK 25+, thử `KDF.getInstance("HKDF-SHA256")` với salt/info được định nghĩa trong test protocol.

**Bài 6 — TLS hybrid.** Trên JDK 27 với hai endpoints SunJSSE có hỗ trợ `X25519MLKEM768`, bật debug handshake và xác định **ServerHello negotiated group**. Thử tắt hybrid ở một peer và giải thích khả năng fallback.

**Bài 7 — lựa chọn chính sách.** Một tổ chức phải bảo vệ dữ liệu trong 20 năm nhưng vẫn có một đối tác dùng TLS stack cũ. Đề xuất cách thử hybrid, xác thực chứng chỉ, bảo vệ key, phối hợp upgrade và quan sát rollback.

**Bài 8 — versioned encoding.** Giải thích vì sao ứng dụng chỉ chạy test với private key sinh trên JDK 24 có thể thất bại khi khôi phục private key do JDK 27 ghi theo default mới. Đưa ra chính sách xuất key compatible có kiểm soát.

## 16. Tài liệu chính thức và tài liệu còn áp dụng

1. [OpenJDK JEP 496 — Quantum-Resistant Module-Lattice-Based Key-Encapsulation Mechanism](https://openjdk.org/jeps/496): phạm vi triển khai ML-KEM trong JDK 24.
2. [Oracle JDK 24 — Release Notes (JEP 496)](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html): xác nhận ML-KEM là thay đổi của JDK 24.
3. [Inside Java — JDK 24 Security Enhancements](https://inside.java/2025/04/08/jdk24-security-enhancements/): SunJCE, KeyPairGenerator, KeyFactory và KEM API; các tham số được hỗ trợ.
4. [NIST FIPS 203 — Module-Lattice-Based Key-Encapsulation Mechanism](https://csrc.nist.gov/pubs/fips/203/final): đặc tả chính thức và các kích thước raw key/ciphertext.
5. [Oracle JDK 24 — KEM API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/javax/crypto/KEM.html) và [KEM.Decapsulator](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/javax/crypto/KEM.Decapsulator.html): phương thức encapsulation/decapsulation và hợp đồng errors.
6. [Oracle JDK 24 — NamedParameterSpec](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/security/spec/NamedParameterSpec.html) và [Java Security Standard Algorithm Names](https://docs.oracle.com/en/java/javase/24/docs/specs/security/standard-names.html): `ML_KEM_512/768/1024`, `ML-KEM`, cách gọi đúng theo JCA.
7. [Oracle JDK 24 — JDK Providers Documentation](https://docs.oracle.com/en/java/javase/24/security/oracle-providers.html): SunJCE ML-KEM, defaults, lựa chọn provider.
8. [OpenJDK JEP 452 — Key Encapsulation Mechanism API](https://openjdk.org/jeps/452), [JEP 478 — KDF API (Preview)](https://openjdk.org/jeps/478), [JEP 510 — KDF API](https://openjdk.org/jeps/510): lịch sử KEM/KDF để phân biệt phiên bản.
9. [Oracle JDK 27 — Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html): thay đổi **PKCS #8 ML-KEM private-key encoding** và TLS hybrid JEP 527; lưu ý tương thích với JDK cũ.
10. [Oracle JDK 27 — JSSE Reference Guide](https://docs.oracle.com/en/java/javase/27/security/java-secure-socket-extension-jsse-reference-guide.html) và [OpenJDK JEP 527](https://openjdk.org/jeps/527): các hybrid named groups, phương pháp cấu hình và quan sát TLS 1.3.
11. [RFC 9935 — Algorithm Identifiers for ML-KEM](https://www.rfc-editor.org/rfc/rfc9935.html): biểu diễn private keys theo seed/expanded/both; giúp phân tích thay đổi JDK 27.
12. [Oracle — Post-Quantum Cryptography in Long-Term Support JDK Releases (2026)](https://blogs.oracle.com/java/post-quantum-cryptography-in-long-term-support-jdk-releases): tình trạng backport theo release/vendor; không đánh đồng Java major version với hỗ trợ có trên mọi bản update.

**Ghi nhớ:** **JEP 496 đưa ML-KEM theo FIPS 203 vào JDK 24 bằng API chuẩn JCA/JCE**. Bên nhận tạo cặp khóa, bên gửi encapsulate bằng public key, bên nhận decapsulate bằng private key để có **cùng 32-byte shared secret**. Secret này phải được dùng trong **key schedule có xác thực**, không phải đem phát qua mạng hay dùng như một giao thức hoàn chỉnh. Khi nâng cấp, kiểm tra **provider/parameter set, private-key encoding JDK 27, TLS hybrid JEP 527, khả năng backport ở JDK LTS và interoperability thực tế** trước khi tuyên bố hệ thống đã sẵn sàng cho mật mã hậu lượng tử.
