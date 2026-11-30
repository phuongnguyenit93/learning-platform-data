# So sánh B+-tree với LSM-tree theo tải tra cứu và cập nhật

## 1. Vì sao phải chọn cấu trúc dữ liệu ngoài bộ nhớ?

Khi dữ liệu lớn hơn RAM, hệ thống không thể giữ toàn bộ index và bản ghi trong bộ nhớ chính. Mỗi truy vấn có thể phải đọc các page từ SSD hoặc đĩa; mỗi cập nhật có thể ghi lại một hay nhiều page. Chi phí I/O thường lớn hơn nhiều so với phép so sánh hoặc phép tính số học trong CPU.

Hai cấu trúc chỉ mục phổ biến cho workload này là:

- **B+-tree:** cây tìm kiếm nhiều nhánh, các khóa dữ liệu nằm ở lá và lá thường được liên kết theo thứ tự. Cập nhật thường sửa page tại chỗ, được bảo vệ bằng write-ahead log (WAL).
- **LSM-tree (Log-Structured Merge-tree):** gom cập nhật trong bộ nhớ rồi ghi thành các file đã sắp xếp bất biến (SSTable); các file được hợp nhất dần qua compaction.

B+-tree thường có lợi thế khi cần point lookup và range scan ổn định, đặc biệt khi index được cache tốt. LSM-tree thường có lợi thế khi workload ghi lớn và có thể gom ghi tuần tự, nhưng phải quản lý read amplification, write amplification và compaction.

Không có cấu trúc nào thắng trong mọi tình huống. Quyết định phụ thuộc tỷ lệ đọc/ghi, kiểu truy vấn, độ trễ đuôi, kích thước dữ liệu, RAM dành cho cache và chính sách compaction.

Trong module **COMPUTER_SCIENCE_DATA_STRUCTURES**, người học xây dựng nền tảng qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; trọng tâm là bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để lựa chọn cấu trúc phù hợp. Bài thuộc chương **Dữ liệu ngoài bộ nhớ** này tập trung vào so sánh B+-tree và LSM-tree theo tải tra cứu và cập nhật.

Sau bài học, bạn có thể:

1. Giải thích mô hình I/O và vì sao page access chi phối chi phí.
2. Mô tả cấu trúc và đường đi đọc/ghi của B+-tree.
3. Mô tả memtable, SSTable, manifest và compaction trong LSM-tree.
4. Phân biệt point lookup, range scan và write-heavy workload.
5. Phân tích read, write và space amplification.
6. Giải thích vai trò của Bloom filter, tombstone và block index.
7. Chọn cấu trúc dựa trên workload và yêu cầu latency.

## 2. Mô hình external-memory và chi phí I/O

Trong mô hình external-memory đơn giản:

- N: số bản ghi.
- B: số bản ghi hoặc entry có thể chứa trong một page/block.
- M: số entry có thể giữ trong RAM.
- Một lần đọc/ghi page được tính là một I/O.

RAM có tốc độ truy cập nhanh nhưng dung lượng hữu hạn. SSD/đĩa có dung lượng lớn hơn nhưng một lần truy cập block thường đắt hơn nhiều phép toán CPU. Vì vậy, mục tiêu là giảm số page I/O và tận dụng locality.

### 2.1. Chiều cao cây và fanout

Nếu một node B+-tree có fanout trung bình F, chiều cao gần:

\[
h\approx\lceil\log_F N\rceil.
\]

F lớn vì một page có thể chứa nhiều separator key và child pointer. Do đó cây thường rất nông.

Ví dụ minh họa: page 16 KiB, mỗi separator và child reference trung bình chiếm khoảng 16 byte, fanout lý thuyết xấp xỉ một nghìn trước khi tính header, slot table và fill factor. Với N rất lớn, chỉ vài tầng có thể đủ để định vị leaf.

### 2.2. Cache thay đổi số I/O

Root và các node trên thường được giữ trong RAM. Nếu root và internal pages đã cache, point lookup có thể chỉ cần một lần đọc leaf page. Vì vậy, không nên đồng nhất chiều cao cây với số lần đọc đĩa thực tế.

### 2.3. CPU và I/O

LSM-tree có thể cần kiểm tra nhiều index/filter và merge nhiều iterator; B+-tree có thể cần page split hoặc latch. Một benchmark chỉ đếm CPU comparisons sẽ bỏ qua chi phí quan trọng nhất: page read/write, cache miss và flush/compaction.

## 3. B+-tree lưu dữ liệu như thế nào?

B+-tree là cây tìm kiếm nhiều nhánh:

- Node trong chứa separator keys và con trỏ tới child pages.
- Leaf pages chứa key và value hoặc row pointer.
- Các leaf thường được nối thành danh sách theo thứ tự khóa.
- Mỗi node có giới hạn kích thước tương ứng page/block.

~~~text
                         [ 20 | 40 ]
                       /      |      \
                      /       |       \
             [5, 9, 14] [20, 27, 35] [40, 51, 63]
                  <-------- leaf links -------->
~~~

Sơ đồ rút gọn: node gốc phân vùng khóa thành các khoảng. Các leaf chứa dữ liệu theo thứ tự và được liên kết để quét range.

### 3.1. Separator key

Separator trong node trong định hướng tìm kiếm tới child phù hợp. Tùy biến thể và quy ước triển khai, separator có thể là bản sao của khóa nhỏ nhất ở child phải hoặc một giá trị phân cách tương đương. Điều quan trọng là invariant phân vùng khóa giữa các child luôn đúng.

### 3.2. Leaf page và linked leaves

Leaf pages chứa bản ghi theo thứ tự khóa. Sau khi tìm leaf đầu tiên của một range, hệ thống có thể đi qua các leaf kế tiếp mà không quay lại root cho mỗi bản ghi.

### 3.3. Fanout và fill factor

Fanout cao làm cây nông hơn. Nhưng page phải dành chỗ cho header, slot array, key, pointer và payload. Page thường không được lấp đầy tuyệt đối để còn chỗ cho insert; fill factor ảnh hưởng dung lượng và tần suất split.

## 4. Đọc trong B+-tree

### 4.1. Point lookup

