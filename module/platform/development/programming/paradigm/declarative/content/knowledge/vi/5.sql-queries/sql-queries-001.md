# SQL mô tả tập kết quả thay vì một thuật toán duyệt cố định

Khi viết SQL, ta thường nêu dữ liệu cần lấy, điều kiện một hàng phải thỏa, cách kết hợp các bảng và cách nhóm hoặc tổng hợp kết quả. Ta không cần viết vòng lặp để đọc từng hàng, tự so sánh từng giá trị rồi quyết định hàng tiếp theo sẽ được đọc ở đâu. Hệ quản trị cơ sở dữ liệu (DBMS) nhận câu truy vấn, phân tích ý nghĩa và chọn một kế hoạch thực thi phù hợp.

Đó là lý do SQL thường được xem là ngôn ngữ truy vấn khai báo (declarative query language): người viết mô tả **kết quả cần nhận theo ngữ nghĩa SQL**, còn DBMS lựa chọn phần lớn cách tạo ra kết quả ấy. Cùng một câu truy vấn có thể được thực hiện bằng cách quét bảng, dùng chỉ mục, đổi thứ tự join hoặc chọn thuật toán join khác mà vẫn phải tuân thủ ngữ nghĩa đã yêu cầu.

Điều này không có nghĩa SQL không có cấu trúc, không có thứ tự hay không thể kiểm soát cách chạy. SQL có các quy tắc chính xác về phép toán, NULL, nhóm, thứ tự kết quả và giao dịch; nhiều hệ quản trị còn cung cấp cú pháp hoặc gợi ý ảnh hưởng đến kế hoạch. Cần phân biệt **mô tả kết quả logic** với **kế hoạch vật lý** mà DBMS dùng để thực hiện truy vấn.

## 1. Một truy vấn mô tả điều gì?

Giả sử cần tính tổng tiền của các đơn hàng đã thanh toán theo từng khách hàng. Ta có thể viết:

~~~sql
SELECT customer_id, SUM(amount) AS total_amount
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id;
~~~

Câu truy vấn mô tả:

- Nguồn dữ liệu là bảng orders.
- Chỉ những hàng có status = 'PAID' được đưa vào tập cần xử lý.
- Các hàng được chia thành nhóm theo customer_id.
- Mỗi nhóm tạo ra một giá trị tổng amount.
- Kết quả gồm mã khách hàng và tổng tiền của nhóm đó.

Người viết không chỉ định phải đọc hàng đầu tiên bằng thao tác nào, giữ biến tổng ra sao, khi nào chuyển sang khách hàng tiếp theo hoặc cấu trúc chỉ mục nào phải dùng. Những quyết định đó thuộc về DBMS, trong phạm vi các quy tắc SQL và đặc tính của hệ quản trị.

Nếu viết bằng vòng lặp mệnh lệnh, chương trình có thể phải tự quản lý biến tích lũy cho từng khách hàng, kiểm tra trạng thái đơn, xử lý từng hàng và cập nhật tổng. SQL diễn đạt trực tiếp phép lọc, nhóm và tổng hợp ở cấp độ tập hợp.

## 2. SQL và tư duy tập hợp

SQL dựa trên các ý tưởng của mô hình quan hệ: dữ liệu được biểu diễn qua quan hệ (thường triển khai dưới dạng bảng), còn truy vấn kết hợp các phép toán để tạo ra quan hệ kết quả. Một số phép toán quen thuộc gồm:

| Ý tưởng | Thành phần SQL thường gặp | Ý nghĩa |
|---|---|---|
| Chọn hàng | WHERE | Giữ những hàng thỏa điều kiện. |
| Chọn cột/biểu thức | SELECT | Xác định các giá trị xuất hiện trong kết quả. |
| Kết hợp quan hệ | JOIN | Ghép hàng từ nhiều nguồn theo điều kiện hoặc kiểu kết hợp. |
| Nhóm và tổng hợp | GROUP BY, HAVING | Tạo nhóm, tính tổng hợp và lọc nhóm. |
| Sắp thứ tự kết quả | ORDER BY | Yêu cầu thứ tự quan sát được của các hàng trả về. |

Ví dụ, để tìm khách hàng có tổng mua hàng đã thanh toán vượt một ngưỡng:

~~~sql
SELECT customer_id, SUM(amount) AS total_amount
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id
HAVING SUM(amount) > 10000000;
~~~

Ta mô tả điều kiện trên từng hàng bằng WHERE, điều kiện trên nhóm bằng HAVING. DBMS quyết định cách thực hiện các phép toán đó. Tập kết quả là điều truy vấn định nghĩa; thuật toán duyệt cụ thể không phải nội dung chính mà người viết phải chỉ định.

### SQL có ngữ nghĩa tập hợp, nhưng kết quả không phải lúc nào cũng là tập toán học thuần túy

SQL thực tế thường dùng **bag/multiset semantics** cho nhiều phép truy vấn: các hàng trùng lặp có thể xuất hiện nhiều lần. SELECT không tự động loại bỏ trùng lặp; muốn loại bỏ, phải yêu cầu DISTINCT:

~~~sql
SELECT DISTINCT customer_id
FROM orders
WHERE status = 'PAID';
~~~

Vì vậy, khi nói SQL mô tả tập kết quả, cần hiểu “tập” theo nghĩa tập hàng mà SQL quy định, có xét đến quy tắc trùng lặp của từng phép toán. Không nên giả định mọi kết quả đều tự loại trùng như một tập hợp toán học.

## 3. Cú pháp truy vấn không phải trình tự thực thi vật lý

Một truy vấn có thể được đọc theo cấu trúc SELECT, FROM, WHERE, GROUP BY, HAVING, ORDER BY. Đây là cách tổ chức câu lệnh và cũng có thể giúp hình dung các bước logic. Nhưng thứ tự xuất hiện của các mệnh đề trong câu SQL không phải chỉ thị yêu cầu DBMS thực thi lần lượt từng mệnh đề theo đúng thứ tự văn bản.

Ví dụ:

~~~sql
SELECT c.customer_id, c.name, SUM(o.amount) AS total_amount
FROM customers AS c
JOIN orders AS o ON o.customer_id = c.customer_id
WHERE o.status = 'PAID'
GROUP BY c.customer_id, c.name
HAVING SUM(o.amount) > 10000000
ORDER BY total_amount DESC;
~~~

Truy vấn nêu quan hệ giữa khách hàng và đơn hàng, điều kiện lọc, nhóm, điều kiện trên nhóm và thứ tự kết quả. DBMS có thể:

- Dùng chỉ mục trên orders.status hoặc orders.customer_id nếu thấy có lợi.
- Lọc các đơn đã thanh toán trước khi join, nếu phép biến đổi đó bảo toàn kết quả.
- Đổi thứ tự join giữa các bảng khi ngữ nghĩa cho phép.
- Chọn nested-loop join, hash join hoặc merge join tùy dữ liệu và chi phí ước tính.
- Chọn cách thực hiện phép nhóm và sắp xếp phù hợp.

Đây là những lựa chọn về kế hoạch vật lý. Chúng có thể khác nhau giữa các DBMS, phiên bản, thống kê dữ liệu, tham số và trạng thái cache, trong khi truy vấn logic vẫn giữ nguyên.

### Phân biệt thứ tự logic và thứ tự vật lý

Ta có thể hình dung quá trình xử lý truy vấn thành ba lớp:

~~~text
Câu SQL do người viết khai báo
              |
              v
   Phân tích và biểu diễn logic
   (bảng, điều kiện, phép join,
    nhóm, tổng hợp, thứ tự yêu cầu)
              |
              v
       Query optimizer
   (biến đổi tương đương, ước tính
    chi phí, chọn kế hoạch vật lý)
              |
              v
       Query executor
   (scan, index lookup, join,
    sort, aggregate, ...)
              |
              v
        Các hàng kết quả
~~~

Đây là mô hình khái quát. Tên thành phần và các giai đoạn nội bộ thay đổi theo hệ quản trị. Điểm quan trọng là câu truy vấn mô tả ngữ nghĩa cần đạt; optimizer và executor chọn cách thực hiện trong giới hạn đó.

## 4. Optimizer được quyền thay đổi những gì?

DBMS thường chuyển truy vấn thành một biểu diễn nội bộ, sau đó tìm một kế hoạch có chi phí ước tính phù hợp. Optimizer có thể áp dụng các phép biến đổi tương đương, chẳng hạn:

