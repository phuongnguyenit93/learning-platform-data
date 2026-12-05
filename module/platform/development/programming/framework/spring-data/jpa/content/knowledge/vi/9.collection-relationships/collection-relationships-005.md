# Chọn List, Set và Map cho quan hệ tập hợp

## 1. Vì sao kiểu collection trong Java ảnh hưởng đến database và Hibernate?

Khi ánh xạ quan hệ `@OneToMany`, `@ManyToMany` hoặc `@ElementCollection`, việc chọn `List`, `Set` hay `Map` không chỉ quyết định cách gọi API trong Java (`get(i)`, `contains(x)`, `get(key)`). Ở tầng ORM, Hibernate bọc thuộc tính collection bằng các triển khai quản lý trạng thái riêng (`PersistentBag`, `PersistentList`, `PersistentSet`, `PersistentMap`) và tạo ra các câu lệnh SQL khác nhau đáng kể khi tải, thêm, xóa phần tử hoặc `JOIN FETCH`.

Chọn sai kiểu collection thường dẫn tới bốn vấn đề thực tế:

- **Xóa rồi chèn lại toàn bộ bảng nối:** dùng `List` không có `@OrderColumn` trên `@ManyToMany` khiến việc gỡ một phần tử phát sinh lệnh `DELETE` toàn bộ liên kết của entity cha rồi `INSERT` lại các phần tử còn lại.
- **Mất phần tử trong `HashSet`:** dùng `Set` nhưng viết `equals()`/`hashCode()` dựa vào `@Id` sinh sau khi persist hoặc bỏ sót kiểm tra `id != null`.
- **`MultipleBagFetchException`:** dùng `JOIN FETCH` đồng thời hai quan hệ `List` (bag) trong cùng một câu JPQL hoặc `@EntityGraph`.
- **Trùng hoặc sai thứ tự ngoài dự kiến:** tưởng `List` tự lưu vị trí xuống database, hoặc tưởng `Set` trong Java thay thế được `UNIQUE` constraint ở database.

Bài học sử dụng baseline Java 17+, Spring Boot 3.x, Spring Data JPA 3.x, Jakarta Persistence 3.1 (`jakarta.persistence.*`) và Hibernate 6.x.

## 2. Bảng so sánh nhanh `List`, `Set` và `Map`

| Tiêu chí | `List` (Bag, không `@OrderColumn`) | `List` (Indexed, có `@OrderColumn`) | `Set` | `Map<K, V>` |
| --- | --- | --- | --- | --- |
| Triển khai Hibernate | `PersistentBag` | `PersistentList` | `PersistentSet` | `PersistentMap` |
| Thứ tự phần tử | Không bảo đảm trừ khi có `@OrderBy` | Có, lưu chỉ số `0..n-1` vào DB | Không bảo đảm (dùng `@OrderBy` hoặc `LinkedHashSet` tùy nhu cầu) | Tra cứu theo khóa `K` (có thể kèm `@OrderBy`) |
| Trùng lặp trong Java | Có thể chứa phần tử trùng | Có thể chứa phần tử trùng | Không trùng theo `equals()`/`hashCode()` | Khóa `K` duy nhất |
| Xóa 1 phần tử ở `@OneToMany(mappedBy=...)` | Xóa/cập nhật đúng phần tử đó | Xóa phần tử + cập nhật chỉ số các phần tử sau | Xóa/cập nhật đúng phần tử đó | Xóa/cập nhật đúng phần tử đó |
| Xóa 1 phần tử ở `@ManyToMany` | Xóa hết hàng của cha trong bảng nối rồi `INSERT` lại | Cập nhật hàng/chỉ số theo index | Chỉ `DELETE` đúng 1 dòng trong bảng nối | Chỉ `DELETE` đúng 1 dòng theo key |
| `JOIN FETCH` 2 collection cùng lúc | Lỗi `MultipleBagFetchException` | Hợp lệ (nhưng vẫn tạo tích Đề-các) | Hợp lệ (nhưng vẫn tạo tích Đề-các) | Hợp lệ (nhưng vẫn tạo tích Đề-các) |
| Độ nhạy với `equals()`/`hashCode()` | Thấp (trừ khi gọi `contains`/`remove` với detached object) | Thấp | **Rất cao** (bắt buộc ổn định trước và sau persist) | **Rất cao** cho kiểu khóa `K` |

