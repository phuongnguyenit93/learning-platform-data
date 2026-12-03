# Cấp phát cục bộ theo luồng và tranh chấp giữa nhiều luồng

## 1. Vì sao cấp phát bộ nhớ có thể trở thành điểm nghẽn?

Một chương trình đa luồng có thể xử lý hàng nghìn yêu cầu đồng thời. Mỗi yêu cầu tạo ra các đối tượng tạm, bộ đệm, cấu trúc dữ liệu hoặc thông điệp trung gian. Nếu mọi luồng đều phải gọi vào cùng một bộ cấp phát và cùng tranh quyền trên một cấu trúc dữ liệu chung, thời gian cấp phát có thể tăng lên dù CPU vẫn còn khả năng xử lý công việc.

Một cách giảm chi phí là **cấp phát cục bộ theo luồng (thread-local allocation)**: mỗi luồng có một vùng, cache hoặc nhóm tài nguyên cấp phát riêng để phần lớn thao tác không phải tranh chấp với luồng khác. Khi cần, các vùng cục bộ mới lấy thêm bộ nhớ từ allocator chung hoặc trả lại những khối không còn dùng.

Bài học thuộc chương **Cấp phát bộ nhớ** của **RUNTIME_FUNDAMENTALS** — tìm hiểu runtime độc lập với ngôn ngữ lập trình. Runtime trong bài là runtime của **chương trình và phần mềm nói chung**, không thuộc riêng một ngôn ngữ lập trình. Những cơ chế này có thể xuất hiện trong allocator native, máy ảo, garbage collector, server đa luồng, bộ xử lý ảnh và các hệ thống xử lý song song.

**Ý chính:** cấp phát cục bộ giúp giảm tranh chấp trên đường cấp phát thông thường, nhưng không làm mọi bộ nhớ tự động trở thành riêng cho một thread. Cần phân biệt stack của thread, cache/arena của allocator, quyền sở hữu đối tượng và cách giải phóng khi đối tượng được tạo ở một thread nhưng dùng hoặc giải phóng ở thread khác.

## 2. Thread, stack và allocator là ba khái niệm khác nhau

Trước khi tìm hiểu cấp phát cục bộ, cần phân biệt:

| Khái niệm | Vai trò | Vòng đời điển hình |
| --- | --- | --- |
| **Thread** | Luồng thực thi được scheduler lập lịch | Từ lúc tạo tới khi kết thúc |
| **Thread stack** | Lưu trạng thái lời gọi, biến cục bộ và dữ liệu tạm gắn với luồng | Thường được cấp khi tạo thread và thu hồi khi thread kết thúc |
| **Heap** | Vùng cấp phát động cho dữ liệu có vòng đời linh hoạt | Theo allocator, ownership hoặc garbage collector |
| **Thread-local allocator/cache** | Vùng hoặc cấu trúc giúp một thread cấp phát/thu hồi nhanh hơn | Có thể sống cùng thread hoặc được quản lý lâu hơn bởi allocator |
| **Thread-local storage (TLS)** | Nơi lưu biến riêng cho từng thread | Giá trị riêng theo thread; không đồng nghĩa với heap riêng |

**Stack riêng không đồng nghĩa với heap riêng.** Mỗi thread thông thường có stack riêng, nhưng các thread trong cùng process vẫn có thể cấp phát từ một heap chung. Allocator có thể tổ chức thêm cache hoặc arena theo thread để giảm tranh chấp trên heap chung.

## 3. Cấp phát trên stack của từng thread

Khi một thread gọi hàm, runtime thường lưu trạng thái lời gọi vào stack của thread đó. Những biến cục bộ có kích thước và vòng đời phù hợp có thể được đặt trong stack frame. Khi hàm kết thúc, frame được thu hồi theo thứ tự lời gọi.

```text
Thread A                         Thread B
┌───────────────────┐            ┌───────────────────┐
│ Stack A           │            │ Stack B           │
│ ┌───────────────┐ │            │ ┌───────────────┐ │
│ │ Frame A1      │ │            │ │ Frame B1      │ │
│ │ local x       │ │            │ │ local y       │ │
│ └───────────────┘ │            │ └───────────────┘ │
└───────────────────┘            └───────────────────┘
```

Vì stack của mỗi thread là riêng, biến cục bộ nằm trong stack frame thường không cần khóa allocator chung khi được tạo và kết thúc theo vòng đời frame. Tuy nhiên, nếu thread đưa **địa chỉ/tham chiếu tới biến stack** cho thread khác, bên nhận phải bảo đảm biến vẫn còn sống và việc truy cập được đồng bộ.

### Ưu điểm của stack allocation

- Cấp phát và thu hồi thường rất nhanh: điều chỉnh stack pointer hoặc thao tác tương đương.
- Vòng đời gắn với lời gọi, dễ suy luận khi không để tham chiếu thoát ra ngoài.
- Không cần tìm khối trống trong heap cho mỗi biến cục bộ.
- Dữ liệu thường có tính cục bộ tốt, phù hợp với cache.

### Giới hạn

- Dung lượng stack của mỗi thread thường có giới hạn.
- Dữ liệu không thể tồn tại an toàn sau khi frame chứa nó kết thúc.
- Đệ quy sâu hoặc biến cục bộ lớn có thể gây stack overflow.
- Stack không phù hợp với mọi đối tượng có kích thước/vòng đời không xác định tại thời điểm gọi.

