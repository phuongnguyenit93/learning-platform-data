# Đánh giá phiên bản, nguồn phát hành và chi phí phụ thuộc Querydsl

Querydsl là thư viện Java giúp xây dựng truy vấn kiểu SQL bằng API fluent và các lớp metamodel sinh từ domain model. Với Spring Data JPA, Querydsl hữu ích khi điều kiện tìm kiếm được ghép động, có nhiều nhánh AND/OR, join, sắp xếp hoặc phân trang mà vẫn muốn kiểm tra tên thuộc tính ở compile time.

Khi đưa Querydsl vào dự án Spring Boot 3.x / Spring Data JPA 3.x, cần đánh giá ba vấn đề cốt lõi:

1. **Phiên bản và tương thích**: chọn đúng dòng Querydsl `5.1.x` với classifier `jakarta` cho Java 17–21, Jakarta Persistence 3.1 (`jakarta.persistence.*`), Hibernate 6.x và Spring Data JPA 3.x.
2. **Nguồn phát hành và mức độ duy trì**: xác minh repository chính thức `github.com/querydsl/querydsl`, tag release và tọa độ chuẩn trên Maven Central (`com.querydsl`), đồng thời cân nhắc thực tế nhịp bảo trì upstream đã chậm lại.
3. **Chi phí phụ thuộc**: tính đủ chi phí runtime dependency, annotation processor lúc biên dịch, mã `Q...` được sinh, cấu hình IDE/CI, cây phụ thuộc bắc cầu, chi phí bảo trì dài hạn và giấy phép.

Vì vậy, chỉ nhìn tên thư viện Querydsl là chưa đủ để quyết định thêm dependency vào hệ thống sản xuất.

## 1. Querydsl mang lại điều gì cho Spring Data JPA?

Querydsl cung cấp DSL có kiểm tra kiểu dữ liệu cho truy vấn. Annotation processor đọc entity và sinh các lớp query type thường có tiền tố `Q`, ví dụ `QPerson`, `QBook`. Các lớp này phản ánh thuộc tính của domain model bằng kiểu Java.

Ví dụ, với entity:

~~~java
@Entity
public class Person {

    @Id
    private Long id;

    private String firstName;

    private String lastName;

    private Boolean active;
}
~~~

Sau khi annotation processing chạy, Querydsl tạo kiểu `QPerson` tương ứng. Code truy vấn có thể viết:

~~~java
QPerson person = QPerson.person;

List<Person> people = queryFactory
    .selectFrom(person)
    .where(
        person.firstName.containsIgnoreCase("an")
            .and(person.active.isTrue())
    )
    .orderBy(person.lastName.asc(), person.id.asc())
    .fetch();
~~~

Các biểu thức như `person.firstName`, `containsIgnoreCase`, `and` và `orderBy` được kiểm tra theo kiểu Java. Nếu đổi tên thuộc tính trong entity và biên dịch lại, compiler giúp phát hiện ngay những truy vấn còn tham chiếu tên cũ.

Querydsl không tự thay thế JPA provider. Với Querydsl JPA, thư viện chỉ xây dựng cây biểu thức truy vấn và chuyển qua JPA; Hibernate 6.x (hoặc EclipseLink tương thích Jakarta Persistence 3.1) vẫn chịu trách nhiệm sinh SQL và thực thi trên database. Do đó, Querydsl không tự làm truy vấn nhanh hơn. Hiệu năng vẫn phụ thuộc SQL sinh ra, index, số lượng dữ liệu, fetch plan và execution plan của database.

## 2. Đánh giá dòng phát hành và trạng thái bảo trì

Trên nền tảng Spring Boot 3.x GA / Spring Data JPA 3.x / Jakarta Persistence 3.1, cần phân biệt rõ các biến thể artifact theo namespace JPA:

| Dòng artifact | Maven groupId | Classifier JPA | Nền tảng phù hợp |
|---|---|---|---|
| Querydsl 5.1.x Jakarta | `com.querydsl` | `jakarta` | Spring Boot 3.x, Spring Data JPA 3.x, Jakarta Persistence 3.1 (`jakarta.persistence.*`), Hibernate 6.x |
| Querydsl legacy Java EE | `com.querydsl` | Không dùng `jakarta` | Hệ thống cũ Spring Boot 2.x dùng `javax.persistence.*` |

