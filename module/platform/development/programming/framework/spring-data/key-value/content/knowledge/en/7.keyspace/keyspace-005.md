# Kế thừa @KeySpace và lọc kết quả theo kiểu đối tượng

Trong Spring Data KeyValue, keyspace là vùng lưu trữ logic mà một loại entity sử dụng. Một entity thường được xác định trong keyspace bằng ID. Khi mô hình có nhiều loại đối tượng liên quan với nhau, ta cần quyết định chúng dùng chung keyspace hay tách riêng, đồng thời xác định cách truy vấn đúng kiểu đối tượng.

`@KeySpace` giúp đặt tên keyspace cho entity. Khi đặt annotation ở một lớp cơ sở, các lớp entity kế thừa có thể dùng chung không gian lưu trữ theo cơ chế phân giải keyspace của Spring Data. Khi cần tách một loại con, lớp đó có thể khai báo keyspace riêng. Khi truy vấn, kiểu entity truyền vào `KeyValueTemplate` hoặc `KeyValueOperations` cho biết loại đối tượng mà thao tác hướng tới; adapter cần thực hiện đúng việc ánh xạ và lọc theo kiểu.

## 1. Keyspace, ID và kiểu đối tượng là ba khái niệm khác nhau

Một bản ghi trong mô hình KeyValue có thể được hình dung bằng ba thông tin:

- **Keyspace:** nhóm dữ liệu mà entity thuộc về, ví dụ `catalog`.
- **ID:** khóa định danh bản ghi trong keyspace, ví dụ `book-100`.
- **Kiểu đối tượng:** lớp Java mô tả cấu trúc và hành vi của dữ liệu, ví dụ `Book` hoặc `Device`.

Keyspace và ID xác định vị trí lưu trữ. Kiểu đối tượng cho biết dữ liệu cần được ánh xạ thành loại entity nào và có thể được dùng để giới hạn tập kết quả.

Nếu hai lớp dùng chung keyspace, ID của chúng phải được quản lý trong cùng phạm vi định danh. Ví dụ, nếu `Book` và `Device` cùng dùng keyspace `catalog`, hai đối tượng không nên cùng sử dụng ID `100` nếu adapter lưu theo cặp (keyspace, ID), vì chúng có thể ghi đè cùng một mục.

Ngược lại, nếu `Book` dùng keyspace `books` và `Device` dùng keyspace `devices`, mỗi keyspace có thể có ID `100` mà không va chạm với keyspace còn lại.

## 2. Đặt @KeySpace trên lớp cơ sở

Giả sử cửa hàng có nhiều loại mục trong danh mục: sách và thiết bị. Cả hai loại đều có ID, tên và trạng thái kích hoạt. Có thể tạo một lớp cơ sở chứa phần dữ liệu chung:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("catalog")
public abstract class CatalogEntry {

    @Id
    private String id;

    private String name;
    private boolean active;

    protected CatalogEntry() {
    }

    protected CatalogEntry(String id, String name, boolean active) {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("ID không được để trống");
        }
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("Tên không được để trống");
        }

        this.id = id.trim();
        this.name = name.trim();
        this.active = active;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public boolean isActive() {
        return active;
    }
}
~~~

Lớp `Book` kế thừa các trường chung:

~~~java
public class Book extends CatalogEntry {

    private String author;

    protected Book() {
    }

    public Book(String id, String name, boolean active, String author) {
        super(id, name, active);
        this.author = author;
    }

    public String getAuthor() {
        return author;
    }
}
~~~

Lớp `Device` cũng kế thừa `CatalogEntry`:

~~~java
public class Device extends CatalogEntry {

    private String manufacturer;

    protected Device() {
    }

    public Device(
            String id,
            String name,
            boolean active,
            String manufacturer) {
        super(id, name, active);
        this.manufacturer = manufacturer;
    }

    public String getManufacturer() {
        return manufacturer;
    }
}
~~~

Với cách tổ chức này, keyspace `catalog` mô tả một nhóm dữ liệu có chung mục đích quản lý. Các entity con giữ những thuộc tính riêng của từng loại. Cách dùng lớp cơ sở giúp tránh lặp lại metadata keyspace ở từng lớp, đồng thời thể hiện mối quan hệ giữa các loại entity.

