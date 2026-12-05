# Annotation trên package qua package-info.java

## 1. Vì sao cần annotation ở cấp package?

Khi nhiều lớp cùng thuộc một nhóm chức năng, một số thông tin mô tả **toàn bộ package** có thể hữu ích hơn việc lặp lại cùng một annotation trên từng lớp. Ví dụ, trong hệ thống Java có package `com.example.orders`, nhóm phát triển muốn ghi nhận:

- Nhóm chịu trách nhiệm bảo trì package.
- Chu kỳ rà soát thiết kế hoặc tài liệu.
- Các nhóm cần tham gia review thay đổi liên quan.

Thông tin này có thể được khai báo một lần bằng **package-level annotation**, đặt trên khai báo `package` trong tệp `package-info.java`.

Java 5 đã đưa annotation tùy chỉnh vào ngôn ngữ, bao gồm annotation cho package. Kỹ thuật này vẫn phù hợp trong Java hiện đại: các công cụ biên dịch, phân tích mã, sinh tài liệu và chương trình dùng reflection có thể đọc siêu dữ liệu theo một hợp đồng xác định. Điểm quan trọng là **annotation mô tả metadata; sự hiện diện của annotation không tự thực thi kiểm tra, phân quyền, logging hay chính sách vận hành**.

Bài thuộc chương **Annotation** của module `JAVA_VERSION_JAVA5`. Nội dung tập trung vào cơ chế `package-info.java`, những API chuẩn còn sử dụng được và cách tổ chức an toàn trong dự án Java ngày nay.

## 2. Tệp package-info.java chứa gì?

Một tệp `package-info.java` có thể chứa:

1. Khối **Javadoc** mô tả ý nghĩa, phạm vi và quy ước sử dụng của package.
2. Một hoặc nhiều **annotation gắn với khai báo package**, nếu cần.
3. Khai báo `package some.name;`, theo sau là các khai báo `import` phục vụ annotation hoặc tài liệu nguồn.

Ví dụ khái quát:

```java
/**
 * Chứa các API liên quan đến xử lý đơn hàng.
 *
 * <p>Thay đổi trong package này cần được rà soát theo quy ước của nhóm.</p>
 */
@PackagePolicy(owner = "order-platform", reviewIntervalDays = 30)
package com.example.orders;

import com.example.meta.PackagePolicy;
```

Ở ví dụ này, `@PackagePolicy(...)` nằm **ngay trước câu lệnh `package`**. Annotation áp dụng cho package `com.example.orders`, không áp dụng riêng cho một lớp cụ thể.

Cấu trúc thư mục thông thường:

```text
src/
└── com/
    └── example/
        ├── meta/
        │   └── PackagePolicy.java
        └── orders/
            ├── package-info.java
            ├── OrderService.java
            └── OrderValidator.java
```

Tên `package-info.java` là quy ước tiêu chuẩn được Java khuyến nghị để lưu thông tin cấp package. Tệp có thể chỉ chứa Javadoc và khai báo `package` khi không cần annotation; không phải tự tạo một lớp có tên `PackageInfo`.

**Lưu ý về vị trí:** phần `import` trong tệp Java nằm **sau khai báo package**, kể cả khi tên annotation xuất hiện trước dòng `package`. Trình biên dịch vẫn có thể phân giải tên annotation qua các `import` của cùng compilation unit.

## 3. Khai báo một annotation chỉ dành cho package

Để tạo annotation tùy chỉnh, sử dụng `@interface` và các meta-annotation thuộc `java.lang.annotation`:

```java
package com.example.meta;

import java.lang.annotation.Documented;
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Documented
@Target(ElementType.PACKAGE)
@Retention(RetentionPolicy.RUNTIME)
public @interface PackagePolicy {
    String owner();
    int reviewIntervalDays() default 90;
    String[] reviewers() default {};
}
```

Giải thích:

| Thành phần | Ý nghĩa | Điều cần nhớ |
| --- | --- | --- |
| `@interface PackagePolicy` | Khai báo một kiểu annotation | Dùng tên `PackagePolicy` ở vị trí gắn annotation |
| `@Target(ElementType.PACKAGE)` | Chỉ cho phép dùng ở khai báo package | Trình biên dịch phát hiện nếu gắn lên lớp, phương thức, trường |
| `@Retention(RetentionPolicy.RUNTIME)` | Lưu metadata để truy cập khi chạy | Cần thiết cho ví dụ sử dụng reflection bên dưới |
| `@Documented` | Yêu cầu công cụ tài liệu thích hợp thể hiện annotation | Không thay thế cho Javadoc diễn giải của package |
| `String owner();` | Phần tử bắt buộc | Phải truyền `owner = "..."` khi sử dụng |
| `int reviewIntervalDays() default 90;` | Phần tử tùy chọn | Nếu bỏ qua, giá trị đọc được là `90` |
| `String[] reviewers() default {};` | Phần tử mảng tùy chọn | Có thể truyền một hoặc nhiều chuỗi hằng |

**`ElementType.PACKAGE` là điểm phân biệt quan trọng nhất.** Khi annotation có target này, khai báo dưới đây hợp lệ:

```java
@PackagePolicy(owner = "order-platform")
package com.example.orders;

import com.example.meta.PackagePolicy;
```

Nhưng cách này không hợp lệ:

```java
// @PackagePolicy(owner = "order-platform")
// public class OrderService { }
// Lỗi biên dịch: PackagePolicy không áp dụng cho TYPE.
```

Không nên bỏ `@Target` nếu thiết kế yêu cầu rõ ràng rằng annotation chỉ dành cho package. Thiếu `@Target` có thể khiến annotation được gắn tại những vị trí ngoài ý định thiết kế.

## 4. Ví dụ hoàn chỉnh: khai báo và đọc annotation ở runtime

Ví dụ dưới đây sử dụng **bốn tệp Java** và thư viện chuẩn, không phụ thuộc framework. Các đoạn mã là một chương trình thống nhất.

### 4.1. Bố cục mã nguồn

```text
src/
└── demo/
    ├── App.java
    ├── meta/
    │   └── PackagePolicy.java
    └── orders/
        ├── package-info.java
        └── OrderService.java
```

### 4.2. Tệp 1 — Định nghĩa annotation

`src/demo/meta/PackagePolicy.java`:

```java
package demo.meta;

import java.lang.annotation.Documented;
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Documented
@Target(ElementType.PACKAGE)
@Retention(RetentionPolicy.RUNTIME)
public @interface PackagePolicy {
    String owner();
    int reviewIntervalDays() default 90;
    String[] reviewers() default {};
}
```

Kiểu annotation là `public` để package `demo.orders` có thể sử dụng. Đây là một định nghĩa Java bình thường và có thể được tham chiếu từ nhiều package.

### 4.3. Tệp 2 — Gắn annotation vào package

`src/demo/orders/package-info.java`:

```java
/**
 * Cung cấp các thao tác và quy tắc nghiệp vụ cho đơn hàng.
 *
 * <p>Các thay đổi trong package này được rà soát theo
 * chính sách review khai báo bởi PackagePolicy.</p>
 */
@PackagePolicy(
    owner = "commerce-team",
    reviewIntervalDays = 30,
    reviewers = {"api-review", "security-review"}
)
package demo.orders;

import demo.meta.PackagePolicy;
```

Từ góc nhìn ngôn ngữ:

- `package demo.orders;` định danh **chính package** được chú thích.
- `@PackagePolicy(...)` gắn metadata cho package `demo.orders`.
- `owner` là phần tử bắt buộc; `reviewIntervalDays` và `reviewers` được cung cấp tường minh dù có giá trị mặc định.
- Khối Javadoc là phần giải thích cho người đọc tài liệu; không cần reflection để đọc nó như annotation.

### 4.4. Tệp 3 — Một lớp thông thường trong package

`src/demo/orders/OrderService.java`:

```java
package demo.orders;

public final class OrderService {
    public String confirm() {
        return "Order confirmed";
    }
}
```

Không cần lặp lại `@PackagePolicy` trên lớp. Lớp thuộc package theo khai báo `package demo.orders;`, còn annotation cấp package nằm trong `package-info.java`.

### 4.5. Tệp 4 — Đọc metadata bằng reflection

