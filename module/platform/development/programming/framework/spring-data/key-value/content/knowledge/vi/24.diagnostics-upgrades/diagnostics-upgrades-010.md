# Kiểm thử hồi quy khi nâng cấp hoặc thay adapter lưu trữ

Spring Data KeyValue tách API thao tác dữ liệu khỏi cách adapter lưu trữ key và value. Nhờ abstraction này, ứng dụng có thể tiếp tục dùng `KeyValueTemplate` hoặc repository khi nâng cấp phiên bản Spring Data hoặc chuyển sang một adapter khác. Tuy nhiên, cùng một lời gọi API không bảo đảm mọi adapter có cùng hành vi về mapping, query, sort, vòng đời tài nguyên, đồng thời hay độ bền dữ liệu.

Kiểm thử hồi quy cần xác định hợp đồng mà ứng dụng thực sự phụ thuộc, chạy cùng bộ kiểm thử trên adapter hiện tại và adapter đích, sau đó kiểm tra thêm các khác biệt có chủ đích của backend mới. Khi nâng cấp framework, cần kiểm tra cả tương thích dependency, cấu hình, mapping và API đã thay đổi. Khi thay adapter, cần kiểm tra thêm dữ liệu hiện có, serialization, semantics truy vấn và kế hoạch chuyển đổi dữ liệu.

## 1. Xác định phạm vi thay đổi trước khi nâng cấp

Hai loại thay đổi thường gặp:

| Thay đổi | Ví dụ | Rủi ro cần kiểm tra |
|---|---|---|
| Nâng cấp Spring Data KeyValue | Nâng version theo Spring Boot BOM | API, dependency alignment, mapping, query engine, cấu hình bean |
| Thay adapter | Chuyển Map adapter sang adapter backend khác | Keyspace, ID, conversion, query semantics, durability, concurrency |
| Nâng cấp cả framework và adapter | Nâng Spring Boot, Spring Data và client backend cùng lúc | Khó xác định nguyên nhân khi regression xuất hiện |

Nếu có thể, tách nâng cấp framework và thay adapter thành các thay đổi riêng. Khi buộc phải làm đồng thời, ghi rõ từng thành phần được thay đổi và chuẩn bị test có thể khoanh vùng lỗi theo tầng.

Trước khi sửa code, ghi lại baseline của ứng dụng:

- Spring Boot và Spring Data version đang dùng.
- Adapter implementation và phiên bản client backend.
- Các cấu hình keyspace, converter, type metadata và repository scanning.
- Những query method và thao tác template mà use case đang gọi.
- Hành vi về sort, range, null, duplicate ID, concurrency và lifecycle mà ứng dụng đang dựa vào.
- Quy mô dữ liệu, cách khởi động lại, backup và yêu cầu durability.

Baseline giúp phân biệt thay đổi hành vi do nâng cấp với thay đổi do ứng dụng hoặc dữ liệu test.

## 2. Xác định hợp đồng lưu trữ mà ứng dụng cần

Không nên viết regression test chỉ dựa trên danh sách method của `KeyValueAdapter`. Trước tiên, hãy mô tả hành vi mà ứng dụng cần từ store:

1. Mỗi entity được định vị bằng keyspace và ID.
2. Insert, đọc, update và delete có kết quả đúng.
3. Mapping giữ nguyên ID, property kế thừa và property lồng nhau cần thiết.
4. Criteria query trả đúng tập entity theo các toán tử ứng dụng sử dụng.
5. `count`, `exists`, sort và range có semantics phù hợp với use case.
6. Iterator hoặc Stream được đóng đúng cách nếu adapter cấp tài nguyên duyệt.
7. Xung đột cập nhật được xử lý theo chính sách đồng thời đã chọn.
8. Vòng đời adapter và dữ liệu sau restart phù hợp với yêu cầu vận hành.

Hợp đồng này là phần chung để chạy trên adapter cũ và adapter mới. Những tính năng chỉ backend mới hỗ trợ, ví dụ transaction, index hoặc TTL, cần có test riêng thay vì ép mọi adapter phải có cùng tính năng.

## 3. Dùng một entity ổn định cho contract test

Tạo fixture đại diện cho các mapping mà ứng dụng sử dụng:

```java
import java.time.Instant;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("people")
public class Person {

    @Id
    private String id;

    private String name;
    private String status;
    private Instant createdAt;

    protected Person() {
    }

    public Person(String id, String name, String status, Instant createdAt) {
        this.id = id;
        this.name = name;
        this.status = status;
        this.createdAt = createdAt;
    }

    public String getId() { return id; }
    public String getName() { return name; }
    public String getStatus() { return status; }
    public Instant getCreatedAt() { return createdAt; }

    public void rename(String name) {
        this.name = name;
    }
}
```