**Stack allocation là một dạng cấp phát cục bộ theo thread**, nhưng chủ đề rộng hơn còn gồm cache, pool và arena cấp phát động dành riêng hoặc ưu tiên cho từng thread.

## 4. Cấp phát động từ heap chung

Trong mô hình đơn giản, nhiều thread cùng gọi một allocator chung:

```text
Thread A ── allocate/free ──┐
                            │
Thread B ── allocate/free ──┼──> Shared allocator / heap
                            │
Thread C ── allocate/free ──┘
```

Allocator phải bảo vệ metadata dùng chung như free list, danh sách block, bin kích thước hoặc trạng thái vùng nhớ. Một cách triển khai đơn giản là dùng mutex/lock quanh các cấu trúc này.

Khi một thread cấp phát, nó có thể phải:

1. Lấy khóa allocator.
2. Tìm block phù hợp trong cấu trúc dữ liệu chung.
3. Cập nhật metadata và trạng thái block.
4. Nhả khóa rồi trả vùng nhớ cho bên gọi.

Khi nhiều thread cùng cấp phát/giải phóng, chúng có thể phải chờ nhau. Nếu thời gian giữ khóa dài hoặc tần suất thao tác cao, allocator trở thành điểm tranh chấp (*contention point*).

Một allocator dùng khóa chung vẫn có thể **thread-safe** và đúng về mặt chức năng. Vấn đề là khả năng mở rộng hiệu năng khi số thread tăng, chứ không phải mọi thao tác đa luồng đều mặc nhiên sai.

## 5. Tranh chấp allocator giữa nhiều thread

**Contention (tranh chấp)** xảy ra khi nhiều thread cần cùng một tài nguyên đồng bộ và phải chờ để truy cập. Với allocator, tài nguyên đó có thể là:

- Một mutex bảo vệ heap hoặc free list chung.
- Một bin chứa các block cùng kích thước.
- Metadata theo dõi block đã cấp phát/chưa cấp phát.
- Cấu trúc quản lý các vùng nhớ lớn lấy từ hệ điều hành.
- Bộ đếm hoặc cấu trúc thống kê được nhiều thread cập nhật.

### Ví dụ tranh chấp

Giả sử A, B và C liên tục cấp phát block nhỏ. Nếu mọi yêu cầu đều đi qua cùng một khóa:

```text
Thời gian →

Thread A: [lock][allocate][unlock]----------------
Thread B: ------[wait][lock][allocate][unlock]---
Thread C: ------------[wait][lock][allocate][unlock]
```

Các thao tác không thể chạy song song trong đoạn bị khóa. Khi số thread tăng, thời gian chờ có thể chiếm phần đáng kể của tổng thời gian cấp phát.

### Dấu hiệu thường gặp

- CPU tăng nhưng throughput không tăng tương ứng khi thêm thread.
- Thời gian cấp phát/giải phóng tăng theo mức đồng thời.
- Nhiều thread thường xuyên chờ cùng một lock trong profiler.
- Độ trễ p95/p99 tăng khi tải cao.
- Một số thread có CPU thấp vì đang chờ allocator thay vì làm công việc hữu ích.

Không phải mọi chậm trễ cấp phát đều do lock. Page fault, lấy thêm trang từ hệ điều hành, zero-fill, phân mảnh hoặc áp lực bộ nhớ cũng có thể là nguyên nhân.

## 6. Thread-local allocation: cấp phát từ vùng riêng của từng thread

Một hướng phổ biến là mỗi thread có một **cache hoặc vùng cấp phát cục bộ**. Khi có yêu cầu phù hợp, thread lấy block từ vùng của mình mà không phải truy cập cấu trúc chung.

```text
                    Shared backing allocator
                      /        |        \
                     v         v         v
                 Thread A  Thread B  Thread C
                 local      local     local
                 cache      cache     cache
                   |          |         |
                 alloc      alloc     alloc
```

Trong mô hình này:

- Thread A ưu tiên cấp phát từ cache/arena A.
- Thread B ưu tiên cấp phát từ cache/arena B.
- Thread C ưu tiên cấp phát từ cache/arena C.
- Khi cache cục bộ hết block, thread mới yêu cầu thêm một batch từ allocator chung.
- Khi có quá nhiều block nhàn rỗi, allocator có thể gom hoặc trả bớt bộ nhớ.

Đường cấp phát phổ biến được tách thành nhiều vùng độc lập nên giảm số lần nhiều thread phải chờ cùng một khóa.

### «Cục bộ» có thể mang nhiều nghĩa

Tùy allocator, local có thể là:

- Cache nhỏ các block đã được cấp sẵn.
- Arena riêng với metadata riêng.
- Bump pointer trong một vùng liên tục.
- Thread-local allocation buffer (TLAB) trong runtime quản lý đối tượng.
- Pool theo thread hoặc theo nhóm thread.

Không phải allocator nào cũng dùng một vùng heap riêng hoàn toàn cho từng thread. Có hệ thống chỉ giữ cache cục bộ rồi lấy block từ các arena chung khi cần.

## 7. Thread cache và free list cục bộ

Một **thread cache** thường giữ các block đã được giải phóng hoặc được allocator chuẩn bị trước, phân theo nhóm kích thước. Khi thread cần một block tương tự, nó có thể lấy trực tiếp từ cache.

Ví dụ:

```text
Thread A cache
  size class 16 B: [block][block][block]
  size class 32 B: [block][block]
  size class 64 B: [block]

Thread B cache
  size class 16 B: [block][block]
  size class 32 B: [block][block][block]
```

