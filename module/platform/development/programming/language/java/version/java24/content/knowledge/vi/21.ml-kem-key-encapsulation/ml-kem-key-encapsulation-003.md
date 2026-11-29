# Các bộ tham số ML-KEM-512, ML-KEM-768 và ML-KEM-1024

## 1. Mục tiêu và tình trạng hỗ trợ trên Java 24

**ML-KEM** (*Module-Lattice-Based Key-Encapsulation Mechanism*) là cơ chế **đóng gói và khôi phục bí mật chung** (*key encapsulation mechanism*, KEM) dựa trên bài toán lattice, được NIST chuẩn hóa trong **FIPS 203** năm 2024. Nó thuộc nhóm mật mã được thiết kế để kháng các cuộc tấn công sử dụng máy tính lượng tử quy mô đủ lớn. Trong **Java 24**, **JEP 496** đưa ML-KEM vào các thành phần bảo mật chuẩn của JDK, với ba bộ tham số:

- **`ML-KEM-512`** — NIST **security category 1**.
- **`ML-KEM-768`** — NIST **security category 3**.
- **`ML-KEM-1024`** — NIST **security category 5**.

Đề bài của chương **Trao đổi khóa ML-KEM** trong module **`JAVA_VERSION_JAVA24`** là nhận diện chính xác **ba bộ tham số**, hiểu khác biệt về mức bảo mật, kích thước khóa và bản mã, chọn đúng tham số bằng **`NamedParameterSpec`**, rồi kiểm chứng giao thức **KeyGen → Encaps → Decaps** với các API JCA/JCE.

> **Tình trạng hiện hành (tháng 11/2026):** ML-KEM theo JEP 496 **đã là tính năng chính thức từ JDK 24**, tiếp tục có trong các JDK mới như Java 25/26/27. **Không cần `--enable-preview` hoặc `--add-modules`** chỉ để dùng ML-KEM. `javax.crypto.KEM` đã tồn tại từ Java 21, nhưng **SunJCE chỉ thêm thuật toán ML-KEM từ Java 24**. JDK 24 là bản non-LTS đã qua vòng cập nhật thông thường của Oracle; trong dự án mới, nên sử dụng JDK đang được hỗ trợ (ví dụ Java 25 LTS), đồng thời kiểm tra provider của chính bản phân phối JVM. Đừng nhầm trạng thái này với `javax.crypto.KDF`, vốn **preview trong Java 24** và được chuẩn hóa từ Java 25.

**Những gì ML-KEM không làm:** Nó **không tự xác thực danh tính** người gửi/người nhận, **không phải chữ ký số** (đó là lớp bài toán của ML-DSA), **không trực tiếp mã hóa dữ liệu lớn**, và **không bảo đảm an toàn cho một ứng dụng chỉ nhờ gọi một API**. Một giao thức hoàn chỉnh còn cần phân phối khóa công khai có xác thực, dẫn xuất khóa, mã hóa xác thực, quản lý vòng đời khóa và phòng chống tấn công downgrade.

## 2. Mô hình hoạt động của KEM

ML-KEM có **ba thao tác** chuẩn:

1. **KeyGen**: bên nhận tạo cặp **encapsulation key** (khóa công khai) và **decapsulation key** (khóa bí mật).
2. **Encaps**: bên gửi dùng **khóa công khai đã xác thực** của bên nhận để tạo **ciphertext KEM** (*encapsulation message*) cùng **shared secret**.
3. **Decaps**: bên nhận dùng **khóa bí mật** và ciphertext KEM để khôi phục **shared secret tương ứng**.

```text
       BÊN NHẬN                                      BÊN GỬI
 ┌─────────────────────┐                     ┌────────────────────────┐
 │ ML-KEM.KeyGen       │                     │ Nhận public key        │
 │ public ek / private dk│                   │ (xác minh danh tính!)  │
 └───────┬─────────┬───┘                     └──────────┬─────────────┘
         │         │                                  │
      public ek ─────────────────────────────────────►│
         │         │                                  ▼
         │         │                         ML-KEM.Encaps(ek)
         │         │                           ┌──────┴──────┐
         │         │                           │             │
         │         │                        shared K      ciphertext c
         │         │                           │             │
         │         │                           │  ◄──────────┘
         │         ▼                           │  truyền c công khai
         │    ML-KEM.Decaps(dk, c)             │
         │         │                           │
         │      shared K' ◄──── K' = K ────────┘
         │
         └─ khóa bí mật dk KHÔNG truyền qua mạng
```

Ở đường đi thành công và không có can thiệp, **`K' = K` với xác suất áp đảo**. Ciphertext `c` và encapsulation public key có thể truyền công khai; còn `dk` và `K` phải giữ bí mật.

**Đặt đúng thuật ngữ:** KEM tạo ra một **shared secret**, không cung cấp một phiên trao đổi khóa *mutual authentication* đầy đủ. Nếu attacker thay thế khóa công khai của bên nhận, bên gửi có thể encapsulate cho attacker. Vì vậy **xác thực khóa công khai** qua certificate, chữ ký hoặc một cơ chế đã được kiểm chứng là bắt buộc trong thiết kế thực tế.

## 3. Bảng so sánh ba bộ tham số theo NIST FIPS 203

Đây là bảng trung tâm của bài. Các kích thước dưới đây là **định dạng dữ liệu ML-KEM thô theo FIPS 203**, không phải kích thước object Java hoặc file certificate:

| Thuộc tính | `ML-KEM-512` | `ML-KEM-768` | `ML-KEM-1024` |
| --- | ---: | ---: | ---: |
| **NIST security category** | **1** | **3** | **5** |
| Public encapsulation key `ek` | **800 byte** | **1.184 byte** | **1.568 byte** |
| Private decapsulation key `dk` | **1.632 byte** | **2.400 byte** | **3.168 byte** |
| Ciphertext / encapsulation message `c` | **768 byte** | **1.088 byte** | **1.568 byte** |
| **Shared secret `K`** | **32 byte** | **32 byte** | **32 byte** |
| Mức bảo mật tham chiếu của NIST | AES-128 key search | AES-192 key search | AES-256 key search |

Nguồn: **NIST FIPS 203, Bảng 2 và 3**; các số liệu này cũng được xác nhận trong **RFC 9936 (2026), Phụ lục B**.

### Hiểu đúng các con số 512, 768 và 1024

- **`512/768/1024` không phải số bit của shared secret**. Cả ba tạo bí mật dài **256 bit (32 byte)**.
- Chúng cũng **không có nghĩa** khóa công khai chỉ dài 512/768/1024 bit; riêng `ek` đã dài 800/1.184/1.568 **byte**.
- **Security category 1/3/5** là các **mức tham chiếu** theo định nghĩa đánh giá mật mã hậu lượng tử của NIST. Không diễn giải đơn giản thành “ML-KEM-1024 bảo đảm đúng 256 bit quantum security” trên mọi mô hình tấn công.
- Tên bộ tham số, mức an ninh và độ dài shared secret là **ba thuộc tính khác nhau**. Đừng dùng `secret.length == 32` để đoán tham số nào đã được sử dụng.

### Chi phí truyền dữ liệu trên mạng

Nếu bài toán cần chuyển **public encapsulation key** và **KEM ciphertext** ở dạng FIPS thô trong một phiên, tổng payload lý thuyết (chưa tính metadata giao thức, certificate, ASN.1, chữ ký, framing hay TLS) là:

| Bộ tham số | `ek + c` (byte) | Chênh so với 512 |
| --- | ---: | ---: |
| `ML-KEM-512` | 800 + 768 = **1.568** | — |
| `ML-KEM-768` | 1.184 + 1.088 = **2.272** | **+704 byte** |
| `ML-KEM-1024` | 1.568 + 1.568 = **3.136** | **+1.568 byte** |

Khi public key được giữ lâu, phân phối trước hoặc cache an toàn, chi phí cần truyền **mỗi lần encapsulate** chủ yếu là ciphertext tương ứng. Khi public key nằm trong một certificate hoặc cấu trúc ASN.1 khác, kích thước **wire format thực tế lớn hơn** các số thô này.

**Đánh đổi:** tăng security category làm khóa và ciphertext lớn hơn, đồng thời thông thường tăng chi phí tính toán và bộ nhớ. Không mặc định `ML-KEM-1024` tốt nhất cho mọi ứng dụng; lựa chọn phải theo yêu cầu chính sách, giao thức, tài nguyên máy khách và ngân sách độ trễ/băng thông.

## 4. Những tham số toán học phía sau tên gọi

FIPS 203 mô tả ML-KEM qua hai hằng số chung và năm tham số thay đổi:

| Tham số FIPS 203 | `ML-KEM-512` | `ML-KEM-768` | `ML-KEM-1024` |
| --- | ---: | ---: | ---: |
| `n` — bậc đa thức | 256 | 256 | 256 |
| `q` — modulus | 3329 | 3329 | 3329 |
| `k` — chiều ma trận/module rank | **2** | **3** | **4** |
| `η₁` — phân bố nhiễu cho một số vector | 3 | 2 | 2 |
| `η₂` — phân bố nhiễu cho thành phần khác | 2 | 2 | 2 |
| `dᵤ` — bit nén của thành phần `u` | 10 | 10 | 11 |
| `dᵥ` — bit nén của thành phần `v` | 4 | 4 | 5 |
| Yêu cầu cường độ RBG tối thiểu | 128 bit | 192 bit | 256 bit |

Trong đó:

- **`n = 256`** và **`q = 3329`** giống nhau ở cả ba biến thể; không phải cứ tăng 512 → 1024 thì bậc đa thức sẽ tăng gấp đôi.
- **`k`** ảnh hưởng số thành phần của các vector/ma trận của bài toán *module learning with errors* (MLWE); tăng `k` là yếu tố lớn ảnh hưởng kích thước khóa và công việc tính toán.
- **`η₁`, `η₂`** quy định phân bố nhiễu được dùng trong các bước nội tại.
- **`dᵤ`, `dᵥ`** tác động tới số bit dùng để nén các thành phần của ciphertext.
- **RBG strength** là yêu cầu về **nguồn sinh bit ngẫu nhiên**, **không phải** độ dài shared secret hoặc chứng nhận rằng một đối tượng `SecureRandom` bất kỳ có đúng mức đó.

**Trong ứng dụng Java, không tự truyền các biến `k/η/d` để ghép ra một ML-KEM “tùy chỉnh”**. FIPS 203 phê duyệt **ba tập hợp tham số nguyên vẹn**; hãy sử dụng `NamedParameterSpec.ML_KEM_512`, `ML_KEM_768` hoặc `ML_KEM_1024`. Việc viết lại thuật toán ML-KEM trong ứng dụng để chỉnh vài tham số có thể làm mất tính tương thích và bảo đảm bảo mật.

## 5. Chọn bộ tham số nào cho sản phẩm?

Không có lựa chọn “nhanh nhất mà vẫn an toàn với mọi tình huống”. Hãy bắt đầu từ **threat model, chính sách bảo mật và giao thức liên thông**:

| Trường hợp sử dụng | Hướng chọn | Lưu ý |
| --- | --- | --- |
| Thiết bị/băng thông bị giới hạn nhưng yêu cầu **category 1** đáp ứng chính sách | **`ML-KEM-512`** | Tiết kiệm public key/ciphertext; không dùng khi chuẩn tích hợp bắt buộc category cao hơn. |
| Ứng dụng phổ biến, muốn cân bằng bảo mật/kích thước/hiệu năng | **`ML-KEM-768`** | Là điểm khởi đầu thực dụng khi giao thức cho phép; đây cũng là cấu hình mặc định của SunJCE khi không `initialize` rõ, nhưng vẫn nên chọn tường minh. |
| Dữ liệu/khóa dài hạn, chính sách yêu cầu **category 5** | **`ML-KEM-1024`** | Độ lớn public key/ciphertext/CPU cao hơn; cần test với client yếu, handshake và bộ nhớ. |
| Giao thức/đối tác đã ấn định một biến thể | **Đúng biến thể quy định** | Không tự đàm phán mức thấp hơn hoặc thay bằng “mạnh hơn” nếu khiến thông điệp không còn tương thích. |
| Hệ thống cần bảo đảm cả bảo mật cổ điển và hậu lượng tử | **Cấu trúc hybrid đã tiêu chuẩn hóa** | Không tự ghép hai shared secret bằng phép cộng/XOR không theo đặc tả. |

**Lựa chọn mặc định phải có chủ đích.** SunJCE của JDK 24 có thể dùng `ML-KEM-768` khi generator `ML-KEM` chưa khởi tạo tham số, nhưng đó là **mặc định của provider**, không phải một yêu cầu bắt buộc của giao thức. Khi tương tác với hệ thống khác, cố định tham số bằng `NamedParameterSpec` và lưu/publish thông tin algorithm identifier phù hợp.

### Security category không thay thế đánh giá toàn giao thức

Lựa chọn ML-KEM-1024 không tự làm TLS, phiên KEM tự thiết kế hoặc khóa AES đầu ra “bảo mật category 5” nếu:

- Public key không được xác thực, dẫn tới **man-in-the-middle**.
- KDF, key schedule hoặc thuật toán mã hóa/độ dài khóa đối xứng không đáp ứng mục tiêu.
- Cơ chế đàm phán cho phép **downgrade** xuống bộ tham số yếu hơn.
- Khóa bí mật lộ qua log, backup kém an toàn, thời điểm lưu, lỗi truy cập hoặc side channel.
- Hệ thống sử dụng khóa dài hạn không thay thế/cập nhật định kỳ, hoặc quản lý chứng chỉ chưa đúng.

**Thông điệp chính:** Bộ tham số quyết định đặc tính của **ML-KEM**, không phải mọi bảo đảm của cả ứng dụng.

## 6. Java 24 ánh xạ ba bộ tham số vào API nào?

JEP 496 bổ sung hỗ trợ ML-KEM cho các engine JCA/JCE quen thuộc:

| Java API | Vai trò |
| --- | --- |
| `java.security.KeyPairGenerator` | Sinh public/private key của một bộ ML-KEM đã chọn. |
| `java.security.spec.NamedParameterSpec` | Biểu diễn **bộ tham số**: `ML_KEM_512`, `ML_KEM_768`, `ML_KEM_1024`. |
| `javax.crypto.KEM` | Tạo encapsulator từ public key và decapsulator từ private key. |
| `javax.crypto.KEM.Encapsulated` | Mang `SecretKey`, ciphertext/encapsulation message, thông tin cần thiết khác. |
| `java.security.KeyFactory` | Khôi phục/biến đổi key qua key specifications hoặc key encoding phù hợp. |
| **`SunJCE`** (trong Oracle/OpenJDK 24) | Provider có các triển khai ML-KEM; môi trường khác cần kiểm tra khả năng hỗ trợ. |

Đây là **API chính thức từ Java 24**; không phải mã preview. `KEM` và `KeyPairGenerator` cùng dùng thuật toán **`"ML-KEM"`** với key thuộc một bộ tham số cụ thể:

```java
import java.security.KeyPairGenerator;
import java.security.spec.NamedParameterSpec;
import javax.crypto.KEM;

KeyPairGenerator generator =
        KeyPairGenerator.getInstance("ML-KEM");
generator.initialize(NamedParameterSpec.ML_KEM_768);

KEM kem = KEM.getInstance("ML-KEM");
```

Đây là **đoạn trong một method** có xử lý checked exceptions, chưa phải file chạy độc lập. Tạo cặp khóa với `NamedParameterSpec.ML_KEM_512` hoặc `ML_KEM_1024` tương tự.

### Có thể chọn theo tên thuật toán riêng của bộ tham số

Ngoài `"ML-KEM"`, Java Security Standard Algorithm Names công bố các tên:

```java
KeyPairGenerator.getInstance("ML-KEM-512");
KeyPairGenerator.getInstance("ML-KEM-768");
KeyPairGenerator.getInstance("ML-KEM-1024");
```

Những tên trên được hỗ trợ bởi **SunJCE**, nhưng khi cần mã tổng quát, mẫu **`getInstance("ML-KEM")` + `initialize(NamedParameterSpec...)`** dễ kiểm tra và lặp lại hơn. **`keyPair.getPublic().getAlgorithm()` có thể chỉ trả `"ML-KEM"`**, chứ không đưa ra `"ML-KEM-768"`. Đừng dùng `getAlgorithm()` làm phương pháp duy nhất để biết bộ tham số.

### Không truyền `512/768/1024` như độ dài khóa kiểu RSA

