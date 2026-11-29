# Lựa chọn XML hoặc annotation theo độ phức tạp truy vấn

MyBatis cho phép khai báo SQL trong Mapper XML hoặc trên phương thức Java bằng annotation. Cả hai cách đều đi qua hệ thống statement, tham số, ánh xạ kết quả và executor của MyBatis. Lựa chọn nơi đặt SQL chủ yếu ảnh hưởng khả năng đọc, bảo trì và kiểm thử; nó không tự làm câu truy vấn chạy nhanh hơn.

Một câu tìm theo khóa chính thường dễ đọc ngay trên interface. Một truy vấn tìm kiếm có nhiều điều kiện động, nhiều phép JOIN và cấu trúc kết quả lồng nhau thường cần không gian riêng để người đọc thấy rõ toàn bộ hợp đồng. Mục tiêu là chọn cách thể hiện phù hợp với độ phức tạp thực tế, thay vì buộc mọi statement trong dự án theo một hình thức duy nhất.

## 1. Đánh giá ba loại độ phức tạp

Đừng chỉ đếm số dòng SQL. Một câu dài nhưng cố định có thể dễ hiểu hơn một câu ngắn có nhiều nhánh và quy tắc ẩn.

| Loại độ phức tạp | Câu hỏi cần đặt ra | Dấu hiệu cần chú ý |
| --- | --- | --- |
| Cấu trúc SQL | Câu truy vấn có bao nhiêu phần liên quan với nhau? | Nhiều JOIN, CTE, truy vấn con, biểu thức tính toán |
| Biến thể SQL | Những điều kiện nào làm hình dạng SQL thay đổi? | Nhiều `if`, `choose`, `foreach`, điều kiện phụ thuộc nhau |
| Ánh xạ kết quả | ResultSet được chuyển thành cấu trúc Java nào? | Constructor, association, collection, prefix và TypeHandler |

Ngoài ra còn có độ phức tạp tổ chức: ai thường sửa SQL, công cụ review nào được dùng, quy ước hiện tại của module là gì, và các mảnh SQL có cần tái sử dụng không.

Ví dụ một SELECT mười dòng chỉ đọc năm cột theo ID có thể vẫn phù hợp với annotation. Một UPDATE sáu dòng nhưng có mười trường tùy chọn, hai quy tắc version và ý nghĩa đặc biệt của `null` có thể cần XML hoặc một cơ chế sinh SQL có cấu trúc rõ hơn.

## 2. Annotation phù hợp khi SQL và hợp đồng đều gọn

Ví dụ Java 17:

```java
public interface AccountLookupMapper {
    @Select("""
        SELECT id, email
        FROM app_account
        WHERE id = #{id}
        """)
    AccountRow findById(@Param("id") Long id);
}
```

Giả sử `AccountRow` là JavaBean có thuộc tính `id`, `email` cùng getter và setter phù hợp. SQL ngắn, cột trùng tên thuộc tính, và phương thức thể hiện ngay mục đích đọc dữ liệu.

Annotation thường thuận tiện khi:

- SQL cố định và không có nhiều nhánh động.
- Quy tắc ánh xạ phẳng, đơn giản.
- Người đọc muốn xem chữ ký phương thức và SQL cùng một chỗ.
- Statement không cần dùng nhiều fragment chung.
- Thay đổi thường chỉ tác động một phương thức độc lập.

Các thao tác INSERT, UPDATE hoặc DELETE đơn giản cũng có thể giữ trên interface. Tuy nhiên, câu SQL ngắn vẫn phải có điều kiện đúng, bind đúng tham số và được đặt trong giao dịch phù hợp. Annotation không tự thêm điều kiện `WHERE`, optimistic locking hoặc commit.

### Text block cải thiện cách viết, không xóa độ phức tạp

Java text block giúp câu SQL nhiều dòng dễ đọc hơn các chuỗi nối bằng dấu `+`. Nó không làm một cây điều kiện động lớn trở nên đơn giản.

