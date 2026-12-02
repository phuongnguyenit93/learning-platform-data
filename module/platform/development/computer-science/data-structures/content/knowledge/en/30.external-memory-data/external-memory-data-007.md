# SSTable, chỉ mục khối và bộ lọc khóa

Khi dữ liệu lớn hơn RAM, một lần đọc ngẫu nhiên từ SSD hoặc đĩa có thể đắt hơn rất nhiều phép so sánh trong CPU. Cấu trúc dữ liệu ngoài bộ nhớ vì thế phải giảm số lần I/O, gom nhiều bản ghi vào block và tránh đọc block khi có thể kết luận khóa không tồn tại. **SSTable (Sorted String Table)** là một tệp dữ liệu bất biến chứa các bản ghi đã sắp xếp; chỉ mục khối giúp tìm vùng chứa khóa, còn **Bloom filter** giúp loại nhanh những tệp chắc chắn không có khóa đó.

Một SSTable thường được tạo bằng cách sắp xếp dữ liệu trong bộ nhớ rồi ghi thành các block liên tiếp. Mỗi block chứa nhiều bản ghi, chỉ mục thưa ánh xạ khóa đại diện sang vị trí block, và bộ lọc Bloom trả lời câu hỏi “chắc chắn không có” hoặc “có thể có”. Khi nhiều SSTable cùng tồn tại trong một LSM-tree, thứ tự phiên bản, tombstone và compaction quyết định cách tìm giá trị mới nhất.

Bài thuộc chương **Dữ liệu ngoài bộ nhớ** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; đồng thời học bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để lựa chọn cấu trúc phù hợp. Bài này tập trung vào **SSTable, chỉ mục khối và bộ lọc khóa**, gồm bố cục tệp, đường đọc/ghi, sparse index, Bloom filter, range scan và compaction.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao dữ liệu ngoài bộ nhớ cần tối ưu số lần I/O.
2. Mô tả SSTable như một tệp bất biến chứa bản ghi đã sắp xếp.
3. Phân biệt data block, block index, filter block và footer.
4. Tìm block ứng viên bằng sparse index.
5. Giải thích Bloom filter và phân biệt false positive với false negative.
6. Tính số bit và số hash tối ưu của Bloom filter.
7. Mô tả đường đọc point lookup qua nhiều SSTable.
8. Hiểu tombstone và quy tắc chọn phiên bản mới nhất.
9. Thực hiện range scan trên một hoặc nhiều SSTable.
10. Giải thích compaction và tác động của nó tới I/O, dung lượng và write amplification.
11. Cài đặt mô hình SSTable nhỏ với block index và Bloom filter trong Python.
12. Chọn block size, filter false-positive rate và chính sách cache theo workload.

## 2. Vì sao cần cấu trúc dữ liệu ngoài bộ nhớ?

Nếu toàn bộ dữ liệu nằm trong RAM, truy cập một phần tử thường là thao tác bộ nhớ. Khi dữ liệu nằm trên SSD hoặc đĩa, chương trình phải đọc một block từ thiết bị lưu trữ. Một lần I/O ngẫu nhiên có độ trễ lớn hơn nhiều so với phép so sánh khóa trong RAM.

Mục tiêu của cấu trúc ngoài bộ nhớ là:

- Đọc nhiều bản ghi trong một lần I/O bằng cách gom chúng vào block.
- Giữ chỉ mục đủ nhỏ để có thể ở trong RAM.
- Tránh I/O chắc chắn không cần thiết bằng filter.
- Ghi dữ liệu theo vùng lớn, tuần tự để tận dụng băng thông thiết bị.
- Duy trì khả năng tìm kiếm và quét theo thứ tự.

Một thiết kế tốt tối ưu số block phải đọc, không chỉ số phép so sánh CPU.

## 3. SSTable là gì?

**SSTable** là tệp dữ liệu bất biến, trong đó các bản ghi được sắp xếp theo khóa. SSTable thường được tạo bằng cách flush một memtable đã sắp xếp ra đĩa. Sau khi hoàn tất, tệp không được sửa tại chỗ; cập nhật tiếp theo tạo dữ liệu mới ở memtable hoặc SSTable khác.

Ví dụ:

```text
SSTable A
apple  -> 12
berry  ->  8
cherry -> 17
grape  ->  4
orange ->  9
```

Vì khóa có thứ tự, ta có thể dùng binary search trên chỉ mục, tìm block chứa một khoảng khóa, hoặc quét tuần tự các bản ghi trong một khoảng.

SSTable thường là thành phần của **LSM-tree (Log-Structured Merge-tree)**. LSM-tree gom ghi vào RAM, flush thành các tệp SSTable bất biến rồi định kỳ merge các tệp để kiểm soát số lượng phiên bản và chi phí đọc.

## 4. Một SSTable thường gồm những phần nào?

Bố cục logic phổ biến:

```text
+--------------------------------------------------+
| Header: format version, comparator, properties  |
+--------------------------------------------------+
| Data block 0                                     |
+--------------------------------------------------+
| Data block 1                                     |
+--------------------------------------------------+
| Data block 2                                     |
+--------------------------------------------------+
| ...                                              |
+--------------------------------------------------+
| Index block: separator key -> block handle      |
+--------------------------------------------------+
| Filter block: Bloom filter(s)                   |
+--------------------------------------------------+
| Metaindex / properties                           |
+--------------------------------------------------+
| Footer: offsets, lengths, checksum, magic       |
+--------------------------------------------------+
```

