# Đọc call tree, hot path và flame graph

Khi CPU của một ứng dụng Java tăng cao, số liệu CPU usage chỉ cho biết process đang tiêu thụ bao nhiêu năng lực tính toán. Để tìm nguyên nhân, cần biết **thread nào đang chạy, hàm nào tiêu tốn CPU và lời gọi nào dẫn tới hàm đó**. CPU profiler thu thập stack trace trong lúc chương trình chạy; call tree nhóm các stack theo quan hệ gọi hàm; hot path làm nổi bật những nhánh tốn nhiều CPU; flame graph trình bày các stack này bằng độ rộng trực quan.

Đọc đúng các biểu đồ giúp xác định nơi cần tối ưu thay vì sửa theo cảm tính. Một hàm có self time cao thường trực tiếp thực hiện nhiều công việc; một hàm có total time cao có thể chỉ là điểm gọi tới nhiều hàm con tốn CPU. Flame graph rộng cho biết nhiều mẫu CPU đi qua một nhánh, nhưng không tự động chứng minh hàm đó là lỗi hay có thể tối ưu dễ dàng. Cần kết hợp profile với workload, latency, allocation, GC và giới hạn CPU của JVM/container.

## 1. CPU profile cho biết điều gì?

CPU profile là dữ liệu mô tả cách CPU được sử dụng trong một khoảng thời gian. Một CPU sampling profiler định kỳ lấy mẫu các thread đang chạy hoặc đang được thực thi trên CPU, rồi ghi lại stack trace tại thời điểm lấy mẫu. Khi có đủ mẫu, công cụ thống kê hàm và call path xuất hiện thường xuyên.

Ví dụ, một profile có thể chứa các stack:

```text
httpWorker
  -> OrderController.handle
    -> OrderService.calculate
      -> TaxCalculator.compute

httpWorker
  -> OrderController.handle
    -> OrderService.calculate
      -> DiscountEngine.evaluate

httpWorker
  -> OrderController.handle
    -> JsonEncoder.write
```

Nếu profiler lấy 10.000 mẫu và 2.500 mẫu đi qua `TaxCalculator.compute`, nhánh đó chiếm khoảng 25% số mẫu. Đây là ước lượng tỷ lệ CPU sample trong phạm vi profile đã chọn, không phải khẳng định hàm chiếm chính xác 25% thời gian wall-clock của toàn bộ request.

### 1.1. Sampling khác với instrumentation

Có hai cách thu thập profile thường gặp:

- **Sampling:** định kỳ lấy stack của thread đang chạy. Overhead thường thấp hơn việc ghi mọi lần gọi hàm; phù hợp để quan sát workload thật trong một khoảng thời gian. Kết quả là ước lượng thống kê.
- **Instrumentation:** chèn logic đo vào method hoặc sự kiện vào/ra hàm. Có thể thu được thông tin chi tiết về từng lần gọi nhưng có nguy cơ overhead lớn, đặc biệt khi số lần gọi rất nhiều.

Sampling có thể bỏ lỡ một hàm rất ngắn nếu hàm đó hiếm khi trùng thời điểm lấy mẫu. Ngược lại, hàm chạy lâu dễ xuất hiện trong nhiều mẫu. Vì vậy, cần thu profile đủ lâu và dưới tải đại diện. Khi cần đo chính xác latency của một operation cụ thể, dùng tracing hoặc instrumentation phù hợp thay vì chỉ dựa vào CPU sampling.

### 1.2. CPU time và wall-clock time

CPU profile chủ yếu phản ánh thời gian thread thực thi trên CPU. Nó không thể hiện đầy đủ thời gian request chờ database, network, lock, condition hoặc queue.

Ví dụ một request mất 500 ms wall-clock nhưng chỉ dùng 20 ms CPU và chờ database 480 ms. CPU flame graph có thể không cho thấy database là phần chi phối vì trong thời gian chờ, thread không chạy trên CPU. Khi đó cần xem distributed trace, thread state, I/O metrics hoặc off-CPU profile.

## 2. Call tree: đọc quan hệ gọi hàm

