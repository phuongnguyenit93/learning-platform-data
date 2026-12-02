# Xóa toàn bộ dữ liệu theo kiểu và phạm vi keyspace liên quan

Spring Data KeyValue cung cấp nhiều mức thao tác xóa qua `KeyValueOperations`, được triển khai bởi `KeyValueTemplate`. Ứng dụng có thể xóa một entity theo ID, xóa toàn bộ dữ liệu thuộc keyspace được suy ra từ kiểu entity hoặc xóa toàn bộ dữ liệu trong một keyspace được chỉ định trực tiếp. Chọn đúng mức phạm vi rất quan trọng vì keyspace là một phần của địa chỉ lưu trữ và có thể được nhiều kiểu entity dùng chung.

Điểm cần nhớ là kiểu Java được truyền vào một thao tác không nhất thiết tạo ra một ranh giới xóa độc lập. Với adapter key-value dựa trên keyspace, thao tác xóa toàn bộ theo kiểu thường phân giải keyspace từ metadata của kiểu rồi yêu cầu adapter xóa nội dung của keyspace đó. Nếu nhiều kiểu entity dùng chung keyspace, dữ liệu của tất cả các kiểu trong namespace có thể bị ảnh hưởng.

## Ba mức phạm vi xóa

Một địa chỉ lưu trữ key-value được xác định bởi cặp `(keyspace, key)`. Từ mô hình này, có thể phân biệt ba nhu cầu:

| Nhu cầu | API thường dùng | Phạm vi |
|---|---|---|
| Xóa một entity | `delete(id, type)` hoặc `delete(object)` | Một key trong keyspace của entity |
| Xóa toàn bộ theo kiểu entity | `deleteAll(type)` | Keyspace được phân giải từ metadata của kiểu |
| Xóa toàn bộ keyspace chỉ định | `deleteAllOf(keyspace)` | Toàn bộ nội dung namespace được truyền vào |

Ví dụ, entity sản phẩm có keyspace `products`:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;

    // Constructor, getter và setter được lược bỏ.
}
```

Với entity này, sản phẩm có ID `p-100` được định vị tại `(products, p-100)`. Xóa theo ID chỉ nhắm đến key đó; xóa toàn bộ theo kiểu sẽ sử dụng keyspace `products`; xóa toàn bộ keyspace cũng nhắm đến namespace `products`, nhưng nhận tên namespace trực tiếp từ mã gọi.

## Xóa một entity theo ID hoặc object

Khi chỉ muốn xóa một bản ghi, dùng thao tác theo ID và kiểu entity:

```java
public void removeProduct(String id) {
    operations.delete(id, Product.class);
}
```

Kiểu `Product.class` giúp template xác định keyspace thông qua metadata. Nếu đã có object, có thể dùng overload nhận object:

```java
public void removeProduct(Product product) {
    operations.delete(product);
}
```

Thao tác nhận object cần lấy được định danh từ metadata của entity. Vì vậy, object phải có ID hợp lệ. Nếu ID null hoặc entity không có metadata định danh phù hợp, thao tác không thể xác định chính xác key cần xóa.

Xóa theo ID phù hợp khi ứng dụng đã biết định danh và muốn thể hiện rõ bản ghi mục tiêu. Xóa theo object phù hợp khi luồng nghiệp vụ đang giữ entity cần loại bỏ. Cả hai cách đều giới hạn vào một key theo keyspace được xác định từ kiểu entity.

## Xóa toàn bộ dữ liệu theo kiểu entity

`KeyValueOperations.deleteAll(Class<?> type)` nhận kiểu entity và sử dụng metadata để xác định keyspace tương ứng. Ví dụ:

```java
public void clearProducts() {
    operations.deleteAll(Product.class);
}
```

Với `Product` khai báo `@KeySpace("products")`, lời gọi trên yêu cầu xóa toàn bộ nội dung keyspace `products` theo cơ chế của adapter.

Tên phương thức có tham số kiểu entity dễ khiến người đọc nghĩ thao tác chỉ xóa những object có đúng lớp đó. Nhưng ranh giới mà adapter key-value nhận để xóa toàn bộ là keyspace. Vì vậy, nếu `Product` và `Customer` cùng dùng keyspace `records`, việc gọi `deleteAll(Product.class)` có thể xóa cả dữ liệu `Customer` trong cùng namespace. Không nên dùng phương thức này như một bộ lọc theo kiểu Java khi nhiều kiểu entity chia sẻ keyspace.

Trước khi gọi, cần kiểm tra metadata của entity và resolver đang được cấu hình để biết chính xác keyspace nào sẽ bị xóa. Đừng chỉ dựa vào tên lớp hoặc tên phương thức.

## Xóa toàn bộ theo tên keyspace

`KeyValueOperations.deleteAllOf(String keyspace)` cho phép chỉ định trực tiếp namespace:

```java
public void clearProductKeyspace() {
    operations.deleteAllOf("products");
}
```

Thao tác này xóa tất cả dữ liệu trong keyspace `products`, bất kể dữ liệu được ghi bởi repository hay service nào đang dùng cùng namespace. Đây là lựa chọn phù hợp khi chủ đích nghiệp vụ là dọn sạch toàn bộ một keyspace, ví dụ reset kho dữ liệu tạm hoặc xóa toàn bộ dữ liệu của một nhóm được quản lý riêng.

Với keyspace dùng chung, `deleteAllOf` tác động đến mọi kiểu entity trong namespace đó. Nó không nhận tham số kiểu entity nên không có cơ sở để chỉ giữ lại các value thuộc kiểu khác. Chỉ gọi khi phạm vi namespace đã được xác nhận và toàn bộ dữ liệu trong đó có thể bị xóa.

## Khác biệt giữa deleteAll(type) và deleteAllOf(keyspace)

Hai API có cách chỉ định phạm vi khác nhau:

| Tiêu chí | `deleteAll(type)` | `deleteAllOf(keyspace)` |
|---|---|---|
| Đầu vào | Lớp Java của entity | Tên keyspace |
| Cách xác định namespace | Metadata/resolver của kiểu entity | Chuỗi keyspace được truyền trực tiếp |
| Phạm vi ở tầng adapter | Toàn bộ keyspace đã phân giải | Toàn bộ keyspace được chỉ định |
| Rủi ro khi nhiều kiểu dùng chung keyspace | Có thể xóa dữ liệu của các kiểu cùng namespace | Xóa tất cả kiểu trong namespace theo chủ đích |
| Phù hợp khi | Muốn xóa namespace gắn với kiểu entity và đã xác nhận mapping | Muốn dọn toàn bộ một namespace cụ thể |

Sự khác nhau chủ yếu nằm ở cách xác định keyspace. Không nên hiểu `deleteAll(type)` là thao tác lọc và xóa từng object theo lớp nếu adapter chỉ nhận yêu cầu xóa toàn bộ keyspace.

## Vì sao chia sẻ keyspace làm tăng rủi ro?

Giả sử hai entity cùng dùng keyspace `records`:

```java
@KeySpace("records")
public class Product {
    @Id
    private String id;
    private String name;
}

