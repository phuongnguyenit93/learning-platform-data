# Thời điểm mở rộng barrier trong pipeline C2 trước và sau thay đổi

> **Module:** `JAVA_VERSION_JAVA24` · **Chương:** Tối ưu barrier của G1.
>
> **Mục tiêu:** xác định đúng nơi C2 mở rộng các GC barrier trước JDK 24 và từ JDK 24; giải thích vì sao để muộn đến *code emission* giảm chi phí biên dịch mà vẫn giữ ngữ nghĩa G1; phân biệt tối ưu compiler với thời gian GC và hiệu năng ứng dụng; biết cách đo, kiểm thử và vận hành trên JDK mới.

**Trạng thái tính năng (29/11/2026):** **JEP 475 — Late Barrier Expansion for G1** đã được tích hợp vào **JDK 24** như một **thay đổi triển khai HotSpot/C2**, không phải API preview, incubator hay cú pháp Java mới. Cơ chế này còn phù hợp khi chạy JDK 25–27. Ứng dụng thông thường **không cần đổi source, không cần `--enable-preview` và không cần một flag riêng để “bật JEP 475”**. Các ví dụ về *early expansion* chỉ được dùng để hiểu đường xử lý **trước thay đổi**, không phải hướng dẫn cấu hình lại JVM hiện nay.

**Điểm quan trọng:** “Barrier expansion” ở đây là **biến một thao tác barrier GC trừu tượng thành mã máy thực hiện barrier**; không phải “mở rộng vùng heap”, không phải `synchronized`, và cũng không phải **GC pause**. JEP 475 dịch chuyển công việc trong **pipeline tối ưu của trình biên dịch JIT C2**, không xóa G1 write barrier hay thay đổi cách Java đồng bộ hóa bộ nhớ.

## 1. G1 cần barrier để làm gì?

HotSpot **G1 (Garbage-First Garbage Collector)** quản lý heap theo các **region** và có cơ chế đánh dấu/thu gom đồng thời với chương trình. Để biết những tham chiếu quan trọng mà application vừa thay đổi, collector cần hợp tác với mã đang chạy (*mutator*). **GC barrier** là những đoạn mã bổ sung quanh một số lần đọc/ghi vào bộ nhớ nhằm duy trì thông tin phục vụ GC.

Ví dụ mã Java rất bình thường:

```java
class Node {
    Node next;
}

static void link(Node head, Node tail) {
    head.next = tail;
}
```

Câu `head.next = tail` là một **reference store**: thay tham chiếu trong một field của đối tượng. Khi chạy với G1, mã máy thực hiện store này có thể cần thêm logic cập nhật thông tin đánh dấu hoặc remembered sets. **Không phải mọi store đều dẫn đến toàn bộ barrier code chạy**, vì JVM có nhiều fast-path và điều kiện loại trừ.

### 1.1. Pre-barrier và post-barrier của G1

| Thành phần | Vị trí logic | Mục đích chính | Lưu ý |
| --- | --- | --- | --- |
| **Pre-write barrier** (SATB) | Trước khi giá trị tham chiếu cũ bị ghi đè | Hỗ trợ *Snapshot-At-The-Beginning* trong quá trình concurrent marking: bảo toàn thông tin cần thiết về tham chiếu cũ | Chỉ làm phần việc cần thiết khi đánh dấu liên quan đang hoạt động; có fast path |
| **Post-write barrier** | Sau khi ghi tham chiếu mới | Cập nhật tracking các tham chiếu giữa region/remembered sets thông qua card marking và thông tin liên quan | Có thể bỏ qua/đơn giản hóa khi biết giá trị null, không có cross-region cần ghi nhận, v.v. |

Mô hình ý nghĩa, **không phải assembler hay thuật toán G1 hoàn chỉnh**:

```text
oldReference = object.field
       │
       ├── [G1 pre-barrier nếu cần]
       │       └── ghi nhận thông tin tham chiếu cũ cho concurrent marking
       │
object.field = newReference       ← Java reference store
       │
       └── [G1 post-barrier nếu cần]
               └── card/remembered-set information cho G1
```

**Không được loại bỏ barrier chỉ để giảm thời gian chạy.** G1 dựa vào các bất biến của metadata để đánh dấu và theo dõi tham chiếu. Mọi tối ưu compiler được phép *lược bỏ barrier thật sự không cần thiết* hoặc *chọn fast path* phải chứng minh tương đương ngữ nghĩa; đó là trách nhiệm của HotSpot, không phải một thủ thuật ở mã ứng dụng.

### 1.2. Phân biệt barrier GC với các loại “barrier” khác

- **GC barrier**: duy trì metadata cho collector quanh các truy cập heap.
- **Memory fence / memory-order barrier**: ràng buộc việc sắp thứ tự hoặc khả năng quan sát bộ nhớ theo kiến trúc CPU và Java Memory Model.
- **Synchronization barrier / `synchronized`**: khái niệm khóa/đồng bộ hóa giữa các thread.
- **Safepoint**: điểm mà JVM có thể thực hiện các hoạt động cần phối hợp với các thread.

