# Hợp nhất tệp và các kiểu khuếch đại đọc, ghi, không gian

Trong hệ thống dữ liệu lớn hơn RAM, dữ liệu thường được chia thành các tệp đã sắp xếp trên SSD hoặc HDD. Khi có cập nhật mới, hệ thống có thể ghi chúng thành các run/SSTable mới rồi **hợp nhất (merge/compaction)** nhiều tệp theo thứ tự khóa. Hợp nhất giúp loại bỏ phiên bản cũ, tombstone đã hết tác dụng và giảm số tệp cần kiểm tra khi đọc. Tuy nhiên, nó cũng đọc và ghi lại dữ liệu, tạo ra ba loại chi phí quan trọng: **read amplification** (khuếch đại đọc), **write amplification** (khuếch đại ghi) và **space amplification** (khuếch đại không gian).

Bài thuộc chương **Dữ liệu ngoài bộ nhớ** của module **COMPUTER_SCIENCE_DATA_STRUCTURES**. Module xây nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; đồng thời phân tích bất biến và độ phức tạp thời gian/bộ nhớ để lựa chọn cấu trúc phù hợp. Bài này tập trung vào mô hình I/O theo block, merge nhiều run đã sắp xếp, compaction trong LSM-tree, cách đo ba hệ số khuếch đại, và trade-off giữa leveled compaction với tiered compaction. Ta cũng xét vai trò của tombstone, snapshot, index và Bloom filter khi tối ưu đường đọc.

## 1. Vì sao hệ thống phải hợp nhất tệp?

Một hệ thống lưu trữ kiểu LSM-tree thường nhận ghi nhanh vào bộ nhớ (memtable) và log tuần tự. Khi memtable đầy, hệ thống sắp xếp dữ liệu rồi flush thành một SSTable bất biến trên đĩa. Các lần flush tiếp theo tạo thêm SSTable.

~~~text
Ghi mới
  |
  v
WAL + Memtable (RAM)
  |
  | flush khi đầy
  v
SSTable A     SSTable B     SSTable C
     \           |           /
      \          |          /
       +------ compaction --+
                  |
                  v
          SSTable mới gọn hơn
~~~

Nếu không hợp nhất, một khóa có thể xuất hiện trong nhiều SSTable ở các thời điểm khác nhau. Khi đọc, hệ thống phải kiểm tra nhiều nơi và chọn phiên bản mới nhất. Các file cũ cũng chiếm dung lượng dù một phần nội dung đã bị ghi đè hoặc xóa.

Compaction đọc nhiều file đầu vào theo thứ tự khóa, hợp nhất chúng thành file đầu ra mới, rồi chỉ sau khi đầu ra đã được cài đặt an toàn mới loại bỏ file cũ. Nó giảm số run và có thể loại bỏ dữ liệu lỗi thời, nhưng tạo thêm I/O ngoài lượng ghi logic mà ứng dụng yêu cầu.

## 2. Mô hình I/O ngoài bộ nhớ

Khi dữ liệu lớn hơn RAM, chi phí quan trọng thường là số lần chuyển block giữa bộ nhớ chính và thiết bị lưu trữ.

Dùng các ký hiệu:

- N: số bản ghi hoặc phần tử cần xử lý.
- M: dung lượng RAM có thể dành cho thuật toán.
- B: số phần tử trong một block I/O.
- k: số run đã sắp xếp cần hợp nhất.
- L: số tầng lưu trữ hoặc mức compaction trong một thiết kế LSM.

Đọc tuần tự B phần tử trong một block thường hiệu quả hơn thực hiện B lần đọc ngẫu nhiên nhỏ. Vì vậy, thuật toán ngoài bộ nhớ cố gắng:
- Đọc và ghi theo block lớn, tuần tự.
- Giữ một phần dữ liệu đang hoạt động trong RAM.
- Hợp nhất nhiều run trong một lượt.
- Hạn chế số lần dữ liệu phải đi qua thiết bị lưu trữ.

Trong mô hình I/O, ta đếm block transfer thay vì chỉ đếm phép so sánh CPU. Một thuật toán có ít phép tính nhưng đọc ngẫu nhiên rất nhiều block vẫn có thể chậm.

## 3. Sorted run và SSTable

