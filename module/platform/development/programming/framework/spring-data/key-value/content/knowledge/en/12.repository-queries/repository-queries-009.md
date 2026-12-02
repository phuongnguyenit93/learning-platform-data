# Giới hạn, phân trang và các kiểu trả về được hỗ trợ theo phiên bản

Repository của Spring Data KeyValue cung cấp các thao tác đọc theo ID, đọc danh sách, sắp xếp và phân trang. Tuy nhiên, không phải mọi kiểu trả về được Spring Data Commons nhận diện đều được mọi store hỗ trợ. Khi thiết kế query method, cần xem đồng thời phiên bản Spring Data, interface repository, QueryCreator/QueryEngine và khả năng của adapter.

Bài này tập trung vào Map-backed KeyValue repository và các hợp đồng repository phổ biến. Những kiểu trả về hoặc tính năng được đánh dấu phụ thuộc store cần được kiểm tra với phiên bản adapter thực tế trước khi đưa vào ứng dụng.

## 1. Phân biệt các kiểu kết quả

Một query method có thể trả về một entity, một tập kết quả hoặc một cấu trúc có metadata phân trang.

| Kiểu trả về | Ý nghĩa | Điều cần lưu ý |
|---|---|---|
| `Product` | Một entity duy nhất | Phải có tối đa một kết quả; không có kết quả trả về `null`, nhiều kết quả gây lỗi kích thước kết quả |
| `Optional<Product>` | Có hoặc không có một entity | Không có kết quả trả về `Optional.empty()`; nhiều kết quả vẫn là lỗi |
| `List<Product>` | Danh sách kết quả | Phù hợp khi cần duyệt hoặc xử lý cả tập kết quả; có thể chiếm nhiều bộ nhớ |
| `Iterable<Product>` / `Collection<Product>` | Tập kết quả có thể duyệt | Là kiểu trả về truyền thống của nhiều repository API |
| `Page<Product>` | Một trang kèm tổng số phần tử và số trang | Cần tham số `Pageable`; thường cần truy vấn đếm |
| `Slice<Product>` | Một lát dữ liệu và thông tin còn trang tiếp theo hay không | Cần `Pageable`; không cung cấp tổng số phần tử toàn bộ |
| `Stream<Product>` | Luồng xử lý kết quả | Chỉ dùng khi store hỗ trợ; cần đóng stream |
| `Streamable<Product>` | Wrapper tiện dụng trên tập kết quả | Không đồng nghĩa với truy vấn streaming từ backend |

Các kiểu như `Mono`, `Flux`, `Window`, `Future` và `CompletableFuture` còn phụ thuộc hạ tầng reactive, scrolling hoặc asynchronous. Việc Spring Data Commons nhận diện một kiểu trả về không bảo đảm Map repository có thể thực thi kiểu đó.

## 2. API repository cơ bản và phân trang

`KeyValueRepository<T, ID>` cung cấp CRUD cùng các thao tác sắp xếp và phân trang. Ví dụ:

~~~java
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface ProductRepository
        extends KeyValueRepository<Product, String> {
}
~~~

Có thể yêu cầu một trang bằng `Pageable`:

~~~java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;

Pageable pageable = PageRequest.of(
    0,
    20,
    Sort.by(Sort.Direction.ASC, "name")
);

Page<Product> page = productRepository.findAll(pageable);

List<Product> products = page.getContent();
long totalProducts = page.getTotalElements();
int totalPages = page.getTotalPages();
~~~

`PageRequest.of(page, size)` dùng chỉ số trang bắt đầu từ 0. Ví dụ trên lấy trang đầu tiên, tối đa 20 sản phẩm, sắp xếp theo tên tăng dần.

`findAll(Pageable)` trả về `Page<T>`, bao gồm nội dung trang và metadata tổng số. Trong triển khai KeyValue repository, thao tác phân trang sử dụng vùng dữ liệu được giới hạn và đếm số entity để tạo Page. Với Map-backed store, việc giới hạn số phần tử trả về không có nghĩa Map có chỉ mục như database.

Có thể dùng `Sort` nếu chỉ cần sắp xếp:

~~~java
List<Product> products = productRepository.findAll(
    Sort.by(Sort.Direction.DESC, "price")
);
~~~

Hãy bảo đảm thuộc tính dùng để sort tồn tại trên entity và query engine/adapter hỗ trợ cách truy cập thuộc tính đó.

## 3. Phân trang cho query method

Query method có thể nhận `Pageable` để áp dụng phân trang động cho điều kiện được tạo từ tên method:

~~~java
import java.util.List;

import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Slice;
import org.springframework.data.domain.Sort;

public interface ProductRepository
        extends KeyValueRepository<Product, String> {

    Page<Product> findByActiveTrue(Pageable pageable);

    Slice<Product> findByCategory(String category, Pageable pageable);

    List<Product> findByActiveTrue(Pageable pageable);

    List<Product> findByCategory(String category, Sort sort);
}
~~~

Ba kiểu trả về đầu tiên minh họa các lựa chọn khác nhau khi có `Pageable`:

- `Page<Product>` trả nội dung trang cùng tổng số phần tử và tổng số trang.
- `Slice<Product>` chỉ cho biết có trang tiếp theo hay không.
- `List<Product>` trả nội dung của khoảng được yêu cầu mà không tạo metadata Page.

Không khai báo đồng thời `Pageable` và `Sort` trong cùng một query method. `Pageable` đã có thể chứa thông tin sắp xếp. Tương tự, không kết hợp `Pageable` với `Limit`, vì cả hai cùng quy định giới hạn số kết quả.

Các ví dụ trên phụ thuộc khả năng query method của store. Với Map repository, hãy chạy integration test trên đúng phiên bản Spring Data KeyValue và adapter được cấu hình để xác nhận kiểu trả về, sort và phân trang được thực thi đúng.

## 4. Page và Slice khác nhau thế nào?

`Page` và `Slice` đều giới hạn số kết quả trả về, nhưng cung cấp lượng metadata khác nhau.

| Tiêu chí | Page | Slice |
|---|---|---|
| Nội dung trang hiện tại | Có | Có |
| Tổng số phần tử | Có | Không |
| Tổng số trang | Có | Không |
| Kiểm tra có trang tiếp theo | Có | Có |
| Nhu cầu truy vấn count | Thường có | Không cần count toàn bộ |
| Khi nên dùng | Giao diện cần hiển thị tổng số trang | Duyệt tuần tự, chỉ cần biết còn dữ liệu hay không |

Ví dụ lấy một Page:

~~~java
Page<Product> page = productRepository.findByActiveTrue(
    PageRequest.of(0, 20)
);

System.out.println("Số sản phẩm: " + page.getTotalElements());
System.out.println("Số trang: " + page.getTotalPages());
~~~

Ví dụ duyệt các Slice:

~~~java
Pageable pageable = PageRequest.of(0, 100);
Slice<Product> slice;

do {
    slice = productRepository.findByActiveTrue(pageable);

    slice.getContent().forEach(this::process);

    pageable = slice.nextPageable();
} while (slice.hasNext());
~~~

Với Page, tổng số phần tử có thể cần một thao tác count bổ sung. Với Map adapter, thao tác đếm thường phải duyệt dữ liệu trong keyspace, nên có thể tốn thời gian khi số lượng entity lớn. Slice tránh yêu cầu đếm toàn bộ, nhưng vẫn cần query engine thực hiện giới hạn và xác định xem còn phần tử tiếp theo hay không.

## 5. Giới hạn kết quả bằng First, Top và Limit

Nếu chỉ cần một số lượng kết quả tối đa, có thể dùng các từ khóa `First` hoặc `Top` trong tên method:

~~~java
public interface ProductRepository
        extends KeyValueRepository<Product, String> {

    Product findFirstByOrderByPriceAsc();

    List<Product> findTop10ByActiveTrueOrderByPriceDesc();

    List<Product> findFirst5ByCategoryOrderByNameAsc(String category);
}
~~~

Nếu không ghi số sau `First` hoặc `Top`, giới hạn mặc định là một kết quả. Có thể kết hợp với `Pageable`; giới hạn Top/First đặt trần kết quả, còn Pageable có thể yêu cầu một phần nhỏ hơn trong giới hạn đó.

