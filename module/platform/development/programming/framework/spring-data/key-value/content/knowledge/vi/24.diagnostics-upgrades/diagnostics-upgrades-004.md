# Lệch keyspace do annotation, kế thừa hoặc đổi tên lớp

Trong Spring Data KeyValue, keyspace là vùng lưu trữ logic mà adapter dùng để nhóm các entity. Một entity có thể được ghi thành công nhưng lần đọc sau vẫn trả về rỗng nếu thao tác đọc và ghi đang resolve ra hai keyspace khác nhau. Lỗi thường xuất hiện sau khi đổi giá trị `@KeySpace`, thay đổi cách kế thừa entity, đổi tên hoặc package của lớp khi dùng resolver dựa trên tên lớp, hay cấu hình một `KeySpaceResolver` tùy chỉnh.

Khi chẩn đoán, hãy so sánh keyspace thực tế được resolve cho đúng kiểu entity ở cả đường ghi và đường đọc. Không nên chỉ nhìn tên repository hoặc tên bảng giả định. Với Map adapter, mỗi keyspace tương ứng một vùng Map riêng; dữ liệu ở keyspace cũ không tự chuyển sang keyspace mới khi metadata thay đổi.

## 1. Keyspace quyết định nơi entity được lưu

Spring Data KeyValue ánh xạ entity thành một cặp định vị gồm keyspace và ID:

~~~text
Entity Product
    |
    +-- keyspace: products
    |
    +-- id: P-100
            |
            v
       Adapter / Store
            |
            v
       products["P-100"] = Product
~~~

ID xác định một entity bên trong keyspace. Keyspace xác định nhóm dữ liệu chứa entity đó. Hai entity có cùng ID nhưng nằm trong hai keyspace khác nhau có thể tồn tại độc lập; hai entity cùng keyspace và cùng ID sẽ tranh chấp cùng một vị trí lưu trữ.

Với Spring Data KeyValue, keyspace thường được xác định qua metadata của entity và cơ chế `KeySpaceResolver`. Annotation `@KeySpace` cho phép khai báo tên keyspace rõ ràng trên kiểu entity. Nếu không khai báo, kết quả phụ thuộc resolver đang được cấu hình; một số cấu hình sử dụng tên lớp làm cơ sở. Khi dùng resolver tùy chỉnh, quy tắc của resolver đó mới là nguồn quyết định.

Điều quan trọng là cùng một kiểu entity phải được resolve nhất quán trong các thao tác:

- Insert hoặc update.
- Tìm theo ID.
- Query theo thuộc tính.
- Count và exists.
- Delete theo ID hoặc theo kiểu entity.

Nếu một đường thao tác dùng `products` còn đường khác dùng `Product` hoặc `catalog-products`, hai đường đang truy cập hai vùng dữ liệu khác nhau.

## 2. Khai báo keyspace ổn định bằng @KeySpace

Ví dụ entity khai báo keyspace tường minh:

~~~java
package com.example.keyvalue.product;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("catalog-products")
public class Product {

    @Id
    private String id;

    private String name;

    protected Product() {
    }

    public Product(String id, String name) {
        this.id = id;
        this.name = name;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }
}
~~~

Repository:

~~~java
package com.example.keyvalue.product;

import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface ProductRepository
        extends KeyValueRepository<Product, String> {
}
~~~

Trong ví dụ này, tên keyspace được chọn theo khái niệm dữ liệu là `catalog-products`. Nếu đổi tên Java class từ `Product` thành `ProductRecord`, tên keyspace vẫn giữ nguyên miễn là annotation và resolver hiện hành tiếp tục sử dụng giá trị này.

Nên dùng một hằng số hoặc quy ước thống nhất cho các tên keyspace nếu nhiều thành phần cần tham chiếu đến chúng. Tránh sao chép chuỗi ở nhiều nơi rồi vô tình tạo ra các giá trị khác nhau do chính tả hoặc chữ hoa/chữ thường.

