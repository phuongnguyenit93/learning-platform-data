# Giới hạn độ tin cậy của biểu thức và tránh ghép dữ liệu đầu vào trực tiếp

## Bối cảnh

Spring Data KeyValue cho phép truy vấn dữ liệu thông qua `KeyValueTemplate` và query engine của adapter. Với Map adapter, biểu thức truy vấn có thể được viết bằng Spring Expression Language (SpEL), chẳng hạn `email == 'an@example.com'` hoặc `age >= 18`. Biểu thức mô tả điều kiện cần đánh giá trên các value được lưu trong keyspace.

Biểu thức là nội dung có cú pháp và toán tử, còn dữ liệu đầu vào của người dùng là giá trị cần so sánh. Nếu nối trực tiếp input vào chuỗi SpEL, ký tự đặc biệt hoặc toán tử do người dùng gửi có thể làm thay đổi cấu trúc biểu thức. Khi đó, ứng dụng có nguy cơ thực thi một điều kiện khác với ý định ban đầu, chẳng hạn mở rộng kết quả truy vấn ngoài phạm vi được phép.

Module `SPRING_DATA_KEY_VALUE` tập trung vào entity, keyspace, `KeyValueTemplate`, repository, truy vấn và adapter. Bài này giải thích ranh giới tin cậy giữa query text và dữ liệu, cách tránh ghép input trực tiếp vào biểu thức, cũng như các biện pháp thiết kế, kiểm tra và kiểm thử truy vấn an toàn.

## 1. Biểu thức truy vấn là query text

Ví dụ entity:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String email;
    private int age;
    private boolean active;

    protected Customer() {
    }

    public Customer(String id, String email, int age, boolean active) {
        this.id = id;
        this.email = email;
        this.age = age;
        this.active = active;
    }

    public String getId() {
        return id;
    }

    public String getEmail() {
        return email;
    }

    public int getAge() {
        return age;
    }

    public boolean isActive() {
        return active;
    }
}
```

Một biểu thức SpEL tĩnh có thể mô tả điều kiện:

```java
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

KeyValueQuery<String> query =
        new KeyValueQuery<>("email == 'an@example.com'");

Iterable<Customer> result = operations.find(query, Customer.class);
```

Trong ví dụ, chuỗi `email == 'an@example.com'` là query text. Query engine phân tích cú pháp và đánh giá biểu thức trên property của từng value theo cơ chế của adapter. Tên property, toán tử so sánh và cấu trúc biểu thức đều là một phần của câu truy vấn.

Hãy phân biệt hai loại nội dung:

| Nội dung | Ví dụ | Mức độ tin cậy cần có |
| --- | --- | --- |
| Cấu trúc biểu thức | `email == '...'`, `age >= ...`, `active == true` | Phải do ứng dụng kiểm soát hoặc được tạo từ cấu trúc đã allowlist |
| Giá trị cần tìm | Email, tuổi, trạng thái do request cung cấp | Có thể không đáng tin cậy; phải được truyền như dữ liệu và được kiểm tra theo nghiệp vụ |

Không xem toàn bộ chuỗi request là một giá trị vô hại khi nó được ghép vào một ngôn ngữ biểu thức.

## 2. Rủi ro khi nối chuỗi input vào SpEL

Một cách viết dễ mắc lỗi là tạo query text bằng phép nối chuỗi:

```java
public Iterable<Customer> findByEmail(String email) {
    String expression = "email == '" + email + "'";
    KeyValueQuery<String> query = new KeyValueQuery<>(expression);
    return operations.find(query, Customer.class);
}
```

Đoạn mã trên giả định `email` luôn chỉ chứa ký tự dữ liệu bình thường. Nhưng input có thể chứa dấu nháy, toán tử hoặc một phần cú pháp SpEL. Khi được ghép vào query text, những ký tự đó có thể kết thúc literal và thay đổi điều kiện.

Ví dụ, một giá trị có chứa nội dung giống toán tử logic có thể biến biểu thức dự kiến:

```text
email == '<giá trị người dùng>'
```

thành một biểu thức có thêm nhánh điều kiện. Kết quả có thể trả về nhiều entity hơn dự kiến hoặc làm truy vấn thất bại. Mức độ ảnh hưởng phụ thuộc biểu thức, query engine và evaluation context mà adapter sử dụng.

Đây là lỗi phân tách giữa dữ liệu và cú pháp. Vấn đề không được giải quyết chỉ bằng cách kiểm tra input có phải email hợp lệ hay không nếu ứng dụng vẫn đưa input đó trực tiếp vào chuỗi biểu thức. Validation giúp bảo đảm quy tắc nghiệp vụ; nó không thay thế cơ chế truyền giá trị an toàn.

## 3. Ưu tiên derived query của repository

Với các điều kiện tìm kiếm phổ biến, hãy khai báo phương thức repository để Spring Data xử lý tham số như giá trị truy vấn:

```java
import java.util.List;
import org.springframework.data.repository.CrudRepository;

