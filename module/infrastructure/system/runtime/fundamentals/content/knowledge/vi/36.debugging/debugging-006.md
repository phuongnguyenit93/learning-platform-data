# Ảnh chụp heap, quan hệ giữ tham chiếu và điều tra tăng bộ nhớ

Một process có thể tăng mức sử dụng bộ nhớ dù số request đang xử lý không đổi. Có thể ứng dụng tạo quá nhiều object tạm thời, cache giữ dữ liệu lâu hơn dự kiến, listener hoặc timer không được tháo bỏ, hay một cấu trúc dữ liệu vẫn còn được tham chiếu từ một nơi sống lâu. Chỉ nhìn tổng memory usage thường không cho biết object nào đang tồn tại và vì sao nó chưa được thu hồi. **Heap snapshot** giúp quan sát các object trong heap và quan hệ tham chiếu giữa chúng; **retaining path** cho biết đường tham chiếu đang giữ một object có thể sống; **dominator tree** giúp tìm object có ảnh hưởng lớn tới một vùng object khác.

Bài thuộc chương **Gỡ lỗi** của module **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Trong module, runtime là runtime của chương trình và phần mềm nói chung, không thuộc riêng một ngôn ngữ lập trình. Bài trình bày cách đọc heap snapshot như một đồ thị object, phân biệt shallow size với retained size, tìm GC root và retaining path, dùng dominator tree và so sánh nhiều snapshot để điều tra memory growth. Bài cũng phân biệt heap với native/off-heap memory, allocation churn với object bị giữ lâu, và các rủi ro khi tạo hoặc chia sẻ dump chẩn đoán.

Sau bài học, bạn có thể:

- Giải thích heap snapshot ghi nhận điều gì và không ghi nhận điều gì.
- Đọc object graph, reference edge và GC root.
- Phân biệt shallow size, retained size và tổng kích thước được quy thuộc.
- Dùng retaining path để tìm nguyên nhân object chưa thể được thu hồi.
- Hiểu dominator tree và giới hạn của retained-size estimate.
- Phân biệt object allocation cao với object retention kéo dài.
- So sánh snapshot theo cùng workload để tìm nhóm object tăng bất thường.
- Kết hợp heap snapshot với allocation profile, GC metrics và process memory metrics.
- Phân biệt heap growth với RSS, native memory, direct buffer, mmap và memory fragmentation.
- Điều tra cache, listener, callback, queue, thread-local và các cấu trúc giữ tham chiếu.
- Thu thập dump có kiểm soát và bảo vệ dữ liệu nhạy cảm trong snapshot.

## 1. Heap và object trong runtime

**Heap** là vùng bộ nhớ mà runtime hoặc chương trình dùng để quản lý các object/dữ liệu có vòng đời không gắn đơn giản với một lời gọi hàm. Cách tổ chức cụ thể phụ thuộc runtime và hệ thống cấp phát; không phải mọi chương trình đều có cùng mô hình heap hay garbage collector.

Trong runtime có garbage collection (GC), heap thường chứa các object mà runtime theo dõi để xác định object nào còn reachable từ những điểm bắt đầu được xem là root. Object không còn reachable có thể trở thành ứng viên thu hồi theo chính sách GC.

Trong runtime không có GC, heap snapshot hoặc công cụ tương đương có thể cung cấp thông tin về allocation, block, ownership hoặc reference tùy hệ thống. Các thuật ngữ GC root, retained size và dominator tree chỉ áp dụng trực tiếp khi công cụ có mô hình object graph và reachability tương ứng.

### 1.1. Object và reference

Một object có thể chứa:

- Giá trị primitive hoặc scalar.
- Reference tới object khác.
- Mảng hoặc collection chứa nhiều reference.
- Metadata do runtime quản lý.
- Trạng thái nội bộ như type/class, kích thước hoặc allocation site nếu công cụ thu thập được.

Reference là một cạnh trong đồ thị object. Một object có thể được nhiều object khác tham chiếu. Vì vậy, xóa một reference chưa chắc làm object trở nên unreachable nếu vẫn còn đường tham chiếu khác từ root.

### 1.2. Reachability

Một object được xem là reachable nếu có ít nhất một đường tham chiếu hợp lệ từ một root mà runtime/công cụ coi là điểm bắt đầu sống. Nếu không còn đường như vậy, object có thể được thu hồi khi GC thực hiện chu kỳ phù hợp.

Reachable không đồng nghĩa object còn cần cho nghiệp vụ. Một object có thể vẫn reachable do bug giữ reference, dù request đã kết thúc từ lâu. Đây là một nguyên nhân phổ biến của memory leak trong chương trình managed.

## 2. Heap snapshot là gì?

**Heap snapshot** là ảnh chụp dữ liệu về các object đang được heap/runtime quản lý tại một thời điểm, thường kèm thông tin về type, size, reference và một số metadata. Tùy công cụ, snapshot có thể biểu diễn:

- Danh sách object hoặc allocation block.
- Loại/type/class của object.
- Shallow size hoặc kích thước object trực tiếp.
- Reference edge tới object khác.
- Root hoặc nhóm root.
- Allocation site/stack trace nếu có.
- Trạng thái hoặc metadata GC mà runtime cung cấp.

Heap snapshot giúp trả lời: object nào đang chiếm heap, object nào tăng số lượng, object nào giữ một vùng object lớn và đường tham chiếu nào khiến chúng còn sống.

