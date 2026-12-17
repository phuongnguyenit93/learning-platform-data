# Tối ưu metadata, file pruning và data skipping

Một truy vấn chỉ trả vài dòng vẫn có thể đọc gần toàn bảng nếu các dòng phù hợp nằm rải rác và metadata không loại được phạm vi. Ngược lại, một bảng rất lớn có thể được truy vấn hiệu quả khi engine xác định được phần tệp, nhóm dữ liệu và cột thật sự cần đọc.

Trong lakehouse, tối ưu cần xem cả công việc metadata lẫn dữ liệu. Partition, thống kê tệp, manifest, bố cục dữ liệu và khả năng reader cùng quyết định lượng công việc. Data Engineer phải giữ tính đúng của bộ lọc, đồng thời phối hợp Spark, các engine được dbt sử dụng, catalog, kiểm tra chất lượng, lineage và DataOps để đo được hiệu quả trong luồng theo lô hoặc thời gian thực.

## 1. Kết quả cần đạt sau bài học

Sau bài học, bạn có thể:

- Phân biệt partition pruning, file pruning, bỏ qua nhóm dữ liệu và column pruning.
- Giải thích cách min/max, null count và Bloom filter hỗ trợ quyết định đọc.
- Nhận diện vì sao tỷ lệ kết quả ít không tự nghĩa byte đọc ít.
- Phân tích ảnh hưởng của thứ tự dữ liệu, tệp nhỏ và metadata tích lũy.
- Chọn thay đổi dựa trên kế hoạch cùng hồ sơ thực thi có thể so sánh.
- Giữ tính đúng khi dữ liệu, schema, partition spec hoặc engine thay đổi.

## 2. Engine cần quyết định đọc gì ở những cấp nào?

```mermaid
flowchart LR
    A[Bảng và snapshot đã chọn] --> B[Metadata bảng/manifest]
    B --> C[Chọn phân vùng và tệp ứng viên]
    C --> D[Metadata tệp/nhóm dữ liệu]
    D --> E[Đọc cột và nhóm cần thiết]
    E --> F[Áp bộ lọc trên bản ghi]
    F --> G[Join, tổng hợp và kết quả]
```

Đường đi cụ thể phụ thuộc định dạng và engine. Một số thông tin được đọc từ catalog, metadata bảng, cache hoặc footer tệp. Không phải mọi truy vấn đều phải mở mọi tệp trước khi chọn được ứng viên.

Các cấp tối ưu không thay nhau hoàn toàn. Có thể chọn đúng tháng nhưng vẫn phải đọc nhiều ngày trong tháng; có thể chọn đúng tệp nhưng chỉ cần vài cột; có thể min/max khớp mà không có bản ghi cuối cùng thỏa toàn bộ điều kiện.

## 3. Những khái niệm cần phân biệt

| Cơ chế | Giảm phần nào? | Ví dụ |
|---|---|---|
| Partition pruning | Những đơn vị tổ chức theo spec | Chỉ xem tháng hoặc ngày có thể chứa dữ liệu cần |
| File pruning | Những tệp không thể khớp theo metadata được hỗ trợ | Bỏ tệp có khoảng ngày nằm ngoài bộ lọc |
| Row-group/block/page skipping | Những đơn vị nhỏ hơn bên trong tệp theo khả năng định dạng/reader | Bỏ nhóm có min/max không liên quan |
| Column pruning | Những cột không cần cho truy vấn | Không đọc mô tả dài khi chỉ cần khóa và tiền |
| Predicate pushdown | Đưa điều kiện xuống tầng có thể xử lý sớm | Reader lọc hoặc dùng thống kê trước các bước phía trên |
| Lọc bản ghi | Loại từng dòng sau khi đọc đủ thông tin cần thiết | Giữ đúng những dòng thỏa điều kiện SQL |

Predicate pushdown có thể hỗ trợ skipping hoặc giảm dữ liệu truyền lên, nhưng không tự đồng nghĩa mọi byte đã được tránh đọc. Cần xem engine thực sự dùng điều kiện ở đâu.

Các thuật ngữ có thể được công cụ gộp hoặc đặt tên khác. Khi so metric, phải xác định đang đo cấp nào để không tính cùng lợi ích hai lần.

## 4. Metadata giúp bỏ đọc theo nguyên tắc bảo thủ

### 4.1. Chỉ bỏ khi có đủ bằng chứng không thể khớp

