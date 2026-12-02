# Đặt giới hạn và chuẩn hóa tham số trước khi gọi Mapper

## Mục tiêu bài học

Một câu SQL dùng `#{...}` đúng cách vẫn có thể nhận danh sách hàng trăm nghìn ID, kích thước trang quá lớn hoặc bộ lọc có ý nghĩa không rõ ràng. Bind tham số giúp giữ giá trị ở vai trò dữ liệu; nó không thay thế kiểm tra quyền, giới hạn tài nguyên hoặc quyết định nghiệp vụ.

Bài thuộc chương **Tham số** của module **MYBATIS**. Mục tiêu là chuẩn bị đầu vào có giới hạn và ý nghĩa nhất quán trước khi chuyển sang Mapper, để việc chủ động viết SQL, ánh xạ tham số/kết quả, giao dịch, cache, batch và tích hợp Spring Boot có nền tảng rõ ràng.

Sau bài học, bạn có thể:

- Phân biệt kiểm tra hợp lệ, chuẩn hóa, cấp giá trị mặc định và phân quyền.
- Đặt giới hạn cho phân trang, chuỗi, collection và khoảng giá trị.
- Tạo một đối tượng tham số ổn định thay vì chuyển thẳng request vào Mapper.
- Tránh dùng chuẩn hóa để âm thầm thay đổi dữ liệu hoặc phạm vi truy vấn.
- Phối hợp kiểm tra phía Java với SQL động, binding và ràng buộc cơ sở dữ liệu.
- Kiểm thử cả nhánh bị từ chối lẫn kết quả SQL và dữ liệu sau chuẩn hóa.

## 1. Mapper nên nhận một yêu cầu đã được giải nghĩa

Một request thường chứa giá trị thô:

```text
keyword = "  An  "
page = null
pageSize = 20
ids = [19, 11, 19]
sort = "newest"
```

Ứng dụng cần quyết định trước:

- Khoảng trắng đầu/cuối của từ khóa có ý nghĩa không?
- Thiếu page có nghĩa trang đầu hay lỗi?
- ID trùng có cần giữ lại không?
- Danh sách ID rỗng có nghĩa không chọn gì hay bỏ bộ lọc?
- Sort là lựa chọn có tên hay một đoạn SQL tùy ý?
- Tenant lấy từ request hay từ ngữ cảnh truy cập đã xác thực?

Nếu chuyển thẳng request vào XML, các thẻ `if`, `choose` và `foreach` dễ trở thành nơi chứa những quyết định rải rác, khó kiểm thử.

```mermaid
flowchart TD
    A[Request hoặc dữ liệu thô] --> B[Kiểm tra kích thước và hình dạng]
    B --> C[Chuẩn hóa theo hợp đồng]
    C --> D[Kiểm tra miền giá trị và giới hạn]
    X[Ngữ cảnh quyền đã xác thực] --> E[Đối tượng tham số truy vấn]
    D --> E
    E --> F[Mapper với tên tham số rõ ràng]
    F --> G[SQL động và bind JDBC]
    G --> H[Ràng buộc và thực thi tại cơ sở dữ liệu]
```

Thứ tự cụ thể có thể thay đổi theo loại dữ liệu. Điểm quan trọng là không làm một bước xử lý tốn kém trên đầu vào không giới hạn rồi mới kiểm tra kích thước ở cuối.

## 2. Bốn trách nhiệm cần tách rõ

| Trách nhiệm | Ví dụ | Câu hỏi được trả lời |
|---|---|---|
| Kiểm tra hợp lệ | ID phải dương, pageSize trong phạm vi | Giá trị có được phép sử dụng không? |
| Chuẩn hóa | Bỏ khoảng trắng đầu/cuối của từ khóa theo chính sách | Hai biểu diễn được xem là tương đương có được đưa về một dạng không? |
| Giá trị mặc định | Thiếu page thì dùng 0 | Khi không cung cấp, ứng dụng chọn giá trị nào? |
| Phân quyền/phạm vi | Tenant lấy từ ngữ cảnh đã xác thực | Người gọi được đọc hoặc sửa dữ liệu nào? |

`@Param` không làm bất kỳ bước nào trong bảng một cách tự động. Nó đặt tên tham số cho MyBatis.

