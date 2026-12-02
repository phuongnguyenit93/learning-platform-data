# Truy vấn, kế hoạch thực thi và tài nguyên CPU, bộ nhớ, I/O

Một câu lệnh SQL mô tả dữ liệu mà ứng dụng muốn nhận hoặc thay đổi. Để trả lời yêu cầu đó, hệ quản trị cơ sở dữ liệu (DBMS) phải phân tích câu lệnh, tìm cách thực hiện, đọc các trang dữ liệu, so sánh và kết hợp bản ghi, tính toán kết quả rồi trả dữ liệu về cho ứng dụng. Cùng một câu truy vấn có thể được thực hiện bằng nhiều kế hoạch khác nhau, với mức tiêu thụ CPU, bộ nhớ và I/O rất khác nhau.

Ví dụ, để tìm các đơn hàng gần đây của một khách hàng, DBMS có thể quét toàn bộ bảng đơn hàng, đi qua một chỉ mục theo mã khách hàng, hoặc đọc một phân vùng chỉ chứa dữ liệu của một khoảng thời gian. Cách nào nhanh hơn phụ thuộc vào số dòng cần tìm, kích thước bảng, cấu trúc chỉ mục, dữ liệu đang nằm trong bộ nhớ đệm hay phải đọc từ thiết bị lưu trữ, và tải đồng thời của hệ thống.

Hiểu đường đi từ SQL đến kế hoạch thực thi giúp người phát triển đọc kết quả `EXPLAIN`, nhận ra nút thắt tài nguyên và tối ưu truy vấn dựa trên bằng chứng. Đây là phần kiến thức của hệ quản trị dữ liệu trong nền tảng hệ thống máy tính: truy vấn là một chương trình được DBMS lập kế hoạch và thực thi, đồng thời chịu các giới hạn của CPU, bộ nhớ, lưu trữ và đồng thời.

## 1. Từ câu SQL đến kết quả

Một DBMS thường xử lý truy vấn qua các giai đoạn sau. Chi tiết và tên gọi có thể khác nhau giữa PostgreSQL, MySQL, SQL Server, Oracle và các hệ quản trị khác, nhưng các ý tưởng chính tương tự nhau.

1. **Phân tích cú pháp:** kiểm tra cấu trúc SQL và tạo cây cú pháp.
2. **Phân tích ngữ nghĩa:** xác định bảng, cột, hàm, kiểu dữ liệu và quyền truy cập; kiểm tra tên và tính hợp lệ của biểu thức.
3. **Viết lại truy vấn:** chuẩn hóa hoặc biến đổi biểu thức để đưa về dạng dễ tối ưu, chẳng hạn đẩy điều kiện lọc qua một phép nối khi phép biến đổi vẫn giữ nguyên ngữ nghĩa.
4. **Tối ưu hóa:** ước lượng số dòng và chi phí của các phương án, chọn thứ tự nối bảng, cách truy cập dữ liệu và thuật toán thực hiện.
5. **Thực thi:** chạy các toán tử trong kế hoạch, lấy trang dữ liệu từ bộ nhớ đệm hoặc thiết bị lưu trữ, xử lý bản ghi và tạo kết quả.
6. **Trả kết quả:** chuyển các dòng cho ứng dụng hoặc ghi thay đổi theo giao dịch.

```mermaid
flowchart TD
    A[SQL từ ứng dụng] --> B[Phân tích cú pháp và ngữ nghĩa]
    B --> C[Viết lại truy vấn]
    C --> D[Ước lượng và tối ưu hóa]
    D --> E[Kế hoạch thực thi vật lý]
    E --> F[Đọc trang và chạy toán tử]
    F --> G[Kết quả cho ứng dụng]
    H[Thống kê và chỉ mục] --> D
    I[Bộ đệm và lưu trữ] <--> F
```

DBMS có thể lưu hoặc tái sử dụng kế hoạch đã biên dịch. Dù vậy, kế hoạch vẫn có thể thay đổi khi thống kê được cập nhật, chỉ mục thay đổi, tham số truy vấn khác đi hoặc cấu hình và phiên bản hệ quản trị thay đổi.

## 2. Cách đọc truy vấn theo quan hệ dữ liệu

SQL là ngôn ngữ khai báo: người viết nêu kết quả mong muốn, còn DBMS quyết định thứ tự và thuật toán thực hiện. Có thể hình dung truy vấn qua các phép toán quan hệ:

- **Lọc (selection):** giữ lại các dòng thỏa điều kiện `WHERE`.
- **Chiếu (projection):** giữ lại các cột cần thiết trong `SELECT`.
- **Nối (join):** ghép các dòng từ nhiều quan hệ theo điều kiện.
- **Nhóm và tổng hợp:** gom dòng theo khóa rồi tính `COUNT`, `SUM`, `AVG`, `MIN`, `MAX`.
- **Sắp xếp và giới hạn:** sắp thứ tự bằng `ORDER BY`, sau đó có thể lấy một phần bằng `LIMIT` hoặc cú pháp tương đương.

Ví dụ:

```sql
SELECT customer_id, SUM(total_amount) AS revenue
FROM orders
WHERE status = 'paid'
  AND created_at >= TIMESTAMP '2026-01-01 00:00:00'
GROUP BY customer_id
ORDER BY revenue DESC
LIMIT 20;
```

Về mặt logic, DBMS cần lọc các đơn hàng đã thanh toán từ thời điểm quy định, nhóm theo khách hàng, tính tổng tiền, sắp xếp doanh thu giảm dần và lấy 20 nhóm đầu. DBMS có quyền thực hiện những bước vật lý theo thứ tự khác nếu kết quả cuối cùng vẫn tương đương.

