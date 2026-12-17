# Lựa chọn định dạng hàng, cột và mức nén

Một bảng có 100 cột nhưng truy vấn chỉ dùng 4 cột có nhu cầu đọc khác với một luồng liên tục cần nhận và xử lý trọn từng sự kiện. Cùng dữ liệu đó, định dạng và mức nén ảnh hưởng tới byte đọc, CPU, mức song song, schema và khả năng trao đổi giữa các engine.

Trong Data Engineering, lựa chọn định dạng là một phần của thiết kế lưu trữ cho data lake, kho dữ liệu và lakehouse. Nó cần phối hợp với cách thu thập, biến đổi theo lô hoặc thời gian thực, tổ chức tệp và phục vụ truy vấn. Spark, các engine SQL được dbt sử dụng, bộ điều phối và DataOps phải cùng hỗ trợ cách đọc/ghi đã chọn. Một định dạng hiệu quả không tự cung cấp giao dịch bảng, chất lượng dữ liệu hoặc ngữ nghĩa chỉ số.

## 1. Kết quả cần đạt sau bài học

Sau bài học, bạn có thể:

- Phân biệt bố cục theo hàng và theo cột ở cấp tệp dữ liệu.
- Giải thích column pruning, bỏ qua khối dữ liệu và tác động của thứ tự dữ liệu.
- Phân biệt encoding, codec nén, mức nén và đơn vị nén.
- Chọn định dạng theo kiểu đọc/ghi, schema và mức tương thích.
- Ước lượng byte cần đọc trong một mô hình có giả định rõ.
- Thiết kế phép thử để cân đối dung lượng, CPU, độ trễ và chi phí vận hành.

## 2. Bốn lớp quyết định không nên gộp làm một

| Lớp | Quyết định | Ví dụ câu hỏi |
|---|---|---|
| Biểu diễn logic | Kiểu và nghĩa trường dữ liệu | Tiền là thập phân hay chuỗi? Timestamp là instant hay giờ địa phương? |
| Định dạng tệp | Cách mã hóa bản ghi, cột và metadata trong tệp | Hàng hay cột? Reader đọc schema và thống kê thế nào? |
| Encoding và nén | Cách giảm kích thước dữ liệu theo đơn vị của định dạng | Dictionary, run-length, codec nào và cấu hình nào? |
| Quản lý bảng | Cách xác định tập tệp, snapshot và thay đổi | Công bố, cập nhật, xóa, schema evolution và nhiều bên ghi ra sao? |

Một tệp Parquet có thể lưu cột hiệu quả, nhưng một thư mục Parquet không tự có giao dịch nhiều tệp. Một định dạng bảng lakehouse có thể dùng tệp cột bên dưới, nhưng lớp bảng và tệp có trách nhiệm khác nhau.

Tương tự, một warehouse có thể tự quản lý định dạng vật lý bên trong. Người dùng lúc đó chọn cách nạp và tổ chức bảng qua những giao diện được hỗ trợ, thay vì tự quyết mọi codec tệp nội bộ.

## 3. Bố cục theo hàng

### 3.1. Ý tưởng

Dữ liệu của từng bản ghi được đặt gần nhau trong biểu diễn lưu trữ. Minh họa khái niệm:

```text
Hàng 1: order_id, customer_id, status, amount, created_at, ...
Hàng 2: order_id, customer_id, status, amount, created_at, ...
Hàng 3: order_id, customer_id, status, amount, created_at, ...
```

Khi xử lý cần phần lớn các trường của mỗi bản ghi, cách biểu diễn này có thể phù hợp. Nó cũng thường thuận tiện cho việc trao đổi các sự kiện hoặc bản ghi theo nhịp phát sinh.

### 3.2. Các định dạng thường gặp

- **CSV:** biểu diễn bảng bằng văn bản và quy tắc phân cách/quote; cần hợp đồng về encoding, null, kiểu, dấu thập phân và xuống dòng.
- **JSON/JSON Lines:** linh hoạt cho cấu trúc nguồn và trường lồng; cần phân biệt một tài liệu JSON lớn với các bản ghi JSON độc lập theo quy ước.
- **Avro:** một ví dụ định dạng nhị phân hướng bản ghi với schema; cách đóng gói, nén và tương thích còn phụ thuộc container cùng reader/writer.

