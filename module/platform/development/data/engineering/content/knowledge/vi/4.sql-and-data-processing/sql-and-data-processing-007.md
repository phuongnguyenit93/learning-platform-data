# Đọc execution plan và phân tích chi phí truy vấn

Một truy vấn trả đúng kết quả vẫn có thể đọc quá nhiều dữ liệu, chuyển quá nhiều bản ghi giữa các máy hoặc cần bộ nhớ lớn hơn tài nguyên được cấp. Tối ưu chỉ bằng cách sửa câu SQL theo kinh nghiệm dễ làm thay đổi ý nghĩa mà chưa xử lý đúng điểm tốn tài nguyên.

Execution plan, hay kế hoạch thực thi, cho biết bộ máy dự định hoặc đã thực hiện truy vấn bằng những phép toán nào. Đọc kế hoạch giúp nối biểu thức SQL với công việc thực tế: đọc nguồn nào, lọc ở đâu, kết hợp bao nhiêu dòng, sắp xếp gì và phân phối dữ liệu như thế nào.

Trong chương SQL và xử lý dữ liệu của mô-đun kỹ thuật dữ liệu, bài này giúp bạn:

- Phân biệt kế hoạch ước lượng và thông tin thực thi thực tế.
- Theo dõi đường đi dữ liệu qua scan, filter, join, aggregate và sort.
- Nhận diện sai lệch số dòng, đọc dư, thiếu bộ nhớ, chuyển dữ liệu và lệch tải.
- Phân biệt chi phí optimizer với độ trễ, tài nguyên và chi phí sử dụng nền tảng.
- Xây quy trình tối ưu có giả thuyết, kiểm tra đúng kết quả và đo lường phù hợp.

Các tên phép toán và kế hoạch trong bài là ví dụ khái niệm. Tên trường, đơn vị, cách tổng hợp số liệu và cú pháp lấy kế hoạch khác nhau giữa các bộ máy SQL, kho dữ liệu và Spark SQL. Khi áp dụng, cần đọc đúng định nghĩa của công cụ đang dùng.

## 1. Kế hoạch thực thi là gì?

Một câu SQL mô tả kết quả mong muốn. Optimizer lựa chọn cách thực hiện dựa trên khả năng bộ máy, cấu trúc dữ liệu, thống kê và cấu hình. Những truy vấn có hình thức khác nhau có thể tạo cùng kế hoạch; cùng một câu SQL cũng có thể có kế hoạch khác khi dữ liệu hoặc điều kiện thực thi thay đổi.

Có thể phân biệt:

| Loại thông tin | Cho biết điều gì? | Giới hạn |
| --- | --- | --- |
| Kế hoạch logic | Những phép toán và quan hệ cần tính | Chưa nhất thiết chỉ ra cách thực hiện vật lý |
| Kế hoạch vật lý ước lượng | Cách dự kiến đọc, nối và xử lý cùng số liệu dự đoán | Không chứng minh thời gian hoặc số dòng thực tế |
| Kế hoạch kèm thống kê thực thi | Các phép toán thực tế và số liệu được thu thập | Có thể cần chạy truy vấn, có tải và giới hạn quan sát |
| Hồ sơ thực thi phân tán | Stage, task, trao đổi dữ liệu, thời gian và tài nguyên | Cần hiểu số liệu ở cấp tác vụ, máy và toàn truy vấn |

Một cú pháp minh họa thường gặp là:

```sql
EXPLAIN
SELECT store_id, SUM(amount_vnd)
FROM orders
WHERE status = 'PAID'
GROUP BY store_id;
```

Không phải môi trường nào cũng có cùng cú pháp hoặc cùng nội dung đầu ra. Những chế độ tương đương “analyze”, “profile” hoặc “actual” có thể thực sự chạy truy vấn. Cần biết rõ hành vi trước khi dùng, đặc biệt với tác vụ ghi hoặc truy vấn nặng; lấy kế hoạch ước lượng và thực thi để lấy thống kê là hai hoạt động khác nhau.

Trong môi trường có lịch sử truy vấn, có thể bắt đầu từ hồ sơ của lần chạy đã có thay vì lập tức chạy lại một công việc tốn tài nguyên.

## 2. Đọc cây kế hoạch theo đường dữ liệu

Một kế hoạch thường có dạng cây hoặc đồ thị. Các nút lá đọc đầu vào; các phép toán phía sau nhận đầu ra của nút trước và tiếp tục xử lý. Với dạng cây thường gặp, theo dõi từ lá lên gốc giúp hiểu dòng dữ liệu, nhưng cần kiểm tra quy ước trình bày của công cụ.

