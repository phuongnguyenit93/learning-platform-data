# Phát hiện chu trình giữa package, module và nhóm tính năng

Trong Clean Architecture, dependency cần hướng về các chính sách ổn định ở bên trong. Khi package, module hoặc nhóm tính năng phụ thuộc vòng tròn, ranh giới đó trở nên khó thay đổi và kiểm thử: thay đổi ở một phía có thể buộc phía kia thay đổi theo, đồng thời việc tái sử dụng hoặc tách module trở nên phức tạp. Kiểm thử kiến trúc có thể phát hiện các chu trình này tự động trong quá trình build.

## 1. Hiểu đồ thị phụ thuộc và chu trình

Xem mỗi package hoặc nhóm module như một đỉnh trong đồ thị. Có cạnh `A → B` khi mã thuộc A phụ thuộc vào kiểu hoặc thành phần của B. Chu trình xuất hiện khi có một đường đi từ A quay lại A, kể cả qua nhiều đỉnh trung gian.

Ví dụ:

```mermaid
flowchart LR
    A[orders.application] --> B[customers.application]
    B --> C[notifications.application]
    C --> A
```

Đây là chu trình gián tiếp giữa ba package. Chỉ kiểm tra các cặp phụ thuộc trực tiếp có thể bỏ sót dạng này; công cụ phân tích đồ thị cần tìm cả chu trình dài hơn hai cạnh.

Một chu trình thường cho thấy trách nhiệm chưa được đặt đúng chỗ. Ví dụ, `orders` gọi `customers` để lấy chính sách khách hàng, trong khi `customers` lại gọi `orders` để kiểm tra đơn hàng. Có thể cần chuyển quy tắc dùng chung vào một abstraction ổn định, hoặc để use case điều phối hai cổng thay vì cho hai domain package gọi lẫn nhau.

## 2. Chọn ranh giới cần kiểm tra

Hãy xác định quy ước package trước khi viết rule. Ví dụ một hệ thống có các nhóm sau:

| Phạm vi | Quy ước package | Ý nghĩa của một slice |
| --- | --- | --- |
| Package trong module orders | `com.acme.modules.orders.(*)..` | `api`, `application`, `domain`, `persistence` |
| Module trong ứng dụng | `com.acme.modules.(*)..` | `orders`, `customers`, `notifications` |
| Nhóm tính năng | `com.acme.features.(*)..` | `billing`, `catalog`, `identity` |

Trong mẫu ArchUnit, `(*)` bắt một thành phần package; `..` cho phép các package con phía sau. Vì vậy, pattern phải phản ánh đúng cấu trúc package thực tế. Nếu module hoặc feature không có namespace riêng, hãy chọn pattern khác hoặc tạo một quy ước package rõ ràng trước khi dựa vào rule tự động.

## 3. Kiểm tra chu trình bằng ArchUnit

Thêm ArchUnit vào test classpath (ví dụ với Gradle):

```kotlin
dependencies {
    testImplementation("com.tngtech.archunit:archunit-junit5:1.4.1")
}
```

Tạo test kiến trúc và để ArchUnit import các lớp production. Ví dụ dưới đây kiểm tra độc lập ba mức: package bên trong orders, module trong ứng dụng và nhóm tính năng.

```java
import com.tngtech.archunit.core.importer.ImportOption;
import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;

import static com.tngtech.archunit.library.dependencies.SlicesRuleDefinition.slices;

@AnalyzeClasses(
    packages = "com.acme",
    importOptions = ImportOption.DoNotIncludeTests.class
)
class DependencyCycleTest {
    @ArchTest
    static final ArchRule packages_inside_orders_are_acyclic =
        slices().matching("com.acme.modules.orders.(*)..")
            .should().beFreeOfCycles();

    @ArchTest
    static final ArchRule application_modules_are_acyclic =
        slices().matching("com.acme.modules.(*)..")
            .should().beFreeOfCycles();

    @ArchTest
    static final ArchRule feature_groups_are_acyclic =
        slices().matching("com.acme.features.(*)..")
            .should().beFreeOfCycles();
}
```

