# On-Stack Replacement và tối ưu vòng lặp đang thực thi

Một method Java có thể bắt đầu chạy bằng interpreter nhưng trở nên đủ nóng trong lúc thread vẫn đang ở bên trong method đó. Trường hợp dễ thấy nhất là một vòng lặp chạy rất lâu: method chỉ được gọi một lần, nhưng nhánh quay lại đầu vòng lặp được thực hiện hàng triệu lần. Nếu JVM đợi method kết thúc rồi mới dùng mã máy đã biên dịch, vòng lặp hiện tại sẽ không hưởng lợi từ JIT.

**On-Stack Replacement (OSR)** giải quyết tình huống này. JVM có thể biên dịch một phiên bản method dành cho điểm đang thực thi trong vòng lặp, sau đó chuyển trạng thái thực thi đang nằm trên stack sang mã máy đã biên dịch mà không cần đợi method return. OSR cho phép phần còn lại của vòng lặp chạy bằng mã máy tối ưu trong chính lần gọi hiện tại.

OSR thường được nhắc đến trong HotSpot và là chi tiết triển khai JIT, không phải yêu cầu mà đặc tả JVM bắt buộc mọi implementation phải cung cấp theo cùng cách. Để hiểu lợi ích và giới hạn của nó, cần nắm hotness profiling, loop backedge, OSR entry, chuyển frame, deoptimization và cách quan sát compilation trong runtime.

## 1. Vì sao cần OSR?

### 1.1 JIT thông thường và method đang chạy

JVM có thể thực thi bytecode bằng interpreter trước. Trong lúc chạy, runtime thu thập thông tin như số lần gọi method, số lần quay lại nhánh vòng lặp và hành vi của kiểu dữ liệu/call site. Khi một method đủ nóng, JIT compiler có thể biên dịch method thành mã máy và cài đặt kết quả vào Code Cache.

Với một method được gọi nhiều lần, các lần gọi sau có thể đi vào phiên bản đã biên dịch ở entry thông thường. Nhưng nếu method đang chạy một vòng lặp dài trong interpreter, việc biên dịch method cho các lần gọi sau không tự động chuyển lần gọi hiện tại sang mã máy.

Ví dụ:

```java
static long sum(int limit) {
    long result = 0;
    for (int i = 0; i < limit; i++) {
        result += i;
    }
    return result;
}
```

Nếu `sum(1_000_000_000)` chỉ được gọi một lần, bộ đếm số lần gọi method có thể chưa cao. Tuy vậy, vòng lặp thực hiện rất nhiều lần nhảy ngược về đầu loop. HotSpot có thể nhận ra loop backedge đã đủ nóng và yêu cầu biên dịch OSR ngay khi lần gọi `sum` vẫn đang hoạt động.

### 1.2 OSR chuyển lần gọi đang chạy

OSR cho phép JVM chuyển từ trạng thái thực thi hiện tại sang mã máy đã biên dịch tại một điểm chuyển tiếp an toàn, thường gắn với loop backedge. JVM phải chuyển đúng trạng thái cần thiết của lần gọi:

- Giá trị các tham số và local variables còn sống.
- Giá trị tạm trên operand stack nếu có tại điểm chuyển tiếp.
- Vị trí bytecode (BCI) tương ứng với điểm tiếp tục.
- Trạng thái monitor/lock và thông tin object reference cần thiết.
- Metadata để GC, exception handling và deoptimization có thể hiểu trạng thái frame.

Vì vậy, vòng lặp không bị chạy lại từ đầu và các phép tính đã hoàn tất không bị bỏ mất. JVM tiếp tục từ trạng thái tương ứng với điểm chuyển tiếp trong cùng lần gọi logic của method.

### 1.3 OSR không phải hot reload

OSR không thay class đang được nạp, không nạp lại JAR và không thay implementation method ở cấp ứng dụng. Nó là cơ chế chuyển trạng thái thực thi của một frame đang hoạt động sang phiên bản mã đã biên dịch.