`src/demo/App.java`:

```java
package demo;

import demo.meta.PackagePolicy;
import demo.orders.OrderService;
import java.util.Arrays;

public final class App {
    public static void main(String[] args) {
        Package pkg = OrderService.class.getPackage();

        PackagePolicy policy = pkg.getAnnotation(PackagePolicy.class);
        if (policy == null) {
            throw new IllegalStateException(
                "Thiếu PackagePolicy cho " + pkg.getName()
            );
        }

        System.out.println("package=" + pkg.getName());
        System.out.println("owner=" + policy.owner());
        System.out.println("reviewIntervalDays=" + policy.reviewIntervalDays());
        System.out.println("reviewers=" + Arrays.toString(policy.reviewers()));
        System.out.println(
            "onClass=" + OrderService.class.isAnnotationPresent(PackagePolicy.class)
        );
    }
}
```

`OrderService.class.getPackage()` lấy đối tượng `java.lang.Package` tương ứng với package của lớp. `Package` triển khai `AnnotatedElement`, vì vậy có thể dùng `getAnnotation` hoặc `isAnnotationPresent` để kiểm tra annotation ở **cấp package**.

Ở dòng cuối, `OrderService.class.isAnnotationPresent(PackagePolicy.class)` trả về `false`: annotation đã được gắn trên **package**, nên không tự xuất hiện thành annotation của từng lớp.

### 4.6. Biên dịch, chạy và kết quả

Từ thư mục chứa `src`, dùng JDK hỗ trợ Java 5 trở lên:

```bash
mkdir out
javac -d out src/demo/meta/PackagePolicy.java src/demo/orders/package-info.java src/demo/orders/OrderService.java src/demo/App.java
java -cp out demo.App
```

Kết quả dự kiến:

```text
package=demo.orders
owner=commerce-team
reviewIntervalDays=30
reviewers=[api-review, security-review]
onClass=false
```

Khi dùng Maven, Gradle hoặc IDE, hãy để `package-info.java` trong cùng source set với package tương ứng và chắc chắn quá trình build **đưa metadata của package vào đầu ra**. Với ví dụ biên dịch trực tiếp, `javac` tạo các tệp class cần thiết trong `out`; việc đóng gói ứng dụng cũng phải giữ thông tin annotation cấp package khi muốn đọc lúc chạy.

## 5. Phạm vi của annotation cấp package

### 5.1. Nó thuộc package, không thuộc mỗi lớp

Xét các lớp:

```text
demo.orders.OrderService
demo.orders.OrderValidator
demo.orders.internal.CacheHelper
```

`OrderService` và `OrderValidator` cùng thuộc `demo.orders`. `CacheHelper` thuộc `demo.orders.internal`, là **một package khác**.

Một annotation trên `demo.orders`:

- Có thể được tra cứu qua `OrderService.class.getPackage()` hoặc `OrderValidator.class.getPackage()`.
- Không trở thành annotation trực tiếp trên `OrderService.class`, `OrderValidator.class` hay phương thức của chúng.
- **Không tự áp dụng cho `demo.orders.internal`**. Package con theo cách đặt tên không thừa kế metadata của package cha.

Nếu `demo.orders.internal` cũng cần `@PackagePolicy`, hãy khai báo riêng ở `demo/orders/internal/package-info.java` và định nghĩa giá trị thích hợp.

Điều này đặc biệt quan trọng khi công cụ muốn kiểm tra tất cả package có annotation: **không được giả định một package được chú thích thì toàn bộ package có tiền tố tên giống nó cũng đã được chú thích**.

### 5.2. `@Inherited` không làm package con kế thừa annotation

Meta-annotation `@Inherited` có ngữ nghĩa riêng liên quan tới việc tra cứu một annotation trên **khai báo lớp** qua quan hệ kế thừa lớp. Nó không biến cấu trúc tên package thành quan hệ kế thừa annotation.

Ví dụ, nếu có `demo.orders` và `demo.orders.internal`, việc thêm `@Inherited` vào kiểu `PackagePolicy` không làm metadata của `demo.orders` tự xuất hiện trên `demo.orders.internal`.

