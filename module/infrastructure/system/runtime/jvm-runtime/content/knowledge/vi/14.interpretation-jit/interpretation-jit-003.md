# C1, C2 và các mức biên dịch trong HotSpot theo cấu hình

HotSpot không nhất thiết biên dịch một phương thức Java thành mã máy ngay khi ứng dụng khởi động. Ban đầu, JVM có thể thông dịch bytecode. Khi phương thức hoặc vòng lặp được thực thi đủ thường xuyên, HotSpot thu thập thông tin về hành vi thực tế rồi biên dịch mã nóng để chạy nhanh hơn.

Trong chế độ **tiered compilation**, HotSpot kết hợp hai compiler chính: **C1** và **C2**. C1 biên dịch nhanh, có thể bổ sung các bộ đếm và dữ liệu profiling. C2 sử dụng thông tin thu thập được để thực hiện các tối ưu hóa sâu hơn. Các mức biên dịch từ 0 đến 4 mô tả tiến trình này, từ thông dịch đến mã tối ưu do C2 tạo ra.

Hiểu các mức biên dịch giúp giải thích vì sao ứng dụng có giai đoạn warm-up, vì sao một method có thể được biên dịch nhiều lần, vì sao vòng lặp đang chạy có thể chuyển sang mã máy và vì sao đôi khi JVM phải deoptimize rồi quay lại thông dịch.

Bài học thuộc chương **Thông dịch và JIT** của module **RUNTIME_JVM_RUNTIME**. Module khám phá hoạt động bên trong JVM từ nạp lớp, thực thi bytecode, JIT, mô hình bộ nhớ, GC đến cơ chế luồng và quản lý tài nguyên. Người học thực hành đọc GC log, thread dump, heap dump và Java Flight Recorder để giải thích lỗi và tối ưu runtime.

Sau bài học, bạn có thể:

- Phân biệt vai trò của interpreter, C1 và C2 trong HotSpot.
- Giải thích các mức biên dịch 0, 1, 2, 3 và 4 của tiered compilation.
- Mô tả cách invocation counter, back-edge counter và profiling góp phần xác định mã nóng.
- Giải thích vì sao C1 thường được dùng trước C2.
- Phân biệt biên dịch method thông thường với On-Stack Replacement (OSR).
- Giải thích deoptimization và các giả định tối ưu có thể bị vô hiệu hóa.
- Cấu hình giới hạn tier bằng các JVM flags phù hợp.
- Quan sát hoạt động biên dịch qua log, jcmd và Java Flight Recorder.
- Thiết kế benchmark có warm-up để đánh giá hành vi JIT đáng tin cậy hơn.

## 1. Vì sao HotSpot có nhiều mức biên dịch?

Bytecode Java có thể được thực thi theo hai cách chính:

- **Thông dịch:** interpreter đọc bytecode và thực hiện từng instruction.
- **Biên dịch JIT:** compiler dịch bytecode của phần mã được chọn thành mã máy phù hợp với CPU và runtime hiện tại.

Thông dịch giúp ứng dụng bắt đầu chạy mà không phải biên dịch trước tất cả method. JIT giúp những đoạn code được chạy thường xuyên tránh chi phí thông dịch lặp lại.

Tuy nhiên, biên dịch cũng tiêu tốn CPU và thời gian. Nếu biên dịch quá sâu một phương thức chỉ chạy một lần, chi phí compiler có thể lớn hơn lợi ích nhận được. Ngược lại, một phương thức chạy hàng triệu lần có thể đáng được tối ưu kỹ để tăng throughput.

Tiered compilation cân bằng các mục tiêu:

1. Bắt đầu thực thi nhanh bằng interpreter.
2. Dùng C1 để tạo mã máy nhanh khi method trở nên nóng.
3. Thu thập profile trong lúc ứng dụng chạy.
4. Dùng C2 để tối ưu sâu hơn các method có giá trị.
5. Cho phép JVM thay đổi quyết định khi hành vi thực tế khác với giả định trước đó.

### Luồng tổng quát

~~~text
             Bytecode
                |
                v
        Level 0: Interpreter
                |
       Method / loop đủ nóng
                |
                v
        C1 biên dịch nhanh
          /      |      \
         v       v       v
      Level 1  Level 2  Level 3
      không    profile  profile
      profile  giới hạn đầy đủ
         \       |       /
          \      |      /
           profile đủ hữu ích
                   |
                   v
             C2 compiler
                   |
                   v
          Level 4: mã tối ưu
                   |
          giả định không còn đúng
                   |
                   v
              Deoptimization
                   |
                   v
        Interpreter / mức thấp hơn
~~~

Đây là mô hình khái niệm. Một method không bắt buộc phải đi qua mọi mức theo đúng thứ tự. Quyết định phụ thuộc profile, bộ đếm, ngưỡng động, compiler queue, cấu hình và trạng thái runtime.

## 2. C1 và C2 là gì?

C1 và C2 là tên hai compiler trong HotSpot, không phải thuật ngữ bắt buộc của đặc tả JVM. JVM implementation khác có thể dùng compiler và chiến lược JIT khác.

### C1: compiler biên dịch nhanh

C1 thường được gọi là *client compiler*. Mục tiêu của C1 là biên dịch bytecode thành mã máy trong thời gian tương đối ngắn, với các tối ưu hóa có chi phí compiler vừa phải.

C1 có thể:

- Biên dịch method để giảm chi phí thông dịch.
- Thực hiện các tối ưu hóa cục bộ và tối ưu điều khiển luồng.
- Chèn bộ đếm hoặc instrumentation để thu thập profile.
- Cung cấp dữ liệu về kiểu receiver, nhánh điều khiển và hành vi lời gọi cho quyết định tối ưu tiếp theo.

C1 phù hợp với giai đoạn đầu khi ứng dụng đang warm-up. Nó giúp method nóng chạy mã máy sớm mà không phải chờ C2 thực hiện một lượt tối ưu hóa tốn thời gian hơn.

### C2: compiler tối ưu sâu

C2 thường được gọi là *server compiler*. C2 có thể dành nhiều công sức hơn để phân tích và tối ưu mã nóng.

Một số tối ưu hóa thường gắn với C2 gồm:

- Inlining lời gọi method dựa trên profile và các điều kiện runtime.
- Loại bỏ mã không thể ảnh hưởng kết quả (dead-code elimination).
- Tối ưu biểu thức và loại bỏ phép tính dư thừa.
- Loại bỏ kiểm tra hoặc nhánh khi có đủ bằng chứng và giả định hợp lệ.
- Tối ưu vòng lặp, phân tích phạm vi và một số dạng vectorization khi phù hợp.
- Tối ưu phân bổ và sử dụng thanh ghi.

C2 có thể tạo mã chạy nhanh hơn cho workload ổn định, nhưng thời gian biên dịch và chi phí phân tích thường cao hơn C1.

### So sánh C1 và C2

| Khía cạnh | C1 | C2 |
|---|---|---|
| Mục tiêu | Biên dịch nhanh, hỗ trợ warm-up | Tối ưu sâu cho mã nóng |
| Chi phí compiler | Thường thấp hơn | Thường cao hơn |
| Tối ưu hóa | Nhanh, mức vừa phải | Phân tích và tối ưu mạnh hơn |
| Profiling | Có thể tạo profile tùy mức biên dịch | Sử dụng profile để đưa ra quyết định tối ưu |
| Vai trò trong tiered mode | Các mức 1, 2, 3 | Mức 4 |
| Tác động | Giảm thời gian chờ trước khi có mã máy | Tăng hiệu năng steady-state cho mã phù hợp |

Tên gọi client/server xuất phát từ lịch sử các chế độ VM và compiler. Không nên suy ra rằng C1 chỉ chạy trên desktop còn C2 chỉ chạy trên server. Trong HotSpot hiện đại, tiered compilation có thể phối hợp cả hai trên cùng một tiến trình.

## 3. Năm mức biên dịch trong HotSpot tiered compilation

HotSpot dùng các mức biên dịch được đánh số từ 0 tới 4 khi tiered compilation hoạt động.

| Level | Thành phần thực thi | Profiling | Ý nghĩa |
|---:|---|---|---|
| 0 | Interpreter | Có thể thu thập một số bộ đếm và profile runtime | Thực thi bytecode |
| 1 | C1 | Không profiling | Biên dịch nhanh, mã máy đơn giản |
| 2 | C1 | Profiling giới hạn | Mã máy kèm một phần thông tin profile |
| 3 | C1 | Profiling đầy đủ | Mã máy và profile chi tiết hơn |
| 4 | C2 | Dùng profile để tối ưu | Mã máy tối ưu sâu |

Các mức này là quy ước nội bộ của HotSpot. Chúng không xuất hiện như một khái niệm bắt buộc trong bytecode hay đặc tả ngôn ngữ Java.

### Level 0: Interpreter

Khi method chưa được biên dịch, HotSpot có thể thực thi bytecode bằng interpreter.

Interpreter giúp:

- Khởi động ứng dụng mà không phải biên dịch trước tất cả method.
- Thu thập invocation count và dữ liệu về vòng lặp.
- Xác định những method có tần suất sử dụng đáng chú ý.
- Cung cấp thông tin ban đầu cho quyết định biên dịch.

Thông dịch không có nghĩa là JVM không tối ưu gì. HotSpot vẫn quản lý runtime, profile và có thể thực hiện các cơ chế tối ưu khác; điểm chính là bytecode của method chưa được thực thi bằng một bản mã máy JIT tương ứng.

### Level 1: C1 không profiling

Ở level 1, C1 biên dịch method thành mã máy mà không chèn profiling đầy đủ.

Mức này hữu ích khi JVM muốn có mã máy nhanh, nhưng chưa cần thu thập profile chi tiết cho một method. Nó giảm chi phí thông dịch và tránh một phần overhead của instrumentation.

### Level 2: C1 profiling giới hạn

Ở level 2, C1 tạo mã máy và thu thập một tập thông tin profiling giới hạn. Các bộ đếm lời gọi và vòng lặp có thể giúp JVM đánh giá độ nóng và hành vi thực thi mà không phải sử dụng toàn bộ instrumentation của level 3.

Mức 2 là một bước trung gian giữa biên dịch nhanh không profile và biên dịch C1 với profile đầy đủ.

### Level 3: C1 profiling đầy đủ

Ở level 3, C1 biên dịch method và thu thập profile chi tiết hơn. Dữ liệu có thể phản ánh:

- Kiểu thực tế của object đi qua một vị trí gọi method.
- Nhánh nào được thực hiện thường xuyên.
- Hành vi của các điểm gọi ảo hoặc interface.
- Tần suất thực thi và vòng lặp.

