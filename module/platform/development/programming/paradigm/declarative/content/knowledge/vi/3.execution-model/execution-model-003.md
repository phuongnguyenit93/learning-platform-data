# Kế hoạch logic và kế hoạch vật lý

## Mục tiêu

Sau bài này, bạn có thể:

- Giải thích vì sao một mô tả khai báo có thể được chuyển thành nhiều cách thực thi khác nhau.
- Phân biệt **kế hoạch logic** (*logical plan*) mô tả phép tính cần thực hiện với **kế hoạch vật lý** (*physical plan*) mô tả các thuật toán và tài nguyên thực tế được dùng.
- Đọc một kế hoạch truy vấn SQL, nhận biết các phép toán quan hệ và các toán tử thực thi.
- Hiểu cách pipeline Java Stream, engine logic/constraint và bộ điều phối desired-state tổ chức việc thực thi.
- Đánh giá ảnh hưởng của thống kê, chi phí, thứ tự, song song hóa và tác dụng phụ khi engine chọn hoặc thay đổi kế hoạch.

## 1. Vì sao cần phân biệt hai loại kế hoạch?

Lập trình khai báo cho phép người viết mô tả kết quả, quan hệ, quy tắc, ràng buộc hoặc trạng thái mong muốn. Hệ thống thực thi phải diễn giải mô tả đó rồi quyết định cách tạo ra kết quả.

Ví dụ, một câu SQL có thể yêu cầu lấy các đơn hàng đã thanh toán, ghép với khách hàng, tính tổng theo khu vực và sắp xếp theo tổng tiền. Người viết quan tâm đến tập kết quả và các quy tắc của phép tính. Cơ sở dữ liệu cần quyết định cách đọc bảng, cách ghép dữ liệu, cách nhóm, nơi lưu kết quả trung gian và cách phân phối công việc.

Đó là hai cấp độ khác nhau:

- **Kế hoạch logic** trả lời: cần thực hiện những phép toán nào và chúng liên hệ với nhau ra sao để tạo ra kết quả đúng ngữ nghĩa?
- **Kế hoạch vật lý** trả lời: dùng thuật toán, cấu trúc dữ liệu, thứ tự xử lý và tài nguyên nào để thực hiện các phép toán đó?

Có thể hình dung quá trình chuyển đổi như sau:

```text
Mô tả khai báo
      |
      v
Phân tích cú pháp và kiểm tra ngữ nghĩa
      |
      v
Cây / đồ thị phép toán logic
      |
      v
Viết lại và tối ưu logic
      |
      v
Lựa chọn toán tử và chiến lược vật lý
      |
      v
Kế hoạch vật lý
      |
      v
Engine thực thi
      |
      v
Kết quả quan sát được
```

Không phải công nghệ nào cũng công khai hai kế hoạch hoặc có một bộ tối ưu riêng biệt giống hệ quản trị cơ sở dữ liệu. Đây là mô hình phân tích rất hữu ích để hiểu sự khác nhau giữa **ý nghĩa cần giữ** và **cách thực hiện có thể thay đổi**.

## 2. Kế hoạch logic: mô tả phép tính cần thực hiện

Kế hoạch logic là biểu diễn trung gian của chương trình hoặc truy vấn ở cấp độ ngữ nghĩa. Nó mô tả các phép toán và quan hệ phụ thuộc giữa chúng, tương đối độc lập với chi tiết lưu trữ và thuật toán cụ thể.

Trong truy vấn dữ liệu quan hệ, các phép toán logic thường gặp gồm:

| Phép toán | Ý nghĩa |
|---|---|
| Scan / Relation | Lấy dữ liệu từ một quan hệ hoặc nguồn dữ liệu |
| Selection / Filter | Giữ các hàng thỏa điều kiện |
| Projection | Chỉ giữ các cột cần thiết |
| Join | Kết hợp các quan hệ theo điều kiện |
| Aggregate / Group | Gom nhóm và tính tổng, đếm, trung bình... |
| Distinct | Loại bỏ các hàng trùng lặp theo ngữ nghĩa đã định nghĩa |
| Sort | Yêu cầu sắp xếp theo khóa |
| Limit | Giới hạn số hàng được trả về |
| Union | Kết hợp kết quả từ các nhánh theo quy tắc tập hợp hoặc đa tập |

Tên gọi và cách biểu diễn có thể khác nhau giữa các engine. Một hệ thống có thể dùng cây, đồ thị hoặc một cấu trúc trung gian khác.

### 2.1. Ví dụ một truy vấn và cây logic

Giả sử cần lấy 20 khu vực có tổng giá trị đơn hàng đã thanh toán cao nhất, chỉ tính khách hàng đang hoạt động:

```sql
SELECT c.region, SUM(o.amount) AS total
FROM customers AS c
JOIN orders AS o ON o.customer_id = c.id
WHERE c.active = TRUE
  AND o.status = 'PAID'
GROUP BY c.region
HAVING SUM(o.amount) > 1000000
ORDER BY total DESC
LIMIT 20;
```

