# Vai trò của interpreter trong khởi động và thu thập hồ sơ thực thi

Trong JVM, Java source thường được biên dịch thành bytecode trước khi chương trình chạy. Khi một method được gọi lần đầu, HotSpot có thể thực thi bytecode bằng **interpreter** trong lúc runtime tiếp tục quan sát hành vi của chương trình. Những method hoặc vòng lặp chạy thường xuyên có thể được đưa vào hàng đợi biên dịch JIT. Compiler dùng thông tin đã thu thập để tạo mã máy tối ưu hơn cho các đường chạy phổ biến.

Interpreter vì thế có hai vai trò quan trọng. Thứ nhất, nó giúp ứng dụng bắt đầu thực thi mà không phải chờ JIT biên dịch toàn bộ chương trình. Thứ hai, nó góp phần thu thập dữ liệu thực thi như tần suất gọi method, tần suất lặp, kiểu object đi qua call site và hành vi nhánh. Dữ liệu này là feedback cho JIT, giúp compiler quyết định nơi cần tối ưu và những giả định nào có thể dùng.

Trong HotSpot hiện đại, interpreter, các mức biên dịch C1 và compiler tối ưu C2 thường phối hợp qua **tiered compilation**. Code lạnh có thể tiếp tục chạy bằng interpreter; code nóng có thể được biên dịch từng mức; vòng lặp đang chạy lâu có thể được chuyển sang mã đã biên dịch bằng On-Stack Replacement (OSR). Khi giả định tối ưu không còn đúng, JVM có thể deoptimize và quay về interpreter hoặc một mức thực thi khác.

Bài học giải thích đường đi từ khởi động tới JIT, loại profile được thu thập, cách profile ảnh hưởng quyết định biên dịch, và cách quan sát bằng unified logging, JFR, jcmd cùng các thí nghiệm có kiểm soát.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt thực thi bytecode bằng interpreter với thực thi mã máy do JIT tạo ra.
2. Giải thích vì sao interpreter hữu ích trong giai đoạn startup và warm-up.
3. Mô tả invocation counter, backedge counter và method data profile ở mức khái quát.
4. Phân biệt runtime profiling phục vụ JIT với profiling phục vụ phân tích hiệu năng của lập trình viên.
5. Giải thích tiered compilation và các mức thực thi phổ biến của HotSpot.
6. Mô tả cách JIT dùng type profile, branch profile và call-site profile.
7. Giải thích hot method, hot loop và On-Stack Replacement.
8. Nhận biết deoptimization và tác động của speculative optimization.
9. Quan sát compilation, code cache và JFR events bằng công cụ JDK.
10. Thiết kế phép đo để phân biệt startup latency, warm-up và steady-state performance.

## 1. Interpreter thực thi bytecode như thế nào?

### 1.1. JVM không thông dịch trực tiếp Java source

Thông thường, luồng phát triển Java gồm:

~~~text
Java source (.java)
       |
       | javac
       v
Class file (.class)
       |
       | class loading / linking
       v
Bytecode và metadata trong JVM
       |
       +----------------------------+
       |                            |
       v                            v
Interpreter                    JIT compiler
thực thi bytecode              biên dịch method/loop
       |                            |
       v                            v
Kết quả chương trình            Mã máy native
                                    |
                                    v
                              CPU thực thi
~~~

Interpreter của JVM làm việc với bytecode trong class file đã được nạp và liên kết. Nó không đọc cú pháp Java source như một interpreter của ngôn ngữ scripting.

Bytecode là tập lệnh trừu tượng của JVM, ví dụ iload, iadd, invokevirtual, getfield, if_icmpge và areturn. Interpreter thực hiện ý nghĩa của từng bytecode bằng các routine runtime phù hợp với implementation.

### 1.2. Interpreter trong HotSpot

HotSpot có interpreter được triển khai bằng các routine nội bộ, thường được mô tả là template interpreter trên nhiều nền tảng. Mỗi bytecode có đường xử lý tương ứng để lấy toán hạng, cập nhật operand stack, thao tác local variables, truy cập field, gọi method hoặc chuyển điều khiển.

Ví dụ:

~~~java
static int sum(int a, int b) {
    return a + b;
}
~~~

Bytecode của method có thể có dạng khái quát:

~~~text
iload_0
iload_1
iadd
ireturn
~~~

Interpreter thực hiện lần lượt các thao tác đó theo mô hình máy ảo. CPU vẫn chạy mã máy của interpreter; điểm khác là interpreter điều phối việc thực hiện bytecode thay vì CPU chạy một phiên bản mã máy được JIT biên dịch riêng cho method sum.

### 1.3. Interpreter cần method frame

Khi method được gọi, JVM tạo hoặc thiết lập frame cho lần gọi đó. Frame chứa local variables, operand stack và dữ liệu cần cho việc trả về hoặc xử lý exception. Interpreter dùng frame để thực hiện bytecode.

~~~text
Thread Java
+-----------------------------------+
| Frame: caller                     |
| - local variables                 |
| - operand stack                   |
+-----------------------------------+
| Frame: callee                     |
| - local variables                 |
| - operand stack                   |
| - bytecode execution state        |
+-----------------------------------+
~~~

Mỗi thread có stack riêng. Interpreter cập nhật trạng thái frame khi chạy bytecode, gọi method khác hoặc trả về. Khi method kết thúc, frame của lần gọi đó được tháo khỏi stack theo quy tắc JVM.

JIT code cũng phải tuân thủ ngữ nghĩa frame và stack của JVM. Khi cần deoptimization, runtime có thể tái dựng trạng thái frame phù hợp để tiếp tục thực thi ở interpreter.

### 1.4. Interpreter và JIT cùng thực thi một chương trình

Interpreter và JIT không tạo ra hai ngữ nghĩa Java khác nhau. Cả hai phải giữ kết quả theo đặc tả ngôn ngữ và JVM.

Khác biệt chủ yếu nằm ở cách thực thi:

| Interpreter | JIT compiled code |
|---|---|
| Điều phối thực thi theo bytecode | CPU thực thi mã máy được tạo cho method hoặc loop |
| Có thể chạy code ngay khi method chưa được biên dịch | Cần thời gian và tài nguyên để biên dịch |
| Hữu ích với code lạnh hoặc mới bắt đầu chạy | Có thể tối ưu code nóng dựa trên profile |
| Có chi phí dispatch và kiểm tra runtime cho bytecode | Có thể giảm dispatch và áp dụng tối ưu liên method |
| Thu thập một số counter/profile phục vụ JIT | Có thể tiếp tục tạo profile hoặc dùng profile cho quyết định tối ưu tiếp theo |