Profile này có thể giúp C2 quyết định có nên inline một lời gọi, chuyên biệt hóa đường chạy hoặc áp dụng một số tối ưu hóa dựa trên hành vi quan sát được hay không.

### Level 4: C2 tối ưu

Ở level 4, C2 biên dịch method dựa trên bytecode và thông tin profile sẵn có. C2 có thể đưa ra các giả định có tính chuyên biệt hóa để tối ưu đường chạy phổ biến.

Ví dụ, nếu một điểm gọi ảo trong profile gần như luôn nhận object thuộc một class cụ thể, C2 có thể tối ưu cho trường hợp phổ biến đó và giữ cơ chế kiểm tra để xử lý trường hợp khác. Nếu giả định không còn đúng, JVM có thể deoptimize mã đã biên dịch.

### Không phải method nào cũng lên level 4

Một method có thể:

- Chỉ chạy ở interpreter vì quá ít được gọi.
- Được biên dịch lên C1 level 1 để giảm chi phí thực thi.
- Dừng ở level 2 hoặc 3 do cấu hình hoặc quyết định runtime.
- Được C2 biên dịch lên level 4 khi đủ nóng.
- Được biên dịch cho một vòng lặp bằng OSR mà không cần method entry thông thường đi qua cùng lộ trình.

Không có yêu cầu rằng mọi method phải đạt level 4. JVM cần tối ưu toàn ứng dụng trong giới hạn CPU, bộ nhớ code cache và thời gian biên dịch.

## 4. Invocation counter và back-edge counter

HotSpot cần ước lượng phần code nào đủ nóng để đáng biên dịch. Hai khái niệm quan trọng là bộ đếm lời gọi và bộ đếm nhánh quay lại trong vòng lặp.

### Invocation counter

Invocation counter theo dõi số lần một method được gọi hoặc các sự kiện liên quan đến việc method trở nên nóng.

Ví dụ:

~~~java
static int normalize(int value) {
    return Math.abs(value);
}

for (int i = 0; i < 1_000_000; i++) {
    normalize(i);
}
~~~

Nếu normalize được gọi lặp lại nhiều lần, nó có thể trở thành ứng viên biên dịch. JVM không chỉ nhìn một lần gọi riêng lẻ mà còn cân nhắc profile, ngưỡng và trạng thái của method.

### Back-edge counter

Back edge là nhánh điều khiển quay trở lại một vị trí trước đó trong bytecode, thường xuất hiện ở cuối thân vòng lặp.

~~~java
static long sum(int count) {
    long total = 0;

    for (int i = 0; i < count; i++) {
        total += i;
    }

    return total;
}
~~~

Vòng lặp có thể được thực hiện hàng triệu lần trong một lần gọi method. Nếu chỉ đếm số lần gọi method, HotSpot có thể bỏ qua một method được gọi ít lần nhưng mỗi lần chạy một vòng lặp rất dài. Back-edge counter giúp phát hiện trường hợp đó.

### Ngưỡng không phải một con số cố định cho mọi method

Ngưỡng biên dịch trong HotSpot chịu ảnh hưởng bởi:

- Tiered compilation đang bật hay tắt.
- Mức biên dịch hiện tại và mức tiếp theo.
- Invocation/back-edge counters.
- Độ dài và cấu trúc method.
- Profile và quyết định của runtime.
- Compiler queue và tài nguyên CPU.
- JVM flags hoặc compiler directives được cấu hình.

Vì vậy, không nên nói một method luôn được biên dịch sau đúng N lần gọi. Tiered mode sử dụng các bộ đếm và ngưỡng theo từng mức; flag CompileThreshold không phải một con số duy nhất quyết định mọi lần chuyển tier. Các giá trị mặc định và mức độ ảnh hưởng của từng flag có thể thay đổi giữa phiên bản, loại VM và chế độ biên dịch.

## 5. Profile giúp C2 tối ưu như thế nào?

C1 có thể thu thập dữ liệu khi method chạy. C2 sử dụng dữ liệu đó để ưu tiên tối ưu đường chạy thường gặp.

### Ví dụ: lời gọi ảo

~~~java
interface Formatter {
    String format(String value);
}

final class PlainFormatter implements Formatter {
    public String format(String value) {
        return value.trim();
    }
}

static String render(Formatter formatter, String input) {
    return formatter.format(input);
}
~~~

Nếu điểm gọi formatter.format trong một workload chỉ nhận PlainFormatter, profile có thể cho thấy receiver gần như đơn hình (monomorphic).

C2 có thể inline method format của PlainFormatter vào render nếu các điều kiện khác phù hợp. Việc inline có thể giúp compiler nhìn thấy thêm cơ hội tối ưu trong phần code bên trong.

Nhưng nếu sau đó một implementation khác xuất hiện, giả định chuyên biệt hóa có thể không còn đúng. HotSpot phải kiểm tra điều kiện hoặc deoptimize để đảm bảo ngữ nghĩa chương trình.

### Profile không phải dự đoán chắc chắn

Profile chỉ mô tả những gì JVM đã quan sát. Nó không đảm bảo hành vi tương lai giống hệt quá khứ.

Ví dụ:

- Startup có một loại implementation, nhưng production có nhiều loại.
- Dữ liệu test chỉ chứa chuỗi ngắn, còn production có chuỗi dài.
- Một nhánh hiếm không xuất hiện trong warm-up nhưng xuất hiện sau đó.
- Class mới được nạp làm thay đổi giả định về hierarchy.