OSR cũng không có nghĩa mọi method nóng đều cần OSR. Method có thể được biên dịch cho entry thông thường trước khi được gọi tiếp theo. OSR đặc biệt hữu ích khi một method đang chạy lâu và trở nên nóng bên trong vòng lặp.

## 2. Loop backedge và cách JVM nhận biết vòng lặp nóng

### 2.1 Backedge là gì?

Trong bytecode, vòng lặp thường có nhánh điều khiển quay về một offset nhỏ hơn offset hiện tại. Nhánh quay ngược này được gọi là **backedge**. Nó là dấu hiệu tự nhiên để runtime đếm số vòng lặp đã thực hiện.

Ví dụ:

```java
static int countPositive(int[] values) {
    int count = 0;
    for (int i = 0; i < values.length; i++) {
        if (values[i] > 0) {
            count++;
        }
    }
    return count;
}
```

Bytecode rút gọn có thể có cấu trúc:

```text
iconst_0
istore_1             // count = 0
iconst_0
istore_2             // i = 0
loop:
    iload_2
    aload_0
    arraylength
    if_icmpge end
    ...               // đọc values[i], kiểm tra và tăng count
    iinc 2, 1
    goto loop         // backedge
end:
    iload_1
    ireturn
```

Offset và opcode thực tế phụ thuộc compiler. Điểm cần nhận diện là lệnh nhảy `goto loop` quay lại phần trước của bytecode. Trong HotSpot, bộ đếm nhánh/backedge giúp ước lượng độ nóng của loop.

### 2.2 Invocation counter và backedge counter

HotSpot có thể theo dõi nhiều tín hiệu hotness, trong đó có:

- **Invocation count:** số lần method được gọi.
- **Backedge count:** số lần luồng điều khiển quay lại một điểm vòng lặp.
- **Profiling data:** kiểu receiver tại call site, nhánh thường đi theo hướng nào, tần suất exception và các dữ liệu runtime khác.

Hai method có cùng số lần gọi có thể có mức hoạt động rất khác nhau. Method A được gọi 100.000 lần nhưng mỗi lần chỉ chạy một vài lệnh; method B chỉ được gọi một lần nhưng có vòng lặp một tỷ lượt. Backedge count giúp JVM nhận ra method B có một loop nóng dù invocation count thấp.

### 2.3 Ngưỡng biên dịch không phải hằng số cố định cho mọi ứng dụng

HotSpot dùng ngưỡng và chính sách biên dịch phụ thuộc tiered compilation, profile, kích thước method, mức tải compiler, phiên bản JDK và các cờ JVM. Không nên dạy một con số `CompileThreshold` như quy tắc chung cho mọi runtime.

Một số yếu tố có thể ảnh hưởng quyết định:

- Mức độ nóng của method hoặc loop.
- Method có quá lớn hoặc có cấu trúc khó tối ưu không.
- Compiler queue đang bận hay không.
- Dữ liệu profile đã đủ tin cậy chưa.
- Mã đã được biên dịch ở tier nào.
- Code Cache còn đủ chỗ cho nmethod mới hay không.

Khi cần hiểu quyết định thực tế, hãy bật compilation log hoặc ghi JFR thay vì suy luận từ một ngưỡng mặc định trên Internet.

## 3. OSR trong tiered compilation

### 3.1 Interpreter, C1 và C2

Trong HotSpot với tiered compilation, quá trình thường có nhiều mức:

| Thành phần | Vai trò khái quát |
|---|---|
| Interpreter | Thực thi bytecode và thu thập một số bộ đếm/profile ban đầu. |
| C1 (client compiler) | Biên dịch nhanh hơn, có thể tạo mã ở các tier profiling hoặc tối ưu nhẹ. |
| C2 (server compiler) | Dùng profile để thực hiện nhiều tối ưu mạnh hơn, thường có chi phí biên dịch cao hơn. |
| Code Cache | Lưu các phiên bản mã máy đã biên dịch (nmethod) và metadata liên quan. |

