# LinkageError, NoSuchMethodError và lỗi thư viện không tương thích

## Mục tiêu bài học

Sau bài này, bạn có thể:

- Giải thích vì sao một ứng dụng biên dịch thành công vẫn có thể thất bại khi JVM nạp hoặc liên kết class.
- Phân biệt lỗi tìm class, lỗi tìm method/field, lỗi thay đổi kiểu thành viên và lỗi quyền truy cập.
- Giải thích `LinkageError`, `NoSuchMethodError`, `NoSuchFieldError`, `AbstractMethodError`, `IncompatibleClassChangeError` và `NoClassDefFoundError`.
- Nhận diện các thay đổi API phá vỡ binary compatibility và hiểu vì sao dependency ở compile time có thể khác dependency ở runtime.
- Điều tra phiên bản JAR thực sự được nạp bằng `javap`, dependency tree, class-loading log và công cụ JDK.
- Đưa ra cách sửa có kiểm chứng khi ứng dụng gặp lỗi thư viện không tương thích.

## 1. Vì sao compile thành công nhưng chạy vẫn lỗi?

Compiler kiểm tra mã nguồn dựa trên những class và thư viện có mặt trong môi trường build. Khi biên dịch, compiler ghi các tham chiếu symbolic đến class, field và method vào file `.class`. Những tham chiếu này mô tả tên lớp, tên thành viên và descriptor cần thiết để JVM tìm đúng thành phần khi chạy.

Môi trường runtime có thể khác môi trường build. Ví dụ:

- Ứng dụng được biên dịch với `library-api-2.jar`, trong đó có method `calculateTotal(int, int)`.
- Khi triển khai, classpath lại chứa `library-api-1.jar`, phiên bản chưa có method đó.
- JVM nạp lớp từ JAR cũ, nhưng bytecode của ứng dụng vẫn yêu cầu method đã được compiler nhìn thấy.
- Khi JVM resolve tham chiếu method, nó không tìm được method có tên và descriptor cần thiết, nên ném `NoSuchMethodError`.

Đây là lỗi liên kết nhị phân (binary linkage). File `.class` của ứng dụng có thể hoàn toàn hợp lệ về cấu trúc và đã vượt qua biên dịch, nhưng các giả định về API mà nó tham chiếu không còn đúng với những class thực sự được nạp.

Lỗi kiểu này thường xuất hiện sau khi nâng hoặc hạ phiên bản dependency, triển khai thiếu JAR, dùng nhầm classpath, nạp nhiều bản của cùng thư viện hoặc thay đổi cấu trúc class/interface giữa các phiên bản.

## 2. Vị trí của linkage trong vòng đời lớp

JVM không chỉ đọc bytecode rồi thực thi ngay. Một class trải qua các bước nạp, liên kết và khởi tạo. Trong mô hình JVM, linking gồm verification, preparation và resolution; resolution có thể được thực hiện sớm hoặc trì hoãn tùy implementation và thời điểm cần tham chiếu.

```mermaid
flowchart TD
    A[Class loader tim va doc byte] --> B[Loading: tao dinh nghia class]
    B --> C[Linking]
    C --> D[Verification: kiem tra class va bytecode]
    D --> E[Preparation: tao static fields va gia tri mac dinh]
    E --> F[Resolution: giai quyet symbolic references]
    F --> G[Initialization: chay static initializer]
    G --> H[Su dung class va thuc thi method]
    F --> X{Tham chieu co hop le?}
    X -->|Khong| Y[LinkageError hoac loi lien ket cu the]
    X -->|Co| G
```

Sơ đồ mô tả thứ tự khái niệm. JVM có thể resolve một số symbolic reference muộn hơn thời điểm linking ban đầu, khi instruction hoặc thành viên đó thực sự được sử dụng. Vì vậy, lỗi linkage có thể chỉ xuất hiện khi một nhánh code chạy lần đầu, dù class đã được nạp trước đó.

### 2.1. Symbolic reference là gì?

Class file không nhất thiết lưu địa chỉ bộ nhớ của method hay field. Thay vào đó, constant pool lưu các symbolic reference như:

- `CONSTANT_Class`: tên lớp hoặc interface.
- `CONSTANT_Fieldref`: tham chiếu đến field của class.
- `CONSTANT_Methodref`: tham chiếu đến method của class.
- `CONSTANT_InterfaceMethodref`: tham chiếu đến method của interface.
- `CONSTANT_NameAndType`: tên thành viên và descriptor tương ứng.