Do đó, profile giúp tối ưu theo hành vi thực tế, nhưng HotSpot cần cơ chế bảo vệ và deoptimization để xử lý các tình huống thay đổi.

## 6. Biên dịch method và On-Stack Replacement (OSR)

Một method có thể chạy lâu trong interpreter, đặc biệt khi nó chứa vòng lặp dài. Nếu JVM đợi method kết thúc rồi mới dùng mã máy ở lần gọi tiếp theo, phần lớn thời gian của vòng lặp hiện tại đã trôi qua.

**On-Stack Replacement (OSR)** cho phép JVM chuyển một frame đang chạy từ interpreter sang mã máy đã biên dịch tại một điểm phù hợp trong vòng lặp.

### Ví dụ vòng lặp dài

~~~java
static long calculate(long limit) {
    long result = 0;

    for (long i = 0; i < limit; i++) {
        result += (i * 31) % 97;
    }

    return result;
}
~~~

Nếu calculate được gọi một lần với limit rất lớn, back-edge counter có thể làm vòng lặp trở nên nóng dù invocation counter của method chỉ tăng một lần.

HotSpot có thể yêu cầu biên dịch OSR. Khi mã máy OSR sẵn sàng và runtime chuyển được frame, vòng lặp đang chạy tiếp tục từ vị trí tương ứng trong mã đã biên dịch.

### Method entry và OSR entry

Hai dạng biên dịch cần phân biệt:

- **Normal entry compilation:** mã máy bắt đầu thực thi method từ điểm vào thông thường.
- **OSR compilation:** mã máy có điểm vào đặc biệt để tiếp tục một frame đang chạy ở bytecode offset tương ứng, thường là vị trí trong vòng lặp.

Một method có thể có bản mã máy normal entry và một hoặc nhiều bản OSR cho các điểm vào khác nhau. Không nên coi một sự kiện OSR là bằng chứng method đã được biên dịch theo đường vào thông thường.

### OSR không thay đổi kết quả chương trình

OSR là chuyển đổi cách thực thi, không thay đổi ngữ nghĩa Java. JVM phải ánh xạ trạng thái local variables, operand stack và vị trí thực thi từ frame interpreter sang trạng thái phù hợp với mã máy đã biên dịch.

Nếu không thể dùng mã OSR vì một lý do runtime, method vẫn có thể tiếp tục bằng đường thực thi khác.

## 7. Deoptimization: khi mã tối ưu không còn phù hợp

C2 có thể tạo mã dựa trên các giả định được suy ra từ profile hoặc trạng thái runtime. Những giả định này có thể hợp lệ trong một thời gian nhưng không còn đúng sau đó.

**Deoptimization** là cơ chế JVM rời khỏi mã máy đã biên dịch và quay về trạng thái thực thi ít tối ưu hơn, thường là interpreter hoặc một mức biên dịch thấp hơn.

### Những tình huống có thể dẫn đến deoptimization

- Một kiểu object mới xuất hiện tại điểm gọi từng được xem là đơn hình.
- Class hierarchy thay đổi do class mới được nạp hoặc một giả định liên quan bị vô hiệu hóa.
- Một nhánh hiếm xuất hiện và cần đường xử lý chưa được chuyên biệt hóa.
- Một guard hoặc giả định runtime của mã tối ưu thất bại.
- JVM cần tái dựng trạng thái Java để xử lý một tình huống mà mã máy hiện tại không tiếp tục theo đường tối ưu.

### Deoptimization không nhất thiết là lỗi

Deoptimization là một phần bình thường của JIT. JVM có thể quay về interpreter, thu thập profile mới rồi biên dịch lại bằng giả định phù hợp hơn.

~~~text
C2 compiled code
       |
       v
Guard / assumption no longer valid
       |
       v
Deoptimization
       |
       v
Reconstruct interpreter state
       |
       v
Continue execution
       |
       v
Collect updated profile
       |
       v
Recompile if worthwhile
~~~

Trong log hoặc JFR, có thể thấy sự kiện deoptimization. Một vài sự kiện không tự động chứng minh có vấn đề hiệu năng. Cần xem tần suất, nguyên nhân, method liên quan và tác động tới latency/throughput.

### Uncommon trap

Một số đường chạy hiếm được C2 xem là uncommon path. Compiler có thể không tạo đường xử lý đầy đủ ngay trong mã tối ưu mà đặt guard để chuyển về interpreter khi tình huống hiếm xuất hiện. Khi guard thất bại, JVM có thể thực hiện uncommon trap và deoptimization.

Điều này cho phép C2 tối ưu mạnh đường chạy phổ biến mà vẫn bảo đảm chương trình xử lý đúng trường hợp khác.

## 8. Cấu hình các mức biên dịch trong HotSpot

HotSpot cung cấp một số JVM flags để bật/tắt tiered compilation hoặc giới hạn mức biên dịch tối đa.

### Tiered compilation

~~~bash
java -XX:+TieredCompilation -jar application.jar
~~~

Flag này bật tiered compilation. Trên các bản HotSpot phổ biến, tiered compilation được bật mặc định trong Server VM, nhưng hãy xác minh trên đúng runtime thay vì giả định mọi JDK và môi trường đều giống nhau.

Tắt tiered compilation:

~~~bash
java -XX:-TieredCompilation -jar application.jar
~~~

