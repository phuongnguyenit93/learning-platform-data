# Tính đơn điệu khi bổ sung sự kiện đầu vào

## 1. Vì sao cần quan tâm đến tính đơn điệu?

Trong hệ thống khai báo, chương trình thường mô tả sự kiện và quy tắc để engine suy ra kết quả. Dữ liệu đầu vào có thể tăng dần: một đơn hàng mới được ghi nhận, một cạnh mới xuất hiện trong đồ thị, một sự kiện đến muộn hoặc một bản ghi được đồng bộ từ hệ thống khác.

Khi bổ sung dữ liệu, một câu hỏi quan trọng là: **những kết luận đã suy ra trước đó có còn đúng và được giữ lại không?** Nếu chỉ thêm sự kiện mà các kết luận cũ không bị rút lại, phép tính có tính đơn điệu (monotonic). Nếu một sự kiện mới có thể khiến kết luận cũ biến mất hoặc phải đổi, phép tính là không đơn điệu (non-monotonic).

Tính chất này ảnh hưởng đến cách thiết kế rule engine, truy vấn SQL, xử lý luồng sự kiện, cập nhật dữ liệu tăng dần và hệ thống phân tán. Nó giúp dự đoán liệu kết quả có thể được mở rộng dần hay cần cơ chế thu hồi, đồng bộ hoặc xác nhận rằng dữ liệu đã đầy đủ.

## 2. Định nghĩa hình thức

Gọi `D` là tập sự kiện đầu vào và `Q(D)` là tập kết luận mà truy vấn hoặc chương trình suy ra từ `D`.

Một truy vấn `Q` là đơn điệu nếu với mọi hai trạng thái dữ liệu `D` và `D'` thỏa mãn `D ⊆ D'`, ta luôn có:

\[
Q(D) \subseteq Q(D')
\]

Nói cách khác, khi chỉ bổ sung sự kiện, mọi kết luận đã có vẫn còn trong kết quả; hệ thống có thể tìm thêm kết luận mới.

Ví dụ:

```text
D  = { parent(mai, an) }
Q(D) = { ancestor(mai, an) }

D' = { parent(mai, an), parent(an, binh) }
Q(D') = { ancestor(mai, an), ancestor(an, binh), ancestor(mai, binh) }
```

Ta có `D ⊆ D'` và `Q(D) ⊆ Q(D')`. Kết luận `ancestor(mai, an)` không bị rút lại khi có thêm quan hệ cha mẹ.

Một truy vấn không đơn điệu có thể vi phạm quan hệ bao hàm:

```text
D  = { person(mai) }
Q(D) = { eligible(mai) }

D' = { person(mai), blocked(mai) }
Q(D') = { }
```

Khi thêm sự kiện `blocked(mai)`, kết luận `eligible(mai)` biến mất. Vì vậy, truy vấn không đơn điệu.

### Tính đơn điệu phụ thuộc cách định nghĩa đầu vào và đầu ra

Định nghĩa trên giả định:

- Đầu vào được mở rộng bằng cách thêm sự kiện; không có sự kiện nào bị xóa hoặc sửa.
- Kết quả được so sánh theo quan hệ bao hàm đã chọn, thường là tập hợp các fact.
- Ngữ nghĩa của quy tắc và phạm vi dữ liệu không thay đổi giữa hai lần đánh giá.

Nếu hệ thống cho phép xóa sự kiện, cập nhật giá trị, đổi schema hoặc thay đổi chính sách, kết quả có thể giảm ngay cả với chương trình đơn điệu theo mô hình chỉ thêm dữ liệu. Tính đơn điệu không có nghĩa kết quả bất biến trước mọi thay đổi; nó chỉ nói về một kiểu thay đổi đầu vào cụ thể.

## 3. Quy tắc dương trong Datalog thường có tính đơn điệu

Datalog biểu diễn tri thức bằng fact và rule. Một rule dương chỉ dùng các quan hệ tích cực ở phần điều kiện, không dùng phủ định hay phép kiểm tra vắng mặt.

Ví dụ:

```prolog
parent(mai, an).
parent(an, binh).

ancestor(X, Y) :- parent(X, Y).
ancestor(X, Z) :- parent(X, Y), ancestor(Y, Z).
```

Hai rule nói rằng:

1. Nếu X là cha/mẹ của Y thì X là tổ tiên của Y.
2. Nếu X là cha/mẹ của Y và Y là tổ tiên của Z thì X là tổ tiên của Z.

Khi thêm một fact `parent`, engine có thể suy ra thêm quan hệ `ancestor`. Các quan hệ tổ tiên đã được chứng minh trước đó vẫn đúng trong cơ sở tri thức mở rộng.

Những cấu trúc thường bảo toàn tính đơn điệu trong ngữ nghĩa tập hợp gồm:

- **Selection:** lọc các fact theo điều kiện chỉ phụ thuộc vào fact hiện có.
- **Projection:** chọn một số thuộc tính của fact.
- **Join:** kết hợp các fact có khóa hoặc thuộc tính khớp.
- **Union:** hợp nhất các kết quả.
- **Existential query:** kết luận rằng tồn tại một fact hoặc một đường suy diễn phù hợp.
- **Đệ quy dương:** lặp áp dụng rule dương để tìm thêm kết luận.

Ví dụ, nếu một đồ thị chỉ được bổ sung cạnh, tập đỉnh có thể đi tới từ một đỉnh nguồn chỉ tăng lên. Khi có thêm cạnh mới, engine có thể tìm thêm đường đi và đỉnh có thể tới; đường đi đã biết không bị mất chỉ vì cạnh mới xuất hiện.

## 4. Vì sao đệ quy dương vẫn đơn điệu?

Các rule đệ quy có thể được hiểu như một phép biến đổi trên tập fact. Engine bắt đầu từ các fact đã biết, áp dụng rule để sinh fact mới, rồi lặp lại cho đến khi không còn fact mới.

Với một chương trình Datalog dương, toán tử sinh fact mới có tính đơn điệu: nếu tập fact đầu vào tăng, các fact có thể suy ra không giảm. Quá trình lặp tiến đến điểm bất động nhỏ nhất (least fixed point) của hệ rule.

```text
Fact ban đầu
    |
    v
Áp dụng các rule dương
    |
    v
Thêm fact suy ra mới
    |
    v
Không còn fact mới? ---- Không ----> Lặp lại
    |
   Có
    v
Điểm bất động: kết quả suy diễn
```

Với miền dữ liệu hữu hạn và Datalog cổ điển không có function symbol tạo ra giá trị mới vô hạn, số fact có thể suy ra là hữu hạn nên quá trình lặp sẽ dừng. Nếu ngôn ngữ mở rộng cho phép sinh term hoặc giá trị mới không giới hạn, tính kết thúc cần được xem xét riêng.

Điểm bất động mô tả kết quả của một lần đánh giá trên cơ sở dữ liệu hiện tại. Khi thêm fact mới, engine có thể tiếp tục suy diễn để mở rộng kết quả. Nếu hệ thống hỗ trợ cập nhật tăng dần, nó không nhất thiết phải tính lại toàn bộ từ đầu.

## 5. Ví dụ: truy vấn đường đi trong đồ thị

Giả sử có các fact cạnh:

```prolog
edge(a, b).
edge(b, c).

reachable(X, Y) :- edge(X, Y).
reachable(X, Z) :- edge(X, Y), reachable(Y, Z).
```

Ban đầu engine suy ra:

```text
reachable(a, b)
reachable(b, c)
reachable(a, c)
```

Nếu thêm `edge(c, d)`, kết quả có thêm:

```text
reachable(c, d)
reachable(b, d)
reachable(a, d)
```

Các quan hệ cũ vẫn còn. Đây là ví dụ điển hình của truy vấn đệ quy dương đơn điệu.

Tính đơn điệu hữu ích trong các bài toán:

- Tìm tất cả nút có thể tiếp cận trong đồ thị.
- Suy ra quan hệ tổ tiên, phụ thuộc hoặc phân cấp.
- Tính tập người dùng được cấp quyền từ các quan hệ cấp quyền tích cực.
- Lan truyền nhãn hoặc thuộc tính qua các cạnh.
- Tổng hợp tri thức từ nhiều nguồn fact chỉ bổ sung.

## 6. Phủ định và kiểm tra sự vắng mặt làm mất tính đơn điệu

Một rule có phủ định thường hỏi rằng một fact nào đó **không tồn tại**:

```prolog
eligible(X) :- person(X), not blocked(X).
```

Rule nói rằng X đủ điều kiện nếu X là người và không có fact `blocked(X)`.

Với dữ liệu hiện tại:

```prolog
person(mai).
```

engine có thể suy ra `eligible(mai)`. Nhưng khi một nguồn khác gửi thêm:

```prolog
blocked(mai).
```

kết luận `eligible(mai)` phải bị rút lại. Bổ sung đầu vào đã làm kết quả giảm, nên truy vấn không đơn điệu.

### Phủ định theo giả định thế giới đóng

Nhiều hệ rule dùng giả định thế giới đóng (closed-world assumption): nếu không thể tìm thấy fact trong cơ sở tri thức đang xét, hệ thống xem điều đó là không đúng trong phạm vi cơ sở tri thức ấy.

Giả định này hữu ích khi dữ liệu được xem là đầy đủ cho một phạm vi và thời điểm xác định. Ví dụ, danh sách nhân viên bị khóa đã được đồng bộ đầy đủ cho ngày làm việc hiện tại. Nếu không có `blocked(user)`, hệ thống có thể xem người đó không bị khóa trong snapshot đó.

Trong hệ thống nhận sự kiện liên tục, không tìm thấy fact có thể chỉ có nghĩa là sự kiện chưa đến. Nếu hệ thống kết luận quá sớm, một sự kiện đến muộn có thể làm kết luận trước đó sai.

### Phủ định như thất bại trong Prolog

Trong Prolog, `\+ Goal` thường được hiểu là negation as failure: mục tiêu `Goal` thất bại thì phép phủ định thành công. Đây không giống phủ định cổ điển trong logic với bằng chứng tường minh rằng mệnh đề đối lập đúng.

Ví dụ, `\+ blocked(mai)` có thể thành công vì engine hiện không tìm thấy fact `blocked(mai)`. Nếu fact đó được nạp sau, truy vấn có thể cho kết quả khác. Vì thế, cần hiểu phạm vi dữ liệu và thứ tự nạp fact khi dùng negation as failure.

## 7. Closed-world và open-world dẫn đến kết luận khác nhau

Hai giả định này trả lời câu hỏi: không có fact thì ta được phép kết luận điều gì?

| Giả định | Khi không tìm thấy fact | Bối cảnh thường gặp |
| --- | --- | --- |
| Closed-world | Xem là false trong phạm vi cơ sở tri thức được coi là đầy đủ | CSDL nghiệp vụ có snapshot và phạm vi xác định |
| Open-world | Chưa biết; có thể còn nguồn khác hoặc dữ liệu chưa đến | Knowledge graph, tích hợp nhiều nguồn, tri thức chưa đầy đủ |

Ví dụ, không có fact `hasLicense(mai)`:

- Theo closed-world, hệ thống có thể xem Mai chưa có giấy phép trong danh mục đã đồng bộ.
- Theo open-world, hệ thống chỉ biết chưa có bằng chứng về giấy phép của Mai.

Đây là khác biệt nghiệp vụ quan trọng. “Chưa có bằng chứng” không phải lúc nào cũng đồng nghĩa “đã xác nhận không có”. Khi cấp quyền, từ chối giao dịch hoặc quyết định an toàn, cần quy định rõ trạng thái unknown được xử lý như thế nào.

## 8. Phủ định phân tầng giúp xác định thứ tự đánh giá

Một số hệ Datalog hỗ trợ stratified negation (phủ định phân tầng). Ý tưởng là chia rule thành các tầng sao cho quan hệ bị phủ định ở một rule đã được tính xong ở tầng thấp hơn trước khi tầng cao hơn dùng kết quả phủ định.

Ví dụ:

```prolog
person(mai).
person(an).
blocked(an).

eligible(X) :- person(X), not blocked(X).
```

Engine có thể tính quan hệ `person` và `blocked` trước, rồi tính `eligible` bằng cách loại người xuất hiện trong `blocked`.

Phân tầng giúp tránh một số vòng phụ thuộc phủ định gây mâu thuẫn hoặc không có ngữ nghĩa ổn định trong mô hình đơn giản. Nó cho kết quả xác định trên một cơ sở dữ liệu cụ thể nếu chương trình thỏa điều kiện phân tầng.

Tuy nhiên, **phân tầng không biến truy vấn phủ định thành đơn điệu theo dữ liệu đầu vào**. Nếu sau đó thêm `blocked(mai)`, kết quả `eligible(mai)` của snapshot mới vẫn phải biến mất. Phân tầng giải quyết cách đánh giá một trạng thái dữ liệu; nó không bảo đảm kết quả chỉ tăng khi dữ liệu được bổ sung.

## 9. Aggregation: không phải mọi phép đếm đều không đơn điệu

Aggregation thường làm kết quả thay đổi khi có thêm dữ liệu, nhưng cần phân biệt cách dùng aggregate và quan hệ so sánh kết quả.

Giả sử nhóm đơn hàng theo khách hàng và tính số đơn:

```sql
SELECT customer_id, COUNT(*) AS order_count
FROM orders
GROUP BY customer_id;
```

Khi thêm một đơn hàng, giá trị `order_count` của khách hàng có thể đổi từ 2 thành 3. Nếu kết quả được xem là tập tuple, tuple `(customer, 2)` biến mất và `(customer, 3)` xuất hiện. Theo quan hệ bao hàm tuple thông thường, truy vấn aggregate này không đơn điệu.

Nhưng một truy vấn chỉ hỏi ngưỡng:

```sql
SELECT customer_id
FROM orders
GROUP BY customer_id
HAVING COUNT(*) >= 3;
```

Với đầu vào chỉ được bổ sung đơn hàng, một khách hàng đã có ít nhất 3 đơn sẽ không mất trạng thái đạt ngưỡng chỉ vì có thêm đơn. Theo ngữ nghĩa tập khách hàng thỏa điều kiện, truy vấn này là đơn điệu.

Một số ví dụ khác:

| Biểu thức | Khi thêm dữ liệu | Tính chất thường gặp |
| --- | --- | --- |
| `COUNT(*) >= 3` | Khi đã true, số lượng không giảm | Đơn điệu nếu chỉ thêm hàng |
| `COUNT(*) = 3` | Thêm hàng thứ tư làm điều kiện false | Không đơn điệu |
| `NOT EXISTS (...)` | Thêm hàng khớp có thể làm kết luận biến mất | Không đơn điệu |
| `SUM(amount)` trả giá trị | Giá trị tổng có thể đổi; với số âm có thể tăng hoặc giảm | Không đơn điệu theo tập tuple thông thường |
| `MAX(amount)` trả giá trị | Giá trị cực đại có thể đổi khi thêm hàng lớn hơn | Không đơn điệu theo tập tuple thông thường |

Nếu miền giá trị và thứ tự đầu ra được định nghĩa khác, một aggregate có thể có tính đơn điệu theo một thứ tự riêng. Vì vậy, khi nói một phép tính đơn điệu, phải nói rõ quan hệ thứ tự trên đầu vào và đầu ra.

## 10. Các cấu trúc truy vấn thường không đơn điệu

Ngoài phủ định và aggregate, một số cấu trúc khác có thể khiến kết quả cũ biến mất khi thêm dữ liệu:

### Difference và EXCEPT

Một truy vấn lấy khách hàng không có đơn hàng:

```sql
SELECT customer_id FROM customers
EXCEPT
SELECT customer_id FROM orders;
```

Khi thêm đơn hàng cho một khách hàng, mã khách hàng đó bị loại khỏi kết quả. Đây là phép hiệu tập hợp nên không đơn điệu theo dữ liệu đơn hàng.

### NOT EXISTS

```sql
SELECT c.customer_id
FROM customers c
WHERE NOT EXISTS (
    SELECT 1
    FROM orders o
    WHERE o.customer_id = c.customer_id
);
```

Một khách hàng ban đầu không có đơn có thể xuất hiện trong kết quả. Khi thêm đơn đầu tiên của họ, kết luận đó biến mất.

### LEFT OUTER JOIN

Một hàng phía trái chưa có hàng khớp sẽ xuất hiện với các cột phía phải được điền null. Khi thêm hàng khớp ở phía phải, hàng null-extended trước đó biến mất và được thay bằng hàng kết hợp. Vì tuple cũ không còn, kết quả không đơn điệu theo tập tuple thông thường.

### Top-k và LIMIT

```sql
SELECT product_id, score
FROM product_scores
ORDER BY score DESC
FETCH FIRST 5 ROWS ONLY;
```

Khi thêm sản phẩm có điểm cao hơn, một sản phẩm từng nằm trong top 5 có thể bị đẩy ra. Kết quả top-k không đơn điệu theo tập phần tử trả về.

### Phủ định điều kiện và ngưỡng chính xác

Các điều kiện như “không có vi phạm”, “không có bản ghi mới hơn” hoặc “chính xác 3 thành viên” đều có thể bị vô hiệu khi dữ liệu bổ sung. Cần nhận diện mọi kết luận phụ thuộc vào sự vắng mặt hoặc tính đầy đủ của tập dữ liệu.

## 11. SQL có thể chứa cả phần đơn điệu và không đơn điệu

Không nên phân loại toàn bộ SQL là đơn điệu hoặc không đơn điệu. Tính chất thuộc về truy vấn cụ thể, ngữ nghĩa dữ liệu và cách so sánh kết quả.

Ví dụ các truy vấn dương thường đơn điệu theo set semantics:

```sql
-- Thêm đơn hàng có thể thêm dòng vào kết quả
SELECT order_id, customer_id
FROM orders
WHERE status = 'PAID';

-- Thêm quan hệ khớp có thể thêm dòng join
SELECT o.order_id, c.name
FROM orders o
JOIN customers c ON c.id = o.customer_id;
```

Các truy vấn sau thường không đơn điệu:

```sql
-- Kết luận dựa trên sự vắng mặt
SELECT c.id
FROM customers c
WHERE NOT EXISTS (
    SELECT 1 FROM orders o WHERE o.customer_id = c.id
);

-- Kết quả bị giới hạn bởi thứ hạng
SELECT order_id
FROM orders
ORDER BY created_at DESC
FETCH FIRST 10 ROWS ONLY;
```

SQL mặc định thường dùng bag semantics (đa tập), tức là số lần xuất hiện của một tuple có ý nghĩa. Khi đánh giá tính đơn điệu, cần quy định quan hệ bao hàm cho đa tập hoặc chuyển sang set semantics nếu đang phân tích theo tập fact. `DISTINCT`, duplicate elimination, aggregate và các phép toán khác có thể làm cách so sánh kết quả khác đi.

## 12. Tính đơn điệu và cập nhật tăng dần

Nếu một truy vấn đơn điệu, hệ thống có thể cập nhật kết quả theo hướng chỉ thêm kết luận. Khi có fact mới, engine tính phần kết quả phát sinh từ fact đó rồi hợp nhất với kết quả đã có.

Ví dụ, với truy vấn reachability dương, khi thêm cạnh `c → d`, hệ thống chỉ cần tìm những đường đi mới có thể xuất hiện từ cạnh này và các đường đi đã biết. Một engine incremental có thể tránh tính lại toàn bộ đồ thị.

Với truy vấn không đơn điệu, cập nhật tăng dần phức tạp hơn. Hệ thống có thể phải:

- Xóa hoặc đánh dấu hết hiệu lực kết luận cũ.
- Tính lại những nhóm hoặc vùng kết quả bị ảnh hưởng.
- Duy trì số lượng chứng cứ cho mỗi kết luận.
- Theo dõi phụ thuộc để biết fact mới làm thay đổi kết luận nào.
- Chờ đến khi biết dữ liệu của một phạm vi đã đầy đủ trước khi kết luận về sự vắng mặt.

Ví dụ, nếu `eligible(mai)` được suy ra từ nhiều lý do độc lập, khi một fact `blocked(mai)` xuất hiện, engine cần loại kết luận nếu rule yêu cầu không bị chặn. Nhưng nếu một hệ khác có nhiều quy tắc cấp quyền, việc xóa một chứng cứ không được xóa kết luận cuối nếu vẫn còn chứng cứ khác hỗ trợ nó.

## 13. Nhiều chứng minh cho cùng một kết luận

Trong hệ rule, một fact có thể được suy ra từ nhiều đường khác nhau. Ví dụ, một người có thể được cấp quyền thông qua vai trò trực tiếp hoặc thông qua nhóm:

```prolog
allowed(User, Resource) :- direct_grant(User, Resource).
allowed(User, Resource) :- member_of(User, Group), group_grant(Group, Resource).
```

Nếu Mai có quyền qua cả hai đường, kết luận `allowed(mai, report)` có hai chứng minh. Khi một `direct_grant` bị xóa, kết luận vẫn đúng nếu đường qua nhóm còn hiệu lực.

Vì vậy, hệ thống cần phân biệt:

- Fact đầu vào (base fact).
- Fact suy ra (derived fact).
- Các chứng minh hoặc phụ thuộc hỗ trợ fact suy ra.

Khi chỉ thêm dữ liệu, chương trình đơn điệu có thể giữ kết luận cũ. Khi cho phép xóa hoặc sửa dữ liệu, engine cần truth maintenance (duy trì chân trị) hoặc cơ chế tính lại để biết khi nào một kết luận thực sự không còn chứng minh nào.

## 14. Tính đơn điệu trong xử lý luồng sự kiện

Trong stream processing, sự kiện thường đến theo thời gian xử lý, nhưng thứ tự đến có thể khác thời gian phát sinh. Một hệ thống có thể nhận sự kiện “đơn hàng đã giao” trước khi nhận sự kiện “đơn hàng được tạo”, hoặc nhận dữ liệu từ một partition chậm hơn.

Các kết luận tích cực thường dễ cập nhật tăng dần:

- Đã từng thấy một đơn hàng của khách hàng.
- Có một giao dịch thành công.
- Có đường đi giữa hai nút.
- Có ít nhất một cảnh báo thuộc nhóm.

Các kết luận dựa trên vắng mặt khó hơn:

- Khách hàng không có giao dịch trong 30 phút.
- Không có phản hồi sau khi gửi yêu cầu.
- Không có sự kiện hủy trước thời hạn.
- Một cửa sổ thời gian không chứa lỗi.

Trước khi cửa sổ dữ liệu kết thúc, việc chưa thấy sự kiện không chứng minh rằng sự kiện sẽ không đến. Nếu kết luận “không có giao dịch” được phát ra quá sớm, một sự kiện đến muộn có thể buộc hệ thống phát retraction hoặc correction.

## 15. Watermark và tín hiệu hoàn tất cửa sổ

Watermark là tín hiệu ước lượng hoặc cam kết về tiến độ event-time của luồng dữ liệu. Nó giúp engine quyết định khi nào có thể xem một cửa sổ thời gian là đủ hoàn tất để phát kết quả cuối theo chính sách đã chọn.

Ví dụ, hệ thống tính số giao dịch trong cửa sổ 10:00–10:05. Nếu watermark đã vượt qua 10:05 cộng với độ trễ cho phép, engine có thể đóng cửa sổ và phát kết quả tổng hợp. Nhưng nếu cho phép late event sau watermark, hệ thống cần chính sách rõ:

- Bỏ qua sự kiện đến quá muộn.
- Cập nhật kết quả và phát bản sửa đổi.
- Phát retraction cho kết quả cũ rồi phát kết quả mới.
- Đưa sự kiện muộn vào luồng xử lý riêng.

Watermark không làm cho truy vấn không đơn điệu trở thành đơn điệu. Nó cung cấp thông tin về mức độ hoàn tất để engine quyết định khi nào có thể chốt một kết luận phụ thuộc vào sự vắng mặt trong cửa sổ.

## 16. Tính đơn điệu và hệ thống phân tán

Trong hệ thống phân tán, dữ liệu có thể đến từ nhiều node và không có một thứ tự toàn cục tự nhiên. Nếu kết quả chỉ tăng khi thêm fact, các node có thể trao đổi fact và hợp nhất kết quả theo hướng tiến lên mà ít cần phối hợp để thu hồi kết luận.

Một ý tưởng liên quan là CALM (Consistency As Logical Monotonicity). Ở mức khái niệm, nguyên lý này liên hệ tính đơn điệu của phép tính với khả năng thực hiện nhất quán mà không cần phối hợp đồng bộ cho mọi kết luận. Các phép tính không đơn điệu thường cần một hình thức phối hợp hoặc tín hiệu xác nhận rằng không còn dữ liệu liên quan nào có thể đến.

Ví dụ:

- “Đã có ít nhất một bằng chứng hợp lệ” có thể được kết luận khi một node nhận được bằng chứng đó.
- “Không có node nào báo lỗi” đòi hỏi biết rằng mọi node liên quan đã gửi trạng thái và không còn thông báo nào đang trên đường đến.

Trong ví dụ thứ hai, thiếu thông báo không đủ để kết luận không có lỗi. Hệ thống cần barrier, quorum, epoch, timeout với giả định rõ hoặc một cơ chế hoàn tất khác tùy mô hình nhất quán.

CALM là nguyên lý lý thuyết giúp định hướng thiết kế, không phải lời hứa rằng mọi chương trình đơn điệu đều tự động phân tán hiệu quả hoặc không cần bất kỳ giao tiếp nào. Chi phí truyền dữ liệu, lỗi node, tính sẵn sàng và mô hình nhất quán vẫn cần được thiết kế.

## 17. Constraint và tính đơn điệu

Trong lập trình ràng buộc, một mô hình có biến và tập điều kiện. Nếu chỉ bổ sung ràng buộc, tập nghiệm khả thi thường thu hẹp hoặc giữ nguyên:

\[
Solutions(C \cup \{c\}) \subseteq Solutions(C)
\]

Đây là quan hệ đơn điệu theo chiều tập ràng buộc tăng nhưng nghiệm giảm. Nó khác với định nghĩa truy vấn logic ở trên, nơi dữ liệu đầu vào tăng và tập kết luận được yêu cầu không giảm.

Điều này cho thấy tính đơn điệu luôn phụ thuộc vào:

- Thành phần nào được xem là đầu vào đang tăng.
- Kết quả nào được so sánh.
- Quan hệ thứ tự nào được dùng để so sánh.

Khi nói “solver đơn điệu” hoặc “mô hình đơn điệu”, cần nêu rõ đang nói về tập ràng buộc, tập nghiệm, giá trị mục tiêu hay quá trình tìm kiếm. Tránh dùng một định nghĩa duy nhất cho các mô hình có hướng tăng/giảm khác nhau.

## 18. Các cách thiết kế khi nghiệp vụ cần kết luận không đơn điệu

Không phải bài toán nào cũng có thể chuyển thành rule dương. Nhiều yêu cầu nghiệp vụ thực sự cần phủ định, đếm chính xác hoặc xác nhận không có sự kiện. Có thể quản lý chúng bằng một số cách:

### Dùng snapshot có ranh giới rõ

Đánh giá rule trên một snapshot được xác định theo thời điểm, phiên bản hoặc kỳ dữ liệu. Khi snapshot đã đóng, kết luận “không có fact” chỉ có nghĩa trong phạm vi snapshot đó.

### Chờ tín hiệu hoàn tất

Với luồng sự kiện, dùng watermark, barrier hoặc trạng thái hoàn tất từ nguồn để biết phạm vi dữ liệu đã đủ trước khi đánh giá phủ định.

### Biểu diễn trạng thái chưa biết

Thay vì kết luận ngay “không có”, dùng trạng thái `PENDING`, `UNKNOWN` hoặc `NOT_CONFIRMED`. Khi dữ liệu đầy đủ, hệ thống chuyển sang `PRESENT` hoặc `ABSENT`.

### Phát correction/retraction

Nếu nghiệp vụ chấp nhận kết quả tạm thời, hãy cho phép hệ thống phát kết quả sửa đổi khi có fact mới làm thay đổi kết luận. Người tiêu thụ phải hiểu version, event ID và quan hệ giữa kết quả cũ với kết quả mới.

### Duy trì phụ thuộc và provenance

Lưu nguồn chứng minh cho mỗi kết luận. Khi dữ liệu thay đổi, engine xác định những kết luận bị ảnh hưởng thay vì tính lại mọi thứ. Với kết luận có nhiều chứng minh, chỉ thu hồi khi không còn chứng minh hợp lệ.

### Tách rule tích cực và rule phủ định

Đưa phần suy diễn dương vào tầng có thể cập nhật tăng dần. Chỉ áp dụng phủ định hoặc aggregate ở ranh giới đã có snapshot hay tín hiệu hoàn tất. Cách này làm rõ phần nào có thể mở rộng dần và phần nào cần chờ dữ liệu.

## 19. Kiểm thử tính đơn điệu

Tính đơn điệu có thể được kiểm tra bằng một dạng metamorphic test: tạo một bộ dữ liệu `D`, tạo bộ dữ liệu mở rộng `D'` bằng cách chỉ thêm fact, rồi xác minh `Q(D) ⊆ Q(D')` nếu truy vấn được tuyên bố là đơn điệu.

Quy trình mẫu:

1. Sinh hoặc chuẩn bị tập fact ban đầu `D`.
2. Chạy rule engine và lưu tập kết luận `Q(D)`.
3. Thêm một hoặc nhiều fact hợp lệ để tạo `D'`.
4. Chạy lại hoặc cập nhật tăng dần và thu `Q(D')`.
5. Kiểm tra mọi kết luận cũ vẫn nằm trong kết quả mới.
6. Lặp lại với nhiều loại fact, thứ tự nạp và kích thước dữ liệu.

Ví dụ kiểm tra bằng Java cho tập kết luận:

```java
Set<Fact> before = evaluate(initialFacts);
Set<Fact> after = evaluate(extendedFacts);

if (!after.containsAll(before)) {
    throw new AssertionError("Query is not monotone for this input extension");
}
```

Nếu truy vấn cố ý không đơn điệu, hãy viết kiểm thử xác nhận kết luận nào phải bị thu hồi khi thêm fact phủ định hoặc khi snapshot thay đổi. Không nên chỉ kiểm tra rằng số lượng kết quả tăng hay giảm; cần so sánh định danh và nội dung từng kết luận.

### Các trường hợp kiểm thử cần có

- Thêm fact không liên quan: kết quả cũ có được giữ không?
- Thêm fact tạo thêm một đường suy diễn: kết luận mới có xuất hiện không?
- Thêm fact trùng hoặc một chứng minh khác: kết quả có bị nhân bản ngoài ý muốn không?
- Thêm fact phủ định: rule dựa trên absence có thu hồi đúng không?
- Thêm sự kiện đến muộn: kết quả cửa sổ có được correction đúng không?
- Thay đổi thứ tự nạp: kết quả cuối có độc lập với thứ tự nếu ngữ nghĩa yêu cầu không?
- Xóa một fact hỗ trợ: kết luận có còn đường chứng minh khác không?

## 20. Chẩn đoán một rule có thể không đơn điệu

Khi đọc một rule hoặc truy vấn, hãy tìm các dấu hiệu sau:

1. Có `NOT`, `NOT EXISTS`, `NOT IN` hoặc negation as failure không?
2. Có câu hỏi “không có”, “chưa từng”, “không còn” hoặc “không có bản ghi mới hơn” không?
3. Có `COUNT = n`, `MAX`, `MIN`, `SUM`, `AVG` hoặc điều kiện aggregate không?
4. Có phép hiệu tập hợp, anti-join hoặc outer join tạo hàng null-extension không?
5. Có `LIMIT`, `TOP`, `FETCH FIRST` hoặc top-k phụ thuộc thứ hạng không?
6. Có kết luận nào được đưa ra trước khi biết đầu vào của một phạm vi đã đầy đủ không?
7. Có cơ chế thu hồi, correction hoặc tính lại khi fact mới xuất hiện không?

Nếu câu trả lời cho một trong các câu hỏi đầu là có, hãy xác định rõ ngữ nghĩa và thử mở rộng dữ liệu để xem kết luận cũ có thể biến mất hay không. Một số phép aggregate hoặc ngưỡng vẫn có thể đơn điệu trong điều kiện cụ thể, vì vậy không nên phân loại chỉ dựa trên tên toán tử.

## 21. Ví dụ tổng hợp: phát hiện khách hàng chưa mua hàng

Yêu cầu nghiệp vụ: tìm khách hàng chưa từng mua hàng.

Một rule có thể viết:

```prolog
customer(mai).
customer(an).
purchase(an, order_01).

no_purchase(X) :- customer(X), not purchase(X, _).
```

Với dữ liệu hiện tại, engine suy ra `no_purchase(mai)`. Khi thêm:

```prolog
purchase(mai, order_02).
```

kết luận `no_purchase(mai)` phải biến mất. Đây là rule không đơn điệu vì nó dựa trên sự vắng mặt của fact mua hàng.

Nếu dữ liệu mua hàng được đồng bộ từ nhiều hệ thống và có độ trễ, có thể thiết kế trạng thái:

```text
CUSTOMER_CREATED
    |
    v
PURCHASE_STATUS_PENDING
    |
    +---- Có purchase trong kỳ ----> HAS_PURCHASE
    |
    +---- Kỳ đã đóng, không có purchase ----> NO_PURCHASE_CONFIRMED
```

Kết luận `NO_PURCHASE_CONFIRMED` chỉ được đưa ra sau khi kỳ dữ liệu đã đóng theo hợp đồng đồng bộ. Nếu sau đó có dữ liệu điều chỉnh muộn, hệ thống phải phát correction hoặc mở lại kỳ theo chính sách đã định nghĩa.

## Kết luận

Một truy vấn hoặc chương trình rule là đơn điệu khi việc chỉ bổ sung fact không làm mất kết luận cũ: `D ⊆ D'` kéo theo `Q(D) ⊆ Q(D')`. Rule dương và đệ quy dương thường có tính chất này, nên phù hợp với suy diễn tăng dần và hợp nhất dữ liệu từ nhiều nguồn.

Phủ định, kiểm tra sự vắng mặt, một số phép aggregate, outer join, difference và top-k có thể làm kết luận cũ biến mất khi dữ liệu tăng. Chúng vẫn cần thiết trong nhiều nghiệp vụ, nhưng đòi hỏi snapshot, tín hiệu hoàn tất, cơ chế thu hồi hoặc correction. Khi thiết kế hệ khai báo, hãy xác định rõ quan hệ thứ tự đầu vào/đầu ra, kiểm thử bằng cách bổ sung fact và chọn chiến lược cập nhật phù hợp với tính đơn điệu của từng rule.
