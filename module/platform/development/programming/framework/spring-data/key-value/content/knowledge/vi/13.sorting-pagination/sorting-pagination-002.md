# Lựa chọn chiều tăng, giảm và khóa phụ để ổn định thứ tự

Trong `SPRING_DATA_KEY_VALUE`, ta làm việc với entity, keyspace, `KeyValueTemplate` và repository để lưu trữ dữ liệu dạng khóa–giá trị, bao gồm cả adapter Map trong bộ nhớ. Khi một truy vấn trả về nhiều entity, ứng dụng cần xác định thứ tự hiển thị và thứ tự phân trang. Sắp xếp theo một thuộc tính như giá hoặc tên thường chưa đủ: nhiều entity có thể có cùng giá trị. Nếu không có tiêu chí phụ, thứ tự giữa các entity bằng nhau có thể thay đổi theo cách adapter duyệt dữ liệu. Khi kết quả được chia thành nhiều trang, điều này có thể làm một entity xuất hiện ở nhiều trang hoặc bị bỏ sót.

Trong Spring Data KeyValue, có thể mô tả thứ tự bằng `Sort`, `Pageable` hoặc phần `OrderBy` trong tên phương thức repository khi query method và adapter hỗ trợ. Một thứ tự ổn định cần đủ tiêu chí để phân biệt mọi entity trong tập kết quả. Thông thường, ta chọn thuộc tính nghiệp vụ làm tiêu chí chính và ID duy nhất trong keyspace làm khóa phụ.

## 1. Thứ tự tăng dần và giảm dần

Spring Data biểu diễn chiều sắp xếp bằng `Sort.Order`:

- `Sort.Order.asc("price")`: giá tăng dần.
- `Sort.Order.desc("price")`: giá giảm dần.
- `Sort.Order.asc("name")`: tên tăng dần theo comparator của store.

Tên property trong `Sort` là tên property Java của entity, không phải tên keyspace hay tên cột của một cơ sở dữ liệu quan hệ.

Ví dụ repository dùng `KeyValueRepository`:

```java
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface ProductRepository
        extends KeyValueRepository<Product, String> {
}
```

`KeyValueRepository` cung cấp hợp đồng repository cho entity key-value và kế thừa khả năng sắp xếp/phân trang của Spring Data. Có thể yêu cầu kết quả theo giá tăng dần:

```java
import org.springframework.data.domain.Sort;

Iterable<Product> products = repository.findAll(
        Sort.by(Sort.Order.asc("price"))
);
```

Hoặc theo giá giảm dần:

```java
Iterable<Product> products = repository.findAll(
        Sort.by(Sort.Order.desc("price"))
);
```

Hai ví dụ trên chỉ quy định thứ tự theo `price`. Nếu nhiều sản phẩm có cùng giá, vị trí tương đối của chúng chưa được xác định bởi tiêu chí sắp xếp này.

## 2. Vì sao cần khóa phụ?

Giả sử có các sản phẩm sau:

| ID | Tên | Giá |
|---|---|---:|
| `p-103` | Keyboard | 890.000 |
| `p-101` | Mouse | 350.000 |
| `p-102` | Webcam | 890.000 |
| `p-104` | Stand | 350.000 |

Nếu chỉ sắp theo giá tăng dần, hai sản phẩm giá `350.000` ngang thứ tự với nhau; hai sản phẩm giá `890.000` cũng vậy. Adapter có thể trả về các phần tử bằng nhau theo thứ tự khác nhau giữa các lần truy vấn hoặc khi cấu trúc lưu trữ thay đổi.

Thêm ID làm tiêu chí phụ:

```java
Sort sort = Sort.by(
        Sort.Order.asc("price"),
        Sort.Order.asc("id")
);

Iterable<Product> products = repository.findAll(sort);
```

Kết quả có thứ tự xác định:

| Vị trí | ID | Tên | Giá |
|---:|---|---|---:|
| 1 | `p-101` | Mouse | 350.000 |
| 2 | `p-104` | Stand | 350.000 |
| 3 | `p-102` | Webcam | 890.000 |
| 4 | `p-103` | Keyboard | 890.000 |

`price` là tiêu chí chính; `id` chỉ được dùng khi hai sản phẩm có cùng giá. Vì ID duy nhất trong keyspace `products`, hai entity khác nhau không còn hòa nhau ở toàn bộ tiêu chí sắp xếp.

Đây là một **thứ tự toàn phần** trên tập entity nếu khóa phụ thực sự duy nhất và các giá trị tham gia so sánh có quy tắc so sánh xác định. Nếu dùng một thuộc tính không duy nhất làm khóa phụ, vẫn có thể còn những nhóm hòa thứ tự; hãy tiếp tục thêm tiêu chí cho tới khi phân biệt được từng entity.

## 3. Kết hợp nhiều chiều sắp xếp

Mỗi `Sort.Order` có chiều riêng. Có thể sắp giá giảm dần nhưng ID tăng dần:

```java
Sort sort = Sort.by(
        Sort.Order.desc("price"),
        Sort.Order.asc("id")
);

Iterable<Product> products = repository.findAll(sort);
```

Thứ tự được áp dụng lần lượt:

1. Giá cao đứng trước giá thấp.
2. Khi giá bằng nhau, ID nhỏ hơn theo thứ tự so sánh đứng trước.

Có thể thêm nhiều tiêu chí:

```java
Sort sort = Sort.by(
        Sort.Order.asc("category"),
        Sort.Order.desc("price"),
        Sort.Order.asc("name"),
        Sort.Order.asc("id")
);
```

Trong ví dụ này, sản phẩm được nhóm theo category tăng dần; trong mỗi category, giá giảm dần; nếu giá bằng nhau thì tên tăng dần; nếu tên vẫn bằng nhau thì ID quyết định thứ tự cuối cùng.

Khi tạo sort từ dữ liệu request, chỉ cho phép các property đã được ứng dụng công khai. Không đưa trực tiếp chuỗi do client gửi vào biểu thức sắp xếp mà không kiểm tra, vì property không hợp lệ có thể làm truy vấn thất bại và các API không mong muốn có thể bị lộ ra.

## 4. Khai báo thứ tự cố định bằng OrderBy

Nếu một truy vấn luôn cần cùng thứ tự, có thể khai báo `OrderBy` trong tên phương thức:

```java
import java.util.List;

public interface ProductRepository
        extends KeyValueRepository<Product, String> {

    List<Product> findByCategoryOrderByPriceAscIdAsc(String category);

    List<Product> findByCategoryOrderByPriceDescIdAsc(String category);
}
```

Phương thức thứ nhất sắp giá tăng dần, rồi ID tăng dần. Phương thức thứ hai sắp giá giảm dần, rồi ID tăng dần. Cả hai đều dùng ID làm khóa phụ nên kết quả có thứ tự ổn định trên cùng tập dữ liệu.

Tên property trong `OrderBy` phải khớp với entity. Ví dụ `OrderByPriceDescIdAsc` tham chiếu tới `price` và `id`; nếu đổi tên property, cần cập nhật cả tên phương thức.

`OrderBy` phù hợp với truy vấn có thứ tự cố định và tên phương thức vẫn dễ đọc. Khi client có thể chọn chiều sắp xếp, dùng tham số `Sort` hoặc `Pageable` nếu query method và adapter hỗ trợ. Không nên tạo nhiều phương thức gần giống nhau chỉ để biểu diễn mọi tổ hợp sắp xếp có thể có.

## 5. Khóa phụ phải ổn định và duy nhất

Một tiêu chí phụ tốt cần đáp ứng hai yêu cầu:

- **Ổn định:** giá trị không thay đổi trong những lần truy vấn thông thường. ID thường phù hợp hơn tên hiển thị hoặc trạng thái.
- **Duy nhất trong phạm vi kết quả:** hai entity khác nhau không có cùng giá trị khóa phụ cuối cùng. Với entity được lưu theo keyspace, ID thường duy nhất trong keyspace đó.

Không nên dùng `hashCode()` làm khóa phụ. Hash có thể trùng và không phải định danh ổn định giữa các phiên chạy. Timestamp tạo bản ghi cũng có thể trùng nếu độ phân giải thời gian không đủ. Nếu dùng nhiều thuộc tính nghiệp vụ làm tiêu chí phụ, vẫn nên kết thúc bằng ID duy nhất.

Nếu ID là chuỗi, thứ tự tăng dần được xác định theo cách so sánh chuỗi của query engine/adapter. Nếu muốn một thứ tự theo quy tắc riêng, chẳng hạn so sánh mã không phân biệt hoa thường hoặc theo locale, cần biểu đạt và kiểm tra comparator tương ứng; không mặc định thứ tự chuỗi mặc định phù hợp với mọi ngôn ngữ.

## 6. Xử lý giá trị null

Một property dùng để sắp xếp có thể mang giá trị `null`. Khi đó, vị trí của giá trị null phụ thuộc vào cách query engine hoặc adapter xử lý. Nếu cần quy tắc rõ ràng, khai báo null handling trên `Sort.Order` khi API và adapter hỗ trợ:

```java
Sort sort = Sort.by(
        Sort.Order.asc("name").nullsLast(),
        Sort.Order.asc("id")
);
```

Trong ví dụ, tên null được yêu cầu xếp cuối; ID vẫn là tiêu chí phụ. Khả năng thực thi `nullsLast()` có thể phụ thuộc store module. Hãy kiểm tra kết quả trên adapter thực tế.

Với dữ liệu đã được nạp vào `List`, có thể kiểm soát null bằng Java Comparator:

```java
products.sort(
        Comparator.comparing(
                Product::getName,
                Comparator.nullsLast(String.CASE_INSENSITIVE_ORDER)
        ).thenComparing(Product::getId)
);
```

Đoạn code trên áp dụng khi service đã có danh sách trong bộ nhớ. Nếu dữ liệu lớn, việc tải toàn bộ entity về rồi sắp xếp tại service có thể tốn bộ nhớ và thời gian; ưu tiên khả năng sort của adapter khi adapter hỗ trợ đúng quy tắc cần dùng.

## 7. Kết hợp Sort với Pageable

`Pageable` mô tả trang cần lấy và có thể mang theo `Sort`. `PageRequest` là một cách tạo đối tượng `Pageable`:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;

Pageable pageable = PageRequest.of(
        0,
        20,
        Sort.by(
                Sort.Order.desc("price"),
                Sort.Order.asc("id")
        )
);

