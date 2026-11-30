# Lập bảng quyết định theo khối lượng dữ liệu, bộ nhớ và tải thao tác

Chọn cấu trúc dữ liệu là một quyết định về workload và tài nguyên. Cần biết có bao nhiêu phần tử, mỗi phần tử chiếm bao nhiêu byte, dữ liệu có vừa RAM hay không, phần bộ nhớ nào phải dành cho hệ điều hành và các tác vụ khác, cùng tỷ lệ lookup, scan, insert, delete, range query và truy xuất theo ưu tiên. Một hash table có thể rất nhanh cho lookup chính xác nhưng tốn bộ nhớ; balanced tree hỗ trợ thứ tự và range query nhưng có chi phí node và pointer; mảng liên tục tiết kiệm overhead và tận dụng cache nhưng chèn giữa mảng tốn O(n).

Bài thuộc chương **Lựa chọn và thiết kế** của module **COMPUTER_SCIENCE_DATA_STRUCTURES**. Module xây nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; đồng thời học bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để lựa chọn cấu trúc phù hợp. Bài này xây dựng một bảng quyết định dựa trên ba nhóm đầu vào: **khối lượng và footprint dữ liệu**, **ngân sách bộ nhớ**, và **tải thao tác**. Ta sẽ ước lượng bộ nhớ, so sánh độ phức tạp, xét cache locality và khả năng tăng trưởng, rồi áp dụng vào các workload cụ thể.

## 1. Bắt đầu bằng câu hỏi đúng

Không nên bắt đầu bằng câu hỏi “hash table hay tree nhanh hơn?”. Trước hết cần trả lời:

1. Có bao nhiêu phần tử hiện tại và dự kiến trong tương lai?
2. Một phần tử gồm key, value, metadata và payload nào?
3. Dữ liệu có vừa RAM sau khi dành chỗ cho runtime, cache, request và phần dự phòng không?
4. Tỷ lệ đọc, ghi, xóa, scan, range query và truy xuất min/max là bao nhiêu?
5. Cần thứ tự ổn định hay chỉ cần tìm theo khóa?
6. Độ trễ p95/p99, throughput và thời gian khởi tạo có giới hạn nào?
7. Dữ liệu có thể tăng đột biến hoặc cần tồn tại lâu hơn một phiên chạy không?

Cấu trúc phù hợp là cấu trúc đáp ứng workload trong giới hạn tài nguyên, không nhất thiết là cấu trúc có Big-O nhỏ nhất cho một thao tác riêng lẻ.

## 2. Mô tả khối lượng dữ liệu

Gọi:
- n: số phần tử hiện có.
- n_max: số phần tử cực đại dự kiến trong vòng đời workload.
- b_payload: số byte payload trung bình của một phần tử.
- b_key: số byte khóa.
- b_metadata: metadata cần cho cấu trúc.
- M_data: tổng footprint dữ liệu và cấu trúc.

Ước lượng đơn giản:

\[
M_{data}\approx n\cdot(b_{payload}+b_{key}+b_{metadata}).
\]

Đây là mô hình sơ bộ. Một hash table còn có bucket trống, capacity và metadata va chạm; một cây có node object và pointer; một dynamic array có capacity lớn hơn size; allocator có thể thêm overhead và phân mảnh.

Khi dữ liệu có kích thước không đồng đều, không chỉ dùng giá trị trung bình. Hãy xem cả phân vị p95/p99, kích thước lớn nhất và phân bố payload. Một vài record rất lớn có thể làm thay đổi đáng kể footprint và latency.

## 3. Xác định ngân sách RAM có thể sử dụng

Không được coi toàn bộ RAM vật lý là bộ nhớ dành cho cấu trúc dữ liệu. Một quy trình ước lượng:

\[
M_{available}=M_{physical}-M_{OS}-M_{runtime}-M_{other}-M_{reserve}.
\]

Trong đó:
- M_OS: bộ nhớ cần cho hệ điều hành và dịch vụ nền.
- M_runtime: heap, stack, code, thư viện và dữ liệu nền của tiến trình.
- M_other: cache, connection, request đồng thời và tác vụ khác.
- M_reserve: khoảng dự phòng để tránh swap, OOM hoặc memory pressure.

Sau đó so sánh footprint dự kiến với M_available, không chỉ với RAM cài trong máy.

