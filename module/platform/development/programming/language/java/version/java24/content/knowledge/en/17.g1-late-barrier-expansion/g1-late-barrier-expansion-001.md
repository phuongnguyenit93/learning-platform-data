# JEP 475: Late Barrier Expansion for G1

> **Chương: Tối ưu barrier của G1 — Java 24.** **JEP 475 — Late Barrier Expansion for G1** được **phát hành chính thức trong JDK 24** (tháng 03/2025). JEP thay đổi cách **HotSpot C2 JIT compiler** triển khai các **garbage-collection barriers** của G1: thay vì mở rộng barrier thành nhiều nút biểu diễn trung gian (*intermediate representation — IR*) ngay khi phân tích bytecode, C2 giữ thông tin cần thiết và chỉ sinh mã barrier cụ thể **ở giai đoạn phát mã máy**. Mục tiêu chính là **giảm công sức biên dịch C2**, đơn giản hóa việc bảo trì HotSpot, đồng thời giữ tính đúng và chất lượng mã máy. Đây là cải tiến **VM implementation**, **không phải preview/incubator** và không yêu cầu ứng dụng đổi Java source hay bật `--enable-preview`. Nguyên tắc tiếp tục hữu ích khi phát triển trên JDK mới, nhưng với môi trường vận hành ngày **29/11/2026**, nên chọn bản JDK còn được bảo trì, chẳng hạn **JDK 25 LTS**, thay cho JDK 24 non-LTS đã qua vòng cập nhật thông thường.

## 1. Bức tranh lớn: G1, mutator và garbage-collection barrier

**G1 (Garbage-First)** là một bộ thu gom rác phân vùng (*region-based*) và theo thế hệ (*generational*) trong HotSpot. Nó chia Java heap thành nhiều regions và chọn các vùng để thu gom nhằm cân bằng throughput, mức sử dụng bộ nhớ và thời gian dừng ứng dụng (*pause time*).

Khi ứng dụng đang chạy và thay đổi tham chiếu giữa các đối tượng, bộ thu gom cần theo dõi một số quan hệ:

- Có những tham chiếu từ **region nằm ngoài tập đang thu gom** đến đối tượng ở **region đang thu gom**.
- Trong lúc **concurrent marking**, ứng dụng có thể cập nhật một field và làm mất tham chiếu cũ mà GC vẫn cần xét.
- Những cấu trúc như **remembered sets** và cơ chế ghi nhận trạng thái đánh dấu cho phép GC truy ra các tham chiếu phù hợp mà không phải quét toàn bộ heap sau từng phép ghi.

Thuật ngữ **mutator** chỉ các thread của ứng dụng thực hiện cấp phát, đọc và ghi trạng thái Java heap.

**GC barrier** là đoạn logic bổ sung do JVM thực hiện quanh một số truy cập bộ nhớ để duy trì các bất biến cho bộ thu gom. Đừng nhầm GC barrier với:

- Lệnh đồng bộ phần cứng (*memory fence*) dùng cho Java Memory Model.
- Intrinsic monitor của `synchronized`.
- API `VarHandle`, `volatile` hay một rào chắn do lập trình viên phải tự gọi.

Ví dụ Java hoàn toàn bình thường:

```java
final class Holder {
    Object reference;
}

static void replace(Holder holder, Object replacement) {
    holder.reference = replacement;
}
```

Việc ghi **tham chiếu đối tượng** vào `holder.reference` có thể cần các bước barrier cho G1. JVM và JIT chịu trách nhiệm chèn mã cần thiết; **người viết ứng dụng không thêm lời gọi barrier** vào chương trình.

## 2. Hai loại write barrier quan trọng của G1

JEP 475 tập trung vào cách **C2 sinh mã cho các write barriers** của G1. Các barrier chỉ thực thi công việc cần thiết khi điều kiện tương ứng được thỏa, không có nghĩa mọi phép ghi reference đều phải chạy trọn bộ xử lý chậm.

| Khái niệm | Thời điểm logic | Mục đích |
| --- | --- | --- |
| **Pre-write barrier** | Trước khi giá trị tham chiếu cũ bị ghi đè | Hỗ trợ cơ chế **SATB** (*Snapshot-At-The-Beginning*) của concurrent marking; ghi nhận tham chiếu cũ trong các điều kiện cần thiết |
| **Reference store** | Chính phép gán `x.f = y` | Ghi tham chiếu mới vào heap |
| **Post-write barrier** | Sau phép ghi tham chiếu | Hỗ trợ **card marking/remembered set** và theo dõi những quan hệ tham chiếu giữa các regions |
| **Slow path** | Chỉ khi kiểm tra nhanh cho thấy phải làm thêm công việc | Ví dụ ghi vào hàng đợi, xử lý card hoặc gọi runtime helper |

Sơ đồ khái niệm cho phép gán:

```text
    oldRef = x.f
         |
    [pre-write barrier]   -- nếu đang đánh dấu và điều kiện áp dụng
         |
        x.f = y
         |
    [post-write barrier]  -- nếu loại phép ghi/vùng tham chiếu cần ghi nhận
         |
    Tiếp tục chương trình
```

**Chính xác phải giữ:** pre-barrier và post-barrier có ràng buộc về **thứ tự tương đối** với phép ghi reference, các thao tác bộ nhớ khác và những **safepoints**. Trì hoãn **thời điểm biên dịch thành mã máy** không cho phép đảo thứ tự những sự kiện này tại runtime.

### Pre-write barrier và SATB

Khi G1 đang thực hiện concurrent marking, giá trị reference **cũ** trước lúc bị ghi đè có thể quan trọng để duy trì ảnh chụp logic đầu chu kỳ đánh dấu (*snapshot at the beginning*). Mã pre-barrier giúp ghi nhận giá trị đó nếu cần.

```java
// Trước đó holder.reference có thể trỏ tới một object khác.
holder.reference = next;
```

