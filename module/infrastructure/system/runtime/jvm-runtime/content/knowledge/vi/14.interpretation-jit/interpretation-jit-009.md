# So sánh chạy thông dịch, JIT và biên dịch trước khi chạy

## Mục tiêu bài học

Sau bài này, bạn có thể:

- Mô tả cách JVM thông dịch bytecode và cách JIT chuyển các đoạn code nóng thành mã máy.
- Giải thích vì sao HotSpot thường kết hợp interpreter với nhiều tầng biên dịch thay vì chọn một chế độ duy nhất.
- Hiểu profiling, warm-up, OSR, speculative optimization và deoptimization trong quá trình JIT.
- Phân biệt biên dịch mã nguồn Java sang bytecode với biên dịch ahead-of-time (AOT) sang mã máy.
- Giải thích mô hình AOT của GraalVM Native Image và các giới hạn do phân tích reachability.
- So sánh interpreter, JIT và AOT theo thời gian khởi động, throughput, latency, bộ nhớ và tính linh hoạt.
- Thiết kế phép đo công bằng cho cold start, warm-up và steady-state performance.
- Dùng JFR, compilation log và benchmark để giải thích lựa chọn runtime phù hợp.

## 1. Từ mã nguồn Java đến lệnh CPU

CPU thực thi instruction của kiến trúc máy cụ thể. Mã nguồn Java không được CPU thực thi trực tiếp. Trong quy trình Java phổ biến, `javac` chuyển mã nguồn thành bytecode trong file `.class`; JVM hoặc một công cụ runtime sau đó thực thi bytecode theo cách phù hợp.

Có ba cách thực thi cần phân biệt:

- **Thông dịch (interpretation):** interpreter đọc bytecode và thực hiện ngữ nghĩa của từng instruction bằng mã runtime của JVM.
- **Biên dịch đúng lúc (Just-In-Time compilation, JIT):** JVM chọn những method hoặc đoạn code thường được chạy, biên dịch chúng thành mã máy trong lúc ứng dụng đang chạy, rồi thực thi mã máy đó.
- **Biên dịch trước khi chạy (Ahead-Of-Time compilation, AOT):** công cụ biên dịch code trước khi ứng dụng bắt đầu chạy, thường tạo mã máy hoặc executable dành cho nền tảng mục tiêu.

Trong HotSpot JVM thông thường, ứng dụng bắt đầu bằng bytecode; interpreter xử lý code chưa được biên dịch, còn JIT dần biên dịch các phần nóng. Với AOT như GraalVM Native Image, công cụ build phân tích ứng dụng và tạo executable native trước khi triển khai.

```mermaid
flowchart TD
    A[Java source] --> B[javac]
    B --> C[Bytecode .class]
    C --> D[HotSpot JVM]
    D --> E[Interpreter]
    E --> F[Runtime profiling]
    F --> G{Code du nong?}
    G -->|Chua| E
    G -->|Roi| H[JIT compiler]
    H --> I[Native machine code]
    I --> J[CPU thuc thi]
    C --> K[AOT build tool]
    K --> L[Native executable]
    L --> M[Runtime native image]
    M --> J
```

Sơ đồ mô tả hai đường triển khai phổ biến. AOT không nhất thiết loại bỏ mọi hoạt động runtime như class initialization, cấp phát object, GC, lập lịch thread hoặc khởi tạo cache. Nó chuyển một phần hoặc phần lớn công việc biên dịch sang giai đoạn build.

## 2. Biên dịch Java sang bytecode không phải AOT native compilation

Một nhầm lẫn phổ biến là xem `javac` như trình biên dịch AOT. `javac` chủ yếu chuyển source code thành bytecode JVM, không tạo trực tiếp instruction dành cho CPU cụ thể.

Ví dụ:

```bash
javac -d out src/com/acme/Main.java
```

Lệnh này tạo class file trong thư mục `out`. Sau đó:

```bash
java -cp out com.acme.Main
```

JVM nạp và thực thi bytecode. Tùy runtime, code có thể được thông dịch, được JIT biên dịch hoặc kết hợp cả hai.

Một số công cụ khác cũng thường bị nhầm với AOT:

| Công cụ/cơ chế | Tác dụng chính | Có tạo mã máy native cho toàn ứng dụng không? |
|---|---|---|
| `javac` | Source Java thành bytecode `.class` | Không |
| Interpreter HotSpot | Thực thi bytecode trong JVM | Không biên dịch method thành mã máy native riêng |
| JIT compiler | Biên dịch code nóng khi ứng dụng chạy | Có, theo nhu cầu runtime |
| GraalVM Native Image | Build ứng dụng Java thành native executable | Có |
| `jlink` | Tạo runtime image tùy chỉnh gồm các module cần thiết | Không; không phải trình biên dịch Java thành native code |
| CDS/AppCDS | Chia sẻ hoặc cache metadata/class data để hỗ trợ startup và footprint | Không phải AOT compilation của toàn bộ method |

Bytecode vẫn là một định dạng trung gian quan trọng. Nó giúp Java giữ khả năng chạy trên nhiều nền tảng có JVM tương thích, trong khi JIT hoặc AOT có thể chuyển bytecode sang dạng phù hợp với nền tảng đích.