Rule đầu tiên phát hiện chu trình giữa các package con trong module `orders`. Rule thứ hai coi mỗi module là một slice và tìm phụ thuộc vòng giữa các module. Rule thứ ba làm tương tự cho các nhóm tính năng. `DoNotIncludeTests` tránh để mã test hoặc fixture tạo ra chu trình không tồn tại trong production.

Điều kiện quan trọng là test phải import được bytecode của tất cả module muốn kiểm tra. Nếu test chỉ quét một module, ArchUnit không thể phát hiện chu trình đi qua những module không được import. Với Gradle multi-project, có thể đặt test trong một architecture-test module và khai báo các module production cần phân tích trên test runtime classpath; cần tránh để chính test module tạo phụ thuộc ngược vào production.

## 4. Đọc kết quả và xử lý chu trình

Khi rule thất bại, đọc đường đi được báo cáo để xác định lớp và package tạo cạnh. Ví dụ:

```text
orders.application.OrderService
  -> customers.application.CustomerQuery
  -> notifications.application.NotificationPolicy
  -> orders.application.OrderLookup
```

Đây là chu trình giữa các nhóm package, dù mỗi class chỉ tham chiếu trực tiếp một nhóm tiếp theo. Hãy lần theo lý do nghiệp vụ của từng cạnh, rồi chọn cách phá vòng phù hợp:

- Đưa một hợp đồng ổn định vào module inward, để adapter hoặc module bên ngoài phụ thuộc vào hợp đồng đó.
- Để application use case điều phối nhiều port thay vì để hai domain/module phụ thuộc lẫn nhau.
- Tách một khái niệm thực sự dùng chung thành module nhỏ có trách nhiệm rõ ràng; tránh tạo `common` chứa mọi thứ.
- Dùng event hoặc callback qua port khi quan hệ cần giao tiếp một chiều và không cần gọi đồng bộ ngược lại.

Ví dụ, thay vì `orders.domain` gọi `customers.application`, hãy để use case trong application nhận `CustomerStatusPort`; adapter cung cấp implementation truy vấn khách hàng. Dependency của domain/application hướng tới abstraction, còn chi tiết tích hợp nằm phía ngoài.

## 5. Kiểm thử rule có thể phát hiện chu trình mẫu

Nên xác nhận rule thực sự chạy trong build bằng một fixture kiến trúc nhỏ hoặc một test riêng cho pattern. Ví dụ với module test fixture, tạo ba package có phụ thuộc `alpha → beta`, `beta → gamma`, `gamma → alpha`, rồi chạy cùng rule `beFreeOfCycles()` và xác nhận nó thất bại. Fixture chỉ dùng để kiểm chứng cấu hình ArchUnit; không đưa các lớp cố ý vi phạm vào source set production.

Với dự án thực, hãy giữ test kiến trúc như một cổng CI:

```bash
./gradlew test
```

Khi rule mới được thêm vào hệ thống đã có chu trình, có thể lập danh sách vi phạm đã biết và thu hẹp dần phạm vi theo package hoặc module. Không nên vô hiệu hóa toàn bộ rule vì một chu trình cũ; giữ phạm vi kiểm tra đủ nhỏ để các thay đổi mới không tạo thêm vòng phụ thuộc.

## 6. Checklist review

- Đã thống nhất package pattern cho module và nhóm tính năng.
- ArchUnit import tất cả bytecode production thuộc phạm vi cần kiểm tra.
- Có rule riêng cho package, module và feature group ở đúng mức trừu tượng.
- Test loại trừ test fixture và mã generated không thuộc kiến trúc production.
- Báo cáo vi phạm được dùng để lần theo toàn bộ đường chu trình, kể cả cạnh gián tiếp.
- Rule được chạy trong CI và có kế hoạch xử lý các vi phạm hiện hữu.

Kiểm tra chu trình biến Dependency Rule thành một ràng buộc có thể thực thi. Khi các package, module và nhóm tính năng giữ được đồ thị phụ thuộc không có vòng, mỗi phần có thể thay đổi và kiểm thử với phạm vi ảnh hưởng rõ ràng hơn.
