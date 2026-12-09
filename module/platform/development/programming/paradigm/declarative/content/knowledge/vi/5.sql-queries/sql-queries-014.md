# Đọc EXPLAIN để đối chiếu ý định truy vấn với kế hoạch thực thi

Một câu SQL mô tả dữ liệu cần nhận, điều kiện phải thỏa và các phép kết hợp hoặc tổng hợp cần thực hiện. Hệ quản trị cơ sở dữ liệu (DBMS) phân tích mô tả đó rồi chọn cách truy cập dữ liệu và thứ tự thực hiện các toán tử. Khi truy vấn chậm, chỉ nhìn câu SQL thường không đủ để biết DBMS đang làm gì. **EXPLAIN** giúp xem kế hoạch mà optimizer đã chọn để thực hiện truy vấn.

Đọc EXPLAIN là cách nối hai góc nhìn:

- **Ý định logic:** truy vấn muốn lấy hàng nào, kết hợp bảng ra sao, nhóm và sắp thứ tự như thế nào.
- **Kế hoạch vật lý:** DBMS dùng table scan hay index scan, thuật toán join nào, có sort hoặc aggregate không, và ước tính bao nhiêu hàng đi qua từng bước.

Mục tiêu không phải tìm một kế hoạch có vẻ phức tạp hoặc nhiều chỉ mục nhất. Mục tiêu là kiểm tra xem kế hoạch có thực hiện đúng ý định, xử lý lượng dữ liệu hợp lý và tránh những chi phí không cần thiết hay không.

## 1. EXPLAIN cho biết điều gì?

Với nhiều hệ quản trị, EXPLAIN yêu cầu DBMS phân tích câu truy vấn và hiển thị kế hoạch dự kiến. Ví dụ SQL khái quát:

~~~sql
EXPLAIN
SELECT customer_id, SUM(amount) AS total_amount
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id;
~~~

Kết quả thường được biểu diễn thành cây hoặc danh sách các toán tử. Một kế hoạch có thể gồm:

- Đọc dữ liệu từ bảng hoặc chỉ mục.
- Lọc hàng theo điều kiện.
- Kết hợp hai nguồn dữ liệu bằng một thuật toán join.
- Sắp xếp hoặc nhóm dữ liệu.
- Tính tổng hợp và trả kết quả.

EXPLAIN thường cho thấy kế hoạch ước tính, không nhất thiết chạy truy vấn để đo số liệu thật. Một số hệ quản trị có chế độ tương tự EXPLAIN ANALYZE hoặc Actual Execution Plan để thực thi truy vấn và thu thập số liệu thực tế. Tên gọi, cú pháp và nội dung hiển thị khác nhau theo DBMS và phiên bản.

### Kế hoạch không phải bản mô tả lại câu SQL

Truy vấn có JOIN không nhất thiết tương ứng với một toán tử join theo đúng vị trí văn bản. Optimizer có thể đổi thứ tự kết hợp bảng. Điều kiện WHERE có thể được áp dụng ngay trong bước đọc chỉ mục hoặc sau khi một toán tử tạo ra hàng. GROUP BY có thể được thực hiện bằng hash aggregate hoặc sort-based aggregate.

Do đó, hãy xem kế hoạch như cách DBMS dự định tạo kết quả, rồi đối chiếu từng toán tử với ý nghĩa của truy vấn.

## 2. Bắt đầu từ câu truy vấn và hình dung kế hoạch mong đợi

Giả sử cần lấy tổng doanh thu đã thanh toán theo khách hàng ở một khu vực:

~~~sql
SELECT c.customer_id, SUM(o.amount) AS total_amount
FROM customers AS c
JOIN orders AS o
  ON o.customer_id = c.customer_id
WHERE c.region = 'NORTH'
  AND o.status = 'PAID'
GROUP BY c.customer_id;
~~~

Trước khi mở kế hoạch, hãy diễn đạt ý định:

1. Chọn khách hàng thuộc khu vực NORTH.
2. Chỉ lấy đơn hàng có trạng thái PAID.
3. Ghép khách hàng với đơn hàng theo customer_id.
4. Gom các hàng theo khách hàng và tính tổng amount.

