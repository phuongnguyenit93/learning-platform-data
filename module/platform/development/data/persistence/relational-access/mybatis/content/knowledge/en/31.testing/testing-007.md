# Kiểm thử mọi nhánh SQL động và collection rỗng

Một mapper SQL động không tương ứng với một câu SQL duy nhất. Các thẻ `if`, `choose`, `where`, `set`, `foreach` và `bind` tạo ra nhiều hình dạng câu lệnh từ cùng một statement ID.

Vì vậy, test một bộ tham số phổ biến chỉ chứng minh một đường chạy. Những lỗi như thiếu WHERE, dấu phẩy thừa, mất điều kiện khi list rỗng hoặc sai additional parameters thường chỉ xuất hiện ở nhánh ít được dùng.

Cách kiểm thử hiệu quả là xác định hợp đồng cho từng đầu vào, lập ma trận nhánh và kết hợp kiểm tra SQL/binding với mapper thật trên database phù hợp. Đặc biệt, `null`, collection rỗng và collection có phần tử phải được xem là các trường hợp riêng.

## 1. Bắt đầu từ nghĩa của từng giá trị đầu vào

Ví dụ một API tìm đơn có hợp đồng:

| Tham số | Giá trị | Nghĩa |
|---|---|---|
| `tenantId` | Bắt buộc và đã xác nhận | Luôn giới hạn tenant |
| `state` | Null | Không lọc trạng thái |
| `state` | Trạng thái hợp lệ | Chỉ lấy trạng thái đó |
| `ids` | Null | Không thêm bộ lọc ID trong use case tìm kiếm này |
| `ids` | Collection rỗng | Không có ID nào phù hợp, trả rỗng |
| `ids` | Có ID | Giao với tập ID đó |
| `sort` | Lựa chọn được hỗ trợ | Chọn một thứ tự tĩnh |
| `limit` | Trong miền cho phép | Giới hạn kích thước kết quả |

Quy tắc `ids=null` ở đây chỉ dành cho bộ lọc tùy chọn của một API tìm kiếm. Nếu list biểu diễn các ID mà người dùng được quyền thấy, null hoặc rỗng có thể phải bị từ chối hoặc cho kết quả rỗng. Không sao chép ngữ nghĩa bộ lọc tìm kiếm sang dữ liệu quyền.

Cần quyết định thêm cách xử lý chuỗi rỗng, khoảng trắng, phần tử null, ID trùng và giá trị không hợp lệ. Khi chưa có hợp đồng, test rất dễ khóa chặt một hành vi tình cờ thay vì yêu cầu đúng.

## 2. Ví dụ mapper có các nhánh cần kiểm tra

Với Java 17 trở lên, projection có thể là:

```java
public record OrderRow(
    Long id,
    String state,
    java.time.LocalDateTime createdAt
) {
}
```

Mapper:

```java
public interface OrderQueryMapper {
    List<OrderRow> search(
        @Param("tenantId") long tenantId,
        @Param("state") String state,
        @Param("ids") List<Long> ids,
        @Param("sort") String sort,
        @Param("limit") int limit
    );
}
```

Ví dụ XML dùng cú pháp phân trang phù hợp với PostgreSQL:

```xml
<resultMap id="orderRowMap"
           type="example.order.OrderRow"
           autoMapping="false">
  <constructor>
    <idArg column="id" javaType="java.lang.Long"/>
    <arg column="state" javaType="java.lang.String"/>
    <arg column="created_at" javaType="java.time.LocalDateTime"/>
  </constructor>
</resultMap>

<select id="search" resultMap="orderRowMap">
  SELECT o.id, o.state, o.created_at
  FROM purchase_order o
  <where>
    o.tenant_id = #{tenantId}
    <if test="state != null">
      AND o.state = #{state}
    </if>
    <if test="ids != null">
      <choose>
        <when test="ids.size() > 0">
          AND o.id IN
          <foreach collection="ids" item="id"
                   open="(" separator="," close=")">
            #{id}
          </foreach>
        </when>
        <otherwise>
          AND 1 = 0
        </otherwise>
      </choose>
    </if>
  </where>
  <choose>
    <when test="sort == 'OLDEST_FIRST'">
      ORDER BY o.created_at ASC, o.id ASC
    </when>
    <otherwise>
      ORDER BY o.created_at DESC, o.id DESC
    </otherwise>
  </choose>
  LIMIT #{limit}
</select>
```