Không nên hiểu JIT sẽ biên dịch mọi method. Những method ít được gọi có thể tiếp tục chạy bằng interpreter vì chi phí biên dịch không đáng so với lợi ích dự kiến.

## 2. Vì sao interpreter quan trọng trong startup?

### 2.1. Ứng dụng không cần chờ biên dịch toàn bộ

Một ứng dụng có thể có hàng nghìn class và hàng chục nghìn method, nhưng một request hoặc một luồng khởi động ban đầu chỉ gọi một phần nhỏ trong số đó.

Nếu JVM phải biên dịch mọi method trước khi thực thi, startup sẽ phải trả chi phí biên dịch cho cả code chưa chắc được dùng. Interpreter cho phép runtime bắt đầu chạy bytecode sớm và chỉ đầu tư JIT vào code có bằng chứng được sử dụng nhiều.

~~~mermaid
flowchart TD
    A["JVM khởi động"] --> B["Nạp và liên kết các class cần thiết"]
    B --> C["Ứng dụng bắt đầu gọi method"]
    C --> D["Interpreter thực thi bytecode"]
    D --> E["Thu thập counter và profile"]
    E --> F{"Code đủ nóng theo policy?"}
    F -->|Chưa| D
    F -->|Có| G["Đưa method/loop vào hàng đợi JIT"]
    G --> H["C1 hoặc C2 biên dịch"]
    H --> I["Các lần gọi tiếp theo dùng mã đã biên dịch"]
~~~

Sơ đồ mô tả đường đi phổ biến trong HotSpot có tiered compilation. Chi tiết thời điểm và mức biên dịch phụ thuộc runtime policy, loại method, compiler queue và trạng thái profile.

### 2.2. Startup latency và steady-state throughput là hai mục tiêu khác nhau

Interpreter giúp giảm thời gian chờ trước khi chương trình bắt đầu làm việc, nhưng thường không đạt throughput tối đa như code đã được tối ưu bằng JIT.

Một dịch vụ có thể có các giai đoạn:

1. **Startup:** JVM tạo runtime, nạp class, khởi tạo framework và thực thi các method ban đầu.
2. **Warm-up:** các đường code được dùng lặp lại, counter/profile tích lũy và JIT biên dịch code nóng.
3. **Steady state:** workload ổn định hơn; phần code nóng có thể đã chạy bằng mã máy tối ưu.
4. **Thay đổi workload:** kiểu dữ liệu hoặc đường code thay đổi, khiến profile cũ kém đại diện và JVM có thể biên dịch lại hoặc deoptimize.

Một benchmark chỉ đo sau warm-up có thể cho kết quả khác xa thời gian phản hồi của request đầu tiên. Ngược lại, benchmark chỉ đo startup có thể không phản ánh throughput sau khi JIT đã tối ưu.

### 2.3. Interpreter có thể chạy code lạnh trong suốt vòng đời ứng dụng

Không phải mọi method đều trở thành hot. Một method chỉ chạy một lần khi khởi động có thể không đáng để biên dịch. Một nhánh xử lý lỗi hiếm gặp có thể luôn ở interpreter. Một plugin chỉ được gọi một vài lần cũng có thể không đạt ngưỡng biên dịch.

Đây là lựa chọn kinh tế của runtime: JIT compilation tiêu tốn CPU, bộ nhớ code cache và thời gian compiler thread. Biên dịch code không có lợi ích đủ lớn có thể làm giảm hiệu năng tổng thể.

### 2.4. Startup nhanh không đồng nghĩa không có chi phí JIT

Trong tiered compilation, compiler thread có thể chạy nền song song với ứng dụng. Điều này giúp tránh chặn thread ứng dụng trong nhiều trường hợp, nhưng vẫn sử dụng CPU và tài nguyên bộ nhớ.

Nếu startup workload rất nặng, JIT compilation có thể cạnh tranh CPU với request hoặc initialization. Với môi trường serverless, command-line tool hoặc job chạy ngắn, chi phí warm-up và compilation có thể chiếm tỷ lệ lớn trong tổng thời gian.

Cần đo cả thời gian khởi động, thời gian đạt throughput mục tiêu và tài nguyên tiêu thụ trong giai đoạn warm-up.

## 3. Interpreter thu thập hồ sơ thực thi nào?

### 3.1. Counter và profile là feedback của runtime

HotSpot có thể duy trì bộ đếm ở cấp method và cấu trúc profile gắn với bytecode/call site. Các bộ đếm invocation/backedge và dữ liệu profile chi tiết có thể nằm ở những cấu trúc runtime khác nhau; chúng phối hợp để trả lời các câu hỏi:

Trong giai đoạn interpreter, runtime có thể cập nhật counter và profile khi các bytecode tương ứng được thực thi. Với tiered compilation, những mức C1 có instrumentation cũng tiếp tục thu thập hoặc làm phong phú profile. Vì vậy, dữ liệu feedback được tích lũy qua các giai đoạn thực thi; không nên quy mọi profile cho riêng interpreter.

- Method được gọi thường xuyên tới mức nào?
- Vòng lặp chạy bao nhiêu lần?
- Nhánh nào thường được chọn?
- Call site thường nhận object thuộc kiểu nào?
- Method call có thường xuyên nhận cùng một receiver type không?
- Code có đủ nóng để đầu tư biên dịch không?

Thông tin này được dùng bởi compiler policy và JIT optimizer. Cấu trúc nội bộ và cách cập nhật thay đổi theo phiên bản HotSpot.

### 3.2. Invocation counter

Invocation counter theo dõi số lần một method được gọi hoặc mức độ hoạt động liên quan tới invocation. Counter giúp runtime nhận diện method có tần suất sử dụng cao.

Ví dụ:

~~~java
static int normalize(int value) {
    return Math.max(0, value);
}

for (int i = 0; i < 1_000_000; i++) {
    normalize(i);
}
~~~

Method normalize được gọi lặp lại nhiều lần. Runtime có thể nhận diện nó là ứng viên biên dịch dựa trên invocation activity và policy hiện tại.

