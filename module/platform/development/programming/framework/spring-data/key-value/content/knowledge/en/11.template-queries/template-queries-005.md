# Kết hợp điều kiện so sánh, logic và kiểm tra giá trị null

Spring Data KeyValue cho phép mô tả truy vấn bằng **Query** và **Criteria**. Criteria xác định điều kiện trên thuộc tính của entity, chẳng hạn bằng, lớn hơn, nhỏ hơn hoặc bằng null. Nhiều điều kiện có thể được kết hợp bằng logic AND hoặc OR. Sau đó, **KeyValueTemplate** nhận Query và kiểu entity để yêu cầu adapter tìm các bản ghi phù hợp.

Cách viết truy vấn có thể thống nhất giữa các adapter, nhưng khả năng thực thi và chi phí của từng toán tử phụ thuộc adapter và query engine. Với MapKeyValueAdapter, việc tìm kiếm có thể cần duyệt các object trong bộ nhớ; không nên mặc định truy vấn có hiệu năng như database có index.

## Mục tiêu

Sau bài học, bạn có thể:

- Phân biệt Query và Criteria trong Spring Data KeyValue.
- Viết điều kiện so sánh bằng, lớn hơn, nhỏ hơn và khoảng giá trị.
- Kết hợp nhiều điều kiện bằng AND và OR.
- Kiểm tra thuộc tính có giá trị null hoặc khác null.
- Truyền Query vào KeyValueTemplate để tìm entity.
- Nhận biết ảnh hưởng của kiểu dữ liệu, null và khả năng của adapter đến kết quả truy vấn.

## 1. Query và Criteria có vai trò gì?

Hai lớp chính trong truy vấn KeyValue là:

| Thành phần | Vai trò |
|---|---|
| **Criteria** | Mô tả điều kiện trên một hoặc nhiều thuộc tính entity. |
| **Query** | Đóng gói Criteria và các thông tin truy vấn để truyền tới template. |
| **KeyValueTemplate** | Nhận Query, kiểu entity và ủy quyền việc thực thi cho adapter. |
| **KeyValueAdapter** | Thực hiện tìm kiếm theo khả năng truy vấn mà implementation hỗ trợ. |

Ví dụ, entity Product:

~~~java
import java.math.BigDecimal;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;
    private BigDecimal price;
    private String status;
    private String description;

    protected Product() {
    }

    public Product(
            String id,
            String name,
            BigDecimal price,
            String status,
            String description) {
        this.id = id;
        this.name = name;
        this.price = price;
        this.status = status;
        this.description = description;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public BigDecimal getPrice() {
        return price;
    }

    public String getStatus() {
        return status;
    }

    public String getDescription() {
        return description;
    }
}
~~~

Entity được ánh xạ vào keyspace **products**. Các điều kiện như price, status và description là điều kiện trên thuộc tính value. Truy vấn theo các thuộc tính này khác với `findById`, vốn tra cứu trực tiếp theo key.

## 2. Tạo truy vấn đơn giản

Criteria bắt đầu bằng tên thuộc tính:

~~~java
import org.springframework.data.keyvalue.core.query.Criteria;
import org.springframework.data.keyvalue.core.query.Query;

Query query = new Query(
    Criteria.where("status").is("ACTIVE")
);
~~~

Đọc kết quả bằng template:

~~~java
import java.util.List;

import org.springframework.data.keyvalue.core.KeyValueOperations;

List<Product> products =
    operations.find(query, Product.class);
~~~

Trong ví dụ:

- `Criteria.where("status")` chọn thuộc tính cần kiểm tra.
- `.is("ACTIVE")` đặt điều kiện bằng.
- `new Query(...)` đóng gói điều kiện.
- `find(query, Product.class)` yêu cầu tìm các Product phù hợp.

Kiểu entity `Product.class` cung cấp metadata để template xác định keyspace. Query xác định điều kiện trên value của các entity trong keyspace đó.

## 3. Các toán tử so sánh

Criteria hỗ trợ các toán tử so sánh thường dùng. Các ví dụ sau minh họa điều kiện trên thuộc tính price kiểu BigDecimal:

| Toán tử | Ý nghĩa | Ví dụ |
|---|---|---|
| `is(value)` | Bằng giá trị | `is(new BigDecimal("100"))` |
| `isNot(value)` | Khác giá trị | `isNot(new BigDecimal("100"))` |
| `gt(value)` | Lớn hơn | `gt(new BigDecimal("100"))` |
| `gte(value)` | Lớn hơn hoặc bằng | `gte(new BigDecimal("100"))` |
| `lt(value)` | Nhỏ hơn | `lt(new BigDecimal("500"))` |
| `lte(value)` | Nhỏ hơn hoặc bằng | `lte(new BigDecimal("500"))` |
| `between(from, to)` | Nằm trong khoảng | `between(min, max)` |
| `in(values)` | Thuộc một tập giá trị | `in("ACTIVE", "PENDING")` |
| `notIn(values)` | Không thuộc tập giá trị | `notIn("DELETED", "BLOCKED")` |

Ví dụ tìm sản phẩm có giá từ 100.000 trở lên:

~~~java
Query query = new Query(
    Criteria.where("price").gte(new BigDecimal("100000"))
);

List<Product> result =
    operations.find(query, Product.class);
~~~

Tìm sản phẩm trong khoảng giá:

~~~java
Query query = new Query(
    Criteria.where("price").between(
        new BigDecimal("100000"),
        new BigDecimal("500000")
    )
);
~~~

Khi so sánh số tiền, nên dùng BigDecimal nhất quán cho cả field và giá trị truy vấn. Tránh so sánh một thuộc tính BigDecimal với giá trị String hoặc Double vì kiểu dữ liệu không tương thích có thể làm truy vấn sai hoặc không được adapter hỗ trợ.

## 4. Kết hợp điều kiện bằng AND

AND yêu cầu mọi điều kiện trong nhóm đều đúng. Có thể nối các điều kiện bằng `.and("property")`:

~~~java
Query query = new Query(
    Criteria.where("status").is("ACTIVE")
        .and("price").gte(new BigDecimal("100000"))
);
~~~

Điều kiện này tương đương:

~~~text
status = "ACTIVE"
AND
price >= 100000
~~~

Một sản phẩm chỉ phù hợp khi vừa có trạng thái ACTIVE vừa có giá lớn hơn hoặc bằng 100.000.

Có thể thêm điều kiện trên nhiều thuộc tính:

~~~java
Query query = new Query(
    Criteria.where("status").is("ACTIVE")
        .and("price").gte(new BigDecimal("100000"))
        .and("name").is("Bàn phím cơ")
);
~~~

Khi đọc truy vấn, hãy xác định rõ mỗi điều kiện đang áp dụng lên thuộc tính nào. Lỗi thường gặp là nối điều kiện sai field hoặc dùng nhầm tên thuộc tính lưu trữ thay cho tên thuộc tính Java mà query engine ánh xạ.

## 5. Kết hợp điều kiện bằng OR

OR cho phép một trong các điều kiện thỏa mãn. Ví dụ tìm sản phẩm có trạng thái ACTIVE hoặc PENDING:

~~~java
Query query = new Query(
    Criteria.where("status").is("ACTIVE")
        .or("status").is("PENDING")
);
~~~

Điều kiện logic:

~~~text
status = "ACTIVE"
OR
status = "PENDING"
~~~

AND và OR thể hiện hai yêu cầu khác nhau:

| Logic | Kết quả phù hợp khi |
|---|---|
| AND | Tất cả điều kiện đều đúng |
| OR | Có ít nhất một điều kiện đúng |

Khi truy vấn có nhiều nhóm điều kiện kết hợp, hãy kiểm tra cách Criteria biểu diễn nhóm và thứ tự đánh giá mà query engine hỗ trợ. Không nên giả định một chuỗi nối AND/OR bất kỳ tự động có đúng ngoặc logic mà nghiệp vụ mong muốn. Với biểu thức phức tạp, hãy chia truy vấn thành các nhóm rõ ràng và kiểm chứng bằng dữ liệu mẫu.

## 6. Kiểm tra giá trị null

