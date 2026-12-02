# Tạo cặp khóa ML-KEM và lựa chọn provider qua JCA

## 1. Vì sao cần hiểu cả ML-KEM lẫn provider của Java?

Một hệ thống trao đổi khóa hiện đại không chỉ cần gọi “tạo khóa” mà còn phải biết **thuật toán nào tạo khóa, bộ tham số nào được chọn, security provider nào thực hiện**, và bên nhận có thực sự khôi phục cùng **shared secret** với bên gửi hay không. Điều này đặc biệt quan trọng khi ứng dụng chuyển từ các cơ chế trao đổi khóa truyền thống sang cơ chế được thiết kế để chống tấn công bằng máy tính lượng tử.

**ML-KEM** (*Module-Lattice-Based Key-Encapsulation Mechanism*) là cơ chế đóng gói khóa tiêu chuẩn hóa trong **NIST FIPS 203**, dựa trên bài toán **Module Learning with Errors**. Nó gồm ba thao tác khái niệm:

1. **Key generation:** bên nhận tạo `public key` và `private key`.
2. **Encapsulation:** bên gửi dùng **public key** của bên nhận, tạo một **shared secret** và một **encapsulation message** (thường gọi là KEM ciphertext).
3. **Decapsulation:** bên nhận dùng **private key** và encapsulation message để nhận được shared secret tương ứng.

Trong module `JAVA_VERSION_JAVA24`, **JEP 496 — Quantum-Resistant Module-Lattice-Based Key-Encapsulation Mechanism** tích hợp **ML-KEM làm tính năng chính thức của JDK 24**. Trên JDK 25 LTS, JDK 26 và JDK 27, ứng dụng tiếp tục sử dụng các lớp chuẩn `java.security.KeyPairGenerator`, `java.security.spec.NamedParameterSpec`, `java.security.KeyFactory` và `javax.crypto.KEM`.

**Đề bài trực tiếp:** *Tạo cặp khóa ML-KEM và lựa chọn provider qua JCA*. Vì vậy bài tập trung vào `KeyPairGenerator.getInstance(...)`, bộ tham số ML-KEM-512/768/1024, chọn hoặc chỉ định `Provider`, kiểm tra provider thực tế, và minh họa vòng KEM khép kín để xác nhận cặp khóa hoạt động.

### Mục tiêu học tập

Sau bài này, bạn có thể:

- Tạo cặp khóa bằng `KeyPairGenerator.getInstance("ML-KEM")` với `NamedParameterSpec.ML_KEM_768`.
- Giải thích vì sao **ML-KEM-768 là tên bộ tham số**, không có nghĩa public key dài 768 bit hoặc khóa AES dài 768 bit.
- Liệt kê dịch vụ ML-KEM được đăng ký trong JCA, đọc `generator.getProvider()` và hiểu thứ tự ưu tiên provider.
- Phân biệt provider của **KeyPairGenerator** với provider thực sự được chọn khi **KEM** tạo `Encapsulator`/`Decapsulator`.
- Thực hiện `encapsulate`/`decapsulate` và kiểm tra shared secret trong ví dụ an toàn.
- Phân biệt ML-KEM, ML-DSA, HKDF, AES-GCM, X25519 và cơ chế xác thực public key.
- Kiểm thử thay đổi JDK/provider/HSM, xử lý khóa không export được và lựa chọn bộ tham số theo yêu cầu giao thức.

## 2. Trạng thái chuẩn hóa: JDK 24 đã final, không phải preview

