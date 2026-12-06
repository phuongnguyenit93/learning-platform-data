# Ngưỡng độ nóng của phương thức, vòng lặp và quyết định biên dịch

JVM thường bắt đầu thực thi bytecode bằng interpreter. Khi một phương thức hoặc vòng lặp được sử dụng đủ thường xuyên, runtime có thể quyết định biên dịch bytecode thành mã máy bằng Just-In-Time compiler (JIT). Việc một phương thức trở thành “hot” không chỉ dựa vào số lần gọi: JVM còn quan sát số lần quay lại trong vòng lặp, dữ liệu profiling, mức tối ưu đã đạt, tải của compiler và khả năng lưu mã máy trong code cache.

Hai loại hoạt động cần phân biệt là **method invocation** và **loop backedge**. Một phương thức nhỏ được gọi hàng triệu lần có thể nóng do invocation count. Một phương thức chỉ được gọi một lần nhưng chứa vòng lặp chạy hàng tỷ vòng vẫn có thể nóng do backedge count và được biên dịch theo cơ chế **On-Stack Replacement (OSR)**. Hiểu các bộ đếm và quyết định này giúp giải thích thời gian warm-up, compilation log và vì sao mã máy không xuất hiện ngay khi chương trình bắt đầu chạy.

## 1. Từ bytecode đến mã máy

Trong mô hình thực thi phổ biến của HotSpot:

1. Class được nạp, liên kết và sẵn sàng thực thi.
2. Bytecode của phương thức được interpreter thực thi khi cần.
3. Runtime thu thập thông tin về tần suất gọi, vòng lặp, nhánh và kiểu dữ liệu thực tế.
4. Khi chính sách hotness đạt điều kiện, JVM đưa yêu cầu biên dịch vào compiler queue.
5. C1 hoặc C2 biên dịch phương thức hoặc một phiên bản OSR thành mã máy.
6. Các lần thực thi sau có thể đi vào mã máy đã biên dịch.

~~~mermaid
flowchart TD
    A["Gọi phương thức / vào vòng lặp"] --> B["Interpreter thực thi bytecode"]
    B --> C["Cập nhật invocation và backedge counters"]
    C --> D["Thu thập profiling"]
    D --> E{"Chính sách hotness yêu cầu compile?"}
    E -- "Chưa" --> B
    E -- "Rồi" --> F["Đưa yêu cầu vào compiler queue"]
    F --> G["C1 hoặc C2 biên dịch"]
    G --> H["Mã máy trong code cache"]
    H --> I["Thực thi bằng mã đã biên dịch"]
~~~

Đây là mô hình khái niệm. Chính sách và số tầng biên dịch phụ thuộc JVM implementation, phiên bản JDK, kiến trúc và tùy chọn khởi chạy. Đặc tả JVM không bắt buộc một thuật toán hotness hoặc một con số ngưỡng cụ thể.

## 2. Hotness là gì?

**Hotness** là đánh giá runtime về mức độ đáng để biên dịch một phương thức hoặc một vùng thực thi. HotSpot dùng các bộ đếm và thông tin profiling để ước lượng lợi ích của việc biên dịch.

Các tín hiệu quan trọng:

- **Invocation count:** số lần phương thức được gọi hoặc đi vào.
- **Backedge count:** số lần luồng điều khiển quay về một vị trí trước đó trong bytecode, thường là vòng lặp.
- **Profiling data:** kiểu receiver thực tế, nhánh thường được chọn, hành vi gọi phương thức và một số thông tin thực thi khác.
- **Compilation state:** phương thức đã được biên dịch ở tier nào, có phiên bản OSR hay chưa.
- **Compiler load:** số yêu cầu đang chờ và năng lực của các compiler thread.
- **Code cache state:** dung lượng còn lại để lưu mã máy đã biên dịch.

Không có một quy tắc đơn giản kiểu “gọi đúng N lần thì chắc chắn được biên dịch”. Ngưỡng được điều chỉnh bởi chính sách runtime và có thể thay đổi theo workload.