Nếu reviewer phải liên tục phân biệt cú pháp Java, cú pháp XML trong `<script>`, biểu thức OGNL và SQL, chi phí đọc có thể đã cao hơn lợi ích của việc giữ mọi thứ trong interface.

## 3. Annotation vẫn hỗ trợ SQL động

Không nên chọn XML dựa trên giả định annotation chỉ chứa được SQL tĩnh. Với language driver XML mặc định, có thể dùng `<script>`:

```java
@Select("""
    <script>
    SELECT id, email
    FROM app_account
    <where>
        <if test="email != null">
            email = #{email}
        </if>
    </where>
    ORDER BY id
    </script>
    """)
List<AccountRow> search(@Param("email") String email);
```

Ví dụ này có cùng loại phần tử SQL động mà ta thường thấy trong XML. Sự khác biệt nằm ở nơi chứa và cách trình bày.

Khi số nhánh tăng lên, hãy xem liệu người đọc còn dễ trả lời các câu hỏi sau không:

1. Không có điều kiện đầu vào thì SQL cuối cùng là gì?
2. Có tổ hợp nào tạo ra câu SQL không hợp lệ không?
3. Danh sách rỗng có làm mất điều kiện hoặc tạo `IN ()` không?
4. Cùng một nhánh có đang được sao chép ở nhiều phương thức không?
5. Có dễ kiểm tra phạm vi tác động của câu UPDATE hoặc DELETE không?

Chỉ chuyển từ chuỗi annotation sang XML không tự giải quyết các vấn đề logic đó, nhưng có thể tạo một cách thể hiện dễ kiểm tra hơn.

## 4. XML phù hợp khi cần nhìn rõ cấu trúc và tái sử dụng

Mapper XML thường thuận tiện cho:

| Nhu cầu | Cơ chế hoặc lợi ích trong XML |
| --- | --- |
| SQL động nhiều nhánh | `if`, `choose`, `where`, `set`, `trim`, `foreach` được trình bày thành cấu trúc riêng |
| Dùng chung danh sách cột hoặc đoạn SQL | `sql` và `include` |
| Ánh xạ kết quả phức tạp | `resultMap`, constructor, association, collection và các thuộc tính liên quan |
| Mở rộng một result map | `extends` |
| Kiểm soát auto-mapping tại map | `autoMapping` trên `resultMap` |
| SQL dài cần review riêng | SQL và metadata được tách khỏi chữ ký Java |

XML cũng có chi phí riêng: thêm tài nguyên phải đóng gói, tên statement phải khớp phương thức, refactor Java không tự bảo đảm mọi namespace và property trong XML được sửa đúng, và nhiều lỗi chỉ xuất hiện khi MyBatis phân tích hoặc thực thi mapping.

Vì vậy, chuyển mọi SELECT một dòng sang XML chưa chắc giúp module dễ đọc hơn. Lợi ích phải đến từ cấu trúc cần biểu đạt, không chỉ từ việc thay đuôi file.

## 5. Ví dụ kết hợp: đọc đơn giản bằng annotation, tìm kiếm bằng XML

Một Mapper interface có thể chứa cả phương thức dùng annotation và phương thức có statement trong XML. Không cần tách thành hai mapper chỉ vì nơi đặt SQL khác nhau.

Ví dụ sau sử dụng bảng `app_account` có các cột `id`, `email`, `display_name`, `status`, `created_at`. Phân trang sử dụng cú pháp `LIMIT ... OFFSET ...` như PostgreSQL; cần đổi cú pháp nếu hệ quản trị mục tiêu yêu cầu khác.

### 5.1. Đối tượng kết quả

```java
package com.example.account;

public class AccountSummary {
    private Long id;
    private String email;
    private String displayName;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }
}
```

### 5.2. Interface Mapper