Nếu ứng dụng dùng entity kế thừa, collection, enum, custom converter hoặc kiểu ngày giờ, hãy đưa các trường hợp đại diện vào fixture. Không cần đưa mọi domain object vào một contract test; chọn những kiểu dữ liệu và mapping mà ứng dụng thực sự phụ thuộc.

## 4. Tổ chức contract test dùng chung

Một cách hiệu quả là viết bộ test theo hợp đồng và chạy bộ đó với từng cấu hình adapter. Phần test chung chỉ phụ thuộc `KeyValueTemplate`; cấu hình test riêng chịu trách nhiệm cung cấp template đã gắn với adapter cần kiểm tra.

Ví dụ cấu trúc:

```text
src/test/java
└── storage
    ├── KeyValueAdapterContract.java
    ├── MapAdapterContractTest.java
    └── TargetAdapterContractTest.java
```

Contract test nên tập trung vào hành vi dùng chung, không truy cập trực tiếp cấu trúc nội bộ của một adapter. Với các khác biệt backend-specific, tạo test bổ sung ở lớp test riêng.

Ví dụ phần contract cho CRUD:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Instant;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.data.keyvalue.core.KeyValueTemplate;

abstract class KeyValueAdapterContract {

    @Autowired
    protected KeyValueTemplate template;

    protected Person person(String id, String status) {
        return new Person(
            id,
            "Person " + id,
            status,
            Instant.parse("2026-01-10T08:00:00Z")
        );
    }

    @BeforeEach
    void cleanKeyspace() {
        template.deleteAllOf(Person.class);
    }

    @Test
    void supportsInsertReadUpdateAndDelete() {
        Person person = new Person(
            "contract-101", "An", "ACTIVE",
            Instant.parse("2026-01-10T08:00:00Z")
        );

        template.insert(person);

        Person loaded = template.findById("contract-101", Person.class);
        assertThat(loaded).isNotNull();
        assertThat(loaded.getName()).isEqualTo("An");

        loaded.rename("An Nguyen");
        template.update(loaded);

        Person updated = template.findById("contract-101", Person.class);
        assertThat(updated.getName()).isEqualTo("An Nguyen");

        template.delete("contract-101", Person.class);
        assertThat(template.findById("contract-101", Person.class)).isNull();
    }
}
```

Đây là lớp test cơ sở minh họa. Mỗi concrete test cần nạp Spring context với đúng adapter và cung cấp `KeyValueTemplate`. Cách cấu hình có thể dùng profile, test configuration hoặc Testcontainers tùy backend. Nếu API của phiên bản đang dùng trả `Optional` hoặc kiểu kết quả khác cho một thao tác, điều chỉnh assertion theo đúng chữ ký thực tế.

## 5. Chạy cùng contract trên adapter cũ và adapter mới

Hai concrete test có thể kế thừa contract:

```java
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;

@SpringBootTest
@ActiveProfiles("keyvalue-map")
class MapAdapterContractTest extends KeyValueAdapterContract {
}
```

```java
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;

