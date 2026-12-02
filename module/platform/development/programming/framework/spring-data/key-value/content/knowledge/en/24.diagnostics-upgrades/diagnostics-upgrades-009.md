# Đối chiếu thay đổi API và mặc định truy vấn giữa các dòng phiên bản

Khi nâng cấp Spring Data KeyValue, cần kiểm tra đồng thời ba phần: API công khai mà ứng dụng gọi, phiên bản Spring Data Commons/Spring Framework đi kèm, và hành vi mặc định của query engine/adapter. Một ứng dụng có thể biên dịch thành công nhưng vẫn thay đổi hành vi truy vấn, sort hoặc mapping khi dependency được nâng cấp. Ngược lại, một thay đổi trong major version của Spring Data Commons có thể ảnh hưởng custom repository dù API riêng của KeyValue không đổi.

Bài học này dùng hai dòng phiên bản Spring Data KeyValue 3.5.x và 4.0.x làm ví dụ đối chiếu. Tại thời điểm tham chiếu, tài liệu 3.5.13 và 4.0.9 thể hiện cùng mặc định chính cho Map repositories và `KeyValueTemplate`; dòng 4.0 bổ sung API `KeySpaceStore`/`keySpaceStoreRef`, đồng thời Spring Data 4 chuyển sang nullability annotations theo JSpecify. Một thay đổi bảo mật quan trọng liên quan tới `Sort` và `SpelPropertyComparator` cũng có mốc phiên bản vá riêng.

## 1. Xác định đúng các phiên bản cần so sánh

Trước khi đọc Javadoc, cần biết chính xác ứng dụng đang dùng phiên bản nào. Spring Data gồm nhiều module có thể có số major/minor khác nhau; không suy ra phiên bản KeyValue chỉ từ phiên bản Spring Boot hoặc Spring Data Commons.

Ghi lại tối thiểu:

- Spring Boot version (nếu ứng dụng dùng Boot).
- Spring Framework version.
- Spring Data Commons version.
- Spring Data KeyValue version.
- Adapter hoặc integration bổ sung mà ứng dụng sử dụng.
- Java runtime và build tool.

Ví dụ một bảng đối chiếu trước khi nâng cấp:

| Thành phần | Dòng hiện tại | Dòng đích |
|---|---|---|
| Spring Data KeyValue | 3.5.x | 4.0.x |
| Spring Data Commons | 3.5.x tương ứng | 4.0.x tương ứng |
| Spring Framework | Theo release train hiện tại | Theo yêu cầu của release train đích |
| Adapter | Phiên bản tương thích hiện tại | Phiên bản tương thích với KeyValue đích |
| Java | Runtime hiện tại | Runtime tối thiểu của nền tảng đích |

Không nâng riêng `spring-data-keyvalue` lên một version tùy ý trong khi giữ `spring-data-commons` ở version khác. Dùng Spring Data Release Train BOM để nhận bộ version đã được kiểm tra tương thích. Nếu ứng dụng dùng Spring Boot, Boot đã quản lý một bộ Spring Data; chỉ override BOM khi có lý do rõ ràng và đã xác minh compatibility.

Ví dụ Maven dùng Spring Data BOM:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.data</groupId>
            <artifactId>spring-data-bom</artifactId>
            <version>${spring-data-release}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.springframework.data</groupId>
        <artifactId>spring-data-keyvalue</artifactId>
    </dependency>