```java
package com.example.account;

import java.util.List;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.ResultMap;
import org.apache.ibatis.annotations.Select;

public interface AccountSearchMapper {

    @Select("""
        SELECT id, email, display_name
        FROM app_account
        WHERE id = #{id}
        """)
    @ResultMap("summaryMap")
    AccountSummary findById(@Param("id") Long id);

    List<AccountSummary> search(
            @Param("status") String status,
            @Param("namePattern") String namePattern,
            @Param("sort") String sort,
            @Param("limit") int limit,
            @Param("offset") long offset);
}
```

`findById` chứa SQL trên annotation và tham chiếu result map trong XML. `search` chỉ khai báo chữ ký; statement nằm trong XML với ID bằng tên phương thức.

### 5.3. Mapper XML

Tài nguyên có namespace khớp interface:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
        "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.example.account.AccountSearchMapper">

    <resultMap id="summaryMap"
               type="com.example.account.AccountSummary"
               autoMapping="false">
        <id column="id" property="id"/>
        <result column="email" property="email"/>
        <result column="display_name" property="displayName"/>
    </resultMap>

    <sql id="summaryColumns">
        id, email, display_name
    </sql>

    <select id="search" resultMap="summaryMap">
        SELECT <include refid="summaryColumns"/>
        FROM app_account
        <where>
            <if test="status != null">
                AND status = #{status}
            </if>
            <if test="namePattern != null">
                AND display_name LIKE #{namePattern}
            </if>
        </where>
        ORDER BY
        <choose>
            <when test="sort == 'NAME'">
                display_name ASC, id ASC
            </when>
            <otherwise>
                created_at DESC, id DESC
            </otherwise>
        </choose>
        LIMIT #{limit} OFFSET #{offset}
    </select>

</mapper>
```

Các quyết định được thể hiện rõ:

- `<where>` thêm `WHERE` khi có điều kiện và loại `AND` đứng đầu khi cần.
- Khi cả hai bộ lọc đều vắng mặt, truy vấn trả trang dữ liệu không lọc; đây phải là hành vi đã được chấp nhận của API.
- Giá trị dữ liệu được bind bằng `#{...}`.
- Thứ tự sắp xếp chọn từ các đoạn SQL cố định bằng `<choose>`, không chèn tên cột do người dùng nhập qua `${sort}`.
- Khóa `id` làm tiêu chí phụ để thứ tự phân trang ổn định khi tên hoặc thời điểm tạo bằng nhau.
- `summaryMap` được dùng cho cả statement annotation và statement XML.

Service cần kiểm tra `limit` nằm trong khoảng cho phép, `offset` không âm và `sort` thuộc tập giá trị API hỗ trợ. Có thể chuẩn hóa chuỗi rỗng thành không có bộ lọc theo hợp đồng của ứng dụng.

`namePattern` ở đây là mẫu LIKE đã được chuẩn bị, chẳng hạn `%An%`. Nếu API muốn tìm một chuỗi nguyên văn, cần xử lý ký tự wildcard `%`, `_` và quy tắc escape theo dialect. Bind tham số bảo vệ ranh giới dữ liệu với cú pháp SQL, nhưng không tự thay đổi ý nghĩa wildcard của LIKE.

### 5.4. Đóng gói XML đúng cách

Có thể đặt XML ở đường dẫn classpath tương ứng:

```text
com/example/account/AccountSearchMapper.xml
```

MyBatis có cơ chế tìm tài nguyên XML tương ứng khi đăng ký mapper. Dự án cũng có thể tải mapper resource qua cấu hình hoặc `mapper-locations` trong tích hợp Spring Boot.

Điều phải xác nhận là file nằm trong sản phẩm build và được đúng `SqlSessionFactory` tải. Trong ví dụ này, ngay cả `findById` có SQL trên annotation vẫn phụ thuộc XML vì nó tham chiếu `summaryMap` ở đó.

Không suy ra rằng có một file XML trong thư mục source nghĩa là nó chắc chắn có mặt lúc chạy.