### 5.3. Một package nên có một nơi khai báo metadata

Một dự án thường có nhiều tệp `.java` cùng câu lệnh `package demo.orders;`, nhưng annotation **cấp package** nên được khai báo tập trung trong một `package-info.java`. Tránh đặt các package annotation trùng lặp trong nhiều compilation unit của cùng package: điều đó tạo cấu hình mâu thuẫn hoặc lỗi biên dịch.

`package-info.java` không thay thế câu lệnh `package` trong các tệp nguồn khác. Mỗi lớp vẫn khai báo package của mình theo cấu trúc mã nguồn bình thường.

## 6. Retention quyết định dữ liệu có đọc được lúc chạy hay không

`@Retention` xác định annotation được giữ lại tới giai đoạn nào:

| Chính sách | Trong nguồn | Trong `.class` | Reflection tại runtime |
| --- | --- | --- | --- |
| `RetentionPolicy.SOURCE` | Có | Không | Không |
| `RetentionPolicy.CLASS` | Có | Có | Không |
| `RetentionPolicy.RUNTIME` | Có | Có | **Có** |

Nếu không khai báo `@Retention`, mặc định là **`CLASS`**. Vì thế, định nghĩa:

```java
@Target(ElementType.PACKAGE)
public @interface PackageTag {
    String value();
}
```

có thể được sử dụng tại `package-info.java`, nhưng `pkg.getAnnotation(PackageTag.class)` sẽ **không đọc được annotation đó tại runtime** khi không có `RetentionPolicy.RUNTIME`.

Cách chọn:

- Nếu một công cụ hoặc annotation processor xử lý nguồn/metadata trong quá trình biên dịch, có thể sử dụng `SOURCE` hoặc `CLASS` tùy nhu cầu.
- Nếu ứng dụng cần `Package.getAnnotation(...)` khi chạy, chọn `RUNTIME`.
- Nếu annotation chỉ hỗ trợ sinh tài liệu, cân nhắc công cụ tài liệu cụ thể và chính sách retention phù hợp, không mặc định phải dùng `RUNTIME`.

**Không nhầm `@Documented` với `@Retention(RUNTIME)`.** `@Documented` liên quan đến cách trình bày annotation trong tài liệu API; nó không làm cho reflection đọc được annotation thiếu runtime retention.

## 7. package-info.java và tài liệu Javadoc

Một trong những giá trị ổn định của `package-info.java` là cung cấp **tài liệu cấp package**:

```java
/**
 * Các kiểu dữ liệu đầu vào cho nghiệp vụ đơn hàng.
 *
 * <p>Mọi API công khai trong package cần giữ hợp đồng nhất quán.</p>
 *
 * @since 1.0
 */
package demo.orders.dto;
```

Đoạn này **không cần annotation nào**. Khi tạo Javadoc từ nguồn, phần mô tả package giúp người đọc hiểu mục tiêu và quy ước của nhóm lớp.

Javadoc và annotation bổ sung cho nhau:

| Thành phần | Dùng để | Ai thường tiêu thụ |
| --- | --- | --- |
| Javadoc trước `package` | Mô tả bằng ngôn ngữ tự nhiên | Lập trình viên, tài liệu API |
| `@PackagePolicy(...)` | Dữ liệu có cấu trúc và kiểu kiểm tra được | Annotation processor, kiểm tra build, reflection |
| `@Documented` trên kiểu annotation | Yêu cầu đưa annotation vào tài liệu sinh ra khi thích hợp | Công cụ Javadoc |

Không nên dùng annotation với nhiều chuỗi dài để thay thế tài liệu diễn giải phức tạp. Giữ metadata ngắn gọn và máy có thể hiểu được; dùng Javadoc để trình bày bối cảnh, lý do và cách sử dụng.

## 8. Kiểu phần tử và dữ liệu phù hợp cho package annotation

Package annotation tuân theo **cùng quy tắc phần tử** như mọi annotation khác. Kiểu phần tử hợp lệ gồm primitive, `String`, `Class`, enum, kiểu annotation khác và mảng một chiều của những kiểu trên.

Ví dụ:

```java
enum DataClass {
    INTERNAL, CONFIDENTIAL
}

@Target(ElementType.PACKAGE)
@Retention(RetentionPolicy.RUNTIME)
@interface DataPolicy {
    DataClass classification();
    String[] reviewers() default {};
    boolean requiresReview() default true;
}
```

Tại nơi sử dụng:

```java
@DataPolicy(
    classification = DataClass.CONFIDENTIAL,
    reviewers = {"architecture", "security"},
    requiresReview = true
)
package demo.reports;

import demo.meta.DataClass;
import demo.meta.DataPolicy;
```

Đoạn này chỉ minh họa cú pháp; trong dự án thật, `DataPolicy` và `DataClass` cần được khai báo có khả năng truy cập từ package đang sử dụng, ví dụ dưới dạng kiểu `public` trong package `demo.meta`.

Các hạn chế cần nhớ:

- Giá trị `String`/primitive thông thường phải là **biểu thức hằng hợp lệ khi biên dịch**; không đọc trực tiếp biến môi trường hoặc gọi hàm runtime trong annotation.
- Không khai báo phần tử kiểu `List<String>`, `Map<String, Object>` hoặc đối tượng tùy ý.
- Không truyền `null` làm giá trị phần tử annotation.
- Các phần tử không có `default` phải được cung cấp trong nơi sử dụng.
- Với một phần tử chính tên `value`, có thể viết dạng rút gọn như `@PackageTag("orders")`.

Nếu một thuộc tính thay đổi theo môi trường triển khai, theo người dùng hoặc theo dữ liệu runtime, nên đưa nó vào cơ chế cấu hình động phù hợp. Package annotation không phải nơi chứa mật khẩu, token hoặc bí mật triển khai.

## 9. Dùng annotation processor hay reflection?

Cùng một annotation cấp package có thể được sử dụng ở các giai đoạn khác nhau:

| Cách xử lý | Thời điểm | Cách tiếp cận |
| --- | --- | --- |
| Annotation processing | Khi biên dịch | Bộ xử lý tìm metadata của `PackageElement`, kiểm tra quy ước hoặc sinh tài liệu/mã |
| Reflection | Khi chạy | Lấy `Package` từ một lớp đã nạp, rồi gọi `getAnnotation(...)` |
| Công cụ sinh tài liệu | Khi xử lý nguồn/Javadoc | Lấy mô tả và annotation cấp package để dựng tài liệu |

Một công cụ **kiểm tra bắt buộc mọi package nghiệp vụ đều có chủ sở hữu** có thể xử lý khi build. Cách này giúp phát hiện thiếu metadata sớm, trước khi triển khai ứng dụng.

Đọc bằng reflection phù hợp nếu ứng dụng thực sự cần tra cứu metadata lúc chạy, nhưng cần hiểu rằng:

- Runtime phải có thông tin annotation đã được biên dịch và đóng gói.
- Không phải mọi package đều có sẵn một lớp có thể nạp để làm điểm bắt đầu lấy đối tượng `Package`.
- Không có cơ chế trong `Package.getAnnotation(...)` tự quét tất cả classpath hoặc tự áp dụng chính sách nghiệp vụ.
- Các class loader hoặc module khác nhau có thể tạo những ngữ cảnh package khác nhau. Không nên coi tên chuỗi package là một định danh metadata toàn cục bất biến trên mọi class loader.

Do đó, nếu mục tiêu chỉ là **kiểm tra quy ước nguồn** hoặc **sinh tài liệu**, xử lý khi build thường rõ ràng hơn việc xây hệ thống reflection phức tạp tại runtime.

## 10. Những lỗi thường gặp

### 10.1. Đặt annotation trước lớp thay vì trước package

Sai vị trí:

```java
package demo.orders;

// @PackagePolicy(owner = "commerce-team")
// class OrderService {}
// Không hợp lệ vì @Target chỉ cho phép ElementType.PACKAGE.
```

Đúng cách:

```java
@PackagePolicy(owner = "commerce-team")
package demo.orders;

import demo.meta.PackagePolicy;
```

### 10.2. Nhầm thứ tự annotation, package và import

Cấu trúc hợp lệ:

```java
/** Tài liệu về package. */
@PackagePolicy(owner = "team-a")
package demo.orders;

import demo.meta.PackagePolicy;
```

Không thể đặt `import` **trước câu lệnh `package`**, hoặc gắn annotation cấp package ở cuối tệp sau các khai báo lớp. Quy tắc ngữ pháp Java yêu cầu package annotation xuất hiện như một phần của **package declaration**.

### 10.3. Đọc annotation trên `Class` thay vì `Package`

Sai cấp độ truy vấn:

```java
// Sai mục tiêu: không tìm thấy annotation đã đặt lên package.
PackagePolicy fromClass =
    OrderService.class.getAnnotation(PackagePolicy.class);
```

Đúng cấp độ:

```java
Package pkg = OrderService.class.getPackage();
PackagePolicy fromPackage = pkg.getAnnotation(PackagePolicy.class);
```

Nếu `fromPackage` có thể bằng `null`, phải kiểm tra trước khi gọi `owner()` hoặc các phần tử khác.

### 10.4. Quên chính sách runtime retention

Định nghĩa không có `@Retention(RUNTIME)` sẽ không cho kết quả mong đợi khi gọi `Package.getAnnotation(...)` ở runtime.

Đồng thời, nếu build bỏ sót `package-info.java` hoặc không đưa `package-info.class` tương ứng vào sản phẩm đóng gói, ứng dụng cũng có thể thiếu metadata cần đọc. Hãy kiểm tra cấu hình source set và tệp đầu ra khi có sự khác biệt giữa môi trường phát triển và môi trường chạy.

### 10.5. Giả định package con thừa kế thông tin

`demo.orders.internal` không tự nhận `@PackagePolicy` của `demo.orders`. Nếu chính sách thực sự áp dụng cho cả một cây package, **quy tắc lan truyền phải được định nghĩa và hiện thực trong công cụ**. Java không tự áp dụng quy tắc đó qua `package-info.java`.

### 10.6. Xem annotation là sự thực thi chính sách

Giả sử đã khai báo:

```java
@PackagePolicy(owner = "team-a", reviewIntervalDays = 30)
package demo.orders;

import demo.meta.PackagePolicy;
```

Điều này không chứng minh rằng package đã được review trong 30 ngày gần đây. Nó chỉ lưu **giá trị khai báo**. Muốn kiểm tra việc thực hiện, hệ thống cần quy trình, dữ liệu thực tế và công cụ kiểm tra riêng. Với thông tin liên quan bảo mật hoặc kiểm toán, hãy phân biệt metadata mục tiêu với bằng chứng thực thi.

## 11. Package annotation có liên quan gì tới module-info.java?

Trong Java hiện đại, **package** và **module** là hai mức tổ chức khác nhau:

- `package-info.java` mô tả và gắn metadata cho một **package** như `demo.orders`.
- `module-info.java` (cơ chế module từ Java 9) mô tả **module**, gồm tên module, các quan hệ phụ thuộc và những package được export/open theo khai báo của module.
- `ElementType.PACKAGE` dùng cho package; `ElementType.MODULE` dùng khi thiết kế annotation cho khai báo module và công cụ hỗ trợ.

Không nên chuyển metadata của package sang `module-info.java` chỉ vì dự án sử dụng Java modules. Một module có thể chứa nhiều package và chúng có mục đích, người phụ trách hoặc chính sách tài liệu khác nhau.

Tương tự, package annotation không thay thế các quy tắc truy cập của hệ thống module; `@PackagePolicy` không khiến package tự được export, open hoặc truy cập qua reflection.

## 12. Hướng dẫn thiết kế và bảo trì