Một cách viết lại có thể đẩy phép lọc xuống gần nơi đọc dữ liệu nhất để giảm số dòng đi qua các bước sau. Tuy nhiên, không thể tùy tiện đổi thứ tự mọi phép toán. Ví dụ, đẩy điều kiện qua phía bên phải của `LEFT JOIN` có thể làm thay đổi việc giữ lại dòng không khớp. Người tối ưu truy vấn cần bảo toàn ngữ nghĩa của `NULL`, phép nối ngoài, hàm tổng hợp và thứ tự khi có yêu cầu tương ứng.

## 3. Kế hoạch logic và kế hoạch vật lý

**Kế hoạch logic** mô tả những phép toán cần thực hiện, chẳng hạn lọc, nối, nhóm và sắp xếp. **Kế hoạch vật lý** xác định DBMS thực hiện từng phép toán bằng cách nào: quét tuần tự hay dùng chỉ mục, nối lồng nhau hay nối băm, sắp xếp trong bộ nhớ hay trên đĩa.

Ví dụ một kế hoạch logic đơn giản:

```mermaid
flowchart TD
    A[Orders] --> B[Lọc status = paid]
    B --> C[Nhóm theo customer_id]
    C --> D[Tính SUM total_amount]
    D --> E[Sắp xếp revenue giảm dần]
    E --> F[Lấy 20 dòng]
```

Kế hoạch vật lý có thể thay thế nút đọc `Orders` bằng quét tuần tự hoặc quét chỉ mục; phép nhóm có thể dùng hash aggregation hoặc sort-based aggregation; phép sắp xếp có thể giữ trong RAM hoặc tràn ra tệp tạm. Một truy vấn vì vậy không chỉ có một cách thực thi duy nhất.

Trong nhiều DBMS, kế hoạch được biểu diễn như một cây toán tử. Các nút lá đọc dữ liệu từ bảng hoặc chỉ mục. Các nút phía trên nhận dòng từ nút con, xử lý rồi chuyển tiếp dòng hoặc tạo kết quả tổng hợp. Một số hệ thống dùng mô hình iterator, trong đó nút cha yêu cầu nút con cung cấp dòng tiếp theo. Một số hệ thống xử lý theo lô (vectorized execution), đưa nhiều dòng qua một toán tử cùng lúc để giảm chi phí gọi hàm và tận dụng CPU tốt hơn.

## 4. Bộ tối ưu hóa chọn kế hoạch như thế nào?

Bộ tối ưu hóa thường xây dựng nhiều phương án hợp lệ, ước lượng chi phí rồi chọn phương án có chi phí dự đoán thấp. Tìm kiếm toàn bộ kế hoạch có thể quá tốn kém khi truy vấn nối nhiều bảng, nên DBMS sử dụng các quy tắc, thuật toán tìm kiếm và giới hạn tìm kiếm riêng.

### 4.1. Thống kê và ước lượng số dòng

Một phần quan trọng của tối ưu hóa là dự đoán **cardinality**: số dòng mà mỗi toán tử sẽ đọc hoặc tạo ra. DBMS có thể duy trì các thông tin như:

- Số dòng và số trang ước lượng của bảng.
- Số giá trị phân biệt của một cột (distinct count).
- Giá trị nhỏ nhất, lớn nhất và histogram mô tả phân bố.
- Tỷ lệ `NULL`, tần suất của một số giá trị phổ biến và thống kê trên chỉ mục.
- Thống kê mở rộng về tương quan giữa các cột, nếu hệ quản trị hỗ trợ.

Giả sử bảng `orders` có 10 triệu dòng. Nếu điều kiện lọc được ước lượng giữ lại 1% số dòng, DBMS dự đoán khoảng 100.000 dòng đi tiếp. Nếu tỷ lệ thực tế là 40%, kế hoạch dựa trên ước lượng cũ có thể chọn thuật toán nối hoặc cấp phát bộ nhớ không phù hợp.

Ước lượng có thể sai khi dữ liệu lệch (skew), hai cột có tương quan, giá trị mới xuất hiện nhiều, thống kê đã cũ hoặc điều kiện dùng biểu thức mà bộ tối ưu không mô hình hóa tốt. Ví dụ `country = 'VN'` và `currency = 'VND'` có thể tương quan mạnh; giả định hai điều kiện độc lập sẽ đánh giá sai số dòng.

### 4.2. Mô hình chi phí

Chi phí kế hoạch thường kết hợp nhiều thành phần:

\[
C \approx C_{CPU} + C_{memory} + C_{I/O} + C_{network}
\]

Với DBMS chạy trên một máy, I/O và CPU thường chi phối nhiều quyết định. Trong hệ phân tán, chi phí truyền dữ liệu giữa các nút cũng có thể rất lớn. Công thức trên chỉ là mô hình tư duy; mỗi DBMS có mô hình chi phí, đơn vị và trọng số riêng.

Chi phí hiển thị bởi `EXPLAIN` thường là điểm ước lượng tương đối của bộ tối ưu, không phải số mili giây cam kết. Không nên so sánh trực tiếp con số cost giữa hai DBMS hoặc giữa các cấu hình khác nhau nếu không hiểu đơn vị và mô hình của chúng.

### 4.3. Vì sao số dòng ước lượng quan trọng?

Nếu đầu vào của một phép nối chỉ có vài dòng, nested loop có thể rất hiệu quả. Nếu đầu vào có hàng triệu dòng, hash join hoặc merge join có thể tốt hơn. Nếu bộ tối ưu dự đoán sai số dòng nhiều bậc độ lớn, nó có thể chọn sai thứ tự nối, dùng chỉ mục không phù hợp hoặc yêu cầu quá ít bộ nhớ.

Vì vậy, khi đọc kế hoạch, hãy so sánh `estimated rows` với `actual rows` ở các nút quan trọng. Chênh lệch lớn thường là dấu hiệu cần xem lại thống kê, phân bố dữ liệu, biểu thức lọc hoặc giả định tương quan giữa các điều kiện.