Không có một ngưỡng invocation cố định áp dụng cho mọi method, mọi JDK và mọi tier. Tiered policy có thể kết hợp nhiều counter, feedback và trạng thái queue.

### 3.3. Backedge counter

Một backedge là nhánh điều khiển quay về vị trí trước đó trong bytecode, thường xuất hiện ở vòng lặp.

~~~java
for (int i = 0; i < limit; i++) {
    process(i);
}
~~~

Sau mỗi vòng, luồng điều khiển quay về phần kiểm tra hoặc thân loop. Backedge counter giúp JVM nhận biết loop nóng ngay cả khi method chỉ được gọi một lần nhưng chứa vòng lặp chạy rất lâu.

Đây là lý do JIT có thể tối ưu một vòng lặp đang chạy trước khi method hoàn tất lần gọi đầu tiên, thông qua OSR.

### 3.4. MethodData và profile tại bytecode

HotSpot có cấu trúc profile nội bộ thường được gọi là MethodData (MDO). MDO lưu dữ liệu gắn với các bytecode hoặc call site, ví dụ:

- Tần suất nhánh taken/not-taken.
- Kiểu receiver tại virtual/interface call site.
- Một số trạng thái type check hoặc cast.
- Thông tin về call site và đường thực thi phổ biến.

Invocation counter và backedge counter là bộ đếm hoạt động của method; không nên đồng nhất chúng với toàn bộ nội dung MDO. Không phải mọi bytecode đều có cùng loại profile. Profile có thể chưa tồn tại, chưa đủ mẫu, bị giới hạn hoặc trở nên kém đại diện khi workload thay đổi.

### 3.5. Branch profile

Ví dụ:

~~~java
static int classify(int value) {
    if (value >= 0) {
        return value;
    }
    return -value;
}
~~~

Nếu phần lớn giá trị đầu vào không âm, runtime có thể ghi nhận nhánh value >= 0 thường được chọn.

JIT có thể tận dụng xác suất nhánh để sắp xếp mã máy, tối ưu đường phổ biến và đặt đường ít gặp ở vị trí ít ảnh hưởng hơn. Đây là tối ưu dựa trên profile; nó không thay đổi kết quả cho nhánh hiếm.

Nếu phân phối đầu vào thay đổi đáng kể sau khi biên dịch, giả định branch profile có thể không còn phù hợp. Runtime có thể điều chỉnh hoặc deoptimize trong những trường hợp cần thiết.

### 3.6. Type profile tại call site

Xét:

~~~java
interface Renderer {
    void render();
}

static void draw(Renderer renderer) {
    renderer.render();
}
~~~

Một call site có thể nhận nhiều implementation:

~~~java
draw(new SvgRenderer());
draw(new SvgRenderer());
draw(new SvgRenderer());
~~~

Nếu profile cho thấy call site thường nhận SvgRenderer, JIT có thể tối ưu dựa trên receiver type phổ biến. Với một call site nhận nhiều loại implementation, compiler cần giữ đường xử lý đúng cho các kiểu khác.

Type profile có thể hỗ trợ:

- Devirtualization: biến lời gọi virtual thành đường gọi có mục tiêu cụ thể khi giả định được bảo vệ.
- Inlining: đưa thân method được gọi vào caller nếu policy và điều kiện phù hợp.
- Type check optimization.
- Tối ưu nhánh và loại bỏ một số kiểm tra dư thừa.

Compiler vẫn phải bảo đảm đúng khi receiver type khác xuất hiện. Speculative optimization thường đi kèm guard hoặc uncommon trap để xử lý trường hợp giả định không còn đúng.

### 3.7. Profile không phải log đầy đủ mọi lần thực thi

JIT profile là dữ liệu nội bộ phục vụ tối ưu, không phải audit log. Nó không lưu toàn bộ input, mọi lần gọi hoặc mọi nhánh theo cách có thể tái dựng chính xác lịch sử nghiệp vụ.

Một số profile dùng counter tổng hợp hoặc thống kê theo bytecode. Sampling profiler như JFR có mục tiêu khác: lấy mẫu hoạt động CPU, allocation hoặc event để hỗ trợ người vận hành phân tích.

Cần phân biệt:

| Dữ liệu | Mục tiêu | Ví dụ |
|---|---|---|
| JIT runtime profile | Giúp JVM quyết định và tối ưu compilation | Invocation/backedge counters, type/branch profile |
| Sampling profiler | Giúp developer tìm nơi dùng CPU hoặc cấp phát | Execution samples, allocation samples trong JFR |
| Application log/trace | Ghi lại sự kiện nghiệp vụ và request | Request ID, latency, error, business event |

Không nên dùng profile nội bộ của JIT thay cho telemetry ứng dụng hoặc profiler.

## 4. Tiered compilation: interpreter, C1 và C2

### 4.1. Vì sao cần nhiều mức?

JIT compiler tối ưu mạnh thường cần thời gian và profile đủ tốt. Nhưng nếu chờ rất lâu mới có mã máy, ứng dụng phải chạy interpreter lâu hơn. Nếu biên dịch tối ưu ngay từ đầu, JVM có thể tiêu tốn nhiều CPU vào code chưa đủ nóng hoặc chưa có profile đại diện.

HotSpot dùng tiered compilation để cân bằng:

- Interpreter bắt đầu thực thi nhanh.
- C1 biên dịch nhanh hơn, có thể thêm instrumentation để thu profile.
- C2 dành cho code nóng, áp dụng tối ưu sâu hơn dựa trên profile.

~~~mermaid
flowchart TD
    A["Level 0: Interpreter"] --> B{"Hoạt động đủ nóng?"}
    B -->|Chưa| A
    B -->|Có| C["C1 compile"]
    C --> D{"Cần profile sâu hơn?"}
    D -->|Có| E["C1 có instrumentation/profile"]
    E --> F{"Code tiếp tục nóng?"}
    F -->|Chưa| E
    F -->|Có| G["C2 optimizing compile"]
    D -->|Không| G
    G --> H["Optimized machine code"]
~~~

Đây là hình dung đơn giản. Tiered policy thực tế có thể chuyển giữa các mức khác nhau, biên dịch lại method và dùng nhiều tiêu chí thay vì một ngưỡng tuyến tính duy nhất.

### 4.2. Các compilation level phổ biến của HotSpot

Trong HotSpot có tiered compilation, các mức thường được mô tả:

| Level | Tên thường dùng | Mục đích khái quát |
|---:|---|---|
| 0 | Interpreter | Thực thi bytecode |
| 1 | Simple C1 | Biên dịch nhanh, ít hoặc không thu profile đầy đủ |
| 2 | Limited-profile C1 | C1 có thu một phần profile |
| 3 | Full-profile C1 | C1 có instrumentation để thu profile phong phú hơn |
| 4 | C2 | Compiler tối ưu sâu dựa trên profile và policy |

Tên gọi và chi tiết có thể khác giữa các phiên bản hoặc build. Không phải mọi method đều đi qua đủ mọi level. Một method có thể chuyển từ interpreter lên C1 rồi C2, hoặc được biên dịch ở mức khác tùy chính sách.

### 4.3. C1: biên dịch nhanh và thu profile

C1 (Client Compiler) thường ưu tiên thời gian biên dịch và chất lượng mã máy hợp lý. Trong tiered compilation, một số mức C1 có thể thêm instrumentation để thu profile khi code chạy.

Điều này tạo dữ liệu cho C2 hoặc lần biên dịch tiếp theo. C1 giúp code nóng chạy nhanh hơn interpreter trong khi JVM vẫn tiếp tục quan sát hành vi.

### 4.4. C2: tối ưu dựa trên feedback

C2 (Server Compiler) thường áp dụng tối ưu sâu hơn cho code nóng. Các tối ưu có thể gồm:

- Method inlining.
- Devirtualization.
- Loop optimizations.
- Range check elimination.
- Escape analysis và scalar replacement.
- Dead code elimination.
- Constant folding và strength reduction.
- Tối ưu nhánh dựa trên profile.

Khả năng áp dụng từng tối ưu phụ thuộc code, profile, compiler flags và phiên bản. C2 không bảo đảm mọi method đều được inline hoặc mọi object đều được scalar-replace.

### 4.5. Tiered compilation không có một ngưỡng nóng duy nhất

Một method được biên dịch khi policy đánh giá rằng lợi ích dự kiến đủ lớn. Quyết định có thể dựa trên:

- Invocation counter.
- Backedge counter.
- Tier hiện tại của method.
- Profile đã thu thập.
- Compiler queue và tài nguyên compiler thread.
- Trạng thái method và loại compilation.
- Các policy nội bộ theo phiên bản.

Vì vậy, không nên dạy rằng "đủ 10.000 lần gọi thì mọi method đều được C2 biên dịch". Ngưỡng thực tế có thể khác theo tiered policy, JDK, runtime flags và workload.

## 5. Hot method, hot loop và On-Stack Replacement

### 5.1. Hot method

Hot method là method được thực thi đủ thường xuyên để runtime cân nhắc biên dịch. Method có thể nóng vì được gọi nhiều lần từ nhiều request hoặc từ một vòng lặp bên ngoài.

Ví dụ:

~~~java
for (Request request : requests) {
    validate(request);
    handle(request);
}
~~~

Nếu validate hoặc handle được gọi liên tục, chúng có thể trở thành ứng viên JIT.

### 5.2. Hot loop

Một method có thể chỉ được gọi một lần nhưng vòng lặp bên trong chạy hàng triệu vòng:

~~~java
static long calculate(int[] values) {
    long total = 0;

    for (int value : values) {
        total += transform(value);
    }

    return total;
}
~~~

Invocation counter của calculate có thể thấp, nhưng backedge counter của loop tăng nhanh. Runtime có thể quyết định biên dịch loop dựa trên hoạt động đó.

### 5.3. OSR là gì?

On-Stack Replacement (OSR) cho phép JVM chuyển một method đang chạy bằng interpreter sang phiên bản mã máy đã biên dịch tại một điểm an toàn trong vòng lặp, mà không cần chờ method kết thúc rồi mới gọi lại.

~~~text
Method bắt đầu
     |
     v
Interpreter chạy loop
     |
     v
Backedge counter tăng
     |
     v
Loop trở nên nóng
     |
     v
JIT biên dịch OSR version
     |
     v
Tại OSR entry point:
chuyển trạng thái đang chạy sang mã máy
     |
     v
Loop tiếp tục bằng compiled code
~~~

OSR đặc biệt hữu ích cho batch processing, xử lý dữ liệu lớn hoặc thuật toán có vòng lặp dài. Nếu không có OSR, một loop chạy rất lâu có thể phải tiếp tục ở interpreter cho tới khi method return trước khi mã biên dịch được sử dụng.

### 5.4. OSR version và normal entry không giống nhau

JIT có thể tạo một phiên bản OSR với entry point tương ứng vị trí trong loop. Nó không nhất thiết giống hoàn toàn phiên bản method được biên dịch cho lời gọi mới từ đầu method.

Một method có thể có normal-entry compiled code và OSR-compiled code. Log compilation thường hiển thị thông tin OSR hoặc BCI (bytecode index) để phân biệt.

### 5.5. Quan sát OSR

Có thể bật compilation log:

~~~bash
java -Xlog:jit+compilation=debug -jar app.jar
~~~

Log có thể hiển thị method được biên dịch, tier và thông tin OSR tùy phiên bản. Hãy kiểm tra tag bằng:

~~~bash
java -Xlog:help
~~~

Không nên dựa vào một chuỗi log cụ thể làm API ổn định; định dạng và mức chi tiết thay đổi theo build.

## 6. JIT sử dụng profile để tối ưu như thế nào?

### 6.1. Inlining dựa trên call-site profile

Inlining thay thế lời gọi method bằng thân method được gọi khi compiler đánh giá phù hợp. Việc này có thể giảm overhead call và mở ra cơ hội tối ưu xuyên method.

~~~java
static int square(int x) {
    return x * x;
}

static int calculate(int x) {
    return square(x) + 1;
}
~~~

Nếu square nhỏ và call site đủ nóng, compiler có thể inline square vào calculate. Khi đó compiler có thể tiếp tục đơn giản hóa biểu thức.

Inlining phụ thuộc kích thước method, tần suất call site, profile, mức độ phức tạp và compiler budget. Không phải mọi lời gọi method nhỏ đều được inline.

### 6.2. Devirtualization

Với virtual call, JVM thường phải xác định implementation dựa trên kiểu runtime của receiver. Nếu profile cho thấy một kiểu chiếm ưu thế, JIT có thể tạo guard kiểm tra receiver type rồi gọi trực tiếp implementation đã biết.