Các mức tier cụ thể và cách sử dụng thay đổi theo phiên bản HotSpot và cấu hình. Không phải ứng dụng nào cũng đi qua đúng một chuỗi tier giống hệt.

### 3.2 OSR compilation có entry riêng

Một method có thể có phiên bản compiled entry thông thường để nhận lời gọi mới và một phiên bản OSR được biên dịch để tiếp tục từ một BCI bên trong method. OSR entry gắn với vị trí bytecode cụ thể, thường là điểm vòng lặp đủ nóng.

Điều này quan trọng khi đọc compilation log: một dòng compilation có đánh dấu OSR không nhất thiết có nghĩa method đã được biên dịch cho mọi entry path. Nó cho biết runtime đã tạo phiên bản có thể nhận trạng thái từ frame đang chạy tại một điểm bytecode cụ thể.

### 3.3 Chuỗi hoạt động khái quát

```mermaid
flowchart TD
    A[Thread bắt đầu chạy method] --> B[Interpreter thực thi bytecode]
    B --> C[Đếm invocation và loop backedge]
    C --> D{Loop đủ nóng?}
    D -- Chưa --> B
    D -- Rồi --> E[Yêu cầu JIT biên dịch OSR tại BCI]
    E --> F[Compiler tạo OSR nmethod]
    F --> G[OSR code được cài vào Code Cache]
    G --> H[Đến điểm chuyển tiếp an toàn]
    H --> I[Chuyển trạng thái frame sang mã máy]
    I --> J[Tiếp tục loop trong compiled code]
```

Trong thực tế, compiler có thể làm việc bất đồng bộ. Thread ứng dụng có thể tiếp tục interpreter trong lúc compilation diễn ra; việc chuyển sang OSR code xảy ra khi mã đã sẵn sàng và thread đi qua điểm chuyển tiếp phù hợp.

## 4. Chuyển trạng thái frame khi OSR

### 4.1 Vì sao chuyển frame là phần khó?

Interpreter và mã máy đã biên dịch biểu diễn trạng thái thực thi khác nhau. Interpreter có thể dùng cấu trúc frame với local variable slots và operand stack rõ ràng. Mã máy có thể giữ biến trong register, spill một số giá trị xuống stack native và loại bỏ biến trung gian không còn cần.

Khi chuyển từ interpreter sang OSR code, JVM phải ánh xạ trạng thái Java đang sống sang vị trí mà compiled code mong đợi. Compiler cần biết giá trị nào phải được bảo toàn tại OSR entry và cách biểu diễn từng giá trị.

Ví dụ:

```java
static long checksum(byte[] data) {
    long sum = 0;
    int index = 0;

    while (index < data.length) {
        sum += data[index] & 0xff;
        index++;
    }
    return sum;
}
```

Tại một backedge, trạng thái có thể gồm `data`, `sum`, `index` và các giá trị tạm khác. OSR code phải tiếp tục với đúng các giá trị đó. Nếu `index` đang là 500.000, compiled loop tiếp tục từ vị trí tương ứng; nó không tính lại 500.000 byte đã xử lý.

### 4.2 BCI và OSR entry

**Bytecode index (BCI)** là vị trí lệnh trong bytecode method. OSR compilation gắn với một BCI có thể tiếp tục thực thi, thường tại loop header/backedge. Compiler tạo entry đặc biệt để nhận trạng thái của frame interpreter tại vị trí đó.

Một method có nhiều loop hoặc nhiều điểm nóng có thể cần các quyết định compilation khác nhau. Không nên hiểu OSR là một lệnh nhảy bất kỳ từ interpreter sang giữa một đoạn mã máy tùy ý; điểm chuyển tiếp phải có metadata và mapping trạng thái phù hợp.

### 4.3 Safepoint và điểm chuyển tiếp

HotSpot sử dụng safepoint để phối hợp một số thao tác runtime cần trạng thái thread có thể quan sát được, chẳng hạn GC hoặc một số chuyển đổi thực thi. Loop backedge thường là vị trí có polling/check phù hợp để runtime kiểm tra yêu cầu và thực hiện công việc cần thiết.