## 3. `List` trong quan hệ tập hợp: PersistentBag và Indexed List

Trong JPA, một thuộc tính `List<T>` có hai cách hành xử hoàn toàn khác nhau tùy việc có gắn `@OrderColumn` hay không.

### 3.1. `List` không có `@OrderColumn` (`PersistentBag`)

Khi khai báo:

```java
@OneToMany(mappedBy = "order", cascade = CascadeType.ALL, orphanRemoval = true)
private List<OrderItem> items = new ArrayList<>();
```

Hibernate ánh xạ `items` thành một **Bag** (`PersistentBag`) — tập hợp không có cột chỉ số và cho phép phần tử lặp về mặt mô hình quan hệ.

**Khi nào `List` (Bag) phù hợp?**

- Quan hệ `@OneToMany` hai chiều có `mappedBy` (khóa ngoại nằm trực tiếp trên bảng con `order_item`), mỗi dòng con có khóa chính riêng. Khi gọi `items.remove(item)`, Hibernate biết chính xác ID của `OrderItem` bị gỡ để phát `DELETE FROM order_item WHERE id = ?` (nếu có `orphanRemoval = true`) hoặc `UPDATE order_item SET order_id = NULL WHERE id = ?`.
- Khi thêm phần tử mới bằng `items.add(item)`, bag không cần kiểm tra `equals()`/`hashCode()` trên các phần tử hiện có, nên trong một số tình huống append thuần túy thậm chí tránh được chi phí băm hoặc ép nạp collection nếu cấu hình phù hợp (dù thao tác `items.add` trên proxy vẫn thường khởi tạo collection nếu không dùng `@LazyCollection` đặc thù hoặc truy vấn trực tiếp).
- Nếu cần hiển thị theo thứ tự nghiệp vụ ổn định (như theo `lineNumber` hay `createdAt`), kết hợp `@OrderBy("lineNumber ASC")` mà không cần tạo thêm cột vị trí.

**Hai bẫy lớn của `List` (Bag):**

1. **Xóa sạch rồi chèn lại ở `@ManyToMany` và `@ElementCollection`:**
   Xét mapping `@ManyToMany` dùng `List<Tag>`:

   ```java
   @ManyToMany
   @JoinTable(
       name = "article_tags",
       joinColumns = @JoinColumn(name = "article_id"),
       inverseJoinColumns = @JoinColumn(name = "tag_id")
   )
   private List<Tag> tags = new ArrayList<>(); // Rủi ro trên ManyToMany!
   ```

   Vì bảng nối `article_tags` trong mô hình bag không có cột chỉ số (và về lý thuyết bag cho phép cùng cặp `(article_id, tag_id)` xuất hiện nhiều lần), khi bạn xóa 1 tag khỏi `tags` và flush, Hibernate không dám chắc chỉ có 1 dòng hay nhiều dòng hoặc dòng nào tương ứng với phần tử vừa xóa. Kết quả là Hibernate phát:

   ```sql
   DELETE FROM article_tags WHERE article_id = ?;
   INSERT INTO article_tags (article_id, tag_id) VALUES (?, ?);
   INSERT INTO article_tags (article_id, tag_id) VALUES (?, ?);
   -- chèn lại toàn bộ các tag còn lại!
   ```

   Với bài viết có 100 tag hoặc nhóm người dùng có 1.000 thành viên, chỉ gỡ 1 phần tử cũng gây xóa và chèn lại hàng loạt dòng, tạo khóa và I/O dư thừa. Đổi sang `Set<Tag>` (kèm `PRIMARY KEY (article_id, tag_id)`) giải quyết triệt để lỗi này.