Khi sử dụng kế thừa annotation, cần lưu ý cơ chế phân giải annotation của Spring Data và cách resolver đang được cấu hình. Đặt `@KeySpace` trên một lớp cơ sở là cách phù hợp cho mô hình kế thừa lớp; nếu dùng interface, proxy hoặc một resolver tùy chỉnh, hãy kiểm tra kết quả phân giải thực tế thay vì giả định mọi loại kế thừa đều có cùng hành vi.

## 3. Ghi đè keyspace ở lớp con khi cần tách dữ liệu

Không phải mọi lớp con đều cần chia sẻ cùng keyspace. Ví dụ, nếu sách cần được quản lý trong một vùng riêng, có thể khai báo keyspace trực tiếp trên lớp con:

~~~java
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("books")
public class Book extends CatalogEntry {
    // Các trường và phương thức riêng của Book
}
~~~

Khi lớp con có annotation keyspace riêng, cấu hình trực tiếp này thể hiện chủ đích tách loại dữ liệu đó. Cần kiểm tra resolver đang dùng có ưu tiên annotation trên lớp cụ thể so với metadata của lớp cha hay không; với resolver annotation-based tiêu chuẩn, metadata cụ thể của entity là nơi cần xem đầu tiên khi xác định keyspace.

Có hai mô hình phổ biến:

| Mô hình | Cách khai báo | Hệ quả |
|---|---|---|
| Dùng chung keyspace | Đặt `@KeySpace("catalog")` ở lớp cơ sở | Các loại con cùng thuộc một nhóm lưu trữ; cần quản lý ID chung |
| Tách keyspace | Mỗi lớp con khai báo tên riêng | Các loại dữ liệu có vùng lưu trữ độc lập; ID có thể trùng giữa các keyspace |

Chọn theo ranh giới dữ liệu và cách truy vấn. Nếu các loại đối tượng luôn được quản lý cùng một tập và cần truy vấn xuyên loại, keyspace chung có thể phù hợp. Nếu chúng có vòng đời, quyền truy cập hoặc chính sách lưu trữ khác nhau, tách keyspace thường dễ kiểm soát hơn.

## 4. Khai báo repository theo kiểu entity

Có thể tạo repository riêng cho từng lớp con dù chúng cùng dùng một keyspace:

~~~java
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface BookRepository extends KeyValueRepository<Book, String> {
}

public interface DeviceRepository extends KeyValueRepository<Device, String> {
}
~~~

Trong dự án thực tế, đặt mỗi interface public vào file Java riêng tương ứng với tên interface.

Kiểu generic đầu tiên của `KeyValueRepository` là entity mà repository quản lý; kiểu thứ hai là kiểu ID. Nhờ khai báo này, các phương thức như `findById`, `save` và `deleteById` làm việc với kiểu cụ thể.

~~~java
Book book = new Book(
    "book-100",
    "Spring Data căn bản",
    true,
    "Nguyễn An"
);

Device device = new Device(
    "device-200",
    "Bàn phím cơ",
    true,
    "KeyWorks"
);

bookRepository.save(book);
deviceRepository.save(device);
~~~

Nếu hai repository cùng phân giải đến keyspace `catalog`, chúng đang thao tác trên cùng một vùng lưu trữ logic. Vì vậy, phải tránh trùng ID giữa các loại entity, trừ khi adapter hoặc thiết kế khóa có cơ chế phân biệt rõ ràng.

Một cách đơn giản là dùng tiền tố theo loại như `book-100` và `device-200`. Trong hệ thống nhiều tenant, ID có thể chứa tenant hoặc một mã định danh duy nhất toàn cục, nhưng cần chuẩn hóa cách tạo khóa để mọi đường ghi đều tuân theo cùng quy tắc.

## 5. Lọc kết quả theo kiểu đối tượng khi truy vấn

`KeyValueOperations` và `KeyValueTemplate` có các thao tác truy vấn nhận kiểu entity làm tham số. Ví dụ, khi cần lấy các sách đang kích hoạt trong keyspace được phân giải từ `Book.class`, có thể tạo query và truyền kiểu đích:

~~~java
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.query.Criteria;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

import java.util.List;

public class CatalogReader {

    private final KeyValueOperations operations;

    public CatalogReader(KeyValueOperations operations) {
        this.operations = operations;
    }

    public List<Book> findActiveBooks() {
        KeyValueQuery<?> query = new KeyValueQuery<>(
            Criteria.where("active").is(true)
        );

        Iterable<Book> results = operations.find(query, Book.class);

        return toList(results);
    }

    private List<Book> toList(Iterable<Book> results) {
        java.util.ArrayList<Book> books = new java.util.ArrayList<>();
        results.forEach(books::add);
        return books;
    }
}
~~~

Trong lời gọi `find(query, Book.class)`, `Book.class` xác định kiểu entity mà thao tác truy vấn hướng tới. Template dùng thông tin kiểu để phân giải keyspace và chuyển kết quả theo mô hình entity. Với keyspace có nhiều loại đối tượng, adapter phải hỗ trợ lọc hoặc ánh xạ kết quả theo kiểu được yêu cầu. Không nên giả định một adapter tùy chỉnh sẽ tự lọc đúng nếu hợp đồng triển khai của nó chỉ trả toàn bộ giá trị trong keyspace.

Nếu muốn lấy thiết bị, dùng cùng cách truy vấn nhưng truyền `Device.class`. Việc chọn kiểu ở lời gọi giúp mã gọi nhận được kết quả có kiểu rõ ràng và tránh ép kiểu thủ công sau khi lấy toàn bộ đối tượng.

## 6. Vì sao cần lọc theo kiểu?

Giả sử keyspace `catalog` chứa cả `Book` và `Device`. Nếu một thao tác trả về tất cả giá trị mà không kiểm tra kiểu, mã xử lý có thể gặp các vấn đề:

- Caller mong đợi `Book` nhưng nhận một `Device`.
- Mã gọi phải tự kiểm tra `instanceof` và ép kiểu.
- Một thay đổi mô hình có thể làm xuất hiện lỗi ép kiểu ở nơi không liên quan.
- Khó giới hạn truy vấn và chuyển đổi theo metadata của đúng entity.

Một adapter hỗ trợ lọc kiểu cần bảo đảm các kết quả trả về tương thích với kiểu được yêu cầu. Nếu dùng Map adapter, hãy xác minh hành vi với phiên bản Spring Data đang dùng và viết kiểm thử có cả hai lớp trong cùng keyspace. Nếu tự viết adapter, kiểm tra kiểu trước khi chuyển đổi hoặc trả kết quả; không trả một đối tượng không tương thích với kiểu generic mà API khai báo.

Ví dụ kiểm thử về mặt hành vi:

~~~java
Book book = new Book("book-1", "Sách A", true, "Tác giả A");
Device device = new Device("device-1", "Thiết bị B", true, "Maker B");

bookRepository.save(book);
deviceRepository.save(device);

// Truy vấn theo kiểu Book chỉ trả các kết quả Book.
List<Book> books = catalogReader.findActiveBooks();
~~~

Kiểm thử nên xác nhận kết quả chỉ chứa `Book`, không chứa `Device`, và query vẫn trả đúng dữ liệu khi có nhiều loại entity trong cùng keyspace. Cũng nên kiểm tra hành vi khi một lớp con ghi đè keyspace để chắc chắn truy vấn được đưa đến đúng vùng lưu trữ.

## 7. Keyspace chung trong mô hình nhiều tenant

Trong ứng dụng nhiều tenant, có thể chọn một keyspace cho mỗi tenant hoặc dùng chung keyspace rồi đưa tenant vào ID. Hai cách có đánh đổi khác nhau.

| Cách tổ chức | Ví dụ | Điểm cần cân nhắc |
|---|---|---|
| Keyspace riêng theo tenant | `catalog_tenant_a`, `catalog_tenant_b` | Dễ cô lập vùng lưu trữ logic, nhưng số keyspace tăng theo số tenant |
| Keyspace chung, ID có tenant | `catalog` với ID `tenant-a:book-100` | Ít keyspace hơn, nhưng mọi đường truy vấn phải giới hạn tenant |
| Keyspace riêng theo loại và tenant | `books_tenant_a`, `devices_tenant_a` | Phân chia rõ, nhưng cần quy tắc đặt tên và quản lý số lượng nhất quán |

