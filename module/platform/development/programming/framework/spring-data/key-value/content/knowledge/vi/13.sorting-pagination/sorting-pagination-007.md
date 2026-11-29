# Tạo PageRequest và đọc Page qua repository

Phân trang giúp ứng dụng chỉ lấy một phần kết quả trong mỗi lần truy vấn thay vì trả về toàn bộ dữ liệu. Trong Spring Data, `PageRequest` là một cách tạo đối tượng `Pageable` để mô tả số trang, kích thước trang và thứ tự sắp xếp; `Page<T>` biểu diễn nội dung trang cùng metadata như tổng số phần tử và tổng số trang.

Trong `SPRING_DATA_KEY_VALUE`, Repository nhận `Pageable` để chuyển yêu cầu phân trang xuống hạ tầng KeyValue. Cách adapter thực thi giới hạn, offset, sort và đếm tổng số kết quả phụ thuộc vào query engine và backend. Vì vậy, cần phân biệt API phân trang của Spring Data với bảo đảm về hiệu năng hoặc khả năng phân trang vật lý của một adapter cụ thể.

## 1. Phân trang hoạt động theo trang và kích thước

Một yêu cầu phân trang thường có hai thông tin cơ bản:

- **Page number:** số thứ tự trang. Spring Data dùng chỉ số bắt đầu từ `0`, vì vậy trang đầu tiên là trang `0`.
- **Page size:** số phần tử tối đa trong một trang. Giá trị này phải lớn hơn `0`.

Ví dụ, nếu kích thước trang là 20:

| Page number | Vị trí bắt đầu theo offset | Phần tử tối đa |
|---:|---:|---:|
| 0 | 0 | 20 |
| 1 | 20 | 20 |
| 2 | 40 | 20 |
| 3 | 60 | 20 |

Offset được tính theo công thức:

\[
\text{offset} = \text{pageNumber} \times \text{pageSize}
\]

Với `pageNumber = 2` và `pageSize = 20`, truy vấn bắt đầu từ vị trí offset 40. Đây là cách diễn giải logic của phân trang; adapter có thể chuyển offset/limit thành cơ chế riêng của backend hoặc xử lý ở tầng ứng dụng.

## 2. Tạo `PageRequest`

`PageRequest` là implementation của interface `Pageable`. Có thể tạo một yêu cầu phân trang cơ bản bằng `PageRequest.of(pageNumber, pageSize)`:

```java
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;

Pageable pageable = PageRequest.of(0, 20);
```

Đoạn mã yêu cầu trang đầu tiên với tối đa 20 phần tử. `PageRequest.of` kiểm tra tham số: số trang không được âm và kích thước trang phải lớn hơn 0. Nếu truyền giá trị không hợp lệ, phương thức sẽ ném `IllegalArgumentException`.

Có thể tạo trang tiếp theo bằng cách thay số trang:

```java
Pageable firstPage = PageRequest.of(0, 20);
Pageable secondPage = PageRequest.of(1, 20);
Pageable thirdPage = PageRequest.of(2, 20);
```

Hoặc dùng các phương thức trên `Pageable` để chuyển trạng thái:

```java
Pageable pageable = PageRequest.of(0, 20);

Pageable next = pageable.next();
Pageable previous = pageable.previousOrFirst();
Pageable first = pageable.first();
```

Những phương thức này tạo ra đối tượng `Pageable` tương ứng với trang mới, giữ lại kích thước và thông tin sort của yêu cầu ban đầu.

## 3. Kết hợp `PageRequest` với `Sort`

Phân trang thường cần thứ tự ổn định để tránh một bản ghi xuất hiện ở nhiều trang hoặc bị bỏ qua khi các giá trị sort bằng nhau. `PageRequest.of` có overload nhận thêm `Sort`:

```java
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;

Sort sort = Sort.by(
        Sort.Order.desc("createdAt"),
        Sort.Order.asc("id")
);

Pageable pageable = PageRequest.of(0, 20, sort);
```

Ví dụ sắp xếp theo `createdAt` giảm dần, sau đó theo `id` tăng dần. ID được thêm làm tiêu chí phân định khi nhiều bản ghi có cùng thời điểm tạo. Một thứ tự có tiêu chí phân định giúp kết quả ổn định hơn giữa các lần truy vấn.

Có thể tạo `PageRequest` với thứ tự khác cho cùng một Repository method:

```java
Pageable newestFirst = PageRequest.of(
        0,
        20,
        Sort.by(Sort.Order.desc("createdAt"), Sort.Order.asc("id"))
);

Pageable nameAscending = PageRequest.of(
        0,
        20,
        Sort.by(Sort.Order.asc("name"), Sort.Order.asc("id"))
);
```

Property được dùng trong `Sort` phải tương ứng với thuộc tính mà mapping/query engine nhận diện. Không nên chuyển trực tiếp tên cột tùy ý từ request của người dùng vào `Sort`; hãy kiểm tra property theo whitelist và xác nhận adapter hỗ trợ trường đó.

## 4. Khai báo Repository nhận `Pageable`

Một query method có thể nhận tham số `Pageable` và trả về `Page<T>`:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.repository.CrudRepository;

public interface CustomerRepository
        extends CrudRepository<Customer, String> {

    Page<Customer> findByStatus(
            CustomerStatus status,
            Pageable pageable
    );
}
```

`Customer` và `CustomerStatus` là kiểu domain do ứng dụng định nghĩa. Khi gọi phương thức, Repository nhận điều kiện `status` cùng thông tin phân trang. Spring Data phân tích query method và chuyển yêu cầu xuống hạ tầng repository tương ứng.

Ví dụ gọi Repository:

```java
Pageable pageable = PageRequest.of(0, 20);

Page<Customer> page = customerRepository.findByStatus(
        CustomerStatus.ACTIVE,
        pageable
);
```

Lời gọi này yêu cầu tối đa 20 khách hàng có trạng thái `ACTIVE` ở trang đầu. Cấu hình Repository và query execution của adapter phải hỗ trợ tham số `Pageable` cho query method đó. Nếu adapter hoặc repository factory không hỗ trợ paging theo cách yêu cầu, cần chọn query/API khác hoặc bổ sung implementation phù hợp.

## 5. Đọc nội dung và metadata từ `Page<T>`

`Page<T>` không chỉ chứa danh sách phần tử. Nó còn cung cấp thông tin để giao diện hiển thị điều hướng trang:

```java
Page<Customer> page = customerRepository.findByStatus(
        CustomerStatus.ACTIVE,
        PageRequest.of(0, 20)
);

List<Customer> customers = page.getContent();
long totalElements = page.getTotalElements();
int totalPages = page.getTotalPages();
int currentPage = page.getNumber();
int pageSize = page.getSize();
int numberOfElements = page.getNumberOfElements();
boolean hasNext = page.hasNext();
boolean hasPrevious = page.hasPrevious();
```

Các phương thức thường dùng:

| Phương thức | Ý nghĩa |
|---|---|
| `getContent()` | Danh sách phần tử của trang hiện tại |
| `getNumber()` | Số trang hiện tại, bắt đầu từ 0 |
| `getSize()` | Kích thước trang được yêu cầu |
| `getNumberOfElements()` | Số phần tử thực tế trong trang hiện tại |
| `getTotalElements()` | Tổng số phần tử phù hợp với điều kiện truy vấn |
| `getTotalPages()` | Tổng số trang theo tổng số phần tử và page size |
| `hasNext()` | Có trang tiếp theo hay không |
| `hasPrevious()` | Có trang trước hay không |
| `isFirst()` / `isLast()` | Trang hiện tại có phải trang đầu/cuối không |
| `getSort()` | Thông tin sắp xếp gắn với trang |
| `getPageable()` | Thông tin `Pageable` đã dùng để tạo trang |

`getNumberOfElements()` có thể nhỏ hơn `getSize()` ở trang cuối hoặc khi không còn đủ dữ liệu. Một trang rỗng có thể xuất hiện nếu caller yêu cầu page number vượt quá phạm vi dữ liệu; không nên giả định trang rỗng luôn có nghĩa điều kiện lọc không có bản ghi.

## 6. Tạo phản hồi cho API từ `Page`

Một service có thể chuyển `Page<Customer>` thành DTO phản hồi cho API. Ví dụ:

```java
import java.util.List;

public record CustomerPageResponse(
        List<CustomerDto> content,
        int page,
        int size,
        long totalElements,
        int totalPages,
        boolean hasNext,
        boolean hasPrevious
) {
}
```

Service chuyển đổi nội dung và giữ metadata:

```java
import java.util.List;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;