Tương tự, `parameterType`, `javaType`, `jdbcType` và `TypeHandler` giúp xác định cách truy cập hoặc chuyển đổi kiểu. Chúng không mặc nhiên kiểm tra giới hạn số phần tử, quyền tenant hay tính hợp lệ của chuyển trạng thái nghiệp vụ.

## 3. Viết hợp đồng giới hạn trước khi viết mã

Ví dụ màn hình tìm khách hàng có các quy tắc sau:

| Tham số | Hợp đồng minh họa |
|---|---|
| Tenant | Bắt buộc, lấy từ ngữ cảnh đã được kiểm tra quyền |
| Từ khóa | Null hoặc chỉ khoảng trắng thì không lọc; nếu có nội dung thì dài 2..80 code point |
| Đầu vào từ khóa thô | Không quá 256 đơn vị UTF-16 trước khi chuẩn hóa |
| Danh sách ID | Null là không dùng bộ lọc; rỗng là không chọn dòng nào |
| Kích thước danh sách ID thô | Không quá 200 phần tử trước khi loại trùng |
| Phần tử ID | Không null, phải dương; được loại trùng theo hợp đồng tìm kiếm |
| Page | Bắt đầu từ 0; mặc định 0; tối đa 10.000 |
| Page size | Mặc định 20; từ 1 đến 100 |
| Offset | Tính bằng kiểu long, tối đa 100.000 |
| Sort | Chỉ nhận `newest` hoặc `id`; mặc định `newest` |

Các con số này chỉ là ví dụ để minh họa một hợp đồng cụ thể. Giới hạn thực tế phải dựa trên chức năng, dữ liệu, driver, hệ quản trị và khả năng vận hành.

Không đặt một giới hạn lớn chỉ vì API Java dùng được kiểu số đó. `pageSize` có kiểu `int` không có nghĩa truy vấn được phép lấy hàng tỷ dòng.

### Từ chối hay điều chỉnh về biên?

Với `pageSize = 500`, có thể thiết kế API giới hạn về 100 hoặc trả lỗi. Cần chọn một chính sách và thông báo rõ.

Trong bài, giá trị vượt giới hạn bị từ chối. Ứng dụng không âm thầm đổi 500 thành 100, tránh khiến bên gọi tưởng đã nhận đủ dữ liệu theo kích thước yêu cầu.

Nếu sản phẩm chủ động chọn điều chỉnh về biên, phản hồi nên cho biết kích thước thực tế và hợp đồng phân trang phải nhất quán.

## 4. Giới hạn phân trang trước khi tính offset

Mẫu có vấn đề:

```java
int offset = page * pageSize;
```

Phép nhân có thể tràn `int` trước khi bạn đưa kết quả vào biến kiểu lớn hơn:

```java
long offset = page * pageSize;
```

Dòng thứ hai vẫn nhân theo `int` nếu cả hai toán hạng là int.

Cách rõ ràng hơn:

```java
long offset = Math.multiplyExact((long) page, (long) pageSize);
```

Sau đó vẫn phải kiểm tra offset nằm trong phạm vi được phép. Không chỉ dựa vào việc phép nhân chưa tràn.

### Offset sâu vẫn có thể tốn chi phí

Ngay cả khi chỉ trả 20 dòng, truy vấn ở offset lớn có thể phải xử lý nhiều dữ liệu trước đó. Giới hạn offset là một phần kiểm soát tài nguyên, không chỉ một biện pháp tránh tràn số.

Với dữ liệu lớn, cân nhắc phân trang theo khóa tiếp nối có thứ tự ổn định. Token hoặc khóa tiếp nối cũng phải được kiểm tra, gắn với bộ lọc và phạm vi truy cập tương ứng.

`RowBounds` không mặc nhiên có nghĩa SQL đã được viết lại thành phân trang tối ưu tại cơ sở dữ liệu. Cần kiểm tra cơ chế phân trang thực tế của ứng dụng.

## 5. Chuẩn hóa chuỗi có giới hạn và có chính sách

### 5.1. Giới hạn thô trước, giới hạn nội dung sau

Một quy trình phù hợp cho từ khóa:

```text
Kiểm tra kích thước chuỗi thô
    → bỏ khoảng trắng đầu/cuối theo chính sách
    → xác định chuỗi rỗng có nghĩa gì
    → kiểm tra độ dài nội dung
    → tạo giá trị tìm kiếm
```