Đừng hiểu đơn giản rằng pre-barrier luôn chạy hay luôn enqueue mọi `oldRef`. Hành vi được điều kiện hóa bởi trạng thái marking, nullness và các kiểm tra khác của implementation.

### Post-write barrier và remembered sets

Khi một reference store tạo ra quan hệ giữa những regions có liên quan, G1 có thể cần ghi dấu **card** chứa phép ghi để remembered-set processing có thể tìm lại các tham chiếu từ bên ngoài collection set.

```java
longLivedHolder.reference = newlyAllocatedObject;
```

Đây là mẫu dễ hình dung vì một holder sống lâu có thể trỏ tới đối tượng mới. Tuy nhiên, **mã Java không chứng minh object đang nằm ở generation/region nào**, cũng không bảo đảm mỗi lần store đều gây card update. Cần đo trên HotSpot thực tế thay vì suy đoán chỉ từ tên biến.

### Không phải mọi phép ghi đều cần cùng một barrier

| Ví dụ Java | Có nhất thiết sinh cùng loại barrier G1? | Lý do |
| --- | --- | --- |
| `holder.reference = obj;` | **Có thể** cần write barriers | Ghi một object reference |
| `array[i] = obj;` với `Object[]` | **Có thể** cần write barriers | Ghi reference vào mảng |
| `holder.reference = null;` | Một số bước có thể được rút gọn, nhưng không coi mọi barrier đều mất | Giá trị cũ vẫn có thể quan trọng cho SATB |
| `counter += 1;` với `int` | Không phải reference write barrier theo mô hình đang nói | Phép ghi primitive, không tạo quan hệ đối tượng |
| `new Holder().reference = obj;` | C2 có thể bỏ barrier trong **điều kiện được chứng minh an toàn** | Việc ghi vào đối tượng mới chưa thoát và không có safepoint liên quan có thể không cần toàn bộ barrier |

**Quan trọng:** các quyết định tối ưu diễn ra trong JIT, phụ thuộc kiến trúc, class layout, escape analysis, safepoint và trạng thái heap. Không dựa vào cú pháp Java để khẳng định một barrier luôn được sinh hoặc luôn được xóa.

## 3. “Barrier expansion” là gì?

**Barrier expansion** là việc biến một phép truy cập bộ nhớ có gắn **nghĩa vụ GC** thành chuỗi kiểm tra, nhánh điều kiện, instruction và lời gọi hỗ trợ cần thiết ở tầng machine code.

C2 là compiler tối ưu hóa của HotSpot, thường được dùng khi phương thức trở nên đủ “hot” theo chính sách biên dịch nhiều tầng của JVM. Trong quá trình biên dịch, C2 tạo và tối ưu **IR** — biểu diễn chương trình dưới dạng những nút và quan hệ phụ thuộc.

Hãy tách **ba lớp**:

1. **Java source/bytecode**: `holder.reference = replacement`.
2. **IR của C2**: mô hình các phép truy cập bộ nhớ và dữ liệu phụ trợ cần cho GC.
3. **Machine instructions**: lệnh ghi thực tế, các kiểm tra fast path và mã barrier phụ thuộc CPU.

Câu hỏi thiết kế của JEP 475 là: **nên biến nghĩa vụ GC thành nhiều IR nodes ở thời điểm nào?**

## 4. Cách cũ: early barrier expansion

Ở cơ chế **early expansion** của C2 trước JDK 24, khi bytecode được phân tích thành IR, mã cho G1 barrier được **mở rộng sớm** thành một lượng lớn IR operations:

```mermaid
flowchart TD
    A["Bytecode: ghi reference"] --> B["C2 parse bytecode"]
    B --> C["Mở rộng G1 barrier sớm thành nhiều IR nodes"]
    C --> D["Các tối ưu IR, scheduling, register allocation"]
    D --> E["Sinh machine code gồm store và barrier"]
```

Ưu điểm về lý thuyết:

- C2 có thể nhìn thấy toàn bộ barrier như các phép toán IR thông thường.
- Các phân tích và tối ưu chung của C2 có thể cố gắng rút gọn barrier.
- Implementation barrier dạng IR ít phụ thuộc nền tảng hơn trong phần lớn pipeline.

**Đổi lại**, mỗi barrier có thể làm **phình lớn đồ thị IR** với nhiều nhánh, điều kiện và phụ thuộc bộ nhớ. JEP 475 và nghiên cứu từ nhóm HotSpot ghi nhận một G1 barrier có thể tạo **hơn 100 IR operations** và quy đổi thành cỡ **50 x64 instructions** trong trường hợp được nghiên cứu. Đó là **minh họa độ phức tạp**, không phải hằng số cho mọi barrier/mọi CPU.

Hệ quả của việc phình IR:

- C2 phải phân tích, tối ưu và cấp phát cấu trúc cho nhiều nút hơn.
- Tăng CPU và memory pressure của **JIT compilation**, đặc biệt khi startup/warm-up có nhiều phương thức nóng.
- GC developers phải hiểu sâu chi tiết về C2 để tối ưu barrier.
- Việc duy trì **thứ tự memory operations, safepoints và barrier** trong IR phức tạp có thể gây lỗi khó phát hiện.

**Số liệu tiền đề:** trong thử nghiệm trước khi triển khai JEP, chi phí của early G1 barrier expansion được ước lượng khoảng **10–20% overhead của C2 compiler** tùy workload. **Đó không phải** 10–20% tổng CPU của ứng dụng, cũng không phải bảo đảm throughput tăng 10–20% sau khi nâng JDK.

## 5. Cách mới: late barrier expansion trong JDK 24

**JEP 475** trì hoãn việc sinh mã chi tiết của G1 barrier **đến lúc phát machine code**:

```mermaid
flowchart TD
    A["Bytecode: ghi reference"] --> B["C2 parse thành memory access có metadata GC"]
    B --> C["Tối ưu IR với biểu diễn gọn"]
    C --> D["Instruction selection, scheduling, register allocation"]
    D --> E["Code emission: mở rộng G1 barrier thật"]
    E --> F["Store + barrier fast/slow path"]
```