Một thuộc tính có thể không có giá trị. Với thuộc tính String `description`, có thể tạo điều kiện kiểm tra null:

~~~java
Query query = new Query(
    Criteria.where("description").is(null)
);
~~~

Để tìm thuộc tính khác null:

~~~java
Query query = new Query(
    Criteria.where("description").isNot(null)
);
~~~

Các ví dụ này kiểm tra giá trị của thuộc tính theo khả năng Criteria và query engine đang sử dụng. Cần phân biệt:

- **Null:** thuộc tính có giá trị null.
- **Không null:** thuộc tính có một giá trị khác null.
- **Không tồn tại:** cấu trúc dữ liệu không có thuộc tính hoặc field đó.

Với entity Java thông thường, thuộc tính được khai báo trong lớp và có thể mang giá trị null. Khái niệm field không tồn tại thường chỉ có ý nghĩa khi adapter lưu cấu trúc động như Map hoặc document. Không nên mặc định null và missing được xem là cùng một trạng thái ở mọi adapter.

Nếu ứng dụng cần phân biệt null với missing, hãy kiểm tra toán tử tồn tại và semantics mà adapter hỗ trợ. Với MapKeyValueAdapter lưu object Java, hãy kiểm tra cách mapping xử lý thuộc tính null trước khi dựa vào khác biệt này trong nghiệp vụ.

### Ví dụ tìm sản phẩm chưa có mô tả

~~~java
Query query = new Query(
    Criteria.where("description").is(null)
);

List<Product> productsWithoutDescription =
    operations.find(query, Product.class);
~~~

Ví dụ tìm sản phẩm đã có mô tả:

~~~java
Query query = new Query(
    Criteria.where("description").isNot(null)
);

List<Product> productsWithDescription =
    operations.find(query, Product.class);
~~~

Không nên dùng chuỗi rỗng `""` thay cho null nếu nghiệp vụ phân biệt hai trạng thái. Chuỗi rỗng vẫn là một giá trị String; null biểu thị không có giá trị tham chiếu.

## 7. Kết hợp điều kiện so sánh, logic và null

Giả sử yêu cầu nghiệp vụ là tìm các sản phẩm đang hoạt động, giá ít nhất 100.000 và có mô tả:

~~~java
Query query = new Query(
    Criteria.where("status").is("ACTIVE")
        .and("price").gte(new BigDecimal("100000"))
        .and("description").isNot(null)
);

List<Product> products =
    operations.find(query, Product.class);
~~~

Điều kiện có thể đọc như sau:

~~~text
status = "ACTIVE"
AND price >= 100000
AND description IS NOT NULL
~~~

Một truy vấn khác cần tìm sản phẩm thuộc một trong hai trạng thái:

~~~java
Query query = new Query(
    Criteria.where("status").is("ACTIVE")
        .or("status").is("PENDING")
);
~~~

Có thể tiếp tục kết hợp điều kiện nếu API Criteria và adapter hỗ trợ biểu thức mong muốn. Với yêu cầu logic dạng:

~~~text
(status = "ACTIVE" OR status = "PENDING")
AND price >= 100000
AND description IS NOT NULL
~~~

hãy biểu diễn rõ nhóm OR và nhóm AND theo API của phiên bản Spring Data đang dùng. Nếu không chắc về cách nhóm, tách thành truy vấn đơn giản, hoặc viết kiểm thử xác nhận kết quả thay vì dựa vào thứ tự nối chuỗi.

## 8. Thực thi truy vấn qua KeyValueTemplate

Một service có thể đóng gói truy vấn để controller hoặc lớp nghiệp vụ không phải tự xây Criteria:

~~~java
import java.math.BigDecimal;
import java.util.List;

import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.query.Criteria;
import org.springframework.data.keyvalue.core.query.Query;
import org.springframework.stereotype.Service;

@Service
public class ProductSearchService {

    private final KeyValueOperations operations;

    public ProductSearchService(KeyValueOperations operations) {
        this.operations = operations;
    }

    public List<Product> findActiveProductsWithDescription() {
        Query query = new Query(
            Criteria.where("status").is("ACTIVE")
                .and("price").gte(new BigDecimal("100000"))
                .and("description").isNot(null)
        );

        return operations.find(query, Product.class);
    }
}
~~~