**Sorted run** là một chuỗi bản ghi đã được sắp xếp theo khóa. **SSTable** (Sorted String Table) là một dạng file bất biến chứa các bản ghi được sắp xếp, thường có thêm:
- Index để tìm block có thể chứa khóa.
- Bloom filter để kiểm tra nhanh khả năng file có chứa khóa.
- Metadata về min/max key, checksum và vị trí block.
- Compression theo block.
- Sequence number hoặc timestamp để phân biệt các phiên bản.

SSTable thường bất biến sau khi tạo. Khi dữ liệu thay đổi, hệ thống ghi run mới rồi dùng compaction để hợp nhất. Tính bất biến giúp đọc an toàn và đơn giản hóa cache, checksum, nhưng khiến cập nhật và xóa phải được biểu diễn qua phiên bản mới hoặc tombstone.

## 4. Hợp nhất hai run đã sắp xếp

Với hai run A và B đã sắp xếp tăng dần, merge dùng hai con trỏ:
1. So sánh phần tử đầu chưa xử lý của A và B.
2. Đưa phần tử nhỏ hơn vào output.
3. Tăng con trỏ tương ứng.
4. Khi một run hết, nối phần còn lại của run kia.

~~~text
A = [1, 4, 7, 12]
B = [2, 4, 8, 10]

So sánh hai đầu:
1 < 2  -> lấy 1
4 > 2  -> lấy 2
4 = 4  -> lấy một bản theo quy tắc ổn định
...

Output = [1, 2, 4, 4, 7, 8, 10, 12]
~~~

Merge hai run có tổng N phần tử tốn O(N) thời gian CPU và O(N) không gian output nếu tạo mảng mới. Nếu ghi output tuần tự ra file, bộ nhớ RAM phụ có thể chỉ cần các buffer block đầu vào và đầu ra.

## 5. K-way merge bằng heap

Compaction thường cần hợp nhất k run, không chỉ hai run. Có thể dùng min-heap chứa phần tử hiện tại của mỗi run:
1. Đọc phần tử đầu của mỗi run và đưa vào heap.
2. Lấy phần tử nhỏ nhất, ghi ra output.
3. Đọc phần tử kế tiếp từ chính run vừa lấy và đưa vào heap.
4. Lặp đến khi heap rỗng.

Với tổng N phần tử:
- Mỗi phần tử được đưa vào và lấy khỏi heap một lần.
- Heap có tối đa k phần tử.
- CPU cost là O(N log k).
- Bộ nhớ heap là O(k), ngoài các block buffer.

Đây là cách merge nhiều run theo thứ tự toàn cục mà không cần nạp tất cả dữ liệu vào RAM.

## 6. Ví dụ Python: hợp nhất nhiều run

Đoạn mã dưới đây minh họa k-way merge trên các iterator đã sắp xếp. Mỗi iterator chỉ cần cung cấp phần tử tiếp theo; output được yield dần nên không cần giữ toàn bộ kết quả trong RAM.

~~~python
import heapq


def merge_sorted_runs(runs):
    heap = []

    for run_id, run in enumerate(runs):
        iterator = iter(run)
        try:
            first = next(iterator)
        except StopIteration:
            continue
        heapq.heappush(heap, (first, run_id, iterator))

    while heap:
        value, run_id, iterator = heapq.heappop(heap)
        yield value

        try:
            following = next(iterator)
        except StopIteration:
            continue

        heapq.heappush(heap, (following, run_id, iterator))


runs = [
    [1, 4, 7, 12],
    [2, 4, 8, 10],
    [0, 5, 9],
]

assert list(merge_sorted_runs(runs)) == [
    0, 1, 2, 4, 4, 5, 7, 8, 9, 10, 12
]
~~~

Ví dụ giả định mỗi run đã được sắp xếp tăng dần và các giá trị có thể so sánh được. Với dữ liệu ngoài bộ nhớ, iterator thực tế đọc từng block từ file; cần cấp buffer đủ cho mỗi run đang mở và một buffer output.

## 7. Giới hạn fan-in và số lượt merge

Không thể mở vô hạn run cùng lúc. Nếu RAM có M byte, block có B byte, và cần một buffer đầu vào cho mỗi run cùng một buffer đầu ra, fan-in k phải thỏa gần đúng:

\[
(k+1)B\le M.
\]

Bỏ qua metadata, ta có k tối đa xấp xỉ M/B - 1. Trong thực tế cần dành RAM cho heap, index, compression buffer, file descriptor và các hoạt động khác, nên fan-in an toàn thấp hơn giới hạn lý thuyết.