Đặc điểm đáng chú ý:

- Điều kiện tenant không tùy chọn.
- State null và state có giá trị tạo hai nhánh.
- IDs null, rỗng và có phần tử tạo ba hành vi khác nhau.
- List rỗng không làm mất bộ lọc; nó tạo điều kiện luôn không khớp.
- Sort chọn chuỗi SQL tĩnh, không chèn một biểu thức request bằng `${...}`.
- Mỗi sort có ID làm khóa phá hòa.

Validation của service vẫn cần từ chối state/sort không hỗ trợ và limit ngoài miền. Nhánh mặc định trong mapper là hành vi có chủ đích cho những đường gọi được phép, không phải giấy phép nhận mọi giá trị request.

## 3. Tạo fixture có khả năng phân biệt các nhánh

Giả sử migration kiểm thử đã tạo bảng với các cột tương ứng. Có thể dùng fixture:

```sql
INSERT INTO purchase_order (id, tenant_id, state, created_at) VALUES
    (101, 10, 'DRAFT', TIMESTAMP '2025-01-01 09:00:00'),
    (102, 10, 'PAID', TIMESTAMP '2025-01-02 09:00:00'),
    (103, 10, 'DRAFT', TIMESTAMP '2025-01-02 09:00:00'),
    (104, 10, 'CANCELLED', TIMESTAMP '2025-01-03 09:00:00'),
    (201, 20, 'DRAFT', TIMESTAMP '2025-01-04 09:00:00');
```

Nếu schema thật có các cột bắt buộc khác, fixture cần cung cấp chúng theo migration của dự án, thay vì tạo một bảng khác nghĩa chỉ cho test này.

Dữ liệu trên giúp kiểm tra:

- Tenant 20 không xuất hiện trong kết quả tenant 10.
- Hai trạng thái DRAFT/PAID có tập hàng khác nhau.
- Hai đơn cùng thời điểm cần khóa phá hòa.
- Một tập ID có cả ID cùng tenant và tenant khác không được mở rộng phạm vi.

Không dùng fixture trong đó mọi hàng đều có cùng trạng thái; khi mất nhánh state, test có thể vẫn xanh.

## 4. Lập ma trận nhánh trước khi viết assertion

Với hai trạng thái bật/tắt filter state, ba trạng thái của list và hai sort, có 12 tổ hợp hình dạng cơ bản:

| State | IDs | Sort | ID kỳ vọng cho tenant 10 |
|---|---|---|---|
| Null | Null | Mới trước | 104, 103, 102, 101 |
| Null | Null | Cũ trước | 101, 102, 103, 104 |
| DRAFT | Null | Mới trước | 103, 101 |
| DRAFT | Null | Cũ trước | 101, 103 |
| Null | Rỗng | Mới trước | Rỗng |
| Null | Rỗng | Cũ trước | Rỗng |
| DRAFT | Rỗng | Mới trước | Rỗng |
| DRAFT | Rỗng | Cũ trước | Rỗng |
| Null | 101, 102, 201 | Mới trước | 102, 101 |
| Null | 101, 102, 201 | Cũ trước | 101, 102 |
| DRAFT | 101, 102, 201 | Mới trước | 101 |
| DRAFT | 101, 102, 201 | Cũ trước | 101 |

Đây là toàn bộ tổ hợp của những nhánh trong ví dụ, không phải toàn bộ miền giá trị. Cần bổ sung giá trị biên như ID không tồn tại, list một phần tử và state hợp lệ khác.

Với mapper nhiều nhánh hơn, vẫn phải bao phủ từng nhánh và các tương tác có rủi ro. Không nhất thiết duyệt mọi tổ hợp của mọi giá trị, nhưng không dùng “đã test từng if riêng” để bỏ qua tình huống nhiều điều kiện cùng tạo cú pháp hoặc ngữ nghĩa khác.