### 2.1. Snapshot không phải toàn bộ bộ nhớ process

Heap snapshot thường không bao gồm hoặc không mô tả đầy đủ:

- Native allocation ngoài heap managed.
- Stack memory của mọi thread theo cùng mức chi tiết.
- Memory-mapped file hoặc shared memory.
- Direct/off-heap buffer nếu runtime quản lý riêng.
- Code cache/JIT memory.
- Kernel memory, page cache hoặc memory của process khác.
- Fragmentation và allocator metadata theo cách có thể suy ra trực tiếp.

Do đó, heap snapshot không thể một mình giải thích mọi mức tăng RSS hoặc working set.

### 2.2. Snapshot là một thời điểm, không phải lịch sử

Một snapshot cho biết trạng thái tại thời điểm capture. Nó không tự cho biết:

- Object được tạo lúc nào.
- Object đã tồn tại bao lâu.
- Tốc độ allocation.
- Object có được dùng thường xuyên hay không.
- Object sẽ còn sống sau GC tiếp theo hay không.

Muốn biết xu hướng, cần nhiều snapshot có điều kiện so sánh phù hợp và các công cụ bổ sung như allocation profiling, GC metrics hoặc event tracing.

### 2.3. Capture semantics phụ thuộc công cụ

Một số công cụ yêu cầu hoặc chủ động chạy GC trước khi capture; một số khác chụp trạng thái hiện tại. Có công cụ dừng process hoặc runtime trong lúc thu thập; công cụ khác thu thập theo cách ít dừng hơn nhưng có thể tạo snapshot không nhất quán hoàn toàn.

Luôn kiểm tra snapshot được tạo:

- Trước hay sau một lần GC.
- Có yêu cầu full/major GC hay không.
- Có dừng toàn bộ thread không.
- Có bỏ qua một số vùng/object không.
- Có chứa allocation stack trace hay không.

Không nên so sánh hai snapshot có capture semantics khác nhau mà không tính tới khác biệt đó.

## 3. Object graph và GC roots

Heap snapshot có thể được hiểu như một đồ thị có hướng:

- **Node:** object hoặc vùng dữ liệu được công cụ biểu diễn.
- **Edge:** reference hoặc quan hệ giữ object.
- **Root:** điểm bắt đầu mà từ đó runtime xem xét reachability.

~~~mermaid
flowchart TD
    R["GC roots"] --> G["Global registry"]
    R --> S["Thread stack / runtime handle"]
    G --> A["Application manager"]
    A --> C["Cache"]
    C --> X["Cached entry"]
    X --> D["Large payload"]
    S --> Q["Pending task"]
    Q --> X
~~~

Sơ đồ minh họa một object có thể được giữ bởi nhiều đường khác nhau. Dù một đường bị gỡ bỏ, object vẫn reachable nếu còn đường khác từ root.

### 3.1. Những root thường gặp

Tùy runtime, root có thể gồm:

- Global/static variable hoặc registry sống trong vòng đời process.
- Stack frame và local reference của thread đang hoạt động.
- Runtime handle hoặc persistent handle.
- Thread-local storage.
- Callback/event registry.
- Runtime internal structure.
- Native handle được runtime nhận diện.
- Một số reference do debugger/profiler hoặc embedding host giữ.

Danh sách cụ thể phụ thuộc runtime và công cụ. Không nên giả định mọi công cụ đặt tên hoặc nhóm root giống nhau.

### 3.2. Root không nhất thiết là nơi gây lỗi

Root là điểm bắt đầu để truy vết reachability. Một root hợp lệ như global registry có thể giữ object do một cấu trúc con bị quên xóa. Nguyên nhân thực tế thường nằm ở đường tham chiếu trung gian hoặc logic quản lý vòng đời, không phải bản thân root.

### 3.3. Một object có thể có nhiều retaining path

Nếu object được tham chiếu từ cache và từ pending task, xóa khỏi cache vẫn chưa đủ. Cần tìm các đường giữ quan trọng khác. Một số công cụ hiển thị một retaining path đại diện hoặc đường ngắn nhất; điều đó không chứng minh chỉ có một đường tham chiếu.

## 4. Shallow size và retained size

Hai loại kích thước thường được dùng khi đọc heap snapshot:

- **Shallow size:** kích thước bộ nhớ được quy cho chính object, không tính các object khác mà nó tham chiếu.
- **Retained size:** lượng bộ nhớ có thể trở nên không còn reachable nếu object đó bị loại khỏi đồ thị theo mô hình dominator của snapshot.

### 4.1. Ví dụ

Giả sử:

- Một cache object có shallow size 64 byte.
- Cache giữ một map có shallow size 2 KB.
- Map giữ 10.000 entry.
- Mỗi entry giữ một payload trung bình 4 KB.

Cache object chỉ có shallow size nhỏ, nhưng retained size có thể lớn vì nó thống trị một phần lớn object graph.

### 4.2. Shallow size không cho biết tác động toàn cục

Một object nhỏ có thể là đầu mối giữ hàng nghìn object khác. Ngược lại, một array lớn có thể có shallow size lớn nhưng retained size không lớn hơn nhiều nếu các phần tử được tham chiếu từ những root khác.

### 4.3. Retained size không phải số byte chắc chắn được trả lại OS

Retained size là cách quy thuộc trong object graph. Nếu object trở nên unreachable:

- GC có thể chưa chạy ngay.
- Finalizer hoặc cleanup semantics có thể trì hoãn việc thu hồi.
- Allocator có thể giữ vùng nhớ để tái sử dụng thay vì trả ngay về OS.
- Một số tài nguyên native cần cơ chế giải phóng riêng.
- Snapshot tool có thể tính retained size theo quy ước riêng.

Vì vậy, retained size giúp tìm object có ảnh hưởng lớn tới reachability, nhưng không phải dự báo chính xác RSS sẽ giảm bao nhiêu ngay sau khi sửa.

## 5. Retaining path

**Retaining path** là đường tham chiếu từ một root tới object đang được giữ sống. Đây là một trong những công cụ quan trọng nhất để chuyển từ câu hỏi “object nào đang tồn tại?” sang “vì sao object này vẫn tồn tại?”.

Ví dụ:

~~~text
GC Root
  -> Global service registry
    -> Event dispatcher
      -> Listener list
        -> Request handler
          -> Request context
            -> Large response payload
~~~

Nếu request đã hoàn tất nhưng listener vẫn nằm trong dispatcher, Request handler có thể giữ cả Request context và payload. Cần kiểm tra vì sao listener chưa được unregister hoặc vì sao dispatcher giữ handler lâu hơn vòng đời request.

### 5.1. Cách đọc retaining path

Đọc từ root đi xuống object cần điều tra:

1. Root thuộc loại nào và vì sao tồn tại?
2. Object cha nào giữ reference tới object con?
3. Collection/field nào chứa reference đó?
4. Quan hệ giữ có đúng vòng đời nghiệp vụ không?
5. Điểm nào đáng lẽ phải xóa reference hoặc kết thúc subscription?

Tên field và edge label có thể cho biết quan hệ như field reference, array element, closure capture, static field hoặc runtime handle.

### 5.2. Đường tham chiếu hợp lệ vẫn có thể tạo leak

Memory leak trong managed runtime thường không nhất thiết là mất pointer theo nghĩa native memory leak. Object vẫn reachable nhưng không còn cần thiết. Ví dụ, cache không giới hạn, registry không xóa entry hoặc listener giữ context đã hoàn tất.

### 5.3. Retaining path không tự giải thích ý định

Snapshot cho biết quan hệ tham chiếu tại thời điểm capture, không biết nghiệp vụ có còn cần object hay không. Cần đối chiếu code path, lifecycle và yêu cầu sản phẩm trước khi kết luận một reference là bug.

## 6. Dominator tree

Một object **A dominates B** nếu mọi đường đi từ các root tới B đều phải đi qua A. Dominator tree tổ chức quan hệ này thành cây để giúp xác định object nào đang giữ một vùng lớn của heap.

Nếu bỏ được một dominator và không còn đường khác giữ các object bên dưới, nhiều object con có thể trở thành unreachable cùng lúc.

### 6.1. Vì sao dominator hữu ích?

- Tìm object có retained size lớn.
- Xác định collection hoặc manager giữ nhiều dữ liệu.
- Nhìn ra một root path đang giữ cả nhóm object.
- Ưu tiên nơi điều tra có khả năng giải phóng nhiều bộ nhớ.

### 6.2. Dominator không nhất thiết là object lớn nhất

Một object manager nhỏ có thể dominate một cây object rất lớn. Tìm object có shallow size lớn nhất đôi khi chỉ tìm thấy payload cuối cùng, không tìm được cấu trúc đang giữ payload.

### 6.3. Shared reference làm thay đổi retained size

Nếu object X và object Y cùng tham chiếu object Z, bỏ X chưa chắc làm Z unreachable. Do đó, retained size của X không bao gồm mọi object có thể đi tới từ X một cách đơn giản; công cụ cần xét các đường tham chiếu khác và dominator relation.

### 6.4. Cẩn trọng với cách công cụ tính retained size

Các công cụ có thể khác nhau về:

- Root set được dùng.
- Edge nào được coi là strong/retaining.
- Cách xử lý weak/soft reference.
- Native/runtime internal node có được đưa vào không.
- Cách nhóm object và quy thuộc kích thước.

Khi so sánh công cụ hoặc snapshot từ các runtime khác nhau, hãy đọc định nghĩa của công cụ.

## 7. Strong, weak và các loại reference đặc biệt

Không phải mọi reference đều giữ object sống theo cùng cách.

- **Strong reference:** thông thường giữ object reachable khi có đường strong reference từ root.
- **Weak reference:** thường không ngăn object được thu hồi khi không còn strong reference.
- **Soft reference:** trong một số runtime, có thể được giữ tới khi runtime chịu áp lực memory; semantics cụ thể phụ thuộc runtime.
- **Phantom/finalization-related reference:** phục vụ lifecycle hoặc thông báo sau khi object không còn reachable theo quy tắc runtime; không nên dùng như một cơ chế quản lý tài nguyên thay thế rõ ràng.

### 7.1. Weak reference không tự giải quyết mọi cache leak

Một cache dùng weak key nhưng value lại giữ strong reference tới key có thể tạo vòng tham chiếu khiến kỳ vọng thu hồi không đạt được, tùy semantics cấu trúc và runtime. Một số runtime có khái niệm ephemeron để xử lý quan hệ key/value theo quy tắc riêng.

### 7.2. Reference queue và cleanup