### Lưu ý về nhịp bảo trì upstream

Tài liệu Spring Data JPA ghi nhận hoạt động bảo trì của dự án Querydsl gốc (`com.querydsl`, dòng `5.1.0`) đã chậm lại theo thời gian, trong khi các thành phần nội bộ như Derived Query, `@Query` JPQL và `Specification` được đội ngũ Spring Data duy trì trực tiếp theo từng chu kỳ phát hành.

Điều này dẫn tới hai hệ quả kiến trúc thực tế:

1. Nếu chọn Querydsl làm thư viện DSL chính, đội ngũ cần chấp nhận rủi ro phụ thuộc vào một thư viện ngoài Spring Data và tự kiểm chứng khả năng tương thích mỗi khi nâng cấp Spring Boot 3.x, Hibernate 6.x hoặc JDK.
2. Tránh tự ý dùng các bản fork bên thứ ba hoặc tọa độ không chuẩn trên các blog chưa kiểm chứng nếu chưa đánh giá kỹ người duy trì, mức độ hỗ trợ của Spring Data và chính sách bảo mật chuỗi cung ứng phần mềm của tổ chức. Đặc biệt không trộn artifact từ hai groupId hoặc hai namespace (`javax` và `jakarta`) trong cùng một classpath vì chúng trùng package Java (`com.querydsl.*`), dễ gây duplicate class và lỗi runtime khó truy tìm.

## 3. Đánh giá phiên bản và tọa độ Maven

Khi sử dụng Querydsl trong hệ sinh thái Jakarta Persistence 3.1, phải đối chiếu chính xác cả `groupId`, `artifactId`, `version` và `classifier`:

| Thành phần | Tọa độ Maven | Vai trò |
|---|---|---|
| Querydsl JPA Runtime/API | `com.querydsl:querydsl-jpa:5.1.0:jakarta` | Cung cấp `JPAQueryFactory`, `BooleanExpression`, tích hợp Jakarta Persistence |
| Querydsl Annotation Processor | `com.querydsl:querydsl-apt:5.1.0:jakarta` | Sinh các lớp `Q...` lúc biên dịch từ entity `@Entity` |
| Jakarta Persistence API | `jakarta.persistence:jakarta.persistence-api:3.1.0` | Cung cấp annotation chuẩn để APT nhận diện entity |

### Khác biệt bắt buộc ở classifier `:jakarta`

Ví dụ khai báo artifact runtime cho Spring Boot 3.x / Jakarta Persistence 3.1:

~~~xml
<dependency>
    <groupId>com.querydsl</groupId>
    <artifactId>querydsl-jpa</artifactId>
    <version>5.1.0</version>
    <classifier>jakarta</classifier>
</dependency>
~~~

Và annotation processor tương ứng trong `maven-compiler-plugin`:

~~~xml
<path>
    <groupId>com.querydsl</groupId>
    <artifactId>querydsl-apt</artifactId>
    <version>5.1.0</version>
    <classifier>jakarta</classifier>
</path>
~~~

Nếu bỏ quên `<classifier>jakarta</classifier>` ở `querydsl-jpa` hoặc `querydsl-apt`, Maven sẽ tải biến thể mặc định dựa trên `javax.persistence.*`. Hậu quả thường gặp là APT không sinh `Q...` cho entity dùng `jakarta.persistence.Entity`, hoặc ứng dụng gặp `ClassNotFoundException` / `NoSuchMethodError` liên quan tới `javax.persistence.EntityManager`.

### Chọn version theo nền tảng

| Nền tảng ứng dụng | Hướng lựa chọn |
|---|---|
| Hệ thống legacy Spring Boot 2.x (`javax.persistence.*`) | Giữ dòng artifact `com.querydsl` không có classifier `jakarta`; không trộn sang Jakarta |
| Hệ thống Spring Boot 3.x GA / Jakarta Persistence 3.1 / Hibernate 6.x | Dùng `com.querydsl:querydsl-jpa:5.1.0:jakarta` và `com.querydsl:querydsl-apt:5.1.0:jakarta` đồng bộ phiên bản |
| Yêu cầu truy vấn động đơn giản, muốn giảm phụ thuộc ngoài | Cân nhắc dùng Spring Data JPA `Specification` (Criteria API) hoặc JPQL `@Query` sẵn có trong Spring Data |