Để tìm khóa k:

1. Đọc root nếu chưa có trong cache.
2. Dùng separator keys chọn child.
3. Lặp qua các internal pages tới leaf.
4. Tìm k trong leaf page.
5. Trả value hoặc row pointer.

Chi phí worst-case theo mô hình page I/O:

\[
O(\log_F N)
\]

page reads, nếu không tính cache. Khi internal levels được cache, truy vấn có thể chỉ cần một leaf read.

### 4.2. Range scan

Để đọc các khóa trong [a, b]:

1. Tìm leaf chứa khóa đầu tiên không nhỏ hơn a.
2. Quét các entry trong leaf.
3. Theo leaf sibling pointer sang trang kế tiếp.
4. Dừng khi khóa vượt b.

Nếu kết quả chiếm K bản ghi và mỗi leaf chứa khoảng B bản ghi:

\[
O(\log_F N+K/B)
\]

page I/O, bỏ qua chi phí cache và các page không đầy. B+-tree rất phù hợp với range query vì leaf được sắp xếp và liên kết.

### 4.3. Covering index

Nếu index chứa đủ các cột cần trả về, truy vấn có thể tránh đọc data pages riêng. Đây là covering index; nó có thể giảm I/O đáng kể nhưng làm index lớn hơn và tăng chi phí cập nhật.

## 5. Cập nhật trong B+-tree

### 5.1. Insert

1. Tìm leaf page chứa vị trí của khóa.
2. Chèn entry nếu page còn chỗ.
3. Nếu page đầy, split thành hai page.
4. Thêm separator vào parent.
5. Nếu parent đầy, split tiếp lên trên.
6. Nếu root split, tạo root mới.

Insert thông thường ghi một leaf page; split có thể làm nhiều page và ancestor pages phải cập nhật. Page split có thể tạo write amplification cục bộ và phân mảnh nếu fill factor không phù hợp.

### 5.2. Delete

Delete xóa entry khỏi leaf. Nếu occupancy thấp hơn ngưỡng:

- Redistribute entry từ sibling nếu có thể.
- Merge hai sibling nếu phù hợp.
- Cập nhật separator ở parent.
- Có thể làm thay đổi cấu trúc ở các tầng trên.

Một số engine trì hoãn merge hoặc dùng cơ chế cleanup khác để tránh split/merge liên tục khi workload dao động.

### 5.3. WAL và crash recovery

B+-tree thường sửa page tại chỗ. Trước khi page dữ liệu được ghi bền vững, hệ thống ghi log đủ thông tin theo quy tắc WAL. Sau crash, recovery dùng log để redo/undo hoặc phục hồi trạng thái nhất quán.

WAL là cơ chế bảo đảm durability/recovery; bản thân B+-tree không tự cung cấp ACID nếu thiếu transaction, locking/MVCC và logging đúng.

### 5.4. Chi phí ghi

Một insert nhỏ có thể tạo random page write tới leaf và có thể split. Nếu nhiều insert nằm rải rác trong keyspace, cache và storage phải xử lý nhiều page khác nhau. Bù lại, dữ liệu được cập nhật ngay trong index và point lookup sau đó có thể đi tới một đường cây duy nhất.

Insert theo thứ tự khóa tăng dần thường tập trung nhiều hơn ở rightmost leaf và có thể tận dụng locality tốt hơn insert ngẫu nhiên. Tuy vậy, rightmost leaf có thể thành điểm nóng khi nhiều writer đồng thời; page split và WAL vẫn cần được xử lý.

## 6. LSM-tree lưu dữ liệu như thế nào?

LSM-tree tổ chức dữ liệu thành các vùng ghi mới và các file đã sắp xếp:

~~~text
             Writes
               |
               v
          WAL / log
               |
               v
        Mutable memtable
               |
        flush when full
               v
       Immutable memtable
               |
               v
       L0: SSTable files
               |
           compaction
               v
       L1, L2, ... levels
~~~

Các thành phần thường gặp:

- **WAL:** log tuần tự để khôi phục cập nhật chưa flush.
- **Memtable:** cấu trúc trong RAM nhận insert/update, thường là skip list, tree hoặc cấu trúc có thứ tự.
- **Immutable memtable:** memtable đã đóng, không nhận ghi mới và chờ flush.
- **SSTable:** file bất biến, chứa key/value được sắp xếp.
- **Manifest/version metadata:** mô tả SSTable nào thuộc level nào và phạm vi khóa của chúng.
- **Compaction:** đọc các file đã sắp xếp, merge và ghi file mới theo chính sách level/tier.

### 6.1. Write path

Một write điển hình:

1. Append record vào WAL.
2. Thêm key/value hoặc tombstone vào memtable.
3. Khi memtable đầy, chuyển nó thành immutable memtable.
4. Flush immutable memtable thành SSTable mới, thường ở Level 0.
5. Compaction hợp nhất SSTable giữa các level.

Ghi vào WAL và flush SSTable chủ yếu là sequential I/O. Điều này thường hiệu quả trên storage so với sửa rải rác nhiều page tại chỗ.

### 6.2. Update cùng key

LSM thường giữ nhiều phiên bản của cùng key ở các vùng khác nhau. Mỗi record có sequence number/timestamp hoặc thứ tự tương đương để xác định bản mới nhất. Compaction có thể loại bỏ bản cũ khi không còn snapshot nào cần nó.

## 7. Đọc trong LSM-tree

### 7.1. Point lookup

Để tìm key k, hệ thống thường kiểm tra theo thứ tự dữ liệu mới tới cũ:

1. Memtable hiện hành.
2. Các immutable memtable chưa flush.
3. SSTable ở Level 0.
4. Các level sâu hơn theo thứ tự có thể chứa key.

Nếu tìm thấy nhiều phiên bản, chọn bản có sequence number mới nhất phù hợp snapshot. Nếu một vùng mới hơn có tombstone, tombstone có thể chứng minh rằng key đã bị xóa và chặn việc trả lại value cũ từ file sâu hơn.

### 7.2. Vì sao read amplification xuất hiện?

