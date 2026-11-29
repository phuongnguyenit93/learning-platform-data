# Kiến thức tiên quyết và trình tự học từ cơ bản đến mở rộng

Spring Data KeyValue cung cấp một lớp trừu tượng để làm việc với dữ liệu theo mô hình khóa–giá trị trong ứng dụng Spring. Trong module **SPRING_DATA_KEY_VALUE**, người học khám phá cách ánh xạ entity vào keyspace, thao tác bằng `KeyValueTemplate`, xây dựng repository, truy vấn dữ liệu, mở rộng adapter và quản lý vòng đời của dữ liệu. Module cũng thực hành lưu trữ bằng `Map` để quan sát trực tiếp cách một key-value store hoạt động và nhận biết giới hạn độ bền của dữ liệu trong bộ nhớ.

Bài này xác định kiến thức cần có trước khi bắt đầu và đề xuất một trình tự học tăng dần. Bạn có thể dùng nó như bản đồ học tập: mỗi chặng giới thiệu một khái niệm, một thao tác cần thực hiện và dấu hiệu cho biết mình đã sẵn sàng chuyển sang chặng tiếp theo.

## Kết quả cần đạt

Sau khi hoàn thành lộ trình, bạn nên có thể:

- Giải thích mô hình keyspace, key, value và vai trò của adapter.
- Khai báo một đối tượng miền có định danh và thông tin ánh xạ phù hợp.
- Cấu hình một kho dữ liệu dựa trên `Map` để thử nghiệm.
- Thực hiện thao tác lưu, cập nhật, đọc, tìm kiếm và xóa bằng `KeyValueTemplate`.
- Dùng repository để tách thao tác dữ liệu khỏi mã nghiệp vụ.
- Nhận biết khả năng và giới hạn truy vấn của adapter đang sử dụng.
- Đánh giá vòng đời, độ bền, tính nhất quán và đặc tính vận hành của một kho key-value.
- Xác định phần cần thay đổi khi chuyển từ adapter trong bộ nhớ sang một backend khác.

## 1. Kiến thức tiên quyết

Bạn không cần phải thành thạo mọi công nghệ lưu trữ trước khi học Spring Data KeyValue. Tuy vậy, một số nền tảng Java, Spring và Spring Data sẽ giúp bạn hiểu được phần trừu tượng thay vì chỉ làm theo ví dụ.

| Nền tảng | Cần nắm | Vì sao cần |
|---|---|---|
| Java cơ bản | Class, object, constructor, interface, generic type, collection và exception | Entity là đối tượng Java; adapter và repository sử dụng interface, kiểu tổng quát và collection để trao đổi dữ liệu. |
| Java Collections | Phân biệt `Map`, key, value, `List` và `Set`; biết cách tra cứu, thêm, thay thế và xóa phần tử | Adapter Map giúp quan sát trực tiếp cách dữ liệu được tổ chức theo khóa. |
| Annotation và reflection ở mức cơ bản | Biết annotation dùng để gắn metadata cho class hoặc field | Spring Data đọc metadata để nhận diện định danh và keyspace của đối tượng. |
| Spring Framework | Dependency Injection, bean, `@Configuration`, component scanning và cấu hình ứng dụng | Template, adapter và repository được kết nối với nhau thông qua Spring container. |
| Spring Boot | Cấu hình ứng dụng, quản lý dependency và cách chạy ứng dụng | Giúp dựng môi trường thực hành nhanh và giữ các phiên bản Spring Data tương thích. |
| Spring Data Commons | Repository abstraction, `CrudRepository`, định danh `@Id` và query method ở mức khái niệm | Spring Data KeyValue dùng chung nhiều quy ước và abstraction với các module Spring Data khác. |
| Thiết kế dữ liệu | Định danh ổn định, ranh giới của một loại dữ liệu và cách biểu diễn trạng thái | Keyspace và key cần được thiết kế có chủ đích để tránh ghi đè hoặc khó tìm lại dữ liệu. |
| Kiến thức vận hành | Vòng đời tiến trình, bộ nhớ, khởi động lại ứng dụng và lưu trữ bền vững | Dữ liệu trong `Map` mặc định nằm trong bộ nhớ của tiến trình và có thể mất khi tiến trình kết thúc. |

### 1.1. Java và Collections

