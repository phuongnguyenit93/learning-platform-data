# Tạo `javax.crypto.KDF` và lựa chọn thuật toán, provider

## 1. Mục tiêu và phạm vi của bài học

Trong các giao thức hiện đại, sau một bước thỏa thuận bí mật (chẳng hạn Diffie–Hellman, KEM hoặc một giao thức bắt tay hỗn hợp), hai bên thường nhận được **input keying material** (IKM), nhưng chưa nên đưa nguyên giá trị ấy trực tiếp vào mọi thuật toán mã hóa. Ta cần tạo các khóa chuyên dụng, đúng chiều dài và được **tách biệt theo mục đích sử dụng**.

**Key Derivation Function (KDF)** nhận IKM và một số tham số ngữ cảnh để **dẫn xuất keying material**. Java cung cấp lớp **`javax.crypto.KDF`** trong Java Cryptography Architecture (JCA/JCE) để truy cập các triển khai KDF qua hệ thống **security providers**, giống cách `Cipher`, `Mac` hay `KeyAgreement` hoạt động.

Chủ đề trực tiếp của bài thuộc chương **Key Derivation Function API** trong module `JAVA_VERSION_JAVA24`:

1. Tạo đối tượng `KDF` bằng `getInstance(...)`.
2. Lựa chọn đúng thuật toán: `HKDF-SHA256`, `HKDF-SHA384` hoặc `HKDF-SHA512`.
3. Phân biệt chọn **provider tự động** với **chỉ định provider theo tên hoặc đối tượng**.
4. Hiểu **delayed provider selection** và lý do không nên hỏi tên provider quá sớm.
5. Xây dựng ví dụ dẫn xuất khóa AES qua `HKDFParameterSpec` và kiểm tra lỗi, tính tương thích, an toàn dữ liệu khóa.

### Tình trạng phiên bản: preview ở Java 24, chính thức từ Java 25

| JDK | Trạng thái `javax.crypto.KDF` | Cách dùng |
| --- | --- | --- |
| **Java 24** | **JEP 478 – Preview** | Cần `--enable-preview` ở compiler **và** runtime. |
| **Java 25** | **JEP 510 – Final** | API được chuẩn hóa, giữ cú pháp của Java 24, **không cần** cờ preview. |
| **Java 26 và các bản JDK mới duy trì API** | API `KDF` và `HKDFParameterSpec` vẫn có mặt | Dùng API chuẩn; kiểm tra danh sách thuật toán và provider trên chính runtime. |

**Ghi chú hiện hành (11/2026):** Java 24 là bản non-LTS cũ và đã qua vòng cập nhật thông thường của Oracle. Với dự án mới, nên ưu tiên một JDK còn được hỗ trợ như Java 25 LTS, đồng thời vẫn hiểu Java 24 preview để nâng cấp ứng dụng. KDF khác các tính năng Java 24 đã final như Stream Gatherers hay Class-File API; các yêu cầu về preview phải được quyết định **theo từng tính năng**.

> **Không nhầm khái niệm:** `javax.crypto.KDF` là **API dẫn xuất khóa**, không phải một thuật toán mật mã hậu lượng tử (PQC), không thay thế `KEM`/`KeyAgreement`, và không tự cung cấp sự bảo mật nếu IKM đầu vào yếu hoặc bị lộ.

## 2. JCA engine và security provider

Trong JCA, ứng dụng thường yêu cầu **thuật toán** qua tên chuẩn. Một **provider** đăng ký triển khai của thuật toán đó và có thể dựa trên phần mềm, thư viện native hoặc thiết bị chuyên dụng.

```text
             Mã ứng dụng Java
                    |
       KDF.getInstance("HKDF-SHA256")
                    |
                 JCA/JCE
                    |
        danh sách registered providers
              /      |      \
         SunJCE    Provider B   Provider C
              \      |      /
             chọn implementation
                    |
          deriveKey / deriveData
                    |
           keying material đầu ra
```

**Có hai loại tên rất khác nhau:**

| Tên | Ví dụ | Dùng ở đâu? |
| --- | --- | --- |
| **Thuật toán của KDF** | `"HKDF-SHA256"` | `KDF.getInstance("HKDF-SHA256")` |
| **Security provider** | `"SunJCE"` | `KDF.getInstance("HKDF-SHA256", "SunJCE")` |
| **Thuật toán của khóa kết quả** | `"AES"` | `kdf.deriveKey("AES", derivationSpec)` |

