# So khớp chuỗi, phân biệt chữ hoa thường và giá trị null trong Query by Example

## Mục tiêu

Khi triển khai tìm kiếm bằng **Query by Example (QBE)** trong Spring Data JPA, ba yếu tố quyết định độ chính xác của kết quả là: **cách so khớp chuỗi** (`StringMatcher`), **chính sách phân biệt chữ hoa/chữ thường** (`IgnoreCase`), và **cách xử lý giá trị `null` so với chuỗi rỗng** (`NullHandler`). Mặc định, `ExampleMatcher` so khớp chuỗi chính xác, phân biệt hoa thường và bỏ qua các thuộc tính `null` — nhưng chỉ cần lệch một cấu hình hoặc quên chuẩn hóa chuỗi rỗng từ form, truy vấn sẽ trả sai kết quả.

Bài học này tập trung chuyên sâu vào cơ chế của `ExampleMatcher` cho chuỗi, hoa/thường và `null`. Sau khi học xong, bạn có thể:

- Áp dụng đúng các chế độ `ExampleMatcher.StringMatcher` (`EXACT`, `STARTING`, `ENDING`, `CONTAINING`, `DEFAULT`) ở mức toàn cục và mức từng thuộc tính qua `withMatcher(...)`.
- Hiểu rõ lý do `StringMatcher.REGEX` không được hỗ trợ portable trong Spring Data JPA QBE.
- Cấu hình `withIgnoreCase()` toàn cục, theo từng path hoặc trong `GenericPropertyMatcher`, đồng thời phân biệt case-insensitive với accent-insensitive và ảnh hưởng tới database index/collation.
- Phân biệt `NullHandler.IGNORE` (`withIgnoreNullValues()`) với `NullHandler.INCLUDE` (`withIncludeNullValues()`), cũng như phân biệt `null` với chuỗi rỗng `""` và chuỗi khoảng trắng `"   "`.
- Biến đổi, trim và lọc chuỗi blank an toàn bằng DTO hoặc `withTransformer(...)` và kiểm thử đầy đủ bằng `@DataJpaTest`.

Ví dụ dùng Java 17+, Spring Boot 3.x (`spring-boot-starter-data-jpa`), Jakarta Persistence 3.1 và Spring Data JPA 3.x.

## 1. Entity và Repository minh họa

```java
package com.example.directory;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "customers")
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "full_name", nullable = false, length = 150)
    private String fullName;

    @Column(nullable = false, length = 200)
    private String email;

    @Column(length = 30)
    private String phone;

    protected Customer() {
    }

    public Customer(String fullName, String email, String phone) {
        this.fullName = fullName;
        this.email = email;
        this.phone = phone;
    }

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }
    public String getFullName() { return fullName; }
    public void setFullName(String fullName) { this.fullName = fullName; }
    public String getEmail() { return email; }
    public void setEmail(String email) { this.email = email; }
    public String getPhone() { return phone; }
    public void setPhone(String phone) { this.phone = phone; }
}
```

```java
package com.example.directory;

import org.springframework.data.jpa.repository.JpaRepository;

public interface CustomerRepository extends JpaRepository<Customer, Long> {
}
```

## 2. Các chế độ so khớp chuỗi (`ExampleMatcher.StringMatcher`)

Trong `ExampleMatcher`, mọi thuộc tính kiểu `String` được xét đều tuân theo chiến lược `StringMatcher` mặc định (nếu không có `withMatcher(path, ...)` ghi đè riêng):

| Giá trị `StringMatcher` | Ý nghĩa logic | Điều kiện SQL minh họa với `"An"` | Hỗ trợ trong Spring Data JPA |
|---|---|---|---|
| `DEFAULT` | Theo mặc định của store (trong JPA tương đương `EXACT`) | `full_name = 'An'` | Có |
| `EXACT` | Khớp toàn bộ chuỗi | `full_name = 'An'` | Có |
| `STARTING` | Bắt đầu bằng giá trị probe | `full_name LIKE 'An%'` | Có |
| `ENDING` | Kết thúc bằng giá trị probe | `full_name LIKE '%An'` | Có |
| `CONTAINING` | Chứa giá trị probe ở bất kỳ vị trí nào | `full_name LIKE '%An%'` | Có |
| `REGEX` | Khớp biểu thức chính quy | Phụ thuộc NoSQL store (MongoDB) | **Không hỗ trợ trong JPA QBE** |

