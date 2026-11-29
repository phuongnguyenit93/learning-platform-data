# Kiểm tra thay đổi đối tượng qua tham chiếu được chia sẻ

Khi làm việc với Spring Data KeyValue và Map adapter, cần hiểu sự khác nhau giữa **một object** và **các biến tham chiếu tới object đó**. Nếu hai biến cùng trỏ tới một instance mutable, thay đổi thông qua biến này sẽ được nhìn thấy khi đọc qua biến kia. Map trong Java lưu reference tới value được đưa vào; nó không tự tạo bản sao sâu của object.

Đặc tính này có thể ảnh hưởng tới kiểm thử repository và adapter. Với Map adapter lưu trực tiếp object, mutation trên một reference được chia sẻ có thể được nhìn thấy qua lần đọc khác ngay cả khi chưa gọi `update`. Nhưng khi đi qua `KeyValueTemplate`, converter có thể chuyển entity thành một representation rồi tạo instance mới khi đọc lại. Vì vậy, không được mặc định mọi đường truy cập đều giữ cùng object identity. Bài test cần xác định rõ đang kiểm tra reference semantics của adapter hay round-trip mapping của template.

## 1. Phân biệt object identity và value equality

Xét một entity đơn giản:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("people")
public class Person {

    @Id
    private String id;

    private String name;

    protected Person() {
    }