</dependencies>
```

`spring-data-release` là version của release train, không phải version module `spring-data-keyvalue`. Nếu dùng Spring Boot dependency management, thông thường không cần import thêm một BOM độc lập; hãy theo hướng dẫn của Boot và kiểm tra dependency tree sau khi thay đổi.

## 2. Đối chiếu API bằng tài liệu đúng phiên bản

Không dùng trang `current` để kết luận một API có tồn tại trong version cũ. Mở Javadoc có version cụ thể cho cả hai dòng và so sánh:

1. Class/interface có còn tồn tại không?
2. Package có thay đổi không?
3. Constructor và method signature có thay đổi không?
4. Method có thêm/bỏ overload hoặc generic bound không?
5. Annotation có thêm thuộc tính, thay default hoặc thay kiểu không?
6. API có `@Deprecated`, `since` hoặc replacement không?
7. Nullability contract có thay đổi không?

Với KeyValue, các loại API nên kiểm tra trực tiếp gồm:

| Khu vực | API cần đối chiếu |
|---|---|
| Mapping | `@KeySpace`, `KeyValueMappingContext`, `KeyValuePersistentEntity` |
| Template | `KeyValueOperations`, `KeyValueTemplate`, `KeyValueAdapter` |
| Map storage | `MapKeyValueAdapter`, `KeySpaceStore`, `@EnableMapRepositories` |
| Repository | `KeyValueRepository`, `SimpleKeyValueRepository` |
| Query | `KeyValueQuery`, `QueryEngine`, `PredicateQueryCreator`, `SpELQueryEngine` |
| Repository factory | `KeyValueRepositoryFactory`, `KeyValueRepositoryFactoryBean`, `QueryCreatorType` |

Đặc biệt chú ý code ứng dụng kế thừa class trong package `support`, triển khai adapter, custom query creator, custom query engine hoặc custom repository factory. Những extension point này thường nhạy cảm hơn API CRUD cơ bản.

## 3. Ví dụ API bổ sung trong dòng 4.0: KeySpaceStore

Một thay đổi cụ thể trong Map repository configuration là `KeySpaceStore` và thuộc tính `keySpaceStoreRef` của `@EnableMapRepositories`. Javadoc đánh dấu `keySpaceStoreRef` có từ Spring Data KeyValue 4.0.

API này cho phép cấu hình một bean `KeySpaceStore` làm nơi cung cấp Map cho từng keyspace. Nó mở rộng cách chọn storage backend bên dưới Map repositories:

```java
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.KeySpaceStore;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(keySpaceStoreRef = "store")
class MapStoreConfiguration {

    @Bean
    KeySpaceStore store() {
        Map<String, Map<Object, Object>> keyspaces =
                new ConcurrentHashMap<>();

        return new KeySpaceStore() {

            @Override
            public Map<Object, Object> getKeySpace(String keyspace) {
                return keyspaces.computeIfAbsent(
                        keyspace,
                        ignored -> new ConcurrentHashMap<>()
                );
            }

            @Override
            public void clear() {
                keyspaces.clear();
            }
        };
    }
}
```

Ví dụ trên vẫn dùng Map trong bộ nhớ nhưng thay nơi quản lý các Map theo keyspace. Một implementation khác có thể kết nối một storage abstraction khác nếu đáp ứng contract của `KeySpaceStore`.

Khi `keySpaceStoreRef` được cấu hình, nó chọn bean `KeySpaceStore` theo tên. Javadoc của `@EnableMapRepositories` cũng nêu `mapType` mặc định là `ConcurrentHashMap`; `mapType` bị bỏ qua khi có `KeySpaceStore` tường minh hoặc khi ApplicationContext đã có `KeyValueTemplate` riêng. Do đó, nếu ứng dụng đang dựa vào `mapType`, hãy kiểm tra xem sau nâng cấp cấu hình có thêm `keySpaceStoreRef` hoặc custom template làm thay đổi nguồn storage hay không.

Trong dòng 3.5, cấu hình Map repositories thường chọn kiểu Map bằng `mapType` hoặc cung cấp `KeyValueTemplate`/adapter riêng. Không tham chiếu `KeySpaceStore` hoặc `keySpaceStoreRef` trong source cần biên dịch với 3.5.x; đây là API được đánh dấu `Since 4.0`.

## 4. Mặc định query của Map repositories: 3.5 và 4.0

Đối chiếu tài liệu Map Repositories của Spring Data KeyValue 3.5.13 và 4.0.9 cho thấy mặc định query creator vẫn là `PredicateQueryCreator`. Nó cho phép Spring Data suy diễn query và sort expression từ tên phương thức repository.

Ví dụ:

```java
import java.util.List;

import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;
import org.springframework.data.repository.CrudRepository;

@Configuration
@EnableMapRepositories(basePackageClasses = PersonRepository.class)
class KeyValueConfiguration {
}