```java
// Không dùng cách suy luận kiểu RSA:
// generator.initialize(768);

// Đúng: chọn bộ tham số FIPS 203:
generator.initialize(NamedParameterSpec.ML_KEM_768);
```

Các tên `512/768/1024` ở đây định danh **cả một bộ tham số lattice**, không phải `keysize` tùy chỉnh bằng số bit theo mô hình RSA/AES.

## 7. Ví dụ Java hoàn chỉnh: kiểm tra cả ba bộ tham số

Tạo tệp **`MlKemParameterSetsDemo.java`**:

```java
import java.security.GeneralSecurityException;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.security.spec.NamedParameterSpec;
import java.util.Arrays;
import javax.crypto.KEM;
import javax.crypto.SecretKey;

public class MlKemParameterSetsDemo {
    private static final SecureRandom RANDOM = new SecureRandom();

    private static void test(
            NamedParameterSpec parameters,
            int expectedCiphertextBytes) throws GeneralSecurityException {

        // Bên nhận: sinh cặp khóa cho đúng bộ tham số.
        KeyPairGenerator generator =
                KeyPairGenerator.getInstance("ML-KEM");
        generator.initialize(parameters, RANDOM);
        KeyPair pair = generator.generateKeyPair();

        // Bên gửi: dùng public key của bên nhận.
        KEM kem = KEM.getInstance("ML-KEM");
        KEM.Encapsulator encapsulator =
                kem.newEncapsulator(pair.getPublic());
        KEM.Encapsulated output = encapsulator.encapsulate();

        SecretKey senderSecret = output.key();
        byte[] ciphertext = output.encapsulation(); // CHỈ bản mã công khai

        // Bên nhận: dùng private key và ciphertext.
        KEM.Decapsulator decapsulator =
                kem.newDecapsulator(pair.getPrivate());
        SecretKey receiverSecret =
                decapsulator.decapsulate(ciphertext);

        // Những con số này kiểm tra wire-format KEM,
        // KHÔNG dùng publicKey.getEncoded().length ở đây.
        if (ciphertext.length != expectedCiphertextBytes
                || encapsulator.encapsulationSize()
                        != expectedCiphertextBytes
                || decapsulator.encapsulationSize()
                        != expectedCiphertextBytes
                || encapsulator.secretSize() != 32
                || decapsulator.secretSize() != 32) {
            throw new AssertionError(
                    "Kích thước KEM không khớp FIPS 203: "
                            + parameters.getName());
        }

        // Chỉ demo với provider phần mềm SunJCE cho phép export.
        // Không ép hardware-backed keys phải export trong production.
        byte[] senderBytes = senderSecret.getEncoded();
        byte[] receiverBytes = receiverSecret.getEncoded();
        try {
            if (senderBytes == null || receiverBytes == null) {
                throw new IllegalStateException(
                        "Provider không cho phép xuất secret để test");
            }
            if (senderBytes.length != 32
                    || receiverBytes.length != 32
                    || !MessageDigest.isEqual(
                            senderBytes, receiverBytes)) {
                throw new AssertionError("Shared secret không khớp");
            }

            System.out.printf(
                    "%-12s | ciphertext=%4d B | secret=%2d B | OK%n",
                    parameters.getName(),
                    ciphertext.length, senderBytes.length);
        } finally {
            if (senderBytes != null) {
                Arrays.fill(senderBytes, (byte) 0);
            }
            if (receiverBytes != null) {
                Arrays.fill(receiverBytes, (byte) 0);
            }
        }
    }

    public static void main(String[] args)
            throws GeneralSecurityException {
        System.out.println("JDK: " + Runtime.version());

        test(NamedParameterSpec.ML_KEM_512, 768);
        test(NamedParameterSpec.ML_KEM_768, 1088);
        test(NamedParameterSpec.ML_KEM_1024, 1568);
    }
}
```

### Biên dịch và chạy bằng JDK 24

```bash
java -version
javac -version
javac --release 24 MlKemParameterSetsDemo.java
java MlKemParameterSetsDemo
```

Hai lệnh kiểm tra phiên bản cần hiển thị **Java 24** nếu đang muốn tái hiện đúng JEP 496. **Không thêm `--enable-preview`** cho ví dụ này. Trên JDK 25/26/27 có SunJCE hỗ trợ ML-KEM, có thể biên dịch và chạy lại với toolchain tương ứng, ví dụ `javac --release 25 ...` và `java ...` trên JDK 25.

Kết quả dự kiến:

```text
JDK: 24...
ML-KEM-512   | ciphertext= 768 B | secret=32 B | OK
ML-KEM-768   | ciphertext=1088 B | secret=32 B | OK
ML-KEM-1024  | ciphertext=1568 B | secret=32 B | OK
```

Đoạn `JDK: 24...` biểu diễn phiên bản build thay đổi theo runtime, không phải kết quả chính xác từng ký tự. **Không có bytes khóa bí mật hay ciphertext nào bị in ra log**; chỉ có metadata về chiều dài và trạng thái `OK`.

**Tại sao dùng `MessageDigest.isEqual`?** Đây là cách so sánh mảng bytes có cân nhắc về thời gian thực thi cho test bí mật trong provider phần mềm. Dù vậy, điều đó **không biến đoạn demo thành một giao thức xác thực an toàn**, và trong production không cần export shared secret chỉ để so sánh. Hai bên thuộc hai máy khác nhau phải **dẫn xuất và sử dụng shared secret** theo key schedule đã được xác thực của giao thức.

### Phân biệt kết quả do `getEncoded()` trả về

