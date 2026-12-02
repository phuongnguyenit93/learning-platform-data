# Phân biệt tổng số phần tử, kích thước trang và số trang

Khi phân trang trong Spring Data, ba con số thường bị nhầm lẫn là **tổng số phần tử**, **kích thước trang** và **tổng số trang**. Chúng trả lời ba câu hỏi khác nhau:

- **Tổng số phần tử** cho biết có bao nhiêu bản ghi thỏa điều kiện truy vấn.
- **Kích thước trang** cho biết mỗi trang được yêu cầu chứa tối đa bao nhiêu bản ghi.
- **Tổng số trang** cho biết cần bao nhiêu trang để chứa toàn bộ kết quả với kích thước đã chọn.

Spring Data biểu diễn yêu cầu phân trang bằng `Pageable` và kết quả bằng `Page<T>`. Repository có thể nhận `Pageable` để đọc một phần dữ liệu, rồi trả `Page` chứa nội dung hiện tại cùng metadata về tập kết quả.

## Mục tiêu

Sau bài học, bạn có thể:

- Phân biệt `totalElements`, `pageSize`, `totalPages` và số phần tử thực tế của trang.
- Tính số trang từ tổng số phần tử và kích thước trang.
- Tạo yêu cầu phân trang bằng `PageRequest`.
- Đọc metadata từ `Page<T>`.
- Kết hợp sắp xếp với phân trang để có thứ tự kết quả ổn định.
- Nhận biết ảnh hưởng của trang cuối, trang rỗng và dữ liệu thay đổi.
- Hiểu chi phí phân trang khi dùng MapKeyValueAdapter.

## 1. Bốn con số cần phân biệt

Giả sử truy vấn tìm được **47 sản phẩm** và ứng dụng yêu cầu mỗi trang có tối đa **10 sản phẩm**.

| Khái niệm | Giá trị ví dụ | Ý nghĩa |
|---|---:|---|
| Tổng số phần tử (`totalElements`) | 47 | Tổng số sản phẩm thỏa điều kiện |
| Kích thước trang (`pageSize`) | 10 | Số sản phẩm tối đa được yêu cầu trên một trang |
| Tổng số trang (`totalPages`) | 5 | Số trang cần để hiển thị đủ 47 sản phẩm |
| Số phần tử trang hiện tại (`numberOfElements`) | 10 hoặc 7 | Số sản phẩm thực tế được trả về trong trang đang xem |

Kích thước trang là giới hạn yêu cầu, không phải số phần tử luôn có trong mọi trang. Bốn trang đầu trong ví dụ có thể có 10 sản phẩm; trang cuối chỉ còn 7.

### Công thức tính tổng số trang

Với kích thước trang lớn hơn 0:

\[
\text{totalPages} =
\left\lceil
\frac{\text{totalElements}}{\text{pageSize}}
\right\rceil
\]

Ví dụ:

\[
\left\lceil \frac{47}{10} \right\rceil = 5
\]

Nếu tổng số phần tử chia hết cho kích thước trang, không cần thêm trang dư:

\[
\left\lceil \frac{50}{10} \right\rceil = 5
\]

Nếu không có phần tử phù hợp, tổng số trang là 0:

\[
\left\lceil \frac{0}{10} \right\rceil = 0
\]

Trong ứng dụng, hãy để Spring Data cung cấp `getTotalPages()` thay vì tự tính lại khi đã có đối tượng Page.

## 2. PageRequest và Pageable

`Pageable` mô tả yêu cầu đọc một trang. `PageRequest` là một implementation phổ biến để tạo yêu cầu đó.

~~~java
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;

Pageable pageable = PageRequest.of(0, 10);
~~~

Hai tham số lần lượt là:

1. Page index: vị trí trang, bắt đầu từ **0**.
2. Page size: số phần tử tối đa được yêu cầu trong trang.

Do đó:

- `PageRequest.of(0, 10)`: trang đầu tiên, tối đa 10 phần tử.
- `PageRequest.of(1, 10)`: trang thứ hai, tối đa 10 phần tử.
- `PageRequest.of(2, 10)`: trang thứ ba, tối đa 10 phần tử.

Page index bắt đầu từ 0, còn cách đánh số trang hiển thị cho người dùng thường bắt đầu từ 1. Nếu API nhận `page=1` để chỉ trang đầu tiên, controller cần chuyển về index 0 trước khi tạo PageRequest.

### Offset của một trang

Với phân trang theo offset, vị trí bắt đầu được tính bằng:

\[
\text{offset} = \text{pageNumber} \times \text{pageSize}
\]

Ví dụ `PageRequest.of(2, 10)` có offset bằng 20, nghĩa là yêu cầu bắt đầu từ phần tử thứ 21 trong thứ tự kết quả (nếu đếm vị trí từ 1).