Khoảng dự phòng phụ thuộc môi trường và chính sách vận hành; không có một tỷ lệ cố định đúng cho mọi hệ thống. Với dịch vụ production, cần dùng số liệu đo từ môi trường gần production và giữ headroom cho peak load, resize hoặc compaction.

## 4. Tính cả capacity và bộ nhớ tạm

Bộ nhớ cần thiết không chỉ là dữ liệu đang dùng:

\[
M_{total}=M_{live}+M_{unused\ capacity}+M_{index}+M_{temporary}+M_{runtime\ overhead}.
\]

Ví dụ:
- Dynamic array có size n nhưng capacity c >= n.
- Hash table giữ bucket trống để duy trì load factor.
- Resize hash table có thể tạm thời giữ bảng cũ và bảng mới cùng lúc.
- Sorting hoặc compaction có thể cần buffer/output bổ sung.
- Snapshot/copy-on-write có thể giữ cả page cũ và page mới trong một khoảng thời gian.
- Concurrent workload cần thêm queue, request context và buffer cho mỗi worker.

Thiết kế chỉ vừa RAM ở trạng thái ổn định vẫn có thể OOM khi resize, rebuild index hoặc chạy compaction. Hãy ước lượng peak memory trong lúc chuyển trạng thái.

## 5. Định lượng tải thao tác

Gọi p_i là tỷ lệ thao tác loại i trong tổng workload, với tổng các p_i bằng 1. Ví dụ:
- p_lookup: tỷ lệ lookup.
- p_insert: tỷ lệ insert.
- p_delete: tỷ lệ delete.
- p_scan: tỷ lệ duyệt toàn bộ.
- p_range: tỷ lệ range query.
- p_priority: tỷ lệ lấy min/max hoặc phần tử ưu tiên.

Có thể dùng mô hình chi phí trung bình để so sánh sơ bộ:

\[
T_{avg}\approx\sum_i p_i\cdot T_i(n).
\]

T_i cần được đo hoặc ước lượng trong cùng điều kiện, không chỉ thay Big-O vào công thức. Một lookup O(1) có thể gồm nhiều cache miss; một scan O(n) có thể rất nhanh vì truy cập tuần tự.

Ngoài tỷ lệ thao tác, cần biết tốc độ tuyệt đối. 99% lookup của 100 request/giây khác rất xa 99% lookup của 1 triệu request/giây.

## 6. Chọn metric hiệu năng phù hợp

Không nên chỉ đo thời gian trung bình. Workload production thường cần theo dõi:

| Metric | Ý nghĩa | Khi quan trọng |
| --- | --- | --- |
| Throughput | Số thao tác/giây | Tải lớn, xử lý batch |
| p50 latency | Độ trễ trung vị | Trải nghiệm điển hình |
| p95/p99 latency | Độ trễ ở đuôi phân phối | SLA, hệ thống tương tác |
| Peak memory | Bộ nhớ lớn nhất | Tránh OOM và swap |
| Build time | Thời gian tạo cấu trúc/index | Dữ liệu tĩnh hoặc rebuild định kỳ |
| Update cost | Chi phí insert/delete/update | Workload động |
| Scan bandwidth | Tốc độ đọc tuần tự | Export, analytics, range scan |

Một cấu trúc có throughput cao nhưng p99 rất lớn do resize hoặc lock contention có thể không phù hợp với dịch vụ cần latency ổn định.

## 7. Bảng độ phức tạp của các cấu trúc phổ biến

Bảng dưới đây dùng cận điển hình; giả định và chi tiết implementation có thể làm thay đổi kết quả.

| Cấu trúc | Lookup | Insert | Delete | Duyệt có thứ tự |
| --- | --- | --- | --- | --- |
| Mảng chưa sắp xếp | O(n) | O(1) nếu append | O(n) để tìm | Không |
| Mảng đã sắp xếp | O(log n) | O(n) | O(n) | Có |
| Dynamic array | O(1) theo index | O(1) khấu hao ở cuối | O(n) ở giữa | Theo vị trí |
| Linked list | O(n) | O(1) nếu đã có vị trí | O(1) nếu đã có node | Theo liên kết |
| Hash table | O(1) kỳ vọng | O(1) kỳ vọng | O(1) kỳ vọng | Không đảm bảo |
| Balanced BST | O(log n) | O(log n) | O(log n) | Có |
| Binary heap | O(n) cho khóa tùy ý | O(log n) | O(log n) lấy root | Chỉ root có ưu tiên |
| Bitset | O(1) membership | O(1) bật bit | O(1) tắt bit | Có thể quét theo bit |