### Phân biệt tên lớp với tên keyspace

| Thành phần | Ví dụ | Vai trò |
|---|---|---|
| Tên Java class | `Product` | Kiểu entity trong code |
| Package | `com.example.catalog` | Namespace của class |
| Tên repository | `ProductRepository` | API truy cập dữ liệu |
| Keyspace | `catalog-products` | Nhóm dữ liệu logic trong adapter |
| ID | `P-100` | Định danh entity trong keyspace |

Đổi tên repository thường không tự đổi keyspace. Đổi tên entity có thể ảnh hưởng nếu resolver dựa trên tên lớp. Đổi giá trị `@KeySpace` ảnh hưởng trực tiếp tới vùng dữ liệu mà entity được resolve.

## 3. Dấu hiệu thường gặp khi keyspace bị lệch

Một số triệu chứng giúp khoanh vùng vấn đề:

| Triệu chứng | Khả năng cần kiểm tra |
|---|---|
| Insert thành công nhưng findById trả empty | Đường đọc resolve keyspace khác đường ghi |
| Count của repository bằng 0 dù store có dữ liệu | Repository đang nhìn vào keyspace khác |
| Đổi tên class xong dữ liệu cũ biến mất | Resolver có thể dùng tên lớp làm keyspace |
| Chỉ subclass đọc được dữ liệu, base type không đọc được | Metadata hoặc resolver khác nhau theo kiểu cụ thể |
| Hai loại entity ghi cùng ID và một loại biến mất | Hai entity đang dùng chung keyspace và ID |
| Chỉ một môi trường bị lỗi | Cấu hình resolver, package scan hoặc phiên bản dependency khác nhau |
| Dữ liệu cũ còn ở adapter nhưng ứng dụng không thấy | Keyspace cũ chưa được migrate hoặc không còn kiểu entity resolve tới nó |

Không phải mọi kết quả empty đều do keyspace. Cần kiểm tra cả ID, kiểu ID, mapping, adapter instance và lifecycle của store. Với Map adapter, restart JVM cũng làm mất dữ liệu trong bộ nhớ; đó là một nguyên nhân khác với việc resolve sai keyspace.

## 4. Lệch keyspace do thay đổi annotation

Giả sử phiên bản đầu khai báo:

~~~java
@KeySpace("products")
public class Product {
    @Id
    private String id;
}
~~~

Ứng dụng ghi entity có ID `P-100` vào keyspace `products`. Sau đó một thay đổi vô tình sửa annotation:

~~~java
@KeySpace("product")
public class Product {
    @Id
    private String id;
}
~~~

Giá trị `products` và `product` là hai tên khác nhau. Khi chạy phiên bản mới:

- Lệnh insert/update dùng metadata mới và ghi vào `product`.
- Lệnh findById cũng resolve theo metadata mới nên tìm trong `product`.
- Dữ liệu còn ở `products` không tự chuyển sang `product`.
- Một công cụ hoặc đoạn code đọc trực tiếp keyspace cũ vẫn có thể thấy dữ liệu cũ nếu adapter còn giữ nó.

Với Map adapter, đây thường là hai Map khác nhau trong cùng store. Việc đổi annotation không phải thao tác rename keyspace có migration.

### Lỗi chính tả và chữ hoa/chữ thường

Keyspace là tên được truyền xuống adapter. Với Map sử dụng String key, các giá trị khác nhau về chữ hoa/chữ thường hoặc ký tự đều là các key khác nhau:

~~~text
catalog-products
Catalog-Products
catalog-product
catalog_products
~~~

Đừng dựa vào việc một backend có thể chuẩn hóa tên theo quy tắc riêng. Hãy coi tên keyspace là định danh chính xác và giữ nguyên cách viết ở mọi môi trường.

### Cách phòng tránh