Nếu có R run ban đầu, mỗi lượt merge gộp tối đa k run, số lượt xấp xỉ:

\[
\lceil\log_k R\rceil.
\]

Tăng k có thể giảm số lượt đọc/ghi toàn bộ dữ liệu, nhưng làm tăng số buffer, heap operations và file descriptor. Fan-in cần được chọn theo cả RAM lẫn chi phí I/O của thiết bị.

## 8. External merge sort

External merge sort sắp xếp dữ liệu lớn hơn RAM theo hai giai đoạn:

1. **Run generation:** đọc các chunk vừa RAM, sắp xếp trong RAM rồi ghi mỗi chunk thành một sorted run.
2. **Merge passes:** hợp nhất nhiều run theo từng lượt cho đến khi còn một run đã sắp xếp.

Nếu RAM chứa M phần tử và block có B phần tử, có thể tạo các run ban đầu dài khoảng M. Mỗi lượt merge có fan-in khoảng M/B - 1 nếu dành một block cho mỗi run và một block output.

Số lượt merge có bậc:

\[
O\left(\log_{M/B}(N/B)\right).
\]

Số block I/O tổng thể có bậc:

\[
O\left(\frac{N}{B}\log_{M/B}\frac{N}{B}\right),
\]

với giả định N lớn hơn M và mô hình block I/O chuẩn. Hệ số cụ thể phụ thuộc cách tạo run, fan-in, buffering và việc có tính lượt đọc/ghi ban đầu hay không.

## 9. LSM-tree: ghi nhanh, hợp nhất về sau

LSM-tree (Log-Structured Merge-tree) tổ chức dữ liệu thành nhiều vùng:
- Memtable trong RAM nhận cập nhật.
- WAL ghi tuần tự để phục hồi memtable sau crash.
- Flush tạo SSTable bất biến.
- Compaction hợp nhất SSTable ở các tầng.

~~~text
              Writes
                 |
                 v
          WAL + Memtable
                 |
               Flush
                 v
             L0 files
                 |
              Compact
                 v
             L1 files
                 |
              Compact
                 v
             L2 files
                 |
                ...
~~~

Một khóa có thể có nhiều phiên bản ở các tầng. Khi đọc, hệ thống cần tìm phiên bản mới nhất còn hiệu lực. Compaction gộp các run có vùng khóa chồng lấn, giữ phiên bản cần thiết và bỏ bản cũ khi an toàn.

LSM-tree chuyển một phần chi phí cập nhật thành các lần ghi tuần tự và compaction nền. Nó thường phù hợp workload ghi nhiều, nhưng hiệu năng đọc và write amplification phụ thuộc cấu hình compaction.

## 10. Read amplification: một truy vấn phải kiểm tra bao nhiêu dữ liệu?

**Read amplification** mô tả lượng công việc đọc vật lý so với lượng dữ liệu logic mà ứng dụng cần.

Có nhiều cách đo, cần ghi rõ metric:
- **File/run amplification:** số SSTable hoặc run phải kiểm tra cho một point lookup.
- **Block/I/O amplification:** số block hoặc số lần đọc vật lý cho một truy vấn.
- **Byte read amplification:** số byte đọc từ storage chia cho số byte dữ liệu logic trả về.

Với point lookup trong LSM-tree, một khóa có thể không có trong memtable và có thể nằm ở một trong nhiều SSTable. Nếu không có index hoặc filter hữu ích, hệ thống có thể phải kiểm tra nhiều file và đọc nhiều block.

Read amplification cao làm tăng latency, đặc biệt khi truy cập ngẫu nhiên trên HDD hoặc khi cache miss trên SSD.

## 11. Giảm read amplification

Các kỹ thuật phổ biến:

- **Compaction:** giảm số run/file cần kiểm tra và loại phiên bản cũ.
- **Bloom filter:** nếu filter trả “chắc chắn không có”, bỏ qua file; false positive chỉ làm thêm lookup, không được có false negative nếu filter được cập nhật đúng.
- **Index và sparse index:** định vị block có thể chứa khóa thay vì quét toàn file.
- **Block cache:** giữ block thường dùng trong RAM.
- **Partitioning và key-range metadata:** chỉ mở các file có miền khóa có thể chứa truy vấn.
- **Leveled compaction:** giữ ít file chồng lấn hơn trong các level đã compact.

Các kỹ thuật có trade-off. Bloom filter và index chiếm thêm không gian; cache cần RAM; compaction làm tăng ghi; partitioning có thể tạo skew nếu khóa phân bố không đều.

