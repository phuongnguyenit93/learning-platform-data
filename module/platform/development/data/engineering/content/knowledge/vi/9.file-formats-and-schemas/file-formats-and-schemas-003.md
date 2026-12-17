# Phân tích encoding, compression, row group và column pruning

Một tệp nhỏ hơn chưa chắc tạo truy vấn nhanh hơn. Một truy vấn trả vài dòng vẫn có thể phải đọc và giải mã nhiều dữ liệu. Để phân tích đúng, cần hiểu cách giá trị được mã hóa, cách byte được nén và cách dữ liệu được tổ chức để reader có thể bỏ qua phần không cần thiết.

Bài này dùng Apache Parquet làm ví dụ chính để phân biệt **encoding, compression, row group và column pruning**. Những khái niệm giúp giải thích lựa chọn vật lý trong kho dữ liệu và lakehouse, nhưng cần kiểm tra writer, reader cùng phiên bản thực tế thay vì suy từ phần mở rộng tệp.

Sau bài học, bạn có thể:

- Phân biệt mã hóa biểu diễn giá trị với nén byte.
- Mô tả quan hệ giữa file, row group, column chunk và page.
- Nhận diện cách phân bố và thứ tự dữ liệu ảnh hưởng encoding cùng thống kê.
- Phân biệt bỏ cột, bỏ nhóm dòng, bỏ page và lọc từng dòng.
- Ước lượng lượng đọc theo những giả định rõ ràng.
- Kiểm tra metadata và thiết kế thử nghiệm phù hợp workload.

## 1. Bốn khái niệm giải quyết những việc khác nhau

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Encoding | Biểu diễn các giá trị bằng cách nào? | Giá trị dictionary thành mã số, lưu chênh lệch số nguyên |
| Compression | Giảm kích thước chuỗi byte đã biểu diễn như thế nào? | Dùng codec được writer và reader hỗ trợ |
| Row group | Chia những dòng của tệp thành phạm vi nào? | Một nhóm chứa dữ liệu cho một tập dòng liên tiếp trong cách bố trí tệp |
| Column pruning | Cột nào không cần phải đọc hoặc xử lý? | Bỏ trường mô tả dài khi chỉ cần ngày và số tiền |

Encoding và compression có thể phối hợp. Row group tạo đơn vị tổ chức theo dòng, còn dữ liệu bên trong vẫn được bố trí theo cột. Column pruning khai thác việc các cột có những phần dữ liệu tách biệt về vật lý và metadata.

Không nên dùng một từ “nén” để chỉ mọi tối ưu. Khi hiệu năng có vấn đề, cần biết đang tốn byte đọc, CPU giải nén, CPU giải mã hay công việc tìm và mở các phần dữ liệu.

## 2. Cấu trúc khái niệm của một tệp Parquet

Với mô hình cột phẳng đơn giản:

```text
File
  Row group 1
    Column chunk: order_id
      Page ...
    Column chunk: event_business_date
      Page ...
    Column chunk: amount
      Page ...
  Row group 2
    Column chunk: order_id
      Page ...
    Column chunk: event_business_date
      Page ...
    Column chunk: amount
      Page ...
  File metadata và thông tin cần để tìm các phần dữ liệu
```

Row group gồm các phần cột tương ứng cho cùng phạm vi dòng. Column chunk được chia thành page. Với dữ liệu lồng, cột vật lý có thể tương ứng các trường lá và cần những thông tin cấu trúc bổ sung; sơ đồ phẳng không mô tả mọi chi tiết đó.

