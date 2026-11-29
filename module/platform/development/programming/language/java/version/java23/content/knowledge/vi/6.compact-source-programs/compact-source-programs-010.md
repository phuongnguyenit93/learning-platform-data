# Giới hạn package, constructor và tham chiếu lớp ngầm định

Compact source file giúp viết chương trình Java nhỏ mà không cần khai báo lớp bao quanh. Trình biên dịch tự tạo một lớp cấp cao nhất để chứa các trường, phương thức và kiểu thành viên được khai báo trực tiếp trong tệp. Lớp này được gọi là *implicitly declared class* (lớp ngầm định).

Cơ chế này phù hợp với chương trình một tệp, bài thực hành và ví dụ minh họa. Tuy nhiên, lớp ngầm định có một số đặc tính cố định: nó thuộc unnamed package, không có tên dùng được trong mã nguồn, không cho phép khai báo constructor, và không thể chọn superclass hoặc superinterface. Hiểu các giới hạn này giúp xác định lúc nào nên tiếp tục dùng compact source file và lúc nào cần chuyển sang lớp thông thường.

Các quy tắc trong bài là hành vi ổn định từ Java 25, được giữ trong Java 26. Java 23 từng giới thiệu compact source file ở trạng thái preview; nội dung dưới đây tập trung vào đặc tả đã hoàn thiện, không dựa vào hành vi preview cũ.

## 1. Lớp ngầm định được tạo như thế nào?

Một compact source file có thể chứa các khai báo `import`, trường, phương thức, lớp thành viên và interface thành viên. Ít nhất một phương thức phải được khai báo. Các thành viên không nằm trong một khai báo `class` tường minh được hiểu là thành viên của lớp ngầm định.

Ví dụ tối giản:

```java
String greeting = "Xin chào Java";

void main() {
    System.out.println(greeting);
}
```

Mã nguồn không khai báo `class`, nhưng trình biên dịch vẫn tạo một lớp để chứa trường `greeting` và phương thức `main`. Phương thức `main` ở đây là instance main method; launcher tạo một đối tượng của lớp ngầm định bằng constructor mặc định rồi gọi phương thức đó.

Lớp ngầm định có các đặc điểm sau:

- Là lớp cấp cao nhất (`top-level class`) và có modifier `final`.
- Có quyền truy cập package (`package access`), không phải lớp `public`.
- Nằm trong unnamed package và unnamed module.
- Kế thừa trực tiếp `java.lang.Object` và không triển khai interface nào.
- Có tên hợp lệ do host system quyết định. Trong cách triển khai lưu mã nguồn theo tệp, tên này thường dựa trên tên tệp, nhưng đó là chi tiết triển khai.
- Phải có ít nhất một `main` method phù hợp với quy tắc khởi chạy Java.

Các trường, phương thức, lớp và interface khai báo trực tiếp trong compact source file trở thành thành viên của lớp ngầm định. Chúng không trở thành các kiểu cấp cao nhất ngang hàng với lớp ngầm định.

## 2. Giới hạn về package và module

### Không thể khai báo package có tên

Cú pháp của compact compilation unit cho phép các khai báo `import` ở đầu tệp, sau đó là các khai báo thành viên lớp. Cú pháp này không có vị trí cho khai báo `package`.

Vì vậy, compact source file luôn tạo lớp ngầm định trong unnamed package. Ví dụ sau không hợp lệ:

```java
package com.example.report;

void main() {
    System.out.println("Daily report");
}
```

Nếu chương trình cần thuộc package `com.example.report`, hãy dùng compilation unit thông thường và khai báo lớp tường minh:

```java
package com.example.report;

public class DailyReport {
    public static void main(String[] args) {
        System.out.println("Daily report");
    }
}
```

### Không thể dùng lớp ngầm định làm API của package

Các lớp trong unnamed package không thể được tham chiếu tường minh từ mã nguồn thuộc package có tên. Tương tự, mã trong named module không thể dựa vào package thuộc unnamed module như một dependency thông thường.

Lớp ngầm định cũng chỉ có package access. Do đó, compact source file không phù hợp để tạo một lớp `public` làm điểm truy cập cho module hoặc thư viện khác. Nếu cần công bố API, hãy đặt lớp trong package có tên, khai báo quyền truy cập phù hợp và tổ chức module theo cấu trúc của ứng dụng.

### Kiểu được khai báo trong tệp là kiểu thành viên

Nếu viết một khai báo lớp hoặc interface trực tiếp trong compact source file, kiểu đó trở thành member class hoặc member interface của lớp ngầm định. Ví dụ:

```java
void main() {
    Formatter formatter = new Formatter();
    System.out.println(formatter.format("Java"));
}

static class Formatter {
    String format(String topic) {
        return "Đang học: " + topic;
    }
}
```

`Formatter` là lớp thành viên lồng bên trong lớp ngầm định, không phải một lớp cấp cao nhất độc lập trong package. Cách này tiện cho helper chỉ phục vụ chương trình một tệp. Nếu cần nhiều kiểu độc lập để tái sử dụng từ các package khác, hãy chuyển chúng thành các lớp riêng trong package có tên.

## 3. Giới hạn về constructor và khởi tạo

### Chỉ có constructor mặc định không tham số

Lớp ngầm định được cung cấp một default constructor không tham số. Compact source file không thể khai báo constructor tường minh, cũng không thể khai báo constructor có tham số hoặc overload constructor.

Đoạn sau không hợp lệ:

```java
void main() {
    System.out.println("Inventory");
}

Inventory(String name) {
    // Không thể khai báo constructor cho lớp ngầm định.
}
```

Launcher sử dụng constructor mặc định này khi cần tạo đối tượng để gọi instance main method. Lập trình viên không thể viết `new Inventory(...)` để tự tạo đối tượng của lớp ngầm định vì tên lớp không thể được tham chiếu trong mã nguồn.

### Không có instance initializer hoặc static initializer

Compact source file cũng không thể khai báo các khối khởi tạo dạng:

```java
{
    // Instance initializer: không được phép ở cấp compact source file.
}

static {
    // Static initializer: không được phép ở cấp compact source file.
}
```

Khai báo trường với biểu thức khởi tạo vẫn hợp lệ. Với logic khởi tạo nhiều bước, hãy viết một phương thức riêng và gọi nó từ `main`:

```java
String reportName = "Daily inventory";
List<String> products = new ArrayList<>();

void main() {
    loadSampleData();
    System.out.println(reportName + ": " + products);
}

void loadSampleData() {
    products.add("Keyboard");
    products.add("Mouse");
}
```

Trong ví dụ, trường được khởi tạo ngay tại khai báo; phương thức `loadSampleData()` thực hiện phần thiết lập cần nhiều câu lệnh. `List` và `ArrayList` có thể được dùng bằng tên đơn giản vì các package tương ứng được `java.base` export.

### Không thể chọn superclass hoặc interface cho lớp ngầm định

Lớp ngầm định luôn kế thừa `Object`, không có superinterface và được khai báo `final`. Vì vậy, compact source file không cung cấp chỗ để viết `extends BaseClass` hoặc `implements Runnable` cho chính lớp ngầm định.

Điều này không ngăn các lớp thành viên được khai báo trong tệp kế thừa lớp khác hoặc triển khai interface. Giới hạn áp dụng cho lớp ngầm định bao quanh các thành viên. Nếu chính lớp chương trình cần tham gia một hierarchy, hãy khai báo lớp tường minh.

## 4. Giới hạn khi tham chiếu đến lớp ngầm định

Tên của lớp ngầm định do host system quyết định và không nằm trong phạm vi tên có thể dùng trong mã nguồn. Vì vậy, không thể dựa vào tên tệp để tham chiếu đến lớp này, kể cả khi trình biên dịch tạo file `.class` có tên tương ứng.

Ví dụ, trong tệp `Inventory.java`, không được giả định rằng có thể viết:

```java
Inventory app = new Inventory(); // Lỗi: không thể tham chiếu lớp ngầm định bằng tên.
Function<String, String> normalizer = Inventory::normalize; // Giả sử normalize là static method.
```

Hai cách viết trên cần tên lớp `Inventory` có thể truy cập được. Lớp ngầm định không cung cấp tên như vậy, nên không thể dùng nó để tạo đối tượng trực tiếp hoặc làm qualifier cho method reference đến phương thức static của chính lớp.

Trong phạm vi lớp ngầm định, vẫn có thể gọi các thành viên bằng tên đơn giản. Trong instance method hoặc instance main method, có thể dùng `this` và method reference đến phương thức instance:

```java
import java.util.function.Supplier;

String applicationName = "Inventory";

void main() {
    Supplier<String> nameProvider = this::currentName;
    System.out.println(nameProvider.get());
    System.out.println(applicationName);
}

String currentName() {
    return applicationName;
}
```

`this::currentName` tham chiếu đến phương thức instance trên đối tượng mà launcher đã tạo. `this` không dùng được trong static method. Nếu cần dùng một phương thức static bên trong cùng lớp, có thể gọi nó bằng tên phương thức trong phạm vi lớp; nhưng không thể viết method reference theo dạng `Inventory::normalize` vì tên lớp ngầm định không thể được tham chiếu.