## 5. Các phương pháp truy cập bảng và chỉ mục

### 5.1. Quét tuần tự

**Sequential scan** đọc lần lượt các trang của bảng và kiểm tra điều kiện trên từng dòng. Quét tuần tự phù hợp khi truy vấn cần phần lớn dữ liệu, bảng nhỏ, hoặc việc đọc liên tục hiệu quả hơn việc nhảy qua nhiều vị trí trên đĩa.

Quét tuần tự không mặc nhiên là kế hoạch xấu. Nếu điều kiện trả về 70% số dòng, dùng chỉ mục có thể phải đọc nhiều trang dữ liệu rời rạc và tốn nhiều thao tác hơn quét bảng một lượt. Bộ nhớ đệm cũng có thể khiến quét bảng nhanh hơn dự đoán nếu trang đã nằm trong RAM.

### 5.2. Quét chỉ mục

Chỉ mục là cấu trúc phụ giúp tìm dòng theo khóa. Chỉ mục B+ tree thường hỗ trợ tìm kiếm bằng phép so sánh và quét theo khoảng. Với chỉ mục, DBMS có thể đi từ nút gốc qua các nút trung gian đến vùng lá, sau đó lấy địa chỉ dòng hoặc khóa chính để đọc dữ liệu bảng.

```sql
CREATE INDEX idx_orders_customer_created
    ON orders (customer_id, created_at);

SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = 42
  AND created_at >= TIMESTAMP '2026-01-01 00:00:00';
```

Chỉ mục ghép trên `(customer_id, created_at)` có thể hỗ trợ điều kiện bằng trên cột đầu và điều kiện khoảng trên cột tiếp theo. Khả năng tận dụng các cột phụ thuộc quy tắc của loại chỉ mục và DBMS. Với B+ tree truyền thống, thứ tự cột trong chỉ mục ghép có ý nghĩa; chỉ mục `(customer_id, created_at)` thường không tương đương với `(created_at, customer_id)`.

**Index scan** có thể phải đọc từng dòng dữ liệu từ bảng sau khi tìm được khóa. Nếu nhiều dòng khớp và các dòng nằm rải rác, việc đọc ngẫu nhiên có thể tốn kém. **Index-only scan** có thể trả kết quả từ chính chỉ mục khi chỉ mục chứa đủ cột cần thiết và các điều kiện hiển thị dữ liệu của DBMS cho phép.

Một số hệ quản trị có cặp toán tử **Bitmap Index Scan** và **Bitmap Heap Scan**: DBMS kết hợp các vị trí dòng thỏa điều kiện thành bitmap, rồi đọc trang bảng theo nhóm để giảm số lần truy cập rời rạc. Cách này hữu ích khi điều kiện chọn ra một tỷ lệ trung bình của bảng hoặc kết hợp nhiều chỉ mục.

### 5.3. Chi phí của chỉ mục

Chỉ mục tăng tốc một số truy vấn đọc nhưng có chi phí:

- Tốn dung lượng lưu trữ và bộ nhớ đệm.
- Làm thao tác `INSERT`, `UPDATE`, `DELETE` phải cập nhật thêm cấu trúc chỉ mục.
- Có thể gây phân mảnh hoặc tăng công việc bảo trì.
- Một chỉ mục ít được dùng vẫn chiếm tài nguyên và làm chậm ghi.

Không nên tạo chỉ mục cho mọi cột theo thói quen. Hãy dựa trên truy vấn thực tế, độ chọn lọc, thứ tự cột, tần suất ghi và dung lượng lưu trữ.

### 5.4. Điều kiện có thể sử dụng chỉ mục

Điều kiện lọc có dạng đơn giản trên cột thường dễ dùng chỉ mục hơn điều kiện bọc cột trong hàm hoặc phép tính. Ví dụ:

```sql
-- Có thể tận dụng chỉ mục trên created_at.
WHERE created_at >= TIMESTAMP '2026-01-01 00:00:00'

-- Có thể không dùng được chỉ mục B+ tree thông thường trên created_at.
WHERE DATE(created_at) = DATE '2026-01-01'
```

Với truy vấn thứ hai, có thể viết lại thành khoảng thời gian nửa mở để giữ ngữ nghĩa chính xác:

```sql
WHERE created_at >= TIMESTAMP '2026-01-01 00:00:00'
  AND created_at <  TIMESTAMP '2026-01-02 00:00:00'
```

Đây là ví dụ về điều kiện **SARGable**: biểu thức lọc được viết theo cách cho phép bộ tối ưu tìm kiếm bằng chỉ mục. Tuy nhiên, hàm trên cột vẫn có thể dùng chỉ mục biểu thức nếu DBMS hỗ trợ và chỉ mục phù hợp đã được tạo. Chuyển kiểu ngầm định, ký tự đại diện ở đầu chuỗi như `LIKE '%abc'`, hoặc phép toán không phù hợp với cấu trúc chỉ mục cũng có thể hạn chế khả năng sử dụng chỉ mục.

## 6. Các thuật toán nối bảng

Phép nối thường là phần tốn kém của truy vấn vì DBMS phải kết hợp các dòng từ hai đầu vào. Thuật toán phù hợp phụ thuộc vào kích thước đầu vào, thứ tự dữ liệu, chỉ mục và bộ nhớ sẵn có.

### 6.1. Nested loop join

Nested loop duyệt từng dòng ở đầu vào ngoài, rồi tìm các dòng khớp ở đầu vào trong. Nếu đầu vào trong có chỉ mục trên khóa nối, DBMS có thể tra cứu nhanh cho mỗi dòng ngoài.

```text
for each row in outer_input:
    find matching rows in inner_input
    emit joined rows
```

