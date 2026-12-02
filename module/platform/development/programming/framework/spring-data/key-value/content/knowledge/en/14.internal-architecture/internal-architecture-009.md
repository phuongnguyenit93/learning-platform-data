# `QueryEngine`, `CriteriaAccessor` và `SortAccessor` trong thực thi truy vấn

Khi ứng dụng gọi `KeyValueTemplate.find(...)`, `count(...)`, `exists(...)` hoặc `findInRange(...)`, yêu cầu truy vấn cần được diễn giải trước khi adapter có thể đọc dữ liệu. Trong kiến trúc Spring Data KeyValue, `QueryEngine` điều phối việc thực thi truy vấn; `CriteriaAccessor` và `SortAccessor` cung cấp cách truy cập phần điều kiện và thông tin sắp xếp từ đối tượng query. Các thành phần này kết nối mô hình truy vấn chung với cách adapter cụ thể đọc và xử lý value.

Hiểu ranh giới trách nhiệm của chúng giúp phân tích luồng truy vấn, nhận biết nơi cần mở rộng khi query engine mặc định không đáp ứng yêu cầu, và tránh nhầm lẫn giữa điều kiện lọc, thứ tự kết quả, metadata entity và thao tác vật lý trên store.

## 1. Bức tranh tổng thể của một truy vấn

Một truy vấn qua `KeyValueTemplate` thường đi qua các thành phần sau:

1. **API gọi truy vấn**: service hoặc repository yêu cầu tìm, đếm, kiểm tra tồn tại hay lấy một khoảng kết quả.
2. **Query object**: chứa điều kiện, thông tin sort và các giới hạn truy vấn cần thiết.
3. **Mapping metadata**: xác định kiểu entity, keyspace, ID và cách chuyển đổi dữ liệu.
4. **QueryEngine**: điều phối việc diễn giải query và thực thi theo kiểu entity được yêu cầu.
5. **CriteriaAccessor**: cung cấp phần tiêu chí lọc từ query để engine xử lý.
6. **SortAccessor**: cung cấp thông tin sắp xếp để engine áp dụng nếu query có yêu cầu sort.
7. **KeyValueAdapter**: truy cập dữ liệu thực tế trong keyspace của backend.
8. **Mapping/conversion**: chuyển kết quả thành entity mà ứng dụng mong đợi.

```mermaid
flowchart TD
    A["Service hoặc Repository"] --> B["KeyValueTemplate"]
    B --> C["Query object"]
    B --> D["Mapping metadata: entity / keyspace"]
    C --> E["QueryEngine"]
    D --> E
    E --> F["CriteriaAccessor"]
    E --> G["SortAccessor"]
    E --> H["KeyValueAdapter"]
    F --> H
    G --> H
    H --> I["Các value trong keyspace"]
    I --> J["Mapping / conversion"]
    J --> K["Kết quả entity"]
```

Sơ đồ thể hiện vai trò logic. Chi tiết lời gọi giữa các lớp và việc một engine có thể thực hiện một số bước trực tiếp hay thông qua helper phụ thuộc phiên bản Spring Data KeyValue và implementation cụ thể.

## 2. Query object mang thông tin gì?

Query object biểu diễn yêu cầu đọc dữ liệu theo một cấu trúc có thể được template và query engine xử lý. Với KeyValue, `KeyValueQuery` có thể được tạo từ `Criteria`:

```java
import org.springframework.data.keyvalue.core.query.Criteria;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

KeyValueQuery<Criteria> query = new KeyValueQuery<>(
    Criteria.where("status").is("ACTIVE")
        .and("age").greaterThan(18)
);
```

Query trên biểu diễn điều kiện logic tương đương:

```text
status = "ACTIVE" AND age > 18
```

Query object có thể mang thêm thông tin sort hoặc giới hạn/range tùy API và cách xây dựng query. Query object mô tả *cần tìm gì*; nó không trực tiếp đọc Map, không tự xác định backend vật lý và cũng không chứa sẵn danh sách entity kết quả.

