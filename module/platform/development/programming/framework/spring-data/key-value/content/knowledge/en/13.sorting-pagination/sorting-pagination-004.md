# Truy cập thuộc tính khi so sánh và xử lý giá trị null

Khi sắp xếp kết quả trong Spring Data KeyValue, `Sort` mô tả thứ tự theo tên property của entity. Query engine phải truy cập được property đó để lấy giá trị và so sánh giữa các đối tượng. Nếu property không tồn tại, không truy cập được, có kiểu dữ liệu không tương thích hoặc chứa `null`, kết quả sắp xếp có thể khác với điều bạn mong đợi.

Spring Data cung cấp `Sort.Order` với các lựa chọn xử lý null như `nullsFirst()` và `nullsLast()`. Đây là chỉ dẫn về thứ tự null; adapter hoặc query engine quyết định cách thực thi và mức độ hỗ trợ. Vì vậy, cần phân biệt giá trị của property cuối cùng là null với trường hợp object trung gian trong một property path lồng nhau đã null, đồng thời kiểm thử trên adapter thực tế.

## 1. Sort truy cập property của entity

Giả sử entity `Person` có các property `firstname`, `lastname` và `age`:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("people")
public class Person {

    @Id
    private String id;

    private String firstname;
    private String lastname;
    private Integer age;

    public String getId() { return id; }
    public String getFirstname() { return firstname; }
    public String getLastname() { return lastname; }
    public Integer getAge() { return age; }

    // Constructor và setter được lược bỏ.
}
```

Để sắp xếp theo họ tăng dần, có thể tạo `Sort` như sau:

```java
import org.springframework.data.domain.Sort;

Sort sort = Sort.by(Sort.Order.asc("lastname"));
```

Khi dùng với `KeyValueTemplate`, truyền sort vào `KeyValueQuery`:

```java
import java.util.List;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

KeyValueQuery<String> query = new KeyValueQuery<>("age >= 18");
query.setSort(Sort.by(Sort.Order.asc("lastname")));

List<Person> people = template.find(query, Person.class);
```

Tên `lastname` là tên property của entity. Nó không phải tên getter `getLastname()`, cũng không nhất thiết là tên cột hoặc tên field vật lý của backend. Hãy dùng tên property theo mô hình Java và mapping của Spring Data.

## 2. Property được truy cập như thế nào?

Để sắp xếp theo một property, query engine cần lấy được giá trị property trên từng entity. Trong mô hình JavaBean thông thường, property được thể hiện qua getter/setter:

```java
public String getLastname() {
    return lastname;
}
```

Khi dùng property access, `Sort.Order.asc("lastname")` yêu cầu đọc property `lastname`. Không truyền tên phương thức `getLastname`, vì đó là tên accessor chứ không phải tên property.

Một số nguyên tắc cần kiểm tra:

- Tên property phải đúng với entity, bao gồm chữ hoa/chữ thường.
- Property phải có thể được truy cập theo cơ chế mapping/property accessor mà query engine sử dụng.
- Giá trị cần so sánh phải có kiểu phù hợp với thứ tự sắp xếp.
- Không nhầm tên property Java với tên cột hoặc key vật lý do backend sử dụng.
- Nếu entity dùng accessor tùy chỉnh hoặc mapping đặc biệt, cần kiểm thử việc đọc property qua query engine.

Ví dụ, nếu entity khai báo `private Integer age`, hãy sort theo `"age"`; không dùng `"getAge"`. Nếu property thực tế tên `createdAt`, dùng `"createdAt"` thay vì tên cột database được ánh xạ ở backend khác.

## 3. Sắp xếp tăng dần và giảm dần

`Sort.Order.asc(property)` biểu diễn thứ tự tăng dần; `Sort.Order.desc(property)` biểu diễn thứ tự giảm dần.

```java
Sort oldestFirst = Sort.by(Sort.Order.asc("age"));
Sort youngestFirst = Sort.by(Sort.Order.desc("age"));
```

Có thể sắp xếp theo nhiều property. Property sau được dùng khi các giá trị ở property trước bằng nhau:

```java
Sort sort = Sort.by(
        Sort.Order.asc("lastname"),
        Sort.Order.asc("firstname"),
        Sort.Order.asc("id")
);
```

Trong ví dụ này, kết quả được xếp theo họ, sau đó theo tên, cuối cùng theo ID. Thêm một tiêu chí phân xử như ID giúp thứ tự ổn định hơn khi nhiều entity có cùng họ và tên. Điều này đặc biệt hữu ích khi kết quả được chia thành nhiều trang: nếu thứ tự không xác định giữa các bản ghi bằng nhau, một entity có thể xuất hiện ở trang khác sau những lần truy vấn kế tiếp.

Không nên giả định thứ tự tự nhiên của Map hoặc backend luôn ổn định. Nếu thứ tự là một phần của yêu cầu nghiệp vụ, hãy khai báo `Sort` tường minh.

## 4. Sắp xếp theo property lồng nhau

Entity có thể chứa object lồng nhau, ví dụ `Person` có một `Address`:

```java
public class Address {

