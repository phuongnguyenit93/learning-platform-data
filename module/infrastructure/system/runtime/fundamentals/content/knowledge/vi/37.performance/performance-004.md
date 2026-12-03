# Đọc cây lời gọi, điểm nóng và biểu đồ ngọn lửa

Khi một chương trình sử dụng nhiều CPU hoặc phản hồi chậm, câu hỏi quan trọng không chỉ là **bao nhiêu tài nguyên đã được dùng**, mà còn là **công việc đó diễn ra ở đâu trong luồng thực thi**. Một hàm có thể tự tiêu tốn nhiều CPU; một hàm khác có thể chỉ gọi nhiều hàm con tốn thời gian; một operation có thể dành phần lớn thời gian chờ I/O hoặc lock dù CPU utilization thấp. Nếu chỉ nhìn một chỉ số tổng, ta dễ tối ưu nhầm nơi.

Profiler thu thập các stack đang hoạt động hoặc sự kiện thực thi rồi tổng hợp thành **cây lời gọi** (*call tree*), **đồ thị lời gọi** (*call graph*) và các dạng biểu diễn như **biểu đồ ngọn lửa** (*flame graph*). Những công cụ này giúp nhìn thấy đường đi qua các hàm, chi phí tự thân, chi phí bao gồm hàm con và những nhánh chiếm tỷ trọng lớn trong workload được đo.

Cần nhớ rằng biểu đồ ngọn lửa không phải biểu đồ thời gian theo trục ngang. Chiều rộng thường biểu diễn số mẫu hoặc trọng số tích lũy của stack; chiều dọc biểu diễn quan hệ caller/callee. Cách đọc đúng phụ thuộc loại profile, đơn vị đo, sampling policy và cách công cụ xử lý frame. Một flame graph CPU không tự giải thích latency do network, disk hoặc queue wait.

Bài học thuộc chương **Hiệu năng** của **RUNTIME_FUNDAMENTALS**: tìm hiểu runtime của chương trình và phần mềm nói chung, không gắn riêng với một ngôn ngữ lập trình. Trọng tâm là đọc cây lời gọi, tìm điểm nóng và diễn giải flame graph để xác định nơi cần điều tra hoặc tối ưu bằng bằng chứng.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích call stack, call tree và call graph.
2. Phân biệt self cost với inclusive cost.
3. Hiểu cách profiler sampling và instrumentation thu thập dữ liệu.
4. Nhận diện hot spot theo CPU time, wall time, allocation hoặc blocking.
5. Đọc trục ngang, trục dọc và chiều rộng frame trên flame graph.
6. Phân biệt flame graph, inverted flame graph và icicle graph.
7. Diễn giải recursion, inline frame, native frame và async boundary.
8. Chọn profile phù hợp với triệu chứng CPU-bound, I/O-bound hoặc contention.
9. Nhận diện sampling bias, overhead, missing frame và sai lệch do workload.
10. Dùng flame graph để đặt giả thuyết và xác minh bằng phép đo có kiểm soát.
11. So sánh profile trước/sau mà không nhầm khác biệt workload với cải thiện hiệu năng.
12. Trình bày kết luận cùng phạm vi, đơn vị và giới hạn của profile.

## 1. Từ call stack tới call tree

**Call stack** là chuỗi frame đang hoạt động tại một thời điểm. Mỗi frame đại diện cho một lời gọi hoặc execution context có thông tin để tiếp tục hoặc quay về caller. Stack sample chụp lại một phần hoặc toàn bộ chuỗi này tại thời điểm lấy mẫu.

Ví dụ một request đi qua các tầng:

```text
handle_request
  -> route_request
     -> load_document
        -> read_from_store
           -> decode_record
```

Nếu profiler lấy mẫu khi CPU đang thực thi **decode_record**, stack sample có thể ghi lại toàn bộ đường đi từ function gốc tới frame hiện tại. Nhiều mẫu được gom lại tạo thành cấu trúc cho biết các đường thực thi nào xuất hiện thường xuyên.

### 1.1. Call tree

**Call tree** biểu diễn quan hệ cha-con theo một cây bắt đầu từ root hoặc entry point. Một node đại diện cho function/frame trong một ngữ cảnh gọi cụ thể; các node con là những function được gọi từ node cha.

Một function có thể xuất hiện nhiều lần trong call tree nếu được gọi từ các caller khác nhau hoặc từ các call path khác nhau. Vì vậy, call tree giữ được ngữ cảnh đường gọi.

### 1.2. Call graph

**Call graph** biểu diễn quan hệ gọi giữa các function như một đồ thị. Một node là function; một edge biểu thị function này có thể gọi function khác. Call graph có thể được xây tĩnh từ mã hoặc động từ profile.

Khác với call tree, call graph có thể có chu trình do recursion hoặc mutual recursion. Một function có thể có nhiều caller và nhiều callee.

### 1.3. Static và dynamic call graph

- **Static call graph:** suy luận từ mã, symbol hoặc bytecode mà không cần quan sát một lần chạy cụ thể. Nó có thể bao gồm đường gọi không xuất hiện trong workload thực tế và có thể thiếu target được quyết định động.
- **Dynamic call graph:** ghi nhận những quan hệ gọi đã xảy ra trong một lần chạy hoặc tập workload. Nó phản ánh hành vi quan sát được nhưng không chứng minh những đường chưa xuất hiện là không thể xảy ra.

Flame graph thường được tạo từ các stack sample hoặc dữ liệu profile động, không phải từ toàn bộ khả năng gọi có thể có của chương trình.

### 1.4. Một ví dụ call tree

