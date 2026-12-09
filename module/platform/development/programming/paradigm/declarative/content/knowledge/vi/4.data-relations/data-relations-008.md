# Giá trị thiếu, null và logic hai hoặc ba giá trị

## 1. Vì sao giá trị thiếu làm thay đổi ý nghĩa của điều kiện?

Trong nhiều bài toán, dữ liệu không phải lúc nào cũng có đủ mọi giá trị. Một khách hàng có thể chưa cung cấp ngày sinh; cảm biến có thể mất kết nối; một trường JSON có thể không xuất hiện; một giao dịch có thể chưa được xác định trạng thái. Khi đó, hệ thống phải phân biệt điều đã biết, điều được xác nhận là sai và điều chưa biết.

Vấn đề trở nên rõ khi viết điều kiện. Với một giá trị số đã biết, biểu thức `age >= 18` có thể cho kết quả đúng hoặc sai. Nếu `age` không có giá trị, ta không thể kết luận biểu thức đúng hay sai chỉ từ thông tin hiện có. SQL biểu diễn tình huống này bằng logic ba giá trị (three-valued logic), trong đó một điều kiện có thể là `TRUE`, `FALSE` hoặc `UNKNOWN`.

Để thiết kế đặc tả khai báo đáng tin cậy, cần hiểu rõ bốn khái niệm thường bị gộp làm một: trường bị thiếu, giá trị `NULL`, kết quả logic `UNKNOWN` và giá trị mặc định. Chúng có thể liên quan, nhưng không đồng nghĩa.

## 2. Phân biệt missing, null, unknown và default

### Trường bị thiếu (missing)

Trường bị thiếu nghĩa là cấu trúc đầu vào không cung cấp thuộc tính đó. Ví dụ, một đối tượng JSON không có khóa `birthDate`:

```json
{
  "customerId": "C-104",
  "name": "An"
}
```

Ta chỉ biết nguồn dữ liệu không gửi trường này. Không thể tự suy ra khách hàng không có ngày sinh, chưa biết ngày sinh hay không muốn tiết lộ ngày sinh. Ý nghĩa phụ thuộc hợp đồng dữ liệu.

### Giá trị null

`null` là một giá trị đánh dấu được định dạng hoặc hệ thống quy định. Ví dụ:

```json
{
  "customerId": "C-104",
  "name": "An",
  "birthDate": null
}
```

Ở đây thuộc tính `birthDate` có mặt và mang giá trị null. Hợp đồng có thể quy định null nghĩa là chưa biết, không áp dụng hoặc đã được xóa. Nếu không định nghĩa rõ, các thành phần khác nhau có thể hiểu khác nhau.

Trong bảng quan hệ SQL, schema quy định cột nào tồn tại. Một hàng có thể chứa `NULL` trong cột cho phép null. Khái niệm “cột bị thiếu” thường xuất hiện ở tầng nhận dữ liệu như JSON, CSV hoặc API; tầng nạp dữ liệu có thể từ chối trường thiếu, gán mặc định hoặc chuyển nó thành SQL NULL.

### UNKNOWN là kết quả logic

`UNKNOWN` không nhất thiết là một giá trị dữ liệu được lưu trong cột. Nó là một trạng thái chân trị xuất hiện khi một điều kiện không thể được xác định là đúng hay sai từ thông tin hiện có.

Ví dụ trong SQL:

```sql
NULL = 10       -- UNKNOWN
NULL = NULL     -- UNKNOWN
NULL > 0        -- UNKNOWN
```

Một `NULL` trong cột có thể khiến phép so sánh tạo ra `UNKNOWN`. Nhưng không phải mọi null đều phải mang nghĩa “không biết”: một cột có thể dùng null để biểu diễn “không áp dụng”. Khi đó, ý nghĩa nghiệp vụ của null cần được quy định riêng.

### Giá trị mặc định (default)

