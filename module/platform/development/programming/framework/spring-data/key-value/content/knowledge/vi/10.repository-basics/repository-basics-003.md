# Vai trò của các giao diện CRUD và phân trang theo phiên bản

Spring Data Repository cung cấp các giao diện để ứng dụng thao tác với entity qua một hợp đồng thống nhất. **CrudRepository** định nghĩa các thao tác tạo, đọc, cập nhật và xóa cơ bản. **PagingAndSortingRepository** bổ sung khả năng đọc dữ liệu theo trang và sắp xếp. Từ Spring Data 3.0, hai giao diện này được tách độc lập: nếu repository cần cả CRUD lẫn phân trang, hãy kế thừa cả hai.

Khi dùng Spring Data KeyValue với Map adapter, repository giúp service làm việc qua interface thay vì gọi trực tiếp KeyValueTemplate. Tuy nhiên, các khả năng truy vấn và hiệu năng phân trang thực tế còn phụ thuộc vào adapter đang sử dụng.

## Mục tiêu

Sau bài học, bạn có thể:

- Phân biệt Repository, CrudRepository và PagingAndSortingRepository.
- Sử dụng các thao tác CRUD cơ bản qua repository.
- Hiểu thay đổi quan hệ kế thừa giữa CRUD và paging từ Spring Data 3.0.
- Chọn interface phù hợp theo phiên bản Spring Data.
- Đọc kết quả Page và xây dựng yêu cầu phân trang, sắp xếp.
- Nhận biết giới hạn của phân trang khi dùng adapter lưu trữ trong bộ nhớ.

## 1. Repository là hợp đồng truy cập dữ liệu

Spring Data cung cấp các interface ở nhiều mức trừu tượng:

| Interface | Vai trò |
|---|---|
| `Repository<T, ID>` | Interface gốc dùng để nhận diện repository và gắn kiểu entity cùng kiểu ID. |
| `CrudRepository<T, ID>` | Cung cấp các thao tác CRUD cơ bản. |
| `PagingAndSortingRepository<T, ID>` | Cung cấp thao tác đọc theo trang và sắp xếp. |
| `ListCrudRepository<T, ID>` | Biến thể CRUD trả về List thay cho Iterable ở các phương thức tập hợp, có từ Spring Data 3.0. |

`T` là kiểu entity mà repository quản lý; `ID` là kiểu của thuộc tính định danh. Ví dụ Product dùng ID kiểu String:

~~~java
public interface ProductRepository
        extends CrudRepository<Product, String> {
}
~~~

Interface này mô tả hợp đồng thao tác. Spring Data tạo implementation lúc khởi tạo application context thông qua repository infrastructure đã cấu hình.

Với Spring Data KeyValue dùng Map adapter, ứng dụng cần đăng ký Map repository scanning và cung cấp KeyValueTemplate tương ứng. Ví dụ cấu hình cơ bản:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.map.MapKeyValueAdapter;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(basePackages = "com.example.catalog")
public class MapRepositoryConfiguration {

    @Bean
    public KeyValueTemplate keyValueTemplate() {
        return new KeyValueTemplate(new MapKeyValueAdapter());
    }
}
~~~

Tên package trong `basePackages` cần trỏ tới package chứa repository của ứng dụng. Entity vẫn cần metadata phù hợp, chẳng hạn `@Id` và `@KeySpace`, để KeyValue infrastructure xác định keyspace và ID.

## 2. Các thao tác trong CrudRepository

`CrudRepository<T, ID>` cung cấp hợp đồng CRUD phổ biến:

| Phương thức | Mục đích |
|---|---|
| `save(entity)` | Lưu entity; implementation xác định cách chèn hoặc cập nhật theo trạng thái entity. |
| `saveAll(entities)` | Lưu một tập entity. |
| `findById(id)` | Tìm một entity theo ID, trả về Optional. |
| `existsById(id)` | Kiểm tra entity có tồn tại theo ID. |
| `findAll()` | Đọc toàn bộ entity. |
| `findAllById(ids)` | Đọc các entity có ID thuộc tập được truyền vào. |
| `count()` | Đếm entity. |
| `deleteById(id)` | Xóa theo ID. |
| `delete(entity)` | Xóa entity được chỉ định. |
| `deleteAll()` | Xóa tất cả entity thuộc repository. |

Ví dụ repository:

~~~java
import org.springframework.data.repository.CrudRepository;

