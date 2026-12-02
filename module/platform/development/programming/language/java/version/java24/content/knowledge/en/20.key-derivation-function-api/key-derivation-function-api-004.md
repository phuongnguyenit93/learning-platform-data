# Cấu hình HKDF bằng HKDFParameterSpec với extract và expand

> **Chương:** Key Derivation Function API — **JAVA_VERSION_JAVA24**. Bài học hướng dẫn tạo khóa từ *input keying material* (IKM) bằng **HKDF**, khai báo tham số qua `HKDFParameterSpec` và thực hiện **extract**, **expand** hoặc **extract-then-expand** thông qua `javax.crypto.KDF`. Đây là một công cụ mật mã quan trọng khi xây dựng giao thức và ứng dụng trên JDK mới, bên cạnh các cải tiến về Stream Gatherers, Class-File API, virtual threads, AOT và mật mã hậu lượng tử.

**Tính cập nhật (tháng 11/2026):** Trong **JDK 24**, **JEP 478 — Key Derivation Function API (Preview)** cung cấp các lớp `KDF` và `HKDFParameterSpec` dưới trạng thái **preview**: biên dịch/chạy cần `--enable-preview`. Trong **JDK 25**, **JEP 510 — Key Derivation Function API** chuẩn hóa API này **không thay đổi bề mặt API từ preview JDK 24**. JDK 26–27 tiếp tục có các phương thức được dạy trong bài. Do đó, khi viết ứng dụng lâu dài, ưu tiên JDK 25+ được bảo trì; vẫn giữ lệnh JDK 24 chính xác để học và kiểm thử tương thích. Đây **không phải** API incubator, không dùng `--add-modules`.

## 1. Mục tiêu học tập

Sau bài này, bạn sẽ có thể:

1. Phân biệt **IKM**, **salt**, **PRK**, **info**, **OKM** và **L** trong chuẩn RFC 5869.
2. Giải thích hai giai đoạn **HKDF-Extract** và **HKDF-Expand**, cùng giới hạn đầu ra.
3. Khởi tạo `KDF.getInstance("HKDF-SHA256")` và tạo `HKDFParameterSpec` bằng `ofExtract()`, `addIKM(...)`, `addSalt(...)`.
4. Dùng `extractOnly()`, `expandOnly(prk, info, length)` và `thenExpand(info, length)` đúng tình huống.
5. Hiểu khác nhau giữa `KDF.deriveData(...)` (mảng byte) và `KDF.deriveKey("AES", ...)` (`SecretKey`).
6. Tạo các khóa **khác mục đích** bằng nhãn `info` và không dùng chung một khóa cho các thuật toán khác nhau.
7. Kiểm thử kết quả bằng **test vector RFC 5869 A.1**, cả PRK lẫn OKM, không dựa vào dữ liệu ngẫu nhiên không tái lập.
8. Tránh sai lầm về độ dài khóa, sử dụng mật khẩu yếu, salt, xuất/ghi log bí mật và phụ thuộc provider.
9. Viết lệnh biên dịch cho JDK 24 preview và JDK 25+ đã chuẩn hóa.

**Điều kiện:** Biết `byte[]`, `SecretKey` và Java Cryptography Architecture (JCA) ở mức cơ bản; có JDK 24 hoặc mới hơn. Các ví dụ sử dụng API chuẩn/preview của JDK, không cần thư viện ngoài.

## 2. Vì sao không sử dụng một bí mật trực tiếp cho mọi mục đích?

Giả sử sau quá trình trao đổi khóa, hai đầu kết nối cùng biết một bí mật `sharedSecret`. Ứng dụng cần **khóa AES-256** để mã hóa và **khóa HMAC-SHA256** để xác thực một luồng dữ liệu riêng.

Cách thiết kế không nên dùng:

~~~text
sharedSecret
    ├── dùng nguyên byte làm khóa mã hóa
    ├── dùng nguyên byte làm khóa xác thực
    └── dùng nguyên byte cho phiên/mục đích mới
~~~

Vấn đề không chỉ là định dạng hoặc độ dài byte. Mỗi giao thức nên có **phân tách miền sử dụng khóa** (*key separation / domain separation*) để giảm nguy cơ liên đới giữa những chức năng khác nhau. Hơn nữa, bí mật từ một giao thức trao đổi khóa có thể không có phân bố byte lý tưởng để đưa thẳng vào mọi thuật toán.

**HKDF** (HMAC-based Extract-and-Expand Key Derivation Function, RFC 5869) thiết kế hai bước: **extract** tạo ra một *pseudorandom key* (PRK) từ IKM và salt, rồi **expand** tạo ra *output keying material* (OKM) có độ dài phù hợp.

~~~mermaid
flowchart TD
    A["IKM: bí mật đầu vào"] --> C["HKDF-Extract"]
    B["salt: ngẫu nhiên / theo giao thức<br/>không nhất thiết bí mật"] --> C
    C --> D["PRK: pseudorandom key"]
    D --> E["HKDF-Expand<br/>info = app:v1:aes-gcm"]
    D --> F["HKDF-Expand<br/>info = app:v1:hmac"]
    E --> G["OKM 32 byte → khóa AES-256"]
    F --> H["OKM 32 byte → khóa HMAC-SHA256"]
~~~

**Giới hạn quan trọng:** HKDF **không tạo thêm entropy** từ IKM yếu. Không dùng mật khẩu người dùng như `"123456"` làm IKM rồi coi khóa dẫn xuất là mạnh; mật khẩu cần bộ **password-based KDF** phù hợp như Argon2id/scrypt/PBKDF2 theo chính sách, với salt và tham số chống brute-force. HKDF xử lý **keying material có entropy thích hợp**, không thay thế một cơ chế xác thực.

## 3. Các tham số của HKDF theo RFC 5869

### 3.1. Extract

~~~text
HKDF-Extract(salt, IKM) -> PRK

PRK = HMAC-Hash(key = salt, message = IKM)
~~~