Hash table có worst case O(n) cho thao tác tìm/chèn/xóa trong mô hình va chạm xấu. Balanced BST cần duy trì cân bằng để giữ O(log n). Heap không phải ordered set: nó không hỗ trợ range query hoặc predecessor hiệu quả.

## 8. Bảng quyết định theo khối lượng dữ liệu và RAM

Các mức “nhỏ”, “vừa”, “lớn” dưới đây được xác định theo footprint đo được so với M_available, không theo một ngưỡng số phần tử cố định.

| Khối lượng/footprint | Trạng thái RAM | Hướng lựa chọn | Cần chú ý |
| --- | --- | --- | --- |
| Nhỏ, vừa cache | Dư dả | Array, sorted array, hash table nhỏ | Ưu tiên đơn giản và locality |
| Vừa, vừa RAM | Còn headroom | Hash table, balanced BST, dynamic array | Chọn theo operation mix |
| Lớn, gần giới hạn RAM | Headroom thấp | Packed arrays, CSR/CSC, compact index, partitioning | Tránh object overhead và peak resize |
| Lớn hơn RAM | Không thể resident toàn bộ | B+ tree, LSM-tree, external sort, streaming | Tối ưu block I/O và cache |
| Tập thưa trên miền rất lớn | Mảng theo toàn miền không khả thi | Hash map, sparse set phù hợp miền, adjacency list | Không cấp phát theo universe một cách mù quáng |

Nếu footprint lớn hơn RAM, tăng RAM không phải lựa chọn duy nhất. Có thể partition theo key, xử lý streaming, lưu sorted runs, dùng B+ tree hoặc LSM-tree để chỉ nạp block cần thiết.

## 9. Bảng quyết định theo tải thao tác

| Tải chi phối | Cấu trúc nên cân nhắc | Lý do |
| --- | --- | --- |
| Lookup chính xác, insert/delete, không cần thứ tự | Hash table | O(1) kỳ vọng |
| Lookup chính xác, cần thứ tự và range query | Balanced BST hoặc ordered index | O(log n), range O(log n + k) |
| Đọc theo index và scan nhiều | Array/dynamic array | Truy cập O(1), locality tốt |
| Đọc nhiều, dữ liệu ít đổi | Sorted array hoặc static index | Binary search, lưu gọn |
| Append liên tục, đọc theo thứ tự thêm | Dynamic array hoặc append log | Append khấu hao O(1) |
| Chèn/xóa tại node đã biết | Linked list | Thay pointer O(1) |
| Lấy phần tử ưu tiên liên tục | Heap/priority queue | Peek O(1), push/pop O(log n) |
| Membership trên miền nhỏ, dày | Array trực tiếp hoặc bitset | Truy cập theo chỉ số |
| Đồ thị thưa, duyệt hàng xóm | Adjacency list | O(V+E) bộ nhớ |
| Đồ thị dày, kiểm tra cạnh liên tục | Adjacency matrix | Kiểm tra cạnh O(1) |
| Dữ liệu lớn hơn RAM, ghi nhiều | LSM-tree | Ghi tuần tự, compaction |
| Dữ liệu lớn hơn RAM, truy vấn theo key/range | B+ tree hoặc index ngoài bộ nhớ | Truy cập theo page/block |

k trong công thức range query O(log n + k) là số phần tử được trả về.

## 10. Dữ liệu tĩnh, dữ liệu động và chi phí cập nhật

Dữ liệu tĩnh hoặc ít thay đổi cho phép trả chi phí xây dựng một lần:
- Sort một mảng rồi binary search.
- Build index hoặc compact representation.
- Nén theo block.
- Tạo CSR/CSC từ ma trận thưa.
- Tiền tính bảng tra cứu.

Dữ liệu động cần cập nhật thường xuyên:
- Hash table phù hợp lookup/update theo key.
- Balanced BST phù hợp khi vừa cập nhật vừa cần thứ tự.
- Dynamic array phù hợp append và truy cập index.
- Linked list phù hợp thay đổi cục bộ khi đã có node.
- LSM-tree phù hợp ghi lớn hơn RAM theo kiểu append/merge.