Chúng có thể tương tác trong mã máy nhưng **không phải một khái niệm**. JEP 475 nói về **G1 GC barriers trong C2**, không có nghĩa các memory fences hoặc monitor locks của Java bị loại bỏ.

## 2. Vai trò của trình biên dịch C2 trong HotSpot

Một phương thức Java khi chạy có thể được thực thi bởi **interpreter**, được biên dịch ở một tầng JIT ban đầu như **C1**, rồi được **C2** biên dịch/tối ưu khi phù hợp. **C2** là optimizing JIT compiler của HotSpot; nó không chạy trên mọi method và không phải mọi lần ứng dụng thực thi bytecode đều qua C2.

Mô hình giản lược pipeline C2:

```text
Java bytecode
      │
      ▼
Parse bytecode → IR (Intermediate Representation, dạng graph)
      │
      ▼
Phân tích + tối ưu độc lập nền tảng
(inlining, type reasoning, loop transforms, escape analysis, ...)
      │
      ▼
Instruction selection / matching theo architecture
      │
      ▼
Instruction scheduling và register allocation
      │
      ▼
Code emission: sinh machine code (x64, AArch64, ...)
      │
      ▼
JIT-compiled method mà JVM thực thi
```

Đây là **sơ đồ khái niệm**, không liệt kê mọi C2 phase hay mọi chi tiết scheduling và safepoint. Mục tiêu là định vị **chỗ nào thông tin barrier trở thành một chuỗi lệnh cụ thể**.

### 2.1. IR dạng đồ thị và chi phí mở rộng sớm

C2 sử dụng IR kiểu **sea of nodes**: graph mô tả phụ thuộc dữ liệu và điều khiển, cho phép tối ưu nhiều phép toán cùng nhau. Cơ chế này hiệu quả với logic ứng dụng nhưng có giá phải trả: **càng nhiều IR nodes thì càng nhiều việc cần phân tích, biến đổi, đặt lịch và cấp phát register**.

Trong cách cũ, chỉ một store tham chiếu có thể bổ sung một lượng lớn IR cho G1 barrier. Thông tin từ bài nghiên cứu tiền triển khai của tác giả JEP cho thấy **một write barrier G1 có thể biểu diễn bằng hơn 100 IR operations và dẫn đến khoảng 50 x64 instructions**. Đây là một ví dụ về độ phức tạp của barrier, **không phải định mức cố định cho mọi store hoặc mọi nền tảng**.

## 3. **Trước JDK 24:** mở rộng barrier sớm khi dựng C2 IR

Ở thiết kế cũ, ngay khi parse bytecode và tạo IR cho thao tác truy cập heap, C2 **mở rộng các barrier G1 thành những node điều khiển/dữ liệu cụ thể** trong đồ thị IR. Cả logic ứng dụng lẫn chi tiết của barrier cùng đi qua phần lớn pipeline C2.

```text
                    EARLY EXPANSION — trước JDK 24
Java bytecode
      │
      ▼
Parse / xây dựng IR
      ├── application load/store nodes
      └── G1 barrier expansion NGAY TẠI ĐÂY
                  │
                  └── pre/post barrier trở thành nhiều IR nodes
      │
      ▼
IR lớn: app nodes + expanded barrier nodes
      │
      ▼
C2 platform-independent optimizations
      │
      ▼
Instruction selection / scheduling / register allocation
      │
      ▼
Code emission → mã máy cho app + G1 barrier
```

**Lợi ích lý thuyết của early expansion:**

1. Compiler nhìn thấy chi tiết của barrier như các thao tác IR khác, có cơ hội dùng optimizer chung để đơn giản hóa chúng.
2. Một biểu diễn barrier độc lập nền tảng có thể dùng chung phần đáng kể của các bước tối ưu.

**Những vấn đề thực tế với G1:**

- IR bị **phình to** bởi các branch, memory operations và chi tiết card/SATB update.
- C2 phải tối ưu, phân tích phụ thuộc, sắp lịch và cấp register cho rất nhiều barrier nodes dù nhiều đường barrier hiếm chạy.
- Logic GC phụ thuộc chặt vào cấu trúc C2, khiến thay đổi thuật toán barrier khó bảo trì và kiểm chứng.
- Việc đảm bảo đúng **thứ tự tương đối giữa memory accesses, safepoints và barrier** rất phức tạp khi compiler tự do biến đổi/sắp lịch các nodes.

**Lưu ý:** early expansion không nhất thiết tạo mã máy chậm; thậm chí việc nhìn thấy IR chi tiết có thể giúp loại bỏ operations dư thừa. Nhưng với G1, lợi ích tối ưu bổ sung **không bù** được mức tăng độ phức tạp và chi phí biên dịch.

### 3.1. Chi phí không chỉ nằm ở mã máy cuối

Nếu tại bước parse một barrier được mở rộng thành hàng trăm IR nodes, toàn bộ các phase sau cần duy trì graph lớn hơn ngay cả khi đầu ra cuối tương tự mã assembler viết tay. Đó là **chi phí tại lúc JIT biên dịch**, chiếm CPU/bộ nhớ compilation threads và có thể ảnh hưởng đến startup/warmup của ứng dụng.