Giới hạn thô ngăn ứng dụng xử lý một chuỗi rất lớn chỉ để sau cùng còn một ký tự. Tuy nhiên, kiểm tra trong service không thay thế giới hạn kích thước request ở lớp tiếp nhận; dữ liệu có thể đã được tải vào bộ nhớ trước khi service được gọi.

### 5.2. Phân biệt độ dài Java, ký tự và byte

`String.length()` đo đơn vị UTF-16. Một ký tự ngoài BMP có thể dùng hai đơn vị. `codePointCount` đếm code point, nhưng cũng không đồng nghĩa số cụm ký tự mà người dùng nhìn thấy.

Giới hạn cột cơ sở dữ liệu có thể được diễn giải theo ký tự, byte hoặc quy tắc của kiểu dữ liệu cụ thể. Khi ghi vào một cột giới hạn độ dài, cần thống nhất quy tắc với hệ quản trị đích.

Ví dụ bài dùng giới hạn thô theo UTF-16 và giới hạn nội dung theo code point. Hai giới hạn được đặt tên riêng để tránh hiểu nhầm.

### 5.3. Không chuẩn hóa mọi chuỗi theo cùng một cách

- Từ khóa tìm kiếm có thể bỏ khoảng trắng đầu/cuối.
- Mã định danh có thể phân biệt chữ hoa/thường theo quy tắc nghiệp vụ.
- Email cần chính sách thống nhất giữa tìm kiếm, ghi và ràng buộc duy nhất.
- Mật khẩu, token hoặc chữ ký không nên tự bị trim hay đổi hoa/thường.
- Unicode normalization phải là quyết định có chủ đích, không phải thao tác mặc định cho mọi trường.

Nếu chọn đổi hoa/thường cho một khóa kỹ thuật, cần kiểm soát locale và quy tắc so sánh của cơ sở dữ liệu. Đổi thành chữ thường không tự bảo đảm mọi dạng Unicode trở nên tương đương.

## 6. LIKE: bind an toàn chưa đủ xác định nghĩa tìm kiếm

Giả sử sản phẩm yêu cầu tìm chuỗi con theo nghĩa đen. Người dùng nhập `%` không có nghĩa họ yêu cầu một wildcard khớp mọi chuỗi.

Có thể chọn ký tự escape `!`:

```java
String pattern = "%" + keyword
    .replace("!", "!!")
    .replace("%", "!%")
    .replace("_", "!_") + "%";
```

SQL PostgreSQL tương ứng:

```sql
email LIKE ? ESCAPE '!'
```

Thứ tự escape quan trọng: escape chính ký tự `!` trước khi thêm nó trước `%` và `_`.

Nếu đầu vào là `ab%cd`, pattern chứa wildcard do ứng dụng thêm ở hai đầu, còn dấu `%` bên trong được tìm như ký tự dữ liệu.

Đây là chuẩn hóa ngữ nghĩa tìm kiếm, khác với chống SQL injection. Vẫn bind pattern bằng `#{keywordPattern}`; không ghép nó trực tiếp vào chuỗi SQL.

Cú pháp escape và quy tắc so sánh cần được kiểm thử với hệ quản trị mục tiêu. Tìm `%...%` có thể tốn chi phí; giới hạn độ dài không tự làm truy vấn đó dùng chỉ mục hiệu quả.

## 7. Collection: giới hạn trước khi loại trùng hoặc chia nhóm

Với danh sách ID, nên quyết định:

1. Có cho phép null collection không?
2. Danh sách rỗng có nghĩa gì?
3. Kích thước thô tối đa là bao nhiêu?
4. Phần tử null, âm hoặc bằng 0 có hợp lệ không?
5. Có giữ phần tử trùng và thứ tự đầu vào không?

### Kiểm tra kích thước thô trước khi loại trùng

Một request gửi 500.000 lần cùng một ID không nên vượt qua giới hạn 200 chỉ vì cuối cùng Set còn một phần tử. Kích thước đầu vào thô vẫn tạo chi phí tiếp nhận và xử lý.

Sau giới hạn, có thể loại trùng bằng `LinkedHashSet` nếu nghiệp vụ chỉ cần tập ID và muốn duy trì thứ tự duyệt ổn định. Thứ tự đó không tự trở thành thứ tự kết quả SQL; cần `ORDER BY` hoặc bước xử lý riêng.

### Tạo một snapshot đầu vào