public interface CustomerRepository
        extends CrudRepository<Customer, String> {

    List<Customer> findByEmail(String email);

    List<Customer> findByEmailAndActive(String email, boolean active);

    List<Customer> findByAgeGreaterThanEqual(int minimumAge);
}
```

Service gọi repository bằng giá trị nhận từ request:

```java
public List<Customer> searchByEmail(String email) {
    validateEmail(email);
    return customerRepository.findByEmail(email);
}
```

Ở đây, `email` được truyền như tham số của phương thức repository. Ứng dụng không chèn nội dung của nó vào query text. Query creator phân tích tên phương thức và xây dựng điều kiện dựa trên metadata entity cùng các đối số.

Derived query phù hợp với các điều kiện đã biết trước như `findByEmail`, `findByEmailAndActive` hoặc `findByAgeGreaterThanEqual`. Cách này giúp cấu trúc truy vấn nằm trong mã nguồn, dễ review và ít rủi ro hơn việc nhận một chuỗi biểu thức từ client.

Khả năng hỗ trợ keyword và cách thực thi còn phụ thuộc query creator, query engine và adapter. Hãy kiểm tra các phương thức cần dùng trên phiên bản Spring Data KeyValue đang cấu hình.

## 4. Giữ query text tĩnh khi dùng KeyValueQuery

Có những trường hợp ứng dụng cần dùng `KeyValueQuery` trực tiếp. Khi đó, hãy giữ biểu thức là hằng số hoặc được tạo hoàn toàn từ cấu trúc mà ứng dụng kiểm soát:

```java
private static final String ACTIVE_CUSTOMERS_EXPRESSION = "active == true";

