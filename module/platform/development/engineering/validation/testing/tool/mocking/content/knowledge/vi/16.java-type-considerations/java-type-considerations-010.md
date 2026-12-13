# Phạm vi package, classloader và Java Platform Module System

Khi viết unit test Java bằng Mockito, không phải lỗi nào cũng bắt nguồn từ `when(...)`, `verify(...)` hoặc cách khai báo mock. Một số lỗi xuất hiện **trước khi test chạy được**: compiler không thấy constructor, Mockito không tạo được mock của một kiểu, framework không truy cập được field bằng reflection, hoặc ứng dụng ném `ClassCastException` mặc dù hai class in ra cùng một tên.

Để chẩn đoán đúng, cần phân biệt **ba ranh giới khác nhau**:

1. **Phạm vi package và access modifier**: mã Java nào được phép nhìn thấy và gọi class, constructor, method hoặc field?
2. **Classloader**: runtime đang dùng đúng **cùng một kiểu Java** hay hai bản class có tên giống nhau nhưng được nạp bởi những classloader khác nhau?
3. **Java Platform Module System (JPMS)**: named module có quyền đọc module khác và có **export/open package** cho mã gọi hoặc framework reflection hay không?

Các ranh giới này liên quan nhưng **không thay thế nhau**. Đặt test vào cùng tên package chưa chắc giải quyết được lỗi module; `--add-opens` không cho phép source Java gọi một method `private`; còn hai class có cùng tên nhưng khác classloader không trở thành cùng kiểu chỉ vì chúng cùng package.

Bài học đặt các quy tắc ấy vào ngữ cảnh thiết kế test double, Mockito, JUnit 5 và dependency injection cho Java 17+. Mục tiêu không phải mở mọi package để test có thể can thiệp mọi thứ, mà là **thiết kế ranh giới dễ kiểm thử và sửa đúng nguyên nhân khi gặp lỗi**.

## 1. Mục tiêu học tập

Sau khi hoàn thành, bạn có thể:

1. Giải thích quyền truy cập `public`, `protected`, *package-private* và `private` trong Java.
2. Đặt test vào package thích hợp để kiểm thử các class/package-private port mà không buộc phải công khai API chỉ vì unit test.
3. Phân biệt **tên class** với **danh tính class ở runtime**, gồm binary name và defining classloader.
4. Nhận diện lỗi mock hoặc ép kiểu gây ra bởi nhiều classloader trong test runner, plugin system hoặc application server.
5. Phân biệt `requires`, `exports` và `opens` trong JPMS; hiểu khác nhau giữa **truy cập theo mã Java** và **truy cập reflection**.
6. Hiểu tác dụng và giới hạn của `--patch-module`, `--add-reads`, `--add-exports` và `--add-opens`.
7. Đọc thông tin `getClassLoader()`, `getModule()`, `getPackageName()` để chẩn đoán môi trường test.
8. Chọn thiết kế ít phụ thuộc vào công cụ: service thật, các port nhìn thấy được, mock đúng dependency, tránh mở module/reflective access quá rộng.

## 2. Ba lớp ranh giới ảnh hưởng đến một bài Mockito test

Hãy hình dung use case: `CheckoutService` gọi `TaxGateway` để lấy thuế. Test muốn tạo mock gateway rồi inject vào service thật.

```mermaid
flowchart TD
    T["CheckoutServiceTest"] --> A{"Java access: test có thấy kiểu và constructor?"}
    A -- "Không" --> E1["Compile error: inaccessible / not public"]
    A -- "Có" --> L{"Runtime: đúng Class object và classloader?"}
    L -- "Không" --> E2["ClassCastException / LinkageError / class not found"]
    L -- "Có" --> M{"JPMS: module đọc, export/open phù hợp?"}
    M -- "Không" --> E3["IllegalAccessError / InaccessibleObjectException / mock setup failure"]
    M -- "Có" --> R["Mockito tạo mock, SUT thật chạy, test assert/verify"]
```

Thứ tự trong sơ đồ là **trình tự suy nghĩ để chẩn đoán**, không phải ba bước kiểm tra độc lập mà JVM bắt buộc thực hiện theo thứ tự ấy. JPMS cũng tác động đến compile/linking; classloader cũng liên quan cơ chế phân giải class và quyền truy cập runtime.

| Câu hỏi | Cơ chế chủ yếu | Ví dụ triệu chứng |
| --- | --- | --- |
| Test nằm ngoài package có gọi được constructor không? | Java access modifier | `SomeClass is not public`, `constructor is not accessible` |
| Hai bản `com.acme.TaxGateway` có phải cùng interface không? | Classloader và type identity | `ClassCastException` dù tên class hiển thị giống nhau |
| Test module có đọc được production module không? | JPMS readability | Module không đọc được module chứa API |
| Framework dùng reflection vào field private có được không? | JPMS openness và Java reflection | `InaccessibleObjectException` |
| Mock chạy được có nghĩa behavior đúng không? | Kiểm thử nghiệp vụ | Cần `assertEquals` và `verify` phù hợp, không chỉ tạo mock thành công |

## 3. Quy tắc truy cập Java theo package

Java hỗ trợ bốn mức truy cập thành viên thông dụng:

| Modifier | Trong chính class | Class khác cùng package | Subclass ở package khác | Class không liên quan ở package khác |
| --- | --- | --- | --- | --- |
| `public` | Có | Có | Có | Có, khi type/module cũng cho phép |
| `protected` | Có | Có | Có, với **quy tắc truy cập protected** qua subclass | Không |
| *Package-private* (không ghi modifier) | Có | Có | Không chỉ vì là subclass | Không |
| `private` | Có, theo quy tắc nestmates của Java hiện đại | Không chỉ vì cùng package | Không | Không |

**Package-private** là trường hợp thiếu modifier:

```java
package com.acme.billing;

interface TaxGateway {                // Package-private interface
    long taxFor(String region, long subtotalVnd);
}

final class QuotePolicy {              // Package-private class
    static long combine(long subtotal, long tax) {
        return Math.addExact(subtotal, tax);
    }
}
```

Class ở `com.acme.billing` có thể gọi trực tiếp `TaxGateway` và `QuotePolicy`. Class ở `com.acme.billing.tests` thì **không**: đó là **package khác**, không phải package con theo nghĩa cấp quyền truy cập.

Đặc biệt, `com.acme.billing` và `com.acme.billing.internal` là hai tên package độc lập về access control. Dấu chấm chỉ biểu diễn tên, không mang quan hệ kế thừa quyền truy cập.

### Top-level class và member class

- Top-level type trong Java chỉ có thể là `public` hoặc package-private, không phải `protected` hay `private`.
- Field, method, constructor và nested type có quy tắc riêng theo modifier.
- Đặt file test trong cùng package **không** cho phép gọi trực tiếp method `private` của class đang kiểm thử.
- Một subclass khác package có thể truy cập thành viên `protected` trong những điều kiện Java quy định, nhưng không phải mọi biểu thức `someBase.protectedMethod()` đều hợp lệ.

Mockito có thể dùng cơ chế tạo mock/reflection/instrumentation để thực hiện các thao tác mà source Java thông thường không thể viết trực tiếp. Tuy nhiên, **có thể mock một class** không đồng nghĩa **test compile được khi gọi mọi method của nó**.

## 4. Ví dụ Java 17: kiểm thử package-private port từ cùng package

Giả sử production đặt hai class trong `src/main/java/com/acme/billing/`. Code dưới đây là ví dụ tự chứa về dependency injection:

### 4.1. Production code

```java
// src/main/java/com/acme/billing/TaxGateway.java
package com.acme.billing;

interface TaxGateway {
    long taxFor(String region, long subtotalVnd);
}
```

```java
// src/main/java/com/acme/billing/QuoteService.java
package com.acme.billing;

final class QuoteService {
    private final TaxGateway taxes;

    QuoteService(TaxGateway taxes) {
        this.taxes = java.util.Objects.requireNonNull(taxes);
    }

    long total(String region, long subtotalVnd) {
        if (region == null || region.isBlank() || subtotalVnd <= 0) {
            throw new IllegalArgumentException("Yêu cầu báo giá không hợp lệ");
        }
        long tax = taxes.taxFor(region, subtotalVnd);
        if (tax < 0) {
            throw new IllegalStateException("Thuế không hợp lệ");
        }
        return Math.addExact(subtotalVnd, tax);
    }
}
```

Lưu ý:

- `TaxGateway` và `QuoteService` đều package-private; constructor cũng package-private.
- Unit test không cần mở rộng visibility thành `public` chỉ vì muốn inject mock.
- `QuoteService` là **đối tượng thật**, còn `TaxGateway` là **dependency ngoài** cần cô lập.
- Nếu adapter phải tạo `QuoteService` ở package khác, kiến trúc production cần một factory công khai, interface công khai hoặc một ranh giới API thích hợp; không nên chọn package-private mà bỏ qua nhu cầu sử dụng thực tế.

### 4.2. Unit test cùng package

```java
// src/test/java/com/acme/billing/QuoteServiceTest.java
package com.acme.billing;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class QuoteServiceTest {
    @Mock TaxGateway taxes;

    @Test
    void tinhTongTuThueDuocStub() {
        QuoteService service = new QuoteService(taxes);
        when(taxes.taxFor("VN", 200_000L)).thenReturn(20_000L);

        long actual = service.total("VN", 200_000L);

        assertEquals(220_000L, actual);
        verify(taxes).taxFor("VN", 200_000L);
    }

    @Test
    void yeuCauSaiKhongGoiPort() {
        QuoteService service = new QuoteService(taxes);

        assertThrows(IllegalArgumentException.class,
                () -> service.total("", 200_000L));

        verifyNoInteractions(taxes);
    }
}
```

Với **dự án chạy trên classpath thông thường**, test ở cùng tên package `com.acme.billing` có thể truy cập các kiểu và constructor package-private như trên. Không cần `@InjectMocks` để gắn mock tự động; constructor injection thể hiện rõ dependency và dễ chẩn đoán hơn.

Nếu project dùng **named modules**, chỉ sao chép cùng dòng `package com.acme.billing;` trong một **test module riêng** chưa chắc hoạt động. JPMS có quy tắc về module, split packages và runtime package; cần xem phần 9–12.

