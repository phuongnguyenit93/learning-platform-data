# Đánh giá chi phí phụ thuộc nhà cung cấp trước khi sử dụng

Hibernate có nhiều tính năng hữu ích ngoài Jakarta Persistence: kiểu dữ liệu mở rộng, batch fetching, soft delete, công thức SQL, filter, API Session và các tùy chọn truy vấn. Một extension có thể giảm đáng kể code hoặc giải quyết một vấn đề hiệu năng thực tế.

Đổi lại, ứng dụng bắt đầu dựa vào hợp đồng của một provider, một phiên bản và đôi khi cả database. Chi phí đó không chỉ xuất hiện lúc muốn thay Hibernate. Nó còn xuất hiện khi nâng Spring Boot, đổi driver, thêm một đường truy vấn, kiểm thử với database khác hoặc chẩn đoán hành vi ẩn trong mapping.

Bài học dùng Spring Data JPA với Hibernate ORM 6.6 làm bối cảnh. Mục tiêu là biết **lợi ích nào đáng nhận dependency**, **dependency nằm ở đâu** và **cần bằng chứng gì trước khi áp dụng**.

## 1. Phụ thuộc nhà cung cấp không phải một nhãn có hoặc không

Một ứng dụng có thể phụ thuộc ở nhiều lớp:

| Lớp | Ví dụ | Điều có thể phải đổi |
| --- | --- | --- |
| API chuẩn JPA | Entity, EntityManager, JPQL chuẩn | Hành vi cụ thể vẫn cần kiểm chứng trên provider khác |
| Spring Data | JpaRepository, projection và repository infrastructure | Cách tổ chức repository |
| Hibernate API/mapping | Session, @BatchSize, @JdbcTypeCode | Annotation, cấu hình, adapter, test |
| Database | jsonb, toán tử JSON, partial index, SQL đặc thù | Schema, query, migration và vận hành |
| Driver/runtime | Binding kiểu dữ liệu, batching, generated keys | Cấu hình, phiên bản và bằng chứng thực thi |

Một đoạn code chỉ import `jakarta.persistence` vẫn có thể phụ thuộc database nếu chứa native SQL hoặc `columnDefinition` đặc thù.

Ngược lại, một annotation Hibernate nằm trong một vùng persistence nhỏ không tự làm toàn bộ domain khó thay đổi ở cùng mức.

Hãy xác định **loại và phạm vi dependency**, thay vì chỉ đếm số import `org.hibernate`.

## 2. Bắt đầu từ vấn đề cần giải quyết

Trước khi thêm extension, viết một câu cụ thể:

- Danh sách khóa học gây nhiều query lazy trên một endpoint quan trọng.
- Cần lưu một nhóm tùy chọn biến đổi mà không truy vấn từng thuộc tính.
- Cần soft delete với chính sách hiển thị nhất quán.
- Cần một khả năng SQL/kiểu dữ liệu database mà mapping chuẩn chưa biểu đạt thuận tiện.
- Một công thức tính trong query đang bị lặp và cần một cách tổ chức tốt hơn.

Những lý do như “annotation này gọn”, “provider có sẵn nên dùng” hoặc “để phòng tương lai” chưa đủ để đánh giá lợi ích.

Một yêu cầu có thể đo nên mô tả cả tính đúng:

```text
Cần trả danh sách đúng quyền và đúng phân trang,
giảm số lượt truy vấn quan hệ trên endpoint X,
giữ hành vi khi có entity chưa được tải,
và có kiểm thử trên database mục tiêu.
```

Không tối ưu bằng extension nếu chưa biết phần nào của workload đang tốn chi phí.

## 3. So sánh với lựa chọn chuẩn hoặc tường minh