### Cấu hình toàn cục bằng `withStringMatcher`

```java
Customer probe = new Customer();
probe.setFullName("Nguyen");

ExampleMatcher matcher = ExampleMatcher.matchingAll()
        .withIgnorePaths("id")
        .withStringMatcher(ExampleMatcher.StringMatcher.CONTAINING);

List<Customer> matches = customerRepository.findAll(Example.of(probe, matcher));
```

### Ghi đè theo từng thuộc tính bằng `withMatcher`

Đặt `CONTAINING` toàn cục thường không phù hợp khi `probe` có cả `email` (cần `exact()`) và `fullName` (cần `contains()`). Nên cấu hình riêng theo từng property path bằng `withMatcher` hoặc `ExampleMatcher.GenericPropertyMatchers`:

```java
Customer probe = new Customer();
probe.setFullName("Nguyen");
probe.setEmail("an@example.com");

ExampleMatcher matcher = ExampleMatcher.matchingAll()
        .withIgnorePaths("id")
        .withMatcher("fullName", match -> match.contains().ignoreCase())
        .withMatcher("email", ExampleMatcher.GenericPropertyMatchers.exact().ignoreCase());

List<Customer> matches = customerRepository.findAll(Example.of(probe, matcher));
```

Thứ tự ưu tiên: cấu hình trong `withMatcher(propertyPath, ...)` **luôn ghi đè** `withStringMatcher(...)` và `withIgnoreCase(...)` toàn cục cho đúng `propertyPath` đó.

### Lưu ý về `StringMatcher.REGEX` và ký tự wildcard trong JPA QBE

- `ExampleMatcher.StringMatcher.REGEX` được thiết kế trong Spring Data Commons chủ yếu cho các store như MongoDB; Spring Data JPA không dịch `REGEX` thành biểu thức chính quy SQL chuẩn (sẽ báo lỗi `Unsupported` khi thực thi trên JPA/Hibernate). Nếu thực sự cần regex ở DB (như `~` trên PostgreSQL hoặc `REGEXP` trên MySQL), hãy dùng native `@Query`.
- Khi dùng `STARTING`, `ENDING`, `CONTAINING`, Spring Data JPA chuyển giá trị sang tham số `LIKE` (tự động bọc `%` theo chế độ và sử dụng ký tự escape của dialect nếu cấu hình). Nếu dữ liệu tìm kiếm của người dùng chứa `%` hoặc `_`, cần kiểm thử hành vi escape trên đúng phiên bản Spring Data JPA và database đích.

## 3. Phân biệt chữ hoa/chữ thường (`IgnoreCase`)

Mặc định `ExampleMatcher` để `ignoreCase = false`. Bạn có thể bật không phân biệt hoa/thường ở ba cấp độ:

```java
// 1. Toàn cục cho tất cả thuộc tính String
ExampleMatcher globalIgnoreCase = ExampleMatcher.matchingAll()
        .withIgnoreCase();

// 2. Chọn lọc một số thuộc tính cụ thể
ExampleMatcher selectiveIgnoreCase = ExampleMatcher.matchingAll()
        .withIgnoreCase("fullName", "email");

// 3. Từng thuộc tính qua GenericPropertyMatcher (có thể bật lại .caseSensitive())
ExampleMatcher perPropertyMatcher = ExampleMatcher.matchingAll()
        .withIgnoreCase() // Bật toàn cục
        .withMatcher("email", match -> match.exact().ignoreCase())
        .withMatcher("phone", match -> match.exact().caseSensitive());
```

### Cơ chế thực thi và giới hạn thực tế