Danh sách không có nghĩa chúng có cùng hiệu năng hoặc cùng semantics. CSV có thể chứa trường được quote gồm dấu xuống dòng, nên không mặc định một dòng vật lý luôn là một bản ghi. JSON có thể thiếu trường hoặc có kiểu không đồng nhất; linh hoạt không có nghĩa khỏi cần schema.

### 3.3. Khi đáng cân nhắc

- Tiếp nhận hoặc phát các bản ghi sự kiện hoàn chỉnh.
- Trao đổi dữ liệu với hệ thống yêu cầu một định dạng cụ thể.
- Cần giữ biểu diễn nguồn trong một lớp có quyền và thời hạn phù hợp.
- Các tác vụ đọc phần lớn trường của từng bản ghi.
- Khối lượng nhỏ, lợi ích của một định dạng phức tạp hơn chưa đáng kể.

Định dạng hướng hàng không tự cung cấp tra cứu theo khóa nhanh. Muốn tìm một khách hàng trong tệp lớn, vẫn có thể cần chỉ mục, tổ chức dữ liệu hoặc một hệ thống phục vụ khác.

## 4. Bố cục theo cột

### 4.1. Ý tưởng

Các giá trị cùng cột được tổ chức gần nhau theo những đơn vị của định dạng:

```text
Nhóm dữ liệu:
  order_id:    101, 102, 103, ...
  customer_id: C1,  C2,  C3,  ...
  status:      paid, paid, canceled, ...
  amount:      100, 200, 50, ...
```

Trong tệp thực, dữ liệu thường được chia thành những nhóm, khối hoặc trang; không nhất thiết toàn bộ một cột của cả tệp nằm trong một khối duy nhất.

**Parquet** và **ORC** là các ví dụ định dạng theo cột thường được dùng trong phân tích. Khả năng cụ thể về kiểu, encoding, thống kê và codec phải được kiểm tra theo phiên bản reader/writer trong dự án.

### 4.2. Column pruning

Nếu truy vấn chỉ dùng `status` và `amount`, reader phù hợp có thể bỏ đọc nhiều cột khác. Lợi ích lớn khi bảng rộng và truy vấn dùng ít cột, nhưng còn phụ thuộc định dạng, reader, dữ liệu lồng và việc bộ lọc cần cột nào.

Không chỉ đếm cột trong danh sách `SELECT`. Cột dùng cho `WHERE`, join, sort hoặc tính toán vẫn có thể cần đọc. Một UDF hoặc cách truy vấn không phù hợp cũng có thể làm engine không tận dụng được đầy đủ khả năng loại cột.

### 4.3. Encoding thuận lợi theo cột

Các giá trị cùng kiểu và có phân bố giống nhau có thể được biểu diễn hiệu quả:

- Dictionary thay giá trị lặp bằng mã khi có lợi.
- Run-length biểu diễn những đoạn lặp.
- Các cách biểu diễn chênh lệch hoặc bit phù hợp với dữ liệu nhất định.

Encoding khác codec nén tổng quát. Định dạng có thể áp dụng encoding rồi nén khối dữ liệu. Hiệu quả phụ thuộc cardinality, thứ tự, null, kiểu và phân bố; không phải mọi cột đều được lợi như nhau.

### 4.4. Giới hạn

Đọc và xây lại nhiều trường của mọi bản ghi có thể không có cùng lợi thế như truy vấn chọn ít cột. Các lượt ghi rất nhỏ có thể tạo nhiều tệp và metadata. Cập nhật một dòng không được suy là có thể sửa vài byte ngay trong tệp: nhiều hệ thống cần ghi lại phần dữ liệu hoặc dùng cơ chế bảng bổ sung.

Một định dạng cột cũng không tự phù hợp cho mọi độ trễ sự kiện. Có thể tiếp nhận vào một cơ chế khác rồi định kỳ tạo tệp cột có kích thước phù hợp cho phân tích.

