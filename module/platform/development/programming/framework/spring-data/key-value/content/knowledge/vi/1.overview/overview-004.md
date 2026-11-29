# Luồng xử lý từ Repository qua Template đến Adapter

Spring Data KeyValue tổ chức việc truy cập dữ liệu theo một chuỗi lớp rõ ràng: ứng dụng gọi **Repository**, Repository chuyển thao tác xuống **KeyValueTemplate**, rồi Template ủy quyền cho **KeyValueAdapter** để đọc hoặc ghi vào nơi lưu trữ thực tế. Mỗi lớp có một trách nhiệm riêng, nhờ đó mã nghiệp vụ có thể làm việc với entity và repository mà không cần phụ thuộc trực tiếp vào cấu trúc của kho khóa–giá trị.

Trong module `SPRING_DATA_KEY_VALUE`, luồng này là nền tảng để hiểu cách entity được gắn với keyspace và key, cách các phương thức repository được thực thi, cũng như vị trí cần mở rộng khi muốn thay Map trong bộ nhớ bằng một adapter khác. `Spring Data KeyValue` cung cấp hạ tầng và hợp đồng truy cập; độ bền dữ liệu, khả năng truy vấn và đặc tính vận hành cuối cùng phụ thuộc vào adapter được cấu hình.

## 1. Ba lớp chính và trách nhiệm của chúng

Một kho khóa–giá trị có thể được hình dung bằng cấu trúc hai cấp:

```text
keyspace
  ├── key A -> value A
  ├── key B -> value B
  └── key C -> value C
```

Keyspace nhóm các bản ghi cùng loại hoặc cùng mục đích. Key định danh một bản ghi bên trong keyspace. Value là đối tượng hoặc dữ liệu mà adapter lưu trữ. Trong Spring Data KeyValue, ba lớp tham gia vào việc ánh xạ cấu trúc này như sau:

| Lớp | Trách nhiệm | Điều mà lớp gọi quan tâm |
|---|---|---|
| Repository | Cung cấp API hướng miền như `save`, `findById`, `deleteById` và các phương thức truy vấn dẫn xuất | Entity, ID và điều kiện truy vấn |
| `KeyValueTemplate` | Điều phối thao tác, sử dụng metadata và mapping để xác định keyspace, ID, kiểu dữ liệu và cách thực hiện truy vấn | Hợp đồng thao tác ở mức Spring Data KeyValue |
| `KeyValueAdapter` | Thực hiện thao tác trên kho dữ liệu cụ thể | Cách lưu, tìm, đếm và xóa dữ liệu trong backend |

`KeyValueOperations` là hợp đồng thao tác mà `KeyValueTemplate` triển khai. Repository có thể dựa vào hợp đồng này thay vì gắn chặt với một adapter cụ thể. `KeyValueAdapter` là điểm nối tới backend; `MapKeyValueAdapter` là một triển khai dùng cấu trúc Map trong bộ nhớ.

## 2. Repository: điểm vào từ mã nghiệp vụ

Repository che giấu phần lớn chi tiết truy cập dữ liệu. Ứng dụng khai báo một interface theo kiểu dữ liệu miền và kiểu ID:

```java
import java.util.List;

import org.springframework.data.repository.CrudRepository;

public interface CustomerRepository
        extends CrudRepository<Customer, String> {

    List<Customer> findByTier(String tier);
}
```