Ví dụ khái niệm:

```text
Aggregate: GROUP BY store_id, SUM(item_value)
  Join: orders.store_id = stores.store_id
    Join: order_items.order_id = orders.order_id
      Scan: order_items
      Filter: order date and status
        Scan: orders
    Scan: stores
```

Cách đọc:

1. Đọc đơn hàng và áp dụng điều kiện ngày cùng trạng thái.
2. Kết hợp các đơn được chọn với dòng sản phẩm.
3. Kết hợp với danh mục cửa hàng.
4. Tổng hợp theo cửa hàng.

Kế hoạch vật lý có thể đổi thứ tự nối, đưa filter xuống gần nguồn hoặc tính toán trước một phần tổng hợp. Không nên suy ra cách thực thi chỉ từ thứ tự viết bảng trong câu SQL.

Với xử lý phân tán, một số đoạn có thể chạy đồng thời trên nhiều phân vùng. Những nút exchange hoặc các stage cho biết nơi dữ liệu được phân phối lại. Cần xem cả đường phụ thuộc và những đoạn song song thay vì coi mọi dòng trong kế hoạch là một bước tuần tự.

## 3. Hiểu số liệu trước khi kết luận

| Chỉ số thường gặp | Câu hỏi cần hỏi |
| --- | --- |
| Estimated rows | Optimizer dự kiến bao nhiêu dòng tại đầu ra nút này? |
| Actual rows | Số thực tế là mỗi vòng, mỗi tác vụ hay toàn nút? |
| Rows read hoặc input rows | Đã đọc bao nhiêu dòng để tạo số dòng đầu ra? |
| Width hoặc bytes | Dữ liệu rộng bao nhiêu, đơn vị là ước lượng hay đo thực tế? |
| Loops | Phép toán chạy lại bao nhiêu lần và số liệu có phải trung bình mỗi lần không? |
| Cost | Đơn vị mô hình là gì, có bao gồm nút con không? |
| Time | Thời gian tự xử lý, gồm nút con, thời gian chờ hay tổng thời gian các tác vụ? |
| Memory | Cấp phát, dùng đỉnh hay dùng thực tế theo cách đo nào? |
| Spill | Có ghi dữ liệu tạm ra phương tiện khác vì vượt khả năng giữ trong bộ nhớ không? |
| Read/shuffle/write bytes | Dữ liệu đọc, trao đổi và ghi được đo ở ranh giới nào? |

Không nên cộng mọi con số thời gian hoặc chi phí trong một cây kế hoạch. Một nút có thể bao gồm thời gian của nút con; các nhánh có thể chạy song song. Tổng thời gian tích lũy của nhiều tác vụ cũng có thể lớn hơn thời gian người dùng chờ.

### 3.1. Số dòng đầu ra khác số dòng phải đọc

Một scan có thể đọc 30 triệu dòng rồi chỉ đưa ra 80 nghìn dòng sau lọc. Nhìn riêng số dòng đầu ra sẽ bỏ qua phần công việc đọc và kiểm tra các dòng bị loại.

Trong hệ thống cột, số byte đọc cũng phụ thuộc các cột được truy cập, nén, pruning và cấu trúc lưu trữ. Hai phép đọc cùng số dòng không nhất thiết có cùng chi phí tài nguyên.

### 3.2. Rows và loops phải được diễn giải cùng nhau

Giả sử công cụ ghi rõ rằng `actual rows` là trung bình đầu ra mỗi lần gọi:

```text
Index lookup on order_items
actual rows per loop = 4
loops = 80,000
```

Tổng đầu ra qua các lần gọi xấp xỉ `4 × 80.000 = 320.000 dòng`. Nếu số liệu đã là tổng, không nhân lần nữa. Với số trung bình đã làm tròn, phép nhân cũng chỉ cho kết quả xấp xỉ.

Cách hiểu tương tự áp dụng khi công cụ hiển thị số liệu theo task hoặc partition. Cần xem cả tổng, phân phối và giá trị lớn nhất khi chúng có ý nghĩa.

## 4. Scan và filter: dữ liệu được đọc ở đâu?

Những tên như table scan, sequential scan, columnar scan, index scan hoặc index seek mô tả các cách tiếp cận dữ liệu khác nhau. Tên gọi không đủ để kết luận tốt hoặc xấu.

