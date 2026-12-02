# Chọn cấu trúc theo tỷ lệ đọc–ghi và yêu cầu nhất quán

Một cấu trúc dữ liệu chạy tốt trong chương trình đơn luồng chưa chắc phù hợp khi nhiều luồng cùng truy cập. Khi có đồng thời, chi phí không chỉ là số phép so sánh hay số byte lưu trữ: chương trình còn phải phối hợp các thao tác, tránh race condition, quyết định reader có được thấy dữ liệu cũ hay không và bảo đảm cập nhật không bị mất. **Tỷ lệ đọc–ghi là điểm bắt đầu để chọn cấu trúc, còn hợp đồng nhất quán quyết định cách đồng bộ cần có.**

Với workload đọc nhiều và ít ghi, read-write lock, immutable snapshot hoặc copy-on-write có thể giúp nhiều reader tiến hành song song. Với workload ghi nhiều, mutex đơn giản, sharding hoặc chia nhỏ vùng khóa thường dễ kiểm soát hơn. Với workload hỗn hợp, concurrent hash map, tree có đồng bộ, skip list hoặc queue chuyên dụng có thể phù hợp tùy thao tác và phân bố khóa. Không có một cấu trúc tốt nhất cho mọi tỷ lệ đọc–ghi.

Bài thuộc chương **Truy cập đồng thời** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; đồng thời học bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để lựa chọn cấu trúc phù hợp. Bài này tập trung vào **chọn cấu trúc theo tỷ lệ đọc–ghi và yêu cầu nhất quán**, gồm mô hình workload, primitive đồng bộ, immutable snapshots, sharding, contention và benchmark.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Đo tỷ lệ đọc–ghi và nhận diện thao tác thực tế trong workload.
2. Phân biệt throughput, latency, contention và fairness.
3. Xác định mức nhất quán cần có trước khi chọn cấu trúc.
4. So sánh mutex, read-write lock và lock theo từng shard.
5. Chọn copy-on-write hoặc persistent snapshot cho workload đọc nhiều.
6. Chọn cấu trúc và cách đồng bộ cho workload ghi nhiều hoặc hỗn hợp.
7. Giải thích linearizability, sequential consistency và eventual consistency.
8. Nhận diện race condition, lost update, deadlock và starvation.
9. Hiểu false sharing và chi phí đồng bộ ở mức cache line.
10. Phân biệt lock-based, lock-free và wait-free.
11. Thiết kế benchmark có cả tỷ lệ đọc–ghi, độ lệch khóa và độ trễ đuôi.
12. Đưa ra lựa chọn cấu trúc dựa trên dữ liệu đo được và yêu cầu sản phẩm.

## 2. Tỷ lệ đọc–ghi là gì?

Gọi R là số thao tác đọc và W là số thao tác ghi trong một khoảng đo. Tỷ lệ đọc:

\[
r=\frac{R}{R+W},\qquad
w=\frac{W}{R+W}=1-r.
\]

Ví dụ:

| Workload | Đọc | Ghi | Tỷ lệ đọc |
|---|---:|---:|---:|
| Cache tra cứu | 990.000 | 10.000 | 99% |
| API hồ sơ | 900.000 | 100.000 | 90% |
| Bảng trạng thái | 600.000 | 400.000 | 60% |
| Bộ đếm sự kiện | 100.000 | 900.000 | 10% |

Phải định nghĩa thao tác theo workload thật. Một lần đọc có thể là lookup O(1), range scan dài hoặc duyệt toàn bộ cây; một lần ghi có thể là cập nhật một giá trị hoặc rebuild một chỉ mục. Hai hệ thống cùng tỷ lệ 90% đọc có thể có chi phí hoàn toàn khác nhau.

## 3. Đo nhiều hơn tỷ lệ R/W

Tỷ lệ đọc–ghi không mô tả đầy đủ mức tranh chấp. Trước khi chọn cấu trúc, hãy đo:

- **Operation mix:** lookup, insert, update, delete, range scan, iteration.
- **Critical-section duration:** thời gian giữ khóa cho mỗi thao tác.
- **Key distribution:** đều, lệch mạnh về một hot key hay theo nhóm tenant.
- **Burstiness:** ghi đều hay đến theo đợt.
- **Concurrency:** số thread, process hoặc client đồng thời.
- **Payload size:** kích thước value và chi phí copy.
- **Latency target:** p50, p95, p99 và giới hạn thời gian chờ.
- **Memory budget:** có đủ RAM cho snapshot, bản sao hoặc index phụ không?
- **Failure semantics:** có được retry thao tác hay cần kết quả chính xác một lần?

Một workload 99% đọc nhưng mọi reader đều truy cập một hot key có thể bị giới hạn bởi một lock hoặc cache line. Một workload 50/50 với khóa phân tán đều có thể mở rộng tốt nhờ sharding.

## 4. Throughput, latency và contention

**Throughput** là số thao tác hoàn thành trong một đơn vị thời gian. **Latency** là thời gian một thao tác phải chờ và thực thi. Tăng throughput trung bình không bảo đảm p99 latency cũng tốt hơn.

Khi nhiều luồng tranh một khóa:

1. Một luồng giữ khóa.
2. Các luồng khác phải chờ.
3. Thread scheduler có thể chuyển ngữ cảnh.
4. Cache line chứa trạng thái khóa có thể di chuyển giữa các CPU core.
5. Hàng đợi chờ dài làm tăng latency, nhất là p95/p99.

Nếu critical section rất ngắn và ít contention, mutex có thể nhanh hơn read-write lock vì chi phí quản lý reader lớn hơn lợi ích song song. Nếu critical section đọc dài và nhiều reader, read-write lock có thể giúp tăng concurrency.