Một bản sao collection tránh việc bên gọi sửa danh sách sau bước kiểm tra nhưng trước hoặc trong lúc MyBatis dựng SQL. Với phần tử là đối tượng có thể thay đổi, bản sao nông chưa bảo đảm trạng thái của từng phần tử ổn định.

### Không dùng chia nhóm để bỏ qua mọi giới hạn

Chia một triệu ID thành các nhóm nhỏ chỉ xử lý giới hạn câu lệnh, không loại bỏ tổng chi phí. Cần giới hạn tổng request, số nhóm, thời gian xử lý và thiết kế giao dịch/phản hồi nếu chỉ hoàn tất một phần.

## 8. Sort và các phần cấu trúc SQL phải là lựa chọn được kiểm soát

Giá trị dữ liệu và định danh SQL có cơ chế khác nhau:

```xml
WHERE tenant_id = #{tenantId}
```

là bind giá trị. Trong khi:

```xml
ORDER BY ${sort}
```

chèn văn bản vào cú pháp SQL. Không chuyển trực tiếp chuỗi sort của request sang `${...}`.

Trong bài, Java chỉ tạo một trong hai khóa `NEWEST`, `ID_ASC`, rồi XML chọn các nhánh cố định:

```xml
<choose>
    <when test="q.sortKey == 'NEWEST'">
        ORDER BY created_at DESC, id DESC
    </when>
    <otherwise>
        ORDER BY id ASC
    </otherwise>
</choose>
```

Cách này giữ tên cột và hướng sắp xếp trong SQL do người phát triển kiểm soát. Cột ID tạo thứ tự phụ cho những bản ghi có cùng thời điểm; schema cần quy định ý nghĩa và khả năng null của `created_at`.

Nếu bổ sung một lựa chọn sort, phải cập nhật hợp đồng đầu vào, phép chuẩn hóa, nhánh SQL và kiểm thử tương ứng.

## 9. Ví dụ xuyên suốt: từ request tới đối tượng query

Ví dụ dùng Java 17 trở lên cho record đầu vào. Các lớp dưới đây thuộc package `example`; record chỉ giữ request thô, còn query đã chuẩn hóa là đối tượng riêng.

### 9.1. Request thô

```java
package example;

import java.util.List;

public record CustomerSearchRequest(
    String keyword,
    List<Long> ids,
    Integer page,
    Integer pageSize,
    String sort
) {}
```

Record không làm List bên trong bất biến và không tự kiểm tra hợp đồng. Không truyền thẳng record này vào Mapper chỉ vì các trường record không thể gán lại.

### 9.2. Đối tượng query đã chuẩn hóa

```java
package example;

import java.util.List;

public final class CustomerQuery {
    private final long tenantId;
    private final String keywordPattern;
    private final List<Long> ids;
    private final int limit;
    private final long offset;
    private final String sortKey;

    CustomerQuery(long tenantId, String keywordPattern, List<Long> ids,
                  int limit, long offset, String sortKey) {
        this.tenantId = tenantId;
        this.keywordPattern = keywordPattern;
        this.ids = ids;
        this.limit = limit;
        this.offset = offset;
        this.sortKey = sortKey;
    }

    public long getTenantId() { return tenantId; }
    public String getKeywordPattern() { return keywordPattern; }
    public List<Long> getIds() { return ids; }
    public int getLimit() { return limit; }
    public long getOffset() { return offset; }
    public String getSortKey() { return sortKey; }
}
```

Constructor có phạm vi package để tập trung việc tạo query vào lớp chuẩn hóa theo quy ước của ví dụ. Đây không phải cơ chế bảo mật tuyệt đối; các thành phần cùng package vẫn phải tôn trọng hợp đồng.

### 9.3. Bộ chuẩn hóa và kiểm tra