## 5. Dùng parameterized test cho ma trận

Ví dụ sau minh họa JUnit Jupiter. `mapper`, migration, fixture và vòng đời session được test harness cấu hình trước mỗi tình huống theo chiến lược cô lập của dự án.

```java
static Stream<Arguments> searchCases() {
    return Stream.of(
        Arguments.of(null, null, "NEWEST_FIRST", List.of(104L, 103L, 102L, 101L)),
        Arguments.of(null, null, "OLDEST_FIRST", List.of(101L, 102L, 103L, 104L)),
        Arguments.of("DRAFT", null, "NEWEST_FIRST", List.of(103L, 101L)),
        Arguments.of("DRAFT", null, "OLDEST_FIRST", List.of(101L, 103L)),
        Arguments.of(null, List.of(), "NEWEST_FIRST", List.of()),
        Arguments.of(null, List.of(), "OLDEST_FIRST", List.of()),
        Arguments.of("DRAFT", List.of(), "NEWEST_FIRST", List.of()),
        Arguments.of("DRAFT", List.of(), "OLDEST_FIRST", List.of()),
        Arguments.of(null, List.of(101L, 102L, 201L), "NEWEST_FIRST", List.of(102L, 101L)),
        Arguments.of(null, List.of(101L, 102L, 201L), "OLDEST_FIRST", List.of(101L, 102L)),
        Arguments.of("DRAFT", List.of(101L, 102L, 201L), "NEWEST_FIRST", List.of(101L)),
        Arguments.of("DRAFT", List.of(101L, 102L, 201L), "OLDEST_FIRST", List.of(101L))
    );
}

@ParameterizedTest(name = "{index}: state={0}, ids={1}, sort={2}")
@MethodSource("searchCases")
void returnsExpectedRows(
    String state,
    List<Long> ids,
    String sort,
    List<Long> expectedIds
) {
    List<Long> actualIds = mapper.search(10L, state, ids, sort, 100)
        .stream()
        .map(OrderRow::id)
        .toList();

    assertEquals(expectedIds, actualIds);
}
```

Không tính expected bằng chính logic filter của ứng dụng đang được kiểm tra. Danh sách kỳ vọng phải xuất phát từ fixture và hợp đồng độc lập; nếu hai phía cùng có một lỗi, test sẽ không phát hiện được.

Ngoài ID, các test mapping riêng vẫn cần đối chiếu state và thời gian. Việc ID đúng không tự chứng minh mọi thuộc tính được ánh xạ đúng.

## 6. Kiểm tra BoundSql để khoanh vùng lỗi dựng câu lệnh

Có thể kiểm tra SQL và metadata trước khi chạy database:

```java
MappedStatement statement = configuration.getMappedStatement(
    "example.order.OrderQueryMapper.search"
);

Map<String, Object> parameters = new HashMap<>();
parameters.put("tenantId", 10L);
parameters.put("state", "DRAFT");
parameters.put("ids", List.of(101L, 102L));
parameters.put("sort", "NEWEST_FIRST");
parameters.put("limit", 100);

BoundSql boundSql = statement.getBoundSql(parameters);

assertEquals(5, boundSql.getParameterMappings().size());
```

Năm mapping ở đây gồm tenant, state, hai ID và limit. Nhánh IDs rỗng không có mapping ID nhưng vẫn có tenant, state nếu hiện diện, và limit.

Những assertion hữu ích có thể gồm:

- Điều kiện tenant luôn hiện diện trong mọi hình dạng.
- Nhánh rỗng có điều kiện không khớp theo thiết kế.
- Không có `IN ()`, dấu phẩy sai hoặc mảnh cú pháp treo.
- Tham số có số lượng và kiểu phù hợp.
- Giá trị người dùng không bị chèn trực tiếp vào cấu trúc SQL.

Tránh so sánh nguyên chuỗi SQL chỉ để khóa khoảng trắng hoặc cách xuống dòng. Cũng không dùng một bộ chuẩn hóa tùy tiện làm đổi literal SQL. Tập trung vào những đặc điểm cấu trúc thuộc contract và dùng database để xác nhận cú pháp/ngữ nghĩa cuối.