| Hiện tượng | Câu hỏi phân tích |
| --- | --- |
| Đọc phần lớn một bảng lớn | Truy vấn thực sự cần phạm vi đó hay điều kiện chưa được tận dụng? |
| Dùng index nhưng đọc rất nhiều dòng | Điều kiện có đủ chọn lọc không, có nhiều lần tra cứu tiếp theo không? |
| Chỉ lấy vài dòng sau khi scan lớn | Có thể giảm đầu vào sớm hơn hoặc tổ chức lưu trữ phù hợp hơn không? |
| Nhiều cột rộng đi qua nhiều phép toán | Các cột đó có thực sự cần cho kết quả không? |
| Đọc ít phân vùng hơn tổng số | Có pruning; cần kiểm tra mức giảm và tính đúng của điều kiện |

Một scan toàn bộ có thể là lựa chọn hợp lý khi cần hầu hết dữ liệu. Một index có thể hữu ích với truy cập chọn lọc nhưng không luôn tốt hơn cho phép tổng hợp rộng. Không phải nền tảng nào cũng có cơ chế index truyền thống để người dùng tạo và quản lý.

### 4.1. Predicate pushdown và pruning

Predicate pushdown đưa việc lọc đến gần nguồn đọc khi bộ máy có thể thực hiện. Pruning bỏ qua phân vùng, tệp, khối hoặc đơn vị lưu trữ không cần đọc dựa trên điều kiện và metadata phù hợp.

Hai khái niệm liên quan nhưng không giống nhau. Một bộ máy có thể lọc trong scan nhưng vẫn đọc nhiều dữ liệu; nó cũng có thể bỏ qua nhiều tệp trước khi giải mã các dòng bên trong.

Điều kiện đặt trong SQL không tự chứng minh pruning đã xảy ra. Cần xem số phân vùng hoặc byte thực tế được đọc và cách bộ máy diễn giải điều kiện.

### 4.2. Hàm trên cột lọc có thể ảnh hưởng cách đọc

Giả sử `created_at` trong ví dụ là timestamp theo một quy ước thời gian đã thống nhất, không cần chuyển múi giờ cho câu hỏi đang xét. Hai dạng điều kiện có thể cùng mục đích:

```sql
WHERE CAST(created_at AS DATE) = DATE '2026-10-20'
```

```sql
WHERE created_at >= TIMESTAMP '2026-10-20 00:00:00'
  AND created_at <  TIMESTAMP '2026-10-21 00:00:00'
```

Dạng khoảng nửa mở thể hiện rõ biên thời gian và thường thuận tiện cho những cơ chế truy cập dựa trên cột thời gian. Tuy nhiên, một số optimizer có thể chuyển đổi được biểu thức đầu; không được mặc định thay cú pháp luôn làm truy vấn nhanh hơn.

Cần kiểm tra tính tương đương theo kiểu và múi giờ thực tế. Nếu ngày nghiệp vụ theo múi giờ địa phương còn cột lưu thời gian UTC, phải xác định đúng hai mốc tương ứng. Thay biểu thức mà đổi ngày được tính là thay đổi kết quả, không phải tối ưu tương đương.

## 5. Join: xem số dòng, chiến lược và quan hệ

Kế hoạch thường thể hiện một số họ thuật toán sau:

| Họ thuật toán | Cách làm khái quát | Điều cần quan sát |
| --- | --- | --- |
| Nested loop | Với mỗi đầu vào, tìm hoặc duyệt phần khớp ở phía kia | Số vòng, chi phí mỗi lần tìm, khả năng truy cập chọn lọc |
| Hash join | Tạo cấu trúc băm cho một đầu vào rồi tìm khớp từ đầu vào còn lại | Dữ liệu phía build, bộ nhớ, phân phối khóa, spill |
| Merge join | Kết hợp các đầu vào theo thứ tự khóa phù hợp | Dữ liệu đã có thứ tự chưa, cần sort thêm không? |
| Broadcast trong môi trường phân tán | Đưa một đầu vào tới nhiều nơi xử lý để nối | Kích thước thực tế, chi phí nhân bản, bộ nhớ mỗi nơi |
| Nối có phân phối lại | Đưa các dòng cùng khóa đến vị trí xử lý tương ứng | Byte trao đổi, lệch khóa, số phân vùng và tài nguyên |

Không phải các tên trong bảng là những loại loại trừ lẫn nhau. Một chiến lược phân phối như broadcast có thể kết hợp với một thuật toán nối cục bộ như hash join.