- Đẩy điều kiện lọc gần nguồn dữ liệu hơn (predicate pushdown), giảm số hàng phải xử lý ở các bước sau.
- Chỉ đọc những cột cần thiết (projection pruning).
- Đổi thứ tự join nếu điều kiện và ngữ nghĩa cho phép.
- Gộp hoặc đơn giản hóa một số biểu thức.
- Chọn giữa quét toàn bảng, quét chỉ mục hoặc truy cập theo vùng dữ liệu.
- Chọn thuật toán join, sort và aggregate.

Ví dụ, hai cách viết dưới đây có thể được optimizer đưa về kế hoạch tương tự:

~~~sql
SELECT *
FROM (
    SELECT order_id, customer_id, status, amount
    FROM orders
) AS q
WHERE q.status = 'PAID';
~~~

~~~sql
SELECT order_id, customer_id, status, amount
FROM orders
WHERE status = 'PAID';
~~~

Trong nhiều DBMS, truy vấn lồng đầu tiên có thể được inline hoặc đơn giản hóa thành truy vấn thứ hai. Tuy nhiên, không nên mặc định mọi subquery hoặc CTE đều được xử lý giống nhau ở mọi hệ quản trị; một số cấu trúc, ranh giới vật hóa hoặc đặc tính ngữ nghĩa có thể giới hạn biến đổi.

### Vì sao cùng một truy vấn có thể có kế hoạch khác nhau?

Optimizer thường dựa vào thông tin như:

- Số hàng ước tính trong bảng hoặc phân vùng.
- Phân bố giá trị và độ chọn lọc của điều kiện.
- Thống kê chỉ mục và tương quan giữa các cột.
- Kích thước dữ liệu, kiểu dữ liệu và chi phí I/O.
- Bộ nhớ khả dụng và chi phí CPU.
- Tham số truy vấn và thông tin về lần chạy trước, tùy hệ quản trị.

Nếu thống kê cũ hoặc dữ liệu có phân bố lệch, optimizer có thể ước tính sai số hàng và chọn kế hoạch không tốt. Khi dữ liệu tăng lên hoặc tham số truy vấn thay đổi, kế hoạch từng nhanh có thể trở nên chậm.

Quyền tối ưu không phải quyền thay đổi tùy ý kết quả. DBMS phải giữ đúng ngữ nghĩa truy vấn và các bảo đảm liên quan đến kiểu dữ liệu, NULL, trùng lặp, thứ tự được yêu cầu, giao dịch và những đặc tính khác của hệ quản trị.

## 5. SQL vẫn cho phép ràng buộc kết quả

Khai báo không có nghĩa là người viết không được nêu chi tiết. SQL cho phép yêu cầu những thuộc tính cụ thể của kết quả.

### Thứ tự hàng cần được yêu cầu rõ ràng

Nếu cần kết quả theo thứ tự giảm dần của tổng tiền, hãy dùng ORDER BY:

~~~sql
SELECT customer_id, SUM(amount) AS total_amount
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id
ORDER BY total_amount DESC, customer_id ASC;
~~~

Không có ORDER BY, thứ tự hàng trả về không được bảo đảm. Việc một truy vấn tình cờ trả về theo thứ tự chỉ mục, thứ tự chèn hoặc thứ tự của một kế hoạch hiện tại không tạo thành cam kết. Khi dùng LIMIT hoặc cú pháp giới hạn số hàng tương ứng, nếu không có thứ tự xác định thì tập hàng được chọn có thể thay đổi giữa các lần chạy.

### Điều kiện và phép nhóm là một phần của ngữ nghĩa

WHERE lọc hàng trước khi nhóm; HAVING lọc nhóm sau khi tổng hợp. Đưa một điều kiện từ HAVING sang WHERE chỉ đúng khi phép biến đổi bảo toàn ý nghĩa. Ví dụ, điều kiện trên giá trị tổng không thể thay thế đơn giản bằng điều kiện trên từng hàng.

~~~sql
SELECT customer_id, SUM(amount) AS total_amount
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id
HAVING SUM(amount) >= 5000000;
~~~

Truy vấn này chọn các nhóm có tổng tiền đạt ngưỡng. Nó không tương đương với việc lọc từng đơn hàng có amount >= 5000000, vì một nhóm có thể gồm nhiều đơn nhỏ cộng lại vượt ngưỡng.

