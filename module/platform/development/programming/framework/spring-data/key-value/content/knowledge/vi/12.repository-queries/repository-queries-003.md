# Truy vấn bằng điều kiện bằng, phủ định, And và Or

Trong module **SPRING_DATA_KEY_VALUE**, repository không chỉ cung cấp các thao tác CRUD theo ID. Spring Data còn có thể phân tích tên phương thức truy vấn để tạo điều kiện tìm kiếm dựa trên thuộc tính entity. Với Spring Data KeyValue, ta có thể khai báo các phương thức như `findByStatus`, `findByStatusNot`, `findByFirstNameAndLastName` hoặc `findByFirstNameOrLastName` trong repository.

Tên phương thức thể hiện thuộc tính và phép kết hợp; tham số truyền vào cung cấp giá trị cần so sánh. Spring Data phân tích tên phương thức khi tạo repository và chuyển điều kiện thành truy vấn cho adapter. Cú pháp method name cần khớp tên thuộc tính của entity, còn khả năng thực thi và hiệu năng phụ thuộc adapter đang sử dụng.

## 1. Truy vấn dẫn xuất từ tên phương thức

Derived query là truy vấn được Spring Data suy ra từ tên phương thức repository. Thay vì tự tạo `KeyValueQuery` và `Criteria` trong từng service, ta đặt điều kiện ngay trong tên phương thức.

Ví dụ, entity `Person` có các thuộc tính `firstName`, `lastName`, `status` và `active`:

```java
@KeySpace("people")
public class Person {

    @Id
    private String id;

    private String firstName;
    private String lastName;
    private String status;
    private boolean active;

    protected Person() {
    }

    public Person(String id, String firstName, String lastName,
                  String status, boolean active) {
        this.id = id;
        this.firstName = firstName;
        this.lastName = lastName;
        this.status = status;
        this.active = active;
    }

    public String getId() {
        return id;
    }

    public String getFirstName() {
        return firstName;
    }

    public String getLastName() {
        return lastName;
    }
}
```

Repository có thể khai báo các phương thức truy vấn theo thuộc tính:

```java
public interface PersonRepository
        extends KeyValueRepository<Person, String> {

    Iterable<Person> findByFirstName(String firstName);

    Iterable<Person> findByStatus(String status);

    Iterable<Person> findByStatusNot(String status);

    Iterable<Person> findByFirstNameAndLastName(
            String firstName, String lastName);

    Iterable<Person> findByFirstNameOrLastName(
            String firstName, String lastName);
}
```

Các phương thức này được khai báo thêm bên cạnh CRUD kế thừa từ `KeyValueRepository`. `Person` là kiểu entity, `String` là kiểu ID; các kiểu tham số của query phải phù hợp với thuộc tính tương ứng.

## 2. Điều kiện bằng với tên phương thức `findBy...`

Điều kiện bằng là dạng truy vấn dẫn xuất đơn giản nhất. Phần sau `By` chỉ ra thuộc tính cần so sánh; tham số đầu tiên tương ứng với thuộc tính đó.

```java
Iterable<Person> findByFirstName(String firstName);
```

Spring Data hiểu phương thức trên là tìm những `Person` có `firstName` bằng giá trị `firstName` được truyền vào.

Ví dụ gọi repository:

```java
Iterable<Person> people = personRepository.findByFirstName("Lan");
```

Tương tự, có thể tìm theo trạng thái:

```java
Iterable<Person> findByStatus(String status);

Iterable<Person> activePeople = personRepository.findByStatus("ACTIVE");
```

Tên thuộc tính trong method name phải khớp với property của entity. Nếu entity có `firstName`, dùng `findByFirstName`; không tùy tiện dùng tên cột hoặc tên hiển thị như `findByFirst_name`.

## 3. Điều kiện phủ định với `Not`

Thêm từ khóa `Not` sau tên thuộc tính để tạo điều kiện khác giá trị được truyền vào:

```java
Iterable<Person> findByStatusNot(String status);
```

Gọi phương thức:

```java
Iterable<Person> notActive =
        personRepository.findByStatusNot("ACTIVE");
```

Về ý nghĩa, truy vấn yêu cầu `status` khác `ACTIVE`. Từ khóa `Not` là toán tử trong tên phương thức; nó không phải một thuộc tính entity và cũng không phải một lời gọi Java riêng.

Không nhầm `Not` với điều kiện kiểm tra null. Ví dụ `findByStatusNot("ACTIVE")` diễn đạt phép phủ định giá trị truyền vào; cách xử lý field không tồn tại hoặc có giá trị null phụ thuộc query engine và adapter. Nếu nghiệp vụ cần kiểm tra null, hãy dùng keyword null tương ứng khi adapter hỗ trợ và kiểm thử hành vi cụ thể.