## 5. Trước hết hãy xác định hợp đồng nhất quán

Một cấu trúc đồng thời phải định nghĩa reader được phép quan sát điều gì. Một số hợp đồng thường gặp:

| Hợp đồng | Ý nghĩa | Ví dụ |
|---|---|---|
| Linearizable | Mỗi thao tác có thể xem như xảy ra tại một thời điểm giữa lúc gọi và trả kết quả, đồng thời tôn trọng thứ tự thời gian thực | Số dư hoặc trạng thái cần cập nhật tuần tự |
| Sequentially consistent | Có một thứ tự toàn cục hợp lệ và giữ thứ tự chương trình của từng luồng; thứ tự không nhất thiết khớp mọi quan hệ thời gian thực | Một số cấu trúc đồng bộ đơn giản |
| Snapshot consistency | Reader thấy một phiên bản nhất quán tại một thời điểm, dù writer tiếp tục tạo phiên bản mới | Báo cáo đọc snapshot |
| Eventual consistency | Nếu ngừng cập nhật và hệ thống hội tụ, các replica cuối cùng sẽ thống nhất; đọc có thể tạm thời cũ | Cache phân tán |
| Transaction serializability | Kết quả các transaction tương đương một thứ tự thực thi tuần tự | Giao dịch nhiều cấu trúc dữ liệu |

Các mức này không thay thế lẫn nhau. Một snapshot nhất quán có thể cũ hơn trạng thái hiện tại; linearizability cho một thao tác không tự làm cho chuỗi nhiều thao tác trở thành transaction nguyên tử.

## 6. Linearizability và thao tác nguyên tử

Một thao tác linearizable có thể được xem như xảy ra tại một điểm duy nhất trong khoảng thời gian gọi và trả kết quả. Ví dụ, với một concurrent map:

- Nếu put(k, v) trả về trước khi get(k) bắt đầu, get phải quan sát được giá trị đã ghi hoặc một giá trị mới hơn theo thứ tự hợp lệ.
- Nếu hai writer cập nhật cùng khóa, kết quả phải tương ứng với một thứ tự tuần tự được chấp nhận.
- Reader không được thấy một node đã cấp phát nhưng chưa hoàn thiện các field.

Một phép đọc hoặc ghi field đơn lẻ có thể atomic theo ngôn ngữ/runtime, nhưng tổ hợp “đọc, kiểm tra, rồi cập nhật” không tự động atomic. Ví dụ:

```text
Thread A:                 Thread B:
read balance = 100        read balance = 100
compute 100 - 30          compute 100 - 50
write 70                  write 50

Kết quả cuối có thể là 50,
trong khi hai khoản trừ cùng đáng lẽ cho ra 20.
```

Đây là lost update. Cần khóa hoặc primitive atomic có thao tác compare-and-set phù hợp cho toàn bộ chuyển đổi trạng thái.

## 7. Eventual consistency và đọc dữ liệu cũ

Eventual consistency cho phép một reader nhận dữ liệu chưa phản ánh ghi mới nhất. Đây có thể là lựa chọn hợp lệ nếu sản phẩm chấp nhận độ trễ hội tụ:

- Cache có thể trả giá trị cũ trong một khoảng ngắn.
- Search index có thể cập nhật sau database.
- Replica đọc có thể trễ so với replica ghi.

Nhưng không nên dùng eventual consistency cho mọi dữ liệu chỉ vì nó dễ mở rộng. Với số dư, quyền truy cập hoặc quota, một lần đọc cũ có thể gây sai nghiệp vụ. Hãy xác định rõ dữ liệu nào được stale, stale tối đa bao lâu và thao tác nào cần read-your-writes hoặc linearizability.

## 8. Mutex: lựa chọn nền tảng cho cấu trúc mutable

Mutex bảo vệ một vùng trạng thái: tại một thời điểm chỉ một luồng được vào critical section. Với map mutable, có thể khóa toàn bộ thao tác:

```text
Thread A ----\
Thread B -----+----> [ MUTEX ] ----> shared map
Thread C ----/       một writer/reader tại một thời điểm
```

Ưu điểm:

- Quy tắc dễ hiểu và dễ kiểm tra.
- Có thể bảo vệ invariant gồm nhiều field hoặc nhiều node.
- Tránh nhiều dạng race condition nếu mọi đường truy cập đều tuân thủ cùng khóa.

Đánh đổi:

- Reader cũng phải chờ writer và ngược lại.
- Một khóa toàn cục có thể giới hạn throughput.
- Critical section dài làm tăng latency cho mọi luồng.

Mutex là baseline tốt. Chỉ chuyển sang cấu trúc phức tạp hơn khi benchmark cho thấy lock contention là nút thắt.

## 9. Read-write lock

Read-write lock (RW lock) phân biệt hai chế độ:

- Nhiều reader có thể giữ read lock cùng lúc.
- Writer cần write lock độc quyền; khi writer giữ khóa thì không reader/writer nào khác vào critical section.

```text
Reader A ----\
Reader B -----+----> [ READ LOCK ] ----\
Reader C ----/                          \
                                           > shared structure
Writer D ------------> [ WRITE LOCK ] --/
                         độc quyền
```

RW lock hữu ích khi:

- Đọc chiếm tỷ lệ cao.
- Read critical section đủ dài để song song hóa có ý nghĩa.
- Writer tương đối ít hoặc có chính sách fairness tốt.
- Reader không cần sửa metadata dùng chung.

RW lock không miễn phí. Nó phải cập nhật trạng thái reader, quản lý writer đang chờ và đánh thức luồng. Với thao tác đọc rất ngắn, một mutex đơn có thể nhanh hơn.

## 10. Writer starvation và fairness