Một key có thể không nằm trong memtable hoặc file SSTable đầu tiên được kiểm tra. Nếu dữ liệu đã phân tán qua nhiều file/level, một truy vấn phải kiểm tra nhiều metadata hoặc block trước khi kết luận.

Với leveled compaction, các level sâu thường được tổ chức sao cho phạm vi key của các SSTable trong cùng level ít chồng lấn hoặc không chồng lấn theo thiết kế. Level 0 có thể có nhiều file chồng lấn. Với tiered compaction, nhiều run ở cùng mức có thể chồng lấn nhiều hơn.

Số lần kiểm tra file không đồng nghĩa với số lần đọc đĩa: Bloom filter, block cache và index block có thể tránh I/O cho nhiều file.

### 7.3. Bloom filter

Bloom filter là cấu trúc xác suất dùng để kiểm tra một key có thể tồn tại trong một SSTable hay chắc chắn không tồn tại:

- Nếu filter trả **not present**, key chắc chắn không có trong file (với filter đúng).
- Nếu filter trả **possibly present**, file có thể chứa key; cần tra index/data block.
- False positive có thể xảy ra; false negative không được phép trong thiết kế chuẩn.

Bloom filter đặc biệt hữu ích cho negative lookup và dữ liệu nằm ở file cũ. Nó giảm số lần đọc file vô ích nhưng không thay thế index và không làm point lookup luôn O(1).

### 7.4. Block index và cache

Trong SSTable, block index ánh xạ key/range tới data block. Filter và index block thường được cache trong RAM. Nếu filter báo có thể tồn tại, hệ thống dùng index để định vị block cần đọc thay vì quét cả file.

### 7.5. Cận chi phí point lookup

Với leveled LSM, một key thường có tối đa một SSTable ứng viên trong mỗi level sâu, cộng các file L0 có thể overlap. Vì vậy số nguồn cần xét tăng theo số level và số file L0 liên quan; Bloom filter giảm số data block phải đọc nhưng không loại bỏ chi phí kiểm tra metadata. Với tiered compaction, nhiều run ở cùng tầng có thể chứa cùng key range nên số ứng viên có thể lớn hơn.

## 8. Range scan trong LSM-tree

Range query cần kết hợp nhiều nguồn dữ liệu có thứ tự:

- Memtable và immutable memtables.
- Nhiều SSTable thuộc các level khác nhau.
- Có thể có nhiều run chồng lấn ở L0 hoặc tiered levels.

Mỗi nguồn cung cấp một iterator đã sắp xếp. Hệ thống dùng k-way merge để phát ra key theo thứ tự và chọn phiên bản mới nhất của mỗi key.

### 8.1. K-way merge

Với k iterator và K kết quả, min-heap có thể chọn key nhỏ nhất tiếp theo:

- Khởi tạo heap: O(k) hoặc O(k log k), tùy cách build.
- Mỗi lần lấy phần tử và đẩy phần tử kế tiếp từ iterator đó: O(log k).
- Tổng merge CPU: O(K log k), chưa tính I/O và decode.

Nếu một range giao với nhiều SSTable, scan có thể phải mở và merge nhiều nguồn. Compaction tốt giúp giảm số nguồn cần phối hợp.

### 8.2. Ví dụ merge hai run

~~~text
Run A:  1, 4, 7, 10
Run B:  2, 4, 8, 11

Merge theo key:
        1, 2, 4, 7, 8, 10, 11

Tại key 4, phải xét sequence/version để chọn giá trị mới nhất.
~~~

### 8.3. So sánh với B+-tree

B+-tree tìm leaf đầu tiên rồi quét các leaf liền kề. LSM-tree mở nhiều iterator và merge. Vì vậy B+-tree thường có đường đi range scan đơn giản và locality tốt; LSM có thể scan hiệu quả nếu số run nhỏ, block lớn tuần tự và compaction duy trì overlap hợp lý.

Chi phí I/O range scan của LSM phụ thuộc số SSTable/block giao với khoảng truy vấn và lượng dữ liệu phải giải mã. Ngoài I/O, merge K kết quả từ k iterator có chi phí CPU xấp xỉ O(K log k). Không có một cận O(log N + K/B) cố định cho mọi LSM nếu chưa biết overlap và layout của các run.

## 9. Compaction: trái tim của LSM-tree

Compaction hợp nhất các SSTable đã sắp xếp, loại bỏ phiên bản cũ không còn cần thiết, áp dụng tombstone và ghi file mới. Đây là công việc nền nhưng có thể cạnh tranh I/O và CPU với truy vấn.

### 9.1. Leveled compaction

Trong leveled compaction:

- Mỗi level có giới hạn dung lượng.
- SSTable ở level sâu hơn thường có key ranges được tổ chức để tránh overlap trong cùng level.
- Khi một file được chọn compact, hệ thống đọc các file giao nhau ở level đích và merge chúng.
- Level sâu có tổng dữ liệu lớn hơn level trước theo size ratio T.

Ưu điểm:

- Point lookup thường kiểm tra ít file hơn ở các level sâu.
- Range scan ít phải merge các run chồng lấn hơn.
- Space amplification thường được kiểm soát tốt hơn tiered trong cấu hình phổ biến.

Nhược điểm:

- Một logical write có thể được ghi lại qua nhiều level.
- Compaction tạo nhiều I/O nền và write amplification cao hơn.

### 9.2. Tiered (size-tiered) compaction

Trong tiered compaction:

- Nhiều SSTable/run có kích thước tương đương được giữ cùng một tầng.
- Khi đủ số run, chúng được merge thành run lớn hơn ở tầng tiếp theo.

Ưu điểm:

- Thường giảm lượng ghi lại dữ liệu so với leveled.
- Hợp với workload ghi lớn và append-heavy.

Nhược điểm:

- Nhiều run có thể cùng chứa key range giống nhau.
- Point lookup và range scan có thể phải kiểm tra/merge nhiều nguồn.
- Space amplification có thể cao hơn trong một số cấu hình.

### 9.3. Không có một chính sách compaction tối ưu tuyệt đối

Leveled thường ưu tiên read amplification thấp; tiered thường ưu tiên write amplification thấp hơn. Các engine có thể dùng hybrid, universal compaction hoặc chính sách riêng theo level. Tên gọi và chi tiết cụ thể phụ thuộc sản phẩm.

