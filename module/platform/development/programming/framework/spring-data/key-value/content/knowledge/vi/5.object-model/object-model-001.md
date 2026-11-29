# Thiết kế POJO cho dữ liệu khóa–giá trị

Trong Spring Data KeyValue, đối tượng miền là giá trị mà ứng dụng lưu dưới một định danh thuộc một keyspace. Vì vậy, một POJO tốt cần thể hiện rõ dữ liệu nghiệp vụ, có định danh ổn định và có cấu trúc mà Spring Data cùng adapter đang dùng có thể đọc, ghi. Thiết kế lớp miền nên bắt đầu từ ý nghĩa của dữ liệu và vòng đời của nó, sau đó mới chọn cách ánh xạ phù hợp.

Một mô hình đơn giản có thể biểu diễn như sau:

```text
KeyValue store
└── keyspace: products
    ├── id: P-100 -> Product
    └── id: P-200 -> Product

Product
├── id
├── name
├── price
├── status
├── tags
└── details
```

Trong mô hình này, `products` xác định phạm vi dữ liệu, `id` định vị một sản phẩm trong phạm vi đó, còn các thuộc tính còn lại mô tả trạng thái của sản phẩm. Ta sẽ xây dựng POJO `Product` theo cách này và tìm hiểu các quyết định thiết kế ảnh hưởng đến mapping, truy vấn và khả năng thay adapter.

## 1. POJO trong Spring Data KeyValue

POJO (Plain Old Java Object) là một lớp Java thông thường dùng để biểu diễn dữ liệu. Một POJO miền không cần kế thừa lớp nền đặc biệt của Spring Data. Spring Data nhận diện các thuộc tính và metadata của lớp thông qua mapping context cùng các annotation mà ứng dụng khai báo.

Với Spring Data KeyValue, các annotation thường gặp trong mô hình cơ bản là:

| Annotation | Gói | Mục đích |
|---|---|---|
| `@Id` | `org.springframework.data.annotation` | Đánh dấu thuộc tính định danh của đối tượng |
| `@KeySpace` | `org.springframework.data.keyvalue.annotation` | Khai báo keyspace gắn với kiểu miền |
| `@Transient` | `org.springframework.data.annotation` | Đánh dấu thuộc tính không tham gia mapping lưu trữ |

`@Id` và `@KeySpace` thuộc hệ thống annotation của Spring Data. Không cần dùng `@Entity`, `@Table`, `@Column` hoặc các annotation quan hệ của JPA để mô tả một đối tượng KeyValue thuần túy. Các annotation JPA thuộc mô hình persistence khác và không tự định nghĩa keyspace cho Spring Data KeyValue.

Một POJO cơ bản thường có các thành phần:

- Thuộc tính ID ổn định để xác định bản ghi.
- Các thuộc tính mô tả trạng thái nghiệp vụ.
- Constructor và accessor phù hợp với chiến lược tạo đối tượng, đọc và ghi thuộc tính.
- Kiểu dữ liệu rõ ràng, có thể được adapter hỗ trợ hoặc chuyển đổi.
- Quy tắc kiểm tra dữ liệu để đối tượng không rơi vào trạng thái không hợp lệ.

## 2. Xác định ID và keyspace

Địa chỉ logic của một đối tượng KeyValue có thể xem là cặp `(keyspace, id)`. Keyspace cho biết nhóm dữ liệu; ID xác định bản ghi trong nhóm đó. Do vậy, ID chỉ cần duy nhất trong keyspace tương ứng, còn các keyspace khác nhau có thể sử dụng cùng một giá trị ID.

Ví dụ:

| Keyspace | ID | Đối tượng |
|---|---|---|
| `products` | `P-100` | Sản phẩm bàn phím |
| `products` | `P-200` | Sản phẩm chuột |
| `customers` | `P-100` | Khách hàng có mã `P-100` |

Hai bản ghi có ID `P-100` ở hai keyspace khác nhau không phải cùng một vị trí dữ liệu. Nhưng nếu hai sản phẩm cùng được ghi vào keyspace `products` với ID `P-100`, chúng sẽ cùng nhắm tới một vị trí định danh.