```java
package example;

import java.util.ArrayList;
import java.util.Collections;
import java.util.LinkedHashSet;
import java.util.List;

public final class CustomerQueryNormalizer {
    private static final int MAX_RAW_KEYWORD_UNITS = 256;
    private static final int MAX_KEYWORD_POINTS = 80;
    private static final int MAX_RAW_IDS = 200;
    private static final int MAX_PAGE = 10_000;
    private static final int MAX_PAGE_SIZE = 100;
    private static final long MAX_OFFSET = 100_000L;

    private CustomerQueryNormalizer() {}

    public static CustomerQuery normalize(long authorizedTenantId,
                                           CustomerSearchRequest request) {
        if (authorizedTenantId <= 0) {
            throw new IllegalArgumentException("Tenant không hợp lệ");
        }
        if (request == null) {
            throw new IllegalArgumentException("Thiếu yêu cầu tìm kiếm");
        }

        int page = request.page() == null ? 0 : request.page();
        int pageSize = request.pageSize() == null ? 20 : request.pageSize();
        if (page < 0 || page > MAX_PAGE) {
            throw new IllegalArgumentException("Page ngoài phạm vi");
        }
        if (pageSize < 1 || pageSize > MAX_PAGE_SIZE) {
            throw new IllegalArgumentException("Page size ngoài phạm vi");
        }
        long offset = Math.multiplyExact((long) page, (long) pageSize);
        if (offset > MAX_OFFSET) {
            throw new IllegalArgumentException("Offset vượt giới hạn tìm kiếm");
        }

        String pattern = normalizeKeyword(request.keyword());
        List<Long> ids = normalizeIds(request.ids());
        String sortKey = normalizeSort(request.sort());

        return new CustomerQuery(
            authorizedTenantId, pattern, ids, pageSize, offset, sortKey
        );
    }

    private static String normalizeKeyword(String raw) {
        if (raw == null) {
            return null;
        }
        if (raw.length() > MAX_RAW_KEYWORD_UNITS) {
            throw new IllegalArgumentException("Từ khóa thô quá dài");
        }
        String keyword = raw.strip();
        if (keyword.isEmpty()) {
            return null;
        }
        int points = keyword.codePointCount(0, keyword.length());
        if (points < 2 || points > MAX_KEYWORD_POINTS) {
            throw new IllegalArgumentException("Độ dài từ khóa không hợp lệ");
        }
        return "%" + keyword.replace("!", "!!")
            .replace("%", "!%")
            .replace("_", "!_") + "%";
    }

    private static List<Long> normalizeIds(List<Long> raw) {
        if (raw == null) {
            return null;
        }
        if (raw.size() > MAX_RAW_IDS) {
            throw new IllegalArgumentException("Quá nhiều ID trong yêu cầu");
        }
        List<Long> snapshot = new ArrayList<>(raw);
        LinkedHashSet<Long> unique = new LinkedHashSet<>();
        for (Long id : snapshot) {
            if (id == null || id <= 0) {
                throw new IllegalArgumentException("ID phải là số dương");
            }
            unique.add(id);
        }
        return Collections.unmodifiableList(new ArrayList<>(unique));
    }

    private static String normalizeSort(String raw) {
        if (raw == null) {
            return "NEWEST";
        }
        if (raw.length() > 32) {
            throw new IllegalArgumentException("Sort không hợp lệ");
        }
        return switch (raw.strip()) {
            case "newest" -> "NEWEST";
            case "id" -> "ID_ASC";
            default -> throw new IllegalArgumentException("Sort không được hỗ trợ");
        };
    }
}
```

Trong ví dụ, sort rỗng là lỗi, còn sort null nhận mặc định. Từ khóa chỉ khoảng trắng được xem là không có bộ lọc. Những lựa chọn này khác nhau vì hợp đồng đã quy định riêng, không vì một hàm trim chung quyết định thay.

Lớp chuẩn hóa được gọi một lần trên request thô. Không đưa `keywordPattern` đã escape quay lại hàm chuẩn hóa từ khóa; làm như vậy sẽ escape lần nữa và thay đổi nghĩa tìm kiếm.

## 10. Mapper chỉ nhận query đã chuẩn hóa

### 10.1. Interface

```java
package example;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface CustomerMapper {
    List<CustomerRow> search(@Param("q") CustomerQuery query);
}
```

Giả sử `CustomerRow` là JavaBean có getter/setter phù hợp cho `id`, `email`, `createdAt`. Ví dụ dùng PostgreSQL, với bảng có các cột `id`, `tenant_id`, `email`, `created_at`; kiểu dữ liệu Java của thời gian cần được chọn tương ứng schema.