public Iterable<Customer> findActiveCustomers() {
    KeyValueQuery<String> query =
            new KeyValueQuery<>(ACTIVE_CUSTOMERS_EXPRESSION);

    return operations.find(query, Customer.class);
}
```

Ví dụ này không đưa input bên ngoài vào biểu thức. Điều kiện `active == true` được định nghĩa trong code và không thay đổi theo request.

Nếu cần lọc theo một giá trị do người dùng cung cấp, ưu tiên derived query có tham số. Nếu backend hoặc query engine có API bind biến an toàn, chỉ sử dụng khi tài liệu của đúng phiên bản xác nhận rõ cơ chế đó. Không giả định `KeyValueQuery` hỗ trợ placeholder kiểu SQL như `?` hoặc `:email` nếu API đang dùng không cung cấp hợp đồng tương ứng.

## 5. Không nhận biểu thức SpEL tùy ý từ client

Không thiết kế endpoint nhận nguyên chuỗi expression rồi chuyển thẳng vào `KeyValueQuery`:

```java
// Không nên: queryText đến trực tiếp từ HTTP request.
public Iterable<Customer> search(String queryText) {
    return operations.find(new KeyValueQuery<>(queryText), Customer.class);
}
```

Khi làm như vậy, client có thể kiểm soát cấu trúc truy vấn, property path và toán tử. Điều này có thể vượt quá quyền tìm kiếm mà endpoint dự kiến cung cấp. Expression language có khả năng diễn đạt logic; phạm vi biểu thức được phép còn tùy evaluation context mà ứng dụng và adapter cấu hình.

Thay vào đó, hãy định nghĩa một DTO tìm kiếm có các trường được phép:

```java
public record CustomerSearchRequest(
        String email,
        Boolean active,
        Integer minimumAge) {
}
```

Sau đó, service kiểm tra từng trường và chọn một truy vấn đã được khai báo trước. Ví dụ:

```java
public List<Customer> search(CustomerSearchRequest request) {
    if (request.email() != null && request.active() != null) {
        return repository.findByEmailAndActive(
                request.email(), request.active());
    }

    if (request.email() != null) {
        return repository.findByEmail(request.email());
    }

    if (request.minimumAge() != null) {
        return repository.findByAgeGreaterThanEqual(request.minimumAge());
    }

    return List.of();
}
```

Đây là ví dụ minh họa một tập hợp điều kiện hữu hạn. Nếu nghiệp vụ cần kết hợp nhiều bộ lọc tùy chọn, hãy thiết kế API tìm kiếm có cấu trúc và kiểm soát số tổ hợp được hỗ trợ thay vì cho client gửi mã biểu thức.

## 6. Allowlist tên property, toán tử và sort

Giá trị dữ liệu và tên property là hai loại input khác nhau. Derived query có thể nhận giá trị như tham số, nhưng tên property, toán tử và hướng sắp xếp phải được ứng dụng chọn từ danh sách cho phép.

Ví dụ, nếu client gửi tên trường để sắp xếp, không truyền trực tiếp chuỗi đó vào `Sort.by` hoặc một biểu thức động. Chuyển giá trị bên ngoài sang một tập lựa chọn cố định:

```java
public enum CustomerSortField {
    EMAIL,
    AGE,
    FULL_NAME
}

public String resolveSortProperty(CustomerSortField field) {
    return switch (field) {
        case EMAIL -> "email";
        case AGE -> "age";
        case FULL_NAME -> "fullName";
    };
}
```

Hướng sắp xếp cũng cần được giới hạn thành `ASC` hoặc `DESC`. Không nhận một biểu thức sort tùy ý từ request. Nếu dùng `Sort`, hãy tạo đối tượng từ property đã allowlist và direction đã kiểm tra.

Nguyên tắc này cũng áp dụng cho các bộ lọc động: client có thể chọn một field trong tập field cho phép và gửi value; ứng dụng quyết định cách diễn giải field cùng toán tử. Không để client tự định nghĩa cú pháp truy vấn.

## 7. Validation vẫn cần thiết

Sau khi tách cấu trúc query khỏi giá trị input, vẫn cần validation theo nghiệp vụ:

- Email cần đúng định dạng và có giới hạn độ dài.
- Chuỗi tìm kiếm cần giới hạn độ dài để tránh request quá lớn.
- Tuổi hoặc khoảng số cần nằm trong miền hợp lệ.
- Enum chỉ nhận các giá trị được khai báo.
- Giá trị null, rỗng và khoảng trắng cần có chính sách rõ ràng.
- Danh sách ID hoặc filter cần giới hạn số phần tử.

Ví dụ kiểm tra đơn giản ở service:

```java
private void validateEmail(String email) {
    if (email == null || email.isBlank()) {
        throw new IllegalArgumentException("Email is required");
    }

    if (email.length() > 254 || !email.contains("@")) {
        throw new IllegalArgumentException("Email is invalid");
    }
}
```

Đoạn kiểm tra này chỉ là ví dụ rút gọn, không thay thế validator email đầy đủ nếu ứng dụng cần xác thực định dạng chặt chẽ. Quan trọng là validation được thực hiện trước khi truy vấn và giá trị vẫn được truyền qua tham số repository, không ghép vào expression.

## 8. Vì sao tự escape chuỗi thường không phải giải pháp tốt?

Một cách xử lý thường gặp là thay dấu nháy hoặc ký tự đặc biệt trước khi ghép input vào expression. Cách này dễ sai vì:

- Quy tắc escape phụ thuộc cú pháp và loại literal của SpEL.
- Một biểu thức có thể chứa nhiều loại literal, toán tử hoặc đường dẫn property.
- Chỉ escape một vài ký tự không bảo đảm phần còn lại không thể thay đổi cấu trúc expression.
- Việc tự xây dựng bộ escape mới có thể bỏ sót trường hợp biên hoặc khác biệt giữa phiên bản parser.

Nếu API truy vấn không cung cấp cơ chế bind value an toàn, đừng tự tạo một bộ escape tổng quát để biến chuỗi bên ngoài thành SpEL. Hãy chuyển sang derived query, một API truy vấn có tham số được hỗ trợ, hoặc tự lọc dữ liệu bằng code trong phạm vi nhỏ và có giới hạn.

## 9. Lọc trong service khi không có query phù hợp

Với Map adapter và tập dữ liệu nhỏ, đôi khi có thể đọc các entity rồi lọc bằng Java:

```java
import java.util.stream.StreamSupport;