2. **`MultipleBagFetchException` khi `JOIN FETCH` nhiều `List`:**
   Giả sử `Customer` có hai quan hệ `List`:

   ```java
   @OneToMany(mappedBy = "customer")
   private List<Order> orders = new ArrayList<>();

   @OneToMany(mappedBy = "customer")
   private List<SupportTicket> tickets = new ArrayList<>();
   ```

   Nếu viết một câu JPQL `SELECT c FROM Customer c LEFT JOIN FETCH c.orders LEFT JOIN FETCH c.tickets WHERE c.id = :id` (hoặc `@EntityGraph(attributePaths = {"orders", "tickets"})`), Hibernate 6 sẽ ném **`MultipleBagFetchException: cannot simultaneously fetch multiple bags`**.

   Lý do: hai collection join tạo ra tích Đề-các (`M × K` dòng trong `ResultSet`). Với cấu trúc bag cho phép trùng và không có khóa phân biệt theo `Set`/chỉ số, Hibernate không thể khôi phục chính xác đâu là phần tử thật bị lặp và đâu là bản sao do phép `JOIN` nhân lên.

   **Cách khắc phục chuẩn (không cần vội đổi toàn bộ mô hình sang `Set`):**
   Tách thành hai câu truy vấn tuần tự trong cùng một `@Transactional(readOnly = true)`:

   ```java
   @Transactional(readOnly = true)
   public CustomerDetailView getCustomerDetail(Long customerId) {
       Customer customer = customerRepository.findWithOrdersById(customerId)
           .orElseThrow();
       customerRepository.findWithTicketsById(customerId);
       // Vì cùng nằm trong một Persistence Context (L1 Cache),
       // Hibernate tự gán tickets đã tải vào chính instance customer đang managed!
       return CustomerDetailView.from(customer);
   }
   ```

   Cách tách hai truy vấn này còn tránh hoàn toàn tích Đề-các (`M + K` dòng thay vì `M × K` dòng qua mạng).

### 3.2. `List` có `@OrderColumn` (Indexed List)

Khi thứ tự là dữ liệu do người dùng sắp đặt (như danh sách phát nhạc, bước quy trình kéo thả), ta gắn `@OrderColumn(name = "position")` lên `List`. Khi đó Hibernate ánh xạ thành `PersistentList` có chỉ số `0..n-1`.

- Khác với Bag, `PersistentList` xác định được từng dòng theo chỉ số nên không xóa sạch rồi chèn lại toàn bộ bảng nối khi xóa một phần tử.
- Tuy nhiên, nếu xóa hoặc chèn phần tử ở đầu/giữa danh sách lớn, Hibernate phải phát nhiều câu `UPDATE` để dịch lại chỉ số của tất cả các phần tử đứng sau. Chi tiết lựa chọn giữa `@OrderBy` và `@OrderColumn` được trình bày sâu ở bài *Duy trì thứ tự bằng @OrderBy và @OrderColumn*.

## 4. `Set` trong quan hệ tập hợp

`Set<T>` biểu diễn tập hợp không cho phép phần tử trùng lặp trong mô hình Java.

### 4.1. Khi nào nên chọn `Set`?

- **Quan hệ `@ManyToMany` (`Post.tags`, `User.roles`):** hầu như luôn ưu tiên `Set` thay vì `List` (trừ khi thực sự cần thứ tự kéo thả với `@OrderColumn`). Khi gỡ một phần tử khỏi `Set`, Hibernate chỉ phát duy nhất lệnh `DELETE FROM post_tags WHERE post_id = ? AND tag_id = ?`.
- **Quan hệ `@OneToMany` có ngữ nghĩa tập hợp không trùng:** ví dụ danh sách quyền hoặc danh mục gắn với một đối tượng mà mỗi phần tử chỉ xuất hiện một lần.
- **Bảo đảm ngữ nghĩa tập hợp khi tương tác nhiều nguồn:** dù `Set` chống trùng trong Java, vẫn **bắt buộc** khai báo `PRIMARY KEY` ghép hoặc `UNIQUE` constraint trong database vì hai transaction song song không chia sẻ cùng một `HashSet` trong bộ nhớ.