Entity mô tả dữ liệu cần lưu. `@Id` đánh dấu thuộc tính dùng làm key; `@KeySpace` có thể được dùng để khai báo keyspace cho entity:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String email;
    private String tier;

    protected Customer() {
    }

    public Customer(String id, String email, String tier) {
        this.id = id;
        this.email = email;
        this.tier = tier;
    }

    public String getId() {
        return id;
    }

    public String getEmail() {
        return email;
    }

    public String getTier() {
        return tier;
    }
}
```

Khi ứng dụng gọi `customerRepository.save(customer)`, nó chỉ cần biết hợp đồng Repository. Nó không cần biết dữ liệu được lưu trong Map hay trong một backend khác. Tương tự, lời gọi `findById` không phải tự xây dựng thao tác lấy value từ Map.

### Repository được tạo như thế nào?

Spring Data dùng hạ tầng repository để tạo proxy cho interface. Cấu hình repository của module cụ thể đăng ký factory tương ứng; với cấu hình Map, `@EnableMapRepositories` là một cách bật Map repositories. Factory tạo proxy và gắn các thao tác CRUD cơ bản với phần triển khai repository của KeyValue, thường là `SimpleKeyValueRepository`.

Khi proxy nhận một lời gọi, hạ tầng phân loại lời gọi đó:

- Phương thức CRUD đã được định nghĩa trong repository base được chuyển tới phần triển khai CRUD.
- Phương thức truy vấn dẫn xuất như `findByTier` được phân tích từ tên phương thức và tạo thành đối tượng truy vấn phù hợp.
- Phương thức tùy chỉnh được xử lý theo cơ chế mở rộng mà repository đã cấu hình.

Vì vậy, Repository là lớp API dành cho ứng dụng và là nơi Spring Data kết nối phương thức được khai báo với logic thực thi.

## 3. KeyValueTemplate: điều phối thao tác và mapping

`KeyValueTemplate` triển khai `KeyValueOperations` và nhận một `KeyValueAdapter` làm thành phần thực thi lưu trữ. Template đứng giữa Repository và adapter để các lớp phía trên không phải tự quản lý chi tiết backend.

Trong một thao tác, Template phối hợp với metadata của entity và cơ chế mapping của Spring Data để xác định thông tin cần thiết, chẳng hạn:

- **Kiểu entity:** kiểu đối tượng mà thao tác đang đọc hoặc ghi.
- **Keyspace:** vùng dữ liệu chứa các bản ghi của entity.
- **ID:** key dùng để định vị một bản ghi trong keyspace.
- **Kiểu kết quả:** kiểu đối tượng cần trả về sau khi adapter thực hiện thao tác.
- **Thông tin truy vấn:** điều kiện, phân trang hoặc sắp xếp nếu API và adapter đang dùng hỗ trợ.

Template sau đó gọi các thao tác tương ứng trên `KeyValueAdapter`. Với thao tác ghi, adapter nhận keyspace, key và value theo hợp đồng của nó. Với thao tác đọc, adapter trả dữ liệu để Template phối hợp mapping và tạo kết quả ở kiểu mà Repository mong đợi.

Điểm quan trọng là `KeyValueTemplate` không phải một kho dữ liệu độc lập. Nó là lớp điều phối thao tác. Thay adapter có thể thay đổi nơi dữ liệu được lưu mà không buộc mã nghiệp vụ phải thay toàn bộ cách gọi Repository.

### Khi nào gọi Repository, khi nào dùng Template trực tiếp?

Repository phù hợp với mã nghiệp vụ thường ngày vì nó diễn đạt thao tác bằng ngôn ngữ miền và kiểu dữ liệu cụ thể. `KeyValueTemplate` hữu ích khi cần thao tác linh hoạt hơn ở tầng hạ tầng, chẳng hạn một thành phần cần truy cập keyspace động hoặc thực hiện thao tác tổng quát mà không phù hợp với một repository entity cố định.

Nếu dùng Template trực tiếp, thành phần gọi phải hiểu rõ keyspace, ID, kiểu dữ liệu và hợp đồng của thao tác. Vì thế, nên giữ việc sử dụng Template ở tầng cần điều phối lưu trữ; phần lớn dịch vụ nghiệp vụ vẫn nên phụ thuộc vào Repository.

## 4. KeyValueAdapter: cổng kết nối tới nơi lưu trữ

`KeyValueAdapter` định nghĩa hợp đồng mà Template sử dụng để tương tác với backend. Các thao tác ở tầng này tương ứng với những nhu cầu lưu trữ cơ bản như đặt value theo key, lấy value, kiểm tra sự tồn tại, xóa, liệt kê hoặc truy vấn dữ liệu trong một keyspace.

`MapKeyValueAdapter` hiện thực hợp đồng đó bằng Map trong bộ nhớ. Ở mức khái niệm, dữ liệu được tổ chức thành các nhóm keyspace, mỗi nhóm chứa các cặp key–value. Adapter chuyển yêu cầu từ Template thành thao tác trên cấu trúc Map tương ứng.

Ví dụ, khi lưu một `Customer` có ID là `C-100` trong keyspace `customers`, adapter cần đặt value tại vị trí tương ứng với cặp `(customers, C-100)`. Khi tìm lại theo ID, adapter tra cứu cùng keyspace và key đó. Cách tổ chức cụ thể bên trong adapter thuộc về triển khai; Repository không cần truy cập trực tiếp vào Map.

Một adapter khác có thể chuyển cùng yêu cầu sang một kho lưu trữ riêng. Adapter đó phải thực hiện đúng hợp đồng mà Template trông đợi, bao gồm cả cách diễn giải truy vấn và cách trả kết quả. Đây là ranh giới mở rộng quan trọng của Spring Data KeyValue.

## 5. Theo dấu một thao tác ghi

Xét đoạn mã sau:

```java
Customer customer = new Customer(
        "C-100",
        "linh@example.com",
        "VIP"
);