Từ ý định đó, có thể dự đoán DBMS sẽ phải đọc dữ liệu của hai bảng, áp dụng hai điều kiện lọc, join theo khóa khách hàng và tổng hợp kết quả. Nhưng chưa thể kết luận nó phải dùng một chỉ mục cụ thể hay một thuật toán join cụ thể. Đó là quyết định của optimizer dựa trên dữ liệu và chi phí.

| Ý định trong SQL | Toán tử có thể xuất hiện trong kế hoạch |
|---|---|
| Đọc bảng | Sequential/Table Scan, Index Scan, Index Only Scan, Bitmap Scan |
| Lọc điều kiện | Index Condition, Filter, Predicate |
| Kết hợp bảng | Nested Loop, Hash Join, Merge Join |
| Nhóm và tổng hợp | Hash Aggregate, Group Aggregate, Stream Aggregate |
| Sắp xếp kết quả | Sort, Top-N Sort |
| Giữ kết quả trung gian | Materialize, spool hoặc toán tử tương đương tùy DBMS |

Tên toán tử không hoàn toàn giống nhau giữa các hệ quản trị. Hãy dùng tên và cách diễn giải theo tài liệu của DBMS đang chạy.

## 3. Đọc cây kế hoạch từ các nguồn dữ liệu lên kết quả

Nhiều kế hoạch được trình bày dạng cây. Các nút lá thường là nơi đọc dữ liệu đầu vào; các nút cha nhận hàng từ nút con rồi lọc, kết hợp, sắp xếp hoặc tổng hợp. Khi đọc cây, thường bắt đầu từ các nút lá và lần theo dữ liệu lên nút gốc.

Ví dụ sơ đồ khái quát:

~~~text
Aggregate theo customer_id
            |
          Join
         /    \
  Filter      Filter
    |            |
 Scan customers  Scan orders
~~~

Trong sơ đồ này, hai nguồn dữ liệu được đọc và lọc trước khi join; kết quả join được đưa vào bước tổng hợp. Đây chỉ là một kế hoạch minh họa. DBMS có thể đổi thứ tự, đẩy điều kiện vào scan hoặc chọn thuật toán khác.

Khi đọc từng nút, hãy hỏi:

- Nút này nhận dữ liệu từ đâu?
- Nó tạo ra bao nhiêu hàng?
- Nó có lọc, sắp xếp, kết hợp hay lưu dữ liệu không?
- Nút cha tiêu thụ kết quả này bao nhiêu lần?
- Chi phí hoặc thời gian của nút có chiếm phần lớn kế hoạch không?

Một số giao diện hiển thị cây theo chiều ngược lại hoặc đặt nút cha trước nút con. Hãy dựa vào quan hệ parent/child hoặc mũi tên dữ liệu, không dựa vào vị trí trên màn hình.

## 4. Hiểu các trường ước tính và số liệu thực tế

Một kế hoạch thường có một số thông tin quan trọng. Cách ghi cụ thể tùy DBMS; các tên dưới đây thường gặp trong PostgreSQL và một số công cụ có khái niệm tương đương.

| Trường | Ý nghĩa | Cách sử dụng |
|---|---|---|
| Startup cost | Chi phí ước tính trước khi nút có thể trả hàng đầu tiên. | Có ích với truy vấn lấy một phần kết quả hoặc có LIMIT. |
| Total cost | Chi phí ước tính để nút hoàn tất. | So sánh tương đối giữa các phương án trong cùng ngữ cảnh; không phải thời gian thực. |
| Plan rows / estimated rows | Số hàng optimizer dự đoán nút sẽ tạo ra. | Đối chiếu với số hàng thực tế để tìm sai lệch cardinality. |
| Width | Kích thước trung bình ước tính của một hàng, thường tính theo byte trong một số DBMS. | Giúp hiểu chi phí truyền, lưu và xử lý hàng. |
| Actual time | Thời gian đo khi thực thi, nếu dùng chế độ phân tích. | Xác định bước thực tế tốn thời gian; cần đọc cùng loops và số hàng. |
| Actual rows | Số hàng nút thực sự tạo ra khi chạy. | So sánh với ước tính để tìm lỗi dự đoán. |
| Loops | Số lần nút được thực hiện. | Một nút nhanh mỗi lần vẫn có thể tốn tổng thời gian lớn nếu lặp rất nhiều. |