- Chọn tên keyspace theo khái niệm dữ liệu, không theo tên class nhất thời.
- Đặt `@KeySpace` rõ ràng cho entity quan trọng.
- Tập trung tên keyspace ở một quy ước hoặc constant dùng chung.
- Thêm test xác nhận keyspace không thay đổi ngoài ý muốn.
- Xem thay đổi giá trị annotation là thay đổi schema cần kế hoạch migration.

## 5. Lệch keyspace do kế thừa entity

Kế thừa làm việc xác định keyspace phức tạp hơn vì một entity có thể lấy metadata từ lớp cha hoặc khai báo metadata riêng trên lớp con.

Ví dụ một mô hình có lớp cơ sở:

~~~java
package com.example.keyvalue.catalog;

import org.springframework.data.annotation.Id;

public abstract class CatalogItem {

    @Id
    private String id;

    private String title;

    protected CatalogItem() {
    }

    protected CatalogItem(String id, String title) {
        this.id = id;
        this.title = title;
    }

    public String getId() {
        return id;
    }

    public String getTitle() {
        return title;
    }
}
~~~

Hai kiểu cụ thể có thể chọn hai keyspace riêng:

~~~java
package com.example.keyvalue.catalog;

import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("catalog-books")
public class Book extends CatalogItem {

    private String isbn;

    protected Book() {
    }

    public Book(String id, String title, String isbn) {
        super(id, title);
        this.isbn = isbn;
    }
}
~~~

~~~java
package com.example.keyvalue.catalog;

import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("catalog-devices")
public class Device extends CatalogItem {

    private String manufacturer;

    protected Device() {
    }

    public Device(String id, String title, String manufacturer) {
        super(id, title);
        this.manufacturer = manufacturer;
    }
}
~~~

Trong thiết kế này, mỗi kiểu cụ thể khai báo keyspace riêng. Metadata ID nằm ở lớp cha nhưng keyspace được chọn rõ ràng ở lớp entity cụ thể.

### Annotation trên lớp cha không nên được giả định là luôn áp dụng như mong muốn

Java có quy tắc kế thừa annotation riêng: annotation chỉ được phản ánh qua cơ chế reflection kế thừa của Java nếu annotation có metadata phù hợp; quy tắc đó không tự động bao gồm interface. Spring cũng có các tiện ích tìm annotation hợp nhất và có thể xét meta-annotation hoặc hierarchy theo cách riêng.

Vì vậy, khi đặt `@KeySpace` trên base class rồi dùng nhiều subclass, hãy kiểm tra hành vi của đúng phiên bản Spring Data KeyValue đang dùng. Cần xác định:

1. `@KeySpace` của phiên bản dependency có được đánh dấu `@Inherited` hay không.
2. `KeySpaceResolver` đang dùng cách tìm annotation nào.
3. Mapping context đăng ký base type hay concrete type làm persistent entity.
4. Subclass có annotation riêng ghi đè hoặc thay đổi kết quả resolve hay không.

Không suy luận rằng “class con extends class cha” đồng nghĩa class con chắc chắn dùng cùng keyspace. Cũng không suy luận ngược rằng subclass chắc chắn có keyspace riêng. Hãy xác nhận bằng metadata và một integration test.

### Chọn keyspace riêng hay dùng chung cho các subclass?

Có hai thiết kế hợp lệ tùy mô hình dữ liệu:

**Keyspace riêng cho từng loại cụ thể**

~~~text
catalog-books   -> Book ID -> Book
catalog-devices -> Device ID -> Device
~~~

Phù hợp khi mỗi loại có vòng đời, truy vấn hoặc quy tắc quản lý riêng. Hai loại có thể dùng cùng ID mà không ghi đè nhau vì keyspace khác nhau.

**Một keyspace chung cho một tập hợp đa hình**

~~~text
catalog-items -> ID -> Book hoặc Device
~~~