**Không nhầm “biên dịch chậm hơn” với “mỗi GC pause dài hơn”.** GC pause là giai đoạn thu gom và quản lý heap; compile-time overhead là phần tài nguyên dùng cho **trình biên dịch C2**. Chúng có thể tác động cùng ứng dụng nhưng phải đo riêng.

## 4. **Từ JDK 24:** giữ barrier trừu tượng và chỉ mở rộng lúc code emission

**JEP 475** dịch chuyển công việc mở rộng G1 barrier đến thời điểm **sinh mã máy cuối cùng**. C2 không cần đưa toàn bộ chi tiết của barrier thành hàng loạt IR nodes từ lúc parse.

```text
                   LATE EXPANSION — JDK 24+
Java bytecode
      │
      ▼
Parse / xây dựng IR
      ├── application memory-access nodes
      └── gắn BARRIER METADATA cần thiết vào access node
          (chưa phát sinh toàn bộ pre/post barrier nodes)
      │
      ▼
IR gọn hơn → phân tích / tối ưu độc lập nền tảng
      │
      ▼
Instruction selection
      └── memory access có chỉ dẫn GC/platform phù hợp;
          chuẩn bị thông tin/temp registers cho barrier
      │
      ▼
Instruction scheduling / register allocation
      │
      ▼
Code emission
      ├── phát memory instruction
      └── mở rộng G1 pre/post barrier thành machine code tại đây
          (dùng platform-specific assembler/stubs khi cần)
      │
      ▼
JIT-compiled method với nghĩa GC tương đương thiết kế cũ
```

> **Quan trọng về thời điểm:** “late” không đơn thuần có nghĩa “sau khi code đã chạy” hay “chỉ sau optimizer một chút”. Trong thiết kế JEP 475, **code emission** là thời điểm các thao tác memory mang metadata được biến thành các lệnh máy cùng G1 barrier; việc chọn instruction/register đã có phần chuẩn bị từ trước. Đừng mô tả rằng compiler “quên hẳn barrier cho tới sau register allocation”; nó **biết barrier sẽ cần gì**, nhưng trì hoãn việc sinh chuỗi lệnh chi tiết.

### 4.1. Ba bước kỹ thuật theo JEP 475

1. **Parse bytecode và ghi metadata.** Các memory accesses được gắn thông tin đủ để xác định barrier cần sinh về sau. Các chi tiết đó **không bị bày ra** thành một graph lớn cho các optimizer tổng quát.
2. **Instruction selection.** Các memory accesses trở thành instructions phù hợp nền tảng/collector; barrier vẫn chủ yếu **ẩn/implicit**, nhưng compiler có thể tạo chỉ dẫn phụ hoặc dự trù temporary registers để register allocator không làm mất tài nguyên cần dùng.
3. **Code emission.** Generator phát memory instruction và **mã barrier thật** theo metadata. HotSpot tận dụng các assembler-level barrier implementations đã phục vụ interpreter, kết hợp các **assembler stubs** cho đường gọi vào runtime khi cần.

Giải pháp này tách rõ trách nhiệm:

| Thành phần | Việc quan tâm nhất |
| --- | --- |
| C2 optimizer | Chương trình, quan hệ phụ thuộc và các tối ưu có giá trị |
| Metadata trên memory access | Cần barrier nào/điều kiện nào đã được chứng minh |
| Instruction selection & register allocation | Chọn instructions và dự phòng registers cần cho barrier |
| GC-specific assembler/code emission | Thực thi barrier đúng với G1 và target CPU/OS |

Không có nghĩa mọi kiến trúc CPU có một chuỗi assembly giống nhau. Đặc thù của platform vẫn được xử lý ở lớp sinh mã, nơi HotSpot đã có nhiều hỗ trợ cho interpreter.

### 4.2. Điều không thay đổi sau JEP 475

- G1 **vẫn cần** các pre/post write barriers để duy trì những thông tin cần thiết.
- Mã Java `holder.ref = value` vẫn có cùng ngữ nghĩa; **không có cú pháp mới**.
- C2 vẫn có thể tối ưu loại bỏ stores/barriers **khi chứng minh an toàn**.
- Interpreter và C1 vẫn có cơ chế barrier riêng; JEP 475 chủ yếu thay đổi **C2 G1 barrier generation**.
- Không phải mọi workload chạy qua C2 hay tạo đủ reference stores để thấy cải thiện lớn.
- Các ràng buộc về ordering giữa store, barrier và safepoints **phải được bảo toàn**.

## 5. So sánh trực tiếp hai vị trí mở rộng barrier

