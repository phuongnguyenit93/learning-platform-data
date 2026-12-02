# Quản lý tương thích giữa Mapper, lược đồ và phiên bản ứng dụng

Một mapper chạy đúng ở máy phát triển chưa chắc chạy đúng trong một đợt triển khai. Trong rolling deployment, nhiều phiên bản ứng dụng có thể cùng truy cập một database, còn migration lược đồ thường có hiệu lực chung cho tất cả phiên bản đó.

Vì MyBatis cho phép chủ động viết SQL, ứng dụng cũng phải chủ động quản lý hợp đồng giữa SQL, lược đồ và mô hình Java. MyBatis không tự chuyển một câu SQL cũ sang tên cột mới, cũng không tự làm một `TypeHandler` cũ hiểu mọi giá trị dữ liệu mới.

Bài học thuộc chương **Vận hành** của **MYBATIS**, trình bày cách lập ma trận tương thích, triển khai theo các bước mở rộng và thu hẹp lược đồ, kiểm soát migration dữ liệu và xác định giới hạn rollback. Các ví dụ hướng đến việc giữ mapper, tham số, kết quả và transaction nhất quán khi có nhiều phiên bản cùng hoạt động.

## 1. Có ba hợp đồng cần giữ đồng thời

```mermaid
flowchart LR
    A[Phiên bản ứng dụng] --> B[Mapper Java và SQL XML hoặc annotation]
    B --> C[Lược đồ và dữ liệu database]
    C --> D[ResultSet và metadata JDBC]
    D --> E[ResultMap, TypeHandler và mô hình Java]
    E --> A
```

Ba hợp đồng chính:

| Hợp đồng | Nội dung cần tương thích |
|---|---|
| Java gọi mapper | Tên statement, tên tham số, kiểu đối số, kiểu trả về và số lượng kết quả |
| SQL làm việc với database | Bảng, cột, kiểu, constraint, default, sequence, quyền và dialect |
| Database trả dữ liệu về Java | Alias, kiểu giá trị, null, constructor, thuộc tính và TypeHandler |

Một đợt triển khai có thể không thay chữ ký mapper nhưng vẫn phá hợp đồng thứ ba. Ví dụ database bắt đầu có một trạng thái enum mới mà handler cũ không đọc được.

Ngược lại, mapper XML có thể đổi cách truyền tham số từ `#{status}` sang `#{filter.status}` dù schema hoàn toàn không đổi. Nếu XML và mapper interface không đi cùng phiên bản, lỗi xuất hiện ngay trong ứng dụng.

## 2. Phiên bản ứng dụng không đồng nghĩa phiên bản schema

Không nên áp dụng quy tắc đơn giản rằng ứng dụng phiên bản 12 chỉ được chạy với schema phiên bản 12. Một triển khai an toàn thường cần một schema hỗ trợ cả phiên bản đang chạy và phiên bản sắp triển khai.

Nên mô tả bằng khả năng hoặc phạm vi hỗ trợ:

```text
Release A cần các bảng và cột cũ.
Release B cần schema đã được mở rộng, nhưng vẫn giữ hành vi tương thích cũ.
Release C chuyển sang đọc dữ liệu mới sau khi migration dữ liệu hoàn tất.
Schema thu hẹp chỉ được áp dụng khi không còn phiên bản cần cấu trúc cũ.
```

Một số migration chỉ thêm index hoặc tối ưu dữ liệu và không đòi hỏi mọi ứng dụng tăng phiên bản đồng thời. Ngược lại, một migration đổi tên cột có thể làm nhiều release cũ ngừng hoạt động ngay lập tức.

Cần ghi rõ điều kiện chạy và điều kiện rollback của từng release thay vì suy ra từ số thứ tự.

## 3. Phân loại thay đổi trước khi triển khai