Ở đây **“late” là thời điểm C2 biến barrier thành mã máy**, **không phải** thay đổi thời điểm thực hiện barrier trong luồng Java. Java Memory Model và các bất biến của G1 vẫn phải đúng.

### Ba giai đoạn kỹ thuật

1. **Trong lúc parse bytecode**, C2 gắn thông tin cần thiết cho GC vào memory access. Thông tin này **không mở rộng thành toàn bộ các nút IR của barrier**, nên các tối ưu chính không cần mang lượng lớn nhánh mã GC.
2. **Khi chọn instructions**, C2 chọn các instruction đặc thù cho platform/collector, trong khi vẫn giữ barrier ở dạng ý định. JVM có thể chuẩn bị **temporary registers** và những ràng buộc mà register allocator cần biết.
3. **Lúc code emission**, các instruction được phát thành machine code thực, **bao gồm** thao tác truy cập bộ nhớ và mã GC barrier liên quan. Có thể tận dụng assembly implementation cho barrier ở bytecode interpreter và các runtime stubs.

So sánh:

| Phương diện | Early expansion trước JDK 24 | Late expansion từ JDK 24 |
| --- | --- | --- |
| Điểm tạo mã barrier chi tiết | Sớm khi C2 xây IR | Muộn khi code emission |
| Kích thước/độ phức tạp IR | Dễ bị phình bởi nhiều nút barrier | Giữ các thông tin barrier dạng gọn |
| Áp lực CPU của C2 | Cao hơn do xử lý IR barrier | Có cơ sở giảm compile time/CPU |
| Tư duy tối ưu | Dựa nhiều vào toàn bộ cơ chế tối ưu của C2 | Kết hợp thông tin C2 với assembly-level optimizations |
| Rủi ro thứ tự memory/safepoint | Phải đảm bảo qua nhiều phép biến đổi IR | Biên rõ hơn giữa tối ưu C2 và phát barrier |
| Code machine cuối | Cần tuân thủ G1 invariants | **Vẫn phải tuân thủ cùng invariants** |
| API Java ứng dụng | Không đổi | Không đổi |
| Hành vi GC về mặt ngữ nghĩa | Có G1 barriers | **Vẫn có G1 barriers** |

### Đừng hiểu “late” là “GC làm việc sau”

Sau JEP 475, nếu một store cần pre-barrier, JVM vẫn phải chạy các thao tác đúng thứ tự **trước** store; nếu cần post-barrier, logic đó vẫn thực thi đúng thứ tự **sau** store. Việc chuyển expansion sang cuối C2 pipeline **không trì hoãn record của GC đến một lần GC khác** và không tự bỏ mọi write barriers.

## 6. Giữ chất lượng machine code: các tối ưu vẫn quan trọng

Một lo ngại hợp lý là **mã barrier không đi qua các lượt tối ưu IR đầy đủ** có thể bị chậm hơn. JEP 475 không đơn giản chép nguyên chuỗi mã dài cho mọi phép ghi; thiết kế vẫn tận dụng thông tin được suy ra trong C2 và xử lý ở code generation.

### 6.1. Bỏ barrier đối với một số writes vào object mới

Khi C2 chứng minh phép ghi vào object mới **không yêu cầu barrier**, chẳng hạn không có safepoint phù hợp giữa allocation và store, code generator có thể bỏ phần barrier không cần thiết.

```java
static Holder create(Object value) {
    Holder result = new Holder();
    result.reference = value;
    return result;
}
```

Đoạn trên là **cơ hội** tối ưu, không bảo đảm chính xác instruction cuối. Inlining, escape analysis và các điều kiện JVM quyết định. Không chủ động sửa nghiệp vụ để “lừa” JIT bỏ barrier.

### 6.2. Dùng nullness khi sinh post-barrier

Nếu compiler biết reference mới **chắc chắn null** hoặc **chắc chắn non-null**, mã kiểm tra có thể rút gọn. Ví dụ:

```java
holder.reference = null;
```

Với null, **post-barrier ghi nhận cross-region reference mới thường không còn cần thiết**, nhưng **pre-barrier vẫn có thể cần** nếu ghi đè reference cũ trong pha concurrent marking. Vì vậy câu nói “gán null không cần barrier” là **sai hoặc thiếu điều kiện**.

Trong một số workload nghiên cứu, việc dựa trên nullness có thể bỏ/simplify tỷ lệ đáng kể post-barriers; đây là đặc điểm của test và implementation, **không phải con số áp dụng cho mọi workload**.

### 6.3. Tránh nén–giải nén oop dư thừa

Khi HotSpot sử dụng **compressed object pointers (compressed oops)**, memory store và barrier có thể cần hai dạng biểu diễn của cùng tham chiếu.

Nếu code generator chỉ nhìn từng bước độc lập, có nguy cơ sinh thêm các thao tác **compress/decompress**. JEP đề cập cơ chế kết hợp instruction để sử dụng lại kết quả nén hoặc tránh phép giải nén thừa, từ đó hạn chế chi phí mà late expansion có thể mang đến.

Tối ưu này phụ thuộc cấu hình compressed pointers và target architecture; không phải API của Java language.

### 6.4. Tách fast path và slow path

Nhiều thao tác barrier bắt đầu bằng **điều kiện kiểm tra nhanh**. Nếu không cần ghi nhận thêm dữ liệu GC thì tiếp tục gần như ngay; trong những trường hợp ít gặp, chương trình mới đi vào **slow path** để gọi runtime helper hoặc làm nhiều công việc hơn.

HotSpot có thể đặt slow path ở **assembly stub** để hạn chế ảnh hưởng tới **code locality và instruction cache** của đường thường chạy.

| Tình huống | Cách tư duy đúng |
| --- | --- |
| Chưa cần kích hoạt barrier | Fast path đi tiếp |
| Cần xử lý phức tạp | Slow path/stub thực hiện đúng công việc |
| Có thể bỏ barrier an toàn | Compiler/code generator có thể lược bỏ |
| Không chứng minh được | **Giữ barrier cần thiết**; correctness ưu tiên hiệu năng |