### 4.2. Thiết kế `equals()` và `hashCode()` an toàn cho JPA Entity

Đây là phần dễ sai nhất khi dùng `Set` (hoặc `Map` có key là entity). Hãy xem ba lỗi kinh điển:

**Lỗi 1: `hashCode()` phụ thuộc vào `@Id` được database sinh sau khi `persist()`**

```java
// NGUY HIỂM: Không làm theo mẫu này!
@Override
public int hashCode() {
    return Objects.hashCode(id);
}
```

Khi entity mới được tạo (`new Tag("jpa")`), `id` là `null`, nên `hashCode()` trả về `0`. Bạn gọi `article.addTag(tag)` đưa `tag` vào `HashSet` (nằm ở bucket `0`). Sau đó `entityManager.persist(article)` và `flush()` chạy, database gán `tag.id = 42L`, làm `hashCode()` đổi thành `42`. Lúc này `article.getTags().contains(tag)` và `article.getTags().remove(tag)` sẽ tìm ở bucket `42` và trả về **`false`** dù đối tượng vẫn nằm sờ sờ trong `HashSet`!

**Lỗi 2: `equals()` dùng `Objects.equals(id, other.id)` nhưng quên `id != null`**

```java
// NGUY HIỂM: Hai entity mới đều có id == null bị coi là bằng nhau!
@Override
public boolean equals(Object o) {
    if (this == o) return true;
    if (!(o instanceof Tag other)) return false;
    return Objects.equals(id, other.id); // THIẾU id != null!
}
```

Nếu bạn tạo hai tag mới `new Tag("spring")` và `new Tag("jpa")` (cả hai chưa persist nên `id == null`) rồi thêm cả hai vào `Set<Tag>`, `HashSet` gọi `equals()` thấy `null == null` trả về `true` và âm thầm bỏ qua tag thứ hai!

**Lỗi 3: So sánh `getClass() != o.getClass()` hoặc đọc trực tiếp `other.id` trên Hibernate Proxy**

Với quan hệ `FetchType.LAZY`, Hibernate trả về subclass proxy động (ví dụ `Tag$HibernateProxy$...`).
- Nếu viết `if (getClass() != o.getClass()) return false;`, phép so sánh giữa entity thật `Tag` và proxy `Tag$HibernateProxy` sẽ trả `false` dù cùng `id`!
- Nếu viết `Objects.equals(id, other.id)` truy cập thẳng field `other.id` thay vì `other.getId()`, giá trị field trên đối tượng proxy chưa khởi tạo có thể là `null`, khiến `equals()` trả `false` sai lệch.

**Hai mẫu triển khai `equals()` và `hashCode()` chuẩn công nghiệp:**

**Mẫu A — Dùng constant `hashCode()` + `id != null` + effective class (phù hợp với `@GeneratedValue` `IDENTITY`/`SEQUENCE`):**

```java
@Override
public final boolean equals(Object o) {
    if (this == o) return true;
    if (o == null) return false;
    Class<?> oEffectiveClass = o instanceof HibernateProxy proxy
            ? proxy.getHibernateLazyInitializer().getPersistentClass()
            : o.getClass();
    Class<?> thisEffectiveClass = this instanceof HibernateProxy proxy
            ? proxy.getHibernateLazyInitializer().getPersistentClass()
            : this.getClass();
    if (thisEffectiveClass != oEffectiveClass) return false;
    Tag other = (Tag) o;
    return getId() != null && Objects.equals(getId(), other.getId());
}

@Override
public final int hashCode() {
    return this instanceof HibernateProxy proxy
            ? proxy.getHibernateLazyInitializer().getPersistentClass().hashCode()
            : getClass().hashCode();
}
```

*Đánh đổi của Mẫu A:* mọi entity cùng lớp rơi vào cùng một bucket trong `HashSet`. Với collection quan hệ thông thường (vài chục đến vài trăm phần tử trên một aggregate), chi phí duyệt một bucket là không đáng kể và đổi lại an toàn tuyệt đối qua mọi trạng thái `transient -> managed -> detached` cũng như qua `HibernateProxy`. (Nếu một collection lớn đến mức cần `O(1)` tra cứu trên hàng vạn phần tử, đó là dấu hiệu không nên tải toàn bộ collection vào bộ nhớ ngay từ đầu).