```text
service_entry
├── parse_request
│   ├── decode_header
│   └── validate_payload
└── execute_operation
    ├── lookup_record
    │   └── query_store
    └── format_response
```

Cây này cho biết đường gọi và cấu trúc lồng nhau. Chỉ nhìn hình dạng cây chưa đủ để biết node nào tốn nhiều thời gian; cần gắn số đo như sample count, CPU time, wall time hoặc allocation.

## 2. Self cost và inclusive cost

Hai khái niệm quan trọng nhất khi đọc cây lời gọi là **self cost** và **inclusive cost**.

- **Self cost** (còn gọi là exclusive cost): chi phí được quy trực tiếp cho function/frame đó, không tính phần chi phí của các function con.
- **Inclusive cost** (còn gọi là cumulative cost): chi phí của function/frame cùng toàn bộ phần thực thi bên dưới nó trong call path.

### 2.1. Ví dụ tính chi phí

Giả sử profile ghi nhận chi phí như sau:

| Function | Self cost | Inclusive cost |
| --- | ---: | ---: |
| handle_request | 5 ms | 100 ms |
| parse_request | 15 ms | 25 ms |
| execute_operation | 10 ms | 70 ms |
| query_store | 40 ms | 40 ms |
| format_response | 5 ms | 20 ms |

handle_request có inclusive cost lớn vì bao trùm toàn bộ request, nhưng self cost nhỏ. query_store có self cost lớn, nên có thể là điểm nóng trực tiếp. execute_operation có inclusive cost cao, cho thấy nhánh này chiếm phần lớn request, dù chi phí của chính function không lớn.

### 2.2. Khi nào xem self cost?

Self cost giúp trả lời:
- Function nào trực tiếp tiêu tốn nhiều CPU?
- Đoạn code nào thực hiện nhiều phép tính?
- Hàm nào cấp phát object hoặc buffer nhiều?
- Function nào giữ lock hoặc thực hiện công việc trực tiếp lâu?

Nếu muốn tối ưu một vòng lặp hoặc phép biến đổi tốn CPU, self cost thường là điểm bắt đầu tốt.

### 2.3. Khi nào xem inclusive cost?

Inclusive cost giúp trả lời:
- Nhánh xử lý nào chiếm phần lớn công việc?
- Entry point nào dẫn tới nhiều hoạt động tốn kém?
- Một function wrapper có đang kích hoạt một dependency đắt đỏ không?
- Nhánh nào nên được chia nhỏ để điều tra tiếp?

Không nên tối ưu một wrapper chỉ vì inclusive cost cao nếu phần lớn chi phí nằm trong callee mà wrapper gọi.

### 2.4. Không cộng inclusive cost của các node tùy tiện

Trong một call tree, inclusive cost của parent đã bao gồm cost của child. Cộng inclusive cost của parent và child sẽ đếm trùng. Khi tổng hợp toàn chương trình, cần hiểu công cụ đang tính theo root, thread, sample hoặc event nào.

### 2.5. Đơn vị cost phải rõ ràng

Cost có thể là CPU samples hoặc CPU time, wall-clock samples hoặc elapsed time, allocation bytes/count, lock wait hoặc blocked time, số lần gọi, hoặc số event cụ thể.

Một node có 30% CPU samples không đồng nghĩa nó chiếm 30% wall-clock latency của request. Luôn đọc profile type và đơn vị trước khi diễn giải.

## 3. Sampling profiler và instrumentation profiler

Cây lời gọi và flame graph thường được tạo từ hai nhóm phương pháp thu thập dữ liệu.

### 3.1. Sampling

Sampling profiler định kỳ quan sát trạng thái thực thi, thường là stack của thread đang chạy hoặc đang ở trạng thái được theo dõi. Mỗi sample đóng góp trọng số cho các frame xuất hiện trong stack.

Ưu điểm:
- Có thể đo chương trình lớn mà không cần instrument từng function.
- Overhead thường thấp hơn instrumentation dày đặc.
- Có thể quan sát code đã biên dịch, native code và runtime internals nếu profiler hỗ trợ.

Giới hạn:
- Là mẫu thống kê, không phải bản ghi mọi lần gọi.
- Function ngắn hoặc hiếm có thể bị bỏ qua.
- Kết quả phụ thuộc sampling interval, event và cách profiler thu stack.
- Sampling có thể làm sai lệch nếu tần suất lấy mẫu đồng bộ với pattern thực thi.

### 3.2. Instrumentation

Instrumentation thêm bộ đếm hoặc hook vào function entry/exit, call site hoặc event:
- Đếm số lần gọi.
- Ghi thời gian bắt đầu/kết thúc.
- Đo allocation tại site.
- Ghi event lock hoặc I/O.
- Theo dõi transition giữa các trạng thái.

Ưu điểm là có thể thu thập chi tiết theo function hoặc event. Nhược điểm là overhead có thể đáng kể, làm thay đổi timing, thêm lock/branch và ảnh hưởng cache.

### 3.3. Sampling và instrumentation khác nhau

| Tiêu chí | Sampling | Instrumentation |
| --- | --- | --- |
| Cách thu | Lấy mẫu theo thời điểm/event. | Ghi nhận khi code/event xảy ra. |
| Chi tiết | Ước lượng thống kê. | Có thể chi tiết từng lần gọi/event. |
| Overhead | Thường thấp hơn, tùy profiler. | Có thể cao nếu instrument dày. |
| Function ngắn | Có thể bỏ sót. | Có thể đếm được nếu hook bao phủ. |
| Timing distortion | Có thể có sampling bias. | Hook có thể làm thay đổi timing đáng kể. |
| Dùng phù hợp | Tìm hot path trong workload lớn. | Điều tra số lần gọi hoặc event cụ thể. |