Hãy chắc chắn rằng bạn hiểu một `Map<K, V>` ánh xạ một khóa kiểu `K` tới một giá trị kiểu `V`. Khi thêm một phần tử với khóa đã tồn tại, giá trị cũ có thể bị thay thế tùy cách gọi và cách triển khai. Đặc tính này là nền tảng để hiểu thao tác lưu theo key-value.

Bạn cũng nên quen với generic type, ví dụ `CrudRepository<Product, String>`. Tham số thứ nhất là kiểu đối tượng miền; tham số thứ hai là kiểu của định danh. Nếu chưa quen generic, các khai báo repository có thể trông như cú pháp đặc biệt dù thực chất chúng là interface Java có tham số kiểu.

### 1.2. Spring và Spring Boot

Bạn nên biết Spring tạo và quản lý bean như thế nào, vì repository cần được đăng ký trong application context và các thành phần dữ liệu cần được kết nối đúng cách. Hãy hiểu vai trò cơ bản của `@Configuration`, `@Bean` và cơ chế quét package.

Spring Boot giúp cấu hình ứng dụng và quản lý dependency, nhưng không thay đổi mô hình cốt lõi của Spring Data KeyValue. Khi thực hành, hãy dùng dependency management phù hợp với phiên bản Spring Boot hoặc Spring Data của dự án; tránh ghép tùy ý các phiên bản Spring Data khác nhau.

### 1.3. Spring Data Commons

Spring Data KeyValue dựa trên các abstraction dùng chung trong Spring Data. Bạn nên hiểu repository là hợp đồng truy cập dữ liệu, không phải bản thân kho lưu trữ. Chẳng hạn, `CrudRepository<Product, String>` mô tả các thao tác CRUD cho `Product` có ID kiểu `String`; backend thực tế được cung cấp bởi hạ tầng KeyValue và adapter.

Nếu đã từng dùng Spring Data JPA, hãy tách biệt hai điều: cách viết repository có thể quen thuộc, nhưng mô hình lưu trữ và khả năng của backend khác nhau. Key-value không tự cung cấp quan hệ, join hay ngữ nghĩa giao dịch của cơ sở dữ liệu quan hệ.

### 1.4. Kiến thức về độ bền dữ liệu

Trước khi dùng adapter Map, cần phân biệt dữ liệu còn tồn tại trong bộ nhớ của một tiến trình với dữ liệu đã được ghi vào một hệ thống lưu trữ bền vững. Một ứng dụng có thể đọc lại dữ liệu từ `Map` khi tiến trình vẫn đang chạy, nhưng điều đó không chứng minh dữ liệu sẽ còn sau khi ứng dụng dừng hoặc khởi động lại.

Đây là kiến thức quan trọng để đánh giá đúng mục đích của ví dụ Map: nó phù hợp để học API, thử nghiệm và minh họa hành vi; bản thân việc dùng repository hoặc template không biến dữ liệu trong RAM thành dữ liệu bền vững.

## 2. Hiểu mô hình key-value trước khi viết mã

Một mô hình key-value có thể được hình dung bằng ba thành phần:

| Thành phần | Ý nghĩa | Ví dụ |
|---|---|---|
| Keyspace | Không gian tên hoặc nhóm chứa các entry cùng loại | `customers` |
| Key | Định danh dùng để tìm một entry trong keyspace | `customer-42` |
| Value | Dữ liệu được lưu dưới key đó | Một đối tượng `Customer` có tên và email |

Ví dụ trên có thể biểu diễn về mặt khái niệm như sau:

```text
keyspace: customers
  key: customer-42
  value:
    id: customer-42
    name: An Nguyen
    email: an@example.test
```

Keyspace giúp phân nhóm dữ liệu. Key xác định một entry trong nhóm đó. Value chứa nội dung cần lưu. Quy tắc định danh cụ thể và phạm vi duy nhất của key phụ thuộc vào cách adapter ánh xạ dữ liệu, vì vậy không nên giả định mọi backend có cùng cách tổ chức nội bộ.

Spring Data KeyValue bổ sung một số thành phần để ứng dụng không phải thao tác trực tiếp với cấu trúc lưu trữ:

- **Entity và mapping metadata:** mô tả đối tượng miền, thuộc tính định danh và keyspace mà đối tượng thuộc về.
- **`KeyValueAdapter`:** lớp kết nối abstraction KeyValue với cách lưu trữ cụ thể. Adapter chịu trách nhiệm chuyển các thao tác trừu tượng thành thao tác của backend.
- **`KeyValueTemplate`:** API cấp cao để ứng dụng thực hiện các thao tác với đối tượng và dữ liệu key-value.
- **Repository:** abstraction theo miền, cho phép mã nghiệp vụ gọi các phương thức như lưu, tìm theo ID hoặc xóa mà không phải tự điều phối từng thao tác của adapter.