Các phần chính:

- **Data blocks:** chứa bản ghi key-value đã sắp xếp.
- **Block index:** chỉ ra block có thể chứa một khóa hoặc khoảng khóa.
- **Filter block:** lưu Bloom filter hoặc filter theo partition.
- **Metaindex/properties:** lưu metadata như số entry, comparator, min/max key, thống kê.
- **Footer:** chứa vị trí và độ dài các block metadata cùng thông tin nhận dạng định dạng.

Đây là bố cục khái niệm. Định dạng thực tế khác nhau giữa RocksDB, LevelDB và các storage engine khác; checksum, compression type và block trailer có thể được đặt theo cách riêng.

## 5. Data block và kích thước block

Data block gom nhiều bản ghi liên tiếp theo thứ tự khóa. Khi block đạt ngưỡng kích thước mục tiêu, writer kết thúc block hiện tại và bắt đầu block mới.

Ví dụ:

```text
Block 0: apple, apricot, avocado
Block 1: banana, berry, blueberry
Block 2: cherry, coconut, cranberry
Block 3: grape, kiwi, orange
```

Kích thước block là một tham số thiết kế. Block lớn:

- Giảm số entry trong index.
- Có thể tăng hiệu quả nén.
- Đọc range scan hiệu quả hơn vì mỗi I/O mang nhiều dữ liệu.
- Nhưng point lookup có thể đọc nhiều byte không cần thiết.

Block nhỏ:

- Giảm lượng dữ liệu đọc thừa khi tìm một khóa.
- Tăng số entry trong index và số lần I/O khi quét dài.
- Có thể làm tăng metadata và overhead mỗi block.

Các hệ thống thường chọn block vài KiB tới vài chục KiB tùy thiết bị, compression và workload; không có một kích thước tối ưu cho mọi trường hợp.

## 6. Sparse block index

Không cần lưu một entry index cho mọi bản ghi. **Sparse index** lưu khóa đại diện cho mỗi block, thường là khóa đầu tiên hoặc một separator key, cùng block handle (offset và length).

Ví dụ:

```text
Index trong RAM:
apple  -> block 0, offset 0
banana -> block 1, offset 4096
cherry -> block 2, offset 8192
grape  -> block 3, offset 12288
```

Khi tìm khóa blueberry, ta tìm entry lớn nhất có separator key không vượt quá blueberry. Entry đó dẫn tới block 1. Sau đó đọc block và tìm chính xác khóa trong block.

Nếu mỗi block có trung bình b bản ghi và SSTable có N bản ghi, index có khoảng N/b entry thay vì N entry. Index nhỏ hơn nhiều và thường có thể giữ trong RAM.

## 7. Tìm block bằng binary search

Giả sử index lưu khóa đầu tiên của mỗi block theo thứ tự tăng. Với khóa q:

1. Tìm vị trí i = upper_bound(first_keys, q) - 1.
2. Nếu i âm, q nhỏ hơn khóa đầu tiên; chắc chắn không có.
3. Đọc block i.
4. Tìm chính xác q trong block bằng scan hoặc binary search nếu block có index nội bộ.

Mã giả:

```text
FIND_BLOCK(q):
    i = upper_bound(index.first_keys, q) - 1
    if i < 0:
        return NOT_FOUND
    return index.block_handle[i]
```

Nếu index đã nằm trong RAM, bước tìm block tốn O(log(N/b)) phép so sánh CPU và không cần I/O cho index. Sau đó thường cần một data-block I/O để kiểm tra khóa.

Trong format thực tế, separator key có thể là khóa lớn nhất của block trước hoặc một khóa rút gọn nằm giữa hai block. Điều quan trọng là quy tắc separator phải bảo đảm không bỏ sót block có thể chứa q.

## 8. Point lookup trong một SSTable

Đường đọc một khóa trong một SSTable:

```text
query key
    |
    v
Bloom filter?
  /       \
NO       MAYBE
 |          |
ABSENT      v
       Sparse index
            |
            v
         Data block
            |
            v
      Exact key search
            |
       value / absent
```

Bloom filter được kiểm tra trước để tránh đọc block khi khóa chắc chắn không tồn tại. Nếu filter trả về MAYBE, sparse index xác định block ứng viên. Cuối cùng, data block được đọc và kiểm tra khóa chính xác.

Bloom filter không thay thế index: filter không cho biết khóa nằm ở đâu. Index cũng không thay thế filter: index vẫn có thể dẫn tới một block phải đọc dù khóa không tồn tại trong tệp.

## 9. Bloom filter là gì?

**Bloom filter** là cấu trúc xác suất dùng để kiểm tra membership. Với một khóa q, nó trả lời:

- **Definitely absent:** khóa chắc chắn không được thêm vào filter.
- **Possibly present:** khóa có thể đã được thêm; cần kiểm tra dữ liệu thật.

Bloom filter có thể trả false positive: báo MAYBE cho khóa không tồn tại. Với filter được xây dựng và đọc đúng, nó không trả false negative: khóa đã được thêm phải được báo MAYBE.

Bloom filter không lưu khóa gốc và không thể liệt kê các khóa. Nó chỉ dùng một bit array cùng một số hàm hash.