Từ Spring Data 3.2, `Limit` là kiểu tham số chuyên biệt để giới hạn số kết quả:

~~~java
import org.springframework.data.domain.Limit;

List<Product> findByActiveTrue(Limit limit);

// Gọi:
List<Product> firstTen = productRepository.findByActiveTrue(
    Limit.of(10)
);
~~~

`Limit.unlimited()` biểu thị không giới hạn. Không kết hợp `Limit` với `First` hoặc `Top` trong cùng một query method; chọn một cách mô tả giới hạn. Ở các phiên bản trước 3.2, dùng `First` hoặc `Top` thay cho kiểu `Limit`.

## 6. Thay đổi kiểu trả về theo phiên bản Spring Data

Một thay đổi quan trọng xuất hiện từ Spring Data 3.0 là các repository interface trả về List được bổ sung, đồng thời các interface phân trang và CRUD được tách rời hơn.

| Phiên bản | Hợp đồng repository liên quan | Ảnh hưởng thường thấy |
|---|---|---|
| Spring Data 2.x | `KeyValueRepository` kế thừa `PagingAndSortingRepository`; interface này kế thừa `CrudRepository` | Các phương thức nhiều kết quả cơ bản thường trả về `Iterable`; `findAll(Pageable)` trả về `Page` |
| Spring Data 3.0+ | Có `ListCrudRepository` và `ListPagingAndSortingRepository`; `PagingAndSortingRepository` không còn tự kế thừa CRUD | `KeyValueRepository` kết hợp các interface List để trả `List` ở các thao tác danh sách; khi tự ghép interface, phải khai báo cả CRUD nếu cần |
| Spring Data 3.2+ | Bổ sung kiểu `Limit` cho query method | Có thể truyền giới hạn bằng `Limit.of(n)` hoặc `Limit.unlimited()` |
| Spring Data 4.x | Tiếp tục dùng các interface List và query infrastructure mới hơn | Kiểm tra chính xác kiểu trả về và tính năng scrolling theo module/adapter |

Trong Spring Data KeyValue 2.7, `KeyValueRepository<T, ID>` kế thừa `PagingAndSortingRepository<T, ID>`; vì vậy nó nhận các thao tác CRUD qua quan hệ kế thừa và trả `Iterable` ở các API danh sách truyền thống.

Từ Spring Data 3.x, `KeyValueRepository` kế thừa `ListCrudRepository<T, ID>` và `ListPagingAndSortingRepository<T, ID>`. Các API như `findAll()`, `findAllById(...)` và `findAll(Sort)` trả `List`. `findAll(Pageable)` vẫn trả `Page`, vì `ListPagingAndSortingRepository` chỉ thay đổi kiểu trả về ở những phương thức danh sách có thể dùng List.

Nếu tự định nghĩa repository chỉ kế thừa `PagingAndSortingRepository` trên Spring Data 3.0+, repository đó không tự có các phương thức `save`, `findById` và `delete`. Khi cần cả hai nhóm chức năng, hãy kế thừa thêm `CrudRepository` hoặc `ListCrudRepository`. `KeyValueRepository` tiêu chuẩn đã kết hợp sẵn các nhóm interface này.

Ví dụ interface tự ghép cho Spring Data 3.x trở lên:

~~~java
import org.springframework.data.repository.ListCrudRepository;
import org.springframework.data.repository.PagingAndSortingRepository;

public interface ProductRepository
        extends ListCrudRepository<Product, String>,
                PagingAndSortingRepository<Product, String> {
}
~~~

Không nên sao chép interface này nếu đã có thể kế thừa trực tiếp `KeyValueRepository`. Ví dụ chỉ cho thấy cách kết hợp hai nhóm chức năng khi cần tự chọn hợp đồng repository.

## 7. Các kiểu trả về cần kiểm tra theo store

Spring Data Commons định nghĩa nhiều kiểu trả về tổng quát, nhưng tài liệu yêu cầu kiểm tra danh sách hỗ trợ riêng của từng store. Với Spring Data KeyValue, hãy phân biệt các nhóm sau:

| Kiểu | Cách dùng | Lưu ý cho KeyValue/Map |
|---|---|---|
| Entity hoặc `Optional<T>` | Một kết quả | Phù hợp truy vấn duy nhất; nhiều kết quả là lỗi |
| `List<T>`, `Iterable<T>`, `Collection<T>` | Nhiều kết quả | Phù hợp thao tác đồng bộ; có thể materialize toàn bộ dữ liệu |
| `Page<T>` | Trang có tổng số | Cần Pageable và khả năng count |
| `Slice<T>` | Trang không có tổng số | Cần Pageable và hỗ trợ xác định phần tử tiếp theo |
| `Stream<T>` | Xử lý kết quả theo luồng | Chỉ dùng khi module/store hỗ trợ; đóng stream bằng try-with-resources |
| `Streamable<T>` | Wrapper cho tập kết quả | Không bảo đảm đọc lazy từ Map |
| `Future<T>`, `CompletableFuture<T>` | Truy vấn bất đồng bộ | Cần `@Async` và cấu hình Spring asynchronous execution |
| `Mono<T>`, `Flux<T>` | Truy vấn reactive | Cần repository và store reactive; Map KeyValue đồng bộ không tự trở thành reactive |
| `Window<T>` | Duyệt kết quả bằng scrolling | Chỉ dùng nếu module/adapter triển khai scroll query tương ứng |

Không chọn `Stream<T>` chỉ để tránh tải nhiều dữ liệu vào heap nếu Map adapter đã tạo danh sách hoặc duyệt toàn bộ Map trước khi trả kết quả. Tương tự, không dùng `Flux<T>` trên repository đồng bộ rồi kỳ vọng có backpressure hoặc I/O non-blocking.

Các wrapper kiểu `Page`, `Slice`, `Stream` và reactive type là hợp đồng ở tầng repository. Hiệu quả thực tế phụ thuộc adapter có thể thực thi query theo cách tương ứng hay không.

## 8. Giới hạn hiệu năng của phân trang trong Map store

Phân trang giúp giới hạn số phần tử trả về cho caller, nhưng không tự tạo index. Với Map-backed store:

- **Đọc danh sách lớn:** `findAll()` có thể materialize nhiều entity vào bộ nhớ.
- **Sort:** engine có thể cần duyệt và sắp xếp các phần tử trong keyspace.
- **Page:** ngoài việc lấy nội dung trang còn có thể cần đếm tổng số phần tử.
- **Offset lớn:** để tới trang xa, engine có thể phải bỏ qua nhiều mục trước khi tạo kết quả.
- **Stream:** nếu adapter không có cursor hoặc cơ chế lazy riêng, kiểu trả về Stream không làm giảm lượng dữ liệu đã được đọc vào bộ nhớ.

Với dữ liệu nhỏ hoặc dùng trong học tập, Map store tiện lợi và đơn giản. Khi dữ liệu tăng, hãy đo thời gian query, số phần tử trong keyspace và heap sử dụng. Nếu ứng dụng cần phân trang hiệu quả trên tập dữ liệu lớn, hãy chọn adapter/kho lưu trữ có chỉ mục, cursor hoặc cơ chế truy vấn phù hợp.

## 9. Những kết hợp tham số không hợp lệ

Một số tham số đặc biệt không nên xuất hiện cùng nhau:

| Kết hợp | Lý do |
|---|---|
| `Pageable` và `Sort` | Pageable đã chứa Sort |
| `Pageable` và `Limit` | Pageable đã chứa giới hạn kích thước trang |
| `Limit` và `Top/First` | Hai cơ chế cùng mô tả giới hạn kết quả |
| Nhiều tham số `Pageable`/`Sort`/`Limit` trong một method | Query method chỉ nhận một tham số cho từng vai trò đặc biệt |

Các tham số này cần giá trị không null. Khi muốn không áp dụng một giới hạn hoặc sắp xếp cụ thể, dùng `Pageable.unpaged()`, `Sort.unsorted()` hoặc `Limit.unlimited()` nếu phiên bản đang dùng có hỗ trợ kiểu Limit.

## 10. Kiểm thử kiểu trả về và phân trang