Ba chuỗi này **không thay thế cho nhau**. `"AES"` trong `deriveKey` mô tả kiểu `SecretKey` đầu ra, chứ **không phải** thuật toán KDF, provider hoặc chế độ mã hóa như AES-GCM.

### Thuật toán KDF sẵn có trong JDK

Tài liệu **Java Security Standard Algorithm Names** và **JDK Providers Documentation** của Java 24/25 liệt kê các tên HKDF chuẩn sau:

| Tên KDF | Hàm HMAC bên trong HKDF | Độ dài HMAC output (HashLen) | Giới hạn đầu ra của HKDF-Expand |
| --- | --- | ---: | ---: |
| `HKDF-SHA256` | HMAC-SHA-256 | 32 byte | Tối đa `255 × 32 = 8.160` byte |
| `HKDF-SHA384` | HMAC-SHA-384 | 48 byte | Tối đa `255 × 48 = 12.240` byte |
| `HKDF-SHA512` | HMAC-SHA-512 | 64 byte | Tối đa `255 × 64 = 16.320` byte |

Trong JDK tham chiếu Oracle/OpenJDK, **SunJCE** cung cấp các triển khai trên. **Không** suy ra mọi bản JDK, chế độ FIPS hay thiết bị HSM đều hỗ trợ cả ba: luôn kiểm tra provider thực tế.

**Gợi ý chọn thuật toán:** `HKDF-SHA256` là lựa chọn phổ biến khi giao thức không yêu cầu hàm khác và IKM có entropy phù hợp. Nếu giao thức hoặc profile an ninh đã quy định `HKDF-SHA384`/`HKDF-SHA512`, hãy theo đúng đặc tả ấy; không tự đổi digest chỉ vì số byte đầu ra nhiều hơn. Sự nhất quán giữa hai đầu giao thức quan trọng hơn cảm giác “SHA-512 luôn tốt hơn”.

## 3. Tạo `KDF` bằng `getInstance(...)`

### 3.1. Để JCA lựa chọn provider (mặc định nên dùng)

```java
import javax.crypto.KDF;

KDF kdf = KDF.getInstance("HKDF-SHA256");
```

Đây là đoạn code đặt trong một method có thể ném `NoSuchAlgorithmException`. Nó yêu cầu **engine `KDF`** cho tên thuật toán `HKDF-SHA256`, **không** dẫn xuất khóa ngay. Cần cung cấp `AlgorithmParameterSpec` sau đó để gọi `deriveKey(...)` hoặc `deriveData(...)`.

**Ưu điểm:** JVM có thể chọn provider thích hợp nhất theo cấu hình JCA và **key material đầu vào**. Đây là lựa chọn mặc định cho ứng dụng đa nền tảng, trừ khi quy định bảo mật hoặc tích hợp phần cứng yêu cầu một provider cụ thể.

### 3.2. Chỉ định provider theo tên

```java
KDF kdf = KDF.getInstance("HKDF-SHA256", "SunJCE");
```

Chỉ làm vậy khi đã xác nhận **`SunJCE` được đăng ký và thực sự hỗ trợ thuật toán**. Nếu tên provider không tồn tại, lệnh có thể ném `NoSuchProviderException`; nếu provider tồn tại nhưng không hỗ trợ thuật toán, ném `NoSuchAlgorithmException`.

**Đánh đổi:** việc ghim provider khiến ứng dụng không tự chuyển sang provider khác phù hợp với HSM/PKCS#11 hoặc bản phân phối JVM khác. Nhà phát triển không nên dùng provider cụ thể chỉ vì thấy nó trong ví dụ học tập.

### 3.3. Chỉ định bằng đối tượng `Provider`

```java
import java.security.Provider;
import java.security.Security;

Provider provider = Security.getProvider("SunJCE");
if (provider == null) {
    throw new IllegalStateException("Provider SunJCE không có trên JVM này");
}
KDF kdf = KDF.getInstance("HKDF-SHA256", provider);
```

Lợi ích của overload này là ứng dụng đã có một `Provider` cụ thể có thể truyền thẳng, không cần dựa vào tên chuỗi để tra cứu thêm. Nó cũng **giới hạn** việc lựa chọn implementation vào provider ấy. Ví dụ chỉ để minh họa cú pháp; với code production hãy cân nhắc chọn tự động trước.

### 3.4. Tham số khởi tạo `KDFParameters`

Ngoài các overload trên, `KDF.getInstance` còn có phiên bản nhận đối tượng `KDFParameters`:

```java
// Chữ ký minh họa của API:
KDF.getInstance(String algorithm, KDFParameters parameters);
KDF.getInstance(String algorithm, KDFParameters parameters,
                String providerName);
KDF.getInstance(String algorithm, KDFParameters parameters,
                Provider providerObject);
```

Trong thực tế, đây là **chữ ký để đọc tài liệu**, không phải các lời gọi hợp lệ độc lập trong một method vì chưa có biến `algorithm`/`parameters`. `KDFParameters` dành cho **tham số khi tạo engine KDF** do thuật toán/provider yêu cầu; còn `HKDFParameterSpec` là **`AlgorithmParameterSpec` cho một lần dẫn xuất** và được truyền vào `deriveKey`/`deriveData`. **Không nhầm hai cấp tham số**.

Đối với HKDF thông thường của SunJCE, `KDF.getInstance("HKDF-SHA256")` là đủ; tất cả IKM, salt, info và độ dài kết quả thuộc về `HKDFParameterSpec` trong bước derive. Không gọi `getInstance("HKDF-SHA256", null)` không có cast: lời gọi `null` này **mơ hồ** giữa overload `String`, `Provider` và `KDFParameters`.

## 4. Vì sao lựa chọn provider có thể được trì hoãn?

Một điểm đặc biệt của `KDF` là **delayed provider selection**.

```text
Không chỉ định provider:

KDF.getInstance("HKDF-SHA256")
          |
          | Chưa cố định provider cuối cùng
          v
Tạo HKDFParameterSpec từ IKM / salt / info
          |
          v
kdf.deriveKey("AES", spec)
          |
          | Xem provider nào chấp nhận
          | thuật toán, tham số và key material
          v
Provider được chọn; không đổi trong KDF object này
```

Javadoc quy định khi `getInstance` **không có provider tường minh**, JVM có thể **đợi đến `deriveKey` hoặc `deriveData`** mới chọn provider. Lý do là một provider phù hợp với tên thuật toán có thể **không xử lý được key material** của từng lần gọi — ví dụ một khóa **non-extractable** bên trong thiết bị phần cứng.

Quá trình này xét các **registered security providers** theo thứ tự ưu tiên, chọn provider đầu tiên **hỗ trợ tên thuật toán, tham số khởi tạo và vật liệu khóa**. Trên JDK tham chiếu, thuộc tính bảo mật `jdk.security.provider.preferred` còn có thể làm thứ tự lựa chọn cho **thuật toán cụ thể** khác thứ tự mà `Security.getProviders()` trả về.

### Bẫy: gọi `getProviderName()` quá sớm

```java
KDF kdf = KDF.getInstance("HKDF-SHA256");

// Không nên làm trước khi derive nếu cần lựa chọn provider theo key material:
String chosenTooEarly = kdf.getProviderName();

// Ở thời điểm này, provider đã bị chọn; nếu provider đầu tiên không
// xử lý được IKM đặc thù (ví dụ khóa trong HSM), bước derive có thể lỗi.
```

**`getParameters()` cũng có thể kích hoạt lựa chọn provider quá sớm.** Khi provider đã được chọn, không thể đổi provider của chính đối tượng `KDF` đó.

**Quy tắc thực hành:** Nếu dùng lựa chọn provider tự động, hãy:

1. Gọi `getInstance("HKDF-SHA256")`.
2. Chuẩn bị `HKDFParameterSpec` đầy đủ.
3. Gọi `deriveKey(...)` hoặc `deriveData(...)`.
4. **Sau khi thành công**, gọi `getProviderName()` để ghi nhận provider đã thực sự xử lý.

**Khi nào chỉ định provider tường minh?** Khi giao thức, chính sách doanh nghiệp, đánh giá FIPS, phần cứng HSM hoặc yêu cầu kiểm toán buộc phải kiểm soát provider. Trong trường hợp đó, **kiểm tra compatibility và chứng nhận của provider** theo chính sách cụ thể; chỉ định `"SunJCE"` **không tự động chứng minh FIPS compliance**.

## 5. Ví dụ hoàn chỉnh: HKDF-SHA256 tạo khóa AES-256

KDF tiêu biểu có hai bước theo **RFC 5869**:

```text
       IKM (bí mật đầu vào) + salt
                    |
                HKDF-Extract
                    |
          PRK (pseudorandom key)
                    |
            HKDF-Expand(info, 32)
                    |
             32 byte keying material
                    |
           SecretKey mang tên AES
```