Một metadata filter an toàn cần loại những đơn vị chắc chắn không thể có dòng thỏa điều kiện theo semantics được hỗ trợ. Nếu chưa đủ bằng chứng, đơn vị vẫn là ứng viên và cần kiểm tra tiếp.

Giữ một tệp không có kết quả phù hợp làm tăng công việc nhưng không tự làm sai kết quả. Bỏ nhầm một tệp có dòng phù hợp gây thiếu dữ liệu. Vì vậy không được tự biến thống kê thiếu hoặc không hiểu được thành giá trị mặc định “không có”.

### 4.2. Min/max

Nếu một tệp có ngày nhỏ nhất 01/05 và lớn nhất 07/05, bộ lọc ngày 10/05 có thể loại tệp trong những điều kiện hệ thống hỗ trợ. Nếu tệp có min 01/05, max 31/05, metadata đó không đủ để loại query 10/05 dù tệp thực ra không có ngày 10.

Min/max biểu diễn biên, không phải danh sách mọi giá trị giữa biên. Nó cũng không tự biểu diễn tương quan giữa các cột.

### 4.3. Null count và thông tin số lượng

Nếu có thống kê đáng tin cho một đơn vị, điều kiện `IS NULL` hoặc `IS NOT NULL` có thể được hỗ trợ bỏ qua một số đơn vị. Nhưng cách ghi thống kê, khả năng thiếu và semantics kiểu phải được engine hiểu đúng.

Không áp quy tắc min/max thông thường để kết luận về null mà bỏ qua SQL ba giá trị. Một cột không có giá trị không null có thể không có min/max theo cách người dùng đang kỳ vọng.

### 4.4. Bloom filter

Bloom filter có thể hỗ trợ kiểm tra thành viên theo kiểu: chắc chắn không có hoặc có thể có, khi được xây và đọc đúng trong phạm vi thiết kế. Nó có thể có false positive, tức báo “có thể có” dù giá trị không tồn tại.

Không dùng một câu trả lời “có thể có” như bằng chứng có dòng khớp. Tính không bỏ sót của cấu trúc chỉ có ý nghĩa khi dữ liệu, phiên bản, thuật toán và reader đều được dùng đúng; metadata bị thiếu/sai hoặc bị bỏ qua không được giả định có cùng bảo đảm.

Một Bloom filter trên khách hàng cũng không tự kiểm tra cặp khách hàng–ngày nếu cấu trúc không được xây cho chính cặp đó.

## 5. Ví dụ: tệp ứng viên chưa chắc có dòng kết quả

### 5.1. Dữ kiện metadata

Một snapshot có bốn tệp. Mỗi tệp có 1 GB payload theo cùng ranh giới đo của ví dụ:

| Tệp | Ngày nhỏ nhất | Ngày lớn nhất | Khách nhỏ nhất | Khách lớn nhất |
|---|---|---|---:|---:|
| F1 | 01/05/2026 | 07/05/2026 | 1 | 100 |
| F2 | 01/05/2026 | 07/05/2026 | 101 | 200 |
| F3 | 08/05/2026 | 14/05/2026 | 1 | 100 |
| F4 | 08/05/2026 | 14/05/2026 | 101 | 200 |

Query tìm ngày **10/05/2026** và khách **42**. Giả sử engine có thể dùng đúng những biên này để file pruning.

### 5.2. Chọn ứng viên

- F1/F2 bị loại vì khoảng ngày không chứa 10/05.
- F4 bị loại vì khoảng khách không chứa 42.
- F3 còn là ứng viên vì cả hai biên riêng lẻ đều có thể khớp.

Chỉ từ bảng metadata chưa thể nói có bao nhiêu dòng kết quả.

### 5.3. Tương quan giữa cột có thể làm ứng viên rỗng

Giả sử F3 trong ví dụ chứa những tổ hợp sau, cùng các cột payload khác:

| Ngày | Khách |
|---|---:|
| 08/05/2026 | 1 |
| 08/05/2026 | 42 |
| 10/05/2026 | 80 |
| 14/05/2026 | 100 |

Min/max của từng cột khớp bảng trên, nhưng không có dòng ngày 10/05 và khách 42 đồng thời. Bộ lọc bản ghi cuối cùng trả rỗng.

Ngay cả một Bloom filter theo khách thấy 42 cũng không loại được F3 vì 42 thực sự có trong tệp, chỉ không ở ngày cần. Muốn tận dụng tương quan có thể cần bố cục hoặc metadata khác được hệ thống hỗ trợ; không tự suy từ hai thống kê đơn cột.

