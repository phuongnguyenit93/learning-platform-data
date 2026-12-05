# Quy tắc đặt tên vật lý, tên logic và tên trùng từ khóa SQL

Một thuộc tính Java tên `externalReference` có thể được ánh xạ tới cột `external_ref`, còn entity `PurchaseOrder` được lưu trong bảng `purchase_orders`. Repository vẫn có thể khai báo `findByExternalReference(...)`, vì tên thuộc tính của mô hình và tên cột database thuộc hai lớp khác nhau.

Trong Spring Data JPA, việc ánh xạ do JPA provider đảm nhiệm. Khi dùng Hibernate, cần hiểu thêm quá trình xác định logical name rồi chuyển thành physical name. Database tiếp tục áp dụng quy tắc identifier của nó, bao gồm hoa/thường, quoting, từ khóa và giới hạn độ dài. Nhiều lỗi “table not found” hoặc “column does not exist” xuất phát từ việc bỏ qua một lớp trong chuỗi này.

Bài này sử dụng các ví dụ Jakarta Persistence với Spring Boot 3.5 và Hibernate 6.6 làm mốc cho cấu hình provider. Ví dụ PostgreSQL được ghi rõ khi phụ thuộc hành vi database; không suy quy tắc đó cho mọi hệ quản trị.

## 1. Bốn loại tên cần phân biệt

| Loại tên | Ví dụ | Nơi sử dụng |
|---|---|---|
| Tên lớp và thuộc tính Java | `PurchaseOrder`, `externalReference` | Mã Java, mapping, property path. |
| Tên entity trong mô hình JPA | `PurchaseOrder` hoặc tên đặt qua `@Entity(name=...)` | JPQL và metadata entity. |
| Logical name của đối tượng quan hệ trong Hibernate | Tên bảng/cột đã được khai báo hoặc suy ra | Đầu vào của physical naming strategy. |
| Physical identifier trong database | `purchase_orders`, `external_ref` | SQL, migration, index, quyền database. |

Tên entity JPA và logical table name có thể liên hệ khi không khai báo rõ, nhưng không nên coi chúng là một khái niệm. Đặt lại tên entity không có nghĩa chỉ thay một nhãn vô hại: có thể ảnh hưởng JPQL và cả tên bảng suy ra nếu mapping đang dựa vào mặc định.

Tương tự, tên của Spring bean repository không quyết định tên bảng. Interface `PurchaseOrderRepository` có thể quản lý entity lưu trong bảng tên hoàn toàn khác.

## 2. Luồng xác định tên khi dùng Hibernate

```text
Tên từ mô hình hoặc annotation
             |
             +--> Chưa có tên tường minh?
             |       |
             |       v
             |   ImplicitNamingStrategy suy ra logical name
             |
             +--> Đã có tên tường minh?
                     |
                     v
                 dùng tên logical được khai báo
                             |
                             v
                  PhysicalNamingStrategy
                             |
                             v
              Identifier cùng thông tin quoted
                             |
                             v
          SQL được render theo dialect và database
```