Có thể biểu diễn logic ban đầu bằng cây sau:

```text
Limit(20)
  |
Sort(total DESC)
  |
Filter(total > 1000000)       -- HAVING
  |
Aggregate(
  group by c.region,
  sum(o.amount) -> total
)
  |
Join(c.id = o.customer_id)
  |                         |
Filter(c.active = TRUE)   Filter(o.status = 'PAID')
  |                         |
Scan(customers)           Scan(orders)
```

Cây cho biết các quan hệ cần có giữa phép lọc, ghép, nhóm, lọc nhóm, sắp xếp và giới hạn. Nó chưa nói bảng sẽ được đọc bằng chỉ mục hay quét toàn bộ, phép ghép dùng hash hay merge, hoặc dữ liệu trung gian được lưu ở đâu.

Trong ví dụ, điều kiện ở `WHERE` được đặt gần nguồn dữ liệu tương ứng. Điều kiện `HAVING` nằm sau phép nhóm vì nó kiểm tra giá trị tổng hợp. Đây là khác biệt ngữ nghĩa: không thể tùy ý chuyển một điều kiện lọc nhóm thành điều kiện lọc từng hàng.

### 2.2. Cây logic không phải bản dịch tuần tự của câu SQL

Câu SQL được viết với các mệnh đề như `SELECT`, `FROM`, `WHERE`, `GROUP BY`, `HAVING`, `ORDER BY`. Thứ tự cú pháp này giúp người đọc mô tả truy vấn. Nó không buộc engine phải chạy đúng theo thứ tự dòng chữ.

Engine phân tích truy vấn thành biểu diễn nội bộ, kiểm tra tên bảng, cột, kiểu dữ liệu, quyền truy cập và các quy tắc ngữ nghĩa. Sau đó, nó có thể viết lại biểu diễn này.

Ví dụ, bộ tối ưu có thể:

- Đẩy điều kiện lọc gần nguồn dữ liệu hơn.
- Bỏ các cột không cần thiết khỏi những bước trung gian.
- Thay đổi thứ tự ghép các bảng.
- Kết hợp hoặc loại bỏ một số phép toán trung gian.
- Biến đổi cách thực hiện giới hạn và sắp xếp khi ngữ nghĩa cho phép.

Kế hoạch logic sau tối ưu có thể khác hình thức cây ban đầu nhưng phải bảo toàn kết quả quan sát được theo hợp đồng của truy vấn.

### 2.3. Viết lại logic phải bảo toàn ngữ nghĩa

Một phép viết lại hợp lệ cần giữ nguyên điều mà chương trình hoặc truy vấn cam kết. Không thể chỉ nhìn thấy hai biểu thức có vẻ tương tự rồi kết luận chúng có thể đổi chỗ.

Ví dụ, bộ tối ưu có thể đẩy điều kiện `status = 'PAID'` xuống gần nguồn `orders` trước khi ghép với `customers`. Điều đó thường giúp giảm số hàng phải tham gia phép ghép.

Tuy nhiên, việc đẩy điều kiện qua phép ghép ngoài (*outer join*), biểu thức có giá trị `NULL`, hàm không thuần, hàm có kết quả thay đổi theo thời gian hoặc phép toán giới hạn/sắp xếp cần được xem xét cẩn thận. Một phép biến đổi chỉ hợp lệ khi giữ được ngữ nghĩa trong các trường hợp liên quan.

Một số phép viết lại thường gặp:

**Predicate pushdown — đẩy điều kiện lọc xuống**

```text
Filter(condition)
  |
Join(A, B)

có thể chuyển thành:

Join(
  Filter(condition_A, A),
  B
)
```

Điều này có ích khi điều kiện chỉ phụ thuộc vào dữ liệu của A và phép biến đổi phù hợp với loại join.

**Projection pruning — loại cột không cần thiết**

Nếu kết quả chỉ cần `customer_id` và `amount`, engine có thể tránh đọc hoặc truyền các cột không được dùng ở các bước sau, nếu nguồn dữ liệu và định dạng lưu trữ cho phép.

**Join reordering — đổi thứ tự ghép**

Với các phép inner join phù hợp, engine có thể ghép A với B trước hoặc B với C trước. Thứ tự tốt phụ thuộc số hàng sau lọc, kích thước dữ liệu, chỉ mục, phân vùng và chi phí trao đổi dữ liệu.

Những phép viết lại này là quyết định ở cấp độ logic. Chúng thu hẹp công việc hoặc thay đổi cấu trúc biểu diễn trước khi engine chọn thuật toán vật lý.

## 3. Kế hoạch vật lý: cách thực hiện các phép toán

Kế hoạch vật lý gắn các phép toán logic với thuật toán, cấu trúc dữ liệu và cơ chế thực thi cụ thể.