Khi Thread A yêu cầu 16 byte, allocator có thể lấy một block từ danh sách 16 B của A. Khi danh sách cạn, A lấy thêm một batch từ arena hoặc cấu trúc chung.

### Lợi ích

- Giảm số lần khóa cấu trúc dữ liệu chung.
- Giảm chi phí tìm block và cập nhật metadata toàn cục.
- Tăng tính cục bộ của cache CPU cho các thao tác lặp lại.
- Phù hợp với workload tạo và giải phóng nhiều đối tượng nhỏ.

### Đánh đổi

- Mỗi thread có thể giữ block nhàn rỗi trong cache, làm tăng bộ nhớ resident.
- Nhiều thread có thể tạo nhiều cache nhỏ và gây phân mảnh nội bộ.
- Thread kết thúc cần xử lý các block còn nằm trong cache.
- Nếu thread A cấp phát nhưng thread B giải phóng, cache của A và B có thể cần cơ chế phối hợp.

Thread cache giúp giảm contention nhưng không làm tổng bộ nhớ sử dụng luôn giảm.

## 8. Arena và pool cấp phát

**Arena** là một vùng bộ nhớ được quản lý như một đơn vị; allocator có thể cấp các block từ arena theo chính sách riêng. **Pool** thường quản lý các block có kích thước hoặc loại tương đối cố định để tái sử dụng nhanh.

### Arena theo thread

Mỗi thread hoặc nhóm thread có một arena riêng. Các yêu cầu cấp phát được phục vụ từ arena tương ứng, giúp giảm truy cập metadata chung.

```text
Thread A ──> Arena A ──> blocks for A
Thread B ──> Arena B ──> blocks for B
Thread C ──> Arena C ──> blocks for C

           Shared page source
                 |
          cấp thêm trang khi cần
```

### Pool theo kích thước

Pool có thể giữ block cùng kích thước để tránh tìm kiếm phức tạp và tái sử dụng hiệu quả:

| Yêu cầu | Pool có thể chọn |
| --- | --- |
| 12 byte | Size class 16 byte |
| 28 byte | Size class 32 byte |
| 55 byte | Size class 64 byte |
| 100 byte | Size class 128 byte |

Các size class chỉ là ví dụ. Nếu yêu cầu 28 byte được cấp block 32 byte, phần chênh có thể là **internal fragmentation**. Thiết kế size class cần cân bằng tốc độ tìm kiếm, số lớp kích thước và mức lãng phí.

### Khi nào arena/pool hữu ích?

- Nhiều đối tượng cùng kích thước hoặc cùng vòng đời.
- Một nhóm công việc có thể được thu hồi đồng loạt.
- Muốn giới hạn hoặc theo dõi bộ nhớ theo thành phần.
- Cần tránh khóa chung trong đường cấp phát thường xuyên.

### Khi nào cần thận trọng?

- Đối tượng sống lâu hơn arena hoặc thread tạo ra nó.
- Đối tượng được chia sẻ qua nhiều thread.
- Arena giữ lại vùng nhớ lớn sau khi workload giảm.
- Một số block bị giải phóng nhưng arena không thể trả phần trang tương ứng cho hệ điều hành.

## 9. Bump allocator và thread-local allocation buffer

Một **bump allocator** cấp phát bằng cách dịch một con trỏ tiến lên trong một vùng nhớ liên tục. Thao tác cấp phát có thể chỉ là kiểm tra giới hạn rồi tăng offset:

```text
Arena buffer
┌──────────────────────────────────────────┐
│ used │ used │ used │       free space     │
└──────────────────────────────────────────┘
                       ^
                       bump pointer

allocate(size):
    result = pointer
    pointer = pointer + aligned(size)
    return result
```

Nếu chỉ một thread thao tác trên buffer, đường cấp phát có thể rất nhanh vì không cần tìm block trống trong danh sách chung. Khi buffer hết, thread lấy vùng mới từ allocator cấp cao hơn.

### TLAB trong runtime quản lý đối tượng

Một số runtime có garbage collector dùng **thread-local allocation buffer (TLAB)** hoặc cơ chế tương tự. Mỗi thread được cấp trước một vùng nhỏ trong heap. Khi tạo đối tượng, thread bump pointer trong TLAB của mình; khi TLAB hết, runtime cấp vùng mới.

Đối tượng vẫn thuộc heap được runtime quản lý, không phải một heap độc lập không liên quan. TLAB chỉ là cách phân phối phần không gian heap cho từng thread để giảm đồng bộ trên đường tạo đối tượng.

### Khi TLAB/bump allocation không đủ

- Đối tượng lớn hơn phần còn trống có thể đi qua đường cấp phát chậm.
- Cần xin TLAB mới hoặc vùng lớn từ heap chung.
- Runtime có thể phải đồng bộ với GC hoặc cập nhật metadata.
- Đối tượng có thể sống lâu sau khi thread tạo ra nó; TLAB không quyết định vòng đời đối tượng.

## 10. Đối tượng được tạo ở một thread nhưng giải phóng ở thread khác

Đây là trường hợp quan trọng với allocator cục bộ. Giả sử:

1. Thread A cấp phát đối tượng X từ cache/arena A.
2. A gửi tham chiếu tới X cho Thread B qua queue.
3. B xử lý xong và gọi giải phóng X.

Nếu allocator giả định mọi block luôn được giải phóng bởi thread đã cấp phát, nó có thể không biết cách xử lý thao tác từ B.