`ImplicitNamingStrategy` giải quyết tên chưa được chỉ định rõ trong mapping. `PhysicalNamingStrategy` chuyển logical name thành tên dùng cho database. Đây là cơ chế Hibernate bổ sung quanh các quy tắc mapping của JPA, không phải API chung bắt buộc của mọi JPA provider. [Hibernate 6.6: Naming Strategies](https://docs.hibernate.org/orm/6.6/userguide/html_single/#naming).

Hệ quả quan trọng: tên tường minh trong `@Table` hoặc `@Column` bỏ qua nhu cầu **suy ra** tên đó, nhưng không mặc định bỏ qua bước **chuyển physical name**. Nếu strategy đang đổi camel case thành snake case, một tên được khai báo vẫn có thể bị biến đổi theo implementation đó.

Không suy tên cuối chỉ bằng cách đọc annotation. Hãy xem cả strategy, quoting và SQL được sinh.

## 3. Mapping tường minh cho những tên ổn định

Ví dụ entity đơn hàng:

```java
import java.time.Instant;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity(name = "PurchaseOrder")
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "external_ref", nullable = false, length = 64)
    private String externalReference;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    protected PurchaseOrder() {
    }

    public PurchaseOrder(String externalReference, Instant createdAt) {
        this.externalReference = externalReference;
        this.createdAt = createdAt;
    }

    public Long getId() {
        return id;
    }

    public String getExternalReference() {
        return externalReference;
    }

    public Instant getCreatedAt() {
        return createdAt;
    }
}
```

Ý nghĩa:

- `PurchaseOrder` là entity name dùng trong JPQL.
- `purchase_orders` là tên bảng được cung cấp cho mapping.
- `externalReference` là thuộc tính Java.
- `external_ref` là tên cột được cung cấp cho mapping.

Các tên snake case này được chọn để phù hợp một schema có quy ước tương ứng. Chúng vẫn cần khớp với physical strategy của dự án; một strategy thêm tiền tố, đổi viết tắt hoặc áp quy tắc khác có thể cho kết quả khác.

Annotation `@Entity(name=...)` không phải `@Table(name=...)`. Nếu mục tiêu chỉ là ánh xạ một bảng legacy mà vẫn giữ JPQL cũ, hãy xác định rõ cần đổi bảng hay đổi entity name.

## 4. JPQL, derived query và native SQL dùng tên khác nhau

Repository minh họa:

```java
import java.util.Optional;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    Optional<PurchaseOrder> findByExternalReference(String value);

    @Query("""
            select o
            from PurchaseOrder o
            where o.externalReference = :reference
            """)
    Optional<PurchaseOrder> findUsingJpql(
            @Param("reference") String reference);
}
```

Ví dụ giả định `externalReference` có ràng buộc duy nhất phù hợp nếu dùng kết quả `Optional`; nếu dữ liệu có thể trùng, phải chọn hợp đồng trả về tương ứng và không dựa vào tên method để tạo uniqueness.

Trong derived query và JPQL, dùng thuộc tính `externalReference`. Không đổi thành `findByExternalRef(...)` chỉ vì cột SQL là `external_ref`, trừ khi entity thật có thuộc tính với tên đó.

Native SQL, ngược lại, tham chiếu schema vật lý:

```sql
select id, external_ref, created_at
from purchase_orders
where external_ref = ?;
```

Dấu hỏi ở đây minh họa vị trí bind value của SQL. Tên bảng và cột phải đúng với database; physical naming strategy không phải bộ tiền xử lý tùy ý để đổi mọi tên Java nằm trong native SQL.

Cùng nguyên tắc đó, `Sort.by("createdAt")` ở API làm việc với property path thường dùng tên thuộc tính mô hình, không phải tự động là `created_at`. Với SQL native và những cơ chế sort riêng, cần xem hợp đồng cụ thể thay vì trộn hai không gian tên.

## 5. Implicit strategy và physical strategy giải quyết việc gì?

### ImplicitNamingStrategy

Khi mapping không ghi rõ tên, Hibernate cần xác định những tên như bảng, cột, join table hoặc join column theo ngữ cảnh và strategy.

Ví dụ:

```java
@Entity
class DeliveryAddress {

    @Id
    private Long id;

    private String postalCode;
}
```

Nếu chưa xem cấu hình, không nên khẳng định bảng chắc chắn tên `DeliveryAddress`, `delivery_address` hoặc `delivery_addresses`. Quy tắc số nhiều cũng không tự được thêm chỉ vì đó là một collection các bản ghi.

### PhysicalNamingStrategy

Một physical strategy có thể đổi tên logical theo quy ước tổ chức, chẳng hạn tách từ bằng dấu gạch dưới hoặc dùng một số viết tắt đã thống nhất. Nó không biết mọi ý định nghiệp vụ từ tên lớp.

Spring Boot cho phép chọn strategy qua:

```yaml
spring:
  jpa:
    hibernate:
      naming:
        physical-strategy: com.example.persistence.DatabaseNamingStrategy
        implicit-strategy: com.example.persistence.LogicalNamingStrategy
```

Hai tên lớp trong ví dụ là chỗ thay bằng implementation thật của dự án. Không thể chỉ khai báo một tên lớp chưa tồn tại rồi kỳ vọng framework tạo strategy cho bạn.

Spring Boot 3.5 có quy ước physical naming mặc định thường chuyển camel case sang tên có dấu gạch dưới. Khi muốn sử dụng strategy không biến đổi logical name, có thể cấu hình lớp chuẩn của Hibernate:

```yaml
spring:
  jpa:
    hibernate:
      naming:
        physical-strategy: org.hibernate.boot.model.naming.PhysicalNamingStrategyStandardImpl
```

Đổi sang strategy này thay đổi cách xử lý toàn bộ mapping thuộc phạm vi cấu hình, không chỉ một cột đang lỗi. Nó cũng không tắt quy tắc hoa/thường của database đối với identifier không quote. [Spring Boot 3.5: Hibernate Naming Strategy](https://docs.spring.io/spring-boot/3.5/how-to/data-access.html#howto.data-access.configure-hibernate-naming-strategy).

## 6. Tên tường minh vẫn cần được đối chiếu với strategy

Xét:

```java
@Table(name = "LegacyOrder")
```

Có hai câu hỏi khác nhau:

1. Hibernate có cần suy tên bảng từ tên entity không? Tên đã được khai báo nên không cần suy theo nhánh mặc định đó.
2. Strategy có biến `LegacyOrder` thành một dạng khác không? Vẫn cần xem physical strategy đang có hiệu lực.

Đây là nguyên nhân một developer đọc annotation và tìm bảng `LegacyOrder`, trong khi SQL của ứng dụng lại tham chiếu tên khác.

Với schema cũ, có thể chọn:

- Mapping tường minh cùng strategy phù hợp schema.
- Strategy riêng cho những quy ước lặp lại đã được xác định.
- Cấu hình persistence unit riêng khi các nhóm schema có quy ước thật sự khác nhau.

Không sửa một strategy toàn cục để giải quyết duy nhất một bảng mà chưa xem các entity còn lại. Những tên hiện hoạt động nhờ strategy cũ có thể đồng loạt đổi.

Với custom strategy, cần giữ đúng metadata quoted của `Identifier`, xử lý null khi API yêu cầu và không tự chuẩn hóa những tên cần bảo toàn nếu hợp đồng không cho phép. Quoting không tự bảo đảm mọi strategy tùy chỉnh sẽ ngừng biến đổi nội dung tên.

## 7. Hoa/thường còn chịu quy tắc của database

PostgreSQL là một ví dụ rõ:

```sql
select * from PurchaseOrder;
```

Identifier không quote được PostgreSQL chuyển về dạng chữ thường. Tên này không tự biến thành `purchase_order`; việc thêm dấu gạch dưới, nếu có, thuộc một lớp naming khác.

Ngược lại:

```sql
select * from "PurchaseOrder";
```

tham chiếu identifier đã quote với chữ hoa/thường tương ứng. Theo quy tắc PostgreSQL, `foo`, `FOO` không quote và `"foo"` tham chiếu cùng dạng tên, trong khi `"Foo"` là tên khác. [PostgreSQL 17: Identifiers and Keywords](https://www.postgresql.org/docs/17/sql-syntax-lexical.html#SQL-SYNTAX-IDENTIFIERS).

Do đó, ba tên sau không được coi là tương đương trong mọi trường hợp:

```text
purchase_order
purchaseorder
PurchaseOrder có quote
```

Không áp quy tắc PostgreSQL cho mọi database. Các hệ quản trị có thể khác nhau về folding, collation, phân biệt hoa/thường và cấu hình liên quan. Điều kiện môi trường cũng có thể làm một lỗi tên chỉ xuất hiện khi chuyển từ máy local sang server.

Tên không quote viết hoa trong file migration không có nghĩa database chắc chắn lưu và yêu cầu tên đó bằng chữ hoa. Phải đọc metadata thực tế và quy tắc của hệ quản trị.

## 8. Khi tên trùng từ khóa SQL

Những tên ngắn như `order` hoặc `group` dễ trùng từ khóa và tạo lỗi cú pháp ở vị trí identifier. Danh sách từ khóa phụ thuộc database, phiên bản và đôi khi ngữ cảnh sử dụng, nên cần tra đúng tài liệu đích.

### Lựa chọn ưu tiên cho schema mới: đặt tên rõ nghĩa

Ví dụ:

| Tên rủi ro hoặc quá chung | Tên có ngữ cảnh hơn |
|---|---|
| `order` | `purchase_orders`. |
| `group` | `customer_group` hoặc `permission_group`. |
| `value` | `setting_value` hoặc tên đại lượng cụ thể. |
| `key` | `setting_key` hoặc định danh có ngữ cảnh. |

Bảng là gợi ý đặt tên, không khẳng định mọi từ ở cột trái đều reserved trên mọi hệ quản trị.

Đổi tên Java là một lựa chọn, nhưng thường có thể giữ tên domain phù hợp và ánh xạ tới tên SQL an toàn hơn bằng annotation. Quan trọng là tránh dùng từ quá chung khiến schema và query khó đọc.

### Schema legacy: quote identifier có chủ đích

Nếu bảng có tên bắt buộc là `order`, có thể ánh xạ identifier được quote trong chuỗi tên:

```java
@Entity(name = "LegacyOrder")
@Table(name = "\"order\"")
class LegacyOrder {

    @Id
    private Long id;

    @Column(name = "\"group\"")
    private String customerGroup;

    protected LegacyOrder() {
    }
}
```

Đây là đoạn mapping rút gọn; các import Jakarta Persistence dùng như ví dụ trước. Dấu `\"` trong mã Java biểu diễn dấu double quote nằm trong giá trị tên. Hibernate sử dụng thông tin quoted để render identifier theo dialect. Các cơ chế quoted identifier được mô tả trong tài liệu Hibernate. [Hibernate 6.6: SQL Quoted Identifiers](https://docs.hibernate.org/orm/6.6/userguide/html_single/#mapping-quoted-identifiers).

Nếu cần giữ cả mixed case của schema legacy, phải xác nhận physical strategy không làm đổi tên đó. Một schema tạo bảng `"Order"` có thể khác bảng `"order"` ở database phân biệt quoted case.

Không dùng dấu nháy đơn như một cách quote identifier phổ quát. Trong SQL chuẩn, dấu nháy đơn thường biểu diễn giá trị chuỗi, còn quote tên là khái niệm khác. Những cú pháp đặc thù hệ quản trị không nên được trộn tùy tiện vào mapping cần tính di động.

## 9. Quoting toàn cục và auto-quote từ khóa

Hibernate có các tùy chọn như:

```yaml
spring:
  jpa:
    properties:
      hibernate.globally_quoted_identifiers: true
```

và cơ chế nhận diện keyword để quote tên tương ứng. Đây là những chính sách phạm vi rộng, không phải cách chữa cục bộ cho mọi lỗi tên. Các setting được định nghĩa trong `MappingSettings`. [Hibernate 6.6: Mapping Settings](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/cfg/MappingSettings.html).

Trước khi bật quoting toàn cục, cần kiểm tra:

- Schema hiện tại được tạo bằng tên quoted hay unquoted.
- Nội dung hoa/thường mà naming strategy tạo ra.
- Migration và native SQL có dùng cùng hợp đồng identifier không.
- View, sequence, join table và các công cụ truy cập khác có khớp không.
- Những mapping có `columnDefinition` hoặc đoạn SQL riêng có bị ảnh hưởng không.

Bật quote không tự đổi tên object đã tồn tại trong database. Nó cũng không tự sửa mọi SQL native do ứng dụng viết. Một hệ thống đang hoạt động dựa vào case folding có thể tìm sai object nếu chuyển sang quote với nội dung case khác.

Auto-quote keyword dựa vào hiểu biết của dialect và metadata tương ứng. Nó không thay thế việc xem xét từ khóa, schema và phiên bản database thực tế.

## 10. Schema, catalog và những tên liên quan

Khi bảng thuộc schema riêng, khai báo từng phần phù hợp:

```java
@Table(name = "purchase_orders", schema = "sales")
```

Không tự ghép `sales.purchase_orders` vào một tên đơn rồi mong mọi provider tách schema giống nhau, đặc biệt khi có quote. Schema và catalog là những khái niệm có hỗ trợ và quy tắc khác nhau giữa các database.

Với quan hệ, tiếp tục phân biệt Java path và SQL name:

```java
@ManyToOne
@JoinColumn(name = "customer_id")
private Customer customer;
```

- `customer` là thuộc tính quan hệ trong entity.
- `customer_id` là tên cột join được khai báo.
- `mappedBy`, nếu dùng ở phía ngược lại, tham chiếu tên thuộc tính sở hữu trong mô hình Java, không tự là tên cột `customer_id`.

Các tên sequence, join table, unique constraint, foreign key và index cũng cần quy ước. Không chỉ chuẩn hóa bảng/cột rồi để những object khác phụ thuộc các mặc định không được ghi nhận.

Annotation liên quan constraint hoặc index chủ yếu có ý nghĩa với metadata và schema generation theo provider. Nếu production quản lý schema bằng migration, chính migration phải tạo object mong muốn; annotation không tự là một lần thay đổi database đã triển khai.

## 11. Độ dài, viết tắt và nguy cơ trùng tên

Tên sinh tự động từ nhiều thành phần có thể rất dài, ví dụ tên bảng cộng cột, constraint và tiền tố. Giới hạn identifier tùy database.

PostgreSQL thường có giới hạn mặc định 63 byte cho identifier. Điều này khác với khẳng định 63 ký tự Unicode luôn dùng được. [PostgreSQL 17: Identifier Length](https://www.postgresql.org/docs/17/sql-syntax-lexical.html#SQL-SYNTAX-IDENTIFIERS).

Những vấn đề cần xét:

- Hai tên dài bị cắt có thể trở nên khó phân biệt hoặc trùng nhau.
- Quy tắc viết tắt tùy tiện có thể ánh xạ hai khái niệm khác nhau vào cùng một tên.
- Đổi chữ hoa/thường không chắc tạo hai identifier độc lập nếu database fold case.
- Strategy thêm tiền tố có thể làm tên vượt giới hạn dù annotation ban đầu còn ngắn.

Đặt tên constraint có ngữ nghĩa vừa đủ và ổn định, chẳng hạn một tiền tố chỉ loại object cộng bảng/cột chính theo quy ước. Trước khi dùng một thuật toán rút ngắn, đánh giá tính xác định và xử lý collision thay vì cắt chuỗi một cách mù quáng.

Naming strategy không phải nơi thuận tiện để đưa một tenant ID thay đổi theo từng request vào tên bảng. Đó là bài toán kiến trúc đa tenant và routing/schema riêng, cần cơ chế phù hợp khác.

## 12. Đồng bộ với migration và native SQL

Giả sử migration tạo:

```sql
create table purchase_orders (
    id bigint generated by default as identity primary key,
    external_ref varchar(64) not null,
    created_at timestamp with time zone not null,
    constraint uk_purchase_orders_external_ref unique (external_ref)
);
```

Đây là DDL minh họa theo một hệ quản trị hỗ trợ cú pháp tương ứng, không phải DDL portable cho mọi database. Mapping và physical strategy phải trỏ tới các identifier mà migration thật đã tạo.

Một quy trình thay tên cần xét đồng thời:

```text
Entity mapping
    + naming strategy
    + migration
    + native SQL
    + view / report / tích hợp ngoài
    + tương thích khi rollout nhiều phiên bản
```

Sửa `@Column(name=...)` không tự rename cột trong database. Đổi field Java chỉ ảnh hưởng tên SQL nếu mapping còn suy ngầm hoặc strategy liên quan. Hai loại refactor cần kế hoạch khác nhau.

Không dựa vào `ddl-auto=update` để suy luận một rename an toàn. Công cụ có thể không biết bạn muốn đổi tên hay thêm một cột mới. Với schema có dữ liệu và nhiều consumer, cần migration được review theo quy trình dự án.

Khi thay physical strategy, phạm vi ảnh hưởng có thể rất rộng. Lập danh sách tên cuối trước/sau, kiểm tra native SQL và chiến lược tương thích giữa các phiên bản cùng chạy, thay vì chỉ xác nhận ứng dụng khởi động trên database rỗng.

## 13. Xác minh tên thực sự được sử dụng

Có ba nguồn cần đối chiếu:

1. Mapping và cấu hình hiệu lực trong ứng dụng.
2. SQL Hibernate thực sự sinh hoặc DDL được tạo trong môi trường kiểm thử.
3. Metadata của database đã được migration xây dựng.

Ví dụ bật SQL log trong môi trường phát triển:

```yaml
logging:
  level:
    org.hibernate.SQL: debug
```

Chỉ log SQL đã đủ cho nhiều bài toán tên. Không cần bật log bind value có dữ liệu nhạy cảm nếu mục tiêu chỉ là xem bảng/cột và quoting.

Một cấu hình có thể dùng để kiểm tra tương thích mapping/schema là:

```yaml
spring:
  jpa:
    hibernate:
      ddl-auto: validate
```

Validation giúp phát hiện một số khác biệt mà provider kiểm tra, nhưng không thay thế việc kiểm tra mọi index, constraint, view, native query hoặc hợp đồng migration. Không suy “validate đậu” nghĩa toàn bộ schema và hiệu năng đã đúng.

Khi cần kiểm thử persistence, dùng schema do migration thật tạo và database đại diện cho môi trường đích. Lưu một entity, flush, clear persistence context rồi đọc lại giúp tránh việc chỉ quan sát object đang nằm trong bộ nhớ. Chọn thêm các native query và relation quan trọng có tên riêng để kiểm tra.

Một H2 test đậu chưa chắc chứng minh quoting và keyword hoạt động giống PostgreSQL hoặc một database khác. Chế độ compatibility cũng không mô phỏng toàn bộ quy tắc của hệ quản trị đích.

## 14. Chẩn đoán lỗi tên theo thứ tự

| Biểu hiện | Kiểm tra ưu tiên |
|---|---|
| Bảng không tồn tại | SQL dùng tên gì, schema nào, quote ra sao, strategy có đổi tên không? |
| Cột không tồn tại | Thuộc tính mapping, physical column name và metadata schema thật. |
| JPQL báo không tìm thấy entity | Entity name hoặc class mapping, không chỉ tên bảng SQL. |
| Derived query báo thiếu property | Property path Java có đúng không; có đang dùng tên cột thay tên thuộc tính không? |
| Lỗi cú pháp gần một tên ngắn | Tên có trùng keyword của database/phiên bản không? |
| Chỉ lỗi khi chuyển môi trường | Case folding, cấu hình strategy, schema mặc định, migration và database version. |
| Annotation ghi đúng nhưng SQL khác | Physical strategy hoặc customizer còn tác động sau tên tường minh. |
| Bật global quoting xong không tìm thấy bảng | Case và hợp đồng quoted/unquoted có khớp schema cũ không? |
| Tên constraint trùng hoặc bị cắt | Giới hạn độ dài và quy tắc sinh/rút ngắn tên. |
| JPQL chạy nhưng native query lỗi | Native query có còn dùng tên vật lý cũ hoặc sai dialect không? |

Không sửa bằng cách thêm quote vào mọi tên ngay lập tức. Trước hết xác định tên database thật và chặng nào đã làm nó khác với dự định.

## 15. Quy ước có thể áp dụng trong dự án

Một bộ quy ước thực tế nên mô tả:

- Tên entity và thuộc tính dùng theo mô hình Java.
- Tên bảng/cột theo một dạng ổn định, chẳng hạn snake case chữ thường nếu phù hợp database và tổ chức.
- Có dùng số ít hay số nhiều cho bảng, và không dựa vào một cơ chế số nhiều không tồn tại.
- Những tên nào được khai báo tường minh để giữ hợp đồng schema.
- Strategy được chọn và cách kiểm soát thay đổi phiên bản.
- Chính sách từ khóa, quote và mixed case cho schema legacy.
- Quy tắc tên index, constraint, sequence cùng giới hạn độ dài.
- Trách nhiệm đồng bộ với migration, native SQL và hệ thống bên ngoài.

Quy ước nên được minh họa bằng vài entity và DDL thực tế. Một câu “dùng mặc định Hibernate” không đủ khi ứng dụng chạy qua Spring Boot, có custom bean hoặc thay đổi provider/version.

## 16. Tự kiểm tra cách hiểu

**Tên cột là external_ref thì derived query phải gọi findByExternalRef đúng không?**

Không. Derived query thường đi theo property Java. Nếu thuộc tính là `externalReference`, dùng property path tương ứng.

**Khai báo @Table(name="LegacyOrder") có chắc SQL giữ nguyên tên đó không?**

Chưa chắc. Tên tường minh vẫn cần được xem cùng physical strategy và quy tắc identifier của database.

**Đổi @Entity(name=...) có giống đổi @Table(name=...) không?**

Không. Entity name phục vụ mô hình JPA/JPQL, còn Table chỉ định mapping bảng. Khi còn tên suy ngầm, hai thay đổi có thể liên hệ nhưng vẫn khác vai trò.

**Quote một từ khóa có tự sửa toàn bộ native SQL không?**

Không. Native SQL và migration phải tham chiếu cùng identifier theo quy tắc của database. Mapping không tự viết lại tùy ý các chuỗi SQL đó.

**Bật strategy StandardImpl có làm database giữ nguyên mọi chữ hoa không quote không?**

Không. Strategy không biến đổi logical name nhưng database vẫn áp dụng case folding đối với SQL unquoted theo quy tắc của nó.

**Đổi annotation tên cột có tự đổi tên cột đã có dữ liệu không?**

Không. Cần migration và đánh giá các consumer cùng dùng schema, đặc biệt trong rollout nhiều phiên bản.

**Vì sao nên kiểm tra tên bằng database đại diện thay vì chỉ đọc source entity?**

Vì tên cuối là kết quả của mapping, naming strategy, dialect, quoting và schema thực tế. Đọc một annotation chỉ cho biết một phần của chuỗi đó.

Thiết kế tên tốt giữ được ranh giới giữa mô hình Java và schema quan hệ, đồng thời làm quy tắc chuyển đổi có thể dự đoán. Khi mapping, strategy, migration và truy vấn cùng dùng một hợp đồng tên rõ ràng, lỗi từ khóa và khác biệt hoa/thường sẽ dễ phòng tránh và chẩn đoán hơn.