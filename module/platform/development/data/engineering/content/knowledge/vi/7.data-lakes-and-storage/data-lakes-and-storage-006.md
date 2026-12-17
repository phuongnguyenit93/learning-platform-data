# Thiết kế partition theo đặc điểm truy vấn và phân bố dữ liệu

Partition giúp bộ máy bỏ qua những phần dữ liệu không cần đọc khi điều kiện truy vấn và metadata cho phép. Nhưng chia nhỏ hơn không luôn tốt hơn: quá nhiều nhóm nhỏ có thể tạo nhiều tệp, tăng công việc lập kế hoạch và làm chi phí ghi, cập nhật hoặc bảo trì cao hơn.

Một thiết kế partition phù hợp phải cân bằng **phạm vi đọc, phân bố dữ liệu, nhịp ghi và khả năng vận hành**. Khóa có số giá trị ít chưa chắc tốt; khóa thường xuất hiện trong truy vấn cũng chưa chắc đáng dùng nếu tạo hàng triệu phần quá nhỏ.

Trong chương data lake và lưu trữ của mô-đun kỹ thuật dữ liệu, bài này giúp bạn:

- Chọn partition từ workload thay vì một mẫu thư mục cố định.
- Phân biệt partition lưu trữ, tệp và partition thực thi.
- Ước lượng lợi ích pruning cùng tác động của cardinality và skew.
- Đánh giá ngày nghiệp vụ, ngày tiếp nhận và thuộc tính dễ thay đổi.
- Hiểu vai trò của bucket, sắp xếp và metadata bảng khi được hỗ trợ.
- Thiết kế đo kiểm, cập nhật, compaction và chuyển đổi partition.

Các số liệu trong bài là giả định học tập, không phải kết quả benchmark hoặc khuyến nghị kích thước chung cho mọi nền tảng.

## 1. Partition giải quyết bài toán nào?

Một partition lưu trữ nhóm dữ liệu theo giá trị hoặc phép biến đổi đã xác định. Ví dụ:

```text
order_business_date=2026-11-20/
order_business_date=2026-11-21/
```

Nếu truy vấn chỉ cần 20/11 và bộ máy nhận diện được điều kiện, nó có thể không đọc phần 21/11. Đây là partition pruning ở mức phù hợp của nền tảng.

Không nên đồng nhất ba khái niệm:

| Khái niệm | Ý nghĩa |
| --- | --- |
| Partition lưu trữ hoặc partition của bảng | Nhóm dữ liệu được quản lý theo một quy tắc phân vùng |
| Tệp dữ liệu | Đơn vị lưu các bản ghi; một partition có thể có nhiều tệp |
| Partition thực thi | Phần dữ liệu được một bộ máy dùng để chia công việc cho các task |

Một ngày có thể chứa hàng trăm tệp và được đọc bằng nhiều task. Ngược lại, tăng số task không tự thay đổi quy tắc phân vùng của bảng.

Partition cũng không thay thế mọi cơ chế chọn lọc. Metadata tệp, thống kê khối, sắp xếp, clustering hoặc index có thể hỗ trợ bỏ qua dữ liệu theo khả năng bộ máy.

## 2. Bắt đầu bằng hồ sơ workload

Trước khi chọn khóa, hãy thu thập một tập truy vấn đại diện cùng những tác vụ ghi và bảo trì.

| Thông tin | Điều cần ghi |
| --- | --- |
| Điều kiện lọc | Trường, toán tử, khoảng thời gian và tổ hợp thường dùng |
| Tần suất | Truy vấn chạy bao nhiêu lần, vào những khung giờ nào? |
| Mức quan trọng | Sản phẩm nào phải đạt độ trễ hoặc hạn hoàn tất? |
| Phạm vi dữ liệu | Một ngày, nhiều tháng, theo một khóa hay toàn lịch sử? |
| Đồng thời | Bao nhiêu công việc có thể cùng dùng tài nguyên? |
| Ghi mới | Khối lượng, nhịp batch hoặc luồng, số writer |
| Cập nhật | Sửa, xóa, đến muộn, đổi khóa phân vùng |
| Tái xử lý | Phạm vi backfill và cửa sổ cần hoàn tất |
| Vòng đời | Mốc dùng để giữ hoặc dọn dữ liệu |