Nếu cập nhật chỉ diễn ra theo batch, có thể giữ cấu trúc đọc tối ưu và định kỳ rebuild. Cần tính thời gian rebuild, peak memory và thời gian hệ thống phải phục vụ song song bản cũ/mới.

## 11. Mật độ dữ liệu và lựa chọn dense/sparse

Với miền U vị trí và N vị trí có dữ liệu:

\[
density=\frac{N}{U}.
\]

- Density cao: mảng trực tiếp, bitset hoặc dense matrix có thể hiệu quả.
- Density thấp: hash map, sparse array, COO/CSR/CSC hoặc adjacency list thường tiết kiệm hơn.
- Density thay đổi theo thời gian: cân nhắc chuyển định dạng theo ngưỡng và tính cả chi phí chuyển đổi.

Với bitset, payload xấp xỉ U/8 byte. Với direct-address array có value b byte, payload xấp xỉ U×b byte. Sparse map cần N entry cộng overhead key/value/bucket. Điểm hòa vốn phải được tính từ kiểu dữ liệu và implementation thực tế.

## 12. Ordered hay unordered: quyết định theo loại truy vấn

Nếu chỉ cần hỏi “khóa có tồn tại không?” hoặc lấy value theo key, hash table thường là ứng viên tốt. Nếu cần:
- Tất cả khóa trong [a,b].
- Phần tử gần nhất nhỏ hơn x hoặc lớn hơn x.
- Duyệt tăng dần.
- Min/max liên tục.

thì balanced BST hoặc sorted index phù hợp hơn.

Có thể dùng hai cấu trúc cùng lúc, ví dụ hash map để lookup ID và sorted index để range query. Nhưng phải tính bộ nhớ trùng lặp và chi phí cập nhật đồng bộ cả hai index. Nếu một index cập nhật thất bại, invariant giữa các cấu trúc có thể bị phá.

## 13. Bộ nhớ thực tế: array, hash table và tree

Một phép so sánh minh họa cho n phần tử:

- Packed array: gần n × kích thước phần tử, cộng capacity chưa dùng.
- Hash table: n entry cộng bucket trống, key/value, hash metadata và allocator overhead.
- Balanced tree: n node cộng hai hoặc nhiều pointer, balance metadata và allocator overhead.
- Linked list: n node cộng next/prev pointer và allocator overhead.
- Heap: gần capacity × kích thước phần tử trong mảng liên tục.

Không có hệ số overhead chung đúng cho mọi ngôn ngữ và thư viện. Hãy đo bằng profiler hoặc memory snapshot trên đúng runtime. Đặc biệt, Python object graph thường có overhead lớn hơn nhiều so với packed array hoặc buffer kiểu C.

Ví dụ giả định đã đo được:
- Một packed record chiếm 32 byte.
- Một entry hash map sau khi tính bucket/metadata chiếm trung bình 80 byte.

Với n = 10 triệu, payload tương ứng xấp xỉ 320 MB và 800 MB (đơn vị thập phân). Đây chỉ là ví dụ với số đo giả định; cần thay bằng footprint đo từ implementation đang dùng.

## 14. Cache locality và chi phí truy cập

Big-O không phản ánh đầy đủ thời gian thực tế.

- Array lưu liên tục, dễ prefetch và giảm pointer chasing.
- Linked list có node rải rác, mỗi bước có thể gây cache miss.
- Hash table có ít bước trung bình nhưng bucket có thể phân tán trong RAM.
- Balanced tree cần đi qua nhiều node và branch.
- Heap dùng array, nên đường đi cha/con có locality tốt hơn linked tree.
- CSR/CSC lưu phần tử thưa thành các đoạn liên tục, thuận tiện cho scan theo hàng/cột.

Khi n vừa cache, array hoặc sorted array có thể nhanh hơn cấu trúc có Big-O tốt hơn nhưng nhiều pointer. Khi dữ liệu lớn hơn cache, pattern truy cập tuần tự hay ngẫu nhiên trở nên quan trọng hơn.

## 15. Dữ liệu lớn hơn RAM: chuyển sang mô hình ngoài bộ nhớ