interface PersonRepository extends CrudRepository<Person, String> {
    List<Person> findByLastname(String lastname);
}
```

Ở cả hai dòng tài liệu được đối chiếu:

- `@EnableMapRepositories` kích hoạt Map repositories.
- Map repositories chạy trên `KeyValueTemplate`.
- Query creator mặc định là `PredicateQueryCreator`.
- Có thể thay `QueryEngine` và `QueryCreator` bằng cấu hình riêng.
- Query engine phải hiểu kiểu query mà query creator tạo ra.

| Hành vi Map repository | 3.5.13 | 4.0.9 |
|---|---|---|
| Query creator mặc định | `PredicateQueryCreator` | `PredicateQueryCreator` |
| Derived query theo method name | Có | Có |
| Derived sort theo method name | Có | Có |
| Tùy chỉnh QueryEngine/QueryCreator | Có | Có |
| Yêu cầu query engine tương thích creator | Có | Có |
| Cấu hình `keySpaceStoreRef` | Chưa có trong dòng 3.5 | Có, từ 4.0 |

Vì vậy, không nên cho rằng nâng từ 3.5 lên 4.0 tự động đổi toàn bộ semantics của derived query trên Map repositories. Hãy kiểm tra chính query method và adapter đang dùng, đồng thời xem các API cấu hình bổ sung có làm thay đổi backend hay không.

## 5. Phân biệt mặc định repository query và template query

Một nguồn nhầm lẫn là gộp query creator của Map repository với query engine của `KeyValueTemplate`. Đây là hai đường cấu hình liên quan nhưng có vai trò khác nhau.

**Map repository:** tài liệu 3.5 và 4.0 đều nêu `PredicateQueryCreator` là query creator mặc định để tạo predicate từ method name.

**KeyValueTemplate:** tài liệu cả hai dòng mô tả Map adapter cơ bản dùng `ConcurrentHashMap`, và query/sort trực tiếp qua template mặc định dùng `SpELQueryEngine`. Sort được xử lý qua `SpelPropertyComparator` lấy từ `Sort` clause.

| Thành phần | Mặc định được tài liệu mô tả | Phạm vi |
|---|---|---|
| Map adapter mặc định của template | Map bọc `ConcurrentHashMap` | Storage trong bộ nhớ |
| Map repository query creator | `PredicateQueryCreator` | Derived query từ method name |
| Template query engine | `SpELQueryEngine` | Query trực tiếp qua `KeyValueTemplate` |
| Template sort | `SpelPropertyComparator` | Sort theo property qua SpEL |

Ví dụ query trực tiếp qua template:

```java
import java.util.List;

import org.springframework.data.keyvalue.core.query.KeyValueQuery;

KeyValueQuery<String> query =
        new KeyValueQuery<>("lastname == 'targaryen'");

List<Person> people = keyValueTemplate.find(query, Person.class);
```

Ví dụ sort:

```java
import java.util.List;

import org.springframework.data.domain.Sort;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

KeyValueQuery<String> query =
        new KeyValueQuery<>("lastname == 'baratheon'");

query.setSort(Sort.by(Sort.Direction.DESC, "age"));