Nếu chọn thiết kế này, khai báo cùng một giá trị keyspace rõ ràng trên các kiểu entity cụ thể và bảo đảm ID duy nhất trên toàn bộ tập hợp. Ví dụ Book có ID `42` thì Device không thể đồng thời dùng ID `42` trong cùng keyspace nếu adapter lưu theo cặp keyspace/ID.

Không trộn hai chiến lược một cách vô tình. Nếu lớp cha và lớp con resolve khác nhau giữa các thao tác, entity có thể được ghi ở một nơi nhưng đọc ở nơi khác.

## 6. Va chạm ID khi nhiều entity dùng chung keyspace

Keyspace dùng chung có nghĩa các entity cùng chia sẻ namespace ID. Ví dụ:

~~~text
catalog-items
    |
    +-- "42" -> Book
    |
    +-- "42" -> Device   (ghi sau có thể thay thế entry trước)
~~~

Nếu adapter chỉ định vị bằng keyspace và ID, cùng một cặp giá trị không thể đại diện cho hai entity độc lập. Điều này có thể gây:

- Ghi đè entity thuộc kiểu khác.
- Đọc một object có kiểu không mong đợi.
- Lỗi chuyển đổi hoặc ép kiểu khi repository đọc dữ liệu.
- Query trả về dữ liệu không đúng tập hợp nghiệp vụ.

Nếu cần dùng chung keyspace, hãy thiết kế ID có namespace:

~~~text
book:42
device:42
~~~

Hoặc dùng một ID toàn cục được cấp từ một nguồn chung. Nếu các loại entity có quy tắc định danh khác nhau và không cần query đa hình, keyspace riêng thường dễ quản lý hơn.

## 7. Lệch keyspace sau khi đổi tên lớp hoặc package

Một số cấu hình có thể resolve keyspace dựa trên tên lớp khi không có annotation tường minh. Trong trường hợp đó, refactor tên lớp hoặc package có thể làm thay đổi giá trị resolver trả về.

Ví dụ trước refactor:

~~~java
package com.example.legacy;

public class Product {
    // Entity metadata
}
~~~

Sau refactor:

~~~java
package com.example.catalog.domain;

public class ProductRecord {
    // Entity metadata
}
~~~

Nếu resolver dùng tên lớp hoặc tên đầy đủ của lớp, kết quả resolve có thể đổi theo tên hoặc package mới. Dữ liệu đã ghi dưới keyspace cũ không tự di chuyển.

Tác động phụ thuộc resolver:

| Thay đổi code | Resolver dựa trên tên lớp | Keyspace khai báo tường minh |
|---|---|---|
| Đổi simple class name | Có thể đổi | Không đổi nếu annotation giữ nguyên |
| Đổi package | Có thể đổi nếu dùng fully qualified name | Không đổi nếu annotation giữ nguyên |
| Đổi tên repository | Thường không ảnh hưởng | Không ảnh hưởng |
| Đổi giá trị @KeySpace | Resolver dùng annotation có thể đổi | Đổi trực tiếp |
| Đổi resolver implementation | Có thể đổi nhiều entity | Có thể đổi nếu resolver mới bỏ qua annotation |

Đổi tên class không phải migration dữ liệu. Nếu dữ liệu cần tồn tại qua refactor, hãy ổn định keyspace bằng annotation hoặc resolver có quy tắc tương thích.

### Giữ keyspace ổn định trước khi refactor

Trước:

~~~java
public class Product {
    @Id
    private String id;
}
~~~

Sau khi chuẩn hóa:

~~~java
@KeySpace("catalog-products")
public class ProductRecord {
    @Id
    private String id;
}
~~~

Tên keyspace được giữ ổn định qua thay đổi tên class, miễn là phiên bản cũ cũng đã sử dụng cùng tên keyspace hoặc có migration chuyển dữ liệu từ tên cũ sang tên mới.

Nếu phiên bản cũ đã ghi dữ liệu vào keyspace mặc định theo tên lớp, chỉ thêm annotation mới vẫn tạo ra keyspace khác. Khi đó phải migrate dữ liệu hoặc giữ một giai đoạn tương thích để đọc vùng cũ.