## 3. Invocation counter: phương thức được gọi nhiều lần

Invocation counter phản ánh tần suất một phương thức được gọi. Một phương thức được gọi lặp lại từ nhiều vị trí có thể tích lũy hotness ngay cả khi mỗi lần thực thi chỉ làm ít công việc.

Ví dụ:

~~~java
static int normalize(int value) {
    return Math.max(0, value);
}

static long process(int[] values) {
    long total = 0;
    for (int value : values) {
        total += normalize(value);
    }
    return total;
}
~~~

Mỗi phần tử khiến `normalize` được gọi. Nếu ứng dụng xử lý nhiều mảng hoặc mảng lớn, số lần gọi `normalize` có thể tăng nhanh. Runtime có thể quyết định biên dịch phương thức này sau khi quan sát đủ hoạt động.

Invocation counter thường được dùng để phát hiện phương thức được gọi thường xuyên. Nó không cho biết đầy đủ chi phí của phương thức: một method có thể được gọi nhiều lần nhưng rất rẻ, hoặc được gọi ít lần nhưng mỗi lần chạy lâu.

### 3.1. Một phương thức có thể nóng mà không có vòng lặp

~~~java
static int parseFlag(String value) {
    return switch (value) {
        case "on" -> 1;
        case "off" -> 0;
        default -> -1;
    };
}
~~~

Nếu nhiều request gọi `parseFlag`, invocation count có thể làm phương thức đủ nóng. Không cần một vòng lặp lớn bên trong phương thức để JIT xem xét biên dịch.

## 4. Backedge counter: vòng lặp chạy nhiều vòng

Trong bytecode, vòng lặp thường có một nhánh quay lại vị trí trước đó. Nhánh quay ngược này được gọi là **backedge**. HotSpot có thể đếm số lần backedge được thực thi để nhận biết một vòng lặp nóng.

Ví dụ:

~~~java
static long sum(long limit) {
    long total = 0;
    for (long i = 0; i < limit; i++) {
        total += i;
    }
    return total;
}
~~~

Phương thức có thể chỉ được gọi một lần, nhưng vòng lặp thực hiện nhiều lần nhánh quay lại. Backedge counter có thể tăng mạnh dù invocation counter của `sum` vẫn thấp.

~~~mermaid
flowchart TD
    A["Vào sum()"] --> B["i < limit?"]
    B -- "Có" --> C["total += i; i++"]
    C --> D["Backedge về điều kiện"]
    D --> B
    B -- "Không" --> E["return total"]
~~~

Backedge counter giúp runtime nhận ra một vùng bytecode đang tiêu tốn thời gian trong một lần gọi. Đây là tín hiệu quan trọng cho OSR.

### 4.1. Method nóng và loop nóng không giống nhau

| Tình huống | Invocation count | Backedge count | Khả năng được xem xét |
|---|---:|---:|---|
| Phương thức nhỏ được gọi hàng triệu lần, không có loop | Cao | Thấp hoặc 0 | Biên dịch theo hotness của method |
| Phương thức được gọi một lần, loop chạy rất lâu | Thấp | Cao | OSR cho loop đang chạy |
| Phương thức được gọi nhiều lần, mỗi lần có loop nhỏ | Cao | Tăng dần | Biên dịch method và/hoặc OSR tùy profiling |
| Phương thức chỉ chạy một lần với ít thao tác | Thấp | Thấp | Thường tiếp tục được interpreter thực thi |

Một method có thể đồng thời có invocation hotness và loop hotness. Runtime đánh giá các tín hiệu này theo chính sách của compiler.

## 5. Ngưỡng biên dịch không phải một con số cố định

Các tài liệu hoặc ví dụ có thể nhắc đến một ngưỡng như 10.000 lần gọi. Không nên xem con số đó là quy tắc chung cho mọi JVM.

Ngưỡng thực tế phụ thuộc:

- JVM implementation, ví dụ HotSpot hay một JVM khác.
- Phiên bản JDK và cách cấu hình tiered compilation.
- Kích thước phương thức và đặc điểm bytecode.
- Số lượng phương thức đang được profiling hoặc biên dịch.
- Tải của compiler queue.
- Các cờ runtime, compiler directive và chính sách profiling.
- Ngưỡng riêng cho invocation và backedge ở từng tier.

HotSpot có thể điều chỉnh ngưỡng theo trạng thái runtime. Khi compiler bận, chính sách có thể trì hoãn một số yêu cầu; khi workload ổn định, profiling có thể làm thay đổi quyết định tối ưu.

Vì vậy, khi đọc về “compile threshold”, hãy hỏi rõ: ngưỡng của tier nào, là invocation hay backedge, tiered compilation có bật không, và đang dùng JDK nào?

## 6. Tiered compilation của HotSpot

HotSpot thường dùng tiered compilation để kết hợp interpreter, C1 và C2:

- **Interpreter (Level 0):** thực thi bytecode và thu thập một số thông tin ban đầu.
- **C1 Level 1:** biên dịch nhanh, ít hoặc không thu thập profiling đầy đủ.
- **C1 Level 2:** biên dịch C1 với mức profiling hạn chế.
- **C1 Level 3:** biên dịch C1 với profiling đầy đủ hơn để cung cấp dữ liệu cho tối ưu tiếp theo.
- **C2 Level 4:** biên dịch tối ưu mạnh hơn, sử dụng profiling và các phép biến đổi sâu hơn.

| Level HotSpot | Thành phần thường gặp | Mục đích |
|---:|---|---|
| 0 | Interpreter | Bắt đầu thực thi và thu thập dữ liệu |
| 1 | C1 | Có mã máy nhanh với chi phí biên dịch thấp |
| 2 | C1 | Thu thập một phần profiling |
| 3 | C1 | Thu thập profiling để phục vụ tối ưu |
| 4 | C2 | Tối ưu sâu hơn cho code đủ nóng |

Các level là chi tiết HotSpot, không phải khái niệm bắt buộc của mọi JVM. Một số cấu hình có thể giới hạn tier cao nhất hoặc tắt tiered compilation.

### 6.1. Vì sao không biên dịch mọi phương thức bằng C2 ngay từ đầu?

Biên dịch tối ưu có chi phí:

- Compiler cần CPU và thời gian để phân tích bytecode.
- Profiling có giá trị vì nó phản ánh kiểu và nhánh thực tế.
- Một số phương thức chạy quá ít lần để bù lại chi phí biên dịch.
- Biên dịch tất cả ngay khi khởi động có thể làm tăng startup time và tiêu thụ code cache.

C1 có thể tạo mã máy nhanh với chi phí thấp hơn, đồng thời thu thập profiling để C2 có dữ liệu tối ưu tốt hơn. C2 chỉ được dùng cho các vùng code mà chính sách đánh giá có lợi.

### 6.2. Profiling trước, tối ưu sau

Runtime có thể ghi nhận:

- Một call site thường gặp một loại receiver (monomorphic).
- Một nhánh gần như luôn được chọn.
- Một kiểu dữ liệu cụ thể chiếm ưu thế.
- Một method được gọi thường xuyên từ caller nào.

JIT có thể dùng dữ liệu này để inline lời gọi, loại bỏ nhánh hiếm, suy đoán kiểu hoặc tối ưu phép tính. Những tối ưu dựa trên giả định có thể cần deoptimization nếu giả định không còn đúng.

## 7. On-Stack Replacement (OSR) cho vòng lặp nóng

**On-Stack Replacement** cho phép JVM chuyển một lần thực thi đang chạy từ interpreter hoặc mã ở tier thấp sang phiên bản mã máy được biên dịch, mà không cần đợi phương thức kết thúc rồi mới gọi lại.

OSR đặc biệt hữu ích cho phương thức có vòng lặp dài:

~~~java
static long compute(long count) {
    long result = 0;
    for (long i = 0; i < count; i++) {
        result += transform(i);
    }
    return result;
}
~~~