Tránh truyền `null` vào một phương thức `Not` để biểu đạt mọi trường hợp “không có giá trị”. Hãy xác định rõ nghiệp vụ cần tìm giá trị khác, giá trị null hay thuộc tính chưa được gán.

## 4. Kết hợp điều kiện bằng `And`

Từ khóa `And` kết hợp các điều kiện theo logic AND. Một entity chỉ khớp khi tất cả điều kiện thành phần đều thỏa mãn.

```java
Iterable<Person> findByFirstNameAndLastName(
        String firstName, String lastName);
```

Lời gọi:

```java
Iterable<Person> people =
        personRepository.findByFirstNameAndLastName("Lan", "Nguyen");
```

Điều kiện tương đương về mặt logic:

```text
firstName = "Lan" AND lastName = "Nguyen"
```

Thứ tự tham số theo thứ tự thuộc tính xuất hiện trong tên phương thức: `firstName` nhận tham số thứ nhất, `lastName` nhận tham số thứ hai.

Có thể nối thêm điều kiện:

```java
Iterable<Person> findByFirstNameAndLastNameAndActive(
        String firstName, String lastName, boolean active);
```

Khi đó cả ba điều kiện phải đúng. Tên phương thức dài có thể khó đọc; nếu có nhiều điều kiện phức tạp, hãy cân nhắc query object hoặc API truy vấn phù hợp thay vì tạo một tên phương thức quá dài.

## 5. Kết hợp điều kiện bằng `Or`

Từ khóa `Or` kết hợp hai nhánh điều kiện theo logic OR. Entity chỉ cần khớp ít nhất một nhánh để được chọn.

```java
Iterable<Person> findByFirstNameOrLastName(
        String firstName, String lastName);
```

Lời gọi:

```java
Iterable<Person> people =
        personRepository.findByFirstNameOrLastName("Lan", "Nguyen");
```

Điều kiện tương đương:

```text
firstName = "Lan" OR lastName = "Nguyen"
```

Vì là OR, kết quả có thể chứa người chỉ khớp tên, người chỉ khớp họ hoặc người khớp cả hai. Đừng xử lý kết quả như thể tất cả bản ghi đều phải thỏa mãn đồng thời mọi điều kiện.

## 6. Kết hợp And và Or trong cùng phương thức

Spring Data phân tích phần điều kiện thành các nhóm OR; trong mỗi nhóm, các phần nối bằng AND được kết hợp với nhau. Vì vậy, AND có phạm vi trong từng nhánh trước khi các nhánh được nối bằng OR.

Ví dụ:

```java
Iterable<Person> findByFirstNameAndActiveOrLastNameAndActive(
        String firstName, boolean firstActive,
        String lastName, boolean lastActive);
```

Điều kiện có dạng:

```text
(firstName = ? AND active = ?)
OR
(lastName = ? AND active = ?)
```

Thứ tự tham số được xác định từ trái sang phải theo các thuộc tính trong tên phương thức. Khi gọi:

```java
Iterable<Person> people =
        personRepository.findByFirstNameAndActiveOrLastNameAndActive(
                "Lan", true, "Nguyen", true);
```

Truy vấn trả về người có tên `Lan` và đang active, hoặc người có họ `Nguyen` và đang active.

Do method name không cho phép viết ngoặc tùy ý như biểu thức Java, hãy đặt tên sao cho nhóm điều kiện dễ đọc và kiểm tra lại logic sau khi phân tích. Nếu biểu thức có nhiều nhánh, lồng nhóm hoặc yêu cầu ưu tiên đặc biệt, dùng `KeyValueQuery`/`Criteria` hoặc một abstraction truy vấn rõ ràng hơn.

## 7. Bảng tổng hợp cú pháp

| Method name | Ý nghĩa logic | Tham số |
|---|---|---|
| `findByStatus(status)` | `status = ?` | Một giá trị status |
| `findByStatusNot(status)` | `status != ?` | Một giá trị status |
| `findByFirstNameAndLastName(first, last)` | `firstName = ? AND lastName = ?` | Tên, họ |
| `findByFirstNameOrLastName(first, last)` | `firstName = ? OR lastName = ?` | Tên, họ |
| `findByFirstNameAndActiveOrLastNameAndActive(...)` | `(firstName = ? AND active = ?) OR (lastName = ? AND active = ?)` | Bốn giá trị theo thứ tự |