### Cost không phải mili giây

Trong PostgreSQL, cost là đơn vị chi phí nội bộ dựa trên các tham số ước tính cho CPU và I/O. Nó không phải số mili giây và không nên so sánh trực tiếp với thời gian chạy. Các DBMS khác cũng có cách tính cost riêng.

Total cost thường cộng dồn chi phí của các bước con theo mô hình của optimizer. Không nên cộng cost của mọi nút trong cây như thể mỗi nút là một công việc độc lập; nhiều cost đã bao gồm chi phí phía dưới.

### Estimated rows và Actual rows

Đây thường là một trong những phép đối chiếu hữu ích nhất. Nếu optimizer dự đoán một nút tạo ra 100 hàng nhưng thực tế tạo ra 100.000 hàng, các bước sau có thể được lập kế hoạch với giả định sai nghiêm trọng.

Ví dụ:

~~~text
Hash Join
  estimated rows: 500
  actual rows:    120000
~~~

Chênh lệch lớn có thể khiến optimizer chọn hash join với ngân sách bộ nhớ không phù hợp, chọn nested loop cho tập dữ liệu quá lớn hoặc đánh giá thấp chi phí sort và aggregate. Hãy tìm nút đầu tiên trong cây mà ước tính bắt đầu lệch mạnh; sai lệch ở nút sớm thường lan sang các nút phía trên.

### Đọc Actual Rows cùng Loops

Trong PostgreSQL, Actual Rows và Actual Time thường được hiển thị trung bình cho mỗi lần lặp của nút, còn Loops cho biết nút chạy bao nhiêu lần. Khi cần ước lượng tổng số hàng được xử lý, phải xét cả hai giá trị. Ví dụ, 10 hàng mỗi loop với 5.000 loops có nghĩa là nút được gọi lặp nhiều lần; nhìn riêng 10 hàng có thể đánh giá thấp chi phí.

## 5. Nhận diện các kiểu truy cập dữ liệu

### Sequential Scan / Table Scan

DBMS đọc tuần tự các trang hoặc hàng của bảng. Đây có thể là lựa chọn hợp lý khi:

- Bảng nhỏ.
- Điều kiện lọc trả về phần lớn hàng.
- Đọc tuần tự rẻ hơn nhiều lần tra cứu chỉ mục và truy cập hàng rời rạc.
- Không có chỉ mục phù hợp hoặc optimizer ước tính scan toàn bảng rẻ hơn.

Sequential Scan không tự động là dấu hiệu truy vấn kém. Nếu truy vấn cần phần lớn dữ liệu, dùng chỉ mục có thể làm tăng số lần truy cập ngẫu nhiên và chậm hơn.

### Index Scan

DBMS đi qua chỉ mục để tìm các khóa phù hợp, sau đó có thể đọc hàng tương ứng trong bảng. Kiểu truy cập này thường hữu ích khi điều kiện có độ chọn lọc cao và chỉ mục phù hợp với cột hoặc thứ tự cột trong điều kiện.

Index Scan cũng có thể tốn kém nếu kết quả chứa nhiều hàng nằm rải rác trên nhiều trang. Vì vậy, việc có chỉ mục không đảm bảo optimizer sẽ chọn nó.

### Index Only Scan

Nếu chỉ mục chứa đủ các cột cần đọc và DBMS có thể xác minh khả năng nhìn thấy hàng theo quy tắc MVCC hoặc cơ chế tương đương, DBMS có thể trả kết quả từ chỉ mục mà không phải truy cập bảng cho từng hàng. Trong một số hệ quản trị, điều kiện về visibility map hoặc trạng thái lưu trữ ảnh hưởng việc này.

### Bitmap Scan và các kiểu kết hợp chỉ mục

Một số DBMS có thể kết hợp nhiều điều kiện hoặc chỉ mục, tạo bitmap vị trí hàng rồi đọc các trang tương ứng. Cách này hữu ích khi cần nhiều hàng hơn một Index Scan đơn lẻ nhưng vẫn không cần quét toàn bộ bảng.