Không có phương pháp nào luôn tốt hơn. Có thể dùng sampling để tìm vùng đáng chú ý, rồi instrumentation có phạm vi hẹp để kiểm chứng giả thuyết.

### 3.4. Sampling interval và độ phân giải

Interval ngắn tăng số mẫu và có thể giúp phân biệt function ngắn, nhưng tăng overhead và kích thước dữ liệu. Interval dài giảm overhead nhưng có thể bỏ qua hoạt động ngắn hoặc làm kết quả kém ổn định.

Không nên so hai profile có sampling configuration khác nhau mà không ghi rõ khác biệt.

## 4. Hot spot là gì?

**Hot spot** là function, call path hoặc code region chiếm tỷ trọng đáng kể trong một loại chi phí hoặc một workload. Hot spot không nhất thiết là function có số lần gọi lớn nhất; nó có thể là function gọi ít nhưng mỗi lần rất đắt.

### 4.1. Các loại hot spot

- CPU hot spot: tiêu tốn nhiều CPU time.
- Allocation hot spot: tạo nhiều object hoặc byte cấp phát.
- Lock/contention hot spot: tạo thời gian chờ lock đáng kể.
- Blocking hot spot: chờ I/O, condition hoặc resource.
- Wall-time hot spot: chiếm nhiều elapsed time trong operation.
- Call-count hot spot: được gọi rất thường xuyên, dù mỗi lần rẻ.

### 4.2. Frequency và cost per call

Một function có thể nóng vì được gọi cực nhiều lần với chi phí nhỏ, được gọi ít lần nhưng mỗi lần rất đắt, nằm trong loop hoặc retry path, là callee của nhiều call path, hoặc chặn nhiều thread/giữ resource lâu.

Nên xem cả call count, self cost, inclusive cost và cost per call nếu profiler cung cấp.

### 4.3. Hot spot phụ thuộc workload

Function nóng trong benchmark có thể không nóng trong production. Workload khác về input size, request mix, cache hit, concurrency hoặc dependency có thể thay đổi thứ tự hot spot.

Khi kết luận, luôn ghi workload và thời gian profile. Một profile không đại diện cho mọi tình huống.

### 4.4. Hot spot không tự động là nơi nên tối ưu

Một function chiếm nhiều CPU có thể đã được tối ưu gần giới hạn. Tối ưu nó có thể khó hoặc rủi ro, trong khi một nhánh khác có thể giảm nhiều latency hơn với thay đổi nhỏ.

Ưu tiên cần xét tỷ trọng chi phí, khả năng giảm cost, số request/job bị ảnh hưởng, rủi ro correctness, tác động memory/latency/throughput và chi phí triển khai/bảo trì.

## 5. Cấu trúc flame graph

**Flame graph** là cách biểu diễn stack profile bằng các khối hình chữ nhật xếp chồng. Nó giúp nhận diện các nhánh thực thi chiếm nhiều sample hoặc trọng số.

### 5.1. Trục ngang

Trục ngang biểu diễn tổng trọng số của các stack được tổng hợp, thường là sample count hoặc event weight. Một khối rộng hơn nghĩa là nhánh đó xuất hiện trong nhiều mẫu hơn hoặc có trọng số lớn hơn theo loại profile.

Trục ngang thường không biểu diễn thời gian trôi qua. Vị trí một khối nằm bên trái hay bên phải không cho biết nó xảy ra sớm hay muộn.

### 5.2. Trục dọc

Trục dọc biểu diễn độ sâu của call stack:
- Các frame gần root nằm ở phía dưới.
- Caller nằm thấp hơn callee.
- Frame sâu hơn được xếp cao hơn.
- Một nhánh cao cho thấy call path có nhiều tầng, không nhất thiết chậm hơn.

### 5.3. Chiều rộng frame

Chiều rộng frame phản ánh lượng sample/weight gắn với frame trong ngữ cảnh flame graph. Parent thường rộng bằng tổng phần đóng góp của các nhánh con cộng với phần self của parent, tùy cách tạo graph.

Nếu một frame rộng, điều đó cho biết nó nằm trong nhiều stack sample hoặc có trọng số lớn. Nó không trực tiếp cho biết số lần function được gọi nếu profile không đếm call count.

### 5.4. Màu sắc

Màu thường được dùng để phân nhóm hoặc tạo tương phản, tùy công cụ. Trong flame graph truyền thống, màu thường không mã hóa mức độ nóng; chiều rộng mới là chỉ báo trọng số chính.

Một số tool dùng palette để phân loại module, runtime, state hoặc loại frame. Cần xem legend của công cụ trước khi diễn giải màu.

### 5.5. Flame graph minh họa

```mermaid
flowchart BT
    A["request_handler<br/>100 units"] --> B["parse<br/>25 units"]
    A --> C["execute<br/>70 units"]
    C --> D["query_store<br/>40 units"]
    C --> E["format<br/>20 units"]
```

Sơ đồ trên minh họa quan hệ và trọng số khái niệm, không phải flame graph đúng tỷ lệ. Trong flame graph thật, mỗi frame được vẽ thành block có chiều rộng theo sample/weight; các sibling được đặt cạnh nhau trên trục ngang.

### 5.6. Đọc từ dưới lên và từ trên xuống

- Đọc từ dưới lên để xác định entry/caller dẫn tới nhánh nóng.
- Đọc từ trên xuống để đi sâu vào callee và tìm nơi cost được tạo ra.
- Chọn một block để xem stack path đầy đủ.
- So sánh self và inclusive cost để xác định function trực tiếp hay nhánh gọi con tạo chi phí.

### 5.7. Không đọc flame graph như timeline