Khai báo keyspace tường minh giúp người đọc hiểu ngay kiểu miền thuộc vùng dữ liệu nào:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    // Các thuộc tính khác...
}
```

Chọn ID theo các tiêu chí sau:

- **Ổn định:** ID không thay đổi khi tên, giá hoặc trạng thái của đối tượng thay đổi.
- **Không rỗng:** đối tượng được lưu cần có ID hợp lệ theo quy tắc của ứng dụng và adapter.
- **Có kiểu rõ ràng:** `String`, `UUID` hoặc kiểu số thường dễ dùng và dễ kiểm thử.
- **Có phạm vi:** xác định ID duy nhất trong keyspace nào, đặc biệt khi dữ liệu đến từ nhiều hệ thống.

Trong ví dụ thực hành, ứng dụng tự cấp mã như `P-100`. Với hệ thống thực tế, ID có thể được tạo từ UUID, mã nghiệp vụ hoặc một dịch vụ cấp số. Dù chọn cách nào, hãy thống nhất quy tắc tạo ID ở tầng nghiệp vụ thay vì để mỗi nơi ghi dữ liệu tự tạo một định dạng khác nhau.

Không nên dùng tên sản phẩm hoặc một thuộc tính có thể chỉnh sửa làm ID nếu thuộc tính đó không thực sự là định danh ổn định. Đổi tên sản phẩm khi đó sẽ tương đương với việc thay đổi địa chỉ bản ghi, khiến ứng dụng phải xử lý di chuyển hoặc xóa dữ liệu cũ.

## 3. Thiết kế một POJO Product hoàn chỉnh

Giả sử ứng dụng quản lý danh mục sản phẩm. Một sản phẩm có mã, tên, giá, trạng thái, các nhãn và thông tin chi tiết. Ta dùng các kiểu dữ liệu Java rõ nghĩa để biểu diễn những trường này.

Tạo `ProductStatus.java`:

```java
package com.example.keyvalue.product;

public enum ProductStatus {
    DRAFT,
    ACTIVE,
    DISCONTINUED
}
```

Tạo `ProductDetails.java`:

```java
package com.example.keyvalue.product;

public class ProductDetails {

    private String manufacturer;
    private String description;

    protected ProductDetails() {
    }

    public ProductDetails(String manufacturer, String description) {
        this.manufacturer = manufacturer;
        this.description = description;
    }

    public String getManufacturer() {
        return manufacturer;
    }

    public void setManufacturer(String manufacturer) {
        this.manufacturer = manufacturer;
    }

    public String getDescription() {
        return description;
    }

    public void setDescription(String description) {
        this.description = description;
    }
}
```

Tạo `Product.java`:

```java
package com.example.keyvalue.product;