| Tham số | Ý nghĩa và lưu ý |
|---|---|
| **IKM** | *Input keying material*: vật liệu khóa nguồn từ giao thức trao đổi khóa, KEM, khóa bí mật ngẫu nhiên hoặc nguồn được xác định rõ trong thiết kế. Phải được bảo vệ. |
| **salt** | Giá trị bổ sung cho bước extract; thường **không bí mật**. Nên độc lập/được chọn phù hợp giao thức. Nếu bỏ qua, RFC quy định giá trị mặc định là chuỗi `HashLen` byte zero; không có nghĩa bỏ salt là tối ưu. |
| **Hash** | Hàm HMAC nền, ví dụ SHA-256. |
| **PRK** | *Pseudorandom key*, kết quả extract có độ dài đúng `HashLen` byte. Đây là **bí mật mật mã**, không ghi log hoặc đưa ra mạng một cách tùy tiện. |

Ví dụ với **HKDF-SHA256**, PRK có **32 byte**. Một giá trị salt 16 hoặc 32 byte ngẫu nhiên thường phù hợp cho ví dụ ứng dụng tự thiết kế, nhưng phải tuân theo **giao thức thực tế** nếu ứng dụng đang hiện thực TLS/HPKE hoặc định dạng liên thông.

### 3.2. Expand

~~~text
HKDF-Expand(PRK, info, L) -> OKM
~~~

| Tham số | Ý nghĩa và lưu ý |
|---|---|
| **PRK** | Đầu vào `SecretKey` của bước expand, nên là PRK từ extract; RFC yêu cầu ít nhất `HashLen` byte. |
| **info** | Chuỗi byte mô tả **ngữ cảnh/mục đích/phiên bản/hướng truyền**. Thường không bí mật, nhưng phải được xác định thống nhất trong giao thức. |
| **L** | **Số byte** OKM cần nhận, **không phải số bit**. |
| **OKM** | *Output keying material*: có `L` byte, sau đó dùng theo mục đích đã quy định. |

RFC 5869 giới hạn `L <= 255 × HashLen`. Với SHA-256, `HashLen = 32` byte nên tối đa là **8160 byte**; với SHA-384 là **12240 byte**, SHA-512 là **16320 byte**. `HKDFParameterSpec` còn yêu cầu `L > 0`.

Trong nhiều ứng dụng, bạn chỉ cần một **khóa AES-256**: `L = 32` **byte**. Việc gọi `thenExpand(info, 256)` với ý định “256 bit” là sai: nó yêu cầu **256 byte**.

### 3.3. Kết hợp hai bước

**Extract-then-Expand** là dạng tiện dụng nhất khi đã có IKM và cần ngay một khóa đầu ra:

~~~text
IKM + salt
   ↓ extract
PRK
   ↓ expand(info, L)
OKM
~~~

Khi cần **nhiều khóa từ cùng IKM + salt**, có thể thực hiện extract một lần rồi expand nhiều lần với các `info` khác nhau. Điều này thể hiện rõ sự phân tách mục đích.

## 4. API Java: KDF và HKDFParameterSpec giữ vai trò gì?

Các lớp chủ yếu:

~~~java
import javax.crypto.KDF;
import javax.crypto.SecretKey;
import javax.crypto.spec.HKDFParameterSpec;
import java.security.spec.AlgorithmParameterSpec;
~~~

| API | Vai trò |
|---|---|
| `KDF.getInstance("HKDF-SHA256")` | Chọn một implementation KDF thông qua cơ chế provider của JCA. |
| `HKDFParameterSpec.ofExtract()` | Tạo builder mới dành cho extract hoặc extract-then-expand. |
| `Builder.addIKM(byte[] / SecretKey)` | Thêm IKM; có thể gọi nhiều lần. |
| `Builder.addSalt(byte[] / SecretKey)` | Thêm salt; có thể gọi nhiều lần. |
| `Builder.extractOnly()` | Hoàn thành tham số **chỉ extract**. |
| `Builder.thenExpand(info, L)` | Hoàn thành tham số **extract-then-expand**. |
| `HKDFParameterSpec.expandOnly(prk, info, L)` | Tạo tham số **chỉ expand** từ `SecretKey` PRK đã có. |
| `KDF.deriveData(spec)` | Trả vật liệu khóa dưới dạng `byte[]` thô. |
| `KDF.deriveKey(algorithm, spec)` | Trả một `SecretKey` mang tên thuật toán được yêu cầu, ví dụ `"AES"`. |

### Ba kiểu cấu hình cụ thể

~~~java
// Trước đó đã có byte[] ikm, salt, info và SecretKey prk.
HKDFParameterSpec.Extract extract =
        HKDFParameterSpec.ofExtract()
                .addIKM(ikm)
                .addSalt(salt)
                .extractOnly();

HKDFParameterSpec.Expand expand =
        HKDFParameterSpec.expandOnly(prk, info, 32);

HKDFParameterSpec.ExtractThenExpand combined =
        HKDFParameterSpec.ofExtract()
                .addIKM(ikm)
                .addSalt(salt)
                .thenExpand(info, 32);
~~~

Đây là đoạn mã minh họa **trong một phương thức đã có biến đầu vào**, không phải chương trình độc lập. `extractOnly()` và `thenExpand()` **kết thúc builder** bằng cách trả một cấu hình bất biến. Không có API tên `HKDFParameterSpec.ofExpand()` trong JDK 24/25; dùng **`expandOnly(...)`**.

**Không nhầm cấu hình với thực thi:** Tạo `HKDFParameterSpec` **chưa dẫn xuất khóa**. Chỉ khi gọi `kdf.deriveData(spec)` hoặc `kdf.deriveKey(..., spec)`, implementation của provider mới chạy phép tính mật mã.

## 5. Khởi động với JDK 24 preview và Java 25+ chuẩn

Kiểm tra compiler/runtime:

~~~shell
java --version
javac --version
~~~

**JDK 24 — tính năng preview (JEP 478):**

~~~shell
javac --enable-preview --release 24 HKDFQuickstart.java
java --enable-preview HKDFQuickstart
~~~

Có thể dùng chế độ chạy source-file:

~~~shell
java --enable-preview --source 24 HKDFQuickstart.java
~~~

**JDK 25/26/27 — API đã chuẩn hóa (JEP 510):**

~~~shell
javac HKDFQuickstart.java
java HKDFQuickstart
~~~

Không thêm `--enable-preview` chỉ để dùng `javax.crypto.KDF` trên JDK 25+. Nếu dự án dùng thêm **tính năng preview khác**, phải xét cờ của tính năng đó riêng. Khi dùng Maven/Gradle, cần cấu hình đúng compiler, toolchain và runtime; chỉ bật preview ở một phía là chưa đủ trên Java 24.

**Lưu ý trên Javadoc:** Ở JDK 25, dòng `Since: 25` mô tả phiên bản **API đã được chuẩn hóa**. Nó không phủ nhận bản **preview trong JDK 24**. Không sao chép hướng dẫn dành cho JDK 24 để kết luận rằng Java 27 vẫn cần preview.

## 6. Ví dụ hoàn chỉnh: extract-then-expand tạo khóa AES-256

Tạo tệp **`HKDFQuickstart.java`**:

~~~java
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.security.spec.AlgorithmParameterSpec;
import java.util.Arrays;

import javax.crypto.KDF;
import javax.crypto.SecretKey;
import javax.crypto.spec.HKDFParameterSpec;

public class HKDFQuickstart {
    public static void main(String[] args) throws Exception {
        SecureRandom random = new SecureRandom();

        // DEMO: giả lập 32 byte IKM có entropy cao.
        // Trong giao thức thực tế, IKM có thể đến từ KEM/KeyAgreement.
        byte[] ikm = new byte[32];
        byte[] salt = new byte[32];
        random.nextBytes(ikm);
        random.nextBytes(salt);

        // Nhãn mục đích: cố định, versioned và dùng UTF-8 nhất quán.
        byte[] info = "demo:v1:client:aes-256-gcm"
                .getBytes(StandardCharsets.UTF_8);

        KDF hkdf = KDF.getInstance("HKDF-SHA256");

        AlgorithmParameterSpec parameters = HKDFParameterSpec.ofExtract()
                .addIKM(ikm)
                .addSalt(salt)
                .thenExpand(info, 32); // 32 BYTE = 256 bit.

        SecretKey aesKey = hkdf.deriveKey("AES", parameters);

        System.out.println("Algorithm: " + aesKey.getAlgorithm());
        System.out.println("HKDF-SHA256: đã dẫn xuất một khóa AES-256");
        // Không in aesKey.getEncoded() hoặc toàn bộ IKM/salt vào log.

        // Best effort: xóa buffer đầu vào do chương trình sở hữu.
        Arrays.fill(ikm, (byte) 0);
        Arrays.fill(salt, (byte) 0);
    }
}
~~~

Đầu ra mong đợi:

~~~text
Algorithm: AES
HKDF-SHA256: đã dẫn xuất một khóa AES-256
~~~

### Từng phần hoạt động như thế nào?

1. `SecureRandom` tạo IKM và salt mới. **Chỉ là giả lập** vật liệu đầu vào cho ví dụ độc lập; trong một kết nối thật, hai phía phải có đúng cùng vật liệu khóa, salt, info và thuật toán theo giao thức.
2. `KDF.getInstance("HKDF-SHA256")` chọn KDF HMAC-SHA256.
3. `ofExtract().addIKM(ikm).addSalt(salt)` mô tả giai đoạn extract.
4. `thenExpand(info, 32)` gắn giai đoạn expand, yêu cầu 32 byte kết quả.
5. `deriveKey("AES", parameters)` trả một `SecretKey` để dùng với thuật toán AES; tên `"AES"` **không có nghĩa chương trình đã mã hóa dữ liệu**.
6. `Arrays.fill` xóa những mảng do chương trình trực tiếp sở hữu theo cách **best effort**. API/provider có thể đã tạo bản sao của dữ liệu, và Java không bảo đảm xóa hết mọi bản sao khỏi bộ nhớ; phải tuân thủ chính sách xử lý bí mật của hệ thống.

**Giới hạn bảo mật:** Lệnh tạo khóa không sinh ra IV/nonce cho AES-GCM. Khi dùng khóa này để mã hóa, mỗi lần mã hóa cần nonce theo quy tắc **không lặp với cùng khóa**, và phải bảo đảm quy trình giao thức nhận diện đúng chiều trao đổi/phiên.

## 7. Tách hai giai đoạn: extract-only rồi expand-only

Đây là tình huống quan trọng khi cần **một PRK dùng để dẫn xuất nhiều khóa** theo các nhãn `info` riêng. Tạo tệp **`HKDFKeySchedule.java`**:

~~~java
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.Arrays;

import javax.crypto.KDF;
import javax.crypto.SecretKey;
import javax.crypto.spec.HKDFParameterSpec;

public class HKDFKeySchedule {
    private static byte[] label(String value) {
        return value.getBytes(StandardCharsets.UTF_8);
    }

    public static void main(String[] args) throws Exception {
        byte[] ikm = new byte[32];
        byte[] salt = new byte[32];
        SecureRandom random = new SecureRandom();
        random.nextBytes(ikm);
        random.nextBytes(salt);

        KDF hkdf = KDF.getInstance("HKDF-SHA256");

        // Bước 1: HKDF-Extract: tạo PRK 32 byte.
        SecretKey prk = hkdf.deriveKey(
                "HmacSHA256",
                HKDFParameterSpec.ofExtract()
                        .addIKM(ikm)
                        .addSalt(salt)
                        .extractOnly());

        // Bước 2a: HKDF-Expand với nhãn mã hóa.
        SecretKey aes = hkdf.deriveKey(
                "AES",
                HKDFParameterSpec.expandOnly(
                        prk, label("demo:v1:client:aes-gcm"), 32));

        // Bước 2b: HKDF-Expand với nhãn xác thực khác.
        SecretKey hmac = hkdf.deriveKey(
                "HmacSHA256",
                HKDFParameterSpec.expandOnly(
                        prk, label("demo:v1:client:auth"), 32));

        System.out.println("PRK: " + prk.getAlgorithm());
        System.out.println("Encryption key: " + aes.getAlgorithm());
        System.out.println("Authentication key: " + hmac.getAlgorithm());
        System.out.println("Hoàn thành, không xuất raw key bytes");

        Arrays.fill(ikm, (byte) 0);
        Arrays.fill(salt, (byte) 0);
    }
}
~~~