**Mẫu B — Dùng Natural / Business Key bất biến (phù hợp khi entity có mã nghiệp vụ duy nhất, không đổi từ lúc khởi tạo):**

```java
@Override
public final boolean equals(Object o) {
    if (this == o) return true;
    if (o == null) return false;
    Class<?> oEffectiveClass = o instanceof HibernateProxy proxy
            ? proxy.getHibernateLazyInitializer().getPersistentClass()
            : o.getClass();
    Class<?> thisEffectiveClass = this instanceof HibernateProxy proxy
            ? proxy.getHibernateLazyInitializer().getPersistentClass()
            : this.getClass();
    if (thisEffectiveClass != oEffectiveClass) return false;
    Tag other = (Tag) o;
    return getSlug() != null && Objects.equals(getSlug(), other.getSlug());
}

@Override
public final int hashCode() {
    return Objects.hashCode(slug);
}
```

*Điều kiện bắt buộc của Mẫu B:* khóa `slug` phải được gán non-null ngay trong constructor, có `UNIQUE` constraint và **không bao giờ thay đổi** sau khi gắn vào `Set`.

**Cảnh báo về Lombok:** tuyệt đối **không** dùng `@Data` hoặc `@EqualsAndHashCode` mặc định của Lombok trên JPA `@Entity`. Lombok mặc định đưa tất cả các field (bao gồm `@Id` sinh sau và các collection/association `LAZY`) vào `equals()`, `hashCode()` và `toString()`, dễ gây mất phần tử trong `Set`, `LazyInitializationException`, N+1 khi log hoặc `StackOverflowError` do vòng lặp hai chiều. Nếu dùng Lombok, chỉ nên dùng `@Getter`, `@Setter` có chọn lọc và tự viết `equals`/`hashCode` theo Mẫu A hoặc B.

## 5. `Map<K, V>` trong quan hệ tập hợp

`Map<K, V>` hữu ích khi mỗi phần tử trong quan hệ được nhận diện và tra cứu trực tiếp theo một khóa nghiệp vụ duy nhất trong phạm vi entity cha.

### 5.1. Khi nào nên chọn `Map`?

- **Tra cứu theo khóa nghiệp vụ trong aggregate nhỏ/vừa:** ví dụ `Department` giữ `Map<String, Course>` theo mã môn (`@MapKey(name = "code")`), `Product` giữ `Map<String, ProductTranslation>` theo mã ngôn ngữ (`vi`, `en`), hoặc `TenantConfig` giữ `@ElementCollection Map<String, String>` cho các khóa cấu hình.
- **Khóa Map thực sự đại diện cho một bất biến duy nhất:** mỗi key chỉ ánh xạ tới tối đa một value trong phạm vi cha.

### 5.2. Ràng buộc và đánh đổi khi chọn `Map`

- **Phải có `UNIQUE` constraint ở DB trên `(owner_id, key_column)`:** nếu dữ liệu DB chứa hai dòng con có cùng giá trị khóa trong cùng một cha, khi nạp vào `Map` một phần tử sẽ âm thầm ghi đè phần tử kia trong bộ nhớ.
- **Thuộc tính dùng làm `@MapKey` nên bất biến trong Map:** nếu đổi giá trị thuộc tính làm key (ví dụ đổi `course.code`) mà không gỡ ra khỏi Map trước rồi đưa lại vào theo key mới, Map trong bộ nhớ sẽ giữ key cũ lệch với database.
- **Không dùng `Map` để tải hàng chục nghìn dòng chỉ để gọi `.get(key)`:** nếu cha có rất nhiều con và màn hình chỉ cần 1 phần tử theo khóa, đừng nạp cả `Map` qua `@OneToMany` — hãy viết truy vấn repository trực tiếp như `courseRepository.findByDepartmentIdAndCode(deptId, code)`.
- Chi tiết các annotation `@MapKey`, `@MapKeyColumn`, `@MapKeyEnumerated`, `@MapKeyJoinColumn` được trình bày chuyên sâu ở bài *Ánh xạ khóa Map bằng @MapKey và các biến thể phù hợp*.