### Filter và Index Condition

Phân biệt điều kiện được dùng để tìm vị trí trong chỉ mục với điều kiện chỉ được kiểm tra sau khi hàng đã được đọc. Trong một số kế hoạch PostgreSQL:

- Index Cond cho biết điều kiện tham gia truy cập chỉ mục.
- Filter cho biết điều kiện được kiểm tra trên hàng do nút tạo ra.
- Rows Removed by Filter cho biết có bao nhiêu hàng bị loại sau bước đó.

Nếu một scan đọc rất nhiều hàng rồi loại gần hết bằng Filter, hãy xem điều kiện có thể được hỗ trợ bởi chỉ mục hoặc được đẩy xuống sớm hơn không. Tuy nhiên, không phải điều kiện nào cũng có thể chuyển thành index condition; kiểu dữ liệu, biểu thức, thứ tự cột và toán tử đều quan trọng.

## 6. Hiểu các thuật toán JOIN

Một truy vấn join có thể được thực hiện bằng nhiều thuật toán. Việc đọc kế hoạch giúp biết DBMS chọn phương án nào và liệu lựa chọn đó có hợp lý với quy mô dữ liệu.

### Nested Loop

Nested Loop lấy hàng từ một phía rồi tìm hàng phù hợp ở phía còn lại. Nó thường phù hợp khi phía ngoài có ít hàng và phía trong có đường truy cập hiệu quả, chẳng hạn chỉ mục trên khóa join.

Nếu phía ngoài có hàng nghìn hoặc hàng triệu hàng, còn phía trong bị quét lại toàn bộ ở mỗi vòng, số lần lặp có thể rất lớn. Hãy kiểm tra Loops của nút bên trong và số hàng mỗi lần gọi.

### Hash Join

Hash Join thường xây dựng bảng băm từ một đầu vào theo khóa join, rồi dò đầu vào còn lại. Nó thường hiệu quả với equi-join và tập dữ liệu đủ lớn. Tuy nhiên, nếu bảng băm vượt ngân sách bộ nhớ, engine có thể chia thành nhiều batch hoặc ghi tạm ra đĩa, làm chi phí tăng.

Khi đọc kế hoạch, chú ý số batch, bộ nhớ sử dụng và thông tin spill nếu DBMS hiển thị. Hash Join không mặc định tốt hơn Nested Loop; lựa chọn phụ thuộc cardinality và tài nguyên.

### Merge Join

Merge Join ghép hai đầu vào đã được sắp theo khóa join bằng cách tiến qua chúng theo thứ tự. Nếu dữ liệu đã có thứ tự phù hợp, nó có thể tránh chi phí sort. Nếu phải sort cả hai đầu vào trước, tổng chi phí cần được tính đến.

### Đối chiếu với điều kiện join

Với mỗi join, hãy kiểm tra:

- Khóa join có đúng với quan hệ nghiệp vụ không?
- Có nhân bản hàng do quan hệ một-nhiều hoặc nhiều-nhiều không?
- Điều kiện lọc có làm giảm số hàng trước join được không?
- Estimated rows có gần Actual rows không?
- Thuật toán được chọn có phù hợp với số hàng, chỉ mục và bộ nhớ không?

Đừng thay đổi thứ tự bảng trong câu SQL chỉ vì muốn ép một thuật toán. Optimizer có thể tự đổi thứ tự join. Trước khi can thiệp bằng hint hoặc cấu hình riêng của DBMS, cần xác định nguyên nhân kế hoạch chưa tốt.

## 7. Đọc Sort, Aggregate và Materialize

Sau khi đọc và kết hợp dữ liệu, truy vấn có thể cần sắp xếp, nhóm, tổng hợp hoặc giữ một kết quả trung gian.