### Những chiến lược thường gặp

| Chiến lược | Cách hoạt động | Đánh đổi |
| --- | --- | --- |
| **Remote free queue** | B gửi block đã giải phóng về hàng đợi thuộc arena/cache của A | Cần đồng bộ hoặc cơ chế queue an toàn; block chưa được tái sử dụng ngay |
| **Central free list** | B đưa block về cấu trúc chung | Có thể tái sử dụng linh hoạt nhưng tăng contention |
| **Owner transfer** | Quyền quản lý block/arena được chuyển theo giao thức | Phức tạp khi nhiều thread cùng giữ tham chiếu |
| **Thread-independent allocator** | Metadata cho phép bất kỳ thread nào giải phóng đúng cách | Có thể tốn thêm metadata và đồng bộ |
| **Deferred reclamation** | Ghi nhận yêu cầu giải phóng, thu hồi khi an toàn | Cần theo dõi thời điểm không còn người dùng |

### Remote free queue

Một mô hình có thể là:

```text
Thread A allocates X from Arena A
       |
       v
X is passed to Thread B
       |
       v
Thread B frees X
       |
       v
Remote-free queue of Arena A
       |
       v
Thread A / allocator drains queue
       |
       v
X becomes reusable in Arena A
```

Mô hình này giúp tránh để B sửa trực tiếp metadata cục bộ của A. Nhưng nó tạo độ trễ thu hồi: block đã được giải phóng về mặt logic nhưng chưa chắc đã sẵn sàng cho cấp phát tiếp theo ngay lập tức.

### Cần phân biệt free với reclaim

Một API giải phóng có thể đánh dấu block không còn được chương trình sử dụng. Nhưng allocator chỉ có thể tái sử dụng hoặc trả trang cho hệ điều hành khi các điều kiện quản lý nội bộ đã đáp ứng. Trong runtime có garbage collection, thời điểm đối tượng không còn reachable và thời điểm vùng nhớ được thu hồi cũng có thể khác nhau.

## 11. Ownership và vòng đời của vùng cấp phát

Cấp phát cục bộ hiệu quả nhất khi vùng dữ liệu có **quyền sở hữu và vòng đời rõ ràng**. Một số mô hình:

- Thread tạo và dùng đối tượng, rồi tự giải phóng trước khi kết thúc tác vụ.
- Thread tạo một batch dữ liệu, chuyển quyền sở hữu toàn bộ batch sang thread xử lý khác.
- Một arena thuộc về một request/job và được reset khi công việc hoàn tất.
- Một pool dùng chung nhưng thao tác lấy/trả block được đồng bộ.
- Runtime quản lý đối tượng bằng GC, trong khi tài nguyên hệ thống được đóng tường minh.

### Arena theo request/job

Nếu một request tạo nhiều đối tượng tạm có cùng vòng đời, có thể cấp phát tất cả từ một arena gắn với request. Khi request kết thúc và không còn tham chiếu thoát ra ngoài, arena được reset hoặc thu hồi theo chính sách.

```text
Request R1
  └─ Arena R1: object A, B, C
       └─ request completes → reset/release arena

Request R2
  └─ Arena R2: object D, E
       └─ request completes → reset/release arena
```

Cách này giảm chi phí giải phóng từng đối tượng, nhưng chỉ an toàn nếu không còn thread hoặc thành phần khác sử dụng dữ liệu sau khi arena bị reset. Nếu một đối tượng thoát khỏi vòng đời request, cần chuyển nó sang vùng có vòng đời dài hơn hoặc sao chép dữ liệu cần giữ.

## 12. Thread-local storage không phải thread-local heap

**Thread-local storage (TLS)** cho phép mỗi thread có một giá trị riêng cho một biến hoặc khóa dữ liệu. Ví dụ, mỗi thread có thể lưu ID, bộ đếm hoặc context riêng.

```text
Thread A: tls.request_id = "A-17"
Thread B: tls.request_id = "B-42"
Thread C: tls.request_id = "C-09"
```

Các giá trị TLS không tự chia sẻ với nhau. Nhưng điều đó không có nghĩa mỗi thread có một heap riêng. Một biến TLS có thể chứa con trỏ tới đối tượng được cấp phát từ heap chung; đối tượng đó vẫn có thể được chia sẻ nếu chương trình truyền tham chiếu đi nơi khác.

Phân biệt:

| Cơ chế | Điều được giữ riêng |
| --- | --- |
| **Thread stack** | Stack frame và dữ liệu gắn với lời gọi của thread |
| **TLS** | Giá trị của biến theo từng thread |
| **Thread cache** | Block/metadata allocator được thread ưu tiên sử dụng |
| **Thread arena** | Vùng hoặc nhóm vùng cấp phát được gắn với thread |

Một hệ thống có thể sử dụng đồng thời cả bốn cơ chế.

## 13. False sharing và tranh chấp metadata

Ngay cả khi mỗi thread có biến hoặc bộ đếm riêng, hiệu năng vẫn có thể giảm do **false sharing**. Hiện tượng này xảy ra khi dữ liệu được cập nhật bởi các core khác nhau nằm trên cùng cache line. Cache coherence phải xử lý việc các core liên tục giành quyền sở hữu cache line, dù chúng không ghi cùng một biến logic.

Ví dụ, hai bộ đếm riêng biệt được đặt cạnh nhau:

```text
Cache line
┌────────────────────────────────────────┐
│ counter_A │ counter_B │ other metadata │
└────────────────────────────────────────┘
      ^           ^
    Core A      Core B
```