Giá trị mặc định là giá trị được hệ thống gán khi đầu vào thiếu hoặc khi người dùng không chỉ định giá trị, theo một quy tắc đã định nghĩa. Ví dụ, một API có thể gán `pageSize = 20` nếu trường `pageSize` bị bỏ qua.

Giá trị mặc định là một giá trị cụ thể, không phải một trạng thái chưa biết. Khi hệ thống thay null bằng 0, chuỗi rỗng hoặc ngày hiện tại, nó đã đưa ra một quyết định nghiệp vụ. Việc đó có thể hợp lý, nhưng cần chủ ý và được ghi trong hợp đồng.

### Bảng so sánh

| Trạng thái | Điều hệ thống biết | Ví dụ | Câu hỏi cần làm rõ |
| --- | --- | --- | --- |
| Missing | Trường không được gửi | JSON không có `birthDate` | Bỏ qua, từ chối hay áp dụng mặc định? |
| Null | Trường có mặt với giá trị null | `birthDate: null` | Null nghĩa là chưa biết, không áp dụng hay đã xóa? |
| Unknown | Không xác định được chân trị của điều kiện | `birthDate < today` khi ngày sinh null | Có cần thêm dữ liệu để kết luận không? |
| Default | Hệ thống đã gán một giá trị cụ thể | `pageSize = 20` | Mặc định được áp dụng trong trường hợp nào? |

## 3. Logic hai giá trị (two-valued logic)

Trong logic cổ điển hai giá trị, mỗi mệnh đề chỉ có một trong hai trạng thái:

- `TRUE`: mệnh đề đúng.
- `FALSE`: mệnh đề sai.

Phủ định, hội và tuyển được xác định bằng bảng chân trị:

| A | NOT A |
| --- | --- |
| TRUE | FALSE |
| FALSE | TRUE |

| A | B | A AND B |
| --- | --- | --- |
| TRUE | TRUE | TRUE |
| TRUE | FALSE | FALSE |
| FALSE | TRUE | FALSE |
| FALSE | FALSE | FALSE |

| A | B | A OR B |
| --- | --- | --- |
| TRUE | TRUE | TRUE |
| TRUE | FALSE | TRUE |
| FALSE | TRUE | TRUE |
| FALSE | FALSE | FALSE |

Mô hình hai giá trị phù hợp khi mọi điều kiện luôn có thể được xác định đúng hoặc sai. Ví dụ, một biến Boolean bắt buộc có giá trị và được xác thực ở biên dữ liệu có thể dùng logic hai giá trị trong phần nghiệp vụ.

Trong ngôn ngữ lập trình, kiểu `boolean` thường chỉ có `true` và `false`. Nếu dữ liệu có thể thiếu, chương trình phải biểu diễn trạng thái đó riêng, chẳng hạn `Optional<Boolean>`, `Maybe<Boolean>` hoặc một kiểu liệt kê có ba trạng thái. Nếu tự động chuyển thiếu thành `false`, chương trình đã chọn chính sách “không có thông tin thì coi là sai”; chính sách này không đúng với mọi miền nghiệp vụ.

## 4. Logic ba giá trị (three-valued logic)

SQL mở rộng logic điều kiện để xử lý null bằng ba trạng thái:

- `TRUE`: điều kiện được xác định là đúng.
- `FALSE`: điều kiện được xác định là sai.
- `UNKNOWN`: không thể kết luận đúng hay sai.

Khi một toán hạng là `NULL`, phép so sánh thông thường thường trả `UNKNOWN`. Ví dụ, `salary > 50000` là unknown nếu salary null. `UNKNOWN` không giống `FALSE`: nó thể hiện thiếu thông tin để kết luận.

### Bảng chân trị của NOT

| A | NOT A |
| --- | --- |
| TRUE | FALSE |
| FALSE | TRUE |
| UNKNOWN | UNKNOWN |

Phủ định một điều chưa biết vẫn là điều chưa biết. Nếu không biết một người đủ tuổi hay không, phủ định mệnh đề “người đó đủ tuổi” cũng không cho biết người đó chưa đủ tuổi.