Call tree là cấu trúc cây thể hiện hàm nào gọi hàm nào trong các stack được thu thập. Tùy công cụ, cây có thể được hiển thị từ caller xuống callee hoặc từ leaf ngược lên caller. Hãy kiểm tra hướng hiển thị trước khi diễn giải.

Ví dụ cây caller-to-callee:

```text
Application
└── HttpWorker.run                 100% total
    └── OrderController.handle      82% total
        ├── OrderService.calculate  55% total
        │   ├── TaxCalculator       28% total
        │   └── DiscountEngine      18% total
        └── JsonEncoder.write       20% total
```

Các tỷ lệ trong ví dụ là số liệu giả định. `OrderController.handle` có thể không trực tiếp thực hiện toàn bộ 82% CPU; một phần đáng kể nằm trong các hàm con. Call tree giúp lần từ một hàm tổng quát tới nhánh cụ thể đang tiêu thụ tài nguyên.

### 2.1. Self time và total time

Hai khái niệm cần phân biệt:

- **Self time** (*exclusive time*): CPU sample được quy trực tiếp cho hàm đó, không tính các hàm con.
- **Total time** (*inclusive time*): self time cộng CPU sample của các hàm con bên dưới trong nhánh.

| Hàm | Self time | Total time | Cách hiểu |
|---|---:|---:|---|
| `OrderController.handle` | 2% | 82% | Bản thân hàm nhẹ, phần lớn CPU nằm trong các hàm được gọi |
| `OrderService.calculate` | 9% | 55% | Có chi phí riêng và gọi các nhánh con đáng kể |
| `TaxCalculator.compute` | 28% | 28% | Hàm trực tiếp thực hiện nhiều công việc CPU |
| `DiscountEngine.evaluate` | 18% | 18% | Một leaf nóng khác |
| `JsonEncoder.write` | 20% | 20% | Chi phí serialize đáng kể |

Các số liệu trên minh họa cách đọc, không phải dữ liệu benchmark thực. Khi so sánh phần trăm trong một call tree, kiểm tra xem công cụ tính theo số mẫu, CPU time hay cách chuẩn hóa riêng.

**Total time cao, self time thấp:** hàm là một điểm tổng hợp hoặc điểm vào của nhánh nóng. Mở rộng node để tìm callee nào chiếm phần lớn chi phí.

**Self time cao:** hàm tự thực hiện nhiều công việc. Hãy xem thuật toán, vòng lặp, thao tác chuỗi, phép tính, mã hóa, parse hoặc hoạt động native bên trong hàm.

### 2.2. Tỷ lệ của node con

Một số công cụ hiển thị tỷ lệ con trên tổng profile; một số hiển thị tỷ lệ con trên node cha. Hai cách này khác nhau.

Ví dụ, nếu `OrderService.calculate` chiếm 55% tổng profile và `TaxCalculator.compute` chiếm 28% tổng profile, phần `TaxCalculator` tương đương khoảng 51% total time của node cha (28/55). Nhưng nếu UI hiển thị 51%, có thể đó là tỷ lệ tương đối bên trong `OrderService.calculate`. Luôn xem nhãn và mẫu số trước khi cộng hoặc so sánh phần trăm.

### 2.3. Tìm đường gọi gây ra chi phí

Call tree có ích khi cùng một hàm được gọi từ nhiều luồng nghiệp vụ. Ví dụ `String.format()` xuất hiện trong nhiều nhánh; một nhánh chỉ chiếm 1% profile, nhánh khác chiếm 25%. Chỉ nhìn bảng hot methods có thể thấy `String.format()` nóng, nhưng call tree cho biết request nào và caller nào tạo ra phần lớn chi phí.

Hãy mở nhánh từ caller tới leaf, đồng thời kiểm tra các nhánh khác của cùng hàm. Nếu một method xuất hiện trong nhiều đường gọi, tối ưu tại method có thể tác động rộng; tối ưu ở caller có thể chỉ tác động đúng workload gây ra vấn đề.

## 3. Hot path và hot method

**Hot method** là method xuất hiện với tỷ lệ CPU sample hoặc CPU time cao. **Hot path** là một chuỗi lời gọi cụ thể dẫn tới phần công việc nóng. Hai khái niệm liên quan nhưng không giống nhau: một method có thể nóng vì được gọi rất nhiều từ nhiều caller, còn một hot path mô tả nhánh cụ thể tạo ra chi phí.