### 5.1. Không đánh giá thuật toán chỉ bằng tên

Nested loop có thể phù hợp khi đầu vào nhỏ và mỗi lần tra cứu rẻ. Hash join có thể phù hợp với tập lớn nhưng gặp vấn đề khi phía build lớn hơn dự kiến hoặc dữ liệu lệch. Một broadcast không phù hợp có thể làm tăng áp lực bộ nhớ ở nhiều máy.

Cần xác định phía build hoặc phía được nhân bản theo thông tin kế hoạch; không suy ra đơn giản từ việc bảng nằm bên trái hay bên phải câu SQL.

### 5.2. Xem quan hệ trước khi sửa hiệu năng

Nếu bảng đơn có một dòng mỗi đơn nhưng bảng danh mục cửa hàng có nhiều dòng cùng `store_id`, phép nối có thể nhân số tiền. Nếu danh mục lưu lịch sử, điều kiện nối còn cần thời gian có hiệu lực phù hợp.

Tối ưu một phép nối sai grain chỉ làm sai số xuất hiện nhanh hơn. Trước khi đánh giá chiến lược vật lý, cần xác nhận quan hệ kỳ vọng và số dòng đầu ra hợp lý.

## 6. Aggregate, sort và window: chú ý kích thước trạng thái

### 6.1. Tổng hợp

Một aggregate có thể giữ trạng thái cho nhiều nhóm. Số nhóm thực tế lớn hơn ước lượng có thể làm tăng nhu cầu bộ nhớ. `COUNT(DISTINCT ...)` hoặc tổng hợp trên khóa có độ phân biệt cao có thể tốn tài nguyên khác một tổng hợp đơn giản theo vài nhóm.

Tổng hợp từng nhánh trước khi nối có thể giảm dữ liệu, nhưng chỉ hợp lệ khi không làm mất mức chi tiết cần thiết hoặc thay đổi ngữ nghĩa. Đẩy một phép `SUM` lên trước điều kiện loại trạng thái có thể cho kết quả sai.

### 6.2. Sắp xếp và window function

`ORDER BY`, `DISTINCT` và các hàm cửa sổ có thể cần sắp xếp hoặc tổ chức dữ liệu theo khóa. Một `ROW_NUMBER` trên nhiều tỷ dòng rộng có thể tốn tài nguyên dù cuối cùng chỉ giữ một dòng mỗi khóa.

Cần hỏi:

- Có thể giảm phạm vi hoặc số cột trước khi sắp xếp không?
- Việc chọn phiên bản có cần toàn lịch sử hay có trạng thái nền phù hợp?
- Khóa phân vùng có làm một nhóm rất lớn không?
- Có sort dư hoặc nhiều thứ tự không tương thích không?
- Bộ máy đã dùng thứ tự dữ liệu sẵn có hoặc một cách thực hiện khác chưa?

Một giới hạn số dòng ở đầu ra không luôn loại bỏ công việc phía trước. `LIMIT` sau một tổng hợp hoặc sắp xếp có thể vẫn cần xử lý nhiều đầu vào; cần xem kế hoạch thay vì suy luận chỉ từ số dòng trả về.

## 7. Exchange, spill và lệch tải trong xử lý phân tán

### 7.1. Trao đổi dữ liệu

Các phép nối, nhóm và sắp xếp có thể cần đưa dữ liệu giữa các tác vụ. Trong Spark hoặc một kho dữ liệu phân tán, các nút exchange, repartition hay thông tin shuffle giúp nhận diện ranh giới này theo cách gọi của bộ máy.

Nhiều byte trao đổi có thể là công việc cần thiết, nhưng cũng có thể do dữ liệu chưa được lọc, dòng quá rộng hoặc một phép nối nhân bản ghi. Cần xem nguyên nhân trước khi chỉ tăng số phân vùng.

### 7.2. Spill

Spill cho biết một phần công việc không được giữ hoàn toàn trong bộ nhớ theo cơ chế thực thi. Nó có thể làm tăng I/O và thời gian, nhưng không tự chứng minh thiếu bộ nhớ là nguyên nhân gốc.

Những nguyên nhân cần kiểm tra gồm đầu vào lớn hơn dự kiến, độ rộng dòng, nhiều nhóm, dữ liệu lệch, mức đồng thời hoặc giới hạn tài nguyên. Tăng bộ nhớ có thể là một phương án, nhưng giảm dữ liệu dư hoặc sửa quan hệ sai có thể giải quyết đúng vấn đề hơn.