| Tiêu chí | Trước JDK 24: early expansion | Từ JDK 24: late expansion |
| --- | --- | --- |
| **Điểm mở rộng đầy đủ** | Khi parse bytecode thành C2 IR | **Lúc code emission** |
| **Biểu diễn trung gian** | IR gồm app nodes và rất nhiều barrier nodes | Memory access giữ metadata, barrier vẫn ở mức trừu tượng |
| **Optimizer tổng quát thấy gì?** | Có thể phân tích chi tiết barrier nodes | Chủ yếu tối ưu app graph, không xử lý một graph barrier lớn |
| **Instruction selection** | Chọn instruction cho cả graph barrier đã mở rộng | Chọn memory instruction phù hợp và chuẩn bị resources cho barrier |
| **Register allocation** | Chịu chi phí của nhiều node/nhánh barrier | Dự phòng registers được yêu cầu; không mang đầy đủ graph barrier |
| **Sinh mã cuối** | Mã hóa graph đã chứa barrier | Mở rộng barrier assembly **ở bước cuối** |
| **Gánh nặng compile time / IR size** | Lớn hơn khi nhiều reference stores | Thường giảm nhờ graph gọn hơn |
| **Cơ hội tối ưu generic barrier IR** | Nhiều hơn về lý thuyết | Giảm; dùng metadata và tối ưu có chủ đích |
| **Kiểm soát thứ tự barrier** | Phức tạp hơn do transformations/scheduling | Dễ duy trì invariant hơn ở đoạn code emission |
| **Phụ thuộc kiến trúc** | Logic IR trung gian tương đối portable | Barrier assembly có phần platform-specific, nhưng tái sử dụng code hiện có |
| **Đòi thay mã Java?** | Không | **Không** |
| **G1 correctness** | Bắt buộc | **Vẫn bắt buộc và tương đương** |

### 5.1. Những điểm mở rộng *có thể có* nhưng không phải cách JEP 475 chọn

Về thiết kế compiler, có thể thử đưa expansion:

- Sau **platform-independent optimizations** nhưng trước phần xử lý instruction cụ thể.
- Sau **instruction scheduling** nhưng trước **register allocation**.
- Sau **register allocation** nhưng trước **code emission**.
- Ngay lúc **code emission**.

JEP 475 chọn **code emission** để giảm chi phí C2 và giảm yêu cầu can thiệp sâu vào C2 cho người bảo trì G1. Không mô tả một vị trí trung gian kể trên là “cách JDK 24 thực hiện” chỉ vì nó cũng được gọi chung là “late”.

## 6. Làm sao sinh code tốt khi không mở rộng barrier trong IR sớm?

Giảm chi phí compile có thể đánh đổi việc **optimizer không thấy toàn bộ barrier code**. Vì vậy thiết kế mới cần những cách khai thác thông tin rẻ hơn. JEP 475 nêu một số **cơ hội tối ưu**; đây là hướng thiết kế và thực hiện có điều kiện, **không nên hứa mỗi pattern lúc chạy đều được tối ưu theo một công thức bất biến trên mọi JDK**.

### 6.1. Store vào đối tượng mới được cấp phát

```java
static Node makeNode(Node next) {
    Node n = new Node();
    n.next = next;
    return n;
}
```

Nếu C2 chứng minh việc store xảy ra trên đối tượng vừa cấp phát và **không có safepoint xen giữa theo điều kiện tối ưu**, một số barrier có thể không cần. Trước đây việc bỏ barrier có thể thông qua tối ưu IR cụ thể; trong mô hình late expansion, compiler có thể chuyển kết quả chứng minh đó thành **metadata** để code emission quyết định không sinh phần barrier không cần thiết.

**Không mặc định mọi store trong constructor hoặc vào object mới đều được bỏ barrier**. Nếu có safepoint, escape, kiểu store khác hoặc đường code không chứng minh được, JVM phải giữ điều kiện an toàn.

### 6.2. Tận dụng thông tin `null` và type

```java
static void clear(Node node) {
    node.next = null;
}
```

Khi giá trị mới **chắc chắn null**, một số điều kiện của post-barrier trở nên đơn giản hơn. Tương tự, nếu C2 chứng minh giá trị mới **chắc chắn khác null**, generator có thể tránh một số kiểm tra. Metadata giữ những kết luận đã chứng minh mà không cần “bung” toàn bộ barrier nodes để optimizer xét lại.

**Lưu ý:** post-barrier có thể đơn giản hơn khi ghi null, nhưng **pre-barrier SATB vẫn có thể quan trọng** trong một số trạng thái concurrent marking vì tham chiếu cũ đang bị ghi đè. Vì vậy không suy từ `node.next = null` rằng **mọi barrier đều biến mất**.

### 6.3. Compressed object references

Trong các cấu hình JVM sử dụng **compressed object pointers**, representation của reference trong heap và dạng reference cần bởi barrier có thể khác nhau. Mở rộng sớm giúp compiler tối ưu chung các phép **compress/decompress**. Late expansion cần tận dụng thông tin về việc store đã compress reference, để tránh phát sinh một phép decompress dư thừa.

Đây là tối ưu **của compiler/runtime**, không phải lý do để ứng dụng tự thay đổi kiểu reference Java. Cờ liên quan object-pointer compression còn thay đổi theo JDK và kích thước heap; không hướng dẫn tắt/bật các cờ nội bộ chỉ để “thử JEP 475”.

### 6.4. Hot path và slow path

Nhiều lần truy cập heap chỉ cần kiểm tra nhanh rằng barrier chưa phải làm thêm việc. Trường hợp cần báo GC hoặc cập nhật cấu trúc phức tạp có thể được đưa tới **slow path / stub** nằm ngoài đường đi nóng, giúp giữ code path phổ biến gọn hơn.