Kết quả:

~~~text
PRK: HmacSHA256
Encryption key: AES
Authentication key: HmacSHA256
Hoàn thành, không xuất raw key bytes
~~~

**Vì sao `deriveKey("HmacSHA256", extractSpec)` cho PRK?** Kết quả extract là vật liệu khóa HMAC có độ dài bằng `HashLen`. Đặt algorithm name `"HmacSHA256"` cho đối tượng `SecretKey` giúp mô tả PRK ở ví dụ này; `HKDFParameterSpec.expandOnly(...)` nhận nó như một `SecretKey` PRK. Khi làm với HSM/non-extractable key, phải bảo đảm **provider hỗ trợ** đường đi không xuất khóa ra bộ nhớ và có thể dùng chính đối tượng PRK đó.

### Ba cách cấu hình khác nhau về đâu?

| Cấu hình | Thao tác thực hiện | Đầu vào chính | Đầu ra |
|---|---|---|---|
| `ofExtract()...extractOnly()` | Chỉ **Extract** | `IKM, salt` | PRK dài `HashLen` |
| `expandOnly(prk, info, L)` | Chỉ **Expand** | `PRK, info, L` | OKM dài `L` |
| `ofExtract()...thenExpand(info, L)` | **Extract rồi Expand** | `IKM, salt, info, L` | OKM dài `L` |

**Không bỏ extract tùy tiện** khi IKM chưa phải PRK hoặc chưa được giao thức xác định là khóa pseudorandom phù hợp. `expandOnly` dùng trực tiếp với `IKM` yếu/sai chuẩn có thể làm suy giảm đảm bảo an toàn.

## 8. Bộ kiểm thử chuẩn RFC 5869 A.1 cho HKDF-SHA256

Một demo dùng `SecureRandom` mỗi lần đều tạo key mới, nên không phù hợp để xác minh **đúng triển khai mật mã**. RFC 5869, Appendix A.1, đưa ra **test vector công khai**:

| Trường | Giá trị |
|---|---|
| Hash | SHA-256 |
| IKM | `0b` lặp lại **22 byte** |
| salt | `000102030405060708090a0b0c` |
| info | `f0f1f2f3f4f5f6f7f8f9` |
| L | `42 byte` |
| PRK | `077709362c2e32df0ddc3f0dc47bba6390b6c73bb50f9c3122ec844ad7c2b3e5` |
| OKM | `3cb25f25faacd57a90434f64d0362f2a2d2d0a90cf1a5a4c5db02d56ecc4c5bf34007208d5b887185865` |

Những chuỗi này là **dữ liệu kiểm thử công khai**, không phải bí mật production. Tạo tệp **`HKDFRfc5869Test.java`**:

~~~java
import java.security.spec.AlgorithmParameterSpec;
import java.util.Arrays;
import java.util.HexFormat;

import javax.crypto.KDF;
import javax.crypto.spec.HKDFParameterSpec;
import javax.crypto.spec.SecretKeySpec;

public class HKDFRfc5869Test {
    public static void main(String[] args) throws Exception {
        HexFormat hex = HexFormat.of();

        byte[] ikm = hex.parseHex("0b".repeat(22));
        byte[] salt = hex.parseHex("000102030405060708090a0b0c");
        byte[] info = hex.parseHex("f0f1f2f3f4f5f6f7f8f9");

        byte[] expectedPrk = hex.parseHex(
                "077709362c2e32df0ddc3f0dc47bba63"
              + "90b6c73bb50f9c3122ec844ad7c2b3e5");

        byte[] expectedOkm = hex.parseHex(
                "3cb25f25faacd57a90434f64d0362f2a"
              + "2d2d0a90cf1a5a4c5db02d56ecc4c5bf"
              + "34007208d5b887185865");

        KDF hkdf = KDF.getInstance("HKDF-SHA256");

        // 1. Extract-only → PRK.
        AlgorithmParameterSpec extract = HKDFParameterSpec.ofExtract()
                .addIKM(ikm).addSalt(salt).extractOnly();
        byte[] prk = hkdf.deriveData(extract);

        // 2. Expand-only từ PRK trên.
        AlgorithmParameterSpec expand = HKDFParameterSpec.expandOnly(
                new SecretKeySpec(prk, "HmacSHA256"), info, 42);
        byte[] okmFromSteps = hkdf.deriveData(expand);

        // 3. Extract-then-expand trong một lời gọi.
        AlgorithmParameterSpec combined = HKDFParameterSpec.ofExtract()
                .addIKM(ikm).addSalt(salt)
                .thenExpand(info, 42);
        byte[] okmCombined = hkdf.deriveData(combined);

        if (!Arrays.equals(expectedPrk, prk)) {
            throw new AssertionError("RFC 5869 PRK mismatch");
        }
        if (!Arrays.equals(expectedOkm, okmFromSteps)) {
            throw new AssertionError("RFC 5869 expand-only mismatch");
        }
        if (!Arrays.equals(expectedOkm, okmCombined)) {
            throw new AssertionError("RFC 5869 combined mismatch");
        }

        System.out.println("RFC 5869 A.1: PASS");
        System.out.println("PRK: 32 byte; OKM: 42 byte");

        // Các byte ở đây là public test vectors.
        Arrays.fill(prk, (byte) 0);
        Arrays.fill(okmFromSteps, (byte) 0);
        Arrays.fill(okmCombined, (byte) 0);
    }
}
~~~

Chạy trên JDK 24:

~~~shell
javac --enable-preview --release 24 HKDFRfc5869Test.java
java --enable-preview HKDFRfc5869Test
~~~

Chạy trên JDK 25+:

~~~shell
javac HKDFRfc5869Test.java
java HKDFRfc5869Test
~~~

Kết quả kỳ vọng:

~~~text
RFC 5869 A.1: PASS
PRK: 32 byte; OKM: 42 byte
~~~

**Ý nghĩa của phép thử:** Đã đối chiếu cả PRK và OKM, gồm hai đường gọi **hai bước** và **kết hợp**. Nếu test fail, kiểm tra nguyên văn input hex, số byte của `L`, tên hash và khả năng provider; không “sửa expected hex cho khớp implementation”.

## 9. `addIKM(...)` và `addSalt(...)` có thể gọi nhiều lần

Một số giao thức cần ghép những phần vật liệu khóa có nguồn khác nhau, ví dụ prefix/label cùng bí mật từ thiết bị bảo mật. `HKDFParameterSpec.Builder` hỗ trợ truyền phần input dưới dạng `byte[]` hoặc `SecretKey`:

~~~java
// Đoạn mã minh họa: đã có byte[] prefix, ikmPart, salt, info.
HKDFParameterSpec.ExtractThenExpand spec = HKDFParameterSpec.ofExtract()
        .addIKM(prefix)
        .addIKM(ikmPart)
        .addSalt(salt)
        .thenExpand(info, 32);
~~~

Javadoc mô tả các giá trị IKM được **xử lý theo thứ tự đã thêm** và triển khai nối chúng thành một đầu vào extract logic. Tương tự, có thể gọi `addSalt` nhiều lần. `byte[]` truyền vào builder được chuyển sang `SecretKeySpec` với dữ liệu được copy; các mảng rỗng bị bỏ qua.

Điều này hữu ích khi một phần IKM **không thể export** từ HSM và được biểu diễn dưới dạng `SecretKey`. Tuy nhiên, tính năng thực sự hoạt động hay không còn phụ thuộc vào **provider hỗ trợ khóa đó**; không có bảo đảm mọi HSM/provider đều thực hiện được từng cách ghép.

### Cẩn thận với ghép nhiều phần

`addIKM(partA).addIKM(partB)` theo quy tắc nối không thêm ký hiệu phân cách. Nếu hai cách tổ hợp khác nhau tạo cùng chuỗi byte, kết quả có thể giống nhau. Khi tự thiết kế giao thức, phải dùng **định dạng có cấu trúc/độ dài rõ ràng**, ví dụ length-prefix và domain separator, không nối các trường biến độ dài tùy tiện. Trong TLS/HPKE, hãy làm **đúng phép mã hóa và nhãn do chuẩn giao thức quy định** thay vì tự phỏng đoán.

**Không cần `addSalt` khi giao thức quy định salt bị bỏ qua**, nhưng đừng từ đó suy ra bỏ salt luôn tương đương an toàn với salt độc lập phù hợp RFC. Khi sử dụng salt rỗng, API chuẩn hóa cách xử lý theo hợp đồng RFC.

## 10. `info`: phân tách khóa theo vai trò và mục đích

Giả sử dùng cùng IKM và salt để tạo hai khóa 32 byte:

~~~java
// Phần này chạy trong phương thức đã có KDF hkdf và SecretKey prk:
byte[] clientInfo =
        "protocol:v1:client-to-server:aes-256-gcm"
        .getBytes(java.nio.charset.StandardCharsets.UTF_8);

byte[] serverInfo =
        "protocol:v1:server-to-client:aes-256-gcm"
        .getBytes(java.nio.charset.StandardCharsets.UTF_8);

SecretKey clientKey = hkdf.deriveKey("AES",
        HKDFParameterSpec.expandOnly(prk, clientInfo, 32));

SecretKey serverKey = hkdf.deriveKey("AES",
        HKDFParameterSpec.expandOnly(prk, serverInfo, 32));
~~~

Mỗi `info` cho một mục đích/hướng truyền riêng, nên với cùng PRK các khóa đầu ra được dẫn xuất theo các ngữ cảnh khác nhau.

| Ngữ cảnh | `info` ví dụ | Ý nghĩa |
|---|---|---|
| Chiều client → server | `protocol:v1:c2s:aes-gcm` | Phân tách khóa gửi client. |
| Chiều server → client | `protocol:v1:s2c:aes-gcm` | Phân tách khóa gửi server. |
| HMAC | `protocol:v1:auth:hmac-sha256` | Không dùng chung key AES để tính HMAC. |
| Phiên bản mới | `protocol:v2:...` | Tách khóa giữa các phiên bản khi thiết kế giao thức yêu cầu. |

**Hai phía cần dùng cùng phép mã hóa `info`**. Chỉ thay đổi chữ hoa/chữ thường, dấu phân cách hay bộ mã ký tự đã làm byte khác. Ưu tiên cấu trúc có version và charset/serialization cố định.

**Không dùng `info` thay salt.** Salt phục vụ giai đoạn **extract**, còn info phục vụ **expand**. Chúng có vai trò khác nhau. `info` cũng **không phải IV/nonce** và không bảo đảm an toàn nếu AES-GCM dùng trùng nonce.

## 11. Chọn thuật toán và độ dài đầu ra

Một số tên thuật toán HKDF được JDK cung cấp thông qua JCA:

| KDF algorithm | HMAC underlying | `HashLen` | Giới hạn `L` |
|---|---|---:|---:|
| `HKDF-SHA256` | HMAC-SHA256 | 32 byte | 8160 byte |
| `HKDF-SHA384` | HMAC-SHA384 | 48 byte | 12240 byte |
| `HKDF-SHA512` | HMAC-SHA512 | 64 byte | 16320 byte |

Không chọn SHA-512 chỉ vì “khóa đầu ra phải dài 512 bit”: **hash dùng để extract/expand** và **độ dài khóa đích** là hai tham số độc lập. Ví dụ `HKDF-SHA256` vẫn dẫn xuất được 32 byte AES-256 hoặc 16 byte AES-128.