public CustomerPageResponse searchActiveCustomers(
        int pageNumber,
        int pageSize
) {
    Pageable pageable = PageRequest.of(
            pageNumber,
            pageSize,
            Sort.by(Sort.Order.desc("createdAt"), Sort.Order.asc("id"))
    );

    Page<Customer> result = customerRepository.findByStatus(
            CustomerStatus.ACTIVE,
            pageable
    );

    List<CustomerDto> content = result.getContent().stream()
            .map(CustomerDto::from)
            .toList();

    return new CustomerPageResponse(
            content,
            result.getNumber(),
            result.getSize(),
            result.getTotalElements(),
            result.getTotalPages(),
            result.hasNext(),
            result.hasPrevious()
    );
}
```

`CustomerDto.from` là phương thức chuyển đổi do ứng dụng định nghĩa. Việc trả metadata riêng giúp client biết tổng số kết quả và quyết định có hiển thị nút trang tiếp theo hay không. Với dữ liệu lớn hoặc nhạy cảm, chỉ nên đưa các trường cần thiết vào DTO.

## 7. Kiểm tra page number và page size từ request

Không nên đưa trực tiếp mọi giá trị `page` và `size` từ HTTP request vào `PageRequest`. Page number âm hoặc size bằng 0 sẽ bị từ chối; page size quá lớn có thể tạo truy vấn tốn tài nguyên.

Ví dụ kiểm tra giới hạn:

```java
private static final int DEFAULT_PAGE_SIZE = 20;
private static final int MAX_PAGE_SIZE = 100;

