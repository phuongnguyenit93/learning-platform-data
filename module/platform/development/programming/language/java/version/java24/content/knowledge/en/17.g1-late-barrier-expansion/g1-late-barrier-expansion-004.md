# Tác động của G1 Late Barrier Expansion tới mã máy, thời gian biên dịch và khả năng tối ưu

> **Chương:** Tối ưu barrier của G1  
> **Module:** `JAVA_VERSION_JAVA24` — khảo sát các khả năng có giá trị từ Java 24 khi phát triển trên JDK mới, phân biệt tính năng chuẩn với cơ chế phụ thuộc bản JDK và lựa chọn cách kiểm thử, nâng cấp phù hợp.  
> **Cập nhật:** 29/11/2026. [JEP 475 — Late Barrier Expansion for G1](https://openjdk.org/jeps/475) đã **Delivered trong JDK 24** và là một **thay đổi triển khai của HotSpot/C2**, không phải preview, incubator hoặc API Java cần bật bằng `--enable-preview`. Cơ chế mở rộng barrier muộn là nền tảng vẫn có giá trị khi hiểu G1 trên JDK mới; câu lệnh, bản mã máy và kết quả benchmark cụ thể phải được xác minh trên JVM đang chạy.

## 1. Đọc đúng mục tiêu của JEP 475

JEP 475 chuyển thời điểm HotSpot **mở rộng** (*expand*) các barrier của bộ thu gom rác **G1**: thay vì chuyển thành một lượng lớn thao tác trong biểu diễn trung gian (*intermediate representation — IR*) ngay từ đầu quá trình biên dịch bằng **C2 JIT**, trình biên dịch giữ thông tin cần thiết về barrier và sinh phần mã lệnh chi tiết **muộn hơn, ở bước phát mã máy**.

Ba kết quả mong đợi cần được phân biệt:

1. **Giảm công việc của trình biên dịch C2:** ít nút IR/barrier phải phân tích, tối ưu, lên lịch và quản lý hơn.
2. **Giữ chất lượng mã máy:** các barrier cần thiết vẫn có mặt, cùng những đường thực thi nhanh/chậm thích hợp; không hy sinh tính đúng đắn của G1.
3. **Mở đường cho tối ưu ở cấp JVM:** mã barrier ít phụ thuộc vào nội bộ C2 hơn, giúp bảo trì và phát triển các tối ưu collector/assembler thuận lợi.

**Không có lời hứa** rằng thời gian chạy ứng dụng giảm cùng tỷ lệ với thời gian biên dịch, rằng số byte mã máy luôn giảm, hay rằng pause time của G1 chắc chắn ngắn hơn. JEP tập trung trước hết vào **overhead của C2** và việc **duy trì chất lượng mã sinh ra**.

| Câu hỏi | Trả lời ngắn |
|---|---|
| Đây có phải cú pháp/API Java 24 mới không? | **Không.** Cơ chế bên trong HotSpot; mã nguồn không cần đổi. |
| Có phải GC mới thay cho G1 không? | **Không.** Cùng G1, thay đổi cách C2 triển khai GC barrier. |
| Có cần cờ `-XX:+EnableLateBarrierExpansion` không? | **Không có cờ sản phẩm công khai như vậy cần dùng** theo JEP 475. |
| Thay đổi này chỉ dành cho Java 24? | Được đưa vào **JDK 24** và tiếp tục có ý nghĩa trên những JDK sau. Không cần kích hoạt preview. |
| Có phải mọi collector và mọi compiler đều bị tác động như nhau? | **Không.** Trọng tâm là **G1 + HotSpot C2**, không phải cùng một phép biến đổi trong C1/interpreter/ZGC. |
| Bật G1 từ phiên bản nào? | Có thể yêu cầu tường minh bằng `-XX:+UseG1GC` trên các JDK liên quan; **JDK 27 dùng G1 mặc định trong mọi môi trường** theo JEP 523. |

## 2. GC barrier là gì và vì sao ghi tham chiếu cần barrier?

Xét một phép gán Java:

```java
final class Node {
    Node next;
}

void update(Node source, Node target) {
    source.next = target;
}
```

Nhìn từ **Java Memory Model**, câu lệnh chỉ thay đổi một field tham chiếu của đối tượng `source`. Nhìn từ **GC**, phép gán có thể ảnh hưởng tới khả năng tìm tất cả đối tượng còn sống và thông tin tham chiếu giữa những vùng heap.

**GC barrier** là mã phụ trợ mà JVM chèn vào xung quanh một số thao tác đọc/ghi vùng nhớ để duy trì các bất biến của collector. Trong ví dụ ghi field tham chiếu, G1 cần giữ thông tin cho hai mục đích khái niệm:

- **Pre-write barrier:** trước khi ghi đè tham chiếu cũ, hỗ trợ thuật toán **SATB (Snapshot-At-The-Beginning)** trong giai đoạn đánh dấu đồng thời, để collector không bỏ sót đối tượng đáng ra phải được xét là sống.
- **Post-write barrier:** sau khi lưu tham chiếu mới, hỗ trợ cập nhật thông tin card/remembered set, giúp G1 biết nơi có thể tồn tại tham chiếu từ một vùng/generation sang vùng khác.

Không phải mọi lần gán đều chạy đầy đủ cả hai phần: barrier có **kiểm tra điều kiện**, thường đi theo *fast path*, và chỉ thực hiện công việc thêm khi điều kiện GC yêu cầu. Khi C2 chứng minh việc ghi là không cần một thành phần barrier, nó có thể loại bỏ hoặc đơn giản hóa phần đó theo quy tắc JVM.

### 2.1. Sơ đồ luồng ghi tham chiếu

```text
Java source:       owner.next = replacement;
                            │
                     C2 compile method
                            │
            ┌───────────────┴────────────────┐
            │ mã máy khi chạy                │
            ▼                                ▼
 [pre-write: kiểm tra có cần]     [đọc reference cũ nếu cần]
            │
 [ghi reference mới vào owner.next]
            │
 [post-write: kiểm tra card/region]
            │
 [slow path / runtime stub nếu cần]
```

Sơ đồ diễn tả **quan hệ logic**, không phải listing x86/AArch64 thực tế; thứ tự và cách tổ chức branch, register, stub phụ thuộc phiên bản HotSpot, kiến trúc CPU, loại memory access và hoạt động GC lúc chạy. Với JDK hiện hành, thuật toán write barrier của G1 còn có thể được tối ưu thêm độc lập với JEP 475.

### 2.2. Đừng nhầm GC barrier với memory fence của Java

| Khái niệm | Phục vụ điều gì? | Có phải cùng thứ không? |
|---|---|---|
| **GC pre/post-write barrier** | Giữ metadata để collector đánh dấu và tìm tham chiếu đúng. | Chủ đề của JEP 475. |
| **Java Memory Model / happens-before** | Quy tắc visibility và ordering giữa các thread Java. | **Không** phải thứ JEP 475 sửa đổi. |
| **`volatile` / `VarHandle` memory ordering** | Giao ước truy cập bộ nhớ của Java đối với concurrency. | Có thể đồng tồn tại với GC barrier trong mã máy nhưng ý nghĩa khác. |
| **CPU memory fence** | Lệnh kiến trúc để thực thi thứ tự bộ nhớ khi cần. | Không đồng nghĩa mỗi GC barrier phải là một fence. |
| **Safepoint/poll** | Điểm JVM có thể phối hợp tác vụ runtime/GC. | JEP 475 phải bảo đảm ordering tương đối của memory access, safepoint và barrier. |

**Tính đúng đắn của Java không đổi**: chuyển lúc sinh barrier sang cuối pipeline biên dịch **không** có nghĩa JVM trì hoãn công việc bắt buộc đến sau khi ghi một cách không an toàn; nó thay đổi **thời điểm compiler tạo mã**, không chuyển tuỳ tiện thứ tự sự kiện khi chương trình thực thi.

## 3. C2 đi từ bytecode đến mã máy như thế nào?

**C2** là trình biên dịch JIT tối ưu của HotSpot. Nó phân tích bytecode, xây dựng IR kiểu đồ thị phụ thuộc (*sea of nodes*), thực hiện các tối ưu (ví dụ một số phép loại bỏ store, phân tích escape, loop optimization), chọn lệnh theo kiến trúc CPU, lên lịch, cấp phát thanh ghi và phát machine code.

Đường đi rút gọn:

```mermaid
flowchart LR
    B["Bytecode Java"] --> P["C2: parse và xây IR"]
    P --> O["Tối ưu IR"]
    O --> S["Chọn và sắp xếp machine instructions"]
    S --> R["Register allocation"]
    R --> E["Code emission"]
    E --> M["Mã máy x64/AArch64/..."]
```

Trước khi JEP 475, các barrier G1 có thể được **mở rộng sớm** thành nhiều node IR khi biên dịch một phép ghi tham chiếu. Sau JEP 475, thay vì bung toàn bộ phần mã này, IR mang **thông tin trừu tượng về barrier** đến gần bước cuối; lúc phát mã máy mới sinh các instruction cần thiết.

### 3.1. Early expansion: cơ hội tối ưu và chi phí quá lớn

```mermaid
flowchart TD
    A["Bytecode có store reference"] --> B["Parse: mở rộng G1 barrier thành nhiều IR nodes"]
    B --> C["C2 tối ưu IR lớn, gồm logic Java và barrier"]
    C --> D["Instruction selection và scheduling"]
    D --> E["Register allocation"]
    E --> F["Machine code"]
```

Ưu điểm lý thuyết: khi barrier trở thành IR bình thường, trình biên dịch có thể dùng những phép phân tích và tối ưu chung trên **cả thân method lẫn barrier**. Ví dụ có thể tận dụng thông tin `null`, giá trị mới tạo hoặc quan hệ giữa các phép ghi.

Nhược điểm được nhóm triển khai ghi nhận:

- Một phép ghi tham chiếu rất đơn giản có thể làm IR phình lên **hơn 100 thao tác** dành cho barrier, tương đương khoảng **50 instruction x64** trong trường hợp được phân tích. **Đây là số liệu ví dụ lịch sử, không phải số node/lệnh của mọi ghi tham chiếu trên JDK 27.**
- C2 phải duyệt, sắp xếp, quản lý phụ thuộc và biến đổi các node này trong nhiều pha biên dịch.
- Barrier có nhiều nhánh điều kiện và ràng buộc thứ tự bộ nhớ, nên việc tận dụng tối ưu tổng quát không tương xứng với chi phí đưa tất cả chi tiết vào IR.
- Việc duy trì logic G1 gắn vào IR C2 làm thay đổi GC trở nên phức tạp và dễ gây lỗi sequencing giữa memory access, safepoint và barrier.

### 3.2. Late expansion: mang ý nghĩa barrier mà chưa bung thành mã

```mermaid
flowchart TD
    A["Bytecode: store reference"] --> B["Parse: memory operation + barrier metadata"]
    B --> C["Tối ưu C2 với IR gọn hơn"]
    C --> D["Chọn lệnh memory đặc thù G1/platform"]
    D --> E["Lên lịch + cấp phát thanh ghi, dự phòng registers cần thiết"]
    E --> F["Code emission: sinh load/store và barrier assembler"]
    F --> G["Fast path + slow path/stub trong mã máy"]
```

Chi tiết quan trọng được JEP mô tả:

1. **IR memory operation mang metadata về barrier**; không phải mọi nhánh và kiểm tra barrier đều xuất hiện như hàng trăm node IR cho C2 tối ưu.
2. **Instruction selection** chọn dạng memory operation đặc thù nền tảng/G1 để những pha sau biết nhu cầu về thanh ghi tạm và ràng buộc của operation.
3. **Code emission** tạo instruction truy cập bộ nhớ và mã barrier xung quanh nó, bằng assembler/helper mà HotSpot đã có cho interpreter cùng các stub cần thiết để gọi về JVM.

“Late” không có nghĩa compiler **quên** GC đến cuối rồi chèn mã tùy tiện: compiler phải lưu metadata, bảo lưu dependencies và chuẩn bị registers để đảm bảo emission hợp lệ. Đây là **thiết kế có giao thức rõ** giữa GC và C2, không phải thủ thuật chèn text assembly sau khi đã phát hành class.

## 4. Tác động tới mã máy: không chỉ đếm instruction

Khi dịch một phép ghi tham chiếu, mã máy cuối cùng cần cả **store** lẫn những thao tác barrier cần thiết. Đích của JEP 475 là giữ hiệu năng và kích thước code xấp xỉ cách C2 đã tối ưu trước đó, trong khi giảm đáng kể việc compiler phải tạo IR rồi chuyển đổi các node đó.

| Thành phần mã sinh ra | Mô hình early expansion | Mô hình late expansion |
|---|---|---|
| Store của chương trình | Biến thành IR và rồi thành machine instruction. | Vẫn là machine instruction của chương trình. |
| Pre/post-barrier | Triển khai chủ yếu bằng nhiều IR nodes ngay khi parse bytecode. | Được diễn tả trừu tượng, rồi phát assembler code ở cuối pipeline. |
| Fast path | C2 tối ưu và đặt nhánh phổ biến trực tiếp. | Code generator giữ đoạn kiểm tra ngắn trên đường thường gặp. |
| Slow path | Phần code ít chạy được bố trí tách khi thích hợp. | Có thể dùng **assembler stubs** để đặt code hiếm chạy ngoài hot path. |
| Số lệnh mã máy | Không có công thức cố định: phụ thuộc collector, nullness, kiến trúc, JDK. | **Không bảo đảm ít lệnh hơn**; mục tiêu duy trì tốc độ/kích thước tương đương. |
| Chi phí tạo mã | C2 đã xử lý chi tiết barrier qua nhiều pha IR. | Phần lớn chi tiết chỉ phát ra muộn, tránh hàng loạt IR operations. |

### 4.1. Hot path và cold path

Một barrier thường thực hiện kiểm tra nhanh: chẳng hạn collector có đang mark hay không, hoặc ghi vừa xảy ra có yêu cầu cập nhật metadata không. Nếu **không cần xử lý thêm**, nhánh phổ biến đi thẳng tới code tiếp theo. Nếu cần, nó có thể nhảy sang phần xử lý phức tạp hơn (*slow path/stub*).

Pseudo-code dưới đây **không phải assembly chạy được** và cố ý bỏ chi tiết collector:

```text
; MINH HỌA logic, KHÔNG phải mã máy của một JDK cụ thể
before_store:
    if (concurrent_marking && old_reference_matters):
        call pre_barrier_slow_path

    object.field = new_reference

after_store:
    if (new_reference_needs_tracking):
        call post_barrier_slow_path
```

Mã thật có thể dùng jump, bit test, card-table lookup, queue buffer, compressed oops hoặc instruction đặc thù CPU. Không suy luận chính xác offset, opcode, số nhánh hay điều kiện từ đoạn giả mã.

### 4.2. Vì sao code size không tự động giảm theo số IR nodes?

**IR size** là số lượng node nội bộ compiler đang giữ trong quá trình tối ưu; **machine-code size** là byte thực sự nằm trong **code cache** của JVM. Một IR lớn không đồng nghĩa mã máy tương ứng lớn: nhiều node có thể bị loại bỏ, gom hoặc biến đổi trước khi phát mã.

Ngược lại, có thể cắt giảm nhiều node IR nhưng vẫn phát ra một nhánh fast path và một slow stub gần bằng kích thước của cách cũ. Do đó:

- C2 **compile time giảm** không chứng minh application throughput tăng cùng mức.
- C2 **native memory giảm** không chứng minh Java heap giảm; hai vùng nhớ khác nhau.
- Code cache **không nhất thiết giảm tương ứng** với số IR node đã tránh.
- Nếu muốn kết luận code nhanh/chậm hơn, cần đo **trên CPU, GC mode và workload thực**, không chỉ dựa vào lý thuyết của IR.

## 5. Tác động tới thời gian biên dịch C2

Những phép ghi tham chiếu xuất hiện dày trong mã thao tác collection, object graph, caches, DTO hoặc queue. Việc mở rộng mỗi barrier thành nhiều node IR buộc C2 làm việc thêm ở những pha vốn đã tiêu tốn CPU và bộ nhớ. Điều này đáng chú ý khi **khởi động/warm-up**, nơi nhiều method lần đầu được JIT biên dịch.

Theo JEP 475 và bài phân tích của kỹ sư HotSpot, trong **các thử nghiệm ban đầu**:

- Early G1 barrier expansion có thể đóng góp khoảng **10–20% overhead của C2** tùy benchmark và ứng dụng.
- Một khảo sát về DaCapo trên Linux/x64 và macOS/AArch64 ước tính riêng hoạt động IR barrier chiếm khoảng **20% thời gian C2**.
- Thí nghiệm về late expansion cho thấy khả năng **giảm CPU và bộ nhớ cho biên dịch**, trong khi chưa quan sát suy giảm đáng kể về hiệu năng ứng dụng ở phạm vi được thử.

**Cần đọc đúng mẫu số:** 10–20% ở đây **không phải 10–20% tổng CPU của process**, **không phải rút 10–20% GC pause**, **không phải throughput tăng 10–20%**, và càng không phải một mức cải thiện bắt buộc trên JDK 27. Những số liệu đó phản ánh tình huống/phiên bản/benchmark trước hoặc khi JEP được tích hợp; đường code G1 và compiler có thể tiếp tục thay đổi.

### 5.1. Các chỉ số khác nhau có ý nghĩa khác nhau

| Chỉ số | Nguồn/cách đo | Diễn giải |
|---|---|---|
| **Total JIT compilation time** | `-XX:+CITime`; hoặc `CompilationMXBean` nếu JVM hỗ trợ. | Tổng chi phí biên dịch, gồm nhiều mức compiler; **không tách chính xác riêng G1 barrier**. |
| **C2 compilation count / queue** | JIT logs, JFR, `jcmd ... Compiler.queue`. | Lượng method/hot spot được xử lý; cần giữ workload, tiering và threshold tương đương khi so sánh. |
| **Compiler native-memory footprint** | Công cụ chẩn đoán compiler; `jcmd ... Compiler.memory` nếu hỗ trợ. | Bộ nhớ native của compiler, **khác Java heap**. |
| **Code cache size** | `jcmd ... Compiler.codecache`, JFR và VM metrics. | Dung lượng nmethod/code; không suy trực tiếp từ số IR node. |
| **Startup/readiness** | Mốc start process đến service ready/first useful response. | Có thể chịu ảnh hưởng JIT nhưng cũng phụ thuộc classloading, I/O, GC, AOT và framework. |
| **Warm-up throughput/latency** | Những pha đầu chịu nhiều JIT activity. | Hữu ích để xem tác động sau tích hợp; cần đo sự biến thiên. |
| **Steady-state throughput/p99** | Load test sau warm-up đủ dài. | Nếu mã máy cuối cùng tương đương, chỉ số này có thể gần như không đổi. |
| **GC pause và mutator utilization** | `-Xlog:gc*`, JFR, telemetry. | Phân biệt overhead mutator/GC với chi phí compiler. |

### 5.2. `CompilationMXBean` hữu ích nhưng không đo riêng C2

Java có API chuẩn:

```java
import java.lang.management.CompilationMXBean;
import java.lang.management.ManagementFactory;

CompilationMXBean compiler = ManagementFactory.getCompilationMXBean();
if (compiler != null && compiler.isCompilationTimeMonitoringSupported()) {
    long millis = compiler.getTotalCompilationTime();
    System.out.println("Compiler time so far (ms): " + millis);
}
```

Đây là **thời gian tích lũy xấp xỉ** mà JVM báo, có thể cộng thời gian của nhiều compiler threads. Nó không được định nghĩa là “thời gian có thể trừ được nhờ JEP 475”, không đo riêng từng barrier, và không thích hợp để so tuyệt đối giữa các JVM implementation khác nhau. Với chẩn đoán nguyên nhân, dùng thêm counters/trace/benchmark của bản HotSpot đích.

## 6. C2 còn tối ưu được những gì khi barrier mở rộng muộn?

Một lo ngại tự nhiên là “nếu C2 không nhìn thấy từng lệnh của barrier trong IR, làm sao nó còn tối ưu?”. Thiết kế JEP 475 cho phép compiler dùng **thông tin cấp cao** tại memory operation và **đơn giản hóa lúc emission**, thay vì buộc mọi optimization đi qua hàng trăm node barrier.

### 6.1. Ghi vào đối tượng mới tạo: có thể bỏ barrier không cần thiết

```java
final class Pair {
    Object left;
    Object right;

    Pair(Object a, Object b) {
        left = a;
        right = b;
    }
}
```

Đối với một số phép ghi vào đối tượng **vừa cấp phát**, nếu compiler chứng minh đối tượng vẫn ở trạng thái đủ an toàn (ví dụ không có safepoint không phù hợp giữa cấp phát và phép ghi), một số barrier có thể được loại bỏ vì GC chưa cần thông tin bổ sung tại thời điểm đó.

JEP 475 mô tả cách **đánh dấu điều kiện này trong metadata của store** và chỉ bỏ code barrier khi phát mã nếu chứng minh hợp lệ. **Không** áp dụng quy tắc “mọi phép gán trong constructor đều miễn barrier”: object có thể đã thoát ra ngoài, có safepoint, hoặc logic JVM yêu cầu công việc khác.

### 6.2. Thông tin `null` và non-null từ phân tích kiểu

```java
static void clear(Node node) {
    node.next = null;
}

static void set(Node node, Node value) {
    node.next = java.util.Objects.requireNonNull(value);
}
```

Ở mức Java, một store có giá trị `null` hoặc đã biết không `null` có thể cho phép code generator **bỏ nhánh kiểm tra hoặc thành phần post-barrier không cần thiết**. C2 có thể biết nullness nhờ constant, bytecode hoặc type analysis, rồi truyền kết luận đó đến bước emission.

Tuy nhiên **không được nói** “gán null không có barrier” trong mọi trường hợp: **pre-barrier** vẫn có thể cần ghi nhận **tham chiếu cũ** để hỗ trợ concurrent marking. Đây là lỗi diễn giải thường gặp khi phân biệt pre/post-barrier.

### 6.3. Compressed references và phép nén/giải nén thừa

HotSpot có cơ chế nén object references (*compressed oops*) trên các cấu hình phù hợp. Store vào heap có thể dùng reference dạng nén, trong khi một số logic GC/barrier cần tham chiếu ở dạng khác.

Mô hình naive late expansion có nguy cơ sinh thêm phép **decompress** không cần thiết ngay sau khi đã compress và store. JEP 475 nêu hướng sử dụng pseudo-instruction/metadata để giữ cả dạng nén và không nén phù hợp trong emission, tránh thêm những chuyển đổi không đem lại giá trị. Cách triển khai chi tiết tùy bản JDK và platform.

**Đừng dùng `-XX:-UseCompressedOops` chỉ để “thử kích hoạt tối ưu barrier”**: nó thay đổi layout/reference encoding và làm phép so sánh chi phí biên dịch không còn cùng điều kiện.

### 6.4. Tách mã hiếm chạy khỏi hot path

Barriers thường kiểm tra điều kiện rất nhanh và chỉ thỉnh thoảng mới cần thêm logic. Cách late expansion có thể đặt phần **cold code** vào các **assembler stubs** để hot path ngắn gọn, có lợi cho locality của instruction cache.

Không có bảo đảm kích thước code cache luôn nhỏ đi: nơi đặt stub, số call sites, CPU architecture và thuật toán barrier của collector tiếp tục thay đổi. Mục tiêu của JEP là **giữ tốc độ và kích thước code của bản có early expansion**, đồng thời giảm chi phí biên dịch, chứ không phải tối thiểu hóa instruction count bằng mọi giá.

### 6.5. Compiler vẫn thực hiện các tối ưu cấp phương thức

Đừng hiểu “ẩn barrier khỏi IR” thành “C2 không tối ưu method nữa”. Những tối ưu như:

- escape analysis và scalar replacement trong điều kiện thích hợp;
- elimination của những phép ghi dư thừa;
- inlining, loop optimization, null-check elimination;
- phân tích kiểu và nullness;
- instruction selection và register allocation;

vẫn là công việc của C2. Điều thay đổi là **chi tiết implementation của barrier G1** không phình thành một phần lớn của đồ thị IR sớm. Một memory access đã bị loại bỏ hợp pháp trong quá trình tối ưu thì thường cũng không còn là chỗ phải sinh barrier cho phép ghi đã bị loại bỏ đó.

## 7. Vì sao phải kiểm soát thứ tự memory access, safepoint và barrier?

Một phép ghi tham chiếu và barrier không thể tách rời vô điều kiện. Ví dụ trong giai đoạn concurrent marking, pre-barrier phải bảo toàn khả năng nhìn thấy tham chiếu cũ khi cần; post-barrier phải làm metadata của collector phản ánh phép ghi mới.

Với mô hình early expansion, các node barrier có thể được **reorder** cùng với những node khác khi C2 tối ưu/lên lịch; giữ đúng toàn bộ constraints trong IR là một nguồn phức tạp. Với mô hình late expansion, memory operation mang thông tin barrier đến lúc phát mã, giúp assembler **tạo một cụm access + barrier có ordering được kiểm soát**.

| Bất biến | Vì sao quan trọng |
|---|---|
| Không bỏ mất reference cần xét khi concurrent marking | Tránh GC thu hồi nhầm đối tượng còn sống. |
| Nhớ các tham chiếu giữa vùng heap/generation thích hợp | Tránh bỏ sót roots khi evacuate/move objects. |
| Phối hợp đúng với safepoint và memory operations | Không để collector thấy trạng thái không nhất quán do compiler dời lệnh sai. |
| Giữ tương thích với JIT deoptimization/uncommon traps | JVM phải tiếp tục khôi phục trạng thái đúng khi chuyển đường thực thi. |
| Giữ cùng semantics với interpreter/C1 khi không chạy C2 | Code được dịch hay thông dịch đều phải đáp ứng GC invariants. |

JEP 475 **không** thay đổi yêu cầu của `volatile`, monitor hoặc happens-before. Nó thay đổi cách HotSpot **tạo mã hỗ trợ GC** nhằm đơn giản hóa bảo trì và hạn chế nguy cơ compiler làm sai ordering.

## 8. Trường hợp nào chịu ảnh hưởng trực tiếp?

| Thành phần runtime | Vai trò đối với JEP 475 | Có cần code Java đổi không? |
|---|---|---|
| **HotSpot + G1 + C2** | **Trọng tâm:** C2 tạo G1 barriers ở giai đoạn code emission. | Không. |
| **Interpreter HotSpot** | Đã có triển khai barrier nền tảng riêng, được tái sử dụng phần logic assembler. | Không. |
| **C1 JIT** | Có quy trình compilation khác; không kết luận cùng mức giảm overhead với C2. | Không. |
| **ZGC** | Đã áp dụng mô hình late barrier expansion từ các JDK trước, nhưng **khác chính sách GC/barrier**. | Không. |
| **Serial/Parallel GC** | Có barrier cần cho GC theo cách riêng; không suy ra từ JEP 475 rằng chúng nhận cùng cải thiện. | Không. |
| **Graal/native image/JVM vendor khác** | Hạ tầng compiler, barrier và artifact có thể khác HotSpot C2. | Không dựa vào con số JEP 475 để khẳng định lợi ích. |
| **Code ứng dụng ghi field/array reference** | Có thể làm compiler sinh GC barrier khi điều kiện phù hợp. | Không cần gọi API barrier. |
| **Code chỉ ghi primitive `int/long`** | Không phải trường hợp tiêu biểu cần G1 reference-store write barrier. | Không cần đổi. |

Một phép ghi `Object[] array` hoặc `owner.next = target` thường phù hợp để nghiên cứu, trong khi vòng lặp chỉ cộng số `int` ít phản ánh chi phí G1 write barrier. Dù vậy, compiler có thể loại bỏ/hoãn các store khi chứng minh không quan sát được; muốn benchmark phải giữ các đối tượng *escape* và có kết quả kiểm tra.

## 9. Ví dụ Java hoàn chỉnh: quan sát workload ghi tham chiếu

Ví dụ dưới đây cố ý tạo một nhóm đối tượng tồn tại qua nhiều vòng và **liên tục thay tham chiếu**. Mục đích là có workload liên quan tới field reference stores để quan sát JIT/GC; đây **không phải** phép đo riêng chi phí từng G1 barrier hay bằng chứng về số lần barrier đã chạy.

File `G1BarrierCompileDemo.java`, API Java chuẩn, biên dịch được với `--release 24` hoặc target mới hơn:

```java
import java.lang.management.CompilationMXBean;
import java.lang.management.ManagementFactory;

public final class G1BarrierCompileDemo {
    private static final int SIZE = 1 << 13; // 8192, power of two

    static final class Holder {
        Object reference;
        Holder(Object initial) {
            this.reference = initial;
        }
    }

    // Giữ object graph sống qua quá trình đo.
    static volatile Holder[] published;
    static volatile long resultSink;

    static long updateReferences(
            Holder[] holders, Object[] values, int operations) {
        final int mask = holders.length - 1;
        long nonNullReads = 0;

        for (int i = 0; i < operations; i++) {
            Holder holder = holders[(i * 17) & mask];
            Object previous = holder.reference; // đọc tham chiếu cũ
            holder.reference = values[(i * 31) & mask]; // ghi tham chiếu
            if (previous != null) {
                nonNullReads++;
            }
        }
        return nonNullReads;
    }

    private static long compilationMillis() {
        CompilationMXBean bean = ManagementFactory.getCompilationMXBean();
        return bean != null && bean.isCompilationTimeMonitoringSupported()
                ? bean.getTotalCompilationTime()
                : -1L;
    }

    public static void main(String[] args) {
        int operations = args.length == 0
                ? 2_000_000 : Integer.parseInt(args[0]);
        if (operations < 1) {
            throw new IllegalArgumentException("operations must be positive");
        }

        Holder[] holders = new Holder[SIZE];
        Object[] values = new Object[SIZE];
        for (int i = 0; i < SIZE; i++) {
            values[i] = new Object();
        }
        for (int i = 0; i < SIZE; i++) {
            holders[i] = new Holder(values[(i + 1) & (SIZE - 1)]);
        }
        published = holders;

        // Warm-up để method có cơ hội được JIT biên dịch.
        for (int i = 0; i < 8; i++) {
            updateReferences(holders, values, operations / 8 + 1);
        }

        long compiledBefore = compilationMillis();
        long start = System.nanoTime();
        long total = 0;
        for (int i = 0; i < 5; i++) {
            total += updateReferences(holders, values, operations);
        }
        long elapsed = System.nanoTime() - start;
        long compiledAfter = compilationMillis();
        resultSink = total; // kết quả không bị bỏ qua

        System.out.printf("stores=%d, nonNullReads=%d%n",
                5L * operations, total);
        System.out.printf("timedMs=%.3f%n", elapsed / 1_000_000.0);
        if (compiledBefore >= 0 && compiledAfter >= 0) {
            System.out.printf("compilerMillisDelta=%d%n",
                    compiledAfter - compiledBefore);
        } else {
            System.out.println("Compiler timing not supported by JVM");
        }
    }
}
```

**Giải thích:**

1. `Holder.reference` là field **tham chiếu**, nên thích hợp minh họa điểm C2 có thể cần G1 barrier.
2. Mảng `holders` được giữ qua field `published`; chương trình không chỉ tạo những đối tượng có thể bị loại bỏ hoàn toàn như một phép tính cục bộ.
3. Phương thức `updateReferences` đọc giá trị cũ, thay reference mới và tạo checksum; phép ghi có hiệu lực lên các đối tượng còn sống.
4. `System.nanoTime()` đo khoảng thời gian của **đoạn vòng lặp**, không đo thời gian barrier độc lập.
5. `CompilationMXBean` đưa ra con số compiler time tích lũy do JVM báo. Nếu giá trị không hỗ trợ hoặc biên dịch đã xảy ra trong warm-up, nó có thể bằng 0 hoặc khó liên hệ với phép đo chính.

Vì đây là demo dùng mã thuần Java, không có Maven/Gradle hay dependency nào được yêu cầu để học. **Nó không thay thế JMH** và không có mốc kết quả “đúng” về thời gian: code motion, tiered compilation, GC, scheduler và điều kiện CPU có thể thay đổi đầu ra về thời gian rất nhiều.

### 9.1. Lệnh biên dịch và chạy trên JDK 24+

```bash
java --version
javac --version
javac --release 24 G1BarrierCompileDemo.java

# Yêu cầu G1 tường minh để biết chắc mình đang đo đúng collector.
java -XX:+UseG1GC -Xms512m -Xmx512m \
     -XX:+CITime -Xlog:gc*:file=g1-gc.log:uptime,level,tags \
     G1BarrierCompileDemo 2000000
```

Đây là cú pháp **shell POSIX** (ký tự `\` nối dòng). Trên PowerShell, đặt câu lệnh `java ... G1BarrierCompileDemo 2000000` trên một dòng hoặc dùng dấu xuống dòng phù hợp với PowerShell.

Để đảm bảo phiên bản JDK phù hợp, `java` và `javac` phải thật sự thuộc bản JDK bạn chọn. Nếu dùng JDK 27, có thể dùng `javac --release 27` và vẫn chạy với `-XX:+UseG1GC`; JDK 27 đã bật G1 mặc định theo **JEP 523** nhưng cờ tường minh giúp minh bạch và thuận tiện so sánh.

`-XX:+CITime` là cờ chẩn đoán compiler mà **JEP 475 sử dụng để đo compile time và code size** trong quá trình đánh giá. Chỉ dùng trong phép đo kỹ thuật; không coi đây là cờ tuning cần bật trong mọi production deployment.

### 9.2. Kiểm tra C2 có thực sự tham gia hay không

Nếu muốn nghiên cứu JIT, lưu ý:

- `-Xint` chạy phần lớn bytecode theo interpreter, **không tạo được tình huống để đo tác động C2 late expansion**. Không dùng `-Xint` làm “baseline early expansion”.
- `-Xcomp` buộc biên dịch theo chế độ phục vụ thử nghiệm, khác sản phẩm chạy tự nhiên và không được khuyến nghị cho production.
- `-Xbatch` cho việc biên dịch đồng bộ hơn trong **thử nghiệm** để giảm một số yếu tố bất định; nó thay đổi lịch trình biên dịch và latency, vì vậy đo riêng so với cấu hình thực tế.
- C2 không nhất thiết biên dịch mọi method nhỏ trong mọi lượt: các mức tiered compilation, profile, thời lượng workload và JVM options ảnh hưởng đến cấp compiler được dùng.
- Trong môi trường cần phân tích nghiêm ngặt, dùng JFR/compiler logs hoặc công cụ nội bộ HotSpot để kiểm tra method thực sự được biên dịch ở mức phù hợp.

## 10. Quan sát compiler và code cache bằng JFR, jcmd và logs

### 10.1. Thu thập số liệu không phải sửa source

```bash
# Ghi JFR, kết hợp với thống kê compiler và GC của JVM.
java -XX:+UseG1GC -Xms512m -Xmx512m \
     -XX:StartFlightRecording=filename=g1-jit.jfr,dumponexit=true,settings=profile \
     -XX:+CITime G1BarrierCompileDemo 2000000

# Xem event categories / tổng quan recording:
jfr summary g1-jit.jfr
```

JFR có các sự kiện liên quan compilation, compiler statistics, code cache, GC và CPU. **Mặc định một số compilation events có threshold**, nên recording profile không nhất thiết lưu **mọi method biên dịch cực nhanh**. Nếu phân tích sâu, cấu hình recording theo nhu cầu của đúng JDK.

### 10.2. Quan sát một process còn chạy bằng `jcmd`

```bash
# Thay <pid> bằng PID ứng dụng thực tế, không gõ dấu < > theo nghĩa literal.
jcmd <pid> Compiler.codecache
jcmd <pid> Compiler.queue
jcmd <pid> Compiler.codelist

# Tùy JDK hỗ trợ; kiểm tra trước:
jcmd <pid> help Compiler.memory
jcmd <pid> Compiler.memory -H
```

Mỗi lệnh yêu cầu JVM mục tiêu còn sống và có quyền attach/diagnostic phù hợp. `Compiler.codecache` cho biết layout/dung lượng code cache; `Compiler.queue` hiển thị việc chờ biên dịch; `Compiler.codelist` có thể tạo output lớn. `Compiler.memory` hữu ích để quan sát footprint biên dịch nếu phiên bản JVM hỗ trợ; không tự xem một metric đó là lượng bộ nhớ “tiết kiệm nhờ JEP”.

Đây là ví dụ cú pháp tài liệu: trong **shell**, `<pid>` phải được thay bằng số PID, chẳng hạn `12345`. Không chạy những lệnh chẩn đoán nặng không được phê duyệt trên dịch vụ đang chịu tải cao.

### 10.3. Logging GC khác compiler logging

```bash
# Chỉ thông tin GC:
java -XX:+UseG1GC -Xlog:gc* G1BarrierCompileDemo

# Xem các tag được hỗ trợ khi cần compiler logging:
java -Xlog:help
```

GC logs báo các lần collection, pause, heap/region, phases và nguyên nhân — **không ghi chính xác số lần C2 chèn pre/post-barrier**. Nếu cần compiler trace, chọn những log tags mà `java -Xlog:help` của bản JDK đó hỗ trợ và giới hạn mức log để không làm nhiễu phép đo.

Phân biệt **JIT compile-time CPU** với **GC mutator overhead**: một JEP có thể làm C2 nhanh hơn nhưng ứng dụng vẫn tốn CPU để thực thi barrier cần thiết ở runtime. Muốn phân biệt hai hiệu ứng phải đo cả compiler và application/GC profile.

## 11. Cách đánh giá tác động một cách khoa học

### 11.1. Tránh so sánh sai giữa JDK 23 và 24

Một cách tiếp cận trực giác là chạy ứng dụng trên **JDK 23** và **JDK 24**, rồi gán mọi chênh lệch cho JEP 475. **Điều đó không đúng về phương pháp luận:** hai bản JDK khác nhau ở hàng loạt thay đổi trong compiler, GC, libraries, runtime và code generation.

Theo JEP 475, mục tiêu là chuyển hoàn toàn sang late expansion; **không duy trì early expansion làm “legacy mode” công khai**. Vì vậy không có một switch sản phẩm được hứa hỗ trợ để bạn bật/tắt riêng JEP 475 trên JDK 27 rồi thực hiện phép so sánh A/B thuần túy.

Muốn chứng minh quan hệ nhân quả ở mức VM implementation, người nghiên cứu phải dùng các bản HotSpot build kiểm soát thay đổi tương ứng, chạy trên cùng CPU/OS và kiểm thử đầy đủ. Đối với nhóm phát triển ứng dụng, câu hỏi hữu ích hơn là:

- Sau **nâng cấp JDK**, p95/p99 latency, throughput, CPU và memory có đạt SLA?
- Tổng thời gian và bộ nhớ **JIT compilation** có giảm hoặc tăng bất thường?
- JFR/GC logs có phát hiện regression không?
- Có tương tác với GC, heap sizing, agent, AOT, compiler tiers hoặc native libraries không?

### 11.2. Ma trận benchmark nên có

| Giai đoạn | Workload | Metric quan trọng | Điều phải giữ cố định |
|---|---|---|---|
| **Cold start** | Khởi động process đến readiness hữu ích. | Wall time, CPU, compile time, RSS. | Launcher, JDK vendor/flags, classpath, AOT/CDS và host. |
| **Warm-up** | Request/iteration đầu, nhiều method đang được JIT. | p50/p95/p99, compiler CPU, compilation count. | Traffic, thread count, rate và cache state. |
| **Steady state** | Chạy đủ lâu sau warm-up. | Throughput, CPU/request, allocation rate, code cache. | GC, heap, CPU/NUMA, container limits. |
| **GC pressure** | Object graph có nhiều reference updates, heap vừa phải. | GC pauses, mutator utilization, heap/RSS. | Live set, allocation rate, GC flags và instrumentation. |
| **Correctness** | Test với reference stores, null, cross-region references, concurrent marking. | Kết quả đúng, không crash/hang/data corruption. | Version test suite và dữ liệu đầu vào. |

Không nên đưa ra kết luận từ một lần chạy, một benchmark phụ thuộc cache OS, hay chỉ một số dòng `-XX:+CITime`. Dùng nhiều lượt, randomize thứ tự điều kiện khi hợp lý, ghi phân phối giá trị và khoảng biến thiên. Đặc biệt xem cùng mức CPU throttling ở container; JIT compiler threads có thể cạnh tranh với application threads.

### 11.3. Hiểu tác động của C2 compilation memory

C2 có những cấu trúc IR/graph và vùng nhớ native dùng trong thời gian biên dịch. Khi barrier không bị mở rộng sớm, bớt node thường làm giảm công việc và footprint **tạm thời** trong compiler. Điều này có thể giúp JVM chịu tải tốt hơn trong các giai đoạn khởi động hoặc khi nhiều method nóng đang được biên dịch.

Tuy nhiên:

- **Heap Java** chứa object của ứng dụng; không trực tiếp giảm chỉ vì C2 IR nhỏ hơn.
- **Metaspace** chứa metadata class; khác compiler graph.
- **Code cache** chứa nmethods/stubs, có thể thay đổi nhưng không theo đúng tỷ lệ với IR.
- **Process RSS** là tổng nhiều vùng nhớ; giảm compiler memory có thể bị những yếu tố khác che lấp.

JEP 475 chủ yếu nhắm chi phí thời gian và memory **của việc biên dịch**, không phải một tối ưu kích thước object như **Compact Object Headers** hoặc giải pháp nạp class như **AOT cache**.

## 12. Kiểm thử tính đúng của G1 barrier trên ứng dụng

Việc chuyển expansion muộn phải giữ các bất biến của collector. Dù nhà phát triển ứng dụng không thể kiểm chứng từng instruction G1 theo mã nguồn, vẫn nên có regression suite đủ mạnh khi nâng JDK:

1. **Ghi đè reference cũ nhiều lần** trong object graph sống lâu: không làm mất các object cần thiết.
2. **Gán `null`, gán lại non-null, ghi vào array/reference field**: các nhánh fast/slow phù hợp.
3. **Các object thuộc nhiều thế hệ/vùng**: tạo và giữ dữ liệu qua nhiều chu kỳ GC, đảm bảo remembered-set/root xử lý đúng.
4. **Chạy đồng thời** với nhiều threads và workload cập nhật tham chiếu thường xuyên; kiểm tra data-race của **ứng dụng** riêng với GC correctness.
5. **Đa dạng collector/heap options** khi dự án hỗ trợ; không mặc định G1 là tốt nhất cho mọi SLA.
6. **Theo dõi crash log, deoptimization, safepoints và GC pauses** trên rollout/canary.

**Không khuyên viết code gọi `System.gc()` trong mỗi lượt benchmark**: nó làm sai mẫu GC bình thường, có thể đổi hoàn toàn nhịp compilation/collection. Dùng workload gần thực tế, heap phù hợp và quan sát collector chạy theo cơ chế thông thường.

### 12.1. Kiểm thử mã máy nếu thật sự cần

Kỹ sư runtime có thể dùng các bản HotSpot thích hợp, JITWatch, JMH `perfasm`, disassembler như `hsdis` hoặc công cụ CPU profiler để khảo sát assembly. Nhưng:

- `javap -c` chỉ disassemble **bytecode JVM** trong file `.class`, **không** cho thấy pre/post-barriers được C2 phát **tại runtime**.
- Disassemble machine code thường cần công cụ hỗ trợ ngoài bản JDK chuẩn, môi trường thích hợp và quyền hệ điều hành.
- Opcode/register/độ dài nhánh phụ thuộc kiến trúc và JDK; không viết unit test yêu cầu một dãy instruction cố định.
- Việc in assembly/compiler trace có chi phí cao, không nên bật đại trà ở production.

Một chương trình có thể có **cùng file `.class`** khi chạy với G1 và ZGC nhưng **machine code khác nhau**, vì barrier là quyết định của runtime/compiler. Đây là khác biệt nền tảng giữa Java bytecode và code do JIT sinh.

## 13. Trạng thái trên JDK 27 và những thay đổi liên quan

**JEP 475 được triển khai từ JDK 24.** Các bản JDK sau tiếp tục thay đổi JVM theo nhiều hướng, nên phải tách đúng nguồn của mỗi cải thiện:

| Khả năng | JEP / thời điểm | Quan hệ với JEP 475 |
|---|---|---|
| **G1 Late Barrier Expansion** | JEP 475, JDK 24 | Tối ưu **khi C2 phát G1 barrier**, giảm IR/compilation overhead. |
| **Compact Object Headers** | JEP 450 experimental 24 → JEP 519 product 25 → JEP 534 mặc định 27 | Giảm **header object** trên heap, không phải thay đổi cùng một cơ chế JIT barrier. |
| **AOT Class Loading & Linking** | JEP 483, JDK 24 và các cải tiến sau | Dùng cache để giảm công việc khởi động/nạp-liên kết; khác compiler barrier expansion. |
| **G1 default trong mọi môi trường** | [JEP 523](https://openjdk.org/jeps/523), JDK 27 | JDK 27 **mặc định chọn G1 kể cả môi trường nhỏ** từng có thể chọn Serial. Vì thế phải biết chính xác GC khi so sánh benchmark. |
| **Các cải tiến khác của G1** | Liên tục trên các JDK mới | Có thể thay đổi card refinement, GC pause, ergonomics, barrier algorithms; không quy hết vào JEP 475. |
| **Virtual threads và structured concurrency** | Virtual threads đã chuẩn từ JDK 21; API khác có trạng thái riêng | Chúng ảnh hưởng concurrency/workload, không phải công tắc bật late expansion. |

Việc JDK 27 dùng G1 mặc định trên nhiều môi trường hơn khiến số ứng dụng hưởng lợi từ các tối ưu G1 có thể thay đổi, nhưng **không tạo một API mới** để lập trình viên gọi barrier. Khi vận hành trên container nhỏ, vẫn đo heap, GC pauses và CPU; G1 không mặc nhiên là collector tối ưu nhất cho **mọi** workload.

### 13.1. Hướng dẫn cấu hình thực tế

**Nên:**

- Dùng JDK đang được dự án hỗ trợ; kiểm chứng chính xác vendor/patch build.
- Đặt `-XX:+UseG1GC` trong benchmark khi cần đảm bảo cùng collector.
- Giữ mặc định HotSpot cho late expansion; không tìm cờ preview/legacy để “bật tính năng”.
- Đo JIT compiler cost bằng `CITime`, JFR và compiler diagnostics có kiểm soát.
- Đo throughput/latency cùng GC logs; so sánh theo cùng CPU, heap, workload.

**Không nên:**

- Khẳng định “JEP 475 giúp ứng dụng nhanh hơn 20%” chỉ vì overhead C2 có thể giảm 10–20% trong thử nghiệm ban đầu.
- Chuyển sang `-Xint` để chứng minh compiler barrier nhanh hơn.
- Dùng `-XX:+UnlockExperimentalVMOptions` hoặc `--enable-preview` để “bật JEP 475”.
- Tắt G1 và đo ZGC/Serial như cùng một thí nghiệm Late Barrier Expansion.
- Sao chép một snippet assembly của JDK 24 và coi đó là chân lý cho JDK 27.

## 14. Chẩn đoán những kết luận sai phổ biến

| Hiện tượng hoặc nhận định | Phân tích đúng | Hướng kiểm tra |
|---|---|---|
| “Số node IR ít hơn nên bytecode nhỏ hơn.” | IR là nội bộ C2, **khác bytecode** trong file class. | So `javap -c` sẽ không tự cho thấy barrier; quan sát JIT/compiler thực. |
| “Compiler nhanh hơn 20% nên request latency cũng nhanh hơn 20%.” | Chi phí compiler chỉ là **một phần** CPU/runtime, có thể chủ yếu ở warm-up. | Đo startup, warm-up, steady-state và p99 riêng. |
| “Late expansion bỏ hết G1 write barrier.” | Barrier **vẫn được sinh** khi collector cần; chỉ dời thời điểm expansion. | Phân tích JEP 475, GC correctness và platform assembler. |
| “Gán null thì không bao giờ có barrier.” | Post-barrier có thể đơn giản, nhưng pre-barrier có thể cần old reference. | Phân biệt SATB/pre và card/post, kiểm thử null assignment. |
| “JEP 475 làm nhỏ Java heap.” | Mục tiêu chính là **C2 compilation cost**, không trực tiếp đổi object layout. | Phân biệt native compiler memory với heap và RSS. |
| “GC pauses giảm vì C2 biên dịch nhanh hơn.” | GC pauses phụ thuộc rất nhiều yếu tố khác; đây là hai chỉ số riêng. | So JFR, GC phases và compiler time độc lập. |
| “Có thể bật early/late bằng cờ chính thức để đo A/B.” | JEP **không giữ early expansion** như chế độ legacy cần thiết. | Không sáng tác cờ JVM; xem docs bản đang dùng. |
| “JDK 27 chạy cùng collector với JDK 24 trong mọi container.” | JDK 27 **G1 default everywhere** theo JEP 523. | Kiểm tra `-XX:+UseG1GC`/GC logs từng run. |
| “JFR không ghi mọi compilation nên C2 không chạy.” | Event thresholds và profile có thể lọc các lần compile nhanh. | Kiểm tra JFR settings, `CITime` và compiler diagnostics. |
| “Vòng lặp store rất nhanh chứng minh barrier đã được tối ưu.” | Store có thể bị loại bỏ/hoãn, dữ liệu nằm trong cache, hoặc workload chưa kích hoạt GC đáng kể. | Đảm bảo observable results, kiểm soát escape, dùng workload thực/JMH. |
| “Trên JDK mới có nhiều lệnh assembler hơn là regression chắc chắn.” | Cần xem hot vs cold code và CPU/runtime; số lệnh không phải metric cuối. | Đo throughput, instruction/cache misses và compiler memory. |
| “Dùng ZGC có được cùng mức giảm 10–20% không?” | Mô hình ZGC đã dùng late expansion từ trước; collector/compiler khác. | Không áp đặt con số của JEP 475 cho ZGC. |
| “Biên dịch nguồn với `--release 24` kích hoạt late expansion.” | `--release` đặt mức **ngôn ngữ/API/bytecode target**, còn late expansion là **runtime HotSpot**. | Chọn JVM phiên bản thực, không chỉ `javac` target. |

## 15. Bài tập tự đánh giá

### Bài 1 — Phân biệt bytecode và machine code

Cho method `source.next = target`. Vì sao `javap -c` không cho thấy G1 SATB/card barrier dù C2 sau đó phát các instruction này? Hãy nêu ba lớp biểu diễn: source Java, JVM bytecode, IR/machine code do HotSpot C2 tạo.

### Bài 2 — Giải thích chi phí compiler

Một phép ghi reference tạo hơn 100 nút IR khi mở rộng barrier sớm. Nếu chương trình có nhiều phép ghi, điều đó ảnh hưởng những pha nào của C2? Hãy phân biệt tổng chi phí compilation với số byte mã máy cuối.

### Bài 3 — Nullness và pre/post-barrier

Cho `node.next = null`. Có thể suy ra mọi barrier đều biến mất không? Giải thích vì sao **pre-barrier** có thể còn phải xử lý old reference, trong khi một số phần post-barrier có thể được bỏ.

### Bài 4 — Benchmark đúng collector

Thiết kế một bảng đo ứng dụng khi nâng JDK 24 lên 27: G1 tường minh, cùng heap/CPU/workload, thu `CITime`, JFR, GC logs, startup và p99. Vì sao không thể dùng riêng kết quả “JDK 27 nhanh hơn” để quy toàn bộ lợi ích cho JEP 475?

### Bài 5 — Đọc kết quả `CompilationMXBean`

Trong `G1BarrierCompileDemo`, nếu `compilerMillisDelta=0` nhưng timed loop chạy nhiều triệu lần, điều gì có thể xảy ra? Gợi ý: nhiều method đã được biên dịch trong warm-up, thời gian còn lại nhỏ hơn độ phân giải thống kê, hoặc JVM không đo như mong đợi.

### Bài 6 — Tối ưu placement mã

Giải thích vì sao đặt đoạn code hiếm chạy vào **stub** có thể giúp instruction cache cho fast path; đồng thời vì sao không thể kết luận **code cache tổng** luôn nhỏ hơn.

### Bài 7 — Kiểm thử tính đúng

Viết kịch bản cập nhật một object graph sống qua nhiều lần G1 collection, bao gồm null writes, non-null writes và references giữa vùng. Cần kiểm tra những bất biến nào của ứng dụng và những dấu hiệu nào của JVM/GC?

### Bài 8 — Quyết định vận hành

Một dịch vụ Java 27 có throughput tốt nhưng startup CPU cao. Bạn có nên tìm cờ để “bật JEP 475” không? Gợi ý: cơ chế đã có trong HotSpot; hãy profile compilation, startup của framework/AOT, class loading, GC và phần I/O trước khi thay đổi JVM flags.

## 16. Kết luận: nên áp dụng kiến thức này ra sao?

**JEP 475 là cải tiến của HotSpot C2/G1 có sẵn từ JDK 24.** Nó giữ barrier ở dạng trừu tượng trong phần lớn pipeline tối ưu rồi sinh mã cụ thể tại code emission. Nhờ không đưa toàn bộ logic barrier vào IR từ sớm, C2 có thể giảm thời gian và bộ nhớ phục vụ biên dịch, trong khi code generator vẫn phải giữ đầy đủ các ràng buộc về thứ tự truy cập bộ nhớ, safepoint và GC correctness.

Khả năng tối ưu **không mất hết**: những dữ kiện như “đối tượng mới tạo”, nullness, compressed references và phân bố fast/slow path vẫn có thể được tận dụng khi phát mã. Nhưng hiệu quả **máy chạy thực tế** phụ thuộc method, compiler, GC, kiến trúc CPU và JDK build; không nên quy tỷ lệ tiết kiệm C2 thành tỷ lệ tăng tốc ứng dụng.

Trên **JDK 27**, G1 đã là GC mặc định trong mọi môi trường theo JEP 523, còn late expansion là một phần triển khai HotSpot, không cần switch preview/experimental. Khi nâng cấp, hãy kiểm chứng **đúng runtime**: `-XX:+UseG1GC` để giữ điều kiện GC rõ ràng, `-XX:+CITime`/JFR để quan sát compilation, compiler/code cache diagnostics khi cần, và load tests/GC logs để bảo vệ SLA. Phân biệt JEP 475 với các thay đổi độc lập như AOT cache, Compact Object Headers và những tối ưu barrier/GC ra đời sau nó.

## 17. Tài liệu chính thức và hướng đọc thêm

1. [OpenJDK — JEP 475: Late Barrier Expansion for G1](https://openjdk.org/jeps/475) — mục tiêu, pipeline C2, giải pháp late expansion, các tối ưu và phương pháp đo.
2. [Oracle Java SE 24 — Significant Changes in JDK 24](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html) — xác nhận JEP 475 được tích hợp ở Java 24.
3. [Oracle JDK 24 — Consolidated Release Notes](https://www.oracle.com/java/technologies/javase/24all-relnotes.html) — vị trí JEP 475 trong các cải tiến runtime/GC của JDK 24.
4. [Inside.java — When Should a Compiler Expand Garbage Collection Barriers?](https://inside.java/2024/02/16/when-should-a-compiler-expand-gc-barriers/) — phân tích thiết kế của kỹ sư C2, lý do IR phình to và trade-off giữa compile time và code quality.
5. [Inside.java — Performance Improvements in JDK 24](https://inside.java/2025/03/19/performance-improvements-in-jdk24/) — thảo luận lợi ích compile-time/memory quan sát của JEP 475.
6. [OpenJDK — JDK-8322295](https://bugs.openjdk.org/browse/JDK-8322295) — issue triển khai JEP 475 và lịch sử thay đổi kỹ thuật.
7. [Oracle JDK 27 — Garbage-First (G1) Garbage Collector](https://docs.oracle.com/en/java/javase/27/gctuning/garbage-first-g1-garbage-collector.html) — mô hình region, card, remembered set và các giai đoạn GC hiện hành.
8. [Oracle JDK 27 — Garbage-First Garbage Collector Tuning](https://docs.oracle.com/en/java/javase/27/gctuning/garbage-first-garbage-collector-tuning.html) — những yếu tố vận hành/GC metrics cần đo độc lập với compiler.
9. [OpenJDK — JEP 523: Make G1 the Default Garbage Collector in All Environments](https://openjdk.org/jeps/523) — thay đổi default GC của JDK 27.
10. [Inside.java — Performance Improvements in JDK 27](https://inside.java/2026/09/28/performance-update-jdk27/) — bối cảnh các cải tiến runtime và benchmark trong JDK 27.
11. [Oracle JDK 27 — `java` Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) — `-XX:+UseG1GC`, `-Xlog:gc*`, chế độ `-Xint/-Xcomp` và logging.
12. [Oracle JDK 27 — `jcmd` Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jcmd.html) — `Compiler.codecache`, `Compiler.queue`, `Compiler.memory` và các diagnostic commands.
13. [Java SE 27 — `CompilationMXBean`](https://docs.oracle.com/en/java/javase/27/docs/api/java.management/java/lang/management/CompilationMXBean.html) — thời gian compilation xấp xỉ và giới hạn khả năng so sánh.
14. [Oracle JDK 27 — Java Flight Recorder](https://docs.oracle.com/en/java/javase/27/jfapi/flight-recorder.html) — quan sát compilation, CPU, GC và các sự kiện JVM.
15. [OpenJDK — JEP 304: Garbage Collector Interface](https://openjdk.org/jeps/304) — nền tảng kỹ thuật để hiểu liên hệ giữa GC barrier và các chế độ compiler.

> **Phạm vi kiểm chứng:** Mọi con số minh họa IR/instruction hoặc ước tính giảm overhead lấy từ tài liệu thiết kế/thử nghiệm JEP 475, **không phải thông số bất biến của HotSpot JDK 27**. Các đoạn code và command giúp học cách kiểm tra; bước viết nội dung STEP 4 chưa bao gồm chạy benchmark trên máy người học hoặc vòng Content QA chuyên môn STEP 6.