OSR handoff được thực hiện tại điểm JVM có thể chuyển trạng thái an toàn. Không nên giả định thread bị dừng ở bất kỳ bytecode offset nào cũng có thể được chuyển ngay sang compiled code.

## 5. Ví dụ quan sát OSR bằng HotSpot

### 5.1 Chương trình thử nghiệm

```java
public class OsrDemo {
    static long sum(long limit) {
        long result = 0;
        for (long i = 0; i < limit; i++) {
            result += (i ^ (i >>> 3));
        }
        return result;
    }

    public static void main(String[] args) {
        long limit = args.length == 0
                ? 2_000_000_000L
                : Long.parseLong(args[0]);

        long start = System.nanoTime();
        long result = sum(limit);
        long elapsed = System.nanoTime() - start;

        System.out.println("result=" + result);
        System.out.println("elapsedMs=" + elapsed / 1_000_000.0);
    }
}
```

Method `sum` chỉ được gọi một lần, nhưng loop có thể chạy rất lâu. Với HotSpot và cấu hình JIT phù hợp, backedge count có thể kích hoạt OSR compilation trong khi `sum` vẫn đang chạy.

Đây là chương trình minh họa cơ chế, không phải benchmark hiệu năng đáng tin cậy. Kết quả phụ thuộc CPU, JDK, collector, tiered compilation, tải máy và cách JVM khởi động.

### 5.2 Bật compilation log

Trên HotSpot, có thể dùng:

```bash
java -XX:+PrintCompilation OsrDemo
```

Hoặc Unified Logging trên JDK hỗ trợ tag tương ứng:

```bash
java -Xlog:jit+compilation=debug OsrDemo
```

Định dạng log thay đổi theo phiên bản. Trong output `PrintCompilation` của HotSpot, ký hiệu `%` thường đánh dấu compilation dành cho OSR. Một dòng minh họa có thể có dạng:

```text
...  %  ...  OsrDemo::sum @ 4 (.. bytes)
```

Phần `@ 4` là BCI minh họa cho OSR entry. Không nên phụ thuộc chính xác cột, tier hoặc offset trong ví dụ; hãy đọc log của JDK đang chạy.

### 5.3 Phân biệt OSR compilation và normal compilation

Compilation log có thể hiển thị method được biên dịch cho entry thông thường và một compilation riêng có đánh dấu OSR. Điều đó không phải hai bản sao class file. Chúng là các phiên bản mã máy/entry khác nhau cho cùng method, được runtime quản lý trong Code Cache.

Nếu một method được gọi lặp lại nhiều lần nhưng mỗi lần chạy loop ngắn, normal compilation có thể mang lại lợi ích cho các lần gọi sau. Nếu một lần gọi đơn lẻ có loop rất dài, OSR có thể giúp chính lần gọi đó chuyển sang compiled code.

## 6. Các tối ưu vòng lặp mà JIT có thể áp dụng

OSR giúp một loop đang chạy chuyển sang compiled code. Sau khi vào mã máy, JIT có thể tận dụng profile và phân tích tĩnh để tối ưu loop. Các tối ưu dưới đây phụ thuộc compiler, kiến trúc CPU, JDK và hình dạng bytecode; không phải loop nào cũng nhận tất cả tối ưu.

### 6.1 Loop-invariant code motion

Biểu thức không thay đổi trong mỗi vòng lặp có thể được đưa ra ngoài loop nếu compiler chứng minh việc di chuyển không làm thay đổi ngữ nghĩa:

```java
double calculate(double[] values, double factor) {
    double total = 0;
    for (int i = 0; i < values.length; i++) {
        total += values[i] * Math.PI * factor;
    }
    return total;
}
```

`Math.PI` và `factor` không đổi trong loop. JIT có thể đưa một số phép tính bất biến ra ngoài hoặc gộp chúng, tùy biểu diễn và khả năng tối ưu.

### 6.2 Induction variable và strength reduction