Nếu Core A liên tục ghi counter_A và Core B ghi counter_B, cache line có thể qua lại giữa các core. Đây không phải lock contention, nhưng vẫn gây chi phí đồng bộ cache.

### Liên hệ với allocator

- Metadata của các cache cục bộ có thể vô tình nằm trên cùng cache line.
- Bộ đếm cấp phát theo thread đặt sát nhau có thể gây false sharing.
- Một cấu trúc free list dùng chung có thể gây cả lock contention lẫn tranh chấp cache line.

Giải pháp có thể gồm padding/alignment, tách metadata theo thread hoặc thay đổi bố trí dữ liệu. Nhưng padding làm tăng dung lượng bộ nhớ; chỉ nên áp dụng sau khi profiler cho thấy false sharing thực sự đáng kể.

## 14. Phân mảnh và giữ lại bộ nhớ trong allocator cục bộ

Cấp phát cục bộ giảm contention nhưng có thể làm bộ nhớ khó tái sử dụng toàn cục.

### Internal fragmentation

Block được cấp lớn hơn yêu cầu vì allocator làm tròn theo size class hoặc alignment. Ví dụ yêu cầu 33 byte nhưng nhận block 48 byte; phần chênh không dùng được cho đối tượng đó.

### External fragmentation

Tổng vùng nhớ trống có thể đủ lớn nhưng bị chia thành nhiều khoảng nhỏ, không tạo được block liên tục theo yêu cầu. Mức độ và cách biểu hiện phụ thuộc allocator và kiểu vùng nhớ.

### Cache/arena giữ bộ nhớ nhàn rỗi

Thread A có thể giữ nhiều block trong cache dù tải của A đã giảm. Thread B lại cần block mới và phải xin thêm từ hệ thống vì allocator chưa chuyển block nhàn rỗi của A sang B.

Đây là một đánh đổi của phân vùng theo thread: giảm đồng bộ nhưng có thể giảm khả năng chia sẻ linh hoạt giữa các vùng cục bộ.

### Chính sách cân bằng

- Giới hạn kích thước thread cache và số block giữ lại.
- Trả batch nhàn rỗi về arena chung theo ngưỡng.
- Thu hồi hoặc gộp arena khi thread kết thúc.
- Dùng cơ chế cân bằng giữa arena khi mất cân đối.
- Theo dõi cả memory footprint và contention, không chỉ thời gian cấp phát.

## 15. Thread kết thúc: xử lý cache và arena ra sao?

Khi thread kết thúc, allocator cần quyết định xử lý các block và metadata thuộc cache/arena của thread đó:

1. **Flush cache:** trả block nhàn rỗi về allocator chung hoặc arena quản lý.
2. **Chuyển quyền quản lý:** gắn vùng nhớ vào allocator toàn cục để thread khác có thể sử dụng.
3. **Giữ arena để tái sử dụng:** nếu thread được tạo lại thường xuyên hoặc allocator dùng worker pool, có thể giữ cache trong một đơn vị worker lâu sống.
4. **Thu hồi trang:** trả những trang hoàn toàn không còn sử dụng cho hệ điều hành nếu có thể.

Nếu đối tượng được cấp phát từ arena của thread đã kết thúc nhưng vẫn còn được thread khác tham chiếu, allocator phải bảo đảm vùng đó chưa bị thu hồi. Đây là lý do **vòng đời thread và vòng đời đối tượng không nhất thiết trùng nhau**.

### Thread pool thay đổi đặc điểm vòng đời

Với thread pool, một thread có thể xử lý nhiều request liên tiếp. Cache cục bộ có thể được tái sử dụng giữa các request, giúp giảm chi phí cấp phát. Nhưng nếu cache không có giới hạn, một worker từng xử lý request lớn có thể giữ bộ nhớ nhàn rỗi trong thời gian dài.

Do đó, allocator hoặc runtime có thể cần ngưỡng flush, trim, scavenging hoặc chính sách thu hồi theo áp lực bộ nhớ.

## 16. So sánh các chiến lược cấp phát đa luồng

| Chiến lược | Đường cấp phát | Điểm mạnh | Rủi ro/đánh đổi |
| --- | --- | --- | --- |
| **Một heap với khóa chung** | Mọi thread dùng cấu trúc chung có khóa | Đơn giản, dễ quản lý tính nhất quán | Contention tăng khi mức đồng thời cao |
| **Per-thread cache** | Lấy block từ cache cục bộ; thiếu thì xin thêm batch | Nhanh cho cấp phát nhỏ/lặp lại | Giữ bộ nhớ cục bộ, xử lý cross-thread free |
| **Per-thread/per-core arena** | Mỗi thread/core ưu tiên vùng riêng | Giảm truy cập metadata chung | Mất cân bằng vùng, phân mảnh và remote free |
| **Size-class pool** | Lấy block từ pool theo kích thước | Đường tìm kiếm nhanh, tái sử dụng block | Internal fragmentation, nhiều pool |
| **Bump/TLAB** | Tăng con trỏ trong buffer cục bộ | Rất nhanh cho cấp phát tuần tự | Phù hợp với vòng đời/đường cấp phát nhất định; buffer hết cần slow path |
| **Lock-free allocator structure** | Dùng atomic/thuật toán không khóa theo thiết kế | Có thể giảm chờ khóa | Khó thiết kế, có thể gặp retry/ABA và contention trên atomic |