## 3. Chạy thông dịch: interpreter làm gì?

Interpreter thực hiện bytecode bằng một vòng điều khiển runtime. Về khái niệm, nó đọc instruction tại vị trí hiện tại, xác định thao tác cần làm, thực hiện thao tác đó trên frame/operand stack và chuyển đến instruction tiếp theo.

Ví dụ bytecode có thể gồm các thao tác:

- Đọc local variable.
- Đẩy constant lên operand stack.
- Thực hiện phép cộng hoặc so sánh.
- Gọi method khác.
- Truy cập field hoặc array.
- Nhảy có điều kiện hoặc trả về method.

Interpreter không cần chờ một method được biên dịch thành mã máy trước khi chạy. Vì vậy, code có thể bắt đầu thực thi ngay sau khi class được nạp, verify và liên kết đủ để sử dụng.

### 3.1. Ưu điểm của thông dịch

- **Khởi động nhanh cho code ít chạy:** không phải trả chi phí biên dịch native code cho mọi method trước khi dùng.
- **Tính linh hoạt:** bytecode có thể được thực thi mà không cần tạo executable riêng cho từng kiến trúc CPU.
- **Thu thập profile:** runtime có thể quan sát số lần gọi method, vòng lặp và kiểu dữ liệu xuất hiện.
- **Hữu ích cho code lạnh:** method chỉ được gọi một vài lần thường không đáng để JIT biên dịch.

### 3.2. Chi phí của thông dịch

Interpreter phải xử lý bytecode trong quá trình chạy. Một instruction bytecode có thể cần nhiều bước xử lý nội bộ, kiểm tra kiểu, truy cập runtime metadata hoặc dispatch đến handler tương ứng. Với workload lặp lại nhiều, chi phí này thường cao hơn việc chạy native code đã được tối ưu cho CPU.

Interpreter cũng có thể cần thực hiện các kiểm tra runtime thường xuyên hơn so với mã máy đã được tối ưu. Tuy nhiên, không thể kết luận mọi method thông dịch đều chậm theo cùng một tỷ lệ; kết quả phụ thuộc workload, JVM và code path.

### 3.3. Interpreter vẫn hữu ích sau khi JIT đã hoạt động

Ngay cả khi một ứng dụng chạy lâu và có nhiều method được biên dịch, interpreter vẫn có thể xử lý:

- Method hiếm khi được gọi.
- Code mới xuất hiện sau khi ứng dụng đã chạy lâu.
- Code được deoptimize và cần tiếp tục từ trạng thái interpreter.
- Những đoạn code không đạt ngưỡng biên dịch hoặc không phù hợp để biên dịch.

Do đó, JIT không có nghĩa toàn bộ bytecode của ứng dụng đều được chuyển thành mã máy.

## 4. JIT: biên dịch code nóng trong lúc chạy

JIT compiler quan sát hành vi runtime và chọn code đáng đầu tư biên dịch. Thay vì biên dịch tất cả method trước khi chạy, JVM thường tập trung vào method được gọi thường xuyên hoặc vòng lặp chạy nhiều lần.

Một quy trình khái quát:

1. JVM nạp class và bắt đầu thực thi bytecode bằng interpreter hoặc code đã biên dịch sẵn nếu có.
2. Runtime cập nhật invocation counter, loop/back-edge counter và profile về kiểu dữ liệu hoặc nhánh thực thi.
3. Khi code đạt điều kiện biên dịch, JVM đưa yêu cầu vào compiler queue.
4. JIT compiler phân tích bytecode và profile, sau đó tạo mã máy.
5. JVM chuyển các lần gọi hoặc vòng lặp phù hợp sang mã máy đã biên dịch.
6. Nếu giả định tối ưu không còn đúng, JVM có thể deoptimize và quay lại interpreter hoặc mức code khác.

Việc chọn ngưỡng biên dịch không phải một hằng số đơn giản. HotSpot điều chỉnh quyết định theo mức profiling, số lần gọi, vòng lặp, trạng thái compiler queue và chính sách runtime.

### 4.1. Code nóng (hot code)

Một method được gọi nhiều lần có thể trở thành hot method. Một vòng lặp bên trong method cũng có thể trở nên nóng dù method chỉ được gọi một số ít lần. Runtime theo dõi cả lời gọi method và các nhánh quay lại vòng lặp.

Ví dụ:

```java
static long checksum(int[] values) {
    long sum = 0;
    for (int value : values) {
        sum += value;
    }
    return sum;
}
```

Nếu method này được gọi liên tục trên các array lớn, vòng lặp có thể trở thành điểm nóng. JIT có cơ hội tối ưu truy cập array, kiểm tra biên, phép cộng và đường điều khiển dựa trên thông tin runtime.

### 4.2. Profiling trong quá trình thực thi

Runtime profile có thể ghi nhận:

- Method nào thường được gọi.
- Kiểu thực tế của receiver tại một call site.
- Nhánh nào thường được chọn.
- Vòng lặp có chạy nhiều lần không.
- Một số đặc điểm của dữ liệu và đường thực thi.