## 5. Cùng tên package không đồng nghĩa cùng phạm vi ở mọi runtime

Trong project đơn giản, main code và test code thường được nạp cùng classloader hoặc ở cách bố trí mà test runner cho phép chúng chia sẻ runtime package. Nhưng ở plugin system, application server, OSGi hoặc test runner tùy chỉnh:

```text
Loader A: com.acme.billing.QuoteService
Loader A: com.acme.billing.TaxGateway

Loader B: com.acme.billing.QuoteServiceTest
Loader B: com.acme.billing.TaxGateway
```

Hai bên có thể in ra cùng chuỗi `"com.acme.billing.TaxGateway"` nhưng không nhất thiết là **cùng Class object**.

Đối với JVM, danh tính của một class/interface được xác định bởi **binary name và defining classloader**. Đối với quyền truy cập package-private tại runtime, tên package giống nhau **và** điều kiện runtime package/classloader phù hợp là rất quan trọng; JPMS đặt thêm các ràng buộc module liên quan.

Điều này lý giải vì sao:

- Test compile thành công nhưng runtime ném `IllegalAccessError` khi classloader bố trí khác.
- Một mock của interface được load bởi loader B không truyền được vào method đòi interface “cùng tên” từ loader A.
- Có thể gặp `ClassCastException` mà message trông như đang ép class về chính nó.
- `getClass().getName().equals(...)` không đủ để chứng minh hai object có cùng kiểu Java.

**Không nên tự tạo custom classloader** chỉ để chữa lỗi. Trước tiên hãy xác định vì sao có hai bản bytecode hoặc hai đường nạp class khác nhau.

## 6. Type identity: binary name + defining classloader

Ví dụ ý tưởng:

```text
com.acme.spi.PaymentPort (định nghĩa bởi PluginClassLoader@A)
com.acme.spi.PaymentPort (định nghĩa bởi AppClassLoader@B)

Tên nhị phân: giống nhau.
Class object: khác nhau.
Phép ép kiểu qua ranh giới: có thể thất bại.
```

Không phải `ClassLoader` nào “nhìn thấy class” cũng là **defining classloader** của class đó. Parent-delegation thường khiến loader con trả lại class đã được loader cha định nghĩa. Vì vậy, phải kiểm tra `SomeType.class.getClassLoader()` và `actual.getClass().getClassLoader()`, không chỉ đối tượng classloader được truyền vào `Class.forName(...)`.

### Công cụ chẩn đoán an toàn

```java
static void describeType(Class<?> type) {
    System.out.println("name   = " + type.getName());
    System.out.println("loader = " + type.getClassLoader());
    System.out.println("module = " + type.getModule());
    System.out.println("pkg    = " + type.getPackageName());
}

describeType(TaxGateway.class);
describeType(QuoteService.class);
```

Chú ý: `getClassLoader()` có thể trả `null` đối với kiểu được bootstrap classloader định nghĩa; đó **không** phải lỗi. `getModule().getName()` cũng có thể trả `null` nếu class thuộc unnamed module.

Khi cần kiểm tra một tham số thực tế có đúng kiểu kỳ vọng:

```java
Class<?> required = TaxGateway.class;
Object candidate = taxes; // Mock TaxGateway từ bài test.

assertTrue(required.isInstance(candidate));
```

Đoạn trên cần static import `org.junit.jupiter.api.Assertions.assertTrue` và chỉ là một phép kiểm tra kỹ thuật. Trong bài test `QuoteServiceTest` thông thường, Java type system đã bảo đảm điều này, không cần thêm assertion lặp lại.

### Đừng dùng tên class để ép kiểu

Điều kiện:

```java
candidate.getClass().getName().contains("TaxGateway")
```

không bảo vệ type identity. Mockito cũng có thể tạo proxy/subclass hoặc instrument class theo những cơ chế phụ thuộc mock maker. Nếu có lỗi classloader, hãy so sánh **`Class<?>` thật, loader và module**, không cố suy luận qua tên class sinh ra của Mockito.

## 7. Classloader và Mockito/Byte Buddy

Mockito cần tạo hoặc instrument một đối tượng sao cho nó **tương thích với kiểu mà code đang kiểm thử kỳ vọng**. Tùy mock maker và phiên bản, điều này có thể liên quan đến subclass generation, bytecode instrumentation và các cơ chế runtime khác.

Một số tình huống cần đặc biệt chú ý:

- Service trong plugin được load bởi classloader riêng, nhưng test lại mock interface từ một bản jar khác ở classloader ứng dụng.
- Có hai phiên bản thư viện chứa cùng một interface, một bản trong dependency của test và một bản do server cung cấp.
- Test runner “isolate” các module hoặc dùng classloader tùy chỉnh.
- Class được sinh động không nhìn thấy một dependency cần thiết, hoặc Mockito không thể instrument class theo cấu hình đang chạy.

**Cách xử lý ưu tiên:** thống nhất nguồn định nghĩa những interface/DTO đi qua ranh giới, để classloader phía cần dùng có thể **chia sẻ đúng type identity**. Nếu plugin cần một SPI chung, thường nên đặt interface ở module/library chung do một classloader có thể được các phía sử dụng, thay vì đóng gói thêm một bản độc lập của SPI trong từng plugin.