    public Person(String id, String name) {
        this.id = id;
        this.name = name;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public void rename(String name) {
        this.name = name;
    }
}
```

Hai biến có thể tham chiếu tới cùng một instance:

```java
Person original = new Person("p-101", "An");
Person alias = original;

alias.rename("An Nguyen");

assertThat(original.getName()).isEqualTo("An Nguyen");
assertThat(alias).isSameAs(original);
```

`alias = original` không sao chép object. Nó chỉ sao chép giá trị reference. Do đó, `alias` và `original` cùng trỏ tới một vùng object trong heap.

Hai khái niệm assertion cũng khác nhau:

- `isSameAs(...)` kiểm tra hai biến có trỏ tới đúng cùng một instance hay không.
- `isEqualTo(...)` kiểm tra equality theo `equals`; nếu entity không override `equals`, mặc định thường là so sánh identity.
- So sánh từng property kiểm tra value nghiệp vụ mà không yêu cầu cùng instance.

Khi kiểm thử shared reference, dùng `isSameAs` hoặc JUnit `assertSame`. Khi kiểm thử mapping sau khi đọc, thường nên assert ID và các property thay vì buộc hai object phải cùng identity.

## 2. Map lưu reference, không tự clone object

Với Java Map, thao tác `put(key, value)` lưu reference của value. Ví dụ:

```java
import java.util.HashMap;
import java.util.Map;

Map<String, Person> people = new HashMap<>();

Person person = new Person("p-101", "An");
people.put(person.getId(), person);

Person loaded = people.get("p-101");
loaded.rename("An Nguyen");

assertThat(person.getName()).isEqualTo("An Nguyen");
assertThat(loaded).isSameAs(person);
```

Map không gọi constructor để tạo một Person mới và cũng không sao chép các field. `people.get("p-101")` trả lại reference đã được lưu trước đó.

`ConcurrentHashMap` cũng không tự sao chép value. Nó cung cấp các bảo đảm đồng thời cho cấu trúc Map và một số thao tác trên key; các object mutable được lưu bên trong vẫn có thể bị thay đổi qua reference được chia sẻ.

## 3. Kiểm tra reference semantics ở tầng `KeyValueAdapter`

Để xác minh adapter đang dùng có giữ nguyên reference hay không, có thể truy cập SPI của adapter trong test thông qua `KeyValueTemplate.execute(...)`. Cách này gọi trực tiếp `put` và `get` của adapter, không đi qua bước mapping/conversion entity của template:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.data.keyvalue.core.KeyValueTemplate;

@SpringBootTest
class SharedReferenceAdapterTest {

    @Autowired
    KeyValueTemplate template;

    @Test
    void mapAdapterReturnsTheStoredObjectReference() {
        Person original = new Person("p-ref-1", "An");

        template.execute(adapter -> {
            adapter.put(original.getId(), original, "people");

            Person loaded = (Person) adapter.get(original.getId(), "people");

            assertThat(loaded).isSameAs(original);

            loaded.rename("An Nguyen");

            assertThat(original.getName()).isEqualTo("An Nguyen");
            return null;
        });
    }
}
```

Test này dành cho cấu hình dùng Map adapter lưu object reference trực tiếp. `KeyValueAdapter.put(id, value, keyspace)` và `get(id, keyspace)` là thao tác ở tầng adapter; thứ tự tham số và API cần được xác nhận theo phiên bản Spring Data KeyValue của dự án.

Nếu thay adapter bằng backend tuần tự hóa value, adapter có thể lưu bytes/document và tạo object mới khi đọc. Trong trường hợp đó, `isSameAs(original)` không phải một bảo đảm chung của `KeyValueAdapter`; test cần mô tả đúng hợp đồng của adapter cụ thể.

## 4. Thay đổi qua reference có thể xuất hiện mà chưa gọi `update`

Khi adapter giữ trực tiếp object reference, mutation trên object đã lấy ra có thể được nhìn thấy ngay qua cùng entry trong Map:

```java
Person original = new Person("p-ref-2", "Binh");

template.execute(adapter -> {
    adapter.put(original.getId(), original, "people");

    Person loaded = (Person) adapter.get(original.getId(), "people");
    loaded.rename("Binh Tran");

    Person readAgain = (Person) adapter.get(original.getId(), "people");

    assertThat(readAgain).isSameAs(original);
    assertThat(readAgain.getName()).isEqualTo("Binh Tran");
    return null;
});
```

Trong trường hợp này, không có lệnh `adapter.put` thứ hai sau khi đổi tên. Entry trong Map vẫn trỏ tới object cũ, và object đó đã bị thay đổi. Điều này không có nghĩa adapter đã thực hiện một lệnh update mới; nó là hệ quả của việc value mutable được chia sẻ theo reference.

Hệ quả quan trọng với test: nếu chỉ gọi `find` lại rồi thấy property mới, chưa chắc thao tác `update` đã được thực thi. Muốn xác minh update path, cần test riêng rằng service gọi API ghi và kiểm tra kết quả qua một adapter/converter có semantics phù hợp.

## 5. Tách biệt hành vi của `KeyValueTemplate`

`KeyValueTemplate` làm việc ở tầng entity và có thể dùng converter để chuyển đổi object sang representation mà adapter lưu trữ. Vì vậy, đường đi qua template có thể khác với việc gọi trực tiếp `KeyValueAdapter.put/get`.

Ví dụ round-trip thông thường:

```java
@Test
void updatesEntityThroughTemplateAndReadsTheNewValue() {
    Person original = new Person("p-template-1", "Chi");

    template.insert(original);

    Person loaded = template.findById("p-template-1", Person.class);
    assertThat(loaded.getId()).isEqualTo("p-template-1");

    loaded.rename("Chi Nguyen");
    template.update(loaded);

    Person reloaded = template.findById("p-template-1", Person.class);
    assertThat(reloaded.getName()).isEqualTo("Chi Nguyen");
}
```

Test này xác minh value sau khi gọi `update` được đọc lại với trạng thái mới. Nó không khẳng định `original`, `loaded` và `reloaded` là cùng một instance. Nếu cần biết converter/adapter đang dùng có preserve identity hay không, hãy kiểm tra điều đó bằng một assertion riêng và chỉ áp dụng cho cấu hình cụ thể.

Không nên viết test tổng quát cho `KeyValueTemplate` luôn yêu cầu `assertThat(loaded).isSameAs(original)`. Điều đó gắn test với một chi tiết triển khai và có thể làm test sai khi converter hoặc adapter thay đổi.

## 6. Chia sẻ reference giữa nhiều biến trong cùng test

Một test có thể vô tình tạo alias khi giữ lại entity gốc, entity được lấy ra và một biến khác cùng tham chiếu:

```java
Person saved = new Person("p-alias-1", "Dung");
Person working = saved;
Person observer = working;

working.rename("Dung Le");

assertThat(observer.getName()).isEqualTo("Dung Le");
assertThat(saved.getName()).isEqualTo("Dung Le");
```

Ba biến không phải ba bản sao. Chúng cùng trỏ tới một object. Nếu test mong muốn một snapshot trước khi mutation, phải tạo bản sao độc lập thay vì gán reference.

## 7. Shallow copy và deep copy

Copy constructor có thể tạo object ngoài mới nhưng vẫn chia sẻ reference tới các object con. Đây là shallow copy:

```java
import java.util.ArrayList;
import java.util.List;

public class Profile {

    private String id;
    private List<String> tags;

    public Profile(Profile source) {
        this.id = source.id;
        this.tags = source.tags;
    }
}
```

Hai `Profile` khác nhau nhưng cùng giữ một `List`:

```java
Profile original = ...;
Profile copy = new Profile(original);

assertThat(copy).isNotSameAs(original);
assertThat(copy.getTags()).isSameAs(original.getTags());
```

Thay đổi `copy.getTags().add(...)` cũng làm list của `original` thay đổi. Nếu cần snapshot độc lập, copy cả cấu trúc mutable bên trong:

```java
public Profile(Profile source) {
    this.id = source.id;
    this.tags = new ArrayList<>(source.tags);
}
```

Đây là deep copy ở mức collection `tags`; nếu phần tử trong list cũng mutable, cần quyết định có sao chép từng phần tử hay không. Không có một copy constructor nông nào tự bảo đảm snapshot độc lập cho toàn bộ object graph.

## 8. Kiểm tra hai key có cùng lưu một object không

Nếu cùng một object được đưa vào hai key khác nhau của một Map, hai entry có thể cùng trỏ tới một instance:

```java
Map<String, Person> people = new HashMap<>();
Person shared = new Person("p-shared", "Ha");

people.put("primary", shared);
people.put("backup", shared);

people.get("primary").rename("Ha Pham");

assertThat(people.get("backup").getName()).isEqualTo("Ha Pham");
assertThat(people.get("primary")).isSameAs(people.get("backup"));
```

Đây là aliasing giữa nhiều entry. Trong mô hình entity KeyValue, thường không nên lưu cùng một mutable instance dưới nhiều ID/keyspace trừ khi đó là chủ đích rõ ràng. Một mutation qua bất kỳ entry nào cũng có thể tác động tới các entry còn lại nếu chúng giữ chung reference.

## 9. Shared reference và truy cập đồng thời

Map thread-safe không làm object mutable được lưu bên trong tự động thread-safe. Nếu hai thread cùng lấy reference tới một `Person` và thay đổi field, việc cập nhật field vẫn cần quy tắc đồng bộ phù hợp.

```java
Person shared = new Person("p-thread-1", "Lan");

Runnable renameA = () -> shared.rename("Lan A");
Runnable renameB = () -> shared.rename("Lan B");
```

Hai phép gán có thể chạy xen kẽ; giá trị cuối phụ thuộc thứ tự thực thi. Với object có nhiều field liên quan, thread khác còn có thể quan sát trạng thái trung gian giữa các phép gán.

Các lựa chọn thiết kế:

- Ưu tiên object immutable để không có mutation sau khi chia sẻ.
- Dùng copy-on-read hoặc copy-on-write để mỗi caller làm việc trên bản riêng.
- Bảo vệ các thao tác trên object bằng lock có phạm vi rõ ràng.
- Dùng version/CAS hoặc primitive atomic do backend hỗ trợ khi cần cập nhật đồng thời.
- Tránh giữ entity mutable trong cache hoặc collection dùng chung giữa nhiều request nếu không có chính sách đồng bộ.

`ConcurrentHashMap` chỉ bảo vệ cấu trúc Map và các thao tác theo hợp đồng của nó; nó không tự khóa `Person.rename()` hoặc chuỗi đọc–sửa–ghi entity.

## 10. Thiết kế test phân biệt identity và trạng thái lưu trữ

Nên chia test theo mục tiêu thay vì dùng một assertion `isSameAs` cho mọi đường truy cập:

| Mục tiêu | Cách kiểm tra | Điều test chứng minh |
|---|---|---|
| Java aliasing | `alias = original`, rồi mutate alias | Hai biến cùng tham chiếu object |
| Map reference storage | Adapter `put/get` và `isSameAs` | Adapter cụ thể trả lại cùng instance |
| Mutation nhìn thấy qua alias | Mutate một reference, đọc qua reference khác | Thay đổi object được chia sẻ |
| Template mapping | `insert`, `findById`, `update`, đọc lại | Mapping và thao tác lưu trữ round-trip đúng |
| Value equality | Assert ID và property | Trạng thái nghiệp vụ đúng, không yêu cầu cùng identity |
| Copy semantics | `isNotSameAs` và kiểm tra nested object | Bản sao độc lập hay còn chia sẻ object con |

Tách test như vậy giúp xác định chính xác lỗi nằm ở Java reference, adapter storage, converter hay thao tác update.

## 11. Ví dụ kiểm thử đầy đủ với Map adapter

Ví dụ sau gom hai mục tiêu: kiểm tra direct adapter reference và kiểm tra template round-trip. Cấu hình test cần dùng Map adapter và `KeyValueTemplate` được Spring quản lý.

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.data.keyvalue.core.KeyValueTemplate;

@SpringBootTest
class SharedObjectReferenceTest {