**Khi chọn L:** Phải phù hợp với thuật toán đích. AES thường cần 16/24/32 byte; HMAC-SHA256 có thể dùng khóa 32 byte theo giao thức cụ thể. `deriveKey("AES", ...)` đặt tên thuật toán trên `SecretKey`, không tự thay đổi `L`. Nếu bạn yêu cầu `L=31` cho AES, provider có thể tạo key object nhưng khi dùng với `Cipher` sẽ bị từ chối vì không phải độ dài AES hợp lệ.

### Cách API xử lý lỗi độ dài

- `L <= 0`: các factory/builders HKDF ném `IllegalArgumentException` cho độ dài không hợp lệ.
- `L > 255 × HashLen`: HKDF implementation phải từ chối (thường trong quá trình derivation) theo quy tắc RFC.
- `expandOnly(prk, ...)` với PRK quá ngắn, tức ít hơn `HashLen`: không được chấp nhận bởi HKDF implementation.
- `info == null`: API xử lý tương đương thông tin ngữ cảnh rỗng, nhưng nên dùng `byte[]` rõ ràng khi giao thức yêu cầu domain separation.

Đừng dựa vào một loại exception cho **mọi** lỗi cấu hình: lỗi có thể phát sinh ngay khi tạo spec hoặc khi `KDF.deriveKey/deriveData` gọi xuống provider.

## 12. `deriveKey` và `deriveData`: lựa chọn bảo mật

### Khi nào dùng `deriveKey`?

~~~java
SecretKey aes = KDF.getInstance("HKDF-SHA256")
        .deriveKey("AES",
                HKDFParameterSpec.ofExtract()
                        .addIKM(ikm)
                        .addSalt(salt)
                        .thenExpand(info, 32));
~~~

Ưu tiên `SecretKey` khi đầu ra được dùng trực tiếp bởi `Cipher`/`Mac`/một provider. Nó cho phép giữ logic gần đối tượng khóa; trên một số provider, vật liệu khóa có thể không có dạng byte dễ xuất.

**Nhưng đừng hiểu lầm:** `SecretKey` tự nó **không bảo đảm khóa luôn nằm trong HSM**, không bảo đảm zeroization, và cũng không tự sinh IV/nonce. Đó là thuộc tính của provider, key type và thiết kế ứng dụng.

### Khi nào dùng `deriveData`?

~~~java
byte[] okm = KDF.getInstance("HKDF-SHA256")
        .deriveData(
                HKDFParameterSpec.ofExtract()
                        .addIKM(ikm)
                        .addSalt(salt)
                        .thenExpand(info, 32));
~~~

`deriveData` phù hợp khi cần một byte array theo yêu cầu cụ thể, hoặc kiểm thử với RFC vectors. Tuy nhiên, **raw key bytes trở thành trách nhiệm bảo vệ của ứng dụng**: hạn chế copy, không ghi log, không dùng `String` để chứa bí mật, hạn chế thời gian giữ trong bộ nhớ và xóa buffer có thể xóa khi hết dùng. Thực tế JVM không hứa xóa mọi bản sao trong bộ nhớ chỉ bằng `Arrays.fill`.

**Không xuất khóa chỉ để debug.** In `HexFormat.of().formatHex(okm)` có thể tiện cho bài kiểm thử với vector công khai, nhưng tuyệt đối không dùng cho IKM/PRK/OKM production.

## 13. Bảo mật khi áp dụng HKDF trong sản phẩm

### 13.1. IKM phải đủ mạnh

HKDF không thể nâng mật khẩu yếu thành bí mật có entropy cao. Những nguồn IKM thích hợp hơn gồm:

- Một bí mật chung từ **KeyAgreement/KEM** được giao thức xác thực và quy định rõ cách dùng.
- Một khóa ngẫu nhiên sinh bởi `SecureRandom`/HSM có entropy phù hợp.
- Một secret được cung cấp bởi hệ thống quản lý khóa tin cậy theo hợp đồng giao thức.

Đừng tự thiết kế giao thức trao đổi khóa dựa trên HKDF đơn lẻ. HKDF **không tự tạo tính bí mật giữa hai phía** và **không xác thực peer**.

### 13.2. Salt nên độc lập theo thiết kế

RFC 5869 cho phép bỏ salt nhưng **khuyến nghị dùng salt nếu có thể**. Salt có thể công khai, nhưng không nên lấy từ những nguồn không phù hợp hoặc để kẻ tấn công tự ý điều khiển ngoài điều kiện giao thức đã phân tích.

- Nếu hai phía cần dẫn xuất cùng khóa, họ phải dùng **cùng salt**.
- Nếu ứng dụng cần tái tạo key sau khi khởi động lại, lưu salt/metadata theo cơ chế phù hợp mà **không tiết lộ IKM**.
- Dùng một salt cố định trong một giao thức có thể có ý nghĩa khi tiêu chuẩn quy định, nhưng không áp dụng nó làm mặc định cho mọi ứng dụng.

### 13.3. Info phải được mã hóa rõ

`"client:aes"` và `"server:aes"` chỉ là các nhãn demo. Trong giao thức có nhiều trường độ dài biến thiên, hãy mã hóa bằng length-prefix/định dạng chuẩn để tránh mơ hồ. Nếu giao thức đã có HKDF-labeled expand cụ thể (ví dụ TLS 1.3/HPKE), **phải sử dụng đúng định dạng được đặc tả**.

### 13.4. Không dùng cùng khóa cho mọi thao tác

Dùng `info` riêng cho các vai trò **encryption, authentication, client/server direction, phiên bản** và — nếu có yêu cầu bảo mật — session context. Nếu dùng lại cùng PRK, `info` phải khác theo mục đích; cùng PRK, info và L sẽ cho **cùng OKM**, không phải một khóa mới ngẫu nhiên.

### 13.5. Không gán nhãn “post-quantum secure” chỉ vì dùng HKDF

