# Tách mã thành lớp, package và module khi chương trình lớn lên

Compact source file giúp bắt đầu một chương trình Java chỉ với các lệnh và phương thức, không cần tự khai báo lớp bao quanh. Cách viết này phù hợp với ví dụ nhỏ hoặc bài thực hành tập trung vào cú pháp. Khi chương trình cần chia sẻ kiểu dữ liệu, tái sử dụng nghiệp vụ hoặc được nhiều người cùng phát triển, ta cần tổ chức mã thành các lớp, package và khi có nhu cầu đóng gói mạnh hơn thì thành các module.

Về trạng thái tính năng, Java 23 giới thiệu lần preview thứ ba của implicit classes và instance `main` methods qua JEP 477. Tính năng được hoàn tất trong Java 25 với tên Compact Source Files and Instance `main` Methods (JEP 512). Vì vậy, trên JDK 25 trở lên có thể dùng compact source file như tính năng ổn định; phần hướng dẫn tổ chức ứng dụng bên dưới sử dụng lớp, package và Java Platform Module System (JPMS) theo cách ổn định.

## Từ compact source file sang lớp tường minh

Một compact source file có thể bắt đầu rất ngắn:

```java
void main() {
    System.out.println("Hello, Java!");
}
```

Trình biên dịch tạo một lớp top-level ngầm định để chứa các thành viên được viết trực tiếp trong file. Lớp này thuộc unnamed package và không thể được tham chiếu bằng tên từ mã nguồn khác. Compact source file cũng không khai báo package riêng. Vì vậy, đây là điểm khởi đầu thuận tiện cho một chương trình độc lập, nhưng không phải ranh giới phù hợp để xây dựng một ứng dụng nhiều thành phần.

Khi cần một điểm vào có thể được gọi, kiểm thử và mở rộng cùng các lớp khác, hãy chuyển sang lớp tường minh:

```java
public class Main {
    public static void main(String[] args) {
        System.out.println("Hello, Java!");
    }
}
```

Lớp `Main` có tên rõ ràng, có thể được tham chiếu từ lớp khác và có thể nằm trong một package có tên. Đây là bước chuyển tự nhiên khi chương trình không còn là một ví dụ một file.

## Chia trách nhiệm thành các lớp

Một lớp nên đại diện cho một khái niệm hoặc một trách nhiệm có thể mô tả rõ. Chẳng hạn, chương trình bán hàng có thể tách dữ liệu đơn hàng khỏi logic tạo đơn hàng:

```java
// Order.java
package com.example.sales.order;

public record Order(String id, long totalInCents) {
}
```

```java
// OrderService.java
package com.example.sales.order;

public final class OrderService {
    public Order create(String id, long totalInCents) {
        return new Order(id, totalInCents);
    }
}
```

```java
// Main.java
package com.example.sales;

import com.example.sales.order.Order;
import com.example.sales.order.OrderService;

public class Main {
    public static void main(String[] args) {
        var service = new OrderService();
        Order order = service.create("A-100", 259_000);
        System.out.println(order);
    }
}
```

Các file được đặt theo cấu trúc package tương ứng:

```text
src/
└── com/
    └── example/
        └── sales/
            ├── Main.java
            └── order/
                ├── Order.java
                └── OrderService.java
```

Với cấu trúc này, có thể biên dịch các file từ thư mục gốc dự án và đặt class file vào thư mục đầu ra:

```bash
javac -d out \
  src/com/example/sales/Main.java \
  src/com/example/sales/order/Order.java \
  src/com/example/sales/order/OrderService.java

java -cp out com.example.sales.Main
```

Việc tách lớp đem lại một số lợi ích thực tế:

- Mỗi lớp có một vai trò dễ hiểu, nên thay đổi một quy tắc nghiệp vụ ít ảnh hưởng đến phần khác.
- Nhiều thành phần có thể dùng chung một kiểu dữ liệu hoặc dịch vụ thông qua API của lớp.
- Có thể kiểm thử từng lớp độc lập bằng cách truyền các phụ thuộc cần thiết vào constructor hoặc phương thức.
- Modifier như `private`, `protected` và `public` kiểm soát thành viên nào được truy cập.

Không nên tạo một lớp cho mọi vài dòng lệnh. Chỉ tách khi một nhóm dữ liệu và hành vi có tên gọi, trách nhiệm hoặc vòng đời riêng; một lớp quá nhỏ và không có ý nghĩa độc lập có thể làm mã khó lần theo hơn.