Thông tin này giúp JIT tối ưu theo workload thực tế. Ví dụ, nếu một call site gần như luôn nhận receiver thuộc một class, JIT có thể devirtualize lời gọi và inline method tương ứng, kèm guard để kiểm tra giả định.

Profile phản ánh những gì JVM đã quan sát. Nếu workload production thay đổi đáng kể so với giai đoạn warm-up hoặc profile training, giả định tối ưu có thể không còn phù hợp.

## 5. Tiered compilation trong HotSpot

HotSpot thường kết hợp interpreter với nhiều tầng biên dịch. Cấu hình tiered compilation phân bổ công việc giữa compiler tối ưu nhanh và compiler tối ưu sâu hơn.

Mô hình cấp độ thường được mô tả như sau:

| Level | Cách thực thi | Vai trò khái quát |
|---:|---|---|
| 0 | Interpreter | Bắt đầu thực thi bytecode và thu thập một phần profile |
| 1 | C1, ít hoặc không profiling | Biên dịch nhanh để giảm chi phí interpreter |
| 2 | C1 với profiling giới hạn | Thu thập profile với chi phí vừa phải |
| 3 | C1 với profiling đầy đủ hơn | Cung cấp profile cho quyết định tối ưu tiếp theo |
| 4 | C2 optimizing compiler | Tối ưu sâu hơn cho code nóng và ổn định |

Đây là mô hình thường gặp trong HotSpot tiered compilation; trạng thái cụ thể và quyết định chuyển tầng phụ thuộc JDK, flags và chính sách compiler.

### 5.1. C1 và C2

- **C1 (client compiler):** ưu tiên biên dịch nhanh, có thể tạo mã máy tốt hơn interpreter với chi phí compile thấp. Nó cũng có các mức profiling khác nhau trong tiered mode.
- **C2 (server optimizing compiler):** dành nhiều công sức hơn cho tối ưu hóa code nóng, tận dụng profile runtime và thực hiện các phép biến đổi sâu hơn.

Mục tiêu của tiered compilation là cân bằng thời gian khởi động, chi phí biên dịch và hiệu năng steady-state. Code có thể được biên dịch ở tầng thấp trước để cải thiện hiệu năng sớm, rồi được biên dịch lại ở tầng tối ưu hơn khi profile đủ tin cậy.

### 5.2. Compiler thread và compilation queue

JIT thường có các compiler thread làm việc song song với application thread. Khi một method đủ nóng, JVM có thể đưa yêu cầu biên dịch vào queue. Compiler thread phân tích method và tạo mã máy; application thread tiếp tục thực thi code hiện tại trong lúc biên dịch nếu có thể.

Nếu compilation queue quá tải hoặc compiler cần nhiều CPU, quá trình JIT có thể ảnh hưởng đến startup, throughput hoặc tail latency. JIT cũng tiêu thụ bộ nhớ cho compiler data structure và code cache.

### 5.3. Code cache

Mã máy được JIT biên dịch được lưu trong code cache của JVM. Code cache có giới hạn và được quản lý theo chính sách của runtime. Nếu code cache đầy hoặc gần đầy, JVM có thể giảm hoặc ngừng biên dịch thêm một số method, khiến hiệu năng giảm so với kỳ vọng.

Khi nghi ngờ code cache pressure, cần xem compilation log, JFR/compiler information và các thông tin code cache do JVM cung cấp. Không nên tăng code cache chỉ vì thấy một lần compile chậm; hãy xác định code cache thực sự đầy hoặc có dấu hiệu liên quan.

## 6. Các tối ưu hóa thường gặp của JIT

JIT có thể tối ưu dựa trên bytecode, type information, profile và các giả định có guard.

### 6.1. Method inlining

Inlining thay lời gọi method bằng phần thân method được gọi tại call site. Nó có thể loại bỏ overhead call/return và mở ra cơ hội tối ưu liên thủ tục.

```java
static int twice(int value) {
    return value * 2;
}

static int calculate(int value) {
    return twice(value) + 1;
}
```

Nếu `twice()` đủ nhỏ và phù hợp, JIT có thể inline nó vào `calculate()`. Sau đó phép tính có thể được đơn giản hóa thành biểu thức tương đương.

Không phải mọi method đều được inline. Kích thước, tần suất gọi, độ phức tạp, profile và ngân sách compiler đều ảnh hưởng quyết định.

### 6.2. Devirtualization và speculative optimization

Lời gọi virtual hoặc interface thường cần xác định implementation dựa trên class thực tế của receiver. Nếu profile cho thấy một call site thường chỉ nhận một class, JIT có thể tạo đường gọi trực tiếp với guard kiểm tra receiver.

Nếu guard thất bại vì một class khác xuất hiện, JVM có thể chuyển sang đường tổng quát hoặc deoptimize code đã biên dịch. Đây là tối ưu hóa suy đoán (speculative optimization): runtime tối ưu theo điều thường xảy ra nhưng vẫn giữ đường xử lý đúng cho trường hợp khác.

### 6.3. Escape analysis và scalar replacement