public interface ProductRepository
        extends CrudRepository<Product, String> {
}
~~~

Service sử dụng repository:

~~~java
import java.util.Optional;

import org.springframework.stereotype.Service;

@Service
public class ProductService {

    private final ProductRepository products;

    public ProductService(ProductRepository products) {
        this.products = products;
    }

    public Optional<Product> find(String id) {
        return products.findById(id);
    }

    public Product save(Product product) {
        return products.save(product);
    }

    public boolean exists(String id) {
        return products.existsById(id);
    }

    public void delete(String id) {
        products.deleteById(id);
    }
}
~~~

Service phụ thuộc vào interface repository. Việc tạo implementation, gọi KeyValueTemplate và ủy quyền tới adapter do Spring Data quản lý.

### save khác insert như thế nào?

`CrudRepository.save` là hợp đồng lưu entity. Implementation repository có thể quyết định dùng thao tác chèn hay cập nhật dựa trên cơ chế xác định entity mới (`isNew`). Vì vậy, không nên xem `save` là tên khác của `insert`.

Trong KeyValueTemplate, `insert` dành cho việc tạo bản ghi mới và có thể phát sinh lỗi nếu key đã tồn tại. `update` dành cho việc cập nhật bản ghi theo hợp đồng adapter. Khi dùng repository, hãy hiểu cách implementation nhận biết entity mới và lựa chọn thao tác lưu tương ứng.

## 3. PagingAndSortingRepository bổ sung điều gì?

Khi tập dữ liệu lớn, trả toàn bộ entity bằng `findAll()` có thể tốn bộ nhớ và thời gian. `PagingAndSortingRepository<T, ID>` bổ sung hai dạng truy cập:

- `findAll(Sort sort)`: lấy dữ liệu theo thứ tự sắp xếp.
- `findAll(Pageable pageable)`: lấy một trang dữ liệu.

Ví dụ khai báo repository có phân trang:

~~~java
import org.springframework.data.repository.PagingAndSortingRepository;

public interface ProductPagingRepository
        extends PagingAndSortingRepository<Product, String> {
}
~~~

Trong ứng dụng thực tế, interface này có thể được kết hợp với CrudRepository để có cả hai nhóm chức năng, tùy phiên bản Spring Data.

### Tạo yêu cầu phân trang

`PageRequest` là một implementation của `Pageable`. Số trang bắt đầu từ 0:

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

Page<Product> page = repository.findAll(pageable);
~~~

Ví dụ trên yêu cầu trang đầu tiên, tối đa 20 sản phẩm, sắp xếp theo thuộc tính `name` tăng dần.

- Trang đầu có index `0`.
- Trang tiếp theo có index `1`.
- Kích thước trang là `20`.
- Sort chỉ định thuộc tính và hướng sắp xếp.

### Đọc kết quả Page

`Page<T>` chứa nội dung của trang cùng thông tin về toàn bộ kết quả:

~~~java
List<Product> content = page.getContent();

long totalElements = page.getTotalElements();
int totalPages = page.getTotalPages();
int currentPage = page.getNumber();
int pageSize = page.getSize();

boolean hasNext = page.hasNext();
~~~

| Phương thức | Ý nghĩa |
|---|---|
| `getContent()` | Danh sách entity của trang hiện tại. |
| `getTotalElements()` | Tổng số entity phù hợp với truy vấn. |
| `getTotalPages()` | Tổng số trang. |
| `getNumber()` | Index trang hiện tại, bắt đầu từ 0. |
| `getSize()` | Kích thước trang được yêu cầu. |
| `getNumberOfElements()` | Số phần tử thực tế trong trang hiện tại. |
| `hasNext()` | Còn trang tiếp theo hay không. |
| `hasPrevious()` | Có trang trước hay không. |

Nếu không có dữ liệu, `getContent()` là danh sách rỗng. Không nên giả định trang đầu luôn có đủ số phần tử bằng page size.

## 4. Thay đổi quan trọng từ Spring Data 3.0

Một thay đổi cần chú ý khi nâng cấp là quan hệ kế thừa giữa `PagingAndSortingRepository` và `CrudRepository`.

### Trước Spring Data 3.0 (ví dụ Spring Data 2.x)

`PagingAndSortingRepository` kế thừa `CrudRepository`. Vì vậy, chỉ cần kế thừa PagingAndSortingRepository là repository có cả CRUD và paging/sorting.