## 10. Cách Bloom filter hoạt động

Giả sử bit array có m bit, ban đầu tất cả bằng 0. Ta dùng k hàm hash:

\[
h_1(x),h_2(x),\ldots,h_k(x)
\]

Mỗi hash trả về vị trí trong [0,m). Khi thêm khóa x, đặt tất cả các bit tại những vị trí đó thành 1.

Khi kiểm tra q:

1. Tính cùng k vị trí hash.
2. Nếu có ít nhất một bit bằng 0, q chắc chắn chưa được thêm.
3. Nếu tất cả bit đều bằng 1, q có thể đã được thêm.

```text
Add(key):
  hash positions -> 2, 5, 9
  bit[2] = bit[5] = bit[9] = 1

Check(query):
  positions -> 2, 5, 9
  all bits are 1 -> MAYBE

Check(other):
  positions -> 2, 4, 9
  bit[4] is 0 -> DEFINITELY ABSENT
```

Nhiều khóa có thể dùng chung một bit. Vì vậy, việc tất cả bit bằng 1 không chứng minh khóa đã được thêm; các khóa khác có thể đã đặt những bit đó.

## 11. False positive và false negative

| Kết quả filter | Khóa thực sự có | Ý nghĩa |
|---|---|---|
| MAYBE | Có | True positive |
| ABSENT | Không | True negative |
| MAYBE | Không | False positive |
| ABSENT | Có | False negative, không được xảy ra với filter hợp lệ |

False positive chỉ gây thêm một lần tra index/data block. Nó không làm sai giá trị trả về vì SSTable vẫn phải kiểm tra khóa chính xác.

False negative nguy hiểm hơn: hệ thống có thể bỏ qua một SSTable đang chứa giá trị mới nhất và trả về dữ liệu cũ. Do đó, filter cần được xây từ đúng tập key, serialize/deserialize nhất quán, kiểm tra checksum và gắn với đúng SSTable hoặc partition.

## 12. Xác suất false positive

Với n khóa được thêm, m bit và k hàm hash độc lập, xác suất một bit vẫn bằng 0 sau khi thêm n khóa xấp xỉ:

\[
\left(1-\frac{1}{m}\right)^{kn}
\approx e^{-kn/m}.
\]

Xác suất false positive xấp xỉ:

\[
p\approx\left(1-e^{-kn/m}\right)^k.
\]

Khi chọn k tối ưu:

\[
k\approx\frac{m}{n}\ln 2.
\]

Số bit tối ưu cho xác suất false positive mục tiêu p:

\[
m\approx-\frac{n\ln p}{(\ln 2)^2}.
\]

Đây là mô hình xấp xỉ với giả định hash phân bố tốt. Triển khai thực tế có thể dùng double hashing để sinh k vị trí từ hai hash nền thay vì gọi k hàm hash độc lập.

## 13. Ví dụ chọn Bloom filter

Giả sử một SSTable có n=1.000.000 khóa và muốn false-positive rate p=1%:

\[
m\approx-\frac{10^6\ln(0.01)}{(\ln2)^2}
\approx9.585.058\text{ bits}.
\]

Tương đương khoảng 1,20 MB theo đơn vị thập phân, chưa tính header và metadata. Số hash tối ưu:

\[
k\approx\frac{m}{n}\ln2\approx6,64,
\]

nên có thể chọn k=7.

Nếu muốn false-positive rate thấp hơn, cần nhiều bit hơn cho mỗi khóa. Đổi lại, filter lớn hơn chiếm RAM/cache và tốn thời gian hash hơn.

## 14. Chọn false-positive rate theo workload

Bloom filter đặc biệt hữu ích khi có nhiều point lookup thất bại, ví dụ kiểm tra một khóa có tồn tại trong nhiều SSTable hay không.

- Nếu workload có nhiều miss, filter tốt giúp tránh nhiều random I/O.
- Nếu hầu hết lookup đều hit, filter ít giúp tiết kiệm I/O vì hệ thống vẫn phải đọc dữ liệu.
- Nếu RAM hạn chế, filter quá lớn có thể đẩy block index hoặc block cache ra khỏi cache.
- Nếu storage có độ trễ cao, giảm false positive có thể đáng giá hơn chi phí RAM.

Không nên chọn p chỉ theo một con số mặc định. Hãy đo tỷ lệ hit/miss, số SSTable được kiểm tra trên mỗi lookup, chi phí I/O và dung lượng RAM dành cho filter.

## 15. Bloom filter không hỗ trợ xóa trực tiếp

Bloom filter chuẩn chỉ bật bit từ 0 lên 1. Khi xóa một khóa, không thể tắt các bit của khóa đó vì chúng có thể đang được khóa khác dùng chung. Tắt bit sẽ tạo false negative.

Các lựa chọn:

- Với SSTable bất biến, không xóa từng khóa khỏi filter; tạo filter mới khi tạo SSTable mới.
- Dùng Counting Bloom filter nếu cần xóa động; mỗi vị trí lưu bộ đếm thay vì một bit, nhưng tốn bộ nhớ hơn và cần tránh counter overflow.
- Dùng Cuckoo filter hoặc cấu trúc approximate membership khác nếu workload cần insert/delete.

Trong LSM-tree, xóa thường được ghi thành tombstone trong memtable/SSTable mới. Bloom filter của SSTable cũ vẫn phản ánh các key vật lý trong tệp cũ cho tới khi compaction loại chúng.

