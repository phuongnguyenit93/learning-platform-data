# Phân biệt Dependency Inversion, Dependency Injection và IoC Container

## 1. Vì sao ba khái niệm này thường bị nhầm lẫn?

Trong một hệ thống áp dụng **Clean Architecture**, người học thường gặp ba câu như sau:

- “Hãy dùng **Dependency Inversion** để nghiệp vụ không phụ thuộc cơ sở dữ liệu.”
- “Hãy dùng **Dependency Injection** để truyền repository vào use case.”
- “Hãy cấu hình **IoC Container** để tự tạo và kết nối các đối tượng.”

Ba câu nói liên quan tới cùng một hệ thống, nhưng mỗi câu giải quyết **một loại vấn đề khác nhau**. Nếu coi chúng là một, nhóm phát triển dễ tạo rất nhiều interface, đưa framework vào mã nghiệp vụ, hoặc tin rằng chỉ cần thêm một annotation tiêm phụ thuộc là kiến trúc đã sạch.

Trong module **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE**, mục tiêu là tách chính sách nghiệp vụ khỏi giao diện, cơ sở dữ liệu và framework theo **Dependency Rule**, thiết kế entity, use case, boundary, adapter và composition root, đồng thời kiểm thử các phụ thuộc. Để làm được điều đó, cần phân biệt chính xác:

> **Dependency Inversion (DIP)** là **nguyên tắc thiết kế phụ thuộc**; **Dependency Injection (DI)** là **kỹ thuật cung cấp phụ thuộc**; **IoC Container** là **công cụ quản lý và lắp ghép các phụ thuộc**, thường thực hiện DI.

Sau bài này, bạn có thể xác định chiều import đúng giữa application và adapter, nối đối tượng bằng DI thủ công hoặc container, giải thích tại sao một hệ thống có DI vẫn có thể vi phạm DIP, và kiểm thử use case mà không cần khởi động framework.

## 2. Bảng đối chiếu nhanh

| Tiêu chí | Dependency Inversion Principle (DIP) | Dependency Injection (DI) | IoC Container |
| --- | --- | --- | --- |
| Bản chất | Nguyên tắc thiết kế thuộc SOLID | Kỹ thuật truyền dependency vào đối tượng | Hệ thống/phần mềm tạo, cấu hình và kết nối object |
| Câu hỏi chính | **Mã nguồn nên phụ thuộc vào ai?** | **Dependency được cung cấp bằng cách nào?** | **Ai quản lý việc tạo và nối dependency?** |
| Mục tiêu trực tiếp | Chính sách cấp cao không phụ thuộc chi tiết cấp thấp; cả hai phụ thuộc abstraction phù hợp | Tách việc sử dụng dependency khỏi việc khởi tạo nó | Quản lý dependency graph, phạm vi sống và cấu hình tạo object |
| Cách thể hiện | Interface/port nằm ở ranh giới do phía chính sách cần; adapter hiện thực | Constructor, method hoặc property injection | Đăng ký provider/bean, resolve, lifecycle, scope |
| Bắt buộc có framework? | Không | Không | Thường là thư viện/framework hoặc một container tự triển khai |
| Có thể đứng độc lập? | Có, không cần container | Có, DI thủ công là đủ | Có thể tồn tại nhưng không bảo đảm thiết kế DIP đúng |
| Rủi ro khi dùng sai | Abstraction thuộc sai tầng hoặc rò rỉ kiểu ORM/SDK | Tiêm thẳng kiểu cụ thể, giấu dependency bắt buộc | Service locator, phụ thuộc ngầm, vòng lặp khởi tạo, cấu hình khó hiểu |

**IoC (Inversion of Control)** là ý tưởng rộng hơn: quyền kiểm soát một số bước thực thi hoặc khởi tạo được chuyển từ mã ứng dụng sang một bên điều phối. **IoC Container** là một cơ chế cụ thể dùng ý tưởng đó để quản lý object. DI là một hình thức IoC trong việc cung cấp dependency; không phải mọi IoC đều là DI và không phải mọi DI đều cần container.

## 3. Dependency Inversion: đảo chiều phụ thuộc mã nguồn

### 3.1. Quy tắc của DIP

Dependency Inversion Principle (chữ **D** trong SOLID) thường được diễn đạt bằng hai mệnh đề:

1. Module **cấp cao** (chứa chính sách quan trọng) không nên phụ thuộc trực tiếp module **cấp thấp** (chứa chi tiết triển khai); cả hai nên phụ thuộc **abstraction** thích hợp.
2. Abstraction không nên phụ thuộc chi tiết; **chi tiết phải phụ thuộc abstraction**.

“Cấp cao” và “cấp thấp” ở đây nói về **mức độ chính sách so với cơ chế triển khai**, không phải mức độ ưu tiên của con người hay vị trí thư mục. Chẳng hạn, một use case xác định phí giao hàng là cấp cao so với đoạn mã truy vấn PostgreSQL, vì nó diễn tả mục đích nghiệp vụ còn SQL chỉ là một phương tiện cung cấp dữ liệu.

Thiết kế phụ thuộc trực tiếp:

```text
application/QuoteShipping
          |
          | import, new, gọi phương thức cụ thể
          v
adapter/JdbcOrderReader ---> JDBC ---> PostgreSQL
```

Nếu use case biết tên `JdbcOrderReader` hoặc API `ResultSet`, đổi cơ chế lưu trữ có thể buộc sửa mã nghiệp vụ.

Áp dụng DIP bằng một **output port** do application sở hữu:

```mermaid
flowchart TD
    U["QuoteShipping (use case)"] -->|"sử dụng"| P["OrderReader (port/interface)"]
    J["JdbcOrderReader (adapter)"] -.->|"hiện thực"| P
    J --> DB[("PostgreSQL")]
    U --> D["Order (domain entity)"]
```

Ở cấp **phụ thuộc mã nguồn**:

- `QuoteShipping` biết `OrderReader` và `Order`, không import `JdbcOrderReader`.
- `JdbcOrderReader` biết và hiện thực `OrderReader`, đồng thời biết JDBC.
- Domain `Order` không biết JDBC, Spring hay container.

Khi chạy chương trình, lời gọi từ use case qua `OrderReader` **có thể đi tới** `JdbcOrderReader`. Chiều gọi lúc chạy không làm thay đổi chiều phụ thuộc mã nguồn. Đây là sự khác biệt căn bản giúp một thành phần bên trong dùng chức năng của thành phần bên ngoài mà không bị ràng buộc với cách hiện thực.

### 3.2. DIP và Dependency Rule của Clean Architecture

Trong **Clean Architecture**, *Dependency Rule* yêu cầu phụ thuộc mã nguồn hướng **vào trong**, về phía các chính sách ổn định hơn. DIP là một công cụ quan trọng để thực hiện quy tắc này tại ranh giới như database, HTTP, gateway hoặc messaging:

- **Dependency Rule** mô tả **hướng phụ thuộc tổng thể giữa các vòng/lớp** của kiến trúc.
- **DIP** hướng dẫn **cách đảo phụ thuộc** khi một chính sách cần gọi một cơ chế bên ngoài.

Hai khái niệm tương hỗ nhưng không đồng nhất: một hệ thống có thể áp dụng DIP ở vài lớp mà vẫn để domain import kiểu dữ liệu của framework ở chỗ khác, khi đó chưa tuân thủ Dependency Rule đầy đủ.

### 3.3. Không phải “tạo interface cho mọi class”

Một interface chỉ có giá trị khi nó biểu diễn **nhu cầu hợp lý của bên sử dụng** hoặc tạo ranh giới có ý nghĩa. Ví dụ `OrderReader.findById` phát biểu điều use case cần biết. Trái lại, `IGenericRepository` chứa hàng chục thao tác ORM mà không use case nào cần hết thường chỉ chuyển sự ghép chặt sang một tên gọi khác.

Không cần interface cho một hàm tính phí thuần, một value object đơn giản, hay mọi lớp chỉ để có đủ số tầng. DIP nói về **chiều và bản chất phụ thuộc**, không quy định số lượng interface.

## 4. Dependency Injection: cách cung cấp dependency

DI xuất hiện khi một đối tượng **nhận những cộng tác viên cần dùng từ bên ngoài**, thay vì tự quyết định cách tạo tất cả cộng tác viên đó.

Ví dụ vi phạm mục tiêu cách ly vì tự tạo chi tiết:

```java
// Ví dụ phản diện: application biết trực tiếp JDBC adapter.
public final class QuoteShipping {
    private final JdbcOrderReader orders = new JdbcOrderReader(/* ... */);

    public long execute(String orderId) {
        return orders.findById(orderId)
                .orElseThrow()
                .shippingFeeVnd();
    }
}
```

DI qua constructor:

```java
// Application chỉ yêu cầu một hợp đồng.
public final class QuoteShipping {
    private final OrderReader orders;

    public QuoteShipping(OrderReader orders) {
        this.orders = java.util.Objects.requireNonNull(orders);
    }

    public long execute(String orderId) {
        return orders.findById(orderId)
                .orElseThrow()
                .shippingFeeVnd();
    }
}
```

Lúc này mã bên ngoài chịu trách nhiệm tạo `OrderReader` cụ thể và **tiêm** nó vào constructor. Use case có thể nhận một hiện thực JDBC khi chạy thật hoặc một fake khi kiểm thử.

### 4.1. Các hình thức DI

| Hình thức | Cách làm | Khi thích hợp | Lưu ý |
| --- | --- | --- | --- |
| Constructor injection | Truyền dependency khi `new` đối tượng | Dependency bắt buộc, cần cố định trong vòng đời object | Thường là lựa chọn rõ ràng nhất; thuận tiện cho unit test |
| Method injection | Truyền qua tham số một phương thức | Dependency khác nhau theo từng lời gọi hoặc dữ liệu theo request | Tránh biến các đối tượng dùng chung thành dependency ẩn không rõ ràng |
| Property/setter injection | Gán sau khi khởi tạo | Một số dependency tùy chọn hoặc cơ chế framework đặc thù | Có thể tạo thời điểm object chưa sẵn sàng sử dụng |

Với dependency **bắt buộc** của use case, constructor injection thường cho hợp đồng dễ nhận biết nhất. Không cần dùng annotation hay container để thực hiện constructor injection.

### 4.2. DI không tự động đồng nghĩa với DIP

Đoạn dưới đây **có DI** vì bên ngoài truyền một object vào constructor, nhưng **chưa đạt DIP** vì application vẫn phụ thuộc kiểu triển khai cụ thể:

```java
// Vẫn vi phạm chiều phụ thuộc mà Clean Architecture mong muốn.
public final class QuoteShipping {
    private final JdbcOrderReader orders;

    public QuoteShipping(JdbcOrderReader orders) {
        this.orders = orders;
    }
}
```

Chuyển tham số từ `JdbcOrderReader` sang `OrderReader` là một thay đổi **thiết kế phụ thuộc**. Truyền object vào constructor chỉ là **cách lắp ghép**. Cần cả hai quyết định đúng để mã nghiệp vụ không phải biết chi tiết JDBC.

## 5. Ví dụ hoàn chỉnh: từ chính sách đến adapter

Xét chức năng báo phí vận chuyển: đơn từ **500.000 VNĐ** được miễn phí; đơn nhỏ hơn ngưỡng có phí **25.000 VNĐ** nội thành hoặc **40.000 VNĐ** ngoại thành. Mục tiêu là có thể đổi database, thêm CLI hoặc kiểm thử quy tắc mà không sửa controller hay use case một cách không cần thiết.

Các đoạn Java sau minh họa các tệp riêng biệt của một ứng dụng Java 17 trở lên. Phần framework chỉ xuất hiện ở adapter và composition root.

### 5.1. Entity giữ quy tắc nghiệp vụ

```java
// demo/domain/Order.java
package demo.domain;

import java.util.Objects;

public record Order(String id, long subtotalVnd, Area area) {
    public enum Area { INNER_CITY, OUTER_CITY }

    public Order {
        if (id == null || id.isBlank() || subtotalVnd < 0) {
            throw new IllegalArgumentException("Dữ liệu đơn hàng không hợp lệ");
        }
        Objects.requireNonNull(area, "area");
    }

    public long shippingFeeVnd() {
        if (subtotalVnd >= 500_000L) return 0L;
        return switch (area) {
            case INNER_CITY -> 25_000L;
            case OUTER_CITY -> 40_000L;
        };
    }
}
```

