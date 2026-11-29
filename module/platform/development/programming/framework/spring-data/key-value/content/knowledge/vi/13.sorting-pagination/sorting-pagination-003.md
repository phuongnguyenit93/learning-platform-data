# Áp dụng Sort vào Template, KeyValueQuery và repository

Trong module **SPRING_DATA_KEY_VALUE**, Spring Data KeyValue cho phép sắp xếp và phân trang kết quả khi truy vấn entity. `Sort` mô tả thứ tự theo một hoặc nhiều thuộc tính; `Pageable` mô tả trang cần lấy, kích thước trang và có thể chứa cả `Sort`. Các lựa chọn này có thể được truyền vào `KeyValueTemplate` cùng `KeyValueQuery`, hoặc dùng trực tiếp qua repository.

Khi dùng Map adapter, cần nhớ rằng dữ liệu nằm trong bộ nhớ của tiến trình. Sắp xếp theo thuộc tính thường cần duyệt và so sánh các entity trong keyspace; phân trang có thể được thực hiện trên kết quả đã sắp xếp. Vì vậy, API hỗ trợ `Sort` và `Pageable` không đồng nghĩa backend có chỉ mục, phân trang vật lý hoặc hiệu năng ổn định với tập dữ liệu lớn.

## 1. Phân biệt Sort, Pageable và Page

Ba kiểu dữ liệu có vai trò khác nhau:

| Kiểu | Vai trò | Ví dụ |
|---|---|---|
| `Sort` | Mô tả thứ tự tăng dần hoặc giảm dần theo thuộc tính | `Sort.by("lastName")` |
| `Pageable` | Mô tả số trang, kích thước trang và thứ tự | `PageRequest.of(0, 20, sort)` |
| `Page<T>` | Chứa nội dung trang cùng metadata như tổng phần tử và tổng số trang | `Page<Customer>` |

`Sort` không tự giới hạn số kết quả. Nó chỉ xác định thứ tự. `Pageable` kết hợp vị trí trang và kích thước trang, đồng thời có thể mang một `Sort`. `Page<T>` là kết quả phân trang đã được thực thi.

Có thể hình dung luồng xử lý:

```mermaid
flowchart LR
    A[KeyValueQuery: điều kiện lọc] --> D[KeyValueTemplate hoặc Repository]
    B[Sort: thứ tự] --> D
    C[Pageable: trang + kích thước + Sort] --> D
    D --> E[KeyValueAdapter]
    E --> F[Iterable hoặc Page<Entity>]
```

## 2. Tạo Sort với một thuộc tính

`Sort` thuộc Spring Data Commons. Có thể tạo thứ tự tăng dần hoặc giảm dần theo tên thuộc tính entity:

```java
Sort ascending = Sort.by("lastName").ascending();
Sort descending = Sort.by("createdAt").descending();
```

Cách viết tường minh bằng `Sort.Direction`:

```java
Sort ascending = Sort.by(Sort.Direction.ASC, "lastName");
Sort descending = Sort.by(Sort.Direction.DESC, "createdAt");
```

Tên thuộc tính cần tương ứng với property được mapping trên entity. Nếu entity có `createdAt`, hãy dùng `createdAt`; không tùy tiện dùng tên cột SQL hoặc tên khóa vật lý của backend.

Ví dụ entity:

```java
@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String firstName;
    private String lastName;
    private Instant createdAt;

    // Constructor, getter và setter
}
```

Sort theo `lastName` sẽ so sánh thuộc tính `lastName` của các đối tượng `Customer`, nếu query engine/adapter hỗ trợ kiểu dữ liệu đó.

## 3. Sắp xếp theo nhiều thuộc tính

Có thể kết hợp nhiều `Sort.Order`. Thứ tự khai báo quyết định độ ưu tiên: thuộc tính đầu tiên được so sánh trước; nếu hai bản ghi bằng nhau ở thuộc tính đó, hệ thống xét thuộc tính tiếp theo.

```java
Sort sort = Sort.by(
        Sort.Order.asc("lastName"),
        Sort.Order.asc("firstName"),
        Sort.Order.asc("id")
);
```

Trong ví dụ này, dữ liệu được sắp xếp theo họ, sau đó theo tên, cuối cùng theo ID. ID được thêm làm tiêu chí phụ để tạo thứ tự ổn định hơn khi nhiều bản ghi có cùng họ và tên.

Có thể kết hợp chiều tăng và giảm:

```java
Sort sort = Sort.by(
        Sort.Order.asc("status"),
        Sort.Order.desc("createdAt")
);
```

Kết quả được nhóm theo `status` tăng dần; trong mỗi nhóm, bản ghi mới hơn đứng trước theo `createdAt` giảm dần.