## 12. Write amplification: ghi vật lý so với ghi logic

**Write amplification (WA)** thường được đo bằng:

\[
WA=\frac{\text{bytes written to storage}}{\text{logical bytes written by application}}.
\]

Phạm vi đo phải được ghi rõ. Một số benchmark tính WAL, flush và compaction; số khác chỉ tính bytes do compaction ghi hoặc chỉ tính host writes mà thiết bị báo cáo.

Ví dụ trong một khoảng đo:
- 100 MB dữ liệu logic ứng dụng cập nhật.
- 100 MB WAL được ghi.
- 100 MB SSTable được flush.
- Compaction ghi thêm 400 MB.

Nếu tính cả WAL, tổng bytes ghi là 600 MB, nên WA = 6x. Nếu metric chỉ tính SSTable flush và compaction, WA = 5x. Hai con số khác nhau vì phạm vi đo khác nhau, không nhất thiết có một con số duy nhất đúng cho mọi báo cáo.

WA cao làm tăng I/O, tiêu thụ băng thông, gây write stall và tăng lượng ghi lên SSD, có thể ảnh hưởng tuổi thọ thiết bị.

## 13. Vì sao compaction tạo write amplification?

Khi một SSTable được compact qua nhiều level, các bản ghi còn sống có thể được ghi lại nhiều lần. Dữ liệu mới được flush một lần, sau đó có thể đi qua L1, L2 và các level sâu hơn.

~~~text
Ứng dụng ghi 1 MB
       |
       v
Flush: ghi 1 MB
       |
       v
L1 compaction: ghi lại một phần
       |
       v
L2 compaction: ghi lại một phần
       |
       v
L3 compaction: ghi lại một phần
~~~

Tổng bytes compaction có thể lớn hơn nhiều lần bytes logic. Mức WA phụ thuộc:
- Số level và size ratio.
- Leveled hay tiered compaction.
- Mức độ overlap của key ranges.
- Tỷ lệ dữ liệu bị ghi đè/xóa trước khi compact.
- Compression và kích thước record.
- Chính sách chọn file và tốc độ compaction.

Compaction có thể giảm read/space amplification nhưng phải trả bằng write amplification.

## 14. Leveled compaction và tiered compaction

Hai chiến lược thường gặp:

**Leveled compaction**
- Mỗi level sau L0 thường có các file với key range không chồng lấn nhau trong cùng level.
- Khi compact một file, hệ thống hợp nhất nó với các file overlap ở level kế tiếp.
- Point lookup thường cần kiểm tra ít file hơn.
- Dữ liệu có thể bị rewrite nhiều lần khi đi qua các level, nên WA thường cao hơn.

**Tiered compaction** (còn gọi size-tiered trong một số hệ thống)
- Giữ nhiều sorted runs cùng cấp hoặc cùng kích thước.
- Khi đủ số run, hợp nhất chúng thành run lớn hơn.
- Ít rewrite dữ liệu hơn trong một số workload, nên WA thường thấp hơn.
- Có thể tồn tại nhiều run chồng lấn hơn, làm tăng read amplification và space amplification.

| Thuộc tính | Leveled | Tiered |
| --- | --- | --- |
| File overlap trong level | Thường thấp ở level đã compact | Có thể nhiều run overlap |
| Read amplification | Thường thấp hơn | Thường cao hơn |
| Write amplification | Thường cao hơn | Thường thấp hơn |
| Space amplification | Thường thấp hơn | Có thể cao hơn |
| Mục tiêu | Đọc ổn định, ít file cần tra | Giảm ghi lại dữ liệu |
| Trade-off | Tốn I/O compaction | Tốn đọc và giữ nhiều run |

Đây là xu hướng chung, không phải bất đẳng thức đúng trong mọi cấu hình. Kết quả thực tế phụ thuộc size ratio, fan-in, workload, cache và cách implementation xử lý L0.

## 15. Space amplification: dung lượng vật lý so với dữ liệu sống

**Space amplification (SA)** có thể đo bằng:

\[
SA=\frac{\text{physical bytes occupied}}{\text{logical bytes of live data}}.
\]

Physical bytes có thể bao gồm:
- Các phiên bản cũ chưa được compaction loại bỏ.
- Tombstone.
- Index, Bloom filter và metadata.
- Padding, block slack hoặc file chưa được lấp đầy.
- Snapshot hoặc backup được giữ lại trong phạm vi đo.