## 3. `QueryEngine` điều phối thực thi

`QueryEngine` là thành phần trung tâm diễn giải query và phối hợp các bước cần thiết để trả về kết quả. Có thể hiểu trách nhiệm của engine qua các nhiệm vụ sau:

- Nhận query cùng kiểu entity mà caller yêu cầu.
- Lấy thông tin điều kiện từ query thông qua cơ chế truy cập Criteria.
- Lấy thông tin sắp xếp khi query có yêu cầu sort.
- Phối hợp với adapter để đọc dữ liệu trong keyspace tương ứng.
- Áp dụng điều kiện và các giới hạn truy vấn theo khả năng của engine/adapter.
- Trả kết quả theo hình dạng mà thao tác gọi yêu cầu.

Engine không thay thế `KeyValueAdapter`. Adapter chịu trách nhiệm giao tiếp với cấu trúc lưu trữ; engine chịu trách nhiệm hiểu và thực thi ý nghĩa của query trên dữ liệu đó. Việc tách hai trách nhiệm này cho phép cùng một abstraction truy vấn được sử dụng với các adapter khác nhau, miễn là adapter và engine đáp ứng hợp đồng tương thích.

Có thể hình dung luồng xử lý ở mức khái niệm:

```text
execute(query, entityType, operation):
    metadata  = mappingContext.getEntity(entityType)
    keyspace  = resolveKeyspace(metadata)
    criteria  = criteriaAccessor.getCriteria(query)
    sort      = sortAccessor.getSort(query)
    values    = adapter.readValues(keyspace)
    matches   = evaluate(criteria, values)
    ordered   = applySort(sort, matches)
    return applyOperation(operation, ordered)
```

Đây là pseudocode mô tả trách nhiệm, không phải chữ ký API Java để sao chép vào ứng dụng. Tùy adapter, engine có thể đẩy một phần điều kiện, sort hoặc giới hạn xuống backend thay vì đọc toàn bộ value rồi xử lý trong bộ nhớ.

## 4. `CriteriaAccessor`: truy cập điều kiện lọc

`CriteriaAccessor` tập trung vào phần điều kiện của query. Query engine cần biết caller yêu cầu lọc theo property nào, toán tử gì và giá trị so sánh là gì. Accessor giúp engine lấy hoặc diễn giải phần Criteria theo hợp đồng của query model.

Ví dụ:

```java
Criteria criteria = Criteria.where("status").is("ACTIVE")
    .and("age").greaterThan(18);

KeyValueQuery<Criteria> query = new KeyValueQuery<>(criteria);
```

Điều kiện có thể bao gồm:

- So sánh bằng, chẳng hạn `is("ACTIVE")`.
- So sánh lớn hơn hoặc nhỏ hơn nếu query engine hỗ trợ.
- Nhiều điều kiện kết hợp bằng `and` hoặc `or`.
- Điều kiện trên nhiều property của entity.

Accessor không tự bảo đảm mọi toán tử Criteria đều hoạt động trên mọi adapter. Khả năng cuối cùng phụ thuộc query engine thực thi biểu thức và adapter cung cấp dữ liệu theo cách engine có thể đánh giá.

### Property path và metadata

Tên property trong Criteria cần phù hợp với mô hình entity:

```java
Criteria.where("status").is("ACTIVE");
```

`status` là property của entity, không phải keyspace, ID hay tên cột SQL. Với property lồng nhau, collection hoặc kiểu dữ liệu đặc biệt, cách phân giải path phụ thuộc mapping và khả năng query engine. Không nên giả định mọi adapter hỗ trợ đầy đủ nested property như nhau.

## 5. `SortAccessor`: truy cập yêu cầu sắp xếp

`SortAccessor` chịu trách nhiệm cung cấp thông tin sort gắn với query để engine biết kết quả cần được sắp xếp theo property nào và theo chiều nào.

Ví dụ về ý định sắp xếp:

```java
import org.springframework.data.domain.Sort;

Sort sort = Sort.by(
    Sort.Order.asc("lastName"),
    Sort.Order.asc("id")
);
```