JIT phân tích object có thoát khỏi phạm vi sử dụng hay không. Nếu object không cần tồn tại như object heap có thể quan sát, compiler có thể thay các field bằng giá trị riêng lẻ và loại bỏ allocation.

```java
record Pair(int left, int right) {}

static int sum(int a, int b) {
    Pair pair = new Pair(a, b);
    return pair.left() + pair.right();
}
```

Trong trường hợp phù hợp, JIT có thể scalar-replace `Pair`. Điều này phụ thuộc compiler, profile và khả năng phân tích; không nên giả định mọi object local đều được loại bỏ.

### 6.4. Loại bỏ khóa và tối ưu vòng lặp

Nếu JIT chứng minh một monitor không cần thiết trong ngữ cảnh cụ thể, nó có thể loại bỏ hoặc tối ưu locking. JIT cũng có thể thực hiện loop unrolling, range-check elimination, constant folding, common subexpression elimination và các biến đổi khác.

Các tối ưu hóa này phải bảo toàn ngữ nghĩa quan sát được của Java, bao gồm Java Memory Model và exception semantics.

## 7. OSR: chuyển một vòng lặp đang chạy sang mã đã biên dịch

On-Stack Replacement (OSR) cho phép JVM chuyển một frame đang thực thi, thường là một vòng lặp nóng trong interpreter, sang phiên bản code đã biên dịch mà không phải chờ method được gọi lại từ đầu.

Ví dụ, một method có vòng lặp rất dài có thể bắt đầu trong interpreter. Khi back-edge counter cho thấy vòng lặp đủ nóng, JVM có thể yêu cầu biên dịch OSR. Khi code native sẵn sàng, runtime chuyển trạng thái thực thi hiện tại sang phiên bản OSR tại vị trí tương ứng trong vòng lặp.

OSR quan trọng với workload có method gọi một lần nhưng vòng lặp chạy hàng triệu lần. Chỉ theo dõi invocation count của method sẽ bỏ sót dạng nóng này.

OSR không có nghĩa mọi vòng lặp lập tức được biên dịch; nó vẫn phụ thuộc profiling, ngưỡng và compiler policy.

## 8. Deoptimization: khi mã tối ưu không còn phù hợp

JIT có thể dựa vào giả định như:

- Một call site chủ yếu nhận một class.
- Một nhánh thường không xảy ra.
- Một class hierarchy chưa có subclass mới làm thay đổi dispatch.
- Một object không thoát khỏi method.

Nếu giả định không còn đúng, JVM phải duy trì tính đúng đắn. Nó có thể deoptimize code đã biên dịch, khôi phục trạng thái phù hợp cho interpreter hoặc tầng code khác rồi tiếp tục thực thi.

Quá trình này có thể bao gồm:

1. Phát hiện guard hoặc assumption không còn đúng.
2. Dừng tại điểm an toàn phù hợp và xác định trạng thái frame.
3. Khôi phục local variables, operand stack và trạng thái logic cần thiết.
4. Chuyển tiếp sang interpreter hoặc code phiên bản khác.
5. Có thể thu thập profile mới và biên dịch lại với giả định phù hợp hơn.

Deoptimization là cơ chế bảo đảm speculative optimization không làm sai kết quả. Một số deoptimization là hành vi bình thường của adaptive runtime; chỉ khi xảy ra nhiều và ảnh hưởng hiệu năng mới cần điều tra sâu.

## 9. Warm-up và hiệu năng theo thời gian

Ứng dụng JVM có thể có hiệu năng khác nhau giữa cold start, warm-up và steady state.

| Giai đoạn | Đặc điểm thường gặp | Chỉ số cần quan sát |
|---|---|---|
| Cold start | JVM khởi động, nạp class, initialize, interpreter xử lý code ban đầu | Time-to-first-request, startup time, RSS |
| Warm-up | Profile tích lũy, method được biên dịch qua các tầng, cache ứng dụng được làm nóng | Compilation activity, latency theo thời gian, CPU |
| Steady state | Workload ổn định, nhiều hot method đã được tối ưu | Throughput, p95/p99, allocation, GC, CPU |
| Sau thay đổi workload | Profile cũ có thể không còn đại diện; code có thể deoptimize hoặc biên dịch lại | Compilation/deoptimization, latency, CPU |

### 9.1. Warm-up không chỉ là JIT

Độ trễ ban đầu còn có thể đến từ:

- Class loading và class initialization.
- DNS, kết nối database hoặc HTTP client.
- Tạo thread pool và cache nội bộ.
- Đọc configuration, resource hoặc schema.
- JIT compilation và code cache initialization.
- GC và cấp phát object trong giai đoạn startup.

Vì vậy, một ứng dụng khởi động chậm không mặc nhiên là do JIT. Hãy đo các thành phần riêng.

### 9.2. Warm-up benchmark cần đúng workload

Nếu benchmark warm-up bằng dữ liệu khác production, profile có thể hướng JIT tối ưu sai đường thực thi so với workload thật. Hãy giữ kích thước input, phân bố kiểu runtime, tỷ lệ nhánh, cache hit/miss và concurrency gần với tình huống cần đánh giá.