Giả sử `compute` chỉ được gọi một lần với `count` rất lớn. Invocation count không tăng thêm trong lúc loop chạy, nhưng backedge counter tiếp tục tăng. Khi chính sách quyết định biên dịch, JVM có thể tạo phiên bản OSR và chuyển luồng thực thi vào mã máy tại một điểm tương ứng bên trong loop.

~~~mermaid
flowchart TD
    A["Gọi compute() một lần"] --> B["Interpreter chạy loop"]
    B --> C["Backedge counter tăng"]
    C --> D{"Đủ hot cho OSR?"}
    D -- "Chưa" --> B
    D -- "Đủ" --> E["Compiler tạo OSR nmethod"]
    E --> F["OSR entry point"]
    F --> G["Tiếp tục loop bằng mã máy"]
    G --> H["Thoát loop và return"]
~~~

OSR không phải là một lần gọi phương thức mới từ đầu. Nó chuyển trạng thái thực thi đang có sang mã đã biên dịch. JVM phải ánh xạ các giá trị local và trạng thái operand tương ứng sang biểu diễn mà mã máy cần.

### 7.1. OSR entry và normal entry

Một phương thức có thể có:

- **Normal entry:** điểm vào khi phương thức được gọi theo cách thông thường.
- **OSR entry:** điểm vào được tạo để tiếp tục thực thi một frame đang chạy, thường tại vị trí loop.

Do đó, một phương thức có thể có một compilation record dành cho OSR và một compilation khác dành cho normal entry. Trong log HotSpot, ký hiệu `%` thường đánh dấu compilation kiểu OSR; hãy kiểm tra format log của JDK đang dùng.

### 7.2. OSR không chỉ dành cho một cấu trúc for

Backedge có thể xuất hiện trong `for`, `while`, `do-while` hoặc luồng điều khiển bytecode khác quay lại vị trí trước đó. Điều quan trọng là bytecode có backedge và runtime quan sát thấy nó được thực thi thường xuyên.

## 8. Ví dụ so sánh method hotness và loop hotness

~~~java
public class HotnessDemo {
    static int calls;

    static int smallMethod(int value) {
        return value * 31 + 7;
    }

    static long oneLongLoop(int limit) {
        long total = 0;
        for (int i = 0; i < limit; i++) {
            total += i;
        }
        return total;
    }

    public static void main(String[] args) {
        // Nhiều lần gọi: invocation hotness
        for (int i = 0; i < 2_000_000; i++) {
            calls += smallMethod(i);
        }

        // Một lần gọi, nhưng loop có nhiều backedge
        long result = oneLongLoop(200_000_000);
        System.out.println(calls + result);
    }
}
~~~

Hai con số trong ví dụ chỉ tạo workload minh họa, không phải ngưỡng biên dịch khuyến nghị. Kết quả compilation còn phụ thuộc JDK, CPU, tiered policy và tải hệ thống.

Quan sát dự kiến:

- `smallMethod` có invocation count tăng nhanh.
- `oneLongLoop` có thể chỉ được gọi một lần.
- Backedge của vòng lặp trong `oneLongLoop` tăng mạnh.
- Compilation log có thể hiển thị một OSR compilation cho loop.

Để tránh dead-code elimination làm sai mục đích benchmark, kết quả phải được tiêu thụ. Khi benchmark thực tế, nên dùng JMH thay vì tự viết vòng lặp đo thời gian.

## 9. Compiler queue và độ trễ trước khi có mã máy

Đạt ngưỡng hotness không đồng nghĩa mã máy xuất hiện ngay lập tức. JVM thường gửi yêu cầu vào hàng đợi biên dịch và compiler thread xử lý bất đồng bộ.

Trong khoảng thời gian chờ:

- Interpreter hoặc mã ở tier thấp vẫn có thể tiếp tục chạy.
- Các yêu cầu khác có thể đang chờ compiler thread.
- Một yêu cầu có thể bị trì hoãn, thay thế hoặc không còn cần thiết nếu trạng thái phương thức thay đổi.
- Khi biên dịch hoàn tất, runtime cập nhật điểm vào phù hợp để những lần thực thi sau dùng mã máy.