import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Transient;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;
    private BigDecimal price;
    private ProductStatus status;
    private List<String> tags = new ArrayList<>();
    private ProductDetails details;

    @Transient
    private String displayLabel;

    protected Product() {
    }

    public Product(String id, String name, BigDecimal price,
                   ProductStatus status, ProductDetails details) {
        this.id = requireText(id, "id");
        this.name = requireText(name, "name");
        this.price = Objects.requireNonNull(price, "price");
        if (price.signum() < 0) {
            throw new IllegalArgumentException("price must not be negative");
        }
        this.status = Objects.requireNonNull(status, "status");
        this.details = details;
    }

    private static String requireText(String value, String field) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(field + " must not be blank");
        }
        return value;
    }

    public String getId() {
        return id;
    }

    public void setId(String id) {
        this.id = requireText(id, "id");
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = requireText(name, "name");
    }

    public BigDecimal getPrice() {
        return price;
    }

    public void setPrice(BigDecimal price) {
        Objects.requireNonNull(price, "price");
        if (price.signum() < 0) {
            throw new IllegalArgumentException("price must not be negative");
        }
        this.price = price;
    }

    public ProductStatus getStatus() {
        return status;
    }

    public void setStatus(ProductStatus status) {
        this.status = Objects.requireNonNull(status, "status");
    }

    public List<String> getTags() {
        return tags;
    }

    public void setTags(List<String> tags) {
        this.tags = tags == null ? new ArrayList<>() : new ArrayList<>(tags);
    }

    public ProductDetails getDetails() {
        return details;
    }

    public void setDetails(ProductDetails details) {
        this.details = details;
    }

    public String getDisplayLabel() {
        return displayLabel;
    }

    public void setDisplayLabel(String displayLabel) {
        this.displayLabel = displayLabel;
    }

    public String formattedLabel() {
        return name + " (" + id + ")";
    }
}
```

Lớp này minh họa một JavaBean có constructor không tham số và getter/setter. Đây là phong cách dễ hiểu, tương thích với nhiều cách mapping và thuận tiện cho bài thực hành. Các quy tắc kiểm tra dữ liệu được đặt trong constructor và setter để những đường tạo hoặc cập nhật đối tượng đều tuân theo cùng một giới hạn cơ bản.

`displayLabel` là dữ liệu phụ trợ không cần lưu. `@Transient` đánh dấu thuộc tính này không tham gia mapping của Spring Data. Phương thức `formattedLabel()` tạo nhãn từ các trường nghiệp vụ khi cần, còn `displayLabel` chỉ là field tạm nếu giao diện muốn giữ một giá trị đã định dạng.

Ví dụ dùng `String.isBlank()`, API có từ Java 11. Nếu dự án dùng Java cũ hơn, thay bằng kiểm tra `trim().isEmpty()` hoặc một hàm validation phù hợp với phiên bản Java.

## 4. Chọn kiểu dữ liệu cho thuộc tính

Kiểu dữ liệu ảnh hưởng đến cách dữ liệu được biểu diễn, chuyển đổi và truy vấn. Hãy chọn kiểu thể hiện đúng ý nghĩa nghiệp vụ, đồng thời kiểm tra adapter có hỗ trợ kiểu đó hay cần converter.

| Nhu cầu | Kiểu thường dùng | Lưu ý |
|---|---|---|
| Mã định danh | `String`, `UUID` | Giữ ổn định trong suốt vòng đời bản ghi |
| Số lượng | `int`, `long`, `Integer`, `Long` | Chọn kiểu theo miền giá trị và khả năng vắng mặt |
| Giá tiền | `BigDecimal` | Tránh sai số số thực nhị phân |
| Thời điểm | `Instant` | Biểu diễn một thời điểm thống nhất theo UTC |
| Ngày nghiệp vụ | `LocalDate` | Không gắn ngày lịch với múi giờ nếu nghiệp vụ không yêu cầu |
| Trạng thái hữu hạn | `enum` | Có quy tắc chuyển đổi rõ khi tên trạng thái thay đổi |
| Danh sách nhãn | `List<String>` hoặc `Set<String>` | Xác định có cần thứ tự hoặc loại trùng hay không |
| Thông tin nhóm | POJO lồng nhau | Giữ các trường có cùng ý nghĩa trong một value object |

Với số liệu có thể không có giá trị, wrapper như `Integer` hoặc `Long` biểu đạt được trạng thái `null`; kiểu nguyên thủy như `int` hoặc `long` luôn có giá trị mặc định. Chọn theo quy tắc nghiệp vụ, không chỉ theo thói quen.

Với `enum`, cân nhắc tính ổn định của tên hằng. Nếu adapter chuyển enum thành chuỗi, đổi tên hằng có thể ảnh hưởng dữ liệu đã lưu. Khi dữ liệu có vòng đời dài, có thể dùng converter hoặc một mã lưu trữ ổn định để tách tên hiển thị trong Java khỏi giá trị lưu trữ.

## 5. Dùng value object và cấu trúc lồng nhau

Không phải mọi thuộc tính đều cần nằm trực tiếp trên entity. Khi một nhóm trường luôn mô tả cùng một khái niệm, hãy gom chúng vào một value object. Ví dụ `ProductDetails` chứa nhà sản xuất và mô tả sản phẩm.

```java
Product product = new Product(
        "P-100",
        "Ban phim co",
        new BigDecimal("1290000.00"),
        ProductStatus.ACTIVE,
        new ProductDetails("KeyLab", "Ban phim co ket noi USB-C")
);