### 10.2. XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.CustomerMapper">
    <resultMap id="customerRowMap" type="example.CustomerRow">
        <id property="id" column="id"/>
        <result property="email" column="email"/>
        <result property="createdAt" column="created_at"/>
    </resultMap>

    <select id="search" resultMap="customerRowMap">
        SELECT id, email, created_at
        FROM customers
        WHERE tenant_id = #{q.tenantId}
        <if test="q.keywordPattern != null">
            AND email LIKE #{q.keywordPattern} ESCAPE '!'
        </if>
        <choose>
            <when test="q.ids != null and q.ids.size() > 0">
                AND id IN
                <foreach collection="q.ids" item="id"
                         open="(" separator="," close=")">
                    #{id}
                </foreach>
            </when>
            <when test="q.ids != null">
                AND 1 = 0
            </when>
        </choose>
        <choose>
            <when test="q.sortKey == 'NEWEST'">
                ORDER BY created_at DESC, id DESC
            </when>
            <otherwise>
                ORDER BY id ASC
            </otherwise>
        </choose>
        LIMIT #{q.limit} OFFSET #{q.offset}
    </select>
</mapper>
```

SQL giữ điều kiện tenant ngoài các nhánh tùy chọn. Collection null bỏ bộ lọc ID theo hợp đồng; collection rỗng sinh điều kiện không khớp.

Giới hạn và offset được bind như giá trị theo cú pháp PostgreSQL của ví dụ. Không suy rằng mọi hệ quản trị đều dùng cùng cú pháp phân trang hoặc cùng hỗ trợ vị trí tham số.

### 10.3. Gọi từ service

```java
CustomerQuery query = CustomerQueryNormalizer.normalize(
    authorizedTenantId,
    request
);