Sort trên yêu cầu sắp xếp tăng dần theo `lastName`, sau đó theo `id`. Thêm tiêu chí phụ duy nhất như ID giúp thứ tự ổn định hơn khi nhiều entity có cùng họ.

Trong kiến trúc truy vấn, `SortAccessor` giúp tách phần đọc yêu cầu sort khỏi phần thực thi cụ thể. Query engine có thể chuyển thông tin sort thành comparator hoặc cấu trúc tương ứng mà adapter hỗ trợ. Với backend có khả năng sort riêng, implementation có thể chuyển yêu cầu xuống backend; với adapter xử lý trong bộ nhớ, engine có thể sắp xếp các kết quả sau khi đọc.

Không nên coi việc query có chứa `Sort` là bằng chứng adapter đã thực hiện sort ở tầng lưu trữ. Cần xem khả năng và hợp đồng của engine/adapter cụ thể.

## 6. Criteria và Sort là hai mối quan tâm độc lập

Điều kiện xác định entity nào được giữ lại; sort xác định thứ tự của các entity đó. Hai yêu cầu có thể cùng xuất hiện trong một query nhưng không thay thế nhau.

| Thành phần | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| Criteria | Entity nào phù hợp? | `status = ACTIVE` |
| Sort | Kết quả được xếp theo thứ tự nào? | `lastName ASC, id ASC` |
| Range/limit | Lấy đoạn nào trong kết quả? | `offset = 20`, `rows = 10` |
| Entity type | Đọc loại đối tượng nào? | `Person.class` |
| Keyspace metadata | Đọc vùng logic nào? | `people` |

Thứ tự logic thường là xác định tập kết quả phù hợp, áp dụng thứ tự cần thiết, sau đó giới hạn khoảng nếu API yêu cầu. Việc adapter có thể tối ưu hoặc đẩy các bước xuống backend hay không phụ thuộc implementation.

## 7. QueryEngine phục vụ nhiều thao tác

Các API template khác nhau có thể dựa trên cùng mô hình query:

```java
Iterable<Person> found = template.find(query, Person.class);

long count = template.count(query, Person.class);

boolean exists = template.exists(query, Person.class);

Iterable<Person> range = template.findInRange(
    query,
    Person.class,
    20,
    10
);
```

Các thao tác dùng chung ý nghĩa của query và kiểu entity, nhưng kết quả khác nhau:

- `find` trả về entity khớp điều kiện.
- `count` trả về số entity khớp.
- `exists` trả lời có ít nhất một entity khớp hay không.
- `findInRange` trả về một khoảng kết quả theo offset và số dòng được yêu cầu.

Việc dùng chung query model giúp tiêu chí lọc được diễn đạt nhất quán. Tuy nhiên, nếu dữ liệu thay đổi giữa các lần gọi, kết quả `find`, `count` và `exists` riêng rẽ có thể phản ánh các thời điểm khác nhau.

## 8. Vai trò của KeyValueAdapter

Adapter là ranh giới giữa query engine và backend key-value. Các thao tác lưu, đọc, cập nhật, xóa và truy cập theo keyspace/ID được thực hiện qua adapter. Adapter có thể giữ value trong Map của JVM hoặc kết nối với một kiểu store khác.

Ví dụ về cấu trúc Map lồng nhau:

```text
Map bao ngoài
  "people" -> Map bên trong
                "p-101" -> Person(...)
                "p-102" -> Person(...)
  "orders" -> Map bên trong
                "o-201" -> Order(...)
```

Khi query nhắm tới `Person.class`, mapping metadata xác định keyspace `people`; adapter cung cấp dữ liệu thuộc vùng đó. Query engine và accessor xử lý điều kiện cùng sort trên tập dữ liệu mà adapter cung cấp.

Map adapter giúp minh họa rõ luồng thực thi nhưng có giới hạn:

- Truy vấn theo property có thể phải duyệt nhiều value nếu không có index.
- Sort trong bộ nhớ tiêu tốn CPU và có thể cần thêm bộ nhớ cho tập kết quả.
- Offset lớn có thể làm tăng công sức bỏ qua kết quả trước khoảng cần lấy.
- Dữ liệu trong Map của JVM thường mất khi tiến trình dừng hoặc khởi động lại.
- Nhiều instance có store riêng nếu không có cơ chế chia sẻ khác.

QueryEngine không thể tự tạo ra index, giao dịch hoặc độ bền mà adapter/backend không cung cấp.

## 9. Khi nào cần thay đổi QueryEngine hoặc accessor?

Nếu query model chung không thể biểu đạt hoặc thực thi yêu cầu đặc thù của backend, có thể cần mở rộng ở điểm phù hợp. Trước khi làm, cần xác định phần nào thực sự thiếu:

- **Thiếu biểu đạt điều kiện:** xem xét query model, Criteria hoặc cách accessor cung cấp điều kiện.
- **Thiếu cách diễn giải điều kiện:** xem xét query engine/query creator tương ứng.
- **Thiếu khả năng sắp xếp:** xem xét SortAccessor và khả năng sort của adapter.
- **Thiếu thao tác lưu trữ:** xem xét hợp đồng `KeyValueAdapter` hoặc adapter tùy chỉnh.
- **Thiếu mapping kiểu dữ liệu:** xem xét mapping context và converter.

Không nên thay toàn bộ query engine nếu chỉ cần bổ sung cách đọc một loại điều kiện. Ngược lại, thay accessor không đủ nếu backend không có thao tác cần thiết hoặc query engine không biết cách dùng thông tin đó.

Các điểm mở rộng cụ thể có thể khác giữa các phiên bản Spring Data KeyValue. Cần đối chiếu API của phiên bản dự án đang dùng trước khi triển khai custom implementation; không sao chép chữ ký từ một phiên bản khác mà chưa kiểm tra.

## 10. Trình tự phân tích lỗi truy vấn

Khi query trả sai kết quả hoặc không thực thi được, nên lần theo ranh giới trách nhiệm:

1. **Kiểm tra query đầu vào:** điều kiện, property path, toán tử và sort có đúng ý định không?
2. **Kiểm tra entity type:** template có nhận đúng `Person.class` hoặc kiểu cần truy vấn không?
3. **Kiểm tra mapping metadata:** keyspace và metadata property có được phân giải như mong đợi không?
4. **Kiểm tra CriteriaAccessor:** engine có nhận đúng điều kiện từ query không?
5. **Kiểm tra SortAccessor:** yêu cầu sort có được trích xuất và chuyển đúng chiều/property không?
6. **Kiểm tra QueryEngine:** điều kiện, sort, range và thao tác find/count/exists được phối hợp đúng không?
7. **Kiểm tra adapter:** dữ liệu có nằm trong keyspace mong đợi và adapter có cung cấp đúng value không?
8. **Kiểm tra conversion:** kết quả có được ánh xạ về đúng kiểu entity và giữ được thông tin cần thiết không?

Cách chia bước này giúp khoanh vùng lỗi. Ví dụ, query không tìm thấy dữ liệu có thể do sai property hoặc keyspace, không nhất thiết do adapter không có dữ liệu. Kết quả sắp xếp sai có thể do sort không được hỗ trợ hoặc không được áp dụng ở đúng tầng.

## 11. Kiểm thử riêng từng trách nhiệm

Nên có kiểm thử ở nhiều mức để tránh chỉ xác minh một kết quả cuối mà không biết thành phần nào chịu trách nhiệm:

| Mức kiểm thử | Điều cần xác nhận |
|---|---|
| Query construction | Criteria và Sort biểu diễn đúng yêu cầu |
| Accessor | Engine lấy đúng điều kiện và sort từ query |
| Query engine | Điều kiện, thứ tự và range được phối hợp đúng |
| Adapter | Dữ liệu đúng keyspace được đọc và trả về |
| Mapping | Kết quả có đúng kiểu entity và property |
| Integration | Lời gọi từ `KeyValueTemplate` cho kết quả đúng trên adapter thực tế |