Khi cần dùng một tham chiếu, JVM resolve nó theo các quy tắc của JVMS. Quá trình này tìm class/interface liên quan, kiểm tra thành viên và xác định quyền truy cập. Nếu không thể thỏa mãn tham chiếu, JVM có thể ném một lỗi thuộc nhóm `LinkageError`.

Ví dụ, bytecode có thể chứa lời gọi method `com.example.PriceCalculator.calculateTotal:(II)I`. Descriptor `(II)I` mô tả hai tham số `int` và kiểu trả về `int`. Nếu runtime chỉ có method `calculateTotal(long, long)` hoặc method trả về `long`, descriptor không khớp với tham chiếu cũ.

Ở mức JVM, descriptor của method bao gồm cả kiểu trả về. Java source không cho phép overload chỉ khác kiểu trả về, nhưng thay đổi kiểu trả về giữa hai phiên bản thư viện vẫn có thể phá vỡ binary compatibility vì descriptor nhị phân thay đổi.

### 2.2. Verification khác resolution

Hai bước này thường bị nhầm:

- **Verification** kiểm tra tính hợp lệ của class file và bytecode: cấu trúc, kiểu trên operand stack, luồng điều khiển và các ràng buộc của JVM.
- **Resolution** chuyển symbolic reference thành tham chiếu runtime tương ứng, đồng thời kiểm tra các điều kiện như sự tồn tại của class, method/field và quyền truy cập.

Một class có thể vượt qua verification nhưng thất bại khi resolve method do thư viện runtime thiếu method mà bytecode yêu cầu. Ngược lại, bytecode sai cấu trúc hoặc sai kiểu có thể bị từ chối ngay trong verification bằng `VerifyError`.

## 3. `LinkageError` và các lỗi thường gặp

`LinkageError` là lớp lỗi thuộc `Error`, biểu thị JVM gặp vấn đề khi liên kết một class với các class hoặc interface khác. Nó không phải một exception nghiệp vụ thông thường. Một số lớp con thường gặp:

| Lỗi | Ý nghĩa thường gặp | Nguyên nhân điển hình |
|---|---|---|
| `NoSuchMethodError` | Không tìm thấy method mà bytecode yêu cầu | Method bị xóa, đổi tên, đổi tham số hoặc đổi kiểu trả về |
| `NoSuchFieldError` | Không tìm thấy field được tham chiếu | Field bị xóa, đổi tên hoặc thay đổi cấu trúc |
| `AbstractMethodError` | Runtime phải gọi một method abstract mà receiver không có implementation phù hợp | Interface hoặc superclass thay đổi, implementation cũ chưa cung cấp method mới |
| `IncompatibleClassChangeError` | Loại hoặc cấu trúc class/interface không còn tương thích với giả định lúc biên dịch | Thay đổi class thành interface, hoặc thay method static thành instance và ngược lại |
| `IllegalAccessError` | Bytecode không còn quyền truy cập thành viên mà nó đã biên dịch để dùng | Giảm visibility hoặc thay đổi ranh giới module/access |
| `NoClassDefFoundError` | JVM cần một định nghĩa class nhưng không thể tìm hoặc sử dụng được | Thiếu class ở runtime, hoặc class trước đó khởi tạo thất bại |
| `VerifyError` | Bytecode không vượt qua verification | Bytecode được sinh/transform sai hoặc không phù hợp với kiểu runtime |
| `ClassFormatError` | Class file sai định dạng hoặc cấu trúc không hợp lệ | Artifact hỏng hoặc bytecode generator tạo file sai |

`NoSuchMethodError`, `NoSuchFieldError`, `AbstractMethodError`, `IllegalAccessError` và một số lỗi thay đổi cấu trúc là các dạng cụ thể của `IncompatibleClassChangeError`. Chúng đều nằm trong nhánh `LinkageError`.

Không phải mọi lỗi phát sinh khi chạy ứng dụng đều là `LinkageError`. Ví dụ `ClassCastException`, `NullPointerException`, lỗi cấu hình hoặc lỗi kết nối mạng có nguyên nhân khác, dù đôi khi chúng xuất hiện sau khi thay dependency.

## 4. `NoSuchMethodError`: method đã có lúc biên dịch nhưng mất ở runtime

### 4.1. Cơ chế phát sinh

`NoSuchMethodError` thường xuất hiện khi bytecode chứa symbolic reference đến một method, nhưng class/interface được JVM nạp tại runtime không cung cấp method tương ứng theo tên và descriptor mà tham chiếu yêu cầu.

Các thay đổi có thể gây lỗi:

- Xóa method khỏi thư viện.
- Đổi tên method.
- Thay đổi danh sách hoặc kiểu tham số.
- Thay đổi kiểu trả về, khiến descriptor nhị phân thay đổi.
- Chuyển method sang một kiểu khác theo cách làm symbolic reference cũ không còn resolve được.
- Runtime nạp nhầm phiên bản thư viện không có method mà ứng dụng đã dùng lúc biên dịch.

Ví dụ, ứng dụng được biên dịch với API:

```java
package com.example.billing;

public class PriceCalculator {
    public int calculateTotal(int price, int quantity) {
        return price * quantity;
    }
}
```

Bytecode của ứng dụng sẽ tham chiếu đến method có descriptor `(II)I`. Nếu runtime nạp một phiên bản class chỉ có:

```java
package com.example.billing;

public class PriceCalculator {
    public long calculateTotal(long price, long quantity) {
        return price * quantity;
    }
}
```

thì method mới có descriptor `(JJ)J`, khác với `(II)I`. JVM không tự chuyển lời gọi cũ thành lời gọi mới chỉ vì tên method giống nhau. Khi resolve tham chiếu cũ, JVM có thể ném `NoSuchMethodError`.

### 4.2. Tái hiện bằng hai phiên bản thư viện

Có thể tái hiện lỗi trong một dự án nhỏ bằng cách tạo hai phiên bản của cùng API.

**Phiên bản 1 — dùng để biên dịch ứng dụng:**

```java
package com.example.billing;

public class PriceCalculator {
    public int calculateTotal(int price, int quantity) {
        return price * quantity;
    }
}
```

**Ứng dụng được biên dịch với phiên bản 1:**

```java
import com.example.billing.PriceCalculator;

public class Checkout {
    public static void main(String[] args) {
        var calculator = new PriceCalculator();
        System.out.println(calculator.calculateTotal(120, 3));
    }
}
```

**Phiên bản 2 — được đưa vào runtime:**

```java
package com.example.billing;

public class PriceCalculator {
    public long calculateTotal(long price, long quantity) {
        return price * quantity;
    }
}
```

Nếu biên dịch `Checkout` với phiên bản 1 nhưng chạy với phiên bản 2, bytecode vẫn yêu cầu `(II)I`; class runtime chỉ cung cấp `(JJ)J`. Đây là một ví dụ điển hình của lỗi binary compatibility.

### 4.3. Cách đọc thông báo lỗi

Thông báo có thể có dạng:

```text
Exception in thread "main" java.lang.NoSuchMethodError:
  'int com.example.billing.PriceCalculator.calculateTotal(int, int)'
    at com.example.Checkout.main(Checkout.java:7)
```

Hãy tách thông tin thành ba phần:

1. **Loại lỗi:** `NoSuchMethodError` cho biết symbolic reference đến method không resolve được.
2. **Method cần tìm:** tên class, tên method và chữ ký hiển thị trong thông báo cho biết bytecode mong đợi điều gì.
3. **Điểm gọi:** stack trace cho biết vị trí ứng dụng thực hiện lời gọi. Nó không nhất thiết chỉ ra nơi dependency sai được nạp; cần tìm nguồn class thực tế.

Nếu thông báo nêu method static/instance không tương thích hoặc method abstract, hãy xem thêm loại lỗi cụ thể thay vì gộp mọi tình huống vào `NoSuchMethodError`.

## 5. Phân biệt các lỗi linkage gần nhau

### 5.1. `NoSuchMethodError` và `NoSuchFieldError`

Hai lỗi có cùng bản chất: bytecode yêu cầu một thành viên theo symbolic reference nhưng runtime không tìm được thành viên phù hợp.

```java
// Bytecode đã được biên dịch dựa trên field này:
public static final String VERSION = "v1";
```

Nếu field bị xóa khỏi class runtime hoặc descriptor/loại field thay đổi, tham chiếu cũ có thể thất bại với `NoSuchFieldError`.

Lưu ý: hằng compile-time `static final` kiểu primitive hoặc `String` có thể được compiler nhúng trực tiếp vào bytecode client. Khi đó client không nhất thiết đọc field ở runtime, nên thay đổi giá trị hằng không luôn tạo `NoSuchFieldError`. Muốn kiểm tra client thực sự tham chiếu field hay đã inline giá trị, hãy dùng `javap -c -v`.

### 5.2. `AbstractMethodError`

`AbstractMethodError` thường xảy ra khi JVM cần dispatch một method nhưng lớp thực tế của object không cung cấp implementation cụ thể tương ứng.

Ví dụ, một phiên bản interface cũ có:

```java
public interface PaymentProcessor {
    void pay();
}
```

Một implementation được biên dịch từ phiên bản này:

```java
public class CardProcessor implements PaymentProcessor {
    public void pay() {
        // Xu ly thanh toan
    }
}
```