try (SqlSession session = factory.openSession()) {
    List<CustomerRow> rows = session.getMapper(CustomerMapper.class)
        .search(query);
    // Chuyển rows thành kết quả ứng dụng theo hợp đồng của service.
}
```

Đoạn mã giả định `factory` đã được cấu hình, Mapper đã đăng ký và quyền tenant đã được xác minh. Trong Spring Boot, sử dụng Mapper cùng vòng đời session/giao dịch do tích hợp quản lý thay cho việc tự mở session ở ví dụ MyBatis thuần.

## 11. Các miền dữ liệu khác cũng cần chuẩn hóa có giới hạn

### 11.1. Khoảng ngày và thời điểm

Một khoảng tìm kiếm cần xác định:

- Có cho phép thiếu đầu hoặc cuối không.
- Dùng ngày lịch hay thời điểm tuyệt đối.
- Múi giờ dùng để chuyển đổi từ ngày của người dùng.
- Đầu khoảng có bao gồm và cuối khoảng có loại trừ không.
- Độ dài khoảng tối đa.

Ví dụ với ngày lịch:

```java
if (from == null || until == null || !from.isBefore(until)) {
    throw new IllegalArgumentException("Khoảng ngày không hợp lệ");
}
long days = java.time.temporal.ChronoUnit.DAYS.between(from, until);
if (days > 90) {
    throw new IllegalArgumentException("Khoảng ngày quá dài");
}
```

Ở đây `from`, `until` là `LocalDate`, khoảng có dạng `[from, until)`. SQL tương ứng dùng `>=` cho đầu và `<` cho cuối. Khi viết trong XML, ký tự `<` phải được escape thành `&lt;` hoặc đặt trong CDATA phù hợp.

Không coi việc cộng cố định 24 giờ luôn tương đương ngày lịch tiếp theo ở mọi múi giờ. Chọn kiểu và phép chuyển đổi theo ý nghĩa của trường.

### 11.2. Số tiền và số thập phân

Với `BigDecimal`, xác định miền giá trị, precision, scale và chính sách làm tròn. Không âm thầm cắt phần thập phân nếu nghiệp vụ yêu cầu báo lỗi.

Ví dụ, `setScale(2, RoundingMode.UNNECESSARY)` thể hiện yêu cầu không được mất phần lẻ vượt scale; trường hợp cần làm tròn phải chọn quy tắc nghiệp vụ cụ thể.

Kiểu cột DECIMAL/NUMERIC và ràng buộc cơ sở dữ liệu vẫn cần phù hợp. `TypeHandler` không tự quyết định giới hạn tiền hoặc quy tắc làm tròn cho ứng dụng.

### 11.3. Trạng thái và mã lựa chọn

Dùng enum hoặc tập lựa chọn cho phép để biểu đạt trạng thái hợp lệ. Nhưng một giá trị thuộc enum chưa chắc được phép dùng làm trạng thái đích ở bước nghiệp vụ hiện tại.

Ví dụ `CANCELLED` hợp lệ về kiểu không chứng minh đơn hàng đang giao được phép hủy. Cần kiểm tra chuyển trạng thái, thường kết hợp điều kiện UPDATE và số dòng ảnh hưởng để xử lý cạnh tranh.

## 12. Kiểm tra Java phối hợp với SQL và schema

| Lớp | Trách nhiệm trong ví dụ |
|---|---|
| Lớp tiếp nhận request | Giới hạn kích thước yêu cầu, parse kiểu dữ liệu, định dạng cơ bản |
| Service/bộ chuẩn hóa | Giới hạn trang, chuỗi, ID; chuẩn hóa; chọn mặc định; gắn phạm vi quyền |
| Mapper | Truy cập đúng tên tham số, tạo SQL theo hợp đồng, bind giá trị |
| Hệ quản trị/schema | Kiểu cột, NOT NULL, UNIQUE, khóa ngoại và các ràng buộc phù hợp |
| Vận hành | Timeout, giới hạn pool, giám sát tài nguyên và truy vấn |

Không bỏ UNIQUE vì service đã kiểm tra trùng. Hai lần ghi đồng thời vẫn có thể cùng vượt qua bước đọc kiểm tra.

Không bỏ kiểm tra phạm vi SQL vì ID đã được xác nhận trước đó. Dữ liệu có thể thay đổi giữa hai thao tác, và quyền truy cập phải được bảo vệ trên đường thực thi cần thiết.

Không dùng timeout làm giới hạn đầu vào duy nhất. Một truy vấn tốn tài nguyên trong thời gian trước timeout vẫn có thể ảnh hưởng các công việc khác.

Với thao tác ghi theo tập, nên từ chối tập rỗng hoặc tạo điều kiện không khớp rõ ràng. Đừng để một nhánh `if` bỏ điều kiện ID rồi biến thao tác thành cập nhật toàn bộ tenant.

## 13. Chuẩn hóa và cache phải dùng cùng ý nghĩa truy vấn

Hai request khác nhau về khoảng trắng có thể được đưa về cùng một query nếu hợp đồng coi chúng tương đương. Điều này làm điều kiện tìm kiếm nhất quán hơn, nhưng không tự bảo đảm cache hit.

Nếu ứng dụng có cache riêng, tạo khóa từ tham số đã chuẩn hóa cùng phạm vi truy cập cần thiết. Không dùng một khóa cache chỉ có từ khóa mà bỏ tenant hoặc lựa chọn bộ lọc.

Với MyBatis, SQL và giá trị bind tham gia vào cơ chế khóa cache theo cấu hình. Không sửa đối tượng query sau khi nó đã được dùng để dựng SQL hoặc các cấu trúc dẫn xuất rồi kỳ vọng mọi thứ tự đồng bộ lại.

Snapshot và collection không sửa được giúp ổn định trạng thái trong một lần gọi. Chúng không thay thế chính sách làm mới cache hoặc bảo đảm dữ liệu luôn mới nhất trước mọi nguồn ghi.

## 14. Lỗi đầu vào cần được báo rõ và có giới hạn log

Ví dụ lỗi phù hợp:

```text
pageSize phải nằm trong khoảng cho phép
Danh sách ID vượt số phần tử tối đa
Sort không được hỗ trợ
Khoảng ngày vượt giới hạn tìm kiếm
```

Không cần đưa nguyên một từ khóa hàng megabyte hoặc toàn bộ danh sách ID vào thông báo lỗi. Có thể ghi nhận tên trường, loại vi phạm, kích thước và mã theo dõi phù hợp.

Phân biệt lỗi đầu vào với lỗi thực thi:

```text
pageSize = -1 → từ chối trước Mapper