Các thành phần này có quan hệ theo hướng: mã nghiệp vụ gọi repository hoặc template; hạ tầng Spring Data sử dụng metadata và adapter để làm việc với kho dữ liệu. Khi đổi adapter, cách lưu trữ bên dưới có thể thay đổi trong khi một phần mã sử dụng abstraction phía trên vẫn giữ được cấu trúc tương tự. Tuy nhiên, khả năng truy vấn, tính nguyên tử, độ bền và hiệu năng vẫn phụ thuộc vào backend mới.

## 3. Trình tự học từ cơ bản đến mở rộng

Nên đi theo thứ tự dưới đây. Mỗi chặng sử dụng kết quả của chặng trước, nhờ đó bạn có thể xác định lỗi nằm ở mô hình dữ liệu, cấu hình Spring, API template hay khả năng của adapter.

### Chặng 1: Xác định entity, ID và keyspace

Bắt đầu với một class Java đơn giản, chẳng hạn `Product` hoặc `Customer`. Chọn một thuộc tính làm định danh ổn định. Định danh này cần tồn tại khi bạn lưu đối tượng và cần được dùng nhất quán khi đọc hoặc xóa đối tượng.

Trong Spring Data, `@Id` đánh dấu thuộc tính định danh. `@KeySpace` có thể được dùng để chỉ định keyspace cho kiểu đối tượng. Ví dụ minh họa:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;
    private int quantity;

    // Constructor, getter và setter được lược bỏ.
}
```

Ở bước này, hãy trả lời được ba câu hỏi: đối tượng nào được lưu, thuộc tính nào định danh đối tượng và đối tượng được đặt trong keyspace nào. Không nên dùng một giá trị ngẫu nhiên mới mỗi lần lưu nếu mục tiêu là cập nhật cùng một đối tượng.

**Bài tập:** tạo hai đối tượng `Product` với hai ID khác nhau; sau đó thử lưu hai đối tượng cùng ID để quan sát hành vi của adapter. Ghi lại quy tắc thực tế thay vì suy luận rằng mọi adapter đều xử lý trường hợp này giống nhau.

### Chặng 2: Cấu hình adapter Map

Sau khi có entity, cấu hình kho Map để quan sát thao tác lưu trữ mà không cần dựng một dịch vụ dữ liệu bên ngoài. Với hạ tầng repository cho Map, cấu hình thường bắt đầu bằng `@EnableMapRepositories`:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(basePackages = "com.example.catalog")
class KeyValueConfiguration {
}
```

Package trong ví dụ cần được thay bằng package chứa repository của ứng dụng. Cấu hình cụ thể có thể khác tùy phiên bản và cách bạn khởi tạo hạ tầng Spring Data trong dự án.

Mục tiêu của chặng này là hiểu adapter Map đóng vai trò backend cho abstraction KeyValue. Khi ứng dụng chạy, dữ liệu được giữ trong bộ nhớ của tiến trình. Hãy kiểm tra việc khởi tạo application context và xác nhận repository đã được Spring đăng ký thành bean.

**Bài tập:** khởi động ứng dụng với cấu hình Map, inject repository vào một service hoặc test, rồi thực hiện một thao tác lưu đơn giản.

### Chặng 3: Dùng `KeyValueTemplate` để hiểu thao tác nền tảng

Repository cung cấp API gần với miền nghiệp vụ. Trước khi phụ thuộc hoàn toàn vào repository, hãy tìm hiểu `KeyValueTemplate` để thấy rõ các thao tác mà abstraction KeyValue cung cấp.

Khi khởi tạo trực tiếp cho một ví dụ độc lập, template có thể được kết hợp với adapter Map như sau:

```java
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.map.MapKeyValueAdapter;

KeyValueOperations operations =
        new KeyValueTemplate(new MapKeyValueAdapter());

operations.insert(product);

Product loaded = operations.findById("product-42", Product.class);

operations.update(product);

operations.delete("product-42", Product.class);
```

Đây là đoạn minh họa cách dùng API trực tiếp; trong ứng dụng Spring thực tế, hãy quản lý template và adapter bằng cấu hình bean phù hợp, đồng thời dùng đúng phiên bản thư viện của dự án.