Việc tái sử dụng những assembler stubs và barrier helpers đã có ở HotSpot là điểm quan trọng: late expansion **không buộc viết lại từ đầu** toàn bộ barrier bằng C2 IR cho từng CPU.

## 7. Thứ tự memory access, safepoint và barrier là bất biến bắt buộc

Giả sử JVM cần ghi lại tham chiếu **cũ** trước khi một reference store cập nhật field. Nếu optimizer di chuyển pre-barrier **sau** store hoặc thay đổi quan hệ với safepoint, nó có thể ghi sai dữ liệu cho concurrent marking. Tương tự, post-barrier phải phản ánh reference **mới**, đúng điều kiện cho remembered sets.

```text
Thứ tự logic bắt buộc (minh họa):
     đọc/ghi nhận ref cũ cho pre-barrier nếu cần
                         │
                 reference store
                         │
     thông tin ref mới cho post-barrier nếu cần
```

Với early expansion, rất nhiều node và control-flow edges phải giữ quan hệ ordering qua các pha tối ưu/scheduling. Trong late expansion, code emission có thể đặt chuỗi barrier **xung quanh memory instruction** theo hợp đồng của GC và platform, giảm lớp vấn đề khó duy trì.

Đây là **mục tiêu correctness của HotSpot**, không phải lời cho phép lập trình viên bỏ `volatile`, lock hoặc happens-before synchronization trong mã Java. **G1 barrier không thay thế Java Memory Model**.

## 8. Lợi ích hiệu năng: hiểu đúng mẫu số

JEP 475 viện dẫn thử nghiệm trước triển khai: **early barrier expansion làm tăng chi phí thực thi C2 khoảng 10–20% tùy workload**; nghiên cứu minh họa ghi nhận IR của barrier có thể chiếm một phần đáng kể thời gian biên dịch. Bài phân tích Inside Java về JDK 24 ghi nhận **giảm đáng kể thời gian và memory overhead của C2 compilation**, có ích cho giai đoạn startup/warmup.

**Không diễn giải thành “Java 24 chạy ứng dụng nhanh hơn 10–20%”** hoặc “GC pause giảm 20%”. Mẫu số đang nói đến là **khối lượng công việc của C2 khi biên dịch**, không phải tổng CPU process, throughput của server hay wall-clock request latency.

| Metric | JEP 475 có thể ảnh hưởng? | Diễn giải |
| --- | --- | --- |
| **C2 compilation CPU time** | **Có**, mục tiêu chính | Ít nodes/ít tối ưu barrier hơn |
| **C2 compilation memory** | **Có** | IR/scratch data có thể giảm |
| **Application startup/warmup** | **Có thể** | Biên dịch bớt tốn tài nguyên trong quá trình làm nóng |
| **Peak throughput** | Có thể thay đổi theo chất lượng mã máy | Không có bảo đảm luôn tăng |
| **GC pause p95/p99** | Chịu nhiều yếu tố khác | JEP không được định nghĩa là một pause-time tuner |
| **Young/old GC frequency** | Phụ thuộc allocation/heap/config | Không suy trực tiếp từ vị trí expansion |
| **Compiled code size** | Có thể thay đổi | Mục tiêu giữ chất lượng, phải đo |
| **Hiệu năng G1 với non-C2 code** | Không phải lợi ích trực tiếp cốt lõi | Interpreter, C1 có đường barrier riêng |

### 8.1. Khi nào kỳ vọng thấy ảnh hưởng rõ hơn?

Tác động compile-time có thể dễ thấy khi:

- Nhiều method nóng chứa **reference stores** và được C2 tối ưu.
- Tải có **nhiều lần khởi động, build/test JVM ngắn hạn**, hoặc codebase có nhiều phương thức cần JIT warmup.
- C2 compilation threads cạnh tranh CPU với application threads trong các container nhỏ.
- Code chứa nhiều cập nhật đối tượng, mảng reference hoặc biến đổi graph.

Tác động có thể **rất nhỏ** khi ứng dụng chủ yếu chờ network/database, code path đã warmed-up lâu, ít C2 compilation, hoặc JIT chỉ biên dịch một tập method nhỏ. Mọi kết luận cần dựa trên **cùng workload và JDK builds được kiểm thử**.

## 9. Thực hành: workload Java có reference stores

Ví dụ sau **không dùng API preview** và không cố “điều khiển barrier” từ Java. Mục tiêu là tạo một số reference stores có thể quan sát trong chương trình, sau đó thử theo dõi **compilation/GC** trên những JDK khác nhau.

```java
public class BarrierPipelineDemo {
    static final int SIZE = 8_192;

    static final class Box {
        Object value;
    }

    // Giữ một tham chiếu ở static volatile để mảng không chỉ tồn tại cục bộ.
    static volatile Box[] retained;

    static long exercise(int rounds) {
        Box[] boxes = new Box[SIZE];
        Object[] pool = new Object[SIZE];

        for (int i = 0; i < SIZE; i++) {
            boxes[i] = new Box();
            pool[i] = new Object();
        }

        for (int r = 0; r < rounds; r++) {
            for (int i = 0; i < SIZE; i++) {
                // Có reference store non-null và null để xét nhiều đường.
                Object next = (((r + i) & 7) == 0)
                        ? null
                        : pool[(r + i) & (SIZE - 1)];
                boxes[i].value = next;
            }
        }

        retained = boxes;
        long notNull = 0;
        for (Box box : boxes) {
            if (box.value != null) {
                notNull++;
            }
        }
        return notNull;
    }

    public static void main(String[] args) {
        int rounds = args.length == 0
                ? 500
                : Integer.parseInt(args[0]);
        System.out.println("notNull=" + exercise(rounds));
    }
}
```