Sau đó interface được cập nhật để thêm một abstract method:

```java
public interface PaymentProcessor {
    void pay();
    void refund();
}
```

Nếu runtime ghép interface mới với implementation cũ và ứng dụng gọi `refund()` trên `CardProcessor`, implementation có thể không có method tương ứng. JVM có thể ném `AbstractMethodError` khi dispatch lời gọi.

Trong hệ thống plugin hoặc container, tình huống này có thể xảy ra khi API interface được nâng cấp nhưng plugin chưa được build lại.

### 5.3. `IncompatibleClassChangeError`

Lỗi này cho biết class/interface hoặc cách sử dụng thành viên thay đổi theo cách không tương thích với giả định đã được ghi trong bytecode.

Ví dụ, client biên dịch với method static:

```java
public class IdGenerator {
    public static String nextId() {
        return "A-100";
    }
}
```

Nhưng runtime lại nạp một class có method instance cùng tên:

```java
public class IdGenerator {
    public String nextId() {
        return "A-100";
    }
}
```

Bytecode client dùng cách gọi static, trong khi class runtime định nghĩa method instance. Đây là thay đổi không tương thích về loại method; JVM có thể ném `IncompatibleClassChangeError`.

Các tình huống khác có thể gồm class được tham chiếu như class nhưng runtime lại định nghĩa là interface, hoặc ngược lại.

### 5.4. `IllegalAccessError`

Một method hoặc field có thể vẫn tồn tại nhưng không còn truy cập được từ bytecode client. Ví dụ, thư viện đổi method `public` thành package-private hoặc `private`, hoặc thay đổi cấu hình module làm mất quyền truy cập mà client đã dựa vào.

```java
// Phiên bản thư viện cũ
public class TokenService {
    public String issue() { return "token"; }
}
```

```java
// Phiên bản thư viện mới
public class TokenService {
    private String issue() { return "token"; }
}
```

Nếu client đã được biên dịch để gọi `issue()` và runtime nạp phiên bản mới, JVM có thể ném `IllegalAccessError`. Lỗi này khác `NoSuchMethodError`: thành viên vẫn tồn tại, nhưng quyền truy cập không còn đáp ứng tham chiếu.

### 5.5. `NoClassDefFoundError` và `ClassNotFoundException`

Hai lỗi này thường bị gọi chung là “thiếu class”, nhưng xuất hiện trong những ngữ cảnh khác nhau:

| Tình huống | Kết quả thường gặp |
|---|---|
| Ứng dụng gọi `Class.forName("...")` hoặc `ClassLoader.loadClass()` và không tìm thấy class | `ClassNotFoundException` — checked exception |
| JVM resolve một symbolic reference đến class nhưng không thể tìm định nghĩa cần thiết | `NoClassDefFoundError` — `LinkageError` |
| Class đã thất bại trong quá trình initialization và sau đó được sử dụng lại | Có thể gặp `NoClassDefFoundError` với thông báo như `Could not initialize class` |

Vì vậy, khi thấy `NoClassDefFoundError`, đừng chỉ kiểm tra xem JAR có tồn tại hay không. Hãy xem log trước đó để tìm lỗi khởi tạo class ban đầu, lỗi nạp dependency hoặc class loader không thể định nghĩa class.

## 6. Binary compatibility và những thay đổi API nguy hiểm

Một thư viện Java có thể tương thích ở mức source nhưng không tương thích ở mức binary, hoặc ngược lại. Khi một client đã được biên dịch, bytecode của client phụ thuộc vào cấu trúc class và descriptor mà compiler nhìn thấy lúc build.

Một số thay đổi thường có rủi ro phá vỡ binary compatibility:

| Thay đổi thư viện | Rủi ro ở runtime |
|---|---|
| Xóa hoặc đổi tên method đang được client gọi | `NoSuchMethodError` |
| Thay kiểu tham số hoặc kiểu trả về của method | `NoSuchMethodError` do descriptor cũ không còn khớp |
| Xóa hoặc đổi tên field đang được client đọc/ghi | `NoSuchFieldError` |
| Giảm mức truy cập của method/field | `IllegalAccessError` |
| Chuyển method static thành instance hoặc ngược lại | `IncompatibleClassChangeError` |
| Thêm abstract method vào interface mà implementation cũ chưa triển khai | Có thể `AbstractMethodError` khi gọi |
| Thay class thành interface hoặc interface thành class | Có thể `IncompatibleClassChangeError` hoặc lỗi linkage liên quan |
| Thay đổi hierarchy hoặc quan hệ kế thừa theo cách không tương thích | Có thể gây lỗi linkage, verification hoặc dispatch tùy trường hợp |