## 4. Kiểm tra nguồn phát hành và độ tin cậy

Một dependency nên được kiểm tra theo nhiều lớp trước khi đưa vào codebase, không chỉ dựa vào việc Maven tải được file JAR.

### Repository và kênh phát hành chính thức

- Repository nguồn: `https://github.com/querydsl/querydsl`
- Kho artifact công khai: Maven Central với groupId `com.querydsl`

Khi đánh giá phiên bản, cần rà soát release notes, tag phát hành, lịch sử issue, CVE đã công bố và mức độ tương thích với Hibernate 6.x / Jakarta Persistence 3.1.

### Xác minh tọa độ trên Maven Central

Kiểm tra đầy đủ:

- `groupId` (`com.querydsl`)
- `artifactId` (`querydsl-jpa`, `querydsl-apt`, `querydsl-core`)
- `version` cố định (ví dụ `5.1.0`)
- `classifier` (`jakarta`)
- POM và danh sách dependency bắc cầu đi kèm
- Checksum, chữ ký PGP (nếu tổ chức bắt buộc xác minh) và giấy phép trong POM

Không tải JAR rời tên tương tự từ repository không rõ nguồn gốc, không dùng phiên bản `SNAPSHOT` hoặc version range động cho build production. Ghim version tường minh giúp máy lập trình viên và CI giải quyết cùng một cây phụ thuộc.

## 5. Tương thích Jakarta Persistence 3.1, Java và annotation processor

Querydsl sinh các lớp `Q...` ở giai đoạn compile thông qua annotation processor, không phải lúc ứng dụng xử lý request.

Entity trên Spring Boot 3.x phải import namespace Jakarta:

~~~java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
~~~

Nếu entity vẫn còn import `javax.persistence.Entity`, annotation processor cấu hình với classifier `jakarta` sẽ không xử lý đúng thực thể đó. Toàn bộ persistence stack phải thống nhất theo `jakarta.persistence.*`.

Các điểm tương thích cần rà soát trước khi chốt cấu hình:

- Phiên bản JDK (Java 17 hoặc Java 21 LTS trên Spring Boot 3.x).
- Phiên bản Jakarta Persistence API (`3.1.0` do Spring Boot 3.x BOM quản lý).
- Phiên bản Hibernate 6.x và Spring Data JPA 3.x.
- Classifier `jakarta` đồng bộ giữa `querydsl-jpa` và `querydsl-apt`.
- Thứ tự và cấu hình `maven-compiler-plugin` (đặc biệt khi dùng chung với Lombok hoặc MapStruct).
- Cấu hình IDE để nhận thư mục generated sources (`target/generated-sources/annotations`).

## 6. Cấu hình Maven và Gradle chuẩn cho Jakarta Persistence 3.1

Với Maven trên Java 17–21 và Spring Boot 3.x, khai báo `querydsl-jpa:jakarta` ở dependencies và tách riêng `querydsl-apt:jakarta` cùng `jakarta.persistence-api` vào `annotationProcessorPaths`:

~~~xml
<properties>
    <java.version>17</java.version>
    <querydsl.version>5.1.0</querydsl.version>
</properties>

<dependencies>
    <!-- API Querydsl JPA dùng trong source code ứng dụng -->
    <dependency>
        <groupId>com.querydsl</groupId>
        <artifactId>querydsl-jpa</artifactId>
        <version>${querydsl.version}</version>
        <classifier>jakarta</classifier>
    </dependency>
</dependencies>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.13.0</version>
            <configuration>
                <annotationProcessorPaths>
                    <path>
                        <groupId>com.querydsl</groupId>
                        <artifactId>querydsl-apt</artifactId>
                        <version>${querydsl.version}</version>
                        <classifier>jakarta</classifier>
                    </path>
                    <path>
                        <groupId>jakarta.persistence</groupId>
                        <artifactId>jakarta.persistence-api</artifactId>
                        <version>3.1.0</version>
                    </path>
                </annotationProcessorPaths>
            </configuration>
        </plugin>
    </plugins>
</build>
~~~

Không tự ý nâng lẻ `jakarta.persistence-api` lên phiên bản không thuộc BOM của Spring Boot 3.x đang dùng. Luôn giữ phiên bản API khớp với Hibernate 6.x trong project.

