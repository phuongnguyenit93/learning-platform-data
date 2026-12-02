# Phạm vi tác động của xóa một khóa, xóa keyspace và clear toàn adapter

Với Spring Data KeyValue, thao tác xóa có thể tác động ở ba phạm vi khác nhau: một bản ghi theo ID, toàn bộ keyspace của một kiểu entity, hoặc toàn bộ dữ liệu mà adapter đang quản lý. Ba phạm vi này không tương đương. Chọn sai phạm vi có thể làm mất dữ liệu của những loại entity khác đang dùng chung keyspace hoặc cùng adapter.

Trong Map-backed store, dữ liệu thường được tổ chức thành các Map theo keyspace. Mỗi keyspace chứa các mục được định danh bằng ID. Vì vậy, trước khi xóa cần biết entity đang được phân giải về keyspace nào và adapter nào đang phục vụ thao tác đó.

## 1. Mô hình phạm vi lưu trữ

Giả sử ứng dụng có hai loại entity:

- `Book` được lưu trong keyspace `catalog`.
- `Device` cũng được lưu trong keyspace `catalog`.

Có thể hình dung store như sau:

~~~text
MapKeyValueAdapter
└── catalog
    ├── book-100   -> Book
    ├── book-200   -> Book
    ├── device-100 -> Device
    └── device-200 -> Device
~~~

Hai entity minh họa có thể được khai báo cùng keyspace như sau:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("catalog")
class Book {

    @Id
    private String id;

    private String name;

    protected Book() {
    }

    Book(String id, String name) {
        this.id = id;
        this.name = name;
    }
}

@KeySpace("catalog")
class Device {

    @Id
    private String id;

    private String name;

    protected Device() {
    }

    Device(String id, String name) {
        this.id = id;
        this.name = name;
    }
}
~~~

Keyspace là vùng dữ liệu logic; ID xác định một mục trong vùng đó. Nếu hai loại entity cùng keyspace, chúng cùng chia sẻ phạm vi ID. Vì vậy, không nên dùng cùng một ID cho hai đối tượng khác loại nếu adapter lưu theo cặp (keyspace, ID).

Các thao tác xóa tương ứng với ba mức:

| Phạm vi | API tiêu biểu | Phần dữ liệu bị tác động |
|---|---|---|
| Một bản ghi | `delete(id, type)`, `repository.deleteById(id)` | Một ID trong keyspace được phân giải từ kiểu entity |
| Một keyspace | `deleteAllOf(type)`, `repository.deleteAll()` | Toàn bộ keyspace được phân giải từ kiểu entity |
| Toàn adapter | `deleteAll()` trên `KeyValueOperations` | Tất cả keyspace do adapter đó quản lý |

Tên phương thức có thể trông giống nhau giữa repository và template, nhưng phạm vi phụ thuộc vào abstraction được gọi. Cần xác định rõ thao tác đang chạy trên repository, KeyValueOperations hay adapter.

## 2. Xóa một bản ghi theo ID

Để xóa một đối tượng cụ thể, dùng ID cùng kiểu entity để Spring Data phân giải keyspace:

~~~java
import org.springframework.data.keyvalue.core.KeyValueOperations;

public class CatalogCleanup {

    private final KeyValueOperations operations;

    public CatalogCleanup(KeyValueOperations operations) {
        this.operations = operations;
    }

    public void removeBook(String id) {
        operations.delete(id, Book.class);
    }
}
~~~

Lời gọi `delete(id, Book.class)` cho biết cần xóa ID trong keyspace được phân giải từ `Book.class`. Với repository, thao tác tương ứng thường là:

~~~java
bookRepository.deleteById("book-100");
~~~

Nếu `Book` và `Device` cùng dùng keyspace `catalog`, việc xóa `book-100` chỉ xóa mục có ID đó. Những mục khác như `device-100` vẫn tồn tại vì chúng có ID khác.