## 5. Ba cơ chế giảm dữ liệu đọc cần được phân biệt

### 5.1. Loại phân vùng hoặc tệp

Bộ lọc ngày hoặc thuộc tính tổ chức dữ liệu có thể giúp engine chỉ chọn một phần phân vùng/tệp. Đây là cách giảm phạm vi trước hoặc trong lúc đọc dữ liệu.

Phân vùng quá chi tiết có thể gây nhiều tệp nhỏ; phân vùng không khớp truy vấn có thể ít lợi. Tên thư mục không tự làm engine nhận và sử dụng được thông tin phân vùng nếu catalog hoặc reader không được cấu hình phù hợp.

### 5.2. Loại cột

Column pruning chỉ đọc những cột cần thiết trong phần dữ liệu được chọn. Nó giải quyết chiều rộng, khác với giảm số hàng hoặc phân vùng.

### 5.3. Bỏ qua nhóm/khối nhờ metadata

Một định dạng có thể giữ thống kê như min/max trên một đơn vị dữ liệu. Nếu bộ lọc không thể khớp khoảng đó, reader có thể bỏ qua đơn vị tương ứng trong điều kiện được hỗ trợ.

Ví dụ, một nhóm có `order_date` chỉ từ 01/05 đến 03/05 không thể chứa ngày 20/05. Nhưng nếu mỗi nhóm có ngày trải rộng cả tháng, min/max có thể không bỏ được nhiều dù kết quả lọc cuối cùng ít.

Vì vậy **tỷ lệ dòng thỏa điều kiện** không tự bằng **tỷ lệ byte có thể bỏ đọc**. Dữ liệu phân bố và thứ tự tổ chức ảnh hưởng mạnh. Bloom filter hoặc cơ chế thống kê khác cũng có thể hỗ trợ trong một số hệ thống, nhưng phải kiểm tra đã được ghi và reader có dùng không.

### 5.4. Các cơ chế kết hợp nhưng không được tính hai lần

Một ước lượng có thể lần lượt xét phần phân vùng cần đọc, cột cần đọc, tỷ lệ nén và phần khối còn lại. Cần tránh nhân hai lần các hệ số đã bao gồm cùng một lợi ích.

Không có bảo đảm một truy vấn chọn 1% dòng sẽ đọc đúng 1% dữ liệu. Kết quả còn gồm metadata, đọc tối thiểu, cache, lọc không được đẩy xuống và công việc của engine.

## 6. Nén: giảm byte nhưng cần CPU và khả năng truy cập

### 6.1. Codec và mức nén

Codec là thuật toán/định dạng nén được reader và writer hiểu. Mức nén là một tham số mà một số codec cung cấp để cân đối công sức nén với kích thước đầu ra.

Các tên như gzip, Snappy, LZ4 hoặc Zstandard thường xuất hiện trong hệ sinh thái dữ liệu. Không phải mọi định dạng, engine hay phiên bản đều hỗ trợ mọi codec và mức cấu hình. Cần xác minh cặp đọc/ghi thực tế, kể cả công cụ downstream.

Những codec hoặc cấu hình ưu tiên tốc độ có thể phù hợp khi CPU quan trọng; cấu hình nén mạnh hơn có thể phù hợp khi lưu trữ hoặc truyền chiếm chi phí lớn. Nhưng thứ tự hiệu quả không cố định cho mọi dữ liệu. Hãy đo tỷ lệ nén, thời gian nén, thời gian giải nén và toàn thời gian truy vấn.

### 6.2. Quy ước tỷ lệ phải rõ

Trong bài, dùng **hệ số kích thước sau nén**:

```text
c = byte sau nén / byte trước nén
```

`c = 0,4` nghĩa là sau nén còn 40% kích thước trước nén. Nếu nói “nén 2,5 lần”, cần xác nhận đó có phải `1 / 0,4` hay một quy ước khác.

Không so tỷ lệ của dữ liệu logic với tỷ lệ của tệp đã có encoding mà không nói rõ ranh giới. Metadata và thông tin cấu trúc cũng làm kích thước tệp khác tổng kích thước các giá trị.