public List<Customer> findAtLeastAge(int minimumAge) {
    return StreamSupport.stream(repository.findAll().spliterator(), false)
            .filter(customer -> customer.getAge() >= minimumAge)
            .toList();
}
```

Ví dụ sử dụng property `age` của entity ở phần đầu và repository trả về toàn bộ entity qua `findAll()`. Cách này không tạo expression từ input, nhưng đọc toàn bộ dữ liệu rồi lọc trong heap. Chỉ dùng khi số lượng entity nhỏ, có giới hạn và chi phí đã được chấp nhận.

Với dữ liệu lớn, không nên dùng `findAll()` như một cách né query an toàn. Hãy chọn adapter/backend có API truy vấn tham số phù hợp, thiết kế query method được hỗ trợ hoặc xây dựng query engine có cơ chế truyền giá trị rõ ràng.

## 10. Phân biệt dữ liệu lưu trong store với cấu trúc truy vấn

Giá trị được lưu trong entity cũng có thể đến từ nguồn không đáng tin cậy. Khi query engine đánh giá biểu thức trên value, property được đọc theo cơ chế mapping/property access của adapter. Vì vậy:

- Không đưa dữ liệu lưu trong entity trở thành một phần của query text.
- Không tạo expression bằng cách nối các field lấy từ database hoặc message queue.
- Không cho phép property getter có tác dụng phụ hoặc thực thi logic nhạy cảm chỉ vì truy vấn có thể đọc property đó.
- Chỉ cho query engine tiếp cận mô hình đối tượng cần thiết cho việc lọc.

Đối với ứng dụng có evaluation context tùy chỉnh, cần xem xét các chức năng được phép trong context đó. Không mở rộng context để expose bean hoặc khả năng truy cập không cần thiết cho một truy vấn dữ liệu thông thường.

## 11. Xử lý lỗi truy vấn

Expression sai cú pháp, property không tồn tại hoặc kiểu dữ liệu không tương thích có thể làm query engine báo lỗi khi phân tích hoặc đánh giá truy vấn. Ứng dụng nên:

1. Xây dựng và kiểm tra biểu thức tĩnh trong code review hoặc test.
2. Chỉ cho phép tổ hợp property/toán tử đã được xác định.
3. Validate input trước khi gọi repository/template.
4. Ghi log lỗi với thông tin đủ chẩn đoán nhưng không log bí mật hoặc toàn bộ payload nhạy cảm.
5. Trả lỗi đầu vào có thông điệp phù hợp, không trả stack trace hay chi tiết evaluation context cho client.

Nếu query text được tạo từ cấu hình nội bộ, cần kiểm tra cấu hình đó khi ứng dụng khởi động hoặc trong test. Cấu hình nội bộ cũng có thể sai hoặc bị sửa nhầm; không nên coi mọi chuỗi đọc từ file cấu hình là hợp lệ mặc định.

## 12. Kiểm thử để xác nhận input được xử lý như dữ liệu

Kiểm thử nên xác nhận cả kết quả đúng và khả năng chống thay đổi cú pháp ngoài ý muốn:

| Trường hợp | Kỳ vọng |
| --- | --- |
| Email hợp lệ thông thường | Chỉ trả entity khớp email đó |
| Email có dấu nháy hoặc ký tự đặc biệt | Bị validation từ chối hoặc được truyền như literal value; không làm thay đổi cấu trúc truy vấn |
| Chuỗi chứa từ khóa logic như `or` | Được xử lý như dữ liệu, không trở thành toán tử của expression |
| Chuỗi rỗng hoặc quá dài | Bị xử lý theo quy tắc validation |
| Sort field không nằm trong allowlist | Bị từ chối trước khi tạo `Sort` hoặc query |
| Property path không tồn tại trong code | Được phát hiện qua test hoặc kiểm tra khởi tạo, không để client điều khiển |
| Expression tĩnh sai cú pháp | Test phát hiện trước khi triển khai |

Ví dụ test cho derived query:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class CustomerSearchTest {

    @Autowired
    private CustomerRepository customers;

    @Test
    void treatsEmailAsAValue() {
        customers.save(new Customer(
                "customer-1", "an@example.com", 25, true));
        customers.save(new Customer(
                "customer-2", "binh@example.com", 30, true));

        List<Customer> result = customers.findByEmail("an@example.com");

        assertThat(result).extracting(Customer::getId)
                .containsExactly("customer-1");
    }
}
```