List<Person> people = keyValueTemplate.find(query, Person.class);
```

Khi dùng SpEL để query hoặc sort property, entity cần getter và setter phù hợp theo tài liệu Template API. Nếu ứng dụng đổi từ repository method sang query trực tiếp qua template, đừng giả định hai đường này dùng cùng query creator.

## 6. QueryEngine và QueryCreator phải tương thích

`QueryCreator` chuyển metadata của derived query thành một dạng criteria. `QueryEngine` thực thi criteria đó trên adapter. Nếu tùy chỉnh một phía mà không tùy chỉnh phía còn lại, repository có thể khởi tạo được nhưng query thất bại khi chạy.

Ví dụ, cấu hình creator tạo `Predicate` yêu cầu query engine có khả năng đánh giá predicate đó. Nếu engine chỉ xử lý biểu thức SpEL, cặp cấu hình không tương thích.

Khi nâng cấp, kiểm tra:

- `@EnableMapRepositories.queryCreator` có còn dùng class tồn tại và đúng constructor không?
- `queryEngineFactory` có còn implement contract hiện tại không?
- `SortAccessor` hoặc comparator tùy biến có tương thích không?
- Custom `KeyValueAdapter` có hỗ trợ kiểu criteria mà query engine truyền xuống không?
- Test có kiểm tra query thực thi trên dữ liệu thật hay chỉ xác minh repository bean được tạo?

Nên có một test cho mỗi query pattern quan trọng: equality, range, `In`, nested property nếu dùng, sort, paging và query rỗng. Những keyword hoặc operator chưa được adapter hỗ trợ cần được xác định rõ trong contract của ứng dụng.

## 7. Thay đổi nullability trong Spring Data 4

Spring Data 4 cùng Spring Framework 7 chuyển API nullability sang JSpecify. Các annotation nullability của Spring như `org.springframework.lang.Nullable` và `@NonNullApi` được đánh dấu deprecated trong Spring Framework 7; Spring Data khuyến nghị dùng JSpecify cho các ràng buộc nullability mới.

Điều này đặc biệt liên quan nếu ứng dụng:

- Viết custom repository interface hoặc custom repository implementation.
- Override method từ Spring Data API.
- Tích hợp Kotlin và dựa vào null-safety của Java API.
- Dùng reflection để đọc annotation nullability.
- Có utility riêng phân tích `@NonNullApi` hoặc `@Nullable`.

Ví dụ khai báo một kết quả có thể vắng mặt bằng JSpecify:

```java
import org.jspecify.annotations.Nullable;

public interface ProductLookup {

    @Nullable
    Product findLegacyProduct(String id);
}
```

Với repository CRUD, nên ưu tiên kiểu trả về thể hiện rõ absence như `Optional<Product>` cho lookup đơn trị. Khi override method có nullness contract, lặp lại annotation phù hợp; nullness annotation không tự được kế thừa theo cách có thể giả định từ superclass.

Trong Spring Data Commons, `NullableUtils` được đánh dấu deprecated từ 4.0 để chuyển sang `Nullness` và JSpecify. Nếu code nội bộ gọi trực tiếp utility này, cần đọc Javadoc của đúng phiên bản để chuyển sang API thay thế. Đây là thay đổi ở Commons dùng chung, không phải một thay đổi riêng trong query creator của KeyValue.

## 8. Lưu ý bảo mật khi nâng cấp query và Sort

Spring công bố CVE-2026-41719 cho Spring Data KeyValue: SpEL injection có thể xảy ra nếu ứng dụng truyền `Sort` từ input không tin cậy vào repository query method sử dụng `SpelPropertyComparator`.

Advisory nêu các điều kiện cần đồng thời có:

1. Ứng dụng dùng `SpelPropertyComparator` để sort.
2. Phương thức có thể được gọi từ input không tin cậy, ví dụ REST endpoint tùy chỉnh.
3. Input sort chưa được làm sạch được truyền trực tiếp vào phương thức.

Các version bị ảnh hưởng được advisory liệt kê gồm 4.0.0–4.0.5, 3.5.0–3.5.11 và một số dòng cũ hơn. Mốc vá OSS tương ứng là 4.0.6 và 3.5.12. Khi nâng cấp, dùng bản patch mới nhất còn được hỗ trợ trong release train tương thích, không dừng ở mốc vá tối thiểu nếu đã có service release mới hơn.

Ngoài việc nâng version, API nhận sort từ client nên dùng allow-list:

```java
private static final Set<String> ALLOWED_SORT_PROPERTIES =
        Set.of("name", "price", "createdAt");

