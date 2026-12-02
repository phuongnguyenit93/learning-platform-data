# Cấu hình biến thể AES-CTS cho SunPKCS11 khi native provider hỗ trợ

## 1. Bối cảnh: vì sao cần chỉ rõ CS1, CS2 hay CS3?

Trong Java, ứng dụng mã hóa thường gọi `javax.crypto.Cipher` bằng một **transformation** như `AES/GCM/NoPadding` hoặc `AES/CTS/NoPadding`. Các thao tác thực sự được thực hiện bởi một **JCA/JCE provider**. Với `SunJCE`, phép toán chủ yếu chạy trong phần mềm Java; với `SunPKCS11`, Java đóng vai trò **cầu nối** tới **thư viện PKCS #11 native** của thiết bị/token hoặc một triển khai PKCS #11 bằng phần mềm.

**AES-CTS** là AES trong chế độ CBC sử dụng *Ciphertext Stealing* để có thể mã hóa thông điệp không chia hết cho block size mà **không làm ciphertext dài hơn plaintext**. NIST chuẩn hóa ba biến thể **CBC-CS1**, **CBC-CS2** và **CBC-CS3**. Chúng **không nhất thiết tạo ra cùng ciphertext** đối với cùng key, IV và plaintext: khác biệt nằm ở cách sắp xếp các phần của các block ciphertext cuối.

Từ **JDK 24**, thay đổi **JDK-8330842** bổ sung hỗ trợ `CKM_AES_CTS` cho `SunPKCS11` **khi thư viện PKCS #11 native thực sự hỗ trợ cơ chế đó**. Vì PKCS #11 không tự chỉ rõ bộ nào trong **CS1/CS2/CS3** mà mọi nhà sản xuất triển khai, Java bổ sung thuộc tính cấu hình:

```properties
cipherTextStealingVariant = CS1
```

Giá trị cần là **biến thể mà thư viện native sử dụng**, **không** phải một tùy chọn để yêu cầu Java đổi định dạng ciphertext trả về. **SunPKCS11 trả về và nhận dữ liệu theo quy ước CS3** để tương thích với **SunJCE và Kerberos**, đồng thời tự chuyển đổi dữ liệu nếu backend dùng CS1 hoặc CS2.

Đây là bài **“Cấu hình biến thể AES-CTS cho SunPKCS11 khi native provider hỗ trợ”** thuộc chương **Cấu hình bảo mật JDK 24** của module **JAVA_VERSION_JAVA24**. Mục tiêu là hiểu **điều kiện kích hoạt**, cấu hình và kiểm tra chính xác provider, phát hiện lỗi không tương thích và lựa chọn cách mã hóa phù hợp với các hệ thống đang sử dụng JDK mới.

> **Tính cập nhật đến 29/11/2026:** Đây là khả năng **ổn định của SunPKCS11 từ Java 24**, không phải preview và **vẫn có trong Oracle JDK 27 PKCS#11 Reference Guide**. Với một thư viện native **không phải NSS**, nếu không khai báo `cipherTextStealingVariant` thì SunPKCS11 **vô hiệu hóa cơ chế `CKM_AES_CTS`**, dù thư viện có thể báo hỗ trợ nó. **NSS** là ngoại lệ: SunPKCS11 biết NSS dùng **CS1** nên không cần khai báo thuộc tính để suy ra biến thể. **Không** nên bật CS1/CS2/CS3 theo phỏng đoán hoặc dùng AES-CTS cho một giao thức mới nếu **AEAD** như AES-GCM đáp ứng yêu cầu, bởi **CTS chỉ bảo vệ tính bí mật, không xác thực toàn vẹn**.