    @Autowired
    KeyValueTemplate template;

    @Test
    void directMapAdapterAccessSharesTheStoredReference() {
        Person original = new Person("p-ref-10", "Mai");

        template.execute(adapter -> {
            adapter.put(original.getId(), original, "people");

            Person loaded = (Person) adapter.get(original.getId(), "people");
            assertThat(loaded).isSameAs(original);

            loaded.rename("Mai Tran");

            Person readAgain = (Person) adapter.get(original.getId(), "people");
            assertThat(readAgain).isSameAs(original);
            assertThat(readAgain.getName()).isEqualTo("Mai Tran");
            return null;
        });
    }

    @Test
    void templateUpdatePersistsTheChangedEntityState() {
        Person original = new Person("p-template-10", "Nam");
        template.insert(original);

        Person loaded = template.findById("p-template-10", Person.class);
        Person replacement = new Person(loaded.getId(), "Nam Pham");
        template.update(replacement);

        Person reloaded = template.findById("p-template-10", Person.class);
        assertThat(reloaded.getName()).isEqualTo("Nam Pham");
    }
}
```

Test thứ nhất nhắm vào reference semantics của Map adapter ở tầng SPI. Test thứ hai nhắm vào hành vi mapping và cập nhật entity qua template. Nếu adapter/converter được thay đổi, giữ nguyên assertion về trạng thái nghiệp vụ ở test thứ hai; chỉ giữ assertion identity ở test thứ nhất khi adapter thực tế có hợp đồng lưu object reference trực tiếp.

Trong test suite dùng chung application context, hãy dọn keyspace hoặc dùng ID riêng. Nếu test chạy song song và cùng ghi vào một keyspace, cleanup toàn keyspace có thể xóa dữ liệu của test khác.

## 12. Những lỗi thường gặp

**Nhầm gán reference với sao chép object.** `Person alias = original` tạo alias, không tạo bản sao.

**Dùng `isEqualTo` để khẳng định identity.** Equality và reference identity là hai khái niệm khác nhau; dùng `isSameAs` hoặc `assertSame` khi cần kiểm tra cùng instance.

**Giả định mọi adapter giữ reference.** Adapter có thể serialize, clone hoặc chuyển đổi value; identity phụ thuộc implementation.

**Giả định `KeyValueTemplate.findById` luôn trả cùng instance đã insert.** Converter có thể tái tạo entity từ representation; hãy test value semantics và identity riêng.

**Cho rằng mutation qua reference đồng nghĩa đã gọi update.** Object được chia sẻ có thể thay đổi ngay trong Map; test cần phân biệt side effect do alias với thao tác ghi qua template.

**Chỉ copy object ngoài.** Shallow copy vẫn có thể chia sẻ list, map hoặc object con mutable.

**Cho rằng `ConcurrentHashMap` bảo vệ field của entity.** Map thread-safe không làm mutable value thread-safe.

**Dùng một entity mutable cho nhiều key.** Nhiều entry có thể cùng tham chiếu một object và làm thay đổi lan sang nhau.

## 13. Checklist kiểm thử shared reference

- Xác định test đang kiểm tra Java aliasing, adapter hay template.
- Dùng `isSameAs`/`assertSame` chỉ khi cần xác nhận cùng instance.
- Assert property khi chỉ cần xác nhận value sau mapping.
- Với Map adapter, kiểm tra `put/get` trực tiếp nếu muốn xác minh reference semantics.
- Với template, kiểm tra riêng `insert/findById/update` và round-trip.
- Không giả định converter luôn giữ nguyên object identity.
- Kiểm tra shallow copy nếu entity có collection hoặc object con mutable.
- Không chia sẻ mutable entity giữa nhiều thread nếu chưa có cơ chế bảo vệ.
- Dùng ID riêng hoặc cleanup an toàn để test không ảnh hưởng nhau.
- Lặp lại test trên adapter production nếu adapter có conversion/serialization khác Map.

Kiểm thử thay đổi đối tượng qua tham chiếu được chia sẻ cần xác định rõ hai biến có cùng trỏ tới một instance hay không và adapter có giữ nguyên reference hay không. Tách test ở tầng Map adapter khỏi test round-trip qua `KeyValueTemplate` giúp tránh nhầm aliasing của Java với hành vi mapping/lưu trữ của từng adapter.