Customer saved = customerRepository.save(customer);
```

Luồng xử lý có thể mô tả theo các bước:

1. Ứng dụng gọi `save` trên `CustomerRepository`.
2. Repository proxy nhận lời gọi và chuyển thao tác tới phần triển khai CRUD của KeyValue repository.
3. Phần triển khai repository sử dụng `KeyValueOperations` để yêu cầu lưu entity.
4. `KeyValueTemplate` xác định metadata của `Customer`, bao gồm keyspace `customers` và ID `C-100`.
5. Template gọi thao tác ghi tương ứng trên `KeyValueAdapter`.
6. Adapter thực hiện việc đặt value vào backend. Với `MapKeyValueAdapter`, thao tác diễn ra trên Map trong bộ nhớ.
7. Kết quả được trả ngược qua Template và Repository về cho ứng dụng.

```mermaid
sequenceDiagram
    participant App as Application
    participant Repo as Repository Proxy
    participant Base as KeyValue Repository
    participant Template as KeyValueTemplate
    participant Adapter as KeyValueAdapter
    participant Store as Backend

    App->>Repo: save(customer)
    Repo->>Base: dispatch CRUD call
    Base->>Template: yêu cầu lưu entity
    Template->>Template: đọc metadata, keyspace, ID
    Template->>Adapter: thao tác ghi(keyspace, ID, value)
    Adapter->>Store: ghi dữ liệu
    Store-->>Adapter: kết quả thao tác
    Adapter-->>Template: kết quả
    Template-->>Base: entity đã xử lý
    Base-->>Repo: kết quả save
    Repo-->>App: saved customer
```

Sơ đồ thể hiện ranh giới trách nhiệm. Tên thao tác nội bộ và chi tiết chuyển đổi có thể khác theo phiên bản Spring Data hoặc adapter, nhưng hướng phụ thuộc vẫn là Repository → Template → Adapter → backend.

## 6. Theo dấu thao tác đọc và truy vấn

### Tìm theo ID

Khi gọi:

```java
import java.util.Optional;