Ví dụ, `HashMap.get()` có thể xuất hiện trong nhiều hot path. Điều cần tìm không chỉ là `HashMap.get()` mà còn là:

- Có bao nhiêu lần lookup trên mỗi request?
- Key có `hashCode()` hoặc `equals()` tốn kém không?
- Có nhiều collision hoặc cấu trúc dữ liệu không phù hợp không?
- Lookup diễn ra trong vòng lặp lồng nhau hay trên tập dữ liệu lớn?
- Có thể tính trước, gom nhóm hoặc giảm số lần truy cập mà không thay đổi kết quả nghiệp vụ không?

### 3.1. Ưu tiên theo self time và khả năng tác động

Một quy trình tìm hot path thực tế:

1. Lọc đúng process, thread, thời gian và workload cần điều tra.
2. Sắp xếp method theo self time hoặc self samples để tìm phần thực thi trực tiếp nóng.
3. Mở call tree để xem caller và các nhánh con.
4. Xác định nhánh nào có tỷ lệ lớn và có thể tác động bằng thay đổi hợp lý.
5. Đối chiếu với code, dữ liệu đầu vào và metric của request.
6. Đề xuất một giả thuyết có thể đo, rồi profile lại sau thay đổi.

Không phải method đứng đầu bảng luôn là nơi nên sửa đầu tiên. Một method native hoặc framework có thể đứng đầu vì nó là điểm cuối của nhiều hoạt động hợp lệ; nguyên nhân thực sự nằm ở số lần gọi hoặc dữ liệu mà caller đưa vào. Ưu tiên nhánh vừa chiếm tỷ lệ đáng kể, vừa có nguyên nhân hiểu được và có cách thay đổi an toàn.

### 3.2. Tần suất gọi và chi phí mỗi lần gọi

Tổng CPU cost của một method có thể tăng vì:

- **Mỗi lần gọi đắt hơn:** thuật toán hoặc thao tác bên trong tốn nhiều CPU.
- **Gọi quá nhiều lần:** mỗi lần gọi rẻ nhưng tổng số lần lớn.
- **Cả hai cùng xảy ra.**

Nếu profiler/tracing có call count, kết hợp số lần gọi với self time để ước lượng chi phí trung bình. Sampling profile thuần túy không phải lúc nào cũng cung cấp số lần gọi chính xác. Có thể cần JFR event, instrumentation hoặc benchmark nhỏ để kiểm tra giả thuyết.

### 3.3. Đừng nhầm hot path với bottleneck duy nhất

Một nhánh chiếm 40% CPU profile là nơi đáng điều tra, nhưng chưa chắc là bottleneck duy nhất của service. Nếu request còn chờ database 300 ms, giảm CPU 40% có thể chỉ cải thiện một phần nhỏ wall-clock latency. Nếu throughput bị giới hạn bởi CPU quota, giảm nhánh đó có thể tăng năng lực xử lý đáng kể. Ý nghĩa phụ thuộc mục tiêu: giảm CPU/request, tăng throughput, giảm p99 hay giảm chi phí hạ tầng.

## 4. Flame graph: nhìn stack bằng độ rộng

Flame graph biểu diễn các stack trace đã được gộp và sắp xếp thành các khối chữ nhật xếp tầng. Một khối đại diện cho một frame/hàm; độ rộng phản ánh số mẫu hoặc trọng số profile thuộc stack đi qua frame đó.

```text
                    ┌──────────────┐
                    │ JsonEncoder  │
        ┌───────────┴──────────────┴───────────┐
        │           OrderService.calculate    │
┌───────┴───────────────┐        ┌────────────┴───────────┐
│ TaxCalculator.compute │        │ DiscountEngine.evaluate│
└───────────────────────┘        └────────────────────────┘
        OrderController.handle / HttpWorker.run
```

Sơ đồ chỉ minh họa ý tưởng. Flame graph thật có thể chứa hàng trăm hoặc hàng nghìn frame và nhiều nhánh hẹp.

### 4.1. Trục ngang và trục dọc