| Nhu cầu | Lựa chọn cần so sánh trước |
| --- | --- |
| Tải quan hệ cần thiết | JPQL fetch join, entity graph, projection |
| Lưu giá trị tùy biến | AttributeConverter, embeddable, bảng quan hệ |
| Truy vấn tập hợp | JPQL/Criteria hoặc query component tường minh |
| Lọc trạng thái hiển thị | Predicate/query policy và thiết kế repository |
| Tính toán dữ liệu đọc | DTO/projection, query hoặc cột được quản lý phù hợp |
| Tối ưu nhiều thao tác ghi | Transaction, ID generator, JDBC batching |

Không phải lựa chọn chuẩn luôn tốt hơn. Nó có thể cần nhiều code hơn, thiếu một khả năng quan trọng hoặc có chi phí runtime cao hơn.

Tuy nhiên, chỉ có thể đánh giá extension khi đã biết mình đang thay thế điều gì.

JPA có AttributeConverter để chuyển biểu diễn một thuộc tính, nhưng converter không tự cung cấp mọi ngữ nghĩa query trên một cấu trúc dữ liệu phức tạp. Việc dùng API chuẩn không đồng nghĩa tự động có cùng tính năng với JSON mapping hay custom type của Hibernate. [Jakarta Persistence 3.1](https://jakarta.ee/specifications/persistence/3.1/jakarta-persistence-spec-3.1.html).

## 4. Một số extension và loại chi phí thường bị bỏ sót

| Cơ chế | Lợi ích có thể có | Chi phí cần đánh giá |
| --- | --- | --- |
| `@BatchSize` | Giảm một số lượt tải lazy | Query phụ thuộc context/cache và cách duyệt dữ liệu |
| `@JdbcTypeCode` | Mapping kiểu mở rộng | Provider, dialect, serializer và kiểu cột |
| `@Formula` | Tính giá trị đọc bằng SQL | Cú pháp SQL, kế hoạch thực thi và thời điểm tải |
| `@Filter` | Bổ sung điều kiện runtime | Scope kích hoạt, các đường truy cập và test hành vi |
| `@SoftDelete` | Quản lý chỉ báo xóa mềm | Semantics query/delete, constraint và khả năng khôi phục |
| `Session` API | Truy cập khả năng riêng Hibernate | Chữ ký API, adapter và tương thích phiên bản |
| Custom SQL/type | Giải quyết trường hợp đặc thù | Row count, version, callback, schema và upgrade |

Bảng này là danh sách câu hỏi, không phải hướng dẫn cấu hình đầy đủ cho từng annotation.

Một extension liên quan visibility hoặc xóa mềm cần được đánh giá kỹ hơn một tối ưu fetch cục bộ: nếu hành vi không được áp dụng trên một đường đọc, kết quả có thể sai nghiệp vụ chứ không chỉ chậm.

## 5. API công khai, Incubating và Internal có mức rủi ro khác nhau

Trước khi dựa vào một API, xem Javadoc của đúng phiên bản:

- Nó có phải API được hỗ trợ cho ứng dụng không?
- Có bị đánh dấu deprecated hoặc planned for removal không?
- Có `@Incubating` không?
- Có `@Internal` hoặc ghi rõ là chi tiết triển khai không?
- Có yêu cầu về dialect hoặc phiên bản tối thiểu không?

Trong Hibernate, Internal thể hiện chi tiết triển khai không có bảo đảm ổn định nhị phân giữa các bản phát hành; Incubating cho biết API còn có thể tiếp tục phát triển. Không đánh đồng hai mức này với mọi API công khai. [Hibernate package API markers](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/package-summary.html).

Ví dụ, `@SoftDelete` có từ Hibernate 6.4 và Javadoc Hibernate 6.6 đánh dấu Incubating. Đây là thông tin cần đưa vào quyết định nâng cấp và test, không có nghĩa tính năng không được phép sử dụng. [API SoftDelete 6.6](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/annotations/SoftDelete.html).

Tránh lấy một implementation class hoặc phương thức qua reflection chỉ vì nó giải quyết được một tình huống hiện tại. Chi phí nâng cấp thường cao hơn việc dùng hợp đồng công khai tương ứng.

## 6. Case study: tùy chọn khóa học dưới dạng JSON

Giả sử mỗi khóa học có vài tùy chọn đọc/ghi theo cả nhóm:

```json
{
  "locale": "vi",
  "theme": "light",
  "catalogLabel": "Khóa học mới"
}
```

Yêu cầu minh họa:

- Chỉ lưu giá trị String.
- Thường đọc/ghi cả nhóm tùy chọn.
- Chưa có yêu cầu join hoặc aggregate theo mọi key.
- Hiện dùng Hibernate và PostgreSQL.
- Muốn tránh tạo một cột mới cho từng tùy chọn nhỏ.

Một mapping Hibernate có thể đáp ứng nhu cầu này. Nhưng phải đánh giá cả Java mapping, serializer và schema JSONB.

### Entity minh họa

```java
package com.example.learning;

import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

import org.hibernate.annotations.JdbcTypeCode;
import org.hibernate.type.SqlTypes;

@Entity
@Table(name = "course_preferences")
public class CoursePreferencesEntity {

    @Id
    @Column(name = "course_id")
    private Long courseId;

    @Version
    private Long version;

    @JdbcTypeCode(SqlTypes.JSON)
    @Column(
        name = "preferences",
        columnDefinition = "jsonb",
        nullable = false
    )
    private Map<String, String> values =
        new HashMap<>();

    protected CoursePreferencesEntity() {
    }

    public CoursePreferencesEntity(
            Long courseId,
            Map<String, String> values) {

        this.courseId =
            Objects.requireNonNull(courseId);

        replaceValues(values);
    }

    public Long getCourseId() {
        return courseId;
    }

    public Map<String, String> getValues() {
        return Map.copyOf(values);
    }

    public void replaceValues(
            Map<String, String> newValues) {

        this.values = new HashMap<>(
            Map.copyOf(
                Objects.requireNonNull(newValues)
            )
        );
    }
}
```

Ví dụ không chấp nhận key/value null; Map.copyOf giúp phát hiện input đó. Đây là hợp đồng của mô hình minh họa, không phải mọi cách lưu JSON đều có cùng yêu cầu.

`@JdbcTypeCode(SqlTypes.JSON)` yêu cầu Hibernate dùng JSON mapping; JSON format mapper/serializer được hỗ trợ phải có mặt trên classpath. Cần kiểm tra lựa chọn mapper và dialect thực tế. [Hibernate ORM 6.6 User Guide](https://docs.hibernate.org/orm/6.6/userguide/html_single/).

### Schema liên quan

```sql
create table course_preferences (
    course_id bigint primary key,
    version bigint not null,
    preferences jsonb not null
);
```

Đây là schema PostgreSQL minh họa. Khóa ngoại tới bảng khóa học, constraint nội dung và migration dữ liệu cần bổ sung theo hệ thống thực tế.

## 7. Tách từng dependency của case JSON

| Chi tiết | Phụ thuộc |
| --- | --- |
| Entity, Id, Version, Column | JPA |
| JdbcTypeCode và SqlTypes.JSON | Hibernate |
| columnDefinition = jsonb | Cú pháp/kiểu dữ liệu PostgreSQL |
| Serialize Map | JSON mapper và cấu hình runtime |
| Toán tử truy vấn trong JSON | SQL của database nếu được sử dụng |
| GIN/expression index cho JSON | Cơ chế index của database |

Nếu chỉ xóa import Hibernate, bảng JSONB không tự trở thành một cột portable với mọi provider/database.

Nếu thay JSONB bằng text, việc đọc/ghi có thể dùng một converter khác nhưng query/index semantics cũng thay đổi.

Đây là lý do chi phí chuyển đổi cần được đánh giá ở nhiều lớp, không chỉ số annotation cần sửa.

## 8. Những phương án khác cho cùng yêu cầu

### Bảng các cặp key/value

Có thể lưu:

```text
course_preference_entries
    course_id
    preference_key
    preference_value
```

Ưu điểm có thể là query theo key/value dễ diễn đạt theo mô hình quan hệ và dùng mapping chuẩn. Đổi lại, đọc/ghi cả nhóm liên quan nhiều hàng, constraint và fetch plan.

### Các cột hoặc embeddable có cấu trúc

Phù hợp khi các thuộc tính ổn định và có ý nghĩa nghiệp vụ rõ. Có thể tận dụng constraint và kiểu dữ liệu riêng.

Đổi lại, mỗi thay đổi cấu trúc có thể cần migration. Nếu mô hình thực tế không còn “tùy chọn tự do”, đây có thể là ưu điểm chứ không phải bất lợi.

### Converter sang cột text

Có thể dùng JPA AttributeConverter để chuyển một giá trị thành biểu diễn text. Việc dùng annotation chuẩn giảm một dependency API cụ thể nhưng vẫn cần thư viện serialize và hợp đồng dữ liệu.

Không coi text converter là thay thế hoàn toàn tương đương JSONB: khả năng query bên trong, index, validation và cách database hiểu dữ liệu khác nhau.

### Giữ JSON mapping Hibernate

Có thể là lựa chọn hợp lý khi dữ liệu đọc/ghi theo document nhỏ, môi trường mục tiêu rõ và nhóm chấp nhận test/migration tương ứng.

Phải chọn theo semantics và workload, không theo mục tiêu “không có import Hibernate bằng mọi giá”.

## 9. Khi truy vấn vào JSON, mức phụ thuộc thay đổi

Ban đầu chỉ đọc/ghi cả map. Sau đó có yêu cầu tìm mọi khóa học có locale vi:

```sql
select course_id
from course_preferences
where preferences ->> 'locale' = 'vi';
```

Đây là query PostgreSQL đặc thù. Nếu cần tối ưu nó, có thể còn xuất hiện expression index hoặc loại index phù hợp khác.

Lúc này chi phí không còn chỉ là một mapping field. Hợp đồng query, migration và kế hoạch thực thi đã dựa vào cấu trúc JSON của database.

Hãy đánh giá lại quyết định khi use case thay đổi. Một lựa chọn hợp lý ở giai đoạn “lưu cả document” có thể cần mô hình khác nếu sau này nhiều query phải lọc, join và aggregate từng thuộc tính.

Đừng mặc định dữ liệu “linh hoạt” sẽ không cần schema: application vẫn có schema ngầm về key, kiểu và phiên bản payload.

## 10. Khoanh vùng phụ thuộc bằng hợp đồng ứng dụng

Một đầu ra không lộ Hibernate:

```java
package com.example.learning;

import java.util.Map;

public record CoursePreferences(
    Long courseId,
    Map<String, String> values
) {
    public CoursePreferences {
        values = Map.copyOf(values);
    }
}
```

Hợp đồng đọc:

```java
package com.example.learning;

import java.util.Optional;

public interface CoursePreferencesReader {

    Optional<CoursePreferences> findForCourse(
        Long courseId
    );
}
```

Adapter persistence có thể dùng CoursePreferencesEntity, JpaRepository và mapping JSON để hiện thực hợp đồng này. Service nghiệp vụ nhận dữ liệu ứng dụng, không cần nhận Session hoặc một kiểu JSON riêng của Hibernate.

```text
Use case
    |
CoursePreferencesReader
    |
Persistence adapter
    |
JPA repository + Hibernate JSON mapping
    |
PostgreSQL JSONB
```

Lợi ích của khoanh vùng:

- Số điểm gọi API riêng provider giảm.
- Khi thay đổi mapping, service ít phải đổi chữ ký.
- Có nơi tập trung test và giải thích quyết định.

Nhưng adapter không làm biến mất dependency schema, dữ liệu hoặc hành vi transaction. Nó chỉ giúp quản lý phạm vi thay đổi.

Cũng không cần tạo một lớp interface chỉ để bọc từng method CRUD nếu không có ranh giới hữu ích. Hợp đồng nên xuất phát từ nhu cầu của use case.

## 11. Đánh giá chi phí tích hợp ban đầu

Với mỗi extension, ghi rõ:

| Câu hỏi | Vì sao cần biết |
| --- | --- |
| Cần phiên bản Hibernate tối thiểu nào? | Tránh code compile với API không có ở runtime |
| Cần thư viện phụ trợ nào? | Mapping có thể phụ thuộc serializer hoặc module khác |
| Có migration schema không? | Annotation không tự bảo đảm database đã đúng |
| Cấu hình nằm ở factory/session/query nào? | Tránh bật sai phạm vi |
| Có thay transaction/fetch/callback không? | Tính đúng có thể thay đổi |
| Đường ghi native/bulk có cùng semantics không? | Extension ORM không bao mọi writer |
| Lỗi được phát hiện khi nào? | Có thể chỉ lộ ở flush hoặc khi deserialize |

Lợi ích “ít code hơn” cần được so với phần code/config/test mới này.

Nếu dùng một annotation mà nhóm không thể giải thích SQL hoặc tác động runtime của nó, nên thu hẹp thử nghiệm trước khi đưa vào đường nghiệp vụ quan trọng.

## 12. Đánh giá chi phí kiểm thử

Test cần chứng minh hành vi mà extension cung cấp, không chỉ entity khởi tạo thành công.

Với case JSON, kiểm tra:

- Persist, flush, clear rồi đọc lại.
- Unicode và chuỗi chứa ký tự đặc biệt.
- Map rỗng.
- Hợp đồng đối với key/value null.
- Thay toàn bộ map và đọc lại sau commit.
- Phát hiện version conflict khi hai transaction cập nhật.
- Dữ liệu cũ thiếu key mới.
- Payload không hợp lệ đã có trong database.
- Query/index đặc thù nếu ứng dụng dùng chúng.

Không so chuỗi JSON theo đúng thứ tự key nếu hợp đồng là object/map không có thứ tự đó.

Mock repository không kiểm tra JSON binding. Một database nhúng giả lập cũng không thay thế đầy đủ JSONB, toán tử và planner PostgreSQL.

Nếu yêu cầu hỗ trợ hai provider hoặc hai database là thật, cần chạy test trên ma trận đó. Nếu không có yêu cầu ấy, có thể tập trung test sâu vào môi trường được hỗ trợ thay vì dựng một ma trận giả tạo không đem lại giá trị.

## 13. Đánh giá chi phí nâng cấp

Một extension có thể vẫn compile sau nâng cấp nhưng hành vi SQL, type binding hoặc fetch thay đổi.

Trước một nâng cấp đáng kể, cần biết:

- API/annotation có đổi hoặc bị deprecated không?
- Dialect và loại cột mặc định có đổi không?
- Query translation có thay không?
- Dirty checking/serialization có ảnh hưởng dữ liệu hiện có không?
- Có thay đổi về cache, callback hoặc row count không?
- Các test tích hợp có bao use case thật không?

Giữ phiên bản ORM, Spring Data, framework và driver trong ma trận tương thích của dự án. Không chỉ nâng riêng một JAR provider để có annotation mới rồi mặc định toàn bộ tích hợp vẫn được hỗ trợ.

API public vẫn cần regression test. API Internal hoặc Incubating thường cần mức theo dõi thay đổi cao hơn theo phạm vi được công bố.

Chi phí nâng cấp lặp lại có thể quan trọng hơn một khả năng “đổi provider” chưa bao giờ là yêu cầu sản phẩm.

## 14. Đánh giá chi phí vận hành

Một extension có thể làm hành vi persistence khó thấy hơn trong service.

Ví dụ:

| Tính năng | Câu hỏi vận hành |
| --- | --- |
| Batch fetching | Vì sao số query thay đổi theo cache/context? |
| Formula | Vì sao SELECT có thêm biểu thức hoặc subquery đắt? |
| Filter | Session nào đã bật điều kiện, đường nào không đi qua nó? |
| Soft delete | Vì sao hàng vẫn tồn tại nhưng một số query không thấy? |
| JSON mapping | Lỗi deserialize do dữ liệu hay do mapper/version? |
| Custom SQL | Số dòng/version/callback có đúng hợp đồng không? |

Cần có khả năng quan sát SQL, bind phù hợp, execution plan và lỗi runtime. Không log toàn bộ dữ liệu nhạy cảm chỉ để chẩn đoán mapping.

Một tính năng liên quan visibility cần được kiểm tra với findById, query quan hệ, native SQL, bulk và các writer khác theo phạm vi ứng dụng. Đừng xem một filter ORM là toàn bộ cơ chế phân quyền.

## 15. Đánh giá chi phí chuyển đổi

Một ước lượng có ích tách thành các phần:

```text
Chi phí chuyển đổi
    = thay API/mapping
    + thay query
    + chuyển schema và dữ liệu
    + kiểm chứng semantics
    + điều phối triển khai
    + vận hành trong thời gian chuyển tiếp
```

Đây là khung suy nghĩ, không phải công thức tính thời gian chính xác.

Với JSONB:

- Sửa annotation có thể nhanh.
- Chuyển dữ liệu sang bảng key/value có thể lớn hơn nhiều.
- Sửa query/index và kiểm tra version/concurrency cần thêm công việc.
- Các writer hoặc hệ thống phân tích khác cũng có thể phụ thuộc schema cũ.

Với một Session-specific optimization được gói trong một adapter nhỏ, chi phí chuyển đổi có thể chủ yếu là thay cách thực thi và đo lại.

Không gán cùng một mức “vendor lock-in” cho mọi extension.

## 16. Ba quyết định thường hợp lý

| Bối cảnh minh họa | Quyết định có cơ sở |
| --- | --- |
| Chỉ hỗ trợ Hibernate/PostgreSQL, JSON giải quyết nhu cầu rõ, có integration test | Có thể chấp nhận JSON mapping và ghi rõ giới hạn |
| Cần hỗ trợ nhiều provider ngay từ đầu, extension chỉ tiết kiệm vài dòng | Ưu tiên lựa chọn chuẩn hoặc tường minh |
| Extension sửa nút thắt hiệu năng đã đo, nằm trong một persistence component | Có thể dùng sau khi đo lại tính đúng và chi phí |
| Muốn dùng API Internal qua reflection cho một tiện ích nhỏ | Tìm API công khai hoặc thiết kế khác |
| Tính năng thay đổi visibility nhưng chưa kiểm tra các đường truy cập | Chưa đủ bằng chứng để mở rộng sử dụng |
| Chưa biết query nào chậm | Đo và phân tích trước khi thêm annotation tối ưu |

“Có thể chấp nhận” không có nghĩa bỏ qua migration và test. “Ưu tiên chuẩn” cũng không có nghĩa phải tự xây một hệ thống phức tạp hơn chỉ để tránh một dependency có chủ đích.

## 17. Ghi một quyết định kỹ thuật ngắn mà đủ dùng

Một bản ghi quyết định minh họa cho case JSON:

```text
Vấn đề:
Tùy chọn khóa học là một map nhỏ, đọc/ghi theo toàn bộ giá trị.

Lựa chọn:
Dùng Hibernate JSON mapping trên PostgreSQL JSONB.

Lợi ích:
Mapping trực tiếp Map<String, String>; tránh bảng entry
khi chưa có nhu cầu query quan hệ theo từng key.

Phạm vi phụ thuộc:
Entity persistence, migration JSONB, JSON mapper,
các query JSON nếu được bổ sung.

Giới hạn:
Không tuyên bố hỗ trợ provider/database khác.
Không dùng JSON để thay các trường nghiệp vụ có invariant rõ.

Bằng chứng:
Integration test round-trip, update, version conflict,
dữ liệu cũ và Unicode trên database mục tiêu.

Phương án chuyển đổi:
Adapter giữ đầu ra ứng dụng; nếu đổi cách lưu,
cần migration dữ liệu và viết lại query liên quan.

Điểm xem xét lại:
Khi query theo key trở nên phổ biến hoặc thêm database mục tiêu.
```

Không cần một tài liệu dài cho mọi annotation. Điều cần lưu là lý do, phạm vi, bằng chứng và điều kiện khiến quyết định cần được xem xét lại.

## 18. Dấu hiệu dependency đang lan rộng

Cần xem lại thiết kế khi:

- Service và controller bắt đầu nhận Session hoặc kiểu nội bộ ORM.
- Native SQL riêng database bị sao chép ở nhiều nơi.
- Một annotation visibility được hiểu khác nhau giữa các nhóm.
- Mỗi nâng cấp phải sửa nhiều code không cùng use case.
- Test chỉ chạy với mock vì mapping quá khó tái tạo.
- Schema bị sửa thủ công để phù hợp một extension nhưng migration không theo kịp.
- Domain model không thể diễn đạt nghiệp vụ nếu bỏ annotation.
- Các đường bulk/native âm thầm bỏ qua semantics của ORM.

Cách xử lý thường là xác định lại ranh giới, gom phần persistence đặc thù và bổ sung test đúng lớp. Không nhất thiết phải xóa ngay toàn bộ extension.

## 19. Phân biệt portability với tính đúng

Một API chuẩn có thể được provider thực hiện bằng những SQL khác nhau. LAZY cũng có các giới hạn/hint semantics theo loại mapping; lock và pagination phụ thuộc khả năng database ở nhiều điểm.

Vì thế, “chỉ dùng JPA” không thay thế integration test hoặc execution plan. Nó giảm một số dependency API, không chứng minh mọi hành vi và hiệu năng giống nhau.

Ngược lại, một giải pháp dùng extension có thể rất đúng và dễ vận hành trong ma trận được hỗ trợ nếu được cô lập, kiểm chứng và ghi rõ.

Hai câu hỏi nên được trả lời riêng:

```text
Giải pháp có đúng trong môi trường được hỗ trợ không?

Nếu môi trường thay đổi, cần đổi những phần nào và chi phí ra sao?
```

Không dùng portability như một thước đo duy nhất cho chất lượng persistence.

## 20. Quy trình đánh giá trước khi sử dụng

1. Mô tả vấn đề nghiệp vụ/hiệu năng cụ thể.
2. Xác định lựa chọn chuẩn hoặc tường minh thay thế.
3. Đọc API của đúng phiên bản và mức ổn định.
4. Tách dependency provider, database, driver và thư viện phụ trợ.
5. Xác định nơi đặt mapping/API để giới hạn phạm vi.
6. Kiểm tra SQL, transaction, callback và các đường bulk/native.
7. Viết integration test cho semantics quan trọng.
8. Đo lợi ích nếu mục tiêu là hiệu năng.
9. Ghi chi phí nâng cấp, dữ liệu và vận hành.
10. Quyết định dùng, giới hạn phạm vi hoặc hoãn để có thêm bằng chứng.

## 21. Bài thực hành

1. Chọn một tính năng Hibernate đang cân nhắc và viết vấn đề nó giải quyết.
2. Liệt kê ít nhất một lựa chọn chuẩn hoặc một cách triển khai tường minh.
3. Phân loại dependency theo API, schema, query và runtime.
4. Với case JSON, thực hiện round-trip và update trên PostgreSQL test.
5. Thêm một query theo key JSON rồi đánh giá mức phụ thuộc mới.
6. Thiết kế đầu ra ứng dụng không lộ EntityManager/Session/type riêng.
7. Kiểm tra Javadoc về Public, Incubating, Internal hoặc deprecation.
8. Viết bản ghi quyết định ngắn gồm lợi ích, giới hạn và điểm xem xét lại.

Kết quả cần đạt là khả năng nhận một dependency có lý do và kiểm soát được nó, thay vì thêm extension vì tiện hoặc từ chối mọi extension chỉ vì không thuộc JPA.
