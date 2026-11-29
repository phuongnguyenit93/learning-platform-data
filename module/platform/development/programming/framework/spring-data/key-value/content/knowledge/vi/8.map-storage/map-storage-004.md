# Khởi tạo adapter bằng cấu trúc Map có dữ liệu ban đầu

Spring Data KeyValue có thể dùng `MapKeyValueAdapter` để lưu entity trong bộ nhớ của ứng dụng. Thay vì bắt đầu với một kho rỗng, ta có thể truyền vào adapter một cấu trúc Map đã chứa dữ liệu ban đầu. Cách này hữu ích khi cần dựng dữ liệu mẫu, tạo môi trường demo, chuẩn bị dữ liệu tra cứu hoặc kiểm thử một luồng nghiệp vụ mà không cần khởi động máy chủ lưu trữ riêng.

Điểm quan trọng là cấu trúc Map có hai cấp: cấp ngoài ánh xạ **keyspace** tới một Map con; Map con ánh xạ **ID** tới entity. Khi khởi tạo dữ liệu, tên keyspace và ID trong Map phải khớp với metadata của entity. Sau khi adapter được tạo, `KeyValueTemplate` hoặc repository có thể đọc và thay đổi dữ liệu trong cùng vùng Map đó.

## 1. Cấu trúc dữ liệu mà Map adapter sử dụng

Về mặt khái niệm, vùng lưu trữ có dạng:

```text
store
└── products                  (keyspace)
    ├── p-100                 (ID) -> Product("p-100", "Keyboard", 890000)
    └── p-200                 (ID) -> Product("p-200", "Mouse", 350000)
```

Trong Java, kiểu dữ liệu tương ứng là `Map<String, Map<Object, Object>>`:

- Map ngoài dùng tên keyspace làm khóa.
- Map con giữ các entity thuộc keyspace đó.
- Khóa của Map con là ID của entity.
- Giá trị của Map con là đối tượng được lưu.

Ví dụ một Map chỉ có dạng `Map<String, Product>` không thể hiện riêng nhiều keyspace. Cấu trúc hai cấp cho phép adapter quản lý nhiều loại entity trong cùng một vùng lưu trữ mà không trộn khóa của chúng.

## 2. Khai báo entity và keyspace tường minh

Để dữ liệu khởi tạo có keyspace xác định, có thể đánh dấu entity bằng `@KeySpace`. Đồng thời, dùng `@Id` cho property làm khóa:

```java
package com.example.keyvalue.product;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;
    private long price;

    protected Product() {
    }

    public Product(String id, String name, long price) {
        this.id = id;
        this.name = name;
        this.price = price;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public long getPrice() {
        return price;
    }
}
```

`@KeySpace("products")` đặt tên keyspace cho `Product`; `@Id` xác định khóa trong keyspace đó. Khi không khai báo keyspace tường minh, Spring Data dùng quy tắc phân giải keyspace của mapping context. Trong ví dụ có dữ liệu khởi tạo, đặt tên rõ ràng giúp Map bên ngoài khớp với keyspace mà adapter sẽ tra cứu.

Tên keyspace phải được dùng nhất quán ở cả hai phía. Nếu Map ban đầu đặt dữ liệu dưới `product` nhưng entity được ánh xạ tới `products`, thao tác tìm theo `Product.class` sẽ không tìm thấy phần tử trong vùng dữ liệu đã chuẩn bị.

## 3. Tạo Map và nạp dữ liệu ban đầu

Tạo một Map ngoài và Map con có thể thay đổi. Dùng `ConcurrentHashMap` cho cả hai cấp để có hành vi an toàn hơn khi nhiều luồng cùng truy cập:

```java
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

public Map<String, Map<Object, Object>> initialStore() {
    Map<Object, Object> products = new ConcurrentHashMap<>();
    products.put("p-100", new Product("p-100", "Keyboard", 890000));
    products.put("p-200", new Product("p-200", "Mouse", 350000));

    Map<String, Map<Object, Object>> store = new ConcurrentHashMap<>();
    store.put("products", products);

    return store;
}
```