Điểm chung: mục tiêu không phải “xóa G1 barriers”, mà là **đưa việc phát barrier về vị trí dễ quản lý và ít gây chi phí cho C2**, trong khi chất lượng machine code vẫn tốt.

## 7. Phạm vi tác động: khi nào người dùng có thể nhận thấy?

JEP 475 hướng tới **G1 + HotSpot C2**. Với các workload thường xuyên làm nóng hoặc sinh nhiều phương thức Java, compile overhead có thể đáng kể hơn so với những ứng dụng gần như không có biên dịch lại sau startup.

| Tình huống | Kỳ vọng hợp lý | Điều không nên suy đoán |
| --- | --- | --- |
| Ứng dụng có nhiều phương thức nóng | Có cơ hội giảm CPU/thời gian biên dịch của C2 | Mọi method biên dịch nhanh hơn |
| Container khởi động nhiều replica | Có thể giảm áp lực compile CPU/memory trong warm-up | Startup chắc chắn nhanh hơn một tỷ lệ cố định |
| JVM sống lâu, steady-state ổn định | Có thể giảm tổng overhead biên dịch khi code nóng xuất hiện | Throughput hoặc GC pause tự động tăng mạnh |
| Rất nhiều reference writes | G1 vẫn phải duy trì đúng barrier logic | Barriers không còn tồn tại |
| Workload chủ yếu primitive arithmetic | Ít liên quan trực tiếp tới G1 reference barriers | JEP 475 sẽ tăng tốc phép nhân số |
| JVM đang dùng ZGC/Parallel GC | JEP G1 này không phải cơ chế tối ưu tương ứng của collector đó | Đổi GC là bật tính năng tương tự |
| Interpreter/C1-only workload | Thay đổi trực tiếp trong C2 không phải đường tác động chính | Có lợi ích như khi C2 hoạt động |

**JEP 475 là thay đổi implementation được phát hành**. Không có một flag công khai cho ứng dụng như `-XX:+EnableJEP475` hoặc `--enable-preview`. Cũng không nên dùng các cờ phát triển, cờ đã bỏ hoặc tên flag đoán ra để “bật lại early expansion”.

### Không tự động thay collector

HotSpot thường chọn G1 theo defaults trong nhiều môi trường server, nhưng **không được đoán** collector đang thực sự dùng:

```sh
java -XX:+UseG1GC -version
```

`-XX:+UseG1GC` chọn G1 rõ ràng cho các phép thử tương đương. Trong production, vẫn cân nhắc pause-time SLO, footprint, yêu cầu low-latency, heap size và collector phù hợp; JEP 475 **không phải lý do duy nhất** để chọn G1 thay ZGC hoặc Parallel GC.

## 8. Ví dụ Java: workload ghi nhiều object references

Mục đích ví dụ là có **một ứng dụng Java xác định**, thực hiện nhiều reference stores để đo CPU/JIT, GC và throughput trên các JDK khác nhau. Nó **không trực tiếp đếm số lần barrier hoặc chứng minh mọi store gây card marking**.

Tạo `G1BarrierWorkload.java`:

```java
public final class G1BarrierWorkload {
    private static final int SLOT_COUNT = 1 << 14;

    private static final class Slot {
        Object value;
    }

    private record Payload(int id) {}

    private static final Slot[] SLOTS = new Slot[SLOT_COUNT];
    private static volatile long publishedChecksum;

    static {
        for (int i = 0; i < SLOTS.length; i++) {
            SLOTS[i] = new Slot();
        }
    }

    // Workload ghi reference vào các holder tồn tại qua nhiều lượt lặp.
    // Không bảo đảm chúng đã được promote sang old generation.
    private static long exercise(int operations) {
        long checksum = 0;

        for (int i = 0; i < operations; i++) {
            int index = (i * 31) & (SLOT_COUNT - 1);
            Slot slot = SLOTS[index];

            Object previous = slot.value;
            slot.value = new Payload(i); // Reference store điển hình.

            // Đọc thỉnh thoảng để kết quả không chỉ là các stores bỏ qua.
            if ((i & 1023) == 0 && previous instanceof Payload old) {
                checksum += old.id();
            }
        }

        publishedChecksum = checksum;
        return checksum;
    }

    public static void main(String[] args) {
        int operations = args.length == 0
                ? 2_000_000
                : Integer.parseInt(args[0]);

        if (operations < 1) {
            throw new IllegalArgumentException("operations phải > 0");
        }

        // Khởi động sơ bộ, không phải warm-up chuẩn cho benchmark.
        exercise(Math.min(operations, 100_000));

        long start = System.nanoTime();
        long checksum = exercise(operations);
        double elapsedMs = (System.nanoTime() - start) / 1_000_000.0;

        System.out.printf(
                "operations=%d, checksum=%d, sink=%d, elapsedMs=%.3f%n",
                operations, checksum, publishedChecksum, elapsedMs);
    }
}
```

Compile từ mã **không dùng tính năng preview**:

```sh
javac --release 24 G1BarrierWorkload.java
java -XX:+UseG1GC G1BarrierWorkload 2000000
```

Hoặc trên JDK 25 trở lên:

```sh
javac --release 25 G1BarrierWorkload.java
java -XX:+UseG1GC G1BarrierWorkload 2000000
```

**Không kỳ vọng một con số elapsedMs cố định.** Thời gian của chương trình trên bao gồm allocation, khởi tạo class, xử lý loop, GC, các tier biên dịch và tải máy; chỉ là một phép đo khám phá, **chưa phải microbenchmark hợp lệ** để định lượng lợi ích JEP 475.

### Vì sao không dùng việc chạy một lần để kết luận?