Nếu receiver type khác xuất hiện, guard có thể thất bại và runtime đi tới uncommon trap/deoptimization hoặc một đường xử lý tổng quát khác.

### 6.3. Branch optimization

Nếu profile cho thấy một nhánh thường xuyên được chọn, compiler có thể sắp xếp mã máy để đường phổ biến chạy hiệu quả hơn. Nhánh hiếm vẫn phải giữ đúng ngữ nghĩa.

Ví dụ, trong parser, phần lớn input hợp lệ. Compiler có thể tối ưu đường parse hợp lệ và để nhánh lỗi ở đường ít phổ biến hơn nếu profile cùng các điều kiện khác cho phép.

### 6.4. Escape analysis và scalar replacement

Profile không tự nó chứng minh object có escape hay không. Compiler phân tích luồng tham chiếu và phạm vi sử dụng để xác định object có thể được loại bỏ allocation hoặc thay thế bằng các scalar value hay không.

~~~java
final class Pair {
    final int x;
    final int y;

    Pair(int x, int y) {
        this.x = x;
        this.y = y;
    }
}

static int distanceLike(int x, int y) {
    Pair pair = new Pair(x, y);
    return pair.x * pair.x + pair.y * pair.y;
}
~~~

Nếu compiler chứng minh Pair không thoát khỏi phạm vi method và không cần identity quan sát được, nó có thể scalar-replace object trong một số trường hợp. Khi đó allocation heap có thể bị loại bỏ.

Đây là tối ưu phụ thuộc compiler và context; source code có new không bảo đảm luôn tạo một object heap vật lý sau JIT.

### 6.5. Profile có thể sai lệch so với workload mới

Giả sử trong warm-up, một call site chỉ nhận SvgRenderer. JIT tối ưu dựa trên type profile đó. Sau deploy, traffic bắt đầu dùng thêm PdfRenderer và HtmlRenderer.

Giả định cũ có thể không còn phù hợp. JVM có thể:

- Chạy đường guard thất bại.
- Deoptimize compiled code.
- Cập nhật profile.
- Biên dịch lại với profile mới hoặc chiến lược tổng quát hơn.

Điều này giải thích vì sao warm-up bằng dữ liệu không đại diện có thể tạo profile không tốt cho production.

## 7. Deoptimization và quay lại interpreter

### 7.1. Vì sao cần deoptimization?

JIT có thể tối ưu dựa trên giả định được profile hỗ trợ. Ví dụ:

- Call site gần như luôn nhận một receiver type.
- Một nhánh hầu như không xảy ra.
- Một class hierarchy được giả định ổn định theo cơ chế dependency.
- Một số điều kiện runtime có thể được kiểm tra bằng guard.

Khi giả định không còn đúng hoặc runtime phát hiện uncommon path, compiled code có thể không còn là đường thực thi phù hợp.

Deoptimization cho phép JVM rời compiled code và tái dựng trạng thái thực thi theo dạng interpreter hoặc một mức phù hợp khác.

### 7.2. Uncommon trap

Uncommon trap là cơ chế compiler/runtime dùng để chuyển các trường hợp ít gặp ra khỏi đường tối ưu chính. Khi trap xảy ra, JVM có thể deoptimize frame và tiếp tục xử lý bằng interpreter hoặc biên dịch lại sau khi có thêm profile.

Ví dụ, method được tối ưu cho một kiểu receiver phổ biến nhưng nhận kiểu mới. Guard thất bại có thể kích hoạt đường uncommon trap.

Không phải mọi guard failure đều gây deoptimization toàn bộ ứng dụng. Phạm vi và cách xử lý phụ thuộc vị trí, compiler và trạng thái code.

### 7.3. Deoptimization không có nghĩa JVM lỗi

Deoptimization là cơ chế bình thường của adaptive optimization. JVM ưu tiên code nhanh khi giả định đúng và giữ khả năng quay về đường tổng quát khi cần.

Một số lần deoptimization có thể là bình thường. Nếu deoptimization xảy ra liên tục tại một method nóng, có thể profile không ổn định hoặc workload thay đổi thường xuyên. Cần quan sát log/JFR và đo ảnh hưởng thay vì coi mọi deoptimization là lỗi.

### 7.4. Sau deoptimization, method có thể được biên dịch lại

Khi runtime thu thập thêm profile hoặc điều kiện thay đổi, method có thể trở thành ứng viên compilation lần nữa. JIT là hệ thống thích nghi trong suốt vòng đời tiến trình, không phải bước biên dịch một lần rồi bất biến.

## 8. Interpreter, warm-up và benchmark

### 8.1. Vì sao benchmark Java dễ sai?

Nếu benchmark bắt đầu đo ngay sau khi JVM khởi động, nhiều method có thể vẫn ở interpreter hoặc C1. Kết quả có thể phản ánh startup/warm-up thay vì steady-state.

Nếu benchmark chạy quá lâu, workload có thể tạo profile khác với môi trường production. Nếu benchmark chỉ dùng một kiểu dữ liệu, JIT có thể tối ưu rất mạnh cho kiểu đó.

### 8.2. Warm-up cần giống workload thật

Một warm-up tốt nên đại diện cho:

- Loại input thực tế.
- Phân phối kiểu object.
- Tỷ lệ nhánh.
- Call path và concurrency.
- Kích thước dữ liệu.
- Các tính năng được dùng trong production.

Warm-up chỉ gọi một method với một input cố định có thể tạo profile quá hẹp.

### 8.3. Dùng JMH cho microbenchmark

Đối với microbenchmark Java, nên dùng Java Microbenchmark Harness (JMH) thay vì tự viết vòng lặp đo thời gian bằng System.nanoTime().

Ví dụ skeleton:

~~~java
import org.openjdk.jmh.annotations.*;

@State(Scope.Thread)
public class SumBenchmark {
    private int[] values;

    @Setup
    public void setup() {
        values = new int[1024];
        for (int i = 0; i < values.length; i++) {
            values[i] = i;
        }
    }

    @Benchmark
    public long sum() {
        long total = 0;
        for (int value : values) {
            total += value;
        }
        return total;
    }
}
~~~

JMH quản lý fork, warm-up iteration, measurement iteration và các chi tiết benchmark để giảm một số sai lệch thường gặp.

Không nên đặt kết quả của một microbenchmark thành kết luận về toàn bộ ứng dụng. Cần benchmark tích hợp hoặc production-like workload nếu câu hỏi liên quan startup, tail latency, GC hoặc contention.

