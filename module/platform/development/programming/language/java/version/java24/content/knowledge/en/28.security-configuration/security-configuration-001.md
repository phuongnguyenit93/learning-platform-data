# Chia sẻ cấu hình java.security bằng chỉ thị include

> **Chương:** Cấu hình bảo mật JDK 24 · **Module:** `JAVA_VERSION_JAVA24` · **Cập nhật:** 29/11/2026.  
> Bài học trình bày **chỉ thị `include` trong các tệp security properties của JDK**, được hỗ trợ từ **Java 24 (JDK-8319332)** và vẫn có trên JDK 25–27. Trọng tâm là cách chia sẻ cấu hình giữa nhiều bản JDK, quản lý profile theo môi trường, hiểu quy tắc ghi đè, kiểm tra hiệu lực và ngăn cấu hình trung tâm trở thành đường làm suy yếu bảo mật. Đây là cơ chế đang áp dụng, **không phải hướng dẫn sử dụng `java.policy`/Security Manager lỗi thời**.

## 1. Cơ chế mới từ Java 24 giải quyết vấn đề nào?

Mỗi bản JDK thường có tệp cấu hình bảo mật chính:

```text
$JAVA_HOME/conf/security/java.security
```

Tệp này định nghĩa nhiều **Java security properties**: thứ tự security providers, các thuật toán TLS/chứng thư bị hạn chế, cấu hình key/trust manager mặc định, một phần cơ chế `SecureRandom` và các chính sách mật mã khác. Trong nhiều doanh nghiệp, việc cập nhật **cùng một yêu cầu bảo mật** cho hàng chục bản JDK, nhiều image/container và nhiều môi trường là việc dễ dẫn tới cấu hình lệch nhau (*configuration drift*).

Từ JDK 24, **một tệp security properties có thể chèn nội dung của tệp khác ngay tại dòng `include`**. Tính năng này được ghi trong release notes dưới mã **JDK-8319332 — Support for Including Security Properties Files**, không phải Java language feature/JEP độc lập.

```properties
# Tệp java.security hoặc tệp security properties bổ sung:
include /opt/org-java-security/profiles/baseline.security
```

Điều đó tương đương với việc viết **tất cả thuộc tính** của `baseline.security` trực tiếp vào **đúng vị trí xuất hiện của dòng `include`**. Một tệp được include lại có thể include thêm tệp khác, miễn không tạo vòng lặp.

```mermaid
flowchart LR
    A["JDK A: java.security"] --> C["Include cấu hình chung"]
    B["JDK B: java.security"] --> C
    C --> D["baseline.security"]
    C --> E["profile-prod.security"]
    C --> F["profile-dev.security"]
    D --> G["Security properties effective map"]
    E --> G
    F --> G
```

**Giá trị chính** là tái sử dụng **cấu hình**, không phải biến `java.security` thành một kho chứa secrets, tạo sandbox, hay tự động đồng bộ nội dung file mà không cần restart.