## 5. Ví dụ tổng hợp và cách chuyển sang lớp tường minh

Ví dụ sau thể hiện cách tổ chức phù hợp với compact source file: trường và phương thức thuộc lớp ngầm định, helper là lớp thành viên, và instance main là điểm bắt đầu chương trình.

```java
String reportName = "Daily inventory";
List<String> products = new ArrayList<>();

void main() {
    products.add("Keyboard");
    products.add("Mouse");

    Formatter formatter = new Formatter();
    System.out.println(formatter.title(reportName));
    products.forEach(System.out::println);
}

static class Formatter {
    String title(String value) {
        return "Report: " + value;
    }
}
```

Đây là cách viết gọn cho chương trình độc lập. Khi chương trình cần package có tên, constructor có tham số, khả năng được tham chiếu từ lớp khác, hoặc cần kế thừa/triển khai interface ở lớp chính, hãy chuyển sang lớp thông thường:

```java
package com.example.inventory;

import java.util.ArrayList;
import java.util.List;

public class InventoryReport {
    private final String reportName;
    private final List<String> products = new ArrayList<>();

    public InventoryReport(String reportName) {
        this.reportName = reportName;
    }

    public void print() {
        products.add("Keyboard");
        products.add("Mouse");
        System.out.println("Report: " + reportName);
        products.forEach(System.out::println);
    }

    public static void main(String[] args) {
        new InventoryReport("Daily inventory").print();
    }
}
```

Lớp tường minh có tên ổn định để lớp khác tham chiếu, thuộc package được chỉ định, có thể khai báo constructor, initializer, superclass và interface theo nhu cầu. Đây là lựa chọn phù hợp khi chương trình bắt đầu có nhiều thành phần hoặc cần trở thành một phần của thư viện hay ứng dụng lớn.

## 6. Cách chọn cấu trúc phù hợp

| Nhu cầu | Compact source file | Lớp thông thường |
| --- | --- | --- |
| Ví dụ ngắn, bài thực hành, tiện ích một tệp | Phù hợp | Có thể dùng nhưng cần nhiều khai báo hơn |
| Dùng package có tên | Không hỗ trợ cho lớp ngầm định | Hỗ trợ |
| Cung cấp lớp `public` để package khác sử dụng | Không phù hợp | Hỗ trợ |
| Constructor có tham số hoặc nhiều constructor | Không hỗ trợ cho lớp ngầm định | Hỗ trợ |
| Kế thừa hoặc triển khai interface ở lớp chính | Không hỗ trợ cho lớp ngầm định | Hỗ trợ |
| Helper chỉ dùng trong một chương trình | Có thể khai báo member class/interface | Có thể khai báo lớp riêng |
| Được lớp khác tham chiếu trực tiếp bằng tên | Không thể tham chiếu lớp ngầm định | Có thể tham chiếu theo quy tắc truy cập |

Nếu chương trình chỉ cần một điểm vào để minh họa cú pháp hoặc xử lý một tác vụ nhỏ, compact source file giúp tập trung vào logic. Khi cần namespace, API có thể tái sử dụng, constructor tùy chỉnh hoặc quan hệ kế thừa, hãy chuyển sang lớp tường minh thay vì cố gắng biến lớp ngầm định thành một thành phần kiến trúc.

Compact source files là tính năng ổn định từ Java 25. Trên JDK 25 hoặc mới hơn, có thể sử dụng trực tiếp mà không cần bật preview. Khi biên soạn tài liệu hoặc ví dụ cho JDK 23, cần ghi rõ tính năng khi đó còn ở trạng thái preview; không lấy các chi tiết preview đã thay đổi làm quy tắc cho JDK hiện hành.

## Tài liệu tham khảo

- [Java Language Specification 26, §7.3 — Compilation Units](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-7.html#jls-7.3): cú pháp compact compilation unit, phạm vi package và nhập kiểu tự động.
- [Java Language Specification 26, §8.1.8 — Implicitly Declared Classes](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-8.html#jls-8.1.8): đặc tính lớp ngầm định, constructor mặc định và các thành viên được phép.
- [Oracle Java 26 Language Guide — Compact Source Files and Instance main Methods](https://docs.oracle.com/en/java/javase/26/language/compact-source-files-instance-main-methods.html): ví dụ, giới hạn package, constructor, tham chiếu lớp và cách mở rộng chương trình.
- [JEP 512 — Compact Source Files and Instance Main Methods](https://openjdk.org/jeps/512): cơ sở thiết kế và trạng thái chính thức của tính năng trong Java 25.