## 7. foreach và bind có additional parameters

SQL động có thể tạo tham số bổ sung trong `BoundSql`. Tên phần tử sinh từ `foreach` không nhất thiết là một field trực tiếp trên object request.

Khi kiểm tra metadata, có thể nhận diện những giá trị đó bằng API:

```java
for (ParameterMapping mapping : boundSql.getParameterMappings()) {
    String property = mapping.getProperty();
    if (boundSql.hasAdditionalParameter(property)) {
        Object value = boundSql.getAdditionalParameter(property);
        // Đối chiếu giá trị theo tình huống kiểm thử.
    }
}
```

Không hard-code mọi tên nội bộ sinh tự động nếu tên đó không phải hợp đồng mà ứng dụng cần dựa vào. Mục tiêu là chứng minh các giá trị được giữ đúng và bind đúng, không khóa chi tiết triển khai không cần thiết.

Một plugin tạo `BoundSql` mới có thể làm mất additional parameters. Vì thế, cần có kiểm thử tích hợp SQL động khi ứng dụng dùng plugin biến đổi query; test mapper không plugin chỉ chứng minh một đường khác.

## 8. Collection null và rỗng không tự được xử lý an toàn

Xét đoạn dễ sai:

```xml
<if test="ids != null and ids.size() > 0">
  AND id IN
  <foreach collection="ids" item="id"
           open="(" separator="," close=")">
    #{id}
  </foreach>
</if>
```

Khi IDs rỗng, cả điều kiện biến mất. Điều đó đúng nếu hợp đồng thật sự định nghĩa rỗng là không lọc, nhưng sai nếu rỗng nghĩa không có ID nào được chọn hoặc được phép.

Một biến thể khác đặt `IN` ở ngoài vòng lặp có thể để lại cú pháp không đầy đủ khi không có phần tử.

Tùy chọn như `nullable` của `foreach`, trong những phiên bản hỗ trợ, điều khiển hành vi duyệt collection null. Nó không tự quyết định nghiệp vụ “trả rỗng”, không tự thêm điều kiện từ chối và không bảo đảm toàn query có nghĩa mong muốn.

Test phải đối chiếu tác động thực tế, không chỉ xác nhận MyBatis không ném lỗi khi dựng SQL.

## 9. Các trường hợp collection cần kiểm tra riêng

| Collection | Điều cần kiểm tra |
|---|---|
| Null | Theo đúng contract: bỏ filter, từ chối hoặc trả rỗng |
| Rỗng | Không vô tình mở rộng đọc/ghi |
| Một phần tử | Cú pháp và binding tối thiểu đúng |
| Nhiều phần tử | Separator và thứ tự mapping đúng |
| Có ID không tồn tại | Không làm rộng tập kết quả |
| Có ID tenant khác | Không vượt điều kiện tenant |
| Có phần tử trùng | Ngữ nghĩa kết quả và chuẩn hóa theo contract |
| Có phần tử null | Từ chối hoặc xử lý theo nghĩa SQL đã xác định |
| Vượt giới hạn kích thước | Từ chối trước query hoặc dùng chiến lược đã thiết kế |

Đối với `NOT IN`, collection rỗng có nghĩa khác `IN`: nếu loại bỏ một tập rỗng được cho phép, điều kiện loại trừ có thể không cần thêm. Nhưng tenant và các điều kiện quyền vẫn bắt buộc.

Phần tử null trong `NOT IN` đặc biệt cần chú ý vì logic ba giá trị của SQL có thể làm kết quả khác trực giác. Một hợp đồng đơn giản thường là không cho phép null trong danh sách ID và kiểm thử việc từ chối ở lớp validation.

Nếu service loại trùng trước khi mapper chạy, kiểm tra cả số phần tử đầu vào và đầu ra chuẩn hóa khi giới hạn tài nguyên có liên quan. Không chỉ nhìn số ID duy nhất rồi bỏ qua một request ban đầu quá lớn.

## 10. choose cần kiểm tra thứ tự ưu tiên