Đối với ứng dụng server, nên phân biệt latency request đầu tiên, request trong giai đoạn warm-up và request sau khi hệ thống ổn định. Một con số trung bình toàn thời gian có thể che khuất tail latency ban đầu.

## 10. AOT: biên dịch trước khi ứng dụng chạy

AOT chuyển code sang mã máy trong giai đoạn build. Khi ứng dụng được khởi chạy, runtime không cần JIT biên dịch toàn bộ method theo cách HotSpot thường làm.

Một ví dụ phổ biến trong hệ sinh thái Java là GraalVM Native Image. Công cụ phân tích ứng dụng và dependency, xác định phần code có thể truy cập từ entry point, rồi tạo executable native cho nền tảng mục tiêu.

### 10.1. Quy trình khái quát của Native Image

1. Build tool thu thập class file và dependency.
2. Native Image thực hiện phân tích reachability để xác định class, method, field và resource có thể cần.
3. Công cụ thực hiện các bước tối ưu và biên dịch thành mã máy cho OS/architecture mục tiêu.
4. Executable được đóng gói cùng runtime components cần thiết.
5. Khi chạy, tiến trình khởi tạo runtime native image và thực thi mã đã được biên dịch.

Đây là mô hình khác với HotSpot JIT. Native Image không cần chờ một method nóng trong ứng dụng để biên dịch method đó ở runtime như tiered JIT thông thường.

### 10.2. Build một native executable

Với dự án đã được cấu hình và có công cụ `native-image`:

```bash
native-image -cp out com.acme.Main app
```

Lệnh minh họa tạo executable tên `app` từ classpath `out` và main class `com.acme.Main`. Cú pháp, tùy chọn build và yêu cầu dependency thay đổi theo phiên bản GraalVM và cấu trúc dự án.

Chạy executable trên hệ điều hành tương ứng:

```bash
./app
```

Native executable thường phụ thuộc OS, CPU architecture, ABI và thư viện native của nền tảng build. Không thể mặc định lấy binary Linux x64 chạy trực tiếp trên Windows hoặc ARM.

### 10.3. Closed-world assumption và reachability

Native Image thường dựa trên giả định closed-world: công cụ cần biết phần lớn code có thể được sử dụng trong ứng dụng khi build. Nó phân tích các entry point và đường tham chiếu để quyết định phần nào cần đưa vào image.

Điều này có thể tạo khó khăn với các tính năng động như:

- Reflection dựa trên tên class/method được tạo từ input runtime.
- Dynamic class loading.
- Proxy hoặc bytecode generation.
- Resource được truy cập bằng tên động.
- JNI hoặc service loading không thể suy ra đầy đủ từ call graph tĩnh.

Các tính năng này vẫn có thể được hỗ trợ khi cung cấp reachability metadata hoặc cấu hình phù hợp cho phiên bản Native Image đang dùng. Nếu thiếu metadata, một class hoặc resource có thể bị loại khỏi image dù code runtime dự định truy cập nó.

Vì vậy, việc chuyển ứng dụng từ JVM mode sang Native Image cần kiểm tra reflection, resource, serialization, proxy, JNI và service provider. Không nên giả định mọi framework hoạt động giống hệt khi chuyển sang executable native.

### 10.4. Khởi tạo class ở build time và runtime

Native Image có thể thực hiện một số class initialization trong giai đoạn build hoặc trì hoãn đến runtime tùy cấu hình và chính sách công cụ. Điều này ảnh hưởng đến static state, timestamp, random seed, environment variable, socket hoặc tài nguyên phụ thuộc môi trường.

Nếu initializer chạy ở build time, giá trị được tạo có thể được ghi vào image và mang theo sang môi trường triển khai. Những dữ liệu phụ thuộc môi trường như credential, host name, thời gian hiện tại hoặc kết nối hệ thống không nên vô tình bị cố định trong image.

Hãy xác định rõ class nào cần initialize ở build time và class nào phải initialize ở runtime theo tài liệu của Native Image. Test executable trong môi trường triển khai thực tế, không chỉ kiểm tra build thành công.

## 11. Profile-Guided Optimization cho AOT

JIT có lợi thế quan sát profile trong runtime thật. AOT truyền thống phải quyết định tối ưu trước khi biết đầy đủ workload production.

Profile-Guided Optimization (PGO) giúp thu hẹp khoảng cách này:

1. Tạo một bản build có khả năng thu thập profile.
2. Chạy ứng dụng với workload đại diện.
3. Lưu profile về đường thực thi, nhánh và tần suất sử dụng.
4. Dùng profile khi tạo bản build AOT tối ưu.

PGO giúp compiler biết phần code nào quan trọng trong workload đã quan sát. Nhưng nếu profile training khác production, kết quả có thể kém hơn kỳ vọng. PGO cũng không làm binary tự thích nghi với mọi thay đổi workload sau khi build.

## 12. So sánh interpreter, JIT và AOT