Không chọn theo một truy vấn nhanh nhất rồi bỏ qua các công việc còn lại. Một phương án giúp một truy vấn hiếm chạy có thể làm hàng nghìn lần ghi trở nên khó vận hành.

### 2.1. Các nhóm truy vấn minh họa

Với dataset đơn hàng, có thể có:

- Q1: tổng hợp bảy ngày gần nhất, toàn bộ vùng.
- Q2: phân tích một hoặc vài ngày trong một vùng.
- Q3: tra cứu một mã đơn nhưng không biết ngày.
- Q4: tái tính cả tháng khi sửa quy tắc.

Partition theo ngày hỗ trợ phạm vi Q1 và Q2 nhưng không tự giải quyết Q3. Tách theo ngày-vùng có thể giảm phần cần đọc cho Q2, nhưng chưa chắc giúp Q1 hoặc Q4. Cần xác định mức ưu tiên cùng lợi ích thực tế.

## 3. Đo phân bố, không chỉ đếm số giá trị

Cardinality là số giá trị khác nhau của một trường trong phạm vi được xét. Skew là sự phân bố không đều của dữ liệu hoặc công việc giữa các nhóm.

Một trường vùng chỉ có năm giá trị nhưng một vùng có thể chiếm 80% dữ liệu. Chia theo vùng không có nghĩa mỗi phần bằng một phần năm tổng số byte.

Những thống kê cần xem:

- Số giá trị khác nhau trong mỗi khoảng thời gian.
- Số tổ hợp thực sự hiện diện của nhiều trường.
- Số dòng và byte của nhóm lớn nhất, nhỏ nhất, cùng phân bố giữa chúng.
- Tỷ lệ giá trị thiếu hoặc một mã mặc định quá phổ biến.
- Tốc độ tăng và thay đổi theo ngày, mùa hoặc nguồn.
- Kích thước và số tệp hiện có trong mỗi nhóm.

### 3.1. SQL kiểm tra phân bố dòng

```sql
SELECT
    order_business_date,
    region_code,
    COUNT(*) AS row_count,
    COUNT(DISTINCT store_key) AS distinct_store_count
FROM order_detail_sample
GROUP BY order_business_date, region_code;
```

Cần mẫu đại diện hoặc dữ liệu thực phù hợp. Số dòng chưa phản ánh đầy đủ byte vì độ rộng, nén và cấu trúc bản ghi có thể khác nhau giữa nhóm. Khi quyết định tài nguyên đọc và tệp, cần thêm metadata kích thước vật lý.

Không nên lấy một ngày ít tải làm đại diện duy nhất cho ngày cao điểm, hoặc lấy trung bình toàn tháng che mất những nhóm lớn bất thường.

## 4. Những kiểu khóa và phép biến đổi thường xem xét

| Kiểu | Ví dụ | Phù hợp khi | Điều cần cân nhắc |
| --- | --- | --- | --- |
| Giá trị trực tiếp | `region_code` | Nhóm có ích cho truy vấn và có kích thước phù hợp | Nhóm có thể lệch, NULL hoặc đổi theo thời gian |
| Khoảng thời gian | Ngày hoặc tháng từ thời điểm sự kiện | Truy vấn có giới hạn thời gian rõ | Độ mịn, múi giờ, cập nhật muộn |
| Bucket theo khóa | Một số nhóm cố định từ khóa | Cần nhóm khóa có cardinality cao khi nền tảng hỗ trợ | Không giữ thứ tự khóa; phải hiểu khả năng pruning và tương thích |
| Cắt bớt hoặc nhóm phạm vi | Một tiền tố hoặc phạm vi được quản lý | Phù hợp kiểu lọc và phân bố cụ thể | Phải tránh nhóm không đều hoặc quy tắc làm mất ý nghĩa |
| Nhiều chiều | Ngày-vùng | Truy vấn dùng tổ hợp và mỗi phần vẫn đủ dữ liệu | Số tổ hợp tăng, tệp nhỏ và chi phí quản lý |

Những phép biến đổi cụ thể phụ thuộc định dạng bảng và bộ máy. Không tự suy rằng bucket trong hai công nghệ có cùng thuật toán hoặc hỗ trợ cùng tối ưu nối.

Một điều kiện bằng khóa có thể giúp chọn bucket nếu bộ máy biết quan hệ biến đổi. Điều kiện khoảng trên khóa không được hỗ trợ tương tự chỉ vì đã dùng hash bucket.