Nguồn: [Oracle JDK 24 Release Notes — JDK-8319332](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html), [Oracle Security Developer's Guide JDK 27 — The Security Properties File](https://docs.oracle.com/en/java/javase/27/security/security-properties-file.html).

## 2. Phân biệt ba loại cấu hình thường bị nhầm

| Loại | Ví dụ | Mục đích | Liên quan `include` |
| --- | --- | --- | --- |
| **Security property** | `jdk.tls.disabledAlgorithms`, `jdk.certpath.disabledAlgorithms`, `security.provider.1` | Điều khiển các phần của JCA, JSSE, PKIX… | **Có** — được nạp qua `java.security` và file include |
| **System property** | `java.home`, `java.security.properties`, `securityProfile`, `javax.net.ssl.trustStore` | Tham số của JVM/ứng dụng, thường đặt với `-D` | Một số được dùng **thay biến trong đường dẫn include**; không tự trở thành security property |
| **Java launcher/VM option** | `--enable-native-access`, `-Xmx`, `--enable-preview` | Điều khiển hành vi chạy JVM | **Không** được cấu hình bằng cách đặt tùy ý trong `java.security` |
| **Security Manager policy cũ** | `java.policy`, `FilePermission`/`Policy` grants | Sandbox trước đây dựa vào `SecurityManager` | **Không** — Security Manager bị vô hiệu hóa vĩnh viễn từ JDK 24 |

Một property được đặt trong security file không tự được truy cập bằng `System.getProperty`:

```java
import java.security.Security;

String tlsDisabled = Security.getProperty("jdk.tls.disabledAlgorithms");
String home = System.getProperty("java.home");
```

Ngược lại, `-DsecurityProfile=prod` là một **system property** do người triển khai cung cấp, được dùng để mở rộng placeholder trong dòng include. Nó không phải quyền JVM hay thuật toán mới.

### 2.1. Chỉ thị không phải property tên `include`

Từ JDK 24:

```properties
# ĐÚNG: dòng chỉ thị riêng
include /opt/org-java-security/baseline.security

# SAI: đừng coi include là property nghiệp vụ
include=someValue
```

Tên **`include` được dành riêng** cho cú pháp chèn file. Gọi `Security.getProperty("include")` hoặc `Security.setProperty("include", "...")` sẽ ném **`IllegalArgumentException`** từ JDK 24.

Nếu phần mềm trước đây tự lưu một security property tên `include`, phải **đổi tên** trước khi nâng cấp; đây là thay đổi tương thích thực, không phải chỉ dẫn thẩm mỹ. Các property ứng dụng khác như `demo.security.profile` vẫn có thể dùng để kiểm thử parser nhưng **không tự được JDK hiểu là chính sách bảo mật**.

Nguồn: [Oracle JDK 24 Release Notes](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html), [Inside Java — Security Properties Files Inclusion](https://inside.java/2024/12/10/quality-heads-up/).

## 3. Cú pháp include và vị trí hợp lệ

Cú pháp cơ bản:

```text
include <đường-dẫn-tệp>
```

Đường dẫn phải trỏ tới **tệp có thể đọc trên filesystem**. Có thể đặt trong:

- **Tệp master** `$JAVA_HOME/conf/security/java.security` của một JDK.
- Một tệp security properties **bổ sung qua `-Djava.security.properties`**.
- Một tệp security properties **đã được include**, để xây chuỗi nhiều tầng.

Ví dụ:

```properties
# Linux/macOS
include /opt/org-java-security/baseline.security

# File nằm cạnh file chứa chỉ thị này
include local-overrides.security

# File nằm trong thư mục con tính từ file chứa chỉ thị
include profiles/profile-prod.security

# Placeholder là system property của JVM
include ${java.home}${/}conf${/}security${/}extra.security
```

**Chú ý:** Trong ví dụ tài liệu chính thức, `${/}` là ký hiệu đặc biệt tương đương `${file.separator}`. Nó cho phép viết đường dẫn theo OS. `${java.home}` là **system property** trỏ tới runtime JDK đang dùng; không phải biến môi trường shell cùng tên.

### 3.1. Đường dẫn tương đối lấy base ở đâu?

Một dòng:

```properties
include profiles/site.security
```

được phân giải theo **thư mục chứa chính tệp có dòng include đó**, **không theo current working directory** của ứng dụng, cũng không mặc nhiên theo `$JAVA_HOME`.

Giả sử:

```text
/opt/jdk-security-demo/
    entry.security
    profiles/
        profile-prod.security
        common.security
```

Nếu `entry.security` chứa `include profiles/profile-prod.security`, JVM tìm file:

```text
/opt/jdk-security-demo/profiles/profile-prod.security
```

Nếu `profile-prod.security` chứa `include common.security`, file tiếp theo được tìm tại:

```text
/opt/jdk-security-demo/profiles/common.security
```

Việc nạp một file ở cấp thứ hai **không làm reset đường dẫn tương đối về file gốc**. Điều này quan trọng khi xây các shared configuration bundles.

**Ngoại lệ quan trọng:** Nếu file chứa include được đọc từ một **URL stream** (ví dụ file security properties bổ sung được lấy qua `https://...`), **không được dùng relative include** trong file đó. Để có behavior xác định và an toàn, ưu tiên **tệp local có nguồn tin cậy**.

### 3.2. Windows và đường dẫn chứa backslash

Các cú pháp Windows được tài liệu Oracle hỗ trợ:

```properties
# Viết dấu backslash kép:
include C:\\Java\\jdk-27\\conf\\security\\extra.security

# Hoặc dấu slash thông thường (dễ đọc và ít vấn đề escape):
include C:/Program Files/Java/jdk-27/conf/security/extra.security

# UNC file path (cần kiểm soát trust và quyền truy cập):
include \\\\ServerName\\Share\\profile.security
```

Đối với Linux/macOS, dùng slash `/`. **Không** dùng `include file:///...` hoặc `include https://...`: các **URL paths không được chấp nhận** trong chính chỉ thị include, dù `java.security.properties` là tùy chọn hệ thống có cú pháp URL trong phần tài liệu riêng.

Nên tránh dựa vào file nằm trên SMB/NFS share không được harden: một vấn đề mạng hoặc thay đổi quyền có thể khiến ứng dụng không khởi động/không khởi tạo security subsystem.

Nguồn: [Oracle JDK 24 — Including a Security Properties File](https://docs.oracle.com/en/java/javase/24/security/security-properties-file.html), [Oracle JDK 27 — Including a Security Properties File](https://docs.oracle.com/en/java/javase/27/security/security-properties-file.html).

## 4. Thứ tự khai báo quyết định giá trị cuối cùng

**Include được xử lý ngay khi parser gặp dòng đó**, như thể nội dung file được chèn tại chỗ. Nếu **cùng tên property xuất hiện nhiều lần**, định nghĩa xử lý **sau** sẽ ghi đè định nghĩa trước.

### 4.1. Ví dụ “trước include — trong include — sau include”

`entry.security`:

```properties
demo.security.order=from-entry-before
demo.security.final=from-entry-before

include profiles/team.security

demo.security.final=from-entry-after
```

`profiles/team.security`:

```properties
demo.security.order=from-included-file
demo.security.final=from-included-file
demo.security.team=platform
```

Kết quả sau khi nạp:

| Property | Giá trị cuối | Lý do |
| --- | --- | --- |
| `demo.security.order` | `from-included-file` | Property trong file include đứng **sau** định nghĩa gốc |
| `demo.security.final` | `from-entry-after` | File gốc định nghĩa **sau include** |
| `demo.security.team` | `platform` | Chỉ có trong file include |

Các property `demo.security.*` chỉ dùng để **quan sát quy tắc**, không phải khóa cấu hình JDK có tác dụng tự động tới TLS/crypto.

### 4.2. Bốn quy tắc thứ tự

1. File include được parse **ngay tại vị trí khai báo**, không phải nạp hết tất cả include sau cùng.
2. Định nghĩa sau **ghi đè** định nghĩa trước nếu trùng tên.
3. Một chỉ thị `include` **không thể bị vô hiệu hóa** bằng cách đặt một property `include` có cùng tên; các chỉ thị luôn được xử lý.
4. Một file có thể include nhiều file, theo thứ tự, kể cả nhiều tầng. **Không được có vòng lặp include**.

```mermaid
flowchart TD
    A["Master/entry.security"] --> B["Property A=1"]
    B --> C["include common.security"]
    C --> D["common: A=2; B=3"]
    D --> E["Master/entry: A=4"]
    E --> F["Effective: A=4; B=3"]
```

### 4.3. Điều rất nguy hiểm với chính sách thuật toán

Ví dụ `jdk.tls.disabledAlgorithms`, `jdk.certpath.disabledAlgorithms` hoặc các property giới hạn thuật toán có **giá trị là một chuỗi chính sách tổng hợp**. Include **không tự ghép các danh sách bằng dấu phẩy**. Nếu profile mới đặt lại `jdk.tls.disabledAlgorithms` bằng một danh sách ngắn, nó có thể **thay thế cả giá trị bảo vệ mặc định** do vendor/JDK cung cấp và vô tình cho phép thuật toán yếu.

**Không dùng đoạn ví dụ tối giản như dưới đây làm cấu hình production:**

```properties
# VÍ DỤ PHẢN DIỆN: rất nguy hiểm nếu thay toàn bộ giá trị vendor.
jdk.tls.disabledAlgorithms=SSLv3
```

Thay vì thế, khi buộc điều chỉnh, cần **lấy đầy đủ giá trị mặc định của đúng JDK/vendor/update**, bổ sung chính sách theo quy tắc chính thức, kiểm tra TLS/PKIX end-to-end và review sau mỗi JDK update. Một bản JDK mới có thể thêm ràng buộc thuật toán; profile cũ ghi đè sau master có thể **làm mất cải tiến bảo mật đó**. Với môi trường không cần thay đổi, **để nguyên default vendor là ưu tiên**.

Các property `security.provider.n` cũng cần cẩn trọng: ghi đè một slot provider không giống “đăng ký bổ sung không ảnh hưởng gì”; thứ tự JCA provider có thể đổi kết quả `getInstance` và làm hỏng tương thích hoặc tính tuân thủ.

## 5. Thực hành tái hiện được mà không chỉnh tệp master JDK

Có thể thử tính năng trên một **JDK 24+** và một thư mục cấu hình thử nghiệm riêng. Để tránh sửa `$JAVA_HOME/conf/security/java.security` trên máy đang dùng, lựa chọn **append** một tệp bổ sung bằng `-Djava.security.properties`.

### 5.1. Cấu trúc tệp mẫu

```text
/opt/jdk-security-demo/
    entry.security
    profiles/
        profile-.security         # Bridge: fallback khi chưa đặt biến
        profile-prod.security
        profile-dev.security
```

Nội dung `entry.security`:

```properties
# Các khóa demo.* chỉ dùng để quan sát parser.
demo.security.entry=loaded

# Đặt bằng -DsecurityProfile=dev/prod, hoặc rỗng nếu không khai báo:
include profiles/profile-${securityProfile}.security

demo.security.post=loaded-after-include
```

Nội dung `profiles/profile-.security` — **bridge file**:

```properties
include profile-prod.security
```

Nội dung `profiles/profile-prod.security`:

```properties
demo.security.profile=prod
demo.security.owner=platform
```

Nội dung `profiles/profile-dev.security`:

```properties
demo.security.profile=dev
demo.security.owner=developers
```

Vì `securityProfile` là system property:

- **Không đặt** `-DsecurityProfile`: placeholder trở thành chuỗi rỗng, JVM đọc `profile-.security`, rồi include `profile-prod.security`.
- Đặt **`-DsecurityProfile=dev`**: đọc `profile-dev.security` trực tiếp.
- Đặt **`-DsecurityProfile=prod`**: đọc `profile-prod.security` trực tiếp.
- Đặt **`-DsecurityProfile=typo`**: đường dẫn `profile-typo.security` không tồn tại, dẫn đến **lỗi** thay vì lặng lẽ chọn một profile bất kỳ.

Tất cả các tệp trên là **file thử nghiệm phải được người học chuẩn bị** ở thư mục họ có quyền. Không có file demo nào được JDK tự tạo.

### 5.2. Mã Java đọc effective properties

Tạo `SecurityProfileProbe.java`:

```java
import java.security.Security;
import java.security.Provider;

public final class SecurityProfileProbe {
    public static void main(String[] args) {
        printProperty("demo.security.entry");
        printProperty("demo.security.profile");
        printProperty("demo.security.owner");
        printProperty("demo.security.post");

        System.out.println("Number of security providers: "
                + Security.getProviders().length);

        // "include" không còn là tên security property hợp lệ từ JDK 24.
        try {
            Security.getProperty("include");
            throw new AssertionError("include phải là tên dành riêng");
        } catch (IllegalArgumentException expected) {
            System.out.println("Reserved security key: include");
        }
    }

    private static void printProperty(String name) {
        System.out.println(name + " = " + Security.getProperty(name));
    }
}
```

```bash
javac SecurityProfileProbe.java

# Chỉ định đường dẫn tuyệt đối local tới entry.security.
java -Djava.security.properties=/opt/jdk-security-demo/entry.security \
     SecurityProfileProbe

java -Djava.security.properties=/opt/jdk-security-demo/entry.security \
     -DsecurityProfile=dev \
     SecurityProfileProbe
```

Kỳ vọng: lần đầu in `demo.security.profile = prod`, lần thứ hai `demo.security.profile = dev`. Với thử nghiệm này, các thuộc tính `demo.security.*` **không làm thay đổi độ an toàn của JDK**, chỉ chứng minh include và profile selection.

**Trước khi dùng trên Windows**: thay đường dẫn local bằng đường dẫn absolute phù hợp, ví dụ `C:/jdk-security-demo/entry.security`, dùng một lệnh PowerShell một dòng và kiểm tra quyền đọc. **Không** dùng literal `/opt/...` trên Windows.

### 5.3. Vì sao ví dụ dùng append thay vì override toàn bộ master?

Java cho phép hai cách chỉ định file bổ sung:

```text
# Dùng MỘT dấu "=" sau java.security.properties: nạp master rồi
# áp thêm các property từ file bên ngoài.
-Djava.security.properties=/opt/jdk-security-demo/entry.security

# Dùng HAI dấu "=" liên tiếp: dùng file đó thay master.
-Djava.security.properties==/opt/jdk-security-demo/entry.security
```

Cách **append** thích hợp cho phần lớn việc quản lý profile vì **giữ các property có sẵn** mà file bổ sung không đề cập. Tuy nhiên **các property trùng tên trong file bổ sung vẫn có thể ghi đè giá trị master**, nên append không có nghĩa “chỉ bổ sung và không thể làm yếu bảo mật”.

Cách **override bằng hai dấu bằng** **thay thế toàn bộ master security properties file**. Nếu tệp mới chỉ có vài dòng demo mà thiếu các cấu hình `security.provider.n`, TLS/PKIX, `SecureRandom` và security algorithms, ứng dụng có thể hỏng hoặc chạy với profile khác hẳn dự kiến. **Không dùng override toàn bộ làm đường tắt triển khai**. Chỉ dùng khi đơn vị vận hành thực sự quản lý đầy đủ cấu hình đã được kiểm thử.

Nguồn: [Oracle JDK 27 — Specifying an Alternative Security Properties File](https://docs.oracle.com/en/java/javase/27/security/security-properties-file.html).

## 6. System property expansion và những điều dễ hiểu sai

Các đường dẫn include có thể chứa dạng:

```properties
include ${java.home}${/}conf${/}security${/}org-extra.security
include /opt/org-java-security/profile-${deploymentProfile}.security
```

Các placeholder được mở rộng từ **Java system properties** (những property `System.getProperty` xem được), không phải từ `Security.getProperty` và **không phải cú pháp đọc environment variables trực tiếp**.

| Dạng | Ý nghĩa | Rủi ro |
| --- | --- | --- |
| `${java.home}` | Thư mục runtime của JVM hiện tại | JDK được chọn khác có đường dẫn khác |
| `${file.separator}` hoặc `${/}` | Dấu phân cách path của hệ điều hành | Không đủ để biến URL include thành file path |
| `${securityProfile}` | Giá trị do người quản lý đặt bằng `-DsecurityProfile=...` | Nếu lấy từ dữ liệu không tin cậy có thể chọn profile yếu |
| `${notDefined}` | **Được thay bằng chuỗi rỗng** nếu không tồn tại | Có thể chọn nhầm file fallback hoặc tạo đường dẫn ngoài dự kiến |

**Trạng thái “undefined” không tự tạo lỗi.** JVM chỉ thay placeholder chưa định nghĩa bằng **chuỗi rỗng**, sau đó cố nạp file có đường dẫn đã mở rộng. Nếu đúng file fallback tồn tại, quá trình có thể vẫn thành công. Nếu sai tên path hoặc file không tồn tại, việc include sẽ lỗi.

**Do đó kiểm tra cả tên property lẫn giá trị.** Một typo như `securtyProfile` (thiếu chữ `i`) có thể khiến production lặng lẽ dùng `profile-.security` mặc dù người triển khai tưởng đã chọn prod. Với hệ thống yêu cầu lựa chọn profile rõ ràng, **có thể không tạo file fallback**, buộc missing profile trở thành lỗi trong kiểm thử.

### 6.1. Thời điểm expansion và việc đổi profile lúc chạy

Security properties file được nạp khi class **`java.security.Security` được khởi tạo**. Một số thành phần bảo mật còn **cache giá trị** sau khi đọc. Việc gọi:

```java
System.setProperty("securityProfile", "prod");
```

**sau khi Security đã khởi tạo** không khiến JVM tự đọc lại file include hay tự đổi thuật toán/TLS policy. Hãy cung cấp `-DsecurityProfile=...` **tại startup**, khởi động JVM mới khi chuyển profile và kiểm tra effective properties.

Tương tự, `Security.setProperty(...)` thay giá trị trong security property map ở runtime nhưng **không bảo đảm mọi dịch vụ đã khởi tạo sẽ dùng giá trị mới**. Trong các hệ thống có TLS/PKIX contexts đã cache, **restart cùng smoke tests** thường an toàn và tái lập hơn việc sửa property giữa lúc chạy.

## 7. Include lồng nhau, vòng lặp và cách xử lý lỗi

Hỗ trợ chèn nhiều tầng:

```text
entry.security
  -> common/security-base.security
      -> common/security-tls.security
      -> common/security-crypto.security
  -> regions/vn/security-site.security
```

Trong mỗi tệp, thứ tự khai báo vẫn có hiệu lực; file include con được xử lý tại vị trí xuất hiện. **Vòng lặp include là không hợp lệ**:

```properties
# A.security
include B.security
```

```properties
# B.security
include A.security
```

Các trường hợp thất bại cần kiểm tra:

| Tình huống | Hành vi phù hợp tài liệu | Cách xử lý |
| --- | --- | --- |
| File include không tồn tại | **Báo lỗi**, không âm thầm bỏ qua | Kiểm tra path, mount và profile option |
| Path trỏ vào directory | **Báo lỗi**, không phải một file properties | Chỉ định file thực |
| Thiếu quyền đọc | **Báo lỗi** khi include | Sửa owner/permissions phù hợp |
| Có vòng lặp include | **Báo lỗi** (cyclic inclusion) | Vẽ dependency graph, loại cycle |
| File include chứa relative path nhưng được nạp từ URL stream | Relative include không hợp lệ | Dùng file local hoặc absolute filesystem paths |
| Include dùng `file://...`/`https://...` | URL path không được hỗ trợ trong include | Dùng đường dẫn filesystem |
| Placeholder chưa định nghĩa | **Chuỗi rỗng**, có thể làm chọn sai file | Thêm validation và test negative |
| Property trùng tên | Giá trị xử lý **sau** thay giá trị trước | Xem precedence và security baseline |
| Key `include` được truy cập qua `Security.getProperty/setProperty` | `IllegalArgumentException` | Đổi tên key ứng dụng |
| Sửa file sau khi JVM đã nạp | Không tự cập nhật process hiện tại | Restart và quan sát configuration hiệu lực |

**Không khẳng định mọi lỗi đều xảy ra trước `main`.** Khi security properties được khởi tạo có thể phụ thuộc đường gọi của ứng dụng; lỗi từ cấu hình sẽ lộ trong giai đoạn khởi tạo security subsystem, có thể khiến JVM/app không chạy. Trong kiểm thử, dùng công cụ **buộc khởi tạo Security** và kiểm tra exit code rõ ràng, không chỉ xem startup script có mở process hay không.

Đừng bắt các ngoại lệ cấu hình rồi tự nạp một profile không rõ nguồn như “fallback chữa cháy”. Với chính sách mật mã, **fail closed** và báo lỗi cấu hình thường là lựa chọn an toàn.

## 8. Áp dụng một chính sách chung trên nhiều JDK và môi trường

Có hai mô hình vận hành:

### 8.1. Mô hình A — Mỗi JDK master trỏ tới một bridge chung

```text
/opt/org-java-security/
    bridge.security
    base.security
    profile-prod.security
    profile-dev.security

JDK 25 / conf/security/java.security
    include /opt/org-java-security/bridge.security

JDK 27 / conf/security/java.security
    include /opt/org-java-security/bridge.security
```

`bridge.security`:

```properties
include base.security
include profile-${deploymentProfile}.security
```

Bộ quản lý cấu hình triển khai đồng thời tệp bridge và các profile, nhưng **phải review thứ tự với mọi property đã có trong master**. Việc sửa trực tiếp `$JAVA_HOME/conf/security/java.security` của vendor tạo **nợ vận hành khi nâng JDK**: bản cập nhật có thể ghi đè thay đổi hoặc thay policy gốc.

### 8.2. Mô hình B — File entry riêng, truyền bằng launcher

```text
java \
  -Djava.security.properties=/opt/org-java-security/entry.security \
  -DdeploymentProfile=prod \
  -jar service.jar
```

`entry.security`:

```properties
include base.security
include profile-${deploymentProfile}.security
```

Trong nhiều doanh nghiệp, **mô hình B** dễ quản trị hơn vì giữ JDK vendor image **nguyên vẹn**, có thể áp cùng entry file cho nhiều bản JDK. Nhưng cả hai vẫn cần kiểm tra **thuộc tính thực tế của mỗi JDK release**, không mặc định mọi thuộc tính, provider và thuật toán đều giống hệt giữa JDK 25 và 27.

**Giữ các policy khác nhau theo release khi cần.** Ví dụ có thể thêm file version-specific:

```text
/opt/org-java-security/
    global.security
    jdk25.security
    jdk27.security
```

Mỗi deployment explicit chọn release overlay đã được review; không dùng một `jdk27.security` chứa property chưa tồn tại trên JDK 25 rồi kỳ vọng ứng dụng sẽ nhận đúng hành vi.

### 8.3. Đừng nhầm profile dùng chung với profile “mạnh hơn”

Dùng chung tệp không bảo đảm an toàn. Một file được cập nhật **một lần** có thể áp rộng trên **tất cả JVM** — cả khi bản cập nhật làm yếu đi thuật toán, thay provider hoặc làm TLS handshake thất bại. Cần test, review và rollout như một **thay đổi cấu hình bảo mật có blast radius lớn**.

## 9. Bảo vệ tệp include khỏi bị thay thế hoặc giả mạo

Oracle khuyến nghị **bảo vệ cả file được include lẫn toàn bộ chuỗi thư mục cha** từ filesystem root. Một tệp `profile-prod.security` chỉ có permission read-only nhưng nằm trong thư mục cha mà user không tin cậy có thể rename hoặc thay thế **vẫn có rủi ro nghiêm trọng**.

**Threat model minh họa:**

```text
Trusted java.security
   |
   +-- include /opt/org-java-security/profile-prod.security
                         |
                         +-- profile-prod.security (read-only)
                         +-- nhưng directory /opt/org-java-security
                             writable bởi user không tin cậy
```

Kẻ có quyền ghi/rename directory có thể thay file, thêm profile giả, đổi symlink hoặc gây race condition trước lần khởi động JVM tiếp theo. Vì thuộc tính include được nạp như **cấu hình có hiệu lực**, kẻ đó có thể thay đổi provider order, làm yếu TLS/PKIX hoặc khiến ứng dụng không khởi động.

### Các biện pháp cần triển khai

- **Chỉ quản trị viên hoặc pipeline đáng tin cậy được ghi** tệp security và các parent directories; runtime user chỉ cần quyền **read**.
- Không cấp quyền ghi cho user mà tiến trình ứng dụng chạy (kể cả khi file root-owned mà thư mục có quyền ghi).
- Giữ file trong **image/container hoặc volume được kiểm soát**, pin checksum/signature/provenance, tránh kéo profile qua remote network không được xác thực.
- Nếu dùng symlink, kiểm soát cả target và đường dẫn dẫn đến target, tránh người không tin cậy thay thế trong lúc JVM nạp.
- **Không** cho dữ liệu HTTP/request/tenant tự điền `-DsecurityProfile=...`; đây là quyết định **của deployer**, không phải của người dùng ứng dụng.
- Thực hiện **atomic rollout** các file liên quan; không thay bridge trước khi profile đích có mặt trên tất cả host.
- Ghi nhận **owner, review date, JDK vendor/build, checksum** và thay đổi giữa các release, cho phép rollback bằng bản đã được xác minh.

### 9.1. Vì sao không nên lưu bí mật trong security properties?

Security properties thích hợp để ghi **thuật toán, provider và chính sách**, không phải lưu private keys, password keystore hoặc API tokens. Debug output `-Djava.security.debug=properties` có thể in giá trị effective properties và đường dẫn. Ngoài ra file thường phải cho JVM đọc. Bí mật cần nằm trong **KMS/HSM, secret store hoặc keystore** được quản trị đúng, với quyền hạn và vòng đời tách biệt.

`include` không mã hóa, không ký và không xác thực nội dung file. An ninh đến từ **filesystem permissions, provenance, quản trị triển khai và kiểm tra đầu ra**.

## 10. Kiểm tra cấu hình thực tế, không chỉ đọc file bằng mắt

### 10.1. Ba cách kiểm tra trong JDK

**Cách A — Security debug (đúng thứ tự include và final properties):**

```bash
java -Djava.security.properties=/opt/jdk-security-demo/entry.security \
     -DsecurityProfile=dev \
     -Djava.security.debug=properties \
     SecurityProfileProbe
```

Thông báo có tiền tố `properties` cung cấp thông tin cách các dòng include được xử lý và **giá trị cuối**. Đây là chế độ **chẩn đoán**: hạn chế logging trên production vì có thể để lộ chi tiết cấu hình/đường dẫn.

**Cách B — Hiện effective settings mà không cần code:**

```bash
java -Djava.security.properties=/opt/jdk-security-demo/entry.security \
     -DsecurityProfile=dev \
     -XshowSettings:security:properties \
     -version

java -XshowSettings:security:providers -version
java -XshowSettings:security:tls -version
```

Có thể dùng `-XshowSettings:security` để xem tổng hợp các nhóm; tùy phiên bản, cú pháp danh mục trong `java -help-extra` của JDK đích có thể khác, vì thế hãy kiểm tra đúng toolchain.

**Cách C — `Security.getProperty(...)` trong ứng dụng:**

```java
String profile = java.security.Security.getProperty(
        "demo.security.profile");
String tlsRules = java.security.Security.getProperty(
        "jdk.tls.disabledAlgorithms");
```

Một property name chưa đặt trả `null`; property được đặt `key=` có thể trả chuỗi rỗng. Không đồng nhất `null` với `""` khi kiểm tra cấu hình.

### 10.2. JFR và thời điểm khởi tạo

JDK Flight Recorder cung cấp event **`jdk.InitialSecurityProperty`** để lấy **các giá trị khởi tạo** của security properties trong JVM. Nếu hạ tầng đã dùng JFR, đây là kênh quan sát bổ sung, nhưng phải bảo đảm **recording settings có bật event và thực sự ghi được**.

```text
jfr summary recording.jfr
jfr print --events jdk.InitialSecurityProperty recording.jfr
```

Một file JFR không chứa event **không chứng minh** security properties không được nạp — có thể recording bắt đầu quá muộn hoặc event bị tắt. Với debugging include, `-Djava.security.debug=properties` lúc startup thường dễ kiểm chứng hơn.

### 10.3. Kiểm thử thực tế các cơ chế có thể bị thay đổi

Sau khi chỉnh file bảo mật, nên thử:

| Khu vực | Ví dụ kiểm thử | Vì sao |
| --- | --- | --- |
| **TLS/JSSE** | Client/server handshake với cert chain hợp lệ, TLS versions và cipher suites được phép | Tìm hồi quy do `jdk.tls.disabledAlgorithms` và providers |
| **PKIX** | Certificate path validation, expiry/revocation theo chính sách, CA nội bộ | `jdk.certpath.disabledAlgorithms` có thể chặn key/signature yếu |
| **JCA** | `Cipher.getInstance`, `Signature.getInstance`, `KeyPairGenerator.getInstance` | Provider order, algorithm restrictions và provider availability |
| **Mật mã hậu lượng tử** | ML-KEM/ML-DSA trên các runtime hỗ trợ | Không vô tình làm mất provider/algorithm cần dùng |
| **Keystore/truststore** | Nạp cert/keys và `KeyManagerFactory`/`TrustManagerFactory` | Không nhầm property với system property/keystore file |
| **JAR signing** | JAR đã ký trên đúng policy | `jdk.jar.disabledAlgorithms` có thể ảnh hưởng verification |
| **Multi-JDK** | Cùng test trên JDK 25 LTS và JDK 27 target | Các giá trị mặc định và API hỗ trợ có thể thay đổi |

**Không kết luận “profile mạnh hơn” chỉ vì có thêm các chuỗi `disabledAlgorithms`**. Cần chứng minh không cắt mất constraints của vendor hoặc tạo regression cho các thuật toán thiết yếu hợp lệ.

## 11. Ma trận lỗi thường gặp khi triển khai include

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| `Security.getProperty("include")` ném `IllegalArgumentException` | `include` là tên dành riêng từ JDK 24 | Đổi key ứng dụng; dùng `include path` đúng mục đích |
| JVM/app báo lỗi security properties lúc khởi tạo | File include không có/không đọc được/path là directory | Kiểm tra đúng file, mount, ACL và parent dirs |
| Include `A -> B -> A` thất bại | Cyclic inclusion | Sửa dependency graph, loại vòng lặp |
| `include file:///...` bị từ chối | Include không nhận URL filesystem | Dùng absolute/relative **local path** |
| Relative include trong file từ HTTPS URL không hoạt động | URL stream không có base directory filesystem | Dùng tệp local; không phụ thuộc remote mutable config |
| Chạy Java 23 không hiểu chỉ thị | Include mới từ **Java 24** | Nâng JDK; không dùng cú pháp mới trên runtime cũ |
| `${securityProfile}` thành chuỗi rỗng | System property không được set hoặc gõ sai tên | Xem startup args, validate profile ID và fallback |
| Đã sửa file nhưng tiến trình không đổi cấu hình | Security properties đọc khi khởi tạo, nhiều giá trị cached | Restart JVM và kiểm tra effective map |
| Đặt `-Ddemo.security.profile=x` nhưng `Security.getProperty` không đổi | System property khác security property | Đặt trong security file/include, hoặc dùng API phù hợp |
| Dev dùng profile-prod dù đặt `-DsecurityProfile=dev` | CLI đặt sai JVM, khởi động khác config, include bị ghi đè | Xem debug properties, thứ tự include và args |
| TLS handshake hỏng sau khi include | Override danh sách thuật toán/provider hoặc lệch truststore | Diff vendor defaults, chạy JSSE diagnostics |
| Một JDK update đổi default security mà profile không đổi | Profile cũ che giá trị mới | Compare effective maps theo từng JDK update |
| Windows không tìm thấy file | Backslash escaping, UNC, spaces, permissions | Thử forward slash hoặc double backslash đúng tài liệu |
| `-Djava.security.properties==...` làm ứng dụng không có provider | Vô tình thay **toàn bộ master** | Đổi về append với một dấu bằng và xác minh |
| Security debug in nhiều dữ liệu không mong muốn | Debug output chứa map và đường dẫn | Chỉ bật khi cần, bảo vệ logs |

## 12. Quy trình triển khai an toàn trong CI/CD

```mermaid
flowchart TD
    A["Chọn JDK vendor/update, bản profile"] --> B["Lấy security properties baseline"]
    B --> C["Cập nhật entry + included files trong repo cấu hình"]
    C --> D["Review đường dẫn, thứ tự, quyền ghi, thuật toán"]
    D --> E["Kiểm tra fail cases: missing file, cycle, typo"]
    E --> F["Chạy JDK với -Djava.security.debug=properties"]
    F --> G["So expected vs effective security map"]
    G --> H["TLS, PKIX, JCA, keystore integration tests"]
    H --> I["Test lại JDK25/JDK27, OS/arch"]
    I --> J{"Cấu hình đúng và chính sách không yếu đi?"}
    J -- "Không" --> C
    J -- "Có" --> K["Deploy bundle immutable, canary, monitor"]
```

**Các điểm cần lưu trong artifact/CI evidence:**

1. **JDK vendor, build, version/update, OS/arch**, vì master `java.security` và providers có thể khác theo bản JDK.
2. **Hash của entry và mọi included file**, cùng đường dẫn giải quyết ra file thực; bảo vệ đường dẫn cha.
3. **System profile selector**, nguồn cấu hình JVM args, và effective property map đã chuẩn hóa để diff.
4. **Approval của security owner** cho các thay đổi `disabledAlgorithms`, providers, keystore/PKIX và ảnh hưởng TLS.
5. **Kết quả negative tests**: file không tồn tại, quyền đọc bị cấm, include cycle, profile ID gõ sai.
6. **Functional tests** của TLS, certificate validation, JCA algorithms, signing, keystores và giao thức ứng dụng.
7. **Rollback policy** bằng bundle cấu hình đã ký/xác minh và restart JVM có kiểm soát khi chuyển phiên bản.

Một “profile chung” không thể thay cho việc audit **bản JDK của từng đội**. Nếu vendor đã thay mặc định TLS, việc overlay bằng file quá cũ có thể vô tình bỏ bảo vệ mới. Vì thế khi nâng JDK, **bắt buộc diff effective security properties chứ không chỉ diff file include của tổ chức**.

### 12.1. Chọn cách quản lý thay đổi

| Lựa chọn | Ưu điểm | Rủi ro/điều kiện |
| --- | --- | --- |
| Sửa master `$JAVA_HOME/conf/security/java.security` | Chính sách gắn trực tiếp bản JDK | Dễ mất thay đổi khi update, cần rebuild/review image |
| **Append entry file qua `java.security.properties`** | Giữ master vendor, triển khai tách rời, tiện cho many-JDK | Overlay có thể ghi đè default; phải quản lý launcher args |
| **Shared profile qua include/bridge** | Ít duplication, một chính sách được dùng nhiều nơi | Blast radius lớn khi file chung bị đổi hoặc bị tấn công |
| **Full override `java.security.properties==...`** | Toàn quyền kiểm soát map | Rủi ro nhất; phải quản lý đủ providers/policies và kiểm thử toàn diện |
| Đặt property lúc chạy bằng `Security.setProperty` | Thích hợp cho vài trường hợp động do API hỗ trợ | Không bảo đảm các thành phần đã cache cập nhật; không reload include |

**Khuyến nghị:** Với phần lớn dự án đang dùng JDK 25/27, bắt đầu bằng **append một entry file được quản trị và include các file chung**, không sửa vendor master nếu không cần. Sau đó thu hẹp các override và triển khai theo bundle có kiểm tra.

## 13. Phân biệt include với các thay đổi bảo mật khác trong Java 24

Trong module Java 24 còn có nhiều thay đổi **khác bản chất**:

| Khả năng | Trạng thái từ Java 24 | Có bị `include` thay thế? |
| --- | --- | --- |
| **JEP 486 — Permanently Disable the Security Manager** | Security Manager bị vô hiệu hóa; `java.policy` cũ không còn dùng được | **Không**. `java.security` vẫn tồn tại vì crypto/providers/TLS |
| **JEP 472 — Prepare to Restrict JNI** | Native access warnings/chính sách `--enable-native-access` | **Không**. Không cấp quyền JNI bằng security property tùy ý |
| **JEP 496/497 — ML-KEM/ML-DSA** | Algorithms hậu lượng tử qua JCA | Có thể ảnh hưởng **provider/algorithm settings**, không làm thay nội dung crypto |
| **JEP 483 — AOT Class Loading & Linking** | Cải thiện startup | Không phải include hay reload security config lúc runtime |
| **JEP 485 — Stream Gatherers** | API chuẩn Java 24 | Không liên quan security property loader |
| **JEP 484 — Class-File API** | API chuẩn Java 24 | Không phải cấu hình bảo mật qua `include` |
| **JEP 491 — Virtual Threads & synchronized** | Cải tiến JVM concurrency | Không thay cơ chế nạp security properties |

Trong JDK 27, một số security properties mới/bộ hạn chế thuật toán có thể khác JDK 24. Hãy coi **`include` là cơ chế tổ chức cấu hình**, không phải một “security hardening flag” tự nâng chất lượng chính sách. **Giá trị của profile mới là thứ cần được kiểm tra**, không phải việc file đã được include.

## 14. Checklist trước khi phát hành

- [ ] Xác nhận tính năng `include` xuất hiện từ **JDK 24/JDK-8319332** và vẫn có trong JDK 25–27.
- [ ] Không viết `include=...` như một security property hoặc gọi `Security.getProperty("include")`.
- [ ] Dùng cú pháp **`include <file-system-path>`**; không dùng `file://` hoặc `https://` trong chỉ thị.
- [ ] Với đường dẫn tương đối, xác nhận **base là thư mục của file chứa chỉ thị**, không phải working directory.
- [ ] Với Windows, chọn slash `/` hoặc escape backslash đúng; kiểm tra UNC/mount/permissions.
- [ ] Bảo đảm các include lồng nhau **không có cycle**, không trỏ tới directory hoặc file bị thiếu.
- [ ] Hiểu `${system.property}` và `${/}`; property chưa được định nghĩa sẽ thành chuỗi rỗng.
- [ ] System property để chọn profile được đặt **trước khi Security khởi tạo**, tốt nhất qua JVM startup `-D`.
- [ ] Có chính sách khi profile name bị typo; không âm thầm fallback sang profile không mong muốn.
- [ ] Xem đúng **thứ tự ghi đè** của mọi security property, đặc biệt `jdk.tls.disabledAlgorithms`, `jdk.certpath.disabledAlgorithms` và provider order.
- [ ] Không ghi đè danh sách disabled algorithms của vendor bằng danh sách ngắn/thiếu ràng buộc.
- [ ] Ưu tiên **append `-Djava.security.properties=<file>`** thay vì replace master bằng hai dấu bằng nếu không có yêu cầu rõ.
- [ ] Bảo vệ file include **và toàn bộ parent directories** khỏi người dùng không tin cậy.
- [ ] Quản lý versions/checksums/signatures, deployment atomic và rollback; không phụ thuộc remote mutable URL.
- [ ] Kiểm tra `-Djava.security.debug=properties` và `-XshowSettings:security:properties` trên **JVM đích**.
- [ ] Khởi động lại JVM sau thay đổi profile thay vì tin vào auto reload.
- [ ] Thực hiện TLS/PKIX/JCA/keystore integration tests và negative tests cho missing file/cycle.
- [ ] Đo/so sánh **effective settings** giữa JDK 24, JDK 25 LTS và JDK 27; không giả định vendor defaults giống nhau.
- [ ] Không đưa passwords/keys/tokens vào security properties hoặc debug logs.
- [ ] Với production mới, chọn **JDK còn được hỗ trợ**, không giữ JDK 24 non-LTS chỉ để dùng include.

## 15. Câu hỏi ôn tập

**1. Dòng `include /etc/company/base.security` được xử lý khi nào?** Ngay tại vị trí xuất hiện trong file chứa nó, khi JDK khởi tạo security properties; không phải một lệnh chạy sau `main`.

**2. Nếu file A đặt `demo.value=one`, include B đặt `demo.value=two`, rồi A đặt lại `demo.value=three`, kết quả là gì?** `three`, vì định nghĩa sau ghi đè định nghĩa trước.

**3. Relative path trong file include được giải quyết theo thư mục nào?** Theo **tệp chứa dòng include**, không phải thư mục hiện tại của shell.

**4. `include file:///opt/company/profile.security` có hợp lệ không?** Không. Include nhận **đường dẫn filesystem**, không phải URL.

**5. Khi `${securityProfile}` chưa tồn tại, JVM tự lỗi ngay không?** Không nhất thiết. Nó mở rộng thành chuỗi rỗng; chỉ sau đó mới kiểm tra đường dẫn đã mở rộng. Có thể rơi vào bridge fallback hoặc lỗi nếu file không tồn tại.

**6. Việc ghi đè `jdk.tls.disabledAlgorithms` bằng một danh sách ngắn có nguy cơ gì?** Nó **thay toàn bộ giá trị** chứ không nối list, có thể làm mất các hạn chế do bản JDK vendor vừa cập nhật.

**7. Sự khác nhau giữa `-Djava.security.properties=<file>` và `==<file>` là gì?** Một dấu bằng dùng file **bổ sung sau master**; hai dấu bằng **thay thế hoàn toàn master**, thường rủi ro hơn.

**8. Có thể dùng `System.setProperty("securityProfile","prod")` sau khi app đã dùng JCA để reload include không?** Không. Include được xử lý khi `Security` khởi tạo, một số giá trị còn được cache; nên cấu hình startup và restart.

**9. Vì sao security file phải bảo vệ cả thư mục cha?** Kẻ không tin cậy có quyền rename/thay file trong thư mục cha có thể thay nội dung được include dù bản thân file cũ read-only.

**10. JDK 24 tắt Security Manager nghĩa là `java.security`/`include` không còn tác dụng?** Sai. Security Manager policy `java.policy` đã bị bỏ, còn `java.security` và cấu hình crypto/providers/TLS tiếp tục hoạt động.

## 16. Nguồn tham khảo còn áp dụng

1. [Oracle JDK 24 Release Notes — Support for Including Security Properties Files (JDK-8319332)](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html) — thời điểm bổ sung, cú pháp và việc dành riêng tên `include`.
2. [Inside Java — JDK 24 Security Properties Files Inclusion](https://inside.java/2024/12/10/quality-heads-up/) — minh họa hành vi, an toàn file và vòng lặp.
3. [Oracle JDK 24 — The Security Properties File](https://docs.oracle.com/en/java/javase/24/security/security-properties-file.html) — khả năng bắt đầu từ Java 24.
4. [Oracle JDK 25 — The Security Properties File](https://docs.oracle.com/en/java/javase/25/security/security-properties-file.html) — chứng minh cơ chế tồn tại trên JDK 25 LTS.
5. [Oracle JDK 27 — The Security Properties File](https://docs.oracle.com/en/java/javase/27/security/security-properties-file.html) — semantics đường dẫn, inclusion order, placeholders, profile bridge và security considerations cập nhật.
6. [Oracle JDK 27 — Troubleshooting Security](https://docs.oracle.com/en/java/javase/27/security/troubleshooting-security.html) — `-Djava.security.debug=properties` và `-XshowSettings:security`.
7. [Oracle Java 27 command reference](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) — `-XshowSettings:security:properties/providers/tls`.
8. [Oracle Java 27 — java.security.Security Javadoc](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/Security.html) — `getProperty`, `setProperty` và security providers.
9. [Oracle JDK 27 — Java Cryptography Architecture Reference Guide](https://docs.oracle.com/en/java/javase/27/security/java-cryptography-architecture-jca-reference-guide.html) — provider order, algorithm services và security properties.
10. [Oracle JDK 27 — Disabled and Restricted Cryptographic Algorithms](https://docs.oracle.com/en/java/javase/27/security/disabled-and-restricted-cryptographic-algorithms.html) — lý do phải bảo toàn vendor defaults của TLS, PKIX và JCA.
11. [JEP 486 — Permanently Disable the Security Manager](https://openjdk.org/jeps/486) — phân biệt cấu hình `java.security` vẫn còn với policy `java.policy` bị loại từ JDK 24.
12. [JEP 472 — Prepare to Restrict the Use of JNI](https://openjdk.org/jeps/472) — ví dụ native access không được mở bằng `include`.

> **Ghi nhớ:** `include` từ Java 24 là cách **chèn một security properties file tại vị trí khai báo**. Thứ tự quyết định property nào thắng; relative path tính từ file chứa include; placeholder chưa định nghĩa trở thành chuỗi rỗng; thiếu file, không đọc được hoặc vòng lặp sẽ gây lỗi. Giá trị bảo mật thực sự nằm trong **effective security property map** và khả năng kiểm soát file/đường dẫn, **không** nằm ở việc “đã include thành công”. Khi triển khai JDK mới, hãy quản lý profile tập trung nhưng **giữ baseline vendor, kiểm tra kết quả và bảo vệ chuỗi file** trước mọi lần rollout.