Trong ví dụ, `IKM` được **`SecureRandom` sinh ra để thử**, còn hệ thống thật thường lấy IKM từ một quá trình **key agreement/KEM** đã được xác thực hoặc nguồn bí mật có entropy phù hợp. `salt` là giá trị công khai tùy chọn giúp bước extract được robust hơn, và `info` là ngữ cảnh giúp **phân tách mục đích** dẫn xuất.

Tạo tệp **`KdfProviderDemo.java`**:

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.Provider;
import java.security.SecureRandom;
import java.security.Security;
import java.security.spec.AlgorithmParameterSpec;
import java.util.Arrays;
import javax.crypto.KDF;
import javax.crypto.SecretKey;
import javax.crypto.spec.HKDFParameterSpec;

public class KdfProviderDemo {
    private static final String KDF_ALGORITHM = "HKDF-SHA256";

    private static void printKdfProviders() {
        System.out.println("Các KDF services có trên runtime:");
        for (Provider provider : Security.getProviders()) {
            for (Provider.Service service : provider.getServices()) {
                if ("KDF".equalsIgnoreCase(service.getType())) {
                    System.out.println("  provider=" + provider.getName()
                            + ", algorithm=" + service.getAlgorithm());
                }
            }
        }
    }

    public static void main(String[] args)
            throws GeneralSecurityException {
        SecureRandom random = new SecureRandom();
        byte[] ikm = new byte[32];
        byte[] salt = new byte[32];
        random.nextBytes(ikm);
        random.nextBytes(salt);

        byte[] info = "app/session/encryption/aes-gcm/v1"
                .getBytes(StandardCharsets.UTF_8);

        try {
            printKdfProviders();

            // Để JCA chọn provider dựa trên thuật toán và key material.
            KDF auto = KDF.getInstance(KDF_ALGORITHM);

            AlgorithmParameterSpec spec = HKDFParameterSpec.ofExtract()
                    .addIKM(ikm)
                    .addSalt(salt)
                    .thenExpand(info, 32); // 32 byte cho AES-256

            SecretKey aesKey = auto.deriveKey("AES", spec);

            // Hỏi provider SAU bước derive, không làm mất delayed selection.
            System.out.println("KDF algorithm: " + auto.getAlgorithm());
            System.out.println("Provider đã chọn: "
                    + auto.getProviderName());
            System.out.println("Khóa kết quả: "
                    + aesKey.getAlgorithm());
            // Cố ý KHÔNG in SecretKey hoặc getEncoded() ra log.

            // Ví dụ chỉ định provider cụ thể, nếu runtime có SunJCE.
            Provider sunJce = Security.getProvider("SunJCE");
            if (sunJce != null
                    && sunJce.getService("KDF", KDF_ALGORITHM) != null) {
                KDF explicit = KDF.getInstance(KDF_ALGORITHM, sunJce);
                SecretKey aes2 = explicit.deriveKey("AES", spec);
                System.out.println("Provider chỉ định: "
                        + explicit.getProviderName());
                System.out.println("Khóa thứ hai: "
                        + aes2.getAlgorithm());
            } else {
                System.out.println(
                        "SunJCE không cung cấp HKDF trên JVM này; bỏ qua.");
            }
        } finally {
            // Dọn các mảng nguồn theo mức best-effort.
            // Các bản sao trong spec / SecretKey và provider không
            // được đảm bảo đã xóa bởi thao tác này.
            Arrays.fill(ikm, (byte) 0);
            Arrays.fill(salt, (byte) 0);
        }
    }
}
```

### Biên dịch và chạy trên JDK 24

```bash
java -version
javac -version
javac --enable-preview --release 24 KdfProviderDemo.java
java --enable-preview KdfProviderDemo
```

**Phải dùng compiler và runtime thuộc JDK 24** nếu muốn tái hiện trạng thái preview Java 24. Trong quá trình compile, `javac` có thể cảnh báo sử dụng preview feature — đó là cảnh báo phù hợp với **JEP 478**.

Trên **Windows PowerShell**, có thể chạy từng lệnh giống trên vì không có dấu tiếp dòng Bash. Trên JDK 25 hoặc bản mới có API chính thức, ví dụ Java 25:

```bash
javac --release 25 KdfProviderDemo.java
java KdfProviderDemo
```

**Không cần `--enable-preview` cho `KDF` trên JDK 25+.** Không dùng `javac --release 24 --enable-preview` với compiler JDK 25 để biên dịch “preview của bản cũ”: preview chỉ hỗ trợ phiên bản của compiler chạy hiện tại.

### Kết quả kỳ vọng — không in bí mật

Đầu ra mẫu về **metadata**, không phải số liệu khóa:

```text
Các KDF services có trên runtime:
  provider=SunJCE, algorithm=HKDF-SHA256
  provider=SunJCE, algorithm=HKDF-SHA384
  provider=SunJCE, algorithm=HKDF-SHA512