Nguồn chính: [JDK 24 Release Notes — JDK-8330842](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html), [Oracle JDK 24 PKCS#11 Reference Guide](https://docs.oracle.com/en/java/javase/24/security/pkcs11-reference-guide1.html), [Oracle JDK 27 PKCS#11 Reference Guide](https://docs.oracle.com/en/java/javase/27/security/pkcs11-reference-guide1.html), [NIST SP 800-38A Addendum](https://csrc.nist.gov/pubs/sp/800/38/a/sup/final).

## 2. Nắm đúng bốn lớp: Java transformation, SunPKCS11, native PKCS #11 và token

```mermaid
flowchart TD
    A[Ứng dụng: Cipher AES/CTS/NoPadding] --> B[SunPKCS11 provider đã cấu hình]
    B --> C{Native token có CKM_AES_CTS?}
    C -->|Không| D[Không cung cấp CTS qua token]
    C -->|Có| E{Biết biến thể native?}
    E -->|CS1 / CS2 / CS3 trong config| F[Chuyển đổi sang quy ước Java CS3]
    E -->|NSS được nhận diện dùng CS1| F
    E -->|Không rõ, không phải NSS| G[CKM_AES_CTS bị vô hiệu hóa]
    F --> H[Native PKCS#11 Encrypt / Decrypt]
    H --> I[Ciphertext theo CS3 tại Java boundary]
```

Có **bốn điều kiện riêng** để ứng dụng thật sự dùng AES-CTS qua token:

1. JDK chứa **`jdk.crypto.cryptoki`/SunPKCS11** và provider này đã được cấu hình, truy cập được native library.
2. Thư viện native và slot/token được chọn **có cơ chế `CKM_AES_CTS`** với khả năng cần thiết.
3. Java biết **đúng variant CS1/CS2/CS3** của backend (hoặc xác định đó là NSS).
4. Khóa AES và chính sách token cho phép **`CKA_ENCRYPT`/`CKA_DECRYPT`** cùng thuật toán, độ dài key và cơ chế mong muốn.

Điều kiện 1–3 giúp provider **đăng ký dịch vụ `Cipher`**, nhưng **chưa bảo đảm điều kiện 4**. Việc `Cipher.getInstance(...)` thành công **không chứng minh** HSM thực sự đã mã hóa được một bản tin. Phải chạy test với **khóa thực được token chấp nhận**.

**Không nhầm SunPKCS11 với SunJCE:** JDK chứa SunPKCS11 **không đồng nghĩa đi kèm thư viện PKCS #11 native** hoặc một HSM. Thư viện `.so`/`.dll`/`.dylib`, token và cơ chế được hỗ trợ do **vendor/environment** cung cấp.

## 3. Ba biến thể CBC-CS theo NIST

### 3.1. So sánh CS1, CS2, CS3

| Đặc điểm | CBC-CS1 | CBC-CS2 | CBC-CS3 |
| --- | --- | --- | --- |
| Tác động chính | Giữ phần block bị “steal” trước block ciphertext đầy đủ cuối | Đổi thứ tự hai phần cuối **khi plaintext có block cuối không trọn vẹn** | **Luôn** đổi thứ tự hai phần cuối khi có thể, kể cả khi plaintext chia hết block |
| Khi plaintext có phần cuối thiếu block | Khác CS2/CS3 ở thứ tự hai phần cuối | Cùng quy tắc sắp xếp với CS3 | Cùng quy tắc sắp xếp với CS2 |
| Khi plaintext chia hết block (ít nhất hai block) | Tương thích CBC thông thường | Tương thích CBC thông thường | **Có thể khác** CBC vì vẫn hoán đổi hai block cuối |
| SunPKCS11 Java boundary | Chuyển từ backend CS1 thành **CS3** | Chuyển từ backend CS2 thành **CS3** | Không cần chuyển biến thể |
| Tên cấu hình | `CS1` | `CS2` | `CS3` |

NIST SP 800-38A Addendum quy định cả ba thuật toán sao cho **đầu vào dài ít nhất một block**, và **`len(ciphertext) == len(plaintext)`**. Với AES, **block size là 16 byte**, bất kể key dài 16, 24 hay 32 byte. Một số backend/token có thể có các hạn chế riêng về độ dài khi dùng `CKM_AES_CTS`, vì vậy ứng dụng phải kiểm thử các biên `16/17/31/32/33` byte trên backend đích.

**Chi tiết quan trọng của CS3:** Đừng cho rằng hai backend cùng “AES-CBC-CTS” sẽ tạo cùng ciphertext chỉ vì dữ liệu có độ dài chia hết 16. Với **CS3 và dữ liệu có ít nhất hai block**, việc hoán đổi phần cuối vẫn xảy ra; điều này ảnh hưởng interop, nhất là khi chuyển từ CBC hoặc một thư viện CTS không nói rõ biến thể.

### 3.2. CTS là giữ độ dài, không phải xác thực

```text
Plaintext length L >= 16 bytes
       │ AES-CBC + ciphertext stealing (CS1 / CS2 / CS3)
       ▼
Ciphertext length L bytes

KHÔNG tự cung cấp authentication tag hay phát hiện sửa đổi ciphertext.
```

- `AES/CTS/NoPadding` **không phải ECB** hay CTR và **không phải** `AES/GCM/NoPadding`.
- CTS xử lý phần dữ liệu cuối không trọn block bằng cách “mượn” byte từ các ciphertext blocks; **không** thêm PKCS#5/PKCS#7 padding như CBC/PKCS5Padding.
- Muốn tránh lộ mẫu dữ liệu, cần **IV 16 byte** phù hợp; **không tái sử dụng IV tùy tiện với cùng key**. Quản lý IV/nonce theo đúng protocol.
- CTS **không chống sửa đổi có chủ ý**. Nếu hệ thống dùng CTS vì tiêu chuẩn tương thích, cần **integrity/authentication** riêng theo thiết kế đã được đánh giá (ví dụ MAC độc lập với khóa riêng và xác thực metadata). Với thiết kế mới, ưu tiên **AES-GCM/ChaCha20-Poly1305** khi token/provider hỗ trợ và protocol cho phép.
- `AES-128`/`AES-192`/`AES-256` là **kích thước key** (16/24/32 byte), **không phải độ dài block**. Tất cả vẫn có **block 16 byte**.

## 4. Cấu hình `cipherTextStealingVariant`: đúng ý nghĩa và đúng chỗ

### 4.1. Mẫu file cấu hình SunPKCS11

Giả sử bạn có một thư viện vendor PKCS #11 trên Linux và nhà sản xuất **xác nhận `CKM_AES_CTS` dùng CBC-CS1**. Một file cấu hình **độc lập** ví dụ `/etc/myapp/pkcs11-cts.cfg` có thể chứa:

```properties
name = VendorCTS
library = /opt/vendor/lib/libpkcs11.so
slotListIndex = 0
cipherTextStealingVariant = CS1
```

**Tất cả đường dẫn, tên và slot trên chỉ là placeholders, không phải vị trí thư viện có thật.** Trên Windows, chọn đúng đường dẫn native DLL; trên macOS có thể là dylib. `library` phải trỏ tới **native PKCS #11 implementation**, không phải `libj2pkcs11.so` của JDK hay một JAR.

| Thuộc tính | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| `name` | Tên của instance; provider Java thường hiện `SunPKCS11-VendorCTS` | Tên nên ổn định để cấu hình/observability dễ theo dõi |
| `library` | Đường dẫn absolute tới thư viện PKCS #11 native | Đúng OS/CPU, đúng vendor và có quyền truy cập |
| `slotListIndex` | Chỉ số trong danh sách slot PKCS #11, `0` là slot đầu | Khác `slot` là **slot ID**; không gán đồng thời cả hai |
| `cipherTextStealingVariant` | Biến thể **do thư viện native thực hiện** | Chỉ `CS1`, `CS2` hoặc `CS3`; không suy từ mong muốn bên Java |

Nếu vendor xác nhận backend **CS2** hoặc **CS3**, chỉ thay dòng cuối thành:

```properties
cipherTextStealingVariant = CS2
# hoặc: cipherTextStealingVariant = CS3
```

Không đặt cả hai giá trị trong một file. **Một provider instance được cấu hình cho một native library/slot**, và giá trị biến thể phải khớp thực tế đó. Nếu cần nhiều token với implementations khác nhau, tạo **nhiều provider instances** theo từng cấu hình phù hợp.

### 4.2. Trường hợp ngoại lệ NSS

Tài liệu Oracle JDK 24/27 ghi **NSS (Network Security Services)** được SunPKCS11 nhận diện là triển khai **`CKM_AES_CTS` theo CS1**, nên Java có thể áp dụng chuyển đổi **CS1 → CS3** ngay cả khi bạn **không khai báo `cipherTextStealingVariant`**.

**Đừng áp dụng ngoại lệ NSS cho mọi implementation có tên giống NSS hoặc do hãng khác đóng gói.** Hãy xác nhận native library và cấu hình NSS thực sự được nhận diện đúng, rồi kiểm tra encryption/decryption. Việc dùng NSS không tự bảo đảm `CKM_AES_CTS` đang hiện diện trong token hay thuật toán được phép theo policy.

### 4.3. Khi không biết biến thể native thì phải làm gì?

**Không thử lần lượt `CS1`, `CS2`, `CS3` trên dữ liệu production rồi chọn cái “trông hợp lý”.** Một bản tin mã hóa không có MAC/tag có thể giải mã ra bytes mà không thể xác định chắc đó là plaintext đúng.

Thay vào đó:

1. Đọc tài liệu nhà sản xuất về **`CKM_AES_CTS`** và biến thể NIST; yêu cầu văn bản xác nhận hoặc test vector có khóa, IV và bản rõ.
2. Kiểm tra native library, firmware/HSM version, slot, mechanism information và policy trên **token thử nghiệm**.
3. Nếu chưa xác định chắc, **giữ `CKM_AES_CTS` bị vô hiệu hóa** như mặc định an toàn của SunPKCS11 (trừ NSS đã được nhận diện).
4. Nếu có thể, thay thế luồng ứng dụng bằng một mode **AEAD** theo giao thức được chuẩn hóa, thay vì cố bật CTS không rõ biến thể.

## 5. Những transformation được hỗ trợ từ JDK 24

Oracle liệt kê bốn tên `Cipher` có thể ánh xạ tới **`CKM_AES_CTS`**:

| Java transformation | Điều kiện key | Mechanism |
| --- | --- | --- |
| `AES/CTS/NoPadding` | AES 128/192/256 bit theo policy/provider | `CKM_AES_CTS` |
| `AES_128/CTS/NoPadding` | AES key 128 bit | `CKM_AES_CTS` |
| `AES_192/CTS/NoPadding` | AES key 192 bit | `CKM_AES_CTS` |
| `AES_256/CTS/NoPadding` | AES key 256 bit | `CKM_AES_CTS` |

**Tại Java boundary, cả bốn đều sử dụng quy ước CTS/CS3.** Các tên có suffix `128/192/256` giúp làm rõ độ dài khóa theo thuật toán; chúng **không** chọn `CS1`, `CS2`, `CS3`. `Cipher.getInstance("AES/CS1/NoPadding")` **không** phải cách lựa chọn biến thể được Oracle mô tả.

**Dùng đúng dạng đầy đủ `AES/CTS/NoPadding`.** `Cipher.getInstance("AES")` có thể chọn mode/padding mặc định khác nhau giữa providers (ví dụ ECB/PKCS5Padding), không phù hợp cho một hệ thống cần CTS. Mã hóa và giải mã phải dùng **cùng transformation, key, IV và format**.

### 5.1. Điều kiện provider thực tế

`CKM_AES_CTS` được đăng ký trong SunPKCS11 **chỉ khi** native implementation và cấu hình cho phép. Ngay cả khi tài liệu JDK có tên thuật toán, runtime vẫn có thể trả:

- `NoSuchAlgorithmException`/`NoSuchPaddingException` nếu service không được cung cấp.
- `InvalidKeyException` nếu AES key không hợp lệ hoặc HSM không cho sử dụng.
- `InvalidAlgorithmParameterException` nếu IV/parameters không phù hợp.
- `IllegalBlockSizeException` hoặc lỗi provider khác nếu dữ liệu đầu vào không đáp ứng giới hạn.
- `ProviderException`/native PKCS#11 errors nếu token gặp lỗi session, slot, firmware hoặc library.

**Điều kiện được liệt kê trong manual ≠ chứng minh có token thật hỗ trợ.** Kết quả phải kiểm chứng trên đúng HSM/vendor build và khóa thực tế.

## 6. Đăng ký SunPKCS11 đúng cách bằng `Provider.configure`

SunPKCS11 nằm trong module **`jdk.crypto.cryptoki`**. Có thể cấu hình ở `conf/security/java.security` cho JDK installation hoặc **cấu hình theo ứng dụng**. Với production, tránh sửa global JDK nếu chỉ một dịch vụ cần provider riêng; ứng dụng có thể load cấu hình tại startup theo đường dẫn đã triển khai.

### 6.1. Ví dụ Java 24 kiểm tra provider và CTS mechanism

Tạo file `Pkcs11CtsProbe24.java`. Nó **không tạo khóa bí mật, không mã hóa và không gọi HSM để xử lý dữ liệu**; mục tiêu là xác nhận file cấu hình được parse, provider tạo được và `Cipher` service có mặt:

```java
import java.security.Provider;
import java.security.Security;
import javax.crypto.Cipher;

public class Pkcs11CtsProbe24 {
    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            System.err.println("Usage: java Pkcs11CtsProbe24 /path/to/pkcs11-cts.cfg");
            System.exit(2);
        }

        Provider base = Security.getProvider("SunPKCS11");
        if (base == null) {
            throw new IllegalStateException(
                    "SunPKCS11 unavailable: check JDK distribution / jdk.crypto.cryptoki");
        }

        // Quan trọng: configure có thể TRẢ VỀ MỘT Provider KHÁC.
        // Dùng đối tượng được trả về, không dùng lại base chưa cấu hình.
        Provider configured = base.configure(args[0]);
        String transformation = "AES/CTS/NoPadding";

        System.out.println("Provider=" + configured.getName());
        Provider.Service service =
                configured.getService("Cipher", transformation);
        if (service == null) {
            System.out.println("CTS service NOT available");
            System.out.println("Check CKM_AES_CTS, variant, token and disabledMechanisms");
            return;
        }

        Cipher cipher = Cipher.getInstance(transformation, configured);
        System.out.println("Cipher=" + cipher.getAlgorithm());
        System.out.println("Cipher provider=" + cipher.getProvider().getName());
        System.out.println("CTS service listed; encryption still needs a usable token key");
    }
}
```

Lệnh minh họa trên **JDK 24+** khi **đã có file cfg và native library thật**:

```bash
javac --release 24 Pkcs11CtsProbe24.java

java --add-modules jdk.crypto.cryptoki \
     Pkcs11CtsProbe24 /etc/myapp/pkcs11-cts.cfg
```

**Chạy trên Windows PowerShell**: đặt lệnh `java` trên một dòng, thay path cfg bằng file được cung cấp. `--add-modules jdk.crypto.cryptoki` giúp chắc chắn module bridge có mặt trong module graph đối với môi trường modular/custom runtime; nó **không thể** cài thêm module đã bị loại khỏi một custom image.

**Không có HSM/native library trong máy?** Ví dụ sẽ không thể kiểm tra provider tương ứng; hãy dùng bài lab SunJCE ở mục 7 để hiểu CTS, nhưng **đừng báo “SunPKCS11 đã PASS” từ kết quả SunJCE**.

### 6.2. Tại sao phải giữ provider từ `configure`?

Oracle yêu cầu:

```java
Provider base = Security.getProvider("SunPKCS11");
Provider configured = base.configure(configFilePath);
Security.addProvider(configured);  // Chỉ nếu muốn cài vào provider list toàn cục.
```

**Không** viết:

```java
Provider base = Security.getProvider("SunPKCS11");
base.configure(configFilePath); // Return value bị bỏ qua.
Security.addProvider(base);    // Sai: có thể vẫn là provider chưa cấu hình.
```

`Provider.configure` **có thể trả một object mới**, do đó caller phải lưu và dùng nó. Ví dụ trong mục 6.1 **truyền provider instance trực tiếp** vào `Cipher.getInstance(transformation, configured)` nên **không cần `Security.addProvider`** và tránh thay đổi provider ordering của cả process.

Đối với ứng dụng phổ thông, không nên cố định provider nếu **không** có nhu cầu dùng token; để JCA chọn implementation thích hợp. Nhưng khi **xác nhận CTS của HSM**, phải chỉ định đúng `Provider` để phép thử không vô tình chạy qua SunJCE.

### 6.3. Cấu hình qua `java.security`

Khi tổ chức **chủ động quản lý JDK image**, có thể cấu hình:

```properties
# Ví dụ một vị trí trong conf/security/java.security
# Chỉ minh họa; index phải khớp provider list của bản JDK thật.
security.provider.N=SunPKCS11 /etc/myapp/pkcs11-cts.cfg
```

`N` ở đây là **placeholder**, không phải cấu hình copy-paste trực tiếp. Không ghi đè global `java.security` trên môi trường chia sẻ hoặc vô ý thay đổi thứ tự provider; các chương trình khác có thể sử dụng crypto providers theo chính sách khác. Việc nạp file security properties thông thường xảy ra lúc JVM khởi động, nên sau khi chỉnh cấu hình cần **restart đúng tiến trình**.

## 7. Lab không cần HSM: xác minh CTS/CS3 với SunJCE

Vì HSM là phần cứng hoặc native library tùy môi trường, bài lab sau chỉ kiểm tra **ngữ nghĩa độ dài và round-trip** của `AES/CTS/NoPadding` với **SunJCE**. Nó chạy được trên **JDK 24** có SunJCE và **không chứng minh SunPKCS11 hỗ trợ CKM_AES_CTS**.

Tạo file `AesCtsSunJce24.java`:

```java
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.IvParameterSpec;

public class AesCtsSunJce24 {
    public static void main(String[] args) throws Exception {
        SecureRandom random = new SecureRandom();
        KeyGenerator generator = KeyGenerator.getInstance("AES", "SunJCE");
        generator.init(128, random);
        SecretKey key = generator.generateKey();

        for (int length : new int[]{16, 17, 31, 32, 33, 47}) {
            byte[] plaintext = new byte[length];
            byte[] iv = new byte[16];
            random.nextBytes(plaintext);
            random.nextBytes(iv); // IV mới cho MỖI lượt mã hóa với cùng key.

            Cipher encrypt = Cipher.getInstance("AES/CTS/NoPadding", "SunJCE");
            encrypt.init(Cipher.ENCRYPT_MODE, key, new IvParameterSpec(iv));
            byte[] ciphertext = encrypt.doFinal(plaintext);

            Cipher decrypt = Cipher.getInstance("AES/CTS/NoPadding", "SunJCE");
            decrypt.init(Cipher.DECRYPT_MODE, key, new IvParameterSpec(iv));
            byte[] restored = decrypt.doFinal(ciphertext);

            if (ciphertext.length != plaintext.length
                    || !Arrays.equals(plaintext, restored)) {
                throw new AssertionError("AES-CTS mismatch at length=" + length);
            }
            System.out.printf("length=%d, ciphertext=%d, roundTrip=true%n",
                    length, ciphertext.length);
        }
    }
}
```

Biên dịch/chạy:

```bash
javac --release 24 AesCtsSunJce24.java
java AesCtsSunJce24
```

Kỳ vọng mỗi dòng có `length == ciphertext` và `roundTrip=true`. Output này **không** chứa khóa, IV hay plaintext thật; dữ liệu test được sinh ngẫu nhiên, nên ciphertext thay đổi qua từng lần chạy.

**Giới hạn của lab:**

1. Nó dùng **SunJCE**, không cấu hình SunPKCS11, không gọi native token và không xác nhận variant CS1/CS2/CS3 của vendor.
2. Hai bên **đều dùng cùng provider**, nên một round-trip không chứng minh tương thích với một provider khác. Interop phải được kiểm tra bằng **known-answer vectors** hoặc mã hóa bên A/giải mã bên B với cùng key/IV và chính sách quản lý khóa hợp lệ.
3. Lab sinh key/IV trong bộ nhớ, không đại diện cho **HSM keys không xuất được** hoặc một protocol sản phẩm.
4. Đây là **thử nghiệm của mode không có integrity**. Với luồng dữ liệu phải chống sửa đổi, không đưa `AES/CTS/NoPadding` trực tiếp vào production mà thiếu cơ chế authentication được thiết kế đúng.

## 8. Kiểm tra thực tế trên token: khả năng, khóa và liên thông

Sau khi probe `Cipher` của SunPKCS11 thành công, cần một vòng kiểm thử **với token dùng cho staging**:

### 8.1. Điều kiện trước khi bắt đầu

- Native library/firmware là **bản vendor đang hỗ trợ**, đúng kiến trúc OS/CPU.
- Slot/token đúng, đã có phiên đăng nhập/ủy quyền hợp lệ nếu token yêu cầu.
- Token báo **`CKM_AES_CTS`** với các flags encrypt/decrypt cần thiết; không bị loại qua `disabledMechanisms` hoặc `enabledMechanisms`.
- Có **AES key dành riêng cho thử nghiệm** và token cho phép dùng cho encryption/decryption; **không** lấy production root key để benchmark.
- Biến thể thực tế **CS1/CS2/CS3 đã được xác minh** qua vendor docs hoặc test vector độc lập.

**Đừng lấy `Cipher.getInstance("AES/CTS/NoPadding")` không có provider cụ thể làm bằng chứng token đã dùng:** JCA có thể chọn **SunJCE** nếu SunPKCS11 không có service. Trong test native, dùng `Cipher.getInstance(..., configured)` và ghi tên provider thật sau `init`.

### 8.2. Kiểm tra encrypt/decrypt với token key

Một khi đã có một `SecretKey tokenKey` hợp lệ từ PKCS#11 keystore, key generator hoặc cơ chế quản lý khóa của vendor, thử:

```java
// ĐOẠN MÃ TÍCH HỢP: cần configured (Provider), tokenKey (SecretKey),
// random (SecureRandom), plaintext (byte[]) từ môi trường thử nghiệm.
byte[] iv = new byte[16];
random.nextBytes(iv); // IV mới, không lặp cùng khóa.

Cipher encrypt = Cipher.getInstance("AES/CTS/NoPadding", configured);
encrypt.init(Cipher.ENCRYPT_MODE, tokenKey, new IvParameterSpec(iv));
byte[] ciphertext = encrypt.doFinal(plaintext);

Cipher decrypt = Cipher.getInstance("AES/CTS/NoPadding", configured);
decrypt.init(Cipher.DECRYPT_MODE, tokenKey, new IvParameterSpec(iv));
byte[] restored = decrypt.doFinal(ciphertext);

if (ciphertext.length != plaintext.length ||
        !java.util.Arrays.equals(restored, plaintext)) {
    throw new AssertionError("PKCS11 AES-CTS round-trip failed");
}
System.out.println("Native provider: " + encrypt.getProvider().getName());
```

Đây là **snippet để tích hợp vào test harness có token**, không phải file độc lập; nó cần các imports `Cipher`, `IvParameterSpec` và các biến đã nêu. Một số HSM **không cho đưa `SecretKeySpec` từ RAM vào token**, hoặc từ chối encryption với khóa có policy chỉ dùng cho wrapping. Không vượt qua chính sách bằng cách export/import private/secret key tùy ý; hãy tạo hoặc nạp **khóa test được phép** qua cơ chế vendor.

Kiểm tra với nhiều độ dài: **16, 17, 31, 32, 33 byte** và các trường hợp dữ liệu lớn/thành nhiều chunks nếu hệ thống hỗ trợ streaming. Từng provider có thể xử lý buffering `update()`/`doFinal()` khác nhau, nên trước khi deploy phải chạy **test theo đúng API pattern** của ứng dụng thật, không chỉ một lần `doFinal`.

### 8.3. Test interoperability, không chỉ round-trip nội bộ

Với **khóa test có thể dùng được ở cả hai providers**, cùng key và IV, tạo test vectors cho:

| Test | Bên encrypt | Bên decrypt/đối chiếu | Điều cần chứng minh |
| --- | --- | --- | --- |
| A | SunJCE CS3 | SunJCE CS3 | Mẫu Java/reference tự round-trip |
| B | SunPKCS11 được config theo native variant | SunPKCS11 đó | Token thực thi được CTS và kết quả có độ dài đúng |
| C | SunPKCS11 | SunJCE CS3 | Ciphertext **Java boundary** đã được chuyển về CS3 |
| D | SunJCE CS3 | SunPKCS11 | Native provider giải mã CS3 được Java gửi xuống |
| E | Reference vector NIST/vendor | Cả hai providers | Xác minh bytes, không chỉ tính đúng sau vòng tự mã hóa/giải mã |

**Không chạy C/D bằng cách xuất khóa non-exportable từ HSM.** Trong trường hợp khóa không được phép xuất, dùng **test key được phép import vào token** hoặc một bộ **known-answer vectors công khai/được vendor cung cấp** theo quy trình staging. Nếu không có phương thức chia sẻ test key hợp lệ, có thể kiểm chứng một phần rồi báo rõ giới hạn, không giả vờ đã chứng minh cross-provider compatibility.

**Vì sao cần test cả 32 byte?** Với plaintext chia hết block size, một số biến thể khác nhau dù không có partial block; CS3 hoán đổi hai block cuối (khi có ít nhất hai block). Test chỉ với 17 hoặc 31 byte chưa đủ để phát hiện mọi lỗi cấu hình biến thể.

## 9. Quan sát và chẩn đoán SunPKCS11

### 9.1. `showInfo=true` khi debug

Bạn có thể tạm bổ sung vào cfg của **môi trường thử nghiệm**:

```properties
name = VendorCTS
library = /opt/vendor/lib/libpkcs11.so
slotListIndex = 0
cipherTextStealingVariant = CS1
showInfo = true
```

Khi khởi tạo provider, SunPKCS11 có thể in thông tin **native library, slot, token và mechanisms** mà library báo cáo. Tìm `CKM_AES_CTS`, kiểm tra các thuật toán mà instance `SunPKCS11-VendorCTS` thực sự đăng ký.

**Không dùng `showInfo=true` đại trà trong production logs**: log có thể để lộ metadata token/slot, đường dẫn thư viện hoặc cấu hình hạ tầng. Thu thập theo chính sách log hiện hành và tắt khi kết thúc sự cố.

### 9.2. JDK debug flag

```bash
java --add-modules jdk.crypto.cryptoki \
     -Djava.security.debug=sunpkcs11 \
     Pkcs11CtsProbe24 /etc/myapp/pkcs11-cts.cfg
```

`-Djava.security.debug=sunpkcs11` có thể cung cấp thêm thông tin provider lúc load library/slot/token. **Đừng bao giờ in PIN, key material hay ciphertext nhạy cảm** vào log. Debug logging có chi phí và đôi khi làm thay đổi timing; không chạy liên tục như một benchmark throughput.

### 9.3. Những lỗi thường gặp

| Dấu hiệu | Nguyên nhân khả dĩ | Kiểm tra/khắc phục |
| --- | --- | --- |
| `Security.getProvider("SunPKCS11")==null` | JDK/custom image thiếu `jdk.crypto.cryptoki` hoặc provider không được đăng ký | Kiểm tra JDK distribution/module list/provider config; đưa đúng module vào runtime |
| `Provider.configure` thất bại | Sai cú pháp cfg, đường dẫn library sai, slot không tồn tại hoặc load native library lỗi | Xác minh `library`, `slot`/`slotListIndex`, quyền OS và log `sunpkcs11` |
| `AES/CTS/NoPadding` không xuất hiện trong provider | `CKM_AES_CTS` không có; variant chưa cấu hình, không phải NSS; mechanism bị disable | Kiểm tra mechanism list + `cipherTextStealingVariant` + `enabledMechanisms`/`disabledMechanisms` |
| Token báo `CKM_AES_CTS` nhưng Java vẫn không dùng | Cấu hình không chỉ ra **biến thể native**, ngoại lệ NSS không áp dụng | Khai báo đúng `CS1`/`CS2`/`CS3` theo vendor, không đoán |
| `Cipher.getInstance(...)` chạy thành công nhưng provider là `SunJCE` | JCA chọn implementation phần mềm vì không yêu cầu token | Test với `Cipher.getInstance(transformation, configured)` và xác minh provider |
| `InvalidKeyException` hoặc lỗi PKCS#11 `CKR_KEY_FUNCTION_NOT_PERMITTED` | Key chưa có quyền `CKA_ENCRYPT`/`CKA_DECRYPT` hoặc key format không được token chấp nhận | Tạo/lấy test key được policy cho phép, không bypass HSM |
| `InvalidAlgorithmParameterException` | IV sai độ dài/không được provider chấp nhận | Dùng `IvParameterSpec` với AES IV **16 byte**, đối chiếu vendor docs |
| `IllegalBlockSizeException` / token length error | Input ngắn hơn block hoặc token giới hạn độ dài | Test `16/17/31/32/33` và tuân theo token constraints |
| `Ciphertext` khác giữa Java và native app | Cấu hình sai CS1/CS2/CS3 hoặc key, IV, bytes không giống | So sánh test vectors có điều kiện với **cùng key/IV** và độ dài 17, 32, 33 |
| `javax.crypto.BadPaddingException` không xuất hiện dù dữ liệu bị sửa | CTS/NoPadding **không xác thực** | Không xem việc giải mã không lỗi là chứng minh tính toàn vẹn; cần MAC/AEAD |
| `ProviderException` sau khi token bị rút/disconnect | PKCS#11 session/token không còn khả dụng | Xử lý session lifecycle, token failover, retry có kiểm soát |
| Bản Java 24 chạy tốt nhưng Java 27 không | Native library, module graph, provider selection hoặc security policy thay đổi | Pin vendor build, so sánh mechanisms/known-answer vectors trên mỗi JDK đích |

## 10. Bảo mật: khi nào nên và không nên triển khai AES-CTS

### 10.1. Trường hợp có lý do duy trì CTS

- **Interoperability với hệ thống kế thừa còn được hỗ trợ**, ví dụ giao thức đã cố định CBC-CS3 hoặc Kerberos cần tương thích.
- **Định dạng dữ liệu buộc ciphertext giữ nguyên độ dài**, được thiết kế từ trước, có **cơ chế xác thực toàn vẹn riêng**.
- **Khóa nằm trong HSM** và tổ chức yêu cầu thực hiện phép AES-CTS theo policy đã thẩm định, không xuất raw key khỏi token.

Ngay cả khi có một lý do chính đáng, cần rõ **variant ở native boundary** và kiểm thử cả CS1/CS2/CS3 trong các trường hợp biên. Không được sửa nhãn variant sau khi đã mã hóa dữ liệu rồi giả định lịch sử ciphertext vẫn đọc được nếu chưa kiểm chứng.

### 10.2. Trường hợp không nên chọn CTS cho thiết kế mới

Với **dịch vụ mới muốn mã hóa dữ liệu cần bảo mật và phát hiện sửa đổi**, ưu tiên **AES-GCM** hoặc AEAD thích hợp (như ChaCha20-Poly1305 nếu được provider hỗ trợ), và có **quy trình quản lý nonce/IV nghiêm ngặt**. AES-CTS:

1. Không tạo authentication tag.
2. Có tính malleability của CBC và không ngăn việc sửa ciphertext.
3. Buộc các bên thống nhất và ghi đúng **CS1/CS2/CS3**, tăng rủi ro tương thích.
4. Không cho phép xác nhận một plaintext đã được giải mã đúng chỉ vì `doFinal` không ném exception.

**Không tự gắn thêm “HMAC của ciphertext” vào một thiết kế chưa đánh giá.** Nếu phải dùng CTS vì yêu cầu tương thích, chọn cấu trúc encrypt-then-MAC, key separation, coverage IV/metadata và xử lý lỗi theo một **giao thức đã được đánh giá**. Đừng coi CTS + một chuỗi `MessageDigest` thông thường là authenticated encryption.

### 10.3. Quản lý key/IV và lifecycle HSM

- **Không log** key, PIN, token passphrase hoặc raw secret bytes. Không đưa PIN vào command line hoặc checked-in config.
- **Tạo IV mới theo protocol** cho các lần mã hóa với cùng key, lưu/truyền IV cùng ciphertext theo format được định nghĩa, và xác thực chúng nếu protocol có MAC.
- **Bảo toàn thuộc tính HSM** (`CKA_SENSITIVE`, `CKA_EXTRACTABLE`, `CKA_ENCRYPT`, `CKA_DECRYPT`). Không cố export key `non-extractable` chỉ để so SunJCE với SunPKCS11.
- **Đặt version** cho provider config/vendor/firmware, token slot/key ID và crypto protocol. Khi rollback, phải hiểu ciphertext đã được ghi bằng variant nào ở phía native và theo định dạng CS3 ở Java boundary.
- **Kiểm thử error path:** token offline, key hết hạn, quyền key bị rút, phiên đăng nhập không có, update firmware và restart JVM.

## 11. Chọn mode/thuật toán: bảng quyết định

| Mục tiêu | Lựa chọn đề xuất | Điều cần kiểm tra |
| --- | --- | --- |
| Cần giải mã ciphertext CS3 của hệ thống hỗ trợ AES-CTS | `AES/CTS/NoPadding` qua provider phù hợp | Đúng key/IV và native `cipherTextStealingVariant`; khả năng đọc dữ liệu cũ |
| Native `CKM_AES_CTS` là CS1 | `cipherTextStealingVariant = CS1` | Java boundary đã chuyển CS1 ↔ CS3 đúng cả plaintext partial/full-block |
| Native `CKM_AES_CTS` là CS2 | `cipherTextStealingVariant = CS2` | Nhất là test plaintext có độ dài **chia hết 16** |
| Native `CKM_AES_CTS` là CS3 | `cipherTextStealingVariant = CS3` | Chọn đúng theo vendor docs, không dựa vào output đoán |
| Sử dụng NSS được SunPKCS11 nhận diện | Có thể không cần set variant; Java biết NSS là CS1 | `CKM_AES_CTS` thực có và token cho phép |
| Không xác định được variant hoặc native không hỗ trợ CTS | **Không ép bật CTS** | Giữ `CKM_AES_CTS` disabled; lựa chọn khác theo giao thức |
| Dữ liệu mới cần confidentiality + integrity | **AEAD** như AES-GCM thay vì CTS | Nonce uniqueness, authentication tag, key policy và HSM support |
| App chỉ cần chạy trên phần mềm, không có yêu cầu HSM | JCA `Cipher` chọn provider phù hợp; có thể SunJCE | Đừng hardcode SunPKCS11 hoặc coi nó là bắt buộc |
| Workload HSM nhiều requests | Benchmark thực tế trên token với CTS nếu bắt buộc | Session limits, CPU, native call overhead, concurrency, p95/p99 |

## 12. Triển khai theo lộ trình an toàn

### Bước 1 — Kiểm tra phiên bản và nền tảng

```bash
java --version
java --list-modules
```

Tìm `jdk.crypto.cryptoki` trong danh sách. Nếu custom runtime image đã bị `jlink` loại module này, startup flags **không thể bổ sung module bị thiếu**; phải xây dựng lại runtime đúng module graph.

**JDK 24 đã đủ** để cấu hình CTS; API và thuộc tính vẫn có trên JDK 27. Tuy vậy, hãy dùng JDK/vendor build được hỗ trợ bảo mật cho production, thay vì ghim JDK 24 đã qua chu kỳ phát hành thường xuyên chỉ để giữ một option không còn mới.

### Bước 2 — Đối chiếu native backend

Xác minh native `CKM_AES_CTS`, vendor variant CS1/CS2/CS3, slot ID/index, AES key sizes và các policy/firmware ràng buộc. Không viết config chỉ dựa trên một dòng quảng cáo “AES-CTS supported”.

### Bước 3 — Cấu hình provider có kiểm soát

Tạo cfg riêng trong secret/config deployment store với `name`, `library`, `slot/slotListIndex`, `cipherTextStealingVariant`. Quyền đọc file cấu hình và native library phải phù hợp OS process; không lưu PIN trong file hoặc repo.

### Bước 4 — Probe dịch vụ, rồi chạy test với token

Dùng `Pkcs11CtsProbe24` để kiểm tra provider đăng ký đúng transformation. Sau đó tạo/lấy **test key**, mã hóa/giải mã các độ dài biên, test được integrity policy của ứng dụng, và cross-provider vectors nếu có quyền sử dụng cùng key test.

### Bước 5 — Đo hiệu năng thực

Đo throughput và latency của **encryption, decryption và token sessions**, không chỉ thời gian `Cipher.getInstance()`. So sánh cùng data sizes và concurrency trên JDK đang nâng; chú ý PCIe/network HSM, số phiên, session pooling, lỗi tạm thời và những lần firmware restart.

### Bước 6 — Canary/rollout

Giữ **crypto config, provider name, variant, vendor version, key identifiers** dưới quản lý thay đổi; canary với dữ liệu không nhạy cảm, kiểm tra backward compatibility. Có kế hoạch rollback **không mất khả năng giải mã dữ liệu đã ghi** và theo dõi `NoSuchAlgorithmException`, `InvalidKeyException`, `ProviderException` cùng số liệu chức năng.

## 13. Những ngộ nhận cần tránh

| Ngộ nhận | Thực tế theo JDK 24–27 |
| --- | --- |
| “JDK có SunPKCS11 nên không cần thư viện native” | SunPKCS11 chỉ là bridge, cần thư viện PKCS #11 và token/slot phù hợp |
| “Bật CS3 thì HSM native chạy CS3” | Config mô tả **variant đang có của backend**; SunPKCS11 đưa output ở **Java boundary** về CS3 |
| “Không khai báo variant thì JVM tự đoán đúng” | Mặc định `CKM_AES_CTS` bị disable **trừ NSS được biết dùng CS1** |
| “`AES/CTS/NoPadding` bắt buộc phần cứng” | SunJCE cũng hỗ trợ transformation, phải chọn provider khi test token |
| “CTS giống CBC/PKCS5Padding” | CTS giữ độ dài ciphertext; PKCS5Padding thường làm tăng độ dài |
| “CTS đảm bảo thông điệp không bị sửa” | CTS **không xác thực**, cần MAC/giao thức phù hợp hoặc AEAD |
| “Plaintext ngắn 1 byte vẫn được mã hóa bằng CTS” | NIST yêu cầu **ít nhất 16 byte** với AES; token có thể giới hạn thêm |
| “Một round-trip với token là đủ chứng minh interop” | Cần known-answer/cross-provider vectors, đặc biệt **32 byte** |
| “Độ dài AES key 256 bit thì IV cũng 256 bit” | AES **block size 128 bit**, IV CBC/CTS là **16 byte** |
| “Phải sửa `java.security` của mọi JDK” | Có thể dùng `Provider.configure(cfg)` và truyền object provider trực tiếp cho `Cipher` |
| “`Security.addProvider(base)` sau `base.configure` là đúng” | Phải dùng **provider được trả về** từ `configure` |
| “Mọi HSM đều import `SecretKeySpec` và cho xuất key” | Chính sách token/HSM có thể cấm, cần dùng test key hợp lệ |
| “AES-CTS Java 24 là API preview” | Đây là **bổ sung SunPKCS11 ổn định** JDK-8330842, không cần `--enable-preview` |

## 14. Checklist triển khai và nguồn tham khảo

1. **Khả năng JDK:** JDK 24+ có `SunPKCS11` trong `jdk.crypto.cryptoki`; trên JDK 27 thuộc tính còn được tài liệu hóa.
2. **Native mechanism:** kiểm tra `CKM_AES_CTS` thực sự có trong token và có quyền encrypt/decrypt.
3. **Vendor variant:** xác nhận CS1/CS2/CS3, **không đoán**; NSS là ngoại lệ được tài liệu Oracle nêu.
4. **Config đúng:** `cipherTextStealingVariant = CS1|CS2|CS3` mô tả native variant, provider trả về quy ước CS3.
5. **Không fallback nhầm:** dùng `Cipher.getInstance(..., configured)` khi test HSM; log provider name sau init trong môi trường test.
6. **Kiểm soát khóa:** 16/24/32-byte AES key, 16-byte IV, không lộ PIN/secret, không bypass HSM policy.
7. **Test ranh giới:** 16/17/31/32/33 byte và streaming `update/doFinal`; CTS chỉ hỗ trợ input ít nhất một block theo NIST.
8. **Test interop:** round-trip trên token **và** known-answer/cross-provider nếu được phép; kiểm tra case full block của CS3.
9. **Đúng security model:** CTS không xác thực; greenfield ưu tiên AEAD nếu phù hợp.
10. **Quản lý rollout:** vendor firmware/native lib/JDK build/config/key IDs versioned, canary, rollback và giám sát.
11. **Chẩn đoán:** `showInfo=true` và `-Djava.security.debug=sunpkcs11` trong staging, tránh log nhạy cảm.
12. **Không lỗi thời:** không xóa support CTS vì JDK24 cũ, nhưng cũng không đề xuất CTS như mặc định cho encryption mới.

### Nguồn chính thức

1. [Oracle JDK 24 Release Notes — JDK-8330842: SunPKCS11 CKM_AES_CTS](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html): bốn transformations, config `cipherTextStealingVariant`, mặc định disabled trừ NSS.
2. [Oracle Java 24 — PKCS#11 Reference Guide](https://docs.oracle.com/en/java/javase/24/security/pkcs11-reference-guide1.html): `name`/`library`/`slot`, cơ chế `CKM_AES_CTS`, `Provider.configure`, `showInfo` và debugging.
3. [Oracle Java 27 — PKCS#11 Reference Guide](https://docs.oracle.com/en/java/javase/27/security/pkcs11-reference-guide1.html): xác nhận thuộc tính và nhóm thuật toán CTS vẫn được hỗ trợ trong JDK mới.
4. [Inside Java — JDK 24 Security Enhancements](https://inside.java/2025/04/08/jdk24-security-enhancements/): tổng quan chính thức về AES-CTS của SunPKCS11 và điều kiện native hỗ trợ.
5. [NIST SP 800-38A Addendum (2010) — Three Variants of Ciphertext Stealing](https://csrc.nist.gov/pubs/sp/800/38/a/sup/final): định nghĩa CBC-CS1/CS2/CS3, giới hạn độ dài và nguyên tắc không mở rộng ciphertext.
6. [NIST SP 800-38A Addendum PDF](https://nvlpubs.nist.gov/nistpubs/legacy/sp/nistspecialpublication800-38a-add.pdf): quy tắc hoán đổi phần ciphertext cuối, kể cả trường hợp nhiều block đầy đủ của CS3.
7. [Oracle JDK 24 — JDK Providers Documentation](https://docs.oracle.com/en/java/javase/24/security/oracle-providers.html): biến thể `AES/CTS/NoPadding` trong SunJCE, vai trò providers và lưu ý chọn provider khi ứng dụng có token.
8. [Oracle Java 24 — `Provider.configure` Javadoc](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/security/Provider.html): sử dụng **provider được trả về** từ phương thức `configure`.
9. [Oracle Java 24 — `Cipher` Javadoc](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/javax/crypto/Cipher.html): thuật toán/mode/padding, `getInstance`, `init`, `update`, `doFinal` và `getProvider`.
10. [Oracle Java 27 — Security Developer's Guide](https://docs.oracle.com/en/java/javase/27/security/): bối cảnh cấu hình JCA/JCE, token, provider và các chính sách mật mã vẫn còn hiệu lực.