Biến vòng lặp như `i` thường tăng đều qua mỗi lượt. Compiler nhận diện induction variable để đơn giản hóa phép tính địa chỉ, kiểm tra điều kiện và các biểu thức phụ thuộc vào `i`.

Ví dụ, thay vì tính lại phép nhân phức tạp ở mỗi vòng, compiler có thể cập nhật một địa chỉ hoặc offset bằng phép cộng nếu điều đó tương đương về ngữ nghĩa và an toàn.

### 6.3 Bounds-check elimination và range-check elimination

Truy cập array Java cần kiểm tra biên. Với loop có dạng rõ ràng:

```java
long sum(int[] values) {
    long total = 0;
    for (int i = 0; i < values.length; i++) {
        total += values[i];
    }
    return total;
}
```

JIT có thể chứng minh `i` luôn nằm trong khoảng hợp lệ và loại bỏ hoặc gộp một số bounds check. Nếu loop thay đổi index theo cách phức tạp, gọi method có side effect hoặc có điều kiện khó chứng minh, kiểm tra biên có thể vẫn còn.

### 6.4 Loop unrolling

Loop unrolling nhân bản thân loop để mỗi iteration xử lý nhiều phần tử hơn, giảm chi phí nhánh và cập nhật biến điều khiển:

```java
for (int i = 0; i < values.length; i++) {
    total += values[i];
}
```

Một dạng unroll khái niệm có thể xử lý `values[i]` đến `values[i + 3]` trong một vòng. Compiler phải xử lý phần dư (remainder loop) và chứng minh truy cập vẫn hợp lệ.

Unrolling có thể tăng kích thước mã máy và áp lực instruction cache. Nhiều vòng lặp không được unroll vì kích thước, nhánh hoặc chi phí dự kiến không có lợi.

### 6.5 Vectorization

Nếu loop thực hiện cùng phép toán độc lập trên nhiều phần tử, JIT có thể dùng SIMD/vector instructions để xử lý nhiều giá trị trong một lệnh máy. Khả năng vectorization phụ thuộc loại dữ liệu, dependency giữa iteration, alignment, CPU và phiên bản compiler.

Java Vector API cung cấp cách diễn đạt vector rõ ràng khi ứng dụng cần kiểm soát vectorization; nó là API riêng và khả năng hỗ trợ phụ thuộc JDK. Không nên giả định mọi vòng `for` tự động được vector hóa.

### 6.6 Profile-guided optimization

JIT có thể tối ưu theo dữ liệu runtime:

- Nhánh thường xuyên đi theo một hướng có thể được bố trí để giảm chi phí nhánh.
- Call site có receiver type ổn định có thể được inline dựa trên giả định speculative.
- Một số đường hiếm gặp có thể được xem là uncommon và chuyển sang slow path.
- Type profile giúp chọn implementation hoặc tối ưu dispatch.

Các giả định profile có thể thay đổi khi workload thay đổi. Nếu giả định bị phá vỡ, JVM có thể deoptimize để giữ đúng ngữ nghĩa.

## 7. Deoptimization: quay lại trạng thái Java có thể diễn giải

### 7.1 Vì sao cần deoptimization?

JIT thường tối ưu dựa trên giả định có thể kiểm tra lúc runtime. Ví dụ, một call site trước đó chỉ nhận `FastParser`; compiler inline `FastParser.parse()`. Sau đó ứng dụng nạp một implementation khác và call site nhận receiver type mới. Mã máy tối ưu có thể không còn hợp lệ với profile cũ.

JVM có thể dùng guard để kiểm tra giả định. Khi guard thất bại hoặc xảy ra uncommon trap, JVM deoptimize: tái dựng logical frame và local state để tiếp tục bằng interpreter hoặc mức compiled code phù hợp khác.

### 7.2 OSR và deoptimization là hai hướng chuyển khác nhau

| Cơ chế | Hướng chuyển | Mục đích |
|---|---|---|
| OSR | Interpreter/frame đang chạy → compiled OSR entry | Tận dụng mã máy cho loop nóng trong lần gọi hiện tại. |
| Deoptimization | Compiled frame → interpreter hoặc trạng thái thực thi ít tối ưu hơn | Khôi phục đúng ngữ nghĩa khi giả định tối ưu không còn đúng hoặc runtime cần trạng thái khác. |