Hãy học ý nghĩa của các nhóm thao tác:

- `insert` thêm một đối tượng mới vào kho.
- `update` ghi thay đổi của một đối tượng đã có.
- `findById` tìm một đối tượng theo ID và kiểu dữ liệu cần đọc.
- Các thao tác `find`, `findAll` và `count` hỗ trợ tìm hoặc đếm dữ liệu theo khả năng truy vấn của adapter.
- `delete` xóa đối tượng theo định danh hoặc điều kiện truy vấn được hỗ trợ.

Khi thực hành, quan sát kết quả sau mỗi thao tác. Đặc biệt, hãy phân biệt hành vi thêm mới với cập nhật và xác định adapter phản hồi thế nào khi ID không tồn tại hoặc đã được sử dụng.

### Chặng 4: Chuyển từ template sang repository

Khi đã hiểu thao tác nền tảng, tạo repository cho entity. Ví dụ:

```java
import org.springframework.data.repository.CrudRepository;

public interface ProductRepository
        extends CrudRepository<Product, String> {
}
```

Sau đó inject `ProductRepository` vào service để sử dụng các thao tác CRUD. Repository giúp lớp nghiệp vụ diễn đạt ý định ở mức miền dữ liệu, trong khi Spring Data đảm nhiệm phần triển khai dựa trên cấu hình và adapter.

Bạn cần hiểu kiểu ID trong `CrudRepository<Product, String>` phải tương ứng với kiểu của thuộc tính `@Id`. Nếu ID trong entity là `Long`, tham số kiểu thứ hai của repository cũng cần là `Long`.

**Bài tập:** viết một service có các thao tác tạo, tìm theo ID, cập nhật và xóa sản phẩm. Giữ logic nghiệp vụ trong service; để repository chịu trách nhiệm truy cập dữ liệu.

### Chặng 5: Tìm kiếm và query method

Sau CRUD, mở rộng repository với phương thức truy vấn theo thuộc tính của entity. Ví dụ về ý tưởng:

```java
List<Product> findByName(String name);
```

Spring Data có thể phân tích tên phương thức để tạo truy vấn theo quy ước. Tuy nhiên, khả năng biểu diễn và thực thi truy vấn còn phụ thuộc query engine và adapter. Không nên mặc định mọi biểu thức truy vấn phức tạp đều được hỗ trợ giống nhau trên tất cả backend.

Khi học truy vấn, hãy tăng độ phức tạp từng bước: tìm theo một thuộc tính, kết hợp điều kiện, xử lý kết quả rỗng, sau đó mới đánh giá các nhu cầu sắp xếp, phân trang hoặc truy vấn tùy chỉnh nếu adapter hỗ trợ.

**Bài tập:** thêm phương thức tìm sản phẩm theo tên; kiểm tra kết quả khi có nhiều bản ghi trùng tên, không có bản ghi phù hợp và khi dữ liệu được cập nhật.

### Chặng 6: Hiểu adapter và thử mở rộng

Khi đã dùng được template và repository, hãy xem adapter như ranh giới giữa API Spring Data KeyValue và backend cụ thể. Adapter quyết định cách đọc, ghi, tìm và xóa dữ liệu trong hệ thống lưu trữ.

Nếu cần hỗ trợ một kho dữ liệu khác, hãy tìm hiểu hợp đồng `KeyValueAdapter`, mapping metadata và các khả năng mà backend cung cấp. Trước khi triển khai, liệt kê các thao tác bắt buộc: lưu một value, đọc theo key, xóa, liệt kê hoặc tìm theo điều kiện, và quản lý keyspace. Sau đó đối chiếu từng thao tác với khả năng thật của backend.

Một adapter hoàn chỉnh cần xử lý nhất quán kiểu dữ liệu, chuyển đổi đối tượng, keyspace, ID, trường hợp không tìm thấy dữ liệu và lỗi từ backend. Nếu backend không hỗ trợ một loại truy vấn hoặc thao tác nguyên tử, adapter không thể tự tạo ra bảo đảm đó chỉ bằng cách cung cấp cùng một interface.

**Bài tập:** phác thảo adapter cho một backend giả lập. Viết bảng ánh xạ từng phương thức của abstraction sang thao tác backend và ghi rõ các khả năng chưa được hỗ trợ. Chỉ triển khai khi đã hiểu đầy đủ hợp đồng của phiên bản thư viện đang dùng.