### 8.4. Tách riêng các đại lượng cần đo

| Đại lượng | Cách hiểu | Cách quan sát |
|---|---|---|
| Startup time | Từ lúc launch tới khi ứng dụng sẵn sàng | Startup timestamp, readiness signal |
| First-request latency | Độ trễ của request đầu tiên | Application trace/metrics |
| Warm-up duration | Thời gian để đạt hiệu năng ổn định | Throughput/latency theo thời gian |
| Compilation activity | Method/loop được JIT biên dịch | JIT log, JFR compilation events |
| Steady-state throughput | Khả năng xử lý sau warm-up | Load test/JMH |
| Tail latency | p95/p99 trong từng giai đoạn | Metrics/tracing |

Đừng dùng throughput trung bình để che khuất first-request latency hoặc p99 trong giai đoạn compilation.

## 9. Quan sát interpreter và JIT bằng JVM logging

### 9.1. Xem compilation log

Với HotSpot có unified logging:

~~~bash
java -Xlog:jit+compilation=debug -jar app.jar
~~~

Log có thể cho biết:

- Method được biên dịch.
- Compilation level.
- Normal-entry hay OSR compilation.
- Compiler task bắt đầu/kết thúc.
- Một số trạng thái compilation theo phiên bản.

Nếu tag hoặc level không được hỗ trợ, xem:

~~~bash
java -Xlog:help
~~~

### 9.2. PrintCompilation

Một số môi trường vẫn dùng:

~~~bash
java -XX:+PrintCompilation -jar app.jar
~~~

PrintCompilation hiển thị thông tin biên dịch theo định dạng HotSpot. Đây là output hữu ích để học và chẩn đoán, nhưng định dạng có thể khác theo JDK và không nên parse như giao thức ổn định.

### 9.3. Quan sát inlining

Có thể thử:

~~~bash
java -XX:+UnlockDiagnosticVMOptions -XX:+PrintInlining -jar app.jar
~~~

Tùy phiên bản HotSpot, output cho biết compiler inline hay từ chối inline một số method cùng lý do. Diagnostic flags có thể thay đổi và tạo nhiều output; chỉ bật trong môi trường cần phân tích.

### 9.4. Log compilation chi tiết dạng XML

HotSpot có thể hỗ trợ:

~~~bash
java -XX:+UnlockDiagnosticVMOptions -XX:+LogCompilation -XX:LogFile=hotspot-compilation.xml -jar app.jar
~~~

Log này có thể chứa thông tin chi tiết về compilation, inlining, deoptimization và dependency. File có thể lớn; nên giới hạn thời gian ghi và dùng công cụ phù hợp để phân tích.

## 10. Quan sát bằng JFR và jcmd

### 10.1. JFR compilation events

Java Flight Recorder có thể ghi event liên quan compilation, ví dụ jdk.Compilation và một số event compiler phase/inlining tùy JDK.

Bắt đầu recording:

~~~bash
jcmd PID JFR.start name=jit-observation settings=profile duration=60s filename=jit.jfr
~~~

Sau khi recording kết thúc, xem summary:

~~~bash
jfr summary jit.jfr
~~~

Có thể in event compilation nếu recording và JDK có event đó:

~~~bash
jfr print --events jdk.Compilation jit.jfr
~~~

Tên event và mức thông tin phụ thuộc JDK. Dùng metadata của recording để xác nhận event có tồn tại:

~~~bash
jfr metadata --input jit.jfr
~~~

JFR có thể giúp liên hệ compilation activity với thời gian, thread, compiler và workload. Không phải mọi bản recording mặc định đều bật đầy đủ mọi event compiler; cần kiểm tra cấu hình.

### 10.2. Xem compiler queue và code cache

Một số HotSpot build cung cấp các diagnostic command:

~~~bash
jcmd PID Compiler.codecache
jcmd PID Compiler.queue
~~~

- Compiler.codecache cho biết tình trạng vùng lưu mã máy đã biên dịch.
- Compiler.queue có thể hiển thị công việc đang chờ compiler.

Các command có thể khác theo phiên bản và VM. Trước khi dùng, kiểm tra:

~~~bash
jcmd PID help
~~~

Nếu command không có, dùng JIT log/JFR và các lệnh được runtime hiện tại hỗ trợ.

### 10.3. Code cache là gì?

Mã máy do JIT tạo cần được lưu trong code cache. Code cache có giới hạn và được quản lý bởi JVM. Khi code cache gần đầy hoặc có vấn đề phân vùng, compilation có thể bị hạn chế hoặc dừng trong một số điều kiện.

Có thể quan sát:

- Code cache đã dùng và còn trống.
- Compilation activity theo thời gian.
- Số method được biên dịch.
- Cảnh báo liên quan code cache.

Không nên tăng ReservedCodeCacheSize chỉ vì thấy một chỉ số cao. Cần kiểm tra log, compiler queue, workload và phiên bản JDK trước khi điều chỉnh.

## 11. Các chế độ thực thi để thử nghiệm

### 11.1. -Xint

~~~bash
java -Xint -jar app.jar
~~~

-Xint yêu cầu JVM chạy ở chế độ interpreted, tắt JIT compilation theo chế độ này. Nó hữu ích để so sánh chi phí interpreter hoặc chẩn đoán hành vi phụ thuộc JIT.

Không dùng kết quả -Xint làm đại diện hiệu năng production mặc định.

### 11.2. -Xmixed

~~~bash
java -Xmixed -jar app.jar
~~~

-Xmixed cho phép JVM kết hợp interpreter và JIT. Đây là chế độ phổ biến trong HotSpot và thường là mặc định ở các môi trường server/client hiện đại, nhưng hãy kiểm tra runtime cụ thể.

### 11.3. -Xcomp

~~~bash
java -Xcomp -jar app.jar
~~~

-Xcomp yêu cầu JVM ưu tiên biên dịch method khi chúng được gọi theo chế độ compilation này. Nó không đồng nghĩa với việc mọi bytecode trong mọi class đều được biên dịch trước khi ứng dụng bắt đầu.

Chế độ này có thể làm thay đổi mạnh startup, profile và hành vi runtime. Nó chủ yếu hữu ích cho một số thí nghiệm/chẩn đoán, không phải cấu hình tối ưu chung.

### 11.4. -Xbatch

~~~bash
java -Xbatch -jar app.jar
~~~

