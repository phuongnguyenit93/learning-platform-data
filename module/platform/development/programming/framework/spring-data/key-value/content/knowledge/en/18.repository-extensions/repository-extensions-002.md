# Tổ chức repository fragment và lớp triển khai

Spring Data KeyValue cung cấp repository cho các thao tác lưu trữ cơ bản, nhưng một ứng dụng thường cần thêm hành vi riêng theo nghiệp vụ. Thay vì gom mọi phần mở rộng vào một lớp triển khai lớn, Spring Data cho phép chia hành vi repository thành các **fragment**: mỗi fragment gồm một interface mô tả hợp đồng và một lớp triển khai tương ứng. Repository chính kết hợp các fragment cần dùng, còn Spring Data tạo proxy để ghép chúng với chức năng repository nền tảng.

Cách tổ chức này giúp mỗi phần mở rộng có phạm vi rõ ràng, có thể tái sử dụng và kiểm thử độc lập. Với Spring Data KeyValue, fragment có thể sử dụng `KeyValueOperations` hoặc `KeyValueTemplate` để thực hiện truy vấn và cập nhật trên keyspace, trong khi repository chính vẫn cung cấp các thao tác CRUD.

## 1. Repository được tạo từ nhiều thành phần

Một repository Spring Data không nhất thiết chỉ là một interface ánh xạ tới một lớp triển khai duy nhất. Repository proxy có thể kết hợp:

- **Repository interface chính**: khai báo kiểu entity, kiểu ID và các query method.
- **Repository fragment interface**: khai báo một nhóm hành vi mở rộng.
- **Fragment implementation**: thực thi các phương thức được khai báo trong fragment.
- **Store-specific base implementation**: cung cấp các thao tác nền tảng phù hợp với module lưu trữ, ví dụ thao tác repository của KeyValue.
- **Repository aspects và infrastructure**: bổ sung các cơ chế Spring Data khác nếu được cấu hình.

```mermaid
flowchart TB
    A["PersonRepository"] --> B["Repository proxy"]
    A --> C["KeyValueRepository<Person, String>"]
    A --> D["PersonMaintenance fragment"]
    A --> E["PersonSearch fragment"]
    B --> F["KeyValue base implementation"]
    B --> G["PersonMaintenanceImpl"]
    B --> H["PersonSearchImpl"]
    F --> I["KeyValueOperations / adapter"]
    G --> I
    H --> I
```

Sơ đồ mô tả composition ở mức khái niệm. Spring Data phát hiện repository và các fragment implementation, sau đó tạo proxy điều phối lời gọi tới thành phần phù hợp.

## 2. Tạo fragment interface

Giả sử ứng dụng quản lý `Person` trong keyspace `people`. Repository nền tảng đã có `findById`, `save`, `deleteById` và các thao tác CRUD khác. Ta muốn bổ sung một hành vi nghiệp vụ: chỉ đổi tên người đang hoạt động.

Entity ví dụ:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("people")
public class Person {

    @Id
    private String id;

    private String name;
    private boolean active;

    protected Person() {
    }

    public Person(String id, String name, boolean active) {
        this.id = id;
        this.name = name;
        this.active = active;
    }

    public String getId() { return id; }
    public String getName() { return name; }
    public boolean isActive() { return active; }

    public void rename(String newName) {
        if (newName == null || newName.isBlank()) {
            throw new IllegalArgumentException("Tên không được để trống");
        }
        this.name = newName;
    }
}
```

Khai báo fragment interface chỉ mô tả hành vi mà repository cần cung cấp:

```java
public interface PersonMaintenance {

    boolean renameIfActive(String personId, String newName);
}
```

Fragment interface không cần kế thừa `Repository` hoặc `CrudRepository`. Nó là một hợp đồng Java thông thường; repository chính sẽ kế thừa interface này để đưa hành vi vào proxy.

## 3. Tạo lớp triển khai fragment

Theo quy ước mặc định của Spring Data, lớp triển khai fragment có tên interface cộng hậu tố `Impl`. Với `PersonMaintenance`, tên lớp là `PersonMaintenanceImpl`:

```java
import org.springframework.data.keyvalue.core.KeyValueOperations;

public class PersonMaintenanceImpl implements PersonMaintenance {

    private final KeyValueOperations operations;

    public PersonMaintenanceImpl(KeyValueOperations operations) {
        this.operations = operations;
    }