Ví dụ giả định entity và repository có constructor/property tương ứng, đồng thời test context đã bật Map repositories. Bổ sung test với chuỗi chứa ký tự đặc biệt và kiểm tra service không tạo query text bằng cách ghép chuỗi. Mỗi test nên dùng ID riêng và cô lập store để kết quả không phụ thuộc thứ tự chạy.

## 13. Checklist thiết kế truy vấn an toàn

- [ ] Query text là hằng số hoặc được tạo từ cấu trúc do ứng dụng kiểm soát.
- [ ] Không ghép trực tiếp HTTP input, message hoặc dữ liệu lưu trữ vào SpEL.
- [ ] Ưu tiên derived query cho các điều kiện tìm kiếm thông thường.
- [ ] Chỉ dùng placeholder/bind variables khi API của phiên bản xác nhận hỗ trợ.
- [ ] Property, operator và sort direction được allowlist.
- [ ] Giá trị đầu vào được validate theo nghiệp vụ và giới hạn kích thước.
- [ ] Không nhận raw expression tùy ý từ client.
- [ ] Evaluation context chỉ expose chức năng cần thiết.
- [ ] Có test cho ký tự đặc biệt, toán tử logic, dữ liệu rỗng và sort field lạ.
- [ ] Không trả lỗi parser hoặc evaluation chi tiết cho client.

## Kết luận

Biểu thức SpEL dùng trong truy vấn Spring Data KeyValue là query text có cú pháp. Khi nối dữ liệu đầu vào trực tiếp vào chuỗi đó, người dùng có thể làm thay đổi cấu trúc điều kiện thay vì chỉ cung cấp một giá trị tìm kiếm. Hãy giữ biểu thức do ứng dụng kiểm soát, dùng derived query để truyền giá trị qua tham số, allowlist property và toán tử, đồng thời validate dữ liệu theo quy tắc nghiệp vụ.

Nếu cần truy vấn động, hãy biểu diễn yêu cầu bằng DTO hoặc cấu trúc filter có giới hạn rồi chuyển nó thành các truy vấn đã được kiểm soát. Chỉ sử dụng cơ chế bind giá trị nếu API của adapter/query engine đang dùng xác nhận hỗ trợ. Không nhận raw SpEL từ client và không dựa vào một bộ escape tự viết để biến input không tin cậy thành expression an toàn.

## Tài liệu tham khảo

- [Spring Data KeyValue — Template API](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/template.html)
- [Spring Data KeyValue — Repository support](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/repositories.html)
- [Spring Framework — Spring Expression Language](https://docs.spring.io/spring-framework/reference/core/expressions.html)