Nếu số vòng lặp dương và `SIZE` chia hết cho 8, số phần tử `non-null` sau vòng cuối là **7/8 × 8192 = 7168**. Đây là phép kiểm tra **tính đúng đắn đầu ra**, không phải bằng chứng chắc chắn barrier nào đã được phát. Việc C2 tối ưu một store cụ thể hay compiler cấp nào thực thi một method là quyết định của HotSpot theo thực tế runtime.

### 9.1. Biên dịch theo ngôn ngữ ổn định để chạy nhiều JDK

```bash
# Dùng JDK compiler 24 hoặc mới hơn, nhắm Java 21 để so sánh runtime.
javac --release 21 BarrierPipelineDemo.java
```

Cùng `BarrierPipelineDemo.class` (class file 65.0) có thể chạy bằng JDK 21, 23, 24, 25 hoặc 27 phù hợp. Để so sánh, sử dụng **một Java class file giống nhau**, rồi cố định heap, CPU limits và workload; tránh khác biệt source/API là nhiễu.

### 9.2. Thử trên JDK 24+ với G1 rõ ràng

```bash
# Giả sử PATH đang trỏ tới đúng JDK 24 hoặc mới hơn.
java --version
java -XX:+UseG1GC -Xms512m -Xmx512m -XX:+CITime \
     BarrierPipelineDemo 500
```

`-XX:+CITime` là một công cụ của HotSpot để quan sát tổng thời gian biên dịch. Nó **không** đếm riêng từng pre/post barrier và một lần chạy không đủ tạo kết luận so sánh. `-XX:+UseG1GC` bảo đảm đang thử G1 thay vì phụ thuộc default có thể khác theo release/môi trường.

Thêm GC logging nếu cần:

```bash
java -XX:+UseG1GC -Xms512m -Xmx512m \
     -Xlog:gc*:file=gc.log:time,uptime,level,tags \
     BarrierPipelineDemo 500
```

**Log GC không hiển thị “barrier expanded early/late”** và số lần GC không tự chỉ ra thời gian C2. Dùng log này để biết GC activity có làm benchmark lệch hay không, rồi xem compiler metrics riêng.

### 9.3. Quan sát biên dịch với JFR

Một cách khác là ghi **Java Flight Recorder** (JFR):

```bash
java -XX:+UseG1GC \
     -XX:StartFlightRecording=filename=compiler.jfr,settings=profile,dumponexit=true \
     BarrierPipelineDemo 500

jfr print --events jdk.Compilation compiler.jfr
```

Việc có xuất hiện event và mức chi tiết phụ thuộc configuration, JDK build và điều kiện workload. Có thể cần tăng thời lượng/chọn JFR settings phù hợp. Đừng diễn giải **không có event** thành “C2 không tồn tại” hoặc “JEP 475 không hoạt động”.

### 9.4. Phân tích sâu dành cho người phát triển HotSpot

Muốn xác minh chính xác **machine code placement** của barrier, cần công cụ/đặc quyền chẩn đoán phù hợp:

- `-XX:+PrintCompilation` có thể cho biết JVM đang compile method nào, **không** liệt kê từng GC barrier.
- `-XX:+UnlockDiagnosticVMOptions -XX:+PrintAssembly` cần khả năng disassemble thích hợp (`hsdis` trên nhiều bản build); output có thể rất lớn, phụ thuộc CPU/JDK.
- Compiler IR dumps, IGV, assembly dumps hoặc **OpenJDK debug builds** phù hợp có thể giúp nghiên cứu vị trí metadata, register use và stub calls. Đây là tool nội bộ/phát triển JVM, không phải yêu cầu cho ứng dụng production.

**Không có cách API Java chuẩn nào** để yêu cầu C2 “mở rộng barrier ngay khi parse bytecode” trên JDK 24+ nhằm tái tạo thiết kế cũ. JEP 475 cố ý không giữ **early expansion làm một legacy execution mode**.

## 10. Một thử nghiệm so sánh JDK 23 và JDK 24 cần những điều kiện gì?

Nên chia thành hai nhóm khác nhau:

**A. So sánh cấu trúc pipeline (học thuật/kỹ thuật JVM)**

- JDK 23 là bản trước JEP 475; JDK 24 là bản có JEP 475.
- Dùng OpenJDK/HotSpot tương thích OS/CPU, bật G1 và quan sát compile/assembly khi có công cụ.
- Kỳ vọng về **vị trí code expansion** là khác; không cần kỳ vọng từng assembler instruction hoặc tổng code size giống hệt.
- Không chạy lại những code snippets G1 internal từ phiên bản cũ như một “API” cho lập trình viên.

**B. So sánh hiệu năng (nghiệp vụ)**