## 8. Vai trò của KeySpaceResolver

`KeySpaceResolver` là abstraction chịu trách nhiệm xác định tên keyspace cho một kiểu entity. Nó tách quyết định namespace khỏi thao tác CRUD.

Khi chẩn đoán, hãy tìm resolver đang được mapping context sử dụng và kiểm tra kết quả cho từng kiểu cụ thể:

~~~text
Book.class
   |
   v
KeySpaceResolver
   |
   v
catalog-books

Device.class
   |
   v
KeySpaceResolver
   |
   v
catalog-devices
~~~

Một resolver tùy chỉnh có thể áp dụng quy tắc như:

- Đọc giá trị từ `@KeySpace`.
- Dùng một namespace chung cho các entity trong một nhóm.
- Thêm prefix theo tenant hoặc bounded context.
- Dựa trên metadata của lớp hoặc package.

Resolver phải cho kết quả ổn định và có thể dự đoán. Nếu prefix phụ thuộc tenant, cùng một thao tác đọc và ghi phải sử dụng cùng tenant context. Nếu tenant context bị thiếu hoặc khác nhau, ứng dụng có thể truy cập nhầm keyspace.

Không nên triển khai resolver tùy chỉnh mà không có test cho:

- Tất cả entity được hỗ trợ.
- Subclass và base class.
- Giá trị annotation vắng mặt hoặc rỗng.
- Tên lớp thay đổi.
- Prefix, tenant hoặc namespace.
- Quy tắc chữ hoa/chữ thường.

Nếu resolver là bean hoặc được expose qua cấu hình ứng dụng, có thể log kết quả resolve khi khởi động hoặc trong diagnostic mode. Nếu không thể truy cập trực tiếp resolver, đặt breakpoint tại phương thức resolve trong lúc gọi insert và findById.

## 9. Quy trình chẩn đoán keyspace mismatch

Khi một entity ghi được nhưng không đọc lại được, thực hiện lần lượt:

**Bước 1: Xác định đúng kiểu entity**

Kiểm tra class thực tế được truyền vào repository/template. Một base type và một subclass có thể resolve khác nhau. Đặc biệt chú ý generic repository và kiểu class trong lời gọi findById.

**Bước 2: Đọc annotation trên concrete type**

Kiểm tra import đúng là `org.springframework.data.keyvalue.annotation.KeySpace`. Xác nhận giá trị annotation trên lớp entity cụ thể, không chỉ trên base class.

**Bước 3: Kiểm tra resolver**

Xác định resolver mặc định hay resolver tùy chỉnh đang được dùng. Kiểm tra kết quả resolve cho kiểu entity ở đường ghi và đường đọc.

**Bước 4: So sánh chính xác keyspace**

So sánh toàn bộ chuỗi, bao gồm prefix, dấu gạch, khoảng trắng và chữ hoa/chữ thường. Không chỉ so sánh bằng mắt tên class hoặc tên repository.

**Bước 5: So sánh ID**

Kiểm tra ID value và kiểu ID. Keyspace giống nhau nhưng ID khác nhau vẫn không tìm được entity. Một ID dạng String `42` và ID số 42 cũng không nên mặc định là cùng khóa.

**Bước 6: Xác nhận adapter/store**

Đảm bảo thao tác đọc và ghi dùng cùng adapter/store. Hai application context hoặc hai Map adapter riêng có thể giữ hai tập dữ liệu độc lập dù keyspace và ID giống nhau.

**Bước 7: Kiểm tra thay đổi gần đây**

Xem lại thay đổi `@KeySpace`, class name, package, base class, resolver, cấu hình repository scan và dependency version.

**Bước 8: Xác định dữ liệu cũ còn tồn tại hay không**