Độ phức tạp trực giác là số dòng ngoài nhân với chi phí tìm khớp ở đầu vào trong. Với hai bảng lớn không có chỉ mục phù hợp, nested loop có thể tạo ra rất nhiều phép so sánh và I/O. Với một bảng ngoài rất nhỏ và chỉ mục tốt ở bảng trong, nó lại có thể là lựa chọn tối ưu.

### 6.2. Hash join

Hash join thường xây dựng bảng băm từ một đầu vào (build side), sau đó duyệt đầu vào còn lại (probe side) để tìm khóa khớp. Nó phù hợp với phép nối bằng (`=`) và thường hiệu quả khi một đầu vào có thể được giữ trong bộ nhớ.

```text
hash_table = build_hash_table(build_input, join_key)
for each row in probe_input:
    for each match in hash_table[row.join_key]:
        emit joined row
```

Nếu bảng băm lớn hơn bộ nhớ được cấp, DBMS có thể chia dữ liệu thành các phân vùng và ghi một phần ra tệp tạm. Việc này gọi là **spill**. Hash join vẫn có thể hoàn tất, nhưng I/O bổ sung khiến thời gian tăng mạnh.

### 6.3. Merge join

Merge join cần hai đầu vào được sắp theo khóa nối. DBMS tiến đồng thời qua hai luồng đã sắp xếp, ghép các khóa bằng nhau. Nếu đầu vào đã có thứ tự thích hợp từ chỉ mục hoặc bước trước, merge join có thể tránh một lần sắp xếp lớn. Nếu chưa có thứ tự, chi phí sort hai đầu vào có thể đáng kể.

| Thuật toán | Thích hợp khi | Rủi ro chi phí |
|---|---|---|
| Nested loop | Một đầu vào nhỏ; đầu vào kia có chỉ mục tra cứu phù hợp | Số lần tra cứu tăng theo số dòng ngoài |
| Hash join | Nối bằng trên hai tập dữ liệu tương đối lớn; có đủ bộ nhớ cho build side | Bảng băm tràn bộ nhớ và phải dùng tệp tạm |
| Merge join | Hai đầu vào đã được sắp theo khóa nối hoặc việc sắp xếp có ích cho các bước khác | Chi phí sắp xếp và xử lý dữ liệu lớn |

Không có thuật toán nối nào luôn tốt nhất. Khi đọc kế hoạch, hãy xem số dòng thực tế ở hai đầu vào, điều kiện nối, thứ tự dữ liệu, bộ nhớ và dấu hiệu spill.

## 7. Nhóm, sắp xếp và các toán tử trung gian

### 7.1. Hash aggregation và sort aggregation

Với `GROUP BY`, DBMS có thể dùng hash aggregation: băm khóa nhóm và cập nhật bộ tổng hợp cho từng nhóm. Cách này tránh phải sắp xếp toàn bộ dữ liệu trước, nhưng cần bộ nhớ cho các nhóm. Nếu số nhóm quá lớn, cấu trúc băm có thể tràn ra đĩa.

Sort aggregation sắp xếp dòng theo khóa nhóm rồi xử lý các dòng cùng khóa liên tiếp. Nếu dữ liệu đã có thứ tự phù hợp, DBMS có thể tiết kiệm chi phí sort. Nếu phải sắp xếp lượng dữ liệu lớn, bộ nhớ và I/O trở thành yếu tố quan trọng.

### 7.2. Sắp xếp trong RAM và sắp xếp ngoài

Nếu dữ liệu cần sắp xếp vừa trong vùng nhớ được cấp, DBMS có thể hoàn tất sort trong RAM. Nếu không vừa, DBMS chia dữ liệu thành các đoạn nhỏ, sắp xếp từng đoạn rồi ghi ra tệp tạm và trộn các đoạn. Đây là external merge sort.

Sắp xếp ngoài giúp xử lý tập dữ liệu lớn hơn RAM, nhưng đọc và ghi tệp tạm làm tăng I/O. Truy vấn có `ORDER BY` trên nhiều dòng, `DISTINCT`, `GROUP BY` hoặc phép nối cần thứ tự đều có thể kích hoạt thao tác sort.

### 7.3. Pipeline và materialization

Trong mô hình pipeline, toán tử phía dưới chuyển dòng sang toán tử phía trên ngay khi dòng sẵn sàng. Điều này có thể giảm nhu cầu lưu toàn bộ kết quả trung gian. Một số thao tác như sort, hash build hoặc aggregate vẫn cần thu thập nhiều dòng trước khi phát kết quả.

**Materialization** lưu kết quả trung gian vào bộ nhớ hoặc vùng lưu trữ tạm. Nó có thể hữu ích khi kết quả được dùng nhiều lần hoặc cần tạo ranh giới thực thi, nhưng cũng làm tăng mức dùng bộ nhớ và I/O. Khi đọc kế hoạch, hãy để ý các nút sort, spool, materialize hoặc temporary table tùy tên gọi của DBMS.

## 8. CPU: chi phí xử lý từng dòng

CPU thực hiện các phép so sánh, tính toán biểu thức, giải mã kiểu dữ liệu, kiểm tra điều kiện, băm khóa, cập nhật bộ tổng hợp và điều khiển luồng thực thi. Một truy vấn có thể bị giới hạn bởi CPU dù không đọc nhiều dữ liệu từ thiết bị lưu trữ.

Các nguyên nhân phổ biến làm tăng chi phí CPU gồm:

- Xử lý quá nhiều dòng do điều kiện lọc yếu hoặc được áp dụng quá muộn.
- Nhiều phép tính trên từng dòng, biểu thức phức tạp hoặc hàm tốn kém.
- So sánh chuỗi dài, chuyển đổi kiểu lặp lại hoặc xử lý JSON/XML lớn.
- Hash join, hash aggregation hoặc sort trên tập dữ liệu lớn.
- Nhiều lần gọi toán tử theo từng dòng thay vì xử lý theo lô.
- Tranh chấp khóa hoặc lập lịch luồng khi có nhiều truy vấn đồng thời.