`choose` chọn nhánh `when` phù hợp đầu tiên, không cộng tất cả những nhánh đúng như nhiều `if` độc lập.

Nếu query cho phép ưu tiên ID, sau đó mã đơn, rồi tìm tổng quát, cần kiểm tra:

```text
Chỉ có ID.
Chỉ có mã.
Không có cả hai.
Có đồng thời ID và mã.
ID có mặt nhưng giá trị không khớp dữ liệu.
```

Trường hợp nhiều điều kiện cùng đúng chứng minh thứ tự ưu tiên, chứ không chỉ từng nhánh riêng.

Nếu API không cho phép ID và mã cùng hiện diện, test validation cần xác nhận từ chối trước mapper. Khi đó vẫn cần xác định contract nội bộ để không có một đường gọi khác vô tình phụ thuộc ưu tiên chưa được thiết kế.

Trong ví dụ sort, cần kiểm tra cả `OLDEST_FIRST` và nhánh mặc định. Nếu sort null được phép, kiểm tra nó theo quy tắc mặc định; sort không hỗ trợ bị từ chối ở lớp đã quy định.

## 11. where và trim không thay thế điều kiện bắt buộc

`where` giúp thêm từ khóa WHERE và xử lý những tiền tố điều kiện phù hợp. Nó không tự tạo một điều kiện an toàn khi mọi nhánh đều bị bỏ.

Vì vậy, các mapper có điều kiện tùy chọn cần kiểm tra:

- Không có filter tùy chọn nào.
- Chỉ filter đầu/cuối xuất hiện.
- Nhiều filter cùng xuất hiện.
- Nhánh có AND/OR và dấu ngoặc.
- Điều kiện tenant/quyền vẫn tồn tại trong mọi trường hợp.

Với `trim`, `prefixOverrides` và `suffixOverrides`, cần kiểm tra token thực tế của những nhánh được ghép. Đừng chỉ kiểm tra hình thức của XML mà không xem SQL sau khi dựng.

Một query có cú pháp hợp lệ nhưng thiếu tenant vẫn là lỗi. Assertion cần bao gồm tập dữ liệu trả về, không chỉ “SQL chạy không lỗi”.

## 12. set và patch rỗng cần hợp đồng riêng

Một update động có thể cho phép sửa state hoặc note:

```xml
<update id="updateFields">
  UPDATE purchase_order
  <set>
    <if test="patch.state != null">
      state = #{patch.state},
    </if>
    <if test="patch.notePresent">
      note = #{patch.note,jdbcType=VARCHAR},
    </if>
  </set>
  WHERE tenant_id = #{tenantId}
    AND id = #{orderId}
</update>
```

`set` xử lý dấu phẩy thừa phù hợp ở cuối phần gán, nhưng khi không có phép gán nào, nó không tự biến patch rỗng thành một UPDATE hợp lệ có nghĩa đúng.

Một hợp đồng rõ là service từ chối patch không có trường cập nhật và không gọi mapper. Nếu mapper được dùng trực tiếp như một boundary cho nhiều nơi, cần có cơ chế bảo đảm contract đó tại boundary tương ứng.

Không thêm một phép gán vô nghĩa chỉ để che patch rỗng rồi báo thành công ngoài ý định.

## 13. Null để xóa giá trị khác với không gửi trường

Với note nullable, hai trường hợp khác nhau:

```text
notePresent = false
  -> giữ nguyên note.

notePresent = true, note = null
  -> đặt note về SQL NULL.
```

Nếu chỉ dùng `<if test="note != null">`, không thể biểu diễn thao tác xóa note bằng null.

Ma trận update cần có:

| Patch | Kỳ vọng |
|---|---|
| Chỉ state | State đổi, note giữ nguyên |
| Chỉ note có giá trị | Note đổi, state giữ nguyên |
| Note hiện diện và null | Note được xóa theo contract |
| Cả state và note | Cả hai thay đổi đúng |
| Không có trường nào | Bị từ chối, không gọi mapper |
| Giá trị state không hỗ trợ | Bị từ chối ở validation hoặc constraint theo thiết kế |