Flame graph không phải waterfall chart. Hai block cạnh nhau không nhất thiết xảy ra tuần tự; chúng có thể là các stack sample khác nhau. Chiều ngang thường là thứ tự sắp xếp để nhóm stack, không phải thời gian bắt đầu/kết thúc.

Muốn xem thứ tự event hoặc latency theo thời gian, hãy dùng trace timeline hoặc event timeline.

## 6. Flame graph, inverted flame graph và icicle graph

Một số công cụ cung cấp nhiều hướng hiển thị stack profile.

### 6.1. Flame graph thông thường

Root/caller ở dưới, callee ở trên. Nó làm nổi bật các nhánh gọi sâu từ entry path.

### 6.2. Inverted flame graph

Inverted flame graph đảo hướng stack để frame sâu hoặc leaf nằm gần đáy, tùy công cụ. Cách hiển thị này có thể giúp tìm những function xuất hiện ở nhiều stack hoặc tập trung vào nơi tiêu thụ cost.

Cần đọc legend và quy ước của tool vì thuật ngữ inverted có thể được triển khai khác nhau.

### 6.3. Icicle graph

Icicle graph thường dùng hướng ngược với flame graph: root ở trên, stack mở rộng xuống dưới. Nó chứa cùng loại quan hệ stack nhưng thay đổi hướng trực quan.

### 6.4. Flame graph và trace flame chart

Một số giao diện gọi biểu đồ span theo thời gian là flame chart. Nó có thể hiển thị duration theo trục ngang hoặc timeline của các event. Điều này khác với flame graph từ stack sampling, nơi chiều ngang biểu diễn sample weight chứ không phải elapsed time.

Không nên nhầm flame graph profiler với flame chart của distributed trace.

## 7. Tìm hot spot bằng cách đọc flame graph

Một quy trình thực tế là bắt đầu từ vùng rộng, mở rộng call path và kiểm tra loại cost.

### 7.1. Bước 1: xác nhận profile type

Trước khi đọc:
- CPU, wall-clock, allocation, lock hoặc I/O profile?
- Đơn vị là sample, byte, count hay duration?
- Profile lấy từ thread/process nào?
- Khoảng thời gian và workload nào?
- Sampling hoặc instrumentation policy ra sao?

Nếu profile là CPU, vùng rộng thường liên quan CPU samples. Nếu profile là allocation, vùng rộng có thể chỉ ra nơi tạo nhiều object chứ không phải nơi dùng CPU nhiều.

### 7.2. Bước 2: tìm nhánh rộng

Nhìn những block hoặc nhánh chiếm tỷ trọng lớn. Một nhánh rộng ở root path có thể bao trùm nhiều hoạt động. Drill down để xem callee nào tạo phần lớn cost.

### 7.3. Bước 3: phân biệt self và child cost

Nếu parent rộng nhưng self nhỏ, hãy mở nhánh con. Nếu một leaf frame có self lớn, đó có thể là code region trực tiếp tiêu tốn tài nguyên.

Nếu tool chỉ hiển thị inclusive width, xem bảng function statistics hoặc self-time view để tránh quy cost của child cho parent.

### 7.4. Bước 4: kiểm tra call count và cost per call

Một function có nhiều sample có thể do gọi rất nhiều lần. Một function khác có ít lần gọi nhưng mỗi lần mất lâu. Hai trường hợp cần chiến lược khác nhau:
- Giảm số lần gọi hoặc batch operation.
- Giảm cost mỗi lần gọi.
- Cache kết quả nếu semantics cho phép.
- Tránh work lặp hoặc copy dư.
- Giảm contention hoặc blocking.

### 7.5. Bước 5: mở rộng sang context

Kiểm tra caller nào gọi function, input nào làm path đó nóng, có retry hoặc loop không, có nhiều thread cùng đi qua path không, dependency/runtime event nào xảy ra cùng lúc và hot spot có xuất hiện ở mọi instance không.

### 7.6. Bước 6: đặt giả thuyết có thể kiểm chứng

Ví dụ:
- Parser tạo quá nhiều object trung gian.
- Một formatter gọi regex lặp lại.
- Connection pool lookup chiếm nhiều CPU.
- Retry loop gọi dependency quá nhiều.
- Lock giữ quá lâu.
- Một function được inline hoặc deoptimize thường xuyên.

Mỗi giả thuyết cần dự đoán tín hiệu có thể quan sát và phép đo để bác bỏ.

## 8. Chọn loại profile theo triệu chứng

Một flame graph chỉ hữu ích nếu profile đo đúng tài nguyên đang là vấn đề.

### 8.1. CPU profile

CPU profile phù hợp khi CPU utilization cao, throughput không tăng theo CPU, request chậm và phần lớn thời gian có thể đang chạy CPU-bound, hoặc cần tìm function nóng/loop tốn CPU.

CPU profile không đo đầy đủ thời gian thread blocked hoặc chờ network.

### 8.2. Wall-clock profile

Wall-clock profile đo elapsed time hoặc lấy mẫu stack của thread bất kể đang chạy hay chờ, tùy profiler. Nó giúp thấy lock wait, I/O wait, scheduler delay, sleep/timer wait và dependency call.

Cần xem tool có phân biệt running, runnable và blocked state không. Wall time tổng có thể lớn hơn CPU time nhiều lần khi thread chờ.

### 8.3. Allocation profile

Allocation profile giúp tìm object tạo nhiều, buffer copy, temporary object, allocation site gây GC pressure và data structure có overhead lớn.

Allocation hot spot không nhất thiết là memory leak. Muốn xác định leak cần xem object còn sống theo thời gian, retaining path và heap snapshot.