Key Derivation Function API là **nền tảng** để dẫn xuất vật liệu khóa trong các thiết kế như HPKE và những giao thức kết hợp khóa cổ điển/hậu lượng tử. **HKDF không phải một KEM hay chữ ký hậu lượng tử**. Độ an toàn trước tấn công lượng tử phụ thuộc thuật toán trao đổi khóa/KEM, xác thực, tham số và toàn bộ giao thức. Khi tích hợp ML-KEM hoặc hybrid key exchange, làm theo tiêu chuẩn/tài liệu tương ứng thay vì chỉ ghép byte tùy ý.

## 14. Provider của JCA và tính tương thích

`KDF` là một engine trong JCA, tương tự `Cipher`/`Mac` ở chỗ có thể có nhiều provider. Một số nguyên tắc:

1. `KDF.getInstance("HKDF-SHA256")` cần ít nhất một provider đăng ký algorithm này.
2. Nếu không chỉ rõ provider, **provider selection có thể được trì hoãn** đến khi gọi `deriveKey`/`deriveData`, giúp hỗ trợ những input keys gắn với provider/hardware khác nhau.
3. Đừng gọi `getProviderName()` trước khi derive nếu bạn đang dựa vào provider selection linh hoạt; việc đó có thể **chốt provider sớm** và khiến provider đã chọn không sử dụng được IKM từ HSM.
4. `KDF` **không mặc nhiên thread-safe**. Mỗi thread/request có thể lấy instance riêng hoặc dùng đồng bộ theo tài liệu implementation.
5. `HKDFParameterSpec.Builder` **không thread-safe**; tạo builder cục bộ cho mỗi phép derivation.
6. `SecretKey` không xuất được (`getEncoded() == null`) có thể là tình huống hợp lệ, nhưng chỉ chạy được nếu provider KDF thực sự hỗ trợ loại key đó. Không ép export key từ HSM chỉ để phù hợp ví dụ byte[].

**Khi triển khai lâu dài:** Xác định JDK distribution, provider list, FIPS mode (nếu áp dụng), key store/HSM và các thuật toán có sẵn ở môi trường staging. Không giả định cùng một provider tồn tại trên mọi môi trường hoặc thiết bị.

## 15. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| `cannot find symbol: class KDF` trên Java 23 | Engine này chưa có ở mức API trong bản đó | Dùng JDK 24 preview hoặc JDK 25+ chuẩn. |
| `KDF is a preview API` khi biên dịch JDK 24 | Thiếu cờ preview | `javac --enable-preview --release 24` và `java --enable-preview`. |
| Chương trình Java 24 compile được nhưng chạy báo preview disabled | Chỉ bật ở compiler mà quên runtime | Thêm `--enable-preview` khi chạy đúng JDK 24. |
| `NoSuchAlgorithmException: HKDF-SHA256` | JDK/provider không hỗ trợ thuật toán hoặc environment cấu hình khác | Kiểm tra `java --version`, security providers, đúng tên algorithm. |
| `IllegalArgumentException` với `thenExpand(..., 0)` | `L` phải lớn hơn 0 | Chọn độ dài khóa đích tính bằng **byte**. |
| Derivation bị từ chối do L quá lớn | Vượt `255 × HashLen` | Giảm L và theo RFC. |
| `expandOnly` không chấp nhận PRK | PRK thiếu/sai kiểu/sai độ dài hoặc provider không hỗ trợ | Lấy PRK từ `extractOnly()` cùng hash, kiểm tra provider. |
| AES key dùng với `Cipher` bị `InvalidKeyException` | Yêu cầu L không hợp lệ cho AES hoặc policy provider khác | Sử dụng 16/24/32 byte theo trường hợp. |
| Hai phía dẫn xuất ra key khác nhau | Khác IKM, salt, info, hash, L hoặc thứ tự ghép IKM | Chuẩn hóa byte-level encoding, dùng RFC vector, so metadata không bí mật. |
| Hai mục đích nhận cùng key | Dùng lại `PRK + info + L` cho cả hai mục đích | Dùng info riêng có domain separation, không reuse khóa. |
| Đang dùng `deriveData` và xuất raw key vào log | Thiết kế logging không an toàn | Không ghi IKM/PRK/OKM; chỉ ghi thuật toán, độ dài, trạng thái. |
| Cho mật khẩu trực tiếp vào `addIKM` | Nhầm HKDF với password-hardening KDF | Dùng Argon2id/scrypt/PBKDF2 theo policy trước; thiết kế KDF phù hợp. |
| `getProviderName()` làm mã dùng HSM không hoạt động | Provider bị chọn sớm | Chỉ hỏi provider sau derivation nếu phụ thuộc delayed selection. |
| Reuse một `KDF` giữa nhiều virtual threads có lỗi | KDF không bảo đảm thread-safe | Dùng instance riêng hoặc đồng bộ theo provider docs. |
| JDK 25 vẫn dùng `--enable-preview` vì KDF | Sao chép hướng dẫn JDK 24 | Bỏ cờ nếu chỉ dùng KDF trên JDK 25+. |

## 16. Bộ kiểm thử trước khi phát hành

Một bộ test nên bao gồm cả **tính đúng thuật toán** lẫn **tính đúng giao thức**:

| Test | Kết quả kỳ vọng |
|---|---|
| RFC 5869 A.1, Extract | PRK bằng vector chuẩn 32 byte |
| RFC 5869 A.1, Expand | OKM bằng vector chuẩn 42 byte |
| RFC 5869 A.1, Combined | OKM trùng với hai bước |
| IKM/salt/info/L giống hệt | OKM xác định và lặp lại được |
| Thay `info` (giữ các input khác) | OKM dự kiến thay đổi; kiểm thử bằng ca đã định nghĩa |
| Thay `salt` | PRK và OKM dự kiến thay đổi |
| Đầu ra `L=16`/`32` | Đúng số **byte**, hợp lệ cho AES-128/AES-256 |
| `L=0` hoặc `L > 8160` với SHA-256 | Từ chối cấu hình/derivation |
| Expand với PRK quá ngắn | Bị từ chối |
| Khóa từ HSM (nếu sản phẩm dùng) | Provider KDF xử lý thành công mà không cần xuất raw key |
| Chạy JDK 24 | Biên dịch/chạy có preview flags |
| Chạy JDK 25+ | Không cần preview cho riêng KDF |