### 5.4. Ước lượng byte với column pruning

Giả sử các cột thực sự cần đọc, gồm cả cột lọc, chiếm đúng 25% payload nén của mỗi tệp. Bỏ qua metadata, đọc tối thiểu và mọi tối ưu bên trong tệp chỉ để tính mô hình:

```text
Không file pruning: 4 × 1 GB × 25% = 1 GB
Chỉ đọc F3:         1 × 1 GB × 25% = 0,25 GB
```

Query có thể vẫn đọc 0,25 GB trong mô hình dù kết quả cuối cùng là 0 dòng. Không dùng số dòng trả về làm đại diện cho công việc đã đọc.

Các kích thước và tỷ lệ trong phần này là dữ kiện minh họa. Không phải bốn dòng khóa nghĩa là dữ liệu thật chỉ cần vài byte; ví dụ giả định có payload đi kèm và giữ ranh giới số đo đã nêu.

## 6. Bố cục dữ liệu quyết định metadata có hữu ích không

### 6.1. Dữ liệu rải đều làm khoảng rộng

Nếu mỗi tệp chứa khách từ 1 đến 1.000.000, query một khách có thể giữ hầu hết tệp dù chỉ có vài dòng phù hợp. Thống kê min/max không sai; nó chỉ không đủ chọn lọc cho bố cục đó.

Sắp hoặc gom dữ liệu theo những trường thường lọc có thể thu hẹp khoảng từng tệp/nhóm. Nhưng có thể cần shuffle và ghi lại, đồng thời ảnh hưởng bộ lọc theo chiều khác.

### 6.2. Partition không phải lựa chọn duy nhất

Phân vùng theo một mã cardinality rất cao có thể tạo nhiều phần và tệp nhỏ. Clustering hoặc các cơ chế sắp xếp khác, nếu được nền tảng hỗ trợ, có thể là ứng viên để thử mà không tạo một partition cho mỗi mã.

Không có một bố cục tốt nhất cho mọi query. Xác định workload chính, mức chọn lọc, khối lượng và cập nhật trước khi chọn.

### 6.3. Dữ liệu lồng và thống kê giới hạn

Reader có thể có khả năng khác nhau với trường con, chuỗi dài, mảng hoặc kiểu đặc biệt. Thống kê có thể không được ghi đầy đủ cho mọi cột hoặc có cách biểu diễn bị giới hạn theo giao thức.

Cần để engine hiểu đúng các biên bảo thủ được định dạng cung cấp. Không tự diễn giải một giá trị bị cắt ngắn như một min/max chính xác tùy ý hoặc sửa metadata để buộc loại tệp.

### 6.4. Bố cục thay đổi theo thời gian

Append mới, cập nhật, dữ liệu trễ và compaction có thể làm đặc tính tệp đổi. Một bố cục tốt sau lần tối ưu đầu chưa chắc giữ hiệu quả khi nhiều vi lô nhỏ tiếp tục ghi.

Cần chính sách theo dõi và bảo trì dựa trên số đo. Không mặc định compaction luôn cải thiện skipping: gộp các phạm vi rất khác nhau vào một tệp có thể làm khoảng min/max rộng hơn, dù số tệp giảm.

## 7. Tối ưu metadata, không chỉ dữ liệu

### 7.1. Thời gian lập kế hoạch có thể thành điểm nghẽn

Số tệp, snapshot, manifest hoặc cấu trúc metadata lớn có thể khiến engine mất thời gian xác định phạm vi trước khi đọc dữ liệu. Một query đọc ít byte vẫn có thể chậm ở bước này.

Nên phân tách thời gian lấy metadata, lập kế hoạch, mở tệp, đọc, tính toán và ghi kết quả theo khả năng hồ sơ thực thi. Không cộng các thời gian lồng hoặc song song một cách máy móc.

### 7.2. Các hướng bảo trì tùy định dạng

Có thể có những cơ chế như:

- Tổ chức hoặc gộp metadata để giảm số đơn vị phải xử lý.
- Tạo checkpoint metadata nếu định dạng dùng cơ chế đó.
- Hết hạn snapshot theo chính sách.
- Bảo trì thống kê và bố cục tệp.
- Cache metadata có semantics làm mới phù hợp.