Không nên tự truyền offset như page index. PageRequest nhận số trang, sau đó cung cấp offset tương ứng qua `getOffset()`.

## 3. Đọc metadata từ Page

Repository có thể trả về `Page<Product>`:

~~~java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.repository.PagingAndSortingRepository;

public interface ProductRepository
        extends PagingAndSortingRepository<Product, String> {
}

Pageable pageable = PageRequest.of(0, 10);
Page<Product> page = products.findAll(pageable);
~~~

Các phương thức metadata quan trọng:

| Phương thức | Kiểu trả về | Ý nghĩa |
|---|---|---|
| `getTotalElements()` | `long` | Tổng số phần tử phù hợp với truy vấn |
| `getSize()` | `int` | Kích thước trang được yêu cầu |
| `getTotalPages()` | `int` | Tổng số trang |
| `getNumber()` | `int` | Index trang hiện tại, bắt đầu từ 0 |
| `getNumberOfElements()` | `int` | Số phần tử thực tế trong trang hiện tại |
| `getContent()` | `List<T>` | Nội dung của trang hiện tại |
| `getOffset()` | `long` | Offset của trang hiện tại |
| `hasNext()` | `boolean` | Có trang tiếp theo hay không |
| `hasPrevious()` | `boolean` | Có trang trước hay không |
| `isFirst()` | `boolean` | Có phải trang đầu không |
| `isLast()` | `boolean` | Có phải trang cuối không |

Ví dụ đọc các giá trị:

~~~java
long totalElements = page.getTotalElements();
int pageSize = page.getSize();
int totalPages = page.getTotalPages();
int currentPage = page.getNumber();
int currentElementCount = page.getNumberOfElements();

List<Product> content = page.getContent();
~~~

Không nhầm `getSize()` với `getNumberOfElements()`. Một trang cuối có thể có kích thước yêu cầu là 10 nhưng chỉ chứa 7 phần tử.

## 4. Minh họa 47 phần tử với page size 10

Giả sử dữ liệu sau khi lọc và sắp xếp có 47 sản phẩm. Khi chia thành các trang kích thước 10:

Mỗi ô dưới đây biểu diễn một phần tử. Trang cuối chỉ còn 7 phần tử.

| Trang | Page index | Vị trí phần tử | Số phần tử thực tế |
|---:|---:|---:|---:|
| 1 | 0 | 1–10 | 10 |
| 2 | 1 | 11–20 | 10 |
| 3 | 2 | 21–30 | 10 |
| 4 | 3 | 31–40 | 10 |
| 5 | 4 | 41–47 | 7 |

Tổng cộng: **47 phần tử**, **5 trang**, kích thước trang yêu cầu là **10**.

Ở trang cuối:

- `getSize()` trả về 10.
- `getNumberOfElements()` trả về 7.
- `getTotalElements()` trả về 47.
- `getTotalPages()` trả về 5.
- `isLast()` trả về true.

Đây là ví dụ quan trọng để hiểu page size là giới hạn yêu cầu, còn số phần tử thực tế phụ thuộc dữ liệu còn lại.

## 5. Tính toán kết quả trong các trường hợp khác nhau

| Tổng phần tử | Page size | Tổng số trang | Số phần tử trang cuối |
|---:|---:|---:|---:|
| 0 | 10 | 0 | 0 |
| 7 | 10 | 1 | 7 |
| 10 | 10 | 1 | 10 |
| 11 | 10 | 2 | 1 |
| 20 | 10 | 2 | 10 |
| 21 | 10 | 3 | 1 |
| 47 | 10 | 5 | 7 |
| 100 | 25 | 4 | 25 |

Công thức số phần tử trang cuối khi tổng số phần tử lớn hơn 0:

\[
\text{lastPageElements} =
\text{totalElements}
-
(\text{totalPages}-1)\times\text{pageSize}
\]

Ví dụ với 47 phần tử và page size 10:

\[
47 - (5-1)\times 10 = 7
\]

Nếu tổng phần tử chia hết cho page size, trang cuối có đủ phần tử theo kích thước yêu cầu.

## 6. Kết hợp Sort với Pageable

Phân trang thường cần thứ tự rõ ràng để các phần tử không thay đổi vị trí tùy ý giữa các lần đọc. Có thể truyền Sort khi tạo PageRequest:

~~~java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;

Sort sort = Sort.by(
    Sort.Order.asc("name"),
    Sort.Order.asc("id")
);

Pageable pageable = PageRequest.of(0, 10, sort);

Page<Product> page = products.findAll(pageable);
~~~

Ví dụ sắp xếp theo tên tăng dần, sau đó theo ID tăng dần.

### Vì sao nên có tiêu chí phụ?