Mỗi lệnh `put` trong Map con sử dụng ID làm khóa và entity làm giá trị. ID trong Map phải trùng với giá trị property `id` bên trong entity. Nếu hai giá trị khác nhau, adapter có thể tìm được entry bằng khóa Map nhưng entity lại mang một ID khác, gây khó hiểu khi cập nhật hoặc xóa.

Có thể thêm nhiều keyspace vào cùng Map ngoài. Ví dụ, nếu ứng dụng có `Customer` với keyspace `customers`, tạo một Map con riêng rồi đặt vào `store` dưới khóa `customers`. Không đặt entity `Customer` vào Map `products` chỉ vì hai entity có cùng kiểu ID.

## 4. Khởi tạo MapKeyValueAdapter và KeyValueTemplate

`MapKeyValueAdapter` nhận cấu trúc Map làm vùng lưu trữ nền. Sau đó, tạo `KeyValueTemplate` từ adapter để thao tác với entity theo metadata Spring Data:

```java
import org.springframework.data.map.MapKeyValueAdapter;
import org.springframework.data.keyvalue.core.KeyValueTemplate;

Map<String, Map<Object, Object>> store = initialStore();

MapKeyValueAdapter adapter = new MapKeyValueAdapter(store);
KeyValueTemplate template = new KeyValueTemplate(adapter);
```

Thứ tự khởi tạo có ý nghĩa:

1. Tạo các Map con và nạp entity ban đầu.
2. Đặt từng Map con vào Map ngoài bằng đúng tên keyspace.
3. Truyền Map ngoài vào `MapKeyValueAdapter`.
4. Tạo `KeyValueTemplate` để thực hiện thao tác theo entity type và ID.

Adapter dùng Map đã truyền làm vùng lưu trữ. Vì vậy, các thao tác ghi qua template cập nhật cùng cấu trúc dữ liệu mà ta đã nạp. Hãy giữ Map ở phạm vi sống đủ dài cho ứng dụng; không tạo lại `initialStore()` mỗi lần xử lý một request nếu muốn dữ liệu đã thay đổi tiếp tục được giữ trong cùng tiến trình.

## 5. Đăng ký adapter và template thành Spring beans

Trong ứng dụng Spring Boot, có thể khởi tạo vùng Map một lần khi context được tạo và đăng ký template dưới dạng bean:

```java
package com.example.keyvalue.config;

import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.map.MapKeyValueAdapter;
import org.springframework.data.map.repository.config.EnableMapRepositories;

import com.example.keyvalue.product.Product;

@Configuration
@EnableMapRepositories(basePackages = "com.example.keyvalue.product")
public class KeyValueConfig {

    @Bean
    public MapKeyValueAdapter mapKeyValueAdapter() {
        Map<Object, Object> products = new ConcurrentHashMap<>();
        products.put("p-100", new Product("p-100", "Keyboard", 890000));
        products.put("p-200", new Product("p-200", "Mouse", 350000));

        Map<String, Map<Object, Object>> store = new ConcurrentHashMap<>();
        store.put("products", products);

        return new MapKeyValueAdapter(store);
    }

    @Bean
    public KeyValueTemplate keyValueTemplate(MapKeyValueAdapter adapter) {
        return new KeyValueTemplate(adapter);
    }
}
```

Spring quản lý vòng đời của hai bean. Những service nhận `KeyValueTemplate` qua constructor sẽ dùng cùng adapter và cùng Map đã khởi tạo. `@EnableMapRepositories` phát hiện repository trong package được chỉ định; repository dùng bean `keyValueTemplate` đã khai báo để nhìn thấy dữ liệu seed trong cùng Map adapter. Không đăng ký một template mặc định khác song song với template đã nạp dữ liệu, vì repository có thể thao tác trên một adapter khác và không nhìn thấy dữ liệu ban đầu.

## 6. Đọc dữ liệu đã nạp

Sau khi tạo template, đọc một entity bằng ID và kiểu entity:

```java
Product keyboard = template.findById("p-100", Product.class);
Product mouse = template.findById("p-200", Product.class);

System.out.println(keyboard.getName()); // Keyboard
System.out.println(mouse.getName());   // Mouse
```