Ví dụ, phép toán logic `Join` có thể được thực hiện bằng nhiều thuật toán:

| Toán tử vật lý | Cách hoạt động khái quát | Trường hợp thường phù hợp |
|---|---|---|
| Nested-loop join | Với mỗi hàng ở một đầu, tìm hàng phù hợp ở đầu còn lại | Một đầu nhỏ; có chỉ mục tra cứu phù hợp |
| Hash join | Tạo bảng băm từ một đầu rồi dò tìm bằng khóa ở đầu kia | Join theo điều kiện bằng; dữ liệu phù hợp bộ nhớ hoặc có chiến lược tràn đĩa |
| Merge join | Đọc hai đầu đã được sắp theo khóa và tiến đồng thời | Hai đầu đã có thứ tự phù hợp hoặc chi phí sắp xếp chấp nhận được |

Tương tự, một phép đọc dữ liệu có thể dùng:

- **Table scan**: đọc nhiều hoặc toàn bộ dữ liệu của bảng.
- **Index scan / index seek**: dùng chỉ mục để tìm vùng hoặc hàng phù hợp.
- **Partition scan**: chỉ đọc các phân vùng liên quan khi có thể loại bỏ phân vùng.
- **Remote scan**: đọc dữ liệu qua mạng từ nguồn bên ngoài.

Phép tổng hợp có thể dùng hash aggregate hoặc sort-based aggregate. Phép sắp xếp có thể dùng sort toàn phần, top-N hoặc tận dụng thứ tự sẵn có. Engine cũng phải quyết định có cần lưu kết quả trung gian, dùng bộ nhớ hay tràn ra đĩa, thực thi song song hay trao đổi dữ liệu giữa các nút.

### 3.1. Một kế hoạch vật lý minh họa

Với truy vấn ở phần trước, một kế hoạch vật lý có thể có dạng khái niệm như sau:

```text
Top-N Sort(total DESC, 20)
  |
Filter(total > 1000000)
  |
Hash Aggregate(group by region, sum(amount))
  |
Hash Join(customer_id = id)
  |                            |
Filter active = TRUE        Filter status = 'PAID'
  |                            |
Scan customers              Scan orders
```

Đây chỉ là một phương án minh họa. Một engine khác hoặc cùng engine với thống kê khác có thể chọn:

- Đọc `orders` bằng chỉ mục trên `status`, hoặc quét bảng.
- Đọc `customers` bằng quét tuần tự hoặc chỉ mục.
- Dùng nested-loop join nếu một đầu rất nhỏ và có đường tra cứu hiệu quả.
- Dùng sort aggregate nếu dữ liệu đã có thứ tự theo khóa nhóm.
- Thực hiện tổng hợp từng phần ở nhiều worker rồi gộp kết quả.
- Kết hợp sắp xếp với giới hạn bằng top-N thay vì sắp toàn bộ kết quả.

Kế hoạch vật lý thể hiện quyết định thực thi. Nó có thể thay đổi theo dữ liệu, thống kê, chỉ mục, cấu hình, tải hệ thống và phiên bản engine.

### 3.2. Pipeline, materialization và trao đổi dữ liệu

Các toán tử vật lý có thể truyền dữ liệu theo nhiều cách:

- **Pipelining**: toán tử phía trước phát từng hàng hoặc từng lô dữ liệu cho toán tử kế tiếp, hạn chế lưu kết quả trung gian.
- **Materialization**: ghi hoặc giữ kết quả trung gian để bước sau đọc lại.
- **Blocking operator**: cần thu thập một phần lớn hoặc toàn bộ đầu vào trước khi phát kết quả, chẳng hạn một phép sắp xếp toàn phần hoặc một số phép tổng hợp.
- **Exchange / shuffle**: phân phối lại dữ liệu giữa luồng hoặc máy trong hệ thống song song/phân tán.

Pipelining có thể giảm bộ nhớ và độ trễ đầu ra. Materialization có thể cần thiết khi phải đọc lại dữ liệu, sắp xếp hoặc tạo cấu trúc tra cứu. Shuffle cho phép phân chia công việc nhưng phát sinh chi phí mạng và đồng bộ.

Không có lựa chọn nào luôn tốt. Ví dụ, hash join cần xây dựng bảng băm; nếu bảng băm vượt quá bộ nhớ, engine có thể phải phân vùng và tràn ra đĩa. Một kế hoạch song song có thể giảm thời gian CPU nhưng lại bị giới hạn bởi mạng, phân phối dữ liệu lệch hoặc tranh chấp tài nguyên.

## 4. Engine chọn kế hoạch bằng cách nào?

Bộ tối ưu thường kết hợp quy tắc viết lại và ước lượng chi phí. Một số hệ thống dùng nhiều pha hoặc chiến lược tìm kiếm khác nhau.

### 4.1. Tối ưu theo quy tắc

Bộ tối ưu dựa vào các quy tắc biến đổi đã biết là hợp lệ trong những điều kiện xác định. Ví dụ:

- Đẩy phép lọc xuống gần nguồn.
- Loại bỏ cột không cần thiết.
- Gộp một số phép biến đổi tương thích.
- Rút gọn biểu thức hằng.
- Loại bỏ phép toán không ảnh hưởng đến kết quả.

Ưu điểm là quy tắc thường dễ giải thích và có chi phí tối ưu thấp. Giới hạn là quy tắc đơn lẻ không phải lúc nào cũng chọn được chiến lược tốt nhất giữa nhiều phương án vật lý.

### 4.2. Tối ưu dựa trên chi phí

Bộ tối ưu tạo hoặc xem xét các phương án rồi ước lượng chi phí của chúng. Với truy vấn dữ liệu, các yếu tố có thể gồm:

- Số hàng ước lượng sau mỗi phép lọc hoặc ghép.
- Số trang dữ liệu phải đọc.
- Chi phí CPU cho so sánh, băm, sắp xếp và tính tổng.
- Bộ nhớ cần dùng cho bảng băm hoặc dữ liệu trung gian.
- Chi phí đọc/ghi đĩa khi phải tràn bộ nhớ.
- Chi phí mạng và trao đổi dữ liệu trong hệ phân tán.
- Mức độ song song và khả năng tận dụng tài nguyên hiện có.

Một mô hình khái quát:

```text
EstimatedCost(plan) =
    I/O cost
  + CPU cost
  + memory / spill cost
  + network / exchange cost
  + coordination cost
```

Đây là cách phân loại các thành phần chi phí, không phải công thức cố định dùng chung cho mọi DBMS. Mỗi engine có mô hình, đơn vị và cách hiệu chỉnh riêng.

Bộ tối ưu có thể chọn kế hoạch có chi phí ước lượng thấp nhất trong tập phương án mà nó đã xem xét. Điều đó không bảo đảm kế hoạch thực tế luôn nhanh nhất, bởi ước lượng có thể sai và môi trường thực thi có thể thay đổi.

### 4.3. Thống kê và ước lượng số hàng

Thống kê giúp engine ước lượng số hàng, phân bố giá trị, độ chọn lọc của điều kiện và khả năng trùng lặp của khóa.

Giả sử một bảng có 10 triệu đơn hàng. Điều kiện `status = 'PAID'` có thể chỉ giữ lại 5% số hàng hoặc 95% số hàng. Lựa chọn quét toàn bảng hay dùng chỉ mục phụ thuộc mức chọn lọc, cách lưu trữ, chi phí truy cập ngẫu nhiên và nhiều yếu tố khác.

Nếu thống kê cũ hoặc không mô tả được phân bố lệch, engine có thể ước lượng sai. Sai số ở một phép lọc có thể lan truyền qua các phép join và aggregate, dẫn đến chọn thứ tự ghép hoặc thuật toán không phù hợp.

Vì vậy, khi truy vấn chậm, không nên chỉ nhìn vào câu SQL. Cần so sánh:

- Số hàng ước lượng với số hàng thực tế.
- Kế hoạch được chọn với dữ liệu và điều kiện lọc.
- Chỉ mục, phân vùng và thống kê đang có.
- Các bước có thời gian, bộ nhớ hoặc lượng dữ liệu trung gian bất thường.

### 4.4. Tối ưu thích nghi và kế hoạch lúc chạy

Một số engine có thể điều chỉnh một phần chiến lược khi đã quan sát dữ liệu thực tế, chẳng hạn đổi cách thực hiện join hoặc phân phối lại công việc khi ước lượng ban đầu không còn phù hợp.

Tối ưu thích nghi giúp xử lý một số sai lệch ước lượng, nhưng không xóa bỏ chi phí của quyết định ban đầu. Hơn nữa, không phải engine nào cũng hỗ trợ, và phạm vi điều chỉnh tùy hệ thống.

Cần phân biệt:

- **Kế hoạch được tạo trước khi chạy**: phương án engine dự định thực hiện dựa trên thông tin sẵn có.
- **Kế hoạch thực tế khi chạy**: các toán tử, nhánh và điều chỉnh thật sự đã diễn ra.
- **Kết quả thực tế**: số hàng, thời gian, bộ nhớ, I/O, mạng và lỗi quan sát được.

Đọc kế hoạch dự kiến mà không đo lúc chạy có thể bỏ sót vấn đề do dữ liệu thật hoặc tải hệ thống.

## 5. Xem kế hoạch trong SQL

Cơ sở dữ liệu thường cung cấp lệnh hoặc giao diện để xem kế hoạch truy vấn. Cú pháp cụ thể tùy DBMS:

```sql
EXPLAIN
SELECT customer_id, SUM(amount)
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id;
```

Một số hệ thống cung cấp dạng phân tích khi chạy, ví dụ `EXPLAIN ANALYZE`, để hiển thị số hàng và thời gian thực tế của các toán tử. Cần đọc tài liệu của DBMS đang dùng vì cú pháp, ý nghĩa và tác dụng của các tùy chọn không hoàn toàn giống nhau.