1. **Đặt annotation ở đúng phạm vi:** metadata áp dụng cho toàn package thì dùng `package-info.java`; metadata gắn với lớp/phương thức cụ thể thì đặt trực tiếp tại khai báo đó.
2. **Khai báo `@Target(ElementType.PACKAGE)`:** giúp trình biên dịch phát hiện các vị trí dùng sai.
3. **Chọn `@Retention` theo bên tiêu thụ:** chỉ dùng `RUNTIME` khi cần đọc lúc chạy.
4. **Đặt tên phần tử rõ nghĩa:** ví dụ `owner()`, `reviewIntervalDays()` thay vì tên quá chung chung như `config()`.
5. **Giữ giá trị là metadata ổn định:** không nhúng dữ liệu động, bí mật hoặc logic phụ thuộc môi trường.
6. **Tập trung một nguồn khai báo:** mỗi package có một `package-info.java` trong source set thích hợp để tránh chồng chéo.
7. **Kiểm tra tích hợp build:** với ứng dụng dùng reflection, xác nhận annotation hiện diện trong đầu ra và tệp đóng gói.
8. **Không suy luận từ tên package con:** khi cần chính sách theo cây package, định nghĩa thuật toán phân giải rõ ràng và kiểm thử riêng.

## 13. Bài tập tự kiểm tra

Cho kiểu annotation:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Target(ElementType.PACKAGE)
@Retention(RetentionPolicy.RUNTIME)
public @interface TeamOwner {
    String value();
    String[] contacts() default {};
}
```

Giả sử kiểu này được đặt trong tệp `demo/meta/TeamOwner.java` với khai báo `package demo.meta;` thích hợp.

Tệp `src/demo/inventory/package-info.java`:

```java
/**
 * Các thành phần quản lý kho.
 */
@TeamOwner(value = "inventory-team", contacts = {"maintainer", "reviewer"})
package demo.inventory;

import demo.meta.TeamOwner;
```

Hãy trả lời:

1. `@TeamOwner("inventory-team")` có hợp lệ không? Nếu hợp lệ thì `contacts()` có giá trị gì?
2. `@TeamOwner` có thể gắn trực tiếp lên lớp `StockService` không? Vì sao?
3. `StockService.class.getAnnotation(TeamOwner.class)` và `StockService.class.getPackage().getAnnotation(TeamOwner.class)` khác nhau như thế nào?
4. `demo.inventory.internal` có nhận cùng annotation vì trùng tiền tố package không?
5. Nếu đổi retention thành `CLASS`, điều gì xảy ra khi đọc annotation bằng reflection?
6. Nếu không có công cụ nào đọc `@TeamOwner`, annotation có tự tạo nhiệm vụ thông báo cho nhóm hay không?

**Đáp án:**

1. **Có**, vì `value()` là tên phần tử đặc biệt cho phép cú pháp một phần tử. `contacts()` nhận mảng rỗng theo `default {}`.
2. **Không**, vì `@Target(ElementType.PACKAGE)` chỉ cho phép gắn lên khai báo package.
3. Lời gọi trên `Class` không thấy annotation cấp package; lời gọi trên `Package` có thể thấy nó khi runtime retention và metadata đóng gói đúng.
4. **Không.** `demo.inventory.internal` là package riêng, phải khai báo riêng nếu cần metadata tương ứng.
5. `getAnnotation(...)` trên `Package` trả về `null`, vì metadata không được giữ cho reflection runtime.
6. **Không.** Annotation chỉ khai báo metadata; cần công cụ hoặc mã xử lý thực sự triển khai hành vi đó.

## 14. Tài liệu chuẩn để đối chiếu

- [JLS 7.4.1 — Named Packages](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.4.1): khai báo package, package annotations và quy ước `package-info.java`.
- [JLS 9.7 — Annotations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html#jls-9.7): cách sử dụng annotation tại các vị trí hợp lệ.
- [Java SE API — ElementType](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/ElementType.html): `ElementType.PACKAGE` và các vị trí khác.
- [Java SE API — Retention](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/Retention.html): chính sách lưu metadata.
- [Java SE API — Package](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Package.html): đối tượng `Package` và các API kế thừa từ `AnnotatedElement` để đọc annotation.

**Ghi nhớ:** `package-info.java` là nơi chuẩn để viết Javadoc và gắn annotation cho **một package**. Dùng `@Target(ElementType.PACKAGE)` để giới hạn vị trí, `@Retention(RetentionPolicy.RUNTIME)` nếu cần reflection, và tra cứu bằng `SomeClass.class.getPackage().getAnnotation(...)`. Metadata này không tự truyền xuống lớp hoặc package con và chỉ tạo ra hành vi khi có mã hay công cụ xử lý tương ứng.