public Pageable createPageable(int page, int size) {
    if (page < 0) {
        throw new IllegalArgumentException("page must be >= 0");
    }

    int normalizedSize = size <= 0 ? DEFAULT_PAGE_SIZE : size;
    normalizedSize = Math.min(normalizedSize, MAX_PAGE_SIZE);

    Sort sort = Sort.by(
            Sort.Order.desc("createdAt"),
            Sort.Order.asc("id")
    );

    return PageRequest.of(page, normalizedSize, sort);
}
```

Ví dụ này dùng page number bắt đầu từ 0, thay size không hợp lệ bằng mặc định và giới hạn tối đa 100 phần tử. Chính sách xử lý size không hợp lệ có thể là trả HTTP 400 thay vì tự chuẩn hóa; hãy chọn một quy ước nhất quán cho API. Cũng cần whitelist thuộc tính sort và hướng sắp xếp nếu client được phép chọn thứ tự.

## 8. Page, Slice và danh sách thông thường

`Page<T>` cung cấp tổng số phần tử và tổng số trang. Để tạo các thông tin này, hạ tầng thường cần xác định tổng số kết quả phù hợp với query, có thể phát sinh thêm công việc đếm.

`Slice<T>` tập trung vào nội dung trang hiện tại và thông tin có trang tiếp theo hay không. Nó không yêu cầu tổng số phần tử và tổng số trang. Nếu giao diện chỉ cần nút “Tiếp theo”, `Slice` có thể phù hợp hơn khi repository/adapter hỗ trợ.

| Kiểu kết quả | Nội dung | Metadata tổng số | Khi phù hợp |
|---|---|---|---|
| `List<T>` | Danh sách kết quả | Không có metadata trang | Tập dữ liệu nhỏ hoặc không cần phân trang |
| `Slice<T>` | Một lát dữ liệu | Không yêu cầu tổng số trang/phần tử | Chỉ cần biết có trang tiếp theo |
| `Page<T>` | Một trang dữ liệu | Có tổng số phần tử và tổng số trang | Giao diện cần hiển thị số trang hoặc tổng kết quả |

Không nên chọn `Page` chỉ vì muốn giới hạn số phần tử. Nếu không cần tổng số, hãy đánh giá `Slice` hoặc query có giới hạn để tránh chi phí đếm không cần thiết.

## 9. Giới hạn phân trang theo offset và dữ liệu thay đổi

`PageRequest` biểu diễn phân trang theo page number và page size, thường tương ứng với offset/limit. Cách này dễ hiểu và phù hợp với nhiều màn hình quản trị. Tuy nhiên, khi dữ liệu thay đổi giữa hai request, offset có thể làm kết quả dịch chuyển.

Ví dụ:

1. Request đầu đọc trang 0 với 20 phần tử.
2. Trước khi client đọc trang 1, một bản ghi mới được thêm vào đầu danh sách đã sắp xếp.
3. Request trang 1 dùng offset 20; một phần tử từng nằm cuối trang 0 có thể bị lặp ở trang 1.

Ngược lại, nếu một bản ghi trước offset bị xóa, một phần tử có thể bị bỏ qua. Sort ổn định giúp tránh thứ tự không xác định khi giá trị bằng nhau, nhưng không loại bỏ hoàn toàn sự dịch chuyển do dữ liệu thay đổi.

Với luồng dữ liệu thay đổi liên tục hoặc tập dữ liệu rất lớn, hãy cân nhắc cursor/keyset pagination nếu backend và repository hỗ trợ. Keyset pagination dùng giá trị của bản ghi cuối trang trước làm điểm tiếp tục, thay vì bỏ qua một số lượng phần tử lớn theo offset. Đây là chiến lược khác với `PageRequest` truyền thống và cần query có thứ tự cùng điều kiện tiếp tục phù hợp.

## 10. Chi phí và khả năng hỗ trợ của KeyValue adapter

`Pageable` và `Page` là abstraction ở tầng Spring Data. Chúng không đảm bảo adapter thực hiện phân trang ở backend. Một số implementation có thể đẩy sort, offset và limit xuống backend; implementation khác có thể phải đọc nhiều value, lọc, sắp xếp rồi cắt trang trong bộ nhớ.

Với `MapKeyValueAdapter`, dữ liệu nằm trong Map của tiến trình. Cần đánh giá số lượng value trong keyspace, chi phí quét và sắp xếp, cũng như chi phí tính tổng số kết quả. Không nên suy ra Map có index theo các thuộc tính entity hoặc hỗ trợ phân trang hiệu quả cho tập dữ liệu lớn.

Trước khi dựa vào phân trang trong production, hãy xác minh:

- Repository factory và query execution hỗ trợ `Pageable` cho method đang dùng.
- Adapter xử lý sort, offset và limit ở tầng nào.
- Cách tính total count có tạo thêm lượt đọc hoặc scan hay không.
- Sort có tiêu chí phân định ổn định, ví dụ ID, hay không.
- Hành vi khi page number vượt quá tổng số trang.
- Kết quả có thể dịch chuyển thế nào khi dữ liệu thay đổi giữa các request.

## 11. Kiểm thử `PageRequest` và `Page`

Nên kiểm thử cả cách tạo yêu cầu và kết quả trả về từ repository:

1. Page number bắt đầu từ 0; `PageRequest.of(0, size)` trả yêu cầu trang đầu.
2. Page number âm và page size không dương bị từ chối hoặc được xử lý theo chính sách service.
3. Page size không vượt quá giới hạn API đã đặt.
4. `Sort` được truyền đúng và có tiêu chí phân định khi cần.
5. `Page.getContent()` chứa đúng các phần tử thuộc trang.
6. `getTotalElements()` và `getTotalPages()` khớp dữ liệu phù hợp với query.
7. `hasNext()`, `hasPrevious()`, `isFirst()` và `isLast()` phản ánh đúng vị trí trang.
8. Trang cuối có thể chứa ít hơn page size; trang vượt phạm vi có thể rỗng.
9. Integration test xác minh adapter thực thi paging và count đúng như ứng dụng mong đợi.

Unit test có thể kiểm tra service tạo `PageRequest` và chuyển metadata thành DTO. Chỉ integration test với adapter/backend thực tế mới xác minh cách query được phân trang, sắp xếp và đếm.

## 12. Ghi nhớ

- `PageRequest` là implementation của `Pageable`, tạo yêu cầu phân trang theo page number bắt đầu từ 0 và page size lớn hơn 0.
- Có thể truyền `Sort` vào `PageRequest.of` để xác định thứ tự; thêm ID làm tiêu chí cuối giúp kết quả ổn định khi các trường chính bằng nhau.
- Repository method nhận `Pageable` và trả `Page<T>` nếu repository infrastructure cùng adapter hỗ trợ kiểu thực thi đó.
- `Page.getContent()` lấy dữ liệu trang; các phương thức `getTotalElements`, `getTotalPages`, `hasNext` và `hasPrevious` cung cấp metadata điều hướng.
- `Page` có thông tin tổng số, có thể tốn thêm công việc đếm; `Slice` phù hợp khi chỉ cần biết có trang tiếp theo.
- Phân trang offset có thể dịch chuyển khi dữ liệu thay đổi giữa các request; sort ổn định không loại bỏ hoàn toàn vấn đề này.
- `Pageable` không đảm bảo adapter phân trang hiệu quả ở backend. Cần kiểm tra query execution, sort, count và chi phí quét của adapter cụ thể.