Khi đọc một kế hoạch, hãy tìm:

1. **Access path**: bảng được quét, chỉ mục nào được dùng, có loại bỏ phân vùng không?
2. **Join strategy**: nested-loop, hash join hay merge join?
3. **Estimated rows và actual rows**: ước lượng có gần thực tế không?
4. **Filter placement**: điều kiện lọc có được áp dụng sớm và đúng chỗ không?
5. **Sort và aggregate**: có bước sắp xếp lớn, hash aggregate tốn bộ nhớ hoặc tràn đĩa không?
6. **Parallelism và exchange**: có phân phối dữ liệu, chờ đồng bộ hoặc lệch tải giữa worker không?
7. **Actual time và resource usage**: thời gian nằm ở toán tử nào, đọc/ghi và bộ nhớ ra sao?

Không nên kết luận một kế hoạch tốt chỉ vì nó có nhiều index scan, ít dòng hiển thị hoặc một chỉ số cost thấp. Cần hiểu số liệu theo ngữ cảnh, kích thước dữ liệu, cache, tải đồng thời và yêu cầu độ trễ.

Lệnh phân tích có thể thực sự chạy truy vấn. Với câu lệnh có tác dụng phụ hoặc hàm không thuần, hãy kiểm tra tài liệu và môi trường trước khi dùng tùy chọn thực thi. Không chạy phân tích trực tiếp trên thao tác ghi dữ liệu nếu chưa xác định rõ phạm vi và khả năng hoàn tác.

## 6. Kế hoạch thực thi trong Java Stream

Java Stream thể hiện một dạng khai báo ở cấp API: người gọi mô tả chuỗi phép biến đổi trên nguồn dữ liệu. Stream không phải bản sao của bộ tối ưu truy vấn SQL. Nó có mô hình pipeline và hợp đồng thực thi riêng.

Ví dụ:

```java
List<String> names = users.stream()
    .filter(User::isActive)
    .map(User::name)
    .sorted()
    .limit(20)
    .toList();
```

Có thể mô tả pipeline ở cấp logic:

```text
Source(users)
  |
Filter(User::isActive)
  |
Map(User::name)
  |
Sorted
  |
Limit(20)
  |
Terminal(toList)
```

Ở cấp thực thi, engine Stream tổ chức việc duyệt nguồn, gọi các hàm biến đổi và thu kết quả. Những điểm quan trọng:

- Các thao tác trung gian thường là lazy; chúng tạo pipeline và chỉ được xử lý khi có terminal operation.
- Các thao tác như `filter` và `map` thường xử lý từng phần tử trong pipeline.
- Các thao tác trạng thái như `sorted` cần giữ thông tin về nhiều phần tử trước khi có thể phát kết quả đã sắp.
- Các thao tác short-circuit như `limit`, `findFirst` hoặc `anyMatch` có thể dừng sớm khi đã đủ kết quả.
- `stream()` và `parallelStream()` khác nhau về cách chia công việc; parallel stream dựa vào khả năng tách nguồn, thường thông qua Spliterator, và cơ chế thực thi song song của thư viện.

Không nên giả định Stream có một bộ tối ưu toàn cục có thể tự do đổi vị trí mọi phép toán như một query optimizer. Thứ tự pipeline thường là một phần ngữ nghĩa. Ví dụ, đổi `filter` và `map` chỉ hợp lệ khi biểu thức và kiểu dữ liệu cho phép mà vẫn giữ kết quả và hành vi được bảo đảm.

Với stream song song, phép gộp cần đáp ứng hợp đồng của reduction, đặc biệt là tính kết hợp của phép kết hợp. Một hàm biến đổi có trạng thái dùng chung hoặc tác dụng phụ có thể gây race condition, kết quả khó đoán hoặc làm mất lợi ích song song.

Nên ưu tiên các phép biến đổi thuần, không can thiệp vào nguồn trong lúc xử lý và không dựa vào số lần gọi callback ngoài hợp đồng. Khi thứ tự phần tử là yêu cầu, hãy dùng thao tác và terminal operation có bảo đảm phù hợp; ví dụ `forEachOrdered` khi cần giữ encounter order trong hành vi duyệt.

## 7. Engine logic và constraint: từ quy tắc đến chiến lược tìm kiếm

Trong lập trình logic, người viết mô tả sự kiện, quan hệ và quy tắc. Engine tìm cách suy ra câu trả lời. Kế hoạch ở cấp logic thể hiện những quy tắc và quan hệ cần áp dụng; chiến lược vật lý thể hiện cách engine tìm kiếm và suy luận.

Ví dụ:

```prolog
parent(alice, bob).
parent(bob, carol).

ancestor(X, Y) :- parent(X, Y).
ancestor(X, Y) :- parent(X, Z), ancestor(Z, Y).

?- ancestor(alice, Who).
```