Ví dụ kiểm thử tích hợp ở mức template:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.ArrayList;
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.data.domain.Sort;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.keyvalue.core.query.Criteria;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

@SpringBootTest
class PersonQueryEngineIntegrationTest {

    @Autowired
    KeyValueTemplate template;

    @Test
    void appliesCriteriaAndReturnsMatchingPeople() {
        template.insert(new Person("p-101", "An", "ACTIVE", 25));
        template.insert(new Person("p-102", "Binh", "INACTIVE", 30));

        KeyValueQuery<Criteria> query = new KeyValueQuery<>(
            Criteria.where("status").is("ACTIVE")
        );

        List<Person> result = new ArrayList<>();
        template.find(query, Person.class).forEach(result::add);

        assertThat(result).extracting(Person::getId).contains("p-101");
        assertThat(result).extracting(Person::getId).doesNotContain("p-102");
    }
}
```

Ví dụ minh họa cần một Spring test context có `KeyValueTemplate`, adapter và entity tương ứng. Nếu test dùng chung Map store, cần dọn dữ liệu hoặc dùng ID riêng. Để kiểm tra sort, hãy tạo các entity có giá trị sort trùng nhau và xác minh cả tiêu chí phụ nếu adapter hỗ trợ.

## 12. Những nhầm lẫn thường gặp

**Cho rằng CriteriaAccessor truy cập trực tiếp database.** Vai trò của accessor là cung cấp/diễn giải phần điều kiện từ query model; adapter mới là ranh giới truy cập store.

**Cho rằng SortAccessor tự sắp xếp dữ liệu.** Accessor cung cấp thông tin sort; query engine hoặc backend tương ứng thực hiện việc sắp xếp.

**Cho rằng QueryEngine chính là adapter.** Engine điều phối thực thi query; adapter thao tác với backend key-value.

**Cho rằng mọi query đều được đẩy xuống backend.** Một số engine/adapter có thể xử lý điều kiện hoặc sort trong bộ nhớ.

**Cho rằng Sort luôn ổn định.** Nếu tiêu chí sort không phân biệt các entity có cùng giá trị, thứ tự giữa chúng có thể không xác định. Thêm tiêu chí phụ duy nhất khi cần.

**Cho rằng thay accessor có thể bổ sung mọi tính năng.** Accessor không tự tạo ra khả năng lưu trữ, index hoặc toán tử mà engine/adapter không hỗ trợ.

**Dùng API nội bộ mà không khóa phiên bản.** Điểm mở rộng có thể thay đổi giữa các phiên bản Spring Data; kiểm tra chữ ký và hợp đồng của phiên bản thực tế.

## 13. Checklist đọc kiến trúc query

- Query object chứa đúng Criteria và Sort theo yêu cầu.
- Entity type được truyền chính xác.
- Mapping metadata phân giải đúng keyspace và property.
- CriteriaAccessor cung cấp đúng điều kiện cho engine.
- SortAccessor cung cấp đúng thứ tự và chiều sắp xếp.
- QueryEngine phối hợp điều kiện, sort, range và thao tác cần thực hiện.
- Adapter đọc dữ liệu đúng keyspace và tuân thủ hợp đồng lưu trữ.
- Mapping/conversion trả về đúng entity type.
- Đã kiểm thử trên adapter mục tiêu, không chỉ dựa trên giả định từ API chung.
- Các giới hạn về index, sort, offset, đồng thời và độ bền đã được đánh giá.

`QueryEngine`, `CriteriaAccessor` và `SortAccessor` tạo thành các ranh giới trách nhiệm quan trọng trong việc chuyển một query model thành thao tác đọc dữ liệu. Khi tách rõ điều kiện, sắp xếp, điều phối thực thi, mapping và truy cập adapter, ta có thể hiểu chính xác truy vấn đang được xử lý ở tầng nào và chọn đúng điểm mở rộng khi cần.