KDF algorithm: HKDF-SHA256
Provider đã chọn: SunJCE
Khóa kết quả: AES
Provider chỉ định: SunJCE
Khóa thứ hai: AES
```

Thứ tự và danh sách **provider thực tế có thể khác**, hoặc nhánh SunJCE có thể được bỏ qua. Vì `ikm` và `salt` ngẫu nhiên, **bytes của khóa thay đổi giữa các lần chạy**, nhưng metadata ở trên không tiết lộ khóa. Không nên dùng `System.out.println(Arrays.toString(aesKey.getEncoded()))`, ghi secret vào log, commit test key hoặc dùng IKM hard-code trong sản phẩm.

## 6. Chọn `deriveKey` hay `deriveData`?

Hai phương thức đều thực hiện **dẫn xuất**, nhưng hình thức kết quả khác nhau:

| API | Kết quả | Khi nên sử dụng |
| --- | --- | --- |
| `deriveKey("AES", spec)` | `SecretKey` mang nhãn thuật toán `AES` | Khi kết quả dùng trực tiếp cho `Cipher`, API khóa hoặc provider phần cứng. |
| `deriveData(spec)` | `byte[]` chứa raw keying material | Khi giao thức thật sự cần bytes để đóng gói/tiếp tục xử lý và chính sách cho phép xuất material. |

Ví dụ bổ sung, **đặt trong một method và dùng `spec` đã tạo như mục 5**:

```java
byte[] raw = KDF.getInstance("HKDF-SHA256").deriveData(spec);
try {
    System.out.println("Số byte dẫn xuất: " + raw.length);
} finally {
    Arrays.fill(raw, (byte) 0);
}
```

Với `spec` ở trên, `raw.length` là **32**, nhưng không in nội dung. `deriveData` có thể ném `UnsupportedOperationException` nếu keying material do provider tạo **không thể export** (ví dụ HSM).

**Lời khuyên:** Nếu giao thức chỉ cần một `SecretKey` để mã hóa, hãy ưu tiên **`deriveKey`**, tránh buộc phải lấy raw bytes. `SecretKey.getEncoded()` có thể trả `null` khi khóa không thể xuất, nên **không dựa vào nó** để kiểm tra độ dài hoặc tính hợp lệ của mọi loại khóa. Tham số `thenExpand(info, 32)` đã yêu cầu 32 byte; code bên nhận khóa phải kiểm tra thuật toán/kích thước theo hợp đồng của mình.

## 7. Lựa chọn thuật toán theo yêu cầu bảo mật

### 7.1. HKDF phù hợp với IKM có entropy, không dùng thay password hashing

`HKDF-SHA256` được thiết kế cho **key material có entropy mật mã**, chẳng hạn shared secret sau key agreement. Nó **không phải** hàm làm chậm đoán mật khẩu (*password stretching*).

**Không dùng**:

```java
// KHÔNG KHUYẾN NGHỊ: mật khẩu người dùng yếu không đủ entropy.
// KDF.getInstance("HKDF-SHA256").deriveKey(
//     "AES", HKDFParameterSpec.ofExtract()
//         .addIKM(password.getBytes(StandardCharsets.UTF_8))
//         .thenExpand(info, 32));
```

Với mật khẩu người dùng, hãy xem **Argon2id** (qua implementation đã được đánh giá/thẩm định phù hợp) hoặc **PBKDF2WithHmacSHA256** trong những môi trường yêu cầu khả năng tương thích JCA/FIPS và thiết lập số vòng lặp, salt, chính sách nâng cấp phù hợp với hướng dẫn bảo mật hiện hành. **JDK 24/25 không mặc nhiên có `KDF.getInstance("Argon2id")`** chỉ vì API `KDF` được thiết kế để mở rộng nhiều thuật toán.

### 7.2. Chọn salt và info đúng mục đích

- **IKM:** giữ bí mật, có đủ entropy; lấy từ CSPRNG, thỏa thuận khóa đã xác thực hoặc nguồn khóa được quản lý phù hợp.
- **Salt:** nên sử dụng salt thích hợp theo giao thức; với HKDF, salt không nhất thiết bí mật, có thể được truyền/lưu công khai nếu cần tái tạo cùng khóa. `SecureRandom` là nguồn hợp lý để tạo salt khi giao thức không quy định giá trị cố định. Hai bên cần **cùng salt** để tái tạo cùng đầu ra.
- **Info:** chuỗi ngữ cảnh công khai để **domain separation**, ví dụ `"app/session/encryption/aes-gcm/v1"` khác `"app/session/mac/hmac/v1"`. Khác info thông thường dẫn tới khóa khác dù IKM/salt giống nhau.
- **Độ dài:** `thenExpand(info, 32)` tạo **32 byte**; với `AES` đây là độ dài khóa AES-256. `HKDF-Expand` không cho đầu ra lớn hơn **255 × HashLen**, và độ dài phải dương.
- **Không gán nhầm vai trò:** `salt` của HKDF không phải nonce/IV của AES-GCM. Nếu sau đó mã hóa AES-GCM, vẫn cần **nonce phù hợp, không lặp lại với cùng khóa** và xác thực tag đúng quy trình.

### 7.3. KDF không thay thế bảo mật của giao thức

KDF **không tự xác thực** đối tác, không bảo vệ khỏi MITM khi bắt tay thiếu xác thực, không ký số, không che giấu khóa đã bị lộ và không biến một shared secret yếu thành entropy mới. Trong hệ thống mật mã hậu lượng tử, KDF là **bước kết hợp/dẫn xuất key material** sau KEM/key agreement phù hợp; việc dùng HKDF không biến riêng ứng dụng thành “post-quantum secure”.

Nếu có yêu cầu compliance (FIPS, HSM, hardware-backed key), hãy kiểm tra provider/JDK/thuật toán/chính sách triển khai như **một tổ hợp**, không chỉ nhìn tên `HKDF-SHA256`.

## 8. Khám phá các provider và dịch vụ thực tế

Danh sách provider phụ thuộc bản phân phối Java, cấu hình `java.security`, các provider được cài và phần cứng.

```java
import java.security.Provider;
import java.security.Security;