~~~java
// Spring Data 2.x
public interface ProductRepository
        extends PagingAndSortingRepository<Product, String> {
}
~~~

### Từ Spring Data 3.0 trở đi

`PagingAndSortingRepository` không còn kế thừa `CrudRepository`. Hai interface độc lập để ứng dụng có thể chọn đúng năng lực cần dùng.

Nếu cần cả CRUD và paging/sorting, khai báo cả hai:

~~~java
// Spring Data 3.x+
import org.springframework.data.repository.CrudRepository;
import org.springframework.data.repository.PagingAndSortingRepository;

public interface ProductRepository
        extends CrudRepository<Product, String>,
                PagingAndSortingRepository<Product, String> {
}
~~~

Nếu chỉ cần paging và sorting, có thể chỉ kế thừa `PagingAndSortingRepository`. Nếu chỉ cần CRUD, chỉ kế thừa `CrudRepository`.

### ListCrudRepository trong Spring Data 3.0+

Spring Data 3.0 bổ sung `ListCrudRepository` cho ứng dụng muốn các phương thức trả về tập hợp dưới dạng `List` thay vì `Iterable`.

~~~java
import org.springframework.data.repository.ListCrudRepository;
import org.springframework.data.repository.PagingAndSortingRepository;

public interface ProductRepository
        extends ListCrudRepository<Product, String>,
                PagingAndSortingRepository<Product, String> {
}
~~~

`ListCrudRepository` cung cấp CRUD với kiểu trả về List cho các thao tác tập hợp. `PagingAndSortingRepository` vẫn cung cấp phương thức nhận `Pageable` và `Sort`. Việc kết hợp này tránh phải chuyển đổi Iterable sang List thủ công ở các phương thức CRUD tương ứng.

### Bảng chọn interface theo phiên bản

| Nhu cầu | Spring Data 2.x | Spring Data 3.x trở lên |
|---|---|---|
| Chỉ CRUD | `CrudRepository` | `CrudRepository` hoặc `ListCrudRepository` |
| Chỉ paging/sorting | `PagingAndSortingRepository` | `PagingAndSortingRepository` |
| CRUD + paging/sorting | `PagingAndSortingRepository` | Kế thừa cả `CrudRepository` và `PagingAndSortingRepository` |
| CRUD trả List + paging/sorting | Tự chuyển đổi từ Iterable nếu cần | `ListCrudRepository` + `PagingAndSortingRepository` |

Hãy xem phiên bản Spring Data Commons thực tế trong dependency tree hoặc dependency management của dự án. Không nên suy ra chính xác API chỉ từ phiên bản Java hoặc tên Spring Framework.

## 5. Sắp xếp dữ liệu với Sort

`Sort` biểu diễn thứ tự kết quả. Có thể sắp xếp tăng dần hoặc giảm dần:

~~~java
import org.springframework.data.domain.Sort;

Sort ascending = Sort.by("name");

Sort descending = Sort.by(
    Sort.Order.desc("name")
);

Sort byPriceThenName = Sort.by(
    Sort.Order.asc("price"),
    Sort.Order.asc("name")
);
~~~

Có thể truyền Sort vào repository:

~~~java
Iterable<Product> productsByName =
    repository.findAll(Sort.by(Sort.Direction.ASC, "name"));
~~~

Tên thuộc tính trong Sort cần khớp với thuộc tính entity mà mapping/repository có thể truy cập. Ví dụ, `name` là thuộc tính của Product; `product_name` chỉ hợp lệ nếu đó thực sự là tên thuộc tính được ánh xạ mà repository hỗ trợ.

Nếu sắp xếp theo nhiều thuộc tính, thứ tự khai báo Sort quyết định thứ tự ưu tiên: trước tiên theo thuộc tính thứ nhất, khi bằng nhau mới xét thuộc tính tiếp theo.

## 6. Phân trang và sắp xếp với Map adapter

MapKeyValueAdapter lưu dữ liệu trong bộ nhớ. Repository abstraction có thể cung cấp API phân trang và sắp xếp, nhưng không nên mặc định rằng mọi adapter đều thực hiện truy vấn theo cùng cách hoặc có cùng hiệu năng.

Với một kho trong bộ nhớ, implementation có thể phải duyệt tập dữ liệu, sắp xếp rồi lấy phần tử của trang. Vì vậy:

- Page size nhỏ không có nghĩa adapter chỉ phải đọc đúng số phần tử đó.
- Sort có thể cần so sánh nhiều value trước khi tạo trang.
- Việc tạo Page có thể cần biết tổng số phần tử phù hợp.
- Chi phí phụ thuộc kích thước dữ liệu, cách adapter thực thi truy vấn và comparator/mapping.

Trong kho dữ liệu chuyên dụng, adapter có thể đẩy việc sort và paging xuống hệ thống lưu trữ. Với Map adapter, hãy xem đây là cách thực hành API và kiểm tra hành vi thực tế, không phải bảo đảm hiệu năng như database có index.

### Ví dụ service trả Page

~~~java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.stereotype.Service;

@Service
public class ProductQueryService {

    private final ProductRepository products;

    public ProductQueryService(ProductRepository products) {
        this.products = products;
    }

    public Page<Product> findProducts(Pageable pageable) {
        return products.findAll(pageable);
    }
}
~~~

Controller hoặc lớp gọi service có thể tạo Pageable từ tham số page, size và sort. Nên giới hạn page size ở ranh giới API để tránh yêu cầu một trang quá lớn.

## 7. Lỗi thường gặp khi dùng repository

**Giả định PagingAndSortingRepository luôn có CRUD.** Điều này đúng với quan hệ kế thừa cũ nhưng không còn đúng từ Spring Data 3.0. Khi nâng cấp, hãy khai báo thêm CrudRepository hoặc ListCrudRepository nếu cần.

**Nhầm Iterable và List.** CrudRepository trả Iterable cho một số thao tác tập hợp. Nếu code cần List, dùng ListCrudRepository trong phiên bản hỗ trợ hoặc chuyển đổi tường minh.

**Dùng page index bắt đầu từ 1.** PageRequest sử dụng index bắt đầu từ 0. Nếu API nhận số trang bắt đầu từ 1, hãy chuyển đổi tại boundary và kiểm tra giá trị âm hoặc bằng 0.

**Không giới hạn page size.** Client có thể yêu cầu page size rất lớn, làm tăng bộ nhớ và thời gian xử lý. Hãy xác thực và đặt giới hạn tối đa.

**Sort theo tên thuộc tính không tồn tại.** Kiểm tra tên property trong entity và các quy tắc mapping của adapter.

**Giả định paging luôn hiệu quả.** Adapter Map có thể phải duyệt hoặc sắp xếp dữ liệu trong bộ nhớ. Cần đo đạc với kích thước dữ liệu dự kiến.

**Dùng CRUD save mà không hiểu entity newness.** Repository implementation quyết định insert hay update dựa trên cơ chế xác định entity mới. Hãy bảo đảm ID và quy tắc `isNew` phù hợp với lifecycle của entity.

## 8. Tự kiểm tra

1. `CrudRepository<T, ID>` cung cấp những nhóm thao tác nào?
2. `PagingAndSortingRepository` bổ sung hai khả năng nào?
3. Tại sao từ Spring Data 3.0 cần kế thừa cả CrudRepository và PagingAndSortingRepository nếu muốn dùng cả CRUD lẫn paging?
4. PageRequest bắt đầu đếm trang từ 0 hay 1?
5. `Page.getTotalElements()` khác `Page.getNumberOfElements()` như thế nào?
6. ListCrudRepository giúp gì so với CrudRepository?
7. Vì sao không nên giả định MapKeyValueAdapter phân trang với chi phí tương đương database có index?

**Gợi ý trả lời:** CRUD gồm tạo/đọc/cập nhật/xóa; paging và sorting là năng lực bổ sung; từ 3.0 hai interface độc lập; page index bắt đầu từ 0; totalElements là tổng kết quả còn numberOfElements là số phần tử trang hiện tại; ListCrudRepository trả List cho các thao tác tập hợp; adapter Map có thể phải duyệt và sắp xếp dữ liệu trong bộ nhớ.

## Kết luận

`CrudRepository` cung cấp hợp đồng CRUD cơ bản, còn `PagingAndSortingRepository` bổ sung phân trang và sắp xếp. Trước Spring Data 3.0, paging repository kế thừa CRUD; từ 3.0, hai interface độc lập nên cần kết hợp cả hai khi ứng dụng cần toàn bộ chức năng. `ListCrudRepository` là lựa chọn trả List cho các thao tác tập hợp trong phiên bản mới. Với Spring Data KeyValue, hãy cấu hình repository infrastructure đúng adapter và đánh giá khả năng paging/sorting theo implementation lưu trữ đang dùng.