Các ví dụ sử dụng `findBy` và các toán tử được yêu cầu. Spring Data có nhiều keyword truy vấn khác, nhưng chỉ nên dùng keyword mà module và query engine của adapter hỗ trợ.

## 8. Kiểu dữ liệu của tham số phải khớp với thuộc tính

Tham số của phương thức truy vấn nên có kiểu tương thích với thuộc tính entity. Giả sử entity có thêm các thuộc tính sau:

```java
private Integer age;
private Boolean verified;
private Instant createdAt;
```

Các phương thức có thể khai báo tương ứng:

```java
Iterable<Person> findByAge(Integer age);

Iterable<Person> findByVerified(Boolean verified);

Iterable<Person> findByCreatedAt(Instant createdAt);
```

Nếu tham số đến từ request HTTP, hãy chuyển đổi và xác thực trước khi gọi repository. Không truyền chuỗi `"18"` vào query cho thuộc tính `Integer age` rồi kỳ vọng mọi adapter tự chuyển đổi giống nhau.

Với enum, UUID, ngày giờ hoặc kiểu tùy chỉnh, hãy thống nhất cách biểu diễn giữa entity, tham số và adapter. Nếu cần converter, cấu hình và kiểm thử converter cùng query method.

## 9. Khai báo Repository và bật Map repository scanning

Repository cụ thể cho Spring Data KeyValue nên kế thừa `KeyValueRepository`:

```java
public interface PersonRepository
        extends KeyValueRepository<Person, String> {

    Iterable<Person> findByStatus(String status);

    Iterable<Person> findByStatusNot(String status);

    Iterable<Person> findByFirstNameAndLastName(
            String firstName, String lastName);

    Iterable<Person> findByFirstNameOrLastName(
            String firstName, String lastName);
}
```

Với Map adapter, bật repository scanning và trỏ đến `KeyValueTemplate`:

```java
@Configuration
@EnableMapRepositories(
    basePackages = "com.example.app.people.repository",
    keyValueTemplateRef = "keyValueTemplate"
)
public class PeopleRepositoryConfiguration {
}
```

Đảm bảo package repository nằm trong `basePackages`, tên template trong `keyValueTemplateRef` tồn tại và entity có metadata ID/keyspace hợp lệ. Cú pháp và khả năng query derivation cần khớp phiên bản Spring Data Map/KeyValue mà dự án đang dùng.

## 10. Gọi truy vấn từ Service

Service có thể gọi các method truy vấn như những phương thức Java thông thường:

```java
@Service
public class PeopleSearchService {

    private final PersonRepository personRepository;

    public PeopleSearchService(PersonRepository personRepository) {
        this.personRepository = personRepository;
    }

    public Iterable<Person> findActivePeople() {
        return personRepository.findByStatus("ACTIVE");
    }

    public Iterable<Person> findPeopleByName(
            String firstName, String lastName) {
        return personRepository.findByFirstNameAndLastName(
                firstName, lastName);
    }
}
```

Repository che giấu việc phân tích query và truy cập adapter. Service vẫn cần xác thực đầu vào, áp dụng quyền truy cập và quyết định cách tiêu thụ kết quả.

## 11. Giới hạn và lưu ý khi dùng Map adapter

Derived query làm cho mã repository ngắn gọn, nhưng không tự tạo chỉ mục cho các thuộc tính. Với Map adapter, truy vấn theo thuộc tính có thể phải duyệt các entity trong keyspace và kiểm tra điều kiện. Vì vậy, chi phí có thể tăng theo số lượng bản ghi.

Một số điểm cần lưu ý:

- Truy vấn bằng ID có thể dùng trực tiếp cấu trúc Map; truy vấn theo thuộc tính có thể tốn nhiều công hơn.
- `And` và `Or` mô tả logic điều kiện, không bảo đảm adapter có index cho các field liên quan.
- Không giả định kết quả được sắp xếp nếu method không yêu cầu thứ tự và adapter không cam kết.
- Không mặc định `Not` xử lý giá trị null giống nhau trên mọi adapter.
- `Iterable` không đồng nghĩa với phân trang hoặc streaming từ backend.
- Truy vấn trong Map adapter chỉ nhìn thấy dữ liệu trong adapter/tiến trình đang sử dụng.

Nếu dữ liệu lớn hoặc query có nhiều điều kiện thường xuyên được gọi, hãy đo hiệu năng và cân nhắc backend có khả năng index, lọc và phân trang phù hợp. Nếu nhiều template dùng adapter riêng, cùng một repository method có thể trả về các tập kết quả khác nhau tùy template được inject.