Một cách giảm CPU thường là giảm số dòng và số cột cần xử lý càng sớm càng tốt. Tránh `SELECT *` nếu ứng dụng chỉ cần một vài cột. Điều kiện lọc có thể được đẩy xuống gần nguồn dữ liệu nếu việc biến đổi bảo toàn kết quả.

DBMS có thể dùng vectorized execution, SIMD và các đường xử lý tối ưu cho kiểu dữ liệu phổ biến. Những kỹ thuật này cải thiện hiệu quả thực thi nhưng không thay thế việc chọn kế hoạch hợp lý: xử lý nhanh từng dòng vẫn tốn kém nếu truy vấn phải xử lý hàng tỷ dòng không cần thiết.

## 9. Bộ nhớ: buffer pool, vùng làm việc và spill

### 9.1. Buffer pool và bộ nhớ đệm trang

DBMS thường duy trì một vùng bộ nhớ đệm để giữ các trang dữ liệu và chỉ mục đã đọc từ lưu trữ. Khi truy vấn cần một trang:

1. DBMS kiểm tra trang có trong buffer pool hay không.
2. Nếu có, truy vấn đọc trang từ RAM (buffer hit).
3. Nếu không, DBMS yêu cầu hệ thống lưu trữ đọc trang vào bộ nhớ (buffer miss), sau đó tiếp tục xử lý.

RAM nhanh hơn lưu trữ bền vững rất nhiều, vì vậy cùng một truy vấn có thể nhanh hơn đáng kể khi dữ liệu nằm trong cache. Cần phân biệt buffer pool của DBMS với page cache của hệ điều hành; một số hệ quản trị dùng I/O trực tiếp hoặc cơ chế khác nên quan hệ giữa hai lớp cache không giống nhau trong mọi hệ thống.

### 9.2. Bộ nhớ làm việc cho sort và hash

Ngoài buffer pool, DBMS cần bộ nhớ tạm cho các toán tử như sort, hash join và hash aggregation. Mức bộ nhớ có thể được cấp theo truy vấn, theo toán tử hoặc theo chính sách của hệ thống.

Nếu vùng nhớ quá nhỏ, DBMS có thể spill dữ liệu trung gian ra đĩa. Nếu cấp quá nhiều bộ nhớ cho từng truy vấn, nhiều truy vấn chạy đồng thời có thể cạnh tranh RAM, làm hệ điều hành swap hoặc khiến hệ thống thiếu bộ nhớ.

Vì vậy, tăng cấu hình bộ nhớ làm việc không phải lúc nào cũng cải thiện hiệu năng. Cần xét cả kích thước mỗi truy vấn, số truy vấn đồng thời, số toán tử chạy song song và tổng RAM khả dụng.

### 9.3. Vì sao giữ quá nhiều dữ liệu cũng tốn bộ nhớ?

Một truy vấn chỉ trả về 20 dòng vẫn có thể cần sắp xếp hàng triệu dòng trước khi xác định 20 dòng đứng đầu. Nếu DBMS không thể dùng chỉ mục phù hợp để đọc theo thứ tự và dừng sớm, vùng nhớ tạm có thể rất lớn. Tương tự, `DISTINCT` hoặc `GROUP BY` có thể cần lưu trạng thái cho nhiều giá trị phân biệt dù kết quả cuối cùng nhỏ.

Khi tối ưu, hãy tìm hiểu số dòng đi vào từng toán tử chứ không chỉ số dòng trả về cho ứng dụng.

## 10. I/O: trang dữ liệu, lưu trữ và tệp tạm

### 10.1. Đọc trang và tính cục bộ

DBMS thường đọc dữ liệu theo trang hoặc khối thay vì đọc từng trường riêng lẻ. Kích thước trang và cấu trúc lưu trữ phụ thuộc hệ quản trị. Một truy vấn quét tuần tự có thể đọc nhiều trang liên tiếp, tận dụng read-ahead và băng thông thiết bị. Một index scan có thể nhảy đến nhiều trang khác nhau, tạo I/O ngẫu nhiên.

I/O ngẫu nhiên thường có độ trễ cao hơn đọc tuần tự, đặc biệt với thiết bị có chi phí truy cập vị trí lớn. SSD giảm chênh lệch so với ổ đĩa quay, nhưng vẫn có giới hạn về độ trễ, thông lượng, hàng đợi và số thao tác I/O. Khi phần lớn trang đã nằm trong RAM, chi phí thiết bị có thể không còn là nút thắt chính.

### 10.2. Đọc nhiều hơn mức cần thiết

Một truy vấn có thể gây **read amplification** nếu phải đọc nhiều trang để lấy một lượng nhỏ dữ liệu hữu ích. Ví dụ, chỉ mục có thể tìm được nhiều dòng nhưng mỗi dòng lại nằm trên trang khác nhau. Chỉ mục không bao phủ đủ cột cũng khiến DBMS phải quay lại bảng để đọc thêm dữ liệu.

Các cách giảm lượng đọc gồm:

- Lọc theo khóa có chỉ mục phù hợp.
- Chỉ chọn các cột thực sự cần thiết.
- Dùng chỉ mục bao phủ khi lợi ích đọc lớn hơn chi phí duy trì.
- Chia phân vùng để loại bỏ vùng dữ liệu không liên quan.
- Giữ truy vấn có điều kiện giới hạn rõ ràng và kiểu dữ liệu phù hợp.

### 10.3. Phân vùng và partition pruning

Partitioning chia một bảng lớn thành nhiều phân vùng theo khóa hoặc quy tắc. Nếu truy vấn có điều kiện tương thích với khóa phân vùng, DBMS có thể loại bỏ các phân vùng không liên quan (partition pruning), giảm số trang phải đọc.