**Đừng kết luận “bảo mật đã được kiểm chứng” chỉ vì RFC vector khớp.** Test vector chứng minh một số tính toán; thiết kế bảo mật còn phụ thuộc entropy nguồn, thỏa thuận khóa, chống tấn công phát lại, quản lý key lifetime, nonce, phân quyền và giao thức. Với hệ thống nhạy cảm, cần review độc lập về threat model.

## 17. Bài tập thực hành

1. **Phân tích thành phần:** Với `HKDF-SHA256`, giải thích IKM, salt, PRK, info, OKM và vì sao PRK dài 32 byte dù L có thể là 42 byte.
2. **Đổi chiều xử lý:** Từ `HKDFQuickstart`, sửa thành `extractOnly` rồi `expandOnly`. Chứng minh OKM giống `thenExpand` với cùng tham số bằng `deriveData` trong test.
3. **Thử RFC vector:** Chạy `HKDFRfc5869Test`; sau đó cố ý đổi một byte của info để thấy phép so sánh expected OKM thất bại.
4. **Độ dài:** Dùng `L=16, 24, 32` và giải thích các khóa AES tương ứng. Thử `L=0` và `L=8161` với HKDF-SHA256 trong môi trường test, quan sát nơi phát sinh exception.
5. **Tách vai trò:** Dùng một PRK để dẫn xuất `client-to-server`, `server-to-client` và `auth` với ba nhãn `info` khác nhau. Đặt quy tắc mã hóa label rõ ràng.
6. **Nhiều IKM:** Dùng `addIKM(partA).addIKM(partB)`; so với `addIKM(concat(partA, partB))` khi hai phần được ghép byte chính xác. Giải thích rủi ro nếu không mã hóa độ dài.
7. **Salt:** So sánh việc bỏ `addSalt` với truyền salt khác nhau, và nêu vì sao không nên bỏ salt ngoài trường hợp giao thức quy định.
8. **deriveKey hay deriveData:** Nêu lý do ưu tiên `SecretKey` trong production và lý do `byte[]` phù hợp khi đối chiếu test vectors.
9. **JDK/version:** Viết lệnh biên dịch JDK 24 với preview và JDK 25+ không preview; giải thích JEP 478 khác JEP 510 ở trạng thái chuẩn hóa.
10. **Thiết kế mật mã:** Một ứng dụng đang đưa mật khẩu 6 ký tự trực tiếp vào HKDF. Hãy mô tả vấn đề và đề xuất password-hardening KDF phù hợp, không khẳng định HKDF tự tạo entropy.
11. **HSM/provider:** Giải thích tại sao cần giữ `SecretKey` không extractable và tại sao không nên chọn provider sớm khi dùng delayed provider selection.
12. **Threat model:** Trong hệ thống trao đổi khóa có ML-KEM, chỉ dùng HKDF có đủ để bảo đảm an toàn hậu lượng tử không? Trình bày vai trò của KEM, KDF, xác thực và toàn bộ giao thức.

**Tiêu chí hoàn thành:** Bạn viết được **hai biến thể cấu hình HKDF** (kết hợp và hai bước), hiểu đúng từng byte input, vượt qua RFC 5869 A.1 và giải thích được cả tình trạng **preview trên Java 24** lẫn **chuẩn từ Java 25**, đồng thời xử lý khóa theo nguyên tắc an toàn.

## 18. Tài liệu tham khảo chính thức

1. OpenJDK, [JEP 478: Key Derivation Function API (Preview)](https://openjdk.org/jeps/478) — KDF API xuất hiện dạng preview trong JDK 24.
2. OpenJDK, [JEP 510: Key Derivation Function API](https://openjdk.org/jeps/510) — chuẩn hóa trong JDK 25, không thay đổi API chính từ preview.
3. Oracle, [`KDF` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/javax/crypto/KDF.html) — `getInstance`, `deriveKey`, `deriveData` và delayed provider selection.
4. Oracle, [`HKDFParameterSpec` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/javax/crypto/spec/HKDFParameterSpec.html) — `ofExtract`, `expandOnly` và ba kiểu cấu hình.
5. Oracle, [`HKDFParameterSpec.Builder` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/javax/crypto/spec/HKDFParameterSpec.Builder.html) — `addIKM`, `addSalt`, `extractOnly`, `thenExpand`.
6. Oracle, [JCA Reference Guide — JDK 24](https://docs.oracle.com/en/java/javase/24/security/java-cryptography-architecture-jca-reference-guide.html) — hướng dẫn sử dụng provider/KDF và derive key.
7. Oracle, [`HKDFParameterSpec` — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/spec/HKDFParameterSpec.html) — API đã chuẩn hóa, vẫn hỗ trợ cùng các factory.
8. Oracle, [`KDF` — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/javax/crypto/KDF.html) — API hiện hành, provider selection và thread-safety.
9. Oracle, [`HKDFParameterSpec` — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/javax/crypto/spec/HKDFParameterSpec.html) — xác nhận ba loại tham số vẫn dùng được.
10. IETF/RFC Editor, [RFC 5869: HMAC-based Extract-and-Expand Key Derivation Function](https://www.rfc-editor.org/rfc/rfc5869) — mô tả phép toán, giới hạn L, nguyên tắc salt/info và **Appendix A.1 test vector**.
11. Inside Java, [JDK 25 Security Enhancements](https://inside.java/2025/09/24/jdk25-security-enhancements/) — KDF API JEP 510 đã final, không đổi so với bản preview JDK 24.

> **Ghi nhớ:** `HKDFParameterSpec.ofExtract().addIKM(ikm).addSalt(salt).thenExpand(info, L)` là cách tạo khóa gọn; `extractOnly()` rồi `expandOnly(prk, info, L)` cho phép phân tách nhiều khóa theo mục đích. **L luôn tính bằng byte.** HKDF yêu cầu nguồn IKM mạnh và thiết kế giao thức đúng; không thay thế password KDF, không được tự nhận là post-quantum KEM. **Java 24: preview; Java 25+: chuẩn hóa.**