Nếu dữ liệu không thể resident toàn bộ trong RAM, hãy chọn cấu trúc tối ưu số block I/O:
- B+ tree lưu nhiều separator và child pointer trong một page, phù hợp point lookup và range scan trên storage.
- LSM-tree ghi vào memtable/WAL rồi flush SSTable và compaction, phù hợp write-heavy workload.
- External merge sort tạo sorted runs vừa RAM rồi merge nhiều run.
- Streaming xử lý từng block hoặc record mà không giữ toàn bộ dữ liệu.
- Partitioning chia key space hoặc workload thành phần nhỏ vừa bộ nhớ.

Trong mô hình block I/O, gọi B là số phần tử mỗi block và M là số phần tử có thể giữ trong RAM. Đọc tuần tự block thường rẻ hơn nhiều lần truy cập ngẫu nhiên. Vì vậy phải xét cả read/write amplification và cache hit rate, không chỉ số phép so sánh.

## 16. Ví dụ lập quyết định cho ba workload

**A. Catalog đọc nhiều, cập nhật mỗi đêm**
- Dữ liệu vừa RAM, cần lookup và range theo mã.
- Có thể build sorted array mỗi đêm để range scan; nếu lookup chính xác chiếm ưu thế, thêm hash index.
- Đo build time và peak memory khi tạo index mới.

**B. Session store cập nhật liên tục**
- Lookup theo session ID, insert/delete thường xuyên, không cần duyệt theo thứ tự.
- Hash table là ứng viên đầu tiên.
- Nếu dữ liệu vượt RAM hoặc cần persistence/durability, xem xét partitioning hoặc storage engine phù hợp.

**C. Hàng đợi tác vụ theo độ ưu tiên**
- Thêm task và lấy task có priority cao nhất.
- Heap/priority queue phù hợp; nếu cần hủy task tùy ý theo ID, có thể cần map phụ từ ID tới vị trí heap.
- Phải giữ invariant giữa heap và map phụ khi swap node.

## 17. Xây dựng bảng quyết định có trọng số

Khi có nhiều ứng viên, lập bảng điểm theo tiêu chí và gán trọng số theo mức quan trọng. Ví dụ:

| Tiêu chí | Trọng số minh họa |
| --- | ---: |
| Lookup latency | 30% |
| Update throughput | 20% |
| Memory footprint | 25% |
| Range query | 15% |
| Implementation complexity | 10% |

Chấm từng ứng viên theo cùng thang điểm, chẳng hạn 1–5. Tổng điểm:

\[
Score(structure)=\sum_i weight_i\cdot rating_i.
\]

Đây là công cụ ra quyết định, không phải bằng chứng khoa học tuyệt đối. Không nên dùng điểm tổng để che khuất một ràng buộc cứng: nếu cấu trúc vượt RAM hoặc không đáp ứng p99 latency, điểm cao ở tiêu chí khác không cứu được nó.

Hãy loại trước các ứng viên vi phạm hard constraints, sau đó mới xếp hạng những ứng viên còn lại.

## 18. Benchmark và xác minh giả định

Benchmark phải đại diện cho workload thật:
1. Dùng dữ liệu có kích thước và phân bố gần production.
2. Tạo đúng tỷ lệ lookup/insert/delete/range/scan.
3. Warm-up runtime và cache khi phù hợp.
4. Đo throughput, p50/p95/p99 latency và peak memory.
5. Đo cả build, resize, compaction và thời gian phục hồi nếu có.
6. Lặp lại nhiều lần, ghi nhận biến thiên.
7. So sánh cùng máy, cùng runtime, cùng cấu hình và cùng semantics.

Không chỉ benchmark trường hợp thuận lợi. Cần thử key skew, hash collision bất lợi trong giới hạn hợp lý, dữ liệu tăng đột biến, cache lạnh và thao tác xóa/cập nhật. Kết quả benchmark chỉ có ý nghĩa nếu hai cấu trúc thực hiện cùng một công việc và cùng bảo đảm đúng đắn.

## 19. Lỗi thường gặp khi lập bảng quyết định