Một RW lock ưu tiên reader có thể cho reader mới liên tục vào trong khi writer đang chờ. Nếu workload đọc không ngừng, writer có thể bị starvation.

Một RW lock ưu tiên writer thường chặn reader mới khi đã có writer chờ. Điều này giảm starvation của writer nhưng có thể làm reader chờ lâu hơn.

Khi chọn implementation, hãy xem:

- Writer có bị starvation không?
- Có bảo đảm FIFO hoặc fairness nào không?
- Có hỗ trợ upgrade read lock thành write lock không?
- Có cho phép reentrant lock không?
- Có thể deadlock khi một luồng giữ read lock rồi chờ write lock không?

Không giả định mọi RW lock có cùng semantics. Đọc tài liệu runtime hoặc thư viện đang dùng.

## 11. Khi nào RW lock không giúp được?

RW lock có thể kém mutex khi:

- Read operation chỉ là một phép đọc field rất ngắn.
- Số reader thấp hoặc contention vốn đã thấp.
- Reader lock/unlock làm cache line khóa bị tranh chấp.
- Writer thường xuyên xuất hiện, khiến reader phải chờ.
- Cần khóa nhiều cấu trúc cùng lúc và thứ tự khóa phức tạp.

Một benchmark chỉ đo throughput với một thread không chứng minh RW lock tốt hơn. Hãy tăng dần concurrency và đo cả p99 latency trong workload đọc/ghi thực tế.

## 12. Immutable snapshot và copy-on-write

Với cấu trúc bất biến, reader không sửa node đang đọc. Writer tạo phiên bản mới rồi công bố root mới. Reader đang giữ root cũ tiếp tục đọc snapshot cũ mà không bị thay đổi giữa chừng.

```text
                 current root
                      |
                    V0
                   /  \
                  A    B

Writer tạo V1:
                 new root
                     |
                    V1
                   /  \
                 A'    B

Reader cũ vẫn giữ V0; reader mới nhận V1.
Subtree B được chia sẻ vì không đổi.
```

Copy-on-write phù hợp khi đọc nhiều, cập nhật ít và snapshot có thể giữ trong thời gian ngắn. Cập nhật thường tạo O(h) node mới với persistent tree hoặc có thể copy O(n) phần dữ liệu với map đơn giản.

Đánh đổi:

- Writer trả chi phí cấp phát/copy.
- Nhiều snapshot sống đồng thời làm tăng bộ nhớ.
- Cần công bố root an toàn và quản lý vòng đời snapshot.
- Value bên trong cũng phải bất biến hoặc được copy; immutable container chứa object mutable vẫn có thể bị thay đổi gián tiếp.

## 13. Persistent data structure và structural sharing

Persistent structure giữ các phiên bản cũ sau cập nhật. Path copying chỉ tạo lại đường từ root tới vị trí đổi; subtree không đổi được chia sẻ. Với cây cân bằng chiều cao h=O(log n), một update thường tạo O(log n) node mới.

Điều này hữu ích cho:

- Snapshot đọc dài.
- Undo/redo và nhánh lịch sử.
- Reader đồng thời cần một view nhất quán.
- Cấu hình hoặc metadata ít thay đổi nhưng được đọc thường xuyên.

Persistent không có nghĩa là dữ liệu tự được lưu bền vững qua restart. Nó mô tả nhiều phiên bản cùng tồn tại trong cấu trúc; durable storage cần serialization hoặc log riêng.

## 14. RCU và read-mostly workload

Read-Copy-Update (RCU) là một mẫu đồng bộ cho workload đọc rất nhiều:

1. Reader lấy con trỏ tới phiên bản hiện tại.
2. Reader truy cập dữ liệu bất biến mà không giữ mutex dài.
3. Writer tạo bản cập nhật riêng.
4. Writer công bố con trỏ mới.
5. Writer chờ một grace period để bảo đảm reader cũ đã rời vùng đọc.
6. Sau đó mới thu hồi phiên bản cũ.

RCU giảm đồng bộ ở đường đọc, nhưng phức tạp ở công bố phiên bản và reclamation. Nó phù hợp với hệ thống có reader rất thường xuyên, writer ít và runtime/kernel cung cấp primitive RCU đáng tin cậy.

Không tự viết RCU bằng một biến con trỏ thông thường nếu chưa hiểu memory ordering và lifetime. Một reader có thể đã lấy pointer cũ nhưng chưa bắt đầu dereference khi writer cố giải phóng node.

## 15. Sharding: chia dữ liệu thành nhiều vùng khóa

Sharding chia map hoặc bảng dữ liệu thành S shard. Mỗi shard có khóa riêng; các thao tác trên shard khác nhau có thể chạy song song.

```text
                 key
                  |
               hash(key)
                  |
             shard = h % S
          /       |       \
       lock 0   lock 1   lock S-1
         |        |         |
       map 0    map 1     map S-1
```

Ưu điểm:

- Giảm tranh chấp so với một mutex toàn cục.
- Các thao tác trên khóa khác shard có thể đồng thời.
- Có thể scale theo số shard và số CPU core tới một giới hạn.

Đánh đổi:

- Range scan hoặc iteration toàn bộ phải phối hợp nhiều shard.
- Một hot key vẫn dồn vào một shard.
- Resize, snapshot toàn cục và transaction nhiều shard phức tạp hơn.
- Hash function và số shard ảnh hưởng phân bố tải.

Sharding không làm một thao tác trên cùng key chạy song song; nó tăng concurrency giữa các vùng độc lập.

## 16. Lock striping và khóa theo bucket

Lock striping dùng một mảng khóa nhỏ hơn số bucket. Nhiều bucket có thể dùng chung một stripe. Khi thao tác khóa k, tính stripe từ hash(k) rồi khóa stripe đó.

So với một mutex:

- Ít contention hơn khi key phân tán.
- Không cần một lock object cho từng key.
- Có thể giảm overhead bộ nhớ so với khóa quá mịn.

So với một khóa mỗi bucket:

- Có thể xảy ra va chạm stripe giữa hai bucket khác nhau.
- Cần quy tắc khóa nhất quán khi resize hoặc di chuyển bucket.

Nếu một thao tác cần hai stripe, hãy khóa theo thứ tự ID tăng dần hoặc dùng primitive multi-lock có quy tắc deadlock-safe. Không khóa theo thứ tự ngẫu nhiên của key.

## 17. Chọn cấu trúc cho workload đọc nhiều

| Cấu trúc/cách đồng bộ | Khi phù hợp | Đánh đổi |
|---|---|---|
| Hash map + RW lock | Lookup nhiều, update ít, key phân tán | Writer chờ reader; RW lock có overhead |
| Immutable map snapshot | Snapshot đọc dài, cập nhật hiếm | Copy toàn map có thể đắt |
| Persistent tree/map | Nhiều snapshot, cần version history | Node mới và metadata mỗi update |
| RCU + immutable nodes | Reader cực nhiều, writer hiếm | Reclamation và memory ordering phức tạp |
| Cache read-through | Dữ liệu nguồn đắt, stale có thể chấp nhận | Invalidation và consistency |
| Precomputed index | Truy vấn lặp lại trên dữ liệu ít đổi | Rebuild index khi dữ liệu thay đổi |

Nếu reader cần thấy cùng một phiên bản xuyên suốt nhiều lần truy cập, hãy lấy snapshot một lần và dùng root đó cho cả tác vụ. Nếu mỗi lần lookup lấy root hiện tại riêng, một tác vụ có thể đọc hai version khác nhau.

## 18. Chọn cấu trúc cho workload ghi nhiều

Khi writer chiếm tỷ lệ lớn, RW lock không nhất thiết có lợi. Các hướng thường dùng:

- **Mutex đơn:** phù hợp khi critical section ngắn, dữ liệu nhỏ và cần invariant toàn cục.
- **Sharded map:** phù hợp khi ghi phân tán theo key.
- **Append-only log:** phù hợp khi thao tác chủ yếu thêm sự kiện và có thể đọc bằng index.
- **Batching:** gom nhiều ghi để giảm số lần lock, flush hoặc fsync.
- **Concurrent queue:** phù hợp khi producer gửi công việc cho consumer xử lý.
- **Partition ownership:** mỗi shard có một owner thread xử lý ghi tuần tự, tránh nhiều writer tranh nhau.

Nếu mọi ghi đều vào một hot key, sharding theo key không giúp. Có thể dùng local counters rồi gộp định kỳ nếu nghiệp vụ cho phép eventual consistency, hoặc dùng atomic/lock cho một giá trị trung tâm nếu cần linearizability.

## 19. Chọn cấu trúc cho workload hỗn hợp

Với tỷ lệ đọc–ghi trung bình, lựa chọn phụ thuộc vào mức phân tán thao tác:

| Workload | Gợi ý ban đầu |
|---|---|
| Lookup/update theo key độc lập | Concurrent hash map hoặc sharded map |
| Ordered lookup và range query | Concurrent tree/skip list hoặc B-tree có latch |
| Nhiều producer, nhiều consumer | Concurrent queue |
| Đọc snapshot, ghi theo batch | Immutable snapshot/copy-on-write |
| Nhiều thao tác trên cùng invariant | Mutex bảo vệ toàn bộ invariant |
| Đọc/ghi trên nhiều key trong một transaction | Transaction/lock protocol ở cấp cao hơn |

Một concurrent map không tự cung cấp transaction nguyên tử cho chuỗi get, tính toán, rồi put. Nếu invariant trải qua nhiều key, cần khóa hoặc transaction bao trùm tất cả key liên quan.

## 20. Mảng, danh sách liên kết, hash map và cây khi có đồng thời

| Cấu trúc | Điểm mạnh tuần tự | Vấn đề đồng thời | Lựa chọn thường gặp |
|---|---|---|---|
| Mảng/vector | Truy cập theo index O(1), cache locality tốt | Resize và shift làm thay đổi nhiều vị trí | Read-only snapshot, mutex cho resize/ghi |
| Danh sách liên kết | Insert/delete cục bộ khi có node | Con trỏ thay đổi, traversal dễ gặp node bị thu hồi | Mutex, immutable list hoặc thuật toán lock-free chuyên biệt |
| Hash map | Lookup trung bình O(1) | Resize, bucket mutation và hot key | RW lock, striping, concurrent hash map |
| BST | Ordered lookup, range traversal | Rotation và pointer update nhiều node | Tree lock, latch coupling, persistent tree |
| B-tree | Tốt cho page/block và range query | Split/merge page cần phối hợp khóa | Page latch, optimistic latch hoặc transaction |
| Heap | Push/pop O(log n) | Root và mảng heap là vùng tranh chấp | Mutex hoặc nhiều local heap rồi merge |

Không nên chọn cấu trúc chỉ dựa trên độ phức tạp Big-O tuần tự. Cache locality, kích thước critical section và chi phí đồng bộ có thể chi phối hiệu năng.

## 21. Queue và mô hình producer–consumer

Queue đồng thời thường dùng khi producer tạo công việc và consumer xử lý:

```text
Producer A ----\
Producer B -----+----> Concurrent queue ----> Consumer 1
Producer C ----/                          \-> Consumer 2
```

Chọn queue theo topology:

- SPSC: một producer, một consumer; có thể dùng ring buffer đơn giản với index atomic.
- MPSC: nhiều producer, một consumer.
- SPMC: một producer, nhiều consumer.
- MPMC: nhiều producer và nhiều consumer; cần phối hợp phức tạp hơn.