Sau update, đọc lại các cột liên quan và ít nhất một hàng ngoài phạm vi để xác nhận không cập nhật rộng. Với test commit/batch, kiểm tra ở giai đoạn thực thi/giao dịch phù hợp.

## 14. bind và LIKE cần kiểm tra nghĩa tìm kiếm

Ví dụ:

```xml
<bind name="pattern" value="'%' + keyword + '%'"/>
AND display_name LIKE #{pattern}
```

Cần kiểm tra keyword bình thường, Unicode, dấu nháy và các ký tự wildcard `%`/`_`. Nếu API cần tìm literal, phải kiểm tra cả cơ chế escape và cú pháp ESCAPE của vendor.

Keyword null, rỗng và chỉ có khoảng trắng cần có quy tắc rõ trước khi dựng pattern. Không để một phép chuẩn hóa chưa được test biến một bộ lọc dự định thu hẹp thành pattern khớp gần như mọi hàng.

`bind` tạo một giá trị dùng trong query; nó không phải lý do để thay `#{pattern}` bằng `${pattern}`.

## 15. Thao tác ghi với collection rỗng phải được kiểm tra tác động

Đối với update/delete theo danh sách ID, test chỉ xác nhận “không ném lỗi” là không đủ. Có thể query đã mất điều kiện ID và cập nhật nhiều hàng.

Một test quan trọng:

```text
Ghi nhận trạng thái ban đầu của các hàng trong và ngoài tenant.
Gọi đường thao tác với list rỗng theo contract.
Xác nhận kết quả báo đúng.
Đọc lại và xác nhận không có hàng ngoài ý định bị đổi/xóa.
```

Nếu service trả sớm cho list rỗng, kiểm tra mapper không được gọi. Đồng thời, nếu mapper được dùng trực tiếp ở nơi khác, cần có test và guard tương ứng cho đường đó.

Với danh sách có cả ID được phép và không được phép, xác định hợp đồng toàn bộ thành công hay cho phép kết quả từng phần. Kiểm tra rollback và số hàng theo semantics của database/driver, không mặc định mọi thao tác trả count theo cùng cách.

## 16. Phân biệt test validation, test dựng SQL và test tích hợp

| Mức | Chứng minh điều gì? |
|---|---|
| Validation/service | Đầu vào không hợp lệ bị chặn, không phát sinh query ngoài contract |
| BoundSql | Nhánh SQL và metadata được dựng theo tham số đã cung cấp |
| Mapper với database thật | Binding, cú pháp vendor, TypeHandler và dữ liệu kết quả đúng |
| Toàn luồng với plugin/integration | SQL cuối, cache, transaction và cách đăng ký thực tế phối hợp đúng |

Một map tham số tự tạo trong test `BoundSql` có thể khớp XML dù mapper interface đặt `@Param` sai. Test gọi mapper thật sẽ bao phủ sự liên kết mà test map thủ công không chứng minh được.

Ngược lại, một test tích hợp lỗi cú pháp khó khoanh vùng có thể được giải thích nhanh bằng SQL và mappings từ đúng bộ tham số đó.

Không cần viết nhiều test chỉ lặp lại cùng assertion ở mọi tầng. Chọn mỗi tầng để chứng minh một phần contract riêng.

## 17. Kiểm soát cache và trạng thái giữa các case

Khi muốn chứng minh SQL của mỗi nhánh thật sự chạy, cần biết một cache hit có thể bỏ qua bước thực thi JDBC hay không.

Có thể dùng session/phạm vi dữ liệu cô lập và cấu hình cache phù hợp cho nhóm kiểm tra cú pháp/binding. Các test cache riêng vẫn cần dùng cấu hình gần với ứng dụng thật để kiểm tra hành vi cache hit/miss.

`useCache="false"` không có nghĩa mọi local cache và cache tầng ứng dụng đều đã tắt. Không dựa vào một thiết lập duy nhất mà bỏ qua đường thực tế.

Fixture cần được reset hoặc transaction được quản lý để case update trước không làm đổi kỳ vọng của case sau. Nếu chạy song song, tránh cùng truncate hoặc thay dữ liệu ở một schema không được cô lập.