- `KEM.Encapsulated.encapsulation()` là **KEM ciphertext `c`**, có đúng độ dài FIPS 203 cho từng biến thể.
- `SecretKey.getEncoded()` trong demo SunJCE trả **raw shared secret 32 byte**. Provider khác có thể **không cho phép xuất** keying material.
- `PublicKey.getEncoded()` của khóa ML-KEM trong JCA thường là **X.509 SubjectPublicKeyInfo**, có các byte ASN.1/algorithm identifier **ngoài 800/1.184/1.568 byte của encapsulation key thô**.
- `PrivateKey.getEncoded()` thường là **PKCS#8 PrivateKeyInfo**, có cấu trúc bao ngoài, không phải mặc định đúng kích thước `dk` FIPS 203. Với private key trong HSM, `getEncoded()` có thể trả `null`.

**Không viết unit test kiểu `pair.getPublic().getEncoded().length == 1184`**: điều đó nhầm *ASN.1 key encoding* với *raw encapsulation key*. Muốn xác minh kích thước FIPS thô phải dùng parser/encoding thích hợp theo đặc tả, hoặc chỉ kiểm tra `encapsulationSize()`/`ciphertext.length` khi mục đích là thử KEM.

## 8. Tại sao shared secret 32 byte dù mức bảo mật khác nhau?

ML-KEM theo **FIPS 203** quy định shared secret có **256 bit** ở cả ba bộ tham số. Bộ `ML-KEM-1024` tăng mức khó của bài toán khôi phục bí mật khi có thông tin khóa công khai/ciphertext so với `ML-KEM-512`; điều đó **không cần** tăng kích thước đầu ra KEM lên 1024 bit.

```text
               Các bộ tham số khác nhau
  ML-KEM-512          ML-KEM-768          ML-KEM-1024
  category 1          category 3          category 5
       │                   │                   │
      Encaps              Encaps              Encaps
       │                   │                   │
       ▼                   ▼                   ▼
      32 B                32 B                32 B
  shared secret       shared secret       shared secret
```

Ví dụ, một giao thức có thể đưa 32 byte đó làm **input keying material** cho **HKDF** để dẫn xuất các khóa AES và HMAC khác nhau cho từng chiều giao tiếp. Không nên sử dụng cùng một shared secret cho nhiều mục đích bằng cách cắt chuỗi tùy ý mà không có key schedule phù hợp; dùng **`salt`/`info` và domain separation** theo giao thức.

**Chú ý phiên bản:** Java 24 có `javax.crypto.KDF` và HKDF dưới dạng **preview** (JEP 478), phải bật preview khi dùng API KDF trong cùng chương trình. Từ Java 25 (JEP 510), KDF chính thức và không cần preview. Để minh họa **ML-KEM chuẩn, không phụ thuộc preview**, ví dụ mục 7 chỉ sử dụng `KEM`, không thêm `KDF`.

## 9. Xử lý ciphertext sai và cơ chế implicit rejection

**ML-KEM có cơ chế implicit rejection** theo FIPS 203. Cần phân biệt **hai loại vấn đề**:

| Đầu vào | Hành vi cần hiểu | Kết luận bảo mật |
| --- | --- | --- |
| Ciphertext đúng, private key khớp | `Decaps` phục hồi shared secret tương ứng với bên gửi, ngoại trừ xác suất lỗi cực nhỏ | Đây là đường đi bình thường của KEM. |
| Ciphertext **sai chiều dài**, định dạng không chấp nhận | `KEM.Decapsulator.decapsulate(...)` có thể ném `DecapsulateException`; Javadoc yêu cầu độ dài khớp `encapsulationSize()` | Có thể từ chối đầu vào sai cấu trúc **trước khi** dùng làm keying material. |
| Ciphertext **đúng chiều dài nhưng đã bị thay đổi** | ML-KEM áp dụng implicit rejection: thường **trả một shared secret không khớp** bên gửi thay vì báo rõ một lỗi xác thực | **Không được dựa vào việc “không ném lỗi” để khẳng định thông điệp là thật.** |
| Public key sai hoặc bị attacker thay thế | Bên gửi encapsulate cho khóa không thuộc bên nhận | Phải có **xác thực khóa** và key confirmation / authenticated encryption ở tầng giao thức. |

**Cơ chế implicit rejection quan trọng cho khả năng chống tấn công phân biệt thông qua lỗi giải mã.** Không thay nó bằng logic ứng dụng cố đưa lỗi cụ thể “ciphertext đã bị sửa” trước khi giao thức xác thực đầu kia. Khâu nhận nên kiểm tra size, loại tham số, giới hạn tài nguyên, sau đó để protocol authentication (ví dụ AEAD tag, xác thực bắt tay) phát hiện khóa không trùng.

### Ví dụ kiểm tra sai kích thước (đoạn minh họa)

```java
import javax.crypto.DecapsulateException;

byte[] truncated =
        Arrays.copyOf(ciphertext, ciphertext.length - 1);

try {
    decapsulator.decapsulate(truncated);
    throw new AssertionError("Phải từ chối ciphertext sai chiều dài");
} catch (DecapsulateException expected) {
    System.out.println("Đã từ chối ciphertext sai kích thước");
}
```

Đây là **đoạn code nằm trong method**, dùng `ciphertext` và `decapsulator` từ ví dụ mục 7, không phải file Java độc lập. **Không dùng mã này để “test xác thực” ciphertext đúng độ dài**; cấu trúc KEM và cơ chế xác thực giao thức là hai việc khác nhau.

## 10. Chọn provider và vấn đề tương thích