- Chạy lần đầu bao gồm **class loading và JIT warm-up**, chưa đạt steady state.
- Các phiên bản JDK có **nhiều thay đổi khác ngoài JEP 475**.
- `System.nanoTime` không tách được compile time và GC pause time.
- Scheduler, CPU frequency scaling và container CPU quota có thể làm biến động kết quả.
- Số object thực sự được giữ sống và quan hệ old-to-young **phụ thuộc GC**; source không chứng minh tần suất pre-/post-barrier.
- JIT có quyền tối ưu code mà không vi phạm semantics; không mặc định số phép store trong source bằng số máy instructions tương ứng.

**Bản chất phép thử:** một môi trường có tham chiếu ghi chồng lên object đã có; thích hợp để khám phá hành vi, nhưng cần thêm JFR/GC logs và đối chứng để kết luận về compiler.

## 9. Đo compile overhead bằng JFR, không nhầm với GC time

### Cấp 1: xác nhận JDK, collector và ứng dụng

```sh
java --version
javac --version

java -XX:+UseG1GC -Xms512m -Xmx512m G1BarrierWorkload 2000000
```

Khi so hai JDK, giữ workload input, heap, CPU, OS, JDK vendor và các lựa chọn có ảnh hưởng JIT/GC gần nhất có thể.

### Cấp 2: lấy GC logs

```sh
java -XX:+UseG1GC -Xms512m -Xmx512m \
     -Xlog:gc*:file=g1-workload.log:time,uptime,level,tags \
     G1BarrierWorkload 2000000
```

Đọc:

- Số lần và loại GC pauses.
- Thời lượng GC pauses và sự thay đổi heap used-before/after.
- Thông tin phase/region khi tăng mức logging nếu cần.
- Có hay không các dấu hiệu bất thường như Full GC, evacuation failure hoặc heap pressure.

**Giới hạn:** GC logs quan sát hoạt động của collector, **không trực tiếp đo** việc C2 xử lý bao nhiêu IR nodes hoặc mất bao lâu để expand barrier.

### Cấp 3: đo JIT/compiler bằng Java Flight Recorder

```sh
java -XX:+UseG1GC -Xms512m -Xmx512m \
     -XX:StartFlightRecording=filename=g1-c2.jfr,settings=profile,dumponexit=true \
     G1BarrierWorkload 2000000

jfr summary g1-c2.jfr

jfr print --events jdk.Compilation,jdk.CompilerStatistics,jdk.CodeCacheStatistics \
    g1-c2.jfr
```

Các sự kiện JFR hữu ích:

| Sự kiện | Ý nghĩa đo |
| --- | --- |
| `jdk.Compilation` | Một số thông tin về các method được biên dịch, duration, compiler và mức biên dịch |
| `jdk.CompilerStatistics` | Số lượng compiled methods, thời gian compiler tổng, thống kê code size hoặc compilation failures theo schema của runtime |
| `jdk.CodeCacheStatistics` | Sử dụng code cache khi chương trình chạy |
| `jdk.GarbageCollection` | Hoạt động GC để đối chiếu thời gian/áp lực thu gom |

**Chú ý:** cấu hình `settings=profile` và ngưỡng sự kiện quyết định loại sự kiện xuất hiện. Không phải mọi JDK/vendor giữ nguyên fields hoặc tần suất, và một workload quá ngắn có thể không phát đủ chu kỳ. Hãy kiểm tra bằng `jfr summary` và đối chiếu event schema của đúng runtime.

### Cấp 4: log hoạt động compiler, khi thật sự cần

```sh
java -XX:+UseG1GC -XX:+PrintCompilation G1BarrierWorkload 2000000
```

`-XX:+PrintCompilation` hiển thị những phương thức được HotSpot biên dịch và các tầng biên dịch liên quan. **Nó không đo trực tiếp tổng CPU cost cho từng barrier**.

Để chẩn đoán sâu:

```sh
java -XX:+UseG1GC \
     -XX:+UnlockDiagnosticVMOptions \
     -XX:+LogCompilation \
     -XX:LogFile=hotspot-compilation.log \
     G1BarrierWorkload 2000000
```

`LogCompilation` tạo log compiler có thể lớn và ảnh hưởng overhead; nên sử dụng **có chủ đích trên môi trường kiểm thử**, không tự bật toàn bộ trong production.

**Thứ tự ưu tiên khi quan sát JEP 475:** compiler/JFR stats → warm-up latency → throughput/CPU của ứng dụng → GC logs → code cache/assembly khi cần. GC logs là dữ liệu bổ trợ, không phải thước đo duy nhất.

## 10. Một thiết kế benchmark đúng hơn

Nếu muốn so sánh JDK 23 và JDK 24 để tìm tín hiệu JEP 475:

1. **Dùng cùng ứng dụng và artifact** (có thể biên dịch một lần bằng JDK 23 với `--release 23` rồi chạy class file trên cả JDK 23 và JDK 24).
2. Chọn **cùng nhà cung cấp nếu có**, cùng OS/arch/hardware, container limits và phiên bản hệ điều hành.
3. Ép **G1** bằng `-XX:+UseG1GC`, giữ heap flags và các JVM flags khác tương đương.
4. Chạy **nhiều JVM forks**, phân biệt **startup/warm-up** với **steady state**; không trộn các lần chạy đầu và lần chạy nóng.
5. Thu thập **JFR compiler time**, compilation count, p95/p99 latency, CPU/GC metrics và throughput.
6. Dùng **JMH** cho kernel nhỏ hoặc harness tải đại diện nếu đo ứng dụng nhiều thread.
7. So độ biến động và khoảng tin cậy; không tuyên bố một thay đổi chỉ vì sai khác 1–2% dưới nhiễu đo.
8. **Ghi rõ giới hạn quy kết:** JDK 24 có nhiều thay đổi khác. A/B theo release có thể cho thấy hiệu ứng **tổng thể của nâng JDK**, không chứng minh JEP 475 là nguyên nhân duy nhất.
9. Muốn quy kết đúng JEP, cần **hai HotSpot builds có cùng codebase và phần thay đổi khác được kiểm soát**, hoặc benchmark/compiler analysis chuyên biệt từ nhóm phát triển HotSpot.