Không có công thức “thêm `--add-opens` là hết lỗi classloader”: `--add-opens` xử lý **truy cập reflection qua ranh giới module**, không hợp nhất hai `Class<?>` khác loader.

## 8. Java Platform Module System bổ sung ranh giới gì?

Từ Java 9, JPMS định nghĩa **named modules** thông qua `module-info.java`. Module khai báo phụ thuộc và quyết định package nào được xuất ra bên ngoài.

Ví dụ:

```java
// src/main/java/module-info.java
module com.acme.checkout {
    exports com.acme.checkout.api;
}
```

Giả sử module có:

```text
com.acme.checkout
├── com.acme.checkout.api          (public API, được export)
└── com.acme.checkout.internal     (implementation, không export/open)
```

Một class `public` trong `com.acme.checkout.internal` **không mặc nhiên được module khác truy cập** chỉ vì class được khai báo `public`. Package chứa nó phải được export phù hợp và bên gọi phải có quan hệ readability.

Ngược lại, một package đã được export **không làm các thành viên `private` hay package-private trở thành public**. JPMS là lớp kiểm soát **bổ sung**, không xóa quy tắc truy cập của Java.

### Named module và unnamed module

- Code trên **module path** có thể được tổ chức thành các **named modules** với `module-info.java`.
- Code thường đặt trên **classpath** thuộc một hoặc các **unnamed modules** (gắn với classloader), có cơ chế truy cập khác với named modules.
- Module có thể ở chế độ *open module*, nhưng mở toàn bộ package để reflection là một lựa chọn rộng, không nên xem là mặc định cho ứng dụng.

Vì thế, một test chạy được trên classpath chưa chắc chạy y nguyên khi chuyển sang module path.

## 9. requires, exports và opens: ba khái niệm không được nhầm

| Khai báo | Mục đích | Không tự động làm gì? |
| --- | --- | --- |
| `requires other.module;` | Module hiện tại **đọc** module khác | Không mở mọi package của module kia |
| `exports com.acme.api;` | Cho module khác truy cập **public types** trong package qua Java API | Không cho deep reflection vào private field |
| `exports com.acme.api to friend.module;` | Export có giới hạn tới module được nêu | Không mở package cho các module khác |
| `opens com.acme.internal;` | Cho phép **deep reflection** vào package tại runtime theo quy tắc phù hợp | Không cấp quyền truy cập source code như `exports` |
| `opens com.acme.internal to test.module;` | Mở package cho reflection của module đích cụ thể | Không cấp quyền cho mọi caller |
| `open module com.acme.checkout { ... }` | Mở các package của module cho reflection | Không tự động biến private thành public ở cú pháp Java |

Ví dụ module-info minh họa, các tên module đích phải tồn tại trong cách chạy thực tế:

```java
module com.acme.checkout {
    exports com.acme.checkout.api;

    // Chỉ minh họa khi thực sự cần test bằng reflection:
    opens com.acme.checkout.internal to com.acme.checkout.tests;
}
```

`exports` dành cho truy cập public API thông thường; `opens` dành cho trường hợp framework dùng reflection cần vượt qua encapsulation. Việc cho phép `setAccessible(true)` bằng `opens` không khiến câu lệnh trực tiếp `new InternalClass()` từ package/module khác tự nhiên compile được.

**Ghi nhớ:** để dùng một `public` API ở module khác, phía gọi cần **đọc module chứa API** và package cần **được export** tới phía gọi; để dùng reflection sâu với kiểu/thành viên không public, package cần **được mở (open)** cho module thực hiện reflection.

## 10. Tại sao JUnit 5 hoặc Mockito có thể vướng JPMS?

JUnit 5 thường tạo instance test, phát hiện method `@Test` và xử lý lifecycle/extension bằng reflection. Mockito có thể tạo mock, instrument class, thiết lập field `@Mock` hoặc hỗ trợ các cơ chế như spy/constructor mocking.

Khi package chứa test hoặc code production nằm trong named module **chưa mở theo nhu cầu của framework**, lỗi có thể xuất hiện ở bước test discovery, khởi tạo fixture hoặc mock setup.

Triệu chứng thường gặp:

```text
java.lang.reflect.InaccessibleObjectException:
  Unable to make ... accessible:
  module ... does not "opens ..." to ...
```

Hoặc một thông báo Mockito dạng:

```text
MockitoException: Cannot mock this class
```

**Không kết luận mọi lỗi Mockito đều là lỗi `opens`.** Thông báo “Cannot mock this class” cũng có thể liên quan mock maker, Byte Buddy/agent, classloader, JVM, loại type hoặc các giới hạn instrumentation. Phải đọc **nguyên nhân gốc (`Caused by`)** trước khi thay flags.

Ngược lại, nếu compiler báo không thấy type package-private, thêm `opens` không giải quyết được: đó là bài toán **Java access** hoặc cách tổ chức source/module.

## 11. Cùng package trong JPMS: khác với cùng package trên classpath

Giả sử:

```text
Production named module: com.acme.checkout
  com.acme.checkout.internal.QuoteService

Test named module: com.acme.checkout.tests
  com.acme.checkout.internal.QuoteServiceTest
```