## 10. Ba loại amplification

Amplification mô tả lượng công việc vật lý so với dữ liệu logic mà ứng dụng yêu cầu.

### 10.1. Write amplification (WA)

\[
WA=\frac{\text{bytes ghi vật lý}}{\text{bytes ghi logic từ ứng dụng}}.
\]

Ví dụ ứng dụng cập nhật 1 GB dữ liệu nhưng WAL, flush và compaction ghi tổng cộng 8 GB:

\[
WA=8.
\]

WA cao làm tăng write traffic, tiêu thụ băng thông storage và có thể ảnh hưởng tuổi thọ SSD.

### 10.2. Read amplification (RA)

Read amplification có thể đo theo số file/block được kiểm tra hoặc số byte đọc vật lý trên số byte logic trả về. Cần nêu rõ cách đo vì mỗi hệ thống định nghĩa metric khác nhau.

RA cao có thể làm tăng latency point lookup và chi phí merge range scan.

### 10.3. Space amplification (SA)

\[
SA=\frac{\text{physical bytes đang chiếm dụng}}{\text{bytes của dữ liệu live logic}}.
\]

Space amplification bao gồm nhiều phiên bản chưa compact, tombstone, block slack và metadata. Leveled compaction thường kiểm soát SA tốt hơn tiered, nhưng còn phụ thuộc size ratio, số level và trạng thái compaction.

### 10.4. Quan hệ đánh đổi

| Tối ưu mục tiêu | Hệ quả có thể gặp |
| --- | --- |
| Giảm WA | Giữ nhiều run hơn, RA/SA có thể tăng |
| Giảm RA | Compact thường xuyên hơn, WA có thể tăng |
| Giảm SA | Compact/cleanup nhiều hơn, tăng I/O nền |

Không nên chỉ tối ưu một chỉ số. Cần đo cả ba trên workload thực tế.

## 11. Bloom filter sizing

Với Bloom filter chuẩn, nếu có n phần tử và m bit, số hash function tối ưu gần:

\[
k=\frac{m}{n}\ln 2.
\]

False positive probability xấp xỉ:

\[
p\approx(1-e^{-kn/m})^k.
\]

Số bit trên mỗi key để đạt xác suất false positive mục tiêu p:

\[
\frac{m}{n}\approx-\frac{\ln p}{(\ln 2)^2}.
\]

Ví dụ p = 1% cần xấp xỉ 9,6 bit/key và khoảng 7 hash functions. Đây là ước lượng lý thuyết; triển khai thực tế còn phụ thuộc hash scheme, alignment và metadata.

Bloom filter lớn hơn giảm false positives nhưng dùng nhiều RAM/disk hơn. Nếu workload chủ yếu là positive lookups, lợi ích có thể thấp hơn negative-heavy workload.

## 12. Tombstone và xóa dữ liệu trong LSM

SSTable bất biến nên không thể xóa trực tiếp một record đã ghi trong file cũ. Thay vào đó, LSM ghi một **tombstone** đại diện cho thao tác xóa:

~~~text
SSTable cũ:       key=42, value="old"
Memtable mới:     key=42, TOMBSTONE

Point lookup: thấy tombstone mới hơn -> trả "not found"
Compaction: loại record cũ và tombstone khi an toàn
~~~

### 12.1. Vì sao không xóa tombstone ngay?

Nếu một SSTable sâu hơn vẫn còn bản value cũ, xóa tombstone quá sớm có thể làm value cũ xuất hiện trở lại khi lookup. Tombstone chỉ được loại khi compaction có thể chứng minh không còn bản cũ liên quan ở level/partition khác và không còn snapshot cần nhìn nó.

### 12.2. Range tombstone

Một số engine hỗ trợ tombstone cho cả khoảng khóa. Chúng giúp xóa range lớn gọn hơn, nhưng làm lookup/compaction phức tạp vì phải xét phạm vi và thứ tự phiên bản.

### 12.3. Delete trong B+-tree

B+-tree thường xóa entry khỏi leaf và cập nhật page/ancestor theo chính sách occupancy. Với MVCC, record cũ có thể còn tồn tại tạm thời cho snapshot đang đọc; vacuum/cleanup thu hồi sau. Do đó delete logic và reclaim vật lý cũng có thể khác thời điểm.

## 13. So sánh đường đi đọc và ghi

| Thao tác | B+-tree | LSM-tree |
| --- | --- | --- |
| Point lookup | Đi từ root tới leaf; internal pages có thể cache | Kiểm tra memtable và các SSTable có thể chứa key; dùng filter/index |
| Range scan | Tìm leaf đầu, đi qua leaf links | Mở nhiều iterator, merge các run theo key/version |
| Insert | Sửa leaf page, có thể split và ghi ancestor | WAL + memtable; flush SSTable; compaction nền |
| Update key có sẵn | Tìm và sửa entry/page; có thể tạo WAL/page write | Thêm phiên bản mới; bản cũ được xử lý sau |
| Delete | Xóa entry, redistribute/merge hoặc đánh dấu theo engine | Ghi tombstone; loại dữ liệu cũ khi compaction an toàn |
| Recovery | WAL và page recovery | WAL replay, manifest/version metadata và SSTable |

### 13.1. Tính ổn định của latency

B+-tree thường có đường đi point lookup dễ dự đoán theo chiều cao cây. Split, latch contention, cache miss và checkpoint vẫn có thể tạo spike.

LSM-tree có thể có latency ghi thấp khi append vào WAL/memtable, nhưng flush hoặc compaction có thể cạnh tranh I/O, CPU và bandwidth. Nếu compaction tụt lại phía sau, số file tăng và read latency có thể xấu đi.

Do đó, so sánh phải xem p95/p99 latency, không chỉ throughput trung bình.

## 14. Ví dụ k-way merge các run của LSM

Mỗi run dưới đây là danh sách record đã sắp xếp theo key. Record có dạng (key, sequence, value); value=None đại diện tombstone trong ví dụ. Giả sử sequence number xác định thứ tự mới/cũ toàn cục.