### 8.4. Lock/contention profile

Loại profile này giúp tìm lock được chờ nhiều, lock hold time dài, thread tranh chấp cùng resource, hot mutex hoặc critical section và blocking synchronization.

Function xuất hiện trong contention profile có thể không tiêu tốn CPU nhưng làm giảm concurrency.

### 8.5. I/O và event profile

I/O profile hoặc event profile có thể ghi file operation, network call, system call, context switch hoặc runtime event. Nó giúp tìm nguồn chờ hoặc overhead ngoài CPU.

Không phải profiler nào cũng tạo flame graph cho mọi event. Có thể cần kết hợp trace timeline, event table và flame graph.

### 8.6. Chọn profile theo dấu hiệu

| Triệu chứng | Profile bắt đầu phù hợp | Câu hỏi cần trả lời |
| --- | --- | --- |
| CPU cao | CPU profile | Function/call path nào dùng CPU? |
| Latency cao, CPU thấp | Wall/blocked/trace profile | Thread đang chờ ở đâu? |
| Memory tăng | Allocation và heap profile | Cấp phát ở đâu, object nào còn sống? |
| Throughput giảm khi concurrency tăng | Lock/contention và scheduler profile | Thread tranh chấp hoặc bị starvation ở đâu? |
| I/O chậm | I/O, trace và wall profile | Chờ disk/network/pool ở bước nào? |
| Startup chậm | Startup trace/profile | Load, verify, JIT hay initialization chiếm thời gian? |

## 9. Recursion, inline frame và native frame

Một flame graph có thể không phản ánh trực tiếp cấu trúc source code. Compiler, JIT và runtime có thể thay đổi cách frame xuất hiện.

### 9.1. Recursion

Khi function gọi lại chính nó, call stack có thể chứa nhiều frame cùng tên. Call tree thể hiện mỗi lần xuất hiện trong một depth khác nhau. Call graph có thể biểu diễn recursion thành cycle.

Khi tổng hợp profile, tool có thể gộp các frame cùng symbol hoặc giữ từng depth. Cần biết cách tool xử lý để không nhầm một function lặp trong stack với nhiều function khác nhau.

### 9.2. Mutual recursion

Function A gọi B và B gọi lại A tạo chu trình. Inclusive cost nếu tổng hợp sai có thể đếm trùng. Tool thường cần cách xử lý recursion/cycle riêng trong call graph.

### 9.3. Inlining

Compiler có thể inline function, tức đưa phần thân của callee vào caller và loại bỏ call boundary thực tế. Profiler có thể chỉ hiện caller, dùng inline metadata để tái dựng inline frame, hoặc hiện symbol inline như frame logic dù không có frame vật lý riêng.

Nếu inline metadata thiếu, hot function có thể bị gộp vào caller. Điều này ảnh hưởng khả năng quy cost về source function.

### 9.4. Native và runtime frames

Một stack có thể đi qua application code, runtime/VM code, native library, system call boundary và kernel frame nếu profiler có quyền/hỗ trợ.

Nếu symbol hoặc debug information thiếu, một phần stack có thể xuất hiện dưới dạng địa chỉ hoặc unknown frame. Không nên mặc định unknown frame là code không quan trọng; có thể đó là thư viện hoặc runtime đang làm phần lớn công việc.

### 9.5. Async boundary

Trong mô hình asynchronous, một operation có thể tạm dừng rồi tiếp tục trên thread khác. Call stack vật lý tại thời điểm sample không nhất thiết giữ toàn bộ logical call chain.

Một số runtime có async-aware profiler hoặc trace context để nối continuation/task. Nếu không, flame graph có thể chỉ thấy scheduler/worker callback mà không thấy request ban đầu.

### 9.6. Tail call và frame elision

Compiler/runtime có thể loại bỏ frame khi tail call hoặc tối ưu stack. Vì vậy, stack trace không nhất thiết giữ mọi source-level function call. Cần hiểu compiler mode, optimization và profiler unwinding.

## 10. Thread, process và tổng hợp profile

Profile có thể được thu theo một thread, một process hoặc toàn hệ thống.

### 10.1. Per-thread profile

Hữu ích khi một worker hoặc event loop bị nóng, một thread bị block, cần so thread role hoặc điều tra lock contention/thread starvation.

### 10.2. Process-wide profile

Gộp nhiều thread giúp nhìn workload tổng thể, nhưng có thể che khác biệt giữa worker CPU-bound, event loop thread bị block, background maintenance, GC/JIT thread và thread chờ dependency.

Nên giữ khả năng lọc theo thread name/role hoặc state nếu công cụ hỗ trợ.

### 10.3. System-wide profile

System-wide profile có thể thấy kernel, process khác và scheduler activity. Nó hữu ích khi nghi ngờ contention hoặc resource competition bên ngoài process, nhưng cần quyền và công cụ phù hợp.

### 10.4. Tổng hợp nhiều instance

Gộp profile của nhiều instance có thể làm nổi bật hot path chung, nhưng cũng có thể che một instance bất thường. Hãy so sánh profile từng instance, theo version/config generation, theo workload cohort và profile tổng fleet.

Không nên gộp các profile khác sampling rate, duration hoặc workload mà không chuẩn hóa.

## 11. Flame graph diff và so sánh trước/sau

Một flame graph đơn lẻ cho biết phân bố cost trong một lần đo. Diff flame graph giúp so sánh hai profile tương thích để xem vùng nào tăng hoặc giảm.

### 11.1. Điều kiện so sánh

Trước khi diff, cần cùng profile type và đơn vị, cùng sampling/instrumentation policy, workload tương đương, thời gian đo đủ dài, cùng hoặc ghi rõ artifact/runtime/config, cùng thread/process scope và warmup/background activity nhất quán.