Nếu nhiều sản phẩm có cùng tên, chỉ sắp xếp theo `name` có thể tạo ra thứ tự không xác định giữa các sản phẩm bằng nhau. Khi chuyển sang trang tiếp theo, dữ liệu có thể bị lặp hoặc bỏ sót nếu thứ tự giữa các lần truy vấn thay đổi.

Thêm một tiêu chí phụ duy nhất như ID giúp tạo thứ tự xác định hơn:

~~~java
Sort sort = Sort.by(
    Sort.Order.asc("name"),
    Sort.Order.asc("id")
);
~~~

ID cần có giá trị và duy nhất trong phạm vi dữ liệu đang truy vấn. Cách sắp xếp này giúp phân trang offset ổn định hơn khi dữ liệu không thay đổi.

### Thứ tự xử lý

Về mặt logic, truy vấn phân trang thường gồm các bước:

1. Áp dụng điều kiện lọc để xác định tập phần tử phù hợp.
2. Sắp xếp tập kết quả theo Sort.
3. Chọn đoạn dữ liệu tương ứng với page index và page size.
4. Tạo Page chứa nội dung cùng metadata.

Sort không làm thay đổi tổng số phần tử phù hợp; nó chỉ thay đổi thứ tự. Page size quyết định lượng nội dung lấy ra mỗi lần.

## 7. Phân trang cho truy vấn có điều kiện

Nếu repository có phương thức tìm theo trạng thái, có thể thêm tham số Pageable và trả về Page:

~~~java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.repository.CrudRepository;

public interface ProductRepository
        extends CrudRepository<Product, String> {

    Page<Product> findByStatus(String status, Pageable pageable);
}
~~~

Cách sử dụng:

~~~java
Pageable pageable = PageRequest.of(
    0,
    10,
    Sort.by(Sort.Order.asc("name"), Sort.Order.asc("id"))
);

Page<Product> activeProducts =
    products.findByStatus("ACTIVE", pageable);
~~~

Trong ví dụ này, `totalElements` là tổng số sản phẩm có status ACTIVE, không phải tổng số sản phẩm trong mọi trạng thái. Bộ lọc được áp dụng trước khi phân trang.

Nếu có 47 sản phẩm trong kho nhưng chỉ 23 sản phẩm ACTIVE, với page size 10 thì:

\[
\text{totalPages} = \left\lceil \frac{23}{10} \right\rceil = 3
\]

Metadata Page mô tả tập kết quả của truy vấn sau khi lọc.

## 8. Trang rỗng và page index vượt phạm vi

Có hai trường hợp khác nhau cần xử lý.

**Không có bản ghi phù hợp:** truy vấn có tổng số phần tử bằng 0. Nội dung trang rỗng, `totalElements` bằng 0 và `totalPages` bằng 0.

**Page index vượt phạm vi:** dữ liệu có thể tồn tại nhưng caller yêu cầu trang nằm ngoài phạm vi hiện tại. Ví dụ có 47 phần tử, page size 10 nên index hợp lệ là 0 đến 4; yêu cầu index 5 không có nội dung.

Trong trường hợp thứ hai, cần phân biệt trang rỗng với kho dữ liệu rỗng. Nếu Page implementation cung cấp metadata tổng số phần tử, `totalElements` vẫn cho biết có 47 kết quả phù hợp.

~~~java
Pageable pageable = PageRequest.of(5, 10);
Page<Product> page = products.findAll(pageable);

if (page.isEmpty()) {
    // Trang hiện tại không có phần tử.
}

long total = page.getTotalElements();
~~~

Không nên tự động coi trang rỗng là lỗi 404 nếu API muốn cho phép client yêu cầu một trang chưa có dữ liệu. Quy tắc phản hồi tùy hợp đồng API.

## 9. Dữ liệu thay đổi giữa các lần đọc trang

Phân trang theo page index và offset có thể bị dịch chuyển khi dữ liệu thay đổi.

Ví dụ:

1. Client đọc trang đầu với 10 phần tử.
2. Một sản phẩm mới được chèn vào đầu danh sách đã sắp xếp.
3. Client yêu cầu trang tiếp theo.
4. Một phần tử đã xuất hiện ở trang đầu có thể bị lặp lại ở trang hai, hoặc một phần tử bị đẩy sang vị trí khác.

Thêm sort phụ theo ID giúp thứ tự ổn định khi dữ liệu không đổi, nhưng không ngăn được việc dịch chuyển offset khi có insert hoặc delete giữa các lần đọc.

Với dữ liệu thay đổi thường xuyên, hãy cân nhắc:

- Chấp nhận eventual consistency của các trang và thiết kế giao diện phù hợp.
- Giới hạn thời gian giữa các lần yêu cầu trang.
- Dùng cursor/keyset pagination nếu adapter và API hỗ trợ.
- Dùng snapshot hoặc transaction đọc nhất quán nếu kho dữ liệu cung cấp.