### Bảng chân trị của AND

| A | B | A AND B |
| --- | --- | --- |
| TRUE | TRUE | TRUE |
| TRUE | FALSE | FALSE |
| TRUE | UNKNOWN | UNKNOWN |
| FALSE | TRUE | FALSE |
| FALSE | FALSE | FALSE |
| FALSE | UNKNOWN | FALSE |
| UNKNOWN | TRUE | UNKNOWN |
| UNKNOWN | FALSE | FALSE |
| UNKNOWN | UNKNOWN | UNKNOWN |

Một điều kiện hội là false nếu ít nhất một vế chắc chắn false. Vì thế `FALSE AND UNKNOWN` cho `FALSE`: dù chưa biết vế thứ hai, toàn bộ điều kiện không thể đúng.

### Bảng chân trị của OR

| A | B | A OR B |
| --- | --- | --- |
| TRUE | TRUE | TRUE |
| TRUE | FALSE | TRUE |
| TRUE | UNKNOWN | TRUE |
| FALSE | TRUE | TRUE |
| FALSE | FALSE | FALSE |
| FALSE | UNKNOWN | UNKNOWN |
| UNKNOWN | TRUE | TRUE |
| UNKNOWN | FALSE | UNKNOWN |
| UNKNOWN | UNKNOWN | UNKNOWN |

Một điều kiện tuyển là true nếu ít nhất một vế chắc chắn true. Vì vậy `TRUE OR UNKNOWN` vẫn cho `TRUE`.

## 5. SQL xử lý UNKNOWN trong WHERE và HAVING như thế nào?

Trong SQL, điều kiện `WHERE` chỉ giữ lại hàng khi biểu thức điều kiện có kết quả `TRUE`. Hàng có kết quả `FALSE` hoặc `UNKNOWN` đều bị loại.

Giả sử bảng `employees` có các hàng:

| employee_id | salary |
| --- | ---: |
| 1 | 60000 |
| 2 | 40000 |
| 3 | NULL |

Truy vấn:

```sql
SELECT employee_id
FROM employees
WHERE salary > 50000;
```

Kết quả chỉ có nhân viên 1. Với nhân viên 2, biểu thức là false. Với nhân viên 3, biểu thức là unknown nên không được chọn.

Điều tương tự áp dụng cho `HAVING`: chỉ nhóm có điều kiện HAVING là true mới được giữ lại. Một nhóm có kết quả tổng hợp hoặc điều kiện phụ thuộc null có thể bị loại vì unknown.

Điểm cần nhớ: bị loại khỏi kết quả `WHERE` không có nghĩa dữ liệu đã được chứng minh là sai. Nó có thể chỉ chưa đủ thông tin để xác định điều kiện.

## 6. Kiểm tra NULL phải dùng IS NULL

Một lỗi phổ biến là so sánh null bằng toán tử bằng:

```sql
-- Không kiểm tra được null như mong muốn:
WHERE manager_id = NULL

-- Cách đúng:
WHERE manager_id IS NULL

-- Kiểm tra giá trị không null:
WHERE manager_id IS NOT NULL
```

Vì `NULL = NULL` cho `UNKNOWN`, biểu thức `manager_id = NULL` không trở thành true ở các hàng null. `IS NULL` và `IS NOT NULL` là các phép kiểm tra chuyên biệt trả về true hoặc false.

Nếu cần so sánh hai giá trị theo cách coi hai null là bằng nhau, một số hệ quản trị hỗ trợ `IS NOT DISTINCT FROM` và `IS DISTINCT FROM`. Đây là cú pháp chuẩn SQL được nhiều hệ quản trị hỗ trợ; một số hệ dùng toán tử riêng như `<=>`. Hãy kiểm tra dialect đang dùng.

## 7. Bẫy NOT IN khi tập con chứa NULL

`NOT IN` có thể tạo ra kết quả bất ngờ nếu danh sách hoặc truy vấn con có chứa null.