Nếu một profile lấy 10 giây còn profile kia lấy 10 phút, sample count thô không thể so trực tiếp.

### 11.2. Absolute và relative difference

- Absolute difference cho biết lượng cost tăng/giảm.
- Relative difference cho biết tỷ lệ thay đổi so với baseline.

Một function có thể tăng tỷ lệ phần trăm lớn nhưng chỉ chiếm một phần rất nhỏ tổng cost. Ngược lại, một nhánh lớn tăng nhẹ có thể tạo ảnh hưởng tổng lớn hơn.

### 11.3. Diff không tự giải thích nguyên nhân

Nếu frame mới xuất hiện sau release, đó là khác biệt quan sát được. Cần kiểm tra workload, code path, config, compiler/JIT behavior và dependency để giải thích.

### 11.4. Profile trước/sau một thay đổi

1. Ghi baseline trên workload xác định.
2. Thực hiện một thay đổi.
3. Chạy lại cùng workload và môi trường.
4. Thu profile với cùng cấu hình.
5. So tổng metric và flame graph.
6. Kiểm tra correctness và tail latency.
7. Ghi cả cải thiện lẫn trade-off.

## 12. Các sai lệch và giới hạn khi đọc profile

Profile là phép đo có giới hạn. Cần hiểu các yếu tố làm kết quả lệch.

### 12.1. Sampling bias

Sampling có thể bỏ sót function ngắn, bị lệch bởi interval hoặc không lấy được stack ở một số trạng thái. Kết quả là ước lượng chứ không phải kiểm kê đầy đủ mọi instruction.

### 12.2. Profiler overhead

Profiler có thể tiêu thụ CPU, tạo event, giữ buffer và ảnh hưởng scheduling. Nếu overhead lớn, workload đo được có thể khác workload bình thường.

### 12.3. Symbolization

Thiếu symbol/debug information có thể làm stack hiển thị địa chỉ hoặc tên không rõ. Cần dùng symbol đúng với binary/build tương ứng; symbol từ version khác có thể ánh xạ sai.

### 12.4. Stack unwinding failure

Profiler có thể không tái dựng được stack do frame pointer bị loại bỏ, unwind metadata thiếu, native boundary không hỗ trợ, stack corruption, sampling tại thời điểm không an toàn hoặc signal/interrupt context.

Một stack bị cắt cụt có thể làm cost xuất hiện ở leaf hoặc unknown frame.

### 12.5. Workload bias

Profile từ benchmark nhỏ, dữ liệu cache nóng hoặc một loại request không đại diện production. Hot spot có thể thay đổi khi input size, traffic mix hoặc concurrency khác.

### 12.6. Profile duration

Profile quá ngắn có thể bị nhiễu bởi startup, JIT warmup hoặc một request bất thường. Profile quá dài có thể trộn nhiều workload/version/config state. Nên chọn duration phù hợp và ghi rõ event xảy ra trong cửa sổ đo.

### 12.7. Clock và time attribution

CPU sample thường dựa trên counter/event; wall profile dựa trên clock hoặc thread state. Khác biệt clock source, sampling frequency và time attribution có thể ảnh hưởng kết quả. Không so số liệu nếu semantics khác nhau.

### 12.8. Aggregation và double counting

Inclusive cost của caller chứa cost của callee. Gộp profile từ nhiều thread hoặc nhiều request cũng có thể đếm cùng operation ở các tầng khác nhau. Luôn kiểm tra cách tool tính total và denominator.

## 13. Quy trình phân tích một flame graph

Một quy trình ngắn, lặp lại được sẽ giúp biến hình ảnh profile thành quyết định kỹ thuật.

### 13.1. Xác định câu hỏi

Ví dụ:
- Vì sao CPU tăng?
- Function nào làm allocation tăng?
- Request chờ ở đâu?
- Vì sao throughput giảm khi tăng worker?
- Thay đổi gần đây làm xuất hiện call path nào?

Đừng bắt đầu bằng câu hỏi chung chung "flame graph có gì bất thường?".

### 13.2. Ghi metadata của lần đo

Ghi artifact/build ID, runtime/OS/architecture, workload và input class, profile type, sampling rate/event, duration, thread/process scope, warmup state và config/dependency version.

### 13.3. Kiểm tra tổng quan

Xem root, tổng sample/weight, thread và top-level branches. Xác định profile có bao phủ đúng thời gian và thành phần cần điều tra không.

### 13.4. Tìm nhánh lớn và drill down

Chọn nhánh rộng, đi qua caller/callee, xem self cost và inclusive cost. Mở function statistics hoặc source location để hiểu operation cụ thể.

### 13.5. Đối chiếu tín hiệu khác

Kết hợp trace để biết latency theo request, metrics để biết mức độ ảnh hưởng và saturation, logs/events để biết thay đổi và lỗi, allocation/lock/I/O profile để xác định loại cost, deployment/config timeline để kiểm tra context.

### 13.6. Đặt giả thuyết và kiểm tra

Mỗi giả thuyết cần dự đoán điều gì sẽ thay đổi nếu nó đúng. Thực hiện benchmark, canary hoặc profiling lại với một thay đổi được kiểm soát.

### 13.7. Ghi kết luận

Một báo cáo profile nên ghi câu hỏi và workload, profile type và phạm vi, hot path đã xác nhận, self/inclusive cost và đơn vị, bằng chứng từ trace/metrics/log nếu có, thay đổi đã thử, kết quả trước/sau và giới hạn/điều chưa biết.

## 14. Ví dụ tổng hợp: tìm CPU hot spot