    private String city;
    private String country;

    public String getCity() { return city; }
    public String getCountry() { return country; }
}
```

Nếu query engine hỗ trợ truy cập property path lồng nhau, có thể mô tả đường dẫn như `address.city`:

```java
Sort sort = Sort.by(
        Sort.Order.asc("address.city"),
        Sort.Order.asc("id")
);
```

Đường dẫn này yêu cầu query engine lấy `address` trước rồi đọc `city`. Khả năng hỗ trợ nested property path và cú pháp chính xác phụ thuộc property accessor/query engine của adapter đang sử dụng. Hãy xác minh bằng test; không suy ra rằng mọi backend có thể sort theo mọi đường dẫn lồng nhau chỉ vì `Sort` nhận một chuỗi property.

Nếu nested sort không được hỗ trợ hoặc gây chi phí lớn, có thể cân nhắc một property dẫn xuất như `addressCity` trong read model. Khi đó, ứng dụng phải cập nhật property dẫn xuất mỗi khi địa chỉ thay đổi để tránh dữ liệu sắp xếp bị cũ.

## 5. Giá trị null trong property được sắp xếp

Một property có thể null. Ví dụ, một số người chưa khai báo nickname:

```java
private String nickname;
```

Khi sort theo `nickname`, ứng dụng cần xác định null nên xuất hiện trước hay sau các giá trị khác. `Sort.Order` cung cấp các phương thức:

```java
Sort.Order nullFirst = Sort.Order.asc("nickname").nullsFirst();
Sort.Order nullLast = Sort.Order.asc("nickname").nullsLast();
Sort.Order nativeNullOrder = Sort.Order.asc("nickname").nullsNative();
```

Ý nghĩa:

| Cấu hình | Ý định |
|---|---|
| `nullsFirst()` | Yêu cầu giá trị null đứng trước các giá trị khác. |
| `nullsLast()` | Yêu cầu giá trị null đứng sau các giá trị khác. |
| `nullsNative()` | Để cách xử lý null theo mặc định của datastore/query engine. |

Spring Data biểu diễn lựa chọn này qua `Sort.NullHandling`. Đây là chỉ dẫn cho datastore, không phải lời bảo đảm rằng mọi adapter đều thực thi giống nhau. Một query engine có thể tôn trọng chỉ dẫn, một engine khác có thể dùng thứ tự mặc định hoặc không hỗ trợ đầy đủ.

### 5.1. Kết hợp null handling với nhiều tiêu chí sort

Ví dụ đưa người chưa có nickname xuống cuối danh sách, sau đó sắp xếp theo họ và ID:

```java
Sort sort = Sort.by(
        Sort.Order.asc("nickname").nullsLast(),
        Sort.Order.asc("lastname"),
        Sort.Order.asc("id")
);
```

Đọc thứ tự từ trái sang phải: trước hết so sánh nickname và áp dụng chỉ dẫn null; nếu hai nickname tương đương theo comparator, tiếp tục so sánh họ; nếu vẫn bằng nhau, dùng ID làm tiêu chí cuối.

Nếu adapter không hỗ trợ null ordering như mong muốn, cần kiểm tra kết quả và chọn chiến lược khác, chẳng hạn chuẩn hóa null thành một giá trị thay thế phù hợp với miền hoặc sắp xếp ở tầng ứng dụng trên tập kết quả đã được giới hạn.

## 6. Null ở property cuối khác null ở object trung gian

Đây là hai tình huống khác nhau:

**Property cuối null:** object `Person` tồn tại, object `address` tồn tại, nhưng `address.city == null`.

**Object trung gian null:** `Person.address == null`, nên query engine không có object để tiếp tục đọc `city`.

Ví dụ dữ liệu:

| Person | address | city |
|---|---|---|
| P1 | Address object | `Hanoi` |
| P2 | Address object | `null` |
| P3 | `null` | không áp dụng |

Khi sort theo `address.city`, P2 có property cuối null. P3 có object trung gian null. `nullsFirst()` hoặc `nullsLast()` mô tả cách xử lý giá trị sort null; nó không tự bảo đảm rằng việc truy cập `address.city` sẽ an toàn khi `address` là null.

Tùy cách property accessor và query engine đánh giá path, nested access qua object null có thể trả về null hoặc phát sinh lỗi evaluation. Không giả định hành vi giống nhau giữa các adapter. Hãy tạo test riêng cho cả P2 và P3.

Các hướng xử lý khi object trung gian có thể null:

- Khởi tạo object con rỗng nếu mô hình miền cho phép và điều đó có ý nghĩa đúng.
- Chuẩn hóa dữ liệu trước khi lưu để đảm bảo invariant của object graph.
- Dùng property dẫn xuất có giá trị đã được tính an toàn.
- Nếu query engine hỗ trợ, sử dụng accessor hoặc query riêng có xử lý null tường minh.
- Nếu không thể xử lý ở datastore, tách truy vấn và xử lý có kiểm soát ở tầng ứng dụng với tập dữ liệu giới hạn.

Không nên tạo object Address giả chỉ để tránh lỗi sort nếu điều đó làm thay đổi ý nghĩa nghiệp vụ của “không có địa chỉ”.

## 7. Null, chuỗi rỗng và giá trị mặc định

Null không giống chuỗi rỗng, số 0 hoặc giá trị boolean `false`:

```java
person.setNickname(null); // chưa có giá trị
person.setNickname("");   // chuỗi rỗng
person.setAge(0);         // số 0, nếu dùng kiểu primitive hoặc giá trị tương ứng
```

Khi sắp xếp, chuỗi rỗng vẫn là một chuỗi có thể so sánh; nó không tự động được xử lý như null. Nếu nghiệp vụ muốn gom các trạng thái “không có nickname”, hãy chuẩn hóa chúng theo quy tắc rõ ràng trước khi lưu hoặc dùng một property dẫn xuất.

Với kiểu primitive như `int` hoặc `boolean`, property không thể mang null. Nếu cần phân biệt “chưa biết” với `0` hoặc `false`, dùng wrapper `Integer`/`Boolean` hoặc một kiểu biểu diễn trạng thái phù hợp.

## 8. Giá trị được so sánh phải có kiểu tương thích

Sort dựa trên giá trị mà property accessor trả về. Nếu cùng một property có dữ liệu không nhất quán về kiểu, comparator có thể không so sánh được hoặc cho kết quả không như dự kiến.

Ví dụ, lưu tuổi khi thì dưới dạng `Integer`, khi thì dưới dạng `String` có thể làm việc sắp xếp không còn nhất quán. Chuỗi `"100"` và `"20"` được so sánh theo quy tắc chuỗi, không phải theo giá trị số. Hãy giữ kiểu property thống nhất và chuyển đổi dữ liệu đầu vào trước khi lưu.

Với String, thứ tự mặc định thường dựa trên cách comparator so sánh chuỗi; nó không tự động tương đương thứ tự ngôn ngữ theo locale, cũng không mặc định bỏ qua chữ hoa/thường. Nếu nghiệp vụ cần collation, case-insensitive hoặc chuẩn hóa Unicode, hãy xác định quy tắc và dùng backend/comparator hỗ trợ, hoặc lưu thêm khóa sắp xếp đã chuẩn hóa.

## 9. Sort khi phân trang

Khi kết quả được chia thành nhiều trang, sort cần tạo thứ tự đủ xác định để tránh các bản ghi bằng nhau đổi vị trí giữa các lần truy vấn. Ví dụ:

```java
Sort sort = Sort.by(
        Sort.Order.asc("lastname").nullsLast(),
        Sort.Order.asc("id")
);
```

ID được thêm làm tiêu chí cuối để phân biệt những người có cùng họ. Nếu chỉ sort theo `lastname`, nhiều entity có cùng giá trị có thể không có thứ tự tương đối ổn định.

API phân trang và cách kết hợp `Pageable` với sort phụ thuộc repository/adapter đang sử dụng. Hãy xác minh adapter có hỗ trợ paging ở backend hay phải cắt tập kết quả ở tầng ứng dụng. Dù phân trang được thực hiện ở đâu, thứ tự sort cần nhất quán và property sort phải truy cập được.

Offset pagination cũng có thể thay đổi kết quả giữa các trang khi dữ liệu được thêm/xóa trong lúc người dùng đang duyệt. Sort ổn định giúp xác định thứ tự trong một snapshot dữ liệu, nhưng không tự cung cấp snapshot isolation hay cursor pagination.

## 10. Ví dụ tổng hợp với KeyValueTemplate

Ví dụ sau sắp xếp người trưởng thành theo nickname, đưa null xuống cuối và dùng ID để phân xử:

```java
import java.util.List;