Ví dụ:

```sql
SELECT customer_id
FROM customers
WHERE customer_id NOT IN (
    SELECT customer_id
    FROM blocked_customers
);
```

Nếu truy vấn con trả về một giá trị null và không có giá trị nào khớp với `customer_id` hiện tại, phép kiểm tra `NOT IN` có thể trở thành `UNKNOWN`. Hàng đó bị loại khỏi `WHERE`, dù khách hàng không khớp với mã bị chặn nào đã biết.

Một cách diễn đạt thường an toàn hơn là `NOT EXISTS`:

```sql
SELECT c.customer_id
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM blocked_customers AS b
    WHERE b.customer_id = c.customer_id
);
```

`NOT EXISTS` hỏi có hàng nào thỏa điều kiện tương quan hay không. Giá trị null trong một hàng của bảng chặn không tự làm toàn bộ phép kiểm tra thành unknown. Tuy nhiên, cần quyết định riêng cách xử lý `c.customer_id` null: phép so sánh với nó không true, nên `NOT EXISTS` có thể trả true. Nếu không muốn khách hàng thiếu mã được đưa vào kết quả, hãy thêm `c.customer_id IS NOT NULL`.

## 8. NULL trong JOIN, GROUP BY và hàm tổng hợp

### JOIN

Điều kiện nối chỉ ghép các hàng khi điều kiện `ON` là true. Nếu so sánh khóa nối tạo ra unknown do null, hai hàng không được xem là khớp.

```sql
SELECT o.order_id, c.customer_name
FROM orders AS o
LEFT JOIN customers AS c
  ON o.customer_id = c.customer_id;
```

Với `LEFT JOIN`, đơn hàng không tìm được khách hàng khớp vẫn xuất hiện; các cột lấy từ phía `customers` được điền null. Null ở kết quả này có thể có nghĩa “không tìm thấy hàng tương ứng”, khác với null vốn đã có trong cột tên khách hàng của một hàng khớp. Nếu ứng dụng cần phân biệt, nên chọn thêm khóa định danh của phía phải để xác định có hàng khớp hay không.

### GROUP BY và DISTINCT

Trong SQL, các hàng có null ở cùng tổ hợp cột nhóm thường được gom vào cùng một nhóm. Tương tự, `DISTINCT` loại các bản sao theo quy tắc so sánh của SQL, trong đó các null được xem là không phân biệt để loại trùng. Điều này khác với phép so sánh `NULL = NULL`, vốn cho unknown.

Nói cách khác, cách xử lý null phụ thuộc loại phép toán. Không thể lấy quy tắc của toán tử `=` rồi suy ra hành vi của `GROUP BY`, `DISTINCT` hay phép kiểm tra null.

### COUNT, SUM, AVG, MIN và MAX

Các hàm tổng hợp SQL thường bỏ qua giá trị null ở biểu thức đầu vào:

- `COUNT(*)` đếm tất cả hàng.
- `COUNT(column)` đếm hàng có `column` không null.
- `SUM(column)`, `AVG(column)`, `MIN(column)` và `MAX(column)` bỏ qua giá trị null trong cột đó.
- Nếu không có giá trị không null để tổng hợp, `SUM`, `AVG`, `MIN` và `MAX` thường trả null; `COUNT` trả 0.

Ví dụ:

```sql
SELECT
    COUNT(*) AS row_count,
    COUNT(bonus) AS known_bonus_count,
    SUM(bonus) AS total_bonus
FROM employees;
```

`row_count` đếm cả hàng có bonus null. `known_bonus_count` chỉ đếm hàng có bonus đã biết. `total_bonus` cộng các bonus không null. Nếu nghiệp vụ cần coi bonus chưa biết là 0, có thể dùng `COALESCE`, nhưng phải chắc chắn đây là quy tắc đúng.

## 9. COALESCE và rủi ro khi biến UNKNOWN thành giá trị cụ thể