Không phải mọi thay đổi API đều phá vỡ tương thích. Ví dụ, thêm một method overload mới thường không làm hỏng bytecode client cũ nếu method cũ vẫn được giữ với cùng descriptor và quyền truy cập. Tuy nhiên, việc thêm method abstract vào interface có thể ảnh hưởng các implementation cũ; thêm default method có thể có vấn đề nếu tạo xung đột kế thừa hoặc quy tắc chọn method không còn rõ ràng.

Khi đánh giá một lần nâng phiên bản thư viện, hãy xem cả binary compatibility của API và các thay đổi hành vi. Một thư viện có thể giữ nguyên chữ ký nhưng thay đổi semantics, khiến ứng dụng chạy được mà kết quả nghiệp vụ sai. Ngược lại, linkage error thường chỉ ra vấn đề cấu trúc hoặc quyền truy cập ở cấp JVM.

## 7. Dependency không nhất quán: compile classpath và runtime classpath

### 7.1. Vì sao hai classpath có thể khác nhau?

Build tool thường phân biệt dependency dùng để biên dịch, kiểm thử và chạy. Một artifact có thể xuất hiện ở nhiều phiên bản do dependency bắc cầu (transitive dependency), plugin, module khác hoặc cấu hình runtime.

Ví dụ:

- Module `checkout-service` khai báo `billing-api:2.0`.
- Một thư viện khác kéo theo `billing-api:1.4`.
- Quy tắc chọn version của build tool hoặc cấu hình exclude/force quyết định phiên bản cuối cùng.
- Khi đóng gói, một JAR cũ có thể vẫn được copy vào thư mục `lib` hoặc container image.
- Runtime nạp phiên bản không giống phiên bản đã dùng để biên dịch.

Kết quả có thể là `NoSuchMethodError`, `NoSuchFieldError`, `AbstractMethodError` hoặc lỗi khác tùy khác biệt giữa hai phiên bản.

### 7.2. Version conflict và dependency mediation

Maven và Gradle có quy tắc giải quyết phiên bản dependency khác nhau. Chỉ nhìn file `pom.xml` hoặc `build.gradle` không đủ để biết chính xác JAR nào cuối cùng xuất hiện trong runtime classpath.

Với Maven, xem dependency tree:

```bash
mvn dependency:tree -Dverbose
```

Tìm artifact có nhiều phiên bản, dependency bị omitted for conflict hoặc đường bắc cầu kéo phiên bản cũ vào.

Với Gradle, xem dependency insight trên cấu hình runtime:

```bash
./gradlew dependencyInsight --dependency billing-api --configuration runtimeClasspath
```

Lệnh này giúp biết vì sao một phiên bản được chọn và dependency nào yêu cầu nó. Tên configuration có thể khác theo loại project; với ứng dụng JVM thông thường, `runtimeClasspath` là điểm bắt đầu hữu ích.

### 7.3. Classpath order và duplicate classes

Nếu nhiều JAR chứa cùng một class name, class loader có thể nạp bản tìm thấy theo thứ tự tìm kiếm của nó. Thứ tự classpath, cấu hình container, plugin loader hoặc framework có thể làm kết quả khác nhau giữa local, CI và production.

Ví dụ, hai JAR đều chứa:

```text
com/example/billing/PriceCalculator.class
```

Ứng dụng có thể vô tình nạp bản cũ dù thư viện mới cũng tồn tại trong thư mục triển khai. Chỉ xác nhận “JAR mới đã được copy” chưa đủ; phải xác nhận class loader đã nạp class từ nguồn nào.

### 7.4. Shading và relocation

Một số ứng dụng đóng gói dependency vào một JAR lớn hoặc dùng shading để đổi package của thư viện. Nếu cấu hình shading không đầy đủ, artifact có thể chứa bản class cũ, metadata service hoặc resource không được relocate nhất quán. Điều này có thể tạo xung đột hoặc làm runtime không tìm được thành phần mong đợi.

Khi dùng shaded/fat JAR, hãy kiểm tra chính artifact cuối cùng được triển khai. Dependency tree của build chỉ cho biết đầu vào của quá trình đóng gói; nó không chứng minh nội dung JAR cuối cùng không có class trùng hoặc resource lỗi.

## 8. Class loader và định danh kiểu

### 8.1. Cùng tên class không nhất thiết là cùng một kiểu

Trong JVM, định danh một class không chỉ dựa vào tên nhị phân. Class loader định nghĩa class cũng là một phần của identity. Hai class cùng tên được định nghĩa bởi hai class loader khác nhau có thể là hai kiểu khác nhau.