| Thay đổi | Có thể ảnh hưởng gì? | Điều kiện cần kiểm tra |
|---|---|---|
| Thêm cột nullable | Insert cũ, SELECT *, mapping tự động | Câu SQL có danh sách cột rõ và model có chịu được metadata mới không? |
| Thêm cột NOT NULL | Mọi writer cũ | Writer cũ có bỏ cột để dùng default hay truyền null? Dữ liệu cũ đã hợp lệ chưa? |
| Đổi tên hoặc xóa cột | SQL cũ | Có còn phiên bản hoặc job tham chiếu tên cũ không? |
| Mở rộng miền số | Java cũ và handler | Giá trị mới có vượt miền kiểu Java cũ không? |
| Đổi kiểu ngày giờ | Driver, handler và ý nghĩa dữ liệu | Múi giờ, độ chính xác và chuyển đổi có còn đúng không? |
| Thêm giá trị enum | Reader cũ | Handler và logic nghiệp vụ cũ xử lý giá trị mới thế nào? |
| Thêm unique constraint | Dữ liệu hiện có và writer cạnh tranh | Đã xử lý dữ liệu trùng và lỗi ghi tương ứng chưa? |
| Đổi sequence hoặc khóa sinh tự động | Insert và gán generated keys | Mapper, quyền và driver có phù hợp không? |
| Đổi resultMap hoặc constructor model | Kết quả Java | Alias, kiểu và cách khởi tạo có khớp SQL thật không? |

“Thay đổi bổ sung” chỉ là một phân loại ban đầu, không tự bảo đảm an toàn. Ví dụ thêm một cột vẫn làm `INSERT INTO table VALUES (...)` không nêu danh sách cột bị sai số lượng giá trị.

## 4. Giữ mapper Java và tài nguyên SQL trong cùng artifact

Một release nên chứa đồng bộ:

- Mapper interface.
- XML mapper hoặc annotation/provider tương ứng.
- DTO, model và `resultMap` liên quan.
- `TypeHandler`, alias và plugin mà mapper cần.
- Cấu hình tạo factory và nạp tài nguyên.

Không sửa XML trực tiếp trên một instance rồi xem đó là trạng thái chung của release. Khi có nhiều replica, mỗi instance có thể đang dùng tài nguyên khác nhau; một lần restart cũng có thể làm mất thay đổi.

### 4.1 Xác nhận tài nguyên trong artifact đã đóng gói

Kiểm thử cần sử dụng cả mapper XML được đóng gói, không chỉ class Java trong môi trường IDE. Những lỗi dễ gặp:

- XML không được copy vào artifact.
- Đường dẫn `mapper-locations` chỉ đúng trong thư mục nguồn.
- Class Java mới đi với XML cũ.
- Có hai tài nguyên cùng định nghĩa một statement ID.
- Mapper được gắn vào factory khác với factory đã nạp XML.

Một `SqlSessionFactory` khởi tạo thành công xác nhận được một phần cấu hình, nhưng không chứng minh mọi SQL đã được prepare hoặc execute trên schema đích. Nhiều lỗi tên cột chỉ xuất hiện khi statement thực sự chạy.

## 5. Dùng expand, migrate, contract

Ba giai đoạn:

```mermaid
flowchart LR
    A[Expand: thêm khả năng mới và giữ cấu trúc cũ] --> B[Migrate: chuyển dữ liệu và chuyển cách đọc ghi]
    B --> C[Contract: bỏ cấu trúc cũ khi không còn phụ thuộc]
```

### Expand

Thêm cột, bảng hoặc khả năng mới theo cách phiên bản cũ vẫn hoạt động. Không đổi ngay một tên mà phiên bản cũ đang dùng.

### Migrate

Triển khai mã tương thích, chuyển dữ liệu cũ, kiểm tra tính nhất quán và chuyển reader/writer theo thứ tự đã thiết kế.

### Contract

Chỉ xóa cấu trúc cũ sau khi mọi ứng dụng, job, batch và mục tiêu rollback được hỗ trợ không còn cần nó.

Quy trình này tách việc “schema đã có chỗ cho dữ liệu mới” khỏi việc “mọi dữ liệu và mọi writer đã chuyển sang hợp đồng mới”. Hai điều đó thường không hoàn tất cùng lúc.

## 6. Ví dụ đổi full_name thành display_name