- **Trục ngang:** biểu diễn số mẫu/trọng số tích lũy của các stack. Khối càng rộng thì càng nhiều mẫu đi qua frame đó trong profile.
- **Trục dọc:** biểu diễn độ sâu của call stack. Mỗi tầng là một frame gọi hoặc được gọi trong stack.
- **Khối rộng:** chỉ ra nhánh chiếm tỷ lệ CPU sample lớn, giúp tìm khu vực đáng xem trước.
- **Khối hẹp nhưng sâu:** có thể là một nhánh hiếm nhưng có call stack sâu; độ sâu không tự nói lên chi phí CPU.

Trục ngang không phải dòng thời gian. Khối ở bên trái không nhất thiết xảy ra trước khối ở bên phải. Flame graph thông thường cũng không thể hiện thứ tự các request hoặc thời điểm chính xác của từng lần gọi.

### 4.2. Đọc từ dưới lên

Trong flame graph CPU phổ biến, frame gốc nằm ở dưới và các lời gọi con xếp lên trên. Để lần một nhánh:

1. Chọn một khối rộng ở tầng dưới để xác định luồng hoặc điểm vào.
2. Đi lên theo các khối con để xem công việc cụ thể.
3. Tìm leaf rộng: đây thường là nơi stack kết thúc trong các mẫu, có thể là hàm thực hiện CPU trực tiếp hoặc native/runtime frame.
4. Mở chi tiết hoặc zoom vào nhánh để xem tên class, method và package.

Nếu một khối rộng ở tầng dưới có nhiều khối con, total cost của nó có thể lớn vì tổng các nhánh. Nếu một leaf rộng, nó thường có self cost lớn trong phạm vi profile. Tuy nhiên, cần xác minh định nghĩa của loại flame graph đang xem.

### 4.3. Màu sắc không nhất thiết mang ý nghĩa hiệu năng

Trong nhiều flame graph truyền thống, màu sắc được gán để phân biệt frame và giúp mắt theo dõi các khối; màu đỏ hoặc cam không tự động có nghĩa là CPU nóng hơn. Một số công cụ dùng bảng màu riêng để biểu diễn loại frame, trạng thái hoặc nhóm dữ liệu. Hãy đọc legend của công cụ thay vì suy luận từ màu.

### 4.4. Tìm nhánh nóng

Tìm các khối rộng và xem tên frame trên chúng. Một vài mẫu hình thường gặp:

- Một leaf rộng trong code nghiệp vụ: có thể có vòng lặp hoặc phép tính tốn kém.
- Nhiều nhánh đi qua serializer/parser: có thể request tạo payload lớn hoặc chuyển đổi dữ liệu nhiều lần.
- GC worker chiếm vùng đáng kể: cần xem allocation rate, live set và GC log.
- Hàm hash/equals/compare xuất hiện rộng: xem số lần lookup, sort hoặc cấu trúc dữ liệu.
- Native frame rộng: kiểm tra thư viện native, mã hóa, nén, TLS hoặc system call liên quan.

## 5. Các dạng flame graph và cách diễn giải

Không phải mọi flame graph đều là CPU flame graph. Công cụ có thể tạo biểu đồ từ nhiều loại dữ liệu:

| Loại profile | Mẫu dữ liệu | Dùng để trả lời |
|---|---|---|
| CPU flame graph | Stack của thread đang chạy trên CPU | Hàm/call path nào tiêu tốn CPU? |
| Wall-clock flame graph | Stack lấy mẫu theo thời gian thực, có thể gồm cả lúc chờ | Thread dành thời gian ở call path nào? |
| Off-CPU flame graph | Stack gắn với thời gian thread không chạy, tùy profiler | Thread chờ ở đâu và chờ bao lâu? |
| Allocation flame graph | Stack tại thời điểm cấp phát hoặc theo mẫu allocation | Call path nào tạo nhiều object/byte? |
| Lock/contention profile | Stack liên quan tới tranh chấp hoặc chờ monitor/lock | Lock nào và caller nào gây contention? |

Một khối rộng trong allocation flame graph có nghĩa là nhiều allocation đi qua call path đó, không có nghĩa call path trực tiếp tiêu thụ cùng tỷ lệ CPU. Tương tự, off-CPU flame graph giúp tìm thời gian chờ nhưng không thể được đọc như CPU consumption.