Một queue mutex-protected thường là baseline tốt. Lock-free queue có thể giảm blocking nhưng khó cài đặt đúng, đặc biệt ở memory reclamation và ABA problem. Chỉ chọn khi đo được queue lock là bottleneck.

## 22. Lock-free, wait-free và obstruction-free

Ba thuộc tính tiến triển khác nhau:

- **Obstruction-free:** một thao tác hoàn thành nếu chạy một mình đủ lâu, không bị luồng khác can thiệp.
- **Lock-free:** hệ thống tổng thể luôn có ít nhất một thao tác hoàn thành trong một số bước hữu hạn; một luồng riêng lẻ vẫn có thể bị retry/starvation.
- **Wait-free:** mọi thao tác của từng luồng đều hoàn thành trong số bước hữu hạn được chặn.

Không đồng nghĩa lock-free luôn nhanh hơn lock-based. CAS loop có thể retry nhiều khi contention cao; lock có thể ngủ và nhường CPU khi chờ lâu. Wait-free thường khó thiết kế và có chi phí cao hơn.

## 23. Atomic operation và compare-and-set

Atomic primitive cho phép cập nhật một giá trị như một thao tác không thể bị xen giữa:

```text
old = atomic_load(counter)
new = old + 1
compare_exchange(counter, expected=old, desired=new)

Nếu giá trị đã đổi:
    CAS thất bại
    đọc lại và thử lại
```

CAS hữu ích cho stack, queue, counter và state machine. Tuy nhiên, một CAS trên con trỏ không tự bảo vệ object mà con trỏ trỏ tới khỏi bị thu hồi. Cần ownership hoặc reclamation protocol.

Với thao tác gồm nhiều biến, một atomic trên từng field có thể không đủ để giữ invariant. Ví dụ cập nhật balance và transaction_count cần một giao thức nguyên tử bao trùm cả hai nếu reader phải thấy cặp giá trị nhất quán.

## 24. Deadlock và thứ tự khóa

Deadlock có thể xảy ra khi:

1. Thread A giữ lock X và chờ lock Y.
2. Thread B giữ lock Y và chờ lock X.
3. Cả hai không thể tiếp tục.

```text
Thread A: lock X ---- wait Y
                         ^
                         |
Thread B: lock Y ---- wait X

Chu trình chờ: A -> B -> A
```

Biện pháp phổ biến:

- Đặt thứ tự toàn cục cho các lock và luôn lấy theo thứ tự đó.
- Giảm số lock phải giữ đồng thời.
- Dùng try-lock với timeout và rollback khi không lấy đủ.
- Không gọi callback bên ngoài khi đang giữ lock nếu callback có thể lấy lock khác.
- Giữ critical section ngắn và không thực hiện I/O chậm bên trong lock.

RW lock cũng có thể deadlock khi một thread giữ read lock rồi cố nâng cấp lên write lock trong khi thread khác cũng làm tương tự.

## 25. Starvation và lock convoy

**Starvation** xảy ra khi một luồng liên tục không được cấp tài nguyên dù hệ thống vẫn tiến triển. **Lock convoy** xảy ra khi nhiều luồng xếp hàng sau một lock; khi lock được nhả, scheduler lần lượt đánh thức các luồng và tạo thêm chuyển ngữ cảnh.

Các dấu hiệu:

- Throughput không tăng dù thêm thread.
- p99 latency tăng mạnh.
- Thread dành nhiều thời gian blocked hoặc runnable nhưng chưa được chạy.
- Một writer chờ lâu trong RW lock reader-preference.

Giải pháp có thể gồm fairness policy, sharding, batching, giảm critical-section duration hoặc thay đổi ownership model. Fairness đôi khi làm giảm throughput tối đa; phải cân bằng theo SLA.

## 26. False sharing và cache line

Hai biến độc lập có thể nằm trên cùng cache line. Nếu các CPU core liên tục ghi hai biến đó, cache-coherence protocol vẫn phải chuyển quyền sở hữu cả cache line. Hiện tượng này gọi là **false sharing**.

Ví dụ, mỗi thread tăng một counter riêng nhưng các counter nằm sát nhau trong mảng. Dù không có data race, cache line vẫn bị ping-pong giữa core.

Biện pháp:

- Padding hoặc align counter để tách cache line khi runtime cho phép.
- Dùng per-thread/per-core counters rồi gộp định kỳ.
- Tránh cập nhật metadata chung ở mỗi thao tác nếu có thể batch.
- Đo bằng profiler/performance counter trước khi tối ưu.

Padding tăng bộ nhớ và không phải lúc nào cũng cần. Đừng giả định cache line luôn có kích thước cố định trên mọi kiến trúc.

## 27. Memory reclamation và ABA

Trong cấu trúc lock-free dùng con trỏ, một thread có thể đọc pointer A, bị tạm dừng, trong lúc thread khác xóa và giải phóng node A. Allocator sau đó cấp lại cùng địa chỉ cho node B. Khi thread đầu tiếp tục, nó thấy địa chỉ vẫn là A và tưởng cấu trúc chưa đổi. Đây là một dạng **ABA problem**.

Các kỹ thuật thường gặp:

- Hazard pointers: reader công bố node đang sử dụng; writer trì hoãn thu hồi node đó.
- Epoch-based reclamation: chỉ thu hồi node sau khi mọi reader của epoch cũ đã rời.
- RCU: chờ grace period sau khi công bố phiên bản mới.
- Tagged/versioned pointer: gắn counter/version với pointer để phát hiện thay đổi, nhưng vẫn cần lifetime management.