-Xbatch khiến compilation chạy đồng bộ thay vì dựa trên compiler thread chạy nền theo cách mặc định. Nó có thể hữu ích để quan sát compilation rõ hơn, nhưng có thể làm tăng thời gian chờ của thread ứng dụng và thay đổi latency.

### 11.5. TieredStopAtLevel

HotSpot có thể cho phép giới hạn mức tiered compilation bằng flag:

~~~bash
java -XX:TieredStopAtLevel=1 -jar app.jar
~~~

Ví dụ này giới hạn compilation tới level 1 trong HotSpot có tiered compilation. Giá trị hợp lệ và ý nghĩa phụ thuộc phiên bản/runtime. Hãy kiểm tra PrintFlagsFinal hoặc jcmd VM.flags trước khi sử dụng.

Không nên chọn level chỉ từ tên gọi. Cần hiểu trade-off giữa thời gian compilation, chất lượng mã máy, profile và steady-state performance.

## 12. Thực hành: quan sát method từ interpreter tới JIT

### 12.1. Tạo chương trình có method nóng và loop dài

~~~java
public class InterpreterJitDemo {
    static int transform(int value) {
        if ((value & 1) == 0) {
            return value * 3 + 1;
        }
        return value * 2 - 1;
    }

    static long run(int rounds) {
        long total = 0;

        for (int i = 0; i < rounds; i++) {
            total += transform(i);
        }

        return total;
    }

    public static void main(String[] args) {
        int rounds = args.length == 0
                ? 20_000_000
                : Integer.parseInt(args[0]);

        long started = System.nanoTime();
        long result = run(rounds);
        long elapsed = System.nanoTime() - started;

        System.out.println("result = " + result);
        System.out.println("elapsed ms = " + elapsed / 1_000_000.0);
    }
}
~~~

Biên dịch:

~~~bash
javac InterpreterJitDemo.java
~~~

### 12.2. Chạy với compilation log

~~~bash
java -Xlog:jit+compilation=debug InterpreterJitDemo
~~~

Quan sát method run và transform có được biên dịch hay không, level nào, có OSR compilation cho loop không. Compiler có thể inline transform vào run; khi đó transform không nhất thiết xuất hiện như một compilation độc lập dù phần thân của nó được thực thi trong mã máy của run.

Không phải mọi lần chạy đều cho cùng log vì compilation policy, JDK, CPU và trạng thái runtime có thể khác.

### 12.3. So sánh interpreted và mixed mode

~~~bash
java -Xint InterpreterJitDemo
java -Xmixed InterpreterJitDemo
~~~

Chạy nhiều lần trong môi trường tương đương. Ghi nhận:

- Thời gian từ launch tới kết quả.
- Thời gian thực thi method.
- Compilation log.
- CPU sử dụng.
- Kết quả tính toán có giống nhau không.

-Xint thường chậm hơn đáng kể với workload số học lặp dài, nhưng chênh lệch cụ thể phụ thuộc code và JVM. Không nên lấy một lần chạy duy nhất để kết luận.

### 12.4. Tách warm-up khỏi measurement

Thử chia workload thành nhiều batch và ghi thời gian từng batch. Nếu JIT compilation xảy ra trong các batch đầu, thời gian có thể giảm dần rồi ổn định.

~~~java
for (int batch = 0; batch < 10; batch++) {
    long start = System.nanoTime();
    long result = run(rounds);
    long elapsed = System.nanoTime() - start;

    System.out.printf(
        "batch=%d result=%d elapsedMs=%.3f%n",
        batch,
        result,
        elapsed / 1_000_000.0
    );
}
~~~

Đây là minh họa trực quan, chưa phải benchmark khoa học. Việc đo thủ công có thể bị ảnh hưởng bởi dead-code elimination, OS scheduling, GC, CPU frequency và các yếu tố khác. Dùng JMH cho microbenchmark có yêu cầu so sánh chính xác.

### 12.5. Quan sát JFR

Trong một terminal khác, tìm PID và bắt đầu recording:

~~~bash
jcmd -l
jcmd PID JFR.start name=jit settings=profile duration=60s filename=jit.jfr
~~~

Sau khi recording hoàn tất:

~~~bash
jfr summary jit.jfr
jfr print --events jdk.Compilation jit.jfr
~~~

Nếu event không xuất hiện, kiểm tra metadata và recording settings. Có thể dùng Java Mission Control để xem compilation events theo timeline.

## 13. Đọc kết quả và diễn giải đúng

### 13.1. Method không xuất hiện trong compilation log

Điều này không tự động có nghĩa JIT bị lỗi. Các khả năng:

- Method chưa đủ nóng.
- Method không được gọi trong workload.
- Method được inline vào caller nên không có compilation riêng như mong đợi.
- Method không đủ điều kiện biên dịch hoặc compiler policy không chọn.
- Compilation log không bật đúng tag/level.
- Recording bắt đầu sau khi compilation đã diễn ra.
- Runtime đang ở chế độ interpreted hoặc tier bị giới hạn.

Kiểm tra workload, flags, log từ lúc khởi động và call path trước khi kết luận.

### 13.2. Compilation xảy ra nhưng throughput không tăng

Có thể do:

- Method không phải bottleneck chính.
- Compilation level thấp hoặc tối ưu chưa đủ sâu.
- Workload bị giới hạn bởi I/O, lock hoặc memory bandwidth.
- Compilation làm tăng CPU cạnh tranh trong warm-up.
- Code bị deoptimize hoặc profile thay đổi.
- Chi phí GC/allocations lấn át lợi ích JIT.

JIT chỉ cải thiện phần code mà nó tối ưu. Nếu bottleneck nằm ở database, network hoặc lock contention, biên dịch method nhanh hơn có thể không cải thiện request latency đáng kể.

### 13.3. Compilation queue tăng

Nếu compiler queue tăng kéo dài, có thể có nhiều method nóng hơn khả năng xử lý của compiler thread hoặc workload vừa thay đổi. Cần xem:

- Compilation rate.
- CPU dành cho compiler thread.
- Code cache.
- Số method nóng.
- Warm-up workload.
- JIT log và JFR compilation events.

Không nên tăng số compiler thread ngay lập tức; compiler thread cũng cạnh tranh CPU với application thread.

### 13.4. Deoptimization nhiều