## Dùng package để tạo namespace và ranh giới truy cập

Package nhóm các lớp và interface có liên quan dưới một namespace. Hai lớp có cùng tên đơn giản vẫn có thể tồn tại ở hai package khác nhau, ví dụ `com.example.sales.Order` và `com.example.shipping.Order`. Package cũng hỗ trợ đóng gói: thành viên không ghi modifier truy cập có package access, nghĩa là chỉ mã trong đúng package đó truy cập được.

Một số quy ước hữu ích:

- Dùng tên chữ thường, thường dựa trên tên miền đảo ngược của tổ chức, chẳng hạn `com.example.sales`.
- Đặt khai báo `package` ở đầu file nguồn và sắp xếp thư mục theo các thành phần của tên package.
- Nhóm theo năng lực nghiệp vụ khi các lớp cùng phục vụ một chức năng, ví dụ `com.example.sales.order` và `com.example.sales.invoice`.
- Giữ API được dùng từ bên ngoài tách biệt với chi tiết triển khai khi có nhu cầu kiểm soát truy cập.

Package con không phải là một phần mở rộng quyền truy cập của package cha. Ví dụ, `com.example.sales` và `com.example.sales.order` là hai package riêng; thành viên package access trong package thứ nhất không tự động truy cập được từ package thứ hai.

Có thể tổ chức theo lớp kỹ thuật như `controller`, `service`, `repository`, nhưng khi ứng dụng lớn lên, cấu trúc theo năng lực nghiệp vụ thường giúp tìm các phần liên quan dễ hơn. Dù chọn cách nào, hãy giữ các lớp có quan hệ chặt chẽ gần nhau và tránh tạo package chỉ để chứa một vài file không liên quan.

## Khi nào cần Java module (JPMS)?

Package tạo namespace và nhóm các kiểu. Java module gom một hoặc nhiều package thành một đơn vị có tên, khai báo rõ phụ thuộc và quyết định package nào được cung cấp cho module khác. JPMS được đưa vào Java từ Java 9 và vẫn là cơ chế ổn định để thiết lập ranh giới phụ thuộc và đóng gói ở cấp ứng dụng hoặc thư viện.

Một module có tên được mô tả bằng file `module-info.java`. Hai chỉ thị quan trọng nhất khi bắt đầu là:

- `requires`: khai báo module hiện tại phụ thuộc vào module nào.
- `exports`: công khai một package để module khác có thể dùng các kiểu `public` và `protected` trong package đó.

Ví dụ, tách dịch vụ đơn hàng thành một module và ứng dụng chạy nó thành module khác:

```text
modules/
├── com.example.orders/
│   ├── module-info.java
│   └── com/example/orders/
│       ├── api/OrderService.java
│       └── internal/OrderRepository.java
└── com.example.app/
    ├── module-info.java
    └── com/example/app/Main.java
```

Module `com.example.orders` chỉ xuất package API:

```java
// modules/com.example.orders/module-info.java
module com.example.orders {
    exports com.example.orders.api;
}
```

Lớp API có thể sử dụng lớp triển khai trong package nội bộ của cùng module:

```java
// OrderService.java
package com.example.orders.api;

import com.example.orders.internal.OrderRepository;

public final class OrderService {
    private final OrderRepository repository = new OrderRepository();

    public String findOrder(String id) {
        return repository.find(id);
    }
}
```

```java
// OrderRepository.java
package com.example.orders.internal;

public final class OrderRepository {
    public String find(String id) {
        return "Order " + id;
    }
}
```

Module ứng dụng khai báo phụ thuộc vào module đơn hàng:

```java
// modules/com.example.app/module-info.java
module com.example.app {
    requires com.example.orders;
}
```

```java
// Main.java
package com.example.app;

import com.example.orders.api.OrderService;

public class Main {
    public static void main(String[] args) {
        System.out.println(new OrderService().findOrder("A-100"));
    }
}
```

Trong ví dụ này, `com.example.app` có thể dùng `OrderService` vì package `com.example.orders.api` được xuất. Package `com.example.orders.internal` không được xuất nên module ứng dụng không thể truy cập nó, dù lớp `OrderRepository` được khai báo `public`. Bên trong `com.example.orders`, các lớp vẫn có thể dùng package nội bộ đó. Đây là ranh giới đóng gói ở cấp module; `public` tự nó không vượt qua chỉ thị `exports`.