### NULL và logic ba giá trị

SQL có giá trị NULL để biểu diễn dữ liệu thiếu hoặc không xác định theo ngữ nghĩa của hệ quản trị. So sánh thông thường với NULL không cho kết quả TRUE/FALSE như so sánh hai giá trị xác định; biểu thức thường cho kết quả UNKNOWN. Vì vậy, muốn tìm hàng có giá trị thiếu, cần dùng IS NULL:

~~~sql
SELECT order_id
FROM orders
WHERE shipped_at IS NULL;
~~~

Trong mệnh đề WHERE, chỉ hàng có điều kiện TRUE được giữ lại; FALSE và UNKNOWN đều không được chọn. Đây là một phần của hợp đồng truy vấn và ảnh hưởng trực tiếp đến kết quả.

Các hàm tổng hợp cũng có quy tắc riêng: phần lớn hàm như SUM bỏ qua giá trị NULL trong đối số, trong khi COUNT(*) đếm hàng và COUNT(column) đếm giá trị không NULL của cột. Cần đọc đúng quy tắc thay vì suy luận từ cách xử lý NULL trong ngôn ngữ lập trình khác.

## 6. SQL là khai báo, nhưng không phải mọi mã dùng SQL đều thuần khai báo

SQL chủ yếu được biết đến qua truy vấn tập hợp, nhưng hệ sinh thái SQL còn có câu lệnh thay đổi dữ liệu, giao dịch, thủ tục lưu trữ, trigger và phần mở rộng thủ tục theo từng hệ quản trị.

Ví dụ, câu lệnh cập nhật tập hợp:

~~~sql
UPDATE orders
SET status = 'ARCHIVED'
WHERE created_at < DATE '2020-01-01'
  AND status = 'PAID';
~~~

Người viết mô tả tập hàng cần cập nhật và giá trị mới. DBMS tự quyết định cách tìm hàng và ghi thay đổi. Đây vẫn là cách diễn đạt theo tập hợp, dù có tác dụng phụ là thay đổi trạng thái dữ liệu.

Ngược lại, một thủ tục lưu trữ có thể chứa vòng lặp, biến, điều kiện và các câu lệnh tuần tự. Khi đó, phần thủ tục mang phong cách mệnh lệnh. Một ứng dụng cũng có thể dùng SQL để truy vấn nhưng tự viết vòng lặp bên ngoài để xử lý từng hàng. Vì vậy, nên phân loại đúng đối tượng đang xét: câu truy vấn, câu lệnh cập nhật, thủ tục, hay toàn bộ chương trình.

### Tác dụng phụ và hàm do người dùng định nghĩa

Các hàm trong truy vấn có thể phụ thuộc trạng thái, thời gian, dữ liệu bên ngoài hoặc có tác dụng phụ, tùy khả năng của hệ quản trị và cách hàm được khai báo. Điều này có thể giới hạn việc optimizer đổi thứ tự hoặc số lần đánh giá biểu thức.

Ví dụ, một hàm chỉ tính toán từ các đối số và luôn trả về cùng kết quả có nhiều cơ hội được tối ưu hơn một hàm ghi log, cập nhật bảng khác hoặc gọi dịch vụ bên ngoài. Không nên dựa vào thứ tự gọi hàm trong một truy vấn nếu DBMS không cam kết thứ tự đánh giá đó.

Giao dịch cũng tạo ra ngữ nghĩa quan sát được: isolation level, snapshot và khóa có thể ảnh hưởng dữ liệu mà truy vấn nhìn thấy. Một câu SQL mô tả tập kết quả, nhưng tập dữ liệu được quan sát còn phụ thuộc vào ranh giới và mức cô lập giao dịch.

## 7. CTE, subquery và materialization

CTE giúp đặt tên cho một biểu thức truy vấn để câu SQL dễ đọc và có thể tái sử dụng trong phạm vi câu lệnh:

~~~sql
WITH paid_orders AS (
    SELECT customer_id, amount
    FROM orders
    WHERE status = 'PAID'
)
SELECT customer_id, SUM(amount) AS total_amount
FROM paid_orders
GROUP BY customer_id;
~~~