1. **Cách Hibernate dịch `ignoreCase`:** Khi `ignoreCase` được bật cho một thuộc tính `String`, Spring Data JPA tạo biểu thức Criteria `cb.lower(...)` (hoặc `UPPER`), dẫn tới SQL có dạng `WHERE LOWER(full_name) LIKE LOWER(?)`.
2. **Ảnh hưởng tới B-Tree Index:** Bọc cột bằng `LOWER(email)` có thể làm PostgreSQL/MySQL không dùng được B-Tree index thông thường trên `email` mà phải quét bảng (`Seq Scan`), trừ khi bạn tạo functional index (`CREATE INDEX idx_customers_email_lower ON customers (LOWER(email))`) hoặc dùng collation case-insensitive.
3. **Collation của database khi `ignoreCase = false`:** Nếu cột trên MySQL dùng collation `utf8mb4_0900_ai_ci` (case-insensitive), ngay cả khi QBE giữ `ignoreCase = false` (`WHERE email = ?`), database vẫn tự khớp `"An@x.com"` với `"an@x.com"`. Ngược lại trên PostgreSQL (mặc định case-sensitive), `ignoreCase = false` sẽ phân biệt rõ hoa/thường.
4. **Không phân biệt hoa/thường KHÔNG phải là bỏ dấu tiếng Việt:** `withIgnoreCase()` chỉ chuẩn hóa hoa/thường (`An` = `an`), **không** biến `"Nguyễn"` thành `"Nguyen"`. Nếu cần tìm tiếng Việt không dấu, phải lưu thêm một cột đã chuẩn hóa bỏ dấu hoặc dùng extension/full-text search của DB.

## 4. Xử lý giá trị `null` (`NullHandler`: `IGNORE` vs `INCLUDE`)

`ExampleMatcher.NullHandler` có hai chế độ:

| Phương thức cấu hình | Enum `NullHandler` | Hành vi với thuộc tính `null` trong probe |
|---|---|---|
| `withIgnoreNullValues()` *(Mặc định)* | `NullHandler.IGNORE` | Bỏ qua thuộc tính `null`, không sinh điều kiện trong `WHERE` |
| `withIncludeNullValues()` | `NullHandler.INCLUDE` | Đưa thuộc tính `null` vào `WHERE` với điều kiện `IS NULL` |

### Ví dụ `withIgnoreNullValues()` (mặc định cho form tìm kiếm)

```java
Customer probe = new Customer();
probe.setFullName("An");
// email == null, phone == null -> tự động bị bỏ qua

Example<Customer> example = Example.of(
        probe,
        ExampleMatcher.matchingAll()
                .withIgnoreNullValues()
                .withIgnorePaths("id")
                .withMatcher("fullName", m -> m.contains().ignoreCase())
);
```

Truy vấn chỉ lọc theo `fullName`; `email` và `phone` không xuất hiện trong `WHERE`.

### Ví dụ `withIncludeNullValues()` để tìm bản ghi thiếu dữ liệu

```java
Customer probe = new Customer();
probe.setPhone(null);

Example<Customer> example = Example.of(
        probe,
        ExampleMatcher.matchingAll()
                .withIncludeNullValues()
                .withIgnorePaths("id", "fullName", "email")
);
```

Lúc này SQL sinh ra là `WHERE phone IS NULL`. Như đã lưu ý ở bài trước, khi bật `withIncludeNullValues()`, bắt buộc phải đưa mọi trường không muốn kiểm tra `IS NULL` vào `withIgnorePaths(...)`!

## 5. Phân biệt `null`, chuỗi rỗng `""` và chuỗi khoảng trắng `"   "`

Một sai lầm rất hay gặp khi dùng QBE với form web là nhầm giữa `null` và chuỗi rỗng `""`:

- Trong Java, `null`, `""` và `"   "` là **ba giá trị khác nhau**.
- `withIgnoreNullValues()` của `ExampleMatcher` **chỉ bỏ qua `null`**, **không** bỏ qua `""` hoặc `"   "`!
- Nếu frontend gửi `email: ""` trong JSON hoặc query string `?email=`, thuộc tính `probe.email` mang giá trị `""` (khác `null`). Với `EXACT`, QBE sẽ sinh `WHERE email = ''` — khiến truy vấn chỉ tìm những khách hàng có email là chuỗi rỗng thay vì bỏ qua bộ lọc email!

Hai cách xử lý chuẩn trong Spring Data JPA:

### Cách 1: Chuẩn hóa `blankToNull` khi map Search DTO sang Probe (Khuyến nghị)

```java
private String blankToNull(String raw) {
    if (raw == null || raw.isBlank()) {
        return null;
    }
    return raw.strip();
}
```

### Cách 2: Dùng `withTransformer` trên `ExampleMatcher`

Nếu `probe` nhận giá trị thô có khoảng trắng hoặc chuỗi rỗng, bạn có thể gắn `PropertyValueTransformer` trả `Optional.empty()` cho chuỗi blank:

```java
ExampleMatcher.PropertyValueTransformer blankToEmpty = opt -> opt
        .map(Object::toString)
        .map(String::strip)
        .filter(s -> !s.isEmpty())
        .map(s -> (Object) s);

ExampleMatcher matcher = ExampleMatcher.matchingAll()
        .withIgnoreNullValues()
        .withIgnorePaths("id")
        .withTransformer("fullName", blankToEmpty)
        .withTransformer("email", blankToEmpty)
        .withMatcher("fullName", m -> m.contains().ignoreCase())
        .withMatcher("email", m -> m.exact().ignoreCase());
```

Lưu ý tinh tế: khi `PropertyValueTransformer` trả về `Optional.empty()`, giá trị sau biến đổi được xem như vắng mặt (`null`). Với `NullHandler.IGNORE`, thuộc tính đó được bỏ qua; còn nếu đang bật `NullHandler.INCLUDE`, thuộc tính đó sẽ bị biến thành `IS NULL`!

## 6. Ảnh hưởng tới hiệu năng và Index

| Cấu hình QBE trên `String` | SQL tương ứng (trên PostgreSQL) | Khả năng tận dụng B-Tree Index thông thường |
|---|---|---|
| `EXACT` + `ignoreCase = false` | `col = ?` | **Tốt** (Index Seek trực tiếp) |
| `STARTING` + `ignoreCase = false` | `col LIKE 'abc%'` | **Có thể tốt** (tùy collation, ví dụ `text_pattern_ops` trên PostgreSQL) |
| `CONTAINING` hoặc `ENDING` | `col LIKE '%abc%'` / `'%abc'` | **Kém** (wildcard đầu chuỗi không dùng được B-Tree tiêu chuẩn; cân nhắc GIN trigram hoặc Full-Text Search) |
| `ignoreCase = true` | `LOWER(col) = LOWER(?)` | **Cần functional index** trên `LOWER(col)` hoặc collation case-insensitive |

## 7. Kiểm thử với `@DataJpaTest`