Không phải mọi hệ thống có cùng cấu trúc hoặc lệnh bảo trì. Phải dùng giao diện của định dạng/catalog/engine đang triển khai và kiểm chứng tác động.

### 7.3. Cache không được làm mờ phiên bản

Cache có thể giảm thời gian truy cập metadata. Nhưng reader cần biết đang đọc snapshot nào và khi nào làm mới. Một kết quả nhanh từ snapshot cũ không chứng minh writer mới đã được nhìn thấy.

Tách hai mục tiêu: đọc ổn định một phiên bản đã chọn và đọc phiên bản mới nhất theo mức phục vụ. Quy tắc cache phải phù hợp mục tiêu của giao diện.

### 7.4. Dọn lịch sử có đánh đổi

Giảm lịch sử có thể giảm một số chi phí metadata và lưu trữ, nhưng ảnh hưởng time travel, truy vấn dài và phục hồi. Tệp cũ có thể còn được snapshot hoặc consumer tham chiếu.

Không giảm retention chỉ để query hiện tại nhanh hơn mà chưa xem các yêu cầu đó. Metadata và dữ liệu phải được dọn theo quy trình tham chiếu của nền tảng.

## 8. Viết bộ lọc giúp engine có cơ hội tối ưu

### 8.1. Dùng ranh giới có kiểu rõ

Ví dụ PostgreSQL minh họa phạm vi instant; cú pháp trên engine lakehouse khác cần điều chỉnh:

```sql
WHERE event_at >= TIMESTAMPTZ '2026-05-10 00:00:00+00'
  AND event_at <  TIMESTAMPTZ '2026-05-11 00:00:00+00'
```

Nếu yêu cầu là ngày địa phương, cần tính đúng ranh giới trong múi giờ nghiệp vụ trước khi so instant. Không thay bằng ngày UTC chỉ để cắt phân vùng dễ hơn.

### 8.2. Hàm, ép kiểu và UDF

Bọc cột trong hàm hoặc ép kiểu có thể khiến một số bộ lọc không được đẩy xuống theo cách mong muốn. Một số optimizer có thể biến đổi hoặc hỗ trợ biểu thức đó; phải xem kế hoạch thay vì đặt quy tắc tuyệt đối.

UDF tùy ý có thể khó được engine suy luận cho pruning. Có thể diễn đạt điều kiện bằng toán tử chuẩn nếu giữ nguyên nghĩa, hoặc chuẩn hóa một trường dùng chung có hợp đồng khi thật sự có nhu cầu.

### 8.3. Join và lọc động

Một số engine có thể dùng thông tin phía join để giảm dữ liệu đọc ở phía còn lại. Khả năng và điều kiện áp dụng phụ thuộc hệ thống, kích thước, thống kê và kế hoạch.

Không mặc định có một bộ lọc trong bảng dimension là fact chắc chắn chỉ đọc phần tương ứng. Cần kiểm tra số tệp/byte thực tế và thời điểm bộ lọc được áp.

### 8.4. Không đẩy điều kiện qua mọi toán tử một cách cơ học

Di chuyển điều kiện qua outer join, tổng hợp hoặc window có thể đổi kết quả. Trước khi tối ưu vị trí, cần xác nhận tương đương ngữ nghĩa.

Một thay đổi làm đọc ít hơn vì loại nhầm dòng không phải cải thiện. Giữ đối chiếu khóa và chỉ số trong cùng snapshot để bảo vệ tính đúng.

## 9. Đọc kế hoạch và hồ sơ thực thi

| Câu hỏi | Số đo/bằng chứng cần xem |
|---|---|
| Đã chọn snapshot đúng chưa? | Định danh bảng, snapshot/phiên bản và metadata làm mới |
| Đã loại được bao nhiêu phạm vi? | Partition/tệp tổng và được chọn theo cách công cụ định nghĩa |
| Bộ lọc ở tầng nào? | Kế hoạch pushdown, điều kiện scan và điều kiện còn lại |
| Đã đọc những cột nào? | Projection và cột lọc/join thực sự cần |
| Metadata có tốn nhiều không? | Thời gian lập kế hoạch, lấy metadata, mở tệp |
| Công việc dữ liệu có giảm không? | Byte đọc, nhóm đọc, số task, CPU và shuffle |
| Kết quả có giữ đúng không? | Khóa, số dòng logic, giá trị và trường hợp biên |
| Mức phục vụ có cải thiện không? | Thời gian đầu cuối và tải đồng thời đại diện |