CTE là cách tổ chức biểu thức logic. Nó không mặc nhiên có nghĩa DBMS phải tạo một bảng trung gian vật lý. Tùy DBMS và phiên bản, optimizer có thể inline CTE vào truy vấn bên ngoài, materialize, hoặc áp dụng quy tắc khác. Một CTE được tham chiếu nhiều lần cũng không bảo đảm rằng kết quả chỉ được tính đúng một lần trong mọi hệ quản trị.

Nếu cần kiểm soát rõ việc lưu kết quả trung gian, có thể dùng bảng tạm hoặc cơ chế vật hóa mà DBMS hỗ trợ. Nhưng quyết định đó cần dựa trên số liệu: kết quả có được dùng nhiều lần không, chi phí tính lại là bao nhiêu, dữ liệu có đủ nhỏ để lưu không, và việc tạo ranh giới vật hóa có ngăn optimizer đẩy điều kiện hoặc gộp phép toán không.

## 8. Đọc kế hoạch thực thi để hiểu DBMS đã làm gì

Vì SQL không chỉ định một thuật toán duyệt cố định, khi truy vấn chậm ta cần quan sát kế hoạch thực thi thay vì chỉ nhìn câu lệnh.

Nhiều hệ quản trị cung cấp lệnh hoặc giao diện EXPLAIN để hiển thị kế hoạch. Cú pháp và mức chi tiết khác nhau theo DBMS. Ví dụ dạng khái quát:

~~~sql
EXPLAIN
SELECT customer_id, SUM(amount)
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id;
~~~

Kế hoạch có thể cho thấy:

- Table scan hoặc index scan: DBMS đọc dữ liệu theo cách nào.
- Filter: điều kiện được áp dụng ở giai đoạn nào.
- Join: thuật toán kết hợp bảng.
- Sort hoặc aggregate: cách sắp thứ tự và tổng hợp.
- Estimated rows/cost: số hàng và chi phí ước tính.

Một số hệ quản trị có chế độ chạy truy vấn và hiển thị số liệu thực tế như số hàng thật, thời gian, số vòng lặp và lượng dữ liệu đọc. Cần phân biệt kế hoạch ước tính với kế hoạch có số liệu thực tế; lệnh hiển thị kế hoạch có thể thực thi truy vấn hoặc không tùy cú pháp và DBMS. Hãy đọc hướng dẫn của hệ quản trị đang sử dụng trước khi chạy chế độ phân tích trên truy vấn có tác dụng phụ hoặc tải lớn.

### Ví dụ về lựa chọn thuật toán join

Giả sử cần kết hợp khách hàng và đơn hàng:

~~~sql
SELECT c.customer_id, o.order_id
FROM customers AS c
JOIN orders AS o
  ON o.customer_id = c.customer_id
WHERE c.region = 'NORTH';
~~~

DBMS có thể chọn:

- **Nested-loop join:** phù hợp khi một phía có ít hàng và phía còn lại có chỉ mục hỗ trợ tra cứu.
- **Hash join:** thường phù hợp với phép nối bằng trên tập dữ liệu đủ lớn, khi có thể xây dựng bảng băm trong giới hạn tài nguyên.
- **Merge join:** có thể hiệu quả khi đầu vào đã được sắp theo khóa join hoặc chi phí sắp xếp hợp lý.

Không có một thuật toán luôn nhanh nhất. Quyết định phụ thuộc vào số hàng, độ chọn lọc, chỉ mục, phân bố dữ liệu, bộ nhớ và chi phí I/O. Cùng câu SQL có thể nhận kế hoạch khác khi thống kê hoặc dữ liệu thay đổi.

## 9. Viết truy vấn khai báo rõ ràng và dễ tối ưu

Một truy vấn tốt trước hết phải diễn đạt đúng yêu cầu. Sau đó mới đánh giá kế hoạch và hiệu năng. Một số nguyên tắc thực hành:

1. **Nêu rõ cột cần dùng.** Tránh SELECT * khi chỉ cần một số cột; điều này giúp giảm dữ liệu truyền và có thể giúp DBMS tránh đọc các cột không cần thiết.
2. **Viết điều kiện chính xác.** Đặt bộ lọc ở nơi diễn đạt đúng ý nghĩa; optimizer có thể đẩy điều kiện khi phép biến đổi hợp lệ.
3. **Hiểu cardinality và trùng lặp.** Xác định join có thể nhân bản hàng không, có cần DISTINCT không và phép nhóm đang tạo nhóm theo khóa nào.
4. **Yêu cầu thứ tự khi cần.** Dùng ORDER BY nếu thứ tự là một phần của kết quả mong muốn.
5. **Xử lý NULL có chủ đích.** Dùng IS NULL, COALESCE hoặc biểu thức phù hợp theo yêu cầu nghiệp vụ.
6. **Không giả định CTE/subquery luôn vật hóa.** Xem kế hoạch của DBMS trước khi dựa vào giả định về số lần thực thi.
7. **Hạn chế tác dụng phụ trong biểu thức truy vấn.** Hàm có trạng thái hoặc hành động bên ngoài có thể làm giảm tính dự đoán và quyền tối ưu.
8. **Dùng tham số hóa.** Tách dữ liệu đầu vào khỏi văn bản SQL giúp tránh ghép chuỗi không an toàn và hỗ trợ tái sử dụng kế hoạch trong nhiều hệ quản trị.
9. **Đo trên dữ liệu đại diện.** Kế hoạch tốt trên bảng thử nhỏ chưa chắc tốt trên dữ liệu thật có phân bố khác.

Ví dụ, thay vì lấy tất cả cột rồi lọc ở tầng ứng dụng:

~~~sql
SELECT *
FROM orders;
~~~

Ta nên mô tả chính xác dữ liệu cần:

~~~sql
SELECT order_id, customer_id, amount
FROM orders
WHERE status = 'PAID'
  AND created_at >= DATE '2025-01-01';
~~~

DBMS có thể giảm số hàng và số cột phải truyền qua mạng, đồng thời cân nhắc chỉ mục phù hợp. Việc có dùng chỉ mục hay không vẫn là quyết định của optimizer dựa trên chi phí; điều kiện có mặt trong SQL không bảo đảm chắc chắn một index scan.

## 10. Kiểm thử tính đúng và tính ổn định của truy vấn

Kiểm thử truy vấn cần xác minh cả kết quả logic và các giả định về dữ liệu.

- **Tập dữ liệu biên:** không có hàng, một hàng, nhiều hàng trùng khóa, giá trị NULL, giá trị âm hoặc cực lớn.
- **Join:** một-nhiều, nhiều-nhiều, không có hàng khớp, khóa trùng và điều kiện join sai.
- **Nhóm và tổng hợp:** nhóm rỗng, nhóm có NULL, tổng bằng ngưỡng, và sự khác biệt giữa COUNT(*) với COUNT(column).
- **Thứ tự:** kiểm tra thứ tự chỉ khi truy vấn có ORDER BY; nếu có nhiều hàng cùng khóa sắp xếp, thêm tiêu chí phụ khi cần thứ tự ổn định.
- **Giao dịch:** kiểm tra truy vấn trong isolation level và ranh giới giao dịch thực tế của ứng dụng.
- **Dialect:** xác minh cú pháp, kiểu dữ liệu, hàm, CTE, giới hạn hàng và hành vi optimizer trên đúng DBMS/phiên bản triển khai.

Đối với hiệu năng, hãy dùng kế hoạch thực thi và số liệu đo được. So sánh số hàng ước tính với số hàng thực tế, lượng dữ liệu đọc, số lần lặp của toán tử, thời gian CPU, thời gian chờ I/O và bộ nhớ tạm. Chỉ thay đổi chỉ mục hoặc viết lại truy vấn sau khi xác định được nút thắt.

## Ghi nhớ

SQL khai báo **tập kết quả theo ngữ nghĩa truy vấn**: nguồn dữ liệu, điều kiện, quan hệ kết hợp, phép nhóm, tổng hợp và các ràng buộc đầu ra. DBMS phân tích mô tả đó rồi chọn kế hoạch vật lý như scan, index lookup, join, sort và aggregate. ORDER BY, NULL, trùng lặp, giao dịch, tác dụng phụ và khác biệt dialect là một phần của hợp đồng cần hiểu rõ. Khi cần biết DBMS thực sự làm gì, hãy đọc kế hoạch thực thi và đo trên dữ liệu đại diện thay vì suy ra thuật toán chỉ từ cú pháp SQL.