OSR không bảo đảm method sẽ ở compiled code mãi mãi. Một frame đã chuyển bằng OSR vẫn có thể bị deoptimize sau đó.

### 7.3 Recompilation và uncommon trap

Sau deoptimization, runtime có thể tiếp tục thu thập profile, biên dịch lại với dữ liệu mới hoặc thay đổi mức tối ưu. Nếu một giả định liên tục bị phá vỡ, method có thể trải qua nhiều lần deopt/recompile, gây chi phí CPU và làm hiệu năng dao động.

Không phải mọi deoptimization đều là lỗi. Nó là cơ chế bình thường để JIT vừa tối ưu mạnh vừa giữ đúng hành vi Java khi giả định thay đổi.

## 8. Safepoint, GC và OSR

OSR và GC có liên quan ở chỗ JVM cần biết trạng thái thread và reference tại các điểm runtime có thể phối hợp. Mã máy đã biên dịch phải có metadata đủ để GC xác định vị trí object reference (oop maps) và để JVM tái dựng frame khi cần.

Trong loop compiled, compiler thường tạo safepoint poll hoặc cơ chế kiểm tra tương ứng ở các vị trí phù hợp. Nếu loop không có điểm JVM có thể dừng/quan sát trong thời gian dài, một số thao tác toàn JVM có thể bị trì hoãn. HotSpot có các cơ chế xử lý loop và safepoint riêng; hành vi chi tiết phụ thuộc phiên bản và loại loop.

Không nên đồng nhất OSR với GC pause. OSR là chuyển đổi đường thực thi; safepoint là cơ chế phối hợp trạng thái thread cho các thao tác runtime. Một OSR handoff có thể cần điểm an toàn, nhưng bản thân OSR không phải một garbage collection.

## 9. Các yếu tố làm loop khó tối ưu

Một loop có nhiều iteration chưa chắc được JIT tối ưu mạnh. Một số yếu tố có thể hạn chế:

- Method hoặc loop body quá lớn, làm tăng chi phí compile và code size.
- Nhiều nhánh phức tạp hoặc dependency giữa các iteration.
- Gọi method không inline được, đặc biệt khi call site đa hình hoặc implementation lớn.
- Exception thường xuyên hoặc side effect khiến compiler khó di chuyển/loại bỏ thao tác.
- Truy cập dữ liệu không đều, cache miss hoặc pointer chasing khiến CPU memory-bound.
- Lock contention hoặc I/O trong loop; JIT không thể tối ưu bỏ thời gian chờ bên ngoài.
- Profile thay đổi liên tục, khiến speculative optimization thường xuyên bị invalidated.
- Code Cache đầy hoặc compiler queue chịu tải, làm compilation bị trì hoãn.

Khi loop chậm, hãy xác định bottleneck là CPU instructions, memory bandwidth, cache miss, allocation/GC, lock contention hay I/O. OSR chỉ giải quyết việc chuyển sang compiled code; nó không tự loại bỏ mọi nguyên nhân chậm.

## 10. Cách quan sát OSR và tối ưu JIT

### 10.1 PrintCompilation

Trên HotSpot, compilation log là cách trực tiếp để xem method nào được biên dịch và liệu compilation có phải OSR:

```bash
java -XX:+PrintCompilation -XX:+PrintInlining OsrDemo
```

`PrintInlining` thường cần mở diagnostic options:

```bash
java -XX:+UnlockDiagnosticVMOptions \
     -XX:+PrintCompilation \
     -XX:+PrintInlining \
     OsrDemo
```

Output có thể cho thấy method name, compilation level, OSR marker và BCI. Format khác nhau giữa phiên bản JDK. Dấu `%` trong output HotSpot thường biểu thị OSR compilation.

### 10.2 Unified Logging

Với JDK hiện đại, có thể thử:

```bash
java -Xlog:jit+compilation=debug OsrDemo
```

Để lưu log kèm thời gian:

```bash
java -Xlog:jit+compilation=debug:file=jit.log:time,uptime,level,tags OsrDemo
```

Tag và mức log có thể thay đổi theo build/JDK; kiểm tra `java -Xlog:help` trên runtime mục tiêu. Nếu tag không được hỗ trợ, dùng `PrintCompilation` hoặc JFR.

### 10.3 JFR

JFR có thể ghi compilation, deoptimization (nếu event có trong JDK/settings), CPU samples, thread state và GC events:

```bash
jcmd <pid> JFR.start name=jit settings=profile duration=60s filename=jit.jfr
jfr summary jit.jfr
jfr print --events jdk.Compilation,jdk.Deoptimization jit.jfr
```

Event có sẵn và tên trường phụ thuộc JDK. Nếu `jdk.Deoptimization` không tồn tại trong bản runtime, kiểm tra danh sách event bằng `jfr metadata` hoặc `jfr help`; compilation log vẫn là nguồn phù hợp để quan sát OSR marker.

JFR giúp đặt compilation event vào bối cảnh thời gian: method được compile lúc nào, CPU sample đang ở đâu và deoptimization có xuất hiện quanh giai đoạn hiệu năng thay đổi không.

### 10.4 jcmd và Code Cache

Trên HotSpot, có thể xem các diagnostic command khả dụng:

```bash
jcmd <pid> help
jcmd <pid> Compiler.queue
jcmd <pid> Compiler.codecache
```

Các lệnh `Compiler.queue` và `Compiler.codecache` phụ thuộc JDK/build. Chúng giúp kiểm tra compilation queue hoặc mức sử dụng Code Cache khi nghi ngờ compilation bị trì hoãn hoặc code cache pressure.

## 11. Benchmark loop đúng cách

### 11.1 Đừng đo một lần chạy rồi kết luận JIT

Thời gian lần chạy đầu có thể gồm class loading, interpreter execution, profiling, JIT compilation và OSR. Các lần chạy sau có thể dùng mã máy đã biên dịch. Đo một lần duy nhất dễ trộn startup/warmup với steady-state performance.

### 11.2 Dùng JMH

Java Microbenchmark Harness (JMH) giúp tổ chức warmup, measurement, fork và tiêu thụ kết quả để giảm dead-code elimination:

```java
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.State;

@State(Scope.Thread)
public class LoopBenchmark {
    private final int[] values = new int[100_000];

    @Benchmark
    public long sum() {
        long result = 0;
        for (int i = 0; i < values.length; i++) {
            result += values[i];
        }
        return result;
    }
}
```

JMH quản lý vòng warmup/measurement theo cấu hình benchmark. Hãy dùng nhiều fork, workload đại diện và kiểm tra kết quả có được tiêu thụ. Tránh tự viết vòng lặp đo thời gian bằng `System.nanoTime()` rồi kết luận OSR hoặc tối ưu JIT từ một con số duy nhất.

### 11.3 Phân biệt cold-start và steady-state

Ứng dụng command-line, serverless hoặc job chạy ngắn có thể kết thúc trước khi JIT đạt trạng thái tối ưu. Với hệ thống server chạy dài, steady-state có thể quan trọng hơn. Cần đo riêng:

- Startup và thời gian đến request đầu tiên.
- Thời gian warmup đến khi compilation ổn định.
- Throughput và tail latency sau warmup.
- Compilation CPU và deoptimization khi workload thay đổi.

OSR có thể cải thiện một vòng lặp dài trong một lần gọi, nhưng compilation vẫn có chi phí. Với tác vụ rất ngắn, chi phí profiling/compilation có thể lớn hơn phần lợi ích thu được.