## 6. Hình dạng kết quả có thể quyết định lựa chọn mạnh hơn SQL

Một câu JOIN chỉ mười dòng nhưng trả một cha cùng nhiều con cần xử lý định danh, hàng con rỗng, alias trùng nhau và khử trùng theo cấu trúc nested mapping.

Ngược lại, một câu CTE dài nhưng chỉ trả ba cột phẳng có thể không cần result map phức tạp. Vì vậy, SQL dài và mapping phức tạp là hai trục độc lập.

| Hình dạng kết quả | Hướng tổ chức nên cân nhắc |
| --- | --- |
| Object phẳng, tên cột rõ | Annotation hoặc XML đều gọn; ưu tiên quy ước module |
| Nhiều SELECT dùng cùng phép đổi tên cột | Map có tên qua `@Results` và `@ResultMap`, hoặc result map XML |
| Constructor và đối tượng con bất biến | Chọn cách thể hiện giúp kiểm tra đủ argument và thời điểm tạo object |
| Cha-con qua JOIN | Result map có alias, khóa định danh và prefix rõ; XML thường dễ trình bày |
| Aggregate có nhiều collection | Xem xét cả chiến lược truy vấn, không chỉ nơi chứa SQL |

Không chọn một map phức tạp dùng chung cho mọi phương thức chỉ để giảm số dòng khai báo. Nếu map chi tiết chứa nested select, việc dùng nó cho danh sách có thể kéo theo N+1. Tách projection phẳng và projection chi tiết có thể giúp hành vi rõ hơn.

Với collection bất biến, việc chuyển mapping sang XML không tự giải quyết thời điểm collection được hoàn tất. Có thể cần projection phẳng rồi lắp ghép aggregate sau khi đọc đủ dữ liệu, tùy phiên bản và chiến lược MyBatis đang dùng.

## 7. XML và annotation không tạo ra chênh lệch hiệu năng tự động

Nếu hai cách khai báo tạo cùng SQL, tham số, result map và options, không có cơ sở để mặc định một cách sẽ làm cơ sở dữ liệu xử lý nhanh hơn cách kia.

Những yếu tố ảnh hưởng hiệu năng cần kiểm tra là:

- SQL cuối cùng và execution plan.
- Index, thống kê và số hàng được đọc.
- Số lần truy cập cơ sở dữ liệu, đặc biệt nested select.
- Dung lượng dữ liệu lặp do JOIN nhiều collection.
- Cách phân trang và giới hạn kết quả.
- Fetch size, executor, batch và vòng đời session.
- Cache và ranh giới giao dịch.

Một thay đổi từ annotation sang XML có thể làm hiệu năng khác đi nếu nó vô tình thay options hoặc SQL, nhưng đó là thay đổi của cấu hình thực thi, không phải ưu thế vốn có của đuôi file.

Ví dụ bỏ `@Options(useGeneratedKeys = true, ...)` khi chuyển INSERT sang XML có thể làm mất việc gán ID. Quên chính sách cache hoặc timeout cũng làm hành vi khác trước dù câu SQL trông giống nhau.

## 8. Chuyển một statement từ annotation sang XML

Có thể chuyển từng statement thay vì đổi toàn bộ mapper trong một lần.

### Bước 1: Ghi nhận hợp đồng hiện tại

Xác định:

- Namespace và tên phương thức.
- Tên tham số từ `@Param`.
- Cột và alias được trả về.
- Kiểu kết quả, result map hoặc constructor mapping.
- Options: timeout, fetch size, cache, statement type, generated keys.
- Hành vi khi đầu vào rỗng, không có hàng hoặc có nhiều hàng.

Đây là danh sách các đặc tính cần giữ trong chuyển đổi, không phải chỉ sao chép chuỗi SQL.

### Bước 2: Tạo statement XML cùng ID phương thức

Ví dụ phương thức `findById` có thể được chuyển thành:

```xml
<select id="findById" resultMap="summaryMap">
    SELECT id, email, display_name
    FROM app_account
    WHERE id = #{id}
</select>
```

Interface sau chuyển đổi chỉ còn:

```java
AccountSummary findById(@Param("id") Long id);
```

### Bước 3: Xóa định nghĩa SQL cũ trên annotation

Không để `@Select` cho `findById` đồng thời với `<select id="findById">` trong cùng namespace. Cả hai cùng muốn đăng ký một mapped statement; không có hợp đồng đáng tin cậy rằng một bản sẽ tự ghi đè bản kia theo ý người viết.

Tương tự, không khai báo cùng ID result map ở cả `@Results` và XML. Chọn một nơi sở hữu định nghĩa, nơi còn lại tham chiếu khi cần.

### Bước 4: Chuyển metadata thực thi tương ứng

Ví dụ INSERT trước đây có generated keys thì XML cần các thuộc tính phù hợp:

```xml
<insert id="insert"
        useGeneratedKeys="true"
        keyProperty="account.id"
        keyColumn="id">
    INSERT INTO app_account (email, display_name)
    VALUES (#{account.email}, #{account.displayName})
</insert>
```

Chữ ký tương ứng phải giữ tên tham số:

```java
int insert(@Param("account") NewAccountCommand account);
```

`NewAccountCommand` cần có thuộc tính `id` ghi được cùng các getter cho dữ liệu đầu vào. Ví dụ minh họa việc giữ đường dẫn tham số và generated keys; schema phải có chiến lược sinh khóa tương thích với driver.

### Bước 5: Kiểm thử hành vi và sản phẩm đóng gói

Khởi tạo MyBatis với tài nguyên thật, gọi statement, so sánh dữ liệu trả về hoặc số hàng tác động và kiểm tra options quan trọng. Chạy cấu hình gần với ứng dụng build để phát hiện tài nguyên XML bị thiếu.

Nếu SQL hoặc mapping có thay đổi chức năng trong cùng lần chuyển đổi, cần kiểm thử cả hành vi mới và hành vi trước đây được yêu cầu giữ lại.

## 9. Cẩn thận với tên, overload và công cụ refactor

Mapped statement thường được định danh bằng:

```text
<tên đầy đủ interface>.<tên phương thức>
```

Ví dụ:

```text
com.example.account.AccountSearchMapper.search
```

ID không được phân biệt bằng toàn bộ danh sách kiểu tham số như overload Java. Vì vậy, không thiết kế nhiều phương thức Mapper cùng tên với các bộ tham số khác nhau rồi kỳ vọng XML chứa các statement overload riêng biệt. Dùng các tên thể hiện mục đích như `findById`, `findByEmail`, `searchByCriteria`.

Khi đổi package hoặc tên interface, kiểm tra namespace XML. Khi đổi tên phương thức, kiểm tra ID statement. Khi đổi getter hoặc tên `@Param`, kiểm tra các placeholder và biểu thức OGNL.

Annotation nằm trong Java không có nghĩa mọi chuỗi SQL và tên thuộc tính đều được trình biên dịch kiểm tra. Ngược lại, IDE hỗ trợ XML tốt có thể hỗ trợ điều hướng và kiểm tra một số quan hệ. Độ an toàn của refactor phụ thuộc cả công cụ lẫn kiểm thử tích hợp.

## 10. Khi nào cân nhắc SQL provider?

Ngoài SQL trực tiếp trên annotation và XML, MyBatis còn có các annotation provider như `@SelectProvider` hoặc `@UpdateProvider`. Chúng cho phép một lớp Java cung cấp SQL.

Provider có thể phù hợp khi việc sinh SQL cần cấu trúc Java hoặc một cơ chế builder được tổ chức tốt. Tuy nhiên, nó không nên trở thành nơi ghép chuỗi tùy ý chứa giá trị người dùng. Các giá trị dữ liệu vẫn cần được biểu diễn bằng tham số bind phù hợp.