Giả sử schema ban đầu:

```text
customer
  id
  full_name
```

Ứng dụng muốn dùng cột `display_name`. Đổi tên trực tiếp sẽ làm SQL của phiên bản cũ tham chiếu `full_name` thất bại.

### 6.1 Mở rộng schema

Ví dụ DDL PostgreSQL:

```sql
ALTER TABLE customer
ADD COLUMN display_name VARCHAR(200);
```

Đây chỉ là ví dụ cú pháp. Thời gian thực thi, mức khóa và tác động của DDL cần được đánh giá trên hệ quản trị, phiên bản và kích thước bảng thực tế.

Sau bước này, ứng dụng cũ vẫn đọc và ghi `full_name`. Việc cột mới tồn tại chưa có nghĩa dữ liệu của nó đã đầy đủ hoặc mới nhất.

### 6.2 Release tương thích đọc nguồn cũ và ghi cả hai cột

Gọi phiên bản cũ là A0, phiên bản tương thích là A1. Trong lúc A0 và A1 cùng chạy, chọn `full_name` làm nguồn có thẩm quyền.

A1 có thể dùng model Java mới nhưng vẫn đọc cột cũ qua alias:

```xml
<resultMap id="customerViewMap" type="example.api.CustomerView">
    <id property="id" column="id"/>
    <result property="displayName" column="display_name"/>
</resultMap>

<select id="findById" resultMap="customerViewMap">
    SELECT id,
           full_name AS display_name
    FROM customer
    WHERE id = #{customerId,jdbcType=BIGINT}
</select>
```

Phép alias giúp tách tên thuộc tính Java mới khỏi tên cột vật lý cũ. Nó không làm một ứng dụng A0 tự hiểu tên cột mới nếu cột cũ bị xóa.

A1 ghi cả hai trong cùng thao tác:

```xml
<update id="rename">
    UPDATE customer
    SET full_name = #{displayName,jdbcType=VARCHAR},
        display_name = #{displayName,jdbcType=VARCHAR}
    WHERE id = #{customerId,jdbcType=BIGINT}
</update>
```

Các insert của A1 cũng cần chuẩn bị giá trị cho cả hai cột nếu đó là chiến lược chuyển đổi đã chọn.

A0 chỉ ghi cột cũ nên `display_name` vẫn có thể cũ trong giai đoạn đồng tồn tại. Điều đó được chấp nhận ở đây vì mọi reader còn đọc `full_name` làm nguồn chính.

### 6.3 Không dùng COALESCE như một phép đồng bộ tự động

Biểu thức:

```sql
COALESCE(display_name, full_name)
```

chỉ chọn giá trị đầu tiên khác null. Nếu `display_name` đã được điền rồi A0 tiếp tục sửa `full_name`, biểu thức vẫn có thể trả giá trị cũ ở `display_name`.

Fallback khi null không giải quyết được việc hai cột đã khác nhau. Chiến lược đọc phải dựa trên nguồn có thẩm quyền và cách mọi writer cập nhật, không chỉ dựa trên cột nào hiện có giá trị.

### 6.4 Hoàn tất dữ liệu sau khi dừng writer A0

Có thể backfill theo từng phần trong khi triển khai, nhưng phải kiểm tra lại sau khi mọi writer chỉ ghi cột cũ đã dừng.

Một câu đồng bộ minh họa trong PostgreSQL:

```sql
UPDATE customer
SET display_name = full_name
WHERE display_name IS DISTINCT FROM full_name;
```

Với bảng lớn, thực hiện theo phạm vi khóa hoặc cơ chế chia phần phù hợp, quản lý transaction và tiến độ thay vì mặc định chạy một transaction rất lớn.

`IS DISTINCT FROM` ở ví dụ so sánh cả trường hợp null. Nếu database khác, dùng biểu thức tương đương theo dialect.

Không chỉ backfill những dòng `display_name IS NULL` nếu các dòng đã có giá trị cũng có thể bị writer cũ làm lệch. Cần xác nhận invariant thực sự: hai cột tương ứng theo quy tắc chuyển đổi.