## 16. Nhiều SSTable trong LSM-tree

Một key có thể xuất hiện trong nhiều SSTable vì dữ liệu được ghi nhiều lần theo thời gian. Hệ thống phải tìm phiên bản mới nhất:

```text
Memtable (newest)
      |
      v
L0 SSTable A (newer)
L0 SSTable B
      |
      v
L1 SSTable C
L1 SSTable D
      |
      v
Older levels
```

Đường đọc thường kiểm tra memtable trước, sau đó các immutable memtable và SSTable theo thứ tự có khả năng chứa phiên bản mới nhất. Bloom filter giúp bỏ qua các SSTable chắc chắn không có key.

Trong L0, các tệp có thể chồng lấn key range nên một lookup có thể phải kiểm tra nhiều tệp. Ở level được tổ chức không chồng lấn, key range giúp chọn tối đa một SSTable ứng viên cho mỗi level.

## 17. Internal key và thứ tự phiên bản

Storage engine thường không chỉ lưu user key. Nó lưu **internal key** gồm user key, sequence number và loại record:

```text
internal_key = (user_key, sequence_number, value_type)

Ví dụ:
("account:7", 105, VALUE)
("account:7",  98, VALUE)
("account:7",  91, DELETION)
```

Với cùng user key, sequence number lớn hơn là phiên bản mới hơn. Comparator thường sắp user key tăng dần và sequence number giảm dần để các phiên bản mới xuất hiện trước trong nhóm khóa.

Bloom filter có thể được xây theo user key hoặc internal key tùy thiết kế. Nếu filter dùng user key, nó phù hợp cho câu hỏi “tệp có bất kỳ phiên bản nào của key này không?”. Nếu dùng internal key, quy tắc tạo filter và truy vấn phải khớp chính xác với comparator.

## 18. Tombstone và xóa khóa

Trong LSM-tree, xóa thường được biểu diễn bằng một tombstone thay vì sửa/xóa bản ghi ở các tệp cũ:

```text
SSTable mới:
("user:42", seq=120, DELETION)

SSTable cũ:
("user:42", seq=105, VALUE, "Lan")
```

Khi đọc user:42, tombstone có sequence mới hơn thắng giá trị cũ. Hệ thống phải dừng việc tìm giá trị cũ và trả về “không tồn tại”.

Không thể bỏ tombstone ngay khi compact hai tệp nếu vẫn có SSTable cũ hơn ở level khác chứa giá trị. Chỉ có thể loại tombstone khi hệ thống chứng minh không còn bản ghi cũ nào có thể làm sống lại khóa, đồng thời các snapshot/transaction cần lịch sử đó đã an toàn.

## 19. Compaction

**Compaction** merge nhiều SSTable đã sắp xếp thành một hoặc nhiều SSTable mới. Quá trình thường dùng k-way merge:

1. Mở iterator của từng tệp đầu vào.
2. Dùng min-heap chọn internal key nhỏ nhất tiếp theo.
3. Gộp các bản ghi theo comparator.
4. Xử lý phiên bản cũ và tombstone theo sequence/policy.
5. Ghi dữ liệu đầu ra thành các block mới.
6. Tạo lại block index, Bloom filter và metadata.
7. Sau khi output hoàn tất và được công bố, bỏ các input file theo quy trình an toàn.

Compaction giảm số tệp cần kiểm tra khi đọc và loại dữ liệu cũ không còn cần thiết. Đổi lại, nó đọc và ghi lại dữ liệu, tạo **write amplification** và tiêu thụ I/O nền.

## 20. Block index và filter block trong LSM

Block index và Bloom filter giải quyết hai câu hỏi khác nhau:

| Thành phần | Câu hỏi | Kết quả |
|---|---|---|
| Bloom filter | Tệp/partition có thể chứa key không? | Absent hoặc Maybe |
| Sparse block index | Nếu có thể chứa, block nào cần đọc? | Block handle |
| Data block | Bản ghi chính xác có tồn tại không? | Value, tombstone hoặc absent |

Trong tệp lớn, filter có thể được chia theo partition để chỉ tải filter của vùng khóa cần tìm. Một top-level index tìm partition; filter cục bộ và index khối bên trong partition tiếp tục thu hẹp phạm vi.

Nếu toàn bộ filter block hoặc index quá lớn, chúng cũng cần tổ chức phân cấp và cache. Không thể giả định mọi metadata luôn nằm trong RAM.

## 21. Prefix compression và restart points

Các khóa liền kề trong block thường có chung tiền tố. Thay vì lưu lại toàn bộ khóa, format có thể lưu:

- Độ dài tiền tố chung với khóa trước.
- Phần hậu tố khác biệt.
- Value và metadata của entry.

Ví dụ:

```text
account:1001
account:1002
account:1003

Prefix length + suffix:
0  "account:1001"
11 "2"
11 "3"
```

Prefix compression giảm dung lượng, nhưng muốn giải mã entry ở giữa block phải biết khóa trước đó. Vì vậy, block thường chèn **restart point** định kỳ: tại restart point, khóa được lưu đầy đủ. Khi tìm kiếm, hệ thống binary search restart keys rồi decode một đoạn ngắn tới entry mục tiêu.