ML-KEM ở JDK 24 được triển khai trong provider **`SunJCE`** của bản phân phối Oracle/OpenJDK thông thường; các provider khác có thể bổ sung triển khai riêng.

```java
import java.security.Provider;
import java.security.Security;

for (Provider provider : Security.getProviders()) {
    boolean hasKpg =
            provider.getService("KeyPairGenerator", "ML-KEM") != null;
    boolean hasKem =
            provider.getService("KEM", "ML-KEM") != null;

    if (hasKpg || hasKem) {
        System.out.printf(
                "%s: KeyPairGenerator=%s, KEM=%s%n",
                provider.getName(), hasKpg, hasKem);
    }
}
```

Đây là code minh họa **trong một method**. Việc provider đăng ký thuật toán chưa bảo đảm nó hỗ trợ mọi loại khóa, hardware slot hay parameter set cho một thao tác cụ thể; phải chạy smoke test với key material thực tế và đúng cấu hình provider.

### Chọn tự động hay ghim provider?

- `KeyPairGenerator.getInstance("ML-KEM")` và `KEM.getInstance("ML-KEM")` dùng **provider selection của JCA**: phù hợp với mã có nhu cầu đa nền tảng.
- `KeyPairGenerator.getInstance("ML-KEM", "SunJCE")` hoặc `KEM.getInstance("ML-KEM", "SunJCE")` **ghim provider**: chỉ làm khi có yêu cầu kiểm thử, chứng nhận hay kiểm soát triển khai cụ thể.
- `KEM` có thể chọn provider ở bước `newEncapsulator(publicKey)` hoặc `newDecapsulator(privateKey)` khi chưa ghim provider; một `KEM` có thể dẫn tới provider khác nhau cho hai loại key. Kiểm tra `encapsulator.providerName()` và `decapsulator.providerName()` **khi thực sự cần chẩn đoán**, không giả định thứ tự provider giống nhau trên mọi JDK.
- Việc một thuật toán là tiêu chuẩn **FIPS 203** không có nghĩa một triển khai SunJCE/HSM bất kỳ **đã được chứng nhận FIPS 140**. Yêu cầu tuân thủ phải xem đúng module, phiên bản, cấu hình và chính sách của tổ chức.

### ML-KEM chuẩn hóa **không đồng nhất** với “Kyber” tiền tiêu chuẩn

ML-KEM có nguồn gốc từ **CRYSTALS-Kyber**, nhưng **FIPS 203 đã có các điều chỉnh** đối với thuật toán/định dạng/kiểm tra đầu vào so với những biến thể Kyber tiền tiêu chuẩn. Do đó:

- **Không** coi tên `Kyber768` của một thư viện 2022–2023 là tương đương nhị phân với `ML-KEM-768` của JDK 24.
- **Không** nạp ciphertext/khóa “Kyber round 3” vào `KEM.getInstance("ML-KEM")` rồi mong giải mã được; cần xác minh định dạng và phiên bản chuẩn.
- Khi chuyển hệ thống có khóa cũ, phải có **kế hoạch migration protocol/key management** phù hợp; không tự sửa byte array để ép tương thích.

Các khuyến nghị này được nhắc lại trong **RFC 9936 (2026)** và tài liệu chuyển đổi PQC mới hơn; vì vậy chúng vẫn có giá trị khi nâng JDK.

## 11. Cách chọn tập tham số để triển khai an toàn

### 11.1. Xác thực và truyền khóa công khai

Giao thức cần công bố/nhận một **encapsulation public key** cùng cách xác thực owner của key. Nếu vận chuyển dưới dạng `PublicKey.getEncoded()`, đó thường là **X.509 SubjectPublicKeyInfo**: bên nhận phải parse thông qua `KeyFactory` thích hợp, kiểm tra algorithm identifier, xác thực chứng chỉ/chữ ký và bảo vệ khỏi downgrade.

`ML-KEM` **không ký dữ liệu**. Khi dùng certificate, cần **thuật toán chữ ký khác** (như ML-DSA theo FIPS 204, hoặc chữ ký đã được chính sách triển khai chấp thuận). Không tạo self-signed “chữ ký ML-KEM” vì thuật toán không hỗ trợ ký.

### 11.2. Sử dụng khóa đúng mục đích sau KEM

Tài liệu **NIST SP 800-227 bản chính thức năm 2025** khuyến nghị thiết kế KEM trong hệ thống với các thành phần an toàn phù hợp. Đối với giao thức thực:

1. Xác nhận identity/public key và bộ tham số đã thương lượng.
2. Encapsulate/decapsulate đúng biến thể.
3. Dẫn xuất khóa theo **key schedule đã được chuẩn hóa**, sử dụng domain separation và context.
4. Mã hóa dữ liệu bằng **AEAD** hoặc primitive được giao thức chỉ định (ví dụ AES-GCM) với nonce/IV đúng cách.
5. Xác thực bản tin, bảo vệ replay và downgrade, xử lý lỗi an toàn.
6. Quản lý vòng đời khóa: tạo từ entropy thích hợp, lưu bí mật, thu hồi và xoay vòng.

**Không tự phát minh hybrid KEM.** Nếu cần kết hợp secret từ X25519 và ML-KEM, hãy dùng một **cấu trúc hybrid đã được tiêu chuẩn hóa** cho giao thức cụ thể (ví dụ profile TLS được tổ chức hỗ trợ), không ghép bằng `XOR`, `+` hoặc `Arrays.copyOf(...)` tùy ý.

### 11.3. Lựa chọn cho hệ thống lớn

Với 1.000 phiên bắt tay đồng thời, riêng **ciphertext KEM** cần tối thiểu:

| Bộ tham số | Ciphertext cho 1.000 phiên (thô) |
| --- | ---: |
| `ML-KEM-512` | **768.000 byte** |
| `ML-KEM-768` | **1.088.000 byte** |
| `ML-KEM-1024` | **1.568.000 byte** |

Các phép nhân chỉ **minh họa chi phí truyền KEM ciphertext**, chưa tính certificate, handshake, transport, fragmentation, buffer allocation, retransmission hoặc khung giao thức. Cần benchmark CPU, allocation, memory và p95/p99 latency trên thiết bị đích, nhất là mobile/IoT và môi trường băng thông hạn chế.

## 12. Kiểm thử và xử lý lỗi

### 12.1. Ma trận kiểm thử tối thiểu

| Bài thử | Kỳ vọng |
| --- | --- |
| `ML-KEM-512` — KeyGen, Encaps, Decaps | Ciphertext **768 byte**, hai shared secrets bằng nhau, **32 byte**. |
| `ML-KEM-768` — KeyGen, Encaps, Decaps | Ciphertext **1.088 byte**, secret **32 byte**. |
| `ML-KEM-1024` — KeyGen, Encaps, Decaps | Ciphertext **1.568 byte**, secret **32 byte**. |
| Ciphertext sai độ dài | `DecapsulateException` hoặc lỗi cấu trúc tương ứng của provider. |
| Ciphertext đúng độ dài nhưng bị sửa | **Không dựa vào exception để xác thực**; ứng dụng phải phát hiện ở tầng giao thức. |
| Chạy từ JDK 23 trở xuống với ML-KEM SunJCE | **Không có** ML-KEM chuẩn theo JEP 496; cần JDK/provider thích hợp. |
| Kết quả của `getPublic().getEncoded()` | Không so trực tiếp với **800/1.184/1.568** vì có thể là X.509 SPKI. |
| Provider khác SunJCE | Kiểm tra thuật toán, parameter set, encoding, khả năng xử lý key thật. |
| Thực hiện lại Encaps với cùng public key | Được phép tạo **ciphertext/shared secret mới**; không nên dùng lại kết quả cũ để thiết lập phiên độc lập. |
| Hai đầu không cùng bộ tham số | Giao thức phải từ chối/không tương thích; không ép giải mã chéo. |

### 12.2. Lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| `NoSuchAlgorithmException: ML-KEM` | JDK quá cũ hoặc provider không cung cấp ML-KEM | Kiểm tra `java -version` và danh sách service `KeyPairGenerator/KEM`. |
| `InvalidAlgorithmParameterException` khi `initialize` | Truyền tham số không được hỗ trợ hoặc chọn sai spec | Dùng đúng `NamedParameterSpec.ML_KEM_512/768/1024`. |
| `InvalidKeyException` ở `newEncapsulator` hoặc `newDecapsulator` | Loại khóa, provider, encoding hoặc parameter set không phù hợp | Kiểm tra key type, parameters, provider, đường load key và version FIPS 203. |
| `DecapsulateException` | Ciphertext sai độ dài hoặc lỗi decapsulation | Kiểm tra `encapsulationSize()` và protocol framing; không log secret/private key. |
| Hai bên có secrets khác nhau nhưng không lỗi | Ciphertext bị sửa/không khớp hoặc sai protocol | Kiểm tra xác thực/key schedule ở tầng giao thức; nhớ **implicit rejection**. |
| `getEncoded()` của private key là `null` | Khóa không cho export (HSM/token) | Dùng `PrivateKey` trực tiếp trong provider tương thích, không cố xuất secret. |
| `getPublic().getEncoded().length != 1184` với ML-KEM-768 | Đang đọc key **SPKI ASN.1** chứ không phải raw ek | Phân biệt raw FIPS bytes với cấu trúc public key JCA. |
| Truyền khóa Kyber tiền tiêu chuẩn vào ML-KEM | Khác thuật toán/định dạng chuẩn FIPS 203 | Thực hiện migration và mã hóa/định danh key đúng chuẩn; không trộn. |
| `--enable-preview` bị thêm không cần thiết | Nhầm ML-KEM với `KDF` preview Java 24 | Bỏ preview nếu chỉ dùng ML-KEM/KEM JDK 24. |
| Nói “ML-KEM-1024 tạo secret 1024 bit” | Nhầm tên parameter set với độ dài kết quả | Cả ba tạo **32-byte shared secret**. |

### 12.3. Benchmark so sánh đúng

Phân chia phép đo thành **KeyGen**, **Encaps** và **Decaps**, không chỉ cộng tất cả vào một lần chạy. Đối với mỗi bộ:

- Cố định **JDK vendor/build, provider, CPU, OS, RNG, heap/GC và cấu hình JIT** giữa các phép thử.
- Tách **thời gian khởi tạo provider/VM** khỏi thời gian hoạt động sau warm-up.
- Dùng **JMH** hoặc benchmark harness phù hợp để tránh JIT loại bỏ công việc, chạy nhiều vòng và báo median/p95 khi có ý nghĩa.
- Đo **số byte truyền thực tế** của protocol, không chỉ raw FIPS ciphertext.
- Test **interoperability** với implementation theo FIPS 203 bằng test vectors chuẩn; không dùng deterministic seed tự chế cho khóa production.
- Quan sát **bảo mật**: không log keying material, giữ entropy ngẫu nhiên, chống side-channel và kiểm tra giải mã/xác thực end-to-end.

**Không đưa kết luận “ML-KEM-512 nhanh hơn X lần” nếu chưa có số đo thực tế**. Mức cải thiện và trade-off phụ thuộc JVM, phần cứng, backend, provider, đồng thời tính bảo mật đặt giới hạn mà hiệu năng không được phép vượt qua.