### Gradle

Với Gradle, tách rõ dependency runtime và annotation processor:

~~~groovy
def querydslVersion = "5.1.0"

dependencies {
    implementation "com.querydsl:querydsl-jpa:${querydslVersion}:jakarta"

    annotationProcessor "com.querydsl:querydsl-apt:${querydslVersion}:jakarta"
    annotationProcessor "jakarta.persistence:jakarta.persistence-api:3.1.0"

    testAnnotationProcessor "com.querydsl:querydsl-apt:${querydslVersion}:jakarta"
    testAnnotationProcessor "jakarta.persistence:jakarta.persistence-api:3.1.0"
}
~~~

Nếu dự án có multi-module và entity nằm ở module domain riêng, annotation processor phải được cấu hình ở đúng module biên dịch các entity đó để sinh `Q...` vào artifact tương ứng.

## 7. Chi phí phụ thuộc: runtime, build và bảo trì

Querydsl không cần tiến trình server riêng hay dịch vụ ngoài để thực thi truy vấn. Tuy nhiên, việc đưa Querydsl vào hệ thống vẫn phát sinh chi phí kỹ thuật ở nhiều tầng:

| Loại chi phí | Thành phần | Tác động thực tế |
|---|---|---|
| Runtime dependency | `querydsl-jpa`, `querydsl-core` và các dependency bắc cầu | Tăng kích thước artifact đóng gói và bề mặt dependency cần theo dõi CVE |
| Build-time dependency | `querydsl-apt` và `jakarta.persistence-api` trong processor path | Tăng cấu hình build plugin và thời gian biên dịch |
| Generated source | Các lớp `Q...` tương ứng từng entity | Tăng số lượng file Java phải compile; đòi hỏi IDE và CI đồng bộ generated-source root |
| Tương thích nền tảng | JDK, Jakarta Persistence 3.1, Hibernate 6.x, Spring Data JPA 3.x | Cần integration test kiểm chứng mỗi khi nâng cấp Spring Boot hoặc Hibernate |
| Security & compliance | Dependency tree, license, lỗ hổng bảo mật | Tăng chi phí rà soát SBOM và xử lý dependency bắc cầu |
| Bảo trì dài hạn | Nhịp phát triển chậm của `com.querydsl` | Rủi ro phải tự xử lý workaround hoặc refactor sang Criteria/`Specification` nếu gặp giới hạn về sau |

### Chi phí runtime

Ứng dụng mang theo `querydsl-jpa` và `querydsl-core` tại runtime để dựng cây biểu thức và thực thi qua `EntityManager`. Các lớp `Q...` được biên dịch thành bytecode thông thường cùng với entity.

Không nên suy luận hiệu năng query chỉ dựa trên việc viết bằng Querydsl hay JPQL. Cả hai đều đi qua parser/translator của JPA provider; tốc độ thực tế phụ thuộc câu SQL cuối cùng, index, chiến lược join, số cột SELECT (projection hay full entity) và fetch plan.

### Chi phí lúc build (Compile & APT)

Annotation processor chạy trong bước `compile`. Mỗi khi thêm, xóa hoặc đổi tên thuộc tính trên entity, developer và CI phải compile lại để cập nhật lớp `Q...`. Trên các dự án có hàng trăm entity hoặc dùng thêm Lombok/MapStruct, thời gian compile tăng lên và cấu hình `annotationProcessorPaths` phải được quản lý chặt để không bị xung đột processor.

Tuyệt đối không đưa `querydsl-apt` vào scope `compile`/`implementation` runtime; giữ đúng ranh giới `annotationProcessorPaths` (Maven) hoặc `annotationProcessor` (Gradle).

### Chi phí dependency bắc cầu (Transitive dependency)

Không chỉ đếm hai dependency trực tiếp. Hãy kiểm tra toàn bộ cây phụ thuộc sau khi thêm Querydsl để phát hiện xung đột phiên bản với Guava hoặc các thư viện tiện ích khác mà `querydsl-core` kéo theo.

Maven:

~~~bash
mvn dependency:tree -Dincludes=com.querydsl
~~~

Gradle runtime và processor:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencies --configuration annotationProcessor
~~~