Dù cả hai source ghi `package com.acme.checkout.internal;`, chúng **không nên được xem như một runtime package duy nhất** khi nằm ở hai named modules tách biệt. JPMS có hạn chế đối với **split packages** và resolution của modules; xây dựng test theo kiểu “cùng package nhưng module khác” dễ gặp lỗi compilation hoặc module resolution.

Hai chiến lược cần phân biệt:

**Chiến lược A — Test trong cùng module bằng patching**

- Công cụ build/test có thể biên dịch hoặc gắn class test như **phần bổ sung của production module**.
- `--patch-module` là một cơ chế ở JVM/toolchain để đưa class/resource trên path vào module đã định danh.
- Khi test trở thành phần của module phù hợp, việc truy cập package-private có thể hoạt động theo cấu hình compilation/runtime tương ứng.
- Framework test và thư viện mock vẫn cần các quan hệ readability/openness thích hợp.

**Chiến lược B — Test như module độc lập qua public API**

- Test import những package đã `exports`, dùng public port/constructor hoặc factory được thiết kế cho consumer.
- Không cố vượt qua package-private trong module khác bằng cách chỉ đổi tên package test.
- Dùng integration/contract test nếu muốn kiểm tra public boundary giữa modules.

Không có một lựa chọn tối ưu cho mọi project. Unit test nội bộ có thể phù hợp với patch module; kiểm thử contract giữa module thường nên đi qua API công khai.

## 12. Bốn tùy chọn JVM/toolchain hay gặp khi test JPMS

| Tùy chọn | Tác dụng chính | Giới hạn |
| --- | --- | --- |
| `--patch-module MOD=PATH` | Bổ sung class/resource từ path vào named module trong giai đoạn tương ứng | Không tự giải quyết readability/reflection cho mọi test framework |
| `--add-reads MOD=OTHER` | Bổ sung quan hệ **đọc module** | Không tự export/open package của OTHER |
| `--add-exports MOD/PACKAGE=TARGET` | Export package tới target bổ sung cho nhu cầu truy cập public API | Không mở private member cho deep reflection |
| `--add-opens MOD/PACKAGE=TARGET` | Mở package cho **deep reflection tại runtime** | Không biến private/package-private thành public ở source code |

Ví dụ **minh họa cú pháp**, không phải lệnh chạy đầy đủ cho mọi dự án:

```text
--add-opens com.acme.checkout/com.acme.checkout.internal=ALL-UNNAMED
--add-exports com.acme.checkout/com.acme.checkout.api=ALL-UNNAMED
--add-reads com.acme.checkout=ALL-UNNAMED
--patch-module com.acme.checkout=build/classes/java/test
```

Ở đây `ALL-UNNAMED` chỉ các **unnamed modules**. Nếu JUnit/Mockito hoặc test code chạy như **named module**, target phải phù hợp với **tên module thực tế**, không thể mặc định `ALL-UNNAMED` sẽ áp dụng.

Những dòng trên là **ví dụ độc lập về flag**, không khuyên bật cả bốn cho một test run. Đường dẫn `build/classes/java/test` chỉ minh họa một đầu ra build có thể có; Maven, Gradle và IDE có layout và cơ chế điều phối khác nhau. Thêm `--patch-module` ở runtime cũng không thay thế việc **biên dịch** test với cấu hình module phù hợp.

### Khi nào dùng từng flag?

1. Source test không truy cập được type package-private → xem lại **same package và cách gắn test vào module**, không mở reflection bừa bãi.
2. Module test không đọc production module → xem `requires`/`--add-reads`.
3. Test cần gọi public API thuộc package chưa export → xem `exports`/`--add-exports` và bảo đảm readability.
4. Framework dùng reflection vào thành viên không public và JVM từ chối → xem `opens`/`--add-opens` cho **đúng package và đúng target module**.
5. Lỗi type identity/classloader → xem lại dependency graph và classloader, không xem module flags là cách duy nhất.

**Nguyên tắc tối thiểu:** mở **package cụ thể cho đúng bên cần truy cập**, chỉ khi thật sự cần. Đừng bắt đầu bằng `--add-opens java.base/java.lang=ALL-UNNAMED` hoặc `open module` toàn hệ thống chỉ để loại bỏ một lỗi chưa xác định nguyên nhân.

## 13. Ví dụ thiết kế public port để tránh phải mở nội bộ

Nếu component cần được gọi từ module khác, một thiết kế hợp lý là công khai **hợp đồng** và giữ implementation ở trong:

```java
// com/acme/billing/api/TaxPort.java
package com.acme.billing.api;

public interface TaxPort {
    long taxFor(String region, long subtotalVnd);
}
```

```java
// com/acme/billing/api/BillingService.java
package com.acme.billing.api;

public final class BillingService {
    private final TaxPort taxes;

    public BillingService(TaxPort taxes) {
        this.taxes = java.util.Objects.requireNonNull(taxes);
    }

    public long total(String region, long subtotalVnd) {
        if (region == null || region.isBlank() || subtotalVnd <= 0) {
            throw new IllegalArgumentException("Dữ liệu không hợp lệ");
        }
        return Math.addExact(
                subtotalVnd, taxes.taxFor(region, subtotalVnd));
    }
}
```