Điều này thường gặp trong:

- Application server chạy nhiều ứng dụng trong cùng JVM.
- Plugin system có class loader riêng.
- Framework hot reload hoặc module có vòng đời class loader riêng.
- Ứng dụng nạp nhiều phiên bản thư viện trong các class loader cô lập.

Ví dụ, object được tạo bởi `com.example.Model` trong class loader A không nhất thiết cast được sang `com.example.Model` được định nghĩa bởi class loader B. Ứng dụng có thể gặp `ClassCastException` dù hai class có cùng tên hiển thị.

### 8.2. Parent delegation và phạm vi cô lập

Class loader thường tìm class theo một chiến lược delegation. Mô hình parent-first phổ biến yêu cầu loader cha thử nạp class trước, sau đó loader con mới tìm trong phạm vi của mình. Một số framework dùng child-first hoặc quy tắc riêng để cô lập phiên bản thư viện.

Sự khác nhau về delegation có thể khiến cùng một ứng dụng nạp class từ nguồn khác nhau giữa các môi trường. Khi điều tra, cần ghi nhận cả tên class lẫn class loader đã định nghĩa class.

### 8.3. Class loader constraint và lỗi linkage

JVM có các ràng buộc để bảo đảm kiểu được chia sẻ qua ranh giới method và class loader không bị mâu thuẫn. Nếu các loader định nghĩa những kiểu cùng tên nhưng không đáp ứng ràng buộc cần thiết, JVM có thể từ chối liên kết hoặc ném lỗi linkage. Trong hệ thống plugin, hãy thiết kế API biên giới bằng các kiểu được chia sẻ từ loader cha hoặc module API chung, thay vì để mỗi plugin nạp một bản độc lập của kiểu trao đổi.

## 9. Điều tra class thực sự được nạp

### 9.1. In nguồn class khi có thể chỉnh mã

Để biết một class được nạp từ đâu, có thể in `CodeSource`:

```java
import java.security.CodeSource;

static void printOrigin(Class<?> type) {
    CodeSource source = type.getProtectionDomain().getCodeSource();
    System.out.println("Class: " + type.getName());
    System.out.println("Loader: " + type.getClassLoader());
    System.out.println("Source: " + (source == null ? "unknown" : source.getLocation()));
}
```

`CodeSource` có thể không có giá trị hoặc không phản ánh mọi chi tiết của custom class loader. Dù vậy, nó là một cách kiểm tra nhanh hữu ích cho class được nạp từ JAR hoặc thư mục thông thường.

### 9.2. Bật class-loading log

Trên JDK 9 trở lên, có thể bật log nạp class:

```bash
java -Xlog:class+load=info -jar application.jar
```

Log giúp xác định class nào được nạp và nguồn của nó theo khả năng hiển thị của JVM. Với JDK 8, có thể dùng:

```bash
java -verbose:class -jar application.jar
```

Trong production, log class loading có thể khá nhiều. Hãy giới hạn thời gian hoặc lọc theo tên package/class khi thu thập để giảm lượng dữ liệu.

### 9.3. Xem thống kê class loader

Với tiến trình đang chạy, `jcmd` có thể cung cấp thống kê class loader:

```bash
jcmd <pid> VM.classloader_stats
```

Lệnh này hữu ích khi nghi ngờ nhiều class loader, plugin loader bị giữ lâu hoặc số lượng class tăng bất thường. Nó không thay thế việc xác định nguồn của một class cụ thể, nhưng giúp hiểu cấu trúc class loading của JVM.

## 10. Dùng `javap` để so sánh API và descriptor

`javap` đọc class file mà không cần chạy ứng dụng. Nó giúp xác nhận method/field nào thực sự tồn tại trong JAR đang kiểm tra.

### 10.1. Xem method và descriptor

```bash
javap -classpath billing-api.jar -p -s com.example.billing.PriceCalculator
```

- `-p` hiển thị cả thành viên không public.
- `-s` hiển thị descriptor của field và method.

Ví dụ output có thể cho thấy:

```text
public int calculateTotal(int, int);
  descriptor: (II)I
```

Nếu phiên bản runtime chỉ hiển thị:

```text
public long calculateTotal(long, long);
  descriptor: (JJ)J
```

thì đã có bằng chứng API nhị phân khác với điều mà client cũ yêu cầu.

### 10.2. Xem bytecode client

```bash
javap -classpath application.jar -c -v com.example.Checkout
```

Tìm `Methodref`, `InterfaceMethodref` hoặc instruction gọi method. Xác nhận tên class, tên method và descriptor trong constant pool. So sánh descriptor đó với output của `javap` trên JAR runtime.