## 5. Chọn độ mịn thời gian

Không phải mọi dataset đều nên theo ngày hoặc theo giờ. Cần xem khối lượng và cách sử dụng.

| Chọn quá thô | Chọn quá mịn |
| --- | --- |
| Một truy vấn ngắn có thể phải đọc nhiều dữ liệu cùng nhóm | Có thể tạo nhiều phần nhỏ và metadata |
| Sửa một phạm vi nhỏ có thể tác động lượng lớn dữ liệu tùy cơ chế ghi | Mỗi nhịp ghi có thể sinh nhiều tệp nhỏ |
| Công việc giữa các nhóm có thể không đều | Khó điều phối, khám phá và bảo trì hơn |

Nếu dữ liệu ít mỗi ngày nhưng truy vấn thường xem tháng, partition tháng có thể là ứng viên. Nếu dữ liệu rất lớn và truy vấn hay xem vài giờ, độ mịn hơn có thể đáng thử nghiệm. Cần dùng số liệu thay vì một ngưỡng ngày hoặc dung lượng được xem là chuẩn chung.

### 5.1. Ngày nào được chọn?

- Raw có thể cần ngày tiếp nhận để truy vết và đọc lại phạm vi đã nhận.
- Mô hình phân tích có thể cần ngày nghiệp vụ để phục vụ câu hỏi.
- Snapshot cần mốc mà trạng thái đại diện.
- Lịch sử hiệu lực cần quy tắc thời gian riêng khi cập nhật về quá khứ.

Ngày chạy pipeline không tự là ngày của dữ liệu. Một batch nhận hôm nay có thể tác động nhiều phân vùng nghiệp vụ trước đó.

## 6. Ví dụ định lượng: ngày, ngày-vùng và ngày-cửa hàng

Giả sử dataset có:

- 30 ngày dữ liệu với tổng 900 GiB vật lý sau nén.
- Mỗi ngày đúng 30 GiB trong phạm vi giả định.
- Năm vùng đều có dữ liệu mỗi ngày.
- 10.000 cửa hàng có dữ liệu mỗi ngày trong giả định so sánh theo cửa hàng.
- Q1 đọc bảy ngày toàn bộ vùng; Q2 đọc bảy ngày của một vùng.

Để cô lập hiệu quả partition, phép tính dưới đây giả định bộ máy bỏ được partition không cần, còn bên trong những partition được chọn chưa có mức bỏ qua tệp hoặc cột bổ sung. Nó không phải dự báo byte tính phí hay thời gian thực tế.

### 6.1. Phương án A: theo ngày

Số partition logic là 30. Q1 chọn bảy ngày:

```text
7 × 30 = 210 GiB
```

Q2 cũng có thể phải xét 210 GiB của bảy ngày nếu vùng chưa giúp bỏ dữ liệu bên trong nhóm. Bộ máy vẫn lọc vùng để tạo kết quả đúng, nhưng phần đọc không được giảm bởi partition vùng trong mô hình giả định này.

### 6.2. Phương án B: theo ngày-vùng khi phân bố đều

Có `30 × 5 = 150` partition logic nếu mọi tổ hợp hiện diện. Nếu mỗi vùng thực sự có 20% dữ liệu:

```text
Mỗi ngày-vùng = 30 / 5 = 6 GiB
Q2 cho một vùng trong bảy ngày = 7 × 6 = 42 GiB
```

Q1 vẫn chọn toàn bộ vùng của bảy ngày, tổng 210 GiB. Lợi ích là chọn lọc cho Q2, không phải giảm dữ liệu cần thiết của mọi truy vấn.

### 6.3. Phương án B khi phân bố lệch

Giả sử vùng A chiếm 80%, bốn vùng còn lại mỗi vùng 5%:

| Nhóm | Dữ liệu mỗi ngày | Q2 bảy ngày |
| --- | ---: | ---: |
| A | 24 GiB | 168 GiB |
| Mỗi vùng nhỏ | 1,5 GiB | 10,5 GiB |

Nếu lấy 42 GiB làm dự báo cho mọi vùng, đã đánh giá thấp phạm vi đọc của A bốn lần và đánh giá cao vùng nhỏ bốn lần. Cần dùng phân bố của những truy vấn thực sự quan trọng.