Không có chiến lược nào luôn tốt nhất. Allocator thực tế thường kết hợp nhiều tầng: thread cache, size classes, arenas và một cơ chế lấy trang chung.

## 17. Sơ đồ tổng hợp đường cấp phát nhanh và chậm

```mermaid
flowchart TD
    REQ["Thread yêu cầu cấp phát"] --> LOCAL{"Local cache/TLAB còn block phù hợp?"}
    LOCAL -->|"Có"| FAST["Cấp phát từ vùng cục bộ"]
    LOCAL -->|"Không"| ARENA{"Arena cục bộ còn vùng?"}
    ARENA -->|"Có"| REFILL["Lấy block/vùng từ arena"]
    ARENA -->|"Không"| GLOBAL["Yêu cầu allocator chung / OS"]
    GLOBAL --> REFILL
    REFILL --> FAST
    FAST --> USE["Sử dụng đối tượng"]
    USE --> FREE{"Giải phóng bởi thread sở hữu?"}
    FREE -->|"Có"| CACHE["Đưa về local cache/arena"]
    FREE -->|"Không"| REMOTE["Remote-free queue hoặc cơ chế chung"]
    REMOTE --> RECLAIM["Chủ sở hữu/allocator thu hồi"]
    CACHE --> REUSE["Tái sử dụng hoặc flush khi cần"]
    RECLAIM --> REUSE
```

Đây là mô hình tổng hợp, không phải thuật toán bắt buộc. Một allocator có thể bỏ qua arena, dùng cache theo CPU, dùng metadata theo nhóm thread hoặc có đường giải phóng khác. Sơ đồ nhấn mạnh rằng thao tác phổ biến có thể nhanh, còn refill, remote free và thu hồi thường cần phối hợp nhiều hơn.

## 18. Garbage collector và cấp phát cục bộ theo thread

Trong runtime có garbage collector, cấp phát đối tượng vẫn có thể cần đồng bộ nếu mọi thread cùng cập nhật một con trỏ heap chung. Một số runtime cấp cho mỗi thread một **TLAB** hoặc vùng cấp phát riêng:

- Thread tạo đối tượng bằng cách tăng con trỏ trong TLAB.
- Khi TLAB hết, thread xin vùng mới từ heap.
- Đối tượng được ghi nhận theo quy tắc GC để collector có thể tìm và quản lý.
- Khi GC diễn ra, runtime có thể tạm dừng một số thread, phối hợp các thread hoặc dùng chiến lược concurrent/parallel tùy collector.

TLAB giảm đồng bộ cho thao tác tạo đối tượng thông thường, nhưng không loại bỏ công việc của GC. Đối tượng sống lâu vẫn chiếm heap; cấp phát nhanh nhưng tỷ lệ đối tượng ngắn hạn lớn có thể làm tăng tần suất thu gom.

### Cấp phát cục bộ không có nghĩa GC cục bộ

Một đối tượng được tạo trong TLAB của Thread A có thể được tham chiếu bởi Thread B. Collector phải xem xét toàn bộ các tham chiếu và quy tắc an toàn của runtime, không chỉ vùng TLAB của thread tạo đối tượng.

## 19. Đo hiệu năng và phát hiện contention

Không nên kết luận allocator chậm chỉ vì số lần cấp phát nhiều. Cần đo cả tốc độ cấp phát, thời gian chờ, chi phí thu hồi và lượng bộ nhớ giữ lại.

| Chỉ số | Ý nghĩa | Cách diễn giải |
| --- | --- | --- |
| **Allocation rate** | Số byte hoặc đối tượng được cấp phát mỗi giây | Tải cấp phát thực tế |
| **Allocation latency** | Thời gian cho mỗi yêu cầu cấp phát | Phát hiện đường cấp phát chậm |
| **Lock wait/hold time** | Thời gian chờ và giữ khóa allocator | Đo mức contention do đồng bộ |
| **Remote free rate** | Tỷ lệ block được giải phóng bởi thread khác | Đánh giá mức độ lệch giữa thread cấp phát và giải phóng |
| **Cache hit/refill rate** | Tần suất lấy block cục bộ so với phải xin thêm | Đánh giá hiệu quả local cache |
| **Memory footprint/RSS** | Bộ nhớ tiến trình chiếm trong hệ thống | Phát hiện cache/arena giữ lại nhiều bộ nhớ |
| **Fragmentation** | Phần bộ nhớ bị lãng phí do kích thước/định dạng phân bổ | Đánh giá chi phí size classes và vùng rời rạc |
| **GC pause/collection frequency** | Chi phí thu gom trong runtime có GC | Phân biệt allocation throughput với chi phí thu gom |

### Thử nghiệm theo mức đồng thời

Một benchmark hữu ích nên chạy cùng workload với số thread tăng dần, ví dụ 1, 2, 4, 8, 16. Theo dõi throughput và độ trễ cấp phát. Nếu throughput gần như không tăng hoặc giảm trong khi lock wait tăng, allocator có thể là điểm tranh chấp. Nếu lock wait thấp nhưng RSS tăng mạnh, vấn đề có thể là cache/arena giữ bộ nhớ hoặc phân mảnh.

### Cẩn thận với benchmark vi mô

Một benchmark chỉ cấp phát rồi giải phóng block nhỏ liên tục có thể không đại diện cho ứng dụng thật. Workload thực tế còn có kích thước đối tượng khác nhau, vòng đời dài/ngắn, chuyển đối tượng giữa thread, GC, I/O và tải downstream. Hãy dùng cả microbenchmark để hiểu cơ chế lẫn profile của workload thực tế.