product.setTags(List.of("keyboard", "accessory"));
```

Cấu trúc này giúp entity giữ được ý nghĩa nghiệp vụ và giảm số lượng thuộc tính rời rạc. Một value object thường không cần ID riêng nếu nó chỉ tồn tại như một phần của entity cha và không có vòng đời độc lập.

Tuy nhiên, cần phân biệt object lồng nhau với một entity độc lập. Nếu một khách hàng có thể được cập nhật và truy cập độc lập với đơn hàng, khách hàng có thể cần keyspace và ID riêng. Nếu địa chỉ giao hàng chỉ là ảnh chụp tại thời điểm đặt đơn, địa chỉ có thể là value object nằm trong đơn hàng để giữ nguyên lịch sử.

Không nên tạo object graph quá sâu hoặc có tham chiếu vòng như `Product` chứa `Category`, trong khi `Category` lại chứa danh sách `Product`. Một cấu trúc vòng có thể gây khó khăn cho converter, serializer, so sánh đối tượng và hiển thị dữ liệu. Với adapter cần chuyển object graph sang định dạng tuần tự, vòng tham chiếu còn có thể gây lỗi chuyển đổi. Ưu tiên cấu trúc có hướng rõ ràng hoặc lưu ID tham chiếu tới entity độc lập.

## 6. Mutable POJO và immutable object

Một POJO có setter là mutable: trạng thái có thể thay đổi sau khi tạo. Cách này dễ bắt đầu và phù hợp với ví dụ JavaBean. Tuy nhiên, nhiều nơi trong ứng dụng có thể giữ cùng tham chiếu tới đối tượng, khiến một thay đổi ở nơi này ảnh hưởng nơi khác.

Một immutable object không cho phép thay đổi trạng thái sau khi khởi tạo. Nó thường dùng field `final`, không có setter và nhận dữ liệu qua constructor. Cách này giúp đối tượng dễ suy luận hơn, đặc biệt khi chia sẻ giữa nhiều thành phần hoặc xử lý đồng thời.

Spring Data hỗ trợ tạo đối tượng thông qua constructor mapping trong các phiên bản hiện đại. Khi chọn immutable model, cần bảo đảm metadata constructor được nhận diện đúng theo phiên bản Spring Data đang dùng, chẳng hạn qua constructor phù hợp và cấu hình biên dịch giữ tên tham số. Với dự án cũ hoặc adapter có yêu cầu riêng, hãy kiểm thử việc đọc và ghi trước khi chuẩn hóa toàn bộ mô hình theo hướng immutable.

Ví dụ immutable đơn giản bằng Java record:

```java
package com.example.keyvalue.product;