### 6.3. Đơn vị nén ảnh hưởng song song và đọc chọn lọc

Một luồng gzip thông thường không mặc nhiên cho phép các worker bắt đầu giải nén độc lập tại mọi vị trí byte. Một container hoặc định dạng có thể chia thành các đơn vị nén độc lập để hỗ trợ truy cập và song song theo cách riêng.

Do đó cần phân biệt nén bên trong block/page của định dạng với bọc toàn bộ tệp bằng một lớp nén ngoài. Tệp cột vốn có metadata và khả năng đọc chọn lọc có thể mất một phần lợi ích hoặc cần cách đọc khác khi bị bọc bởi một luồng nén ngoài mà reader không hỗ trợ truy cập phù hợp.

Đừng chỉ đổi phần mở rộng tệp hoặc thêm gzip bên ngoài rồi giả định mọi engine vẫn đọc và tối ưu như trước.

### 6.4. Dữ liệu khó nén và chi phí làm mới

Dữ liệu đã nén, dữ liệu mã hóa hoặc giá trị gần ngẫu nhiên có thể ít giảm kích thước hơn những cột lặp. Một mức nén cao tốn thêm CPU mà chỉ giảm rất ít byte có thể không phù hợp với pipeline cần cập nhật nhanh.

Với dữ liệu thường xuyên được viết lại, tính cả công sức nén lặp, bảo trì, gộp tệp và tái xử lý. Với dữ liệu ít đọc nhưng giữ lâu, ưu tiên có thể khác. Quyền và lưu giữ vẫn quyết định có được giữ dữ liệu đó hay không.

## 7. Schema và tính tương thích không được bỏ qua

### 7.1. Kiểu dữ liệu phải giữ nghĩa

| Trường | Rủi ro cần kiểm tra |
|---|---|
| Mã định danh | Mất số 0 đầu hoặc vượt độ chính xác nếu chuyển thành số |
| Tiền | Đổi thập phân thành số thực và sai làm tròn |
| Timestamp | Mất múi giờ, khác đơn vị hoặc độ chính xác |
| Null | Bị đồng nhất với chuỗi rỗng, 0 hoặc giá trị mặc định |
| Số lớn | Tràn kiểu hoặc bị làm tròn qua công cụ trung gian |
| Dữ liệu lồng | Trường thiếu, mảng rỗng và null được hiểu khác nhau |

Một tệp nhỏ hơn nhưng thay đổi giá trị không phải tối ưu hợp lệ. Cần đối chiếu dữ liệu sau vòng ghi/đọc bằng khóa và giá trị có ý nghĩa.

### 7.2. Schema evolution cần nhiều lớp hỗ trợ

Định dạng tệp có schema không tự bảo đảm mọi thay đổi đều tương thích với mọi reader. Thêm cột, đổi kiểu, đổi tên hoặc thay cấu trúc lồng có thể cần cơ chế của lớp bảng, catalog và quy trình triển khai.

Các tệp cùng thư mục có schema khác nhau cũng cần chính sách hợp nhất hoặc chặn. Tự suy schema từ một mẫu có thể bỏ trường chỉ xuất hiện ở dữ liệu khác.

### 7.3. Nhu cầu lưu biểu diễn nguồn

Có thể cần giữ dữ liệu nguồn và một lớp cột chuẩn hóa để phục vụ hai mục tiêu khác nhau: truy vết/replay và phân tích. Không bắt buộc giữ cả hai cho mọi tập dữ liệu; cân đối quyền, chi phí và khả năng tái tạo.

Nếu bỏ biểu diễn nguồn sau chuẩn hóa, cần biết đã giữ đủ nội dung và metadata để đáp ứng nhu cầu điều tra. Nếu giữ nguồn, không tự coi đó là được lưu mọi trường mãi mãi.

## 8. Ví dụ định lượng về byte đọc

### 8.1. Dữ kiện mô hình

Một bảng có:

- **100.000.000 bản ghi**.
- Kích thước logic trung bình **250 byte/bản ghi**.
- **20 cột**, giả sử mỗi cột chiếm phần kích thước logic bằng nhau chỉ để tính minh họa.
- Truy vấn cần **4 cột**, đã bao gồm các cột dùng để lọc và tính toán.
- Phương án hàng có hệ số sau nén **0,5**, phải đọc toàn bộ các block chứa bản ghi trong phạm vi đang xét.
- Phương án cột có hệ số sau nén **0,4** trên phần cột được đọc.
- Ở một kịch bản bổ sung, thống kê và tổ chức dữ liệu cho phép bỏ qua 90% các nhóm dữ liệu còn lại; chỉ đọc 10% phần cột đã chọn.
- Bỏ qua metadata, làm tròn khối, cache và mọi công việc khác để tính byte mô hình.

Dùng hệ thập phân: `1 GB = 1.000.000.000 byte`.

### 8.2. Tính toán

```text
Kích thước logic = 100.000.000 × 250
                 = 25.000.000.000 byte = 25 GB

Phương án hàng = 25 × 0,5 = 12,5 GB

Phần cột cần dùng trước nén = 25 × 4/20 = 5 GB
Phương án cột sau nén = 5 × 0,4 = 2 GB

Nếu chỉ cần đọc 10% nhóm còn lại:
Byte cột đọc theo mô hình = 2 × 0,1 = 0,2 GB
```

Từ 12,5 GB xuống 2 GB là kết hợp khác biệt về cột đọc và hệ số nén trong giả định. Xuống 0,2 GB có thêm lợi ích bỏ qua nhóm. Không được gán toàn bộ mức giảm cho codec.

### 8.3. Những điều chưa thể suy ra

- Không thể khẳng định truy vấn nhanh hơn đúng 62,5 lần vì thời gian không chỉ phụ thuộc byte.
- Không thể lấy 4/20 cho mọi bảng: các cột thực có kích thước và phân bố khác nhau.
- Không thể suy 90% nhóm được bỏ chỉ vì bộ lọc trả 10% dòng.
- Không thể gọi các số trên là giá thực tế của một dịch vụ.
- Không thể kết luận định dạng cột luôn tối ưu khi workload cần đọc trọn mọi trường hoặc ghi rất nhỏ liên tục.

Cần đo trên dữ liệu và reader/writer đại diện trước khi chọn cấu hình.

## 9. Quy trình lựa chọn theo workload

### Bước 1: Xác định cách dữ liệu được ghi

Ghi liên tục từng sự kiện, theo vi lô hay theo lô lớn? Có cập nhật, xóa hoặc tính lại không? Có thể gom bao lâu mà vẫn đạt độ trễ?

Những câu hỏi này ảnh hưởng số tệp, overhead và cách công bố. Một lựa chọn tốt cho lưu trữ phân tích có thể không phải giao diện tiếp nhận sự kiện trực tiếp.

### Bước 2: Xác định cách dữ liệu được đọc

Các truy vấn đọc phần lớn cột hay một phần nhỏ? Bộ lọc theo gì? Có nhiều người dùng đồng thời không? Cần đọc theo khóa, scan phân tích hay replay tuần tự?

Chọn tập truy vấn đại diện, bao gồm những truy vấn lớn có ảnh hưởng đến mức phục vụ. Không chỉ thử một câu đếm nhanh dễ tối ưu đặc biệt.

### Bước 3: Kiểm tra hệ sinh thái

Reader/writer, catalog, định dạng bảng, công cụ BI, kết nối và công việc nạp bù có hỗ trợ kiểu cùng codec không? Có thay đổi độ chính xác hoặc schema qua kết nối không?

Chọn một cấu hình ít thành phần hiểu được có thể tạo chi phí chuyển đổi hoặc bản sao không mong muốn.

### Bước 4: Thử một số phương án có cơ sở

Giữ cùng dữ liệu logic và các biến quan trọng. Có thể thay một yếu tố mỗi lần như codec hoặc mức nén, đồng thời ghi kích thước tệp, nhóm dữ liệu, thứ tự và số tác vụ.