## 4. Áp dụng Sort vào KeyValueTemplate và KeyValueQuery

`KeyValueQuery` mô tả điều kiện lọc; `Sort` mô tả thứ tự của kết quả. Hai phần này có thể được truyền riêng khi gọi `KeyValueTemplate.find`.

Ví dụ tìm khách hàng đang hoạt động và sắp xếp theo họ, tên:

```java
Criteria criteria = Criteria.where("status").is("ACTIVE");
KeyValueQuery<Criteria> query = new KeyValueQuery<>(criteria);

Sort sort = Sort.by(
        Sort.Order.asc("lastName"),
        Sort.Order.asc("firstName"),
        Sort.Order.asc("id")
);

Iterable<Customer> customers =
        keyValueTemplate.find(query, Customer.class, sort);
```

Trong lời gọi trên:

1. `query` giới hạn kết quả ở những `Customer` có `status` bằng `ACTIVE`.
2. `Customer.class` xác định entity đích và metadata keyspace.
3. `sort` xác định thứ tự của những entity khớp điều kiện.

Nếu cần đọc toàn bộ entity của một kiểu, có thể dùng một query không đặt điều kiện theo cách API của phiên bản đang dùng hỗ trợ, hoặc chọn repository `findAll(sort)` để diễn đạt rõ ý định đọc toàn bộ có sắp xếp.

## 5. Tạo Pageable bằng PageRequest

`PageRequest` là một implementation của `Pageable`. Số trang bắt đầu từ `0`; trang đầu tiên là `0`, trang kế tiếp là `1`.

```java
Pageable firstPage = PageRequest.of(0, 20);
Pageable secondPage = PageRequest.of(1, 20);
```

Hai đối tượng trên lần lượt yêu cầu 20 phần tử đầu tiên và 20 phần tử tiếp theo. Có thể gắn `Sort` ngay trong `PageRequest`:

```java
Sort sort = Sort.by(
        Sort.Order.asc("lastName"),
        Sort.Order.asc("id")
);

Pageable pageable = PageRequest.of(0, 20, sort);
```

Khi dùng `Pageable`, không cần truyền một `Sort` riêng nếu thứ tự đã nằm trong pageable. Nếu có API overload nhận `Pageable`, chính đối tượng đó mang thông tin sort cùng trang và kích thước.

## 6. Phân trang bằng KeyValueTemplate

Template có thể nhận `KeyValueQuery`, entity class và `Pageable` để trả về `Page<T>`:

```java
Criteria criteria = Criteria.where("status").is("ACTIVE");
KeyValueQuery<Criteria> query = new KeyValueQuery<>(criteria);

Sort sort = Sort.by(
        Sort.Order.asc("lastName"),
        Sort.Order.asc("id")
);
Pageable pageable = PageRequest.of(0, 20, sort);

Page<Customer> page =
        keyValueTemplate.find(query, Customer.class, pageable);
```

Có thể đọc nội dung và metadata của trang:

```java
List<Customer> content = page.getContent();
long totalElements = page.getTotalElements();
int totalPages = page.getTotalPages();
boolean hasNext = page.hasNext();
boolean hasPrevious = page.hasPrevious();
```

`Page<T>` chứa danh sách phần tử của trang hiện tại cùng thông tin tổng số phần tử/trang. Để tính metadata này, hạ tầng có thể cần thực hiện thao tác đếm bổ sung. Chi phí thực tế phụ thuộc adapter và query engine.

## 7. Áp dụng Sort và Pageable qua Repository

Repository Spring Data KeyValue hỗ trợ các thao tác sắp xếp và phân trang được kế thừa từ hạ tầng repository tương ứng. Với repository cụ thể:

```java
public interface CustomerRepository
        extends KeyValueRepository<Customer, String> {
}
```

Sắp xếp toàn bộ khách hàng:

```java
Sort sort = Sort.by(
        Sort.Order.asc("lastName"),
        Sort.Order.asc("firstName"),
        Sort.Order.asc("id")
);

Iterable<Customer> customers = customerRepository.findAll(sort);
```

Phân trang toàn bộ khách hàng:

```java
Pageable pageable = PageRequest.of(
        0,
        20,
        Sort.by(Sort.Order.asc("lastName"), Sort.Order.asc("id"))
);

Page<Customer> page = customerRepository.findAll(pageable);
```

Repository phù hợp khi thao tác chỉ gắn với entity đã khai báo. Template hữu ích khi cần kết hợp điều kiện `KeyValueQuery` với sort hoặc pageable ở cấp truy vấn.

## 8. Kết hợp truy vấn, sắp xếp và phân trang trong Service

Service nên nhận các giá trị tìm kiếm, xác thực chúng, sau đó tạo query và pageable. Ví dụ:

```java
@Service
public class CustomerSearchService {

    private final KeyValueTemplate keyValueTemplate;

    public CustomerSearchService(KeyValueTemplate keyValueTemplate) {
        this.keyValueTemplate = keyValueTemplate;
    }

    public Page<Customer> findActiveCustomers(int pageNumber, int pageSize) {
        int safePage = Math.max(pageNumber, 0);
        int safeSize = Math.min(Math.max(pageSize, 1), 100);

        Criteria criteria = Criteria.where("status").is("ACTIVE");
        KeyValueQuery<Criteria> query = new KeyValueQuery<>(criteria);

        Sort sort = Sort.by(
                Sort.Order.asc("lastName"),
                Sort.Order.asc("firstName"),
                Sort.Order.asc("id")
        );
        Pageable pageable = PageRequest.of(safePage, safeSize, sort);

        return keyValueTemplate.find(query, Customer.class, pageable);
    }
}
```

Giới hạn `pageSize` giúp tránh việc client yêu cầu một trang quá lớn. Trong ứng dụng thực tế, cần xác định giới hạn phù hợp với dung lượng dữ liệu và ngân sách bộ nhớ.

## 9. Thứ tự ổn định và tiêu chí phụ

Nếu sort chỉ theo một thuộc tính không duy nhất, nhiều bản ghi có thể có cùng giá trị. Ví dụ, nhiều khách hàng cùng `lastName = "Nguyen"`. Khi đó, thứ tự giữa các bản ghi cùng họ không được xác định nếu không có tiêu chí phụ.

Nên bổ sung một thuộc tính ổn định và duy nhất, thường là ID:

```java
Sort sort = Sort.by(
        Sort.Order.asc("lastName"),
        Sort.Order.asc("id")
);
```

Điều này đặc biệt quan trọng khi phân trang. Nếu các bản ghi có cùng giá trị sort và backend trả về theo thứ tự không xác định, một bản ghi có thể xuất hiện ở trang khác nhau giữa các lần gọi. Tiêu chí phụ duy nhất giúp thứ tự xác định hơn khi dữ liệu không thay đổi.

Sort không tự bảo đảm snapshot nhất quán trong lúc có ghi đồng thời. Nếu một bản ghi được thêm, xóa hoặc thay đổi thuộc tính sort giữa hai lần đọc trang, offset pagination vẫn có thể làm bản ghi dịch chuyển giữa các trang. Với báo cáo cần snapshot chính xác, cần cơ chế chụp dữ liệu hoặc backend có transaction/snapshot phù hợp.

## 10. Chi phí Sort và Pageable với Map adapter

Map adapter lưu dữ liệu trong bộ nhớ và không mặc nhiên tạo index cho các thuộc tính được dùng trong `Sort`. Khi sắp xếp theo một field, adapter có thể phải lấy các entity trong keyspace, so sánh giá trị và tạo kết quả đã sắp xếp trong bộ nhớ.

Với (n) phần tử, một phép sort tổng quát thường có chi phí cỡ (O(n \log n)), ngoài chi phí đọc và ánh xạ dữ liệu. Phân trang theo offset có thể vẫn cần xử lý phần lớn hoặc toàn bộ tập kết quả trước khi chọn một trang, tùy implementation.

Các hệ quả cần lưu ý:

- Sort theo thuộc tính không có index có thể chậm khi keyspace lớn.
- Page metadata có thể yêu cầu đếm tổng số bản ghi.
- Trang có offset lớn có thể tốn chi phí hơn trang đầu.
- Tạo `Page` không có nghĩa dữ liệu được tải từ Map theo từng batch nhỏ.
- Nhiều request phân trang đồng thời có thể cùng tiêu thụ CPU và heap để sort.

Với dữ liệu nhỏ và có giới hạn, cách này tiện lợi cho demo, công cụ nội bộ hoặc dữ liệu tạm. Với tập dữ liệu lớn, cần đo thực tế và cân nhắc backend hỗ trợ index, sort và phân trang hiệu quả.

## 11. Thuộc tính sort và kiểu dữ liệu

Thuộc tính được sắp xếp cần có giá trị có thể so sánh theo quy tắc mà adapter hỗ trợ. Những kiểu thường gặp gồm số, chuỗi, boolean, enum hoặc thời gian, nhưng cách so sánh cụ thể phụ thuộc mapping và query engine.

Một số lưu ý:

- Chuỗi thường được so sánh theo thứ tự từ điển; đừng giả định tự động bỏ qua chữ hoa/thường hoặc áp dụng locale mong muốn.
- Ngày giờ nên dùng một kiểu nhất quán và quy ước timezone rõ ràng.
- Giá trị null có thể được đặt đầu/cuối hoặc xử lý khác nhau tùy adapter; không mặc định mọi backend tôn trọng mọi null-handling hint.
- Tránh sort theo object tùy chỉnh nếu chưa có comparator hoặc quy tắc so sánh được hỗ trợ.
- Dùng tên property của entity và xác minh nested property nếu muốn sort theo đường dẫn như `address.city`.

