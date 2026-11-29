# EntityInformation và việc nhận diện đối tượng mới

## Bối cảnh

Khi gọi `save(entity)` trên một Spring Data repository, framework cần quyết định entity đó đang được tạo mới hay đã có trước đó. Quyết định này ảnh hưởng tới thao tác được gọi ở tầng lưu trữ: insert một key mới hay update value tại key tương ứng.

Trong Spring Data KeyValue, `EntityInformation` cung cấp metadata về kiểu entity, định danh và trạng thái mới. Repository sử dụng thông tin này để chọn luồng lưu phù hợp. Nếu hiểu sai cách nhận diện entity mới, ứng dụng có thể đi vào nhánh update dù dữ liệu chưa tồn tại, hoặc cố insert một key đã được dùng.

Module `SPRING_DATA_KEY_VALUE` thực hành entity, keyspace, `KeyValueTemplate` và repository với dữ liệu dạng khóa–giá trị. Bài này giải thích vai trò của `EntityInformation`, cách metadata KeyValue được cung cấp cho repository, quy tắc mặc định xác định entity mới và cách xử lý entity có ID được gán trước.

## 1. EntityInformation là gì?

`EntityInformation<T, ID>` là abstraction của Spring Data mô tả thông tin cần thiết về một entity `T` và kiểu định danh `ID`. Các thông tin quan trọng gồm:

- Kiểu Java của entity.
- Kiểu dữ liệu của ID.
- Giá trị ID lấy từ một instance entity.
- Entity có được xem là mới hay không thông qua `isNew(entity)`.

Trong Spring Data KeyValue, repository còn cần metadata để xác định keyspace mà entity thuộc về. Mapping context cung cấp thông tin về entity, thuộc tính `@Id` và keyspace; phần repository sử dụng metadata này thông qua entity information phù hợp với KeyValue.

Có thể hình dung trách nhiệm như sau:

| Thành phần | Trách nhiệm |
| --- | --- |
| Entity | Chứa dữ liệu và thuộc tính định danh của đối tượng miền nghiệp vụ |
| Mapping context | Xây dựng metadata cho kiểu entity, property, ID và keyspace |
| `EntityInformation` | Cung cấp ID, kiểu entity và quyết định `isNew` cho repository |
| KeyValue repository | Dùng entity information để chọn thao tác lưu và xác định namespace |
| `KeyValueAdapter` | Thực hiện thao tác trên store cụ thể sau khi repository đã xác định luồng cần chạy |

`EntityInformation` không phải một bản ghi trong store và cũng không phải thao tác truy vấn kiểm tra sự tồn tại. Nó là lớp metadata/strategy mà repository dùng để đưa ra quyết định.

## 2. Vì sao repository cần nhận diện entity mới?

Repository API cung cấp một phương thức `save` chung cho cả tạo mới và lưu thay đổi. Ở tầng ứng dụng, caller có thể chỉ cần gọi:

```java
Customer saved = customerRepository.save(customer);
```

Ở bên dưới, Spring Data cần chọn thao tác thích hợp:

- Nếu `entityInformation.isNew(entity)` trả về `true`, repository đi theo nhánh insert.
- Nếu `isNew(entity)` trả về `false`, repository đi theo nhánh update.

Luồng khái quát:

```mermaid
flowchart TD
    A[repository.save(entity)] --> B[EntityInformation.isNew(entity)]
    B --> C{Entity mới?}
    C -->|Có| D[Insert]
    C -->|Không| E[Update]
    D --> F[KeyValueAdapter]
    E --> F
    F --> G[Keyspace và key/value]
    G --> H[Trả entity đã lưu]
```

Sự phân nhánh này cho phép repository cung cấp một API thống nhất, trong khi adapter vẫn có các thao tác insert và update riêng.

## 3. Quy tắc nhận diện mặc định

Spring Data thường dùng metadata của entity để xác định trạng thái mới. Quy tắc mặc định ưu tiên thuộc tính version nếu entity có khai báo `@Version`; nếu không có version property thì sử dụng ID.

### Có thuộc tính `@Version`

Nếu entity có version property, giá trị version được dùng trước ID:

- Version có giá trị `null` thường cho biết entity mới.
- Với version kiểu primitive, giá trị ban đầu `0` được xem là trạng thái khởi tạo.
- Version đã có giá trị khác trạng thái ban đầu cho biết entity không còn mới theo strategy này.