| Thành phần | Mốc chuẩn hóa | Đến JDK 27 |
| --- | --- | --- |
| **KEM API** (`javax.crypto.KEM`) | [JEP 452](https://openjdk.org/jeps/452) — **JDK 21**, final | API chuẩn vẫn dùng được; không cần `--enable-preview`. |
| **ML-KEM implementation** | [JEP 496](https://openjdk.org/jeps/496) — **JDK 24**, final | Provider tiêu chuẩn Oracle/OpenJDK tiếp tục hỗ trợ `ML-KEM` và ba bộ tham số. |
| **FIPS 203** | [NIST FIPS 203](https://csrc.nist.gov/pubs/fips/203/final), công bố **13/08/2024** | Nền tảng đặc tả thuật toán ML-KEM; phải đọc thêm errata/cập nhật chính thức khi làm crypto review. |
| **NamedParameterSpec.ML_KEM_512/768/1024** | Các hằng được thêm vào **JDK 24** | Có trong `java.security.spec.NamedParameterSpec` hiện hành. |
| **KDF API / HKDF** (`javax.crypto.KDF`) | JDK 24 **preview** (JEP 478), **final từ JDK 25** (JEP 510) | Dùng HKDF để dẫn xuất khóa phiên theo giao thức; đừng trộn cờ preview của JDK 24 với ML-KEM. |

**Mốc rà soát: 29/11/2026.** JDK 24 là bản **non-LTS**, nhưng tính năng ML-KEM được chuẩn hóa ở đó vẫn phù hợp trong JDK 25 LTS–27. Trên **JDK 24**, đoạn mã trong bài **không cần `--enable-preview` chỉ vì dùng ML-KEM**. Đừng nhầm với API KDF ở JDK 24 còn preview.

ML-KEM không có nghĩa “mọi giao thức Java mặc định đã tự chuyển sang hậu lượng tử”. **Ứng dụng phải chọn và tích hợp thuật toán trong một giao thức được hỗ trợ**. Việc JDK cung cấp `KeyPairGenerator` và `KEM` chưa tự tạo TLS handshake hậu lượng tử, chứng thực peer hoặc chống tấn công man-in-the-middle.

## 3. KEM hoạt động thế nào trước khi đi vào API?

```mermaid
sequenceDiagram
    participant R as Bên nhận
    participant S as Bên gửi
    R->>R: KeyGen: public + private
    R->>S: Public key đã xác thực
    S->>S: Encapsulate(public)
    Note over S: Shared secret S
    S->>R: Encapsulation message
    R->>R: Decapsulate(private, message)
    Note over R: Shared secret S
    Note over R,S: Cùng keying material, dùng KDF + AEAD theo protocol
```

**Bên nhận giữ private key.** Bên gửi **không cần private key** của bên nhận để tạo shared secret. Nó chỉ cần **public key chính xác và được xác thực** cùng một hệ thống thuật toán/bộ tham số tương thích.

| Vật liệu | Bên sở hữu/tạo | Có thể công bố? | Ghi chú |
| --- | --- | --- | --- |
| **ML-KEM public key** | Bên nhận tạo | **Có, sau khi gắn với danh tính hợp lệ** | Phải có cơ chế xác thực/chứng thực hoặc phân phối tin cậy để chống thay public key. |
| **ML-KEM private key** | Bên nhận giữ | **Không** | Bảo vệ bằng KMS/HSM/secret store phù hợp; không đưa vào log hoặc truyền cho bên gửi. |
| **Encapsulation message (KEM ciphertext)** | Bên gửi tạo | **Có thể truyền công khai** | Không phải bản mã của plaintext ứng dụng; phải có framing và xác thực giao thức. |
| **Shared secret** | Cả hai bên có sau encapsulate/decapsulate | **Không** | Thường đưa vào KDF để dẫn xuất key cho AES-GCM/traffic protection. |
| **Transcript/role/context** | Hai bên xác định theo giao thức | Thường không cần bí mật | Tham gia binding/domain separation; không được tự phát minh khi giao thức đã có chuẩn. |

ML-KEM **không ký số**, **không xác thực danh tính người gửi** và **không mã hóa trực tiếp dữ liệu người dùng**. Để có kênh an toàn phải có xác thực public key/peer, dẫn xuất khóa đúng cách và authenticated encryption.

## 4. Ba bộ tham số của FIPS 203: 512, 768, 1024

FIPS 203 mô tả ba bộ tham số có **mức độ an toàn, kích thước dữ liệu và chi phí tính toán khác nhau**.

| Bộ tham số | Mức an toàn NIST | Public key raw | Private key raw | Ciphertext raw | Shared secret |
| --- | --- | ---: | ---: | ---: | ---: |
| **ML-KEM-512** | Category **1** | 800 B | 1.632 B | 768 B | 32 B |
| **ML-KEM-768** | Category **3** | 1.184 B | 2.400 B | 1.088 B | 32 B |
| **ML-KEM-1024** | Category **5** | 1.568 B | 3.168 B | 1.568 B | 32 B |

Các số này là **kích thước dạng raw trong FIPS 203**, không phải chiều dài `PublicKey.getEncoded()` hoặc `PrivateKey.getEncoded()`: JCA thường bao gói public key theo `X.509/SubjectPublicKeyInfo` và private key theo `PKCS#8`, thêm metadata nên kích thước encoded có thể lớn hơn.

**Đừng suy ra “ML-KEM-768 = khóa 768-bit”.** Số 768 là tên tập tham số xác định cấu hình lattice, không phải kích thước secret key. Cả ba bộ tham số đều tạo **32 byte shared secret** theo chuẩn, nhưng mức an toàn trước tấn công không giống nhau.

Trên provider **SunJCE** của Oracle/OpenJDK:

- `KeyPairGenerator.getInstance("ML-KEM")` mà **không initialize** dùng mặc định **ML-KEM-768**.
- Nên **khởi tạo tường minh** `NamedParameterSpec.ML_KEM_768` để policy không phụ thuộc mặc định provider, kể cả khi trùng giá trị SunJCE hiện tại.
- `ML-KEM-512`, `ML-KEM-768` và `ML-KEM-1024` còn là các tên thuật toán hợp lệ khi tạo `KeyPairGenerator`.
- Việc chọn 512/768/1024 cần theo **giao thức và yêu cầu an toàn**, kiểm tra cả khả năng giao tiếp, overhead network/handshake và compliance.

## 5. JCA service provider: ai thực sự tạo cặp khóa?

**Java Cryptography Architecture (JCA)** tách **engine API** khỏi **service provider implementation**:

```mermaid
flowchart TD
    A["Ứng dụng: KeyPairGenerator.getInstance('ML-KEM')"] --> B["JCA/JCE provider lookup"]
    B --> C["Provider ưu tiên: SunJCE / vendor khác"]
    C --> D["KeyPairGeneratorSpi ML-KEM"]
    D --> E["KeyPair (PublicKey, PrivateKey)"]
    E --> F["KEM.newEncapsulator / newDecapsulator"]
    F --> G["Chọn KEM provider theo key nếu không pin provider"]
```

Các engine liên quan có **vai trò khác nhau**:

| JCA engine | Câu lệnh tiêu biểu | Ý nghĩa |
| --- | --- | --- |
| **`KeyPairGenerator`** | `getInstance("ML-KEM")` | Tạo public/private key. |
| **`KeyFactory`** | `getInstance("ML-KEM")` | Tái tạo/kiểm tra cấu trúc khóa từ key specification như `X509EncodedKeySpec`. |
| **`KEM`** (`javax.crypto`) | `getInstance("ML-KEM")` | Tạo encapsulator/decapsulator cho cặp khóa phù hợp. |
| **`SecureRandom`** | `new SecureRandom()` | Cấp entropy cho sinh key pair và encapsulation; cần nguồn đủ mạnh. |
| **`KDF`** (JDK 25+) | `getInstance("HKDF-SHA256")` | Từ shared secret dẫn xuất khóa có ngữ cảnh. |
| **`Cipher`** | `getInstance("AES/GCM/NoPadding")` | Mã hóa/xác thực dữ liệu ứng dụng bằng khóa đã được chọn/derive. |
| **`Signature`** | `getInstance("ML-DSA")` | Ký và xác thực chữ ký; **không phải** chức năng của ML-KEM. |

### 5.1. Provider mặc định so với provider chỉ định

`KeyPairGenerator.getInstance("ML-KEM")` nhờ JCA chọn provider hỗ trợ dựa trên cấu hình thứ tự ưu tiên, thường là **SunJCE** trong Oracle/OpenJDK nguyên bản. `generator.getProvider()` cho biết provider **đã được chọn cho việc tạo khóa**.

Có thể ép provider bằng `KeyPairGenerator.getInstance("ML-KEM", "SunJCE")`, nhưng **không nên hardcode SunJCE trong library dùng chung** nếu không có yêu cầu cụ thể:

- Tên provider và implementation có thể khác giữa Oracle/OpenJDK, distribution khác hoặc ứng dụng dùng HSM.
- Lựa chọn default có thể tận dụng provider ưu tiên cao hơn cho tăng tốc phần cứng/chính sách.
- Một provider hỗ trợ `KeyPairGenerator` **không nhất thiết** hỗ trợ `KEM` hoặc `KeyFactory` cho đúng loại key.
- Thứ tự chọn provider còn có thể chịu ảnh hưởng của cấu hình security riêng như `jdk.security.provider.preferred`; không coi thứ tự `Security.getProviders()` là toàn bộ câu chuyện.
- Nếu security/compliance yêu cầu nhà cung cấp cụ thể, hãy **cấu hình có kiểm soát, kiểm tra provider thực tế, test trên đúng runtime image**, và fail-fast khi provider không hỗ trợ thuật toán.

**Không đăng ký một provider tự viết hoặc thay đổi thứ tự provider toàn cục trong code nghiệp vụ** như giải pháp thử-sai. Đó là thay đổi security surface cho toàn JVM.

### 5.2. Cách xác minh provider trong runtime

Ở code:

```java
KeyPairGenerator generator = KeyPairGenerator.getInstance("ML-KEM");
System.out.println("KeyPairGenerator provider: "
        + generator.getProvider().getName());
```

Ở JVM:

```bash
java -version
java -XshowSettings:security:providers -version
```

Tùy JDK vendor/launcher, `-XshowSettings:security:providers` liệt kê thông tin security providers đã đăng ký. Đây là **bước quan sát**, không thay cho việc gọi `getInstance` thực tế: provider được liệt kê có thể không triển khai đúng service/algorithm bạn yêu cầu.

## 6. Ví dụ độc lập: tạo cặp khóa ML-KEM-768 và kiểm chứng KEM

Tạo tệp **`MLKEMJcaDemo.java`**. Ví dụ dùng **API chuẩn có từ JDK 24**, không dùng thư viện bên ngoài và không cần preview. Nó tạo key pair, hiển thị provider đã chọn, dùng public key cho encapsulation và private key cho decapsulation, sau đó so sánh shared secret **nhưng không in secret bytes**.

```java
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.security.spec.NamedParameterSpec;
import javax.crypto.KEM;
import javax.crypto.SecretKey;

public final class MLKEMJcaDemo {
    public static void main(String[] args) throws Exception {
        // Chọn thuật toán họ ML-KEM và tham số cụ thể.
        KeyPairGenerator generator =
                KeyPairGenerator.getInstance("ML-KEM");

        generator.initialize(
                NamedParameterSpec.ML_KEM_768, new SecureRandom());

        KeyPair receiverKeys = generator.generateKeyPair();

        System.out.println("Key generator: " + generator.getAlgorithm());
        System.out.println("Key provider: "
                + generator.getProvider().getName());
        System.out.println("Public algorithm: "
                + receiverKeys.getPublic().getAlgorithm());
        System.out.println("Private algorithm: "
                + receiverKeys.getPrivate().getAlgorithm());

        // Cùng thuật toán KEM, KEM provider có thể chọn theo key.
        KEM kem = KEM.getInstance("ML-KEM");

        KEM.Encapsulator sender =
                kem.newEncapsulator(receiverKeys.getPublic());
        KEM.Encapsulated packet = sender.encapsulate();

        KEM.Decapsulator receiver =
                kem.newDecapsulator(receiverKeys.getPrivate());

        SecretKey senderSecret = packet.key();
        SecretKey receiverSecret =
                receiver.decapsulate(packet.encapsulation());

        // Ví dụ SunJCE cho phép export shared secret.
        // HSM/other provider có thể dùng key không export được.
        byte[] left = senderSecret.getEncoded();
        byte[] right = receiverSecret.getEncoded();
        if (left == null || right == null) {
            throw new IllegalStateException(
                    "Non-extractable key: use provider-aware validation");
        }

        boolean matches = MessageDigest.isEqual(left, right);
        System.out.println("Encapsulator provider: "
                + sender.providerName());
        System.out.println("Decapsulator provider: "
                + receiver.providerName());
        System.out.println("Encapsulation bytes: "
                + packet.encapsulation().length);
        System.out.println("Secret length: " + left.length);
        System.out.println("Shared secrets match: " + matches);

        if (!matches) {
            throw new AssertionError("KEM secret mismatch");
        }

        // Với demo: chỉ quan sát kết quả. Không log hay truyền secret.
        java.util.Arrays.fill(left, (byte) 0);
        java.util.Arrays.fill(right, (byte) 0);
    }
}
```

Chạy trên **JDK 24, 25 LTS, 26 hoặc 27** có implementation ML-KEM:

```bash
java -version
javac --release 24 MLKEMJcaDemo.java
java MLKEMJcaDemo
```

Đầu ra có dạng:

```text
Key generator: ML-KEM
Key provider: SunJCE
Public algorithm: ML-KEM
Private algorithm: ML-KEM
Encapsulator provider: SunJCE
Decapsulator provider: SunJCE
Encapsulation bytes: 1088
Secret length: 32
Shared secrets match: true
```

Đây là **ví dụ kỳ vọng trên Oracle/OpenJDK SunJCE với ML-KEM-768**, không phải hợp đồng mọi JCA provider phải in cùng tên. Nhà cung cấp khác có thể đặt tên/format/encoding khóa khác; 1.088 byte ciphertext và 32 byte shared secret là kích thước theo **FIPS 203** của bộ tham số đã chọn.

**Những điểm chính trong ví dụ:**

1. `KeyPairGenerator` tạo cặp khóa nhưng **không** trực tiếp tạo shared secret.
2. `NamedParameterSpec.ML_KEM_768` làm **bộ tham số cụ thể** trở thành một phần tường minh của giao thức.
3. `KEM.getInstance("ML-KEM")` chọn engine KEM; khi không pin provider, lựa chọn thực sự ở `newEncapsulator`/`newDecapsulator` có thể phụ thuộc kiểu key và provider.
4. `packet.encapsulation()` là **message cần gửi đến bên nhận**; `packet.key()` là **bí mật phía gửi**, không được truyền qua kênh đó.
5. `receiver.decapsulate(...)` sử dụng private key của đúng key pair; nếu thành công về mặt protocol, hai bên thu được cùng shared secret.
6. Dùng `MessageDigest.isEqual` để so sánh bytes **chỉ trong test**; trong giao thức thật, cần đưa shared secret vào KDF/AEAD và không xuất ra logs.
7. Với key **không export được**, ví dụ sẽ báo lỗi rõ ràng; không cố ép `getEncoded()` hoặc bỏ bảo vệ HSM. Dùng cơ chế so sánh/integration test do provider cung cấp.

**Cảnh báo zeroization:** `Arrays.fill(left, 0)` chỉ làm sạch hai bản `byte[]` do ứng dụng đang nắm giữ. `SecretKey`, implementation KEM và heap/JVM có thể có bản sao riêng; đừng coi cleanup này bảo đảm mọi dấu vết secret đã biến mất. Code production cần quản lý lifecycle của khóa theo threat model.

### 6.1. Vì sao không dùng `KeyPairGenerator.initialize(768)`?

`KeyPairGenerator.initialize(int keysize)` mang ý nghĩa **algorithm-specific**. Số `768` trong “ML-KEM-768” là tên bộ tham số tiêu chuẩn, **không phải kích thước RSA modulus hoặc bitlength của secret**. Dùng **`NamedParameterSpec.ML_KEM_768`** rõ ràng và ít rủi ro hơn việc đoán cách provider diễn giải số nguyên. Đây là cơ chế được JCA standard names/JDK docs hỗ trợ.

### 6.2. Cách viết thứ hai: chọn tên bộ tham số từ lúc tạo engine

Oracle/OpenJDK SunJCE hỗ trợ:

```java
KeyPairGenerator generator =
        KeyPairGenerator.getInstance("ML-KEM-1024");
KeyPair receiver = generator.generateKeyPair();
```

Câu lệnh thứ nhất yêu cầu **service của bộ tham số 1024**. Đây là lựa chọn hợp lệ trên provider có tên service đó; kiểm thử tính sẵn có trước khi dùng trong library đa vendor. `receiver.getPublic().getAlgorithm()` có thể vẫn là **`"ML-KEM"`**, vì đây là **tên họ thuật toán** của key, không phải cách phản ánh chính xác bộ tham số qua `getAlgorithm()`.

**Ưu tiên trong tài liệu/dự án nhiều provider:** chọn `KeyPairGenerator.getInstance("ML-KEM")` rồi `initialize(NamedParameterSpec.ML_KEM_768)`, kiểm tra provider. Còn kiểu tên `ML-KEM-768` thuận tiện khi provider/JCA hỗ trợ service theo bộ tham số cố định.

## 7. Liệt kê provider hỗ trợ ML-KEM một cách có kiểm soát

JCA cho phép duyệt các `Provider` đã đăng ký và các `Provider.Service`. Khi debug lỗi “thuật toán không tồn tại”, điều này giúp phân biệt:

- Máy chỉ có JDK cũ **chưa hỗ trợ ML-KEM**.
- Provider hiện tại không triển khai service `KeyPairGenerator`, `KEM` hoặc `KeyFactory`.
- Dịch vụ tồn tại nhưng một **bộ tham số/kiểu key cụ thể** không được hỗ trợ.
- Runtime có provider khác với IDE hoặc CI.
- Một provider tồn tại trên danh sách nhưng **không được ưu tiên/chọn** cho call thực tế.

Tệp **`ListMlKemProviders.java`** (độc lập):

```java
import java.security.Provider;
import java.security.Security;
import java.util.Locale;
import java.util.Set;

public final class ListMlKemProviders {
    private static final Set<String> ENGINES =
            Set.of("KeyPairGenerator", "KeyFactory", "KEM");

    public static void main(String[] args) {
        for (Provider provider : Security.getProviders()) {
            for (Provider.Service service : provider.getServices()) {
                String type = service.getType();
                String algorithm =
                        service.getAlgorithm().toUpperCase(Locale.ROOT);

                if (ENGINES.contains(type)
                        && algorithm.startsWith("ML-KEM")) {
                    System.out.printf(
                            "%s | %s | %s%n",
                            provider.getName(),
                            type,
                            service.getAlgorithm());
                }
            }
        }
    }
}
```

Chạy:

```bash
javac --release 24 ListMlKemProviders.java
java ListMlKemProviders
```

Ví dụ với JDK Oracle/OpenJDK có SunJCE, bạn sẽ thấy các service như:

```text
SunJCE | KeyPairGenerator | ML-KEM
SunJCE | KeyFactory | ML-KEM
SunJCE | KEM | ML-KEM
```

**Không coi danh sách hiển thị là bất biến:** provider còn có thể công bố các service tên `ML-KEM-512`, `ML-KEM-768`, `ML-KEM-1024`, thứ tự khác nhau, hoặc các **alias** không hiện thành một `Provider.Service` riêng. Code trên chỉ liệt kê **service đã đăng ký với tên được công bố**, chưa phải bài kiểm tra khả năng tạo khóa thực tế.

Nếu cần kiểm tra một provider cụ thể, hãy **thử tạo engine và generate key pair** trong integration test, chứ không chỉ đọc service metadata.

### 7.1. Chọn provider động theo chính sách

Đối với ứng dụng bình thường:

```java
KeyPairGenerator generator =
        KeyPairGenerator.getInstance("ML-KEM");
```

Đối với môi trường **bắt buộc provider cụ thể** sau khi đã xác nhận service và compliance:

```java
// Đây là ví dụ ràng buộc vào SunJCE, không phải lựa chọn mặc định chung.
KeyPairGenerator generator =
        KeyPairGenerator.getInstance("ML-KEM", "SunJCE");
generator.initialize(NamedParameterSpec.ML_KEM_768);
```

Nếu `SunJCE` không được đăng ký: `NoSuchProviderException`. Nếu provider không triển khai `ML-KEM`: `NoSuchAlgorithmException`. Nếu provider không hỗ trợ tham số yêu cầu: `InvalidAlgorithmParameterException` hoặc lỗi cụ thể do implementation.

Trong ứng dụng HSM, provider được chỉ định có thể chỉ hỗ trợ keypair generation nhưng không export private key. **Không buộc mọi provider phải trả `PrivateKey.getEncoded()`**; điều đó đi ngược mục đích giữ khóa trong phần cứng.

## 8. Phân biệt provider của KeyPairGenerator và provider của KEM

Đây là khác biệt quan trọng trong JCA/JCE:

**`KeyPairGenerator`:** `getInstance("ML-KEM")` chọn một service/provider tạo cặp khóa. `generator.getProvider().getName()` xác nhận provider này.

**`KEM`:** nếu gọi `KEM.getInstance("ML-KEM")` **không chỉ định provider**, engine có thể **lựa chọn provider ở thời điểm `newEncapsulator(publicKey)` hoặc `newDecapsulator(privateKey)`**. Provider thực tế có thể khác nhau giữa hai thao tác, tùy loại public/private key và khả năng của các provider.

Chẩn đoán đúng:

```java
KEM kem = KEM.getInstance("ML-KEM");
KEM.Encapsulator sender = kem.newEncapsulator(publicKey);
KEM.Decapsulator receiver = kem.newDecapsulator(privateKey);

System.out.println("Encap provider: " + sender.providerName());
System.out.println("Decap provider: " + receiver.providerName());
```

Ở đây `publicKey` và `privateKey` là các biến giả định đã được tạo/lấy hợp lệ. Không gọi nhầm `kem.getProvider()` như với `KeyPairGenerator`; **để xem provider đã chọn cho KEM, dùng `providerName()` trên encapsulator/decapsulator**.

### 8.1. Vì sao provider bị chọn muộn?

Một key có thể là:

- Java software key do **SunJCE** tạo và có thể export encoded representation.
- Opaque private key nằm trên **HSM**; Java chỉ có object handle do provider trả về, không có private bytes.
- Key từ một provider thứ ba cần service KEM tương thích với loại key của nó.

Nếu `KEM.getInstance("ML-KEM")` chọn provider **quá sớm**, nó có thể chọn implementation không thể sử dụng key. Cơ chế *delayed provider selection* giúp engine tìm service phù hợp khi đã biết **kiểu key đầu vào**. Do đó việc kiểm tra chỉ `KeyPairGenerator.getProvider()` là **chưa đủ** để chứng minh toàn bộ luồng encapsulation/decapsulation tuân thủ một provider/compliance boundary mong muốn.

### 8.2. Khi nào cần ép provider cho cả hai bước?

Nếu kiến trúc bắt buộc dùng **một crypto provider đã xác định**, có thể ràng buộc cả:

```java
KeyPairGenerator kpg =
        KeyPairGenerator.getInstance("ML-KEM", "SunJCE");
KEM kem = KEM.getInstance("ML-KEM", "SunJCE");
```

Nhưng với HSM provider, không giả định nó hỗ trợ cả hai dịch vụ dưới cùng tên. **Hãy xác minh matrix dịch vụ/provider** và phân biệt mục tiêu compliance với mục tiêu hiệu năng. Nếu một bên trong mạng sử dụng provider A còn bên kia provider B, **độ tương thích ở mức FIPS 203 và key format/protocol** mới quyết định có giao tiếp được hay không; tên provider không phải trường phải bằng nhau giữa hai hệ thống.

## 9. Lưu trữ và tái tạo public key qua KeyFactory

Bên nhận thường công bố public key (chẳng hạn trong chứng chỉ/cấu hình tin cậy), bên gửi cần tải nó vào Java. Khi provider hỗ trợ encoded keys, **`KeyFactory`** giúp biến bytes đã mã hóa theo một key specification chuẩn thành `PublicKey`.

Ví dụ **phương thức tích hợp**, dùng keypair đã tạo trong mục 6:

```java
import java.security.KeyFactory;
import java.security.PublicKey;
import java.security.spec.X509EncodedKeySpec;

// Cả hai biến bên dưới giả định tồn tại trong method của ứng dụng.
byte[] encodedPublic = receiverKeys.getPublic().getEncoded();
if (encodedPublic == null) {
    throw new IllegalStateException("Public key not exportable");
}

KeyFactory factory = KeyFactory.getInstance("ML-KEM");
PublicKey reconstructed =
        factory.generatePublic(new X509EncodedKeySpec(encodedPublic));

// PublicKey này dùng với KEM.newEncapsulator(...)
System.out.println("Decoded algorithm: "
        + reconstructed.getAlgorithm());
```

Cách trên dành cho **public key X.509 SubjectPublicKeyInfo/DER**, không phải **raw FIPS 203 public-key bytes**. Nếu cần trao đổi raw bytes, bạn phải dùng **cơ chế import/export được provider và protocol định nghĩa**, không đơn giản đặt raw bytes vào `X509EncodedKeySpec` rồi mong giải mã đúng.

Đối với private key xuất được, Java thường dùng `PKCS8EncodedKeySpec`, nhưng **không nên xuất private key chỉ để minh họa**; với HSM, `PrivateKey.getEncoded()` có thể trả `null` có chủ ý. Nếu cần persistence, chọn KMS/HSM/KeyStore tương thích thay vì đưa private key vào plaintext file hoặc logs.

### 9.1. Chứng thực public key: bước không thể bỏ qua

Một public key có thể công bố **không có nghĩa** có thể tin nó. Nếu attacker thay public key của bên nhận bằng key của mình, bên gửi sẽ encapsulate cho attacker. Vì ML-KEM **không tự xác thực danh tính**, cần một cơ chế như:

- PKI/certificates và kiểm tra chain/identity tương ứng giao thức.
- Khóa được provision/pin từ một kênh tin cậy.
- Protocol có signature/transcript authentication đã được thiết kế an toàn.
- TLS 1.3 hoặc HPKE/hybrid KEM implementation được hỗ trợ, khi phù hợp.

**Không tự phát minh giao thức handshake chỉ vì đã có KeyPairGenerator và KEM.** Đây là bài thực hành API, không phải thiết kế giao thức production hoàn chỉnh.

## 10. ML-KEM với KDF, AES-GCM và mật mã hậu lượng tử

Tạo key pair chỉ là **bước khởi đầu**. Trong một giao thức bảo mật, shared secret từ `KEM` thường trở thành **input keying material** của **HKDF**, sau đó dùng key dẫn xuất cho **AES-GCM** hoặc cơ chế AEAD phù hợp.

```mermaid
flowchart LR
    A["KeyPairGenerator ML-KEM"] --> B["Receiver public/private key"]
    B --> C["KEM encapsulate / decapsulate"]
    C --> D["Shared secret 32 bytes"]
    D --> E["HKDF + context / transcript"]
    E --> F["Traffic key / role-specific key"]
    F --> G["AES-GCM hoặc AEAD"]
    H["Xác thực public key/peer"] --> C
```

**Phân biệt:**

- **ML-KEM** là **Key Encapsulation Mechanism** (FIPS 203); nó không trực tiếp bảo vệ thông điệp nghiệp vụ.
- **ML-DSA** là thuật toán **chữ ký số** (FIPS 204, JEP 497 trên JDK 24), không được dùng để encapsulate key.
- **HKDF** là **KDF**, không phải giải pháp thay thế key exchange hoặc signature; trên JDK 24, `javax.crypto.KDF` vẫn preview, còn JDK 25+ đã final.
- **AES-GCM** là cơ chế **authenticated encryption**; yêu cầu nonce không bị tái sử dụng với cùng key, tag cần được xác minh.
- **KEM ciphertext** là message truyền từ sender sang receiver trong cơ chế đóng gói, **không phải ciphertext của dữ liệu ứng dụng**.
- Một shared secret không đồng nghĩa với **peer authentication** hoặc key confirmation; điều đó phải được protocol xử lý.

**Không dùng trực tiếp `packet.key().getEncoded()` làm khóa AES trong mọi ứng dụng** chỉ vì shared secret dài 32 byte. Nhiều giao thức yêu cầu HKDF, transcript binding, domain separation, rotation và tách khóa gửi/nhận. Tài liệu chuẩn của giao thức quyết định cấu trúc và nhãn.

### 10.1. Hybrid key exchange không phải ghép chuỗi tùy ý

Một số giao thức hiện đại kết hợp **ML-KEM** với **X25519/ECDHE** để bảo vệ trước cả rủi ro của thuật toán mới và tấn công lượng tử trong mô hình cụ thể. Nhưng cách kết hợp shared secrets, transcript và labels phải theo **specification được phân tích**, không phải chỉ nối `mlkemSecret || x25519Secret` rồi tự đặt một công thức hash.

Trên JDK 27, tài liệu SunJSSE liệt kê một số **hybrid named groups** cho TLS; việc có provider ML-KEM **không tự bật mọi hybrid mode** hoặc bảo đảm peer hỗ trợ. Khi triển khai TLS, dùng cơ chế negotiation/trust management của library thay vì thay code ứng dụng bằng demo `KEM`.

## 11. Lựa chọn bộ tham số và provider cho production

Một quyết định hợp lý cần căn cứ vào **mức an toàn, tuân thủ, tương thích mạng, khả năng HSM và chi phí vận hành**.

| Tình huống | Lựa chọn cần xét | Rủi ro nếu bỏ qua |
| --- | --- | --- |
| Giao thức yêu cầu mức an toàn tương ứng ML-KEM-768 | Chọn `NamedParameterSpec.ML_KEM_768`, xác minh provider và peer. | Hai bên chọn khác bộ tham số, ciphertext/key không tương thích. |
| Nền tảng hạn chế băng thông/packet size | Đo public key/ciphertext trên đường truyền và framing. | Handshake lớn gây fragmentation hoặc timeout. |
| Cần nhà cung cấp FIPS-validated/HSM | Dùng provider đúng cryptographic boundary và certification status; kiểm tra service thực. | Có thuật toán chuẩn **không tự đồng nghĩa** module/provider đã được FIPS validated. |
| Cloud deployment nhiều JDK vendor | Dùng `getInstance("ML-KEM")` rồi xác minh provider trong smoke tests. | Hardcode `SunJCE` làm ứng dụng không chạy khi JDK khác. |
| Private key phải không export được | HSM/KMS/PKCS#11 provider có hỗ trợ ML-KEM **thực tế**. | Code gọi `getEncoded()` làm rò key hoặc thất bại. |
| High-volume key establishment | Benchmark keygen, encapsulate, decapsulate và allocated bytes. | Chọn bộ tham số quá nặng/không phù hợp SLA. |
| Long-term archival security | Xem chính sách rotation, algorithm agility, protocol và threat model. | Có khả năng thay thuật toán trong tương lai nhưng wire format không versioned. |
| Bên gửi/bên nhận dùng provider khác nhau | Test import/export public key, FIPS 203 encoding và KEM interop. | Nhầm encoded X.509 với raw FIPS 203, không tái tạo được public key. |

### 11.1. Không lấy tên provider làm chứng chỉ an toàn

`SunJCE` là implementation do JDK cung cấp, không phải nhãn “mặc nhiên đạt mọi chứng nhận”. `KeyPairGenerator.getProvider().getName()` chỉ trả **tên provider**. Nếu sản phẩm yêu cầu chứng nhận FIPS/PKCS#11, cần kiểm tra phiên bản module, chế độ vận hành, boundary và validation thực tế từ vendor/compliance team.

Không đưa provider name vào định dạng khóa truyền qua mạng như một điều kiện để hai bên giao tiếp. Thông điệp mạng cần khai báo **algorithm/parameter set/encoding** theo protocol; hai provider tuân thủ cùng chuẩn có thể làm việc với nhau dù tên khác.

## 12. Kiểm thử và các lỗi thường gặp khi đổi JDK/provider

### 12.1. Test matrix tối thiểu

| Bài kiểm thử | Điều kiện | Kỳ vọng |
| --- | --- | --- |
| **Keygen parameter set** | Sinh keypair với `ML_KEM_512`, `ML_KEM_768`, `ML_KEM_1024` | Provider chấp nhận bộ tham số được hỗ trợ, key pair có đúng loại. |
| **Provider selection** | `getInstance("ML-KEM")` | Ghi provider `getProvider()` và xác nhận trong policy allowlist nếu cần. |
| **Provider pinning** | `getInstance("ML-KEM", providerName)` | Fail-fast nếu không có provider/dịch vụ đúng, không tự đổi sang thuật toán yếu. |
| **KEM end-to-end** | Encap với public key, decap với private key cùng cặp | Hai shared secrets trùng nhau, không cần in secret bytes. |
| **Wrong private key** | Encapsulation của key A, decapsulation với private key B | Không chấp nhận như một phiên giao tiếp thành công; điều kiện chứng thực qua KDF/AEAD phải thất bại. |
| **Tampered ciphertext** | Sửa 1 byte trong encapsulation message | Không được giả định mọi provider ném exception; quan sát hành vi decap và xác thực giao thức. |
| **Wire format** | Export/import public key qua `KeyFactory` | Tái tạo đúng key theo encoding và provider hỗ trợ. |
| **Opaque HSM key** | `PrivateKey.getEncoded() == null` | Luồng KEM vẫn hoạt động nếu provider hỗ trợ, không phụ thuộc export private bytes. |
| **Provider mismatch** | KeyPairGenerator provider A, KEM provider B | Nếu hai provider tương thích, thành công; nếu không, lỗi rõ và không fallback thiếu kiểm soát. |
| **JDK matrix** | JDK 24, 25 LTS, 26, 27 | Không cần `--enable-preview` cho ML-KEM; tên service và encoding được kiểm thử. |
| **CSPRNG** | `SecureRandom` đã khởi tạo đúng | Không dùng random deterministic/dữ liệu cố định trong production. |
| **Compliance** | Bật security configuration thật | Provider, version, approved mode và key policy phù hợp môi trường. |
| **Performance** | Warmup và đo nhiều lần trên workload đại diện | So sánh latency/keygen, encap, decap, allocations; không lấy một lần đo làm SLA. |

### 12.2. Tính chất quan trọng của ciphertext sai

ML-KEM dùng **implicit rejection** khi một số ciphertext không hợp lệ: decapsulation **có thể trả một shared secret giả định** thay vì luôn ném lỗi tức thì. Vì vậy kiểm thử “sửa byte phải ném exception” là sai kỳ vọng tổng quát.

Điều cần bảo đảm ở cấp giao thức là **shared secret đã dẫn xuất không khớp**, dẫn tới **key confirmation/AEAD authentication thất bại** khi message bị sửa hoặc khi dùng sai private key. Đừng log raw shared secrets để debug và đừng để kết quả decapsulation khác nhau lộ ra theo timing/error oracle không cần thiết.

**Đừng coi shared-secret equality test trong demo là một cơ chế chống MITM:** một attacker có thể thay public key trước khi sender encapsulate. Cần xác thực public key trước khi dùng.

### 12.3. Bảng lỗi và cách xử lý

| Triệu chứng | Nguyên nhân thường gặp | Giải pháp |
| --- | --- | --- |
| `NoSuchAlgorithmException: ML-KEM` | JDK quá cũ, provider không cung cấp service hoặc bị tắt trong security configuration. | Dùng JDK 24+ có ML-KEM, kiểm tra danh sách provider/services. |
| `NoSuchProviderException` | Ép một tên provider không được đăng ký. | Cấu hình provider đúng; tránh hardcode khi không cần. |
| `InvalidAlgorithmParameterException` | Bộ tham số không được provider hỗ trợ. | Dùng `NamedParameterSpec.ML_KEM_512/768/1024` theo khả năng thực tế. |
| `InvalidKeyException` khi tạo `KEM.Encapsulator` | Public key sai loại, không thuộc bộ tham số/format provider chấp nhận. | Kiểm tra source/provider/key format và thực hiện interop test. |
| `InvalidKeyException` khi tạo `KEM.Decapsulator` | Private key không hợp lệ hoặc provider không hiểu opaque key. | Chọn KEM provider tương thích với nơi key được tạo/giữ. |
| `InvalidKeySpecException` | Dùng raw FIPS203 bytes như X.509/PKCS8 hoặc encoded key không hợp lệ. | Dùng đúng `X509EncodedKeySpec`/`PKCS8EncodedKeySpec` và decoder tương ứng. |
| `getEncoded() == null` | Provider cố tình cấm xuất private/secret key. | Tránh export, thực hiện tác vụ bên trong provider/HSM. |
| `Shared secrets match: false` trong demo | Mismatched keys, sai ciphertext, provider lỗi hoặc biến đổi giao thức không đúng. | Kiểm tra đúng cặp key, wire format và provider; không giải quyết bằng hardcode key. |
| Không có `KEM.getProvider()` | KEM chọn provider tại thời điểm tạo encapsulator/decapsulator. | Gọi `providerName()` trên các đối tượng đó. |
| `key.getAlgorithm()` in `ML-KEM` chứ không phải `ML-KEM-768` | Key trả tên **họ thuật toán**; bộ tham số là metadata riêng. | Ghi bộ tham số khi initialize/protocol metadata, đừng suy từ `getAlgorithm()`. |
| “ML-KEM đã bật nên kênh TLS được bảo vệ lượng tử” | API tồn tại không có nghĩa handshake đã negotiate. | Kiểm tra TLS named groups, peer support, policy và audit protocol. |
| Lỗi khi chuyển khóa sang provider khác | Key object thuộc implementation riêng, encoding/format không được hỗ trợ. | Test interoperability với public key chuẩn và cơ chế private key an toàn. |

## 13. Vận hành, quản trị vòng đời khóa và logging an toàn

### 13.1. Quy tắc bảo vệ khóa

- **Private key** và **shared secret** là bí mật: tránh log, debug dumps, exception messages, metrics labels, serialization tùy tiện.
- **Public key** có thể phân phối nhưng phải gắn đúng với **danh tính đã xác thực**; dùng chứng chỉ hoặc trust store đáng tin cậy khi phù hợp.
- Không lưu private key trong source code, file plaintext hoặc image/container layer công khai.
- Với HSM/KMS, kiểm tra **key generation, non-extractability, KEM service support, audit và rotation** trên thiết bị thật.
- Ghi **key ID, algorithm, parameter set, provider và version**, nhưng không ghi secret bytes. Dùng key ID ổn định để tra cứu private key và thiết kế thời gian hiệu lực/rotation.
- Không sử dụng một key pair cho nhiều giao thức không có security proof; tuân thủ key usage/lifecycle.
- Khi xóa `byte[]` tạm, xem đó là **best effort**, không bảo đảm xóa các bản sao bên trong provider.
- Với secret từ KEM, dùng KDF/AEAD theo giao thức để **tách khóa theo mục đích**; không dùng cùng bytes cho mọi vai trò.

### 13.2. Giám sát mà không lộ dữ liệu

Nên theo dõi:

| Metric | Có thể log | Không nên log |
| --- | --- | --- |
| JDK/provider | JDK vendor/build, provider name/version, algorithm và parameter set | Private key hoặc raw shared secret |
| Hiệu năng | Keygen/encap/decap latency, timeout/error counts | Ciphertext/private-key bytes trong log không cần thiết |
| Giao thức | Handshake outcome, selected algorithm, key ID, authenticated peer ID đã được xử lý quyền riêng tư | Raw application secrets, plaintext |
| Tài nguyên | CPU, memory, provider/hardware availability | HSM credentials/PIN hoặc key blobs |
| Lỗi | Loại exception, bước xảy ra, mã lỗi đã lọc | Full dump chứa khóa hoặc transcript bí mật |

Một log “Provider: SunJCE” **không chứng minh** key vẫn nằm trong HSM hoặc security boundary đúng. Cần kiểm tra KEM provider thực, key policy và auditing tại provider.

### 13.3. Khi nâng JDK/provider

1. Pin version JDK và provider trong test matrix, đừng coi default provider cố định vĩnh viễn.
2. Chạy self-test **keygen → encapsulate → decapsulate** khi triển khai, kiểm tra bộ tham số đúng.
3. Test export/import **public key**, không bắt buộc export **private key**.
4. Test một provider riêng và trường hợp provider missing/unavailable, không âm thầm chuyển sang thuật toán không tương đương.
5. Test key rotation, thông điệp được lưu trước rotation, key ID và khả năng giải mã/xác minh các phiên cũ theo retention policy.
6. Đánh giá thỏa thuận cryptographic protocol/hybrid key exchange ở tầng TLS hoặc application, không chỉ unit-test JCA.
7. Với chương trình JDK 24 sử dụng riêng ML-KEM, không giữ cờ preview không cần thiết; nếu đồng thời dùng `javax.crypto.KDF` bản preview của JDK 24 thì flags là chuyện riêng của phần KDF.
8. Theo dõi errata và hướng dẫn từ **NIST FIPS 203** cùng thông báo security updates của JDK/vendor.

## 14. Bài tập thực hành theo mức độ

1. Chạy `MLKEMJcaDemo` với `NamedParameterSpec.ML_KEM_512` và `ML_KEM_1024`. In **tên provider, ciphertext length và secret length** (không in secret).
2. So sánh `KeyPairGenerator.getInstance("ML-KEM")` (không initialize, chỉ để quan sát provider default) với `initialize(NamedParameterSpec.ML_KEM_768)` trên SunJCE; giải thích vì sao vẫn nên initialize tường minh.
3. Chạy `ListMlKemProviders` trong hai JDK distributions; so sánh services và kết quả thực tế của `getInstance`.
4. Thử `getInstance("ML-KEM", "ProviderNotInstalled")` và ghi nhận loại lỗi; không thêm fallback yếu.
5. Đọc `sender.providerName()`/`receiver.providerName()`. Vì sao không thể suy ra chúng chỉ từ `generator.getProvider()` trong mọi hệ thống?
6. Lưu `receiverKeys.getPublic().getEncoded()` vào một buffer thử nghiệm, tái dựng bằng `KeyFactory` và `X509EncodedKeySpec`, rồi encapsulate bằng public key tái dựng.
7. Thử dùng **private key khác** hoặc sửa encapsulation message; mô tả lý do **không được phụ thuộc ngoại lệ decap** để phát hiện tấn công.
8. Thiết kế một integration test không export được private key (HSM giả lập hoặc test double), xác minh code không gọi `getEncoded()` lên private key.
9. Vẽ sơ đồ tách biệt **ML-KEM → HKDF → AEAD** và đánh dấu rõ dữ liệu bí mật/công khai, vai trò sender/receiver.
10. Lập chính sách key rotation và provider migration: metadata nào phải versioned để biết dùng key nào, tập tham số nào và wire encoding nào.
11. Benchmark ba bộ tham số trên đúng JDK/CPU/HSM mục tiêu: keygen latency, encap/decap throughput, p95/p99, handshake message size.
12. Viết một đoạn giải thích vì sao `ML-DSA` không thay thế `ML-KEM` và vì sao ML-KEM không chứng thực public key.

## 15. Nguồn chính thức và ghi nhớ

- [OpenJDK JEP 496 — Quantum-Resistant Module-Lattice-Based Key-Encapsulation Mechanism](https://openjdk.org/jeps/496): mốc hỗ trợ **ML-KEM final trong JDK 24**.
- [NIST FIPS 203 — Module-Lattice-Based Key-Encapsulation Mechanism Standard](https://csrc.nist.gov/pubs/fips/203/final): ba bộ tham số, thuật toán và mô hình bảo mật hậu lượng tử. Xem ghi chú errata hiện hành trên trang chuẩn.
- [Oracle JDK 24 — Security Providers](https://docs.oracle.com/en/java/javase/24/security/oracle-providers.html): SunJCE/ML-KEM, provider precedence và default parameter set.
- [Oracle JDK 27 — Security Providers](https://docs.oracle.com/en/java/javase/27/security/oracle-providers.html): danh sách hiện hành `KeyPairGenerator`, `KeyFactory`, `KEM` ML-KEM của SunJCE và chú ý không hardcode provider khi không có lý do.
- [Oracle JDK 24 — `KeyPairGenerator`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/security/KeyPairGenerator.html): `getInstance`, `initialize(AlgorithmParameterSpec, SecureRandom)`, `getProvider` và `generateKeyPair`.
- [Oracle JDK 27 — `NamedParameterSpec`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/spec/NamedParameterSpec.html): `ML_KEM_512`, `ML_KEM_768`, `ML_KEM_1024`; các hằng có từ JDK 24.
- [Oracle JDK 27 — `KEM`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/javax/crypto/KEM.html): `getInstance`, `newEncapsulator`, `newDecapsulator`, delayed provider selection.
- [Oracle JDK 27 — `KEM.Encapsulator`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/javax/crypto/KEM.Encapsulator.html): `encapsulate()` và `providerName()`.
- [Oracle JDK 27 — `KEM.Decapsulator`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/javax/crypto/KEM.Decapsulator.html): `decapsulate()` và `providerName()`.
- [Oracle JDK 27 — `KeyFactory`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/KeyFactory.html), [`X509EncodedKeySpec`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/spec/X509EncodedKeySpec.html): import public key encoded.
- [Oracle JDK 27 — Java Cryptography Architecture Reference Guide](https://docs.oracle.com/en/java/javase/27/security/java-cryptography-architecture-jca-reference-guide.html): cơ chế service lookup, provider, KEM và crypto workflow.
- [Oracle JDK 24 — Java Security Standard Algorithm Names](https://docs.oracle.com/en/java/javase/24/docs/specs/security/standard-names.html): tên `ML-KEM`, `ML-KEM-512/768/1024` và quy tắc tên thuật toán key.
- [OpenJDK JEP 510 — Key Derivation Function API](https://openjdk.org/jeps/510): HKDF/KDF trở thành API chuẩn từ JDK 25.
- [NIST SP 800-227 — Recommendations for Key-Encapsulation Mechanisms](https://csrc.nist.gov/pubs/sp/800/227/final): hướng dẫn triển khai/khả năng sử dụng KEM trong giao thức bảo mật.

**Ghi nhớ:** ML-KEM theo **FIPS 203** được hỗ trợ **chính thức từ JDK 24 (JEP 496)**, còn `javax.crypto.KEM` đã final từ JDK 21. Để sinh key pair, chọn **`KeyPairGenerator.getInstance("ML-KEM")`**, **`initialize(NamedParameterSpec.ML_KEM_768, new SecureRandom())`**, rồi **`generateKeyPair()`**. Với JCA, **để provider được chọn theo cấu hình** trừ khi có yêu cầu cụ thể, kiểm chứng bằng **`generator.getProvider()`**; khi encapsulate/decapsulate, phải xem **`Encapsulator.providerName()`** và **`Decapsulator.providerName()`** vì KEM có thể chọn provider muộn theo key. Public key phải **được xác thực**, private key và shared secret phải **giữ bí mật**, và ML-KEM cần được phối hợp với **KDF, AEAD và protocol được phân tích** để tạo kênh liên lạc an toàn.