`COALESCE(a, b, ...)` trả về đối số đầu tiên không null. Nó thường được dùng để cung cấp giá trị thay thế:

```sql
SELECT COALESCE(bonus, 0) AS bonus_for_report
FROM employees;
```

Biểu thức này hữu ích khi báo cáo cần hiển thị 0 cho giá trị bonus null. Nhưng nếu null có nghĩa là “chưa được xác nhận”, việc đổi thành 0 có thể khiến báo cáo hiểu nhầm rằng đã xác nhận không có bonus.

Trước khi dùng `COALESCE`, cần trả lời:

1. Null đang biểu diễn trạng thái nghiệp vụ nào?
2. Giá trị thay thế có giữ nguyên ý nghĩa hay làm mất thông tin?
3. Có cần giữ thêm cờ `is_known` hoặc trạng thái nguồn không?
4. Giá trị thay thế chỉ dùng để hiển thị hay sẽ tham gia tính toán và quyết định?

Một phương án là giữ cả giá trị lẫn trạng thái:

```sql
SELECT
    bonus,
    CASE WHEN bonus IS NULL THEN 'UNKNOWN' ELSE 'KNOWN' END AS bonus_state
FROM employees;
```

Nhờ đó, tầng trình bày có thể hiển thị phù hợp mà tầng nghiệp vụ vẫn phân biệt được số 0 đã xác nhận và dữ liệu chưa biết.

## 10. Giá trị thiếu trong JSON, API và cấu hình

JSON phân biệt rõ một khóa không xuất hiện với khóa có giá trị null:

```json
{}
```

```json
{"region": null}
```

Trong API, hai dạng có thể mang ý nghĩa khác nhau:

- Không gửi `region`: không yêu cầu thay đổi trường này.
- Gửi `region: null`: yêu cầu xóa giá trị hoặc đặt trạng thái chưa biết, tùy hợp đồng.
- Gửi `region: "north"`: đặt giá trị cụ thể.

Đặc biệt trong API cập nhật một phần (PATCH), việc thiếu trường thường được hiểu là giữ nguyên, trong khi null có thể được hiểu là xóa. Tuy nhiên, đây là quy ước của API, không phải quy tắc chung tự động áp dụng cho mọi endpoint.

Với cấu hình desired state, cần xác định trường thiếu có dùng default hay giữ trạng thái hiện tại. Nếu controller coi missing và null là giống nhau, người dùng có thể không xóa được một trường hoặc vô tình ghi đè cấu hình. Schema và tài liệu API phải nói rõ quy tắc này.

## 11. Ba giá trị trong lập trình hàm và ngôn ngữ ứng dụng

Ngôn ngữ lập trình thông thường có Boolean hai giá trị. Để mô hình hóa thông tin chưa biết, có thể dùng kiểu dữ liệu bao ngoài:

```java
Optional<Boolean> approval = Optional.empty();
```

`Optional.empty()` biểu diễn không có kết quả Boolean. Nếu có giá trị, nó là `true` hoặc `false`. Cách biểu diễn này giữ được khác biệt giữa “chưa biết” và “đã xác nhận false”, nhưng cần quy định rõ khi chuyển sang SQL hoặc JSON.

Trong một số bài toán, dùng enum rõ nghĩa tốt hơn:

```java
enum ApprovalStatus {
    APPROVED,
    REJECTED,
    PENDING_REVIEW
}
```

Enum này tránh việc dùng null để gộp trạng thái chờ duyệt với trạng thái không đồng ý. Với nhiều trạng thái hơn, có thể dùng sealed type hoặc kiểu đại số để gắn dữ liệu bổ sung vào từng trường hợp.

Không nên chuyển mọi `UNKNOWN` thành `false` chỉ để vừa với Boolean. Nếu nghiệp vụ có trạng thái chưa biết, hãy giữ trạng thái đó trong mô hình cho đến khi có quy tắc xử lý rõ ràng.

## 12. Logic hai/ba giá trị trong lập trình logic và tri thức