Có thể biên dịch và chạy ví dụ bằng module path:

```bash
javac --module-source-path modules -d out \
  -m com.example.orders,com.example.app

java --module-path out \
  -m com.example.app/com.example.app.Main
```

Module không cần khai báo `requires java.base` vì mọi module Java thông thường đều có phụ thuộc ngầm định vào module nền tảng này. Chỉ thêm `requires` cho các module mà mã thực sự sử dụng.

`exports` dành cho API mà module khác được phép gọi. `opens` phục vụ quyền truy cập phản chiếu lúc chạy, thường chỉ cần khi framework hoặc thư viện cần đọc thành viên qua reflection. Không nên mở toàn bộ module hoặc xuất package nội bộ nếu ứng dụng không có nhu cầu cụ thể.

## Package, module và module của build tool

Ba khái niệm này giải quyết các vấn đề ở những cấp độ khác nhau:

| Thành phần | Vai trò | Cơ chế chính |
| --- | --- | --- |
| Lớp | Mô hình hóa dữ liệu và hành vi, kiểm soát truy cập thành viên | `class`, `record`, `interface`, modifier truy cập |
| Package | Tạo namespace, nhóm kiểu liên quan và phạm vi package access | `package`, `import` |
| Java module (JPMS) | Gom package, khai báo phụ thuộc và kiểm soát API giữa các module | `module-info.java`, `requires`, `exports`, `opens` |

Một module JPMS có thể chứa nhiều package. Ngược lại, một package không phải là module. Ngoài ra, từ “module” trong Maven hoặc Gradle thường chỉ một project con của hệ thống build; project con đó không tự động trở thành named module của JPMS. Chỉ khi có module descriptor và được biên dịch/chạy theo quy tắc module thì nó mới là named module Java.

Ứng dụng nhỏ vẫn có thể dùng package và chạy trên classpath mà không cần `module-info.java`. Khi không khai báo module descriptor, mã ứng dụng thông thường thuộc unnamed module. Đây là cách chạy hợp lệ hiện nay; không cần thêm JPMS chỉ vì số lượng file tăng lên.

## Lộ trình tổ chức khi ứng dụng phát triển

Có thể tiến hành theo từng bước, dựa trên vấn đề thực tế của mã nguồn:

1. **Một chương trình nhỏ:** dùng compact source file nếu mục tiêu là thử ý tưởng hoặc học cú pháp; giữ chương trình độc lập và đơn giản.
2. **Bắt đầu có nhiều trách nhiệm:** tạo lớp tường minh cho điểm vào, dữ liệu và nghiệp vụ; tách file khi một kiểu cần được tham chiếu hoặc kiểm thử độc lập.
3. **Bắt đầu có nhiều nhóm chức năng:** đặt các lớp vào package theo namespace và năng lực nghiệp vụ; xác định API cần công khai và giữ chi tiết triển khai ở phạm vi phù hợp.
4. **Cần ranh giới giữa các thành phần lớn:** nhóm các package liên quan thành named module, khai báo `requires` và chỉ `exports` API cần dùng từ bên ngoài.
5. **Kiểm tra ranh giới:** biên dịch và chạy trên classpath hoặc module path đúng với cách đóng gói đã chọn; kiểm tra rằng mã tiêu thụ chỉ phụ thuộc vào API được công khai.

Không nên tạo một module cho từng lớp hoặc từng package. Một module có ý nghĩa khi nó gom được một nhóm package có tính gắn kết, có API tương đối ổn định và có thể quản lý phụ thuộc như một đơn vị. Nếu chưa cần tính năng đóng gói của JPMS, package cùng classpath thường đã đủ.

## Tài liệu tham khảo

- [Compact Source Files and Instance main Methods — Java SE 25 Language Guide](https://docs.oracle.com/en/java/javase/25/language/compact-source-files-instance-main-methods.html): hành vi của compact source file, lớp được khai báo ngầm định và giới hạn của unnamed package/module.
- [JEP 512: Compact Source Files and Instance Main Methods](https://openjdk.org/jeps/512): trạng thái hoàn tất tính năng trong Java 25.
- [JEP 477: Implicitly Declared Classes and Instance Main Methods (Third Preview)](https://openjdk.org/jeps/477): trạng thái preview của tính năng trong Java 23.
- [Java Language Specification, Java SE 25 — Chapter 7: Packages and Modules](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html): quy tắc ngôn ngữ cho package và module, gồm `requires`, `exports` và `opens`.