Compiler queue có thể trở thành nút thắt nếu ứng dụng tạo quá nhiều method hot cùng lúc, ví dụ sau khi một workload mới được kích hoạt hoặc nhiều class được nạp cùng lúc.

Không nên kết luận “ngưỡng quá cao” chỉ từ việc một method chưa có mã máy. Hãy kiểm tra queue, compiler activity, tier và code cache.

## 10. Code cache và khả năng lưu mã máy

Mã máy được biên dịch cần được lưu trong **code cache**. HotSpot quản lý vùng này riêng với Java heap.

Nếu code cache gần đầy hoặc đầy:

- JVM có thể khó lưu thêm compiled code.
- Một số compilation có thể bị trì hoãn hoặc bị từ chối.
- Runtime có thể thực hiện sweeping để loại bỏ mã không còn dùng.
- Log có thể báo code cache đầy hoặc compiler bị disable trong một số tình huống.

Vì vậy, một phương thức nóng vẫn có thể không được biên dịch như mong đợi nếu compiler không thể hoàn tất hoặc lưu kết quả.

Trên HotSpot có thể quan sát code cache bằng:

~~~bash
jcmd <pid> Compiler.codecache
~~~

Lệnh và chi tiết output phụ thuộc phiên bản JDK. Kiểm tra danh sách lệnh được hỗ trợ:

~~~bash
jcmd <pid> help
~~~

## 11. Vì sao một phương thức không được biên dịch?

Một số nguyên nhân phổ biến:

| Nguyên nhân | Giải thích |
|---|---|
| Chưa đủ hotness | Invocation/backedge count chưa đạt chính sách của tier tương ứng. |
| Phương thức chạy ít | Chi phí biên dịch có thể lớn hơn lợi ích dự kiến. |
| Compiler queue bận | Yêu cầu đang chờ hoặc bị trì hoãn. |
| Code cache thiếu chỗ | Không còn đủ vùng phù hợp để lưu mã máy. |
| Compilation bị tắt/giới hạn | JVM flags hoặc runtime policy hạn chế compiler/tier. |
| Compiler directive loại trừ | Một method/class có thể bị exclude khỏi biên dịch hoặc inlining. |
| Phương thức không có bytecode thông thường | Abstract method không có body; native method được xử lý theo cơ chế khác. |
| Method được inline | Không nhất thiết có một compiled method độc lập nếu thân method được nhúng vào caller. |
| Workload thay đổi | Method từng hot có thể không còn được gọi thường xuyên; mã cũ có thể bị loại hoặc thay thế. |

Một điểm dễ nhầm: **không thấy method trong danh sách compiled không chứng minh JIT chưa tối ưu nó**. JIT có thể inline method vào caller. Khi đó, cần xem inlining log hoặc compiler profile thay vì chỉ tìm tên method trong danh sách.

## 12. Inlining và quyết định biên dịch

Inlining là việc compiler chèn thân phương thức được gọi vào mã của caller. Nó thường giảm chi phí call và mở ra cơ hội tối ưu liên phương thức.

~~~java
static int square(int x) {
    return x * x;
}

static int calculate(int value) {
    return square(value) + 1;
}
~~~

Compiler có thể inline `square` vào `calculate`, rồi tối ưu biểu thức thành phép tính tương đương. Khi đó, `square` có thể không xuất hiện như một compiled method riêng trong log ở thời điểm quan sát.

Inlining cũng dựa trên kích thước method, tần suất call site, profiling và chính sách compiler. Method nhỏ không mặc nhiên luôn được inline; method lớn không mặc nhiên không bao giờ được inline.

Nếu một call site chủ yếu gọi một implementation cụ thể, compiler có thể speculative inline dựa trên profile. Khi kiểu runtime khác xuất hiện, JVM có thể deoptimize hoặc dùng đường kiểm tra phù hợp để bảo toàn ngữ nghĩa.

## 13. Deoptimization: khi giả định tối ưu không còn đúng