Trong hệ logic, cần phân biệt **không có sự kiện** với **có sự kiện khẳng định điều ngược lại**. Một hệ thống có thể dùng giả định thế giới đóng (closed-world assumption): điều không thể suy ra từ cơ sở tri thức được coi là sai trong phạm vi đã định. Hệ khác có thể dùng giả định thế giới mở (open-world assumption): không có dữ kiện không đủ để kết luận sai.

Ví dụ, nếu cơ sở tri thức không có sự kiện `eligible(mai)`, có thể:

- Theo thế giới đóng: xem Mai không đủ điều kiện trong tập dữ liệu hiện có.
- Theo thế giới mở: xem trạng thái đủ điều kiện của Mai là chưa biết.

Đây là lựa chọn ngữ nghĩa, không chỉ là khác biệt cú pháp. Trong hệ thống có dữ liệu đến từ nhiều nguồn hoặc đồng bộ trễ, thế giới mở có thể phù hợp hơn. Trong một bảng dữ liệu được xem là đầy đủ theo phạm vi và thời điểm xác định, thế giới đóng có thể hợp lý.

Một số ngôn ngữ và hệ tri thức có các dạng logic nhiều giá trị khác để biểu diễn unknown, inconsistent hoặc undefined. Không nên mặc định tất cả hệ logic đều dùng đúng bảng chân trị SQL; phải đọc ngữ nghĩa cụ thể của engine.

## 13. Ràng buộc: phải quyết định null có được phép tham gia nghiệm không

Trong mô hình constraint, một biến thường có miền giá trị rõ ràng. Nếu một thuộc tính có thể thiếu, cần quyết định cách biểu diễn trước khi tạo ràng buộc:

- Loại bỏ trạng thái thiếu khỏi miền và yêu cầu đầu vào phải đầy đủ.
- Dùng biến hiện diện (presence Boolean) để biểu diễn có/không có giá trị.
- Dùng biến trạng thái với các trường hợp `KNOWN`, `UNKNOWN`, `NOT_APPLICABLE`.
- Chỉ áp dụng một ràng buộc khi biến hiện diện hoặc trạng thái cho phép.

Ví dụ, một bài toán lập lịch có thời lượng chưa biết không thể tự coi thời lượng bằng 0. Có thể mô hình hóa `has_duration` và chỉ áp dụng ràng buộc thời gian khi `has_duration = true`; hoặc từ chối dữ liệu vì thời lượng là trường bắt buộc. Quyết định nào đúng phụ thuộc nghiệp vụ.

Solver thường yêu cầu mỗi ràng buộc được diễn giải theo ngữ nghĩa xác định của solver. Không nên mang trực tiếp khái niệm SQL UNKNOWN vào solver nếu chưa định nghĩa cách ánh xạ. Nếu bỏ qua một ràng buộc khi thiếu dữ liệu, phải đảm bảo việc đó không làm nghiệm trở nên hợp lệ một cách sai lệch.

## 14. Khi nào nên dùng hai giá trị, ba giá trị hoặc trạng thái tường minh?

| Mô hình | Nên dùng khi | Cần chú ý |
| --- | --- | --- |
| Boolean hai giá trị | Mọi điều kiện được xác định và dữ liệu bắt buộc đã được xác thực | Không tự ép missing thành false nếu chưa có quy tắc |
| Logic ba giá trị | Phép đánh giá có thể thiếu thông tin, như SQL với NULL | Phải hiểu cách UNKNOWN lan truyền qua NOT/AND/OR và bộ lọc |
| Trạng thái tường minh (enum/Option) | Miền nghiệp vụ có nhiều loại “không có giá trị” khác nhau | Cần thiết kế chuyển đổi rõ giữa API, lưu trữ và logic |

Một hướng thiết kế thường hiệu quả là dùng trạng thái tường minh ở ranh giới nghiệp vụ, sau đó chuyển sang Boolean hai giá trị khi đã xác định đầy đủ dữ liệu cần thiết. Nếu cần giữ thông tin chưa biết trong các phép tính, dùng kiểu hoặc logic hỗ trợ điều đó một cách có chủ ý.