- Dùng cùng tập request/data, số vòng warmup, heap size, CPU quota, số lần lặp, tải I/O và JDK vendor/architecture phù hợp.
- Đo **C2 compile CPU/time và memory**, **startup-to-ready**, **warmup throughput**, **p95/p99 request latency**, **GC pause** và **CPU tổng** riêng.
- JDK 24 có nhiều thay đổi khác ngoài JEP 475 (AOT class loading/linking, cải tiến virtual threads, String intrinsics, GC/runtime), nên **không quy toàn bộ chênh lệch cho một JEP**.
- Với nghiên cứu cô lập nguyên nhân, cần controlled builds hoặc baseline có kiểm soát tại cấp HotSpot; không suy từ “JDK 24 hơn JDK 23” rằng 100% khác biệt do barrier expansion.

### 10.1. Ghi nhận hiệu năng sai cách thường gặp

```text
SAI: "Trước có 20% overhead C2, nên sau JEP 475 throughput tăng 20%."
SAI: "GC log ít pause hơn, chứng tỏ late barrier expansion làm G1 quét nhanh."
SAI: "Không thấy PrintCompilation của một method, vậy JVM đã bỏ GC barrier."
SAI: "G1 mặc định nên tôi không cần xác nhận collector khi benchmark."
```

Thay bằng kết luận có điều kiện: “Trong workload và JVM build cụ thể, **C2 compilation** giảm X% và startup-to-ready thay đổi Y%, trong khi peak throughput/GC pauses có mức thay đổi Z; cần phân tích thêm để xác định phần đóng góp của JEP 475.”

## 11. Tình trạng ở các JDK mới: tránh dùng lại suy luận lỗi thời

| Bản JDK | Điều liên quan trực tiếp đến bài | Lời khuyên |
| --- | --- | --- |
| **JDK 21–23** | Chưa có JEP 475; C2/G1 dùng cách mở rộng barrier sớm hơn | Chỉ dùng làm **baseline lịch sử**, không phải lựa chọn mặc định cho code mới chỉ vì muốn có early expansion |
| **JDK 24** | **JEP 475 delivered**; late expansion ở code emission | Có trong HotSpot, không bật preview hoặc config riêng |
| **JDK 25–26** | Kế thừa thay đổi C2/G1; có thêm cải tiến runtime/GC khác | Đo theo đúng JDK và tài liệu của bản đích |
| **JDK 27** | **JEP 523: G1 mặc định trên mọi môi trường HotSpot**, kể cả constrained environments trước đây có thể chọn Serial GC | Xác nhận collector thực sự; JEP 523 **khác** JEP 475, không phải lần “bật” late barrier expansion |

Khi cần chọn một JDK để triển khai, ưu tiên bản có hỗ trợ và bản vá bảo mật phù hợp chính sách tổ chức. **JDK 24 là bản phát hành không LTS** và có thể không còn được vendor đang dùng bảo trì; bài này giải thích một cải tiến **đã được đưa vào JDK mới**, không khuyến khích giữ môi trường ở JDK 24 chỉ để dùng tính năng.

Nếu muốn dùng G1 ở các bản có cơ chế default khác nhau, chọn **tường minh** bằng `-XX:+UseG1GC` khi benchmark, và ghi lại JVM build. Không mặc định mọi Java runtime có C2 (ví dụ một số build cấu hình tối giản hoặc JVM khác HotSpot có pipeline khác).

## 12. Checklist kỹ thuật trước khi kết luận một tối ưu có ích

1. **Phạm vi đúng chưa?** Đang nói về **G1 + C2 JIT** chứ không phải interpreter, C1, ZGC hoặc memory fence của Java?
2. **Vị trí expansion đúng chưa?** Early = parse bytecode thành IR; late = **code emission**, sau khi C2 giữ metadata, matching và chuẩn bị registers.
3. **Bất biến GC còn đúng?** Pre/post barriers, ordering, safepoint, card/remembered-set updates không bị suy diễn là “đã bỏ”.
4. **Số liệu đúng mẫu số?** 10–20% ở nghiên cứu đầu liên quan **overhead C2**, không phải toàn hệ thống.
5. **Workload đủ C2 activity?** Có method đủ nóng và reference stores để quan sát, hay phần lớn thời gian chỉ chờ I/O?
6. **Bản JDK tương thích?** Java version/vendor, OS/arch, heap, CPU quota, flags, GC và JIT configuration có được ghi lại?
7. **Kết quả functional được kiểm tra?** Concurrent workloads, object graph updates, null/new objects và long-running stress không phát sinh lỗi?
8. **Compiler cost đo riêng?** Sử dụng `CITime`, JFR compilation events hoặc profiler phù hợp thay vì chỉ xem GC logs.
9. **Application quality cũng được đo?** Startup, warmup, latency, throughput, code-cache usage và memory footprint.
10. **Có đủ lần chạy và baseline hợp lệ?** Loại bỏ bias do warmup, compilation tier, filesystem cache, GC layout và các JDK changes khác.

## 13. Bài tập và câu hỏi tự kiểm tra

### Bài 1 — định vị hai cách mở rộng