import java.math.BigDecimal;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public record ProductSnapshot(
        @Id String id,
        String name,
        BigDecimal price
) {
}
```

Record phù hợp với dữ liệu dạng snapshot khi phiên bản Java và Spring Data được sử dụng hỗ trợ record mapping. Đây là một lựa chọn thiết kế; không nên thay toàn bộ POJO hiện có bằng record trước khi xác nhận tương thích của toolchain và adapter.

### Lưu ý khi dùng Map adapter

Map adapter lưu dữ liệu trong bộ nhớ. Khi làm việc với adapter này, cần kiểm tra hành vi tham chiếu của đối tượng: liệu adapter trả về cùng instance, có sao chép dữ liệu hay có bước chuyển đổi nào. Không nên mặc định rằng `save` tạo một bản sao độc lập hoặc `findById` trả về một object mới.

Nếu cùng một object mutable được giữ ở nhiều nơi, việc sửa field sau khi lưu có thể làm thay đổi dữ liệu quan sát được qua tham chiếu đang giữ. Một bài kiểm thử nên xác nhận hành vi thực tế của adapter đang dùng. Dùng immutable object hoặc tạo bản sao ở ranh giới phù hợp có thể giảm lỗi do chia sẻ tham chiếu.

## 7. Quy tắc cho thuộc tính và accessor

Spring Data mapping có thể làm việc với field hoặc property tùy metadata và cách khai báo lớp. Để POJO dễ hiểu và ít bất ngờ:

- Dùng tên field thể hiện ý nghĩa nghiệp vụ, tránh tên quá ngắn hoặc phụ thuộc giao diện.
- Giữ kiểu trả về của getter nhất quán với kiểu field.
- Nếu có setter, đặt validation tại một nơi dùng chung để constructor và setter không áp dụng quy tắc khác nhau.
- Không đặt logic gọi mạng, truy vấn kho khác hoặc tính toán tốn kém trong getter được mapping đọc.
- Đánh dấu thuộc tính phụ trợ bằng `@Transient` khi không muốn Spring Data lưu thuộc tính đó.
- Không dựa vào thứ tự field trong lớp để suy ra thứ tự dữ liệu trong adapter.

Không phải mọi field Java đều cần getter và setter công khai. Có thể dùng field access hoặc constructor mapping theo nhu cầu. Tuy nhiên, hãy kiểm tra khả năng tạo và đọc lại entity với adapter thật, đặc biệt khi dùng field `final`, constructor riêng hoặc lớp lồng nhau.

`@Transient` của Spring Data khác với từ khóa `transient` của Java. Annotation Spring Data diễn đạt trực tiếp ý định bỏ qua thuộc tính trong mapping của Spring Data. Từ khóa Java thường liên quan đến cơ chế tuần tự hóa Java; nó không nên được xem là thay thế phổ quát cho annotation mapping.

## 8. Entity không phải là DTO hay cấu trúc lưu trữ vật lý

Entity biểu diễn trạng thái nghiệp vụ được lưu. DTO biểu diễn dữ liệu trao đổi ở biên ứng dụng, chẳng hạn request và response của REST API. Cấu trúc lưu trữ vật lý lại do adapter hoặc hệ thống lưu trữ quyết định.

| Loại đối tượng | Trách nhiệm | Ví dụ |
|---|---|---|
| Entity/POJO miền | Biểu diễn trạng thái nghiệp vụ và định danh | `Product` |
| DTO | Định dạng dữ liệu đầu vào/đầu ra của API | `CreateProductRequest` |
| Value object | Nhóm dữ liệu có ý nghĩa, thường không có ID độc lập | `ProductDetails` |
| Cấu trúc adapter | Ánh xạ dữ liệu xuống kho cụ thể | Map lồng nhau hoặc cấu trúc do adapter quản lý |

Không nên để entity phụ thuộc trực tiếp vào định dạng JSON, tên cột của một database hoặc chi tiết nội bộ của adapter nếu không có lý do rõ ràng. Khi cần định dạng API khác mô hình miền, hãy dùng DTO và mapper ở ranh giới ứng dụng.

Ví dụ DTO có thể bỏ qua một số trường nội bộ:

```java
public record ProductResponse(
        String id,
        String name,
        BigDecimal price,
        String status
) {
}
```

Service có thể chuyển `Product` sang `ProductResponse` trước khi trả về controller. Nhờ đó, thay đổi cấu trúc lưu trữ không nhất thiết làm thay đổi hợp đồng API.

## 9. Tránh các phụ thuộc vào adapter

Spring Data KeyValue tạo ra một abstraction chung, nhưng adapter vẫn quyết định các đặc tính cụ thể như chuyển đổi kiểu, tính bền vững, transaction, đồng bộ và cách lưu object graph. POJO nên giữ mức độc lập cao để có thể chuyển adapter với ít thay đổi nhất.

Một số thực hành hữu ích:

1. Dùng kiểu Java phổ biến hoặc cung cấp converter rõ ràng cho kiểu đặc thù.
2. Không lưu trực tiếp resource đang mở như `InputStream`, socket, thread hoặc handle hệ điều hành trong entity.
3. Không phụ thuộc vào object identity hoặc thứ tự duyệt của Map nếu nghiệp vụ không yêu cầu.
4. Tránh dùng đối tượng mutable làm khóa của một Map tự quản lý; nếu `equals` hoặc `hashCode` thay đổi sau khi đưa vào map, việc tra cứu có thể thất bại.
5. Không giả định mọi adapter đều giữ dữ liệu qua lần khởi động lại.
6. Xác minh hành vi converter, collection và object lồng nhau bằng kiểm thử với adapter mục tiêu.

Với Map adapter trong bộ nhớ, dữ liệu thường gắn với vòng đời tiến trình và không tự có độ bền sau khi ứng dụng dừng. Khi chuyển sang adapter bền vững, cần kiểm tra thêm kiểu dữ liệu nào được hỗ trợ, cách lưu collection và value object, cùng chính sách migration cho dữ liệu đã có.

## 10. Sử dụng POJO với KeyValueRepository

Sau khi định nghĩa entity, có thể khai báo repository với kiểu miền và kiểu ID tương ứng:

```java
package com.example.keyvalue.product;

import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface ProductRepository
        extends KeyValueRepository<Product, String> {
}
```

Tạo và lưu một sản phẩm:

```java
Product product = new Product(
        "P-100",
        "Ban phim co",
        new BigDecimal("1290000.00"),
        ProductStatus.ACTIVE,
        new ProductDetails("KeyLab", "Ban phim ket noi USB-C")
);