### Chặng 7: Vòng đời đối tượng và chuyển đổi dữ liệu

Khi dữ liệu cần xử lý trước lúc lưu hoặc sau khi đọc, tìm hiểu mapping context, converter và các callback vòng đời mà stack Spring Data đang sử dụng cung cấp. Ví dụ, ứng dụng có thể cần chuẩn hóa dữ liệu, chuyển đổi một kiểu miền sang kiểu mà backend hiểu hoặc bổ sung thông tin dẫn xuất.

Không nên đặt mọi quy tắc chuyển đổi vào service hoặc rải chúng ở nhiều repository. Hãy chọn đúng điểm mở rộng của Spring Data hoặc adapter để quy tắc được áp dụng nhất quán. Đồng thời, kiểm tra thứ tự thực thi callback và converter trong phiên bản thực tế trước khi dựa vào chúng cho logic quan trọng.

**Bài tập:** xác định một thuộc tính cần chuẩn hóa trước khi lưu. Thiết kế một điểm chuyển đổi tập trung và kiểm tra rằng dữ liệu đọc lại có dạng mà lớp miền mong đợi.

### Chặng 8: Đánh giá độ bền, tính nhất quán và hiệu năng

Chặng cuối đưa các ví dụ học tập về gần với yêu cầu vận hành. Hãy xem xét:

- **Độ bền:** dữ liệu còn hay mất sau khi ứng dụng khởi động lại? Backend có ghi dữ liệu xuống đĩa hoặc dịch vụ lưu trữ bền vững không?
- **Tính nguyên tử:** một thao tác ghi hoặc cập nhật có được backend bảo đảm thực hiện như một đơn vị không?
- **Đồng thời:** nhiều luồng hoặc nhiều instance có thể truy cập cùng dữ liệu không? Adapter có bảo đảm an toàn luồng và xử lý xung đột không?
- **Truy vấn:** tìm kiếm có dùng chỉ mục hay phải duyệt nhiều entry? Chi phí truy vấn thay đổi thế nào khi dữ liệu tăng?
- **Lỗi:** ứng dụng nhận biết và xử lý timeout, lỗi kết nối, dữ liệu sai định dạng hoặc backend ngừng hoạt động ra sao?
- **Kiểm thử:** test có cô lập dữ liệu giữa các lần chạy không? Có kiểm tra cả trường hợp ID trùng, không tìm thấy và lỗi adapter không?

Không suy ra các bảo đảm trên chỉ từ việc ứng dụng sử dụng `KeyValueTemplate` hoặc `CrudRepository`. Chúng đến từ adapter, backend và cấu hình triển khai cụ thể.

## 4. Ví dụ tổng hợp: repository cho Product

Ví dụ sau ghép các khái niệm entity, keyspace, ID và repository. Các getter, setter và constructor được lược bỏ để tập trung vào cấu trúc chính.

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;
    private int quantity;
}
```

```java
import java.util.List;
import org.springframework.data.repository.CrudRepository;