    @Override
    public boolean renameIfActive(String personId, String newName) {
        Person person = operations.findById(personId, Person.class);

        if (person == null || !person.isActive()) {
            return false;
        }

        person.rename(newName);
        operations.update(person);
        return true;
    }
}
```

`KeyValueOperations` là abstraction thao tác key-value; `KeyValueTemplate` triển khai abstraction này. Constructor injection giúp fragment nhận template/operations do Spring quản lý, không tự tạo adapter hoặc Map mới.

Phương thức trên thực hiện các bước:

1. Tìm `Person` theo ID trong keyspace của kiểu `Person`.
2. Trả về `false` nếu không tìm thấy hoặc người đó không hoạt động.
3. Gọi hành vi miền `rename` để kiểm tra và thay đổi tên.
4. Ghi entity đã thay đổi bằng `operations.update`.
5. Trả về `true` khi thao tác hoàn tất.

Đây là ví dụ minh họa cho cách fragment phối hợp với KeyValue API. Chuỗi đọc–sửa–ghi vẫn có thể gặp cập nhật đồng thời; việc đặt code trong fragment không tự làm nó thành transaction hay thao tác nguyên tử.

## 4. Kết hợp fragment vào repository chính

Repository chính kế thừa cả abstraction KeyValue và fragment interface:

```java
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface PersonRepository
        extends KeyValueRepository<Person, String>, PersonMaintenance {
}
```

Khi Spring Data tạo proxy cho `PersonRepository`, proxy kết hợp các thao tác có sẵn từ `KeyValueRepository` và phương thức `renameIfActive` từ fragment `PersonMaintenance`.

Ứng dụng có thể gọi cả hai nhóm hành vi qua cùng một repository bean:

```java
Person person = new Person("p-101", "An", true);
personRepository.save(person);

boolean renamed = personRepository.renameIfActive("p-101", "An Nguyen");

Person updated = personRepository.findById("p-101")
    .orElseThrow();
```

Service không cần biết phương thức `renameIfActive` nằm trong lớp `PersonMaintenanceImpl`. Nó làm việc với hợp đồng của repository.

## 5. Quy ước phát hiện lớp triển khai

Spring Data tìm fragment implementation theo quy ước đặt tên và phạm vi quét repository. Với hậu tố mặc định `Impl`:

| Fragment interface | Lớp triển khai theo quy ước |
|---|---|
| `PersonMaintenance` | `PersonMaintenanceImpl` |
| `PersonSearch` | `PersonSearchImpl` |
| `PersonExport` | `PersonExportImpl` |

Để việc phát hiện rõ ràng:

- Đặt implementation trong package có thể được Spring Data dò tìm cùng repository/fragment interface.
- Giữ tên lớp khớp với tên fragment interface và hậu tố cấu hình.
- Đảm bảo implementation có thể được Spring khởi tạo, thường bằng constructor injection.
- Không tạo thêm một bean thủ công trùng với implementation đã được Spring Data phát hiện.

Hậu tố implementation mặc định là `Impl`. Một số cấu hình repository cho phép thay đổi hậu tố thông qua thuộc tính cấu hình implementation postfix. Nếu dự án tùy chỉnh hậu tố, tên lớp triển khai phải khớp cấu hình đó. Hãy kiểm tra thuộc tính của annotation cấu hình repository trong phiên bản Spring Data KeyValue đang sử dụng.

Nếu có nhiều lớp cùng tên fragment implementation trong các package khác nhau, Spring có thể phát hiện nhầm hoặc gặp xung đột bean. Khi cần, dùng tên bean tường minh và cấu hình fragment/repository phù hợp để xác định đúng implementation.

## 6. Chia repository thành nhiều fragment

Khi repository có nhiều nhóm hành vi, hãy tách chúng thành các fragment theo trách nhiệm:

```java
public interface PersonMaintenance {
    boolean renameIfActive(String personId, String newName);
}
```

```java
import java.util.List;

public interface PersonSearch {
    List<Person> findActivePeopleByPrefix(String prefix);
}
```

```java
import java.util.List;

public interface PersonExport {
    List<Person> loadForExport();
}
```

Mỗi interface có implementation riêng:

```text
PersonMaintenance       -> PersonMaintenanceImpl
PersonSearch            -> PersonSearchImpl
PersonExport            -> PersonExportImpl
```

Repository chính ghép những fragment cần thiết:

```java
public interface PersonRepository extends
        KeyValueRepository<Person, String>,
        PersonMaintenance,
        PersonSearch,
        PersonExport {
}
```

Mỗi fragment nên có một trách nhiệm liên quan. Ví dụ, tìm kiếm nâng cao thuộc `PersonSearch`; thay đổi trạng thái hoặc thông tin thuộc `PersonMaintenance`; xuất dữ liệu thuộc `PersonExport`. Cách chia này giúp thay đổi một nhóm hành vi mà ít ảnh hưởng nhóm còn lại.

## 7. Thứ tự composition và phương thức trùng chữ ký

Thứ tự fragment được khai báo trong interface repository có ý nghĩa khi nhiều thành phần cung cấp phương thức cùng chữ ký. Các fragment được ghép theo thứ tự khai báo; fragment xuất hiện trước có độ ưu tiên cao hơn khi có xung đột phương thức.

Ví dụ, hai fragment cùng khai báo `findVisiblePeople()`:

```java
import java.util.List;