| Toán tử | Vai trò | Điều cần quan sát |
|---|---|---|
| Sort | Sắp xếp hàng theo khóa. | Số hàng, kích thước dữ liệu, bộ nhớ và việc spill ra đĩa. |
| Hash Aggregate | Tạo nhóm bằng cấu trúc băm và tính tổng hợp. | Số nhóm, bộ nhớ, batch hoặc spill. |
| Group/Stream Aggregate | Tổng hợp các hàng đã có thứ tự theo khóa nhóm. | Đầu vào có được sắp sẵn hay phải sort trước. |
| Materialize | Giữ kết quả của một nút để đọc lại. | Kết quả lớn bao nhiêu, được đọc lại bao nhiêu lần, lưu ở đâu. |
| Spool | Lưu tạm hàng để tái sử dụng trong kế hoạch; tên gọi tùy DBMS. | Có giúp tránh tính lại hay tạo thêm I/O và bộ nhớ. |

Nếu truy vấn có ORDER BY nhưng không có chỉ mục hoặc đầu vào đã được sắp theo thứ tự cần thiết, một bước Sort có thể xuất hiện. Sort lớn có thể dùng bộ nhớ vượt ngưỡng rồi ghi các run tạm ra đĩa. Hãy kiểm tra thông tin memory, disk, temp hoặc spill mà công cụ của DBMS cung cấp.

GROUP BY cũng có thể dùng Hash Aggregate hoặc một phép tổng hợp theo thứ tự. Không có một loại aggregate luôn tốt hơn: số nhóm, thứ tự đầu vào, kích thước hàng và bộ nhớ đều ảnh hưởng lựa chọn.

## 8. Đối chiếu ý định và kế hoạch bằng một ví dụ

Truy vấn:

~~~sql
SELECT c.customer_id, SUM(o.amount) AS total_amount
FROM customers AS c
JOIN orders AS o
  ON o.customer_id = c.customer_id
WHERE c.region = 'NORTH'
  AND o.status = 'PAID'
GROUP BY c.customer_id
ORDER BY total_amount DESC
LIMIT 20;
~~~

Khi đọc EXPLAIN, hãy kiểm tra từng ý định:

| Ý định | Câu hỏi khi đọc kế hoạch |
|---|---|
| Chỉ khách hàng khu vực NORTH | Điều kiện region được áp dụng sớm hay muộn? Scan đọc bao nhiêu hàng rồi loại bao nhiêu? |
| Chỉ đơn hàng PAID | Có dùng Index Cond hoặc Filter phù hợp? Ước tính số đơn đã thanh toán có sát thực tế? |
| Ghép theo customer_id | Join algorithm nào được chọn? Số hàng sau join có hợp lý với quan hệ dữ liệu không? |
| Tổng hợp theo khách hàng | Có Hash Aggregate hay Group Aggregate? Có cần sort trước? Số nhóm thực tế là bao nhiêu? |
| Sắp xếp tổng tiền và lấy 20 hàng | Có Sort hoặc Top-N Sort? DBMS có thể dùng chiến lược giới hạn hàng phù hợp không? |

Một kế hoạch có thể đọc toàn bộ bảng orders bằng Sequential Scan nếu tỷ lệ đơn PAID cao và scan tuần tự rẻ hơn truy cập chỉ mục. Điều đó không chứng minh truy vấn sai. Ngược lại, nếu bảng rất lớn, chỉ một tỷ lệ nhỏ hàng được chọn nhưng kế hoạch đọc gần như toàn bộ bảng, cần xem thống kê, chỉ mục, biểu thức lọc và ước tính cardinality.

## 9. Estimated Plan và Actual Plan

Để hiểu sự khác nhau giữa dự đoán và thực tế, cần biết chế độ EXPLAIN đang dùng.

### Kế hoạch ước tính

EXPLAIN thông thường trong nhiều hệ quản trị chỉ lập kế hoạch mà không thực thi câu truy vấn. Nó cho biết optimizer dự đoán các toán tử, chi phí và số hàng. Đây là cách tốt để xem lựa chọn của optimizer trước khi chạy một truy vấn tốn kém, nhưng không cung cấp số liệu runtime thực tế.

### Kế hoạch có số liệu thực tế

Các công cụ như PostgreSQL EXPLAIN ANALYZE hoặc Actual Execution Plan trong SQL Server chạy truy vấn và thu thập thông tin khi thực thi. Một số phiên bản MySQL cũng có EXPLAIN ANALYZE. Số liệu thực tế giúp kiểm tra ước tính, nhưng cần lưu ý:

Ví dụ với PostgreSQL:

~~~sql
EXPLAIN (ANALYZE, BUFFERS, VERBOSE)
SELECT customer_id, SUM(amount)
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id;
~~~

ANALYZE yêu cầu chạy câu truy vấn để đo thực tế; BUFFERS bổ sung thông tin trang được lấy từ cache hoặc đọc từ đĩa; VERBOSE hiển thị thêm chi tiết của kế hoạch. Các tùy chọn và cách diễn giải phụ thuộc DBMS. Với SQL Server, có thể bật Actual Execution Plan trong công cụ quản trị; với MySQL, dùng cú pháp EXPLAIN ANALYZE nếu phiên bản đang triển khai hỗ trợ.

- Chạy phân tích có thể thực thi truy vấn thật.
- Câu SELECT vẫn có thể gọi hàm tạo tác dụng phụ hoặc hàm tốn kém.
- Câu INSERT, UPDATE, DELETE hoặc câu lệnh khác có thể thay đổi dữ liệu.
- Chế độ phân tích làm phát sinh chi phí đo đạc và có thể thay đổi cache, tải hệ thống.
- Thời gian đo trong một lần chạy không đại diện cho mọi lần chạy hoặc mọi trạng thái tải.

Với câu lệnh thay đổi dữ liệu, một số hệ quản trị cho phép chạy trong transaction rồi ROLLBACK để hoàn tác thay đổi trong cơ sở dữ liệu. Tuy nhiên, rollback không nhất thiết đảo ngược tác dụng phụ bên ngoài như gửi email, gọi HTTP hoặc ghi ra hệ thống khác. Chỉ dùng cách này khi đã hiểu rõ hành vi của câu lệnh và môi trường thử nghiệm.

## 10. Tìm nguyên nhân thay vì chỉ nhìn nút có cost cao

Khi truy vấn chậm, hãy lần theo luồng dữ liệu và tìm nơi phát sinh chi phí hoặc sai lệch. Một số dấu hiệu thường gặp:

| Dấu hiệu | Khả năng cần kiểm tra |
|---|---|
| Estimated rows khác Actual rows rất lớn | Thống kê cũ, phân bố lệch, tương quan cột hoặc điều kiện khó ước tính. |
| Nested Loop có Loops rất cao | Phía trong bị gọi quá nhiều lần; kiểm tra chỉ mục và cardinality phía ngoài. |
| Scan đọc nhiều hàng nhưng Filter loại gần hết | Điều kiện chưa được dùng để truy cập hiệu quả; xem chỉ mục và biểu thức lọc. |
| Sort hoặc Hash có spill | Bộ nhớ không đủ, đầu vào lớn hơn dự đoán hoặc cấu hình/thiết kế cần xem lại. |
| Join tạo nhiều hàng hơn dự kiến | Khóa join không duy nhất, quan hệ nhiều-nhiều hoặc điều kiện join thiếu. |
| Một nút có thời gian cao | Kiểm tra cả các nút con, số lần lặp và thời gian chờ; đừng quy lỗi chỉ theo một con số. |
| Kế hoạch thay đổi theo tham số | Độ chọn lọc khác nhau, parameter-sensitive plan hoặc cơ chế cache kế hoạch của DBMS. |

### Sai lệch cardinality thường lan lên trên

Ví dụ, nếu optimizer dự đoán bảng đã lọc còn 50 hàng nhưng thực tế còn 50.000 hàng, nó có thể chọn Nested Loop vì nghĩ đầu vào nhỏ. Khi thực thi, nút bên trong có thể bị gọi hàng chục nghìn lần. Vấn đề nhìn thấy ở join có thể bắt đầu từ ước tính sai ở bước lọc.

Hãy tìm nút thấp nhất có sai lệch lớn, kiểm tra thống kê và điều kiện tại đó, rồi đánh giá lại các nút phía trên. Cách này thường hiệu quả hơn việc chỉ ép một loại join.

### Đừng mặc định Index Scan luôn tốt hơn Table Scan