`Order` không import HTTP, JDBC, Spring hay `OrderReader`. Quy tắc được mô tả bằng ngôn ngữ và dữ liệu nghiệp vụ. Việc dùng số nguyên đơn vị VNĐ giúp ví dụ tránh sai số số thực; ứng dụng đa tiền tệ cần mô hình tiền và quy tắc làm tròn riêng.

### 5.2. Application sở hữu output port

```java
// demo/application/OrderReader.java
package demo.application;

import demo.domain.Order;
import java.util.Optional;

@FunctionalInterface
public interface OrderReader {
    Optional<Order> findById(String id);
}
```

`OrderReader` là một **boundary/port** hướng ra dữ liệu: nó diễn đạt nhu cầu “đọc một đơn theo mã”, không hề quy định database, tên bảng hay ORM. Quan trọng là **abstraction thuộc phía application** vì use case cần nó; adapter sẽ phụ thuộc ngược vào interface này.

```java
// demo/application/QuoteShipping.java
package demo.application;

import demo.domain.Order;
import java.util.Objects;

public final class QuoteShipping {
    private final OrderReader orders;

    public QuoteShipping(OrderReader orders) {
        this.orders = Objects.requireNonNull(orders);
    }

    public long execute(String orderId) {
        Order order = orders.findById(orderId)
                .orElseThrow(() -> new IllegalArgumentException(
                        "Không tìm thấy đơn hàng: " + orderId));
        return order.shippingFeeVnd();
    }
}
```

Use case giữ hành vi: tải đơn, xử lý trường hợp không có đơn và tính phí. Vì không import adapter, nó có thể hoạt động với bất kỳ `OrderReader` nào tuân thủ hợp đồng.

### 5.3. Adapter triển khai port bằng JDBC

```java
// demo/adapter/jdbc/JdbcOrderReader.java
package demo.adapter.jdbc;

import demo.application.OrderReader;
import demo.domain.Order;
import java.sql.SQLException;
import java.util.Optional;
import javax.sql.DataSource;

public final class JdbcOrderReader implements OrderReader {
    private final DataSource dataSource;

    public JdbcOrderReader(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    @Override
    public Optional<Order> findById(String id) {
        String sql = "SELECT id, subtotal_vnd, area FROM orders WHERE id = ?";
        try (var connection = dataSource.getConnection();
             var statement = connection.prepareStatement(sql)) {
            statement.setString(1, id);
            try (var rows = statement.executeQuery()) {
                if (!rows.next()) return Optional.empty();
                return Optional.of(new Order(
                        rows.getString("id"),
                        rows.getLong("subtotal_vnd"),
                        Order.Area.valueOf(rows.getString("area"))));
            }
        } catch (SQLException ex) {
            throw new IllegalStateException("Không đọc được đơn hàng", ex);
        }
    }
}
```

Adapter biết SQL và biến bản ghi thành `Order`. Ví dụ giả định cột `area` lưu tên enum đúng định dạng và các cột bắt buộc không null. Trong hệ thống thực, adapter còn cần xử lý ánh xạ giá trị, lỗi dữ liệu, transaction và chính sách retry theo yêu cầu. Những quyết định đó nên ở ranh giới thích hợp, thay vì rò rỉ kiểu `ResultSet` vào application.

### 5.4. Lắp ghép bằng DI thủ công

Một thành phần khởi tạo ứng dụng (**composition root**) tạo và nối các đối tượng:

```java
// demo/bootstrap/Bootstrap.java
package demo.bootstrap;

import demo.adapter.jdbc.JdbcOrderReader;
import demo.application.OrderReader;
import demo.application.QuoteShipping;
import javax.sql.DataSource;

public final class Bootstrap {
    private Bootstrap() {}

    public static QuoteShipping buildQuoteShipping(DataSource dataSource) {
        OrderReader orderReader = new JdbcOrderReader(dataSource);
        return new QuoteShipping(orderReader);
    }
}
```

Đây đã là **DI**, đồng thời code use case tuân thủ **DIP** vì chỉ biết `OrderReader`. Chưa có IoC Container nào và cũng **không cần có** để đạt nguyên tắc phụ thuộc này.

Trong ví dụ thực, entry point cấp `DataSource` đã cấu hình cho `Bootstrap.buildQuoteShipping(dataSource)` rồi chuyển use case cho controller hoặc tác vụ cần sử dụng. Đây là một factory ở composition root, không phải mã khởi động toàn bộ ứng dụng.