| Tiêu chí | Interpreter | JIT | AOT native image |
|---|---|---|---|
| Thời điểm xử lý bytecode | Trong runtime | Trong runtime, theo nhu cầu | Trước khi ứng dụng chạy |
| Mã máy native | Interpreter là mã máy của JVM thực thi bytecode; không tạo native code riêng cho từng method | Có, cho method/đoạn code được biên dịch | Có, tạo trước trong executable |
| Startup cho code ít chạy | Có thể nhanh vì không cần compile method | Có thể chịu chi phí profiling/compilation ban đầu | Thường có lợi thế startup, tùy ứng dụng và runtime initialization |
| Warm-up | Không cần warm-up để biên dịch method | Thường có warm-up do profile và JIT | Không có tiered JIT warm-up thông thường; cache và initialization vẫn có thể warm-up |
| Steady-state throughput | Thường thấp hơn code JIT tối ưu với workload nóng | Có thể rất cao nhờ profile runtime | Phụ thuộc compiler, PGO và workload; không mặc định luôn nhanh hơn hoặc chậm hơn |
| Thích nghi workload | Interpreter thực thi bytecode theo đường tổng quát | Có thể profile, biên dịch lại và deoptimize | Hạn chế hơn sau build; PGO cần build lại khi muốn cập nhật profile |
| Reflection/dynamic loading | Theo khả năng JVM và class loader | Theo khả năng JVM và class loader | Cần reachability metadata/cấu hình cho nhiều trường hợp động |
| Tài nguyên runtime | Dùng JVM runtime | Dùng JVM, compiler thread và code cache | Dùng native image runtime; không có HotSpot tiered JIT trong mô hình thông thường |
| Tính di động | Bytecode chạy trên JVM tương thích | Bytecode và JIT thích nghi nền tảng | Binary gắn với OS/architecture/ABI mục tiêu |
| Build cost | Chủ yếu compile source sang bytecode | JIT cost xuất hiện trong runtime | Build native có thể tốn CPU và thời gian hơn đáng kể |

Không có phương pháp tốt nhất trong mọi tình huống. Lựa chọn phụ thuộc yêu cầu cold start, steady-state throughput, tail latency, tính động của ứng dụng, footprint, môi trường triển khai và khả năng vận hành.

## 13. JIT và AOT có thể cùng xuất hiện trong một hệ sinh thái

Các thuật ngữ JIT và AOT mô tả thời điểm biên dịch, không nhất thiết là tên một sản phẩm duy nhất.

- HotSpot JVM thông thường dùng interpreter và JIT tiered compilation.
- Graal compiler có thể hoạt động như JIT compiler trong một JVM runtime phù hợp.
- GraalVM Native Image dùng công cụ AOT để tạo executable native.
- Một số runtime hoặc nền tảng có thể kết hợp code đã biên dịch trước với interpreter/JIT cho phần code khác.

Không nên nhầm Graal JIT compiler với GraalVM Native Image. Một cái là compiler hoạt động trong runtime JVM; cái còn lại là công cụ build native executable.

## 14. Đo và so sánh hiệu năng một cách công bằng

Một phép so sánh có ý nghĩa phải xác định rõ đang so sánh cold start, warm-up hay steady state. Không nên so một lần chạy JVM đã warm-up với lần chạy đầu của native executable rồi kết luận về toàn bộ hiệu năng.

### 14.1. Chỉ số nên thu thập

| Chỉ số | Ý nghĩa |
|---|---|
| Startup time | Thời gian từ lúc khởi chạy đến khi ứng dụng sẵn sàng |
| Time to first response | Thời gian đến response đầu tiên có ích |
| Warm-up duration | Thời gian để hiệu năng đạt vùng ổn định |
| Throughput | Số operation/request hoàn thành mỗi giây |
| p50/p95/p99 latency | Phân bố độ trễ, đặc biệt tail latency |
| CPU utilization | Chi phí CPU của ứng dụng và compilation/runtime |
| RSS/peak memory | Bộ nhớ resident của tiến trình theo thời gian |
| Heap/GC | Heap occupancy, allocation rate, GC frequency và pause |
| Binary/image size | Dung lượng artifact triển khai |
| Build time | Chi phí tạo artifact AOT |

### 14.2. Tách cold start khỏi steady state

Để đo startup:

1. Khởi chạy process mới cho mỗi lần đo.
2. Dùng cùng cách xác định readiness và cùng workload khởi động.
3. Ghi thời điểm process start, readiness và response đầu tiên.
4. Lặp nhiều lần, báo median và phân bố thay vì chỉ lấy lần tốt nhất.

Để đo steady state:

1. Chạy workload đủ lâu để JVM hoàn thành warm-up và ứng dụng đạt trạng thái ổn định.
2. Đo trong một cửa sổ riêng, không trộn startup vào số liệu steady state.
3. Giữ input, concurrency, dữ liệu, network và dependency giống nhau.
4. Lặp nhiều process/fork để tránh kết luận từ một lần chạy.

### 14.3. JMH cho microbenchmark JVM

JMH phù hợp để so sánh một method hoặc operation nhỏ trên JVM. Hãy dùng warm-up, measurement, fork và parameter đại diện; tránh benchmark tự viết chỉ bằng `System.nanoTime()`.