## 13. Bài tập và checklist

**Bài 1 – Đọc bảng FIPS:** Điền kích thước public key/ciphertext của `ML-KEM-768`. Đáp án: **1.184/1.088 byte**, secret vẫn **32 byte**.

**Bài 2 – Chọn bộ tham số:** Một giao thức yêu cầu category 5 nhưng nhóm phát triển muốn dùng `ML-KEM-512` vì tiết kiệm băng thông. Có hợp lệ không? **Không**, trừ khi giao thức/chính sách thay đổi sau một đánh giá bảo mật được chấp thuận.

**Bài 3 – Sửa code:** Đổi `NamedParameterSpec.ML_KEM_768` thành `ML_KEM_1024` và xác nhận `encapsulation().length` đổi từ **1088** sang **1568**, còn `secretSize()` vẫn **32**.

**Bài 4 – Encoding:** Vì sao `getPublic().getEncoded()` không bằng chiều dài public encapsulation key thô? Vì đây thường là **SPKI có ASN.1 metadata/algorithm identifier**.

**Bài 5 – Implicit rejection:** Ciphertext có đúng chiều dài và `decapsulate` không ném lỗi. Có được kết luận bên gửi đã được xác thực? **Không**; phải có xác thực protocol/key confirmation.

**Bài 6 – Phiên bản:** Java 24 có cần `--enable-preview` cho ML-KEM không? **Không**; nhưng có nếu cùng chương trình dùng `javax.crypto.KDF` preview Java 24.

**Bài 7 – Khác thuật toán:** ML-DSA có thể dùng thay ML-KEM để tạo shared secret không? **Không**. ML-DSA là cơ chế chữ ký số; ML-KEM là cơ chế encapsulation.

### Checklist trước khi triển khai

- [ ] Chọn đúng **ML-KEM-512/768/1024** theo yêu cầu bảo mật và profile tương thích.
- [ ] Hiểu **NIST category 1/3/5**, không suy ra từ độ dài shared secret.
- [ ] Nhớ kích thước thô theo FIPS 203; **không nhầm với `getEncoded()` ASN.1**.
- [ ] Chỉ định rõ `NamedParameterSpec.ML_KEM_*` trên `KeyPairGenerator`.
- [ ] Chạy smoke test `KEM.newEncapsulator`/`newDecapsulator` với provider đích.
- [ ] Sử dụng RNG an toàn và key generation do implementation đã được đánh giá thực hiện.
- [ ] **Xác thực public key** và chống man-in-the-middle/downgrade.
- [ ] Dẫn xuất session keys và dùng AEAD theo **giao thức chuẩn**, không tự ghép crypto.
- [ ] Không log public key private components, shared secret, KDF input keying material.
- [ ] Kiểm tra lỗi chiều dài và hiểu **implicit rejection** của ML-KEM.
- [ ] Tách thử nghiệm FIPS 203 ML-KEM khỏi các biến thể Kyber tiền tiêu chuẩn.
- [ ] Đo latency, CPU, kích thước handshake và tương thích thực trên JDK đang được hỗ trợ.

## Tài liệu chính thức và đang áp dụng

1. [NIST — FIPS 203, Module-Lattice-Based Key-Encapsulation Mechanism Standard](https://csrc.nist.gov/pubs/fips/203/final): chuẩn ML-KEM chính thức, Bảng 2/3 định nghĩa tham số, key/ciphertext sizes.
2. [OpenJDK — JEP 496: Quantum-Resistant Module-Lattice-Based Key Encapsulation Mechanism](https://openjdk.org/jeps/496): bổ sung ML-KEM `KeyPairGenerator`, `KeyFactory`, `KEM` từ Java 24.
3. [Oracle/Java team — JDK 24 Security Enhancements](https://seanjmullan.org/blog/2025/04/07/jdk24): ví dụ ML-KEM-768 và các API được bổ sung trong SunJCE.
4. [Oracle Java SE 24 — `NamedParameterSpec`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/security/spec/NamedParameterSpec.html): hằng `ML_KEM_512`, `ML_KEM_768`, `ML_KEM_1024`.
5. [Oracle Java SE 24 — `javax.crypto.KEM`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/javax/crypto/KEM.html), [`KEM.Encapsulator`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/javax/crypto/KEM.Encapsulator.html) và [`KEM.Decapsulator`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/javax/crypto/KEM.Decapsulator.html): API key encapsulation, provider selection, kích thước secret/ciphertext và exceptions.
6. [Oracle Java SE 24 — Java Security Standard Algorithm Names](https://docs.oracle.com/en/java/javase/24/docs/specs/security/standard-names.html): tên `ML-KEM`/`ML-KEM-512/768/1024` cho KPG/KEM.
7. [Oracle Java SE 24 — JDK Providers Documentation](https://docs.oracle.com/en/java/javase/24/security/oracle-providers.html): triển khai SunJCE, tham số mặc định và các dịch vụ ML-KEM.
8. [NIST — SP 800-227, Recommendations for Key-Encapsulation Mechanisms (bản chính thức 2025)](https://csrc.nist.gov/pubs/sp/800/227/final): hướng dẫn thiết kế/triển khai KEM, xác thực và quản lý khóa.
9. [IETF — RFC 9936 (2026): Use of ML-KEM in CMS](https://www.rfc-editor.org/rfc/rfc9936.html): an ninh category, kích thước raw keys/ciphertext, cảnh báo tương thích với Kyber tiền tiêu chuẩn.