Luồng thực thi:

~~~mermaid
flowchart TD
    A["Service tạo Criteria"] --> B["Đóng gói thành Query"]
    B --> C["KeyValueTemplate.find(query, Product.class)"]
    C --> D["Đọc metadata Product"]
    D --> E["Xác định keyspace products"]
    E --> F["Ủy quyền query cho adapter"]
    F --> G["Trả về danh sách Product phù hợp"]
~~~

Template chịu trách nhiệm kết nối query với keyspace và kiểu entity. Adapter chịu trách nhiệm thực hiện điều kiện theo khả năng implementation của nó.

## 9. Kiểu dữ liệu và giới hạn của adapter

Một truy vấn có thể đúng về cú pháp nhưng không cho kết quả như mong đợi nếu kiểu dữ liệu hoặc semantics không phù hợp.

**So sánh khác kiểu.** Field price là BigDecimal nhưng Criteria nhận String. Hãy truyền giá trị đúng kiểu.

**Tên thuộc tính sai.** Criteria dùng tên thuộc tính entity. Kiểm tra field và metadata mapping trước khi chạy query.

**Null và missing bị nhầm.** Null là một giá trị; missing có thể là trạng thái riêng ở một số cấu trúc động. Adapter có thể xử lý hai trường hợp khác nhau.

**Giả định mọi adapter hỗ trợ mọi toán tử.** Adapter và query engine có thể hỗ trợ tập toán tử khác nhau. Xác minh các toán tử so sánh, logic và null trên implementation thực tế.

**Giả định truy vấn luôn dùng index.** Map adapter có thể duyệt các object trong bộ nhớ để đánh giá Criteria. Chi phí phụ thuộc số entity và cách query engine thực thi.

**Kết hợp logic không rõ ngoặc.** Khi truy vấn có AND và OR, cần kiểm tra nhóm điều kiện để kết quả không vượt khỏi phạm vi nghiệp vụ.

Khi chuyển từ Map adapter sang adapter khác, hãy chạy lại các kiểm thử truy vấn quan trọng. Cùng một Criteria không đảm bảo mọi adapter có cùng semantics cho null, kiểu dữ liệu hoặc toán tử mở rộng.

## 10. Tự kiểm tra

1. Criteria và Query đảm nhiệm vai trò gì trong Spring Data KeyValue?
2. Điều kiện `gte(100000)` khác `gt(100000)` như thế nào?
3. Khi nào nên kết hợp hai điều kiện bằng AND và khi nào dùng OR?
4. `is(null)` và `isNot(null)` biểu đạt điều gì?
5. Null khác chuỗi rỗng như thế nào?
6. Vì sao không nên mặc định null và missing có cùng semantics ở mọi adapter?
7. Tại sao cần kiểm tra cách nhóm điều kiện khi kết hợp AND và OR?
8. Vì sao truy vấn trên Map adapter có thể cần duyệt nhiều entity trong bộ nhớ?

**Gợi ý trả lời:** Criteria mô tả điều kiện, Query đóng gói điều kiện; gte bao gồm giá trị biên còn gt thì không; AND yêu cầu tất cả điều kiện đúng còn OR chỉ cần một điều kiện đúng; is(null) kiểm tra null và isNot(null) kiểm tra khác null; chuỗi rỗng là một giá trị String; missing phụ thuộc cấu trúc lưu trữ và adapter; nhóm logic phải khớp ngoặc nghiệp vụ; Map adapter có thể phải duyệt các object để đánh giá query.

## Kết luận

Spring Data KeyValue dùng Criteria để mô tả điều kiện và Query để đóng gói truy vấn gửi tới KeyValueTemplate. Có thể kết hợp điều kiện so sánh, AND, OR và kiểm tra null để diễn đạt nhu cầu tìm kiếm trên entity. Hãy dùng đúng tên thuộc tính và kiểu dữ liệu, phân biệt null với missing, xác minh cách nhóm logic và kiểm tra tập toán tử mà adapter hỗ trợ trước khi dựa vào truy vấn trong nghiệp vụ.