Mô tả logic yêu cầu tìm các giá trị `Who` thỏa quan hệ `ancestor`. Một engine Prolog có thể dùng unification, depth-first search, backtracking và thứ tự các mục tiêu để tìm lời giải.

Cùng một quan hệ có thể được tổ chức hoặc đánh giá bằng chiến lược khác trong một hệ Datalog hay engine suy luận khác. Ví dụ, forward chaining có thể suy ra các sự kiện mới từ dữ kiện đã biết; backward chaining bắt đầu từ truy vấn rồi tìm các điều kiện cần chứng minh. Với truy vấn đệ quy trên tập dữ liệu lớn, một số engine dùng semi-naive evaluation để tránh tính lại các kết quả đã biết.

Trong constraint programming, người viết mô tả biến, miền giá trị và ràng buộc. Solver phải quyết định thứ tự chọn biến, giá trị thử, thuật toán truyền ràng buộc và cách cắt tỉa miền tìm kiếm.

Ví dụ:

```text
x, y là số nguyên
0 <= x <= 10
0 <= y <= 10
x + y = 10
x < y
```

Mô hình ràng buộc là phần mô tả logic. Một chiến lược giải có thể:

1. Truyền ràng buộc để thu hẹp miền giá trị.
2. Chọn biến tiếp theo theo heuristic.
3. Chia miền hoặc thử một giá trị.
4. Tiếp tục truyền ràng buộc.
5. Quay lui nếu nhánh hiện tại mâu thuẫn.
6. Dừng khi tìm đủ nghiệm hoặc đạt điều kiện dừng.

Chiến lược chọn biến, thứ tự thử giá trị và cách truyền ràng buộc là quyết định của solver. Chúng có thể làm thời gian tìm nghiệm khác nhau rất lớn dù mô hình ràng buộc không đổi.

Khi đánh giá kết quả, cần phân biệt:

- Có nghiệm (*satisfiable*).
- Không có nghiệm (*unsatisfiable*).
- Đã tìm được một nghiệm hay đã liệt kê đầy đủ nghiệm.
- Đã chứng minh tối ưu hay chỉ tìm được lời giải tốt nhất trong giới hạn thời gian.
- Solver kết thúc bình thường hay dừng vì timeout hoặc giới hạn tài nguyên.

Mô hình khai báo không tự bảo đảm engine sẽ tìm được mọi nghiệm trong mọi giới hạn thời gian. Cần đọc rõ hợp đồng của solver.

## 8. Desired state: từ trạng thái mong muốn đến reconciliation

Trong hệ thống desired-state, người dùng mô tả trạng thái cần có. Controller quan sát trạng thái thực tế, so sánh với trạng thái mong muốn rồi thực hiện các hành động điều chỉnh.

Ví dụ, một Deployment yêu cầu ba bản sao của ứng dụng. Trạng thái mong muốn được biểu diễn trong manifest; Kubernetes API lưu đối tượng; controller theo dõi và điều phối các tài nguyên liên quan.

Có thể phân biệt ba lớp:

| Lớp | Câu hỏi |
|---|---|
| Mô tả mong muốn | Hệ thống cần có trạng thái nào? |
| Quyết định điều phối | Những thay đổi nào cần xảy ra để tiến gần trạng thái đó? |
| Thực thi và quan sát | Tài nguyên đã được tạo/cập nhật chưa, và trạng thái thực tế hiện tại ra sao? |

Khác với query planner thường tạo kế hoạch truy vấn cho một lần thực thi, controller desired-state thường chạy vòng lặp reconciliation lặp đi lặp lại. Mỗi vòng lặp quan sát trạng thái hiện tại và xử lý phần chênh lệch. Do đó, “kế hoạch” có thể là chuỗi quyết định điều phối theo thời gian, không nhất thiết là một cây toán tử vật lý cố định.

Một số điểm cần chú ý:

- Trạng thái thực tế có thể hội tụ dần, không thay đổi tức thì.
- Một hành động có thể được thử lại sau lỗi hoặc timeout.
- Controller có thể chạy lại cùng một logic nhiều lần.
- Nhiều controller có thể cùng tác động lên các tài nguyên liên quan.
- Một số thay đổi có thể bị trì hoãn do quota, quyền, tài nguyên thiếu hoặc phụ thuộc chưa sẵn sàng.

Vì vậy, thao tác điều chỉnh nên an toàn khi lặp lại (*idempotent*) khi có thể. Hãy thiết kế controller để quan sát trạng thái trước khi thay đổi và xử lý trường hợp tài nguyên đã ở trạng thái mong muốn. Cần kiểm thử cả trạng thái cuối lẫn hành vi khi reconciliation bị gọi lại, thất bại giữa chừng hoặc gặp trạng thái lệch.

## 9. DSL và API khai báo: kế hoạch có thể tồn tại ở đâu?

