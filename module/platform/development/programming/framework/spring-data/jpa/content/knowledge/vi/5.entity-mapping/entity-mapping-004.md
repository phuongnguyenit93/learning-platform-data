# @Column, nullability, độ dài, precision và scale

Trong Spring Data JPA, repository làm việc với entity, còn JPA provider dùng metadata ánh xạ để chuyển trạng thái entity thành các câu lệnh SQL. `@Column` mô tả cột tương ứng với một thuộc tính persistent: tên cột, khả năng nhận `NULL`, độ dài hoặc giới hạn số thập phân.

Những thông tin này cần nhất quán với quy tắc nghiệp vụ và schema thực tế. Một annotation đúng trong Java không tự làm mọi bảng hiện hữu thay đổi, cũng không tự kiểm tra mọi giá trị ngay khi một setter được gọi.

Bài học giải thích bốn thuộc tính thường dùng là `nullable`, `length`, `precision` và `scale`, đồng thời phân biệt chúng với Bean Validation và constraint database. Ví dụ dùng package `jakarta.persistence` của thế hệ Jakarta Persistence; các đoạn DDL cụ thể được ghi rõ là PostgreSQL.

## 1. @Column nằm ở lớp ánh xạ

Ví dụ:

```java
@Column(name = "display_name", nullable = false, length = 200)
private String displayName;
```

Thông tin được mô tả:

- Thuộc tính Java là `displayName`.
- Cột lưu dữ liệu là `display_name`.
- Cột được mô tả là không chấp nhận `NULL`.
- Độ dài cột chuỗi được khai báo là `200`.

`@Column` được dùng trên field hoặc property tùy access strategy của entity. Nếu `@Id` đặt trên field và không có cấu hình access khác, nên giữ metadata mapping trên field theo cùng chiến lược thay vì trộn tùy ý lên getter.

Một số giá trị mặc định cần biết:

| Thuộc tính | Mặc định thường gặp trong API JPA | Ý nghĩa |
|---|---|---|
| `name` | Chuỗi rỗng | Dùng quy tắc xác định tên mặc định/naming strategy |
| `nullable` | `true` | Metadata cho phép cột nullable |
| `length` | `255` | Độ dài mặc định cho kiểu cột áp dụng thuộc tính này |
| `precision` | `0` | Để provider xác định khi không khai báo rõ |
| `scale` | `0` | Không nên dùng làm hợp đồng ngầm cho số tiền khi chưa kiểm tra DDL |