Đặt logic trong provider cũng tạo một nơi cần kiểm thử: SQL sinh ra theo từng tổ hợp đầu vào, tên tham số và khả năng tương thích dialect. Không chuyển sang provider chỉ để giấu một chuỗi annotation dài khỏi interface mà không làm cấu trúc dễ hiểu hơn.

Một module có thể dùng cả ba hình thức, nhưng nên có lý do nhất quán cho từng nhóm statement. Quy ước đơn giản như “CRUD cố định dùng annotation; tìm kiếm động và mapping lồng nhau dùng XML” thường dễ hiểu hơn một tập lựa chọn ngẫu nhiên.

## 11. Kiểm thử phù hợp với quyết định tổ chức SQL

| Trường hợp | Điều cần xác nhận |
| --- | --- |
| SQL annotation đơn giản | Placeholder, kiểu tham số và kết quả đúng |
| SQL XML | Namespace, statement ID và tài nguyên được tải |
| SQL động | Không lọc, từng bộ lọc và các tổ hợp quan trọng tạo đúng SQL |
| Danh sách tham số | Một phần tử, nhiều phần tử và đầu vào rỗng có hành vi xác định |
| Sắp xếp động | Chỉ dùng các đoạn SQL được cho phép, thứ tự có khóa phụ ổn định |
| Ánh xạ lồng nhau | Cha nhiều con, cha không có con và alias không mơ hồ |
| Chuyển hình thức khai báo | Options, generated keys và chính sách cache được giữ đúng |
| Giao dịch | Lỗi ở thao tác sau không để dữ liệu lưu một phần ngoài hợp đồng |

Mock mapper hữu ích khi kiểm tra phản ứng của service, nhưng không xác nhận annotation hoặc XML được MyBatis đọc đúng. Các ranh giới SQL thực tế cần kiểm thử tích hợp bằng mapper thật.

Đối với một truy vấn động nhiều nhánh, không nhất thiết kiểm tra mọi tổ hợp theo cách lặp lại cơ học. Chọn các tổ hợp có khả năng thay đổi cấu trúc SQL hoặc gây lỗi, chẳng hạn không có nhánh nào, nhiều nhánh cùng bật, list rỗng và trường hợp điều kiện phụ thuộc nhau.

## 12. Ma trận lựa chọn thực tế

| Tình huống | Hướng khởi đầu hợp lý | Tín hiệu cần xem lại |
| --- | --- | --- |
| Tìm một hàng theo khóa, kết quả phẳng | Annotation | Thêm nhiều biến thể, mapping đặc biệt hoặc dùng chung SQL |
| INSERT/UPDATE/DELETE cố định | Annotation | Patch nhiều trường, khóa phức tạp hoặc nhiều dialect |
| SQL dài nhưng ít động | Chọn cách dễ review theo quy ước module | Chuỗi khó điều hướng hoặc phải lặp fragment |
| Tìm kiếm nhiều điều kiện động | XML | Logic sinh SQL phù hợp hơn với một builder có cấu trúc |
| Result map nhiều association hoặc collection | XML | Truy vấn đang tạo quá nhiều hàng hoặc N+1, cần đổi chiến lược đọc |
| Nhiều SELECT chung một mapping | Map có tên, có thể dùng từ cả annotation và XML | Các SELECT bắt đầu trả hình dạng hoặc miền giá trị khác nhau |
| Nhiều đoạn SQL cần tái sử dụng | XML fragment hoặc provider thích hợp | Fragment quá tổng quát, khó biết SQL cuối cùng |

Quyết định tốt giúp người sửa dễ xác định SQL cuối cùng, tham số nào được bind, object nào được trả về và truy vấn nào thực sự được gửi tới cơ sở dữ liệu. Khi truy vấn phát triển, có thể đổi nơi khai báo từng statement mà vẫn giữ Mapper interface và hợp đồng nghiệp vụ ổn định.