Một số API cho phép nhận thông báo khi weak reference được xử lý. Cần tránh biến cơ chế này thành nơi giữ object hoặc tạo backlog cleanup không giới hạn.

### 7.3. Đừng suy luận từ tên loại reference

Tên weak/soft/phantom và thời điểm xử lý không hoàn toàn giống nhau giữa runtime. Hãy dùng tài liệu của runtime cụ thể khi thiết kế cache, listener hoặc lifecycle.

## 8. Dấu hiệu memory growth và memory leak

**Memory growth** chỉ có nghĩa mức sử dụng bộ nhớ tăng. **Memory leak** là trường hợp bộ nhớ không còn cần cho công việc nhưng vẫn không được giải phóng hoặc tái sử dụng đúng cách.

Một hệ thống có thể tăng memory hợp lệ vì:

- Cache đang warm up.
- Số lượng connection hoặc worker tăng.
- Batch lớn hơn.
- Runtime mở rộng heap để đáp ứng peak.
- Buffer pool giữ memory để tái sử dụng.
- Workload vừa chuyển sang loại dữ liệu lớn hơn.

### 8.1. Dấu hiệu đáng nghi

- Heap sau GC tăng dần qua nhiều chu kỳ.
- Cùng workload nhưng số object sống sót tăng theo thời gian.
- Một loại object tăng liên tục dù request đã kết thúc.
- Retaining path dẫn tới global registry, cache hoặc queue không giới hạn.
- Số listener/subscription tăng nhưng số listener được tháo bỏ không tương ứng.
- Queue backlog không giảm sau khi tải bình thường trở lại.

### 8.2. Growth không đồng nghĩa leak

Một cache có giới hạn có thể tăng tới capacity rồi ổn định. Heap có thể giữ high-water mark sau peak dù object đã được thu hồi. Cần xem live set sau GC, allocation rate, capacity và xu hướng dài hạn.

### 8.3. Leak có thể xuất hiện ngoài managed heap

File descriptor, socket, native allocation, GPU resource, direct buffer hoặc handle hệ điều hành có thể bị leak mà heap snapshot không chỉ ra trực tiếp. Nếu heap ổn định nhưng process memory hoặc resource count tăng, cần mở rộng điều tra ngoài heap.

## 9. Allocation rate và retained objects

Hai câu hỏi cần tách:

- **Allocation:** object được tạo nhanh đến mức nào và tại vị trí nào?
- **Retention:** object nào vẫn còn sống và vì sao?

Allocation profiler trả lời câu hỏi đầu; heap snapshot và retaining path trả lời câu hỏi sau.

### 9.1. Allocation churn

Một chương trình có thể tạo rất nhiều object ngắn hạn:

- String hoặc buffer tạm.
- Object wrapper trong vòng lặp.
- Collection trung gian.
- Request/response model.
- Parse/serialization object.

Nếu các object này được thu hồi thường xuyên, heap sau GC có thể ổn định nhưng GC overhead và CPU vẫn cao. Đây là allocation churn, không nhất thiết là leak.

### 9.2. Retained growth

Nếu object được tạo và giữ lâu:

- Live set sau GC tăng.
- Snapshot diff cho thấy object cùng loại tăng.
- Retaining path dẫn tới cấu trúc giữ sống.
- GC không thể thu hồi các object đó vì vẫn reachable.

### 9.3. Cần cả allocation profile và heap snapshot

Ví dụ, snapshot cho thấy nhiều RequestContext còn sống. Allocation profile chỉ ra chúng được tạo ở handler cụ thể. Retaining path cho thấy chúng bị giữ bởi event listener. Hai loại dữ liệu kết hợp giúp xác định cả nơi tạo và nơi quên giải phóng reference.

## 10. So sánh nhiều heap snapshot

Một snapshot đơn lẻ thường khó chứng minh leak. Snapshot diff giúp thấy object count và size thay đổi giữa các thời điểm.

### 10.1. Quy trình so sánh cơ bản

1. Khởi động cùng phiên bản chương trình và cấu hình.
2. Chạy workload warm-up có kiểm soát.
3. Thu snapshot baseline.
4. Chạy một lượng công việc xác định.
5. Đợi operation hoàn tất và hệ thống ổn định.
6. Nếu phù hợp, chờ hoặc yêu cầu GC theo quy trình đo.
7. Thu snapshot tiếp theo.
8. So sánh count, shallow size, retained size và retaining paths.

### 10.2. So sánh cùng điều kiện

Để kết quả có ý nghĩa, cần giữ hoặc ghi lại:

- Phiên bản binary và runtime.
- Cấu hình và feature flags.
- Workload, input size và request mix.
- Concurrency và số worker.
- Cache state và warm-up.
- Thời gian chạy.
- GC/capture semantics.
- Node/container resource limits.

### 10.3. Đọc diff

Tập trung vào:

- Loại object tăng count nhiều nhất.
- Loại object tăng retained size nhiều nhất.
- Collection tăng kích thước liên tục.
- Object sống qua nhiều snapshot.
- Retaining path mới xuất hiện hoặc tăng mạnh.
- Allocation site có liên quan tới nhóm object tăng.

Object count tăng nhưng retained size nhỏ có thể ít quan trọng hơn một nhóm object count thấp nhưng giữ payload lớn.

### 10.4. Nhiều snapshot tốt hơn một cặp khi có chu kỳ

Một cặp snapshot có thể bắt đúng thời điểm cache đang tăng hoặc batch chưa kết thúc. Với workload dài hạn, thu nhiều snapshot theo chu kỳ giúp phân biệt:

- Growth liên tục.
- Warm-up rồi ổn định.
- Peak theo batch.
- Tăng theo traffic nhưng giảm sau idle.
- Tăng theo thời gian không phụ thuộc tải.

## 11. GC và thời điểm chụp snapshot

Trong runtime có GC, thời điểm capture ảnh hưởng mạnh tới cách diễn giải.

### 11.1. Snapshot trước GC

Snapshot trước GC có thể chứa:

- Object còn reachable.
- Object không còn reachable nhưng chưa được thu gom.
- Object tạm thời đang chờ finalization hoặc cleanup.
- Allocation mới từ workload vừa chạy.

Nó phản ánh trạng thái heap tại thời điểm đó, nhưng có thể làm live set trông lớn hơn nếu mục tiêu là xem object còn sống sau GC.

### 11.2. Snapshot sau GC

Snapshot sau GC có thể giúp tập trung vào object còn reachable theo semantics của lần GC đó. Tuy nhiên, ép full GC:

- Có thể gây pause lớn.
- Làm thay đổi hành vi và timing của ứng dụng.
- Có thể kích hoạt finalizer/cleanup hoặc thay đổi trạng thái runtime.
- Không bảo đảm giải phóng native resource chưa được xử lý.
- Có thể không khả thi hoặc không được phép trong production.

Chỉ yêu cầu GC trước capture khi hiểu rõ tác động và mục tiêu đo.

### 11.3. Live set

Live set thường chỉ phần memory/object còn được xem là sống sau một giai đoạn thu gom phù hợp. Đây là chỉ số hữu ích để quan sát baseline của heap, nhưng định nghĩa chính xác phụ thuộc runtime và cách công cụ đo.

### 11.4. GC metrics bổ sung cho snapshot

Theo dõi:

- Số lần GC theo generation/heap region nếu có.
- Thời gian pause.
- Allocation rate.
- Promotion hoặc survivor behavior.
- Heap used/committed.
- Object finalization/cleanup backlog nếu runtime cung cấp.

Snapshot giải thích cấu trúc object; GC metrics giải thích nhịp và chi phí thu gom.

## 12. Các cấu trúc thường giữ object ngoài ý muốn

Một số pattern thường xuất hiện trong retaining path.

### 12.1. Global registry và singleton

Registry sống suốt vòng đời process có thể giữ object request hoặc session nếu entry không được xóa. Singleton cũng có thể giữ cache hoặc collection không có giới hạn.

### 12.2. Cache không giới hạn

Cache có thể tăng theo số key hoặc theo lượng payload. Cần có:

- Maximum entry count hoặc byte budget.
- TTL/expiration policy.
- Eviction policy.
- Giới hạn theo tenant hoặc loại dữ liệu.
- Metric hit/miss/eviction và size.

TTL không đủ nếu expiration chỉ được xử lý khi key được truy cập lại; entry cũ có thể vẫn nằm trong cache nếu không có cơ chế cleanup.

### 12.3. Event listener và callback

Publisher sống lâu giữ listener; listener giữ closure/context; context lại giữ request payload hoặc object graph lớn. Cần unsubscribe khi component kết thúc vòng đời.

### 12.4. Timer, scheduler và callback queue

Timer lặp hoặc delayed task có thể giữ closure và object captured. Nếu timer không được cancel, object vẫn reachable tới khi timer hoàn tất hoặc bị gỡ.

### 12.5. Queue và backlog

Queue giữ item cho tới khi consumer xử lý. Nếu producer nhanh hơn consumer hoặc consumer bị lỗi, queue có thể giữ lượng lớn payload. Cần bounded queue, backpressure và quan sát queue age.

### 12.6. Thread-local và context propagation

Thread pool tái sử dụng thread. Thread-local value hoặc execution context không được xóa có thể tồn tại qua nhiều request và giữ object của request trước đó.

### 12.7. Closure và captured context

Callback/closure có thể giữ toàn bộ context object dù chỉ cần một field nhỏ. Có thể giảm capture bằng cách chỉ giữ dữ liệu tối thiểu và kết thúc subscription đúng lúc.

### 12.8. Class/type metadata và dynamic loading

Một số runtime giữ type/class metadata khi loader, module hoặc plugin còn reachable. Nếu mỗi lần reload tạo loader mới nhưng registry/thread/callback vẫn giữ loader cũ, metadata và các object liên quan có thể không được thu hồi.

## 13. Phân biệt heap growth với process memory growth

Process memory thường được báo qua RSS, working set, private bytes, committed memory hoặc các metric khác. Các chỉ số này không đồng nghĩa với heap used.

| Chỉ số | Ý nghĩa khái quát |
|---|---|
| Heap used | Phần heap runtime đang dùng theo metric của runtime |
| Heap committed | Vùng heap runtime đã cam kết/nhận từ hệ thống theo semantics của runtime |
| Heap reserved | Vùng địa chỉ hoặc capacity runtime dành trước |
| RSS | Trang memory của process đang resident trong RAM theo OS |
| Working set | Khái niệm resident memory theo nền tảng/công cụ |
| Private bytes/committed | Memory được commit hoặc private theo định nghĩa OS |
| Native/off-heap usage | Memory cấp phát ngoài heap managed |

### 13.1. Heap tăng và RSS tăng