Metric “files scanned” có thể chỉ tệp sau một giai đoạn chọn hoặc gồm một phạm vi khác tùy công cụ. Đọc định nghĩa metric trước khi tính tỷ lệ pruning.

Tách số đo đã quan sát khỏi suy đoán. Không khẳng định “không dùng thống kê” chỉ vì query chậm; có thể thống kê đã loại nhiều tệp nhưng join phía sau mới là điểm nghẽn.

## 10. Quy trình tối ưu có thể kiểm chứng

### Bước 1: Chọn workload và yêu cầu

Xác định các query đại diện, đầu ra, snapshot, kiểu lọc, mức đồng thời và mục tiêu. Có thể ưu tiên những query tốn chi phí hoặc ảnh hưởng người dùng nhất.

### Bước 2: Đo hiện trạng

Giữ hồ sơ về số tệp, phân bố kích thước, byte, thời gian metadata và xử lý. Ghi cache, cấu hình engine và dữ liệu để phép so có ý nghĩa.

### Bước 3: Xác định nguyên nhân

- Metadata quá nhiều?
- Bộ lọc không được đẩy xuống?
- Khoảng min/max quá rộng?
- Reader không có/thực thi thống kê cần?
- Phân vùng/spec không khớp workload?
- Tệp nhỏ hoặc dữ liệu skew?
- Chi phí chính thật ra nằm ở join/tổng hợp phía sau?

### Bước 4: Chọn một thay đổi có lý do

Có thể sửa biểu thức lọc, thu hẹp cột, bảo trì metadata, gộp tệp, bố trí lại theo khóa hoặc đánh giá spec. Không thay nhiều biến mà không ghi rõ tác động cần kiểm chứng.

### Bước 5: So tính đúng và công việc

Đối chiếu trên cùng snapshot hoặc phạm vi logic tương đương; kiểm tra dữ liệu null, ranh giới thời gian, schema và nhiều spec nếu có. Sau đó so kế hoạch, byte, metadata, thời gian và chi phí.

### Bước 6: Quản lý vận hành

Phiên bản hóa cấu hình, giữ bằng chứng và đặt điều kiện xem lại khi khối lượng, truy vấn hoặc engine thay đổi. Không chạy bảo trì nặng liên tục nếu lợi ích đọc không còn tương xứng.

## 11. Chi phí và đánh đổi

### 11.1. Thêm thống kê có chi phí

Ghi và lưu thêm metadata có thể tăng công việc writer và dung lượng. Chọn cột/cấu hình theo workload và khả năng nền tảng, không mặc định thu mọi thống kê ở mức chi tiết tối đa.

Nếu một cột ít được lọc hoặc thống kê của nó không chọn lọc, lợi ích có thể nhỏ. Với dữ liệu nhạy cảm, metadata cũng cần phân loại và quyền phù hợp vì nó có thể tiết lộ giá trị hoặc biên dữ liệu.

### 11.2. Bố trí lại cần đọc/ghi

Sắp xếp hoặc clustering có thể cải thiện scan nhưng tốn shuffle, CPU và ghi lại. Các writer mới có thể làm bố cục tiếp tục thay đổi, nên chi phí duy trì phải được tính.

Không chỉ so một query sau tối ưu với một query trước đó. Cần xét bộ query có ý nghĩa và cả công việc bảo trì, nạp mới, cập nhật.

### 11.3. Tránh tối ưu cho snapshot không đại diện

Một bảng nhỏ trong môi trường thử có thể không bộc lộ metadata overhead. Một bảng đã cache nóng có thể che chi phí đọc. Một workload chỉ lọc theo một trường có thể không đại diện cho người dùng thực.

Thử đủ để quyết định trong phạm vi yêu cầu; ghi rõ những gì chưa bao phủ thay vì biến một kết quả thành cam kết mọi tải.

## 12. Phối hợp công cụ và DataOps

Spark và các engine SQL có thể cho kế hoạch cùng metric khác nhau. Cần kiểm tra đúng định dạng bảng, connector, catalog, schema và tính năng đọc đang bật. Dùng chung tệp không đảm bảo cùng một đường pruning.

Các mô hình dbt có thể giúp giữ biểu thức và hợp đồng dùng chung, nhưng cách engine thực thi vẫn phải được đo. Một thay đổi SQL có thể làm bộ lọc không còn pushdown hoặc tạo join khác; kiểm tra tính đúng và hồ sơ hiệu năng cần gắn với phiên bản mã.

