# Giới hạn kết quả bằng `offset`, `rows`, `skip` và `limit`

Spring Data KeyValue cho phép giới hạn số entity được trả về từ một truy vấn. Trong `KeyValueQuery`, `offset` xác định số phần tử cần bỏ qua trước khi lấy kết quả, còn `rows` xác định số phần tử tối đa cần đọc. Hai phương thức fluent `skip(offset)` và `limit(rows)` lần lượt thiết lập hai giá trị này. Khi chỉ cần lấy một đoạn liên tiếp theo kiểu entity, `KeyValueOperations` còn cung cấp `findInRange(offset, rows, type)` và overload có `Sort`.

Các thuộc tính này hữu ích khi chia dữ liệu thành từng lô, dựng phân trang hoặc giới hạn số kết quả để tránh đưa toàn bộ entity vào bộ nhớ ứng dụng. Cần kết hợp chúng với thứ tự sắp xếp ổn định để các lần truy vấn trả về những đoạn dữ liệu nhất quán.

## 1. Ý nghĩa của `offset` và `rows`

Hai giá trị điều khiển đoạn kết quả được chọn:

- **`offset`** là số phần tử đầu tiên cần bỏ qua trong tập kết quả đã thỏa điều kiện truy vấn.
- **`rows`** là số phần tử tối đa được lấy sau khi bỏ qua `offset` phần tử.

Ví dụ, nếu có 100 khách hàng sau khi lọc và sắp xếp, `offset = 20` và `rows = 10` sẽ lấy đoạn gồm các vị trí từ 21 đến 30 trong thứ tự kết quả đó.

| Tham số | Kiểu | Ý nghĩa |
| --- | --- | --- |
| `offset` | `long` | Số phần tử bỏ qua. |
| `rows` | `int` | Số phần tử tối đa cần đọc. |

`offset` dùng `long` để biểu diễn vị trí lớn trong tập dữ liệu; `rows` dùng `int` vì giới hạn số phần tử trả về trong một lần đọc. Giá trị `rows` là giới hạn tối đa, nên nếu số phần tử còn lại ít hơn giới hạn thì kết quả thực tế sẽ ngắn hơn.

## 2. Dùng `skip()` và `limit()` trong `KeyValueQuery`

`KeyValueQuery<T>` lưu criteria, sort, offset và rows của một truy vấn. Hai phương thức fluent giúp thiết lập phạm vi kết quả ngay trên query object:

```java
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

KeyValueQuery<String> query = new KeyValueQuery<>("status == 'ACTIVE'")
        .skip(20)
        .limit(10);
```

Trong ví dụ:

- Criteria chọn entity có `status` bằng `ACTIVE`.
- `skip(20)` bỏ qua 20 entity đầu tiên trong tập đã khớp.
- `limit(10)` giới hạn kết quả tối đa 10 entity tiếp theo.

`skip(long)` là phương thức tiện ích gọi `setOffset(long)`. `limit(int)` gọi `setRows(int)`. Chúng thiết lập giá trị tương ứng trên query object; gọi lại phương thức sẽ thay giá trị trước đó, không cộng dồn thêm một đoạn skip hoặc limit.

Có thể thiết lập cùng thông tin bằng setter:

```java
KeyValueQuery<String> query = new KeyValueQuery<>("status == 'ACTIVE'");
query.setOffset(20);
query.setRows(10);
```

Hai cách trên có cùng ý nghĩa. Dùng chuỗi fluent khi muốn tạo query ngắn gọn; dùng setter khi cần xây dựng query qua nhiều bước hoặc các giá trị được tính riêng.

## 3. Thực thi query bằng `KeyValueOperations.find()`

Sau khi tạo `KeyValueQuery`, truyền query và kiểu entity vào `find()`:

```java
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;
import org.springframework.stereotype.Service;

@Service
public class CustomerQueryService {

    private final KeyValueOperations keyValues;

    public CustomerQueryService(KeyValueOperations keyValues) {
        this.keyValues = keyValues;
    }

    public Iterable<Customer> findActiveCustomers(long offset, int rows) {
        KeyValueQuery<String> query = new KeyValueQuery<>(
                "status == 'ACTIVE'")
                .skip(offset)
                .limit(rows);

        return keyValues.find(query, Customer.class);
    }
}
```

`find(query, Customer.class)` trả về `Iterable<Customer>` chứa các entity khớp criteria trong phạm vi được giới hạn. Kiểu `Customer.class` giúp Spring Data xác định metadata entity và keyspace tương ứng.