Logical live data là dữ liệu hiện còn hiệu lực theo semantics ứng dụng. Khi báo cáo SA, cần thống nhất có tính WAL, snapshot, backup và free space của filesystem hay không.

Ví dụ ứng dụng có 10 GB dữ liệu sống nhưng các SSTable, index và phiên bản cũ chiếm 16 GB thì SA = 1,6x theo phạm vi đo đó.

## 16. Tombstone, phiên bản cũ và snapshot

Trong LSM-tree, xóa thường không xóa ngay byte khỏi SSTable cũ. Hệ thống ghi một **tombstone** để đánh dấu khóa đã bị xóa. Khi đọc, tombstone mới hơn che khuất giá trị cũ hơn.

Compaction chỉ được bỏ tombstone khi chắc chắn không còn bản ghi cũ hơn nào ở file hoặc level chưa được xét có thể xuất hiện lại. Nếu bỏ tombstone quá sớm, một giá trị cũ có thể “sống lại”.

Snapshot hoặc transaction đang đọc dữ liệu tại một thời điểm cũ có thể cần phiên bản cũ. Vì vậy, compaction phải giữ các version còn nhìn thấy được bởi snapshot đang hoạt động. Chỉ khi không còn reader/snapshot cần chúng, các version cũ mới có thể được loại bỏ an toàn.

Tombstone và version retention làm tăng space amplification tạm thời, nhưng là cần thiết để giữ semantics đọc/xóa chính xác.

## 17. Quan hệ giữa ba loại amplification

Ba hệ số liên hệ với nhau nhưng không thể thay thế cho nhau:

~~~text
Compaction nhiều hơn
   |              \
   v               v
Read amplification giảm
   |
   +----> Space amplification có thể giảm

Nhưng compaction ghi lại dữ liệu:
   |
   v
Write amplification tăng
~~~

Một hệ thống có thể tối ưu read amplification bằng compaction tích cực, nhưng khi đó write amplification và I/O nền tăng. Ngược lại, trì hoãn compaction có thể giảm ghi tức thời nhưng giữ nhiều file và version, làm tăng read/space amplification.

Mục tiêu không phải luôn ép cả ba về 1x. Mục tiêu là chọn điểm cân bằng theo workload và SLA:
- Workload đọc nhiều: ưu tiên read latency, có thể chấp nhận thêm compaction.
- Workload ghi nhiều: giảm rewrite, chấp nhận nhiều run hơn hoặc tăng latency đọc.
- Storage hạn chế: kiểm soát version retention, tombstone và space amplification.
- Thiết bị có giới hạn endurance: theo dõi host writes và write amplification.

## 18. Đo lường và chẩn đoán trong hệ thống thật

Để đo chính xác, hãy thu thập counter trong cùng một khoảng thời gian và thống nhất phạm vi:

| Metric | Cách đo gợi ý | Dấu hiệu cần điều tra |
| --- | --- | --- |
| Logical write bytes | Bytes ứng dụng gửi | Làm mẫu số cho WA |
| WAL bytes | Bytes ghi vào log | Xác định có tính WAL không |
| Flush bytes | Bytes SSTable mới | Chi phí flush |
| Compaction bytes read/written | Bytes đọc/ghi bởi compaction | Phần rewrite dữ liệu |
| Point lookup files checked | Số file ứng viên mỗi lookup | Read amp theo file |
| Storage bytes read | Bytes đọc vật lý | Read amp theo byte |
| Live logical bytes | Kích thước dữ liệu còn hiệu lực | Mẫu số cho SA |
| Physical disk bytes | Dung lượng file thực tế | Tử số cho SA |
| Pending compaction bytes | Nợ compaction | Nguy cơ write stall hoặc read amp tăng |

Một chẩn đoán có hệ thống:
1. Xác định metric đang tăng là read, write hay space amplification.
2. Kiểm tra số run/SSTable, kích thước level và mức overlap.
3. Kiểm tra Bloom filter false positive, index hit rate và cache hit rate.
4. Kiểm tra compaction throughput so với tốc độ ghi mới.
5. Kiểm tra snapshot cũ hoặc tombstone đang ngăn việc thu hồi version.
6. Thay đổi một tham số mỗi lần và so sánh latency, throughput, bytes read/written và dung lượng.