## 20. Ví dụ vận dụng: server xử lý yêu cầu đồng thời

Giả sử một server có 8 worker thread. Mỗi yêu cầu tạo một số đối tượng tạm để phân tích dữ liệu, chuẩn hóa trường và tạo response.

### Mô hình A — allocator chung

Mỗi worker gọi cùng allocator. Nếu allocator dùng một lock chung cho size class phổ biến, nhiều worker có thể chờ nhau khi tạo và giải phóng object.

### Mô hình B — cache cục bộ theo thread

Mỗi worker giữ cache các block nhỏ. Phần lớn yêu cầu được cấp phát từ cache của worker; chỉ khi cache hết mới lấy batch từ arena chung.

### Mô hình C — arena theo request

Mỗi request dùng một arena riêng cho các đối tượng tạm. Khi request hoàn tất, arena được reset nếu không còn dữ liệu nào thoát khỏi vòng đời request.

| Tiêu chí | Mô hình A | Mô hình B | Mô hình C |
| --- | --- | --- | --- |
| Độ phức tạp | Thấp | Trung bình | Trung bình đến cao |
| Contention allocator | Có thể cao khi tải lớn | Giảm trên fast path | Có thể thấp nếu arena cục bộ |
| Thu hồi dữ liệu | Từng block theo allocator | Cache và allocator quản lý | Có thể thu hồi cả arena theo request |
| Dữ liệu thoát khỏi request | Thường linh hoạt | Thường linh hoạt | Cần chuyển/copy sang vùng sống lâu hơn |
| Bộ nhớ giữ lại | Tùy allocator chung | Cache từng worker có thể giữ block | Arena có thể giữ vùng đến khi reset |
| Phù hợp | Workload đơn giản, tải vừa | Nhiều allocation nhỏ lặp lại | Nhiều đối tượng tạm có cùng vòng đời |

Không nên chọn mô hình chỉ theo số thread. Cần xét kích thước và vòng đời đối tượng, tỷ lệ remote free, mức độ chia sẻ và giới hạn bộ nhớ.

## 21. Những lỗi thiết kế và cách phòng tránh

### Đối tượng thoát khỏi arena quá sớm

Nếu request kết thúc và arena được reset trong khi một callback hoặc thread khác còn giữ tham chiếu tới đối tượng, dữ liệu có thể bị ghi đè hoặc truy cập sau khi hết vòng đời. Cần đồng bộ hoàn tất công việc, chuyển quyền sở hữu hoặc sao chép dữ liệu cần giữ.

### Remote free không được xử lý

Nếu allocator chỉ cho phép thread sở hữu giải phóng block nhưng API không nêu điều đó, thread khác có thể làm hỏng metadata. Cần dùng allocator hỗ trợ cross-thread free hoặc quy định ownership rõ.

### Cache giữ quá nhiều bộ nhớ

Thread pool sống lâu có thể giữ cache lớn sau đợt tải cao. Cần giới hạn cache, flush theo ngưỡng hoặc trim khi áp lực bộ nhớ tăng.

### Khóa quá rộng

Một mutex bảo vệ toàn bộ allocator khiến các thao tác độc lập phải chờ nhau. Có thể chia theo size class/arena hoặc dùng cache cục bộ, nhưng phải đo để tránh tăng độ phức tạp không cần thiết.

### Tái sử dụng block khi còn người dùng

Đưa block về pool khi thread khác vẫn còn tham chiếu là lỗi vòng đời nghiêm trọng. Cần ownership, reference counting, epoch/hazard mechanism hoặc một giao thức đảm bảo không còn người dùng trước khi tái sử dụng.

## 22. Checklist thiết kế và vận hành

- [ ] Phân biệt dữ liệu nằm trên stack, heap chung, TLS, thread cache hay arena.
- [ ] Xác định thread nào cấp phát và thread nào có thể giải phóng đối tượng.
- [ ] Ghi rõ ownership và thời điểm đối tượng hết vòng đời.
- [ ] Đánh giá allocator dùng lock chung hay các vùng/cache phân tán.
- [ ] Kiểm tra cache hit/refill và remote-free rate.
- [ ] Giới hạn dung lượng cache/arena để tránh giữ bộ nhớ quá mức.
- [ ] Kiểm tra xử lý cache/arena khi thread kết thúc hoặc worker được thay thế.
- [ ] Bảo đảm shared object được đồng bộ đúng khi nhiều thread cùng truy cập.
- [ ] Kiểm tra false sharing nếu metadata riêng vẫn gây tranh chấp cache line.
- [ ] Đo allocation latency, lock wait, throughput, RSS và fragmentation ở workload thực.
- [ ] Với runtime có GC, theo dõi cả allocation rate và chi phí thu gom.
- [ ] Kiểm thử tải tăng dần và trường hợp đối tượng được chuyển giữa các thread.

## 23. Những ngộ nhận phổ biến