## 6. Tác động đến Fetch Strategy, Tích Đề-các và Phân trang

1. **Đổi từ `List` sang `Set` không làm mất tích Đề-các:**
   Dùng hai `Set` giúp tránh `MultipleBagFetchException` khi `JOIN FETCH` cả hai trong một câu JPQL, nhưng SQL vẫn tạo tích Đề-các `M × K` dòng (ví dụ 100 item × 20 tag = 2.000 dòng trả về cho 1 entity cha). Vì vậy, dù dùng `Set` hay `List`, vẫn nên tách thành nhiều truy vấn theo từng collection trong cùng transaction hoặc dùng `@BatchSize`.
2. **Phân trang kèm `JOIN FETCH` trên `List`/`Set`/`Map`:**
   Bất kể collection là `List`, `Set` hay `Map`, kết hợp `JOIN FETCH` to-many với `Pageable` đều làm SQL nhân dòng và buộc Hibernate phải phân trang trong bộ nhớ (`HHH90003004: firstResult/maxResults specified with collection fetch; applying in memory`). Khi cần phân trang cha kèm collection, hãy dùng phân trang 2 bước (bước 1 lấy trang ID cha bằng `Pageable`, bước 2 `JOIN FETCH` cho `WHERE p.id IN :ids`) hoặc dùng DTO projection.
3. **Thứ tự khi dùng `Set` hoặc `Map`:**
   Mặc định `HashSet` và `HashMap` không giữ thứ tự ổn định. Nếu cần thứ tự đọc ổn định trong `Set` hoặc `Map`, có thể khai báo `@OrderBy(...)` (Hibernate thường dùng `LinkedHashSet`/`LinkedHashMap` nội bộ để giữ thứ tự trả về từ SQL `ORDER BY`), nhưng không dựa vào thứ tự chèn của `HashSet` thuần túy.

## 7. Ví dụ hoàn chỉnh và kiểm thử `@DataJpaTest`

Ví dụ dưới đây minh họa quan hệ `@ManyToMany` giữa `Article` và `Tag` sử dụng `Set` (tránh xóa sạch rồi chèn lại toàn bộ bảng nối `article_tags`), kết hợp cài đặt `equals()`/`hashCode()` theo Mẫu A an toàn cả trước khi `persist` và qua `HibernateProxy`.

### 7.1. Entities và Repositories

**`src/main/java/com/example/blog/Tag.java`:**

```java
package com.example.blog;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import org.hibernate.proxy.HibernateProxy;

import java.util.Objects;

@Entity
@Table(name = "tags")
public class Tag {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, unique = true, length = 60)
    private String name;

    protected Tag() {
    }

    public Tag(String name) {
        this.name = Objects.requireNonNull(name, "name must not be null").trim();
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    @Override
    public final boolean equals(Object o) {
        if (this == o) return true;
        if (o == null) return false;
        Class<?> oEffectiveClass = o instanceof HibernateProxy proxy
                ? proxy.getHibernateLazyInitializer().getPersistentClass()
                : o.getClass();
        Class<?> thisEffectiveClass = this instanceof HibernateProxy proxy
                ? proxy.getHibernateLazyInitializer().getPersistentClass()
                : this.getClass();
        if (thisEffectiveClass != oEffectiveClass) return false;
        Tag other = (Tag) o;
        return getId() != null && Objects.equals(getId(), other.getId());
    }

    @Override
    public final int hashCode() {
        return this instanceof HibernateProxy proxy
                ? proxy.getHibernateLazyInitializer().getPersistentClass().hashCode()
                : getClass().hashCode();
    }
}
```

**`src/main/java/com/example/blog/Article.java`:**