Nếu ID bị trùng giữa hai loại entity trong cùng keyspace, thao tác ghi có thể ghi đè mục cũ và thao tác xóa theo ID cũng không thể phân biệt loại dữ liệu. Cách khắc phục là bảo đảm ID duy nhất trong phạm vi keyspace hoặc tách các loại entity sang keyspace riêng.

Nên dùng `delete(id, type)` hoặc `deleteById(id)` khi yêu cầu nghiệp vụ chỉ xóa một bản ghi đã xác định. Trước khi gọi, tầng dịch vụ vẫn cần kiểm tra quyền sở hữu hoặc tenant nếu dữ liệu thuộc phạm vi người dùng cụ thể.

## 3. Xóa toàn bộ một keyspace

Khi cần xóa mọi dữ liệu trong một keyspace, dùng `deleteAllOf(type)`:

~~~java
public void removeAllBooksInTheirKeyspace() {
    operations.deleteAllOf(Book.class);
}
~~~

Phương thức nhận kiểu entity, sau đó phân giải keyspace tương ứng. Với Map-backed adapter, thao tác này xóa nội dung của keyspace đó.

Điểm cần đặc biệt chú ý: `deleteAllOf(Book.class)` không có nghĩa là chỉ xóa các đối tượng có runtime type là `Book` nếu `Book` và `Device` cùng được ánh xạ vào một keyspace. Phạm vi xóa là keyspace được phân giải từ kiểu truyền vào. Nếu cả hai lớp cùng dùng `@KeySpace("catalog")`, lệnh trên có thể xóa cả `Device` trong keyspace `catalog`.

Tương tự, với Map repository tiêu chuẩn, `bookRepository.deleteAll()` thường ủy quyền thao tác xóa toàn bộ keyspace được phân giải từ entity mà repository quản lý. Vì vậy, nếu nhiều kiểu entity dùng chung keyspace, hãy xem đây là thao tác xóa cả vùng dùng chung và kiểm tra hành vi của phiên bản adapter đang dùng.

Nếu chỉ muốn xóa các đối tượng Book nhưng giữ Device trong keyspace chung, hãy truy vấn các Book theo kiểu rồi xóa từng ID:

~~~java
public void removeBooksButKeepDevices() {
    Iterable<Book> books = operations.findAll(Book.class);

    for (Book book : books) {
        operations.delete(book.getId(), Book.class);
    }
}
~~~

Cách này dựa vào khả năng truy vấn theo kiểu của adapter. Với adapter tùy chỉnh, cần kiểm thử rằng `findAll(Book.class)` chỉ trả các đối tượng phù hợp. Nếu adapter không hỗ trợ lọc kiểu, phải bổ sung logic lọc an toàn hoặc thiết kế lại ranh giới keyspace trước khi thực hiện xóa hàng loạt.

Một lựa chọn đơn giản hơn cho mô hình dài hạn là tách `Book` và `Device` sang hai keyspace khác nhau nếu chúng thường có chính sách xóa hoặc vòng đời độc lập.

## 4. Clear toàn bộ adapter

Khi cần xóa mọi dữ liệu do một adapter quản lý, dùng thao tác xóa toàn bộ trên `KeyValueOperations`:

~~~java
public void clearEntireStore() {
    operations.deleteAll();
}
~~~

Ở mức adapter, thao tác tương ứng là `clear()`. Với MapKeyValueAdapter, thao tác này xóa toàn bộ nội dung store Map mà adapter đang giữ, bao gồm mọi keyspace.

Ví dụ, nếu adapter đang chứa:

~~~text
catalog
├── book-100
└── device-100

sessions
├── session-a
└── session-b

counters
└── orders
~~~

Sau khi clear adapter, các keyspace `catalog`, `sessions`, `counters` và toàn bộ mục bên trong đều bị xóa khỏi store đó.

Cần phân biệt phạm vi của adapter với phạm vi ứng dụng:

- Nếu nhiều repository và template cùng dùng một adapter, `operations.deleteAll()` có thể ảnh hưởng dữ liệu của tất cả các repository đó.
- Nếu ứng dụng có hai adapter độc lập, clear một adapter không tự động xóa dữ liệu của adapter còn lại.
- Nếu adapter kết nối kho lưu trữ bên ngoài, hành vi `clear` phụ thuộc triển khai adapter; hãy đọc hợp đồng và kiểm thử trước khi dùng.
- Với Map-backed adapter, dữ liệu bị clear chỉ là dữ liệu trong bộ nhớ của adapter. Thao tác này không xóa file cấu hình hoặc dữ liệu ở một kho khác mà adapter không quản lý.

Không nên đặt thao tác clear toàn adapter trong một endpoint thông thường hoặc chạy tự động khi khởi động ứng dụng. Nếu cần làm sạch dữ liệu kiểm thử, hãy giới hạn bằng cấu hình test/profile và dùng store riêng cho test.

## 5. So sánh ba thao tác

| Tiêu chí | Xóa một ID | Xóa keyspace | Clear adapter |
|---|---|---|---|
| API KeyValueOperations | `delete(id, type)` | `deleteAllOf(type)` | `deleteAll()` |
| API repository | `deleteById(id)` | `deleteAll()` | Không có thao tác toàn adapter chuyên biệt trên một repository |
| Phạm vi | Một mục trong keyspace | Tất cả mục trong một keyspace | Tất cả keyspace trong adapter |
| Có ảnh hưởng subtype cùng keyspace? | Chỉ khi ID trùng hoặc dữ liệu bị ghi đè | Có, vì cả keyspace bị xóa | Có, mọi kiểu và keyspace trong adapter |
| Dùng khi | Xóa một bản ghi xác định | Dọn một vùng dữ liệu độc lập | Reset toàn bộ store |

Không suy luận phạm vi chỉ từ tên entity trong lời gọi. `deleteAllOf(Book.class)` dùng kiểu Book để tìm keyspace, còn hành động cuối cùng được thực hiện trên keyspace đó. Nếu keyspace được chia sẻ, phạm vi dữ liệu cũng được chia sẻ.

## 6. Thiết kế keyspace để giới hạn rủi ro xóa

Cách tổ chức keyspace ảnh hưởng trực tiếp đến mức độ an toàn của thao tác xóa. Nếu hai loại dữ liệu có vòng đời khác nhau, nên cân nhắc tách keyspace:

~~~java
@KeySpace("books")
public class Book {
    // ID và các thuộc tính của sách
}

@KeySpace("devices")
public class Device {
    // ID và các thuộc tính của thiết bị
}
~~~

Khi đó:

- `deleteAllOf(Book.class)` chỉ nhắm đến keyspace `books`.
- `deleteAllOf(Device.class)` chỉ nhắm đến keyspace `devices`.
- `deleteAll()` vẫn xóa cả hai nếu chúng thuộc cùng adapter.

Nếu dùng keyspace chung để truy vấn xuyên loại, hãy đặt quy tắc ID duy nhất và xác định trước những ai được phép chạy lệnh xóa toàn keyspace. Không nên dùng thao tác xóa keyspace như một cách lọc theo subtype.

Trong hệ thống multi-tenant, keyspace có thể được chia theo tenant hoặc dùng ID có tenant prefix. Dù chọn cách nào, việc xóa phải xác định tenant từ ngữ cảnh đã xác thực. Xóa keyspace chung chứa nhiều tenant có thể làm mất dữ liệu ngoài phạm vi dự định.

## 7. Vòng đời và tính chất của Map-backed store

Với MapKeyValueAdapter, thao tác xóa diễn ra trên cấu trúc Map trong bộ nhớ của tiến trình. Điều này dẫn đến một số hệ quả:

- **Không có lịch sử xóa tự động:** khi một mục bị xóa khỏi Map, adapter không mặc định giữ bản sao để khôi phục.
- **Không có độ bền qua restart:** nếu tiến trình dừng hoặc adapter được tạo lại, toàn bộ dữ liệu Map có thể mất.
- **Phạm vi theo instance:** mỗi instance ứng dụng có store riêng nếu không dùng một kho chia sẻ.
- **Không mặc định có transaction:** không nên coi một chuỗi xóa nhiều mục là thao tác nguyên tử có thể rollback như một transaction database.
- **Chi phí bộ nhớ:** xóa giúp giải phóng tham chiếu trong Map, nhưng thời điểm heap được thu hồi còn phụ thuộc garbage collector và các tham chiếu khác.

Nếu cần khôi phục, audit hoặc xóa theo chính sách retention, hãy thiết kế cơ chế backup, event log hoặc kho lưu trữ bền vững tương ứng. Map adapter phù hợp cho dữ liệu tạm, kiểm thử hoặc trạng thái có thể tái tạo; nó không tự cung cấp các đặc tính vận hành của một database.

## 8. Kiểm thử đúng phạm vi xóa

Một kiểm thử tốt cần xác nhận cả dữ liệu phải mất và dữ liệu phải còn lại. Ví dụ, khi kiểm tra xóa một key:

~~~java
@Test
void deleteByIdRemovesOnlyTheRequestedEntry() {
    bookRepository.save(new Book("book-1", "Sách A"));
    deviceRepository.save(new Device("device-1", "Thiết bị A"));

    operations.delete("book-1", Book.class);

    assertThat(bookRepository.findById("book-1")).isEmpty();
    assertThat(deviceRepository.findById("device-1")).isPresent();
}
~~~

Với thao tác xóa keyspace, nên kiểm thử trường hợp hai entity cùng keyspace để thấy rõ ảnh hưởng đến subtype còn lại. Với `deleteAll()`, cần tạo dữ liệu ở ít nhất hai keyspace và xác nhận cả hai đều bị xóa. Các bài test này nên dùng adapter/store riêng để không ảnh hưởng dữ liệu của môi trường khác.

Các tình huống tối thiểu nên có:

1. Xóa một ID tồn tại: chỉ bản ghi đó biến mất.
2. Xóa một ID không tồn tại: xác nhận hành vi idempotent theo adapter/repository đang dùng.
3. Xóa toàn keyspace: xác nhận mọi mục trong keyspace bị xóa và keyspace khác còn nguyên.
4. Xóa keyspace được chia sẻ: xác nhận các subtype cùng keyspace bị ảnh hưởng như dự kiến.
5. Clear adapter: xác nhận mọi keyspace trong adapter biến mất.
6. Chạy hai adapter độc lập: clear một adapter không làm thay đổi adapter còn lại.

## 9. Checklist trước khi chạy thao tác xóa

- [ ] Xác định adapter và store nào sẽ nhận thao tác xóa.
- [ ] Kiểm tra entity được phân giải đến keyspace nào.
- [ ] Xác nhận các loại entity khác có đang dùng chung keyspace không.
- [ ] Xác nhận ID là duy nhất trong phạm vi keyspace.
- [ ] Dùng `delete(id, type)` cho một bản ghi cụ thể.
- [ ] Chỉ dùng `deleteAllOf(type)` khi có thể xóa toàn bộ keyspace đó.
- [ ] Chỉ dùng `deleteAll()` khi chủ đích reset toàn bộ adapter.
- [ ] Kiểm thử dữ liệu phải còn lại sau mỗi thao tác xóa.
- [ ] Giới hạn thao tác clear trong môi trường và quyền phù hợp.
- [ ] Có chiến lược phục hồi nếu dữ liệu bị xóa nhầm và cần được bảo toàn.

Khi nắm rõ ba phạm vi này, bạn có thể chọn đúng API xóa trong Spring Data KeyValue. Hãy xem keyspace là đơn vị ảnh hưởng của `deleteAllOf(type)` và adapter là đơn vị ảnh hưởng của `deleteAll()`; đó là hai ranh giới quan trọng nhất để tránh xóa vượt quá dữ liệu dự định.