Khi tắt tiered compilation, HotSpot không dùng cùng lộ trình phối hợp C1/C2 theo các tier 0–4. Cách compiler được chọn còn phụ thuộc build và loại VM. Không nên dùng flag này như một tối ưu mặc định cho production.

### TieredStopAtLevel

Flag **-XX:TieredStopAtLevel** giới hạn mức biên dịch tối đa trong chế độ tiered.

Ví dụ:

~~~bash
java -XX:+TieredCompilation -XX:TieredStopAtLevel=1 -jar application.jar
~~~

Chỉ cho phép tiến tới level 1.

~~~bash
java -XX:+TieredCompilation -XX:TieredStopAtLevel=2 -jar application.jar
~~~

Giới hạn ở level 2.

~~~bash
java -XX:+TieredCompilation -XX:TieredStopAtLevel=3 -jar application.jar
~~~

Cho phép C1 profiling đầy đủ nhưng không tiến tới C2 level 4.

~~~bash
java -XX:+TieredCompilation -XX:TieredStopAtLevel=4 -jar application.jar
~~~

Cho phép các mức tiered đến C2 level 4. Đây thường là mức tối đa mặc định trong cấu hình tiered phổ biến của HotSpot.

### Bảng lựa chọn theo mục tiêu thử nghiệm

| Cấu hình | Hành vi khái quát | Mục tiêu thử nghiệm |
|---|---|---|
| -Xint | Chạy interpreter, không dùng JIT compilation thông thường | So sánh chi phí thông dịch hoặc chẩn đoán |
| -XX:TieredStopAtLevel=1 | C1 không profiling | Quan sát tác động của C1 compile nhanh |
| -XX:TieredStopAtLevel=2 | C1 với profiling giới hạn | So sánh mức profile thấp |
| -XX:TieredStopAtLevel=3 | C1 với profiling đầy đủ, không lên C2 | Quan sát vai trò C1/profile |
| -XX:TieredStopAtLevel=4 | Cho phép C2 | Chạy tiered compilation đầy đủ |

-Xint là chế độ thông dịch, còn TieredStopAtLevel=1 vẫn cho phép C1 biên dịch. Hai cấu hình không tương đương.

### Kiểm tra flags thực tế

Xem các JVM flags:

~~~bash
java -XX:+PrintFlagsFinal -version
~~~

Có thể lọc các flag liên quan đến tiered compilation, ví dụ TieredCompilation, TieredStopAtLevel, CompileThreshold hoặc các flag compiler khác. Tên, khả năng thay đổi và giá trị mặc định có thể phụ thuộc JDK.

Với tiến trình đang chạy:

~~~bash
jcmd <pid> VM.flags
jcmd <pid> VM.command_line
~~~

Các lệnh này giúp xác nhận cấu hình của đúng tiến trình, tránh nhầm biến môi trường hoặc options của terminal khác.

## 9. Quan sát hoạt động biên dịch

Không thể suy luận đầy đủ trạng thái JIT chỉ từ thời gian khởi động. Hãy dùng log và công cụ chẩn đoán để xem method nào được biên dịch, ở tier nào và có deoptimization hay không.

### PrintCompilation

Trong HotSpot, có thể dùng:

~~~bash
java -XX:+PrintCompilation -jar application.jar
~~~

Output có thể chứa:

- ID của compile task.
- Thời gian tương đối.
- Tên class và method.
- Bytecode size.
- Mức biên dịch hoặc thông tin OSR.
- Các dấu hiệu method được thay thế hoặc trạng thái compilation.

Định dạng output có thể khác giữa các phiên bản JDK. Hãy xem đây là log chẩn đoán chứ không phải định dạng máy đọc ổn định.

### Unified logging

Trên HotSpot JDK 9 trở lên, unified logging cung cấp các tag liên quan JIT. Ví dụ:

~~~bash
java -Xlog:jit+compilation=debug -jar application.jar
~~~

Để xem tag và mức log có sẵn trên runtime:

~~~bash
java -Xlog:help
~~~

Có thể tăng mức chi tiết trong một thử nghiệm ngắn, nhưng log compilation dày có thể tạo overhead và lượng output lớn. Không bật mức debug cao trên production nếu chưa đánh giá tác động.

### PrintInlining

Để quan sát quyết định inline trong HotSpot:

~~~bash
java -XX:+UnlockDiagnosticVMOptions -XX:+PrintInlining -jar application.jar
~~~

Output có thể cho biết lời gọi nào được inline, lời gọi nào không và lý do được compiler báo cáo. Đây là diagnostic output phụ thuộc phiên bản và implementation.

### jcmd compiler commands

Một số diagnostic command hữu ích:

~~~bash
jcmd <pid> Compiler.queue
jcmd <pid> Compiler.codecache
jcmd <pid> VM.flags
~~~

- Compiler.queue giúp quan sát yêu cầu biên dịch đang chờ.
- Compiler.codecache cung cấp thông tin về vùng nhớ lưu mã máy đã biên dịch.
- VM.flags cho biết cấu hình JVM hiện tại.

Không phải mọi command đều có trên mọi VM hoặc phiên bản. Dùng lệnh sau để xem command khả dụng:

~~~bash
jcmd <pid> help
~~~

## 10. Quan sát JIT bằng Java Flight Recorder

Java Flight Recorder (JFR) có thể ghi các sự kiện liên quan đến compilation, compiler phase, deoptimization và code cache tùy JDK.