Nếu heap used sau GC tăng cùng RSS, object retention là một giả thuyết cần kiểm tra. Snapshot diff và retaining path có thể xác định nhóm object liên quan.

### 13.2. Heap ổn định nhưng RSS tăng

Điều tra:

- Native allocation của thư viện.
- Direct buffer/off-heap cache.
- Memory-mapped region.
- Thread stack tăng do số thread.
- Code cache/JIT.
- Allocator fragmentation hoặc vùng nhớ giữ lại để tái sử dụng.
- Shared library hoặc memory mapping mới.

Heap snapshot có thể không thấy các vùng này.

### 13.3. Heap committed cao không nhất thiết là leak

Runtime có thể giữ heap đã commit để phục vụ allocation tiếp theo, dù heap used giảm sau GC. Không nên coi việc OS chưa thu hồi memory ngay là bằng chứng object vẫn reachable.

### 13.4. Native memory có thể liên quan gián tiếp tới object graph

Một managed object có thể giữ native handle hoặc direct buffer. Snapshot cho thấy object wrapper còn reachable, nhưng kích thước native allocation có thể không được tính vào retained size. Cần kết hợp native memory profiler hoặc resource counters.

## 14. Snapshot và allocation stack trace

Một số profiler ghi nhận nơi object được tạo, thường là call stack hoặc allocation site.

### 14.1. Allocation site trả lời câu hỏi nào?

Nó cho biết code path đã tạo object. Nó không tự cho biết:

- Vì sao object còn sống.
- Object có cần thiết không.
- Object nào đang giữ reference.
- Bao nhiêu memory sẽ được giải phóng nếu thay đổi code đó.

Retaining path trả lời phía retention; allocation stack trace trả lời phía creation. Cần cả hai khi điều tra leak.

### 14.2. Sampling allocation

Profiler có thể lấy mẫu allocation thay vì ghi nhận mọi object để giảm overhead. Khi đó số liệu là ước lượng theo sampling policy. Cần biết sample rate và cách công cụ ngoại suy.

### 14.3. Allocation stack trace có chi phí

Ghi stack cho mọi allocation có thể tăng CPU, memory và kích thước dữ liệu profile. Nên chọn thời lượng, sampling rate và workload phù hợp.

## 15. Các bước điều tra memory growth

Một quy trình có thể áp dụng cho nhiều loại runtime:

1. **Xác định metric tăng:** heap used, live set, RSS, committed memory hay native usage.
2. **Chọn phạm vi:** process, container, instance, thread hoặc service.
3. **Ghi baseline:** phiên bản, config, workload, concurrency và thời điểm.
4. **Kiểm tra xu hướng:** tăng liên tục, tăng rồi ổn định hay tăng theo batch.
5. **Thu allocation profile:** tìm nơi tạo nhiều object hoặc buffer.
6. **Thu heap snapshot:** dùng capture semantics phù hợp và ghi lại có GC hay không.
7. **So sánh snapshot:** xác định loại object và retained size tăng.
8. **Mở retaining path/dominator tree:** tìm root và cấu trúc giữ object.
9. **Đối chiếu lifecycle:** object có còn cần sau khi request/task kết thúc không?
10. **Đặt giả thuyết:** cache, listener, timer, queue, thread-local hoặc registry.
11. **Thử sửa có kiểm soát:** giới hạn, cleanup, unsubscribe hoặc giảm copy.
12. **Đo lại:** cùng workload, so live set, allocation, GC, RSS và latency.
13. **Kiểm tra regression:** behavior, throughput, cache hit rate và error rate.

~~~mermaid
flowchart TD
    A["Memory metric tăng"] --> B{"Heap hay ngoài heap?"}
    B -- "Heap" --> C["Allocation profile + heap snapshot"]
    C --> D["Snapshot diff"]
    D --> E["Retaining path / dominator"]
    E --> F["Xác định cấu trúc giữ object"]
    B -- "Ngoài heap hoặc chưa rõ" --> G["Native/off-heap/resource profiling"]
    F --> H["Đặt giả thuyết và sửa có kiểm soát"]
    G --> H
    H --> I["Chạy lại cùng workload"]
    I --> J["So sánh live set, RSS, GC và latency"]
~~~

## 16. Cách đọc kết quả snapshot theo thứ tự

Khi mở một snapshot lớn, không nên đọc ngẫu nhiên từng object. Có thể đi theo thứ tự:

### 16.1. Xem tổng quan

- Tổng số object.
- Tổng shallow size và retained size theo cách công cụ báo cáo.
- Heap region/generation nếu có.
- Nhóm type chiếm nhiều memory.
- Sự khác biệt so với snapshot trước.

### 16.2. Xếp hạng theo retained size

Tìm object hoặc nhóm object có retained size lớn. Một manager, collection hoặc registry có thể giữ một phần lớn object graph.

### 16.3. Xếp hạng theo object count

Số lượng lớn của một type có thể chỉ ra:

- Object wrapper quá nhỏ nhưng được tạo hàng triệu lần.
- Cache/collection phình to.
- Một object được tạo cho mỗi request và không được giải phóng.
- Fragmentation do nhiều object nhỏ hoặc churn cao.

### 16.4. Mở retaining path

Với một object nghi vấn:

- Xác định root.
- Theo dõi các field/collection giữ object.
- Tìm điểm lifecycle đáng lẽ phải kết thúc.
- Kiểm tra có đường giữ khác không.