Dù chọn cách nào, tenant phải được xác định từ ngữ cảnh đã xác thực, không tin trực tiếp một giá trị tenant tùy ý từ request. Tầng dịch vụ cần áp dụng tenant scope cho cả đọc, cập nhật và xóa. Keyspace hoặc ID có chứa tenant không tự thay thế kiểm tra quyền truy cập.

Với Map adapter cục bộ, phân chia theo tenant chỉ là quy ước tổ chức trong một tiến trình. Nó không tạo ra ranh giới bảo mật hoặc cách ly vật lý giữa tenant. Nếu yêu cầu cô lập nghiêm ngặt, cần thiết kế adapter và kho lưu trữ có hỗ trợ cơ chế tương ứng.

## 8. Những lỗi thiết kế thường gặp

**Dùng chung keyspace nhưng trùng ID.** Hai lớp con ghi cùng một ID vào một keyspace có thể ghi đè cùng vị trí. Hãy dùng ID duy nhất trong phạm vi keyspace hoặc tách keyspace.

**Cho rằng tên lớp quyết định keyspace trong mọi trường hợp.** Nếu entity có `@KeySpace` hoặc dùng resolver tùy chỉnh, tên keyspace được phân giải theo cấu hình đó. Hãy kiểm tra kết quả thực tế thay vì suy ra từ tên Java class.

**Giả định mọi adapter tự lọc subtype.** Tham số kiểu trong API truy vấn xác định kiểu đích, nhưng adapter tùy chỉnh phải thực thi hợp đồng lọc và chuyển đổi phù hợp. Viết kiểm thử với nhiều kiểu đối tượng cùng keyspace.

**Dùng tenant ID không đáng tin cậy.** Mọi truy vấn phải ràng buộc tenant theo principal hoặc ngữ cảnh đã xác thực; không dùng dữ liệu client gửi lên làm căn cứ phân quyền duy nhất.

**Thay đổi keyspace mà không di chuyển dữ liệu.** Đổi tên keyspace làm ứng dụng đọc ở vùng mới trong khi dữ liệu cũ vẫn nằm ở vùng cũ. Nếu dữ liệu cần giữ lại, phải có kế hoạch migration hoặc đọc song song/chuyển đổi theo từng giai đoạn.

## 9. Checklist thiết kế và kiểm thử

- [ ] Xác định những entity nào có chung ranh giới dữ liệu.
- [ ] Đặt `@KeySpace` ở lớp cơ sở khi các lớp con thực sự chia sẻ một keyspace.
- [ ] Khai báo keyspace riêng ở lớp con khi cần tách vòng đời hoặc chính sách lưu trữ.
- [ ] Kiểm tra resolver phân giải annotation cho lớp kế thừa và lớp ghi đè.
- [ ] Bảo đảm ID duy nhất trong phạm vi keyspace được chia sẻ.
- [ ] Khai báo repository theo kiểu entity cụ thể.
- [ ] Truyền đúng kiểu entity khi gọi `KeyValueOperations.find(query, type)`.
- [ ] Kiểm thử lọc kết quả với nhiều loại entity cùng keyspace.
- [ ] Ràng buộc tenant ở tầng dịch vụ cho mọi thao tác đọc/ghi/xóa.
- [ ] Có kế hoạch migration khi đổi tên hoặc phân chia lại keyspace.

Thiết kế keyspace tốt giúp nhóm dữ liệu phản ánh đúng ranh giới miền, tránh va chạm ID và hỗ trợ truy vấn theo kiểu entity rõ ràng. Khi kết hợp keyspace kế thừa với lọc kiểu tại thao tác truy vấn, ứng dụng có thể tổ chức nhiều loại entity liên quan trong cùng một vùng lưu trữ mà vẫn giữ được hợp đồng kiểu dữ liệu ở tầng sử dụng.