@SpringBootTest
@ActiveProfiles("keyvalue-target")
class TargetAdapterContractTest extends KeyValueAdapterContract {
}
```

Profile test cần cấu hình một adapter tương ứng và một `KeyValueTemplate` duy nhất trong context. Nếu hai adapter có thể được bật trong cùng một JVM, hãy dùng context hoặc cấu hình tách biệt để tránh bean ambiguity và tránh hai adapter cùng đăng ký cho một repository.

Khi chuyển adapter, chạy contract trên adapter cũ trước để xác nhận baseline. Sau đó chạy đúng contract trên adapter mới. So sánh kết quả theo hợp đồng ứng dụng, không so sánh các chi tiết nội bộ như thứ tự Map iteration hoặc object identity nếu ứng dụng không cam kết những đặc tính đó.

## 6. Ma trận kiểm thử CRUD và keyspace

Ít nhất cần xác minh:

| Nhóm | Trường hợp | Kết quả mong đợi |
|---|---|---|
| Insert | ID mới trong keyspace | Entity có thể được đọc lại |
| Duplicate ID | Ghi lại ID đã tồn tại | Hành vi đúng theo hợp đồng insert của ứng dụng/adapter |
| Read | ID tồn tại | Đúng entity và property |
| Read missing | ID không tồn tại | Kết quả vắng mặt đúng kiểu API |
| Update | Thay đổi property | Giá trị mới được đọc lại |
| Delete | Xóa ID tồn tại | Entity không còn trong keyspace |
| Delete missing | Xóa ID không tồn tại | Hành vi ổn định, không ảnh hưởng entity khác |
| Keyspace isolation | Hai entity cùng ID ở hai keyspace | Không ghi đè hoặc xóa chéo |
| Bulk operation | Nhiều entity | Số lượng và tập kết quả đúng |

Đặc biệt, không giả định insert và update có cùng semantics giữa các backend. Có adapter coi duplicate key là lỗi, adapter khác có thể thay thế entry tùy API được gọi. Ứng dụng cần chọn hợp đồng rõ ràng rồi kiểm thử hành vi đó.

## 7. Kiểm thử mapping và conversion

Adapter mới có thể dùng serializer hoặc converter khác adapter cũ. Hãy kiểm tra round-trip của:

- `@Id` và keyspace `@KeySpace`.
- Property kế thừa từ lớp cha.
- Enum, ngày giờ và kiểu số.
- Collection, Map lồng nhau và object con.
- Null hoặc property bị thiếu.
- Custom converter và type metadata.
- Property có tên hoặc kiểu thay đổi giữa các phiên bản ứng dụng.

Ví dụ kiểm tra round-trip:

```java
@Test
void preservesMappedPropertiesAcrossRoundTrip() {
    Instant createdAt = Instant.parse("2026-02-12T09:30:00Z");
    Person person = new Person("mapping-101", "Binh", "ACTIVE", createdAt);

    template.insert(person);

    Person loaded = template.findById("mapping-101", Person.class);

    assertThat(loaded.getId()).isEqualTo("mapping-101");
    assertThat(loaded.getName()).isEqualTo("Binh");
    assertThat(loaded.getStatus()).isEqualTo("ACTIVE");
    assertThat(loaded.getCreatedAt()).isEqualTo(createdAt);
}
```

Không dùng `isSameAs(person)` làm assertion mặc định cho round-trip. Adapter có thể serialize value rồi tạo instance mới khi đọc. Thông thường điều cần bảo vệ là value và mapping, không phải Java object identity.

## 8. Kiểm thử query semantics

Các query method và `KeyValueTemplate` query có thể phụ thuộc query engine, Criteria accessor và khả năng adapter. Tạo bộ test cho đúng toán tử mà ứng dụng đang dùng:

```java
import java.util.ArrayList;
import java.util.List;

import org.springframework.data.keyvalue.core.query.Criteria;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