### Hai cách đo dễ bị đánh đồng

| Đo gì? | Dữ liệu gợi ý | Ý nghĩa |
| --- | --- | --- |
| **Thời gian/CPU của compiler C2** | JFR CompilerStatistics, profiling HotSpot, compiler logs | Gần trực tiếp với mục tiêu JEP 475 |
| **Tổng startup/warm-up latency** | End-to-end timing, latency đến trạng thái ready | Có thể hưởng lợi nhưng còn class loading, AOT, I/O, init |
| **Steady-state throughput** | JMH/application load test | Có thể tăng/giảm tùy machine code và GC overhead thực |
| **GC pause time** | `-Xlog:gc*`, JFR GC events | Phản ánh G1 policy/allocation pressure; **không đồng nhất JIT barrier expansion** |
| **Code cache/compiled size** | JFR CodeCacheStatistics | Kiểm chứng mục tiêu giữ code size, nhưng có nhiều yếu tố khác |
| **Compiler memory footprint** | RSS, JFR/Native Memory Tracking khi được cấu hình | Hữu ích cho build JVM trong container; đo có kiểm soát |

JEP 475 đặt mục tiêu **giảm chi phí C2 và giữ chất lượng machine code**. Nó không phải một công tắc để chọn **GC pause time thấp hơn** và không nên được đánh giá chỉ bằng pause tối đa.

## 11. Các con số trong tài liệu: hiểu đúng nguồn và đơn vị

| Con số được nhắc tới | Nguồn/ngữ cảnh | Cách hiểu đúng |
| --- | --- | --- |
| **10–20%** | Thử nghiệm trước JEP về overhead của **early G1 barrier expansion đối với C2 compilation** | **Không phải** 10–20% throughput hoặc GC pause reduction |
| **Hơn 100 IR operations** | Phân tích một G1 barrier trong C2 IR trước đó | Minh họa cấu trúc phức tạp, không là giá trị cố định của mọi barrier |
| **Khoảng 50 x64 instructions** | Ví dụ đánh giá machine code trên x64 | Phụ thuộc tình huống, fast/slow path và target CPU |
| **Giảm thời gian và bộ nhớ JIT khi startup/warm-up** | Inside Java — tổng hợp cải tiến JDK 24 | Hướng lợi ích được quan sát; **không áp tỷ lệ chung** cho mọi hệ thống |

Trên một hệ thống CPU-bound thuần primitive arithmetic hoặc bị giới hạn I/O, ảnh hưởng của compiler barriers có thể rất nhỏ. Trên ứng dụng có nhiều Java methods được C2 biên dịch trong giai đoạn warm-up, lợi ích có thể dễ quan sát hơn. **Không đưa số phần trăm từ JEP vào bảng SLA ứng dụng khi chưa benchmark.**

## 12. Thứ tự memory access, safepoints và tính đúng

Chuyển barrier expansion đến code emission nghe có vẻ đơn giản, nhưng GC phải giữ bất biến quan trọng.

Ví dụ:

```java
static void update(Holder h, Object next) {
    Object before = h.reference;
    h.reference = next;
    audit(before);
}

static void audit(Object value) {
    // Phương thức giả định phục vụ nghiệp vụ;
    // không phải GC barrier.
}
```

Một C2 compiler tối ưu hóa có thể inline, loại bỏ hoặc sắp xếp các lệnh dựa trên luật Java. Tuy nhiên, **GC barriers cần thấy đúng thông tin trước/sau phép ghi**. Nếu pre-barrier bị dời sau khi reference cũ đã bị mất, concurrent marking có thể bỏ sót đối tượng. Nếu post-barrier bị mất hoặc đưa sai chỗ, remembered-set tracking có thể sai.

Ngoài memory operations, **safepoint** cũng quan trọng: JVM có thể dừng thread để thực hiện một số công việc quản lý heap. JEP 475 nhấn mạnh **duy trì thứ tự** giữa các thao tác bộ nhớ, safepoints và barriers.

**Vì vậy:**

- Late expansion **không xóa trách nhiệm của GC**.
- Các phép biến đổi trước code emission phải giữ đủ **metadata GC**.
- Code generator phải phát đúng thứ tự và điều kiện fast/slow paths.
- Mục tiêu là tính đúng **trong mọi tier và kiến trúc được hỗ trợ**, không chỉ chạy được một benchmark.
- Người viết Java không cần và không được tự quản lý ordering của barrier.

## 13. Khác biệt giữa C2, C1, interpreter và collector

| Thành phần | Liên quan trực tiếp JEP 475? | Ghi chú |
| --- | --- | --- |
| **HotSpot C2** | **Có — trung tâm JEP** | JEP thay đổi thời điểm mở rộng G1 barriers khi C2 phát mã |
| **HotSpot C1** | Không phải đối tượng chính của JEP | C1 vẫn có đường implementation/barrier tương ứng |
| **Bytecode interpreter** | Không phải nơi thay đổi pipeline C2 | G1 đã có assembly-level barriers được tái sử dụng |
| **G1 collector** | Có — GC whose barriers are generated | Tính đúng remembered sets và concurrent marking vẫn giữ |
| **ZGC** | Không được “chuyển sang G1” bởi JEP 475 | ZGC đã có hướng late barrier expansion riêng từ các bản JDK trước |
| **Parallel GC** | Không phải G1 barrier model | Không được suy mức cải thiện từ JEP 475 |
| **Java language/compiler `javac`** | Không đổi cú pháp/bytecode requirements | Mã nguồn ứng dụng không dùng API mới |
| **AOT/CDS** | Cơ chế khác | Có thể cùng ảnh hưởng startup, nhưng không phải JEP 475 |

**Không nhầm `barrier` với `synchronized`:** JEP 491 trong JDK 24 cải tiến pinning khi virtual thread bị chặn trong Java monitor, hoàn toàn khác G1 write barriers của JEP 475. Hai JEP có thể cùng cải thiện vận hành JVM nhưng xử lý **hai đường thực thi khác nhau**.