Bắt đầu một bản ghi ngắn:

~~~bash
jcmd <pid> JFR.start name=jit-study settings=profile duration=60s filename=jit-study.jfr
~~~

Xem tổng quan file:

~~~bash
jfr summary jit-study.jfr
~~~

Mở file trong JDK Mission Control hoặc công cụ tương thích để xem các nhóm sự kiện liên quan:

- Compilation: method được biên dịch, thời gian và compiler liên quan.
- Compiler phase: thông tin các pha compiler nếu cấu hình ghi nhận.
- Deoptimization: thời điểm và nguyên nhân chuyển khỏi mã tối ưu.
- Code cache: tình trạng vùng nhớ chứa mã máy nếu có sự kiện tương ứng.
- CPU load và thread activity: đặt compilation vào bối cảnh tải CPU.

Tên event và mức chi tiết phụ thuộc phiên bản JDK, cấu hình recording và implementation. Không phải mọi JDK đều ghi tất cả sự kiện trong mọi profile mặc định.

### Đọc sự kiện trong bối cảnh

Nếu thấy nhiều compilation event, hãy đặt các câu hỏi:

1. Method nào được biên dịch nhiều lần?
2. Mức biên dịch tăng từ C1 lên C2 hay method được biên dịch lại ở cùng mức?
3. Thời gian compiler có đáng kể so với thời gian ứng dụng không?
4. Có deoptimization lặp lại ở cùng method không?
5. Code cache có gần đầy không?
6. Các event xảy ra trong warm-up hay khi tải production đã ổn định?

Một compilation event đơn lẻ thường là hoạt động bình thường của JVM. Cần đo tác động tới latency và CPU trước khi kết luận compilation là bottleneck.

## 11. Warm-up và hành vi hiệu năng

Ứng dụng Java thường có khác biệt giữa giai đoạn startup/warm-up và steady-state.

Trong warm-up:

- Nhiều method mới được thực thi lần đầu.
- Interpreter thu thập thông tin và bộ đếm tăng.
- C1 biên dịch một số method.
- Profile dần hình thành.
- C2 có thể biên dịch các method đủ nóng.
- Code cache tăng khi mã máy được cài đặt.

Sau warm-up, những method thường dùng có thể chạy bằng mã máy đã biên dịch và tối ưu dựa trên profile.

### Không phải mọi ứng dụng đều có cùng warm-up

Một ứng dụng command-line chạy vài giây có thể kết thúc trước khi phần lớn method đạt trạng thái tối ưu. Một service chạy liên tục có thể tận dụng C2 tốt hơn. Một serverless function lại phải cân nhắc thời gian khởi động và thời lượng xử lý ngắn.

Do đó, không thể mặc định tối đa hóa steady-state throughput luôn là mục tiêu đúng. Với ứng dụng nhạy startup latency, chi phí biên dịch cũng là một phần của hiệu năng tổng thể.

### Phân biệt startup latency, warm-up và steady-state

| Chỉ số | Câu hỏi |
|---|---|
| Startup latency | Ứng dụng sẵn sàng nhận request sau bao lâu? |
| Warm-up time | Mất bao lâu để các method quan trọng đạt trạng thái thực thi mong muốn? |
| Steady-state throughput | Sau warm-up, hệ thống xử lý được bao nhiêu request/giây? |
| Tail latency | Các request chậm nhất có bị ảnh hưởng bởi compilation hoặc deoptimization không? |
| Compiler CPU | JIT tiêu tốn bao nhiêu CPU trong giai đoạn đo? |

Một cấu hình tiered khác có thể cải thiện một chỉ số nhưng làm xấu chỉ số khác. Cần chọn theo SLO và workload thực tế.

## 12. Benchmark C1/C2 một cách công bằng

Khi so sánh các mức biên dịch, tránh đo một lần rồi kết luận.

JMH là framework phù hợp cho microbenchmark Java vì có cơ chế warm-up, fork, measurement iteration và kiểm soát một số sai lệch thường gặp.

Ví dụ cấu trúc benchmark:

~~~java
import org.openjdk.jmh.annotations.*;

import java.util.concurrent.TimeUnit;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
@Warmup(iterations = 5)
@Measurement(iterations = 8)
@Fork(3)
public class JitBenchmark {
    private int value = 17;

    @Benchmark
    public int compute() {
        int x = value;
        return (x * 31 + 7) ^ (x >>> 2);
    }
}
~~~

### So sánh theo cấu hình JVM riêng

Chạy cùng benchmark với các cấu hình:

~~~bash
java -jar benchmarks.jar -jvmArgs "-XX:TieredStopAtLevel=1"
~~~

~~~bash
java -jar benchmarks.jar -jvmArgs "-XX:TieredStopAtLevel=3"
~~~

~~~bash
java -jar benchmarks.jar -jvmArgs "-XX:TieredStopAtLevel=4"
~~~

Cú pháp JMH có thể cần điều chỉnh theo phiên bản và cách đóng gói benchmark. Mỗi fork phải khởi tạo JVM với cấu hình tương ứng. Không thay đổi flags giữa chừng trong cùng một tiến trình rồi so sánh như thể đó là hai lần chạy độc lập.

### Những yếu tố cần kiểm soát