Nếu phát hiện conflict phiên bản thư viện bắc cầu (như `com.google.guava:guava` hoặc `jakarta.inject`), kiểm tra lại dependency convergence và ưu tiên version do Spring Boot BOM hoặc chính sách bảo mật của dự án quy định.

## 8. Chi phí giấy phép và hỗ trợ

Querydsl (`com.querydsl`) phát hành theo giấy phép **Apache License 2.0**. Đây là giấy phép mã nguồn mở phổ biến, không thu phí theo số lượng request, CPU hay môi trường triển khai.

Tuy nhiên, miễn phí bản quyền không đồng nghĩa tổng chi phí sở hữu bằng 0:

- Tổ chức vẫn phải tuân thủ nghĩa vụ ghi nhận bản quyền (NOTICE/LICENSE) theo Apache 2.0 và kiểm tra license của các dependency bắc cầu.
- Không có SLA thương mại hay cam kết vá lỗi khẩn cấp mặc định.
- Đội ngũ kỹ thuật phải tự dành thời gian theo dõi CVE, kiểm thử tương thích khi nâng cấp Spring Boot / Hibernate và dự phòng phương án thay thế nếu thư viện bắc cầu phát sinh lỗ hổng.

## 9. Tích hợp Querydsl với Spring Data JPA

Spring Data JPA cung cấp `QuerydslPredicateExecutor` cho các truy vấn động đơn giản trên một root entity:

~~~java
public interface PersonRepository
        extends JpaRepository<Person, Long>,
                QuerydslPredicateExecutor<Person> {
}
~~~

Sau khi `QPerson` được sinh, tạo `Predicate` và gọi repository:

~~~java
QPerson person = QPerson.person;

Predicate predicate = person.firstName
    .containsIgnoreCase("an")
    .and(person.active.isTrue());

Iterable<Person> result = personRepository.findAll(predicate);
~~~

`QuerydslPredicateExecutor` hỗ trợ `findAll`, `findOne`, `count`, `exists` kèm `Sort` hoặc `Pageable`. Khi cần JOIN phức tạp, DTO projection (`Projections.constructor`), `GROUP BY` hoặc kiểm soát tách riêng count query, nên khai báo `JPAQueryFactory` trong custom repository fragment:

~~~java
@Configuration
public class QuerydslConfiguration {

    @Bean
    JPAQueryFactory jpaQueryFactory(EntityManager entityManager) {
        return new JPAQueryFactory(entityManager);
    }
}
~~~

~~~java
@Repository
public class PersonQueryRepository {

    private final JPAQueryFactory queryFactory;

    public PersonQueryRepository(JPAQueryFactory queryFactory) {
        this.queryFactory = queryFactory;
    }

    public List<Person> search(String keyword) {
        QPerson person = QPerson.person;

        return queryFactory
            .selectFrom(person)
            .where(
                person.firstName.containsIgnoreCase(keyword)
                    .or(person.lastName.containsIgnoreCase(keyword))
            )
            .orderBy(person.lastName.asc(), person.id.asc())
            .fetch();
    }
}
~~~

Các đoạn code trên là các thành phần Spring-managed trong ứng dụng Spring Boot có `EntityManager` và transaction context hợp lệ, không chạy độc lập ngoài container/test context.

## 10. Querydsl có đáng thêm vào dự án không?

Đánh giá lợi ích dựa trên đặc thù truy vấn thực tế thay vì thói quen:

| Nhu cầu truy vấn | Lựa chọn tối ưu |
|---|---|
| CRUD và tìm kiếm theo vài field cố định | Derived query method của Spring Data JPA |
| Truy vấn cố định, cần tối ưu projection rõ ràng | JPQL với `@Query` |
| Lọc động mức vừa, muốn dùng chuẩn JPA không thêm dependency ngoài | Spring Data `Specification` (Criteria API) |
| Nhiều màn hình lọc động phức tạp, nhiều join/sort, ưu tiên DSL đọc gọn và type-safe | Querydsl 5.x `:jakarta` |
| SQL đặc thù database, window function, báo cáo lớn | Native SQL / JdbcTemplate / jOOQ |

Querydsl đáng cân nhắc khi:

- Hệ thống có nhiều màn hình tìm kiếm đa tiêu chí, ghép AND/OR phức tạp.
- Có nhiều truy vấn động cần tái sử dụng `BooleanExpression` theo domain.
- Đội ngũ ưu tiên khả năng đọc DSL gọn hơn Criteria API thuần và muốn compiler bắt lỗi đổi tên field ngay lúc build.

Ngược lại, nếu dự án chỉ có vài bộ lọc động đơn giản hoặc đội ngũ ưu tiên tối thiểu hóa dependency bên ngoài (zero APT setup), `Specification` kết hợp `@Query` thường có chi phí dài hạn thấp hơn.

## 11. Lộ trình nâng cấp từ Spring Boot 2 (javax) sang Spring Boot 3 (Jakarta)

Khi nâng cấp hệ thống cũ đang dùng Querydsl trên `javax.persistence` lên Spring Boot 3.x / Jakarta Persistence 3.1:

1. Kiểm kê toàn bộ artifact `com.querydsl` trong Maven/Gradle (cả compile lẫn plugin/processor).
2. Chuyển toàn bộ import entity sang `jakarta.persistence.*`.
3. Cập nhật `querydsl-jpa` lên `5.1.0` và bổ sung `<classifier>jakarta</classifier>`.
4. Cập nhật `querydsl-apt` lên `5.1.0` với `<classifier>jakarta</classifier>` trong `annotationProcessorPaths` (Maven) hoặc `annotationProcessor` (Gradle).
5. Thay cấu hình `apt-maven-plugin` cũ (nếu có) về `maven-compiler-plugin` thống nhất.
6. Đặt `jakarta.persistence:jakarta.persistence-api:3.1.0` (theo BOM Spring Boot 3.x) trong processor path, loại bỏ hoàn toàn `javax.persistence-api`.
7. Xóa thư mục `target` / `build` cũ và chạy clean build để sinh lại toàn bộ lớp `Q...`.
8. Chạy bộ integration test (`@DataJpaTest`) xác nhận `QuerydslPredicateExecutor`, `JPAQueryFactory`, projection, pagination và count query hoạt động đúng với Hibernate 6.x.

Không sửa tay các lớp `Q...` được sinh. Nếu build không tạo lớp `Q...`, kiểm tra `annotationProcessorPaths`, classifier `:jakarta` và compiler logs trước khi chỉnh code query.

## 12. Kiểm tra CI, cây phụ thuộc và phát hành

Một quy trình kiểm soát dependency tối thiểu trong CI nên gồm:

Maven:

~~~bash
mvn clean verify
mvn dependency:tree -Dincludes=com.querydsl
~~~

Gradle:

~~~bash
./gradlew clean test
./gradlew dependencyInsight --dependency querydsl --configuration runtimeClasspath
./gradlew dependencies --configuration annotationProcessor
~~~

Trong CI, cần đảm bảo:

- Clean build sinh mới toàn bộ lớp `Q...` từ đầu, không dựa vào file cache cục bộ.
- Runtime classpath chỉ chứa duy nhất một dòng Querydsl (`com.querydsl` bản `:jakarta`).
- `querydsl-jpa` và `querydsl-apt` khớp tuyệt đối cả version lẫn classifier `jakarta`.
- Không có dependency bắc cầu nào bị override sai so với Spring Boot BOM.
- Quy trình dependency scan và license scan (SBOM) chạy tự động trên mỗi bản phát hành.

## 13. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Không sinh `QPerson` | Thiếu `querydsl-apt:jakarta` hoặc thiếu `jakarta.persistence-api` trong processor path | Kiểm tra `annotationProcessorPaths` / `annotationProcessor` và classifier `jakarta` |
| Build CI qua nhưng IDE báo đỏ | IDE chưa nhận thư mục generated sources | Bật annotation processing và cấu hình sync từ Maven/Gradle |
| Lỗi `javax.persistence` khi compile hoặc runtime | Quên `<classifier>jakarta</classifier>` trên `querydsl-jpa` hoặc `querydsl-apt` | Đồng bộ classifier `jakarta` cho cả runtime dependency và processor |
| Xung đột thư viện bắc cầu | `querydsl-core` kéo version thư viện tiện ích lệch với project | Soi `mvn dependency:tree` và dùng `dependencyManagement` / BOM thống nhất |
| Querydsl viết gọn nhưng chạy chậm | N+1 query, fetch thừa entity hoặc thiếu index SQL | Bật SQL log, dùng DTO projection và kiểm tra `EXPLAIN` trên DB |
| `QuerydslPredicateExecutor` thiếu tính năng | Cần `JOIN` sâu, `GROUP BY`, custom projection hoặc count tối ưu | Chuyển sang custom repository fragment dùng `JPAQueryFactory` |