JIT có thể dựa vào dữ liệu profiling để tạo mã máy tối ưu. Ví dụ, một call site thường chỉ nhận `FastParser`, compiler có thể inline implementation đó và đặt guard kiểm tra kiểu.

Nếu sau này call site nhận một kiểu khác, giả định cũ có thể không còn đúng. JVM có thể:

- Hủy hiệu lực compiled code hoặc một phần phụ thuộc.
- Deoptimize frame đang chạy về trạng thái interpreter hoặc tier thấp hơn.
- Tiếp tục thu thập profiling mới.
- Biên dịch lại với giả định phù hợp hơn.

Điều này giải thích vì sao compiled code có thể bị đánh dấu `made not entrant` hoặc xuất hiện nhiều lần compilation cho cùng một method. Đó không nhất thiết là lỗi; có thể là hoạt động bình thường của adaptive optimization.

## 14. Quan sát compilation bằng PrintCompilation

Trên HotSpot, có thể bật log compilation:

~~~bash
java -XX:+UnlockDiagnosticVMOptions -XX:+PrintCompilation -jar app.jar
~~~

Để xem thêm quyết định inlining:

~~~bash
java -XX:+UnlockDiagnosticVMOptions -XX:+PrintCompilation -XX:+PrintInlining -jar app.jar
~~~

Output có thể có dạng minh họa:

~~~text
  120   3       com.example.HotnessDemo::smallMethod (8 bytes)
  148 %  3       com.example.HotnessDemo::oneLongLoop @ 12 (32 bytes)
  173   4       com.example.HotnessDemo::smallMethod (8 bytes)
~~~

Ý nghĩa khái quát:

- Số đầu thường là compilation ID.
- Số tier như 3 hoặc 4 cho biết mức biên dịch trong HotSpot tiered compilation.
- Ký hiệu `%` thường đánh dấu OSR compilation.
- `@ 12` biểu thị bytecode index liên quan đến điểm OSR trong output minh họa.
- Tên lớp/phương thức và số byte mô tả method được biên dịch.

Format có thể thay đổi theo phiên bản JDK và cờ logging. Hãy đọc output thực tế của runtime đang chạy thay vì phụ thuộc cứng vào một cột hoặc ký hiệu.

## 15. Unified logging và JFR

Trên các JDK hỗ trợ unified logging, có thể thử:

~~~bash
java -Xlog:jit+compilation=debug -jar app.jar
~~~

Để xem tag và mức log có sẵn:

~~~bash
java -Xlog:help
~~~

Tên tag và mức chi tiết có thể khác theo phiên bản HotSpot. Nếu tag không được hỗ trợ, dùng `-XX:+PrintCompilation` hoặc kiểm tra tài liệu JDK cụ thể.

Java Flight Recorder có thể cung cấp sự kiện compilation và compiler phase tùy JDK, cấu hình recording và event settings. Một recording có thể giúp tương quan:

- Thời điểm phương thức được biên dịch.
- Compiler và tier thực hiện compilation.
- Thời lượng compilation.
- Hoạt động deoptimization.
- Code cache statistics.
- CPU, thread và GC trong cùng khoảng thời gian.

Ví dụ bắt recording bằng jcmd:

~~~bash
jcmd <pid> JFR.start name=jit-observation settings=profile duration=120s filename=jit-observation.jfr
~~~

Mở file bằng Java Mission Control và kiểm tra các event compilation/compiler có trong recording. Bộ event mặc định và mức chi tiết thay đổi theo JDK; nếu cần dữ liệu cụ thể, hãy kiểm tra cấu hình JFR trước khi chạy lại phép đo.

## 16. Kiểm tra các cờ compilation của JVM đang chạy

Đừng lấy giá trị threshold từ một bài viết khác rồi áp dụng cho mọi JDK. Trước tiên hãy xem cờ runtime thực tế.

~~~bash
java -XX:+PrintFlagsFinal -version
~~~

Trên PowerShell, có thể lọc các cờ liên quan:

~~~powershell
java -XX:+PrintFlagsFinal -version 2>&1 |
    Select-String 'Tiered|CompileThreshold|InvocationThreshold|BackEdgeThreshold|CodeCache'
~~~

Với tiến trình đang chạy:

~~~bash
jcmd <pid> VM.flags -all
~~~

Một số cờ HotSpot có thể gặp:

- `TieredCompilation`: bật/tắt tiered compilation.
- `TieredStopAtLevel`: giới hạn tier cao nhất.
- `CompileThreshold`: ngưỡng compilation trong một số chế độ.
- `Tier3InvocationThreshold`, `Tier3BackEdgeThreshold`: các ngưỡng liên quan tier 3 ở các bản hỗ trợ.
- `Tier4InvocationThreshold`, `Tier4BackEdgeThreshold`: các ngưỡng liên quan tier 4 ở các bản hỗ trợ.

Không phải mọi cờ đều tồn tại hoặc có cùng ý nghĩa trong mọi JDK. Với tiered compilation, một ngưỡng tổng quát không mô tả đầy đủ chính sách; runtime còn có ngưỡng theo tier, profiling và điều chỉnh động.

## 17. Warm-up và benchmark

Ứng dụng Java có thể chạy chậm hơn trong giai đoạn đầu vì:

- Class loading, verification, linking và initialization.
- Interpreter thực thi trước khi method đủ hot.
- C1/C2 cần thời gian biên dịch.
- Runtime cần thu thập profiling.
- Code cache và compiler queue đang được lấp đầy.

Sau warm-up, một số đường code có thể chạy nhanh hơn nhờ compiled code và inlining. Nhưng không phải mọi ứng dụng đều có warm-up dài hoặc cùng một đường cong hiệu năng.

### 17.1. Tránh tự đo bằng vòng lặp đơn giản

Ví dụ sau dễ gây hiểu nhầm:

~~~java
long start = System.nanoTime();
for (int i = 0; i < 10_000_000; i++) {
    work(i);
}
long elapsed = System.nanoTime() - start;
~~~

Một phép đo như vậy có thể trộn thời gian interpreter, compilation, GC, class loading và workload khác. JIT còn có thể loại bỏ phép tính nếu kết quả không được quan sát.

### 17.2. Dùng JMH

JMH (Java Microbenchmark Harness) hỗ trợ warm-up iteration, measurement iteration, fork process và tiêu thụ kết quả để giảm một số sai lệch thường gặp.

Ví dụ khung benchmark:

~~~java
import org.openjdk.jmh.annotations.*;
import java.util.concurrent.TimeUnit;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
public class NormalizeBenchmark {
    private int value = 42;

    @Benchmark
    public int normalize() {
        return Math.max(0, value);
    }
}
~~~

JMH tự quản lý chu kỳ warm-up và measurement theo cấu hình. Chọn số fork, warm-up và measurement phù hợp với workload; không nên diễn giải một benchmark nhỏ thành dự báo trực tiếp cho toàn ứng dụng.

## 18. Các thí nghiệm quan sát có kiểm soát

Để hiểu các tín hiệu hotness, có thể tạo ba workload riêng:

1. **Call-heavy:** gọi một phương thức nhỏ nhiều lần, không có loop dài trong thân method.
2. **Loop-heavy:** gọi một phương thức một lần nhưng để vòng lặp chạy lâu.
3. **Mixed:** gọi method nhiều lần và mỗi lần có một vòng lặp nhỏ.

Chạy từng workload trong process riêng với compilation log để tránh số liệu của thí nghiệm trước ảnh hưởng đến thí nghiệm sau.

Ghi lại:

| Dữ liệu | Mục đích |
|---|---|
| Invocation count tương đối | Xác định method nào được gọi thường xuyên |
| Backedge/OSR compilation | Xác định loop nào trở thành hot |
| Tier compilation | Quan sát chuyển từ interpreter/C1 sang C2 |
| Compilation duration | Ước lượng chi phí compiler |
| Compiler queue/code cache | Phát hiện giới hạn tài nguyên biên dịch |
| Warm-up và steady-state throughput | Phân biệt hiệu năng ban đầu với trạng thái ổn định |