Ví dụ:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    @Version
    private Long version;

    private String email;

    protected Customer() {
    }

    public Customer(String id, String email) {
        this.id = id;
        this.email = email;
    }

    public String getId() {
        return id;
    }

    public Long getVersion() {
        return version;
    }

    public String getEmail() {
        return email;
    }
}
```

Với entity này, một instance có `id` được gán nhưng `version == null` vẫn có thể được nhận diện là mới vì version property được xét trước. Đây là điểm hữu ích khi ứng dụng tự tạo ID trước khi lưu.

`@Version` còn được dùng trong các cơ chế optimistic locking của những module/adapter hỗ trợ versioning. Tuy nhiên, chỉ thêm annotation không đồng nghĩa mọi adapter KeyValue đều cung cấp đầy đủ optimistic locking hoặc cùng semantics cập nhật version. Hãy xác minh khả năng hỗ trợ của adapter đang dùng.

### Không có thuộc tính `@Version`

Nếu entity không có version property, strategy mặc định thường dựa vào ID:

- ID là `null`: entity được xem là mới.
- ID khác `null`: entity được xem là đã tồn tại theo strategy nhận diện.
- Với ID kiểu primitive, giá trị `0` được xem là giá trị ban đầu.

Ví dụ entity dùng ID do ứng dụng cấp:

```java
@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String email;

    public Customer(String id, String email) {
        this.id = id;
        this.email = email;
    }

    public String getId() {
        return id;
    }
}
```

Nếu `id` đã có giá trị ngay từ lúc tạo object, entity có thể được xem là không mới theo ID strategy, dù key đó chưa hề tồn tại trong Map. Đây là một trong những khác biệt quan trọng giữa “ID đã được gán” và “bản ghi đã tồn tại”.

## 4. isNew không phải kiểm tra tồn tại trong store

`EntityInformation.isNew(entity)` đánh giá trạng thái dựa trên strategy và metadata. Nó không nhất thiết gọi `findById`, không quét keyspace và không xác nhận key đã tồn tại trong adapter.

Hai khái niệm cần phân biệt:

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Newness | Theo strategy, object này nên đi vào nhánh insert hay update? | ID null hoặc version null |
| Existence | Store hiện có value tại key này hay không? | `findById(id)` trả về entity hoặc `Optional.empty()` |

Với entity có ID được gán trước, ID strategy có thể trả `false` cho `isNew` ngay cả khi store chưa có key. Repository khi đó chọn update. Với Map adapter, update ghi qua Map và thao tác `put` có thể tạo entry nếu key chưa tồn tại. Điều này có thể khiến `save` vẫn tạo được dữ liệu trong một số tình huống, nhưng đó là hành vi của adapter, không phải bằng chứng rằng `isNew` đã kiểm tra sự tồn tại.

Không nên dựa vào hành vi upsert của Map adapter để suy luận rằng adapter khác cũng xử lý update với key chưa có theo cùng cách. Khi chuyển backend, semantics có thể thay đổi.

## 5. Entity có ID được gán trước

Nhiều hệ thống dùng UUID, mã khách hàng hoặc mã nghiệp vụ do ứng dụng cấp trước khi lưu. Với entity không có `@Version`, ID khác null thường khiến entity được xem là không mới.

Ví dụ:

```java
Customer customer = new Customer("customer-42", "an@example.com");
Customer saved = customerRepository.save(customer);
```

Theo ID strategy mặc định, `customer` có thể đi vào nhánh update vì ID đã được gán. Với Map adapter, update có thể tạo key mới; với adapter khác, update có thể yêu cầu key đã tồn tại hoặc có semantics khác.

Nếu nghiệp vụ yêu cầu tạo mới nghiêm ngặt và phải từ chối khi ID đã tồn tại, hãy dùng thao tác insert rõ ràng hoặc một luồng service có kiểm tra phù hợp:

```java
public Customer create(Customer customer) {
    if (operations.findById(customer.getId(), Customer.class).isPresent()) {
        throw new DuplicateCustomerException(customer.getId());
    }

    return operations.insert(customer.getId(), customer);
}
```

Ví dụ giả định service inject `KeyValueOperations` và `DuplicateCustomerException` là exception của ứng dụng. `insert` có semantics tạo mới và có thể báo lỗi nếu key đã được dùng. Tuy vậy, kiểm tra trước rồi insert là hai thao tác; nếu nhiều thread cùng tạo một ID, cần dựa vào khả năng từ chối duplicate của adapter hoặc cơ chế atomic phù hợp thay vì chỉ dựa vào bước kiểm tra.

## 6. Tùy chỉnh nhận diện bằng Persistable

Spring Data cung cấp interface `Persistable<ID>` để entity tự cung cấp ID và trạng thái mới thông qua `getId()` và `isNew()`. Khi entity triển khai `Persistable`, Spring Data có thể dùng `isNew()` do entity cung cấp thay cho quy tắc mặc định dựa trên version/ID.

Ví dụ khung entity:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Transient;
import org.springframework.data.domain.Persistable;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("customers")
public class Customer implements Persistable<String> {

    @Id
    private String id;

    private String email;

    @Transient
    private boolean newEntity = true;

    protected Customer() {
    }

    public Customer(String id, String email) {
        this.id = id;
        this.email = email;
    }

    @Override
    public String getId() {
        return id;
    }

    @Override
    public boolean isNew() {
        return newEntity;
    }

    public void markNotNew() {
        this.newEntity = false;
    }
}
```