Khi cần so một thiết kế đầy đủ khác, ghi rõ nhiều yếu tố đã đổi. Không quy toàn bộ cải thiện cho một codec nếu đã đồng thời chuyển từ một triệu tệp nhỏ sang vài nghìn tệp và sắp lại dữ liệu.

### Bước 5: Đánh giá tổng chi phí

Đo dung lượng, CPU ghi/đọc, thời gian đầu cuối, byte qua mạng, số request, số tệp và bảo trì. Xem thêm khả năng phục hồi, schema, quyền và công sức vận hành.

Chọn mức đáp ứng nhu cầu, không mặc định mức nén cao nhất là mục tiêu. Giữ một hồ sơ quyết định và điều kiện cần đánh giá lại khi workload thay đổi.

## 10. Vai trò trong pipeline theo lô và thời gian thực

### 10.1. Tách tiếp nhận và phân tích khi có lý do

Một luồng có thể nhận sự kiện ở định dạng phù hợp nguồn hoặc nền truyền, rồi tạo các tệp cột cho lớp phân tích. Các lớp cần định danh sự kiện, tiến độ, schema và cơ chế chống trùng nhất quán.

Không nên chuyển mọi bản ghi thành một tệp cột riêng. Nhiều tệp rất nhỏ có thể làm tăng chi phí lập kế hoạch và quản lý hơn phần dữ liệu thực. Cần cơ chế gom và bảo trì phù hợp độ trễ.

### 10.2. dbt, Spark và kết nối

Spark có thể đọc/ghi những định dạng và codec được môi trường hỗ trợ; cấu hình writer ảnh hưởng đến đầu ra. dbt thường quản lý phép biến đổi qua engine; quyền chọn định dạng vật lý có thể thuộc adapter, bảng hoặc nền tảng, không nằm hoàn toàn trong SQL mô hình.

Phải kiểm tra cấu hình thực sự được áp dụng. Tên tham số tồn tại không tự chứng minh tệp đã được ghi đúng codec hoặc reader dùng được tính năng pruning dự kiến.

### 10.3. DataOps và thay đổi cấu hình

Phiên bản hóa schema, cấu hình định dạng, codec, mức nén và các quy tắc liên quan. Trước khi đổi, thử vòng ghi/đọc với các trường hợp tiền, timestamp, null, số lớn và dữ liệu lồng.

Dùng metadata để xác định tệp hoặc snapshot nào được ghi bằng cấu hình nào. Lineage giúp nhận diện downstream chịu ảnh hưởng nếu cần chuyển đổi hoặc tính lại.

## 11. Những lỗi lựa chọn thường gặp

| Lỗi | Vì sao không đủ | Cách cải thiện |
|---|---|---|
| Chọn tệp nhỏ nhất | Có thể tốn CPU và tăng độ trễ | Đo toàn workload và chi phí |
| Chọn cột vì nghe “phân tích luôn nhanh” | Truy vấn hoặc ghi có thể không phù hợp | Xác định mẫu đọc/ghi trước |
| Dùng CSV mà không có hợp đồng | Parse, null và kiểu có thể khác nhau | Ghi schema, encoding và quy tắc dữ liệu |
| Bọc mọi tệp bằng nén ngoài | Có thể ảnh hưởng truy cập chọn lọc và song song | Dùng nén trong định dạng được reader hỗ trợ khi phù hợp |
| So dữ liệu nén với dữ liệu không cùng nghĩa | Có thể đã mất cột hoặc đổi kiểu | Đối chiếu đầu vào/đầu ra logic |
| Coi tệp là bảng có giao dịch | Thiếu quản lý tập tệp và commit | Thêm cơ chế bảng/công bố phù hợp |
| Dùng tỷ lệ lọc làm tỷ lệ đọc | Dữ liệu có thể phân tán trong mọi nhóm | Kiểm tra thống kê và hồ sơ thực thi |

Không phải mọi vấn đề cần đổi định dạng. Một bộ lọc thiếu, join phình dữ liệu hoặc logic tính lại dư thừa có thể chiếm phần lớn chi phí. Sửa đúng nguyên nhân trước khi chuyển toàn bộ dữ liệu.