### 7.3. Skew

Skew là phân bố tải không đều. Một khóa quá phổ biến, nhiều khóa `NULL` hoặc một nhóm rất lớn có thể làm một số tác vụ xử lý nhiều hơn hẳn các tác vụ còn lại.

Nếu một task chạy lâu, cần so sánh số dòng, byte, spill và tài nguyên trước khi kết luận do skew. Nó cũng có thể bị chờ tài nguyên, I/O chậm hoặc chịu điều kiện máy khác.

Các biện pháp như thay chiến lược nối, phân bổ lại công việc hoặc tách xử lý khóa đặc biệt cần được kiểm tra ngữ nghĩa. Không được tự thay khóa `NULL` bằng nhiều giá trị ngẫu nhiên nếu việc đó phá quan hệ cần tính.

## 8. Ước lượng số dòng và thống kê

Optimizer có thể dùng số dòng, độ phân biệt, phân bố giá trị, thống kê cột hoặc metadata khác để dự đoán đầu ra. Thông tin thiếu, cũ hoặc không phản ánh quan hệ giữa các điều kiện có thể làm ước lượng sai.

Ví dụ, trạng thái `PAID` và ngày khuyến mại có thể liên quan. Nếu mô hình ước lượng không phản ánh được mối liên hệ này, số dòng sau khi áp dụng cả hai điều kiện có thể khác xa dự kiến.

Một cách biểu thị chênh lệch đơn giản khi cả hai giá trị dương:

```text
Hệ số chênh lệch = số dòng thực tế / số dòng ước lượng
```

- Ước lượng 5.000, thực tế 80.000: hệ số 16, tức thấp hơn thực tế 16 lần.
- Ước lượng 800.000, thực tế 80.000: hệ số 0,1, tức cao hơn thực tế 10 lần.

Khi ước lượng bằng 0 hoặc số liệu được làm tròn, cần xem riêng thay vì chia máy móc.

### 8.1. Tìm điểm sai lệch sớm nhất có ý nghĩa

Một sai lệch ở scan hoặc filter có thể lan qua join rồi aggregate. Chỉ nhìn nút cuối có thể khiến nhóm sửa sai chỗ. Hãy đi theo dòng dữ liệu để tìm nơi dự đoán bắt đầu lệch lớn, đồng thời kiểm tra số liệu đã cùng đơn vị và cấp tổng hợp chưa.

Sai ước lượng không luôn dẫn tới kế hoạch chậm. Ngược lại, một kế hoạch ước lượng khá đúng vẫn có thể tốn tài nguyên vì truy vấn thực sự cần nhiều dữ liệu. Mục đích là tìm mối liên hệ giữa sai lệch và quyết định vật lý có vấn đề.

Cập nhật thống kê theo cách được nền tảng hỗ trợ là một phương án cần xem xét, nhưng phải xác minh tác động. Hint hoặc ép một chiến lược nối có thể che một vấn đề thống kê và trở nên không phù hợp khi tải thay đổi; nếu dùng cần ghi lý do, phạm vi và điều kiện xem lại.

## 9. Ví dụ đọc một kế hoạch giả lập

Tất cả số liệu trong phần này là giả định để luyện phân tích, không phải kết quả đo từ một nền tảng cụ thể. Bảng nguồn có:

- `orders`: 30 triệu dòng, một dòng mỗi đơn hiện hành.
- `order_items`: 120 triệu dòng, một dòng mỗi dòng hàng.
- `stores`: 1.000 dòng, khóa `store_id` duy nhất và không rỗng.
- Trong ngày cần xem có 80.000 đơn `PAID`, mỗi đơn có trung bình bốn dòng hàng.
- Số lượng và đơn giá đã có quy tắc hợp lệ; tiền cùng đơn vị VND.

Truy vấn tính giá trị dòng hàng theo cửa hàng:

```sql
SELECT
    s.store_id,
    SUM(i.quantity * i.unit_price_vnd) AS item_value_vnd
FROM orders AS o
JOIN order_items AS i
    ON o.order_id = i.order_id
JOIN stores AS s
    ON o.store_id = s.store_id
WHERE CAST(o.created_at AS DATE) = DATE '2026-10-20'
  AND o.status = 'PAID'
GROUP BY s.store_id;
```

Giả sử bảng kế hoạch đã chuẩn hóa số liệu thành tổng đầu ra của mỗi nút để dễ so sánh:

```text
Aggregate by store_id
  estimated rows: 1,000; actual rows: 1,000
  Join with stores
    estimated rows: 20,000; actual rows: 320,000
    Join order_items with filtered orders
      estimated rows: 20,000; actual rows: 320,000
      Scan order_items
        rows read: 120,000,000
      Filter orders
        estimated output: 5,000; actual output: 80,000
        Scan orders
          rows read: 30,000,000
    Scan stores
      estimated rows: 1,000; actual rows: 1,000
```

### 9.1. Điều có thể kết luận

- Số dòng sau filter bị ước lượng thấp 16 lần.
- Số dòng sau nối với dòng hàng là 320.000, phù hợp dữ kiện trung bình bốn dòng mỗi đơn trong ví dụ.
- Phép nối danh mục không làm tăng đầu ra trong số liệu đã cho.
- Có công việc đọc lớn so với tập đơn được chọn: scan đơn 30 triệu và dòng hàng 120 triệu.
- Đầu ra 1.000 nhóm không phản ánh quy mô dữ liệu trung gian.

### 9.2. Điều chưa thể kết luận

- Chưa biết có index, partition hoặc cấu trúc lưu trữ nào có thể tận dụng.
- Chưa biết điều kiện `CAST` có thật sự ngăn pruning trong bộ máy này không.
- Chưa biết byte đọc, thời gian riêng, spill, mức đồng thời hoặc thời gian chờ.
- Chưa biết chi phí tiền vì không có cơ chế tính phí và mức sử dụng tương ứng.
- Chưa thể kết luận chỉ cần đổi thuật toán nối là tối ưu.

Một kế hoạch cung cấp bằng chứng để đặt giả thuyết. Nó không tự cho biết mọi nguyên nhân hoặc lựa chọn thay thế tốt nhất.

### 9.3. Những giả thuyết nên kiểm tra

1. Thử điều kiện khoảng thời gian tương đương và xem phạm vi đọc có giảm không.
2. Kiểm tra thống kê cùng phân bố của ngày và trạng thái.
3. Xem cơ chế chọn dòng hàng theo tập đơn đã lọc, cấu trúc lưu trữ và khả năng lọc của bộ máy.
4. Xem dữ liệu trung gian có mang cột không cần thiết không.
5. Kiểm tra thời gian, byte, bộ nhớ và trao đổi dữ liệu để xác định phần đáng ưu tiên.

Không nên tự thêm điều kiện ngày tạo đơn vào bảng dòng hàng nếu trường ngày của dòng hàng có ý nghĩa khác hoặc có thể trễ ngày. Muốn tận dụng phân vùng ở nhánh đó, phải có điều kiện bảo toàn tập dữ liệu cần tính.

## 10. Chi phí có nhiều nghĩa

### 10.1. Chi phí optimizer

Một trường `cost` thường là điểm hoặc đơn vị mô hình nội bộ để so sánh kế hoạch trong bộ máy. Nó không mặc nhiên là mili giây, tiền hoặc số CPU. Một số công cụ thể hiện chi phí bắt đầu và toàn phần; cách bao gồm nút con cũng cần được hiểu.

Không nên so sánh trực tiếp trị số cost giữa hai bộ máy khác nhau hoặc lấy tổng mọi nút để suy ra hóa đơn.

### 10.2. Độ trễ và tài nguyên

Độ trễ là thời gian người dùng hoặc hệ thống chờ theo ranh giới đo. Tài nguyên có thể gồm CPU, byte đọc, bộ nhớ, byte trao đổi, ghi tạm và công suất được cấp trong một khoảng thời gian.

Một truy vấn nhanh hơn có thể dùng nhiều tài nguyên hơn nếu tăng song song. Một truy vấn đọc ít byte hơn vẫn có thể chậm do chờ tài nguyên hoặc một task lệch tải. Nên đánh giá theo mục tiêu cụ thể thay vì tối ưu duy nhất một số đo.

### 10.3. Chi phí sử dụng nền tảng

Cách tính phí phụ thuộc nền tảng và cấu hình: có thể liên quan dữ liệu đọc theo định nghĩa tính phí, thời gian cùng quy mô tài nguyên, mức cấp phát, truyền dữ liệu hoặc yếu tố khác. Cần dùng đúng số liệu thuộc phạm vi tính phí, không tự coi byte hiển thị trong mọi nút là byte hóa đơn.

Ví dụ, giảm thời gian của một truy vấn trong một tài nguyên luôn được cấp phát có thể giải phóng công suất cho công việc khác mà chưa làm hóa đơn giảm ngay. Ngược lại, giảm phạm vi dữ liệu đọc có thể ảnh hưởng trực tiếp hơn trong một mô hình tính theo lượng đọc phù hợp.