Ví dụ, bảng sự kiện được phân vùng theo tháng có thể chỉ cần đọc các phân vùng trong khoảng thời gian truy vấn. Nếu điều kiện không thể suy ra từ khóa phân vùng, DBMS vẫn có thể phải đọc nhiều hoặc tất cả phân vùng. Phân vùng cũng làm tăng độ phức tạp quản trị và không thay thế chỉ mục cho các truy vấn cần tìm kiếm bên trong từng phân vùng.

### 10.4. I/O ghi và cập nhật dữ liệu

Truy vấn đọc có thể tạo I/O ghi gián tiếp khi DBMS phải ghi các kết quả sort hoặc hash spill ra tệp tạm. Với truy vấn thay đổi dữ liệu, một lệnh `UPDATE` có thể phải cập nhật bảng, nhiều chỉ mục và nhật ký giao dịch; do đó chi phí ghi phụ thuộc số cấu trúc bị ảnh hưởng và cơ chế bảo đảm độ bền. Truy vấn đọc dài cũng có thể giữ phiên bản dữ liệu cũ hoặc ảnh hưởng công việc bảo trì trong hệ thống dùng MVCC.

## 11. Một truy vấn có thể nghẽn ở đâu?

| Dấu hiệu | Nút thắt có thể có | Hướng kiểm tra |
|---|---|---|
| CPU cao, I/O thấp | Nhiều dòng, biểu thức đắt, hash/sort hoặc chuyển đổi kiểu | Số dòng thực tế, thời gian toán tử, điều kiện lọc và phép tính |
| I/O đọc cao | Quét nhiều trang, cache miss, truy cập ngẫu nhiên | Số trang đọc, buffer hit/read, chỉ mục và partition pruning |
| RAM tăng, có tệp tạm | Sort/hash vượt vùng nhớ làm việc | Spill, số nhóm, kích thước build side, truy vấn đồng thời |
| Trả ít dòng nhưng chạy lâu | Nhiều dòng trung gian hoặc sắp xếp trước `LIMIT` | Rows ở từng nút, thứ tự thực thi và khả năng dùng chỉ mục |
| Thời gian thay đổi mạnh giữa các lần chạy | Cache nóng/lạnh, tải đồng thời, thống kê hoặc tham số khác nhau | Lặp lại phép đo, trạng thái cache, kế hoạch và tải hệ thống |
| Truy vấn chờ dù CPU và I/O thấp | Chờ khóa, kết nối, tài nguyên hoặc mạng | Wait events, lock, pool kết nối và trạng thái giao dịch |

Thời gian truy vấn quan sát được có thể gồm thời gian CPU, thời gian chờ I/O, chờ khóa, chờ tài nguyên, truyền kết quả qua mạng và thời gian ứng dụng tiêu thụ kết quả. Một kế hoạch có thời gian thực thi phía máy chủ thấp vẫn có thể khiến ứng dụng chậm nếu trả quá nhiều dữ liệu hoặc mạng bị giới hạn.

## 12. Đọc và diễn giải EXPLAIN

`EXPLAIN` yêu cầu DBMS trình bày kế hoạch thực thi. Cú pháp và các cột kết quả khác nhau giữa các hệ quản trị. Trong PostgreSQL, có thể dùng:

```sql
EXPLAIN
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = 42
  AND created_at >= TIMESTAMP '2026-01-01 00:00:00';
```

`EXPLAIN ANALYZE` thực thi câu truy vấn rồi báo số liệu thực tế:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = 42
  AND created_at >= TIMESTAMP '2026-01-01 00:00:00';
```

Với `EXPLAIN ANALYZE`, hãy nhớ câu lệnh được chạy thật. Khi phân tích `INSERT`, `UPDATE` hoặc `DELETE`, dùng môi trường thử nghiệm hoặc giao dịch có thể rollback theo đúng đặc tính của hệ quản trị; một số tác động phụ hoặc lệnh ngoài giao dịch có thể không được hoàn tác như mong đợi.

### 12.1. Những trường cần quan sát

- **Node type:** toán tử đang chạy, chẳng hạn Seq Scan, Index Scan, Hash Join, Sort hoặc Aggregate.
- **Estimated rows:** số dòng bộ tối ưu dự đoán.
- **Actual rows:** số dòng thực tế được tạo ra ở mỗi lần chạy nút.
- **Loops:** số lần nút được thực thi. Khi có nhiều vòng lặp, cần đọc `actual rows` cùng `loops` để hiểu tổng lượng dòng xử lý.
- **Startup/total cost:** chi phí ước lượng để bắt đầu và hoàn tất nút; không phải thời gian thực.
- **Actual time:** thời gian thực tế trong lần chạy được đo, chịu ảnh hưởng cache và tải tại thời điểm đó.
- **Buffers:** số trang được tìm thấy trong cache hoặc phải đọc, tùy định dạng của hệ quản trị.
- **Sort method / memory / disk:** thuật toán sort, bộ nhớ sử dụng và dấu hiệu ghi tệp tạm.

Ví dụ giản lược:

```text
Hash Join  (cost=120.00..950.00 rows=5000 width=32)
            (actual time=8.1..45.7 rows=62000 loops=1)
  Hash Cond: (o.customer_id = c.customer_id)
  -> Seq Scan on orders o
       (cost=0.00..700.00 rows=50000 width=24)
       (actual time=0.2..20.0 rows=620000 loops=1)
  -> Hash
       (cost=80.00..80.00 rows=4000 width=16)
       (actual time=2.0..2.0 rows=3900 loops=1)
       -> Seq Scan on customers c