Database timeout → sự cố thực thi, không được đổi thành “không có kết quả”
```

Nếu chuẩn hóa thay đổi đầu vào theo chính sách sản phẩm, nên có cách phản ánh các giá trị hiệu lực cần thiết như kích thước trang. Không để người gọi phải suy đoán vì sao số kết quả khác yêu cầu.

## 15. Kiểm thử giới hạn và chuẩn hóa

Các phép thử đơn vị phù hợp cho bộ chuẩn hóa:

| Tình huống | Kết quả dự kiến theo ví dụ |
|---|---|
| Thiếu request | Báo lỗi |
| Page/pageSize null | Dùng 0 và 20 |
| Page âm hoặc pageSize bằng 0 | Báo lỗi trước Mapper |
| PageSize bằng 100 và 101 | Giá trị biên hợp lệ; vượt biên bị từ chối |
| Offset vượt giới hạn dù page hợp lệ | Báo lỗi |
| Keyword null hoặc chỉ khoảng trắng | Pattern null |
| Keyword chỉ có một code point | Báo lỗi |
| Keyword có `%`, `_`, `!` | Escape theo chính sách literal LIKE |
| Keyword quá dài trước trim | Bị từ chối trước bước xử lý tiếp |
| List null và List rỗng | Giữ hai ý nghĩa khác nhau |
| List chứa null, 0 hoặc ID âm | Báo lỗi |
| List có ID trùng | Loại trùng theo thứ tự duyệt |
| List thô quá lớn nhưng cùng một ID | Vẫn báo lỗi theo giới hạn thô |
| Bên gọi sửa List sau normalize | Query không đổi tập ID đã chụp |
| Sort không nằm trong tập cho phép | Báo lỗi |

Sau đó cần kiểm thử tích hợp Mapper:

- Query rỗng ID không lấy toàn bộ tenant.
- Dữ liệu tenant khác không xuất hiện dù ID được đưa vào đầu vào.
- Pattern đã escape tìm ký tự `%`/`_` theo nghĩa đen như hợp đồng.
- Thứ tự và phân trang ổn định trên dữ liệu thử nghiệm, bao gồm thời điểm tạo trùng nhau.
- SQL có đúng nhánh động và số lượng tham số tương ứng.
- Giới hạn thực tế không vượt khả năng driver/hệ quản trị.

Mock Mapper có thể chứng minh đầu vào sai bị từ chối trước lời gọi. Nó không chứng minh cú pháp `ESCAPE`, `LIMIT/OFFSET`, ánh xạ kết quả hoặc điều kiện tenant đúng khi chạy thật.

Khi các kiểm tra phù hợp đã đạt, không cần dùng mọi trường hợp biên làm lý do chạy truy vấn tải lớn trên môi trường dùng chung. Phép đo hiệu năng cần một kế hoạch và dữ liệu thử nghiệm riêng.

## 16. Tự kiểm tra

1. Vì sao `#{...}` không ngăn một pageSize quá lớn gây tốn tài nguyên?
2. Vì sao kiểm tra kích thước List sau khi loại trùng có thể bỏ sót đầu vào quá lớn?
3. `long offset = page * pageSize` có luôn tránh được tràn số không?
4. Escape `%` và `_` trong LIKE có phải cùng việc với chống SQL injection không?
5. Vì sao không nên trim mọi trường, bao gồm mật khẩu và token?
6. Tenant có trong request có được coi là đã phân quyền chỉ vì giá trị là số dương không?
7. Query bất biến có tự làm cache luôn đúng và dữ liệu luôn mới không?

### Gợi ý trả lời

1. Bind giữ giá trị ở vai trò dữ liệu, không quyết định giới hạn số dòng hoặc chi phí truy vấn.
2. Đầu vào có thể rất lớn nhưng cùng một giá trị; chi phí tiếp nhận và xử lý vẫn tồn tại trước khi loại trùng.
3. Không. Nếu hai toán hạng là int, phép nhân có thể tràn trước khi gán. Cần chuyển kiểu trước và kiểm tra giới hạn.
4. Không. Escape LIKE xác định wildcard là dữ liệu hay mẫu; bind SQL giải quyết cách đưa giá trị vào câu lệnh. Cần cả hai theo đúng mục tiêu.
5. Các trường có ngữ nghĩa khác nhau; trim hoặc đổi hoa/thường có thể làm mất giá trị gốc cần được giữ chính xác.
6. Không. Kiểm tra miền giá trị không thay thế xác thực và phân quyền phạm vi dữ liệu.
7. Không. Nó chỉ giúp đầu vào ổn định; khóa cache, cơ chế làm mới và nguồn dữ liệu còn cần thiết kế riêng.

Một Mapper dễ sử dụng nên nhận tham số đã có giới hạn, kiểu và ý nghĩa rõ ràng. Chuẩn hóa theo hợp đồng, gắn phạm vi được phép và giữ SQL bind nhất quán sẽ giúp các thao tác đọc/ghi có thể dự đoán, chẩn đoán và kiểm thử trước khi mở rộng sang cache, batch hoặc tối ưu truy vấn.