## 6. IoC Container: tự động hóa việc lắp ghép

Khi hệ thống có nhiều use case và adapter, việc khởi tạo thủ công có thể kéo theo một chuỗi đối tượng dài:

```text
Web server
   -> Controller
       -> QuoteShipping
           -> OrderReader
               -> JdbcOrderReader
                   -> DataSource
```

**IoC Container** giữ cấu hình tạo object và giải quyết các phụ thuộc khi lắp ghép graph. Trong Spring, object được container quản lý thường gọi là **bean**. Container có thể hỗ trợ:

1. **Đăng ký cách tạo object:** khai báo bean/provider, annotation hoặc cấu hình.
2. **Tìm và cung cấp dependency:** dùng loại, tên hoặc qualifier để chọn một hiện thực phù hợp.
3. **Quản lý phạm vi sống:** ví dụ singleton, prototype hoặc request scope tùy container.
4. **Quản lý khởi tạo và kết thúc:** thứ tự lắp ghép, callback lifecycle và tài nguyên được quản lý.
5. **Phát hiện một số lỗi graph:** thiếu dependency, nhiều ứng viên hoặc vòng phụ thuộc không thể giải quyết.

### 6.1. Ví dụ IoC Container bằng Spring

Giữ nguyên `Order`, `OrderReader`, `QuoteShipping` và `JdbcOrderReader` ở trên. Chỉ cấu hình wiring ở phía ngoài:

```java
// demo/bootstrap/AppConfiguration.java
package demo.bootstrap;

import demo.adapter.jdbc.JdbcOrderReader;
import demo.application.OrderReader;
import demo.application.QuoteShipping;
import javax.sql.DataSource;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AppConfiguration {
    @Bean
    OrderReader orderReader(DataSource dataSource) {
        return new JdbcOrderReader(dataSource);
    }

    @Bean
    QuoteShipping quoteShipping(OrderReader orderReader) {
        return new QuoteShipping(orderReader);
    }
}
```

Khi Spring có một bean `DataSource` đã được cấu hình, container có thể tạo bean `OrderReader` từ nó rồi truyền `OrderReader` vào `QuoteShipping`. Việc chọn và tạo các object là trách nhiệm của **composition root/container**; use case vẫn là Java thuần và vẫn có thể khởi tạo thủ công trong bài test.

Spring ở đây là **một ví dụ về container**, không phải yêu cầu của Clean Architecture. Với CDI, Guice, .NET DI, NestJS hoặc container khác, cú pháp đăng ký/resolve có thể khác nhưng vai trò lắp ghép tương tự. Nếu có nhiều bean `OrderReader`, cần cơ chế phân biệt như qualifier hoặc cấu hình rõ ràng; container không thể đoán đúng chính sách nghiệp vụ.

### 6.2. Có container không có nghĩa tự động đúng kiến trúc

Một class application có thể được Spring khởi tạo nhưng vẫn phụ thuộc trực tiếp vào adapter:

```java
// Truyền qua Spring vẫn không sửa được phụ thuộc sai hướng.
@Component
public class QuoteShipping {
    private final JdbcOrderReader orders;

    public QuoteShipping(JdbcOrderReader orders) {
        this.orders = orders;
    }
}
```

Đoạn này có thể dùng **DI do container thực hiện**, nhưng **vi phạm DIP** vì lớp chính sách import `JdbcOrderReader` ở tầng ngoài. Container giải quyết cách tạo object; nó không tự quyết định abstraction nên thuộc tầng nào.

Ngược lại, `@Configuration` ở composition root **được phép biết cả use case lẫn adapter** vì nhiệm vụ của nó chính là kết nối các thành phần. Việc chấp nhận phụ thuộc cụ thể tại **điểm khởi động ở lớp ngoài** không đồng nghĩa cho phép chúng lan vào domain/application.

## 7. Luồng gọi khi chạy và hướng import là hai thứ khác nhau

Đây là chỗ dễ nhầm nhất khi học Clean Architecture:

```mermaid
flowchart LR
    C["HTTP Controller"] -->|"gọi"| U["QuoteShipping"]
    U -->|"tham chiếu kiểu"| P["OrderReader"]
    J["JdbcOrderReader"] -.->|"implements"| P
    J --> DB[("PostgreSQL")]
    R["Composition root / Container"] -->|"tạo, nối"| C
    R -->|"tạo, nối"| U
    R -->|"tạo, nối"| J
```