Với Map adapter, kiểm tra trong cùng tiến trình và cùng store. Nếu JVM đã restart, dữ liệu in-memory cũ đã mất; không thể kết luận nó chỉ nằm ở keyspace khác.

### Bảng khoanh vùng nhanh

| Quan sát | Kiểm tra tiếp |
|---|---|
| Ghi và đọc cùng class, cùng ID nhưng không thấy | Resolver, adapter instance, ID type |
| Ghi bằng subclass, đọc bằng base class | Keyspace của hai kiểu và mapping metadata |
| Chỉ lỗi sau rename/refactor | Class-name-based resolver và keyspace cũ |
| Lỗi sau thay annotation | Giá trị cũ/mới và dữ liệu ở namespace cũ |
| Hai loại entity thay thế dữ liệu của nhau | Cùng keyspace và trùng ID |
| Local hoạt động, môi trường khác không hoạt động | Resolver bean, profile, package scan, dependency version |

## 10. Ví dụ test bảo vệ keyspace đã chọn

Test đơn giản nên xác nhận repository có thể ghi và đọc lại entity qua cùng mapping:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class ProductKeySpaceIntegrationTest {

    @Autowired
    private ProductRepository products;

    @BeforeEach
    void clean() {
        products.deleteAll();
    }

    @Test
    void readsEntityFromTheConfiguredKeySpace() {
        Product product = new Product("P-100", "Keyboard");

        products.save(product);

        assertThat(products.findById("P-100"))
                .get()
                .extracting(Product::getName)
                .isEqualTo("Keyboard");
        assertThat(products.count()).isEqualTo(1);
    }
}
~~~

Test này xác nhận đường ghi và đọc của repository đang dùng cùng mapping trong context hiện tại. Nó chưa chứng minh tên keyspace cụ thể là đúng với hợp đồng dữ liệu cũ. Để bảo vệ namespace, bổ sung test cho resolver hoặc metadata theo phiên bản Spring Data đang dùng.

Ví dụ kiểm tra annotation trực tiếp:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.data.keyvalue.annotation.KeySpace;

class ProductKeySpaceMetadataTest {

    @Test
    void productDeclaresStableKeySpace() {
        KeySpace annotation =
                Product.class.getAnnotation(KeySpace.class);

        assertThat(annotation).isNotNull();
        assertThat(annotation.value()).isEqualTo("catalog-products");
    }
}
~~~

Reflection test này xác nhận annotation được khai báo trực tiếp trên Product. Nó không thay thế test resolver nếu ứng dụng dùng meta-annotation hoặc quy tắc kế thừa. Với subclass, viết test riêng cho từng kiểu cụ thể và xác nhận kết quả resolver thực tế.

### Test cho keyspace của subclass

~~~java
@Test
void concreteTypesDeclareTheirOwnNamespaces() {
    assertThat(Book.class.getAnnotation(KeySpace.class).value())
            .isEqualTo("catalog-books");
    assertThat(Device.class.getAnnotation(KeySpace.class).value())
            .isEqualTo("catalog-devices");
}
~~~

Nếu thiết kế cố ý dùng chung keyspace, test phải xác nhận cùng một tên và thêm test bảo vệ uniqueness của ID giữa các loại entity.

## 11. Migration khi keyspace đã thay đổi

Nếu keyspace cũ đã chứa dữ liệu cần giữ, thay annotation hoặc resolver không tự chuyển các entry. Hãy xử lý như một migration dữ liệu.

Quy trình tổng quát:

1. Ghi nhận keyspace cũ và keyspace mới bằng đúng resolver của phiên bản tương ứng.
2. Xác định adapter có dữ liệu bền vững hay chỉ là Map in-memory.
3. Chọn thời điểm migration và chính sách ghi trong lúc chuyển đổi.
4. Đọc dữ liệu bằng mapping có thể truy cập keyspace cũ.
5. Chuyển đổi entity sang kiểu/schema mới nếu class hoặc field đã đổi.
6. Ghi vào keyspace mới bằng API persistence được hỗ trợ.
7. Đối chiếu số lượng, ID và các giá trị quan trọng.
8. Chuyển reader/writer sang keyspace mới.
9. Giữ phương án rollback trong thời gian xác nhận.
10. Chỉ dọn keyspace cũ sau khi đã xác minh và có bản sao lưu phù hợp.