Module production:

```java
module com.acme.billing {
    exports com.acme.billing.api;
}
```

Test ở một module khác (được cấu hình đọc `com.acme.billing`) có thể dùng API công khai:

```java
package com.acme.billing.tests;

import com.acme.billing.api.BillingService;
import com.acme.billing.api.TaxPort;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class BillingServiceContractTest {
    @Test
    void tinhGiaQuaPublicPort() {
        TaxPort taxes = mock(TaxPort.class);
        BillingService service = new BillingService(taxes);
        when(taxes.taxFor("VN", 100_000L)).thenReturn(10_000L);

        assertEquals(110_000L, service.total("VN", 100_000L));
    }
}
```

Ví dụ này **không yêu cầu test truy cập field `private` hoặc method nội bộ** của `BillingService`. Nó kiểm tra hợp đồng công khai bằng SUT thật và một mock ở ranh giới. Đây thường là hướng dễ bảo trì khi project có nhiều named modules.

Không có nghĩa phải công khai mọi interface chỉ để unit test. Hãy dựa vào **kiến trúc sử dụng thực tế**: test nội bộ có thể dùng package-private và patching; giao tiếp giữa modules nên có API public/export phù hợp.

## 14. Mockito không xóa quy tắc visibility của ngôn ngữ

Một số nhận định sai dễ gặp:

| Nhận định | Đánh giá đúng |
| --- | --- |
| “Mockito mock được class thì test gọi được mọi private method.” | **Sai.** Java access và Mockito mockability là hai vấn đề khác nhau. |
| “Đặt test ở package có tên gần giống package production là đủ.” | **Sai.** Tên phải trùng chính xác; classloader/module còn ảnh hưởng ở runtime. |
| “`exports` cho phép framework dùng `setAccessible(true)` lên mọi field private.” | **Sai.** Deep reflection cần openness phù hợp. |
| “`opens` khiến compiler chấp nhận một type package-private từ module khác.” | **Sai.** Open không đồng nghĩa export/access modifier. |
| “Hai class cùng `getName()` chắc chắn ép kiểu được cho nhau.” | **Sai.** Phải xem defining classloader/type identity. |
| “`@InjectMocks` bỏ qua mọi ràng buộc module.” | **Sai.** Annotation này không thay thế quyền truy cập/khả năng reflection cần thiết. |
| “Mock maker hỗ trợ final thì sẽ mock được bất kỳ kiểu nào.” | **Sai.** Còn giới hạn về runtime, mock maker, instrumentation, module và thiết kế API. |

Mockito có nhiều cơ chế mock khác nhau tùy cấu hình và phiên bản. Một số cơ chế có khả năng xử lý `final`, static method hoặc constructor interception; điều đó **không nên được xem là cách thay thế** cho việc chia dependency rõ ràng. Khi gặp lỗi, hãy xác định **chính xác mock maker được dùng** và xem nguyên nhân gốc, thay vì đoán chỉ qua tên exception.

## 15. Chẩn đoán vấn đề bằng ba nhóm câu hỏi

### 15.1. Lỗi compile/access trước khi test chạy

Ví dụ:

```text
TaxGateway is not public in com.acme.billing;
cannot be accessed from outside package
```

Hỏi:

- Test có `package com.acme.billing;` đúng chính xác không?
- Constructor/method có package-private hay `private`?
- Có phải test đang ở package con như `com.acme.billing.test` không?
- Main/test có được biên dịch trong cấu hình module phù hợp không?

**Cách sửa:** sắp xếp test đúng package/module, hoặc thiết kế API public nếu đó là hợp đồng bên ngoài. Không dùng reflection chỉ để né một API thiết kế thiếu rõ ràng.

### 15.2. Lỗi classloader/type identity ở runtime

Ví dụ các nhóm lỗi:

```text
ClassCastException
LinkageError: loader constraint violation
ClassNotFoundException / NoClassDefFoundError
```

Hỏi:

- Có hai bản jar chứa cùng class/interface không?
- Plugin, test runner hay application server có classloader riêng không?
- Kiểu mà constructor/service đòi có đúng `Class<?>` với kiểu test dùng để mock không?
- Có lỗi nạp dependency bắc cầu hoặc bị shading/relocation không?

**Cách sửa:** thống nhất bản API chung và quan hệ classloader, loại bỏ dependency trùng không cần thiết, dùng classloader thích hợp; không chỉ sửa matcher hoặc ép kiểu cưỡng bức.

### 15.3. Lỗi module/reflection

Ví dụ:

```text
InaccessibleObjectException:
module com.acme.billing does not "opens com.acme.billing.internal"
to unnamed module ...
```

Hỏi:

- Package nào đang bị từ chối truy cập?
- Module **nào** là chủ sở hữu package?
- **Caller** thực hiện reflection thuộc named module hay unnamed module?
- Cần `exports` để gọi public API, hay `opens` để framework reflection?
- Có cấu hình `--patch-module`/`--add-reads` cần thiết cho test không?

**Cách sửa:** mở đúng package cho đúng caller hoặc đổi kiến trúc test để không phải reflection vào implementation nội bộ. Không thêm flag `--add-opens` rộng mà không đối chiếu thông báo lỗi.