- Dùng cùng JDK build, vendor và kiến trúc CPU.
- Dùng cùng heap, GC và các JVM options khác.
- Giữ input và dữ liệu giống nhau.
- Có warm-up đủ để benchmark đo đúng giai đoạn mong muốn.
- Dùng nhiều fork và báo cáo độ phân tán.
- Tránh dead-code elimination bằng cách tiêu thụ kết quả.
- Đo allocation và GC khi workload tạo object.
- Nếu quan tâm startup, đo riêng startup thay vì chỉ xem kết quả sau warm-up.

### Đừng vô tình benchmark interpreter

Một benchmark có warm-up quá ngắn hoặc method không đủ nóng có thể đo phần lớn thời gian interpreter hoặc C1. Điều đó không sai nếu mục tiêu là đo startup, nhưng sẽ không đại diện cho steady-state C2.

Ngược lại, ép toàn bộ ứng dụng biên dịch bằng -Xcomp không mô phỏng chính xác hành vi tiered compilation bình thường. Nó có thể thay đổi đáng kể thời gian startup và profile.

## 13. Code cache và giới hạn tài nguyên JIT

Mã máy được biên dịch cần được lưu trong vùng nhớ code cache. Code cache có giới hạn và được HotSpot quản lý theo các phân vùng hoặc cách tổ chức phụ thuộc phiên bản.

Nếu code cache bị áp lực:

- JVM có thể gặp khó khăn khi cài đặt thêm mã máy.
- Một số compilation task có thể bị trì hoãn hoặc thất bại.
- Runtime có thể phát cảnh báo liên quan tới code cache.
- Hiệu năng có thể suy giảm nếu các method nóng không được biên dịch như mong muốn.

Có thể kiểm tra thông tin code cache bằng:

~~~bash
jcmd <pid> Compiler.codecache
~~~

Hoặc quan sát log và JFR event liên quan.

Không nên tăng code cache một cách máy móc. Trước tiên hãy kiểm tra số lượng method được biên dịch, class loading, framework tạo nhiều class động, compiler directives và thời gian sống của mã đã biên dịch.

## 14. Các tình huống thường gặp khi cấu hình C1/C2

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Startup nhanh nhưng throughput thấp | Chưa warm-up hoặc giới hạn tier quá thấp | Kiểm tra compilation log, JFR và tier đang chạy |
| CPU tăng trong giai đoạn warm-up | C1/C2 đang biên dịch nhiều method | Đọc JFR compilation và compiler thread activity |
| Benchmark giữa các lần chạy chênh lệch lớn | Warm-up, profile, fork hoặc môi trường không ổn định | Tăng fork, kiểm soát input và JDK |
| Method chạy nhanh rồi chậm lại | Profile thay đổi, deoptimization hoặc tải hệ thống khác | Kiểm tra deoptimization event, compilation và CPU |
| Không thấy C2 compilation | Tier bị giới hạn, method chưa đủ nóng hoặc compiler queue/runtime state | Xem VM.flags, PrintCompilation và Compiler.queue |
| C1 compile nhiều nhưng không lên C2 | Method chưa đủ nóng hoặc không đáng tối ưu thêm | Xem invocation/back-edge profile và ngưỡng động |
| Compilation không cài được | Compiler queue, code cache hoặc tài nguyên CPU | Kiểm tra Compiler.queue, Compiler.codecache và JFR |
| Tắt tiered làm hiệu năng xấu | Mất giai đoạn C1/profile và lộ trình tối ưu phù hợp | So sánh lại bằng workload đại diện |

### Ví dụ cấu hình giới hạn C1

Một nhóm thử nghiệm muốn giảm chi phí compilation sâu để quan sát hành vi startup:

~~~bash
java -XX:+TieredCompilation -XX:TieredStopAtLevel=3 -jar application.jar
~~~

Cấu hình này cho phép interpreter và C1 đến level 3, nhưng không cho method lên C2 level 4. Kết quả có thể giảm thời gian compiler C2 trong một số workload, nhưng throughput steady-state cũng có thể giảm.

Đây là cấu hình thử nghiệm. Chỉ nên áp dụng production sau khi đo startup, warm-up, throughput, tail latency và CPU bằng workload đại diện.

## 15. Quy trình điều tra một method không đạt hiệu năng kỳ vọng

Giả sử một API xử lý dữ liệu chậm hơn sau warm-up. Hãy điều tra theo thứ tự:

1. **Xác nhận tiến trình và cấu hình:** dùng jcmd với VM.command_line và VM.flags.
2. **Kiểm tra compilation:** bật PrintCompilation hoặc unified logging trong môi trường thử nghiệm.
3. **Xác định method nóng:** đối chiếu tên method trong compilation log và JFR.
4. **Xem tier:** method đang ở interpreter, C1 level 1/2/3 hay C2 level 4?
5. **Xem vòng lặp:** nếu method được gọi ít lần nhưng chạy vòng lặp dài, kiểm tra OSR.
6. **Kiểm tra inlining:** dùng PrintInlining hoặc compiler log nếu nghi ngờ lời gọi method chưa được inline.
7. **Kiểm tra deoptimization:** xác định có giả định profile nào thường xuyên bị vô hiệu hóa không.
8. **Kiểm tra tài nguyên compiler:** xem queue, code cache và CPU của compiler threads.
9. **Benchmark riêng:** dùng JMH với cùng input, cùng JVM build và nhiều fork.
10. **Đo ở cấp ứng dụng:** xác nhận cải thiện microbenchmark có chuyển thành latency/throughput thực tế hay không.