Với test rollback, nhớ rằng nó không thay thế test commit và không tự reset mọi sequence hoặc trạng thái ngoài transaction.

## 18. Dùng các tính chất để bổ sung ma trận

Ngoài các expected cụ thể, có thể kiểm tra những tính chất theo contract:

- Thêm một filter thu hẹp không tạo thêm hàng ngoài tập trước đó.
- Đổi thứ tự các ID trong list không đổi tập kết quả khi query có sort riêng.
- ID trùng không làm một hàng xuất hiện nhiều lần chỉ vì điều kiện IN.
- List rỗng luôn cho tập rỗng trong hợp đồng ví dụ.
- Đổi sort chỉ đổi thứ tự, không đổi tập hàng khi chưa bị cắt khác bởi phân trang.
- Dù bộ lọc tùy chọn nào hiện diện, tenant khác không xuất hiện.

Cần xét điều kiện áp dụng. Chẳng hạn đổi sort khi có LIMIT có thể chọn một trang khác, nên không thể khẳng định tập ID luôn giống nhau nếu chỉ so sánh một trang.

Các tính chất giúp phát hiện những biến thể chưa được liệt kê, nhưng không thay thế các case có expected rõ cho nhánh rỗng, nhánh ưu tiên và thao tác ghi.

## 19. Đánh giá độ bao phủ theo nhánh SQL, không chỉ Java coverage

Coverage Java có thể cao trong khi XML chỉ được chạy với một bộ tham số. Duy trì một danh sách các nhánh và tình huống biên gắn với statement quan trọng:

```text
Statement search:
  state: null / có giá trị
  ids: null / rỗng / một / nhiều
  choose sort: when / otherwise
  tenant: đúng phạm vi / ID tenant khác
  validation: state sai / list null element / limit sai
```

Khi thêm một nhánh XML, cập nhật ma trận và fixture nếu cần. Khi xóa hoặc đổi nghĩa nhánh, cập nhật expected theo hợp đồng mới thay vì chỉ sửa assertion để hết đỏ.

Một cách tự đánh giá giá trị của test là hỏi: nếu bỏ `AND 1 = 0` ở nhánh list rỗng, test nào sẽ phát hiện query bị rộng? Nếu không có test cụ thể trả lời được, độ bao phủ quan trọng vẫn còn thiếu.

## 20. Chẩn đoán lỗi thường gặp

| Biểu hiện | Hướng kiểm tra |
|---|---|
| Chỉ lỗi khi list rỗng | IN nằm ngoài foreach, nhánh skip làm mất điều kiện hoặc contract rỗng chưa rõ |
| List có phần tử vẫn không bind được | Tên collection/@Param và additional parameters |
| Một filter chạy, nhiều filter cùng chạy thì lỗi | Dấu nối AND/OR, ngoặc và trim |
| Update một trường được, patch rỗng lỗi | Không có phép gán trong set và thiếu validation |
| Không thể đặt cột về null | Đang dùng null vừa biểu diễn không gửi vừa biểu diễn xóa |
| Count đúng nhưng danh sách sai hoặc ngược lại | Hai query không giữ cùng nhánh điều kiện |
| Test xanh nhưng tenant khác lọt dữ liệu | Fixture không phân biệt tenant hoặc assertion chỉ đếm chung |
| SQL log đúng nhưng runtime lỗi | Binding, kiểu JDBC, plugin hoặc overload/đường thực thi khác |
| Các case ảnh hưởng nhau | Fixture, transaction, session hoặc cache dùng chung |

## 21. Nguyên tắc áp dụng

Viết rõ nghĩa của null, rỗng và giá trị không hợp lệ trước khi kiểm tra SQL. Bao phủ từng nhánh, các tương tác tạo cấu trúc khác và các trường hợp có thể làm rộng phạm vi đọc/ghi.

Dùng BoundSql để xem hình dạng và metadata, rồi dùng mapper thật để chứng minh binding và kết quả trên database. Giữ fixture đủ phân biệt lỗi, kiểm tra tác động của thao tác ghi và bảo đảm collection rỗng có hành vi an toàn đúng với contract của từng use case.