Kiểm tra method, trap reason, profile và workload. Có thể type profile không ổn định, class hierarchy thay đổi, nhánh hiếm xảy ra thường xuyên hơn dự kiến hoặc speculative assumption không còn phù hợp.

Một vài deoptimization là bình thường. Chỉ coi là vấn đề khi nó gây compilation churn, CPU tăng hoặc latency xấu có thể đo được.

## 14. Các yếu tố ảnh hưởng profile và warm-up

### 14.1. Input distribution

Nếu warm-up chỉ dùng dữ liệu một kiểu nhưng production dùng nhiều kiểu, type profile có thể không đại diện. Hãy warm-up với phân phối dữ liệu gần thực tế.

### 14.2. Call-site polymorphism

Một call site nhận một implementation thường dễ tối ưu hơn call site nhận nhiều implementation. Khi plugin hoặc cấu hình mới được bật, profile có thể thay đổi.

### 14.3. Class loading và class hierarchy

JIT có thể dựa trên thông tin về class hierarchy. Khi class mới được nạp hoặc dependency thay đổi theo runtime, một số giả định có thể cần invalidation hoặc deoptimization.

### 14.4. Thread count và concurrency

Workload đơn luồng có thể tạo profile khác với workload nhiều thread. Contention, scheduling và allocation rate có thể thay đổi mức độ nóng của method và thời gian compiler có CPU.

### 14.5. Process lifetime

Một job chỉ chạy 2 giây có thể kết thúc trước khi JIT đạt steady-state. Một server chạy nhiều ngày có nhiều thời gian để profile và tối ưu, nhưng workload thay đổi theo thời gian có thể khiến profile phải thích nghi.

### 14.6. CPU và môi trường triển khai

CPU model, instruction set, container CPU quota, frequency scaling và thermal throttling đều ảnh hưởng tốc độ thực thi lẫn compilation. Không nên so sánh warm-up của hai môi trường mà không ghi lại phần cứng và giới hạn CPU.

## 15. Những nhầm lẫn cần tránh

1. **Cho rằng interpreter chạy trực tiếp Java source.** Interpreter thực thi bytecode đã được nạp vào JVM.
2. **Cho rằng mọi method được biên dịch ngay lúc startup.** JIT thường tập trung vào code đủ nóng; code lạnh có thể ở interpreter.
3. **Cho rằng interpreter chỉ là fallback khi JIT thất bại.** Nó là thành phần bình thường trong đường thực thi và giúp ứng dụng bắt đầu nhanh.
4. **Cho rằng interpreter profile là profiler đầy đủ cho developer.** Profile nội bộ chủ yếu phục vụ compiler policy và optimization.
5. **Cho rằng invocation counter là tiêu chí duy nhất để biên dịch.** Backedge, tier, profile, queue và policy cũng có vai trò.
6. **Cho rằng một ngưỡng invocation cố định áp dụng cho mọi JDK.** Tiered policy và ngưỡng thay đổi theo runtime.
7. **Cho rằng C1 và C2 là hai chế độ loại trừ nhau.** Tiered compilation có thể dùng nhiều mức nối tiếp trong cùng tiến trình.
8. **Cho rằng method phải return mới được JIT.** OSR cho phép chuyển loop đang chạy sang compiled code.
9. **Cho rằng OSR compiled method luôn giống normal-entry compiled method.** OSR có entry point và trạng thái frame phù hợp vị trí trong loop.
10. **Cho rằng JIT profile ghi lại mọi input.** Profile là dữ liệu thống kê, không phải log đầy đủ.
11. **Cho rằng code đã JIT sẽ không quay lại interpreter.** Deoptimization có thể tái dựng trạng thái và tiếp tục thực thi ở interpreter.
12. **Cho rằng deoptimization luôn là lỗi.** Đây là cơ chế bình thường để xử lý giả định tối ưu không còn đúng.
13. **Cho rằng JIT compilation luôn làm ứng dụng nhanh hơn ngay lập tức.** Compilation tiêu tốn CPU và có thể làm warm-up latency tăng.
14. **Cho rằng benchmark một vòng lặp tự viết phản ánh hiệu năng production.** Warm-up, dead-code elimination, GC và workload distribution có thể làm sai lệch kết quả.
15. **Cho rằng JFR luôn bật mọi compilation event.** Event availability và recording settings phụ thuộc JDK.
16. **Cho rằng mọi method không có trong PrintCompilation đều chưa chạy.** Method có thể được inline, chưa đủ nóng hoặc log chưa ghi đúng thời điểm.
17. **Cho rằng tăng compiler thread luôn cải thiện startup.** Compiler thread cũng tiêu thụ CPU và có thể cạnh tranh với application thread.
18. **Cho rằng -Xint là cấu hình so sánh hiệu năng mặc định.** Đây là chế độ chẩn đoán/so sánh, không đại diện cho cấu hình HotSpot thông thường.
19. **Cho rằng -Xcomp biên dịch toàn bộ chương trình trước khi chạy.** Nó thay đổi thời điểm compilation khi method được gọi, không phải AOT build toàn bộ ứng dụng.
20. **Cho rằng code cache chỉ là một phần của Java heap.** Code cache là vùng quản lý mã máy riêng trong JVM.

## Kết luận

Interpreter cho phép JVM thực thi bytecode ngay khi method được gọi, giúp ứng dụng khởi động mà không phải chờ biên dịch toàn bộ chương trình. Trong quá trình chạy, runtime thu thập invocation/backedge counters và các profile như branch hoặc receiver type. Đây là feedback để compiler policy xác định code nóng và để JIT chọn tối ưu phù hợp.

HotSpot có thể kết hợp interpreter với nhiều mức C1/C2 qua tiered compilation. Method nóng được biên dịch theo policy; loop nóng có thể chuyển giữa chừng nhờ OSR. Khi giả định tối ưu không còn đúng, deoptimization cho phép JVM quay về trạng thái thực thi tổng quát và tiếp tục thích nghi.

Khi điều tra startup hoặc hiệu năng, hãy tách startup latency, warm-up, compilation activity và steady-state throughput. Dùng JIT logging để quan sát method/OSR, JFR để đặt compilation cạnh workload, jcmd để xem compiler queue/code cache và JMH để benchmark có kiểm soát. Interpreter không chỉ là đường chạy ban đầu; nó là một phần của hệ thống thực thi thích nghi giúp JVM cân bằng thời gian khởi động, chi phí biên dịch và hiệu năng dài hạn.