Restart interval nhỏ giúp tìm nhanh hơn nhưng tăng dung lượng. Interval lớn nén tốt hơn nhưng phải decode nhiều entry hơn.

## 22. Compression, checksum và block cache

Data block có thể được nén bằng codec như Snappy, LZ4 hoặc Zstandard tùy hệ thống. Nén giảm I/O và dung lượng, nhưng tăng CPU decode. Block trailer thường chứa compression type và checksum để phát hiện dữ liệu hỏng.

Block cache giữ các block đã đọc trong RAM:

- Bloom filter giảm lần đọc block chắc chắn không có key.
- Block cache giảm I/O lặp lại cho block đã được đọc.
- Sparse index giúp tìm block nhanh.

Filter và cache bổ trợ nhau. Filter không thay thế cache; cache không loại được lần đọc đầu tiên của block chưa có trong cache.

Checksum phải được kiểm tra theo đúng format trước khi tin dữ liệu. Nếu block hoặc filter hỏng, hệ thống cần báo lỗi corruption hoặc khôi phục theo cơ chế storage; không được âm thầm coi một filter lỗi là “absent” vì có thể bỏ sót dữ liệu.

## 23. Range scan qua một SSTable

Vì SSTable đã sắp xếp, range scan [a,b) có thể:

1. Dùng sparse index tìm block chứa a.
2. Đọc block đó và các block tiếp theo.
3. Bỏ qua key nhỏ hơn a trong block đầu.
4. Dừng khi gặp key lớn hơn hoặc bằng b.

Nếu có k kết quả và block chứa dữ liệu liên tục, chi phí gồm một lần tìm index trong RAM, số I/O tỷ lệ với số block kết quả và chi phí decode các entry được đọc.

Bloom filter thường ít hữu ích cho range scan lớn vì hệ thống đã phải đọc các block trong khoảng. Nó hữu ích hơn cho point lookup hoặc kiểm tra các key rời rạc.

## 24. Range scan qua nhiều SSTable

Khi nhiều SSTable chứa các đoạn khóa chồng lấn, mỗi tệp cung cấp một iterator đã sắp xếp. Hệ thống dùng min-heap để lấy key kế tiếp nhỏ nhất từ các iterator:

```text
Iterator A: a, d, g, k
Iterator B: b, d, h, m
Iterator C: c, f, i, n

Min-heap merge:
a, b, c, d, d, f, g, h, i, k, m, n
```

Trong LSM có versioning, khi nhiều iterator trả cùng user key, hệ thống cần chọn sequence mới nhất và áp dụng tombstone. Các bản ghi cũ hơn không được phát ra như kết quả độc lập.

Với f iterator đầu vào và k bản ghi đầu ra, merge heap thường tốn O(k log f) phép so sánh, ngoài chi phí I/O và decode block.

## 25. Phân tích chi phí I/O

Gọi:

- N là số bản ghi trong SSTable.
- b là số bản ghi trung bình mỗi block.
- M≈N/b là số block.
- P là kích thước một block trên thiết bị.

Nếu sparse index nằm trong RAM:

- Tìm block: O(log M) phép so sánh CPU.
- Point lookup sau filter positive: thường một data-block I/O.
- Bloom negative: có thể kết luận absent mà không đọc data block.
- Range scan k bản ghi: đọc các block liên tiếp chứa kết quả, xấp xỉ O(1+k/b) block I/O khi dữ liệu nằm liên tục.

Nếu index không nằm trong RAM, cần thêm I/O để đọc index hoặc các tầng index. Đây là lý do các hệ thống có thể dùng index phân cấp, cache và partitioning.

Trong mô hình external-memory với block chứa B phần tử, tìm kiếm trên B-tree thường cần O(log_B N) I/O. SSTable dùng index thưa nằm trong RAM có thể tìm block ứng viên với ít I/O, nhưng phải tính số SSTable cần kiểm tra và chi phí compaction.

## 26. Bloom filter giúp giảm point-read như thế nào?

Giả sử một point lookup phải xét T SSTable có key range phù hợp. Không có filter, hệ thống có thể phải đọc tới T data block để xác minh miss. Với Bloom filter false-positive rate p, mỗi tệp thực sự không chứa khóa chỉ gây một lần đọc giả với xác suất xấp xỉ p.

Nếu tất cả T tệp đều không có khóa và filter độc lập gần đúng, số block đọc giả kỳ vọng là:

\[
E[\text{false reads}]\approx T\cdot p.
\]

Ví dụ T=20 và p=1%, số false read kỳ vọng là 0,2 block thay vì 20 block nếu không có filter. Đây là mô hình đơn giản; cache, partition filters, key-range pruning và tương quan hash làm chi phí thực tế khác đi.

Nếu lookup là hit, ít nhất một SSTable thực sự chứa key và filter của tệp đó phải trả MAYBE. Các tệp cũ hơn có thể được bỏ qua nếu đã tìm được phiên bản mới nhất và quy tắc version cho phép dừng.

## 27. Bloom filter theo SSTable hay theo partition?

| Thiết kế | Ưu điểm | Đánh đổi |
|---|---|---|
| Một filter cho toàn SSTable | Đơn giản, dễ quản lý | Có thể phải tải filter lớn |
| Filter theo partition | Chỉ đọc filter vùng cần thiết | Cần top-level index và nhiều metadata |
| Filter theo block | Loại miss chi tiết hơn | Metadata/filter overhead lớn hơn |