### 6.5 Chuyển reader và cuối cùng bỏ writer cũ

Gọi A2 là phiên bản đọc `display_name` nhưng vẫn ghi cả hai; A3 là phiên bản chỉ đọc và ghi `display_name`.

Một chuỗi triển khai có thể là:

| Giai đoạn | Phiên bản được cùng chạy | Nguồn reader sử dụng | Điều kiện |
|---|---|---|---|
| Mở rộng | A0 và A1 | `full_name` | Chưa bỏ cột cũ |
| Hoàn tất đồng bộ | A1 | `full_name` | Không còn writer A0; dữ liệu được đồng bộ |
| Chuyển reader | A1 và A2 | Cũ hoặc mới | Cả hai phiên bản đều ghi cả hai; invariant được giữ |
| Chuyển writer | A2 và A3 | `display_name` | Không còn reader dựa vào `full_name` |
| Thu hẹp | A3 | `display_name` | Không còn writer hoặc mục tiêu rollback cần cột cũ |

Sau khi A3 bắt đầu chỉ cập nhật cột mới, cột cũ có thể không còn mới nhất. Do đó rollback về A1, vốn đọc cột cũ, không còn an toàn chỉ vì cột đó vẫn tồn tại.

Chỉ khi mọi phiên bản còn được hỗ trợ không tham chiếu `full_name`, mới xem xét xóa cột:

```sql
ALTER TABLE customer
DROP COLUMN full_name;
```

Ví dụ nhiều bước này cho thấy tính tương thích không chỉ là câu SQL có chạy được hay không; còn phải bảo đảm các phiên bản cùng nhìn một ý nghĩa dữ liệu.

## 7. Xác định toàn bộ writer, không chỉ các pod HTTP

Trước khi chuyển nguồn dữ liệu hoặc xóa cột, liệt kê:

- Các phiên bản ứng dụng đang phục vụ request.
- Worker đọc queue và thông điệp có thể được retry.
- Scheduled job, import và batch chạy lâu.
- Script vận hành và tích hợp ngoài ứng dụng.
- Ứng dụng khác cùng database.
- Stored procedure hoặc trigger có liên quan.
- Các release còn được phép rollback.

Một job đã khởi động từ trước có thể vẫn giữ mapper và SQL cũ dù toàn bộ deployment HTTP đã lên phiên bản mới. Với batch, còn phải xét lệnh đã xếp hàng nhưng chưa flush.

Tiêu chí “không còn phụ thuộc cũ” cần dựa trên vòng đời thực tế của mọi writer và reader, không chỉ trên số replica mới đã sẵn sàng.

## 8. Thay đổi dữ liệu có thể phá reader dù DDL tương thích

### 8.1 Giá trị enum mới

Giả sử Java cũ chỉ hiểu:

```text
NEW, ACTIVE, CLOSED
```

Ứng dụng mới ghi thêm `SUSPENDED`. Cột database vẫn là `VARCHAR`, nhưng reader cũ có thể không chuyển được giá trị mới sang enum hoặc không có logic nghiệp vụ phù hợp.

Cần quyết định:

- Triển khai reader hiểu giá trị mới trước khi bật writer tạo giá trị đó.
- Dùng feature flag hoặc một bước kích hoạt sau khi đủ reader tương thích.
- Thiết kế hành vi giá trị chưa biết khi miền nghiệp vụ cho phép.

Không ánh xạ mọi giá trị chưa biết thành một trạng thái được phép hoạt động nếu điều đó làm sai quy tắc. Hành vi fallback phải là một phần của thiết kế domain.

### 8.2 Cột số rộng hơn chưa chắc Java cũ đọc được

Đổi cột từ miền nhỏ sang miền lớn có thể không làm SQL cũ sai ngay. Nhưng khi dữ liệu mới vượt miền `Integer` mà model cũ sử dụng, lỗi chuyển đổi mới xuất hiện.

Khả năng đọc kiểu và miền giá trị cần được kiểm thử bằng dữ liệu biên, không chỉ bằng một giá trị nhỏ tồn tại từ trước migration.