for (Provider provider : Security.getProviders()) {
    for (Provider.Service service : provider.getServices()) {
        if ("KDF".equalsIgnoreCase(service.getType())) {
            System.out.printf("%s → %s%n",
                    provider.getName(), service.getAlgorithm());
        }
    }
}
```

Đoạn trên minh họa **code trong một method** và được triển khai đầy đủ trong `printKdfProviders()` của ví dụ mục 5.

**Ba tầng cần kiểm tra riêng:**

1. **Provider tồn tại?** `Security.getProvider("SunJCE") != null`.
2. **Provider công bố thuật toán KDF?** `provider.getService("KDF", "HKDF-SHA256") != null`.
3. **Provider thật sự xử lý được IKM/spec cần thiết?** Tạo `KDF` và chạy `deriveKey(...)`/`deriveData(...)` bằng **mẫu input thử không nhạy cảm** đại diện cho môi trường thực (ví dụ HSM với test key).

Kiểm tra thứ hai **chưa đủ** để chứng minh thứ ba, nhất là khi key nằm trong HSM và không thể export. Nếu chỉ cần hỗ trợ phần mềm phổ biến, hãy sử dụng provider tự động và ghi tên provider **sau khi derive thành công**.

### Khi nào phải ghim provider?

| Nhu cầu | Khuyến nghị | Rủi ro cần đánh giá |
| --- | --- | --- |
| Ứng dụng Java thông thường | `KDF.getInstance("HKDF-SHA256")` | Dựa vào danh sách provider được cấu hình tại runtime. |
| Tích hợp HSM/PKCS#11 | Ưu tiên provider xử lý được **khóa trên token**, chọn tự động hoặc ghim theo yêu cầu | Provider phần mềm có thể không đọc được khóa non-extractable; `deriveData` có thể không dùng được. |
| Hệ thống có quy định provider cụ thể | `KDF.getInstance(algorithm, providerName/providerObject)` | Thiết bị, chứng nhận và bản provider phải đúng môi trường; không tự động fallback. |
| CI chạy trên nhiều vendor/JDK | Chọn tự động và kiểm tra trong smoke test | Danh sách provider và thứ tự ưu tiên có thể khác nhau. |
| Audit cần biết provider đã thực thi | Ghi `getProviderName()` **sau** derive | Không log key bytes, IKM, salt nhạy cảm hoặc toàn bộ `AlgorithmParameterSpec`. |

## 9. Xử lý lỗi thường gặp

| Lỗi/hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| `KDF is a preview API and is disabled by default` trong JDK 24 | Biên dịch/chạy thiếu `--enable-preview` | Dùng `javac --enable-preview --release 24 ...` và `java --enable-preview ...` với JDK 24. |
| `cannot find symbol: KDF` | Compiler trước JDK 24, hoặc dùng `--release` thấp | Kiểm tra `java/javac -version` và toolchain; nâng JDK theo mục tiêu. |
| `NoSuchAlgorithmException` khi `getInstance(...)` | Không có provider công bố tên KDF hoặc chọn sai tên | Kiểm tra `Security.getProviders()` và tên chuẩn `HKDF-SHA256/384/512`. |
| `NoSuchProviderException` khi `getInstance(alg, "SunJCE")` | Provider theo tên không được đăng ký | Kiểm tra `Security.getProvider("SunJCE")`; đừng hard-code khi không cần. |
| `NoSuchAlgorithmException` khi ghim provider | Provider tồn tại nhưng không hỗ trợ thuật toán được chỉ định | Kiểm tra `provider.getService("KDF", algorithm)`; chọn provider phù hợp. |
| `InvalidAlgorithmParameterException` tại derive | Độ dài đầu ra sai, HKDF spec/IKM không phù hợp, tham số provider không chấp nhận | Kiểm tra `thenExpand`, hash length, IKM, salt, info và hợp đồng provider. |
| `UnsupportedOperationException` khi `deriveData` | Kết quả không được phép export thành `byte[]` | Sử dụng `deriveKey` khi API đích nhận `SecretKey`; kiểm tra chính sách token/HSM. |
| Lỗi khi derive sau khi gọi `getProviderName()` sớm | Đã vô tình chốt provider trước khi biết key material | Tạo KDF mới và gọi derive trước khi xem provider, hoặc ghim đúng provider có hỗ trợ key. |
| Thay đổi tên provider làm chương trình lỗi khi đổi vendor | Ghim `SunJCE` vào code không tương thích runtime khác | Ưu tiên tự động, chỉ ghim khi có yêu cầu triển khai cụ thể. |
| `getEncoded()` trả `null` | Key non-extractable của provider phần cứng | Không dùng key bytes làm yêu cầu logic; truyền `SecretKey` cho crypto API phù hợp. |
| Dùng chung một `KDF` trong nhiều virtual threads rồi kết quả lỗi | `KDF` không được bảo đảm thread-safe | Tạo đối tượng `KDF` riêng theo tác vụ hoặc đồng bộ hóa theo tài liệu provider. |
| Dùng HKDF để lưu mật khẩu | HKDF không có cơ chế làm chậm brute-force | Sử dụng password hashing/KDF phù hợp như Argon2id hoặc PBKDF2 theo chính sách. |

## 10. Kiểm thử và nâng cấp giữa các JDK

### 10.1. Ma trận kiểm thử tối thiểu

| Kịch bản | Kỳ vọng |
| --- | --- |
| JDK 24 + preview flags, `HKDF-SHA256` | `deriveKey("AES", spec)` thành công khi provider hỗ trợ. |
| JDK 25 không preview flags, cùng demo | Thành công với API `KDF` đã final. |
| `HKDF-SHA384` và `HKDF-SHA512` | Chọn đúng thuật toán nếu provider có dịch vụ tương ứng. |
| Ghim `SunJCE` trên runtime tham chiếu | Thành công nếu provider có KDF service được yêu cầu. |
| Provider tên không tồn tại | `NoSuchProviderException`. |
| Thuật toán không tồn tại | `NoSuchAlgorithmException`. |
| Thử key material chuyên dụng của HSM | Chỉ thành công khi provider được chọn hỗ trợ material đó. |
| Cùng IKM, salt, info, hash và output length | Đầu ra HKDF có tính **xác định** nếu cùng input (dùng test vector). |
| Khác `info` hoặc `salt` | Giá trị đầu ra có thể khác; kiểm tra domain separation. |
| Hai thread thao tác cùng `KDF` | Không giả định an toàn khi không có bảo đảm từ provider. |

### 10.2. Kiểm tra RFC 5869 thay vì so với “chuỗi bất kỳ”

Để bảo đảm implementation hoạt động đúng, nên dùng **test vectors chính thức của RFC 5869**, đặc biệt cho SHA-256. Một test không nên chỉ gọi `deriveKey` và kiểm tra `!= null`: cần đối chiếu bytes một cách có kiểm soát trong **test scope** với đầu ra chuẩn (test vectors là dữ liệu công khai, không phải khóa sản xuất). Với dữ liệu bí mật thật, **không** lưu secret vào snapshot, file log hoặc CI artifacts.

### 10.3. Kết hợp với các thành phần bảo mật khác

- Sau **KeyAgreement** hoặc **KEM**, lấy IKM đúng giao thức rồi dẫn xuất `SecretKey` bằng HKDF. Với hệ thống hỗ trợ ML-KEM/TLS hybrid hoặc các cơ chế PQC khác, phải tuân thủ **đặc tả kết hợp bí mật** tương ứng.
- Khi **Cipher** dùng `AES/GCM/NoPadding`, cung cấp khóa AES và nonce/IV theo quy định của AES-GCM. **Không suy ra** rằng HKDF tự cấp phát nonce.
- Với hardware-backed keys, prefer provider đáp ứng key material ở tại thiết bị, tránh buộc xuất raw IKM ra JVM chỉ để sử dụng HKDF bằng một provider phần mềm.
- Kiểm tra khả năng dẫn xuất, độ dài và mọi provider trong môi trường deployment thật, không chỉ trong laptop lập trình.

### 10.4. Checklist trước khi triển khai

- [ ] Xác nhận phiên bản: **JDK 24 = preview**, **JDK 25+ = API chính thức**.
- [ ] Dùng đúng tên `HKDF-SHA256`/`HKDF-SHA384`/`HKDF-SHA512` theo giao thức.
- [ ] Ưu tiên `KDF.getInstance(algorithm)` và **delayed provider selection** khi không cần provider tường minh.
- [ ] Nếu phải ghim provider, kiểm tra registered provider, algorithm support và key material thực.
- [ ] Không gọi `getProviderName()`/`getParameters()` trước derive khi muốn lựa chọn phụ thuộc key.
- [ ] Phân biệt `KDFParameters` khi tạo engine với `HKDFParameterSpec` khi derive.
- [ ] Dùng IKM có entropy, salt và info phù hợp; không dùng HKDF thay password hashing.
- [ ] Không log bytes của IKM/SecretKey; dọn mảng nhạy cảm theo khả năng nhưng nhận thức được bản sao nội bộ.
- [ ] Không dùng chung `KDF` ở nhiều thread nếu provider không bảo đảm thread-safe.
- [ ] Kiểm thử với test vector RFC 5869 và thử trên JDK/provider đích.

## Tài liệu chính thức còn áp dụng

1. [OpenJDK — JEP 478: Key Derivation Function API (Preview)](https://openjdk.org/jeps/478): lần preview của `javax.crypto.KDF` trong Java 24.
2. [OpenJDK — JEP 510: Key Derivation Function API](https://openjdk.org/jeps/510): API chính thức từ Java 25, không thay đổi API so với lần preview.
3. [Oracle Java SE 24 — `javax.crypto.KDF`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/javax/crypto/KDF.html): các `getInstance` overloads, provider selection, `deriveKey`, `deriveData`, thread safety và lỗi.
4. [Oracle Java SE 24 — `HKDFParameterSpec`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/javax/crypto/spec/HKDFParameterSpec.html): `ofExtract`, `addIKM`, `addSalt`, `thenExpand` và `expandOnly`.
5. [Oracle Java SE 25 — `KDF`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/KDF.html), [`HKDFParameterSpec`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/spec/HKDFParameterSpec.html): tài liệu của bản API chính thức.
6. [Oracle Java SE 24 — JDK Providers Documentation](https://docs.oracle.com/en/java/javase/24/security/oracle-providers.html): `SunJCE` hỗ trợ HKDF-SHA256/384/512 và lý do không nên ghim provider khi không cần.
7. [Oracle Java SE 24 — Java Security Standard Algorithm Names](https://docs.oracle.com/en/java/javase/24/docs/specs/security/standard-names.html): tên KDF chuẩn.
8. [Oracle Java SE 25 — JCA Reference Guide](https://docs.oracle.com/en/java/javase/25/security/java-cryptography-architecture-jca-reference-guide.html): `HKDF-Extract/Expand` và tích hợp JCA.
9. [IETF — RFC 5869: HMAC-based Extract-and-Expand Key Derivation Function](https://www.rfc-editor.org/rfc/rfc5869): thuật toán HKDF và test vectors chuẩn để kiểm thử.