Một method không ở level 4 không tự động là lỗi. Nếu method chỉ chạy vài lần hoặc không nằm trên đường nóng, việc không biên dịch sâu là quyết định hợp lý.

## 16. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| C1 và C2 là hai phiên bản JDK. | Đây là hai compiler trong HotSpot. |
| Level 4 là cấp bytecode cao nhất. | Level 4 là tier C2 trong HotSpot tiered compilation. |
| Mọi method đều phải đi qua level 1, 2, 3 rồi 4. | JVM có thể chọn đường biên dịch khác hoặc không biên dịch method đó. |
| Level 2 và level 3 đều là C2. | Cả hai là các mức C1; level 4 mới là C2. |
| C1 chỉ dành cho desktop, C2 chỉ dành cho server. | Đây là tên gọi lịch sử; tiered mode phối hợp chúng trong cùng JVM. |
| Method được gọi nhiều lần chắc chắn sẽ lên C2. | Quyết định phụ thuộc ngưỡng, profile, kích thước method, cấu hình và tài nguyên. |
| OSR là một lần gọi method mới. | OSR chuyển frame đang chạy, thường ở vòng lặp, sang mã máy có điểm vào OSR. |
| Deoptimization có nghĩa chương trình lỗi. | Đây là cơ chế bình thường để rời mã tối ưu khi giả định không còn đúng. |
| TieredStopAtLevel=3 tắt toàn bộ JIT. | Nó vẫn cho phép C1 đến level 3; chỉ ngăn lên level 4. |
| -Xint tương đương level 1. | -Xint buộc thực thi interpreter; level 1 là C1 compile không profiling. |
| Một compilation event chứng minh JIT là bottleneck. | Cần đo thời gian compiler và tác động tới ứng dụng. |

## 17. Bài tập tự kiểm tra

### Bài 1: Phân biệt C1 và C2

Một ứng dụng vừa khởi động đã có nhiều method được thực thi. HotSpot biên dịch nhanh một số method, sau đó biên dịch lại một số method khác bằng compiler tối ưu sâu.

**Câu hỏi:** Compiler nào thường thực hiện từng bước? Vì sao HotSpot không đưa mọi method thẳng tới C2?

**Gợi ý:** Xét chi phí biên dịch, warm-up và giá trị của profile.

### Bài 2: Giải thích level 0–4

**Câu hỏi:** Hãy mô tả level 0, 1, 2, 3 và 4. Mức nào là interpreter, mức nào là C1 và mức nào là C2?

**Gợi ý:** Level 2 là C1 profiling giới hạn; level 3 là C1 profiling đầy đủ.

### Bài 3: Chọn TieredStopAtLevel

Một nhóm muốn đo startup và throughput khi chỉ dùng C1 profiling đầy đủ, không dùng C2.

**Câu hỏi:** Nên thử flag nào? Kết quả có thể ảnh hưởng ra sao tới steady-state throughput?

**Gợi ý:** Giới hạn tier tối đa ở level 3.

### Bài 4: Vòng lặp dài nhưng method ít được gọi

Một method chỉ được gọi một lần nhưng chạy vòng lặp vài trăm triệu lượt.

**Câu hỏi:** Vì sao invocation counter có thể không phản ánh độ nóng của vòng lặp? Back-edge counter và OSR giúp gì?

**Gợi ý:** Phân biệt method invocation với số lần vòng lặp quay lại.

### Bài 5: Deoptimization

Một method được C2 tối ưu dựa trên giả định rằng điểm gọi interface chỉ nhận một implementation. Sau đó implementation thứ hai xuất hiện.

**Câu hỏi:** Vì sao mã tối ưu có thể không còn phù hợp? Deoptimization giúp JVM duy trì tính đúng đắn ra sao?

**Gợi ý:** Profile là dữ liệu đã quan sát; guard và uncommon trap hỗ trợ chuyển về trạng thái thực thi tổng quát.

### Bài 6: Chẩn đoán method chậm

Một method quan trọng vẫn chạy chậm sau khi service warm-up.

**Câu hỏi:** Bạn sẽ kết hợp PrintCompilation, PrintInlining, jcmd, JFR và JMH như thế nào để xác định method chưa lên C2, bị deoptimize hay không được inline?

**Gợi ý:** Đầu tiên xác nhận đúng PID và flags; sau đó nối log compilation với method và benchmark.

## 18. Ghi nhớ khi phân tích các mức biên dịch

Khi đánh giá một method trong HotSpot, hãy xác định bốn điều:

1. **Method đang thực thi ở đâu?** Interpreter hay mã máy đã biên dịch?
2. **Tier hiện tại là gì?** C1 level 1/2/3 hay C2 level 4?
3. **Vì sao tier thay đổi?** Invocation, back-edge, profile, OSR, compiler queue hay cấu hình?
4. **Thay đổi đó tác động thế nào?** Startup, warm-up, throughput, tail latency, CPU và code cache.

C1 giúp HotSpot có mã máy nhanh và thu thập profile; C2 sử dụng profile để tối ưu sâu cho phần code thực sự nóng. Tiered compilation điều phối các mức 0–4, còn OSR và deoptimization giúp runtime thích ứng với vòng lặp dài và hành vi thay đổi. Hãy xác minh trạng thái bằng log/JFR và đo bằng benchmark đại diện trước khi thay đổi cấu hình production.