@KeySpace("records")
public class Customer {
    @Id
    private String id;
    private String email;
}
```

Nếu ứng dụng lưu `Product("p-10")` và `Customer("c-20")`, hai key khác nhau nhưng vẫn thuộc cùng keyspace. Khi gọi:

```java
operations.deleteAll(Product.class);
```

template phân giải keyspace `records` từ metadata của `Product`. Adapter nhận yêu cầu xóa toàn bộ namespace `records`, nên record `Customer("c-20")` cũng có thể bị xóa. Việc hai lớp có thuộc tính khác nhau hoặc repository riêng không tự tạo ranh giới xóa ở tầng adapter.

Đây là lý do keyspace nên phản ánh nhóm dữ liệu có chung vòng đời và phạm vi quản trị. Nếu sản phẩm và khách hàng cần được xóa độc lập, hãy dùng keyspace riêng như `products` và `customers`.

## Nếu cần xóa một kiểu trong keyspace dùng chung

Không dùng `deleteAll(Product.class)` với giả định nó chỉ xóa Product nếu Product và Customer dùng chung namespace. Có một số hướng thiết kế:

1. **Tách keyspace:** lựa chọn đơn giản nhất khi mỗi kiểu có vòng đời hoặc chính sách dọn dẹp riêng.
2. **Dùng ID có tiền tố kiểu:** ví dụ `product:p-10` và `customer:c-20`, đồng thời lưu đúng ID đó trong thuộc tính định danh.
3. **Dùng discriminator và cơ chế lọc rõ ràng:** nếu backend hỗ trợ truy vấn theo kiểu dữ liệu, hãy lấy đúng các ID cần xóa rồi xóa từng bản ghi.
4. **Tạo lớp quản lý namespace riêng:** tập trung quy tắc tạo key, lọc dữ liệu và xóa theo loại vào một thành phần có thể kiểm thử.

Với các hướng dùng chung keyspace, việc xóa chọn lọc phụ thuộc query engine và adapter. Cần xác minh rằng truy vấn thực sự phân biệt được loại dữ liệu, và việc xóa từng ID dùng đúng keyspace. Một trường `type` trong object không tự khiến adapter lọc theo trường đó.

Ví dụ, nếu đã có danh sách ID Product được xác định an toàn, có thể xóa từng ID bằng thao tác theo kiểu:

```java
public void removeProducts(Collection<String> productIds) {
    for (String id : productIds) {
        operations.delete(id, Product.class);
    }
}
```

Trong ví dụ này, mỗi lần xóa chỉ nhắm một key, nhưng keyspace vẫn được phân giải từ `Product.class`. Cần bảo đảm danh sách ID chỉ chứa ID Product và không trùng với ID của kiểu khác đang dùng chung namespace. Nếu không thể bảo đảm điều đó, tách keyspace là phương án rõ ràng hơn.

## Thận trọng với xóa hàng loạt

Xóa toàn bộ keyspace là thao tác có ảnh hưởng lớn. Trước khi thực hiện trong ứng dụng thật, hãy xác minh:

- Tên keyspace được phân giải hoặc truyền vào là chính xác.
- Có những kiểu entity nào đang dùng chung keyspace.
- Có dữ liệu nào cần giữ lại, kể cả dữ liệu được ghi bởi thành phần khác không.
- Adapter có transaction, backup, snapshot hoặc cơ chế khôi phục phù hợp không.
- Ứng dụng có đang đọc/ghi cùng keyspace trong lúc xóa không.
- Quy trình có thể chạy lặp lại an toàn hay không.

Không phải adapter nào cũng cung cấp transaction hoặc rollback cho thao tác xóa toàn bộ. Nếu xóa đã hoàn tất ở backend không hỗ trợ khôi phục, ứng dụng không thể lấy lại dữ liệu chỉ bằng cách gọi repository hoặc template.

Với dữ liệu quan trọng, nên có bước kiểm tra phạm vi trước khi xóa: ghi log keyspace và loại thao tác, đếm hoặc liệt kê dữ liệu bằng API được hỗ trợ, xác nhận điều kiện nghiệp vụ, rồi mới thực hiện. Việc đếm trước chỉ hỗ trợ kiểm tra; nếu có ghi đồng thời, số lượng có thể thay đổi giữa bước kiểm tra và bước xóa.

## Ví dụ service quản lý phạm vi xóa

Có thể đặt các thao tác xóa sau một service có tên thể hiện rõ phạm vi:

```java
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.stereotype.Service;