```java
package com.example.directory;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import java.util.Optional;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.data.domain.Example;
import org.springframework.data.domain.ExampleMatcher;

@DataJpaTest
class CustomerQbeStringAndNullTest {

    @Autowired
    private CustomerRepository repository;

    @BeforeEach
    void seed() {
        repository.saveAll(List.of(
                new Customer("Nguyen Van An", "an@example.com", "0901"),
                new Customer("Tran Thi Binh", "BINH@example.com", null),
                new Customer("Le Minh Chau", "chau@other.org", "0903")
        ));
        repository.flush();
    }

    @Test
    void matchesContainingAndExactIgnoringCasePerProperty() {
        Customer probe = new Customer();
        probe.setFullName("van an");
        probe.setEmail("AN@EXAMPLE.COM");

        ExampleMatcher matcher = ExampleMatcher.matchingAll()
                .withIgnorePaths("id")
                .withMatcher("fullName", m -> m.contains().ignoreCase())
                .withMatcher("email", m -> m.exact().ignoreCase());

        List<Customer> found = repository.findAll(Example.of(probe, matcher));

        assertThat(found)
                .extracting(Customer::getEmail)
                .containsExactly("an@example.com");
    }

    @Test
    void treatsBlankStringAsIgnoredWhenTransformedToEmpty() {
        Customer probe = new Customer();
        probe.setFullName("   ");
        probe.setEmail("binh@example.com");

        ExampleMatcher.PropertyValueTransformer stripBlank = opt -> opt
                .map(Object::toString)
                .map(String::strip)
                .filter(s -> !s.isEmpty())
                .map(s -> (Object) s);

        ExampleMatcher matcher = ExampleMatcher.matchingAll()
                .withIgnoreNullValues()
                .withIgnorePaths("id")
                .withTransformer("fullName", stripBlank)
                .withMatcher("email", m -> m.exact().ignoreCase());

        List<Customer> found = repository.findAll(Example.of(probe, matcher));

        assertThat(found)
                .extracting(Customer::getFullName)
                .containsExactly("Tran Thi Binh");
    }

    @Test
    void findsNullPhoneWithIncludeNullValuesAndIgnoredOtherPaths() {
        Customer probe = new Customer();
        probe.setPhone(null);

        ExampleMatcher matcher = ExampleMatcher.matchingAll()
                .withIncludeNullValues()
                .withIgnorePaths("id", "fullName", "email");

        Optional<Customer> withoutPhone = repository.findOne(Example.of(probe, matcher));

        assertThat(withoutPhone)
                .isPresent()
                .get()
                .extracting(Customer::getFullName)
                .isEqualTo("Tran Thi Binh");
    }
}
```

## 8. Lỗi thường gặp và Checklist kiểm tra

| Hiện tượng | Nguyên nhân | Cách khắc phục |
|---|---|---|
| Tìm không ra bản ghi khi input là chuỗi con hoặc khác hoa thường | Mặc định QBE dùng `EXACT` và `case-sensitive` | Cấu hình `withMatcher` dùng `contains()` / `startsWith()` và `.ignoreCase()` |
| Form để trống `""` làm query trả về rỗng | `ExampleMatcher` chỉ bỏ qua `null`, không bỏ qua `""` | Chuẩn hóa `blankToNull` khi dựng probe hoặc dùng `withTransformer` |
| Dùng `StringMatcher.REGEX` bị lỗi trên JPA | Spring Data JPA QBE không hỗ trợ `REGEX` | Đổi sang `CONTAINING`/`STARTING` hoặc dùng native `@Query` |
| Dùng `withIgnoreCase()` nhưng tìm tiếng Việt không dấu không khớp | `ignoreCase` chỉ chuẩn hóa hoa/thường, không bỏ dấu | Lưu cột chuẩn hóa không dấu hoặc dùng full-text search của DB |
| `withIgnoreCase()` làm chậm query trên bảng lớn | Phát sinh `LOWER(col)` làm vô hiệu B-Tree index thường | Tạo functional index trên `LOWER(col)` hoặc collation case-insensitive |

Checklist nhanh:

- [ ] Cấu hình `StringMatcher` riêng theo từng property (`exact` cho email/mã, `contains`/`startsWith` cho tên) thay vì áp `CONTAINING` cho mọi trường.
- [ ] Chuẩn hóa chuỗi rỗng/khoảng trắng thành `null` trước khi đưa vào probe (hoặc dùng `withTransformer` trả `Optional.empty()`).
- [ ] Hiểu rõ `withIgnoreCase()` không bỏ dấu tiếng Việt và có thể cần functional index.
- [ ] Dùng `withIgnoreNullValues()` cho form lọc thông thường; chỉ dùng `withIncludeNullValues()` khi thực sự tìm `IS NULL` và đã `ignorePaths` các trường khác.
- [ ] Kiểm thử trên database đích (hoặc Testcontainers) nếu phụ thuộc collation và Unicode.