Khi so sánh phương án, cần xem cả tần suất và tải đồng thời. Một cải tiến nhỏ ở truy vấn chạy hàng nghìn lần có thể đáng ưu tiên hơn cải tiến lớn ở công việc hiếm chạy, nếu mức ảnh hưởng và rủi ro tương ứng.

## 11. Ví dụ so sánh trước và sau

Giả sử một thử nghiệm đại diện, trong cùng cấu hình và phạm vi dữ liệu, ghi nhận:

| Chỉ số | Trước thay đổi | Sau thay đổi |
| --- | ---: | ---: |
| Thời gian đầu cuối | 48 giây | 14 giây |
| Byte đọc tại ranh giới đã định | 54 GiB | 9 GiB |
| Byte trao đổi giữa tác vụ | 12 GiB | 3 GiB |
| Số nhóm đầu ra | 1.000 | 1.000 |
| Đối soát giá trị theo cửa hàng | Bộ kết quả tham chiếu | Khớp quy tắc đối soát đã định |

Các số này là giả định minh họa, không phải cam kết hiệu năng. Theo bảng:

- Giảm thời gian 34 giây, tương đương khoảng 70,83% so với mức ban đầu.
- Lượng đọc giảm 45 GiB, tương đương khoảng 83,33%.
- Lượng trao đổi giảm 9 GiB, tương đương 75%.

Không thể chỉ kiểm tra số nhóm bằng nhau rồi kết luận kết quả tương đương. Cần so sánh khóa nhóm, giá trị, cách xử lý `NULL`, đơn vị và thời gian. Với phép tính có kiểu số gần đúng, cần quy tắc dung sai phù hợp; không tự chấp nhận mọi khác biệt là do làm tròn.

Để đánh giá thực nghiệm, cần ghi trạng thái cache, mức đồng thời, quy mô tài nguyên, dữ liệu và phạm vi thời gian. Nếu những điều này khác nhau, phần cải thiện có thể không đến từ thay đổi truy vấn. Chỉ cần số lần đo đủ phục vụ quyết định và mức biến động thực tế; tránh lặp công việc nặng khi chưa có giả thuyết mới.

## 12. Quy trình phân tích và tối ưu

1. **Xác nhận truy vấn đúng mục đích.** Ghi grain, khóa, chỉ số, phạm vi và yêu cầu hiệu năng.
2. **Thu thập đường cơ sở.** Lấy kế hoạch, hồ sơ lần chạy, cấu hình, dữ liệu và điều kiện tải phù hợp.
3. **Đọc đường dữ liệu.** Xác định đầu vào, filter, join, aggregate, sort và trao đổi.
4. **Kiểm tra số liệu.** So sánh ước lượng-thực tế, dòng đọc-đầu ra, số vòng và kích thước trung gian.
5. **Ưu tiên điểm có bằng chứng.** Chọn phần ảnh hưởng đáng kể đến mục tiêu hoặc tài nguyên.
6. **Đặt một giả thuyết cụ thể.** Ví dụ giảm phạm vi đọc bằng điều kiện tương đương, thay vì “làm SQL gọn hơn”.
7. **Thay đổi có giới hạn.** Giữ khả năng đối chiếu, không trộn nhiều thay đổi làm khó xác định nguyên nhân.
8. **Kiểm tra tính đúng và đo lại.** So sánh ở điều kiện đủ tương đồng, xem cả tác động tới tải khác.
9. **Ghi nhận kết quả và giới hạn.** Lưu lý do, bằng chứng và điều kiện cần xem lại.

Một thay đổi cấu trúc lưu trữ, lịch chạy hoặc vật chất hóa có thể phù hợp hơn sửa biểu thức SQL. Nếu tạo bảng tổng hợp để phục vụ nhanh, cần tính thêm chi phí cập nhật, độ mới, quyền, thời hạn lưu và khả năng chạy lại. Không nên chỉ chuyển công việc sang một pipeline khác rồi coi tài nguyên đã biến mất.

## 13. Đưa phân tích vào dbt, Spark và DataOps

Trong dbt, SQL đã được biên dịch và truy vấn chạy tại nền tảng đích mới là đầu vào quan trọng để phân tích. Một mô hình đơn lẻ có thể nhẹ nhưng chạy lại toàn bộ lịch sử với tần suất cao tạo tổng tải lớn. Cần xem phụ thuộc, phạm vi tăng dần và phần dữ liệu bị ảnh hưởng.