import org.springframework.data.domain.Sort;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

public class PersonDirectory {

    private final KeyValueTemplate template;

    public PersonDirectory(KeyValueTemplate template) {
        this.template = template;
    }

    public List<Person> findAdultsSorted() {
        KeyValueQuery<String> query = new KeyValueQuery<>("age >= 18");
        query.setSort(Sort.by(
                Sort.Order.asc("nickname").nullsLast(),
                Sort.Order.asc("id")
        ));

        return template.find(query, Person.class);
    }
}
```

Đây là ví dụ cấu hình sort ở mức `KeyValueQuery`. Kết quả null ordering và property access cần được xác minh với query engine/adapter thực tế. Nếu adapter không hỗ trợ nested property hoặc null ordering theo mong đợi, hãy chọn chiến lược khác thay vì dựa vào kết quả ngầm.

## 11. Kiểm thử property access và null ordering

Tạo dữ liệu kiểm thử có nhiều trường hợp:

| ID | nickname | address | city |
|---|---|---|---|
| `p-1` | `"Zed"` | Address | `Hanoi` |
| `p-2` | `null` | Address | `HCMC` |
| `p-3` | `"Amy"` | Address | `null` |
| `p-4` | `"Amy"` | `null` | không áp dụng |
| `p-5` | `"Amy"` | Address | `Danang` |

Kiểm tra lần lượt:

1. Sort theo `nickname` tăng dần và quan sát vị trí null với mặc định của adapter.
2. Sort theo `nickname` với `nullsFirst()`.
3. Sort theo `nickname` với `nullsLast()`.
4. Sort theo `address.city` khi object Address có tồn tại.
5. Sort theo `address.city` khi city null.
6. Sort theo `address.city` khi address null và ghi nhận hành vi thực tế.
7. Thêm `id` làm tiêu chí phụ và chạy lại nhiều lần để kiểm tra thứ tự giữa các bản ghi có cùng nickname.
8. Lặp lại với backend khác nếu ứng dụng hỗ trợ nhiều adapter.

Không chỉ kiểm tra danh sách có đúng số phần tử; hãy xác nhận thứ tự ID thực tế và kiểm tra exception nếu property path không truy cập được.

## 12. Những lỗi thường gặp

| Lỗi | Nguyên nhân | Cách xử lý |
|---|---|---|
| Dùng `getLastname` trong Sort | Truyền tên getter thay vì property | Dùng `lastname`. |
| Property không truy cập được | Tên sai hoặc accessor/mapping không phù hợp | Kiểm tra property và getter theo entity. |
| Nested sort lỗi khi address null | Object trung gian không tồn tại | Test riêng và chuẩn hóa hoặc xử lý null tường minh. |
| Null xuất hiện sai vị trí mong đợi | Adapter không tôn trọng `NullHandling` hoặc dùng mặc định khác | Kiểm thử `nullsFirst`/`nullsLast` trên adapter thật. |
| Sort theo chuỗi số cho thứ tự sai | Giá trị được so sánh như String thay vì số | Dùng kiểu số thống nhất. |
| Trang kết quả thay đổi thứ tự giữa các lần gọi | Sort thiếu tiêu chí phân xử hoặc dữ liệu thay đổi | Thêm ID làm tiêu chí cuối và đánh giá yêu cầu snapshot. |
| Dựa vào thứ tự mặc định của Map | Thứ tự không phải hợp đồng nghiệp vụ | Khai báo Sort tường minh. |

## 13. Bài tập và checklist

**Bài 1 — Property đơn:** sort Person theo `lastname` tăng dần và `age` giảm dần. Xác nhận tên property dùng trong `Sort`.

**Bài 2 — Null ordering:** lưu các Person có nickname null và không null; so sánh `nullsFirst()`, `nullsLast()` và `nullsNative()`.

**Bài 3 — Nested property:** sort theo `address.city`; kiểm tra riêng trường hợp address tồn tại với city null và address null.

**Bài 4 — Thứ tự ổn định:** tạo nhiều Person có cùng lastname, thêm ID làm tiêu chí cuối và quan sát kết quả qua nhiều lần truy vấn.

**Bài 5 — Kiểu dữ liệu:** thử sắp xếp một property có dữ liệu không nhất quán kiểu số và chuỗi; giải thích vì sao cần chuẩn hóa kiểu.

**Bài 6 — Phân trang:** kết hợp sort xác định với cơ chế paging mà adapter hỗ trợ; thêm/xóa dữ liệu giữa các lần lấy trang và ghi nhận giới hạn của offset pagination.

- [ ] Tôi dùng tên property thay vì tên getter trong `Sort`.
- [ ] Tôi biết query engine cần truy cập property để so sánh.
- [ ] Tôi khai báo được thứ tự tăng/giảm và nhiều tiêu chí sort.
- [ ] Tôi hiểu `nullsFirst`, `nullsLast` và `nullsNative` là chỉ dẫn cần adapter hỗ trợ.
- [ ] Tôi phân biệt property cuối null với object trung gian null.
- [ ] Tôi giữ kiểu dữ liệu nhất quán cho property được sort.
- [ ] Tôi thêm ID hoặc khóa duy nhất làm tiêu chí phân xử khi cần thứ tự ổn định.
- [ ] Tôi kiểm thử sort và null ordering trên adapter thực tế.

Khi sắp xếp dữ liệu, hãy xác định property nào được đọc, giá trị đó có thể null ở cấp nào và adapter thực thi thứ tự ra sao. `Sort.Order` giúp biểu đạt ý định về thứ tự và null handling, còn query engine/backend chịu trách nhiệm thực hiện. Kiểm thử property đơn, nested path, null và tie-breaker sẽ giúp kết quả nhất quán hơn, nhất là khi kết hợp phân trang.