## 14. Những tối ưu và giới hạn vẫn còn phù hợp trên JDK mới

Tính đến JDK 25–27, JEP 475 là một phần của lịch sử tiến hóa **HotSpot/G1 đã được phát hành**, không phải preview cần kích hoạt. Những hiểu biết vẫn có ích:

- Khi Java heap chứa nhiều **reference stores**, GC có thêm công việc ghi nhận để bảo vệ tính đúng của collection.
- **JIT overhead** là một thành phần riêng của chi phí JVM, không chỉ nhìn GC pauses.
- Một tối ưu compiler có thể cải thiện **warm-up time và memory footprint của compiler** mà không thay đổi rõ rệt throughput dài hạn.
- Nền tảng CPU, cấu hình compressed oops, tiered compilation và collector là những yếu tố quan trọng.
- **Đo đúng nhóm metric** giúp tránh gán công lao hoặc lỗi sai cho một JEP.
- Khi chọn bản JDK, **bản vá bảo mật và SLA hỗ trợ** quan trọng hơn việc giữ nguyên JDK 24 để tìm cách bật một tối ưu đã tích hợp.

### Các việc không nên làm

- Không thử thêm `-XX:+EnableLateG1BarrierExpansion` hay các cờ không được tài liệu hóa — **không có cờ sản phẩm như vậy trong JEP**.
- Không giữ tham số `-XX:...` từ bản experimental/debug HotSpot cũ như một hướng dẫn cho production.
- Không suy rằng `-XX:+UseG1GC` tự làm thời gian GC dừng ngắn hơn mọi collector.
- Không so JDK 23/24 chỉ bằng một lần chạy và khẳng định JEP 475 làm ứng dụng nhanh thêm 20%.
- Không dùng `-XX:+PrintAssembly` để hướng dẫn cho người học mới trừ khi thật sự có build HotSpot/JIT và disassembler hỗ trợ, vì đây là chẩn đoán thấp tầng.
- Không xem `-Xlog:gc*` là số đo trực tiếp kích thước IR hoặc codegen overhead.

## 15. Ma trận kiểm thử sau khi nâng HotSpot/JDK

| Test | Mục tiêu | Kết quả cần bảo đảm |
| --- | --- | --- |
| Khởi động dịch vụ bằng G1 | Xác nhận runtime và collector | JVM lên, đúng JDK vendor/patch, không có cờ cũ gây lỗi |
| Smoke test nghiệp vụ | Chức năng không đổi | Reference writes, collection, retrieval đúng |
| Stress reference graph | Tạo nhiều liên kết/ghi đè tham chiếu | Không mất dữ liệu, không crash/hang, kiểm tra kết quả |
| GC dưới áp lực heap | Allocation churn, heap nhỏ có kiểm soát | Không OOME bất ngờ, GC logs có thông tin cần chẩn đoán |
| JFR compiler statistics | Xác định hiệu ứng trên JIT | Compilation count/time và code cache theo workload |
| Repeated startup/warm-up | Quan sát latency và footprint | Có nhiều lần lặp, số liệu biến động hợp lý |
| Long-running throughput | Kiểm tra mã machine đã tối ưu | Throughput/p99 không bị regression |
| Nền tảng khác nhau | x64, AArch64, JVM builds được dùng | Không dựa vào codegen của một CPU |
| So với baseline | JDK 23/24 nếu cần điều tra | Cùng input/hardware, nêu các thay đổi đồng thời |
| Upgrade lên JDK 25 LTS+ | Chọn bản còn hỗ trợ | Rebuild/retest, metrics và bảo mật đáp ứng yêu cầu |

Nếu phát hiện lỗi/crash nghi do GC/compiler, thu thập **hs_err_pid***, GC logs, JFR, JDK vendor/build, command line và một bộ dữ liệu tái hiện nhỏ. **Không tự tắt barrier** như một workaround: đó là cơ chế giữ tính đúng của GC.

## 16. Đối chiếu JEP 475 với các khả năng Java 24 khác

| Tính năng | Mục tiêu | Trạng thái trong Java 24 | Quan hệ với JEP 475 |
| --- | --- | --- | --- |
| **JEP 475** | Giảm overhead G1 barriers trong C2 JIT bằng late expansion | **Chính thức, VM implementation** | Chủ đề bài |
| **JEP 483 — AOT Class Loading & Linking** | Giảm công việc class loading/linking lúc startup | Chính thức, sử dụng cơ chế AOT cache | Khác giai đoạn và nguồn overhead |
| **JEP 450 — Compact Object Headers** | Giảm kích thước object headers | **Experimental** trong Java 24 | Thay đổi object layout, không phải late barrier expansion |
| **JEP 491 — Synchronize Virtual Threads without Pinning** | Giảm carrier pinning do monitor | Chính thức | Khác với GC barrier |
| **JEP 490 — Remove Non-Generational ZGC** | Đơn giản hóa biến thể ZGC | Chính thức | Collector khác, không phải G1 |
| **JEP 485 — Stream Gatherers** | Thêm intermediate operations cho Stream | **Final Java 24** | API thư viện, không liên quan cách G1 codegen |
| **JEP 484 — Class-File API** | Đọc/sinh/transform class files | **Final Java 24** | Làm việc với bytecode, không phải G1 barrier |
| **JEP 489 — Vector API** | Biểu diễn SIMD | **Incubator** | Không phải cải tiến GC/compiler barrier này |
| **JEP 493 — Linking Runtime Images without JMODs** | Giảm dữ liệu JDK cần phân phối | Build-time option | Khác với C2 JIT trong ứng dụng |

Bài học quan trọng khi đọc release notes: **“Java 24 có cải tiến hiệu năng” không đồng nghĩa mọi cải tiến cần cùng cách bật hoặc cùng cách benchmark**. JEP 475 không cần preview/module option; Vector API là incubator; AOT cần quy trình/flags riêng; Class-File API đã final; compact headers Java 24 là experimental.

## 17. Câu hỏi kiểm tra kiến thức