```java
package com.example.blog;

import jakarta.persistence.CascadeType;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.JoinTable;
import jakarta.persistence.ManyToMany;
import jakarta.persistence.Table;

import java.util.Collections;
import java.util.HashSet;
import java.util.Objects;
import java.util.Set;

@Entity
@Table(name = "articles")
public class Article {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 200)
    private String title;

    @ManyToMany(
        fetch = FetchType.LAZY,
        cascade = {CascadeType.PERSIST, CascadeType.MERGE}
    )
    @JoinTable(
        name = "article_tags",
        joinColumns = @JoinColumn(name = "article_id"),
        inverseJoinColumns = @JoinColumn(name = "tag_id")
    )
    private Set<Tag> tags = new HashSet<>();

    protected Article() {
    }

    public Article(String title) {
        this.title = Objects.requireNonNull(title, "title must not be null").trim();
    }

    public void addTag(Tag tag) {
        tags.add(Objects.requireNonNull(tag, "tag must not be null"));
    }

    public boolean removeTag(Tag tag) {
        return tags.remove(Objects.requireNonNull(tag, "tag must not be null"));
    }

    public Long getId() {
        return id;
    }

    public String getTitle() {
        return title;
    }

    public Set<Tag> getTags() {
        return Collections.unmodifiableSet(tags);
    }
}
```

**`src/main/java/com/example/blog/ArticleRepository.java`:**

```java
package com.example.blog;

import org.springframework.data.jpa.repository.EntityGraph;
import org.springframework.data.jpa.repository.JpaRepository;

import java.util.Optional;

public interface ArticleRepository extends JpaRepository<Article, Long> {

    @EntityGraph(attributePaths = "tags")
    Optional<Article> findWithTagsById(Long id);
}
```

### 7.2. Kiểm thử `Set` và `equals()`/`hashCode()` qua `flush()` + `clear()`

**`src/test/java/com/example/blog/ArticleTagSetMappingTest.java`:**

```java
package com.example.blog;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.boot.test.autoconfigure.orm.jpa.TestEntityManager;

import static org.assertj.core.api.Assertions.assertThat;

@DataJpaTest
class ArticleTagSetMappingTest {

    @Autowired
    private ArticleRepository articleRepository;

    @Autowired
    private TestEntityManager entityManager;

    @Test
    void transientTagsStayDistinctInSetAndRemainAccessibleAfterPersist() {
        Article article = new Article("Chọn List, Set và Map trong JPA");
        Tag spring = new Tag("spring-data-jpa");
        Tag hibernate = new Tag("hibernate");

        // Cả hai Tag đều đang transient (id == null) nhưng vẫn được giữ đủ trong Set
        article.addTag(spring);
        article.addTag(hibernate);
        assertThat(article.getTags()).hasSize(2);

        articleRepository.save(article);
        entityManager.flush();

        // Sau flush, ID đã được DB gán; contains() và remove() vẫn phải hoạt động đúng
        assertThat(spring.getId()).isNotNull();
        assertThat(article.getTags()).contains(spring, hibernate);

        assertThat(article.removeTag(spring)).isTrue();
        entityManager.flush();
        entityManager.clear();

        Article reloaded = articleRepository.findWithTagsById(article.getId())
                .orElseThrow();
        assertThat(reloaded.getTags())
                .extracting(Tag::getName)
                .containsExactly("hibernate");
    }
}
```

Lưu ý: ở đây `Tag` dùng `cascade = {PERSIST, MERGE}` chỉ để minh họa lưu gọn tag mới trong test; trong hệ thống có tag dùng chung được tạo trước, thường tra cứu hoặc tạo `Tag` qua `TagRepository` riêng để tránh trùng tên `unique` và tuyệt đối không gắn `CascadeType.REMOVE`.

## 8. Quy tắc chọn nhanh theo tình huống thực tế

1. **`@OneToMany(mappedBy = ...)` không yêu cầu vị trí do người dùng tự sắp đặt:**
   Dùng `List` (kèm `@OrderBy` nếu cần thứ tự đọc) hoặc `Set` (nếu cần ngữ nghĩa không trùng ở Java và đã cài `equals`/`hashCode` chuẩn).