## 12. Các hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu đúng |
|---|---|
| OSR là nạp lại class khi loop đang chạy. | OSR chuyển trạng thái thực thi của frame sang compiled code; không reload class. |
| Method phải được gọi nhiều lần mới có thể JIT. | Loop backedge có thể làm method nóng dù method chỉ được gọi một lần. |
| OSR chạy lại method từ đầu bằng mã máy. | OSR tiếp tục từ BCI/loop state tương ứng, không chạy lại các iteration đã hoàn tất. |
| Một OSR compilation có nghĩa normal entry cũng đã compiled. | OSR entry và normal method entry có thể là các compilation riêng. |
| Khi đã vào compiled code thì không thể quay lại interpreter. | Deoptimization có thể tái dựng frame và tiếp tục bằng interpreter hoặc mức thực thi khác. |
| Mọi loop nóng đều được vectorize/unroll. | Tối ưu phụ thuộc profile, hình dạng loop, compiler, JDK và CPU. |
| OSR là một GC pause. | OSR là chuyển đường thực thi; safepoint/GC là cơ chế runtime khác. |
| Tăng CompileThreshold luôn làm loop nhanh hơn. | Ngưỡng ảnh hưởng warmup/compile cost và phụ thuộc chính sách runtime; cần đo trước khi tuning. |

## 13. Quy trình điều tra loop chậm

1. Xác định method và loop nóng bằng CPU profile hoặc JFR execution samples.
2. Phân biệt method được gọi nhiều lần hay một lần gọi có backedge count rất cao.
3. Bật `PrintCompilation` hoặc JIT compilation log để xem normal compilation và OSR compilation.
4. Kiểm tra OSR marker và BCI để xác định loop nào được biên dịch.
5. Dùng JFR/profiler để xem CPU time, allocation, GC, lock contention và thread state trong cùng khoảng thời gian.
6. Nếu loop đã compiled nhưng vẫn chậm, kiểm tra memory access, cache miss, branch, vectorization, bounds checks, allocation và lời gọi method bên trong.
7. Nếu deoptimization lặp lại, kiểm tra profile thay đổi, uncommon trap và các giả định speculative.
8. Benchmark bằng JMH với warmup, fork và workload đại diện; so sánh cả cold-start lẫn steady-state.
9. Chỉ thay đổi JVM flags hoặc viết lại loop khi có bằng chứng cho thấy đó là nguyên nhân và xác nhận lại bằng benchmark.

## 14. Những điểm cần ghi nhớ

- OSR cho phép chuyển một frame đang thực thi từ interpreter sang compiled code khi method trở nên nóng bên trong loop.
- Loop backedge là tín hiệu quan trọng để HotSpot theo dõi độ nóng của vòng lặp.
- Một method được gọi một lần vẫn có thể đủ nóng để OSR nếu loop chạy nhiều iteration.
- OSR compilation tạo entry đặc biệt tại BCI/điểm tiếp tục; normal entry của method có thể cần compilation riêng.
- Khi OSR, JVM phải bảo toàn local state, operand stack, object references và trạng thái cần thiết để tiếp tục đúng vị trí.
- Tiered compilation có thể dùng interpreter, C1 và C2; chính sách/ngưỡng phụ thuộc JDK và runtime profile.
- Sau OSR, JIT có thể áp dụng loop-invariant code motion, induction-variable optimization, range-check elimination, unrolling, vectorization và profile-guided optimization khi phù hợp.
- Deoptimization có thể chuyển compiled frame về trạng thái interpreter khi giả định tối ưu không còn hợp lệ.
- OSR, safepoint và GC là các cơ chế liên quan nhưng không đồng nghĩa.
- Dùng `PrintCompilation`, Unified Logging, JFR và `jcmd` để quan sát compilation; dùng JMH để đo hiệu năng có warmup và fork.

Khi một vòng lặp Java chạy lâu, đừng chỉ hỏi method đã được gọi bao nhiêu lần. Hãy xem loop backedge có đủ nóng để OSR hay chưa, trạng thái frame được chuyển tại BCI nào, mã máy sau đó có được tối ưu hiệu quả không và có deoptimization nào xảy ra hay không. Chuỗi bằng chứng này giúp phân biệt chi phí interpreter, compilation, loop optimization và bottleneck thực tế của chương trình.