Garbage-collected runtime có thể giảm một số rủi ro use-after-free, nhưng không tự giải quyết atomicity, memory ordering hoặc logic ABA trong mọi cấu trúc.

## 28. Bảng quyết định nhanh theo workload

| Đặc điểm workload | Điểm bắt đầu nên thử | Hợp đồng cần kiểm tra |
|---|---|---|
| 99% đọc, ít cập nhật, cần snapshot nhất quán | Immutable snapshot hoặc persistent map | Snapshot lifetime và publication |
| 95% đọc, lookup ngắn, cập nhật vừa phải | Hash map + RW lock hoặc concurrent map | Linearizability, writer fairness |
| Ghi nhiều, key phân tán | Sharded map/striped locks | Atomicity trong từng shard |
| Ghi nhiều vào một hot key | Atomic/lock cho key đó hoặc batch aggregation | Lost update, thứ tự ghi |
| Ordered range query, đọc nhiều | Persistent tree hoặc tree với RW lock | Snapshot consistency |
| Producer–consumer | Queue theo SPSC/MPSC/MPMC topology | Ordering và delivery semantics |
| Nhiều transaction cập nhật nhiều key | Transaction/locking protocol | Serializability hoặc invariant |
| Cho phép dữ liệu cũ trong thời gian ngắn | Cache/replica eventual | Staleness bound và read-your-writes |

Đây là danh sách điểm bắt đầu để benchmark, không phải quy tắc cứng. Hãy chọn cấu trúc có semantics phù hợp trước rồi mới tối ưu hiệu năng.

## 29. Python minh họa: mutex bảo vệ map mutable

Ví dụ dùng một lock để bảo vệ toàn bộ thao tác đọc–ghi. Nó thể hiện hợp đồng đơn giản: mỗi thao tác public được tuần tự hóa qua cùng một mutex.

```python
from threading import Lock


class LockedMap:
    def __init__(self):
        self._lock = Lock()
        self._data = {}

    def get(self, key, default=None):
        with self._lock:
            return self._data.get(key, default)

    def set(self, key, value):
        with self._lock:
            self._data[key] = value

    def get_or_create(self, key, factory):
        with self._lock:
            if key not in self._data:
                self._data[key] = factory()
            return self._data[key]

    def delete(self, key):
        with self._lock:
            return self._data.pop(key, None)
```

Factory chạy bên trong lock để tránh hai thread cùng tạo và ghi hai giá trị khác nhau cho một key. Nếu factory chậm hoặc gọi lại LockedMap, critical section có thể kéo dài hoặc deadlock ở các thiết kế lock khác; có thể cần tách bước tạo và dùng một protocol riêng nếu factory có side effect.

Trong Python, không nên dựa vào GIL để giả định chuỗi thao tác read-check-write là atomic. Lock tường minh làm rõ invariant và có ý nghĩa trên runtime không có GIL hoặc khi code gọi extension/native code.

## 30. Python minh họa: RW lock ưu tiên writer

Ví dụ dưới đây là RW lock đơn giản, không reentrant và không hỗ trợ nâng cấp read lock thành write lock. Khi có writer đang chờ, reader mới phải đợi để tránh writer starvation.

```python
from contextlib import contextmanager
from threading import Condition


class WriterPreferredRWLock:
    def __init__(self):
        self._condition = Condition()
        self._readers = 0
        self._writer_active = False
        self._waiting_writers = 0

    @contextmanager
    def read_lock(self):
        with self._condition:
            while self._writer_active or self._waiting_writers > 0:
                self._condition.wait()
            self._readers += 1

        try:
            yield
        finally:
            with self._condition:
                self._readers -= 1
                if self._readers == 0:
                    self._condition.notify_all()

    @contextmanager
    def write_lock(self):
        with self._condition:
            self._waiting_writers += 1
            try:
                while self._writer_active or self._readers > 0:
                    self._condition.wait()
                self._writer_active = True
            finally:
                self._waiting_writers -= 1

        try:
            yield
        finally:
            with self._condition:
                self._writer_active = False
                self._condition.notify_all()


class RWLockedMap:
    def __init__(self):
        self._rw = WriterPreferredRWLock()
        self._data = {}

    def get(self, key, default=None):
        with self._rw.read_lock():
            return self._data.get(key, default)

    def set(self, key, value):
        with self._rw.write_lock():
            self._data[key] = value
```

Đây là ví dụ giảng dạy để minh họa chính sách writer-preference, không thay thế RW lock đã được kiểm thử của thư viện chuẩn hoặc hệ thống. Cần bổ sung kiểm thử stress, cancellation/exception handling và quy tắc shutdown trước khi dùng trong sản phẩm. Không gọi read_lock lồng nhau hoặc nâng cấp read_lock thành write_lock trong implementation này.

## 31. Python minh họa: immutable snapshot map

Khi đọc nhiều và ghi ít, có thể tạo bản dict mới mỗi lần ghi rồi công bố một mapping chỉ đọc. Reader lấy tham chiếu snapshot dưới một lock ngắn, sau đó truy cập snapshot bên ngoài lock. Dict nền không được sửa sau khi publish.

```python
from threading import Lock
from types import MappingProxyType


class SnapshotMap:
    def __init__(self, initial=None):
        self._publish_lock = Lock()
        self._snapshot = MappingProxyType(dict(initial or {}))

    def snapshot(self):
        with self._publish_lock:
            return self._snapshot

    def get(self, key, default=None):
        view = self.snapshot()
        return view.get(key, default)

    def set(self, key, value):
        with self._publish_lock:
            updated = dict(self._snapshot)
            updated[key] = value
            self._snapshot = MappingProxyType(updated)

    def delete(self, key):
        with self._publish_lock:
            if key not in self._snapshot:
                return False
            updated = dict(self._snapshot)
            del updated[key]
            self._snapshot = MappingProxyType(updated)
            return True
```