## 14. Checklist quyết định trước khi thêm Querydsl

- [ ] Truy vấn động trong dự án có đủ phức tạp để cần DSL type-safe thay cho `Specification` / `@Query` không?
- [ ] Stack có đang dùng thống nhất Java 17–21, Spring Boot 3.x, Spring Data JPA 3.x, Jakarta Persistence 3.1 và Hibernate 6.x không?
- [ ] Đã kiểm tra trạng thái bảo trì chậm của upstream `com.querydsl` và chấp nhận rủi ro nâng cấp về sau chưa?
- [ ] Đã dùng đúng `com.querydsl:querydsl-jpa:5.1.0:jakarta` và `com.querydsl:querydsl-apt:5.1.0:jakarta` chưa?
- [ ] `querydsl-apt` đã được tách khỏi runtime classpath (`annotationProcessorPaths` / `annotationProcessor`) chưa?
- [ ] IDE và CI clean build có sinh và nhận diện thư mục generated sources ổn định không?
- [ ] Đã rà soát `dependency:tree`, CVE và nghĩa vụ Apache License 2.0 chưa?
- [ ] Đã có integration test bảo vệ các truy vấn phức tạp, phân trang và count query chưa?

## 15. Kết luận

Đánh giá Querydsl không dừng ở cú pháp fluent đẹp mắt mà cần nhìn toàn diện cả phiên bản, nguồn phát hành và chi phí phụ thuộc. Trên nền tảng Spring Boot 3.x / Jakarta Persistence 3.1, cấu hình chuẩn là `com.querydsl` phiên bản `5.1.x` (`5.1.0`) kèm classifier `jakarta` cho cả `querydsl-jpa` và `querydsl-apt`, tách biệt annotation processor khỏi runtime classpath và đồng bộ `jakarta.persistence-api:3.1.0`.

Chi phí thực tế của Querydsl gồm cấu hình annotation processing, đồng bộ IDE/CI cho mã sinh `Q...`, kiểm soát dependency bắc cầu, tuân thủ Apache License 2.0 và trách nhiệm tự kiểm thử tương thích khi nâng cấp nền tảng do nhịp bảo trì upstream đã chậm. Nếu hệ thống có nhiều truy vấn động nhiều nhánh và join phức tạp, Querydsl mang lại độ an toàn kiểu rõ rệt; ngược lại, với nhu cầu lọc vừa phải, Spring Data `Specification` và JPQL `@Query` giúp giữ dependency gọn nhẹ và chi phí bảo trì dài hạn thấp hơn.

## 16. Nguồn tham khảo và cách xác minh

1. [Spring Data JPA – Querydsl Extension](https://docs.spring.io/spring-data/jpa/reference/repositories/core-extensions.html#core.extensions.querydsl) — mô tả tích hợp `QuerydslPredicateExecutor`, lưu ý về nhịp bảo trì Querydsl và cấu hình cho Jakarta Persistence.
2. [Querydsl Reference Guide](https://querydsl.com/static/querydsl/latest/reference/html_single/) — tài liệu chuẩn về Q-type, `JPAQueryFactory` và annotation processor.
3. [Querydsl – GitHub Releases](https://github.com/querydsl/querydsl/releases) — danh sách tag phát hành chính thức của `com.querydsl` (`5.1.0`).
4. [Maven Central – com.querydsl:querydsl-jpa](https://central.sonatype.com/artifact/com.querydsl/querydsl-jpa) — xác minh tọa độ artifact, classifier `jakarta`, POM và dependency bắc cầu.
5. [Jakarta Persistence 3.1 Specification](https://jakarta.ee/specifications/persistence/3.1/) — chuẩn `jakarta.persistence.*` trên Spring Boot 3.x / Hibernate 6.x.

Khi khóa phiên bản trong một dự án thực tế, luôn kiểm tra lại POM, checksum, vulnerability scan và chạy trọn bộ `@DataJpaTest` trên đúng JDK và database mục tiêu.