Một service có CPU utilization cao sau khi nhận một loại request mới. Profile CPU cho thấy nhánh process_document rộng, bên dưới là normalize_text, tokenize và build_index.

### 14.1. Đọc cây lời gọi

Giả sử:
- process_document có inclusive cost cao vì bao trùm toàn pipeline.
- normalize_text self cost lớn.
- tokenize có call count rất cao nhưng self cost mỗi lần thấp.
- build_index có allocation profile cao.

Không nên tối ưu process_document chỉ vì node này rộng. Cần phân biệt chi phí trực tiếp của normalize, tần suất tokenize và allocation ở build_index.

### 14.2. Đối chiếu profile khác

- CPU profile xác định normalize_text là CPU hot spot.
- Call count cho thấy tokenize chạy nhiều lần trên cùng dữ liệu.
- Allocation profile cho thấy build_index tạo nhiều object tạm.
- Trace cho thấy request loại mới có input lớn hơn.
- Metrics cho thấy CPU/request tăng theo kích thước document.

Các tín hiệu ủng hộ việc input mới làm tăng công việc trong pipeline. Có thể thử giảm normalize lặp hoặc tối ưu representation, rồi đo lại cùng input.

### 14.3. Xác minh thay đổi

Sau tối ưu:
- So CPU time trên mỗi document.
- So throughput và p95/p99.
- So allocation bytes/document.
- Kiểm tra output/index correctness.
- Chạy workload nhỏ, lớn và nhiều định dạng.
- Thu flame graph mới với cùng sampling policy.

Một cải thiện ở CPU có thể làm tăng memory hoặc startup; cần ghi nhận trade-off.

## 15. Ví dụ tổng hợp: latency cao nhưng CPU hot spot không rõ

Một API có p99 latency cao, nhưng CPU profile không có một function nổi bật. Wall-clock profile cho thấy nhiều stack dừng ở connection pool acquisition và socket read.

### 15.1. Diễn giải

CPU flame graph có thể phân tán vì process không chạy CPU trong phần lớn thời gian. Wall-clock hoặc blocked profile làm nổi bật thời gian chờ. Trace cho biết request đang chờ ở span nào; metrics pool usage và dependency latency giúp xác định queue hoặc network.

### 15.2. Bước tiếp theo

Kiểm tra connection pool wait duration, số connection active/idle, timeout và retry, socket/network metrics, dependency server latency, queue wait trước khi gửi request, concurrency và request mix.

Không nên cố tối ưu CPU function khi bottleneck chính là chờ resource.

## 16. Kiểm thử và xác minh kết luận từ profile

Một hot spot cần được xác minh bằng phép đo có thể lặp lại.

### 16.1. Kiểm thử profile collection

- Profiler thu đúng process/thread.
- Sampling interval và event được ghi nhận.
- Symbol khớp binary.
- Stack unwinding có tỷ lệ thành công phù hợp.
- Profile duration đủ dài.
- Overhead được đo.
- Warmup và background activity được kiểm soát.

### 16.2. Kiểm thử workload

- Dùng input đại diện.
- Bao phủ workload phổ biến và trường hợp lớn/hiếm.
- Giữ concurrency và request mix tương đương.
- Tách cold start và steady state.
- Ghi config, dependency và artifact version.

### 16.3. Kiểm thử tối ưu hóa

- So sánh cùng profile type.
- Dùng cùng đơn vị và denominator.
- So self/inclusive cost.
- Đo throughput, latency và resource use.
- Kiểm tra output và side effect.
- Kiểm tra regression ở workload khác.
- Lặp phép đo để đánh giá độ ổn định.

### 16.4. Tránh tối ưu theo một ảnh chụp

Một flame graph là ảnh tổng hợp của một cửa sổ đo. Trước khi thay đổi code, hãy xác nhận hot spot lặp lại qua nhiều lần đo hoặc có bằng chứng độc lập từ trace/metrics. Nếu profile thay đổi mạnh giữa các lần chạy, điều tra workload, sampling và concurrency trước.

## 17. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu chính xác hơn |
| --- | --- |
| "Flame graph là biểu đồ thời gian." | Trục ngang thường biểu diễn sample/weight; trục dọc là stack depth. |
| "Block rộng nhất luôn là function tự tốn CPU nhất." | Width thường là cost tích lũy; cần xem self cost và profile type. |
| "Block nằm bên phải chạy sau block bên trái." | Vị trí ngang thường không biểu diễn thứ tự thời gian. |
| "Inclusive cost của parent có thể cộng với child." | Parent đã bao gồm child; cộng sẽ double count. |
| "Call graph và call tree là một." | Call tree giữ ngữ cảnh đường gọi; call graph là quan hệ gọi giữa function và có thể có cycle. |
| "Function có nhiều sample nhất chắc được gọi nhiều nhất." | Sample phản ánh trọng số tại thời điểm đo, không nhất thiết là call count. |
| "CPU flame graph giải thích toàn bộ latency." | CPU profile không thể hiện đầy đủ thời gian blocked hoặc chờ dependency. |
| "Function không xuất hiện nghĩa là không chạy." | Sampling có thể bỏ sót function ngắn/hiếm hoặc stack unwinding thất bại. |
| "Một flame graph đại diện mọi workload." | Profile phụ thuộc input, concurrency, version, environment và thời gian đo. |
| "Màu đỏ luôn là nóng hơn." | Màu thường chỉ để phân nhóm/tương phản; cần xem legend. |
| "Inlining làm function biến mất nghĩa function không tốn cost." | Inline metadata có thể cần để tái dựng frame logic; thiếu symbol có thể gộp cost vào caller. |
| "Wall time và CPU time có thể thay thế nhau." | Wall time gồm chờ; CPU time đo thời gian thực thi trên CPU theo semantics profiler. |
| "Hot spot phải được tối ưu ngay." | Cần đánh giá lợi ích, rủi ro, workload và khả năng giảm cost trước. |
| "Profile trước/sau khác nhau chứng minh code mới tốt hơn." | Cần cùng workload, profile configuration, environment và correctness checks. |