## 12. Kiểm thử logic And, Or và Not

Kiểm thử nên xác nhận cả các trường hợp khớp và không khớp, đặc biệt khi kết hợp nhiều toán tử. Ví dụ, với dữ liệu:

| ID | First name | Last name | Status | Active |
|---|---|---|---|---|
| `p-1` | Lan | Nguyen | ACTIVE | true |
| `p-2` | Lan | Tran | SUSPENDED | false |
| `p-3` | Minh | Nguyen | ACTIVE | true |
| `p-4` | Hoa | Le | SUSPENDED | true |

Các kết quả mong đợi theo logic:

- `findByStatus("ACTIVE")` khớp `p-1` và `p-3`.
- `findByStatusNot("ACTIVE")` khớp các giá trị status khác `ACTIVE`, với dữ liệu mẫu là `p-2` và `p-4`.
- `findByFirstNameAndLastName("Lan", "Nguyen")` chỉ khớp `p-1`.
- `findByFirstNameOrLastName("Lan", "Nguyen")` khớp `p-1`, `p-2` và `p-3`.
- `findByFirstNameAndActiveOrLastNameAndActive("Lan", true, "Nguyen", true)` khớp `p-1` và `p-3`.

Khi viết test, nên chuyển `Iterable` sang một collection nhỏ để so sánh tập ID, không phụ thuộc thứ tự kết quả:

```java
Set<String> ids = new HashSet<>();
personRepository.findByFirstNameOrLastName("Lan", "Nguyen")
        .forEach(person -> ids.add(person.getId()));

assertEquals(Set.of("p-1", "p-2", "p-3"), ids);
```

Ngoài ra, hãy kiểm tra repository được khởi tạo đúng và query method được phân tích thành công khi Spring context khởi động. Nếu method name chứa property sai hoặc kiểu tham số không phù hợp, lỗi có thể xuất hiện ngay lúc tạo repository hoặc khi thực thi tùy hạ tầng.

## 13. Lỗi thường gặp và cách xử lý

| Biểu hiện | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Repository không khởi động | Tên property trong method không tồn tại | Đối chiếu method name với entity |
| Truy vấn không có kết quả | Giá trị hoặc kiểu tham số không khớp dữ liệu | Kiểm tra dữ liệu mẫu, kiểu Java và converter |
| Dùng `Not` nhưng kết quả với null ngoài dự kiến | Ngữ nghĩa null khác với giả định | Tạo test riêng cho null và dùng keyword null phù hợp nếu được hỗ trợ |
| `And`/`Or` trả kết quả quá rộng hoặc quá hẹp | Hiểu sai cách nhóm điều kiện | Viết lại biểu thức logic và kiểm thử từng nhánh |
| Tham số bị đảo | Thứ tự tham số không khớp thứ tự property trong method name | Đối chiếu chữ ký và lời gọi |
| Truy vấn chậm khi dữ liệu tăng | Adapter phải duyệt nhiều entity hoặc thiếu index | Đo workload và cân nhắc backend/query phù hợp |
| Kết quả khác giữa hai service | Service dùng template/adapter khác nhau | Kiểm tra repository bean và `keyValueTemplateRef` |

## 14. Quy trình xây dựng truy vấn Repository

Khi tạo query method cho Spring Data KeyValue, thực hiện theo trình tự:

1. Xác định thuộc tính entity cần tìm và kiểu dữ liệu của từng thuộc tính.
2. Chọn phép so sánh: bằng, phủ định, kết hợp AND hoặc OR.
3. Đặt tên method theo property và keyword mà Spring Data hỗ trợ.
4. Khai báo tham số theo đúng thứ tự xuất hiện trong method name.
5. Chọn kiểu trả về phù hợp, thường dùng `Iterable<Entity>` khi chỉ cần duyệt kết quả.
6. Bật đúng repository scanning và gắn với `KeyValueTemplate` mong muốn.
7. Kiểm thử từng nhánh logic, giá trị biên, null và kiểu dữ liệu.
8. Đo hiệu năng với kích thước keyspace thực tế nếu query được dùng thường xuyên.

Điều kiện bằng, `Not`, `And` và `Or` giúp diễn đạt nhiều truy vấn phổ biến ngay trong interface repository. Hãy giữ method name rõ nghĩa, đồng bộ kiểu tham số với entity và kiểm thử logic nhóm điều kiện. Với biểu thức phức tạp hoặc yêu cầu hiệu năng cao, chọn API query hoặc adapter có khả năng phù hợp thay vì kéo dài method name không kiểm soát.