| Sai lầm | Hậu quả | Cách tránh |
| --- | --- | --- |
| Chỉ dùng n mà không đo bytes/record | Ước lượng RAM sai | Đo footprint thật của entry |
| Dùng toàn bộ RAM làm ngân sách | OOM khi peak hoặc resize | Trừ runtime, OS và headroom |
| Chỉ so Big-O | Bỏ qua cache miss và allocation | Benchmark trên workload đại diện |
| Chỉ tối ưu lookup | Range query hoặc update thành nút thắt | Dùng tỷ lệ thao tác để tính weighted cost |
| Chọn hash table dù cần thứ tự | Phải sort hoặc scan bổ sung | Dùng ordered index hoặc cấu trúc kép |
| Chọn linked list chỉ vì insert/delete O(1) | Tìm vị trí O(n), locality kém | Xác định vị trí có sẵn hay phải tìm |
| Chọn sparse dù dữ liệu gần dense | Metadata vượt phần tiết kiệm | Tính memory crossover |
| Không tính peak memory khi rebuild | OOM lúc chuyển index | Ước lượng cả old/new structure |
| Benchmark dữ liệu quá nhỏ | Không thấy resize, cache và memory pressure | Test ở quy mô production |
| Dùng weighted score để bỏ qua hard limit | Chọn cấu trúc không thể vận hành | Loại ứng viên vi phạm ràng buộc trước |

## 20. Quy trình ra quyết định và câu hỏi tự kiểm tra

### Quy trình ra quyết định

1. **Định lượng dữ liệu:** n, n_max, kích thước key/value và payload.
2. **Ước lượng footprint:** tính entry, capacity, metadata, index và bộ nhớ tạm.
3. **Tính ngân sách:** trừ OS, runtime, cache, request đồng thời và headroom khỏi RAM.
4. **Mô tả tải:** tỷ lệ lookup, insert, delete, scan, range và priority operations.
5. **Đặt ràng buộc:** p95/p99 latency, throughput, build time, durability và khả năng tăng trưởng.
6. **Chọn nhóm ứng viên:** array, hash table, balanced tree, heap, sparse representation, graph representation hoặc external-memory structure.
7. **So sánh độ phức tạp:** average, expected và worst case; tính cả chi phí so sánh key nếu cần.
8. **Xét locality và peak memory:** cache miss, pointer overhead, resize, rebuild và compaction.
9. **Loại ứng viên không đạt hard constraints:** vượt RAM hoặc không đáp ứng SLA.
10. **Benchmark và cập nhật quyết định:** dùng workload đại diện, đo thực tế và xem lại khi dữ liệu thay đổi.

### Câu hỏi tự kiểm tra

1. Vì sao số phần tử n chưa đủ để ước lượng bộ nhớ?
2. M_available khác RAM vật lý ở những khoản nào?
3. Vì sao phải tính peak memory khi resize hoặc rebuild?
4. Tỷ lệ thao tác p_i giúp lập bảng quyết định như thế nào?
5. Khi nào hash table phù hợp hơn balanced BST?
6. Khi nào balanced BST đáng chọn dù lookup thường chậm hơn hash table?
7. Vì sao heap không thay thế được ordered set?
8. Khi nào adjacency matrix phù hợp hơn adjacency list?
9. Mật độ N/U ảnh hưởng quyết định dense/sparse ra sao?
10. Vì sao array có thể nhanh hơn linked list dù cả hai đều duyệt O(n)?
11. Khi dữ liệu lớn hơn RAM, B+ tree, LSM-tree và external sort giải quyết những workload nào?
12. Weighted score nên được áp dụng sau bước kiểm tra nào?
13. Benchmark cần đo những metric nào ngoài thời gian trung bình?
14. Khi workload thay đổi, dấu hiệu nào cho thấy cần đánh giá lại cấu trúc?

**Ghi nhớ:** Bảng quyết định tốt bắt đầu từ footprint đo được và ngân sách RAM thực sự, sau đó xét tỷ lệ thao tác và yêu cầu latency. Array phù hợp truy cập index và scan; hash table phù hợp lookup theo khóa không cần thứ tự; balanced BST phù hợp range query; heap phù hợp truy xuất theo ưu tiên; sparse representation phù hợp miền lớn nhưng ít phần tử; B+ tree, LSM-tree và external algorithms phù hợp khi dữ liệu vượt RAM. Hãy loại ứng viên vi phạm giới hạn cứng trước, rồi benchmark các lựa chọn còn lại trên workload đại diện.