2. **`@OneToMany` / `@ManyToMany` / `@ElementCollection` cần lưu thứ tự kéo thả do người dùng định nghĩa:**
   Dùng `List` kèm `@OrderColumn`, chấp nhận chi phí `UPDATE` vị trí khi thay đổi giữa danh sách.
3. **`@ManyToMany` (bảng nối thuần hai khóa ngoại):**
   Luôn ưu tiên `Set` (và khóa chính ghép `(a_id, b_id)` ở DB) để tránh Hibernate xóa sạch rồi chèn lại toàn bộ bảng nối khi xóa một liên kết.
4. **Cần tra cứu nhanh theo khóa nghiệp vụ duy nhất trong phạm vi cha (cấu hình, từ điển, bản dịch, mã môn học):**
   Dùng `Map<K, V>` khi số lượng phần tử thuộc cha ở mức vừa phải và khóa `K` ổn định, có `UNIQUE` constraint ở DB.
5. **Collection có thể phình lên hàng nghìn/hàng triệu phần tử:**
   Không tải cả `List`/`Set`/`Map` vào entity chỉ để thêm, đếm hoặc tìm 1 phần tử; giữ quan hệ `@ManyToOne` ở phía con (hoặc association entity) và dùng truy vấn repository có phân trang/lọc trực tiếp.

## 9. Lỗi thường gặp và checklist kiểm tra

| Hiện tượng | Nguyên nhân gốc rễ | Cách xử lý |
| --- | --- | --- |
| Gỡ 1 tag trong `@ManyToMany` phát sinh `DELETE` toàn bộ bảng nối rồi `INSERT` lại | Dùng `List` (Bag) không có `@OrderColumn` | Đổi sang `Set` kèm `equals`/`hashCode` chuẩn và PK ghép ở DB |
| `MultipleBagFetchException` lúc khởi động hoặc chạy query | `JOIN FETCH` từ 2 `List` (Bag) trở lên trong cùng query | Tách thành 2 query tuần tự trong cùng `@Transactional` hoặc dùng `@BatchSize` |
| Hai entity mới (`id == null`) thêm vào `Set` bị mất một | `equals()` quên kiểm tra `id != null` | Thêm `getId() != null && Objects.equals(getId(), other.getId())` |
| Entity biến mất khỏi `HashSet` sau `persist()`/`flush()` | `hashCode()` tính theo `@Id` tự sinh thay đổi sau insert | Dùng constant `hashCode()` theo effective class hoặc business key bất biến |
| `equals()` giữa entity đã load và proxy `LAZY` trả `false` | Dùng `getClass() != o.getClass()` hoặc đọc trực tiếp `other.id` | Dùng effective class của `HibernateProxy` và gọi `getId()` |
| Đổi tên enum/thuộc tính làm `@MapKey` khiến `.get(key)` không thấy | Key trong `Map` đang nạp ở RAM không tự di chuyển sang key mới | Giữ key bất biến hoặc gỡ entry cũ và put lại với key mới trong transaction |

**Checklist trước khi chốt kiểu collection:**

- [ ] Quan hệ có thực sự cần giữ trùng lặp hay chỉ là tập hợp duy nhất?
- [ ] Nếu dùng `@ManyToMany`, đã ưu tiên `Set` và định nghĩa `PRIMARY KEY`/`UNIQUE` trên bảng nối chưa?
- [ ] Nếu dùng `Set`, `equals()` và `hashCode()` đã an toàn với `id == null`, sau `flush()` và với `HibernateProxy` chưa?
- [ ] Nếu dùng `List`, có `JOIN FETCH` nhiều bag cùng lúc gây `MultipleBagFetchException` không?
- [ ] Nếu cần thứ tự, đã phân biệt rõ sắp theo thuộc tính (`@OrderBy`) với lưu vị trí người dùng (`@OrderColumn`) chưa?
- [ ] Với collection lớn, đã tránh tải toàn bộ `List`/`Set`/`Map` cho thao tác đếm, tìm kiếm đơn lẻ hoặc phân trang chưa?