Đây là khung minh họa cho custom newness strategy. Trường `newEntity` được đánh dấu `@Transient` để không lưu như dữ liệu nghiệp vụ. Ứng dụng phải quản lý chuyển trạng thái một cách đầy đủ:

- Entity mới bắt đầu với `newEntity = true`.
- Sau khi insert thành công, đánh dấu entity là không mới.
- Khi entity được đọc lại từ store, phải khôi phục trạng thái `newEntity = false` bằng callback/lifecycle hook phù hợp với adapter.
- Khi clone hoặc tạo entity mới từ một entity cũ, phải quyết định trạng thái mới theo quy tắc nghiệp vụ.

Nếu quên đánh dấu entity đã lưu, lần `save` tiếp theo có thể tiếp tục đi vào nhánh insert và gặp lỗi key trùng. Nếu entity được tải từ store nhưng transient flag vẫn ở trạng thái `true`, repository cũng có thể chọn nhánh insert sai. Vì vậy, chỉ dùng `Persistable` khi có lý do rõ ràng và đã kiểm thử vòng đời tạo, lưu, đọc lại và cập nhật.

## 7. So sánh các cách xác định entity mới

| Cách xác định | Điều kiện nhận diện | Phù hợp khi | Rủi ro cần quản lý |
| --- | --- | --- | --- |
| ID strategy mặc định | ID null hoặc giá trị ban đầu | ID được sinh khi lưu hoặc null biểu thị object mới | ID gán trước khiến object được xem là không mới dù key chưa tồn tại |
| Version strategy | Version null/giá trị khởi tạo | Entity có version property và mapping hỗ trợ | Không phải adapter nào cũng hỗ trợ đầy đủ versioning/optimistic locking |
| `Persistable.isNew()` | Entity tự quyết định | ID được gán trước hoặc có quy tắc newness riêng | Phải đồng bộ trạng thái qua save và load |
| Kiểm tra tồn tại trong service | Đọc store theo ID | Nghiệp vụ cần phản hồi rõ khi key đã có/không có | Có race condition nếu kiểm tra và ghi không nguyên tử |

Không có một chiến lược tốt nhất cho mọi ứng dụng. Hãy chọn cách phù hợp với chính sách cấp ID, khả năng của adapter và yêu cầu tạo mới/cập nhật.

## 8. EntityInformation tham gia vào repository như thế nào?

Trong kiến trúc repository, factory tạo repository cho kiểu miền nghiệp vụ và cung cấp entity information tương ứng. Entity information kết nối metadata mapping với các quyết định CRUD.

Luồng khái quát khi gọi `save`:

```mermaid
sequenceDiagram
    participant App as Service
    participant Repo as KeyValue Repository
    participant Info as EntityInformation
    participant Ops as KeyValueOperations
    participant Adapter as KeyValueAdapter

    App->>Repo: save(entity)
    Repo->>Info: isNew(entity)
    Info-->>Repo: true / false
    alt Entity mới
        Repo->>Ops: insert(entity)
    else Entity đã có theo strategy
        Repo->>Ops: update(entity)
    end
    Ops->>Adapter: Ghi value theo keyspace và ID
    Adapter-->>Ops: Kết quả
    Ops-->>Repo: Entity đã lưu
    Repo-->>App: Entity đã lưu
```

Sơ đồ cho thấy entity information quyết định nhánh lưu; adapter thực hiện thao tác thực tế. Entity information không thay thế adapter và cũng không tự cung cấp transaction.

## 9. Tác động tới insert, update và save

Các thao tác có ý nghĩa khác nhau:

- `insert` thể hiện ý định tạo key mới; với Map adapter, key đã tồn tại sẽ gây lỗi duplicate thay vì ghi đè.
- `update` ghi value tại key được chỉ định; với Map adapter, thao tác `Map.put` có thể thêm entry nếu key chưa tồn tại.
- `save` của repository dùng `isNew` để chọn nhánh insert hoặc update.

Do đó, nếu ID được gán trước và `isNew` trả về `false`, `save` có thể chọn update dù key chưa có. Trên Map adapter, update có thể tạo entry; trên adapter khác, kết quả phụ thuộc implementation. Nếu cần bảo đảm create-only, hãy dùng API insert hoặc chính sách tạo mới riêng.

Ngược lại, nếu `isNew` trả về `true` cho entity có key đã tồn tại, repository có thể đi vào nhánh insert và nhận lỗi duplicate. Đây thường là dấu hiệu trạng thái `Persistable` hoặc version property không được quản lý đúng, hoặc caller đang tạo object mới với ID đã sử dụng.