Optional<Customer> result = customerRepository.findById("C-100");
```

Repository chuyển yêu cầu tìm kiếm xuống Template cùng thông tin entity. Template xác định keyspace và kiểu dữ liệu, sau đó yêu cầu adapter lấy value theo key `C-100`. Nếu có dữ liệu, kết quả được ánh xạ về `Customer` và trả lên dưới dạng `Optional`; nếu không có, Repository trả `Optional.empty()`.

### Truy vấn dẫn xuất

Với phương thức:

```java
List<Customer> findByTier(String tier);
```

Spring Data phân tích tên phương thức để nhận diện thuộc tính `tier` và điều kiện tìm kiếm tương ứng. Hạ tầng repository tạo đối tượng truy vấn, rồi chuyển yêu cầu đó qua `KeyValueOperations`. Template chuyển tiếp truy vấn tới adapter để tìm các value phù hợp trong keyspace `customers`. Kết quả được chuyển về kiểu `Customer` và trả thành danh sách.

Khả năng thực thi truy vấn phụ thuộc vào query abstraction và năng lực của adapter. Một adapter có thể hỗ trợ nhiều phép lọc hiệu quả; adapter đơn giản có thể phải duyệt dữ liệu trong keyspace. Vì vậy, không nên suy ra rằng mọi truy vấn dẫn xuất đều có chi phí hoặc khả năng tối ưu giống nhau trên mọi backend.

### Xóa theo ID

Với `customerRepository.deleteById("C-100")`, Repository chuyển yêu cầu xóa xuống Template. Template xác định keyspace và ID, sau đó adapter xóa value tương ứng. Khi thao tác kết thúc, lời gọi quay lại ứng dụng. Cách xử lý ID không tồn tại và lỗi backend phụ thuộc hợp đồng cụ thể của thao tác cùng triển khai adapter.

## 7. Bảng tổng hợp luồng thao tác

| Yêu cầu từ ứng dụng | Repository xử lý | Template điều phối | Adapter thực hiện |
|---|---|---|---|
| `save(entity)` | Nhận entity và gọi API lưu trữ | Xác định metadata, keyspace và ID; điều phối ghi | Đặt value theo key trong keyspace |
| `findById(id)` | Nhận ID và kiểu entity | Xác định keyspace, yêu cầu đọc và ánh xạ kết quả | Lấy value theo key |
| `findByTier(value)` | Phân tích phương thức truy vấn dẫn xuất | Chuyển truy vấn cùng keyspace và kiểu kết quả | Tìm các value thỏa điều kiện theo năng lực adapter |
| `deleteById(id)` | Nhận yêu cầu xóa | Xác định keyspace và ID, điều phối xóa | Xóa value theo key |

Luồng chung có thể tóm tắt như sau:

```text
Mã nghiệp vụ
    |
    v
Repository proxy
    |
    v
Repository implementation / query execution
    |
    v
KeyValueOperations
    |
    v
KeyValueTemplate
    |
    v
KeyValueAdapter
    |
    v