Không nên giả định mọi repository KeyValue đều hỗ trợ cursor pagination. Cần kiểm tra API và khả năng của adapter cụ thể.

## 10. Giới hạn hiệu năng với MapKeyValueAdapter

MapKeyValueAdapter giữ dữ liệu trong bộ nhớ của tiến trình. Repository có thể cung cấp API `Pageable`, nhưng điều đó không bảo đảm adapter chỉ đọc đúng số phần tử của trang.

Để tính Page, implementation có thể cần:

- Duyệt các entity trong keyspace để xác định phần tử phù hợp.
- Đếm tổng số phần tử phù hợp.
- Sắp xếp các kết quả theo yêu cầu.
- Chọn phần tử theo offset và page size.

Do đó, page size bằng 10 không đồng nghĩa với chỉ xử lý 10 object. Với tập dữ liệu lớn, chi phí lọc, đếm và sort vẫn có thể tăng theo kích thước tập dữ liệu.

Trong một database có index phù hợp, hệ thống có thể tận dụng index để lọc và sắp xếp hiệu quả hơn. Với Map adapter, hãy xem phân trang là cách thực hành API và xác minh hiệu năng trên quy mô dữ liệu thực tế.

## 11. Ví dụ service trả metadata phân trang

Service có thể trả Page trực tiếp cho tầng gọi:

~~~java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.stereotype.Service;

@Service
public class ProductQueryService {

    private final ProductRepository products;

    public ProductQueryService(ProductRepository products) {
        this.products = products;
    }

    public Page<Product> findPage(int pageNumber, int pageSize) {
        if (pageNumber < 0) {
            throw new IllegalArgumentException("Page index phải >= 0");
        }

        if (pageSize < 1 || pageSize > 100) {
            throw new IllegalArgumentException(
                "Page size phải nằm trong khoảng 1 đến 100"
            );
        }

        Pageable pageable = PageRequest.of(
            pageNumber,
            pageSize,
            Sort.by(
                Sort.Order.asc("name"),
                Sort.Order.asc("id")
            )
        );

        return products.findAll(pageable);
    }
}
~~~

Tầng API có thể chuyển Page thành DTO chứa nội dung và metadata:

~~~java
public record PageResponse<T>(
    List<T> content,
    long totalElements,
    int pageSize,
    int totalPages,
    int pageNumber,
    int numberOfElements,
    boolean hasNext
) {
}
~~~

Ánh xạ:

~~~java
PageResponse<Product> response = new PageResponse<>(
    page.getContent(),
    page.getTotalElements(),
    page.getSize(),
    page.getTotalPages(),
    page.getNumber(),
    page.getNumberOfElements(),
    page.hasNext()
);
~~~

DTO này giúp client biết tổng số kết quả, kích thước trang, vị trí hiện tại và có thể yêu cầu trang tiếp theo hay không.

## 12. Tự kiểm tra

1. `getTotalElements()` và `getNumberOfElements()` khác nhau thế nào?
2. Nếu có 47 phần tử và page size là 10, tổng số trang là bao nhiêu?
3. Vì sao trang cuối có thể có 7 phần tử dù `getSize()` trả về 10?
4. PageRequest bắt đầu đánh số trang từ 0 hay 1?
5. Sort có làm thay đổi `totalElements` không?
6. Vì sao thêm ID làm tiêu chí sort phụ giúp phân trang ổn định hơn?
7. Trang rỗng do không có kết quả khác gì trang rỗng do page index vượt phạm vi?
8. Vì sao MapKeyValueAdapter có thể phải xử lý nhiều entity dù page size nhỏ?

**Gợi ý trả lời:** totalElements là tổng kết quả còn numberOfElements là số phần tử của trang hiện tại; 47/10 cần 5 trang; trang cuối còn 7 phần tử; page index bắt đầu từ 0; sort chỉ thay đổi thứ tự; ID duy nhất tạo thứ tự xác định hơn; tổng phần tử giúp phân biệt kho rỗng với trang ngoài phạm vi; adapter có thể phải lọc, đếm và sắp xếp cả tập trong bộ nhớ.

## Kết luận

`totalElements` là tổng số bản ghi phù hợp, `pageSize` là số bản ghi tối đa được yêu cầu trong một trang, còn `totalPages` là số trang cần để chứa toàn bộ kết quả. `numberOfElements` cho biết số phần tử thực tế của trang hiện tại, đặc biệt hữu ích khi đọc trang cuối. Hãy dùng Page và Pageable thay vì tự tính metadata, đánh số page index từ 0, sắp xếp theo tiêu chí xác định và đánh giá chi phí lọc, đếm, sort theo adapter thực tế.