public interface PublicPersonSearch {
    List<Person> findVisiblePeople();
}

public interface AdminPersonSearch {
    List<Person> findVisiblePeople();
}
```

Nếu repository khai báo:

```java
public interface PersonRepository extends
        KeyValueRepository<Person, String>,
        AdminPersonSearch,
        PublicPersonSearch {
}
```

thì fragment đứng trước có độ ưu tiên cao hơn trong composition. Dù vậy, thiết kế tốt nhất là tránh hai fragment không liên quan cùng cung cấp một chữ ký nhưng mang ý nghĩa khác nhau. Hãy đặt tên method theo hành vi nghiệp vụ cụ thể để người đọc biết rõ phương thức nào được gọi.

Fragment cũng có thể cung cấp một phương thức trùng với phương thức của base repository implementation để tùy chỉnh hành vi. Đây là một điểm mở rộng có chủ đích; cần kiểm tra thứ tự composition và viết test để xác nhận proxy thực sự gọi implementation mong muốn.

## 8. Dùng `KeyValueOperations` bên trong fragment

Fragment implementation thường cần truy cập store. Nên phụ thuộc vào abstraction `KeyValueOperations` thay vì gắn chặt vào một Map hoặc cấu trúc nội bộ của adapter:

```java
import java.util.ArrayList;
import java.util.List;

import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.query.Criteria;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

public class PersonSearchImpl implements PersonSearch {

    private final KeyValueOperations operations;

    public PersonSearchImpl(KeyValueOperations operations) {
        this.operations = operations;
    }

    @Override
    public List<Person> findActivePeopleByPrefix(String prefix) {
        KeyValueQuery<Criteria> query = new KeyValueQuery<>(
            Criteria.where("status").is("ACTIVE")
        );

        List<Person> result = new ArrayList<>();
        operations.find(query, Person.class).forEach(person -> {
            if (person.getName() != null && person.getName().startsWith(prefix)) {
                result.add(person);
            }
        });
        return result;
    }
}
```

Ví dụ này minh họa cách fragment dùng query API chung rồi áp dụng thêm điều kiện tiền tố ở tầng Java. Nó có thể phải duyệt toàn bộ Person có trạng thái `ACTIVE`, vì vậy chỉ phù hợp khi kích thước tập kết quả được kiểm soát. Nếu query engine hỗ trợ điều kiện tiền tố phù hợp, nên cân nhắc đẩy điều kiện xuống query thay vì lọc thủ công.

Việc phụ thuộc `KeyValueOperations` giúp fragment ít gắn với `MapKeyValueAdapter`. Khi thay adapter, fragment có thể giữ nguyên nếu adapter mới thực hiện cùng hợp đồng thao tác.

## 9. Cấu hình phát hiện repository

Với Map repository, ứng dụng có thể kích hoạt quét repository bằng `@EnableMapRepositories`:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(basePackageClasses = PersonRepository.class)
public class KeyValueRepositoryConfiguration {
}
```

Package chứa `PersonRepository` được dùng làm điểm bắt đầu quét. Fragment interface và implementation nên được tổ chức ở package mà cơ chế phát hiện repository có thể tìm thấy theo quy ước Spring Data.

Trong ứng dụng Spring Boot hoặc cấu hình repository khác, cần bảo đảm chỉ có cấu hình phù hợp đăng ký repository tương ứng. Nếu repository không được phát hiện, kiểm tra package scan và bean infrastructure trước khi sửa fragment implementation.

## 10. Fragment hay custom repository base class?

Fragment và custom base class giải quyết hai phạm vi khác nhau:

| Tiêu chí | Repository fragment | Custom base class |
|---|---|---|
| Phạm vi | Một hoặc một số repository cần hành vi riêng | Thường áp dụng cho toàn bộ repository thuộc cấu hình |
| Tổ chức | Nhiều interface và implementation theo trách nhiệm | Một lớp nền tùy chỉnh kế thừa base implementation phù hợp |
| Tái sử dụng | Có thể ghép chọn lọc vào repository | Được áp dụng rộng theo cấu hình |
| Phù hợp khi | Hành vi chỉ thuộc một miền hoặc một nhóm repository | Muốn thay đổi hành vi nền tảng chung của repository |
| Cấu hình | Repository kế thừa fragment interface | Cấu hình repository chỉ định `repositoryBaseClass` nếu annotation hỗ trợ |