~~~python
import heapq


def merge_latest(runs):
    iterators = [iter(run) for run in runs]
    heap = []

    for run_index, iterator in enumerate(iterators):
        try:
            key, sequence, value = next(iterator)
            heapq.heappush(
                heap,
                (key, run_index, sequence, value),
            )
        except StopIteration:
            pass

    output = []
    while heap:
        current_key = heap[0][0]
        versions = []

        while heap and heap[0][0] == current_key:
            _, run_index, sequence, value = heapq.heappop(heap)
            versions.append((sequence, value))

            try:
                next_key, next_sequence, next_value = next(
                    iterators[run_index]
                )
                heapq.heappush(
                    heap,
                    (next_key, run_index, next_sequence, next_value),
                )
            except StopIteration:
                pass

        newest_sequence, newest_value = max(
            versions,
            key=lambda item: item[0],
        )
        if newest_value is not None:
            output.append((current_key, newest_value))

    return output


run_a = [(1, 2, "a"), (4, 3, "old"), (7, 1, "g")]
run_b = [(2, 4, "b"), (4, 8, None), (8, 5, "h")]

assert merge_latest([run_a, run_b]) == [
    (1, "a"),
    (2, "b"),
    (7, "g"),
    (8, "h"),
]
~~~

Key 4 có sequence 8 là tombstone nên kết quả không chứa key đó. Ví dụ minh họa nguyên tắc merge/visibility; engine thực tế còn phải xét snapshot sequence, range tombstone, comparator, duplicate versions và compaction rules.

### 14.1. Chi phí

Với k run và K key được phát ra:

- Heap chứa tối đa một head cho mỗi run.
- Mỗi lần lấy key kế tiếp cần O(log k) thao tác heap.
- CPU merge xấp xỉ O(K log k), chưa tính đọc block, giải mã và xử lý nhiều version.
- Bộ nhớ merge iterator thường O(k) ngoài buffer block.

Nếu có nhiều run, cả chi phí heap lẫn số nguồn I/O đều tăng.

## 15. Mô hình hóa point lookup

Một lookup LSM đơn giản có thể xem như kiểm tra nguồn mới trước, nguồn cũ sau:

~~~text
get(key):
  nếu key có trong mutable memtable:
      trả phiên bản phù hợp snapshot
  nếu key có trong immutable memtable:
      trả phiên bản phù hợp snapshot
  với mỗi SSTable có thể chứa key, từ mới tới cũ:
      nếu Bloom filter nói "not present":
          bỏ qua file
      dùng block index để tìm data block
      nếu có record phù hợp:
          cập nhật ứng viên mới nhất
  nếu ứng viên mới nhất là tombstone:
      trả not found
  nếu có value:
      trả value
  trả not found
~~~

Engine có thể dừng sớm nếu thứ tự nguồn và metadata chứng minh không còn phiên bản mới hơn cần xét. Với snapshot isolation, phải xét sequence number và snapshot boundary thay vì đơn giản lấy record mới nhất toàn cục.

Trong B+-tree, point lookup thường theo một đường root-to-leaf. Nếu internal pages được cache, số page read thực tế có thể gần một leaf read. Nhưng index lớn hơn RAM, cache miss hoặc tree latch contention vẫn làm tăng latency.

## 16. Đánh giá theo workload

### 16.1. Read-heavy, point lookup

B+-tree thường phù hợp khi:

- Cần point lookup có latency ổn định.
- Working set/index vừa RAM hoặc upper levels được cache.
- Update không quá dày đặc.
- Muốn tránh kiểm tra nhiều SSTable cho mỗi key.

LSM vẫn có thể phù hợp nếu Bloom filter và block cache hiệu quả, số level/run được kiểm soát và workload chủ yếu đọc các key tồn tại.

### 16.2. Read-heavy, range scan

B+-tree thường có lợi thế vì leaf pages nối theo thứ tự và range scan đi tuần tự qua các leaf.

LSM có thể phục vụ range scan tốt nếu số run ít, block index hiệu quả và compaction duy trì mức overlap thấp. Nếu phải merge nhiều nguồn, CPU và I/O có thể tăng.

### 16.3. Write-heavy, random key updates

LSM thường đáng cân nhắc vì write path chủ yếu append WAL và ghi memtable trong RAM; flush tạo SSTable tuần tự. Compaction là chi phí ghi lại dữ liệu về sau.

B+-tree vẫn có thể đạt throughput cao với buffer pool, group commit, batching và storage nhanh, nhưng random page modifications và split có thể tạo I/O phân tán.

### 16.4. Append-heavy time series

LSM thường hợp với dữ liệu append theo thời gian, nhất là khi truy vấn theo time range và block/level được thiết kế theo timestamp. B+-tree cũng phù hợp khi cần cập nhật bản ghi theo key và range scan có trật tự.

### 16.5. Workload hỗn hợp

Nếu có cả point lookup, range scan và ghi liên tục, cần benchmark theo tỷ lệ thực. Có thể điều chỉnh:

- B+-tree: page size, fill factor, cache size, batching, index coverage.
- LSM: leveled/tiered compaction, size ratio, memtable size, Bloom filter bits/key, block size và compaction bandwidth.

## 17. Leveled và tiered: chọn chính sách compaction

| Tiêu chí | Leveled | Tiered |
| --- | --- | --- |
| SSTable trong level sâu | Thường ít overlap theo key range | Có thể có nhiều run overlap |
| Point lookup | Thường kiểm tra ít file hơn | Có thể kiểm tra nhiều run |
| Range scan | Ít nguồn hơn trong level sâu | Có thể merge nhiều nguồn |
| Write amplification | Thường cao hơn | Thường thấp hơn |
| Space amplification | Thường thấp hơn | Có thể cao hơn |
| Mục tiêu phổ biến | Cân bằng đọc và dung lượng | Ưu tiên ghi throughput |

Các nhận xét là xu hướng của chính sách phổ biến, không phải bảo đảm tuyệt đối cho mọi engine. Kích thước level, số run, file overlap, compression và compaction scheduling đều ảnh hưởng kết quả.

### 17.1. Size ratio