### 8.3 Null và default

Thêm một default vào schema không có nghĩa mọi writer cũ đều dùng default đó. Một insert bỏ cột và một insert truyền null tường minh có ý nghĩa khác nhau.

Trước khi thêm `NOT NULL`, cần bảo đảm:

1. Dữ liệu hiện có thỏa ràng buộc.
2. Mọi writer còn được hỗ trợ không tiếp tục tạo null.
3. Mapper bind kiểu phù hợp nếu null vẫn hợp lệ ở các cột khác.
4. Lỗi đầu vào được xử lý theo hợp đồng, không chỉ phụ thuộc exception database.

## 9. Viết mapper để giảm phụ thuộc không cần thiết

### 9.1 Dùng danh sách cột rõ ràng

```sql
SELECT id, display_name, status
FROM customer;
```

và:

```sql
INSERT INTO customer (display_name, status)
VALUES (?, ?);
```

thể hiện hợp đồng tốt hơn các câu phụ thuộc vào toàn bộ cấu trúc hoặc thứ tự cột.

`SELECT *` không phải lúc nào cũng làm MyBatis lỗi ngay khi thêm cột, nhưng nó làm tập dữ liệu và metadata thay đổi ngoài ý định. Với constructor mapping, custom handler hoặc chế độ kiểm tra mapping nghiêm ngặt, ảnh hưởng có thể rõ hơn.

### 9.2 Tách model ghi theo thao tác

Một update sửa tên không nên vô tình ghi lại mọi thuộc tính của một entity cũ mà request đã đọc trước đó:

```xml
<update id="rename">
    UPDATE customer
    SET display_name = #{displayName,jdbcType=VARCHAR}
    WHERE id = #{customerId,jdbcType=BIGINT}
</update>
```

Nếu một phiên bản cũ thực hiện update toàn bộ hàng, nó có thể ghi đè những giá trị mà phiên bản mới vừa cập nhật, đặc biệt khi hai phiên bản có hiểu biết khác nhau về trường dữ liệu.

Dùng update theo ý định và cơ chế kiểm soát cạnh tranh khi cần. Sự tồn tại của hai cột hoặc hai phiên bản làm nguy cơ này dễ thấy hơn, nhưng nguyên nhân là hợp đồng ghi không đủ rõ.

### 9.3 Giữ resultMap khớp nhãn cột

Alias SQL là một công cụ chuyển tiếp hữu ích, nhưng mọi `column`, `property`, constructor argument và `TypeHandler` vẫn phải khớp.

Một thuộc tính bị null sau release có thể là sai alias chứ không phải dữ liệu database bị mất. Kiểm thử phải kiểm tra giá trị, không chỉ xác nhận mapper không ném exception.

## 10. Migration cần được quản lý như một thay đổi có thứ tự

Một quy trình migration nên có:

- Định danh và thứ tự áp dụng rõ ràng.
- Trạng thái hoặc lịch sử cho biết migration nào đã hoàn tất.
- Cách ngăn nhiều tiến trình áp dụng cùng thay đổi không có điều phối.
- Điều kiện trước và sau đối với dữ liệu.
- Cách theo dõi backfill dài và tiếp tục sau lỗi.
- Đánh giá khóa, I/O và thời gian trên dữ liệu đại diện.

Không để từng replica tự thực hiện các câu DDL tùy ý mà không có cơ chế quản lý migration phù hợp.

### Backfill theo phần

Với một backfill có thể chạy lại, nên xác định khóa chia phần, checkpoint sau commit và điều kiện cập nhật có ý nghĩa khi lặp lại. Giữ rõ transaction nào đã hoàn tất.

Trong ví dụ đổi tên cột, việc backfill đang chạy không cho phép chuyển reader sang cột mới ngay. Cần có điều kiện hoàn tất và xác minh invariant trước khi bật cách đọc mới.

Một lệnh DDL thành công không chứng minh backfill dữ liệu đã hoàn tất. Đây là hai trạng thái vận hành khác nhau.

## 11. Lập ma trận kiểm thử tương thích