Ví dụ cấu hình base class là một điểm mở rộng ở cấp infrastructure, không thay thế fragment cho mọi nhu cầu nghiệp vụ. Nếu chỉ một repository cần phương thức đặc thù, fragment thường giúp phạm vi ảnh hưởng rõ ràng hơn.

## 11. Kiểm thử repository fragment

Kiểm thử tích hợp nên gọi phương thức custom qua repository proxy, không chỉ khởi tạo trực tiếp lớp `PersonMaintenanceImpl`. Như vậy test mới xác nhận Spring Data đã phát hiện fragment và ghép implementation đúng.

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class PersonRepositoryFragmentTest {

    @Autowired
    PersonRepository repository;

    @Test
    void invokesCustomFragmentThroughRepositoryProxy() {
        repository.save(new Person("p-101", "An", true));

        assertThat(repository.renameIfActive("p-101", "An Nguyen"))
            .isTrue();

        assertThat(repository.findById("p-101"))
            .hasValueSatisfying(person ->
                assertThat(person.getName()).isEqualTo("An Nguyen")
            );
    }

    @Test
    void doesNotRenameInactivePerson() {
        repository.save(new Person("p-102", "Binh", false));

        assertThat(repository.renameIfActive("p-102", "Binh Nguyen"))
            .isFalse();
    }
}
```

Ví dụ cần application context có Map repository được cấu hình. Nếu test dùng chung Map store, hãy dọn dữ liệu hoặc dùng ID riêng để test không phụ thuộc thứ tự chạy. Có thể bổ sung test xác minh fragment được phát hiện, nhiều fragment cùng hoạt động và phương thức trùng chữ ký được dispatch theo thứ tự mong muốn.

## 12. Lỗi thường gặp

**Đặt sai tên implementation.** Với hậu tố mặc định, fragment `PersonMaintenance` cần implementation `PersonMaintenanceImpl`. Đặt `PersonRepositoryImpl` không phải quy ước fragment tương ứng.

**Implementation nằm ngoài phạm vi phát hiện.** Kiểm tra package repository, package fragment và quy tắc scan của cấu hình.

**Quên cho repository chính kế thừa fragment interface.** Có implementation class thôi chưa đủ; repository cần kết hợp interface fragment để phương thức xuất hiện trong proxy.

**Tự tạo `KeyValueTemplate` trong implementation.** Việc này có thể tạo store hoặc adapter khác với store repository đang dùng. Hãy inject `KeyValueOperations`/template do Spring quản lý.

**Gom mọi hành vi vào một fragment lớn.** Fragment mất ý nghĩa phân tách nếu nó chứa tìm kiếm, xuất dữ liệu, cập nhật và logic không liên quan. Chia theo trách nhiệm nghiệp vụ.

**Hai fragment trùng method nhưng không kiểm soát thứ tự.** Composition có quy tắc ưu tiên; hãy tránh xung đột hoặc xác minh thứ tự bằng test.

**Nhầm fragment với transaction.** Một phương thức custom có thể gồm nhiều lần đọc/ghi và vẫn chịu giới hạn đồng thời, atomicity của adapter.

**Dùng lọc thủ công trên tập dữ liệu lớn.** Nếu fragment tải toàn bộ entity rồi lọc trong Java, cần đánh giá bộ nhớ và chi phí; ưu tiên query engine hỗ trợ điều kiện phù hợp.

## 13. Checklist tổ chức repository extension

- Mỗi fragment interface mô tả một nhóm hành vi liên quan.
- Repository chính kế thừa đúng các fragment cần dùng.
- Tên implementation tuân theo quy ước fragment interface + hậu tố.
- Implementation được phát hiện trong phạm vi package/configuration phù hợp.
- Constructor injection nhận `KeyValueOperations` hoặc template do Spring quản lý.
- Logic nghiệp vụ được đặt trong fragment phù hợp và dùng domain method để bảo vệ invariant.
- Thứ tự composition được xác định nếu có phương thức trùng chữ ký.
- Chỉ dùng custom base class khi cần thay đổi hành vi nền tảng ở phạm vi rộng.
- Test gọi custom method qua repository proxy trên adapter thực tế.
- Đã đánh giá các giới hạn truy vấn, đồng thời và transaction của KeyValue adapter.

Repository fragment giúp mở rộng Spring Data KeyValue theo từng trách nhiệm nhỏ: interface xác định hợp đồng, implementation thực thi hành vi, còn repository chính ghép các fragment với CRUD nền tảng. Khi tuân thủ quy ước phát hiện, phụ thuộc vào `KeyValueOperations` và kiểm thử qua proxy, phần mở rộng dễ tái sử dụng và ít gắn chặt với backend lưu trữ hơn.