## 12. Kiểm soát đầu vào Sort từ API

Không nên chuyển trực tiếp một chuỗi field do client gửi thành `Sort` mà không kiểm tra. Hãy dùng whitelist thuộc tính được phép sắp xếp:

```java
private static final Set<String> ALLOWED_SORT_FIELDS =
        Set.of("lastName", "firstName", "createdAt", "id");

Sort buildSort(String requestedField, boolean descending) {
    if (!ALLOWED_SORT_FIELDS.contains(requestedField)) {
        throw new IllegalArgumentException("Unsupported sort field");
    }

    Sort.Direction direction = descending
            ? Sort.Direction.DESC
            : Sort.Direction.ASC;

    return Sort.by(direction, requestedField).and(Sort.by("id"));
}
```

Whitelist giúp API chỉ cho phép sort theo những thuộc tính đã được thiết kế và kiểm thử. Đồng thời, giới hạn kích thước trang và số lượng tiêu chí sort để tránh request làm tăng chi phí xử lý không cần thiết.

Với dữ liệu nhiều tenant, phải áp dụng điều kiện tenant trong query trước khi sắp xếp và phân trang. Không lấy một trang toàn cục rồi lọc tenant ở phía client hoặc sau khi phân trang, vì cách đó có thể làm lộ dữ liệu và tạo trang thiếu phần tử.

## 13. Những lỗi thường gặp

| Biểu hiện | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Sort không đúng thứ tự mong muốn | Dùng sai tên property hoặc kiểu dữ liệu không có quy tắc so sánh như kỳ vọng | Kiểm tra mapping và kiểu field |
| Các bản ghi cùng giá trị sort đổi vị trí | Sort thiếu tiêu chí phụ duy nhất | Thêm ID làm tie-breaker |
| Trang đầu đúng nhưng trang sau trùng/thiếu bản ghi | Dữ liệu thay đổi giữa các lần gọi hoặc thứ tự không ổn định | Dùng sort xác định; cần snapshot thì chọn cơ chế phù hợp |
| Page chậm khi dữ liệu tăng | Sort/đếm/offset thực hiện trong bộ nhớ hoặc thiếu index | Đo chi phí và cân nhắc backend khác |
| Client yêu cầu page size quá lớn | Không giới hạn tham số phân trang | Xác thực và áp dụng page-size tối đa |
| Template không trả kết quả mong đợi | Query, entity class hoặc template/adapter không đúng | Kiểm tra cả điều kiện, keyspace và adapter |
| Null hoặc chuỗi có thứ tự khác kỳ vọng | Ngữ nghĩa so sánh phụ thuộc adapter | Chuẩn hóa dữ liệu và kiểm thử với backend thật |

## 14. Quy trình lựa chọn và kiểm thử

Khi thêm sort hoặc pagination vào một luồng truy vấn, hãy thực hiện theo thứ tự:

1. Xác định tập entity cần truy vấn và điều kiện lọc bằng `KeyValueQuery` hoặc repository method.
2. Chọn các thuộc tính sort có ý nghĩa nghiệp vụ và được adapter hỗ trợ.
3. Thêm tiêu chí phụ duy nhất để thứ tự ổn định.
4. Chọn `Sort` nếu chỉ cần sắp xếp; chọn `Pageable` nếu cần cả trang và kích thước trang.
5. Dùng `KeyValueTemplate.find(query, type, sort/pageable)` hoặc `repository.findAll(sort/pageable)` theo phạm vi thao tác.
6. Xác thực số trang, page size và whitelist field sort ở tầng API/service.
7. Kiểm thử thứ tự, ranh giới trang, trang rỗng, trang cuối, dữ liệu trùng sort key và kiểu dữ liệu đặc biệt.
8. Đo hiệu năng với kích thước keyspace gần với môi trường sử dụng.

`Sort` xác định thứ tự, `Pageable` xác định phần dữ liệu cần lấy và `Page` cung cấp nội dung cùng metadata. Áp dụng chúng qua Template giúp kết hợp điều kiện `KeyValueQuery` với thứ tự và trang; áp dụng qua repository giúp mã nghiệp vụ gọn hơn khi chỉ thao tác trên một entity. Với Map adapter, hãy kiểm soát quy mô dữ liệu và chi phí sort trong bộ nhớ; khi yêu cầu tăng lên, chọn backend có khả năng sắp xếp và phân trang phù hợp.