```

Trong ví dụ, đầu vào `orders` thực tế có 620.000 dòng trong khi ước lượng chỉ 50.000. Đầu ra join là 62.000 dòng nhưng ước lượng 5.000. Chênh lệch này gợi ý cần xem lại thống kê hoặc điều kiện nối. Chưa thể kết luận hash join là sai chỉ từ một đoạn kế hoạch: cần xem toàn bộ cây, thời gian, buffers, phân bố dữ liệu và các phương án khả thi.

### 12.2. Quy trình phân tích có hệ thống

1. Chạy truy vấn với cùng tham số và điều kiện gần với tải thật.
2. Xác định nút có nhiều dòng nhất và các nút tiêu tốn thời gian hoặc I/O đáng kể.
3. So sánh estimated rows với actual rows để tìm sai lệch cardinality.
4. Kiểm tra số trang đọc, cache hit, sort/hash spill và số vòng lặp.
5. Xem điều kiện lọc có dùng được chỉ mục hay phân vùng không.
6. Thay đổi một yếu tố, chạy lại trong điều kiện đo tương đương và so sánh kết quả.

Không nên chỉ nhìn nút có `actual time` lớn nhất rồi kết luận đó là nguyên nhân gốc. Thời gian ở nút cha có thể bao gồm thời gian chờ hoặc thời gian của các nút con, tùy cách DBMS đo và hiển thị. Cần đọc cấu trúc cây và hiểu cách cộng thời gian của hệ quản trị.

## 13. Tối ưu truy vấn từ ví dụ thực tế

Giả sử ứng dụng hiển thị 20 đơn hàng gần đây nhất của một khách hàng:

```sql
SELECT *
FROM orders
WHERE customer_id = 42
ORDER BY created_at DESC
LIMIT 20;
```

Nếu bảng có hàng chục triệu dòng và chưa có chỉ mục phù hợp, DBMS có thể quét nhiều dòng, sắp xếp kết quả rồi lấy 20 dòng. Ta có thể kiểm tra kế hoạch và cân nhắc chỉ mục ghép:

```sql
CREATE INDEX idx_orders_customer_created_desc
    ON orders (customer_id, created_at DESC);
```

Sau đó truy vấn chỉ lấy các cột ứng dụng cần:

```sql
SELECT order_id, created_at, total_amount, status
FROM orders
WHERE customer_id = 42
ORDER BY created_at DESC
LIMIT 20;
```

Với chỉ mục phù hợp, DBMS có thể tìm vùng khóa của khách hàng, đọc theo thứ tự thời gian và dừng sau 20 dòng. Nhưng cần đo thực tế: nếu khách hàng có ít đơn, quét bảng nhỏ có thể vẫn nhanh; nếu chỉ mục làm tăng chi phí ghi quá nhiều, lợi ích tổng thể có thể không đáng.

### 13.1. Phân trang sâu

Phân trang bằng `OFFSET` lớn có thể buộc DBMS đi qua nhiều dòng trước khi trả trang tiếp theo:

```sql
SELECT order_id, created_at
FROM orders
WHERE customer_id = 42
ORDER BY created_at DESC, order_id DESC
LIMIT 20 OFFSET 100000;
```

Với giao diện cuộn liên tục, **keyset pagination** có thể hiệu quả hơn bằng cách dùng khóa của dòng cuối trang trước:

```sql
SELECT order_id, created_at
FROM orders
WHERE customer_id = 42
  AND (created_at, order_id) < (:last_created_at, :last_order_id)