**Câu 1.** JEP 475 có xóa G1 pre-write và post-write barriers không?

**Không.** Nó thay đổi **thời điểm C2 mở rộng logic barrier thành mã máy**, trong khi GC vẫn cần ghi nhận tham chiếu đúng quy tắc.

**Câu 2.** Tại sao cùng một phép gán reference có thể làm C2 chậm hơn khi dùng early expansion?

Vì barrier có thể được biểu diễn thành **nhiều IR nodes** với các điều kiện và nhánh, làm tăng công việc của những pha tối ưu C2. Late expansion giữ biểu diễn gọn lâu hơn.

**Câu 3.** Con số “10–20% overhead” trong tài liệu JEP liên quan metric nào?

Liên quan **overhead của C2 compilation** trong những thử nghiệm nghiên cứu, **không phải** phần trăm giảm GC pause hay mức tăng throughput của mọi ứng dụng.

**Câu 4.** Nếu `holder.reference = null`, có thể bỏ mọi barrier không?

**Không được khẳng định như vậy.** Post-barrier có thể bỏ khi reference mới null, nhưng pre-barrier SATB có thể cần ghi nhận **reference cũ** trong concurrent marking.

**Câu 5.** Để tìm hiệu ứng của JEP 475 nên nhìn số liệu nào trước?

Nên quan sát **JFR compiler time/count và warm-up**, sau đó throughput và GC logs như các metric liên quan. Chỉ nhìn GC pause là không đủ.

**Câu 6.** Dùng lệnh `java --enable-preview ...` có bật JEP 475 không?

Không. JEP 475 là thay đổi **HotSpot/C2 đã tích hợp từ Java 24**, không phải một preview API.

## 18. Checklist triển khai và quan sát

- [ ] Chạy trên bản HotSpot/JDK có **JEP 475 từ Java 24**; chọn vendor/patch còn được bảo trì.
- [ ] Xác nhận collector thực sự là **G1** trong phép đo.
- [ ] Không thêm cờ preview hoặc flag không có thật để bật late expansion.
- [ ] Phân biệt **pre-write SATB**, **post-write card/remembered set** và bản thân reference store.
- [ ] Hiểu **late compilation** khác với **thực thi barrier muộn**.
- [ ] Không gọi GC barrier là monitor/memory fence.
- [ ] Đã kiểm thử tính đúng nghiệp vụ với những thao tác ghi đè reference và heap stress.
- [ ] Có số liệu **JFR compiler statistics**, không chỉ GC pause logs.
- [ ] So cùng workload, Java artifact, CPU/OS, heap và JVM flags qua nhiều lần chạy.
- [ ] Đánh giá cả startup, warm-up, compiler CPU/memory, throughput, p95/p99 và code cache.
- [ ] Không suy hệ số tăng tốc ứng dụng từ số liệu 10–20% C2 overhead ở JEP.
- [ ] Khi nâng JDK, tái kiểm thử vì có thể có thêm nhiều JIT/GC improvements khác.
- [ ] Khi có security patch JDK, triển khai theo quy trình nâng cấp và giữ dữ liệu benchmark nền.

**Kết luận:** **JEP 475 là tối ưu đường biên giữa G1 garbage collector và HotSpot C2 compiler**. Đưa G1 barrier expansion tới **code emission** giảm áp lực tạo/tối ưu IR, giúp C2 đơn giản và dễ bảo trì hơn mà vẫn phải giữ **GC invariants**. Với người dùng Java, phần lớn cải tiến là **tự động**, điều quan trọng là **chọn JDK phù hợp, đo compile overhead và hiệu năng thực tế** — không thêm cấu hình không cần thiết hoặc nhầm JEP này với một cách thay đổi hành vi Java.

## Tài liệu tham khảo

- [JEP 475 — Late Barrier Expansion for G1](https://openjdk.org/jeps/475) — nguồn thiết kế, mục tiêu, mô hình early/late expansion, ràng buộc thứ tự và các tối ưu.
- [Oracle — Significant Changes in JDK 24](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html) — ghi nhận JEP 475 là cải tiến hiệu năng chính thức từ JDK 24.
- [Inside Java — Performance Improvements in JDK 24](https://inside.java/2025/03/19/performance-improvements-in-jdk24/) — mô tả lợi ích về C2 compilation time và memory khi startup/warm-up.
- [Roberto Castañeda Lozano — When Should a Compiler Expand Garbage Collection Barriers?](https://robcasloz.github.io/blog/2024/02/14/when-should-a-compiler-expand-garbage-collection-barriers.html) — diễn giải chi phí IR/barrier và trade-off early/late expansion.
- [JDK-8322295 — JEP 475 tracking](https://bugs.openjdk.org/browse/JDK-8322295) — mã issue theo dõi triển khai tính năng.
- [Oracle Java 25 — G1 Garbage Collector](https://docs.oracle.com/en/java/javase/25/gctuning/garbage-first-g1-garbage-collector1.html) — cơ chế region/remembered set và các bước GC.
- [Oracle Java 27 — G1 Garbage Collector](https://docs.oracle.com/en/java/javase/27/gctuning/garbage-first-g1-garbage-collector.html) — đối chiếu hướng dẫn G1 trên JDK mới.
- [Oracle Java 25 — G1 Garbage Collector Tuning](https://docs.oracle.com/en/java/javase/25/gctuning/garbage-first-garbage-collector-tuning.html) — các metric GC, pause và cấu hình chẩn đoán hiện hành.
- [Oracle JDK 24 — `java` Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html) — `-XX:+PrintCompilation`, `-XX:+LogCompilation` và JFR options.
- [Oracle JDK 24 — `jfr` Tool](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jfr.html) — đọc và xuất JFR events.
- [JEP 483 — Ahead-of-Time Class Loading & Linking](https://openjdk.org/jeps/483) — phân biệt AOT cache/startup với G1 C2 barrier expansion.
- [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) — đối chiếu vòng đời và cập nhật bảo mật của JDK.