## 15. Kiểm thử và kiểm tra các trường hợp thiếu dữ liệu

Đặc tả xử lý null cần được kiểm thử với nhiều trường hợp, không chỉ dữ liệu đầy đủ. Có thể dùng bảng kiểm tra sau:

| Tình huống | Điều cần xác minh |
| --- | --- |
| Trường không xuất hiện | Có bị từ chối, dùng default hay giữ trạng thái cũ? |
| Trường có null | Null được diễn giải theo đúng hợp đồng không? |
| Giá trị bằng 0 hoặc chuỗi rỗng | Có bị nhầm với null/missing không? |
| So sánh với null | Có dùng `IS NULL` hoặc phép kiểm tra tương ứng không? |
| NOT IN có null | Kết quả có bị UNKNOWN ngoài dự kiến không? |
| JOIN có khóa null | Có hiểu đúng hàng không khớp và null được thêm bởi outer join không? |
| COUNT(*) và COUNT(column) | Số lượng có đúng định nghĩa nghiệp vụ không? |
| COALESCE | Việc thay null có làm mất trạng thái chưa biết không? |
| Dữ liệu đến muộn | Trạng thái unknown có được cập nhật khi dữ liệu đến không? |

Kiểm thử thuộc tính có thể xác nhận các bất biến, ví dụ: nếu một trường là bắt buộc thì không đầu vào nào thiếu trường đó được chấp nhận; nếu null biểu thị chưa biết thì kết quả không được báo như một sự thật đã xác nhận. Kiểm thử tích hợp cần xác nhận cùng một trạng thái được diễn giải nhất quán qua JSON, API, lớp ứng dụng và cơ sở dữ liệu.

Khi thay đổi engine hoặc schema, nên chạy lại các ca kiểm thử liên quan đến null, vì các hệ quản trị có thể khác nhau ở một số chi tiết như cú pháp null-safe comparison, ràng buộc UNIQUE hoặc cách xử lý dữ liệu từ connector.

## 16. Quy trình thiết kế trường có thể thiếu

Khi thêm một trường có thể không có giá trị, hãy thực hiện các bước sau:

1. Xác định trường có bắt buộc hay không và ở thời điểm nào.
2. Phân biệt trường bị bỏ qua với trường được gửi null.
3. Ghi rõ ý nghĩa nghiệp vụ của null: chưa biết, không áp dụng, bị ẩn, chưa tính hay đã xóa.
4. Quy định giá trị mặc định và trường hợp áp dụng mặc định.
5. Xác định phép so sánh, lọc, nối, nhóm và tổng hợp sẽ xử lý trạng thái đó ra sao.
6. Chọn Boolean, ba giá trị hoặc enum/Option phù hợp cho logic ứng dụng.
7. Kiểm thử các trạng thái missing/null/known và đường chuyển đổi giữa các hệ thống.
8. Theo dõi tỷ lệ giá trị thiếu và phát hiện thay đổi bất thường từ nguồn dữ liệu.

## Kết luận

Missing mô tả trường không được cung cấp; null là một dấu hiệu dữ liệu được định nghĩa bởi hệ thống; unknown là kết quả logic khi chưa thể kết luận; default là giá trị cụ thể do quy tắc gán vào. Logic hai giá trị chỉ có true và false, còn SQL dùng thêm unknown để xử lý phép đánh giá liên quan đến NULL.

Thiết kế tốt cần giữ được ý nghĩa nghiệp vụ của dữ liệu thiếu. Hãy quy định rõ cách xử lý ở đầu vào, biểu thức, truy vấn, luật, ràng buộc và API; tránh tự động coi unknown là false hoặc null là 0. Khi trạng thái được mô hình hóa minh bạch và được kiểm thử qua các tầng, đặc tả khai báo sẽ tạo ra kết quả nhất quán và dễ giải thích hơn.