Snapshot cũ vẫn hợp lệ vì dict nền của nó không bị sửa. Một lần set/delete copy O(n) entry, nên ví dụ này phù hợp khi map vừa phải và write rate thấp. Persistent hash trie/tree có thể giảm chi phí cập nhật bằng structural sharing. Trong Python, lock ngắn khi lấy/publish snapshot giúp không phụ thuộc giả định assignment con trỏ luôn đủ đồng bộ trên mọi runtime.

## 32. Benchmark để chọn cấu trúc

Benchmark cần mô phỏng workload thật thay vì chỉ gọi một method trong vòng lặp:

1. Tạo dữ liệu với kích thước gần production.
2. Tạo key phân bố đều và một kịch bản hot-key riêng.
3. Thử nhiều tỷ lệ đọc–ghi, chẳng hạn 99/1, 90/10, 50/50 và 10/90.
4. Thử nhiều mức concurrency, từ một thread tới mức tải mục tiêu.
5. Đo throughput và p50/p95/p99 latency.
6. Đo thời gian chờ lock, số lần retry, context switch và CPU utilization.
7. Đo memory allocation, GC pressure và snapshot retention.
8. Chạy warm-up và nhiều lần lặp; tách thời gian setup khỏi thời gian đo.
9. Kiểm tra correctness dưới tải, không chỉ benchmark tốc độ.
10. Báo cáo cấu hình máy, runtime, phiên bản thư viện và seed dữ liệu.

Không dùng một benchmark ngắn để kết luận về tail latency. Chạy đủ lâu để quan sát burst, compaction, resize, GC và các chu kỳ tải.

## 33. Đọc kết quả benchmark

Một số dấu hiệu:

| Quan sát | Khả năng nguyên nhân | Hướng điều tra |
|---|---|---|
| Throughput dừng tăng khi thêm thread | Lock contention hoặc hot key | Shard, giảm critical section |
| p99 tăng nhưng p50 ổn định | Queueing, lock convoy hoặc GC | Lock wait, scheduler, allocation |
| RW lock chậm hơn mutex | Read section quá ngắn hoặc overhead cao | Đo thời gian giữ lock |
| Snapshot nhanh khi đọc nhưng RAM tăng | Nhiều version còn sống | Retention, pinning, structural sharing |
| Sharding cải thiện rồi chững | Hot shard hoặc chi phí cross-shard | Phân bố hash và key skew |
| Lock-free queue retry nhiều | CAS contention/ABA protocol | So sánh queue mutex hoặc batching |
| Throughput tốt nhưng kết quả sai | Synchronization không giữ invariant | Stress test và linearizability test |

Tốc độ không thể bù cho semantics sai. Bất kỳ thay đổi cấu trúc nào cũng phải giữ các invariant và hợp đồng nhất quán đã chọn.

## 34. Ví dụ ra quyết định

**Tình huống A: cache cấu hình.** Có 99% đọc, 1% cập nhật; reader cần snapshot nhất quán cho toàn request; map có vài nghìn entry. Immutable snapshot/copy-on-write là điểm bắt đầu hợp lý. Đo chi phí copy khi cập nhật và số snapshot còn sống.

**Tình huống B: bộ đếm theo tenant.** Có 20% đọc, 80% ghi; tenant phân bố đều. Sharded counters hoặc map theo shard có thể giảm contention. Nếu chỉ cần số liệu gần đúng trong thời gian ngắn, per-thread counters rồi gộp định kỳ có thể hiệu quả; nếu cần kết quả chính xác tức thời, dùng atomic/lock cho từng counter.

**Tình huống C: bảng giá có range query.** Có nhiều reader, ít writer và cần đọc các khoảng theo thứ tự. Persistent B-tree hoặc tree có RW lock phù hợp để thử. Nếu snapshot phải nhất quán xuyên nhiều range query, giữ một root/version cho toàn tác vụ.

**Tình huống D: hàng đợi công việc.** Nhiều producer và nhiều consumer. Bắt đầu với queue mutex-protected; chỉ chuyển sang MPMC lock-free khi đo được lock là bottleneck và có thể kiểm chứng memory reclamation.

## 35. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách đúng |
|---|---|---|
| Chọn RW lock chỉ vì đọc nhiều | Overhead có thể lớn hơn lợi ích | Benchmark so với mutex |
| Chỉ nhìn tỷ lệ R/W | Bỏ qua hot key, range scan và critical-section duration | Đo operation mix và key skew |
| Dựa vào GIL cho read-modify-write | Lost update hoặc race trên runtime khác | Dùng lock/atomic rõ ràng |
| Trả snapshot nhưng value vẫn mutable | Reader có thể thấy dữ liệu đổi giữa chừng | Deep immutability hoặc copy payload |
| Dùng copy-on-write cho map rất lớn, ghi thường xuyên | O(n) copy mỗi update | Persistent structure, sharding hoặc mutable map |
| Shard theo key nhưng mọi tải dồn một key | Một shard vẫn nghẽn | Hot-key strategy hoặc batching |
| Khóa nhiều shard theo thứ tự tùy ý | Deadlock | Thứ tự khóa toàn cục |
| Coi atomic field là transaction | Invariant nhiều field bị phá | Lock/transaction bao trùm invariant |
| Tuyên bố lock-free là nhanh hơn | Retry và cache contention có thể tăng | Benchmark trên tải mục tiêu |
| Giải phóng node ngay sau publish root mới | Reader cũ có thể use-after-free | Refcount, epoch, hazard pointer hoặc RCU |
| Bỏ qua writer starvation | Ghi có thể chờ vô hạn | Chọn fairness policy và đo wait time |
| Chỉ đo throughput | Bỏ qua p99 và starvation | Đo tail latency và fairness |
| Benchmark không kiểm correctness | Tốc độ cao nhưng dữ liệu sai | Stress test và kiểm tra invariant |

