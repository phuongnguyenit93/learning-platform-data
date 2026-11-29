# Rà soát thay đổi khi sinh lại từ lược đồ mới

Sinh lại mã MyBatis từ một lược đồ mới không phải thao tác thay file rồi biên dịch. Một cột mới có thể làm câu `INSERT` thay đổi; một cột đổi tên có thể ảnh hưởng mapper viết tay; một kiểu số thay đổi có thể giữ nguyên kiểu Java nhưng làm thay đổi miền giá trị và quy tắc làm tròn.

Mục tiêu của việc rà soát là giải thích được từng thay đổi quan trọng từ migration đến model, mapper, SQL và hành vi ứng dụng. MyBatis Generator giúp tạo mã lặp lại; nhóm phát triển vẫn phải xác nhận mã mới tương thích với dữ liệu, hợp đồng giao tiếp và cách triển khai thực tế.

## 1. Ba thứ phải được so sánh cùng nhau

Một đợt tái sinh có ít nhất ba lớp thay đổi:

```text
Migration hoặc schema mới
            |
            v
Đầu ra generator: Java, XML, mã hỗ trợ truy vấn
            |
            v
Mã sử dụng: service, adapter, DTO, mapper viết tay, kiểm thử
```

Chỉ đọc diff của lớp model sẽ bỏ qua phần SQL. Chỉ đọc SQL sẽ bỏ qua cách ứng dụng tạo đối tượng đầu vào hoặc xử lý kết quả. Chỉ thấy build thành công không chứng minh các luồng cập nhật, default, tenant và giao dịch vẫn đúng.

Một nguyên tắc hữu ích là:

> Mỗi thay đổi schema phải có ảnh hưởng đã được giải thích; mỗi thay đổi đầu ra đáng kể phải có nguyên nhân đã được xác định.

Nếu generator xóa một phương thức nhưng migration không thay khóa hoặc cấu hình liên quan, chưa nên coi đó là thay đổi bình thường.

## 2. Cố định đầu vào trước khi tạo diff

Để biết diff do schema gây ra, cần xác định các đầu vào:

| Đầu vào | Thông tin cần giữ |
|---|---|
| Schema | Phiên bản migration hoặc snapshot đã biết |
| Generator | Phiên bản công cụ và cách chạy |
| Runtime đầu ra | Chẳng hạn MyBatis cổ điển/XML hoặc Dynamic SQL |
| JDBC driver | Phiên bản driver dùng để introspect metadata |
| Cấu hình | Bảng, schema, package, kiểu model, override và plugin |
| Môi trường build | JDK và các điều kiện ảnh hưởng đầu ra |

Không nên vừa đổi schema, vừa nâng generator, đổi driver và đổi quy tắc naming trong cùng một diff lớn nếu có thể tách được. Khi nhiều trục thay đổi cùng lúc, rất khó biết một property biến mất do rename cột, do runtime mới hay do generator đang đọc nhầm schema.

Nếu bắt buộc nâng công cụ cùng đợt, có thể tạo một mốc đối chiếu bằng cách chạy công cụ mới trên schema cũ trước. Khi đó phần thay đổi do công cụ được tách khỏi phần thay đổi do schema.

## 3. Chuẩn bị một baseline đáng tin

Trước khi sinh lại:

1. Xác định mã sinh hiện tại tương ứng với schema và cấu hình nào.
2. Ghi nhận các chỉnh sửa chưa được lưu trong hệ thống quản lý phiên bản để không ghi đè nhầm.
3. Phân biệt thư mục generator sở hữu và các file viết tay.
4. Xác nhận phạm vi bảng dự kiến bị ảnh hưởng.
5. Chuẩn bị database hoặc schema kiểm thử được dựng từ migration đã xác định.

Không dùng một database phát triển đã được sửa tay nhiều lần nhưng không thể tái tạo làm nguồn sự thật duy nhất. Generator có thể đọc schema đó rất thành công và tạo ra đầu ra không tương ứng với migration mà hệ thống sẽ triển khai.

Cũng không xóa toàn bộ một thư mục nguồn chỉ để “làm sạch” khi chưa biết trong đó có file tùy chỉnh hay không. Đầu ra tạm riêng hoặc một checkout có kiểm soát giúp việc đối chiếu rõ hơn.