Gọi T là size ratio giữa các level liên tiếp. Nếu mỗi level sâu lớn hơn level trước khoảng T lần, số level xấp xỉ:

\[
L\approx\left\lceil\log_T\left(\frac{N}{M}\right)\right\rceil,
\]

trong đó N là dung lượng dữ liệu trên disk và M là dung lượng memtable/đơn vị khởi đầu theo mô hình đơn giản.

T lớn có thể giảm số level nhưng tăng số dữ liệu phải merge ở mỗi lần compaction. T nhỏ tạo nhiều level hơn và có thể thay đổi write/read amplification.

### 17.2. Compaction debt

Nếu tốc độ ghi tạo SSTable nhanh hơn tốc độ compaction xử lý, backlog tích lũy. Hệ thống có thể gặp:

- Nhiều file L0 hoặc nhiều run.
- Point lookup phải kiểm tra thêm file.
- Disk space tăng do dữ liệu cũ chưa được hợp nhất.
- Compaction sau đó phải chạy mạnh hơn và cạnh tranh I/O.

Vì vậy cần theo dõi pending compaction bytes, số file mỗi level, compaction throughput và thời gian backlog tồn tại.

Khi backlog vượt ngưỡng an toàn, một số engine sẽ throttle hoặc stall write để tránh L0/file count và disk usage tăng mất kiểm soát. Đây là lý do write benchmark phải chạy đủ lâu để compaction bắt kịp, thay vì chỉ đo burst ngắn khi memtable còn chỗ.

## 18. Transactions, snapshots và durability

B+-tree và LSM-tree là cấu trúc lưu trữ/index. Tính ACID phụ thuộc thêm vào transaction manager, logging, concurrency control và recovery.

### 18.1. B+-tree

- WAL bảo vệ cập nhật page và hỗ trợ recovery.
- Locking hoặc MVCC điều phối reader/writer.
- Page split/merge phải được log và publish theo quy tắc nhất quán.
- Checkpoint giúp giới hạn lượng WAL cần replay.

### 18.2. LSM-tree

- WAL bảo vệ dữ liệu đã acknowledge nhưng chưa flush.
- Sequence number/version hỗ trợ chọn record nhìn thấy theo snapshot.
- Immutable SSTable giúp reader tiếp tục dùng file cũ trong khi compaction tạo file mới.
- Manifest/version edit phải publish nguyên tử hoặc theo protocol recovery an toàn.
- File cũ chỉ được xóa khi không còn reader/snapshot cần chúng.

### 18.3. Đọc nhất quán khi compaction

Compaction không nên làm reader mất file đang dùng. Engine thường tạo file output mới, publish metadata version mới rồi trì hoãn xóa file input đến khi reader cũ không còn tham chiếu. Đây là quản lý phiên bản file, gần với ý tưởng snapshot và structural sharing.

## 19. Chọn cấu trúc theo workload

| Workload | Lựa chọn khởi đầu | Lý do và điều cần đo |
| --- | --- | --- |
| Point lookup nhiều, cập nhật vừa phải | B+-tree | Một đường root-to-leaf; đo cache hit và leaf I/O |
| Range scan lớn, có thứ tự | B+-tree | Leaf links và locality; đo page fill và sequential scan |
| Ghi liên tục, nhiều key rải rác | LSM-tree | WAL/memtable và flush tuần tự; đo compaction WA |
| Append-only event/time series | LSM-tree | Gom ghi theo thứ tự; đo range scan qua các level |
| Negative lookup rất nhiều | LSM với Bloom filter | Filter giảm đọc file không chứa key; đo false positive |
| Đọc/ghi hỗn hợp, latency đuôi chặt | Benchmark cả hai | B+-tree split/cache và LSM compaction spike đều quan trọng |
| Dataset vừa RAM | Có thể chưa cần external-memory index | Hash/tree trong RAM có thể đủ; tính chi phí vận hành |
| Range update/delete lớn | Tùy engine và semantics | Cần xét range tombstone, page cleanup, compaction và snapshot |

### 19.1. Quy tắc lựa chọn sơ bộ

- Ưu tiên B+-tree khi truy vấn point/range cần đường đi ổn định, cập nhật không quá dày và dữ liệu có lợi từ leaf locality.
- Ưu tiên LSM khi write throughput là mục tiêu chính, dữ liệu có thể ghi theo batch và hệ thống đủ tài nguyên chạy compaction nền.
- Nếu cả hai đều có vẻ phù hợp, benchmark với phân bố key, tỷ lệ update, cache size và concurrency giống production.

### 19.2. Không quyết định chỉ bằng tỷ lệ đọc/ghi

Hai workload đều 90% đọc nhưng có thể khác nhau:

- Workload A đọc key tồn tại, working set nằm trong cache.
- Workload B thường hỏi key không tồn tại và SSTable phân tán qua nhiều level.

Bloom filter có thể giúp LSM ở B. B+-tree có thể có lợi thế ở A nếu leaf/internal pages cache tốt. Phải đo cả key hit ratio, range size và phân bố truy cập.

## 20. Tuning và vận hành

### 20.1. B+-tree

- **Page size:** page lớn tăng fanout và giảm chiều cao nhưng có thể tăng lượng dữ liệu đọc dư.
- **Fill factor:** để trống chỗ cho insert, giảm split gần hạn.
- **Buffer pool:** giữ root/internal/leaf hot pages.
- **Batching/group commit:** gộp WAL và I/O.
- **Index coverage:** thêm cột để tránh data-page lookup, đổi lại index lớn và update đắt.
- **Vacuum/cleanup:** thu hồi version/page không còn cần sau delete hoặc MVCC.

### 20.2. LSM-tree

- **Memtable size:** lớn hơn có thể giảm số lần flush và file mới, nhưng dùng thêm RAM và có thể tăng recovery time.
- **Bloom filter bits/key:** tăng RAM để giảm false positives.
- **Block size:** ảnh hưởng compression, cache và random read.
- **Compaction style:** leveled/tiered/hybrid thay đổi RA, WA và SA.
- **Compaction bandwidth:** quá thấp tạo debt; quá cao cạnh tranh foreground I/O.
- **Write buffer count:** nhiều immutable memtable giúp hấp thụ burst nhưng tăng memory pressure.
- **Compression:** giảm disk bytes nhưng dùng CPU encode/decode.