### 10.3. Kiểm tra đúng artifact

Nếu dự án có nhiều thư mục build, nhiều container layer hoặc nhiều bản JAR, hãy chạy `javap` trên chính artifact đang được triển khai. Kiểm tra file trong local Maven cache không chứng minh runtime đang dùng file đó. Tương tự, kiểm tra class trong một JAR không đủ nếu class loader thực tế đã nạp bản cùng tên từ JAR khác.

## 11. Quy trình chẩn đoán lỗi thư viện không tương thích

Khi gặp `NoSuchMethodError` hoặc lỗi linkage khác, hãy đi theo trình tự:

1. **Đọc đầy đủ stack trace.** Ghi lại loại lỗi, class, method, descriptor nếu có, điểm gọi, `Caused by` và các thông báo trước đó.
2. **Xác định class loader và nguồn class.** Bật class-loading log hoặc in `CodeSource` nếu có thể. Xác nhận class nào được nạp và từ JAR/thư mục nào.
3. **Kiểm tra dependency runtime.** Dùng `mvn dependency:tree`, Gradle `dependencyInsight`, manifest, nội dung fat JAR và classpath thực tế.
4. **Đọc symbolic reference của client.** Dùng `javap -c -v` để xác định method/field và descriptor mà bytecode yêu cầu.
5. **Đọc API của class runtime.** Dùng `javap -p -s` trên đúng JAR đang được nạp để xác nhận method/field còn tồn tại, descriptor và visibility.
6. **Phân loại lỗi.** Xác định đó là thiếu method, thiếu field, thay đổi static/instance, thiếu implementation abstract, lỗi access, thiếu class hay verification.
7. **Sửa dependency hoặc build target.** Chọn phiên bản tương thích, loại bản trùng, điều chỉnh dependency mediation hoặc biên dịch lại toàn bộ client/plugin với API mục tiêu.
8. **Kiểm tra artifact triển khai.** Xác nhận classpath và JAR trong image/service giống với cấu hình đã kiểm thử.
9. **Chạy kiểm thử integration trên runtime thực tế.** Chạy ứng dụng bằng đúng JDK, class loader, module path và dependency set của môi trường triển khai.

Không nên xử lý `NoSuchMethodError` bằng cách bắt `LinkageError` rồi tiếp tục chạy như bình thường. Lỗi này cho thấy bytecode và API runtime không thống nhất; tiếp tục có thể làm ứng dụng ở trạng thái không đáng tin cậy.

## 12. Các cách khắc phục thường dùng

### 12.1. Đồng bộ dependency

Nếu ứng dụng cần method chỉ có trong phiên bản mới, bảo đảm phiên bản đó xuất hiện trong runtime classpath và không bị một dependency khác thay thế. Kiểm tra dependency tree và artifact đóng gói sau khi sửa.

### 12.2. Biên dịch lại client với API runtime mục tiêu

Nếu môi trường triển khai phải dùng thư viện cũ, có thể cần sửa mã nguồn để chỉ sử dụng API có trong phiên bản đó rồi biên dịch lại. Việc chỉ đổi tên dependency trong build file không đủ nếu bytecode vẫn tham chiếu descriptor mới.

### 12.3. Giữ API cũ khi phát triển thư viện

Nếu bạn phát triển thư viện dùng bởi nhiều ứng dụng, hãy cân nhắc giữ method cũ và thêm overload hoặc adapter khi có thể. Với thay đổi phá vỡ tương thích, phát hành major version mới, ghi rõ migration guide và cho client thời gian chuyển đổi.

### 12.4. Kiểm tra class loader trong plugin/container

Nếu các plugin cần phiên bản thư viện khác nhau, hãy xác định rõ ranh giới class loader và kiểu API được chia sẻ. Tránh để object từ một loader đi qua interface được định nghĩa độc lập trong loader khác. Khi cần chia sẻ kiểu, đặt API chung ở loader cha hoặc module chung được các plugin sử dụng.

### 12.5. Không sửa descriptor bằng tay

Không nên chỉnh bytecode hoặc constant pool thủ công chỉ để xóa lỗi `NoSuchMethodError`. Đổi descriptor trong client mà không chuyển đổi ngữ nghĩa, stack map, kiểu và lời gọi liên quan có thể tạo lỗi verification hoặc lỗi runtime khác. Hãy build lại từ nguồn hoặc dùng công cụ bytecode transformation có kiểm soát, sau đó kiểm thử artifact đầu ra.

## 13. Phòng ngừa lỗi binary linkage trong CI/CD

Một quy trình build và triển khai tốt nên:

- Khóa hoặc quản lý phiên bản dependency có chủ đích; tránh để dependency bắc cầu thay đổi không được kiểm soát.
- Kiểm tra dependency tree của cấu hình runtime, không chỉ compile classpath.
- Tạo artifact có thể tái lập và triển khai đúng artifact đã được kiểm thử.
- Kiểm tra nội dung fat JAR, shaded JAR hoặc thư mục `lib` để phát hiện class trùng.
- Chạy integration test với đúng JDK và dependency set của production.
- Với thư viện công khai, dùng công cụ kiểm tra binary compatibility giữa các phiên bản trước khi phát hành.
- Quản lý version API của plugin và host; kiểm thử plugin cũ với host mới nếu cần hỗ trợ tương thích ngược.
- Ghi lại nguồn class, phiên bản thư viện và phiên bản JVM trong thông tin chẩn đoán khi có sự cố.

Các kiểm tra tương thích tĩnh có thể phát hiện nhiều thay đổi API phá vỡ binary compatibility, nhưng không thể thay thế kiểm thử runtime. Reflection, service loading, dynamic proxy, method handle và custom class loader có thể tạo phụ thuộc mà công cụ phân tích tĩnh không nhìn thấy đầy đủ.

## 14. Liên hệ với các chủ đề JVM runtime khác

- **Class loading:** class loader quyết định định nghĩa nào được nạp. Nạp nhầm phiên bản có thể dẫn đến lỗi linkage dù JAR mong muốn vẫn tồn tại.
- **Verification:** bytecode sai kiểu hoặc cấu trúc có thể bị từ chối bằng `VerifyError` trước khi method chạy.
- **Resolution:** symbolic reference đến class, field và method được phân giải theo quy tắc JVM; lỗi thiếu hoặc không tương thích thường xuất hiện tại đây hoặc khi tham chiếu được sử dụng.
- **Initialization:** static initializer thất bại có thể khiến lần dùng class sau đó gặp `NoClassDefFoundError`; đây là một nguyên nhân khác với JAR bị thiếu.
- **JIT:** JIT tối ưu bytecode đã được chấp nhận và liên kết; nó không thể tự bổ sung method đã thiếu trong class runtime.
- **Memory và class unloading:** class loader bị giữ tham chiếu có thể ngăn class được unload, khiến metadata tiếp tục tồn tại và góp phần gây áp lực Metaspace.
- **Thread và JFR:** lỗi linkage có thể chỉ xuất hiện trong thread hoặc task lần đầu chạm tới call site; log và recording giúp xác định thời điểm cùng ngữ cảnh xảy ra.

## 15. Tự kiểm tra sau bài học

1. Vì sao một ứng dụng biên dịch thành công với JAR mới vẫn có thể ném `NoSuchMethodError` khi chạy với JAR cũ?
2. `NoSuchMethodError` và `AbstractMethodError` khác nhau ở điểm nào?
3. Vì sao đổi kiểu trả về của method có thể phá vỡ binary compatibility dù tên và tham số không đổi?
4. Phân biệt `ClassNotFoundException` và `NoClassDefFoundError`.
5. Một method vẫn tồn tại nhưng chuyển từ `public` thành `private`. Lỗi linkage nào có thể xảy ra?
6. Vì sao hai class cùng tên được nạp bởi hai class loader khác nhau có thể không tương thích kiểu?
7. Dùng `javap -p -s` và `javap -c -v` để so sánh descriptor mà client yêu cầu với descriptor thư viện runtime cung cấp.
8. Tại sao dependency tree của build chưa đủ để chứng minh classpath production không có JAR trùng?
9. Khi thấy `NoClassDefFoundError: Could not initialize class`, bạn cần tìm lỗi nào xảy ra trước đó?

## Ghi nhớ

`LinkageError` thường cho biết bytecode đã biên dịch đang dựa trên một class, method, field hoặc quyền truy cập không còn phù hợp với định nghĩa được JVM nạp. `NoSuchMethodError` là trường hợp method được tham chiếu theo tên và descriptor nhưng không tìm thấy trong runtime; các lỗi liên quan như `NoSuchFieldError`, `AbstractMethodError`, `IncompatibleClassChangeError`, `IllegalAccessError` và `NoClassDefFoundError` giúp phân loại nguyên nhân cụ thể hơn. Khi điều tra, hãy xác định đúng class loader và nguồn class, kiểm tra dependency runtime, so sánh descriptor bằng `javap`, rồi đồng bộ phiên bản hoặc build lại client. Biện pháp bền vững là kiểm thử trên đúng artifact và runtime sẽ triển khai.