Vẽ hai pipeline trên giấy: một pipeline **trước JDK 24** và một pipeline **từ JDK 24**, ghi vị trí khi mã barrier trở thành IR chi tiết và khi barrier trở thành machine instructions. Chỉ ra phần nào đi qua các platform-independent optimizations và register allocation.

### Bài 2 — giải thích compiler IR bloat

Vì sao một reference store có thể làm graph C2 phình lên rất lớn với early expansion? Phân biệt **100+ IR nodes trong ví dụ nghiên cứu** với **số lệnh CPU thật thực thi ở mỗi reference store**.

### Bài 3 — đúng ngữ nghĩa GC

Với `node.next = null`, giải thích vì sao post-barrier có thể được đơn giản hóa, nhưng pre-barrier có thể vẫn cần ghi nhận giá trị cũ khi concurrent marking phù hợp. Tại sao không thể bỏ mọi barrier chỉ vì giá trị mới là null?

### Bài 4 — rủi ro instruction ordering

Nêu một lỗi có thể xảy ra nếu pre-barrier bị chuyển **sau store** hoặc một safepoint được đặt sai tương đối với barrier. Giải thích vì sao late code emission giúp JVM dễ duy trì các bất biến hơn.

### Bài 5 — thí nghiệm với `BarrierPipelineDemo`

Biên dịch dùng `--release 21`, chạy trên ít nhất một JDK 23 và một JDK 24+ với `-XX:+UseG1GC`. Ghi `CITime`, GC logs và output `notNull=7168` (nếu số rounds dương). Không suy diễn đã chứng minh chính xác bao nhiêu barrier bị xóa.

### Bài 6 — diễn giải số liệu

Một benchmark thấy **C2 compilation CPU time** giảm 15% nhưng **throughput** gần như không đổi. Điều này có mâu thuẫn với JEP 475 không? Vì sao ứng dụng lâu sống vẫn có thể hưởng ít lợi ích tại steady state?

### Bài 7 — thay đổi JDK 27

Một service container nhỏ trước đây không đặt GC flag và đôi khi chọn Serial GC. Khi chuyển JDK 27 nó mặc định chọn G1 theo JEP 523. Cần thay đổi gì trong benchmark để so sánh công bằng với phiên bản trước? Vì sao điều này **không** thay đổi vị trí late expansion được JEP 475 mô tả?

### Bài 8 — quyết định vận hành

Nếu một service chủ yếu chờ database và không có dấu hiệu C2 compilation bottleneck, có cần điều chỉnh code Java để “khai thác late barrier expansion” không? Nêu các phép đo có giá trị hơn trước khi tối ưu.

## 14. Nguồn chính thức và tài liệu chuyên sâu

- [OpenJDK JEP 475 — Late Barrier Expansion for G1](https://openjdk.org/jeps/475): thiết kế, mục tiêu/non-goals, so sánh vị trí expansion, ba bước thực thi ở IR/matching/code emission, cơ hội tối ưu và kiểm thử.
- [Oracle JDK 24 — Significant Changes](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html): JEP 475 là cải tiến runtime/HotSpot chuẩn trong Java 24, không phải preview API.
- [Oracle JDK 24 — Release Notes](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html): ghi nhận JEP 475 tại bản phát hành 24.
- [Inside Java — Performance Improvements in JDK 24](https://inside.java/2025/03/19/performance-improvements-in-jdk24/): ảnh hưởng tới thời gian và bộ nhớ của C2 compilation, khác với các cải tiến GC/runtime khác.
- [Roberto Castañeda Lozano — When should a compiler expand garbage collection barriers?](https://robcasloz.github.io/blog/2024/02/14/when-should-a-compiler-expand-garbage-collection-barriers.html): giải thích IR bloat, lợi ích/trade-off của late expansion; tác giả đồng tác giả JEP.
- [Oracle JDK 24 — The `java` Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html): cờ `UseG1GC`, `CITime`, `PrintCompilation`, `PrintAssembly`, log compilation.
- [Oracle JDK 24 — G1 Garbage Collector Tuning](https://docs.oracle.com/en/java/javase/24/gctuning/garbage-first-garbage-collector.html): nguyên tắc G1, region, concurrent marking và các vấn đề cần đo.
- [OpenJDK JEP 523 — Make G1 the Default Garbage Collector in All Environments](https://openjdk.org/jeps/523) và [Inside Java — JDK 27 Performance Improvements](https://inside.java/2026/09/28/performance-update-jdk27/): cập nhật mặc định G1 trên JDK 27, **độc lập** với JEP 475.

**Kết luận:** trước JDK 24, C2 **mở rộng G1 barrier ngay khi parse bytecode**, khiến nhiều barrier IR nodes đi qua toàn bộ pipeline. Từ JDK 24, C2 **giữ thông tin barrier dưới dạng metadata** khi tối ưu/matching, chuẩn bị nguồn lực cần thiết rồi **chỉ sinh barrier machine code lúc code emission**. Đây là cải tiến về **chi phí và tính duy trì của C2**, đồng thời phải giữ correctness của G1. Hãy sử dụng runtime được bảo trì, benchmark có kiểm soát, và phân biệt compiler-time savings với GC pauses cũng như throughput thực tế.