Filter theo partition phù hợp khi SSTable rất lớn và truy vấn tập trung vào một vùng key. Filter theo block có thể hữu ích với block rất lớn hoặc dữ liệu phân bố đặc biệt, nhưng cần tính tổng overhead để tránh filter chiếm quá nhiều dung lượng.

## 28. Thiết kế định dạng block đơn giản

Một định dạng minh họa cho mỗi record:

```text
key_length   : uint32 big-endian
value_length : uint32 big-endian
key_bytes    : key_length bytes
value_bytes  : value_length bytes
```

Các record được nối tiếp nhau trong block. Block handle gồm offset và length trong data section. Sparse index lưu first_key của block và handle tương ứng.

Đây là format giáo dục dễ đọc. Production format thường bổ sung prefix compression, restart array, varint length, compression, checksum, version và comparator metadata.

## 29. Cài đặt Python tham khảo: Bloom filter

Đoạn code dùng BLAKE2b để tạo hai hash nền, sau đó double hashing sinh k vị trí. Số bit được làm tròn tới số nguyên tố kế tiếp để bước hash thứ hai khác 0 có thể đi qua toàn bộ vị trí của filter. Đây là implementation tham khảo để hiểu false positive và cách dùng filter; production system cần format ổn định, hash seed/version rõ ràng và kiểm tra checksum khi lưu filter xuống đĩa.

```python
import hashlib
import math
import struct


def next_prime(number):
    if number <= 2:
        return 2
    candidate = number if number % 2 else number + 1
    while True:
        divisor = 3
        is_prime = True
        while divisor * divisor <= candidate:
            if candidate % divisor == 0:
                is_prime = False
                break
            divisor += 2
        if is_prime:
            return candidate
        candidate += 2


class BloomFilter:
    def __init__(self, expected_items, false_positive_rate=0.01):
        if (not isinstance(expected_items, int)
                or isinstance(expected_items, bool)
                or expected_items < 0):
            raise ValueError("expected_items must be non-negative")
        if not 0 < false_positive_rate < 1:
            raise ValueError("false_positive_rate must be between 0 and 1")

        self.expected_items = expected_items
        self.false_positive_rate = false_positive_rate

        if expected_items == 0:
            self.bit_count = 8
            self.hash_count = 1
        else:
            bits = (
                -expected_items * math.log(false_positive_rate)
                / (math.log(2) ** 2)
            )
            self.bit_count = next_prime(max(8, math.ceil(bits)))
            self.hash_count = max(
                1,
                round((self.bit_count / expected_items) * math.log(2)),
            )

        self.bits = bytearray((self.bit_count + 7) // 8)

    def _positions(self, key):
        if not isinstance(key, bytes):
            raise TypeError("BloomFilter keys must be bytes")

        digest = hashlib.blake2b(key, digest_size=16).digest()
        first, second = struct.unpack(">QQ", digest)
        second %= self.bit_count
        if second == 0:
            second = 1

        for i in range(self.hash_count):
            yield (first + i * second) % self.bit_count

    def add(self, key):
        for position in self._positions(key):
            self.bits[position >> 3] |= 1 << (position & 7)

    def might_contain(self, key):
        for position in self._positions(key):
            mask = 1 << (position & 7)
            if not (self.bits[position >> 3] & mask):
                return False
        return True


filter_ = BloomFilter(expected_items=1_000_000, false_positive_rate=0.01)
filter_.add(b"user:42")

print(filter_.might_contain(b"user:42"))
# True
```

Kết quả True có nghĩa là “có thể có”; cần kiểm tra SSTable. Kết quả False có nghĩa là “chắc chắn không có”, với điều kiện filter được xây và đọc đúng.

## 30. Cài đặt Python tham khảo: SSTable có block index

Ví dụ sau xây một data section dạng bytes, chia record vào các block theo ngưỡng byte, tạo sparse index và Bloom filter. Index được giữ trong RAM để tập trung vào thuật toán; bài không triển khai serialization footer hoặc I/O hệ điều hành thực tế.