Page<Product> page = repository.findAll(pageable);
```

`PageRequest.of(0, 20, sort)` yêu cầu trang đầu tiên, tối đa 20 entity, sắp giá giảm dần và ID tăng dần. Số trang bắt đầu từ `0`, không phải `1`; kích thước trang phải lớn hơn `0`.

Một `Page<Product>` cung cấp nội dung trang và metadata như số trang hiện tại, kích thước trang, tổng số entity và tổng số trang. Với repository/adapter hỗ trợ `Pageable`, có thể sử dụng metadata này để xây dựng API danh sách.

```java
page.getContent();       // Các Product trong trang hiện tại
page.getNumber();        // Chỉ số trang, bắt đầu từ 0
page.getSize();          // Kích thước trang được yêu cầu
page.getTotalElements(); // Tổng số entity phù hợp
page.getTotalPages();    // Tổng số trang
page.hasNext();          // Còn trang tiếp theo hay không
```

Nếu chỉ cần biết có trang tiếp theo mà không cần tổng số bản ghi, `Slice<T>` có thể là lựa chọn phù hợp khi API repository và adapter hỗ trợ. `Page<T>` thường cần thông tin tổng số phần tử; `Slice<T>` tập trung vào việc xác định còn dữ liệu tiếp hay không.

## 8. Vì sao phải sắp xếp trước khi phân trang?

Phân trang cắt một tập kết quả thành nhiều đoạn. Để các đoạn không bị xáo trộn, ứng dụng cần áp dụng cùng một thứ tự trước khi lấy từng trang.

Ví dụ có 45 sản phẩm và kích thước trang là 10:

| Trang | Chỉ số trang | Vị trí trong thứ tự đã sắp xếp |
|---|---:|---|
| 1 | 0 | 1–10 |
| 2 | 1 | 11–20 |
| 3 | 2 | 21–30 |
| 4 | 3 | 31–40 |
| 5 | 4 | 41–45 |

Nếu truy vấn chỉ sắp xếp theo giá và nhiều entity có cùng giá tại ranh giới trang, thứ tự của các entity hòa nhau có thể thay đổi. Một entity có thể chuyển từ cuối trang 1 sang đầu trang 2 giữa hai lần gọi. Khóa phụ duy nhất giúp xác định rõ vị trí của entity trong tập dữ liệu tại thời điểm truy vấn.

Thứ tự cần được áp dụng ở query trước khi phân trang. Nếu lấy 10 entity đầu tiên rồi mới sắp xếp 10 entity đó tại service, ta chỉ sắp xếp được một phần dữ liệu; kết quả không phải là 10 entity đầu tiên theo thứ tự toàn cục.

## 9. Thứ tự ổn định không giải quyết mọi thay đổi đồng thời

Khóa phụ duy nhất tạo ra thứ tự xác định khi tập dữ liệu không đổi. Tuy nhiên, nếu dữ liệu được thêm, xóa hoặc cập nhật giữa hai request lấy trang, các entity vẫn có thể dịch chuyển vị trí.

Ví dụ:

1. Client lấy trang 0 với các entity ở vị trí 1–10.
2. Một entity mới được thêm vào và đứng trước một số entity trong thứ tự sắp xếp.
3. Client lấy trang 1 theo offset cũ.
4. Một số entity từ trang trước có thể xuất hiện lại, hoặc một entity bị đẩy sang trang khác.

Đây là giới hạn của phân trang theo offset khi dữ liệu thay đổi giữa các lần đọc. Nếu cần duyệt một snapshot nhất quán, ứng dụng cần cơ chế snapshot/transaction phù hợp với store. Nếu cần tiếp tục duyệt qua dữ liệu thay đổi thường xuyên, có thể đánh giá keyset/seek pagination: gửi lại giá trị của các tiêu chí sắp xếp cuối cùng ở trang trước để truy vấn phần tử đứng sau mốc đó. Cách này cần query và adapter hỗ trợ điều kiện so sánh tương ứng.

Với Map adapter trong bộ nhớ, dữ liệu và truy vấn thường nằm trong một tiến trình. Điều đó không tự tạo ra snapshot nhất quán cho nhiều request. Hãy xác định mức nhất quán mà API cần và chọn cách phân trang phù hợp.

## 10. Sắp xếp tại adapter hay tại service?

Có hai cách phổ biến:

| Cách làm | Phù hợp khi | Lưu ý |
|---|---|---|
| Truyền `Sort`/`Pageable` vào repository | Adapter hỗ trợ sort và paging cho truy vấn | Có thể thực hiện lọc, sắp xếp và cắt trang trong query layer |
| Chuyển kết quả sang `List`, dùng `Comparator` và cắt trang ở service | Dữ liệu nhỏ, ví dụ học tập hoặc adapter không có API phù hợp | Phải tải toàn bộ kết quả về bộ nhớ trước khi sắp xếp |

Với Map-backed adapter, một số thao tác lọc và sắp xếp có thể được thực hiện trong bộ nhớ. Không nên giả định mọi adapter KeyValue có cùng chi phí hoặc hỗ trợ mọi kiểu `Sort`, `Pageable`, `null handling`. Xác minh bằng tài liệu adapter và kiểm thử tích hợp trên cấu hình thật.

Ví dụ sắp xếp trong service cho tập dữ liệu nhỏ:

```java
List<Product> products = new ArrayList<>();
repository.findAll().forEach(products::add);