Trước khi phân tích, xác định nguồn dữ liệu, đơn vị trọng số, cách lấy mẫu và bộ lọc đang áp dụng.

## 6. Công cụ lấy CPU profile cho Java

### 6.1. Java Flight Recorder (JFR)

JFR là công cụ ghi sự kiện runtime của JVM. Có thể dùng profile recording để thu execution sample, GC, allocation và các sự kiện liên quan. Ví dụ trên HotSpot có hỗ trợ JFR:

```bash
jcmd <pid> JFR.start name=cpu-investigation settings=profile duration=60s filename=cpu-investigation.jfr
```

Sau khi recording kết thúc, mở file bằng Java Mission Control hoặc công cụ hỗ trợ JFR để xem CPU usage, hot methods, call tree, thread và GC. Cú pháp, event và mức overhead phụ thuộc phiên bản JDK; cần xác nhận `jcmd <pid> JFR.help` hoặc tài liệu của JVM đang chạy trước khi dùng trong production.

JFR hữu ích vì có thể liên kết execution sample với thread và sự kiện runtime. Nhưng profile settings có overhead; hãy chọn thời lượng và mức ghi phù hợp. Tránh bật cấu hình quá chi tiết trong thời gian dài nếu chưa đánh giá tác động.

### 6.2. async-profiler và công cụ tương tự

Một số profiler như async-profiler có thể tạo CPU flame graph trực tiếp từ process Java. Ví dụ lệnh minh họa:

```bash
asprof -e cpu -d 60 -f cpu-flamegraph.html <pid>
```

Tùy phiên bản và môi trường, cách cài đặt, quyền attach, cơ chế lấy mẫu và tùy chọn native frame có thể khác. Xác nhận hướng dẫn của phiên bản đang dùng; không giả định mọi container cho phép attach profiler hoặc đọc symbol native.

### 6.3. Lưu ý về JIT và symbol

JVM biên dịch method từ bytecode sang mã máy trong runtime. Profile cần ánh xạ native frame về tên method Java; nếu thiếu symbol hoặc metadata, flame graph có thể hiển thị frame khó đọc hoặc chỉ có địa chỉ.

JIT inlining cũng có thể làm call stack hiển thị khác với cấu trúc source code. Một method nhỏ có thể được inline vào caller; profiler hoặc công cụ phân tích có thể tái dựng logical frame, nhưng không phải lúc nào cũng đầy đủ. Vì vậy, tên method trong profile là bằng chứng để lần theo code, không phải bản sao tuyệt đối của mọi lời gọi ở source.

## 7. Đọc profile trong bối cảnh JVM và container

### 7.1. Lọc đúng thread

Một process Java có nhiều nhóm thread:

- Application worker xử lý request hoặc message.
- GC worker và concurrent GC thread.
- JIT compiler thread.
- Scheduler, timer, logging, metrics và các tác vụ nền.
- Thread của thư viện native hoặc framework.

Nếu mục tiêu là tìm CPU của request, hãy lọc application worker và xem riêng GC/JIT. Nếu mục tiêu là tổng CPU process, không loại bỏ các thread runtime vì chúng cũng tiêu thụ ngân sách CPU. Cần ghi rõ profile đang bao gồm thread nào.

### 7.2. CPU quota và throttling

Trong container, CPU profile có thể phản ánh workload khi process bị giới hạn quota. Nếu container chỉ được cấp 1 vCPU, một nhánh chiếm 50% CPU sample tương ứng một nửa năng lực CPU được cấp trong khoảng đo, nhưng không có nghĩa chiếm 50% toàn bộ node.

Đối chiếu profile với:

- CPU usage và CPU quota/limit.
- Thời gian CPU throttling.
- Số thread runnable và hàng đợi thực thi.
- Throughput, p95/p99 latency và error rate.

Nếu CPU usage thấp nhưng request chậm, profile CPU có thể không tìm ra phần chờ. Khi đó chuyển sang trace, thread dump, off-CPU hoặc dependency metrics.

### 7.3. Warm-up và tính ổn định