Với Spark SQL, kế hoạch phân tán và thống kê theo stage hoặc task giúp xem trao đổi, spill và skew. Tùy cơ chế của môi trường, kế hoạch có thể được điều chỉnh trong quá trình chạy; cần xem thông tin thực tế cuối cùng thay vì chỉ một sơ đồ ban đầu.

DataOps giúp nối thay đổi mã với kiểm tra, hồ sơ thực thi và quan sát sau triển khai. Những kiểm tra hữu ích có thể theo dõi sự tăng bất thường của thời gian, byte đọc, số dòng trung gian hoặc phạm vi chạy lại. Ngưỡng cần phù hợp biến động dữ liệu và tải; một thay đổi mùa vụ hợp lệ không tự là lỗi.

Khi tối ưu tác động đến hợp đồng, chẳng hạn thay độ chi tiết hoặc thời điểm công bố, đó còn là thay đổi sản phẩm dữ liệu. Cần làm rõ với chủ sở hữu thay vì trình bày như một cải tiến kỹ thuật tương đương.

## 14. Những nhầm lẫn cần tránh

| Nhầm lẫn | Cách hiểu phù hợp hơn |
| --- | --- |
| Cost lớn nhất là nút cần sửa ngay | Cần hiểu đơn vị, phạm vi bao gồm và số liệu thực tế |
| Scan luôn kém hơn index | Phụ thuộc mức chọn lọc, bố trí dữ liệu và khả năng bộ máy |
| CTE chắc chắn lưu thành bảng tạm | Cách thực thi phụ thuộc optimizer và môi trường |
| Viết filter trước trong câu SQL là dữ liệu được lọc trước vật lý | Cần xem kế hoạch, không suy từ thứ tự chữ |
| Trả ít dòng nghĩa là truy vấn nhẹ | Có thể đọc và tổng hợp đầu vào rất lớn |
| Broadcast luôn nhanh | Cần kích thước thực, bộ nhớ, mạng và mức đồng thời |
| Spill nghĩa là chỉ cần tăng bộ nhớ | Có thể do nhân dòng, dữ liệu rộng hoặc lệch tải |
| Giảm thời gian bao nhiêu thì tiền giảm bấy nhiêu | Còn phụ thuộc cơ chế tính phí và tài nguyên cấp phát |
| Kết quả có cùng số dòng nghĩa là tối ưu đúng | Cần đối soát nội dung và ngữ nghĩa |

## 15. Bài tập tự đánh giá

Một hồ sơ truy vấn ghi:

- Filter đơn hàng ước lượng 15.000 dòng, thực tế 150.000 dòng.
- Một phép lookup có trung bình bốn dòng đầu ra mỗi vòng và chạy 150.000 vòng; công cụ xác nhận số dòng là trung bình mỗi vòng.
- Sau phép nối có tổng hợp theo 500 nhóm.
- Trong một stage, phần lớn task chạy khoảng bốn giây, một task chạy 40 giây.
- Truy vấn dùng cost ước lượng 900.000 đơn vị nội bộ, nhưng chưa có thông tin tính phí.

Hãy trả lời:

1. Sai lệch ước lượng ở filter là bao nhiêu lần?
2. Tổng số dòng đầu ra của các lookup xấp xỉ bao nhiêu?
3. Vì sao 500 nhóm không đủ để kết luận truy vấn nhẹ?
4. Cần xem thêm gì trước khi kết luận task 40 giây bị skew?
5. Có thể suy ra tiền hoặc thời gian từ cost 900.000 không?
6. Nêu một giả thuyết tối ưu và cách chứng minh không làm đổi kết quả.

**Gợi ý tự đối chiếu:** filter bị ước lượng thấp 10 lần. Lookup tạo xấp xỉ `4 × 150.000 = 600.000 dòng`. Đầu ra tổng hợp nhỏ không loại bỏ công việc đọc, nối và giữ trạng thái. Với task chậm, cần xem số dòng, byte, phân phối khóa, spill, thời gian chờ và tài nguyên; skew là một giả thuyết cần bằng chứng. Cost nội bộ chưa cho phép suy ra tiền hoặc thời gian. Một giả thuyết hợp lệ phải gắn với phần công việc quan sát được, có thay đổi bảo toàn grain, điều kiện và chỉ số, rồi đối soát khóa cùng giá trị ở điều kiện đo phù hợp.