## 10. Kiểm thử nhận diện entity mới

Nên kiểm thử chiến lược `isNew` độc lập với kiểm thử adapter. Các trường hợp cơ bản:

| Trường hợp | Kỳ vọng theo strategy mặc định |
| --- | --- |
| Không có version, ID null | Mới |
| Không có version, ID đã gán | Không mới |
| Có version wrapper, version null | Mới, kể cả khi ID đã gán |
| Có version wrapper, version đã có giá trị | Không mới |
| `Persistable.isNew()` trả true | Mới theo trạng thái do entity cung cấp |
| `Persistable.isNew()` trả false | Không mới theo trạng thái do entity cung cấp |

Ví dụ kiểm thử logic của entity triển khai `Persistable`:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;

class CustomerNewnessTest {

    @Test
    void startsAsNewAndCanBeMarkedPersisted() {
        Customer customer = new Customer("customer-42", "an@example.com");

        assertThat(customer.isNew()).isTrue();

        customer.markNotNew();

        assertThat(customer.isNew()).isFalse();
    }
}
```

Đây chỉ kiểm tra trạng thái do entity tự quản lý. Cần có thêm integration test xác nhận repository chọn đúng nhánh lưu và callback khôi phục trạng thái sau khi đọc entity từ adapter.

## 11. Lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Entity có ID nhưng bị xem là không mới | ID strategy coi ID khác null là đã tồn tại | Dùng version strategy, `Persistable` hoặc luồng insert rõ ràng |
| Insert báo duplicate | `isNew` trả true cho ID đã tồn tại | Kiểm tra version/Persistable state và chính sách cấp ID |
| Save đi vào update dù key chưa có | ID đã được gán nên ID strategy trả false | Xác định semantics adapter; dùng insert nếu cần create-only |
| Entity đọc lại vẫn báo mới | Transient flag của `Persistable` không được cập nhật sau load | Thêm callback/lifecycle hook và test rehydration |
| Adapter khác hành xử khác Map | Update semantics khác nhau | Kiểm tra contract adapter, không dựa vào upsert của Map |
| ID primitive mặc định thành 0 | Primitive không biểu diễn null | Cân nhắc wrapper type hoặc quy tắc ID rõ ràng |

## 12. Quy trình lựa chọn chiến lược

Khi thiết kế entity, hãy trả lời các câu hỏi sau:

1. ID được sinh bởi ứng dụng trước khi lưu hay được sinh trong luồng insert?
2. Entity có version property hay không?
3. Adapter đang dùng có hỗ trợ versioning và optimistic locking không?
4. `save` cần tự chọn insert/update hay nghiệp vụ yêu cầu create-only/update-only?
5. ID được gán trước có thể chưa tồn tại trong store hay không?
6. Nếu dùng `Persistable`, trạng thái được khôi phục thế nào khi entity được đọc lại?
7. Nhiều thread hoặc nhiều instance có thể tạo/cập nhật cùng ID không?

Đối với dữ liệu KeyValue, cần kiểm tra cả metadata keyspace. Một entity có thể có ID hợp lệ nhưng nếu keyspace được phân giải khác với lúc ghi, thao tác tìm kiếm vẫn không thấy value. Entity information và mapping context cần nhất quán với adapter/store đang sử dụng.

## Kết luận

`EntityInformation` cung cấp metadata về entity và quyết định trạng thái mới thông qua `isNew`. KeyValue repository dùng kết quả đó để chọn insert hoặc update khi gọi `save`. Theo strategy mặc định của Spring Data, version property được xét trước ID; nếu không có version property, ID null hoặc giá trị primitive ban đầu thường biểu thị entity mới.

`isNew` không phải phép kiểm tra key có tồn tại trong Map hay backend hay không. Đặc biệt, entity có ID được gán trước có thể bị xem là không mới dù store chưa có dữ liệu. `Persistable` cho phép tùy chỉnh quy tắc này nhưng yêu cầu quản lý trạng thái qua cả quá trình lưu và đọc lại. Khi cần create-only hoặc update-only, hãy thể hiện ý định bằng API và quy tắc nghiệp vụ phù hợp, đồng thời kiểm tra semantics của adapter thực tế.

## Tài liệu tham khảo

- [Spring Data Commons — Persisting Entities](https://docs.spring.io/spring-data/commons/reference/is-new-state-detection.html)
- [Spring Data Commons — Persistable API](https://docs.spring.io/spring-data/commons/reference/api/java/org/springframework/data/domain/Persistable.html)
- [Spring Data Commons — EntityInformation API](https://docs.spring.io/spring-data/commons/reference/api/java/org/springframework/data/repository/core/EntityInformation.html)
- [Spring Data KeyValue — Repository support](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/repositories.html)