Profile quá sớm sau khi JVM khởi động có thể chứa chi phí class loading, JIT compilation, cache lạnh và khởi tạo framework. Đây là chi phí thực trong giai đoạn startup nhưng có thể không đại diện cho steady state.

Nếu đang điều tra hiệu năng phục vụ request ổn định, hãy warm up trước rồi lấy profile trong khoảng tải ổn định. Nếu đang điều tra thời gian khởi động, hãy giữ profile startup riêng để không trộn hai mục tiêu.

### 7.4. Profile phải gắn với workload

Ghi lại endpoint/job, kích thước dữ liệu, concurrency, throughput, phiên bản build, JDK, collector, CPU/memory limit và thời gian profile. Một flame graph không có bối cảnh tải khó dùng để so sánh giữa các phiên bản.

## 8. Từ flame graph tới giả thuyết tối ưu

Khi phát hiện một nhánh nóng, không vội sửa ngay. Hãy chuyển quan sát thành giả thuyết có thể kiểm chứng.

| Quan sát trong profile | Giả thuyết cần kiểm tra | Phép đo tiếp theo |
|---|---|---|
| Hàm parse JSON có self time cao | Payload lớn hoặc parser/validation tốn CPU | CPU/request theo kích thước payload, profile theo endpoint |
| `StringBuilder`/format/regex chiếm nhiều mẫu | Tạo chuỗi lặp lại hoặc regex không phù hợp | Allocation profile, số lần gọi và benchmark input đại diện |
| Hash/equals chiếm nhiều total time | Nhiều lookup hoặc key có hash/equals đắt | Call tree, call count, phân bố kích thước map |
| GC worker xuất hiện rộng | Allocation pressure, live set lớn hoặc GC configuration | GC log, JFR allocation, heap after GC, GC CPU |
| Serializer chiếm nhiều CPU | Response lớn hoặc serialize lặp | Bytes response, CPU/request, trace từng stage |
| Native crypto/compression frame nóng | TLS, mã hóa hoặc nén tốn CPU | Profile theo loại request, kích thước payload và cấu hình thư viện |
| CPU profile không có nhánh lớn nhưng latency cao | Phần chờ I/O/lock chi phối | Distributed trace, thread dump, off-CPU/lock profile |

Một giả thuyết tốt có ba phần: hiện tượng đo được, nguyên nhân có thể giải thích hiện tượng và phép thử có thể bác bỏ giả thuyết. Ví dụ: “Mỗi request gọi normalize chuỗi trong vòng lặp 1.000 phần tử; call tree cho thấy method này chiếm 18% CPU samples; thử chuẩn hóa một lần trước vòng lặp và so sánh CPU/request cùng output.”

## 9. So sánh profile trước và sau tối ưu

Một thay đổi chỉ được xem là cải thiện khi kết quả được đo dưới điều kiện tương đương. Quy trình cơ bản:

1. Ghi baseline với cùng workload, dữ liệu, concurrency và giới hạn CPU.
2. Lưu profile gốc, GC log và metric throughput/latency.
3. Thay đổi một yếu tố hoặc một nhóm thay đổi có quan hệ rõ ràng.
4. Chạy lại warm-up và load test theo cùng kịch bản.
5. So sánh CPU seconds/request, self/total time của hot path, allocation bytes/request, GC CPU, throughput và p95/p99.
6. Kiểm tra kết quả nghiệp vụ, lỗi và sử dụng memory để bảo đảm tối ưu không đổi hành vi hoặc tạo bottleneck mới.

### 9.1. Differential flame graph

Differential flame graph so sánh hai profile và làm nổi bật phần tăng/giảm giữa chúng. Màu sắc thường được dùng để biểu thị chênh lệch theo quy ước của công cụ; phải đọc legend trước khi diễn giải.

Khi so sánh, hai profile cần có cách lấy mẫu, thời lượng, tải và bộ lọc tương đương. Nếu một profile chạy ở 50 request/s và profile kia ở 100 request/s, phần rộng hơn có thể chỉ phản ánh tải tăng. Với mục tiêu tối ưu theo request, nên so sánh CPU time hoặc sample đã chuẩn hóa theo request khi công cụ hỗ trợ.