Không so sánh hai báo cáo WA nếu một bên tính WAL còn bên kia không. Cũng không so sánh read amplification theo số file với read amplification theo bytes như thể đó là cùng một metric.

## 19. Chọn chiến lược merge và compaction theo workload

| Workload | Hướng lựa chọn thường phù hợp |
| --- | --- |
| Ghi liên tục, đọc ít | Tiered/size-tiered có thể giảm rewrite |
| Point lookup nhiều, latency đọc chặt | Leveled compaction và Bloom filter/index phù hợp |
| Range scan lớn | SSTable được sắp xếp, block đọc tuần tự và merge hợp lý |
| Dữ liệu có nhiều lần ghi đè | Compaction có thể loại version cũ khi an toàn |
| Snapshot đọc lâu | Cần giữ version; dự kiến space amplification tăng |
| SSD endurance là giới hạn | Theo dõi host writes, WAL và compaction write bytes |
| RAM hạn chế | Chọn fan-in và số buffer phù hợp M/B |
| Nợ compaction tăng liên tục | Tăng năng lực compaction hoặc điều chỉnh ingest/strategy |

Không có một chiến lược compaction tối ưu cho mọi hệ thống. Cần dựa trên tỷ lệ đọc/ghi, kích thước key range, phân bố cập nhật, thời gian sống của snapshot, ngân sách RAM và đặc tính thiết bị.

## 20. Câu hỏi tự kiểm tra và quy trình lựa chọn

### Câu hỏi tự kiểm tra

1. Vì sao hệ thống LSM tạo nhiều SSTable?
2. Sorted run và SSTable khác nhau ở điểm nào?
3. Merge hai run đã sắp xếp dùng hai con trỏ như thế nào?
4. K-way merge dùng heap để hợp nhất k run ra sao?
5. Vì sao fan-in bị giới hạn bởi M/B?
6. External merge sort có số lượt merge phụ thuộc đại lượng nào?
7. Read amplification có thể đo theo file, block và byte như thế nào?
8. Bloom filter giảm read amplification nhưng có thể tạo loại sai số nào?
9. Write amplification được tính bằng tỷ số nào?
10. Vì sao phải ghi rõ có tính WAL và flush trong metric WA không?
11. Compaction tạo write amplification bằng cách nào?
12. Leveled và tiered compaction đánh đổi read và write ra sao?
13. Space amplification tính trên dữ liệu vật lý và dữ liệu sống như thế nào?
14. Vì sao tombstone không thể bị xóa ngay khi một compaction nhìn thấy nó?
15. Snapshot cũ ảnh hưởng đến việc loại version và space amplification ra sao?
16. Vì sao giảm read amplification thường có thể làm tăng write amplification?
17. Làm thế nào phân biệt compaction debt với cache miss?
18. Khi nào nên ưu tiên leveled compaction, tiered compaction hoặc tăng fan-in?

### Quy trình lựa chọn

1. Đo tỷ lệ đọc/ghi và loại truy vấn (point lookup hay range scan).
2. Định nghĩa rõ read, write và space amplification theo metric cụ thể.
3. Xác định ngân sách RAM M, block B, số run k và số file có thể mở.
4. Chọn k-way merge để đọc/ghi tuần tự, đồng thời giữ fan-in trong giới hạn buffer.
5. Chọn leveled nếu cần giảm số file overlap và read amplification; cân nhắc tiered nếu write amplification là nút thắt.
6. Dùng Bloom filter và index để tránh đọc file/block chắc chắn không chứa khóa.
7. Giữ tombstone/version cho đến khi snapshot và các level liên quan không còn cần chúng.
8. Theo dõi compaction backlog, bytes read/written, lookup files checked và disk usage.
9. Điều chỉnh compaction dựa trên workload đo được, không chỉ dựa vào một hệ số.

**Ghi nhớ:** Merge kết hợp các sorted runs/SSTables thành run mới, thường bằng k-way merge để đọc và ghi theo block. Read amplification đo lượng file/block/byte phải đọc cho dữ liệu logic cần lấy; write amplification đo bytes ghi vật lý so với bytes ghi logic; space amplification đo dung lượng vật lý so với dữ liệu sống. Leveled compaction thường giảm đọc và không gian nhưng tăng rewrite; tiered compaction thường giảm rewrite nhưng giữ nhiều run hơn. Tombstone và snapshot quyết định khi nào version cũ có thể bị loại bỏ an toàn. Luôn định nghĩa phạm vi đo trước khi so sánh các con số amplification.