### 16.5. Đối chiếu source và runtime behavior

Snapshot là bằng chứng trạng thái. Cần dùng source code, trace và runtime metrics để xác nhận vì sao reference tồn tại và sửa ở đâu.

## 17. Ví dụ: listener giữ lại request context

Một service đăng ký callback để nhận event từ một dispatcher sống suốt vòng đời process. Mỗi callback capture request context.

~~~text
Global dispatcher
  -> listener collection
    -> callback
      -> captured request context
        -> response object
          -> large byte buffer
~~~

### 17.1. Triệu chứng

- Sau mỗi request, heap live set tăng.
- Snapshot diff cho thấy số RequestContext và byte buffer tăng theo số request.
- Dominator tree cho thấy dispatcher hoặc listener collection có retained size lớn.
- Retaining path đi từ global dispatcher tới callback và request context.

### 17.2. Nguyên nhân có thể

Request handler đăng ký listener khi bắt đầu xử lý nhưng không unsubscribe khi request hoàn tất. Callback giữ context, khiến toàn bộ payload liên quan còn reachable.

### 17.3. Hướng sửa

- Gắn subscription với lifecycle của request.
- Hủy listener khi operation hoàn tất hoặc bị cancel.
- Chỉ capture identifier/field cần thiết thay vì toàn bộ context.
- Bảo đảm cleanup xảy ra cả ở success, error và cancellation path.
- Thêm metric cho active listener/subscription count.

### 17.4. Xác nhận

Chạy cùng workload trước và sau sửa. Số listener và RequestContext sống sau GC cần ổn định theo concurrency thực tế; retained size của payload không tiếp tục tăng theo tổng request đã xử lý.

## 18. Ví dụ: cache tăng hợp lệ hay leak?

Một service có cache giữ response theo key.

### 18.1. Snapshot ban đầu

Snapshot đầu cho thấy cache tăng từ 100 MB lên 500 MB sau warm-up. Chỉ số này chưa chứng minh leak; có thể cache đang nạp dữ liệu thường dùng.

### 18.2. Quan sát thêm

- Cache có maximum byte budget không?
- Entry có TTL và eviction không?
- Số key có tiếp tục tăng khi workload lặp lại không?
- Snapshot sau nhiều chu kỳ có cùng workload cho thấy retained size tiếp tục tăng không?
- Cache có giữ tenant/request object không cần thiết không?

### 18.3. Phân biệt hai tình huống

| Tình huống | Dấu hiệu |
|---|---|
| Cache warm-up hợp lệ | Tăng ban đầu rồi ổn định ở capacity; eviction hoạt động |
| Cache leak/unbounded growth | Entry hoặc retained size tăng liên tục; không có giới hạn/eviction hiệu quả |

Cache có thể tăng theo số key hợp lệ nhưng vẫn cần budget để tránh một workload bất thường làm cạn memory.

## 19. Snapshot capture, overhead và tính an toàn

Heap snapshot có thể là thao tác nặng. Nó có thể:

- Tạm dừng hoặc làm chậm process.
- Tạo áp lực memory khi serialize snapshot.
- Sinh file rất lớn.
- Tăng I/O và CPU.
- Thay đổi timing của concurrency hoặc GC.
- Làm lộ object payload, token, personal data hoặc business data.

### 19.1. Chọn thời điểm capture

Capture trên production cần cân nhắc tải hiện tại, dung lượng còn lại, ảnh hưởng latency và khả năng tạo file lớn. Nếu có thể, tái hiện trên staging với workload tương đương trước.

### 19.2. Bảo vệ snapshot như dữ liệu nhạy cảm

- Ghi vào vùng lưu trữ có quyền hạn hẹp.
- Không để file trong thư mục public hoặc artifact chia sẻ rộng.
- Mã hóa khi truyền/lưu theo policy.
- Giới hạn người được tải và phân tích.
- Đặt retention ngắn và xóa cả bản sao/backup theo quy trình.
- Ghi nhận ai tạo, tải và chia sẻ snapshot.

### 19.3. Snapshot không nên được gửi tùy tiện

Trước khi gửi cho vendor hoặc bên hỗ trợ, kiểm tra snapshot có chứa secret, dữ liệu cá nhân hoặc payload khách hàng không. Nếu công cụ hỗ trợ lọc object/field, cần xác minh kết quả; filtering có thể làm mất bằng chứng cần chẩn đoán hoặc không bao phủ mọi bản sao.

### 19.4. Dump và snapshot có thể khác định dạng

Tên gọi heap dump, heap snapshot, process dump và core dump có thể khác giữa công cụ. Cần đọc đúng loại artifact được tạo và dữ liệu thực sự chứa bên trong.

## 20. Các giới hạn và sai lệch khi phân tích

### 20.1. Snapshot không thể chứng minh object là leak

Object reachable có thể còn cần thiết. Chỉ khi đối chiếu lifecycle và xu hướng mới xác định được object bị giữ ngoài ý muốn.

### 20.2. Một retaining path không nhất thiết là toàn bộ câu chuyện

Công cụ có thể hiển thị một đường đại diện. Object có thể còn nhiều retaining path khác. Khi dự định xóa reference, cần kiểm tra tất cả đường giữ có ý nghĩa.

### 20.3. Snapshot diff có thể bị nhiễu