## 4. Sinh vào đầu ra kiểm soát trước khi thay bản đang dùng

Một quy trình an toàn về mặt kỹ thuật có dạng:

```text
Schema cũ + cấu hình đã cố định
              |
              v
     Baseline có thể giải thích
              |
Schema mới + cùng cấu hình
              |
              v
       Đầu ra mới biệt lập
              |
              v
     So sánh file và nội dung
              |
              v
Cập nhật mã sử dụng + kiểm thử
              |
              v
 Chấp nhận đầu ra và kế hoạch triển khai
```

Không dựa hoàn toàn vào merge để xác định thứ đã bị xóa. Nếu một file không còn được generator tạo ở schema mới nhưng bản cũ vẫn nằm trong cây nguồn, build có thể tiếp tục dùng file cũ và che giấu thay đổi.

Vì vậy, kiểm kê cả file thêm, sửa và không còn xuất hiện trong đầu ra mới. “Không thấy dòng bị xóa trong XML đã merge” không có nghĩa schema mới vẫn hỗ trợ chúng.

## 5. Ví dụ thay đổi lược đồ

Giả sử bảng `customer` thay đổi như sau:

| Thành phần | Trước | Sau |
|---|---|---|
| Tên hiển thị | `full_name VARCHAR(100)` | `display_name VARCHAR(150)` |
| Tenant | Chưa có | `tenant_id BIGINT NOT NULL` |
| Hạn mức | `credit_limit DECIMAL(10,2)` | `credit_limit DECIMAL(18,4)` |
| Xác minh email | Chưa có | `email_verified BOOLEAN NOT NULL DEFAULT FALSE` |
| Version | `version INTEGER` | `version BIGINT` |

Đây là tập thay đổi minh họa để phân tích. Cách migration thực hiện và mức tương thích phụ thuộc database, dữ liệu hiện có và chiến lược triển khai; không nên áp dụng một phép rename trực tiếp chỉ vì bảng trên trình bày tên cũ và tên mới cạnh nhau.

Một diff model có thể có hình dạng:

```diff
- private String fullName;
+ private String displayName;

+ private Long tenantId;
+ private Boolean emailVerified;

- private Integer version;
+ private Long version;

  private BigDecimal creditLimit;
```

Các kiểu Java thực tế phụ thuộc cấu hình và metadata mà generator nhận được. Điểm đáng chú ý là `creditLimit` có thể vẫn là `BigDecimal`: không có diff kiểu Java nhưng hành vi số học và phạm vi dữ liệu đã thay đổi.

## 6. Rà soát model: không chỉ đếm field mới

Với mỗi property, cần xem:

- Tên mới có đúng quy ước và đúng ý nghĩa không?
- Kiểu Java có chứa được toàn bộ miền giá trị của cột không?
- Dùng wrapper hay primitive có phù hợp với trạng thái chưa gán và giá trị `null` không?
- Getter, setter, constructor và lớp kế thừa có thay đổi không?
- Các cột BLOB hoặc khóa có làm thay đổi cấu trúc lớp không?
- Có dữ liệu nhạy cảm mới xuất hiện trong model được dùng ngoài lớp lưu trữ không?

Trong ví dụ:

- `fullName` đổi thành `displayName` yêu cầu xem lại mọi nơi đọc hoặc ghi property.
- `tenantId` là cột bắt buộc nhưng sự tồn tại của getter/setter không tạo ra chính sách tenant.
- `version` từ `Integer` sang `Long` có thể khiến phép so sánh, DTO hoặc mã chuyển đổi cần sửa.
- `creditLimit` cần kiểm thử scale và miền giá trị dù kiểu `BigDecimal` giữ nguyên.

Không thêm một phép ép `long` về `int` chỉ để build qua mà chưa kiểm tra miền giá trị. Nếu hợp đồng API vẫn dùng số nhỏ hơn, phải có quyết định kiểm tra giới hạn hoặc thay đổi hợp đồng phù hợp.

## 7. Rà soát statement XML hoặc SQL được sinh

Với runtime dùng XML, kiểm tra ít nhất các nhóm sau:

| Nhóm | Điểm cần xem |
|---|---|
| `resultMap` | Cột mới, property mới, khóa định danh và kiểu ánh xạ |
| Danh sách cột | Có thiếu, trùng hoặc còn tham chiếu tên cũ không |
| `SELECT` | Đọc dữ liệu nào, có thay đổi độ rộng kết quả không |
| `INSERT` | Danh sách cột, thứ tự giá trị, generated key và default |
| `UPDATE` | Phạm vi cột ghi, selective và điều kiện `WHERE` |
| `DELETE` | Điều kiện đích, khóa và các giới hạn bắt buộc |
| Điều kiện `ByExample` | Property hoặc tên cột đổi, hành vi khi điều kiện rỗng |

Một câu insert đầy đủ mới có thể chứa:

```sql
INSERT INTO customer (
    id,
    display_name,
    tenant_id,
    credit_limit,
    email_verified,
    version
)
VALUES (?, ?, ?, ?, ?, ?)
```

Phải đối chiếu vị trí placeholder với `ParameterMapping` hoặc biểu thức tham số tương ứng. Không chỉ nhìn danh sách cột mà bỏ qua cách ứng dụng tạo đối tượng truyền vào.

Nếu dùng runtime Dynamic SQL, cùng các câu hỏi vẫn áp dụng, nhưng cần xem mapper, metadata bảng/cột và mã DSL thay vì tìm một file XML không được runtime đó sinh.

## 8. Default database và giá trị `null` là thay đổi hành vi

Trong ví dụ, `email_verified` có default `FALSE`. Hai câu insert có ý nghĩa khác nhau:

```sql
INSERT INTO customer (display_name, tenant_id)
VALUES (?, ?)
```

```sql
INSERT INTO customer (
    display_name,
    tenant_id,
    email_verified
)
VALUES (?, ?, ?)
```

Ở câu đầu, database có thể áp dụng default vì cột bị bỏ khỏi danh sách insert. Ở câu thứ hai, nếu ứng dụng gán `NULL`, default thông thường không tự thay thế giá trị `NULL` được truyền vào; cột `NOT NULL` có thể làm câu lệnh thất bại.

Do đó cần kiểm tra:

- Luồng nào dùng insert đầy đủ, luồng nào dùng selective?
- Đối tượng mới được khởi tạo field như thế nào?
- Có cần để database quản lý default hay ứng dụng phải truyền giá trị rõ?
- Update đầy đủ có ghi đè các field chưa được gán không?
- Có luồng nào cần đặt một cột thành `NULL` có chủ đích không?

Không sửa bằng cách chuyển mọi thao tác sang selective một cách máy móc. Selective có hợp đồng riêng và có thể không biểu diễn được ý định xóa giá trị theo cách ứng dụng đang dùng.

## 9. Cột tenant mới không tự bảo vệ truy vấn

Sau tái sinh, model có thể chứa `tenantId`, insert có thể ghi cột đó, nhưng một phương thức theo khóa chính vẫn có thể tạo điều kiện:

```sql
WHERE id = ?
```

Nếu yêu cầu mới bắt buộc giới hạn tenant, cần xem toàn bộ đường đọc và ghi:

```sql
WHERE id = ?
  AND tenant_id = ?
```

Đây là thay đổi chính sách truy cập dữ liệu, không phải công việc tự hoàn thành chỉ nhờ generator.

Rà soát các đường sau:

- Đọc theo khóa chính.
- Cập nhật và xóa theo khóa chính.
- Truy vấn danh sách, count và báo cáo.
- Mapper viết tay hoặc lời gọi statement bằng chuỗi.
- Batch và các tác vụ nền.
- Cache hoặc ngữ cảnh truy vấn nếu ứng dụng có cơ chế tenant riêng.

Nguồn `tenantId` phải đến từ ngữ cảnh đã được xác định và kiểm tra, không mặc nhiên tin một giá trị client gửi chỉ vì DTO mới có field cùng tên.

## 10. Cột version mới hoặc đổi kiểu không tự tạo optimistic locking

Một generated update có thể tiếp tục là:

```sql
UPDATE customer
SET display_name = ?, version = ?
WHERE id = ?
```

Trong khi hợp đồng cần:

```sql
UPDATE customer
SET display_name = ?, version = version + 1
WHERE id = ?
  AND tenant_id = ?
  AND version = ?
```

Ngoài SQL, ứng dụng phải kiểm tra số dòng bị tác động và phản ứng khi không còn khớp version. Việc đổi `version` từ `INTEGER` sang `BIGINT` không bổ sung điều kiện hoặc logic đó.

Nếu nhóm dùng plugin hay mã tùy chỉnh để xử lý optimistic locking, cần kiểm tra nó vẫn nhận đúng tên property, kiểu và thứ tự tham số sau tái sinh. Không chỉ kiểm tra mapper do generator tạo mà bỏ qua thành phần đang sửa lời gọi lúc runtime.

## 11. Decimal có thể thay đổi mà Java không đổi

Với `credit_limit` từ `DECIMAL(10,2)` sang `DECIMAL(18,4)`, cả hai cấu hình có thể ánh xạ thành `BigDecimal`. Tuy nhiên, cần rà soát:

- Quy tắc làm tròn của ứng dụng có còn phù hợp không?
- Validation có cho phép bốn chữ số thập phân hay vẫn giới hạn hai?
- DTO, file xuất, message và hệ thống nhận có xử lý đúng scale không?
- Phép tính trung gian có dùng `double` hoặc kiểu hẹp hơn không?
- Database xử lý thế nào với giá trị có nhiều chữ số thập phân hơn cột cho phép?

Kiểm thử cả giá trị cũ lẫn giá trị tận dụng miền mới. Một bài kiểm thử chỉ dùng `100.00` có thể không phát hiện việc ứng dụng đang cắt mất hai chữ số thập phân mới được hỗ trợ.

Không kiểm tra `BigDecimal` chỉ bằng biểu diễn chuỗi nếu mục tiêu là giá trị số; đồng thời, nếu scale là một phần hợp đồng, cần kiểm tra nó rõ thay vì vô tình bỏ qua.

## 12. Rà soát mã không do generator quản lý

Sau khi biết diff đầu ra, tìm các điểm sử dụng liên quan:

| Khu vực | Rủi ro |
|---|---|
| Mapper viết tay | Còn tên cột cũ hoặc thiếu cột bắt buộc |
| Service | Dùng getter/setter cũ, giả định kiểu hoặc default cũ |
| Adapter DTO | Đổi tên hoặc kiểu lưu trữ bị truyền thẳng ra API |
| SQL provider | Tự nối hoặc xây dựng SQL theo schema cũ |
| `TypeHandler` | Không còn phù hợp với kiểu hoặc ngữ nghĩa cột |
| Plugin | Dựa vào tên property, cột hoặc đường dẫn nội bộ cũ |
| Batch | Giá trị bắt buộc thiếu trong một phần danh sách |
| Test fixture | Dữ liệu mẫu không thỏa schema mới |
| Báo cáo và tác vụ nền | Ít được chạy nhưng vẫn tham chiếu cấu trúc cũ |

Các lỗi tên phương thức Java thường được compiler phát hiện. Tên cột trong SQL, tên property trong OGNL và một số tham chiếu bằng chuỗi có thể chỉ lỗi khi đi qua nhánh runtime tương ứng.

Nếu DTO bên ngoài đã tách khỏi model lưu trữ, có thể giữ field API `fullName` và chuyển từ `row.getDisplayName()` trong adapter. Không cần tự đổi tên API chỉ vì cột database đổi tên; đó là hai hợp đồng cần được quản lý có chủ đích.

## 13. Kiểm tra marker, merge và file không còn được sinh

Một đợt tái sinh có thể tạo diff gây hiểu nhầm nếu workflow merge không được hiểu rõ:

- Phần generated được thay nhưng phần viết tay vẫn tham chiếu cột đã xóa.
- Một file cũ không còn được sinh vẫn còn trong source tree.
- Comment hoặc marker bị thay đổi làm công cụ không nhận diện đúng phần do nó sở hữu.
- Có hai XML resource cùng được đóng gói và cùng định nghĩa statement.
- Mã mới được sinh ra một thư mục nhưng build vẫn lấy thư mục cũ.