ORDER BY created_at DESC, order_id DESC
LIMIT 20;
```

Cú pháp so sánh bộ giá trị cần được điều chỉnh theo DBMS. Cần có thứ tự ổn định, thường bằng cách thêm khóa duy nhất vào `ORDER BY`, để các dòng có cùng `created_at` không bị bỏ sót hoặc lặp lại giữa các trang.

## 14. Tải đồng thời và giới hạn tài nguyên

Một truy vấn riêng lẻ có thể chạy nhanh nhưng hệ thống vẫn chậm khi hàng trăm truy vấn cùng hoạt động. Các truy vấn cạnh tranh CPU, RAM, băng thông lưu trữ, bộ đệm, khóa và kết nối.

Nếu mỗi truy vấn được cấp 256 MB bộ nhớ làm việc và 100 truy vấn đồng thời đều dùng mức tối đa, nhu cầu lý thuyết có thể lên tới 25 GB, chưa tính buffer pool, tiến trình DBMS, hệ điều hành và các dịch vụ khác. Đây là lý do cấu hình bộ nhớ cần được đánh giá theo tải đồng thời chứ không chỉ theo một truy vấn mẫu.

Một số DBMS cung cấp giới hạn bộ nhớ theo truy vấn, theo người dùng hoặc theo nhóm workload. Connection pool giúp hạn chế số kết nối hoạt động cùng lúc, nhưng giới hạn quá thấp có thể tạo hàng đợi ở ứng dụng. Cần quan sát cả thời gian truy vấn trong DBMS lẫn thời gian chờ lấy kết nối.

Giao dịch dài có thể giữ khóa hoặc phiên bản dữ liệu lâu hơn, làm tăng xung đột và cản trở công việc dọn dẹp. Trong hệ thống MVCC, truy vấn đọc dài có thể khiến các phiên bản cũ phải được giữ lại lâu hơn. Vì vậy, thời gian chạy, thời gian giữ giao dịch và thời gian chờ khóa là những yếu tố khác nhau cần được theo dõi.

## 15. Các kỹ thuật thực hành hữu ích

- Viết điều kiện lọc rõ ràng, có kiểu dữ liệu phù hợp và có thể tận dụng chỉ mục.
- Chỉ lấy các cột cần thiết; tránh truyền dữ liệu thừa qua mạng.
- Chọn chỉ mục dựa trên truy vấn, thứ tự lọc/sắp xếp và tần suất cập nhật.
- Cập nhật thống kê theo cơ chế phù hợp để bộ tối ưu có ước lượng gần thực tế.
- Dùng phân vùng khi mẫu truy vấn có thể loại bỏ phần lớn dữ liệu theo khóa phân vùng.
- Giới hạn kích thước tập kết quả và dùng phân trang ổn định.
- Đo trên dữ liệu có phân bố và quy mô gần với môi trường thực tế.
- So sánh kế hoạch và số liệu thực tế trước, sau khi thay đổi.
- Theo dõi truy vấn chậm, truy vấn tiêu thụ nhiều I/O, spill và thời gian chờ tài nguyên.

Không nên ép DBMS dùng một chỉ mục hoặc thuật toán nối chỉ vì một lần thử nghiệm có vẻ nhanh hơn. Hint có thể hữu ích trong trường hợp đặc biệt, nhưng thường làm kế hoạch kém linh hoạt khi dữ liệu và tải thay đổi. Trước khi dùng hint, hãy kiểm tra thống kê, truy vấn, chỉ mục và phiên bản DBMS.

## 16. Những hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu chính xác |
|---|---|
| Quét tuần tự luôn chậm | Quét tuần tự có thể tốt nhất khi cần phần lớn bảng hoặc bảng nhỏ |
| Có chỉ mục là truy vấn sẽ nhanh | Chỉ mục có chi phí duy trì; DBMS chỉ dùng khi ước lượng thấy có lợi |
| `LIMIT 20` nghĩa là chỉ xử lý 20 dòng | DBMS có thể phải đọc, lọc hoặc sắp xếp rất nhiều dòng trước đó |
| Kết quả truy vấn ít thì cần ít bộ nhớ | Sort, hash và aggregate có thể giữ lượng dữ liệu trung gian lớn |
| CPU thấp chứng minh truy vấn tối ưu | Truy vấn có thể đang chờ I/O, khóa, kết nối hoặc tài nguyên khác |
| Cost trong EXPLAIN là mili giây | Cost thường là đơn vị ước lượng nội bộ, không phải thời gian thực |
| Tăng bộ nhớ làm mọi truy vấn nhanh hơn | Cấp phát quá nhiều có thể làm các truy vấn đồng thời tranh chấp RAM |

## 17. Tình huống tổng hợp: báo cáo doanh thu theo khách hàng

Một báo cáo tổng hợp doanh thu theo khách hàng trong quý gần nhất đang chạy chậm. Trước khi thêm chỉ mục, cần trả lời các câu hỏi:

1. Truy vấn đang đọc bao nhiêu dòng từ `orders`? Bộ tối ưu ước lượng bao nhiêu dòng?
2. Điều kiện thời gian có thể loại bỏ phân vùng hoặc dùng chỉ mục không?
3. Bảng `customers` có được nối bằng khóa phù hợp và có kích thước nhỏ hơn nhiều không?
4. Phép nối đang dùng nested loop, hash join hay merge join? Đầu vào build side có vừa RAM không?
5. Phép nhóm và sắp xếp có spill ra tệp tạm không?
6. Thời gian chủ yếu nằm ở CPU, đọc trang, ghi tệp tạm hay chờ tài nguyên?

Một quy trình cải thiện có thể là:

- Xác minh truy vấn và kết quả đúng với yêu cầu nghiệp vụ.
- Đọc `EXPLAIN ANALYZE` và số liệu buffers để xác định lượng đọc thực tế.
- Cập nhật thống kê nếu cardinality sai lệch rõ rệt.
- Đánh giá chỉ mục hoặc phân vùng theo điều kiện lọc thực tế.
- Giảm cột trung gian, lọc sớm và kiểm tra thứ tự nối.
- Kiểm tra memory grant và spill dưới tải đồng thời đại diện.
- Đo lại cùng tập dữ liệu, cùng tham số và điều kiện cache tương đương.

Mục tiêu là giảm tổng công việc mà DBMS phải làm để tạo ra kết quả đúng. Một kế hoạch có ít dòng trung gian hơn, ít trang đọc hơn và không spill thường có tiềm năng tốt hơn, nhưng kết luận cuối cùng phải dựa trên phép đo và yêu cầu tải thực tế.

## 18. Những điểm cần ghi nhớ

- SQL mô tả kết quả mong muốn; bộ tối ưu chọn kế hoạch vật lý để tạo kết quả đó.
- Cardinality và thống kê ảnh hưởng mạnh đến lựa chọn quét bảng, chỉ mục, thứ tự nối và thuật toán nối.
- CPU xử lý biểu thức và từng dòng; RAM giữ trang, cấu trúc hash, nhóm và dữ liệu sắp xếp; I/O đọc trang và ghi dữ liệu hoặc tệp tạm.
- Chỉ mục giúp tìm dữ liệu có chọn lọc nhưng làm tăng dung lượng và chi phí ghi.
- Nested loop, hash join và merge join phù hợp với các hình dạng dữ liệu và điều kiện khác nhau.
- Sort/hash spill là dấu hiệu toán tử vượt vùng nhớ được cấp; tăng bộ nhớ cần xét cả tải đồng thời.
- `EXPLAIN ANALYZE` giúp đối chiếu dự đoán với thực tế, nhưng cần đọc cả số dòng, loops, buffers, thời gian và cấu trúc cây.
- Tối ưu truy vấn phải được đo trên dữ liệu và tải đại diện, đồng thời giữ nguyên ngữ nghĩa của câu SQL.

Khi một truy vấn chậm, hãy lần theo dữ liệu từ nguồn đọc đến từng toán tử trung gian và kết quả cuối. Xác định bao nhiêu dòng được đọc, giữ trong bộ nhớ, ghi tạm và truyền đi; sau đó mới chọn thay đổi phù hợp. Cách tiếp cận này nối được câu SQL với cách DBMS sử dụng CPU, bộ nhớ và I/O trong hệ thống thực tế.