Tham số kiểu `Product.class` giúp Spring Data xác định keyspace `products`. Nếu ID không tồn tại, `findById` trả về `null`; tầng dịch vụ cần xử lý trường hợp này:

```java
Product product = template.findById("p-999", Product.class);
if (product == null) {
    System.out.println("Không tìm thấy sản phẩm");
}
```

Có thể đọc toàn bộ entity trong keyspace:

```java
Iterable<Product> products = template.findAll(Product.class);
products.forEach(product -> System.out.println(product.getName()));
```

Kết quả ban đầu gồm `Keyboard` và `Mouse`. Thứ tự phần tử không nên được xem là thứ tự nghiệp vụ nếu ứng dụng không yêu cầu sắp xếp rõ ràng.

## 7. Ghi và cập nhật dữ liệu sau khi khởi tạo

Map ban đầu chỉ là trạng thái tại thời điểm tạo adapter. Ứng dụng có thể tiếp tục thêm hoặc cập nhật entity qua template:

```java
Product monitor = new Product("p-300", "Monitor", 3200000);
template.insert(monitor);

Product existing = template.findById("p-100", Product.class);
existing.setPrice(920000);
template.update(existing);
```

`insert` thể hiện ý định thêm entity mới; `update` thể hiện ý định thay đổi entity đã có. Các quy tắc về ID và hành vi khi khóa trùng cần được xác nhận theo adapter. Khi cần dùng thao tác `save` theo trạng thái entity mới/cũ, có thể dùng repository được cấu hình với cùng template.

Để xóa một entry, dùng thao tác delete với ID và kiểu entity:

```java
template.delete("p-200", Product.class);
```

Sau khi xóa, `findById("p-200", Product.class)` không còn trả về entity. Các thay đổi này tác động lên Map nền đang được adapter sử dụng trong tiến trình hiện tại.

## 8. Dữ liệu khởi tạo cần nhất quán

Khi tạo dữ liệu ban đầu, kiểm tra các điều kiện sau:

| Điều kiện | Vì sao cần thiết |
|---|---|
| Tên Map ngoài trùng keyspace | Template phải tra đúng vùng dữ liệu |
| Khóa Map con trùng ID entity | Đọc, cập nhật và xóa phải cùng nhận diện một đối tượng |
| ID không null và không trùng trong keyspace | Tránh entry không hợp lệ hoặc ghi đè dữ liệu |
| Map con có thể thay đổi | Adapter cần thêm, sửa và xóa entry trong quá trình chạy |
| Giá trị có đúng kiểu entity | Template/repository ánh xạ theo kiểu được yêu cầu |
| Dùng chung một Map instance | Các service phải nhìn thấy cùng trạng thái dữ liệu |

Ví dụ lỗi thường gặp là nạp entity có ID `p-100` dưới khóa `100`. Khi gọi `findById("p-100", Product.class)`, adapter tìm key `p-100`, trong khi Map chỉ có key `100`. Dữ liệu vẫn nằm trong Map nhưng không thể truy cập bằng định danh mà ứng dụng mong đợi.

Một lỗi khác là dùng `Map.of(...)` hoặc `Collections.unmodifiableMap(...)` cho vùng lưu trữ. Những cấu trúc này không hỗ trợ thay đổi, trong khi adapter cần cập nhật Map khi insert, update hoặc delete. Hãy dùng Map mutable phù hợp, ví dụ `ConcurrentHashMap`.

## 9. Nạp dữ liệu mẫu có tính lặp lại

Nếu quá trình khởi tạo có thể chạy nhiều lần, cần quyết định rõ dữ liệu mẫu được thay thế hay chỉ thêm khi chưa có. Dùng `put` sẽ thay thế giá trị hiện có dưới cùng một khóa:

```java
products.put("p-100", new Product("p-100", "Keyboard", 890000));
```

Với Map là `ConcurrentHashMap`, có thể dùng `putIfAbsent` nếu chỉ muốn thêm dữ liệu khi khóa chưa tồn tại:

```java
products.putIfAbsent(
        "p-100",
        new Product("p-100", "Keyboard", 890000)
);
```

Chọn cách phù hợp với mục đích seed:

- Dữ liệu demo cần cố định sau mỗi lần khởi tạo: thay thế bằng `put` để kết quả dễ dự đoán.
- Dữ liệu đã được chỉnh sửa trong lúc chạy cần được giữ lại: dùng `putIfAbsent` để không ghi đè entry hiện tại.
- Dữ liệu mẫu phụ thuộc môi trường: đặt logic tạo dữ liệu ở cấu hình hoặc profile tương ứng, không trộn với luồng xử lý request.

Không nên vừa seed lại toàn bộ Map ở mỗi request vừa kỳ vọng dữ liệu người dùng vừa cập nhật sẽ được giữ nguyên. Seed là bước khởi tạo vùng dữ liệu, nên chạy tại thời điểm cấu hình ứng dụng hoặc trong một bước chuẩn bị có chủ đích.

## 10. Giới hạn của Map adapter

Map adapter phù hợp cho ví dụ, thử nghiệm và dữ liệu tạm trong một tiến trình. Cần hiểu các giới hạn sau:

- **Không bền vững:** dữ liệu trong Map mất khi tiến trình kết thúc, trừ khi ứng dụng tự bổ sung cơ chế ghi ra và nạp lại từ một nguồn khác.
- **Không tự chia sẻ giữa các instance:** hai instance ứng dụng có hai Map riêng nếu không dùng chung một cơ chế lưu trữ bên ngoài.
- **Bộ nhớ bị giới hạn bởi tiến trình:** toàn bộ entity được giữ trong heap, nên kích thước dữ liệu cần nằm trong giới hạn bộ nhớ ứng dụng.
- **Đồng thời phụ thuộc loại Map:** `ConcurrentHashMap` hỗ trợ thao tác đồng thời ở cấp Map; dùng `HashMap` hoặc Map không mutable có thể gây lỗi khi nhiều luồng ghi.
- **Không có đặc tính của kho phân tán:** không mặc định có replication, backup, durability, transaction hoặc query index như một hệ thống lưu trữ chuyên dụng.
- **Đối tượng có thể được giữ dưới dạng tham chiếu:** tránh chia sẻ entity mutable với nhiều nơi rồi thay đổi trực tiếp ngoài luồng repository/template, vì thay đổi đó có thể ảnh hưởng tới đối tượng đang nằm trong Map.

Khi cần dữ liệu tồn tại qua lần khởi động, chia sẻ giữa nhiều instance hoặc có khả năng truy vấn lớn, hãy chọn adapter gắn với kho lưu trữ đáp ứng yêu cầu. Mô hình entity và một phần API Spring Data có thể tiếp tục được dùng, nhưng cách cấu hình, truy vấn và bảo đảm nhất quán cần được đánh giá lại.

## 11. Tự kiểm tra cấu trúc Map ban đầu

Trước khi dùng adapter trong ứng dụng, kiểm tra lần lượt:

1. Map ngoài có key `products`.
2. Map con `products` chứa khóa `p-100` và `p-200`.
3. Mỗi giá trị là một `Product` có property ID khớp với khóa Map con.
4. `Product` được ánh xạ tới keyspace `products`.
5. `template.findById("p-100", Product.class)` đọc được Keyboard.
6. `template.findAll(Product.class)` trả về các entity đã seed.
7. Sau khi insert, update hoặc delete qua template, lần đọc tiếp theo phản ánh trạng thái mới trong cùng adapter.
8. Khởi động lại ứng dụng và xác nhận dữ liệu trong Map không được bảo đảm tồn tại nếu không có bước nạp lại.

Khi cấu trúc keyspace → ID → entity được khởi tạo nhất quán, `MapKeyValueAdapter` có thể bắt đầu với dữ liệu mẫu ngay từ lúc ứng dụng tạo context. `KeyValueTemplate` sau đó cung cấp cách truy cập entity theo metadata Spring Data, trong khi Map nền giữ trạng thái dữ liệu trong bộ nhớ của tiến trình.