Parquet dùng metadata để reader xác định những column chunk cần đọc thay vì luôn giải mã toàn bộ tệp từ đầu. Cấu trúc được trình bày trong [Parquet File Format](https://parquet.apache.org/docs/file-format/).

### 2.1. Những thứ không phải cùng một đơn vị

| Đơn vị | Không nên đồng nhất với |
| --- | --- |
| File | Một row group; một file có thể chứa nhiều nhóm |
| Row group | Partition thư mục hoặc partition của bảng |
| Column chunk | Toàn bộ một cột trên mọi file của dataset |
| Page | Một dòng hoặc một task thực thi |
| Partition thực thi | Một cấu trúc cố định được lưu trong mọi file |

Bố trí lưu trữ và cách bộ máy chia task có liên quan nhưng không luôn tương ứng một-một.

## 3. Encoding: tận dụng cấu trúc của giá trị

Encoding chuyển các giá trị thành một biểu diễn phù hợp kiểu và phân bố. Trong phạm vi bài, mục tiêu là giữ đúng giá trị cùng schema, không phải đổi ý nghĩa để có kích thước nhỏ hơn.

Những tên encoding và khả năng triển khai được mô tả trong [Parquet Encodings](https://parquet.apache.org/docs/file-format/data-pages/encodings/). Các ví dụ dưới đây minh họa ý tưởng, không phải byte layout hoàn chỉnh của spec.

### 3.1. Plain encoding

Plain là biểu diễn cơ sở theo kiểu vật lý. Nó không đồng nghĩa “tệp chưa nén”. Dữ liệu được biểu diễn plain vẫn có thể đi qua một codec compression.

Cũng không có nghĩa mọi giá trị ở dạng văn bản mà người dùng đọc trực tiếp. Số nguyên, số thực và byte array có biểu diễn theo quy tắc định dạng.

### 3.2. Dictionary encoding

Giả sử một cột trạng thái có dãy:

```text
PAID, PAID, CREATED, PAID, CANCELLED
```

Một biểu diễn khái niệm:

```text
Dictionary:
  0 -> PAID
  1 -> CREATED
  2 -> CANCELLED

Dãy mã:
  0, 0, 1, 0, 2
```

Khi nhiều giá trị lặp, việc lưu bảng giá trị cùng mã có thể hiệu quả hơn lưu chuỗi đầy đủ nhiều lần. Phải tính cả chi phí dictionary và metadata; một mẫu năm giá trị chưa chứng minh dung lượng thực tế sẽ giảm.

Dictionary không mặc nhiên là một bảng tra chung cho toàn dataset. Trong Parquet, phạm vi cùng page dictionary gắn với column chunk; một column chunk có thể chỉ một phần được dictionary encoded. Xem [Column Chunks](https://parquet.apache.org/docs/file-format/data-pages/columnchunks/).

Nếu số giá trị khác nhau hoặc kích thước dictionary quá lớn theo khả năng writer, nó có thể dùng encoding khác cho phần dữ liệu tiếp theo. Vì vậy cột cardinality cao không nên được dự báo lợi ích dictionary chỉ từ tên kiểu chuỗi.

### 3.3. Run-length và bit-packing

Với một dãy mã dictionary lặp liên tiếp:

```text
0, 0, 0, 0, 1, 1, 2, 2, 2
```

có thể hình dung lưu những đoạn lặp thay vì từng giá trị độc lập. Bit-packing dùng số bit phù hợp phạm vi mã; các mã từ 0 đến 7 có thể biểu diễn bằng ba bit về mặt số học.

Đây là ý tưởng giúp hiểu hiệu quả của dữ liệu lặp và mã nhỏ. Không tự coi mọi chuỗi văn bản được áp trực tiếp một encoding RLE bất kỳ. Trong Parquet, RLE/bit-packing có những phạm vi sử dụng được spec quy định, gồm các thông tin cấu trúc và chỉ số dictionary phù hợp.

### 3.4. Delta encoding

Một dãy số có chênh lệch nhỏ như:

```text
1000, 1003, 1006, 1009
```

có thể được biểu diễn dựa trên giá trị đầu và các chênh lệch được đóng gói theo cơ chế. Đây là delta encoding ở mức giá trị, không phải Delta Lake hoặc một change feed.

Lợi ích phụ thuộc phân bố và encoding thực tế. Chỉ vì cột là số không có nghĩa mọi giá trị tạo chênh lệch nhỏ hoặc writer sẽ dùng đúng encoding này.

## 4. Compression: tác động lên byte đã biểu diễn

Compression dùng codec để giảm chuỗi byte theo một đánh đổi về kích thước và chi phí xử lý. Parquet cho phép nén dữ liệu trong các page theo cơ chế của định dạng; chi tiết nằm trong [Parquet Compression](https://parquet.apache.org/docs/file-format/data-pages/compression/).

Một sơ đồ đơn giản cho đường ghi và đọc:

```text
Giá trị theo schema
    -> encoding
    -> compression của phần dữ liệu thích hợp
    -> lưu

Đọc phần cần thiết
    -> decompression
    -> decoding và xử lý theo reader
    -> giá trị phục vụ tính toán
```

Sơ đồ tách trách nhiệm, không bắt buộc reader phải vật chất hóa toàn bộ giá trị trước khi tính. Một số cách thực thi có thể tận dụng biểu diễn mã hóa hoặc xử lý theo lô.

### 4.1. Không chọn codec chỉ theo kích thước

Cần xem:

- Dung lượng sau nén.
- CPU và thời gian nén khi ghi.
- CPU và thời gian giải nén khi đọc.
- Khả năng mọi reader cần dùng đều hỗ trợ.
- Mức độ dữ liệu được đọc lại nhiều lần.
- Nhịp ingestion, backfill và maintenance.
- Tải mạng, lưu trữ và tài nguyên tính toán.

Có thể thử các codec như Snappy hoặc Zstandard với mức cấu hình được hỗ trợ trong môi trường, nhưng không mặc định một lựa chọn luôn nhanh hoặc nhỏ nhất cho mọi cột.

### 4.2. Hai tỷ lệ cần được phân biệt

Giả sử một phần dữ liệu đã encoding có kích thước 100 MiB. Hai cấu hình giả định tạo ra 40 MiB và 25 MiB:

```text
Tỷ lệ theo quy ước trước compression / sau compression:
100 / 40 = 2,5
100 / 25 = 4
```

Chưa thể chọn cấu hình thứ hai chỉ từ tỷ lệ. Nó có thể cần thời gian ghi hoặc đọc khác và ảnh hưởng những workload quan trọng theo cách khác.

Metadata về kích thước compressed/uncompressed phải được hiểu theo đơn vị mà writer ghi. “Uncompressed” trong metadata tệp không tự là kích thước CSV gốc hoặc toàn bộ đối tượng khi nằm trong bộ nhớ ứng dụng.

### 4.3. Nén nội bộ khác bọc toàn file

Dùng codec GZIP trong cấu trúc Parquet không cùng việc lấy một tệp Parquet rồi bọc toàn bộ bằng một lớp gzip bên ngoài. Cách bọc ngoài có thể làm thay đổi đường truy cập và khả năng đọc chọn lọc của công cụ.

Không tự thêm hậu tố `.gz` cho toàn tệp chỉ vì muốn giảm dung lượng. Phải kiểm chứng định dạng cùng reader; compression cần được thực hiện qua cách writer hỗ trợ.

## 5. Row group là ranh giới quan trọng

Một row group tạo phạm vi mà các column chunk cùng mô tả. Kích thước và số row group ảnh hưởng:

- Số metadata và đơn vị cần lập kế hoạch.
- Phạm vi thống kê dùng để xem có thể bỏ qua hay không.
- Cơ hội dictionary hoặc encoding tận dụng phân bố.
- Công việc buffer, nén, ghi và đọc.
- Mức độ song song và cách chia dữ liệu của reader thực tế.

### 5.1. Nhóm lớn hơn

Có thể giảm số nhóm và một số overhead, đồng thời tạo phạm vi dữ liệu lớn hơn cho writer xử lý. Nhưng thống kê của một nhóm lớn có thể bao phủ nhiều giá trị hơn, làm giảm khả năng bỏ qua cho một filter hẹp.

Không mặc định row group càng lớn thì nén càng tốt. Phân bố rộng hơn cũng có thể làm dictionary lớn hoặc encoding kém phù hợp. Bộ nhớ thực thi còn phụ thuộc các cột, writer/reader, mức song song và buffer, không chỉ một tham số kích thước.

### 5.2. Nhóm nhỏ hơn

Có thể giúp những thống kê có độ phân giải nhỏ hơn và giảm phạm vi cần xét trong một số truy vấn. Đổi lại, số nhóm, metadata và công việc xử lý từng phần có thể tăng.

Không có một kích thước tối ưu chung. Tham số writer còn có thể là mục tiêu theo byte hoặc số dòng với quy ước riêng; không suy ra ngay kích thước vật lý sau nén.

## 6. Column pruning: chỉ đọc những cột cần thiết

Với lưu trữ theo cột và reader tận dụng metadata, một truy vấn có thể không phải đọc các column chunk không cần dùng.

```sql
SELECT order_id, amount
FROM order_items
WHERE event_business_date = DATE '2026-11-05';
```

Trong ví dụ đơn giản, những cột cần xem ít nhất gồm `order_id`, `amount` và `event_business_date`. Cột dùng trong filter vẫn có thể cần đọc dù không xuất hiện ở danh sách SELECT.

Những cột khác cũng có thể cần vì join, sort, biểu thức, quyền hoặc cơ chế bảng như áp dụng xóa theo khóa. Phạm vi đọc vật lý cần được kiểm tra trong kế hoạch, không chỉ đếm tên cột trên SELECT.

### 6.1. SELECT * và những phụ thuộc phía sau

Lấy mọi cột để “tiện dùng sau” có thể làm tăng I/O, giải nén và giải mã. Nên công bố cùng truy vấn những trường cần cho mục đích rõ.

Tuy nhiên, optimizer có thể loại một số cột không dùng qua các tầng truy vấn. Không thể chỉ thấy `SELECT *` trong một CTE rồi kết luận toàn bộ cột đã được đọc; cần xem kế hoạch thực thi cuối.

### 6.2. Số cột không tỷ lệ trực tiếp với byte

Một cột mô tả dài có thể lớn hơn nhiều cột mã hoặc cờ cộng lại. Chọn ba trong hai mươi cột không tự nghĩa chỉ đọc 15% byte.

Cần dùng kích thước column chunk thực tế hoặc số đo reader. Lợi ích còn phụ thuộc codec, kiểu và phân bố của những cột được chọn.

## 7. Bỏ cột khác bỏ nhóm dòng

| Tối ưu | Phần được bỏ qua | Thông tin cần có |
| --- | --- | --- |
| Partition pruning | Những nhóm lưu trữ không liên quan | Metadata phân vùng và predicate tương ứng |
| File pruning | Những file không thể đóng góp | Metadata bảng hoặc file phù hợp |
| Row-group pruning | Những row group không thể khớp | Thống kê và khả năng reader |
| Page pruning | Những page không cần đọc | Metadata/index tương ứng được ghi và dùng |
| Column pruning | Những cột không cần cho phép tính | Projection và phụ thuộc của truy vấn |
| Lọc từng dòng | Các dòng không thỏa điều kiện sau xử lý cần thiết | Giá trị hoặc biểu diễn reader có thể đánh giá |

Chúng có thể phối hợp nhưng không tự thay thế nhau. Một filter trả 1% dòng có thể vẫn đọc phần lớn các column chunk nếu không có metadata hoặc tổ chức cho phép bỏ qua sớm.

Cũng không nên dùng “predicate pushdown” như bằng chứng mọi mức bỏ qua đều đã diễn ra. Filter được đưa xuống reader có thể giảm công việc phía sau nhưng mức I/O tiết kiệm cần được đo riêng.

## 8. Min/max giúp loại ứng viên, không chứng minh dòng khớp

Giả sử row group có min ngày 05/11 và max ngày 06/11. Truy vấn ngày 05/11 không thể bỏ nhóm chỉ dựa khoảng này. Reader vẫn cần áp điều kiện để loại những dòng 06/11 và có thể những giá trị khác trong phạm vi.

Nếu nhóm có max 04/11, nó không thể chứa ngày 05/11 theo thống kê hợp lệ nên có cơ sở bỏ qua.

Điều kiện quan trọng:

- Thống kê có tồn tại và hợp lệ theo kiểu cùng schema.
- Reader hiểu đúng quy tắc so sánh và metadata.
- Predicate có thể được đánh giá tương ứng.
- Không bỏ một nhóm có thể chứa dòng cần trả.

Dữ liệu thiếu, cột toàn NULL, giá trị đặc biệt hoặc thống kê bị giới hạn cần được xử lý theo định dạng và bộ máy. Không tự lấy một min/max không có để suy ra nhóm rỗng.

### 8.1. Vai trò của sắp xếp

Nếu mỗi row group đều có ngày từ 01/11 đến 08/11, filter ngày 05/11 có thể không bỏ được nhóm nào bằng min/max.

Nếu dữ liệu được tổ chức để những nhóm có khoảng ngày hẹp, cùng filter có thể bỏ qua nhiều hơn. Điều này là lợi ích của phân bố và bố trí, không phải lợi ích chỉ từ chọn một codec khác.

Sắp xếp cũng có chi phí và có thể giúp một khóa hơn những khóa khác. Cần chọn theo workload, không chỉ tối ưu một ví dụ.

## 9. Ví dụ định lượng kết hợp hai tối ưu

Tất cả số liệu phần này là giả định để tách hiệu ứng:

- Một tệp có 20 cột và bốn row group.
- Mỗi row group có 100 MiB dữ liệu compressed.
- Trong ví dụ lý tưởng, mỗi cột đóng góp đúng 5 MiB mỗi row group.
- Chưa tính metadata, request và những cấu trúc phụ trợ khác.
- Reader sử dụng column pruning cùng thống kê phù hợp.

Phân bố ngày:

| Row group | Min ngày | Max ngày |
| --- | --- | --- |
| RG1 | 01/11/2026 | 02/11/2026 |
| RG2 | 03/11/2026 | 04/11/2026 |
| RG3 | 05/11/2026 | 06/11/2026 |
| RG4 | 07/11/2026 | 08/11/2026 |

Truy vấn cần `order_id`, `amount`, lọc `event_business_date = 05/11/2026`. Giả sử chỉ ba cột này cần đọc.

### 9.1. Đọc toàn bộ

```text
4 row group × 100 MiB = 400 MiB
```

### 9.2. Chỉ column pruning

Nếu chưa bỏ được row group nào:

```text
4 row group × 3 cột × 5 MiB = 60 MiB
```

### 9.3. Column pruning cùng row-group pruning

RG1, RG2 và RG4 không thể có ngày cần lấy. Chỉ RG3 còn là ứng viên:

```text
1 row group × 3 cột × 5 MiB = 15 MiB
```

Reader vẫn phải lọc trong RG3; không được coi toàn bộ dòng RG3 đều có ngày 05/11. Nếu có page index và reader tận dụng được, lượng đọc còn có thể khác ví dụ.

### 9.4. Những điều phép tính chưa chứng minh

- Không chứng minh I/O thực tế đúng 15 MiB: còn metadata, cách đọc range, cột bổ sung và hành vi reader.
- Không chứng minh thời gian giảm đúng tỷ lệ byte.
- Không chứng minh hóa đơn tính theo đúng con số này.
- Không áp được tỷ lệ ba phần hai mươi nếu cột có kích thước khác nhau.
- Không có cùng lợi ích row-group pruning nếu dữ liệu bị trộn để mọi nhóm cùng min/max rộng.

Phép tính giúp đặt giả thuyết và thiết kế đo, không thay thế hồ sơ thực thi.

## 10. Page index và đọc chọn lọc hơn

Column chunk chứa nhiều page. Page index là metadata tùy chọn có thể giúp reader xác định những page cần đọc mà không phải đi qua mọi page theo cùng cách. Tài liệu [Parquet Page Index](https://parquet.apache.org/docs/file-format/pageindex/) mô tả mục tiêu và cấu trúc liên quan.

Cần phân biệt:

- Writer có ghi metadata cần thiết không?
- Reader có hỗ trợ và bật sử dụng trong đường chạy không?
- Predicate cùng cách sắp xếp có giúp chọn lọc không?
- Những cột được trả có được đọc tương ứng phần dòng cần thiết không?

Không thấy page index trong tệp không có nghĩa row-group pruning hoặc column pruning không tồn tại. Có page index cũng không tự nghĩa mọi truy vấn sẽ nhanh hơn; đọc và xử lý index cũng là công việc.

Một lookup trả một dòng không luôn chỉ đọc đúng số byte của dòng đó. Page, compression, metadata và những phần đọc liên quan tạo ra các đơn vị vật lý cần thiết.

## 11. Đọc metadata để kiểm chứng giả thuyết

Có thể dùng công cụ được môi trường hỗ trợ để xem:

- Schema vật lý và logical type.
- Số dòng, số row group.
- Số dòng từng nhóm.
- Column chunk, codec và các encoding được ghi nhận.
- Kích thước compressed/uncompressed theo metadata.
- Thống kê và index nếu có.

Ví dụ Python sử dụng PyArrow để đọc metadata của một tệp mẫu được phép truy cập:

```python
import pyarrow.parquet as pq

parquet_file = pq.ParquetFile('sample.parquet')
metadata = parquet_file.metadata

print('rows:', metadata.num_rows)
print('row_groups:', metadata.num_row_groups)
print('physical_columns:', metadata.num_columns)

for group_index in range(metadata.num_row_groups):
    group = metadata.row_group(group_index)
    print('group:', group_index, 'rows:', group.num_rows)

    for column_index in range(group.num_columns):
        column = group.column(column_index)
        print(
            column.path_in_schema,
            column.compression,
            column.encodings,
            column.total_compressed_size,
            column.total_uncompressed_size,
        )

        stats = column.statistics
        if stats is not None and stats.has_min_max:
            print('min:', stats.min, 'max:', stats.max)
```

Các thuộc tính được mô tả trong [PyArrow ParquetFile](https://arrow.apache.org/docs/python/generated/pyarrow.parquet.ParquetFile.html) và [ColumnChunkMetaData](https://arrow.apache.org/docs/python/generated/pyarrow.parquet.ColumnChunkMetaData.html). Cần dùng phiên bản thư viện phù hợp cùng dữ liệu mẫu được phép xem; bài không yêu cầu chạy trên mọi tệp sản xuất.

### 11.1. Diễn giải metadata đúng mức

Danh sách `encodings` của một column chunk có thể phản ánh nhiều phần, page hoặc thông tin cấu trúc. Thấy dictionary trong danh sách không tự chứng minh mọi giá trị của cột trên toàn file được dictionary encoded.

Tổng byte compressed theo metadata cũng không tự là tổng lưu lượng mạng của truy vấn. Reader còn có cách gom range, cache hoặc đọc metadata riêng.

Với bảng lakehouse, phải chọn đúng các tệp thuộc trạng thái cần phân tích. Một file cũ còn tồn tại không tự là đầu vào của snapshot hiện hành; kiểm tra file riêng không thay thế giao thức đọc bảng.

## 12. Chẩn đoán theo dấu hiệu

| Dấu hiệu | Giả thuyết cần kiểm tra |
| --- | --- |
| Byte đọc lớn dù SELECT ít trường | Reader cần thêm cột, projection chưa đẩy xuống, cột được chọn quá rộng hoặc đường đọc không tận dụng |
| Filter rất chọn lọc nhưng đọc nhiều | Row group có min/max rộng, metadata thiếu, predicate không tận dụng hoặc chưa có page pruning phù hợp |
| Tệp nhỏ nhưng CPU cao | Chi phí giải nén/giải mã, tính toán khác hoặc nhiều đơn vị nhỏ |
| Nhiều file và group rất nhỏ | Overhead mở, metadata và task có thể đáng kể |
| Nhóm lớn và writer dùng nhiều bộ nhớ | Buffer, mức song song, cột rộng cùng cấu hình nhóm cần được xem |
| Dictionary ít hiệu quả | Cardinality, phân bố, kích thước dictionary và fallback |
| Reader khác nhau có hiệu năng khác | Khả năng codec, pruning, vectorization, cache và kế hoạch thực tế |

Mỗi dấu hiệu có nhiều nguyên nhân. Không kết luận “đổi codec” khi phần lớn byte dư do đọc các cột không dùng, hoặc “tăng row group” khi cần độ phân giải thống kê tốt hơn.

Cũng cần xem thời gian truy vấn ngoài scan: join, aggregate, sort, shuffle và chờ tài nguyên có thể chiếm phần lớn. Tệp tốt hơn không tự giải quyết mọi điểm nghẽn.

## 13. Thiết kế thử nghiệm tách từng yếu tố

Một quy trình thực hành:

1. Chọn dữ liệu đại diện về kiểu, cardinality, độ rộng, NULL và phân bố.
2. Xác định những truy vấn thực sự quan trọng.
3. Ghi đường cơ sở về tệp, row group, codec, encoding, thứ tự và phiên bản writer.
4. Đặt một giả thuyết, thay đổi có giới hạn.
5. Kiểm tra schema cùng giá trị không đổi ngoài yêu cầu.
6. Đo ghi, đọc, CPU, bộ nhớ, byte và overhead metadata.
7. Đánh giá toàn workload cùng khả năng reader bắt buộc.
8. Ghi phương án, bằng chứng và điều kiện xem lại.

### 13.1. Những phép so cần được tách

| Muốn hiểu | Nên giữ ổn định khi có thể |
| --- | --- |
| Tác động codec | Dữ liệu, thứ tự, cột và ranh giới nhóm dùng cho so sánh |
| Tác động row group | Dữ liệu, codec, truy vấn và điều kiện thực thi |
| Tác động sắp xếp | Định nghĩa dữ liệu cùng những yếu tố writer khác |
| Tác động projection | Cùng tập dòng, cùng filter, chỉ đổi cột cần dùng |
| Tác động reader | Cùng snapshot/tệp, truy vấn tương đương, tài nguyên và cache được ghi rõ |

Một tham số writer có thể ảnh hưởng nhiều kết quả cùng lúc. Nếu không giữ được ranh giới row group hoàn toàn giống khi đổi cấu hình, phải ghi điều đó và kiểm tra metadata thực tế thay vì coi chỉ codec đã thay.

### 13.2. Tính đúng trước hiệu năng

Compression hoặc encoding trong phạm vi đang dùng không nên làm đổi giá trị nghiệp vụ. Cần đối soát:

- Khóa và số dòng.
- Decimal cùng đơn vị.
- Mã chuỗi có số 0 đầu, Unicode và chuỗi rỗng.
- NULL và các giá trị biên được cho phép.
- Timestamp, logical type và độ chính xác.
- Cấu trúc lồng nếu có.

Đổi decimal thành số gần đúng hoặc giảm độ chính xác timestamp để tệp nhỏ hơn là thay đổi hợp đồng, không phải một cải tiến tương đương cần được chấp nhận ngầm.

## 14. Tác động đến Spark, dbt và lakehouse

Spark có thể đọc và ghi Parquet qua những khả năng của runtime cùng thư viện. Schema, codec, row group và pruning phải được kiểm tra trên phiên bản thực tế. Số partition thực thi không tự bằng số row group hoặc số file.

Trong dbt, mô hình SQL diễn đạt logic nhưng cách reader quét tệp và writer tạo đầu ra phụ thuộc nền tảng, adapter cùng cấu hình được hỗ trợ. SQL đã biên dịch và execution plan giúp xác minh những cột cùng predicate thực sự được sử dụng.

Với lakehouse, metadata bảng có thể bỏ file trước khi reader phân tích row group. Các cấu trúc xóa hoặc phiên bản có thể yêu cầu đọc thêm thông tin và cột. Không được bỏ qua chúng chỉ để đạt byte đọc nhỏ hơn.

DataOps giúp quản lý cấu hình writer, metadata, kiểm tra và đo sau triển khai. Khi thay codec hoặc encoding, phải kiểm tra mọi reader bắt buộc. Khi rewrite tệp, phải dùng giao thức bảng cùng cơ chế công bố phù hợp thay vì thay file thủ công ngoài metadata.

## 15. Hồ sơ lựa chọn cấu hình

Nên ghi:

1. Dataset, grain, kiểu và workload.
2. Writer, reader cùng phiên bản.
3. Codec, mức cấu hình và encoding được quan sát.
4. Kích thước/số row group, file và page theo mức cần thiết.
5. Thứ tự dữ liệu, partition cùng những metadata được dùng.
6. Truy vấn, projection và predicate kiểm tra.
7. Số đo ghi, đọc, CPU, bộ nhớ, byte và cache.
8. Kết quả đối soát nội dung và tương thích.
9. Chi phí rewrite, bảo trì cùng điều kiện xem lại.

Không cần quản lý thủ công mọi page. Mục tiêu là hiểu và kiểm soát những quyết định có ảnh hưởng thực tế đến sản phẩm dữ liệu.

## 16. Những nhầm lẫn cần tránh

| Nhầm lẫn | Cách hiểu phù hợp hơn |
| --- | --- |
| Encoding và compression là một | Một phần biểu diễn giá trị, phần kia giảm byte theo codec |
| Plain nghĩa là không nén | Dữ liệu plain vẫn có thể được compression |
| Dictionary dùng chung toàn dataset | Phạm vi và fallback phụ thuộc định dạng cùng writer |
| Row group là một file hoặc một task | Đây là những đơn vị khác nhau |
| Row group càng lớn luôn tốt | Có đánh đổi thống kê, bộ nhớ, overhead và phân bố |
| Chọn ba trong hai mươi cột luôn đọc 15% byte | Độ rộng cùng nén của cột có thể rất khác |
| Filter trả ít dòng nghĩa là I/O ít | Có thể vẫn phải đọc nhiều page hoặc group |
| Có min/max nghĩa là mọi nhóm có thể bỏ đúng theo ý muốn | Cần predicate, metadata và reader phù hợp |
| Page index là bắt buộc và mọi reader đều dùng | Nó là khả năng phải kiểm tra ở writer và reader |
| Tệp nhỏ nhất là lựa chọn nhanh nhất | Cần đo CPU, ghi, đọc và workload |
| Đọc trực tiếp tệp đủ để xác nhận bảng lakehouse | Còn có snapshot, metadata và biểu diễn thay đổi |

## 17. Bài tập tự đánh giá

Một file có tám row group, mỗi group chứa 80 MiB compressed. Có mười cột và để đơn giản giả định mỗi cột đóng góp 8 MiB mỗi group. Truy vấn trả hai cột, dùng một cột thứ ba để lọc. Thống kê hợp lệ cho phép bỏ sáu group. Chưa tính metadata hoặc những cơ chế khác.

Hãy trả lời:

1. Đọc toàn bộ dữ liệu tương ứng bao nhiêu MiB?
2. Nếu chỉ column pruning, cần xét bao nhiêu MiB theo giả định?
3. Nếu dùng thêm row-group pruning, còn bao nhiêu MiB?
4. Vì sao con số này chưa phải byte hoặc thời gian thực tế chắc chắn?
5. Nếu mọi group có cùng min/max rộng, phần tối ưu nào mất lợi ích?
6. Khi đổi codec làm file nhỏ hơn nhưng truy vấn chậm hơn, cần xem những số đo nào?

**Gợi ý tự đối chiếu:** toàn bộ là `8 × 80 = 640 MiB`. Ba cột cần dùng trên mọi group là `8 × 3 × 8 = 192 MiB`. Sau bỏ sáu group, còn `2 × 3 × 8 = 48 MiB`. Đây là mô hình lý tưởng chưa tính metadata, range read, cache, cột bổ sung và khả năng reader; thời gian còn có CPU cùng các phép toán khác. Min/max rộng có thể làm row-group pruning không bỏ được nhóm, trong khi column pruning vẫn có lợi. Khi đổi codec, cần xem mức đọc, CPU giải nén/giải mã, ghi, cấu hình, bố trí thực tế cùng workload chứ không chỉ kích thước file cuối.