Ví dụ giả định entity có property `status` và query engine có thể truy cập property đó. Với SpEL query engine mặc định, các property dùng trong criteria cần có getter và setter. Adapter có thể cung cấp query engine riêng, vì vậy khả năng truy vấn cụ thể còn phụ thuộc implementation được cấu hình.

## 4. Kết hợp offset/rows với sắp xếp

Chỉ dùng offset và rows mà không sắp xếp có thể làm các lần đọc trang không ổn định. Thứ tự duyệt trong một Map hoặc backend không có thứ tự tự nhiên được bảo đảm có thể thay đổi giữa các lần truy vấn. Khi đó, một entity có thể xuất hiện ở hai trang hoặc bị bỏ qua nếu thứ tự thay đổi trong lúc ứng dụng phân trang.

Hãy sắp xếp theo thuộc tính ổn định và thêm thuộc tính phân biệt duy nhất làm tiêu chí phụ. Ví dụ, sắp xếp theo `createdAt`, rồi theo `id`:

```java
import org.springframework.data.domain.Sort;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

Sort sort = Sort.by(
        Sort.Order.asc("createdAt"),
        Sort.Order.asc("id")
);

KeyValueQuery<String> query = new KeyValueQuery<>("status == 'ACTIVE'")
        .orderBy(sort)
        .skip(20)
        .limit(10);

Iterable<Customer> customers = keyValues.find(query, Customer.class);
```

`orderBy(sort)` thêm thông tin sắp xếp vào query. Nếu đã có sort, phương thức này nối thêm điều kiện sắp xếp; `setSort(sort)` thay toàn bộ sort hiện tại. Khi dùng SpEL để sort, property cần có getter và setter theo yêu cầu của query engine mặc định.

Sắp xếp theo một thuộc tính có thể trùng giá trị, chẳng hạn `createdAt`, chưa đủ để xác định thứ tự duy nhất. Thêm `id` làm tie-breaker giúp mỗi entity có vị trí xác định hơn. Điều này đặc biệt quan trọng khi ứng dụng đọc nhiều trang liên tiếp.

## 5. Dùng `findInRange()` khi không cần criteria

Nếu chỉ cần lấy một đoạn entity theo kiểu mà không lọc bằng criteria, `KeyValueOperations` cung cấp `findInRange`:

```java
Iterable<Customer> firstBatch =
        keyValues.findInRange(0, 20, Customer.class);

Iterable<Customer> nextBatch =
        keyValues.findInRange(20, 20, Customer.class);
```

Chữ ký API:

```java
<T> Iterable<T> findInRange(long offset, int rows, Class<T> type);
```

Overload có sắp xếp:

```java
<T> Iterable<T> findInRange(
        long offset,
        int rows,
        Sort sort,
        Class<T> type);
```

Ví dụ lấy 20 khách hàng tiếp theo theo thứ tự ID:

```java
Iterable<Customer> customers = keyValues.findInRange(
        20,
        20,
        Sort.by(Sort.Order.asc("id")),
        Customer.class
);
```

`findInRange` là cách gọi tiện lợi cho truy vấn chỉ cần phạm vi. Trong implementation `KeyValueTemplate`, phương thức này tạo một `KeyValueQuery`, thiết lập offset bằng `skip(offset)` và rows bằng `limit(rows)`, sau đó thực thi truy vấn. Nếu cần kết hợp criteria, sort và giới hạn, tạo `KeyValueQuery` rồi gọi `find(query, type)`.

## 6. Tính offset cho phân trang

Trong giao diện phân trang, người dùng thường chọn số trang và kích thước trang. Nếu số trang bắt đầu từ 0, công thức là:

\[
\text{offset} = \text{page} \times \text{pageSize}
\]

Ví dụ, page index bằng `3` (trang hiển thị thứ tư) với kích thước 10 có `offset = 30`. Nếu giao diện đánh số trang từ 1, công thức tương ứng là:

\[
\text{offset} = (\text{pageNumber} - 1) \times \text{pageSize}
\]

Hãy thống nhất quy ước đánh số trang ở API và giao diện. Một lỗi phổ biến là nhận `pageNumber` bắt đầu từ 1 nhưng dùng trực tiếp phép nhân của chỉ số bắt đầu từ 0, khiến trang đầu tiên bị bỏ qua.

Ví dụ tính offset và gọi template:

```java
public Iterable<Customer> getPage(int pageNumber, int pageSize) {
    if (pageNumber < 0) {
        throw new IllegalArgumentException("pageNumber must be >= 0");
    }
    if (pageSize <= 0) {
        throw new IllegalArgumentException("pageSize must be > 0");
    }

    long offset = (long) pageNumber * pageSize;

    return keyValues.findInRange(
            offset,
            pageSize,
            Sort.by(Sort.Order.asc("id")),
            Customer.class
    );
}
```

Ép `pageNumber` sang `long` trước khi nhân giúp tránh tràn số nguyên trong phép tính offset. Ở API nhận tham số từ client, cũng nên kiểm tra page size tối đa để tránh một request yêu cầu quá nhiều dữ liệu.

## 7. Giá trị mặc định và giới hạn của tham số

Theo Javadoc của `KeyValueQuery`:

- `getOffset()` trả về giá trị âm nếu offset chưa được thiết lập. Giá trị offset âm có nghĩa không bỏ qua phần tử nào.
- `getRows()` trả về giá trị âm nếu rows chưa được thiết lập. Giá trị rows âm có nghĩa lấy tất cả phần tử phù hợp.
- `setOffset(offset)` dùng giá trị âm để biểu thị không áp dụng offset.
- `setRows(rows)` dùng giá trị âm để biểu thị không giới hạn số phần tử.

Trong code ứng dụng, nên truyền offset không âm và rows dương đã được kiểm tra. Không nên dùng giá trị âm như cách phân trang thông thường, vì nó có nghĩa bỏ qua giới hạn và có thể khiến kết quả lớn hơn dự kiến.

Các kiểm tra đầu vào thường dùng:

```java
if (offset < 0) {
    throw new IllegalArgumentException("offset must be >= 0");
}
if (rows <= 0) {
    throw new IllegalArgumentException("rows must be > 0");
}
```

Javadoc mô tả giá trị âm là trạng thái không đặt giới hạn; không nên suy diễn rằng mọi adapter đều xử lý các giá trị bất thường khác như nhau. Hãy dùng giá trị hợp lệ theo hợp đồng của API và kiểm tra hành vi của adapter đang sử dụng.

## 8. Kết hợp criteria, sort và giới hạn

Một truy vấn thực tế thường kết hợp ba phần:

1. **Criteria:** xác định entity nào được chọn.
2. **Sort:** xác định thứ tự các entity phù hợp.
3. **Offset/rows:** chọn đoạn kết quả trong thứ tự đó.

Ví dụ, lấy 25 đơn hàng có trạng thái `PAID`, mới nhất trước, với ID làm tiêu chí phụ:

```java
KeyValueQuery<String> query = new KeyValueQuery<>(
        "status == 'PAID'")
        .orderBy(Sort.by(
                Sort.Order.desc("createdAt"),
                Sort.Order.asc("id")
        ))
        .skip(50)
        .limit(25);

Iterable<Order> orders = keyValues.find(query, Order.class);
```

Query engine nhận criteria, sort, offset và rows để thực thi trên keyspace tương ứng. Khi tự viết adapter hoặc query engine, cần bảo đảm các thành phần này được áp dụng nhất quán. Nếu adapter bỏ qua offset hoặc rows, giới hạn do caller yêu cầu sẽ không được đáp ứng.

## 9. Chi phí và giới hạn của offset pagination

Offset pagination đơn giản để triển khai, nhưng offset lớn có thể làm truy vấn tốn kém. Một query engine có thể cần duyệt hoặc sắp xếp nhiều phần tử trước khi bỏ qua các phần tử đầu tiên. Chi phí thực tế phụ thuộc cấu trúc lưu trữ, query engine, khả năng sort/index và cách adapter thực thi.

Với Map adapter mặc định, dữ liệu nằm trong Map trong bộ nhớ và truy vấn/sắp xếp được xử lý bởi query engine. API trả về một đoạn kết quả không có nghĩa mọi bước xử lý bên dưới chỉ chạm đúng `rows` phần tử. Khi dữ liệu lớn, hãy đo thời gian thực thi và mức sử dụng bộ nhớ thay vì giả định offset/limit luôn có chi phí cố định.

Nếu người dùng thường xuyên đi tới các trang rất sâu, cân nhắc cách duyệt theo cursor hoặc keyset khi backend và repository hỗ trợ. Cách này dùng giá trị của bản ghi cuối trang trước làm mốc cho truy vấn tiếp theo, thay vì bỏ qua một số lượng lớn phần tử. Không phải mọi adapter KeyValue đều cung cấp native cursor/keyset; hãy kiểm tra khả năng thực tế trước khi thiết kế.