### Sơ đồ migration

~~~text
Keyspace cũ
    |
    v
Đọc entity bằng mapping cũ
    |
    v
Chuyển đổi kiểu / field nếu cần
    |
    v
Ghi entity bằng mapping mới
    |
    v
Đối chiếu count, ID, dữ liệu
    |
    v
Chuyển ứng dụng sang keyspace mới
    |
    v
Giữ rollback window rồi dọn keyspace cũ
~~~

Nếu ứng dụng tiếp tục nhận ghi trong lúc migration, cần chọn một chiến lược rõ ràng:

- Tạm dừng ghi trong khoảng migration.
- Dual-write có kiểm soát và xử lý lỗi một cách nhất quán.
- Dùng change log hoặc cơ chế đồng bộ để bắt kịp các cập nhật phát sinh.

Không chỉ copy một snapshot rồi chuyển reader nếu dữ liệu vẫn có thể thay đổi; các ghi mới có thể chỉ xuất hiện ở keyspace cũ.

### Lưu ý riêng với Map adapter

Map adapter giữ object trong bộ nhớ tiến trình. Nó không phải kho dữ liệu bền vững mặc định. Nếu JVM dừng hoặc ứng dụng khởi động lại với store mới, dữ liệu cũ không còn để migration. Việc đổi keyspace trong một tiến trình đang chạy có thể để lại Map cũ và tạo Map mới, nhưng trạng thái đó chỉ tồn tại trong vòng đời của store.

Với adapter bền vững hoặc adapter tự triển khai, phải dùng khả năng export/import và backup của backend tương ứng. Không truy cập trực tiếp cấu trúc Map nội bộ trong tầng service để làm migration.

## 12. Triển khai đổi tên lớp an toàn

Khi refactor entity:

- Trước tiên xác định keyspace hiện tại có được khai báo tường minh hay được suy ra từ tên lớp.
- Nếu dữ liệu phải giữ nguyên, thiết lập tên keyspace ổn định trước hoặc cùng đợt refactor.
- Kiểm tra type alias và serialization metadata nếu adapter có lưu thông tin kiểu.
- Với dữ liệu bền vững, thử đọc bản ghi cũ bằng mapping tương thích trước khi xóa class cũ.
- Nếu schema entity cũng thay đổi, chuyển đổi dữ liệu rõ ràng thay vì chỉ đổi tên class.
- Thêm integration test cho mapping cũ/mới trong thời gian tương thích.

Không nên giữ class cũ vô thời hạn chỉ để che giấu namespace đã thay đổi. Hãy có thời hạn tương thích và kế hoạch loại bỏ mapping cũ sau khi migration hoàn tất.

## 13. Các lỗi thường gặp

### Chỉ đổi @KeySpace rồi mong dữ liệu tự chuyển

Annotation chỉ ảnh hưởng tới việc resolve keyspace. Dữ liệu cũ vẫn ở namespace cũ cho tới khi được migrate hoặc xóa.

### Đặt @KeySpace trên base class và không kiểm tra subclass

Kết quả phụ thuộc metadata annotation và resolver. Kiểm tra từng concrete type bằng test.

### Cho nhiều subclass dùng chung keyspace nhưng ID không duy nhất

Entity khác loại có thể ghi đè cùng vị trí keyspace/ID. Dùng namespace riêng hoặc ID toàn cục.

### Đổi package mà quên resolver dựa trên tên đầy đủ

Nếu resolver dùng fully qualified class name, package mới có thể dẫn đến keyspace khác. Đặt tên ổn định bằng annotation.

### Sửa repository name để xử lý lỗi keyspace