@Test
void filtersByCriteriaAndCountsTheSameResultSet() {
    template.insert(person("q-1", "ACTIVE"));
    template.insert(person("q-2", "INACTIVE"));
    template.insert(person("q-3", "ACTIVE"));

    KeyValueQuery<Criteria> query = new KeyValueQuery<>(
        Criteria.where("status").is("ACTIVE")
    );

    List<Person> result = new ArrayList<>();
    template.find(query, Person.class).forEach(result::add);

    assertThat(result).hasSize(2);
    assertThat(template.count(query, Person.class)).isEqualTo(2L);
    assertThat(template.exists(query, Person.class)).isTrue();
}
```

Các trường hợp nên có:

1. Criteria bằng một giá trị.
2. Kết hợp `and`/`or` nếu ứng dụng dùng.
3. Toán tử lớn hơn/nhỏ hơn, `in` hoặc ignore-case nếu được hỗ trợ.
4. Query không khớp trả tập rỗng, count bằng 0 và exists false.
5. Query trên property kế thừa hoặc property lồng nhau.
6. Giá trị chứa ký tự đặc biệt được xử lý như value.
7. Query không vượt keyspace của entity type.

Không ép adapter mới hỗ trợ mọi toán tử mà ứng dụng không sử dụng. Nhưng bất kỳ query nào đã trở thành hợp đồng của use case đều phải có test hồi quy.

## 9. Kiểm thử sort, range và thứ tự kết quả

Nếu ứng dụng dùng `findInRange`, kiểm tra offset và rows với tập dữ liệu có kích thước xác định:

```java
@Test
void returnsRequestedRange() {
    template.insert(person("r-1", "ACTIVE"));
    template.insert(person("r-2", "ACTIVE"));
    template.insert(person("r-3", "ACTIVE"));
    template.insert(person("r-4", "ACTIVE"));

    KeyValueQuery<Criteria> query = new KeyValueQuery<>(
        Criteria.where("status").is("ACTIVE")
    );

    List<Person> range = new ArrayList<>();
    template.findInRange(query, Person.class, 1, 2).forEach(range::add);

    assertThat(range).hasSize(2);
}
```

Test này chỉ kiểm tra số lượng của khoảng. Nếu ứng dụng phụ thuộc thứ tự cụ thể, phải cấu hình sort được adapter hỗ trợ và assert theo ID. Không dùng thứ tự iteration tình cờ của Map làm hợp đồng.

Kiểm tra thêm offset bằng 0, offset vượt cuối, rows nhỏ hơn số phần tử còn lại, query rỗng và sort có giá trị trùng. Nếu sort không được hỗ trợ hoặc có semantics khác ở adapter mới, cần quyết định đó là khác biệt chấp nhận được hay blocker.

## 10. Kiểm thử lifecycle và tài nguyên

Nếu adapter trả `CloseableIterator` khi duyệt entries, regression test cần xác minh:

- Đọc hết rồi đóng giải phóng cursor.
- Dừng sớm vẫn đóng cursor.
- Exception khi xử lý entry vẫn đóng cursor.
- Stream tạo từ iterator được đóng đúng cách.
- Nhiều iterator không dùng chung cursor ngoài ý muốn.
- `KeyValueAdapter.destroy()` giải phóng tài nguyên cấp adapter theo vòng đời bean.

Một adapter chuyển từ Map sang backend có cursor/network connection có thể cần cleanup rõ ràng hơn. Test chỉ chạy hết iterator nhưng không kiểm tra `close()` có thể bỏ sót resource leak.

## 11. Kiểm thử concurrency và durability theo hợp đồng

Không giả định mọi adapter có cùng semantics đồng thời. Xác định ứng dụng cần gì:

- Cập nhật một key có nguyên tử không?
- Có optimistic locking hoặc version check không?
- Hai request đọc–sửa–ghi cùng entity có thể gây lost update không?
- Nhiều instance có nhìn thấy cùng dữ liệu không?
- Dữ liệu có tồn tại sau khi restart không?
- Adapter có hỗ trợ transaction hoặc chỉ atomic operation ở một key?

Map adapter thường phù hợp với dữ liệu tạm trong một JVM và không cung cấp durability sau restart. Backend mới có thể lưu bền vững nhưng lại có consistency, transaction và retry semantics riêng. Hãy test các yêu cầu này theo hợp đồng ứng dụng và ghi nhận khác biệt có chủ đích.

## 12. Nâng cấp phiên bản Spring Data an toàn

Khi nâng cấp Spring Boot hoặc Spring Data:

1. Kiểm tra dependency tree để xác nhận các module Spring Data được quản lý cùng một release train phù hợp.
2. Ưu tiên dùng dependency management/BOM của Spring Boot thay vì override rời rạc từng artifact.
3. Kiểm tra API đã deprecated, package thay đổi và chữ ký method mà custom adapter implement.
4. Kiểm tra cấu hình repository scanning, bean name và constructor injection.
5. Chạy unit test, adapter contract test và integration test.
6. Kiểm tra log startup để phát hiện repository assignment hoặc mapping warning.
7. Chạy smoke test trên môi trường gần production trước khi triển khai.

Không nên nâng riêng một artifact Spring Data lên version khác release train nếu các module liên quan chưa tương thích. Dependency tree và dependency management là nguồn xác nhận version thực tế đang được build.

## 13. Thay adapter và kiểm soát chuyển đổi dữ liệu

Khi thay adapter, test trên dữ liệu rỗng là chưa đủ. Cần chuẩn bị fixture đại diện cho dữ liệu đang tồn tại:

- Keyspace và ID thực tế.
- Value được ghi bởi phiên bản ứng dụng trước.
- Các kiểu entity và custom converter đang dùng.
- Null, field thiếu, enum hoặc kiểu ngày giờ cũ.
- Dữ liệu có version/schema cũ.
- Số lượng entry và kích thước value gần với dữ liệu vận hành.

Nếu format serialization thay đổi, hãy có migration hoặc compatibility reader. Không giả định adapter mới đọc được dữ liệu cũ chỉ vì cùng entity class có thể compile.

Một quy trình chuyển đổi có thể gồm:

1. Chụp backup hoặc export dữ liệu từ adapter cũ.
2. Chạy migration trên bản sao dữ liệu.
3. Đọc lại bằng adapter mới và xác minh số lượng, ID, keyspace cùng checksum/value quan trọng.
4. Chạy contract và use case integration test trên dữ liệu đã chuyển.
5. Thực hiện rehearsal rollback hoặc giữ đường quay về adapter cũ.
6. Chỉ chuyển traffic khi dữ liệu và hành vi đã được xác nhận.

Nếu dùng dual-write trong giai đoạn chuyển tiếp, cần idempotency, đối soát sai lệch và chính sách xử lý khi một store ghi thành công còn store kia thất bại. Không dùng dual-write mà không có cách phát hiện và sửa divergence.

## 14. Phân biệt contract chung và capability riêng

Không phải mọi khác biệt giữa adapter đều là regression. Hãy chia test thành hai nhóm:

| Nhóm | Ví dụ | Cách xử lý |
|---|---|---|
| Contract chung của ứng dụng | CRUD, keyspace isolation, mapping, query đang sử dụng | Phải pass trên mọi adapter được chấp nhận |
| Capability riêng của backend | TTL, transaction, native index, scan cursor, atomic increment | Test riêng và ghi rõ điều kiện triển khai |
| Khác biệt không được ứng dụng phụ thuộc | Iteration order, object identity, internal exception type | Tránh đưa thành assertion chung |
| Khác biệt làm sai use case | Mất property, query sai, delete chéo keyspace | Regression cần được sửa hoặc adapter không phù hợp |

Phân loại này ngăn test suite vừa quá yếu vừa quá ràng buộc vào implementation. Hợp đồng chung bảo vệ hành vi ứng dụng; capability test bảo vệ các tính năng riêng mà ứng dụng chủ động sử dụng.

## 15. CI gate cho thay đổi adapter hoặc dependency

Một pipeline phù hợp có thể chạy theo thứ tự:

```text
Compile
  -> Unit tests
  -> Shared adapter contract tests
  -> Adapter-specific integration tests
  -> Migration/compatibility tests
  -> Concurrency and lifecycle tests (when applicable)
  -> Package and startup smoke test