## 18. Bài tập tự kiểm tra

### Bài 1. Self và inclusive cost

Một function A có inclusive cost 80 ms, self cost 10 ms. Function B bên dưới A có inclusive cost 50 ms.

- A trực tiếp tiêu tốn bao nhiêu?
- Vì sao không được cộng 80 ms và 50 ms để tính tổng?
- Nên drill down ở đâu?

**Gợi ý:** Self của A là 10 ms; inclusive của A đã chứa B. Xem các child của A để tìm phần cost lớn còn lại.

### Bài 2. Call tree và call graph

Function A gọi B và C; B gọi D; D gọi lại B qua một đường recursion.

- Call tree thể hiện recursion ra sao?
- Call graph thể hiện quan hệ nào?
- Vì sao tổng hợp cost cần cẩn thận?

**Gợi ý:** Call tree có thể lặp frame theo depth; call graph có cycle B-D. Inclusive cost và cycle có thể gây double counting nếu aggregation sai.

### Bài 3. Đọc flame graph

Một block ở tầng thấp rộng 60% tổng profile, còn một leaf bên trên rộng 8%.

- Có thể kết luận block thấp tự chiếm 60% CPU không?
- Cần xem metric nào?
- Chiều ngang cho biết điều gì?

**Gợi ý:** Không; width có thể là inclusive weight. Xem self cost/profile statistics; width biểu diễn sample/weight theo profile.

### Bài 4. CPU hay wall profile?

API latency cao nhưng CPU utilization thấp. CPU flame graph không có hot spot rõ, wall profile có nhiều stack chờ socket read.

- Profile nào phù hợp hơn?
- Cần đối chiếu metric/trace nào?
- Vì sao tối ưu CPU code có thể không giúp?

**Gợi ý:** Wall/blocked profile; xem dependency latency, network, pool wait và trace spans. Process đang chờ thay vì thực thi CPU.

### Bài 5. Sampling và instrumentation

Function rất ngắn nhưng được gọi hàng triệu lần, sampling profile hiếm khi hiển thị nó.

- Vì sao sampling có thể bỏ sót?
- Instrumentation có lợi gì?
- Overhead cần kiểm soát ra sao?

**Gợi ý:** Function ngắn có xác suất bị sample thấp. Instrument call count có thể phát hiện tần suất; chỉ instrument phạm vi hẹp và đo overhead.

### Bài 6. Inlining và native frames

Một function source không xuất hiện trong flame graph sau optimized build, nhưng profile cho thấy caller tăng cost.

- Inlining có thể giải thích thế nào?
- Cần symbol/metadata gì?
- Vì sao không nên kết luận function đã biến mất khỏi thực thi?

**Gợi ý:** Compiler có thể inline body vào caller; inline debug metadata giúp tái dựng logical frame. Cost có thể đã được quy về caller.

### Bài 7. Flame graph diff

Profile sau release có một nhánh mới rộng hơn. Đồng thời workload có input lớn hơn.

- Vì sao chưa thể kết luận release gây regression?
- Cần chuẩn hóa điều gì?
- Phép thử nào giúp xác minh?

**Gợi ý:** Workload khác làm cost thay đổi. Giữ input class, concurrency, duration, profile type và environment; chạy A/B hoặc replay cùng workload.

### Bài 8. Viết kết luận hot spot

CPU profile cho thấy normalize_text có self cost cao; allocation profile cho thấy build_index tạo nhiều object; trace cho thấy document lớn chậm hơn.

- Fact nào đã xác nhận?
- Có thể đặt những giả thuyết nào?
- Cần đo gì sau tối ưu?

**Gợi ý:** Tách CPU cost, allocation và input size. Thử tối ưu normalize và giảm allocation riêng; đo CPU/document, allocation/document, throughput, tail latency và correctness.

## Ghi nhớ

- Call stack là chuỗi frame tại một thời điểm; call tree giữ ngữ cảnh caller/callee; call graph biểu diễn quan hệ gọi và có thể có cycle.
- Self cost là chi phí trực tiếp của frame; inclusive cost gồm cả phần thực thi bên dưới.
- Sampling là ước lượng thống kê; instrumentation ghi event chi tiết hơn nhưng có thể làm tăng overhead.
- Hot spot phụ thuộc loại cost và workload; CPU, allocation, lock, blocking và call count là các góc nhìn khác nhau.
- Flame graph thường dùng chiều ngang cho sample/weight và chiều dọc cho stack depth; nó không phải timeline.
- Block rộng thường thể hiện cost tích lũy; cần xem self cost trước khi quy nguyên nhân cho function.
- Flame graph, inverted flame graph, icicle graph và trace flame chart có quy ước hiển thị khác nhau.
- Inlining, recursion, native frame và async boundary có thể làm stack profile khác source-level call structure.
- Chọn CPU, wall, allocation, contention hoặc I/O profile theo triệu chứng.
- So sánh profile cần cùng workload, đơn vị, sampling policy, scope, version và môi trường.
- Dùng flame graph để đặt giả thuyết, rồi xác minh bằng trace, metrics, logs và phép đo có kiểm soát.
- Các nguyên tắc này áp dụng cho **runtime của chương trình và phần mềm nói chung**, không gắn riêng với một ngôn ngữ lập trình.