Một DSL hoặc API khai báo có thể tạo ra biểu diễn trung gian trước khi thực thi. Ví dụ, query builder có thể xây dựng cây truy vấn, rồi compiler hoặc engine chuyển nó thành kế hoạch logic và vật lý.

Tuy nhiên, không phải API nào cũng tạo kế hoạch tường minh. Có ba trường hợp thường gặp:

1. **Xây dựng mô tả trước, thực thi sau**: API tạo AST, query object, graph hoặc cấu hình; engine có thể kiểm tra và tối ưu trước khi chạy.
2. **Diễn giải trực tiếp**: engine đọc cấu trúc mô tả và thực hiện từng phần mà không công khai một kế hoạch vật lý riêng.
3. **Gọi thao tác ngay lập tức**: mỗi lời gọi API thực hiện hành động hoặc thay đổi trạng thái; chuỗi lời gọi có thể trông giống mô tả nhưng ít tách biệt giữa khai báo và thực thi.

Khi đánh giá DSL hoặc API, hãy hỏi:

- Có một biểu diễn trung gian được tạo ra không?
- Có thể kiểm tra, in, lưu hoặc xem trước biểu diễn đó không?
- Engine có viết lại hoặc tối ưu biểu diễn trước khi thực thi không?
- Kế hoạch có thể được tái sử dụng với tham số khác không?
- Thứ tự nào thuộc ngữ nghĩa và thứ tự nào chỉ là lựa chọn triển khai?
- Hành động có tác dụng phụ xảy ra lúc xây dựng mô tả hay lúc thực thi?

Những câu hỏi này giúp xác định mức độ tách biệt giữa mô tả và thực thi của API.

## 10. Đọc, kiểm thử và đánh giá kế hoạch

Kế hoạch chỉ có ích khi được đánh giá bằng hợp đồng và dữ liệu thực tế. Một kế hoạch nhìn có vẻ đơn giản có thể thực thi chậm do dữ liệu lệch, I/O, mạng hoặc chi phí bộ nhớ.

### 10.1. Kiểm thử tính đúng đắn logic

Trước tiên, xác minh kế hoạch giữ đúng ngữ nghĩa:

- Kết quả có chứa đúng tập phần tử và giá trị cần thiết không?
- Điều kiện lọc có được áp dụng ở đúng cấp độ hàng hay nhóm không?
- Join có giữ đúng quy tắc với hàng không khớp và giá trị NULL không?
- Có giữ đúng thứ tự khi hợp đồng yêu cầu không?
- Các phép tổng hợp, distinct, limit và phép biến đổi có đúng với dữ liệu biên không?

Có thể dùng dữ liệu nhỏ có kết quả mong đợi rõ ràng để kiểm tra phép viết lại và các trường hợp biên.

### 10.2. Đo hiệu năng thực thi

Khi đo hiệu năng, ghi nhận:

- Thời gian tổng và thời gian theo toán tử nếu engine cung cấp.
- Số hàng ước lượng và số hàng thực tế.
- Bộ nhớ đỉnh và dữ liệu tràn ra đĩa.
- Số lần đọc/ghi, lượng dữ liệu truyền qua mạng.
- Mức sử dụng CPU, số worker và mức lệch tải.
- Tác động của cache, tải đồng thời và kích thước dữ liệu.

So sánh trên cùng dữ liệu, cùng điều kiện và môi trường đủ ổn định. Một lần chạy đơn lẻ không đủ để kết luận một kế hoạch luôn nhanh hơn.

### 10.3. Kiểm thử tác dụng phụ và khả năng lặp lại

Engine có thể trì hoãn, bỏ qua, lặp lại hoặc thực hiện song song một số công việc theo hợp đồng riêng. Do đó:

- Tránh đặt tác dụng phụ không cần thiết trong callback của pipeline khai báo.
- Không giả định một callback được gọi đúng một lần nếu API không cam kết.
- Kiểm thử hàm reduction với dữ liệu được chia thành nhiều phần nếu có chạy song song.
- Kiểm thử controller khi reconciliation chạy lặp, khi thao tác thất bại và khi trạng thái đã đúng.
- Phân biệt việc tạo kế hoạch với việc thực thi kế hoạch để tránh vô tình gây tác dụng phụ trong bước xem trước.

### 10.4. Kiểm thử các giới hạn và trường hợp bất thường

Một kế hoạch có thể hoạt động tốt ở dữ liệu nhỏ nhưng thất bại ở quy mô lớn. Hãy kiểm thử:

- Dữ liệu rỗng và dữ liệu rất lớn.
- Phân bố đồng đều và phân bố lệch.
- Khóa join trùng lặp nhiều hoặc gần như duy nhất.
- Giá trị NULL, giá trị ngoài dự kiến và kiểu dữ liệu biên.
- Thiếu bộ nhớ, lỗi I/O, timeout và gián đoạn mạng.
- Nguồn dữ liệu thay đổi trong khi hệ thống xử lý, nếu mô hình cho phép.