Với mỗi release, xác định các cặp app/schema được hỗ trợ và lịch đồng tồn tại. Ví dụ từ bài toán đổi tên:

| Phiên bản | Schema cũ chưa có cột mới | Schema mở rộng | Schema đã xóa cột cũ |
|---|---|---|---|
| A0 đọc/ghi cũ | Hoạt động theo hợp đồng cũ | Có thể hoạt động nhưng chỉ thuộc giai đoạn tương thích ban đầu | Không hỗ trợ |
| A1 đọc cũ, ghi cả hai | Không hỗ trợ đường ghi cần cột mới | Hỗ trợ theo invariant giai đoạn | Không hỗ trợ |
| A2 đọc mới, ghi cả hai | Không hỗ trợ | Hỗ trợ sau khi dữ liệu mới sẵn sàng | Không hỗ trợ |
| A3 chỉ đọc/ghi mới | Không hỗ trợ | Hỗ trợ khi không còn reader cũ cần dữ liệu được đồng bộ | Hỗ trợ |

Ma trận này không có nghĩa mọi cặp “schema mở rộng” đều được chạy đồng thời. Điều kiện giai đoạn trong bảng triển khai vẫn phải được giữ.

### Những kiểm thử cần thực thi

1. Bản đang chạy tiếp tục đọc và ghi sau migration mở rộng.
2. Bản tương thích đọc đúng dữ liệu cũ và ghi đúng các trường chuyển tiếp.
3. Các phiên bản được phép đồng tồn tại không làm lệch invariant dữ liệu.
4. Dữ liệu null, enum mới và giá trị biên được xử lý đúng.
5. `resultMap`, generated keys và handler hoạt động với driver đích.
6. Batch hoặc job dài hoàn tất theo schema được phép sử dụng.
7. Rollback về release được hỗ trợ vẫn đọc và ghi đúng, không chỉ khởi động được.
8. Artifact đóng gói thực sự nạp đúng XML và statement.

Dùng database có dialect và khả năng tương ứng với môi trường triển khai. Database nhúng không chứng minh hành vi khóa DDL, kiểu đặc thù hoặc generated keys của driver sản phẩm.

## 12. Kiểm tra khả năng schema khi ứng dụng khởi động

Có thể kiểm tra ứng dụng đang kết nối đúng database và có các khả năng cần thiết thông qua lịch sử migration, metadata hoặc các kiểm tra có kiểm soát.

Điều cần tránh là chỉ kiểm tra “kết nối được” rồi xem đó là bằng chứng mọi mapper tương thích. Một connection thành công không xác nhận các cột, quyền và dữ liệu mà release cần đã sẵn sàng.

Cũng không nên buộc số phiên bản schema bằng đúng số release nếu thiết kế cho phép nhiều release cùng chạy trên một schema mở rộng.

Nếu một tính năng mới được bật sau migration dữ liệu, kiểm tra khả năng thực thi và trạng thái backfill trước khi cho đường gọi đó phục vụ. Một feature flag chỉ có ích nếu mọi đường truy cập liên quan thực sự tuân theo nó.

Khi ứng dụng không đáp ứng điều kiện hỗ trợ, cần thể hiện lỗi hoặc trạng thái vận hành rõ ràng theo thiết kế triển khai, thay vì phục vụ rồi trả lỗi SQL ngẫu nhiên cho người dùng.

## 13. Cache và session cũng mang theo hợp đồng phiên bản

Migration chạy ngoài mapper không tự kích hoạt invalidation cache MyBatis theo các statement ghi.

Các tình huống cần kiểm tra:

- Kết quả cache còn chứa dữ liệu trước backfill.
- DTO được serialization thay đổi giữa các release.
- Provider cache dùng chung giữa các instance lưu đối tượng không tương thích lớp mới.
- Cùng statement ID và SQL nhưng result mapping hoặc ý nghĩa dữ liệu đã thay đổi.
- Session hoặc transaction dài vẫn sử dụng mô hình và SQL của release cũ.