Nếu điều kiện trả về phần lớn bảng, DBMS có thể chọn quét tuần tự vì ít thao tác ngẫu nhiên hơn. Việc thêm chỉ mục làm tăng dung lượng lưu trữ và chi phí ghi/cập nhật; nó cũng không đảm bảo kế hoạch sẽ nhanh hơn. Chỉ thêm hoặc thay đổi chỉ mục khi có bằng chứng từ truy vấn thực tế và mẫu tải đại diện.

## 11. Quy trình chẩn đoán truy vấn bằng EXPLAIN

Có thể áp dụng quy trình sau khi một truy vấn chậm hoặc có kế hoạch khó hiểu:

1. **Chốt ý định:** ghi rõ tập kết quả, điều kiện lọc, khóa join, nhóm, thứ tự và giới hạn hàng cần có.
2. **Xem kế hoạch ước tính:** xác định scan, join, sort, aggregate và các ranh giới vật hóa.
3. **Lần theo cây từ nút lá:** xem nguồn dữ liệu, điều kiện truy cập và số hàng đi lên từng bước.
4. **Đối chiếu cardinality:** nếu môi trường cho phép, lấy Actual Plan và so estimated rows với actual rows; kiểm tra loops.
5. **Tìm nút thắt:** xem thời gian, I/O, memory, spill, số lần lặp và dữ liệu bị loại.
6. **Kiểm tra nguyên nhân nền:** thống kê, phân bố dữ liệu, chỉ mục, kiểu dữ liệu, biểu thức, tham số và mức cô lập giao dịch.
7. **Thử một thay đổi có giả thuyết:** ví dụ cập nhật thống kê, thêm chỉ mục phù hợp hoặc viết lại biểu thức mà vẫn giữ ngữ nghĩa.
8. **Đo lại trong điều kiện tương đương:** dùng cùng dữ liệu, tham số, cấu hình và cách đo; so sánh kết quả lẫn chi phí.
9. **Kiểm thử tính đúng:** bảo đảm truy vấn sau thay đổi vẫn trả đúng hàng, số lượng, giá trị tổng hợp và thứ tự được yêu cầu.

Không thay nhiều yếu tố cùng lúc. Nếu đồng thời đổi chỉ mục, cấu trúc truy vấn và cấu hình bộ nhớ, sẽ khó biết thay đổi nào tạo ra khác biệt.

## 12. So sánh kế hoạch một cách công bằng

Khi so sánh hai kế hoạch hoặc hai cách viết truy vấn, hãy giữ điều kiện thử nghiệm nhất quán:

- Dùng cùng dữ liệu và cùng tham số đầu vào.
- Chạy với thống kê tương đương và ghi lại phiên bản DBMS.
- Phân biệt lần chạy lạnh cache với lần chạy ấm cache.
- Đo nhiều lần nếu thời gian có dao động; xem cả median và phân bố thay vì chỉ một lần chạy tốt nhất.
- Tách thời gian thực thi truy vấn khỏi thời gian truyền kết quả và xử lý ở ứng dụng khi có thể.
- Kiểm tra kết quả có tương đương về hàng, trùng lặp, NULL và thứ tự hay không.

Một kế hoạch có cost ước tính thấp hơn không đảm bảo thời gian thực tế thấp hơn. Cost dựa trên mô hình của optimizer; dữ liệu, cache, tải đồng thời, I/O và cấu hình phần cứng ảnh hưởng kết quả thực tế.

## Ghi nhớ

EXPLAIN cho thấy DBMS biến ý định truy vấn thành các toán tử vật lý như scan, join, sort và aggregate. Hãy đọc cây theo luồng dữ liệu, hiểu cost là ước tính, đối chiếu estimated rows với actual rows và loops khi có số liệu thực tế, rồi lần về nút đầu tiên có sai lệch hoặc chi phí bất thường. Một kế hoạch tốt là kế hoạch giữ đúng ngữ nghĩa và phù hợp với dữ liệu, tham số cùng môi trường triển khai; không phải kế hoạch có nhiều Index Scan nhất hay cost nhỏ nhất trên màn hình.