JMH benchmark trên JVM không tự động đại diện cho hiệu năng ứng dụng Native Image. Khi so sánh native executable, cần harness hoặc load test chạy process native với cùng dữ liệu và cùng cách đo. Nếu dùng JMH trong Native Image, phải kiểm tra cách build và cách harness hoạt động trong phiên bản toolchain đó.

### 14.4. Tránh những sai lệch thường gặp

- Không chạy JVM trong một lần đo có profiler nặng nhưng native image ở lần đo khác không có profiler.
- Không so sánh hai binary được build bằng compiler flags hoặc thư viện khác nhau mà không ghi nhận khác biệt.
- Không dùng workload quá nhỏ để kết luận throughput production.
- Không bỏ qua CPU và memory trong giai đoạn build nếu CI/build server là một ràng buộc.
- Không lấy một lần startup nhanh nhất làm kết quả đại diện.
- Không so sánh binary trên phần cứng hoặc OS khác nhau rồi quy toàn bộ khác biệt cho JIT/AOT.

## 15. Quan sát JIT trong HotSpot

### 15.1. Compilation log

HotSpot có thể in thông tin compilation bằng tùy chọn:

```bash
java -XX:+PrintCompilation -jar application.jar
```

Tùy JDK, unified logging cũng có thể cung cấp log compilation:

```bash
java -Xlog:jit+compilation=debug -jar application.jar
```

Các tag và mức log khả dụng phụ thuộc bản JVM; dùng `java -Xlog:help` để kiểm tra. Compilation log có thể cho biết method nào được biên dịch, level hoặc thông tin liên quan, nhưng output chi tiết thay đổi theo phiên bản.

Để xem thêm quyết định inline trong HotSpot, có thể dùng diagnostic option:

```bash
java -XX:+UnlockDiagnosticVMOptions -XX:+PrintInlining -XX:+PrintCompilation -jar application.jar
```

Các tùy chọn này hữu ích khi điều tra compiler nhưng có thể tạo lượng log lớn và ảnh hưởng phép đo. Không nên bật liên tục trong production nếu chưa đánh giá overhead.

### 15.2. Java Flight Recorder

JFR có thể ghi các sự kiện liên quan đến compilation, thread, CPU, allocation và GC. Ví dụ:

```bash
jcmd <pid> JFR.start name=jit-diagnosis settings=profile duration=60s filename=jit-diagnosis.jfr
```

Sau khi ghi, xem tổng quan:

```bash
jfr summary jit-diagnosis.jfr
```

Mở recording bằng Java Mission Control để xem hoạt động compiler, thời điểm compilation, thread và CPU quanh giai đoạn warm-up. Tên event và mức chi tiết phụ thuộc JDK, recording template và event configuration.

JFR hữu ích để liên hệ compilation với workload, nhưng không thay thế benchmark có kiểm soát. Recording cho biết JVM đã làm gì; benchmark cho biết hai phương án hoàn thành workload nhanh và tốn tài nguyên ra sao.

### 15.3. Kiểm tra compiler và code cache

Khi nghi ngờ JIT không theo kịp workload, hãy kiểm tra:

- Compilation queue có tăng hoặc compiler thread có bận kéo dài không?
- Code cache có đạt giới hạn không?
- Method nóng có được biên dịch ở tầng mong đợi không?
- Deoptimization hoặc recompilation có xảy ra dày đặc không?
- CPU có bị tiêu thụ đáng kể bởi compiler thread trong startup không?

Các lệnh `jcmd` hỗ trợ phụ thuộc JDK. Dùng `jcmd <pid> help` để xem lệnh mà JVM đang chạy cung cấp, sau đó chọn lệnh compiler/code cache phù hợp thay vì giả định mọi bản JDK có cùng tập lệnh.

## 16. Khi nào nên ưu tiên từng cách?

### 16.1. Khi interpreter có vai trò đáng kể

Interpreter là thành phần nền tảng để bắt đầu thực thi bytecode và xử lý code ít chạy. Nó cũng hữu ích cho runtime cần giữ khả năng thực thi linh hoạt và thu thập profile ban đầu.

Trong ứng dụng HotSpot, thường không cần chọn “interpreter only” cho production. Chế độ chỉ thông dịch phù hợp hơn với mục đích kiểm thử, nghiên cứu hoặc tình huống đặc biệt; nó thường không đại diện cấu hình hiệu năng mặc định.

### 16.2. Khi JIT phù hợp

JIT thường phù hợp với:

- Service chạy lâu, workload lặp lại và có hot path rõ.
- Ứng dụng cần thích nghi với dữ liệu và kiểu runtime thực tế.
- Hệ thống có reflection, dynamic class loading hoặc framework phụ thuộc mạnh vào JVM runtime.
- Workload throughput cao, nơi chi phí warm-up có thể được phân bổ trong vòng đời process.

Đổi lại, cần chấp nhận thời gian warm-up, compiler CPU, code cache và biến động hiệu năng khi profile thay đổi.

### 16.3. Khi AOT/Native Image phù hợp

AOT native image đáng cân nhắc khi:

- Startup và time-to-first-response là yêu cầu quan trọng.
- Ứng dụng chạy theo job ngắn, command-line tool, function hoặc service scale-to-zero.
- Dependency và đường code có thể phân tích/khai báo đầy đủ.
- Môi trường triển khai kiểm soát được OS, architecture và native dependencies.
- Có thể đầu tư build/test để xử lý reflection, resource và dynamic features.

Đổi lại, build có thể lâu và tốn tài nguyên; binary gắn với nền tảng; khả năng dynamic loading bị giới hạn bởi reachability; steady-state throughput và memory footprint cần được đo thay vì giả định.

### 16.4. Quyết định theo workload

| Bối cảnh | Hướng đánh giá ban đầu |
|---|---|
| Service chạy liên tục nhiều giờ/ngày | Đo HotSpot JIT steady state và tail latency |
| CLI chạy vài giây mỗi lần | Đo startup và cân nhắc native image |
| Function scale-to-zero, cần response đầu nhanh | So sánh time-to-first-response của JVM và AOT |
| Framework dùng reflection/dynamic proxy nhiều | Kiểm tra reachability metadata trước khi chọn Native Image |
| Workload thay đổi kiểu và dữ liệu liên tục | JIT có lợi thế profile runtime; vẫn cần benchmark |
| Ứng dụng cần binary nhỏ, dễ triển khai trong image tối giản | Đo native image size và runtime footprint thực tế |
| Build pipeline có giới hạn CPU/time nghiêm ngặt | Tính cả chi phí build AOT và cache artifact |

## 17. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| `javac` tạo native machine code | `javac` tạo bytecode JVM; AOT native là bước khác |
| JVM chỉ thông dịch hoặc chỉ JIT | HotSpot thường kết hợp interpreter và tiered JIT |
| JIT biên dịch mọi method | JIT ưu tiên code nóng; code lạnh có thể tiếp tục được thông dịch |
| JIT luôn nhanh hơn ngay từ request đầu | Profiling và compilation có chi phí; warm-up có thể làm latency ban đầu cao hơn |
| Một method nóng chỉ vì được gọi nhiều lần | Vòng lặp nóng cũng có thể kích hoạt OSR dù method ít được gọi |
| Deoptimization là lỗi JVM | Nó là cơ chế hợp lệ để duy trì đúng ngữ nghĩa khi giả định tối ưu thay đổi |
| AOT không có runtime initialization hoặc GC | Native image vẫn có runtime, object allocation, GC và khởi tạo cần thiết |
| AOT luôn nhanh hơn JIT | Kết quả phụ thuộc workload, PGO, compiler và mục tiêu đo |
| Native Image giống HotSpot nhưng bỏ interpreter | Native Image có runtime và mô hình build riêng, không phải HotSpot tiered JIT thông thường |
| `jlink` là AOT compiler | `jlink` tạo runtime image tùy chỉnh, không biên dịch toàn bộ Java code thành native code |
| CDS/AppCDS là JIT hoặc AOT | CDS cache/share class metadata, không thay thế compilation method |
| Startup nhanh đồng nghĩa throughput cao | Startup, warm-up, steady-state throughput và tail latency là các chỉ số khác nhau |

## 18. Tự kiểm tra sau bài học

1. `javac` tạo ra loại artifact nào và vì sao nó không phải AOT native compilation?
2. Interpreter thực hiện bytecode theo cách nào và vì sao nó hữu ích cho code lạnh?
3. JIT xác định code nóng dựa trên những loại thông tin runtime nào?
4. Tiered compilation cân bằng chi phí C1 và C2 như thế nào?
5. OSR giải quyết tình huống nào mà invocation counter đơn thuần có thể bỏ sót?
6. Vì sao JIT có thể deoptimize một method đã biên dịch?
7. Vì sao benchmark JVM cần warm-up và nhiều fork?
8. Native Image dùng reachability analysis để quyết định điều gì được đưa vào executable?
9. Vì sao reflection hoặc resource loading động có thể cần metadata khi build Native Image?
10. Phân biệt JIT, Graal JIT compiler và GraalVM Native Image.
11. Khi so sánh JVM với native executable, vì sao cần đo riêng cold start và steady state?
12. Một service chạy nhiều ngày có throughput cao nhưng startup chậm; bạn sẽ đo những chỉ số nào trước khi chọn JIT hay AOT?

## Ghi nhớ

Interpreter thực thi bytecode ngay mà không cần biên dịch từng method thành mã máy riêng. JIT quan sát workload, profile code nóng và biên dịch chúng trong runtime; HotSpot thường dùng tiered compilation, OSR và deoptimization để cân bằng startup với hiệu năng dài hạn. AOT chuyển code sang native executable trước khi chạy; GraalVM Native Image là một ví dụ và cần phân tích reachability cho các tính năng động. `javac` chỉ tạo bytecode, còn `jlink` và CDS không phải AOT native compiler. Hãy so sánh theo đúng mục tiêu: cold start, time-to-first-response, warm-up, throughput, p95/p99, CPU, memory, GC, binary size và build cost. Chỉ chọn phương án sau khi đo cùng workload và môi trường, đồng thời kiểm tra các ràng buộc reflection, dynamic loading và vận hành của ứng dụng.