**Khi biên dịch/import**, `QuoteShipping` phụ thuộc `OrderReader`. `JdbcOrderReader` cũng phụ thuộc `OrderReader`. **Khi chương trình chạy**, `QuoteShipping.execute()` gọi `OrderReader.findById()`, nhưng object thực nhận lời gọi có thể là `JdbcOrderReader` do container đã nối vào.

Nói cách khác:

- **DIP quyết định đường phụ thuộc mã nguồn.**
- **DI quyết định object nào được cấp cho constructor.**
- **IoC Container điều phối các thao tác lắp ghép, scope và lifecycle theo cấu hình.**

Không nên hiểu “đảo ngược phụ thuộc” là “mọi lời gọi runtime phải hướng ngược trở vào”. Chính hợp đồng trung gian cho phép việc gọi đi ra ngoài nhưng mã use case vẫn độc lập với adapter.

## 8. Những tổ hợp có thể gặp trong dự án

| Tình huống | DIP đúng? | Có DI? | Có container? | Nhận xét |
| --- | --- | --- | --- | --- |
| Use case nhận `JdbcOrderReader` qua constructor | Không | Có | Không bắt buộc | Cách cung cấp object tốt hơn tự `new`, nhưng chiều phụ thuộc vẫn sai |
| Use case nhận `OrderReader`, main tạo `JdbcOrderReader` rồi truyền vào | Có | Có | Không | Thường là đủ cho hệ thống nhỏ hoặc ứng dụng có ít dependency |
| Spring truyền thẳng bean `JdbcOrderReader` vào use case | Không | Có | Có | Framework không sửa thiết kế phụ thuộc sai |
| Spring cấu hình `OrderReader` port và hiện thực JDBC ở ngoài | Có | Có | Có | Phân tách chính sách, cơ chế và wiring |
| Hàm domain thuần chỉ nhận giá trị, không dùng service ngoài | Không cần áp dụng DIP tại đây | Không cần service injection | Không cần | Không nên tạo interface/container nếu không có dependency cần cách ly |

**Lưu ý:** “Có DIP” trong bảng nghĩa là **tại ranh giới application → persistence của ví dụ**, không phải chứng nhận toàn bộ hệ thống tuân thủ mọi quy tắc kiến trúc.

## 9. Unit test cho use case: bằng chứng về ranh giới

Khi use case nhận một `OrderReader` qua constructor, ta có thể thay adapter thật bằng fake mà **không chạy Spring, không mở kết nối PostgreSQL**:

```java
// demo/application/QuoteShippingTest.java (JUnit 5)
package demo.application;

import demo.domain.Order;
import java.util.Optional;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class QuoteShippingTest {
    @Test
    void appliesShippingPolicyUsingFakeReader() {
        OrderReader fake = id -> Optional.of(
                new Order("A1", 200_000L, Order.Area.INNER_CITY));

        QuoteShipping useCase = new QuoteShipping(fake);

        assertEquals(25_000L, useCase.execute("A1"));
    }

    @Test
    void reportsMissingOrder() {
        OrderReader fake = id -> Optional.empty();
        QuoteShipping useCase = new QuoteShipping(fake);

        assertThrows(IllegalArgumentException.class,
                () -> useCase.execute("NOT-FOUND"));
    }
}
```

Ví dụ fake đầu tiên cố ý chỉ phục vụ một tình huống; trong bộ test lớn, fake có thể dùng `Map<String, Order>` để phản ánh tìm kiếm theo mã. Việc test thuần chạy được nhờ thiết kế dependency rõ ràng, **không phụ thuộc tính năng tự động của Spring**.

Vẫn cần **integration test** cho `JdbcOrderReader` với schema dữ liệu thật hoặc môi trường đại diện: xác minh câu SQL, ánh xạ `area`, lỗi kết nối và giao dịch. Cũng cần kiểm tra cấu hình container có đủ bean, đúng scope và resolve thành công; unit test không chứng minh phần wiring hoạt động.

### Kiểm tra hướng phụ thuộc bằng công cụ

Ngoài test hành vi, có thể đặt quy tắc module hoặc kiểm tra import:

```text
domain       -> không import application, adapter, bootstrap, Spring
application  -> có thể import domain; không import adapter, bootstrap, JDBC/Spring
adapter      -> có thể import application/domain và thư viện kỹ thuật
bootstrap    -> được import application, adapter và framework để nối dependency
```

Các quy tắc này có thể kiểm tra bằng ArchUnit, module boundary checker, lint hoặc cấu hình build phù hợp. Việc áp dụng phụ thuộc vào cách chia module/package thực tế; mục đích là làm sai lệch chiều import dễ bị phát hiện trước khi triển khai.

## 10. Những lỗi thiết kế thường gặp

### 10.1. Dùng container như một Service Locator toàn cục

```java
// Không nên đưa container vào use case để tự đi tìm dependency.
public final class QuoteShipping {
    public long execute(String id) {
        OrderReader orders = GlobalContainer.getBean(OrderReader.class);
        return orders.findById(id).orElseThrow().shippingFeeVnd();
    }
}
```

Dependency của `QuoteShipping` không còn hiển thị trong constructor; unit test phải chuẩn bị container hoặc trạng thái toàn cục; mã application phụ thuộc API bên ngoài. Cách tốt hơn là **để composition root resolve**, rồi truyền `OrderReader` vào use case. Không nhầm việc container tự tạo dependency lúc khởi động với việc domain/use case chủ động tìm object trong container.

### 10.2. Đưa annotation của framework vào domain khi chưa cần

Gắn `@Component`, `@Autowired` hoặc các annotation persistence lên khắp entity/use case chỉ để container tự dò bean có thể làm chính sách khó tách khỏi framework. Không phải annotation nào cũng gây hại như nhau; điểm cần kiểm tra là **domain/application có phải import thư viện framework để biên dịch hoặc kiểm thử không**.

Cách dùng cấu hình `@Bean` ở phía bootstrap như ví dụ trên cho phép domain và use case giữ độc lập với Spring. Khi thực tế chọn giải pháp khác, hãy đánh giá chi phí phụ thuộc thay vì áp dụng máy móc.

### 10.3. Abstraction tiết lộ chi tiết hạ tầng

```java
// Không phù hợp cho port do application sở hữu:
interface OrderReader {
    java.sql.ResultSet findById(String id);
}
```

Tuy tên là interface, `ResultSet` bắt use case biết JDBC và vòng đời kết nối. Port nên trả kiểu nghiệp vụ hoặc kiểu dữ liệu được phía trong định nghĩa. Tương tự, tránh mang `JpaRepository`, HTTP request, ORM entity, SDK response vào hợp đồng use case nếu chúng chỉ là chi tiết adapter.

### 10.4. Circular dependency và scope không phù hợp

Nếu `ServiceA` cần `ServiceB` và `ServiceB` lại cần `ServiceA`, container có thể báo lỗi hoặc buộc dùng giải pháp tạo object phức tạp. Đây thường là dấu hiệu cần xét lại trách nhiệm hoặc giao thức tương tác giữa hai thành phần, không chỉ tìm cách làm container im lặng.

Nếu một singleton giữ trực tiếp đối tượng chứa dữ liệu thay đổi theo request, có thể dẫn tới chia sẻ trạng thái ngoài ý muốn. Scope và thread safety là vấn đề triển khai riêng mà DI/container không tự bảo đảm cho thiết kế tùy ý.

### 10.5. Lạm dụng abstraction và container

Với một tác vụ nhỏ chỉ có vài hàm thuần, đưa mọi object vào container làm tăng chi phí đọc code, cấu hình và debug. Hãy ưu tiên mô hình đơn giản nhất đáp ứng nhu cầu thực: constructor injection thủ công có thể đủ lâu dài. Chỉ bổ sung container khi dependency graph, lifecycle hay cấu hình trở nên đáng để tự động hóa.

## 11. Cách quyết định trong một dự án thực tế

Khi bắt đầu hoặc refactor một chức năng, đi theo thứ tự:

1. **Xác định chính sách cần bảo vệ:** quy tắc tính phí, điều kiện hoàn tiền, điều phối một use case, ràng buộc nghiệp vụ.
2. **Xác định chi tiết có thể thay thế:** JDBC, HTTP client, gateway thanh toán, filesystem, message broker, giao diện.
3. **Thiết kế port theo nhu cầu use case:** đặt interface và dữ liệu hợp đồng về phía application/domain phù hợp; tránh để chi tiết bên ngoài xuất hiện trong kiểu trả về.
4. **Viết adapter phụ thuộc vào port:** adapter chịu trách nhiệm ánh xạ và tương tác kỹ thuật.
5. **Chọn cách cung cấp dependency:** constructor injection thủ công hoặc IoC Container ở composition root.
6. **Kiểm chứng:** test use case với fake, test adapter bằng integration test, test wiring và chặn import sai chiều.

Ví dụ nếu nhóm thay PostgreSQL bằng một dịch vụ HTTP đọc đơn hàng: cần thêm `HttpOrderReader implements OrderReader` và sửa wiring. Nếu hợp đồng dữ liệu và hành vi không đổi, `QuoteShipping` cùng logic phí giao hàng có thể giữ nguyên. Nếu nguồn mới không hỗ trợ bảo đảm nhất quán mà use case yêu cầu, phải đánh giá lại port và luồng nghiệp vụ; DIP không bảo đảm mọi lần thay hạ tầng đều miễn phí.

## 12. Tự kiểm tra: bạn có phân biệt đúng không?

**Câu 1.** Use case nhận `PaymentGateway` qua constructor, adapter `StripeGateway` hiện thực `PaymentGateway` và main tự `new` rồi truyền vào. Hệ thống có cần Spring mới là Clean Architecture không?

*Gợi ý:* Không. Port do phía chính sách sở hữu và adapter phụ thuộc port thể hiện DIP; việc main truyền object là DI; container chỉ là lựa chọn quản lý lắp ghép.

**Câu 2.** Một class có `@Autowired` nhưng tham số constructor là `MysqlUserRepository` cụ thể. Class có DI không? Có tuân thủ DIP tại ranh giới persistence không?

*Gợi ý:* Có DI; chưa thể hiện DIP ở ranh giới đó vì tầng chính sách phụ thuộc adapter cụ thể.

**Câu 3.** Để unit test use case, bạn phải gọi `SpringApplication.run(...)` rồi mới tạo được một object. Đây có chắc là bằng chứng kiến trúc sai không?

*Gợi ý:* Chưa đủ để kết luận cho toàn hệ thống. Hãy tìm nguyên nhân: use case cần bean/framework vì lộ chi tiết kỹ thuật, hay chỉ do cách viết test? Một use case thuần với dependency qua constructor thường có thể khởi tạo trực tiếp.

**Câu 4.** Tại sao `AppConfiguration` được phép import `JdbcOrderReader`, nhưng `QuoteShipping` nên tránh import nó?

*Gợi ý:* `AppConfiguration` là composition root ở phía ngoài, có nhiệm vụ nối hiện thực; `QuoteShipping` chứa chính sách, cần độc lập với lựa chọn JDBC.

**Bài tập nhỏ:** Vẽ sơ đồ mã nguồn và sơ đồ gọi lúc chạy cho hệ thống “đặt hàng → tính phí → gửi email”. Đánh dấu port dành cho dịch vụ gửi email, adapter SMTP và composition root. Thử thay SMTP bằng API email: nêu chính xác code nào cần sửa và test nào cần chạy.

## 13. Ghi nhớ

- **DIP** trả lời: *Ai phụ thuộc vào abstraction nào?* Chính sách cấp cao không bị khóa vào chi tiết cấp thấp.
- **DI** trả lời: *Đối tượng nhận cộng tác viên bằng cách nào?* Constructor injection có thể làm hoàn toàn thủ công.
- **IoC Container** trả lời: *Ai tạo, nối và quản lý các object?* Container tự động hóa wiring/lifecycle nhưng không tự thiết kế ranh giới đúng.
- **Dependency Rule** trong Clean Architecture yêu cầu import hướng vào phía chính sách. **Port thuộc phía trong, adapter hiện thực ở phía ngoài, composition root nối chúng lại**.

Nhận diện đúng ba khái niệm này giúp thiết kế Clean Architecture dễ thay đổi hơn, tránh lẫn framework vào nghiệp vụ và giữ cho các bài kiểm thử use case độc lập với cơ sở dữ liệu hoặc container.