`precision=0` không có nghĩa chỉ được lưu số có zero chữ số. Khi cần schema decimal ổn định, khai báo rõ precision và scale rồi kiểm tra schema. Phạm vi áp dụng và giá trị mặc định được mô tả trong API `Column`. [Jakarta Persistence Column](https://jakarta.ee/specifications/persistence/3.2/apidocs/jakarta.persistence/jakarta/persistence/column)

Spring Data JPA không thay thế ý nghĩa các annotation này bằng một bộ luật riêng. Repository vẫn dựa vào provider JPA và database để thực hiện persistence.

## 2. Phân biệt ba lớp ràng buộc

| Lớp | Ví dụ | Mục đích chính |
|---|---|---|
| Mapping JPA | `@Column(nullable=false, length=200)` | Mô tả ánh xạ và metadata schema |
| Validation phía Java | `@NotBlank`, `@Size`, `@Digits` | Phát hiện dữ liệu không hợp lệ khi validation được thực thi |
| Constraint database | `NOT NULL`, `varchar(200)`, `numeric(12,2)`, `CHECK` | Bảo vệ dữ liệu thật từ mọi đường ghi |

Ba lớp bổ sung cho nhau:

```text
Dữ liệu vào ứng dụng
  → kiểm tra hợp đồng đầu vào và nghiệp vụ
  → entity cùng metadata mapping
  → provider gửi SQL
  → database áp dụng kiểu cột và constraint
```

Bean Validation cần được kích hoạt ở ranh giới phù hợp, chẳng hạn DTO qua `@Valid`, method validation hoặc validation tích hợp persistence khi provider và cấu hình hỗ trợ. Chỉ gắn annotation không có nghĩa mọi lần gán field đều gọi validator.

Database vẫn cần ràng buộc vì dữ liệu có thể đến từ migration, công cụ quản trị, batch hoặc ứng dụng khác không đi qua validator của dịch vụ này.

Một số provider có thể dùng annotation validation để hỗ trợ sinh DDL. Đó không phải lý do để bỏ kiểm tra schema và migration thực tế.

## 3. Nullability: NULL khác rỗng và khác giá trị mặc định

### 3.1. nullable=false mô tả cột không nhận NULL

```java
@Column(name = "sku", nullable = false, length = 40)
private String sku;
```

Nếu schema được tạo tương ứng, cột `sku` có `NOT NULL`. Nhưng trong bộ nhớ, Java vẫn có thể có một đối tượng chứa `sku == null` trước khi validation hoặc persistence phát hiện vấn đề.

Không trông chờ đoạn khai báo này tự ném exception ngay khi thực hiện:

```java
product.setSku(null);
```

Thời điểm và loại lỗi phụ thuộc các lớp tham gia: validation, kiểm tra của provider, SQL execution hoặc commit. Với chiến lược sinh ID và cách flush khác nhau, SQL cũng có thể được gửi sớm hơn dự kiến.

### 3.2. NOT NULL không diễn tả đầy đủ chuỗi bắt buộc

Trong nhiều database, `""` và `"   "` là các chuỗi không null. Chúng có thể vượt qua `NOT NULL` dù nghiệp vụ không chấp nhận. Hành vi chuỗi rỗng cụ thể cần được đối chiếu với database đang dùng.

Với một mã bắt buộc, có thể kết hợp:

```java
@NotBlank
@Size(max = 40)
@Column(name = "sku", nullable = false, length = 40)
private String sku;
```

`@NotBlank` diễn tả yêu cầu có nội dung không chỉ là khoảng trắng. `@Size` giới hạn kích thước ở lớp validation. Mapping giữ thông tin cột tương ứng.

Nếu cần bảo vệ cả rule không rỗng ở database, thêm constraint thích hợp trong migration. `NOT NULL` riêng lẻ không thay thế rule đó.

### 3.3. Kiểu wrapper và primitive

```java
private Integer reservedQuantity; // Có thể biểu diễn chưa biết bằng null.
private int availableQuantity;    // Không biểu diễn null trong Java.
```

Dùng primitive không tự sửa một cột nullable đã có trong database. Ngược lại, một cột có `NOT NULL` không tự tạo giá trị hợp lệ cho wrapper đang null trong entity.

Chọn null theo ý nghĩa nghiệp vụ: “chưa có thông tin” khác với số `0`. Không thay null bằng zero chỉ để tránh lỗi persistence nếu hai trạng thái có ý nghĩa khác nhau.

## 4. length: giới hạn của cột chuỗi

Ví dụ:

```java
@Column(name = "description", length = 1000)
private String description;
```

`length` mô tả độ dài cho kiểu cột có tham số độ dài phù hợp. Nó không phải annotation kiểm tra chuỗi trong bộ nhớ, không tự cắt chuỗi trước khi lưu và không làm giới hạn số chữ số của `BigDecimal`.

Muốn kiểm tra ở phía Java:

```java
@Size(max = 1000)
@Column(name = "description", length = 1000)
private String description;
```

`@Size` thường cho phép null; điều đó phù hợp nếu description là tùy chọn. Nếu thuộc tính bắt buộc, thêm rule về null/nội dung tương ứng.

Không giả định `length=1000` luôn sinh đúng cùng một tên SQL type trên mọi dialect. Provider, kiểu Java và database quyết định kiểu cột cụ thể. Khi cần dữ liệu lớn không có giới hạn tương tự, chọn chiến lược mapping phù hợp thay vì đặt một số cực lớn mà chưa hiểu DDL và đặc điểm lưu trữ.

### Ký tự không luôn bằng byte

Trong PostgreSQL, `varchar(n)` giới hạn theo số ký tự, không phải số byte. Hành vi vượt giới hạn cũng có ngoại lệ liên quan tới dấu cách hoặc explicit cast, nên cần kiểm tra cách ghi thực tế. [PostgreSQL character types](https://www.postgresql.org/docs/16/datatype-character.html)

Ở phía Java, `String.length()` đếm đơn vị UTF-16. Một số ký tự như emoji có thể chiếm hai đơn vị đó, trong khi cách đếm ký tự của database khác. Vì vậy không mặc định `@Size(max=n)` và cột `varchar(n)` có cùng ngữ nghĩa với mọi Unicode input.

Nếu sản phẩm có yêu cầu “200 ký tự người dùng nhìn thấy”, cần định nghĩa rõ đang đếm code unit, code point hay grapheme cluster, rồi kiểm tra theo hợp đồng đó. Annotation mapping không tự giải quyết vấn đề ngôn ngữ và chuẩn hóa Unicode.

## 5. Precision và scale của số thập phân

Với một cột decimal thông thường có `0 <= scale <= precision`:

```text
precision = tổng số chữ số tối đa
scale     = số chữ số ở phần thập phân
phần nguyên tối đa = precision - scale
```

Ví dụ:

```java
@Column(name = "unit_price", precision = 12, scale = 2)
private BigDecimal unitPrice;
```

Một schema `numeric(12,2)` thông thường cho:

- Tổng cộng `12` chữ số.
- `2` chữ số sau dấu thập phân.
- Tối đa `10` chữ số trước dấu thập phân.

Dấu âm và dấu thập phân không được tính như một chữ số trong cách diễn giải này. Biên hữu hạn thông thường là từ `-9999999999.99` đến `9999999999.99`, trước khi áp thêm constraint nghiệp vụ.

| Kiểu cột minh họa | Chữ số phần nguyên | Ví dụ trong miền |
|---|---:|---|
| `numeric(8,2)` | 6 | `123456.78` |
| `numeric(12,2)` | 10 | `9999999999.99` |
| `numeric(10,4)` | 6 | `123456.7890` |
| `numeric(6,0)` | 6 | `123456` |

Không diễn giải `precision=12, scale=2` thành “12 chữ số phần nguyên cộng thêm hai chữ số thập phân”. Cách hiểu đó làm miền giá trị bị phóng đại một trăm lần.

Các database có thể hỗ trợ scale âm hoặc scale lớn hơn precision theo extension riêng. Bài học dùng miền thông thường để giữ mapping dễ hiểu và có tính tương thích; không suy ra rằng mọi extension của một database đều có ý nghĩa portable qua JPA.

## 6. Dùng BigDecimal cho giá trị cần độ chính xác thập phân

Ví dụ tạo giá trị:

```java
BigDecimal price = new BigDecimal("19.90");
```

Tránh dùng:

```java
BigDecimal price = new BigDecimal(0.1);
```

Ở ví dụ thứ hai, đầu vào `double` đã là một số nhị phân xấp xỉ; constructor không khôi phục ý định thập phân ban đầu. Khi dữ liệu đến từ text/API, parse theo định dạng đã xác định thay vì chuyển qua `double` không cần thiết.

`precision` và `scale` trên `@Column` dành cho kiểu exact numeric phù hợp. Đặt hai thuộc tính đó lên một field `double` không biến phép tính nhị phân thành phép tính thập phân chính xác.

Cũng phân biệt:

- Scale của đối tượng `BigDecimal` trong Java.
- Scale khai báo của cột database.
- Số chữ số hiển thị trên UI.

Ba điều này liên quan nhưng không đồng nhất. Định dạng hiển thị hai chữ số không chứng minh dữ liệu được lưu đúng hai chữ số; cột hai chữ số cũng không thay thế chính sách làm tròn khi tính toán.

## 7. Khai báo validation phù hợp với miền cột

Với `numeric(12,2)` và giá không âm:

```java
@NotNull
@Digits(integer = 10, fraction = 2)
@DecimalMin("0.00")
@Column(name = "unit_price", nullable = false, precision = 12, scale = 2)
private BigDecimal unitPrice;
```

Các rule có vai trò riêng:

| Khai báo | Điều được diễn tả |
|---|---|
| `@NotNull` | Giá phải được cung cấp |
| `@Digits(integer=10, fraction=2)` | Tối đa 10 chữ số nguyên và 2 chữ số thập phân theo validation |
| `@DecimalMin("0.00")` | Không chấp nhận số âm |
| `nullable=false` | Metadata cột không nullable |
| `precision=12, scale=2` | Metadata kiểu cột decimal |

`@Digits` không tự làm tròn và cho phép null theo hợp đồng constraint; vì vậy cần `@NotNull` nếu giá là bắt buộc. [API Digits của Jakarta Validation](https://jakarta.ee/specifications/bean-validation/3.1/apidocs/jakarta/validation/constraints/digits)

Không dùng `@Digits(integer=12, fraction=2)` cho cột `numeric(12,2)` rồi cho rằng hai lớp đã khớp. Rule đó cho phép số nguyên dài hơn khả năng cột trong ví dụ.

Bean Validation cần dependency/implementation phù hợp. Trong một dự án Spring Boot, thường bổ sung `spring-boot-starter-validation` nếu cần các constraint và cơ chế validation tương ứng; chỉ có Spring Data JPA không phải một lý do để giả định mọi ranh giới đầu vào đã được validate.

## 8. Ví dụ entity hoàn chỉnh

```java
package com.example.catalog;

import java.math.BigDecimal;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.Digits;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

@Entity
@Table(name = "product")
public class Product {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @NotBlank
    @Size(max = 40)
    @Column(name = "sku", nullable = false, length = 40)
    private String sku;

    @NotBlank
    @Size(max = 200)
    @Column(name = "display_name", nullable = false, length = 200)
    private String displayName;

    @Size(max = 1000)
    @Column(name = "description", length = 1000)
    private String description;

    @NotNull
    @Digits(integer = 10, fraction = 2)
    @DecimalMin("0.00")
    @Column(name = "unit_price", nullable = false, precision = 12, scale = 2)
    private BigDecimal unitPrice;

    protected Product() {
    }

    public Product(String sku, String displayName,
                   String description, BigDecimal unitPrice) {
        this.sku = sku;
        this.displayName = displayName;
        this.description = description;
        this.unitPrice = unitPrice;
    }

    public Long getId() {
        return id;
    }

    public String getSku() {
        return sku;
    }

    public String getDisplayName() {
        return displayName;
    }

    public String getDescription() {
        return description;
    }

    public BigDecimal getUnitPrice() {
        return unitPrice;
    }
}
```

Entity dùng field access, có constructor không tham số cho provider và các tên cột tường minh. Constructor nghiệp vụ ở đây chỉ gán dữ liệu, không tự gọi Bean Validation. Nếu muốn đối tượng luôn hợp lệ ngay khi tạo, bổ sung kiểm tra ở factory/constructor theo thiết kế domain thay vì kỳ vọng annotation tự chạy.

Repository Spring Data JPA không cần lặp lại độ dài hoặc precision:

```java
import org.springframework.data.jpa.repository.JpaRepository;

public interface ProductRepository extends JpaRepository<Product, Long> {
}
```

Repository không cắt chuỗi hay tự làm tròn giá chỉ vì đã kế thừa `JpaRepository`.

## 9. DDL thực tế là một phần của hợp đồng

Một migration PostgreSQL tương ứng có thể là:

```sql
create table product (
    id bigint generated by default as identity primary key,
    sku varchar(40) not null,
    display_name varchar(200) not null,
    description varchar(1000),
    unit_price numeric(12, 2) not null,
    constraint ck_product_unit_price_nonnegative check (unit_price >= 0)
);
```

DDL này có check không âm tương ứng với một phần rule nghiệp vụ. Nó chưa có rule không blank của sku/name; nếu cần bảo vệ rule đó cho mọi đường ghi, bổ sung check phù hợp với ngữ nghĩa chuỗi của database.

Đây là DDL minh họa PostgreSQL, không phải cam kết provider sẽ sinh ra nguyên văn cùng câu lệnh trên mọi database.

Một workflow rõ ràng:

```text
Quy tắc nghiệp vụ
  → mapping entity và validation
  → migration schema
  → kiểm tra metadata và hành vi ghi/đọc
```

Thay `length` từ `100` lên `200` trong Java không chứng minh một cột `varchar(100)` hiện hữu đã được mở rộng. Nếu schema do migration quản lý, cần migration tương ứng.

Có thể dùng:

```yaml
spring:
  jpa:
    hibernate:
      ddl-auto: validate
```

Đây là một lớp kiểm tra khi khởi động trong cấu hình Hibernate phù hợp. Không coi nó là bằng chứng đã kiểm tra mọi chi tiết nullability, độ dài và precision của mọi dialect. Vẫn cần đối chiếu schema và các tình huống biên quan trọng.

Không dùng `columnDefinition` chỉ để thay thế mọi thuộc tính chuẩn. SQL fragment ở đó phụ thuộc dialect; nếu schema được migration quản lý, nó cũng không tự sửa cột hiện hữu.

## 10. Làm tròn và tràn miền là hai vấn đề khác nhau

Với PostgreSQL `numeric(p,s)`, dữ liệu có nhiều chữ số thập phân hơn scale được làm tròn theo scale trước, rồi kiểm tra miền phần nguyên. Vì vậy “vượt scale” không luôn đồng nghĩa database từ chối ngay. [PostgreSQL numeric types](https://www.postgresql.org/docs/16/datatype-numeric.html)

Ví dụ SQL trong môi trường thử nghiệm PostgreSQL:

```sql
select cast(12.345 as numeric(12, 2));
-- 12.35
```

Trong khi đó:

```sql
select cast(10000000000.00 as numeric(12, 2));
-- Vượt miền phần nguyên cho numeric(12,2).
```

Một giá trị sát biên như `9999999999.995` còn có thể bị đẩy sang phần nguyên dài hơn sau khi làm tròn. Kiểm thử chỉ giá trị lớn rõ ràng mà bỏ biên làm tròn sẽ thiếu một tình huống quan trọng.

Không áp kết luận làm tròn của PostgreSQL cho mọi database, chế độ SQL và driver. Chọn database đích rồi kiểm chứng đường ghi mà ứng dụng thực sự dùng.

Nếu nghiệp vụ không chấp nhận mất chữ số, có thể kiểm tra trước:

```java
BigDecimal exactAtTwoDecimals =
        input.setScale(2, java.math.RoundingMode.UNNECESSARY);
```

`UNNECESSARY` yêu cầu phép đổi scale không làm mất giá trị. Một số có thêm các zero cuối có thể giảm scale chính xác; một số như `12.345` không thể về hai chữ số mà không làm tròn sẽ gây `ArithmeticException`.

Nếu nghiệp vụ cho phép làm tròn, chọn mode rõ ràng, ví dụ `HALF_UP` hoặc `HALF_EVEN` theo hợp đồng. Đừng để database vô tình trở thành nơi quyết định quy tắc làm tròn cho mọi phép tính.

Sau khi làm tròn/chuẩn hóa, vẫn kiểm tra lại miền tổng số chữ số. Thay scale không tự làm một giá trị quá lớn trở thành vừa cột.

## 11. So sánh BigDecimal khi đọc lại

Hai đối tượng:

```java
BigDecimal a = new BigDecimal("19.9");
BigDecimal b = new BigDecimal("19.90");
```

Có cùng giá trị số nhưng không có cùng scale. `equals` của `BigDecimal` xét cả scale, trong khi `compareTo` so sánh giá trị số.

Khi test round-trip cần kiểm tra giá trị tiền, có thể dùng assertion so sánh số:

```java
assertThat(reloaded.getUnitPrice())
        .isEqualByComparingTo(new BigDecimal("19.90"));
```

Nếu chính scale Java sau khi đọc cũng là một phần hợp đồng, kiểm tra riêng `scale()`. Không trộn hai yêu cầu thành một assertion mà không hiểu driver/provider đã trả dạng nào.

Không gọi `stripTrailingZeros()` rồi kỳ vọng nó giữ nguyên scale hiển thị hai chữ số. Chuẩn hóa so sánh, lưu trữ và định dạng hiển thị cần có mục đích riêng.

## 12. Xác minh schema và các giá trị biên

### 12.1. Đọc metadata thực tế

Ví dụ PostgreSQL:

```sql
select column_name,
       is_nullable,
       data_type,
       character_maximum_length,
       numeric_precision,
       numeric_scale
from information_schema.columns
where table_schema = 'public'
  and table_name = 'product'
order by ordinal_position;
```

Đối chiếu các cột quan trọng với migration và entity. Tên schema trong ví dụ phải được thay bằng schema thật của môi trường kiểm thử.

### 12.2. Kiểm tra ở đúng ranh giới

| Tình huống | Lớp cần kiểm tra | Kỳ vọng theo hợp đồng mẫu |
|---|---|---|
| `sku=null` | Validation và database | Bị từ chối |
| `sku="   "` | Validation; DB nếu có check tương ứng | Bị từ chối ở lớp có rule không blank |
| SKU đúng 40 ký tự ASCII | Mapping/DB | Lưu và đọc được |
| SKU 41 ký tự không phải khoảng trắng | Validation và DB | Bị từ chối theo giới hạn |
| Description null | Mapping/DB | Được phép |
| Giá `9999999999.99` | Validation/DB | Trong miền và không âm |
| Giá `10000000000.00` | Validation/DB | Vượt miền phần nguyên |
| Giá `12.345` | Validation và quy tắc làm tròn | Không hợp lệ theo `@Digits`; đường SQL trực tiếp cần kỳ vọng riêng |
| Giá âm | Validation/check DB | Bị từ chối |
| Chuỗi có emoji/ký tự tổ hợp | Hợp đồng Unicode và DB đích | Theo cách đếm đã quy định |

Đừng cố dùng một test qua repository để chứng minh tất cả constraint database nếu Bean Validation đã chặn dữ liệu trước khi SQL chạy. Để kiểm tra DB thật, có thể dùng JDBC/SQL trực tiếp trong môi trường test, cùng migration tương ứng.

Ngược lại, SQL trực tiếp không kiểm chứng `@NotBlank` hoặc logic validation phía Java.

## 13. Kiểm thử round-trip qua persistence context

Một khung test với database đích đã được cấu hình và schema đã được migration tạo:

```java
import java.math.BigDecimal;
import jakarta.persistence.EntityManager;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.jdbc.AutoConfigureTestDatabase;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;

import static org.assertj.core.api.Assertions.assertThat;

@DataJpaTest
@AutoConfigureTestDatabase(replace = AutoConfigureTestDatabase.Replace.NONE)
class ProductColumnMappingTest {
    @Autowired
    EntityManager entityManager;

    @Test
    void storesAndReloadsDecimalAndNullableDescription() {
        Product product = new Product(
                "SKU-001", "Bàn phím", null, new BigDecimal("19.90"));

        entityManager.persist(product);
        entityManager.flush();
        Long id = product.getId();
        entityManager.clear();

        Product reloaded = entityManager.find(Product.class, id);
        assertThat(reloaded.getDescription()).isNull();
        assertThat(reloaded.getUnitPrice())
                .isEqualByComparingTo(new BigDecimal("19.90"));
    }
}
```

`Replace.NONE` không tự khởi động PostgreSQL. Dự án phải cung cấp datasource test, chẳng hạn qua container được quản lý và migration đúng database. Nếu vẫn chạy H2, kết quả không tự chứng minh hành vi numeric/varchar của PostgreSQL.

`flush()` buộc đồng bộ dữ liệu theo context tại điểm kiểm tra. `clear()` tránh việc `find` chỉ trả lại chính đối tượng đang nằm trong first-level cache, giúp test thực sự đọc lại từ database.

Một số chiến lược ID có thể làm INSERT chạy sớm, nên không mặc định mọi lỗi chỉ xuất hiện ở `flush`. Khi kiểm tra lỗi constraint, bắt lỗi tại ranh giới thực sự phát SQL và không tiếp tục dùng một transaction đã thất bại như thể nó còn bình thường.

## 14. Thay đổi ràng buộc trên dữ liệu hiện hữu

Các thay đổi cần đánh giá dữ liệu đang có:

- Chuyển nullable sang `NOT NULL`: tìm và xử lý các hàng null trước.
- Giảm length: kiểm tra những chuỗi vượt giới hạn mới, kể cả cách đếm Unicode.
- Giảm scale: xác định có mất độ chính xác hoặc phải làm tròn không.
- Giảm precision: kiểm tra tràn miền, đặc biệt sau khi làm tròn.
- Tăng miền: đánh giá chi phí thay đổi cột và tính tương thích với các phiên bản ứng dụng đang chạy.

Ví dụ bước khảo sát PostgreSQL trước khi bắt buộc description:

```sql
select count(*)
from product
where description is null;
```

Không tự chọn một chuỗi rỗng làm dữ liệu bù chỉ để migration chạy nếu nó không có nghĩa nghiệp vụ. Có thể cần backfill có chủ đích, rollout theo giai đoạn và cập nhật hợp đồng đầu vào trước khi siết constraint.

Khi nhiều ứng dụng cùng ghi một bảng, thay đổi entity của một dịch vụ không cập nhật được hành vi của những writer còn lại. Constraint database và kế hoạch tương thích là phần cần thiết của thay đổi schema.

## 15. Các lỗi thường gặp

| Nhầm lẫn | Hậu quả | Cách sửa |
|---|---|---|
| `nullable=false` tự validate mọi lần gán | Đối tượng không hợp lệ vẫn tồn tại trong bộ nhớ | Kiểm tra ở ranh giới nghiệp vụ/validation và giữ DB constraint |
| `NOT NULL` đồng nghĩa không rỗng | Chuỗi blank vẫn lọt qua | Thêm rule nội dung phù hợp |
| `length` dùng để giới hạn BigDecimal | Schema số không có miền như mong muốn | Dùng precision/scale cho exact numeric |
| Precision là số chữ số phần nguyên | Cột nhỏ hơn miền nghiệp vụ dự tính | Tính `precision - scale` trong miền thông thường |
| `@Digits(integer=p,fraction=s)` khớp `numeric(p,s)` | Validation cho phép phần nguyên quá dài | Dùng giới hạn phần nguyên `p-s` |
| Database chắc chắn từ chối mọi số dư scale | Dữ liệu bị làm tròn ngoài ý định | Đặt chính sách validation/rounding rõ và test DB đích |
| Đổi annotation tự sửa schema hiện hữu | Mapping và cột thật lệch nhau | Viết migration và kiểm tra metadata |
| Dùng double cho số tiền chính xác | Xấp xỉ nhị phân làm kết quả khó kiểm soát | Dùng BigDecimal và đầu vào thập phân phù hợp |
| Test chỉ đọc lại entity còn managed | Chưa kiểm tra round-trip thật | Flush, clear rồi load lại |
| Test DB constraint nhưng bị validator chặn trước | Chưa chứng minh constraint tồn tại | Thêm test JDBC/SQL ở lớp database |

## 16. Bài thực hành

Xây entity sản phẩm theo ví dụ và thực hiện:

1. Viết mapping cho SKU 40 ký tự, tên 200 ký tự, description tùy chọn và giá `numeric(12,2)` không âm.
2. Bổ sung validation tương ứng và chỉ rõ rule nào chưa có constraint DB tương đương.
3. Tạo migration trên database đích, đối chiếu metadata bằng truy vấn schema.
4. Lưu/đọc lại một bản ghi hợp lệ sau khi clear persistence context.
5. Kiểm tra null, chuỗi đúng/vượt độ dài, giá sát biên và giá vượt scale.
6. Chạy đường validation và đường SQL trực tiếp riêng để thấy mỗi lớp bảo vệ điều gì.
7. Thử một giá trị cần làm tròn, ghi rõ chính sách mong muốn trước khi xem kết quả DB.
8. Đề xuất các bước cần làm nếu phải giảm độ dài hoặc chuyển một cột đang nullable thành bắt buộc.

Ghi kết quả theo Java type, annotation, DDL thật, giá trị đầu vào và lớp đã phát hiện lỗi. Không chỉ ghi “save thất bại” mà bỏ qua nguyên nhân và thời điểm thực thi SQL.

## 17. Tiêu chí hoàn thành

Sau bài học, cần làm được:

- Đọc đúng vai trò và mặc định của các thuộc tính `@Column` đang dùng.
- Phân biệt metadata mapping, validation Java và constraint database.
- Chọn nullability theo ý nghĩa dữ liệu, không nhầm null với blank hoặc zero.
- Đặt length theo yêu cầu chuỗi và kiểm tra đặc điểm Unicode/database.
- Tính đúng miền precision/scale và dùng BigDecimal theo chính sách thập phân.
- Kiểm soát làm tròn, giá trị biên và trường hợp tràn sau làm tròn.
- Giữ entity, validation và migration nhất quán bằng kiểm tra schema/round-trip phù hợp.

Một mapping tốt diễn tả đúng miền dữ liệu mà nghiệp vụ chấp nhận và schema thật có thể giữ. `@Column` là phần mô tả quan trọng trong hợp đồng đó; tính đúng đắn còn cần các rule kiểm tra đầu vào và constraint database được thiết kế, triển khai và kiểm chứng cùng nhau.