Không chỉ kiểm tra nội dung query; hãy kiểm tra cả metadata và số phần tử trả về:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;

class ProductRepositoryTest {

    private ProductRepository products;

    @Test
    void returnsPageWithExpectedContentAndTotal() {
        products.save(new Product("p-1", "Bàn phím", true));
        products.save(new Product("p-2", "Chuột", true));
        products.save(new Product("p-3", "Màn hình", false));

        Page<Product> page = products.findAll(
            PageRequest.of(0, 2)
        );

        assertThat(page.getContent()).hasSize(2);
        assertThat(page.getTotalElements()).isEqualTo(3);
        assertThat(page.getTotalPages()).isEqualTo(2);
    }
}
~~~

Ví dụ giả định repository đã được cấu hình với adapter hỗ trợ phân trang. Khi viết test cho derived query, nên thêm dữ liệu khớp và không khớp điều kiện để xác nhận Page/Slice chỉ chứa kết quả đúng. Đồng thời kiểm tra trang cuối, trang rỗng, sort và limit.

Các kiểm tra nên có:

1. `findAll(Pageable)` trả đúng nội dung trang và tổng số.
2. `findBy...(Pageable)` áp dụng điều kiện trước khi phân trang.
3. `Slice` báo đúng `hasNext()`.
4. `List` với Pageable chỉ trả vùng dữ liệu yêu cầu.
5. `Sort` sắp xếp theo đúng thuộc tính và hướng.
6. `Top/First` và `Limit` không vượt giới hạn.
7. Kiểu trả về không được hỗ trợ bị phát hiện trong lúc tạo repository hoặc khi chạy test.

## 11. Checklist lựa chọn API theo phiên bản

- [ ] Kiểm tra Spring Data KeyValue và Spring Data Commons đang dùng thuộc release train nào.
- [ ] Xác định repository kế thừa `KeyValueRepository`, `CrudRepository` hay các fragment riêng.
- [ ] Với Spring Data 2.x, hiểu các API collection truyền thống thường trả `Iterable`.
- [ ] Với Spring Data 3.0+, kiểm tra các API List từ `ListCrudRepository` và `ListPagingAndSortingRepository`.
- [ ] Dùng `Page<T>` khi cần tổng số; dùng `Slice<T>` khi chỉ cần biết còn trang tiếp theo.
- [ ] Dùng `Limit` từ Spring Data 3.2 trở lên; dùng `Top/First` khi cần tương thích bản cũ hơn.
- [ ] Xác nhận QueryCreator/QueryEngine và adapter hỗ trợ tham số sort, Pageable và kiểu trả về dự kiến.
- [ ] Không mặc định Stream, Window hoặc reactive type được hỗ trợ trên Map store.
- [ ] Đo hiệu năng khi keyspace lớn và có sort, count hoặc offset cao.
- [ ] Viết test xác nhận nội dung, metadata và giới hạn kết quả.

Khi lựa chọn kiểu trả về theo đúng phiên bản và khả năng của adapter, repository thể hiện rõ mức thông tin mà caller cần. `Page` cung cấp tổng số, `Slice` hỗ trợ duyệt từng phần, `List` đơn giản cho tập kết quả hữu hạn; còn streaming và reactive chỉ nên dùng khi store thực sự hỗ trợ cách thực thi tương ứng.

## Tài liệu tham khảo

- [Spring Data KeyValue — Core Concepts](https://docs.spring.io/spring-data/keyvalue/reference/repositories/core-concepts.html)
- [Spring Data KeyValue — Defining Query Methods](https://docs.spring.io/spring-data/keyvalue/reference/repositories/query-methods-details.html)
- [Spring Data KeyValue — Repository Query Return Types](https://docs.spring.io/spring-data/keyvalue/reference/repositories/query-return-types-reference.html)
- [KeyValueRepository API](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/keyvalue/repository/KeyValueRepository.html)
- [Announcing ListCrudRepository & Friends for Spring Data 3.0](https://spring.io/blog/2022/02/22/announcing-listcrudrepository-friends-for-spring-data-3-0/)
- [Limit API](https://docs.spring.io/spring-data/commons/reference/api/java/org/springframework/data/domain/Limit.html)