Bộ điều phối quản lý bảo trì và nạp bù theo phạm vi, tránh nhiều job tối ưu cùng bảng không điều phối. Lineage giúp tìm mô hình tiêu thụ khi cần thay schema/spec, còn metadata snapshot giúp đối chiếu đầu vào/đầu ra chính xác.

Theo dõi xu hướng số tệp được chọn, byte đọc, thời gian lập kế hoạch và độ trễ query giúp phát hiện khi nguồn hoặc workload làm phương án tối ưu không còn phù hợp.

## 13. Bài tập phân tích pruning

### 13.1. Đề bài

Dùng bốn tệp F1–F4 và các giả định ở phần 5. Các câu hỏi độc lập:

1. Query ngày 10/05/2026, khách 42 giữ những tệp nào theo min/max? Có thể kết luận có dòng kết quả không?
2. Query ngày 10/05/2026, khách 150 giữ những tệp nào theo bảng metadata? Chưa có dữ kiện nội dung F4.
3. Nếu query chỉ lọc ngày 10/05, không lọc khách, có bao nhiêu tệp ứng viên?
4. Với phần cột cần đọc vẫn 25%, ước lượng byte cho câu 3 theo mô hình.
5. Nếu thêm Bloom filter theo khách cho F3, việc khách 42 có ở ngày 08/05 có đủ để loại F3 cho query ngày 10/05/khách 42 không?
6. Nêu hai trường hợp compaction giảm số tệp nhưng chưa chắc cải thiện skipping.
7. Liệt kê ba bằng chứng cần giữ khi so hai phương án tối ưu.

### 13.2. Phần tự đối chiếu

**Câu 1:** Chỉ F3 là ứng viên. Không thể kết luận có dòng khớp từ min/max riêng từng cột. Với nội dung F3 minh họa, kết quả cuối rỗng.

**Câu 2:** F4 là ứng viên vì ngày và khách 150 đều trong biên. Chưa đủ thông tin để kết luận có khách 150 đúng ngày đó; cần đọc/kiểm tra tiếp.

**Câu 3:** F3 và F4. Không có điều kiện khách nên min/max khách không được dùng để loại F4.

**Câu 4:** `2 × 1 GB × 25% = 0,5 GB` theo các giả định bỏ qua metadata và tối ưu bên trong. Không gọi đây là byte chắc chắn của mọi engine.

**Câu 5:** Không. 42 thực sự có trong F3, nên filter thành viên đơn cột không chứng minh vắng. Nó không tự chứa quan hệ đồng thời giữa ngày và khách.

**Câu 6:** Gộp các tệp có phạm vi khóa xa nhau làm biên rộng hơn; hoặc query phải đọc gần toàn bộ dữ liệu bất kể bố cục vì không có bộ lọc chọn lọc. Số tệp ít vẫn có thể giảm overhead metadata, nhưng đó là lợi ích khác với bỏ qua byte nhờ thống kê.

**Câu 7:** Snapshot/phạm vi dữ liệu và kết quả đúng; cấu hình engine/cột/bộ lọc/cache; kế hoạch và metric tệp/byte/thời gian; phiên bản mã và chi phí bảo trì. Chọn những bằng chứng giúp tách nguyên nhân thay vì chỉ lưu một con số thời gian.

## 14. Câu hỏi tự kiểm tra

- Min/max nói được gì và không nói được gì về tương quan nhiều cột?
- Vì sao false positive của một cấu trúc skipping có thể chấp nhận được nhưng bỏ nhầm dữ liệu thì không?
- Khi nào thời gian metadata chiếm lớn dù lượng byte đọc ít?
- Một bộ lọc được pushdown có luôn đồng nghĩa đọc ít byte không?
- Tại sao quy tắc cache phải gắn với snapshot và mức phục vụ?
- Những thay đổi nào có thể làm một phương án pruning hiệu quả hôm nay kém đi sau vài tháng?

Tối ưu lakehouse cần giảm cả công việc chọn dữ liệu và công việc đọc dữ liệu mà vẫn giữ bộ lọc đúng nghĩa. Khi metadata, bố cục và khả năng engine được kiểm chứng cùng nhau, Data Engineer có thể giải thích tệp nào bị loại, phần nào còn phải đọc và lợi ích thực tế đến từ đâu.