### 9.2. Định luật Amdahl và giới hạn lợi ích

Nếu một phần chương trình chiếm tỷ lệ \(p\) CPU time và được tăng tốc \(s\) lần, mức tăng tốc tổng thể lý tưởng là:

\[
Speedup = \frac{1}{(1-p) + \frac{p}{s}}
\]

Ví dụ, nếu một hot path chiếm 20% CPU time và tối ưu nhanh hơn 2 lần:

\[
Speedup = \frac{1}{0.8 + 0.2/2} \approx 1.11
\]

Tổng CPU time giảm khoảng 10% trong mô hình lý tưởng. Thực tế có thể khác do overhead mới, cache, GC, contention hoặc bottleneck chuyển sang nhánh khác. Công thức giúp ước lượng giới hạn lợi ích trước khi đầu tư tối ưu một nhánh nhỏ.

## 10. Các bẫy khi đọc call tree và flame graph

- **Coi trục ngang là timeline.** Flame graph truyền thống xếp stack theo trọng số; trái/phải không phải thứ tự thời gian.
- **Coi khối rộng là self time của hàm.** Khối có thể bao gồm toàn bộ descendant; xem self/inclusive và loại biểu đồ.
- **Coi màu đỏ là CPU nóng.** Màu có thể chỉ để phân biệt frame hoặc tuân theo legend riêng.
- **Cộng phần trăm không cùng mẫu số.** Node con có thể hiển thị phần trăm của parent hoặc toàn profile.
- **Chỉ nhìn top method.** Cần lần caller để biết workload và số lần gọi tạo ra chi phí.
- **Bỏ qua thread runtime.** GC/JIT có thể tiêu thụ CPU đáng kể trong tổng process.
- **Dùng CPU profile để kết luận về I/O wait.** Thread đang chờ thường không tạo CPU sample; cần trace hoặc off-CPU data.
- **Profile quá ngắn.** Kết quả có thể bị nhiễu bởi warm-up, burst hoặc sampling variance.
- **So sánh hai profile khác tải.** Khác throughput/concurrency làm thay đổi tỷ lệ mẫu và không thể kết luận trực tiếp về hiệu quả.
- **Quên native frame và JIT.** Symbol thiếu hoặc inlining có thể khiến call tree khác với cấu trúc source dễ thấy.
- **Tối ưu leaf mà bỏ qua caller.** Chi phí có thể do gọi leaf quá nhiều lần, không phải do một lần thực thi đắt.

## 11. Checklist chẩn đoán

Trước khi đưa ra kết luận từ CPU profile, kiểm tra:

- [ ] Đã xác định đây là CPU, wall-clock, off-CPU, allocation hay lock profile.
- [ ] Đã ghi workload, thời lượng, warm-up, throughput và concurrency.
- [ ] Đã xác định process/container CPU quota và throttling.
- [ ] Đã biết profile bao gồm những nhóm thread nào.
- [ ] Đã phân biệt self time với total time và hiểu mẫu số phần trăm.
- [ ] Đã lần hot method về caller/hot path cụ thể.
- [ ] Đã đọc trục ngang/dọc và legend của flame graph đúng cách.
- [ ] Đã kiểm tra GC/JIT/native frame nếu chúng xuất hiện đáng kể.
- [ ] Đã đối chiếu với trace, latency, allocation và dependency metrics.
- [ ] Đã chuyển quan sát thành giả thuyết có thể kiểm chứng.
- [ ] Đã so sánh profile trước/sau dưới cùng điều kiện và xác nhận kết quả nghiệp vụ.

Call tree giúp hiểu quan hệ caller/callee và tách self time khỏi total time. Hot path cho biết nhánh gọi nào đang đóng góp nhiều CPU; flame graph giúp nhận diện nhanh các nhánh rộng trong tập stack. Để biến profile thành quyết định tối ưu, hãy lọc đúng thread và workload, kiểm tra mẫu số, lần từ nhánh nóng về code và xác nhận bằng phép đo trước/sau. Luôn đối chiếu CPU profile với latency, GC, allocation, I/O và CPU quota để tránh nhầm thời gian chờ với thời gian tính toán.