public interface ProductRepository
        extends CrudRepository<Product, String> {

    List<Product> findByName(String name);
}
```

Trong ví dụ này, `Product` là kiểu đối tượng miền, `products` là keyspace được khai báo, còn `id` là định danh của từng sản phẩm. `ProductRepository` kế thừa các thao tác CRUD và khai báo thêm một phương thức tìm theo tên.

Khi chạy với cấu hình Map phù hợp, hãy kiểm tra lần lượt:

1. Spring tạo được bean repository.
2. Lưu một sản phẩm và đọc lại bằng ID.
3. Cập nhật sản phẩm rồi đọc lại để xác nhận giá trị mới.
4. Tìm theo tên và xử lý trường hợp không có kết quả.
5. Xóa theo ID rồi xác nhận sản phẩm không còn được tìm thấy.
6. Khởi động lại ứng dụng và quan sát dữ liệu trong Map mặc định có còn hay không.

Điểm cuối cùng giúp phân biệt rõ API truy cập dữ liệu với cơ chế lưu trữ. Cùng một kiểu repository có thể che đi chi tiết thao tác backend, nhưng độ bền của dữ liệu vẫn do backend quyết định.

## 5. Lộ trình thực hành và tiêu chí hoàn thành

| Mức | Nội dung thực hành | Sản phẩm cần có | Tiêu chí tự kiểm tra |
|---|---|---|---|
| Cơ bản | Java entity, `@Id`, `@KeySpace` | Một entity có ID ổn định và keyspace rõ ràng | Giải thích được vai trò của từng metadata. |
| Nền tảng | Cấu hình Map adapter | Ứng dụng khởi tạo được hạ tầng KeyValue | Repository hoặc template được Spring tạo và sử dụng được. |
| Sử dụng API | `KeyValueTemplate` và CRUD | Ví dụ lưu, đọc, cập nhật, xóa | Dự đoán và kiểm tra được kết quả từng thao tác. |
| Repository | `CrudRepository` và query method | Repository theo entity | Mã nghiệp vụ không cần thao tác trực tiếp với Map. |
| Mở rộng | Adapter, converter và vòng đời | Bản thiết kế adapter hoặc ví dụ chuyển đổi | Chỉ rõ điểm mở rộng và giới hạn backend. |
| Vận hành | Độ bền, đồng thời, lỗi và hiệu năng | Bộ kiểm tra hành vi lưu trữ | Phân biệt được bảo đảm của API với bảo đảm của adapter. |

Bạn có thể dùng danh sách sau để tự đánh giá trước khi chuyển sang nội dung nâng cao:

- [ ] Tôi giải thích được sự khác nhau giữa keyspace, key và value.
- [ ] Tôi chọn được ID ổn định cho entity và khai báo đúng kiểu ID trong repository.
- [ ] Tôi cấu hình và sử dụng được adapter Map.
- [ ] Tôi thực hiện được CRUD bằng `KeyValueTemplate`.
- [ ] Tôi tạo được repository và hiểu cách Spring Data cung cấp implementation.
- [ ] Tôi biết query method phụ thuộc vào khả năng truy vấn của adapter.
- [ ] Tôi giải thích được vì sao dữ liệu Map trong bộ nhớ không có độ bền sau khi tiến trình kết thúc.
- [ ] Tôi xác định được các bảo đảm cần kiểm tra khi thay adapter hoặc backend.

## 6. Những nhầm lẫn cần tránh

**Cho rằng Spring Data KeyValue là một database cụ thể.** Spring Data KeyValue cung cấp abstraction và cơ chế tích hợp. Adapter mới quyết định dữ liệu được lưu ở đâu và backend có đặc tính gì.

**Cho rằng keyspace chính là key.** Keyspace phân nhóm entry; key định danh một entry trong cách tổ chức của store. Hai khái niệm có vai trò khác nhau.

**Cho rằng dùng repository đồng nghĩa dữ liệu đã bền vững.** Repository chỉ là API truy cập dữ liệu. Nếu backend là Map trong bộ nhớ, dữ liệu vẫn chịu vòng đời của bộ nhớ và tiến trình.

**Cho rằng mọi query method đều hoạt động giống nhau trên mọi adapter.** Việc phân tích tên phương thức và thực thi truy vấn phụ thuộc vào hạ tầng truy vấn được tích hợp. Cần kiểm tra khả năng thực tế của adapter.

**Cho rằng có cùng interface thì có cùng ngữ nghĩa.** Hai adapter có thể cùng triển khai một hợp đồng nhưng khác nhau về atomicity, concurrency, indexing, transaction, durability và cách báo lỗi.

**Cho rằng có thể dùng ID tùy ý.** ID cần ổn định và phù hợp với kiểu khai báo ở entity cũng như repository. ID không nhất quán có thể khiến ứng dụng tạo entry trùng hoặc không tìm được entry đã lưu.

## 7. Nên học gì tiếp theo?

Khi đã hoàn thành các chặng trên, hãy chọn nội dung tiếp theo theo vấn đề bạn muốn giải quyết. Nếu cần hiểu cách Spring Data tổ chức dữ liệu, đi sâu vào mapping metadata, keyspace và ID. Nếu cần xây dựng ứng dụng, thực hành template, repository và truy vấn. Nếu cần tích hợp backend riêng, nghiên cứu hợp đồng adapter, chuyển đổi dữ liệu và lỗi. Nếu cần đánh giá khả năng đưa vào môi trường thật, tập trung vào độ bền, đồng thời, tính nguyên tử, hiệu năng và kiểm thử.

Với cách học này, bạn sẽ hiểu được cả API mà ứng dụng sử dụng lẫn trách nhiệm của adapter và backend. Đó là nền tảng để khai thác Spring Data KeyValue đúng mục đích, từ ví dụ Map đơn giản đến một giải pháp key-value được tích hợp vào ứng dụng Spring.