product.setTags(List.of("keyboard", "accessory"));

products.save(product);

Product loaded = products.findById("P-100")
        .orElseThrow();
```

Repository sử dụng metadata của `Product` để xác định keyspace và thuộc tính `@Id` để định vị bản ghi. Tham số kiểu ID của repository (`String`) cần khớp với kiểu của thuộc tính `id`.

Việc lưu và đọc thành công với Map adapter xác nhận luồng repository cơ bản. Nếu ứng dụng sau này dùng adapter khác, hãy giữ cùng các kiểm thử hành vi của POJO để phát hiện khác biệt trong mapping hoặc conversion.

## 11. Kiểm thử mô hình đối tượng

Kiểm thử POJO nên bao gồm cả quy tắc nghiệp vụ trong lớp và khả năng mapping qua repository. Một bài unit test cho validation có thể kiểm tra ID rỗng hoặc giá âm:

```java
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.math.BigDecimal;

import org.junit.jupiter.api.Test;

class ProductTest {

    @Test
    void rejectsBlankId() {
        assertThatThrownBy(() -> new Product(
                " ",
                "Ban phim",
                new BigDecimal("100.00"),
                ProductStatus.ACTIVE,
                null
        )).isInstanceOf(IllegalArgumentException.class);
    }

    @Test
    void rejectsNegativePrice() {
        assertThatThrownBy(() -> new Product(
                "P-100",
                "Ban phim",
                new BigDecimal("-1.00"),
                ProductStatus.ACTIVE,
                null
        )).isInstanceOf(IllegalArgumentException.class);
    }
}
```

Kiểm thử repository nên xác nhận các thuộc tính quan trọng được đọc lại đúng:

```java
@Test
void storesProductWithNestedDetailsAndTags() {
    Product product = new Product(
            "P-200",
            "Chuot khong day",
            new BigDecimal("450000.00"),
            ProductStatus.ACTIVE,
            new ProductDetails("Pointer", "Chuot ket noi Bluetooth")
    );
    product.setTags(List.of("mouse", "wireless"));

    products.save(product);

    Product loaded = products.findById("P-200").orElseThrow();

    assertThat(loaded.getName()).isEqualTo("Chuot khong day");
    assertThat(loaded.getPrice()).isEqualByComparingTo("450000.00");
    assertThat(loaded.getStatus()).isEqualTo(ProductStatus.ACTIVE);
    assertThat(loaded.getTags()).containsExactly("mouse", "wireless");
    assertThat(loaded.getDetails().getManufacturer()).isEqualTo("Pointer");
}
```

Đây là ví dụ kiểm thử tích hợp; `products` cần được inject từ Spring test context có cấu hình Map repository. Với adapter có serialization hoặc conversion riêng, nên bổ sung kiểm thử khởi tạo lại adapter hoặc đọc dữ liệu sau khi chuyển đổi để xác nhận dữ liệu thực sự có thể phục hồi theo cách adapter cam kết.

Các trường hợp nên được kiểm tra gồm:

| Trường hợp | Điều cần xác nhận |
|---|---|
| ID hợp lệ và ID rỗng | Validation thực hiện đúng quy tắc |
| Hai keyspace có cùng ID | Hai loại dữ liệu vẫn độc lập |
| Collection rỗng hoặc null | Quy tắc mặc định được áp dụng nhất quán |
| Value object lồng nhau | Các trường con được giữ đúng theo khả năng adapter |
| Thuộc tính `@Transient` | Không được coi là dữ liệu lưu trữ |
| Thay đổi object sau `save` | Hành vi tham chiếu hoặc sao chép của adapter được hiểu rõ |
| Đọc lại qua adapter khác | Kiểu dữ liệu và converter tương thích với cấu hình mới |

## 12. Các lỗi thiết kế POJO thường gặp

### Không khai báo ID hoặc dùng ID không ổn định

Nếu entity không có thuộc tính định danh phù hợp, repository không thể thực hiện các thao tác theo ID như mong đợi. Nếu dùng tên hoặc giá trị có thể thay đổi làm ID, việc cập nhật thuộc tính có thể trở thành thay đổi địa chỉ bản ghi. Hãy chọn ID riêng, ổn định và khai báo bằng `@Id`.

### Nhầm keyspace với ID

Keyspace xác định nhóm dữ liệu, còn ID định vị một đối tượng trong nhóm đó. Không nên ghép tên loại dữ liệu vào ID một cách tùy tiện nếu đã có keyspace riêng. Nếu chủ ý dùng chung một keyspace cho nhiều loại đối tượng, cần thiết kế namespace trong ID và quy tắc phân biệt kiểu rõ ràng.

### Lưu mọi thứ trong một chuỗi JSON tự tạo

Đóng gói toàn bộ entity thành JSON trong một field làm giảm khả năng làm việc với thuộc tính ở tầng mapping và truy vấn. Chỉ chọn cách này khi adapter hoặc hợp đồng dữ liệu yêu cầu lưu payload nguyên khối và ứng dụng chấp nhận tự chịu trách nhiệm chuyển đổi, versioning và kiểm tra dữ liệu.

### Đưa logic nghiệp vụ nặng vào getter

Getter có thể được gọi trong quá trình mapping hoặc hiển thị dữ liệu. Getter thực hiện truy vấn, gọi dịch vụ ngoài hoặc tính toán tốn kém sẽ khiến hành vi đọc entity khó dự đoán. Hãy giữ accessor đơn giản và đặt nghiệp vụ cần phối hợp nhiều thành phần ở service hoặc domain method thích hợp.

### Dùng chung entity làm request và response

Để controller nhận trực tiếp entity có thể khiến dữ liệu nội bộ hoặc field không được phép cập nhật bị phơi bày. Dùng DTO để xác định rõ dữ liệu API chấp nhận và trả về.

### Giả định `Serializable` là điều kiện bắt buộc

Không phải mọi adapter KeyValue đều lưu đối tượng bằng Java serialization. Map adapter có thể giữ object trong bộ nhớ; adapter khác có thể dùng converter hoặc định dạng riêng. Chỉ triển khai `Serializable` khi cơ chế lưu trữ thực tế yêu cầu, và vẫn cần kiểm tra versioning cùng tính tương thích dữ liệu.

## 13. Checklist trước khi đưa POJO vào sử dụng

- [ ] Lớp biểu diễn đúng một khái niệm nghiệp vụ và có tên rõ ràng.
- [ ] Có một thuộc tính ID được đánh dấu `@Id` với kiểu phù hợp repository.
- [ ] Keyspace được đặt rõ ràng khi cần một tên ổn định.
- [ ] ID không rỗng, không đổi tùy tiện và duy nhất trong phạm vi keyspace.
- [ ] Kiểu dữ liệu của field phù hợp nghiệp vụ và adapter.
- [ ] Constructor, field access hoặc getter/setter tương thích với mapping đã chọn.
- [ ] Các thuộc tính phụ trợ được loại khỏi mapping bằng `@Transient` khi cần.
- [ ] Value object và collection có cấu trúc rõ, không tạo vòng tham chiếu khó xử lý.
- [ ] Validation bảo vệ các bất biến của đối tượng.
- [ ] Có kiểm thử lưu, đọc, nested object, collection và hành vi riêng của adapter.

## 14. Bài tập tự kiểm tra

1. Vì sao một `Product` nên có ID ổn định thay vì dùng `name` làm ID?
2. Hai entity `Product` và `Customer` có thể cùng dùng ID `P-100` trong trường hợp nào?
3. Khi nào một nhóm thuộc tính nên được tách thành value object? Khi nào nó cần trở thành entity có keyspace và ID riêng?
4. `@Transient` của Spring Data có vai trò gì? Vì sao không nên mặc định từ khóa `transient` của Java có cùng ý nghĩa mapping?
5. Map adapter giữ object trong bộ nhớ có thể tạo ra vấn đề gì khi nhiều thành phần cùng giữ tham chiếu tới một POJO mutable?
6. Vì sao không nên giả định mọi adapter đều yêu cầu entity triển khai `Serializable`?
7. Nếu đổi tên một hằng `enum` đang được lưu dưới dạng chuỗi, dữ liệu cũ có thể bị ảnh hưởng như thế nào?

**Gợi ý:** Với mỗi câu hỏi, hãy xác định phần nào thuộc mô hình nghiệp vụ, phần nào thuộc metadata Spring Data và phần nào phụ thuộc adapter. Phân biệt ba lớp trách nhiệm này sẽ giúp POJO dễ bảo trì và dễ chuyển đổi khi yêu cầu lưu trữ thay đổi.