## 16. Một helper chẩn đoán khi Mockito không nhận đúng kiểu

Trong một test fixture đang dùng Mockito, có thể log các đặc trưng runtime của một type và mock:

```java
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.mock;

TaxGateway gateway = mock(TaxGateway.class);
Class<?> contract = TaxGateway.class;
Class<?> generated = gateway.getClass();

System.out.println("contract.name = " + contract.getName());
System.out.println("contract.loader = " + contract.getClassLoader());
System.out.println("contract.module = " + contract.getModule());
System.out.println("mock.name = " + generated.getName());
System.out.println("mock.loader = " + generated.getClassLoader());
System.out.println("mock.module = " + generated.getModule());

assertTrue(contract.isInstance(gateway));
```

**Không tự động kết luận mock và contract phải có cùng `getClassLoader()`:** mock maker có thể tạo subclass/proxy bằng cơ chế riêng, nên loader của concrete mock class có thể khác. Điều quan trọng là JVM xác nhận `contract.isInstance(gateway)` và service thực sự nhận được object đúng contract.

Để kiểm tra kiểu parameter mà service kỳ vọng:

```java
Class<?> expectedParameter =
        QuoteService.class.getDeclaredConstructors()[0]
                .getParameterTypes()[0];

assertSame(TaxGateway.class, expectedParameter);
```

Ví dụ này dựa trên `QuoteService` có **một constructor** trong mục 4; nếu class có nhiều constructor, chọn đúng chữ ký thay vì index `0`. Cần static import `org.junit.jupiter.api.Assertions.assertSame`.

Log chỉ nên dùng khi chẩn đoán lỗi môi trường; không cần thêm nhiều assertion reflection vào các unit test nghiệp vụ vốn đã chạy ổn.

## 17. Các bẫy khi kết hợp JPMS với reflection hoặc instrumentation

### 17.1. Đừng mở package production chỉ để kiểm thử private helper

Nếu unit test chỉ có thể bảo vệ một công thức bằng cách gọi private method qua reflection, hãy cân nhắc:

- Kiểm thử thông qua **public/package-private behavior** được thiết kế có chủ đích.
- Tách phép tính thuần thành một collaborator hoặc hàm dễ kiểm thử.
- Inject external port và dùng Mockito tại ranh giới phụ thuộc.

Mở module quá rộng có thể tăng khả năng truy cập nội bộ của code khác mà không đem lại giá trị kiểm thử tương xứng.

### 17.2. Đừng sửa tất cả lỗi bằng `@InjectMocks`

`@InjectMocks` hỗ trợ lắp dependency trong một số tình huống nhưng có quy tắc lựa chọn constructor/field/setter của nó; nó không bảo đảm mọi đường code sẽ được inject hay module access hợp lệ. Khi khó chẩn đoán, một constructor gọi tường minh như `new QuoteService(taxes)` thường rõ hơn.

### 17.3. Đừng giả định tất cả type đều mock được ở mọi JDK

Mockability của `final` class, record, interface sealed hoặc các kiểu đặc biệt có thể phụ thuộc mock maker và môi trường. Nên ưu tiên **value object thật** cho record/DTO và mock các interface mô tả phụ thuộc ngoài.

Nếu gặp lỗi từ Byte Buddy hoặc agent, hãy đọc `Caused by` và thông tin JVM/mock maker. Việc bật inline mock maker có thể đòi khả năng instrumentation và tương thích với môi trường đang chạy; các yêu cầu cụ thể khác nhau theo phiên bản.

### 17.4. Không dùng `--add-opens` như giải pháp classloader

Nếu hai kiểu được định nghĩa bởi hai loader khác nhau, mở package chỉ làm thay đổi **quyền reflection**, không sửa identity. Hãy xem dependency graph, classloader delegation, classpath/module-path và cách chia sẻ SPI.

### 17.5. Test chạy được trong IDE nhưng lỗi ở CI

IDE, Maven, Gradle và CI có thể khác nhau ở:

- Classpath so với module path;
- Thứ tự hoặc phiên bản jar;
- Cấu hình `--patch-module`, `--add-opens`, `--add-reads`;
- Phiên bản JDK, plugin test, Mockito/mock maker;
- Classloader isolation hoặc test fork.

So sánh **lệnh Java thực tế** và **nguyên nhân gốc** thay vì chỉ so sánh đoạn mã test. Giữ cấu hình test được quản lý nhất quán trong build thay vì flags thủ công chỉ nằm ở IDE cá nhân.

## 18. Checklist chọn thiết kế và xử lý lỗi

| Tình huống | Ưu tiên thực hành |
| --- | --- |
| Test class package-private trong dự án classpath | Đặt test đúng **cùng package**, inject mock qua constructor |
| Test public contract từ module khác | Dùng API đã `exports`, bảo đảm module readability |
| Test nội bộ của một named module | Cấu hình patch module/test module phù hợp với build; chỉ mở package nếu framework cần |
| Test muốn đọc private field bằng reflection | Ưu tiên test behavior; nếu bắt buộc, mở đúng package/target |
| Lỗi `ClassCastException` với tên type giống nhau | Xem `Class<?>`, defining classloader, jar trùng, module |
| Mockito báo không mock được type | Xem cause, mock maker, JDK, type và module access |
| Một private helper quá khó kiểm thử | Tách logic/đưa dependency qua port, không mặc định dùng spy/reflection |
| Test phải bật hàng loạt flags JPMS mới chạy | Xem lại kiến trúc module và test runner trước khi mở rộng tiếp |