Cache key không tự có một nhãn phiên bản domain hoặc schema theo mọi thay đổi của ứng dụng. Khi dùng cache dùng chung xuyên release, cần có chính sách phiên bản, chuyển đổi hoặc invalidation phù hợp với provider.

Không coi việc xóa cache là cách thay thế cho migration dữ liệu. Xóa cache chỉ làm dữ liệu được đọc lại; nếu schema hoặc dữ liệu vẫn không đáp ứng model mới, lỗi sẽ tái hiện.

## 14. Rollback ứng dụng và rollback schema là hai quyết định khác nhau

Một migration mở rộng thường có thể được giữ lại khi rollback ứng dụng: cột mới chưa dùng không nhất thiết phải bị xóa ngay.

Ngược lại, sau khi dữ liệu mới được ghi hoặc cấu trúc cũ bị loại bỏ, rollback về mã cũ có thể không còn an toàn. Những lý do gồm:

- Mã cũ không hiểu giá trị enum mới.
- Cột cũ còn tồn tại nhưng đã không được cập nhật.
- Mã cũ cần một cột đã bị xóa.
- Dữ liệu được chuyển đổi theo cách không đảo ngược đầy đủ.
- Writer cũ sẽ làm hỏng invariant mà reader mới đang dựa vào.

Do đó, mỗi bước cần xác định mục tiêu rollback còn được hỗ trợ. Không tự chạy một migration ngược phá dữ liệu chỉ vì ứng dụng mới gặp lỗi.

Có trường hợp cần sửa tiếp về phía trước bằng một release tương thích thay vì quay lại release cũ. Quyết định đó phải dựa trên trạng thái schema, dữ liệu và các writer hiện còn hoạt động.

## 15. Theo dõi rollout bằng bằng chứng có thể đối chiếu

Các dữ kiện vận hành hữu ích:

| Dữ kiện | Mục đích |
|---|---|
| Release/build ID của instance | Biết mapper và model nào đang xử lý request |
| Trạng thái migration và backfill | Phân biệt đã có cột với đã có dữ liệu đúng |
| Số instance và job theo phiên bản | Xác nhận còn phụ thuộc cũ hay không |
| Statement ID và loại lỗi | Khoanh vùng SQL cũ, mapping hoặc dữ liệu mới |
| Tỷ lệ null hoặc giá trị không hợp lệ sau mapping | Phát hiện lỗi im lặng ngoài exception |
| Tiến độ và invariant chuyển đổi | Quyết định khi nào được chuyển reader |
| Latency, lock wait và pool | Phát hiện tác động của migration lên workload |

Khi xuất hiện lỗi “column not found”, cần đối chiếu statement của release nào với schema nào. Khi xuất hiện lỗi enum hoặc chuyển đổi số, cần xem dữ liệu đã mở rộng miền giá trị ở thời điểm nào.

Một tên exception riêng lẻ thường không đủ để nhận biết đây là bug SQL mới hay một cặp phiên bản không được phép cùng tồn tại.

## 16. Quy trình thực hành cho một thay đổi mapper có migration

1. Mô tả hợp đồng cũ, hợp đồng mới và các writer/reader liên quan.
2. Phân loại thay đổi schema và miền dữ liệu có thể phá phiên bản cũ.
3. Thiết kế bước mở rộng giữ được đường gọi cũ.
4. Xây release chuyển tiếp cùng mapper XML, model và handler đồng bộ.
5. Backfill và xác nhận invariant dữ liệu theo nguồn có thẩm quyền.
6. Chuyển reader/writer theo ma trận đồng tồn tại đã kiểm thử.
7. Ghi rõ mục tiêu rollback còn hợp lệ sau mỗi bước.
8. Chỉ thu hẹp schema sau khi mọi phụ thuộc cũ đã được loại bỏ.

Tính tương thích cần được quản lý theo cả cấu trúc và ý nghĩa dữ liệu. Khi mapper, schema và các phiên bản ứng dụng có một lộ trình chuyển đổi rõ ràng, MyBatis tiếp tục giữ vai trò viết SQL tường minh mà không buộc việc triển khai phải đổi mọi thành phần trong cùng một thời điểm.