Backend (Map hoặc kho lưu trữ khác)
```

Kết quả đọc đi ngược từ backend qua Adapter và Template, sau đó được Repository trả về cho ứng dụng.

## 8. Mở rộng bằng adapter khác

Khi muốn thay Map trong bộ nhớ bằng một backend khác, điểm mở rộng nằm ở `KeyValueAdapter` và cấu hình tạo `KeyValueTemplate`/repository tương ứng. Một adapter tùy chỉnh cần giải quyết các trách nhiệm sau:

1. Ánh xạ keyspace và key của Spring Data sang cách định danh trong backend.
2. Thực hiện các thao tác đọc, ghi, kiểm tra, xóa và đếm theo hợp đồng adapter.
3. Diễn giải hoặc chuyển tiếp truy vấn mà Template gửi xuống; xác định rõ những kiểu điều kiện mà backend hỗ trợ.
4. Chuyển lỗi backend thành lỗi phù hợp với tầng truy cập dữ liệu và giữ nhất quán cách báo lỗi.
5. Xử lý kết quả sao cho Template có thể ánh xạ về kiểu entity được yêu cầu.

Sau khi có adapter, cấu hình hạ tầng cần cung cấp adapter đó cho Template và kết nối repository factory với Template tương ứng. Tên lớp cấu hình và cách đăng ký bean phụ thuộc vào module tích hợp và phiên bản Spring Data đang sử dụng.

Không nên xem việc triển khai một vài thao tác `put` và `get` là đủ để có một adapter hoàn chỉnh. Cần xem xét cả truy vấn, xóa, đếm, liệt kê keyspace, hành vi khi key không tồn tại và cách xử lý lỗi. Nếu backend không hỗ trợ một khả năng truy vấn nào đó, giới hạn ấy cần được thể hiện rõ trong adapter và thiết kế repository.

## 9. Cách xác định lỗi nằm ở lớp nào

Khi thao tác repository không cho kết quả mong đợi, có thể lần theo chuỗi phụ thuộc:

| Triệu chứng | Lớp cần kiểm tra trước | Nội dung cần xác minh |
|---|---|---|
| Repository không được tạo | Repository configuration/factory | Cấu hình bật repository, package scan và adapter/Template được đăng ký |
| Đọc không thấy bản ghi vừa lưu | Entity metadata và Template | ID thực tế, keyspace, metadata của entity và giá trị truyền khi lưu/đọc có khớp nhau không |
| Truy vấn dẫn xuất không trả kết quả | Query execution và adapter | Tên thuộc tính, điều kiện được phân tích, cách adapter diễn giải truy vấn và dữ liệu trong keyspace |
| Backend báo lỗi khi đọc hoặc ghi | Adapter | Kết nối, kiểu dữ liệu, thao tác backend và ánh xạ ngoại lệ |
| Kết quả không đúng kiểu entity | Template và mapping | Kiểu domain được yêu cầu, metadata và cách chuyển đổi kết quả |

Việc kiểm tra theo từng lớp giúp khoanh vùng nguyên nhân. Chẳng hạn, nếu `findById` không tìm thấy bản ghi, cần xác minh keyspace và ID trước khi kết luận adapter làm mất dữ liệu. Nếu CRUD hoạt động nhưng truy vấn dẫn xuất sai, cần kiểm tra cách query được chuyển xuống adapter.

## 10. Giới hạn cần hiểu khi dùng MapKeyValueAdapter

`MapKeyValueAdapter` hữu ích cho học tập, thử nghiệm và các tình huống dữ liệu tạm thời trong bộ nhớ. Dữ liệu của Map không tự trở thành dữ liệu bền vững sau khi tiến trình dừng. Khởi động lại ứng dụng thường đồng nghĩa với việc trạng thái Map trong tiến trình cũ không còn.

Vòng đời dữ liệu gắn với vòng đời của adapter và Map mà adapter sử dụng. Khi ứng dụng khởi tạo hạ tầng KeyValue, adapter sẵn sàng nhận các thao tác từ Template; trong thời gian ứng dụng chạy, các thao tác lưu, đọc, cập nhật và xóa thay đổi trạng thái Map. Khi tiến trình kết thúc, trạng thái trong bộ nhớ không được tự động ghi thành dữ liệu bền vững. Một lần khởi động mới tạo trạng thái bộ nhớ mới, trừ khi ứng dụng có cơ chế nạp dữ liệu riêng.

Ngoài độ bền, các đặc tính như chia sẻ dữ liệu giữa nhiều instance, đồng bộ đồng thời, chỉ mục, truy vấn tối ưu, giao dịch và khả năng mở rộng đều phụ thuộc vào adapter/backend. Không nên suy rộng hành vi của Map adapter thành cam kết chung của toàn bộ Spring Data KeyValue.

Kiến trúc Repository → Template → Adapter giúp thay đổi backend mà giữ được phần lớn API ở tầng ứng dụng, nhưng không làm các backend trở nên tương đương. Khi thay adapter, cần đánh giá lại ngữ nghĩa truy vấn, hiệu năng, độ bền, tính nhất quán và cách xử lý lỗi.

## 11. Ghi nhớ

- Repository là API hướng miền mà ứng dụng sử dụng; Spring Data tạo proxy để kết nối các lời gọi với phần thực thi tương ứng.
- `KeyValueTemplate` triển khai `KeyValueOperations`, điều phối thao tác và sử dụng metadata để làm việc với keyspace, ID và kiểu entity.
- `KeyValueAdapter` là ranh giới giao tiếp với backend. `MapKeyValueAdapter` là một triển khai lưu dữ liệu trong Map ở bộ nhớ.
- Thao tác ghi, đọc, truy vấn và xóa đều đi qua chuỗi Repository → Template → Adapter.
- Adapter quyết định đặc tính lưu trữ thực tế. Map adapter phù hợp để học và thử nghiệm, nhưng không cung cấp độ bền dữ liệu sau khi tiến trình kết thúc.