Một partition A lớn vẫn có thể có nhiều tệp và nhiều task đọc. Nó không tự bắt buộc toàn bộ 24 GiB chạy trên một task. Tuy vậy, cách writer và bộ máy tổ chức thực thi có thể tạo điểm nghẽn cần quan sát.

### 6.4. Phương án C: theo ngày-cửa hàng

Theo giả định mọi tổ hợp hiện diện:

```text
30 × 10.000 = 300.000 partition logic
```

Nếu chia đều để ước lượng trung bình:

```text
30 GiB × 1.024 / 10.000 = 3,072 MiB mỗi ngày-cửa hàng
```

Trung bình phần dữ liệu rất nhỏ. Nếu mỗi phần đều cần tệp riêng, số tệp cùng công việc quản lý có thể lớn. Phân bố thực tế còn có cửa hàng rất ít hoặc rất nhiều dữ liệu.

Phương án có thể giảm phạm vi cho truy vấn chính xác cửa hàng-ngày, nhưng phải chứng minh lợi ích đó vượt chi phí ghi, lập kế hoạch và bảo trì. Không được chọn chỉ vì `store_key` xuất hiện trong bộ lọc.

## 7. Dùng số tổ hợp thực, không chỉ tích cardinality

Tích các số giá trị cho biết một không gian tổ hợp, không luôn là số partition đã có. Nếu một cửa hàng chỉ thuộc một vùng tại một mốc, ngày-vùng-cửa hàng không tạo đủ mọi tổ hợp vùng-cửa hàng.

Ngược lại, một thuộc tính thay đổi có thể khiến cùng thực thể xuất hiện ở nhiều nhóm theo thời gian. Cần kiểm tra quy tắc hiệu lực để hiểu dữ liệu.

Một đánh giá tốt ghi:

- Số tổ hợp có thể có theo mô hình.
- Số tổ hợp thực sự có dữ liệu.
- Số nhóm mới được tạo theo ngày.
- Số tệp cùng kích thước mỗi nhóm.
- Tốc độ tăng metadata và chi phí lập kế hoạch.

Không chỉ đếm thư mục đang nhìn thấy bằng một công cụ; với bảng được quản lý, metadata của bảng mới là nguồn cần dùng theo cơ chế tương ứng.

## 8. Cardinality cao: cân nhắc những cơ chế khác

Nếu người dùng tra cứu `order_id` nhưng không biết ngày, partition theo ngày không tự giúp chọn ngày. Tạo một partition cho từng đơn thường tạo quá nhiều phần rất nhỏ.

Có thể xem xét theo khả năng nền tảng:

- Bucket số nhóm cố định theo khóa.
- Sắp xếp hoặc clustering để thống kê tệp có thể bỏ qua tốt hơn.
- Index hoặc cấu trúc phục vụ chuyên biệt.
- Bảng tra cứu nhẹ giúp xác định phạm vi.
- Một sản phẩm phục vụ riêng nếu tải tra cứu khác rõ rệt với tải phân tích.

### 8.1. Ví dụ bucket có giới hạn

Nếu dữ liệu 900 GiB được chia đều lý tưởng vào 32 bucket mà không xét thêm ngày, một truy vấn khóa có thể chọn khoảng:

```text
900 / 32 = 28,125 GiB
```

Đây vẫn là một phạm vi đáng kể, không phải một lần tìm đúng một dòng. Lợi ích thực tế phụ thuộc bộ máy nhận biết phép biến đổi, phân bố hash và các cơ chế bỏ qua bổ sung.

Nếu kết hợp ngày và 32 bucket trong 30 ngày, không gian giả định là `30 × 32 = 960` nhóm. Không nên tăng số bucket tùy ý: phải xét kích thước mỗi nhóm, nhịp ghi và cách thay đổi cấu hình.

### 8.2. Khác biệt với partition theo giá trị khóa

Bucket gom nhiều giá trị vào số nhóm giới hạn, không tạo một nhóm cho mỗi ID. Nó không giữ thứ tự tự nhiên của ID và không tự bảo đảm loại bỏ shuffle cho mọi phép nối.

Những tối ưu về nối cần bộ máy hiểu và hỗ trợ những đặc điểm phân phối tương ứng. Không chỉ dùng cùng con số bucket rồi coi hai bảng đã tương thích hoàn toàn.

## 9. Partition và cách sắp xếp có thể bổ sung nhau

Partition chọn những nhóm lớn cần xét. Sắp xếp hoặc clustering có thể giúp tổ chức dữ liệu bên trong, khi metadata và bộ máy tận dụng được.