```

Chỉ promote artifact khi các test bắt buộc pass. Nếu backend integration cần service ngoài, dùng Testcontainers hoặc môi trường CI được quản lý; không thay test integration bằng mock rồi kết luận backend tương thích.

Lưu kết quả test theo adapter profile và version dependency để khi regression xuất hiện có thể xác định thay đổi nào gây ra. Với test migration, giữ fixture dữ liệu cũ trong repository test để các lần nâng cấp sau có thể chạy lại.

## 16. Lỗi thường gặp

**Chỉ kiểm thử adapter mới.** Không có baseline nên khó phát hiện hành vi cũ mà ứng dụng đang phụ thuộc.

**Chỉ test CRUD.** Mapping, Criteria, sort, range, lifecycle và concurrency có thể thay đổi độc lập.

**So sánh object identity giữa các adapter.** Adapter có thể serialize và tạo instance mới; thường cần so sánh value.

**Giả định mọi adapter hỗ trợ cùng toán tử query.** Chỉ test contract mà ứng dụng sử dụng và capability được cam kết.

**Dùng Map test để đại diện backend production.** Map không chứng minh durability, transaction, network failure hoặc distributed concurrency.

**Bỏ qua dữ liệu cũ khi thay adapter.** Serialization và type metadata có thể khiến dữ liệu cũ không đọc được.

**Nâng nhiều dependency cùng lúc mà không có baseline.** Khi test hỏng, khó xác định thay đổi gây lỗi.

**Dùng `@Transactional` để cleanup mọi adapter.** Adapter không tham gia transaction manager sẽ không được rollback như mong đợi.

## 17. Checklist trước khi chấp nhận nâng cấp

- Đã ghi lại version Spring Boot, Spring Data và adapter hiện tại.
- Đã xác định hợp đồng KeyValue mà use case phụ thuộc.
- Cùng contract test chạy được trên adapter cũ và mới.
- CRUD, duplicate ID và keyspace isolation được kiểm tra.
- Mapping, converter và dữ liệu kế thừa được kiểm tra round-trip.
- Criteria, count, exists, sort và range được kiểm tra theo query ứng dụng sử dụng.
- Iterator, Stream và adapter lifecycle được kiểm tra nếu có resource.
- Concurrency, transaction và durability được đánh giá theo yêu cầu thực tế.
- Dependency versions được quản lý nhất quán.
- Fixture dữ liệu cũ và migration/rollback đã được rehearsal khi thay adapter.
- Integration test chạy trên backend thật hoặc Testcontainers.
- CI có gate và lưu kết quả theo adapter/version.

Kiểm thử hồi quy khi nâng cấp hoặc thay adapter cần bảo vệ hợp đồng mà ứng dụng thực sự sử dụng, đồng thời nhận diện các capability phụ thuộc backend. Chạy cùng contract test trên adapter cũ và mới, kiểm tra mapping/query/lifecycle, và thử migration trên dữ liệu đại diện sẽ giúp phát hiện thay đổi hành vi trước khi triển khai.