## 12. Bài tập thực hành

### 12.1. Đề bài

Dùng đúng mô hình ở phần 8. Hai biến thể độc lập:

**A.** Truy vấn mới cần 12 trong 20 cột, kích thước cột vẫn bằng nhau theo giả định; hệ số nén cột 0,4. Không có bỏ qua nhóm.

**B.** Truy vấn vẫn dùng 4 cột. Bộ lọc trả 10% dòng nhưng mỗi nhóm dữ liệu đều có thể chứa dòng phù hợp, nên giả sử không bỏ được nhóm nào.

Trả lời:

1. Tính byte đọc theo mô hình cho A và B.
2. Vì sao B không được tự tính là 0,2 GB chỉ vì kết quả có 10% dòng?
3. Nếu một codec khác giảm hệ số nén từ 0,4 xuống 0,3, dữ kiện đó đã đủ để chọn chưa? Cần đo thêm gì?
4. Nêu ít nhất ba kiểm tra để bảo đảm đổi định dạng không làm sai dữ liệu.
5. Nêu một workload có thể cân nhắc biểu diễn hướng hàng và một workload phù hợp thử định dạng cột.

### 12.2. Phần tự đối chiếu

**Câu 1:**

```text
A: 25 GB × 12/20 × 0,4 = 6 GB
B: 25 GB ×  4/20 × 0,4 = 2 GB
```

Ở B không có hệ số 0,1 vì đề nói không loại được nhóm.

**Câu 2:** Dòng phù hợp có thể phân bố trong mọi nhóm. Reader phải đọc những đơn vị chứa dữ liệu và áp bộ lọc; ít dòng đầu ra không tự đồng nghĩa ít byte đầu vào. Cần bằng chứng từ thống kê và số đo thực thi.

**Câu 3:** Chưa đủ. Codec mới có thể cần thêm CPU ghi, giải nén, ảnh hưởng độ trễ hoặc chưa được một công cụ đọc hỗ trợ. Cần đo toàn thời gian, tài nguyên, số tệp, mức song song, tương thích và chi phí trên tải đại diện. Hệ số nhỏ hơn chỉ chứng minh phần kích thước trong phạm vi đo đó tốt hơn.

**Câu 4:** Kiểm tra khóa và số dòng, đối chiếu tiền/độ chính xác, timestamp/múi giờ, null, mã có số 0 đầu, số lớn và cấu trúc lồng. Cũng kiểm tra schema được mọi reader cần thiết hiểu đúng. Chỉ so tổng byte không chứng minh dữ liệu tương đương.

**Câu 5:** Một luồng nhận trọn bản ghi sự kiện hoặc trao đổi theo giao diện nguồn có thể cân nhắc định dạng hướng hàng. Một bảng lịch sử rộng, thường tổng hợp ít cột với bộ lọc phù hợp, là ứng viên thử định dạng cột. Không đủ dữ kiện để chọn sản phẩm hoặc cấu hình cụ thể chỉ từ mô tả ngắn.

## 13. Câu hỏi tự kiểm tra

- Vì sao số cột được chọn chưa đủ để ước lượng byte nếu độ rộng cột khác nhau?
- Encoding và codec nén hỗ trợ nhau như thế nào nhưng không phải cùng một khái niệm?
- Một file cột có thống kê tốt có thể vẫn bị đọc gần hết trong những điều kiện nào?
- Tại sao một luồng nén ngoài có thể ảnh hưởng đọc phạm vi dù định dạng bên trong hỗ trợ?
- Khi đổi codec hoặc mức nén, cần giữ những biến nào để phép so sánh có ý nghĩa?
- Vì sao lớp bảng, catalog và quy trình công bố vẫn cần thiết sau khi chọn được định dạng tệp?

Lựa chọn định dạng và nén có cơ sở bắt đầu từ kiểu dữ liệu cùng cách đọc/ghi thực tế. Khi tách rõ lợi ích của cột, pruning, encoding và codec, Data Engineer có thể đo đúng phần cải thiện, giữ tính tương thích và chọn cấu hình đáp ứng mức phục vụ với chi phí phù hợp.