Một quy trình xử lý hiệu quả:

1. **Đọc lỗi đầu tiên và nguyên nhân gốc.** Xác định là compile/access, classloader, module/reflection hay mock maker.
2. **Xác định type và package thật.** Nhớ rằng package con không có quyền đặc biệt.
3. **Kiểm tra classloader/module runtime** nếu lỗi chỉ xuất hiện khi chạy.
4. **Tìm ranh giới API thích hợp.** Test qua service thật và mock port nếu có thể.
5. **Chỉ thêm flag/module directive tối thiểu** khi có bằng chứng rõ package/target nào cần.
6. **Giữ unit test hướng vào hành vi:** assert kết quả và verify đúng tương tác nghiệp vụ, không kiểm chứng chi tiết classloader ở mọi test.

## 19. Bài tập thực hành

### Bài tập A — Package-private và Mockito

Cho package `com.example.orders` với `OrderService` và `OrderRepository` package-private. `OrderService.create(id)` phải gọi `OrderRepository.insert(id)` và trả trạng thái thành công.

1. Viết test JUnit 5 cùng package `com.example.orders`, inject `@Mock OrderRepository` qua constructor, assert kết quả và `verify(...)`.
2. Chuyển file test sang package `com.example.orders.test`. Dự đoán lỗi compile nào xảy ra nếu không sửa access modifier.
3. Đề xuất hai giải pháp: đưa test về cùng package, hoặc thiết kế public API phù hợp nếu consumer ở package khác cần gọi thật.
4. Nếu mã dùng named module, giải thích vì sao “cùng dòng `package` trong hai module riêng” không phải bảo đảm sẽ hoạt động.

### Bài tập B — Đọc thông báo lỗi JPMS

Giả sử test runner báo:

```text
module com.example.orders does not "opens com.example.orders.internal"
to unnamed module ...
```

Hãy chỉ ra:

- Package nào bị từ chối truy cập?
- Module chủ sở hữu package là gì?
- Caller thuộc named hay unnamed module?
- Nếu bắt buộc dùng reflection ở runtime, flag nào **có thể** xử lý đúng ranh giới đó?
- Vì sao `--add-exports` không phải thay thế hoàn toàn cho `--add-opens`?

Gợi ý cú pháp cho **trường hợp caller thuộc unnamed module**:

```text
--add-opens com.example.orders/com.example.orders.internal=ALL-UNNAMED
```

Đừng áp dụng flag khi lỗi thực ra là source Java gọi package-private class từ package khác.

### Bài tập C — Classloader và type identity

Một plugin trả `Object` mà `getClass().getName()` là `"com.example.spi.Command"`. Service cố ép nó sang `com.example.spi.Command` nhưng ném `ClassCastException`.

1. Vì sao hai tên giống nhau chưa chứng minh cùng type?
2. Hãy ghi ra thông tin cần log cho **kiểu yêu cầu** và **object thực tế**: `Class<?>`, defining classloader, module.
3. Vì sao thêm `--add-opens` không làm hai `Class<?>` thành một?
4. Cần chia sẻ interface/DTO SPI theo classloader như thế nào để tránh đóng gói trùng kiểu?

### Bài tập D — Chọn mức kiểm thử

`CheckoutService` có một private method tính chiết khấu, một repository và một publisher. Test hiện dùng reflection để gọi private method, phải mở module và mock static helper.

Hãy refactor trên giấy: đưa phép tính chiết khấu thành **logic thuần có đầu vào rõ ràng**, để service thật sử dụng nó, còn repository/publisher được inject qua port. Viết hai nhóm test:

- Unit test cho phép tính thuần: assert giá trị và ranh giới, không cần Mockito.
- Unit test orchestration: mock hai port, assert kết quả và verify phát sự kiện đúng; không truy cập private helper qua reflection.

Giải thích trường hợp nào **không còn cần** `--add-opens` sau refactor.

## 20. Tổng kết

**Package, classloader và JPMS bảo vệ ba khía cạnh khác nhau của hệ thống Java.** Package/access modifier kiểm soát code nào được phép gọi thành viên; classloader là một phần của **danh tính kiểu ở runtime**; JPMS bổ sung các quan hệ readability, export và openness giữa named modules.

Với Mockito, hãy ưu tiên **service thật + mock đúng dependency tại ranh giới**, dùng API hoặc package-private access được thiết kế có chủ đích, và chỉ cấu hình module/reflective access khi môi trường thực sự yêu cầu. Khi gặp lỗi, đừng đoán rằng “Mockito hỏng”: xác định xem vấn đề là **quyền Java**, **classloader**, **module** hay **mock maker**, rồi sửa đúng lớp ranh giới.

Thiết kế như vậy giúp unit test vừa có thể chạy trên môi trường build hiện tại, vừa ít phụ thuộc vào cấu trúc nội bộ của framework khi nâng cấp JDK, tổ chức lại module hoặc refactor ứng dụng.