```python
from bisect import bisect_right
import struct


RECORD_HEADER = struct.Struct(">II")


def encode_record(key, value):
    if not isinstance(key, bytes) or not isinstance(value, bytes):
        raise TypeError("keys and values must be bytes")
    return RECORD_HEADER.pack(len(key), len(value)) + key + value


def iter_block(block):
    position = 0
    while position < len(block):
        if position + RECORD_HEADER.size > len(block):
            raise ValueError("truncated record header")

        key_length, value_length = RECORD_HEADER.unpack_from(
            block, position
        )
        position += RECORD_HEADER.size

        end_key = position + key_length
        end_value = end_key + value_length
        if end_value > len(block):
            raise ValueError("truncated record payload")

        key = block[position:end_key]
        value = block[end_key:end_value]
        position = end_value
        yield key, value


class SSTable:
    def __init__(self, data, index, bloom):
        self.data = data
        self.index = tuple(index)
        self.first_keys = tuple(entry[0] for entry in self.index)
        self.bloom = bloom

    @classmethod
    def build(
        cls,
        records,
        target_block_bytes=4096,
        false_positive_rate=0.01,
    ):
        if target_block_bytes <= 0:
            raise ValueError("target_block_bytes must be positive")

        items = list(records)
        previous_key = None
        for key, value in items:
            if not isinstance(key, bytes) or not isinstance(value, bytes):
                raise TypeError("keys and values must be bytes")
            if previous_key is not None and key <= previous_key:
                raise ValueError("keys must be strictly increasing")
            previous_key = key

        bloom = BloomFilter(len(items), false_positive_rate)
        data = bytearray()
        index = []
        current_block = bytearray()
        first_key = None

        def flush_block():
            nonlocal current_block, first_key
            if not current_block:
                return
            offset = len(data)
            block_length = len(current_block)
            index.append((first_key, offset, block_length))
            data.extend(current_block)
            current_block = bytearray()
            first_key = None

        for key, value in items:
            encoded = encode_record(key, value)
            if current_block and (
                len(current_block) + len(encoded) > target_block_bytes
            ):
                flush_block()

            if first_key is None:
                first_key = key
            current_block.extend(encoded)
            bloom.add(key)

        flush_block()
        return cls(bytes(data), index, bloom)

    def _block_bytes(self, block_number):
        _, offset, length = self.index[block_number]
        return self.data[offset:offset + length]

    def get(self, key):
        if not self.bloom.might_contain(key):
            return None

        block_number = bisect_right(self.first_keys, key) - 1
        if block_number < 0:
            return None

        for stored_key, value in iter_block(
            self._block_bytes(block_number)
        ):
            if stored_key == key:
                return value
            if stored_key > key:
                break
        return None

    def range_scan(self, start_key, end_key):
        if start_key >= end_key or not self.index:
            return

        block_number = bisect_right(
            self.first_keys, start_key
        ) - 1
        block_number = max(0, block_number)

        while block_number < len(self.index):
            for key, value in iter_block(
                self._block_bytes(block_number)
            ):
                if key >= end_key:
                    return
                if key >= start_key:
                    yield key, value
            block_number += 1


records = [
    (b"apple", b"12"),
    (b"berry", b"8"),
    (b"cherry", b"17"),
    (b"grape", b"4"),
    (b"orange", b"9"),
]

table = SSTable.build(records, target_block_bytes=32)
print(table.get(b"cherry"))
# b"17"
print(table.get(b"kiwi"))
# None
print(list(table.range_scan(b"berry", b"orange")))
# [(b"berry", b"8"), (b"cherry", b"17"), (b"grape", b"4")]
```

Đây là mô hình tham khảo, không phải định dạng SSTable tương thích với một storage engine cụ thể. Builder giữ toàn bộ input trong list để đơn giản hóa validation; writer sản xuất thường stream dữ liệu đã sắp xếp, ghi block trực tiếp ra file và serialize index/filter/footer.

## 31. Mở rộng lookup qua nhiều SSTable

Nếu các tệp được truyền theo thứ tự mới nhất trước, point lookup có thể kiểm tra từng tệp:

```text
GET(key):
    kiểm tra memtable mới nhất
    nếu có kết quả:
        trả kết quả

    cho mỗi SSTable theo thứ tự mới -> cũ:
        nếu key range không thể chứa key:
            tiếp tục
        nếu Bloom filter báo ABSENT:
            tiếp tục
        đọc block ứng viên và tìm key chính xác
        nếu tìm thấy VALUE:
            trả value
        nếu tìm thấy TOMBSTONE:
            trả NOT_FOUND và dừng

    trả NOT_FOUND
```

Đây là pseudocode giản lược. Hệ thống thực tế phải xét sequence number, internal-key comparator, snapshot sequence, level overlap và khả năng một tệp chứa phiên bản mới hơn. Không được chỉ dựa vào thứ tự tên file nếu metadata version không bảo đảm thứ tự đó.

## 32. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách đúng |
|---|---|---|
| Coi SSTable là tệp có thể sửa tại chỗ | Phá snapshot và index/filter | Tạo tệp mới rồi publish |
| Lưu index cho mọi entry | Index chiếm nhiều RAM | Dùng sparse block index |
| Dùng Bloom filter để xác định vị trí | Không biết block chứa key | Dùng index sau filter MAYBE |
| Coi MAYBE là chắc chắn tồn tại | Trả nhầm kết quả | Đọc block và so sánh key chính xác |
| Cho phép false negative | Bỏ qua SSTable chứa phiên bản mới | Xây/serialize filter nhất quán và kiểm tra checksum |
| Xóa bit Bloom filter khi xóa key | Có thể tạo false negative cho key khác | Dùng tombstone và tạo filter mới khi flush |
| Chọn block quá lớn | Point lookup đọc thừa nhiều byte | Đo workload và điều chỉnh block size |
| Chọn block quá nhỏ | Index lớn, range scan nhiều I/O | Cân bằng point read và sequential scan |
| Quên xử lý tombstone | Giá trị cũ sống lại | Dừng khi gặp deletion mới nhất |
| Loại tombstone quá sớm | Bản ghi cũ ở level khác xuất hiện lại | Chỉ purge khi chứng minh an toàn |
| Bỏ qua compaction write amplification | Thiết bị ghi quá nhiều | Chọn compaction policy và theo dõi write bytes |
| Tuyên bố O(1) khi select/index không ở RAM | Đánh giá sai I/O | Tính cả metadata I/O và cache |
| Không xác thực thứ tự input | Binary search trả kết quả sai | Kiểm tra comparator và ordering |
| Không checksum block/filter | Dữ liệu lỗi bị diễn giải sai | Kiểm tra checksum trước khi dùng |