### 20.3. Theo dõi metric

| Metric | Dùng để phát hiện |
| --- | --- |
| B+-tree page split rate | Insert phân tán, fill factor hoặc page size không phù hợp |
| Buffer pool hit ratio | Working set vượt cache hoặc locality kém |
| Leaf page read/write | Chi phí point/range và cập nhật |
| LSM L0 file count | Compaction backlog hoặc flush quá nhanh |
| Pending compaction bytes | Nợ compaction |
| Bloom filter false positive rate | Filter sizing hoặc workload |
| Write amplification | Chi phí ghi vật lý so với ghi logic |
| Read amplification | Số file/block/byte phải kiểm tra |
| Space amplification | Dữ liệu cũ/tombstone/overlap chưa được thu hồi |
| p95/p99 latency | Spike do split, cache miss hoặc compaction |

## 21. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách tránh |
| --- | --- | --- |
| So sánh số phép so sánh thay vì page I/O | Đánh giá sai external-memory workload | Dùng mô hình page/block và đo I/O |
| Cho rằng B+-tree luôn đọc nhiều tầng đĩa | Bỏ qua internal pages trong cache | Đo cache hit theo từng tầng |
| Cho rằng LSM luôn ghi nhanh | Bỏ qua compaction và WAL | Đo sustained throughput khi compaction chạy |
| Chỉ xem point lookup | Bỏ qua range scan merge nhiều run | Benchmark cả range query |
| Bỏ qua Bloom filter | Ước lượng read amplification quá cao hoặc sai | Đo false positives và filter memory |
| Tin Bloom filter không có false positive | Dự đoán sai số lần đọc file | Phân biệt false positive và false negative |
| Xóa tombstone quá sớm | Value cũ có thể xuất hiện lại | Chỉ drop khi compaction chứng minh an toàn |
| Không theo dõi compaction debt | File/space/read amplification tăng dần | Theo dõi backlog và compaction throughput |
| Coi leveled luôn tốt hơn tiered | Có thể làm write amplification quá cao | Chọn theo SLA và workload |
| Không tính WAL/metadata vào I/O | Báo cáo amplification thấp giả tạo | Định nghĩa rõ phạm vi đo |
| Chỉ đo throughput trung bình | Bỏ lỡ compaction/split latency spike | Đo p95/p99 và tải sustained |
| Cho rằng B+-tree tự có ACID | Thiếu recovery/concurrency protocol | Kết hợp WAL, transaction và locking/MVCC |
| Cho rằng SSTable immutable là đủ để recovery | Bỏ qua WAL/manifest publish | Thiết kế protocol durability đầy đủ |
| Quên snapshot khi compaction | Reader có thể mất file đang đọc | Quản lý file version và deferred deletion |

## 22. Mini project: chọn index cho dịch vụ sự kiện

**Bối cảnh:** Một dịch vụ ghi hàng trăm nghìn sự kiện mỗi giây, key là event ID hoặc timestamp, đồng thời hỗ trợ tra cứu một event và đọc các sự kiện trong khoảng thời gian.

### 22.1. Yêu cầu

- Ghi bền vững trước khi xác nhận thành công.
- Hỗ trợ point lookup theo event ID.
- Hỗ trợ range scan theo timestamp.
- Có delete/retention theo thời gian.
- Đo throughput, p95/p99 latency, disk bytes và memory.
- Xác định chi phí compaction hoặc page split.

### 22.2. Hai phương án

**Phương án A — B+-tree**

- Index event ID và/hoặc timestamp.
- Dùng leaf pages để quét range.
- Dùng WAL, buffer pool và group commit.
- Theo dõi split rate, page fill, cache hit và random write I/O.

**Phương án B — LSM-tree**

- Append event vào WAL và memtable.
- Flush SSTable theo thứ tự key.
- Dùng Bloom filter cho point lookup.
- Dùng leveled hoặc tiered compaction.
- Theo dõi pending compaction, write amplification, L0 files và range merge cost.

### 22.3. Ma trận thử nghiệm

Thử ít nhất các workload:

1. 95% point read, 5% update.
2. 50% point read, 50% insert.
3. 90% append, 10% range scan.
4. Negative lookup chiếm 50% point queries.
5. Burst write rồi idle để xem compaction catch-up.
6. Retention delete theo time range.

Giữ cùng dataset, key distribution, concurrency, cache budget và storage device.

### 22.4. Tiêu chí hoàn thành

Project đạt yêu cầu khi báo cáo:

- Throughput và p50/p95/p99 latency.
- Số page/file/block đọc cho point và range query.
- Write/read/space amplification.
- Peak RAM và disk footprint.
- Hành vi khi burst write và compaction backlog.
- Lý do chọn B+-tree, LSM hoặc hybrid cho từng SLA.

## 23. Bài tập tự luyện và gợi ý

### Bài 1 — External-memory

Vì sao số page I/O thường quan trọng hơn số phép so sánh CPU khi dữ liệu lớn hơn RAM?

**Gợi ý:** Một lần đọc block từ storage đắt hơn nhiều phép toán trong RAM.

### Bài 2 — Fanout

Vì sao B+-tree có thể rất nông dù chứa nhiều bản ghi?

**Gợi ý:** Mỗi node chứa nhiều separator và child pointer nên fanout lớn.

### Bài 3 — Point lookup B+-tree

Point lookup trong B+-tree đi qua những phần nào?

**Gợi ý:** Root, internal pages, leaf page.

### Bài 4 — Range scan B+-tree

Vì sao linked leaves hữu ích cho range query?

**Gợi ý:** Sau khi tìm leaf đầu tiên, có thể quét các leaf tiếp theo theo thứ tự.

### Bài 5 — Page split

Khi leaf page đầy và insert thêm key, B+-tree làm gì?

**Gợi ý:** Split page và đẩy separator lên parent.

### Bài 6 — WAL

WAL giải quyết vấn đề gì khi B+-tree sửa page tại chỗ?

**Gợi ý:** Recovery sau crash và bảo đảm log được ghi trước data page.