| Ngộ nhận | Cách hiểu chính xác |
| --- | --- |
| «Mỗi thread có stack riêng nên cũng có heap riêng.» | Stack riêng không đồng nghĩa heap riêng; heap có thể được dùng chung. |
| «Thread-safe allocator không thể có contention.» | Thread-safe bảo đảm đúng khi truy cập đồng thời; nhiều thread vẫn có thể chờ cùng lock. |
| «Thread-local cache làm bộ nhớ luôn giảm.» | Cache cục bộ có thể giữ nhiều block nhàn rỗi và tăng RSS. |
| «Đối tượng được thread A tạo phải do A giải phóng.» | Điều này phụ thuộc allocator và ownership contract; nhiều allocator hỗ trợ cross-thread free. |
| «Cấp phát từ TLAB nghĩa là đối tượng chỉ thread tạo mới được dùng.» | TLAB là vùng cấp phát cục bộ; đối tượng có thể được chia sẻ nếu runtime và chương trình cho phép. |
| «COW hoặc shared memory giải quyết contention allocator.» | Chúng giải quyết những vấn đề khác; đồng bộ allocator vẫn cần được thiết kế. |
| «Lock-free luôn nhanh hơn lock-based.» | Atomic retry, cache contention và độ phức tạp có thể khiến lock-free không tốt hơn trong workload cụ thể. |
| «Remote free có thể tái sử dụng ngay trong cache của thread giải phóng.» | Một số allocator phải chuyển block về owner hoặc cấu trúc chung trước khi tái sử dụng. |
| «Tăng số worker luôn tăng throughput.» | Allocator, RAM, cache coherence hoặc downstream service có thể trở thành điểm nghẽn. |
| «Tăng stack size giải quyết mọi vấn đề cấp phát.» | Stack và heap/allocator là các cơ chế khác nhau; cần xác định đúng nguồn bộ nhớ bị thiếu. |

## 24. Tự kiểm tra

**Câu 1.** Mỗi thread có stack riêng. Điều đó có chứng minh mỗi thread có một heap riêng không?

**Câu 2.** Một allocator dùng mutex chung vẫn đúng khi nhiều thread gọi đồng thời. Vấn đề hiệu năng nào vẫn có thể xảy ra?

**Câu 3.** Vì sao thread cache có thể giảm contention nhưng làm RSS tăng?

**Câu 4.** Thread A cấp phát đối tượng X, chuyển X cho B và B giải phóng X. Allocator cần hỗ trợ hoặc quy định điều gì?

**Câu 5.** Tại sao bump allocator phù hợp với TLAB hoặc vùng cấp phát có vòng đời theo batch?

**Câu 6.** Một request dùng arena riêng. Điều kiện nào phải đúng trước khi reset arena?

**Câu 7.** Hai thread cập nhật hai biến riêng nhưng cùng nằm trên một cache line. Hiện tượng nào có thể làm hiệu năng giảm?

**Câu 8.** Benchmark cho thấy lock wait thấp nhưng RSS tăng sau khi tải giảm. Nên kiểm tra điều gì?

### Gợi ý đáp án

1. **Không.** Stack riêng là vùng cho trạng thái lời gọi; heap có thể là tài nguyên chung của process hoặc được allocator chia thành nhiều arena/cache.
2. **Lock contention:** các thread phải chờ nhau để vào vùng được bảo vệ, làm throughput không tăng theo số thread.
3. Mỗi thread có thể giữ block nhàn rỗi riêng thay vì trả ngay về vùng chung; nhiều cache cộng lại làm bộ nhớ giữ lại tăng.
4. Allocator phải hỗ trợ **cross-thread free** (ví dụ remote-free queue hoặc cấu trúc chung), hoặc API phải quy định thread/owner chịu trách nhiệm giải phóng.
5. Bump allocator cấp phát bằng cách tăng con trỏ; phù hợp khi có nhiều cấp phát tuần tự và có thể thu hồi cả vùng theo batch.
6. Phải bảo đảm không còn thread, callback hoặc thành phần nào giữ và truy cập tham chiếu tới dữ liệu trong arena.
7. **False sharing**, do cache coherence phải chuyển quyền sở hữu cache line giữa các core.
8. Kiểm tra thread cache, arena retention, giới hạn flush/trim, block nhàn rỗi và fragmentation.

## 25. Ghi nhớ

Khi phân tích hiệu năng cấp phát trong chương trình đa luồng, hãy hỏi:

1. **Dữ liệu được cấp ở đâu?** Stack, heap chung, TLAB, thread cache hay arena?
2. **Ai đang tranh chấp?** Các thread có cùng khóa, free list, metadata hoặc cache line không?
3. **Ai sở hữu dữ liệu?** Thread tạo có phải thread giải phóng, hay có remote free?
4. **Vòng đời kết thúc lúc nào?** Có thể thu hồi theo frame, request, batch, thread hay chỉ khi GC chạy?
5. **Chi phí đang nằm ở đâu?** Lock wait, page fault, remote free, fragmentation, cache retention hay GC?

Cấp phát cục bộ theo thread giúp giảm truy cập cấu trúc allocator dùng chung bằng stack, cache, pool, arena hoặc TLAB. Những kỹ thuật này có thể tăng throughput khi nhiều thread tạo và giải phóng dữ liệu thường xuyên, nhưng cần quản lý quyền sở hữu, giải phóng chéo luồng, bộ nhớ nhàn rỗi và đồng bộ. Đánh giá đúng phải dựa trên workload và số liệu thực tế, không chỉ dựa vào việc allocator có được gọi là thread-safe hay không.

Đối với **runtime của chương trình và phần mềm nói chung**, hiểu mối quan hệ giữa stack, heap, thread-local allocator và shared allocator giúp giải thích vì sao chương trình đa luồng có thể chậm ở thao tác cấp phát, vì sao tăng worker không luôn tăng throughput và vì sao tối ưu allocator cần cân bằng cả thời gian lẫn footprint bộ nhớ.