Sort toSort(String requestedProperty, boolean descending) {
    if (!ALLOWED_SORT_PROPERTIES.contains(requestedProperty)) {
        throw new IllegalArgumentException("Unsupported sort property");
    }

    Sort.Direction direction = descending
            ? Sort.Direction.DESC
            : Sort.Direction.ASC;

    return Sort.by(direction, requestedProperty);
}
```

Không chuyển trực tiếp chuỗi sort tùy ý từ query parameter sang `Sort.by(...)`. Allow-list giới hạn client vào các property mà API chủ động công khai và giúp giảm rủi ro khi có khác biệt trong sort accessor hoặc comparator giữa các version.

## 9. Đối chiếu dependency và API trong dự án

Khi cần xác minh ứng dụng đang nạp đúng version, dùng dependency report của build tool:

```bash
mvn dependency:tree -Dincludes=org.springframework.data:*,org.springframework:spring-core
```

Với Gradle:

```bash
./gradlew dependencies --configuration runtimeClasspath
```

Kiểm tra các điểm sau trong output:

- Chỉ có một version hiệu lực cho mỗi artifact Spring Data.
- `spring-data-keyvalue` và `spring-data-commons` nằm trong cùng release train tương thích.
- Spring Framework version phù hợp với release train.
- Không có dependency transitively kéo một version cũ hơn ngoài dự kiến.
- Adapter bên ngoài được nâng cùng với module mà nó tích hợp.

Nếu compile báo lỗi sau khi đổi version, phân loại theo nguyên nhân:

| Dấu hiệu | Hướng kiểm tra |
|---|---|
| `cannot find symbol` | Class/method bị đổi, chuyển package hoặc không có trong version đích |
| `method does not override` | Chữ ký method của superclass/interface đã đổi |
| Constructor không khớp | Factory/adapter extension point có constructor mới hoặc generic bound mới |
| Lỗi nullability/Kotlin | JSpecify contract, `@Nullable` hoặc override annotations |
| `NoSuchMethodError` khi chạy | Dependency conflict; compile classpath và runtime classpath khác nhau |
| Repository tạo được nhưng query lỗi | QueryCreator, QueryEngine, criteria hoặc adapter không tương thích |
| Sort lỗi khi nhận input | Kiểm tra comparator, allow-list và CVE-2026-41719 |

## 10. Quy trình nâng cấp theo từng bước

Nâng cấp qua một major line nên có các bước kiểm soát:

1. **Chụp baseline:** lưu dependency tree, JDK, Spring Boot/Framework, test result và các query quan trọng.
2. **Chọn release train:** xác định Boot/Framework tương thích và dùng BOM để đồng bộ Spring Data modules.
3. **Đọc release notes:** nếu nhảy qua nhiều dòng, đọc ghi chú của từng dòng trung gian, không chỉ version đích.
4. **Đối chiếu Javadoc:** kiểm tra constructors, methods, annotation attributes, defaults và deprecations của các extension point đang dùng.
5. **Kiểm tra query defaults:** xác nhận `PredicateQueryCreator`, `SpELQueryEngine`, sort accessor và adapter configuration.
6. **Rà soát API mới:** nếu dùng 4.0+, cân nhắc `KeySpaceStore`/`keySpaceStoreRef` khi cần storage backend tùy biến.
7. **Rà soát nullability:** chuyển custom API sang JSpecify và xử lý utility deprecated trong Commons.
8. **Rà soát bảo mật:** xác nhận version đã vá CVE-2026-41719 và sort từ client được allow-list.
9. **Biên dịch trước:** sửa compile error, không bỏ qua warning deprecated mới xuất hiện.
10. **Chạy test repository:** CRUD, ID generation, duplicate key, derived query, sort, paging, mapping và custom adapter.
11. **Chạy integration test:** xác minh semantics trên adapter thật, đặc biệt nếu adapter có query engine riêng.
12. **So sánh baseline:** đối chiếu kết quả trước/sau bằng cùng dataset và assertion; kiểm tra cả latency nếu query engine hoặc sort accessor thay đổi.
13. **Triển khai có quan sát:** theo dõi exception, query latency, heap và log sau nâng cấp; giữ khả năng rollback theo quy trình phát hành của ứng dụng.

## 11. Ma trận kiểm thử hồi quy cho KeyValue

Một ma trận nhỏ giúp không bỏ sót hành vi mặc định:

| Khu vực | Test cần có | Điều cần xác nhận |
|---|---|---|
| Mapping | Lưu và đọc entity có `@Id`, `@KeySpace` | ID, keyspace và property mapping không đổi |
| CRUD | Insert, update, delete, exists, find | Hợp đồng repository vẫn đúng |
| ID | ID tự sinh và ID gán trước | Entity state detection và generator đúng |
| Derived query | Equality, range, `In`, `And`/`Or` đang dùng | PredicateQueryCreator tạo kết quả mong đợi |
| Template query | Query SpEL trực tiếp | SpELQueryEngine và property accessor hoạt động |
| Sort | Sort cố định và sort từ API | Thứ tự đúng, property đầu vào nằm trong allow-list |
| Query customization | QueryCreator/QueryEngine tùy biến | Hai thành phần tương thích |
| Storage | mapType, KeySpaceStore hoặc custom template | Đúng store được chọn và đúng lifecycle |
| Nullability | Custom repository API và Kotlin caller nếu có | JSpecify contract đúng |
| Adapter | Integration test trên store thật | Query, transaction và lỗi theo đúng adapter |

Không chỉ kiểm tra ứng dụng khởi động thành công. Nhiều khác biệt chỉ xuất hiện khi query được thực thi với dữ liệu, sort hoặc kiểu property cụ thể.

## 12. Những lỗi thường gặp khi đối chiếu version

**Dùng Javadoc `current` cho version cũ.** Một method mới có thể không tồn tại trong version đang chạy. Mở tài liệu versioned cho cả source và target.

**Nâng riêng một Spring Data module.** Có thể tạo tổ hợp Commons/KeyValue không tương thích. Dùng release train BOM và xem dependency tree.

**Nhầm query creator với query engine.** `PredicateQueryCreator` của Map repository và `SpELQueryEngine` của template query là hai phần khác nhau. Kiểm tra đúng đường truy vấn ứng dụng sử dụng.

**Giả định mặc định query đã đổi chỉ vì major version tăng.** Đối chiếu tài liệu cho thấy 3.5.13 và 4.0.9 cùng mô tả `PredicateQueryCreator` mặc định cho Map repositories. Hãy kiểm tra từng default thay vì suy luận từ số major.

**Bỏ qua API mới của Map storage.** `KeySpaceStore`/`keySpaceStoreRef` có từ 4.0; nếu cần backend tùy biến, kiểm tra API này thay vì tiếp tục ép cấu hình vào `mapType`.

**Bỏ qua JSpecify.** Custom repository override hoặc Kotlin integration có thể phát sinh nullability warning hoặc sai hợp đồng khi chuyển sang Spring Data 4.

**Truyền Sort từ client trực tiếp.** Sort property không tin cậy có thể mở ra rủi ro SpEL trên các version bị ảnh hưởng. Nâng lên bản vá và allow-list property.

**Chỉ compile mà không chạy query.** Query engine và adapter có thể không tương thích dù repository bean tạo thành công. Chạy integration test cho query thật.

## 13. Tài liệu tham chiếu theo phiên bản

- [Spring Data KeyValue 3.5 — Map Repositories](https://docs.spring.io/spring-data/keyvalue/reference/3.5/keyvalue/repository/map-repositories.html)
- [Spring Data KeyValue 4.0 — Map Repositories](https://docs.spring.io/spring-data/keyvalue/reference/4.0/keyvalue/repository/map-repositories.html)
- [Spring Data KeyValue 3.5 — Template API](https://docs.spring.io/spring-data/keyvalue/reference/3.5/keyvalue/template.html)
- [Spring Data KeyValue 4.0 — Template API](https://docs.spring.io/spring-data/keyvalue/reference/4.0/keyvalue/template.html)
- [Javadoc: EnableMapRepositories](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/map/repository/config/EnableMapRepositories.html)
- [Spring Data Commons — Dependencies and BOM](https://docs.spring.io/spring-data/commons/reference/dependencies.html)
- [Spring Data Commons — Null Handling and JSpecify](https://docs.spring.io/spring-data/commons/reference/repositories/null-handling.html)
- [Spring Security Advisory: CVE-2026-41719](https://spring.io/security/cve-2026-41719)

Đối chiếu version có hiệu quả khi so sánh đúng release train, đọc API và mặc định theo version cụ thể, rồi kiểm chứng bằng test trên adapter thật. Với Map repositories, dòng 3.5 và 4.0 giữ cùng mặc định query creator trong tài liệu được đối chiếu; các khác biệt cần chú ý nằm ở API storage mới của 4.0, nullability của Spring Data 4 và các bản vá bảo mật liên quan tới sort qua SpEL.