### Bài 7 — Memtable

Memtable trong LSM-tree nằm ở đâu và nhận thao tác gì?

**Gợi ý:** Trong RAM; nhận insert/update/delete mới.

### Bài 8 — SSTable

SSTable có đặc điểm quan trọng nào?

**Gợi ý:** File bất biến, chứa record đã sắp xếp theo key.

### Bài 9 — Flush

Khi memtable đầy, dữ liệu đi đâu?

**Gợi ý:** Immutable memtable rồi flush thành SSTable.

### Bài 10 — Compaction

Compaction thực hiện những việc gì?

**Gợi ý:** Merge SSTable, xử lý version/tombstone và ghi file mới.

### Bài 11 — Read amplification

Vì sao point lookup LSM có thể kiểm tra nhiều file?

**Gợi ý:** Một key có thể nằm ở memtable hoặc nhiều SSTable/level.

### Bài 12 — Bloom filter

Bloom filter trả not present có ý nghĩa gì?

**Gợi ý:** Key chắc chắn không có trong file nếu filter được xây đúng.

### Bài 13 — False positive

Bloom filter false positive gây hậu quả gì?

**Gợi ý:** Hệ thống đọc/kiểm tra thêm một file dù key không có.

### Bài 14 — Tombstone

Vì sao LSM cần tombstone thay vì xóa ngay record trong SSTable?

**Gợi ý:** SSTable bất biến; tombstone che bản cũ cho tới khi compaction an toàn.

### Bài 15 — Write amplification

Ứng dụng ghi 2 GB nhưng storage ghi tổng 10 GB. WA là bao nhiêu?

**Gợi ý:** 5.

### Bài 16 — Leveled compaction

Leveled compaction thường tối ưu khía cạnh nào?

**Gợi ý:** Giảm overlap/read amplification, đổi lại write amplification cao hơn.

### Bài 17 — Tiered compaction

Tiered compaction thường có lợi thế gì?

**Gợi ý:** Giảm lượng ghi lại dữ liệu, phù hợp workload ghi lớn.

### Bài 18 — Range scan LSM

Vì sao LSM phải merge nhiều iterator?

**Gợi ý:** Dữ liệu nằm trong nhiều memtable/SSTable đã sắp xếp.

### Bài 19 — Snapshot

Khi compaction tạo SSTable mới, vì sao chưa thể xóa file cũ ngay?

**Gợi ý:** Reader/snapshot cũ có thể vẫn đang tham chiếu file cũ.

### Bài 20 — Chọn cấu trúc

Một hệ thống ghi liên tục, key phân tán, có nhiều batch insert và chấp nhận compaction nền. Cấu trúc nào đáng thử trước?

**Gợi ý:** LSM-tree; vẫn phải đo read amplification, compaction debt và p99 latency.

## 24. Checklist và tổng kết

Trước khi chọn B+-tree hay LSM-tree, hãy kiểm:

1. **Data size:** dữ liệu và index có vượt RAM?
2. **I/O model:** page/block size và số I/O thực tế là bao nhiêu?
3. **Read mix:** point lookup, negative lookup hay range scan chiếm ưu thế?
4. **Write mix:** insert, update, delete hay append-only?
5. **Key distribution:** key ngẫu nhiên, tăng dần hay có hotspot?
6. **Cache:** root/internal pages, filters và block index có nằm trong RAM?
7. **B+-tree:** fanout, fill factor, split rate và buffer pool hit ratio?
8. **LSM:** memtable size, số SSTable/run và overlap theo level?
9. **Bloom:** bits/key và false positive rate?
10. **Compaction:** leveled, tiered hay hybrid; backlog có tăng?
11. **Amplification:** đã đo WA, RA và SA với định nghĩa rõ?
12. **Delete:** tombstone/page cleanup có an toàn với snapshot?
13. **Range scan:** có phải merge nhiều nguồn hoặc đi qua leaf pages?
14. **Durability:** WAL, manifest và recovery protocol có đáp ứng SLA?
15. **Concurrency:** locking/MVCC và file/page lifecycle có an toàn?
16. **Latency:** đã đo p50/p95/p99 dưới tải sustained và burst?
17. **Resources:** RAM cache, CPU compression và I/O compaction có đủ?
18. **Operations:** có metric để phát hiện split, cache miss và compaction debt?

### Những điểm cần nhớ

- B+-tree lưu dữ liệu theo thứ tự trong leaf pages; internal nodes dẫn đường và linked leaves hỗ trợ range scan.
- B+-tree point lookup cần O(log_F N) page I/O trong worst case nếu không tính cache; upper levels thường được cache.
- B+-tree cập nhật page tại chỗ, có thể split/merge và cần WAL/recovery.
- LSM ghi vào WAL/memtable, flush thành SSTable bất biến và merge bằng compaction.
- LSM có thể đạt write throughput cao nhờ ghi tuần tự, nhưng compaction tạo write amplification.
- Point lookup LSM có thể kiểm tra nhiều nguồn; Bloom filter giúp bỏ qua file chắc chắn không chứa key.
- Range scan LSM merge nhiều iterator; số run/overlap ảnh hưởng CPU và I/O.
- Tombstone che record cũ và chỉ được loại khi compaction chứng minh an toàn.
- Leveled thường giảm read amplification; tiered thường giảm write amplification hơn.
- Quyết định phải xét read/write mix, range scan, cache, WA/RA/SA, compaction debt và p95/p99 latency.

**Kết luận:** B+-tree phù hợp khi cần truy vấn theo thứ tự với đường point lookup và range scan ổn định, còn LSM-tree phù hợp khi muốn gom nhiều cập nhật thành ghi tuần tự và có thể trả chi phí compaction nền. B+-tree chuyển chi phí sang page split, random writes và WAL; LSM chuyển một phần chi phí ghi sang read amplification, write amplification và space amplification. Bloom filter, checkpoint, cache và chính sách compaction có thể thay đổi đáng kể kết quả. Hãy chọn theo workload thực tế, đo cả I/O, CPU, bộ nhớ và latency đuôi, rồi mới quyết định cấu trúc cho hệ thống.