Tên repository không phải nguồn quyết định keyspace trong mọi cấu hình. Kiểm tra resolver và metadata entity.

### Chỉ test findById sau insert

Test round-trip xác nhận mapping hiện tại nhất quán nhưng không chứng minh mapping giữ tương thích với dữ liệu cũ. Bổ sung test namespace và migration.

### Dùng hai application context rồi so sánh kết quả

Hai context có thể có hai Map store riêng. Trước khi kết luận keyspace lệch, xác nhận chúng có dùng cùng adapter/store.

### Quên giới hạn vòng đời của dữ liệu in-memory

Dữ liệu mất sau restart không phải keyspace mismatch. Xác nhận adapter và vòng đời store trước khi điều tra migration.

## 14. Checklist chẩn đoán và nâng cấp keyspace

- [ ] Đã xác định kiểu entity cụ thể ở cả đường đọc và đường ghi.
- [ ] Đã xác định giá trị `@KeySpace` trên concrete type.
- [ ] Đã xác định `KeySpaceResolver` và quy tắc fallback hiện hành.
- [ ] Đã kiểm tra metadata kế thừa thay vì giả định subclass dùng keyspace của base class.
- [ ] Đã kiểm tra resolver sau khi đổi tên class hoặc package.
- [ ] Tên keyspace được giữ ổn định bằng annotation hoặc resolver có quy tắc rõ ràng.
- [ ] Đã kiểm tra ID và kiểu ID.
- [ ] Đã xác nhận đọc/ghi dùng cùng adapter và store.
- [ ] Đã xác định có nhiều entity type chia sẻ keyspace hay không.
- [ ] Nếu chia sẻ, ID được bảo đảm duy nhất trong toàn keyspace.
- [ ] Đã có test metadata, resolver và repository round-trip.
- [ ] Thay đổi keyspace được xem là migration khi có dữ liệu cũ cần giữ.
- [ ] Có phương án dual-write, freeze writes hoặc đồng bộ thay đổi trong migration.
- [ ] Đã xác nhận adapter có độ bền hay dữ liệu chỉ nằm trong heap.
- [ ] Chỉ xóa keyspace cũ sau khi đối chiếu và xác nhận rollback window.

## 15. Bài tập tự kiểm tra

1. Keyspace và ID phối hợp thế nào để định vị một entity?
2. Vì sao đổi giá trị `@KeySpace` có thể làm findById không thấy dữ liệu cũ?
3. Khi nào đổi tên Java class làm keyspace thay đổi?
4. Vì sao không thể mặc định annotation trên base class luôn được áp dụng giống nhau cho mọi subclass?
5. Hai subclass dùng chung keyspace cần bảo đảm điều gì về ID?
6. `KeySpaceResolver` chịu trách nhiệm gì trong mapping?
7. Vì sao repository name thường không phải nơi đầu tiên cần kiểm tra khi keyspace bị lệch?
8. Test round-trip và test resolver bảo vệ hai loại hành vi nào khác nhau?
9. Cần làm gì nếu keyspace cũ đã chứa dữ liệu bền vững?
10. Vì sao restart Map adapter không thể được xử lý như migration từ keyspace cũ sang mới?

**Gợi ý:** Tạo hai subclass có cùng ID, thử cấu hình keyspace riêng rồi cấu hình keyspace chung. Quan sát vị trí lưu trữ và kết quả đọc. Sau đó đổi tên class nhưng giữ nguyên `@KeySpace` để xác nhận namespace ổn định.

## Tài liệu tham khảo

- [Spring Data KeyValue – Reference Documentation](https://docs.spring.io/spring-data/keyvalue/reference/)
- [Spring Data KeyValue – KeySpace annotation API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/annotation/KeySpace.html)
- [Spring Data KeyValue – KeySpaceResolver API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/mapping/KeySpaceResolver.html)
- [Java @Inherited annotation](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/annotation/Inherited.html)