## 33. Bài tập vận dụng

**Bài 1 — SSTable.** Vì sao SSTable thường bất biến sau khi được tạo?

**Gợi ý:** Bất biến giúp block index, filter và offset không bị lỗi khi dữ liệu thay đổi; update được ghi vào tệp mới.

**Bài 2 — Sparse index.** Với N=1.000.000 bản ghi và trung bình 100 bản ghi mỗi block, index có khoảng bao nhiêu entry?

**Gợi ý:** Khoảng 10.000 entry.

**Bài 3 — Block lookup.** Nếu first keys là [apple, banana, cherry, grape], khóa blueberry thuộc block nào?

**Gợi ý:** Block bắt đầu bằng banana, tức entry lớn nhất không vượt quá blueberry.

**Bài 4 — Bloom.** Bloom filter trả ABSENT có ý nghĩa gì?

**Gợi ý:** Khóa chắc chắn chưa được thêm, nếu filter hợp lệ.

**Bài 5 — False positive.** Bloom filter trả MAYBE cho một khóa không tồn tại gây hậu quả gì?

**Gợi ý:** Chỉ gây thêm một lần kiểm tra index/data block; kết quả cuối vẫn chính xác.

**Bài 6 — False negative.** Vì sao false negative có thể làm hệ thống trả về dữ liệu cũ?

**Gợi ý:** SSTable chứa phiên bản mới có thể bị bỏ qua.

**Bài 7 — Bloom sizing.** Với n=100.000 và p=1%, công thức m xấp xỉ bao nhiêu bit?

**Gợi ý:** Khoảng 958.506 bit.

**Bài 8 — Tombstone.** Vì sao tombstone mới phải che giá trị cũ trong SSTable khác?

**Gợi ý:** Nếu không, thao tác xóa bị đảo ngược bởi phiên bản cũ.

**Bài 9 — Compaction.** Vì sao compaction giảm read amplification nhưng tạo write amplification?

**Gợi ý:** Nó giảm số tệp cần tìm nhưng phải đọc và ghi lại nhiều dữ liệu.

**Bài 10 — Range scan.** Bloom filter có giúp nhiều cho range scan dài không?

**Gợi ý:** Thường ít hơn point lookup vì các block trong khoảng vốn phải được đọc.

**Bài 11 — Prefix compression.** Vì sao block cần restart points?

**Gợi ý:** Cho phép bắt đầu decode ở vị trí gần mục tiêu mà không giải mã từ đầu block.

**Bài 12 — Thiết kế.** Một workload có nhiều point miss trên hàng chục SSTable. Thành phần nào giúp giảm random I/O?

**Gợi ý:** Bloom filter với false-positive rate phù hợp, kết hợp key-range pruning và block cache.

## 34. Checklist thiết kế SSTable

Trước khi triển khai, hãy kiểm tra:

1. **Ordering:** comparator và quy tắc sắp xếp key có rõ ràng?
2. **Immutability:** file được publish sau khi ghi hoàn tất?
3. **Block size:** có đo point-read và range-scan workload?
4. **Record encoding:** length, byte order và giới hạn kích thước có rõ?
5. **Block index:** separator key có định vị đúng block?
6. **Index residency:** index có nằm trong RAM hay cần index phân cấp?
7. **Bloom sizing:** n và false-positive rate có được ước lượng đúng?
8. **Hashing:** seed, hash algorithm và format version có ổn định?
9. **No false negatives:** filter có bao phủ mọi key vật lý cần tra?
10. **Checksums:** data, index và filter có được kiểm tra?
11. **Compression:** codec và block trailer có được xác định?
12. **Prefix compression:** restart interval có phù hợp?
13. **Versioning:** internal key và sequence order có đúng?
14. **Tombstones:** quy tắc che giá trị cũ và purge có an toàn?
15. **Compaction:** có theo dõi read/write amplification?
16. **Range scan:** iterator merge có xử lý duplicate version?
17. **Cache:** block cache và filter cache có ngân sách?
18. **Observability:** có đo Bloom false-positive, block reads, cache hit và compaction bytes?

## 35. Tổng kết

**SSTable là tệp bất biến chứa các bản ghi đã sắp xếp, được chia thành data block để đọc theo đơn vị I/O.** Sparse block index ánh xạ separator key tới block handle, giúp tìm block ứng viên bằng binary search. Bloom filter trả lời nhanh “chắc chắn không có” hoặc “có thể có”; false positive chỉ gây thêm một lần đọc, còn false negative phải được ngăn chặn vì có thể làm bỏ sót phiên bản mới.

Trong LSM-tree, point lookup đi qua memtable và các SSTable có khả năng chứa key. Internal key, sequence number và tombstone quyết định phiên bản nào thắng. Compaction merge các tệp, loại phiên bản cũ khi an toàn và tạo lại block index/filter, đổi lại bằng write amplification. Prefix compression, restart points, checksum và block cache tiếp tục giảm dung lượng hoặc I/O.

Hãy chọn block size và false-positive rate theo tỷ lệ point hit/miss, range scan, RAM và độ trễ thiết bị. **Index cho biết nên đọc ở đâu; Bloom filter cho biết có đáng đọc hay không; data block mới xác nhận giá trị thực.**