Object address/identity có thể thay đổi sau GC hoặc giữa lần chạy. Một số công cụ ghép object theo type, allocation site hoặc heuristic. Diff không phải lúc nào cũng theo dõi cùng một object instance chính xác.

### 20.4. Runtime có thể thay đổi layout

Inlining, object layout, compressed reference, alignment, pointer size và metadata khác nhau giữa build/runtime. Không nên so sánh byte size giữa hai môi trường khác nhau mà không hiểu cách tính.

### 20.5. Retained size có thể bị hiểu sai

Retained size là số liệu theo graph semantics, không nhất thiết bằng memory được giải phóng thực tế hoặc RSS giảm. Native memory có thể không nằm trong phép tính.

### 20.6. Full GC có thể làm thay đổi hệ thống

Ép GC để có snapshot sạch hơn có thể gây pause và làm thay đổi timing. Trong workload có finalizer, weak reference hoặc cache policy, kết quả sau GC có thể khác trạng thái vận hành bình thường.

## 21. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu chính xác |
|---|---|
| “Heap snapshot là toàn bộ memory process.” | Nó thường mô tả heap/object graph; native, stack, mmap và off-heap có thể nằm ngoài phạm vi. |
| “Object có trong snapshot chắc chắn là leak.” | Object có thể còn cần thiết; cần xem lifecycle và xu hướng. |
| “Shallow size lớn nhất là nguyên nhân chính.” | Một object nhỏ có thể dominate một vùng object lớn. |
| “Retained size là số byte OS sẽ trả lại ngay.” | Nó là phép quy thuộc theo object graph; GC và allocator quyết định thu hồi thực tế. |
| “Xóa một reference là object được giải phóng.” | Có thể còn đường retaining path khác từ root. |
| “Một retaining path là đường giữ duy nhất.” | Công cụ có thể chỉ hiển thị một đường đại diện. |
| “Weak reference luôn giải quyết cache leak.” | Cấu trúc key/value và semantics runtime vẫn có thể giữ object ngoài dự kiến. |
| “Heap tăng nghĩa là allocation quá nhiều.” | Có thể allocation churn, retention, cache growth hoặc runtime giữ capacity. |
| “Allocation profile đủ để tìm leak.” | Nó tìm nơi tạo object; retaining path tìm nơi giữ object. |
| “Heap ổn định nghĩa là process memory ổn định.” | Native/off-heap, mmap, thread stack và allocator có thể tiếp tục tăng. |
| “Ép full GC luôn cho kết quả đúng hơn.” | Nó gây pause và có thể thay đổi trạng thái, không phải lúc nào cũng phù hợp. |
| “Snapshot có thể chia sẻ như log thường.” | Snapshot có thể chứa payload, credential và dữ liệu cá nhân. |
| “Cache tăng là memory leak.” | Cache có thể warm-up hợp lệ nếu có capacity và eviction rõ ràng. |
| “Retained size của object bằng tổng size mọi object nó tham chiếu.” | Shared reference và dominator relation làm phép tính phức tạp hơn. |

## 22. Ghi nhớ và áp dụng

Khi điều tra heap growth hoặc nghi ngờ memory leak, hãy hỏi:

1. **Metric nào đang tăng?** Heap used, live set, committed memory, RSS hay native/off-heap?
2. **Snapshot capture thế nào?** Trước/sau GC, có stop-the-world, có sampling hoặc filtering không?
3. **Object nào tăng?** Type, count, shallow size và retained size thay đổi ra sao?
4. **Root nào giữ object?** Global, thread stack, runtime handle, registry hay thread-local?
5. **Retaining path là gì?** Collection/field/callback nào đang giữ reference?
6. **Dominator nào quan trọng?** Object nào chi phối vùng lớn của graph?
7. **Allocation site ở đâu?** Object được tạo bởi code path nào?
8. **Lifecycle có đúng không?** Request/task đã kết thúc nhưng listener, timer, queue hoặc cache còn giữ object?
9. **Growth có ổn định không?** Warm-up rồi plateau, tăng theo tải hay tăng liên tục sau nhiều chu kỳ?
10. **Có nằm ngoài heap không?** Direct buffer, native allocation, mmap, thread stack hoặc allocator fragmentation?
11. **Snapshot có nhạy cảm không?** Quyền, encryption, retention và chia sẻ đã được kiểm soát?
12. **Sau sửa đã đo lại chưa?** Cùng workload, cùng capture semantics và có kiểm tra latency/GC/RSS?

**Heap snapshot** cho thấy object và reference tại một thời điểm. **Retaining path** giải thích đường nào giữ object reachable. **Dominator tree** giúp tìm cấu trúc có ảnh hưởng lớn tới một vùng object graph. So sánh nhiều snapshot cùng allocation profile và GC metrics giúp phân biệt allocation churn, cache growth hợp lệ và object retention ngoài ý muốn. Nếu heap ổn định nhưng process memory vẫn tăng, cần điều tra native/off-heap và các vùng OS quản lý.

Trong **RUNTIME_FUNDAMENTALS**, gỡ lỗi bộ nhớ là việc hiểu vòng đời dữ liệu trong runtime và các quan hệ giữ tài nguyên giữa những thành phần đang chạy. Dùng snapshot đúng cách, đọc đúng graph semantics và kiểm soát an toàn artifact chẩn đoán giúp tìm nguyên nhân tăng bộ nhớ mà không nhầm một trạng thái hợp lệ với memory leak — độc lập với ngôn ngữ lập trình.