Với solver, kiểm tra cả trường hợp có nghiệm, vô nghiệm, nhiều nghiệm và không hoàn thành trong thời hạn. Với desired-state, kiểm tra drift, tài nguyên thiếu và thao tác bị thử lại.

## 11. Những hiểu lầm thường gặp

**“Kế hoạch logic chính là thứ tự chạy thực tế.”** Không đúng. Kế hoạch logic mô tả phép toán và quan hệ ngữ nghĩa. Engine còn phải chọn thuật toán, access path, cách truyền dữ liệu và chiến lược tài nguyên.

**“Cùng một truy vấn luôn có một kế hoạch vật lý.”** Không đúng. Thống kê, tham số, chỉ mục, cấu hình, tải hệ thống và phiên bản engine có thể làm kế hoạch thay đổi.

**“Kế hoạch có cost thấp nhất chắc chắn chạy nhanh nhất.”** Không đúng. Cost là ước lượng dựa trên mô hình. Thống kê sai, phân bố lệch hoặc môi trường biến động có thể làm thời gian thực tế khác dự đoán.

**“Đẩy mọi điều kiện lọc xuống càng sâu càng tốt.”** Không đúng. Phép viết lại phải giữ ngữ nghĩa, đặc biệt quanh outer join, NULL, hàm có tác dụng phụ, cửa sổ, limit và thứ tự.

**“Java Stream tự tối ưu lại mọi phép toán như SQL.”** Không đúng. Stream có pipeline và một số tối ưu thực thi, nhưng thứ tự thao tác cùng hợp đồng của API vẫn quan trọng. Không được giả định engine tự do đổi thứ tự các phép biến đổi.

**“Kế hoạch mong muốn đồng nghĩa trạng thái đã hoàn tất.”** Không đúng. Trong desired-state, controller có thể cần nhiều vòng reconciliation và trạng thái thực tế có thể tạm thời khác trạng thái mong muốn.

**“Xem kế hoạch là thao tác chỉ đọc.”** Không phải lúc nào cũng vậy. Một lệnh phân tích có thể thực sự thực thi truy vấn; hàm hoặc câu lệnh có tác dụng phụ cần được xử lý thận trọng.

## 12. Quy trình thực hành khi phân tích một hệ thống khai báo

Khi gặp một truy vấn, pipeline, mô hình ràng buộc hoặc manifest, hãy đi theo các bước:

1. **Xác định mô tả đầu vào**: kết quả, quy tắc, ràng buộc hay trạng thái mong muốn?
2. **Tìm biểu diễn logic**: hệ thống chuyển mô tả thành cây, đồ thị, tập quy tắc, pipeline hay cấu hình nào?
3. **Xác định các phép biến đổi hợp lệ**: engine có thể viết lại những gì mà vẫn giữ ngữ nghĩa?
4. **Tìm chiến lược thực thi**: thuật toán join, thứ tự tìm kiếm, cách chia pipeline, hành động reconciliation hoặc cách đọc nguồn dữ liệu?
5. **Đọc số liệu thực tế**: ước lượng so với thực tế, thời gian, bộ nhớ, I/O, mạng và số lần thực thi.
6. **Kiểm tra hợp đồng tác dụng phụ**: callback, hàm, trigger hoặc controller có thể được gọi khi nào và bao nhiêu lần?
7. **Kiểm thử tính đúng trước khi tối ưu**: bảo đảm kết quả và bất biến không thay đổi sau khi điều chỉnh kế hoạch.
8. **Đo lại trên dữ liệu đại diện**: chỉ giữ thay đổi khi kết quả đo xác nhận lợi ích trong điều kiện sử dụng dự kiến.

## Kết luận

Kế hoạch logic biểu diễn **phép tính cần thực hiện theo ngữ nghĩa**; kế hoạch vật lý biểu diễn **cách engine hiện thực phép tính đó bằng thuật toán và tài nguyên cụ thể**. Khoảng cách giữa hai kế hoạch là nơi bộ tối ưu có thể viết lại biểu thức, chọn access path, đổi thuật toán, phân phối công việc và quản lý kết quả trung gian.

Trong SQL, hai cấp độ này thường được thể hiện rõ qua query planner và execution plan. Với Java Stream, logic pipeline và cách duyệt thực tế có quan hệ gần hơn, nhưng vẫn cần phân biệt thao tác khai báo với cách thư viện thực thi. Với logic/constraint và desired-state, mô hình khai báo cũng được chuyển thành chiến lược suy luận, tìm kiếm hoặc reconciliation riêng.

Khi đọc một kế hoạch, hãy kiểm tra đồng thời ngữ nghĩa, lựa chọn thực thi và số liệu lúc chạy. Nhờ vậy, ta có thể giải thích vì sao một mô tả khai báo vẫn cho phép nhiều cách thực thi, cách engine chọn giữa chúng và những điều kiện cần kiểm thử để bảo đảm kết quả đúng.