## 36. Bài tập vận dụng

**Bài 1 — Tỷ lệ đọc.** Một hệ thống có 800.000 lần đọc và 200.000 lần ghi. Tỷ lệ đọc là bao nhiêu?

**Gợi ý:** 80%.

**Bài 2 — Workload.** Vì sao hai hệ thống cùng 95% đọc vẫn có thể cần cấu trúc khác nhau?

**Gợi ý:** Khác nhau về thời gian critical section, hot key, payload, range scan và yêu cầu nhất quán.

**Bài 3 — Linearizability.** Một get bắt đầu sau khi put đã trả về có được phép trả giá trị cũ hơn không?

**Gợi ý:** Không, nếu hai thao tác thuộc cùng đối tượng linearizable và không có ghi mới hơn.

**Bài 4 — RW lock.** Vì sao reader-preference có thể làm writer starvation?

**Gợi ý:** Reader mới tiếp tục vào và writer không bao giờ thấy số reader về 0.

**Bài 5 — Copy-on-write.** Với map n entry, một update copy toàn map có chi phí thời gian/bộ nhớ thêm theo bậc nào?

**Gợi ý:** O(n) cho mỗi update.

**Bài 6 — Persistent tree.** Nếu cây cân bằng có chiều cao O(log n), path copying thường tạo bao nhiêu node?

**Gợi ý:** O(log n) node cho một cập nhật cục bộ.

**Bài 7 — Sharding.** Vì sao sharding không giúp khi tất cả ghi cùng một hot key?

**Gợi ý:** Mọi thao tác vẫn rơi vào cùng shard/lock.

**Bài 8 — Deadlock.** Hai thread lấy hai lock theo thứ tự ngược nhau có thể gây điều gì?

**Gợi ý:** Chu trình chờ và deadlock.

**Bài 9 — Queue.** Một producer và một consumer cần queue đơn giản. Topology nào phù hợp?

**Gợi ý:** SPSC.

**Bài 10 — False sharing.** Vì sao hai counter riêng vẫn có thể tranh chấp cache?

**Gợi ý:** Chúng nằm cùng cache line nên cache coherence di chuyển line giữa core.

**Bài 11 — Benchmark.** Vì sao cần đo p99 latency ngoài throughput?

**Gợi ý:** Một số thao tác có thể chờ lock/GC rất lâu dù throughput trung bình tốt.

**Bài 12 — Lựa chọn.** Cache cấu hình 99% đọc, cập nhật hiếm và cần snapshot nhất quán cho mỗi request. Hướng nào đáng thử?

**Gợi ý:** Immutable snapshot/copy-on-write hoặc persistent map; đo chi phí copy và lifetime của snapshot.

## 37. Checklist chọn cấu trúc đồng thời

Trước khi triển khai, hãy trả lời:

1. **Operation mix:** tỷ lệ lookup, insert, update, delete và range scan?
2. **Key skew:** tải đều hay có hot key?
3. **Concurrency:** bao nhiêu thread/process/client hoạt động đồng thời?
4. **Critical section:** thao tác giữ khóa trong bao lâu?
5. **Consistency:** cần linearizability, snapshot hay eventual consistency?
6. **Invariant:** thao tác có cập nhật nhiều field/key cùng lúc?
7. **Read strategy:** mutex, RW lock hay immutable snapshot?
8. **Write strategy:** exclusive lock, sharding, batching hay ownership?
9. **Structure:** array, hash map, tree, queue hay persistent structure?
10. **Fairness:** reader/writer có nguy cơ starvation?
11. **Lock order:** có thể tạo deadlock khi lấy nhiều lock?
12. **Memory:** snapshot, copy và node mới cần bao nhiêu RAM?
13. **Reclamation:** reader cũ giữ node tới khi nào?
14. **Atomicity:** primitive atomic có bao trùm invariant cần giữ?
15. **Cache behavior:** có hot cache line hoặc false sharing?
16. **Benchmark:** đã đo p50/p95/p99, throughput và lock wait?
17. **Correctness:** đã stress test và kiểm tra invariant dưới tải?
18. **Fallback:** nếu tối ưu phức tạp gây lỗi, mutex baseline có đáp ứng SLA?

## 38. Tổng kết

**Hãy chọn cấu trúc đồng thời từ hai yêu cầu: workload đọc–ghi và mức nhất quán mà ứng dụng cần.** Mutex là baseline đơn giản cho mutable state. RW lock có thể tăng concurrency khi đọc dài và nhiều, nhưng có overhead và vấn đề fairness. Immutable snapshot, copy-on-write, persistent tree hoặc RCU phù hợp với read-mostly workload khi có thể trả chi phí cho writer và quản lý snapshot. Sharding, lock striping, batching và queue chuyên dụng hữu ích khi ghi phân tán hoặc dữ liệu được chia thành vùng độc lập.

Tỷ lệ R/W chỉ là một phần của bức tranh. Hot key, thời gian critical section, payload, số thread, memory reclamation và tail latency đều ảnh hưởng lựa chọn. Linearizability, snapshot consistency và eventual consistency cũng là các hợp đồng khác nhau; không thể đổi lấy throughput mà không xác định rõ hành vi reader được phép quan sát.

Hãy bắt đầu bằng một thiết kế dễ kiểm chứng, đo workload đại diện, sau đó tối ưu đúng điểm nghẽn. **Cấu trúc tốt là cấu trúc đáp ứng invariant và consistency contract trước, rồi mới đạt throughput, latency và memory budget mục tiêu.**