@Service
public class ProductCleanupService {

    private final KeyValueOperations operations;

    public ProductCleanupService(KeyValueOperations operations) {
        this.operations = operations;
    }

    public void deleteOne(String productId) {
        operations.delete(productId, Product.class);
    }

    public void deleteAllProducts() {
        operations.deleteAll(Product.class);
    }

    public void deleteEntireProductKeyspace() {
        operations.deleteAllOf("products");
    }
}
```

Các phương thức có tên riêng giúp người gọi phân biệt xóa một bản ghi với xóa toàn bộ namespace. Tuy nhiên, tên phương thức ở service không thay đổi ngữ nghĩa của adapter. Nếu `Product` chia sẻ keyspace với entity khác, `deleteAllProducts()` vẫn có thể xóa toàn bộ dữ liệu của namespace dùng chung. Hãy giữ keyspace riêng nếu muốn phạm vi xóa toàn bộ tương ứng với một kiểu entity.

## Kiểm thử phạm vi xóa

Nên kiểm thử bằng dữ liệu đại diện cho các kiểu entity và keyspace thực tế:

| Kịch bản | Điều cần xác minh |
|---|---|
| Xóa một Product theo ID | Chỉ key tương ứng bị xóa |
| Xóa Product theo object | ID được lấy đúng từ metadata entity |
| `deleteAll(Product.class)` với keyspace riêng | Toàn bộ dữ liệu của keyspace Product bị xóa |
| Product và Customer dùng chung keyspace rồi gọi `deleteAll(Product.class)` | Xác minh dữ liệu Customer có bị xóa cùng hay không |
| Gọi `deleteAllOf("records")` | Toàn bộ nội dung namespace records bị xóa |
| Truyền sai keyspace | Xác minh thao tác không ảnh hưởng namespace ngoài dự kiến |
| Có thao tác ghi đồng thời | Xác minh adapter xử lý yêu cầu ghi và xóa theo hợp đồng nào |

Kiểm thử trên Map adapter hữu ích để hiểu phạm vi keyspace trong một tiến trình. Với backend khác, cần chạy kiểm thử tích hợp trên adapter thực tế vì khả năng transaction, đồng thời và phục hồi có thể khác.

## Kết luận

`delete(id, type)` và `delete(object)` nhắm đến một entity; `deleteAll(type)` xóa toàn bộ keyspace được phân giải từ metadata của kiểu; `deleteAllOf(keyspace)` xóa toàn bộ namespace được chỉ định trực tiếp. Nếu nhiều kiểu entity dùng chung keyspace, xóa toàn bộ theo một kiểu có thể ảnh hưởng đến tất cả kiểu trong namespace. Hãy thiết kế keyspace theo vòng đời dữ liệu, xác nhận phạm vi trước khi xóa hàng loạt và kiểm thử với adapter thực tế.