Không cần thay threshold để chứng minh mọi khái niệm. Trước hết quan sát mặc định; chỉ thay cờ trong môi trường thử nghiệm nếu mục tiêu là hiểu ảnh hưởng của từng chính sách.

## 19. Khi nào nên thay đổi compilation threshold?

Điều chỉnh threshold có thể thay đổi thời gian warm-up và chi phí compilation, nhưng không phải cách sửa hiệu năng mặc định.

Hạ ngưỡng có thể:

- Đưa method vào compiler sớm hơn.
- Tăng CPU dùng cho compilation.
- Tăng số method được biên dịch và áp lực code cache.
- Biên dịch dựa trên profiling còn ít, khiến tối ưu chưa tốt hoặc phải deoptimize nhiều hơn.

Tăng ngưỡng có thể:

- Giảm compilation sớm và giảm chi phí compiler.
- Kéo dài thời gian interpreter hoặc tier thấp chạy.
- Làm chậm thời điểm đạt steady-state performance.

Trước khi điều chỉnh:

1. Xác nhận bottleneck nằm ở warm-up hay steady-state.
2. Đọc compilation log và JFR để biết method/tier thực tế.
3. Kiểm tra compiler queue và code cache.
4. Đo bằng workload đại diện và nhiều lần chạy.
5. Thay đổi một cờ mỗi lần, giữ lại baseline để so sánh.

Với server chạy lâu, mặc định tiered compilation thường là lựa chọn hợp lý. Với command-line tool chạy ngắn, startup và AOT/CDS hoặc native image có thể quan trọng hơn việc hạ threshold.

## 20. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Chỉ số lần gọi method quyết định JIT | Backedge count của vòng lặp và profiling cũng có vai trò. |
| Một method phải được gọi nhiều lần mới được compile | Loop nóng có thể được OSR ngay trong lần gọi dài. |
| Đạt threshold là có mã máy ngay | Compilation thường đi qua queue và compiler thread; code cache cũng có thể giới hạn. |
| Có một compile threshold cố định cho mọi JDK | Ngưỡng phụ thuộc JVM, tier, flags, workload và chính sách động. |
| C1 và C2 giống nhau | C1 ưu tiên biên dịch nhanh/profiling; C2 thường tối ưu sâu hơn. |
| Không thấy method trong danh sách compiled nghĩa là không được tối ưu | Method có thể đã được inline vào caller. |
| OSR là gọi lại method từ đầu | OSR chuyển frame đang chạy vào mã máy tại một điểm trong method. |
| Mã đã compile sẽ luôn được dùng | Deoptimization, invalidation và thay đổi trạng thái có thể khiến compiled code không còn entrant. |
| Hạ threshold luôn làm ứng dụng nhanh hơn | Nó có thể tăng compilation overhead, code cache pressure và làm profiling kém đại diện. |
| Một benchmark vòng lặp tự viết phản ánh JIT ổn định | Benchmark có thể trộn warm-up, compilation, GC và dead-code elimination; dùng JMH. |

## Ghi nhớ

HotSpot đánh giá độ nóng bằng nhiều tín hiệu. Invocation counter cho biết phương thức được gọi bao nhiêu lần; backedge counter cho biết vòng lặp quay lại bao nhiêu lần. Một method được gọi nhiều lần có thể được biên dịch nhờ invocation hotness, còn một method chỉ được gọi một lần nhưng có loop dài vẫn có thể được biên dịch giữa chừng qua On-Stack Replacement.

Tiered compilation thường đưa code qua interpreter, các mức C1 và C2. Ngưỡng không phải một con số cố định: chúng phụ thuộc JDK, tier, profiling, compiler queue và code cache. Khi điều tra, hãy kết hợp compilation log, JFR, jcmd và cờ JVM thực tế; dùng JMH để đo warm-up và steady-state. Chỉ điều chỉnh threshold sau khi đã xác định bottleneck bằng dữ liệu.