Comparator<Product> order = Comparator
        .comparingLong(Product::getPrice)
        .reversed()
        .thenComparing(Product::getId);

products.sort(order);
```

Comparator này sắp giá giảm dần, sau đó ID tăng dần. Dù cách thực hiện khác nhau, tiêu chí sắp xếp nên thống nhất giữa các trang và giữa các API trả về cùng một danh sách.

## 11. Các lỗi thường gặp

**Chỉ sắp xếp theo thuộc tính có nhiều giá trị trùng.** Giá hoặc tên có thể trùng; thêm ID duy nhất làm khóa phụ để xác định thứ tự giữa các entity có cùng giá trị chính.

**Dùng khóa phụ không duy nhất.** Nếu khóa phụ vẫn trùng, thứ tự chưa phải thứ tự toàn phần. Bổ sung tiêu chí cuối cùng là ID duy nhất trong keyspace.

**Đảo chiều tất cả tiêu chí ngoài ý muốn.** Giá giảm dần nhưng ID tăng dần là hai yêu cầu riêng. Khai báo từng `Sort.Order` với chiều tương ứng thay vì đảo cả Comparator sau khi đã kết hợp nhiều tiêu chí.

**Sắp xếp sau khi đã lấy trang.** Cách này chỉ sắp xếp nội dung một trang, không tạo thứ tự toàn cục. Sắp xếp trước rồi mới phân trang.

**Dựa vào thứ tự duyệt Map.** Map không cam kết thứ tự nghiệp vụ. Luôn yêu cầu sort rõ ràng khi kết quả cần thứ tự xác định.

**Bỏ qua null handling.** Property null có thể được xếp khác nhau theo adapter. Đặt quy tắc null rõ ràng và kiểm tra khả năng hỗ trợ.

**Cho rằng khóa phụ ngăn mọi bản ghi lặp giữa các trang.** Nó ổn định thứ tự trên cùng tập dữ liệu; thay đổi dữ liệu giữa hai request vẫn có thể làm offset dịch chuyển.

**Dùng sort property do client gửi mà không kiểm tra.** Chỉ cho phép các property và chiều sắp xếp nằm trong danh sách API công khai.

## 12. Quy trình chọn thứ tự ổn định

Khi thiết kế một truy vấn có sắp xếp và phân trang, hãy thực hiện theo trình tự:

1. Chọn thuộc tính nghiệp vụ làm tiêu chí chính, ví dụ `price`, `createdAt` hoặc `name`.
2. Chọn chiều `ASC` hoặc `DESC` cho tiêu chí chính.
3. Xác định thuộc tính có thể trùng giá trị hay không.
4. Nếu có thể trùng, thêm khóa phụ ổn định, thường là ID duy nhất trong keyspace.
5. Chọn chiều cho từng khóa phụ; không mặc định mọi tiêu chí cùng chiều.
6. Quy định cách xử lý giá trị null nếu dữ liệu có thể chứa null.
7. Áp dụng sort trước khi phân trang và giữ nguyên thứ tự giữa các request.
8. Đánh giá ảnh hưởng khi dữ liệu thay đổi giữa các lần lấy trang; cân nhắc snapshot hoặc keyset pagination nếu cần.
9. Xác minh `Sort`/`Pageable` và các toán tử cần thiết được adapter hỗ trợ.

Kết quả sắp xếp đáng tin cậy cần có cả tiêu chí chính lẫn khóa phụ đủ phân biệt các entity. Khi thứ tự được xác định trước khi phân trang, API danh sách dễ dự đoán hơn và giảm lỗi lặp hoặc bỏ sót do các bản ghi hòa thứ tự.