## 10. Dữ liệu thay đổi giữa các lần lấy trang

Ngay cả khi đã sắp xếp, offset pagination vẫn có thể bị dịch chuyển nếu dữ liệu được thêm hoặc xóa giữa hai request. Ví dụ, client đọc trang đầu với `offset = 0`, sau đó một entity mới được chèn vào đầu thứ tự. Khi client đọc trang kế tiếp với `offset = 10`, một entity đã xuất hiện ở trang trước có thể bị lặp lại.

Để giảm rủi ro:

- Dùng sort ổn định, có tie-breaker duy nhất.
- Nếu cần báo cáo nhất quán, xác định snapshot hoặc thời điểm chốt dữ liệu mà backend hỗ trợ.
- Với luồng dữ liệu thay đổi liên tục, cân nhắc cursor/keyset pagination nếu adapter có thể biểu diễn điều kiện tiếp tục.
- Tránh giả định nhiều request phân trang độc lập luôn đọc cùng một snapshot.

Map adapter không tự cung cấp snapshot transaction cho một chuỗi request phân trang. Nếu ứng dụng cần tính nhất quán mạnh hơn, yêu cầu đó phải được đáp ứng bởi backend hoặc một lớp điều phối dữ liệu riêng.

## 11. Những lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Kết quả luôn bắt đầu từ phần tử đầu | Query chưa gọi `skip()` hoặc offset chưa được thiết lập | Kiểm tra `getOffset()` và giá trị truyền vào. |
| Kết quả nhiều hơn mong đợi | `limit()`/`setRows()` chưa được áp dụng hoặc rows mang giá trị âm | Kiểm tra `getRows()` và bảo đảm rows dương. |
| Trang kế tiếp bị trùng hoặc thiếu entity | Không sắp xếp ổn định hoặc dữ liệu thay đổi giữa các request | Thêm tie-breaker duy nhất và xem xét cursor/snapshot. |
| Kết quả thay đổi thứ tự giữa các lần gọi | Dựa vào thứ tự tự nhiên của Map/backend | Truyền `Sort` tường minh. |
| Property sort hoặc criteria không hoạt động | Query engine không truy cập được property hoặc adapter hỗ trợ khác | Kiểm tra getter/setter và khả năng của query engine. |
| Trang sâu phản hồi chậm | Offset lớn cần duyệt/sắp xếp nhiều phần tử | Đo hiệu năng, cân nhắc keyset/cursor nếu backend hỗ trợ. |
| Trang đầu tiên bị bỏ qua | Nhầm page number bắt đầu từ 1 với chỉ số bắt đầu từ 0 | Chuẩn hóa quy ước và công thức tính offset. |

## 12. Checklist sử dụng `offset`, `rows`, `skip` và `limit`

- Dùng `offset` để bỏ qua số phần tử đã xác định.
- Dùng `rows` để đặt giới hạn số entity tối đa được đọc.
- Dùng `skip(offset)` và `limit(rows)` để thiết lập hai thuộc tính trên `KeyValueQuery`.
- Dùng `findInRange(offset, rows, type)` khi chỉ cần lấy một đoạn theo kiểu.
- Dùng `find(query, type)` khi cần kết hợp criteria, sort và giới hạn.
- Sắp xếp theo thuộc tính ổn định và thêm ID làm tie-breaker.
- Kiểm tra offset không âm, rows dương và page size tối đa.
- Dùng kiểu `long` khi tính offset để tránh tràn số nguyên.
- Đánh giá chi phí của offset lớn và hành vi khi dữ liệu thay đổi giữa các trang.
- Kiểm tra adapter/query engine thực sự áp dụng sort, offset và rows như yêu cầu.

`offset` và `rows` xác định đoạn kết quả; `skip()` và `limit()` là cách thiết lập chúng trên `KeyValueQuery`. `findInRange()` là lựa chọn ngắn gọn khi không cần criteria, còn `find(query, type)` hỗ trợ kết hợp lọc, sắp xếp và giới hạn. Khi dùng sort ổn định và kiểm tra chi phí theo adapter, ứng dụng có thể chia dữ liệu thành từng lô dễ kiểm soát hơn.

## Tài liệu tham khảo

- [Spring Data KeyValue — `KeyValueQuery` API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/query/KeyValueQuery.html)
- [Spring Data KeyValue — `KeyValueTemplate` API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueTemplate.html)
- [Spring Data KeyValue — Template API, querying và sorting](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/template.html)
- [Spring Data KeyValue — `QueryEngine` API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/QueryEngine.html)