Ví dụ một ứng viên là:

```text
Partition: ngày nghiệp vụ
Tổ chức bên trong: theo cửa hàng hoặc khóa thường được lọc
```

Nó có thể tránh tạo một thư mục cho mỗi cửa hàng-ngày, nhưng không phải lúc nào cũng cho cùng mức chọn lọc như partition trực tiếp. Cần xem tệp được viết ra, thống kê và execution plan thực tế.

Không thêm nhiều cơ chế vì chúng có tên “tối ưu”. Mỗi cơ chế có chi phí ghi hoặc bảo trì; mục tiêu là đáp ứng workload tổng thể với mức phức tạp phù hợp.

## 10. Partition lưu trữ khác repartition khi thực thi

Trong Spark, thao tác phân phối DataFrame cho task và cấu hình ghi theo cột là những quyết định liên quan nhưng khác nhau. Tài liệu Spark mô tả các cơ chế điều chỉnh phân phối và số đầu ra tại [Performance Tuning](https://spark.apache.org/docs/latest/sql-performance-tuning.html).

Cần phân biệt:

- Dữ liệu được chuyển giữa các task như thế nào.
- Có bao nhiêu task ghi.
- Mỗi task có thể ghi vào những partition lưu trữ nào.
- Writer giới hạn hoặc mục tiêu kích thước tệp ra sao.
- Có cơ chế điều chỉnh hoặc tối ưu lúc thực thi không.

Một partition lưu trữ có thể chứa nhiều tệp do nhiều task hoặc nhiều nhịp ghi tạo ra. Một task cũng có thể ghi nhiều tệp ở những giá trị partition khác nhau theo cách writer thực hiện.

### 10.1. Không dùng một partition thực thi cho mọi trường hợp

Giảm về một task chỉ để có một tệp có thể làm mất song song hoặc tạo điểm nghẽn. Ngược lại, quá nhiều task trên một lượng dữ liệu nhỏ có thể tạo nhiều tệp nhỏ.

Cần đo số task, kích thước tệp, độ lệch và thời gian ghi. Số lượng partition thực thi không nên được chọn chỉ từ số partition lưu trữ.

## 11. Tệp nhỏ và compaction

Giả sử một ngày 30 GiB được ghi thành 7.200 tệp, trung bình lý tưởng:

```text
30 × 1.024 / 7.200 ≈ 4,27 MiB mỗi tệp
```

Nếu workload đọc nhiều tệp nhỏ chịu chi phí mở và lập kế hoạch đáng kể, có thể cần điều chỉnh nhịp ghi hoặc compaction. Nhưng mục tiêu kích thước phải được thử với nền tảng và tải, không coi một số MiB là chuẩn bắt buộc.

Với mục tiêu thử nghiệm 256 MiB, tổng ngày tương đương:

```text
30 × 1.024 / 256 = 120 tệp
```

Đây chỉ là ước lượng dung lượng. Không được gộp qua những ranh giới mà bảng hoặc hợp đồng không cho phép. Với phân bố ngày-vùng 80% và bốn nhóm 5%, các nhóm lý tưởng lần lượt có 96 và mỗi nhóm nhỏ 6 tệp ở mục tiêu trên, tổng 120.

### 11.1. Compaction không thay thế chọn partition

Compaction có thể gom nhiều tệp trong phạm vi được hỗ trợ, nhưng không làm một khóa partition quá chi tiết tự trở thành thiết kế tốt. Nếu một partition chỉ có 3 MiB, không thể tạo một tệp 256 MiB trong đó nếu không thay cách nhóm dữ liệu.

Tương tự, chọn partition hợp lý chưa bảo đảm số tệp tốt nếu writer liên tục tạo nhiều tệp nhỏ. Hai vấn đề cần được thiết kế cùng nhau.

### 11.2. Công bố và dọn tệp cũ

Với bảng được quản lý, cần dùng cơ chế rewrite và commit tương ứng. Tệp cũ có thể còn được tham chiếu bởi phiên bản hoặc tác vụ đang dùng; không tự xóa chỉ vì đã thấy tệp mới.

Với dataset tệp thông thường, cần một giao thức công bố tập tệp thay thế và bảo vệ người đọc khỏi nhìn thấy một hỗn hợp dở dang. Việc gộp tệp phải giữ nguyên grain và kết quả, không tự khử những dòng giống nhau nếu chưa có quy tắc nghiệp vụ.

## 12. Dữ liệu đến muộn và khóa phân vùng thay đổi

### 12.1. Ngày tiếp nhận khác ngày bị tác động

Một bản ghi được nhận ngày 21/11 có ngày nghiệp vụ 20/11 phải được xử lý theo đúng ngày nghiệp vụ nếu đó là khóa partition của bảng phân tích.

Khi chạy lại, cần xác định tập phân vùng bị ảnh hưởng từ dữ liệu và quy tắc. Chỉ ghi phạm vi trùng ngày chạy có thể làm lịch sử thiếu hoặc sai.

### 12.2. Cập nhật có thể chuyển partition

Nếu sửa ngày nghiệp vụ từ 20/11 sang 19/11, bản ghi có thể phải được loại khỏi nhóm cũ và xuất hiện trong nhóm mới theo cơ chế bảng. Chỉ thêm bản mới sẽ làm trùng; chỉ cập nhật giá trị trong một tệp không khớp metadata có thể làm mất khả năng đọc đúng.

Một thuộc tính như trạng thái thay đổi thường xuyên cũng có thể làm tăng chuyển nhóm nếu dùng làm khóa partition. Cardinality ít không đồng nghĩa chi phí cập nhật thấp.

### 12.3. Thuộc tính lịch sử và thuộc tính hiện tại

Partition theo vùng cần biết vùng tại sự kiện, vùng theo lịch sử đã điều chỉnh hay vùng hiện tại. Nếu dùng vùng hiện tại và tái phân loại toàn bộ lịch sử khi khách chuyển vùng, chi phí ghi lại có thể khác hẳn dùng thuộc tính của giao dịch.

Không chọn một thuộc tính chỉ vì thuận tiện lọc mà chưa định nghĩa vòng đời và chính sách sửa hồi tố.

## 13. Predicate và metadata quyết định pruning

Với dataset có cột partition ngày nghiệp vụ, điều kiện rõ ràng có thể là:

```sql
SELECT
    store_key,
    SUM(amount_vnd) AS order_value_vnd
FROM orders
WHERE order_business_date >= DATE '2026-11-15'
  AND order_business_date <  DATE '2026-11-22'
GROUP BY store_key;
```

Khoảng này gồm bảy ngày 15/11 đến hết 21/11. Cần điều kiện đầy đủ khác theo hợp đồng chỉ số; ví dụ chỉ minh họa phạm vi đọc, không tự định nghĩa mọi đơn được tính.

Nếu chỉ lọc một timestamp mà quan hệ với cột ngày không được bộ máy nhận biết, pruning có thể không như kỳ vọng. Thêm một filter ngày sai múi giờ chỉ để giảm đọc có thể làm mất dữ liệu hợp lệ.

### 13.1. Hidden partitioning

Một số định dạng bảng quản lý quan hệ giữa cột gốc và phép biến đổi partition, giúp người dùng lọc trên cột logic mà không phải tự duy trì cột thư mục tương ứng. Apache Iceberg mô tả cách tiếp cận này tại [Hidden Partitioning](https://iceberg.apache.org/docs/latest/partitioning/).

Khả năng thực tế còn phụ thuộc bộ máy và tích hợp được dùng. Không suy rằng mọi biểu thức, hàm hoặc phép ép kiểu đều được chuyển thành cùng mức pruning.

### 13.2. Kiểm tra bằng kế hoạch và số đo

Cần xem:

- Partition hoặc tệp nào được chọn và bị bỏ qua.
- Byte dự kiến và byte thực tế ở ranh giới quan sát.
- Số dòng đọc và số dòng sau lọc.
- Thời gian lập kế hoạch, đọc, tính toán và chờ.
- Metadata, thống kê và phiên bản cấu hình liên quan.

Một truy vấn trả ít dòng không chứng minh đã đọc ít dữ liệu. Một filter đúng cú pháp cũng không chứng minh pruning đã xảy ra.

## 14. Thiết kế thử nghiệm so sánh

Chọn những phương án có cơ sở, chẳng hạn ngày; ngày-vùng; ngày cùng cách tổ chức bên trong. Dùng cùng dữ liệu đại diện, định nghĩa truy vấn, cấu hình và phạm vi kiểm tra.

| Nhóm số đo | Nội dung |
| --- | --- |
| Tính đúng | Khóa, số dòng và giá trị đầu ra tương đương theo hợp đồng |
| Đọc | Byte, tệp, partition và phạm vi bị bỏ qua |
| Thời gian | Lập kế hoạch, thực thi, đầu cuối và độ biến động |
| Phân phối | Kích thước nhóm, task chậm, trao đổi và spill |
| Ghi | Tốc độ, số tệp, phân bố kích thước, cập nhật muộn |
| Bảo trì | Compaction, metadata, lưu phiên bản và dọn |
| Tái xử lý | Thời gian cùng tài nguyên cho một backfill đại diện |
| Chi phí | Mức sử dụng theo cơ chế nền tảng, kể cả công việc bổ sung |

Cần biết trạng thái cache và tải đồng thời khi so sánh. Không kết luận cải thiện do partition nếu phương án sau có thêm tài nguyên hoặc nhận dữ liệu ít hơn.

### 14.1. Đánh giá theo workload tổng thể

Một phương án có thể làm Q2 nhanh hơn nhưng Q4 chậm hơn vì nhiều tệp. Cần đưa tần suất, mức quan trọng và mục tiêu phục vụ vào quyết định.

Không chỉ lấy trung bình thời gian mọi truy vấn nếu nó che một sản phẩm quan trọng bị trễ. Cũng không chọn theo một truy vấn tốt nhất mà bỏ công việc vận hành hằng ngày.

Nên ghi rõ phương án được chọn, bằng chứng, giới hạn và điều kiện xem lại khi workload hoặc khối lượng đổi.

## 15. Thay đổi partition theo thời gian

Khi dữ liệu tăng, một thiết kế phù hợp trước đây có thể cần đổi. Có hai trường hợp cần phân biệt:

- Dataset tệp thông thường có cách đọc phụ thuộc cấu trúc đường dẫn.
- Bảng có metadata hỗ trợ quản lý nhiều quy tắc partition theo cách nền tảng cung cấp.

Apache Iceberg mô tả partition evolution: dữ liệu cũ có thể tiếp tục dùng quy tắc cũ, dữ liệu mới dùng quy tắc mới và metadata giữ thông tin tương ứng. Việc đổi spec không tự viết lại toàn bộ tệp cũ. Xem [Partition Evolution](https://iceberg.apache.org/docs/latest/evolution/#partition-evolution).

Vì vậy, sau chuyển từ tháng sang ngày, không nên mặc định mọi truy vấn lịch sử cũ đã có mức chọn lọc giống dữ liệu mới. Cần đo từng phạm vi và quyết định có rewrite theo cơ chế được hỗ trợ hay không.

### 15.1. Kế hoạch chuyển đổi

1. Xác định vấn đề cùng mục tiêu cần cải thiện.
2. Đánh giá khả năng của định dạng bảng và những reader đang dùng.
3. Chọn cách thay đổi metadata hoặc tạo dataset/giao diện mới phù hợp.
4. Tái tạo phạm vi cần thiết, kiểm tra grain và giá trị.
5. Đo workload cùng chi phí ghi và bảo trì.
6. Chuyển người dùng theo kế hoạch, giữ đường khôi phục cần thiết.
7. Dọn cấu trúc cũ theo điều kiện không còn tham chiếu và chính sách.

Không tự di chuyển tệp trong một bảng được quản lý để làm cho cây thư mục trông đúng với spec mới. Metadata và giao thức ghi phải được tôn trọng.

## 16. Ghi nhận hợp đồng partition và vận hành

Hồ sơ thiết kế nên có:

- Grain và tên logic của dataset.
- Khóa hoặc phép biến đổi partition cùng phiên bản được chọn.
- Ngữ nghĩa thời gian và múi giờ.
- Workload mục tiêu và phân bố đã đo.
- Kích thước, số tệp cùng cách writer tạo chúng.
- Dữ liệu đến muộn, xóa và chuyển partition.
- Compaction, lưu phiên bản, dọn và tái xử lý.
- Cách kiểm tra pruning, tính đúng và mục tiêu phục vụ.
- Chủ sở hữu và điều kiện xem lại.

Trong dbt, cấu hình cách lưu hoặc partition có thể đi cùng mô hình theo khả năng adapter, nhưng cần hiểu SQL thực thi và hợp đồng dữ liệu. Trong Spark, phải tách quyết định partition bảng khỏi số partition thực thi cùng hành vi writer.

DataOps giúp quản lý phiên bản cấu hình, đo thay đổi và theo dõi số tệp, độ lệch, byte đọc hoặc thời gian lập kế hoạch. Các chỉ số chỉ có ích khi được đối chiếu với tải và ngữ nghĩa; tăng số partition không tự là tiến bộ.

## 17. Những nhầm lẫn cần tránh

| Nhầm lẫn | Cách hiểu phù hợp hơn |
| --- | --- |
| Càng nhiều partition càng nhanh | Có thể tăng metadata, tệp nhỏ và chi phí ghi |
| Trường có ít giá trị chắc chắn phù hợp | Còn phải xem skew, filter và cập nhật |
| Trường hay lọc phải thành partition | Có thể cần cơ chế tổ chức khác để tránh quá nhiều nhóm nhỏ |
| Số nhóm bằng tích cardinality luôn đúng thực tế | Cần xem tổ hợp thực sự hiện diện |
| Một partition lưu trữ là một task | Một nhóm có thể gồm nhiều tệp và được nhiều task xử lý |
| Repartition DataFrame tự đổi partition của bảng | Phân phối thực thi và quy tắc lưu là những quyết định khác |
| Partition theo ngày chạy là đủ cho dữ liệu đến muộn | Cần cập nhật đúng ngày hoặc nhóm nghiệp vụ bị ảnh hưởng |
| Có filter nghĩa là đã pruning | Cần kế hoạch và số liệu đọc |
| Compaction sửa được mọi thiết kế partition | Nó không tự đổi các ranh giới quá nhỏ hoặc không phù hợp |
| Đổi spec nghĩa là lịch sử cũ đã được tổ chức lại | Tùy cơ chế; có thể chỉ dữ liệu mới dùng layout mới |

## 18. Bài tập tự đánh giá

Một dataset có 20 ngày, mỗi ngày 16 GiB vật lý. Có bốn vùng, trong đó A chiếm 70%, ba vùng còn lại mỗi vùng 10% mỗi ngày. Có 8.000 cửa hàng hiện diện mỗi ngày. Người dùng thường xem năm ngày gần nhất hoặc một vùng trong năm ngày. Nhóm đề xuất partition ngày-cửa hàng và mục tiêu tệp thử nghiệm 256 MiB.

Hãy trả lời:

1. Partition theo ngày tạo bao nhiêu nhóm trong phạm vi dữ liệu? Năm ngày tương ứng bao nhiêu GiB theo giả định chỉ pruning ở mức ngày?
2. Ngày-vùng có bao nhiêu nhóm nếu đủ tổ hợp? Phạm vi năm ngày của A và một vùng nhỏ là bao nhiêu?
3. Ngày-cửa hàng có bao nhiêu nhóm? Kích thước trung bình mỗi ngày-cửa hàng là bao nhiêu MiB nếu chia đều để ước lượng?
4. Một ngày 16 GiB tương đương bao nhiêu tệp 256 MiB theo phép tính dung lượng đơn giản?
5. Vì sao những con số này chưa đủ để chọn phương án?
6. Nêu một trường hợp dữ liệu đến muộn hoặc đổi khóa cần kiểm tra.

**Gợi ý tự đối chiếu:**

- Theo ngày có 20 nhóm; năm ngày là `5 × 16 = 80 GiB`.
- Ngày-vùng có `20 × 4 = 80` nhóm. A chiếm `80 × 70% = 56 GiB` trong năm ngày; mỗi vùng nhỏ là `80 × 10% = 8 GiB`.
- Ngày-cửa hàng có `20 × 8.000 = 160.000` nhóm. Trung bình giả định là `16 × 1.024 / 8.000 = 2,048 MiB` mỗi ngày-cửa hàng.
- Một ngày tương đương `16 × 1.024 / 256 = 64` tệp theo dung lượng, nhưng không thể tùy ý gộp qua ranh giới partition hoặc phiên bản.
- Còn phải xem tần suất, mục tiêu, phân bố thực, writer, reader, mức bỏ qua tệp, cập nhật và bảo trì. Ví dụ một bản ghi nhận hôm nay thuộc ngày cũ, hoặc một sửa đổi chuyển ngày nghiệp vụ, phải được áp dụng vào đúng nhóm mà không để lại bản cũ hay mất bản mới.