Vì vậy, ngoài diff nội dung, cần kiểm tra danh sách resource được đóng gói. Một build compile Java thành công không chứng minh MyBatis đang nạp đúng bản XML mới.

Không dọn diff bằng cách xóa toàn bộ comment hoặc marker một cách tùy tiện. Nếu cần giảm nhiễu như timestamp trong comment, thay đổi cấu hình theo một workflow đã được xác nhận, đồng thời kiểm tra ảnh hưởng tới việc tái sinh và merge.

## 14. Kiểm thử theo rủi ro thay đổi

Chọn kiểm thử theo ngữ nghĩa, không chỉ theo số dòng diff.

| Thay đổi | Kiểm thử có ý nghĩa |
|---|---|
| Rename cột | Đọc, insert và update qua cả mapper sinh và mapper viết tay |
| Thêm `tenant_id` | Tenant A không đọc hoặc sửa dữ liệu tenant B qua các đường liên quan |
| Thêm cột có default | Insert bỏ cột, insert truyền giá trị, insert truyền null theo hợp đồng |
| Đổi decimal | Giá trị sát giới hạn, scale mới và quy tắc làm tròn |
| Đổi kiểu version | Đọc/ghi giá trị vượt phạm vi kiểu cũ và kiểm tra xung đột |
| Đổi khóa | Chữ ký mapper, generated key và các điều kiện cập nhật/xóa |
| Đổi BLOB hoặc JSON | Handler, null, kích thước và round-trip dữ liệu |
| Thay cấu trúc model | Mọi constructor, adapter và đường serialize liên quan |

Nên dùng database và driver tương ứng với môi trường mục tiêu khi kiểm tra metadata, default, generated key hoặc kiểu dữ liệu đặc thù. Một database thay thế có thể giúp kiểm tra luồng cơ bản nhưng không chứng minh các đặc tính đó giống nhau.

Với SQL động, cần chạy các nhánh có và không có điều kiện. Một trường bị rename có thể chỉ xuất hiện trong `<if>` hoặc `<foreach>` ít được dùng.

## 15. Xác nhận mã mới và mã cũ có thể cùng tồn tại

Khi triển khai nhiều instance, có thể tồn tại đồng thời:

```text
Ứng dụng phiên bản cũ
Ứng dụng phiên bản mới
        |
        v
Cùng một database đang migration
```

Rename hoặc xóa cột trực tiếp có thể làm ứng dụng cũ thất bại ngay cả khi mã mới đã chạy đúng trong kiểm thử.

Một chiến lược mở rộng rồi thu hẹp thường gồm:

1. Thêm cấu trúc mới theo cách còn tương thích với mã cũ.
2. Chuyển hoặc backfill dữ liệu có kiểm chứng.
3. Thiết kế cách giữ dữ liệu cũ và mới đồng bộ trong giai đoạn hai phiên bản cùng ghi.
4. Triển khai mã đọc/ghi mới theo kế hoạch.
5. Xác nhận không còn consumer dùng cấu trúc cũ.
6. Loại bỏ cấu trúc cũ ở một đợt sau.

Nếu ứng dụng mới ghi hai cột nhưng ứng dụng cũ vẫn chỉ ghi cột cũ, chưa thể kết luận dữ liệu luôn đồng bộ. Cần có chiến lược phù hợp cho cả hai phía trong giai đoạn chuyển tiếp; chi tiết có thể nằm ở migration, cơ chế tương thích database hoặc trình tự triển khai.

Generator có thể nhìn thấy cả cột cũ và cột mới trong giai đoạn này. Không vì thế mà dùng một generated update ghi mọi cột từ một object chưa điền đầy đủ rồi làm mất dữ liệu chuyển tiếp.

## 16. Rà soát hiệu năng và cache khi hình dạng dữ liệu đổi

Thêm cột có thể làm câu select sinh rộng hơn dù ứng dụng chỉ cần vài trường. Với dữ liệu lớn hoặc BLOB, chi phí truyền và ánh xạ có thể thay đổi đáng kể.

Các điểm nên xem lại khi có liên quan:

- Có cần projection riêng thay vì đọc toàn model mới không?
- Điều kiện tenant mới đã có chỉ mục phù hợp với kiểu truy vấn chưa?
- Truy vấn count và phân trang có cùng bộ lọc không?
- Cấu trúc cache có chứa dữ liệu mà chính sách mới không còn cho phép chia sẻ không?
- Các cập nhật mới có làm mất hiệu lực cache theo đúng thiết kế không?

Không chạy tối ưu rộng chỉ vì generator tạo diff. Chọn những truy vấn có hình dạng, điều kiện hoặc lượng dữ liệu thực sự thay đổi, rồi xem kế hoạch thực thi và đo trong điều kiện phù hợp.

## 17. Mẫu ghi nhận kết quả review

Một bản ghi review ngắn có thể gồm:

```text
Schema đầu vào:
- Migration đích đã xác định.
- Database kiểm thử được dựng lại từ migration.

Công cụ:
- Generator, driver và cấu hình được cố định.
- Không thay runtime đầu ra trong đợt này.

Thay đổi có chủ đích:
- full_name -> display_name.
- Thêm tenant_id và email_verified.
- Mở rộng credit_limit và version.

Ảnh hưởng ứng dụng:
- Adapter giữ nguyên tên field API hiện có.
- Luồng đọc/ghi bắt buộc tenant được chuyển sang SQL phù hợp.
- Quy tắc version được kiểm tra lại.

Xác minh:
- Build và đóng gói XML đúng.
- Kiểm thử đọc/ghi/default/decimal/tenant/version đạt.
- Kiểm tra tương thích hai phiên bản theo kế hoạch triển khai.

Điểm chưa giải quyết:
- Liệt kê cụ thể; không thay bằng câu “cần kiểm tra thêm”.
```

Bản ghi nên nêu kết quả cuối cùng và những giả định còn ảnh hưởng quyết định triển khai. Không cần liệt kê mọi file getter/setter thay đổi nếu chúng đã được giải thích bởi một thay đổi model rõ ràng.

## 18. Những dấu hiệu cần dừng để làm rõ

- Số bảng hoặc file thay đổi nhiều hơn phạm vi migration dự kiến.
- Khóa chính hoặc phương thức theo khóa biến mất mà chưa có lý do.
- Kiểu Java thay đổi bất ngờ dù schema dường như không đổi.
- XML mới không xuất hiện trong artifact của ứng dụng.
- Đầu ra sinh lại còn lẫn file cũ mà không xác định được chủ sở hữu.
- SQL mới biên dịch được nhưng chưa có dữ liệu kiểm thử cho miền giá trị mới.
- Cột tenant/version xuất hiện nhưng chưa có quy tắc bắt buộc sử dụng.
- Kế hoạch rename/drop làm phiên bản ứng dụng cũ không còn hoạt động.

“Dừng” ở đây có nghĩa chưa chấp nhận đầu ra để triển khai cho đến khi nguyên nhân đã rõ. Không giải quyết bằng cách chỉnh tay vài dòng generated để che diff rồi tiếp tục; nếu cần tùy chỉnh bền vững, đưa nó vào cấu hình generator hoặc phần mã do nhóm sở hữu.

## 19. Tiêu chí hoàn tất một đợt tái sinh

Một đợt tái sinh có thể coi là sẵn sàng review và tích hợp khi:

- Schema đầu vào và công cụ có thể tái tạo.
- Danh sách file thêm, sửa và không còn sinh đã được đối chiếu.
- Diff Java và SQL đều được giải thích theo thay đổi schema.
- Mã viết tay và DTO liên quan đã được xử lý có chủ đích.
- Default, null, khóa, kiểu dữ liệu và điều kiện cập nhật đã được kiểm chứng theo rủi ro.
- Build thực sự sử dụng model, mapper và resource mới.
- Kế hoạch migration và triển khai không dựa vào giả định hai phiên bản không bao giờ cùng chạy.
- Không còn điểm chưa giải quyết có thể làm sai dữ liệu hoặc hợp đồng của ứng dụng.

Giá trị của generator nằm ở khả năng tạo lại phần lặp một cách nhất quán. Giá trị của việc rà soát là bảo đảm mỗi đầu ra mới vẫn thực hiện đúng những điều ứng dụng muốn đọc, ghi và cam kết với bên ngoài.