# Thông dịch bytecode và biên dịch thành mã máy

Sau khi JVM nạp một lớp và sẵn sàng thực thi phương thức, bytecode trong tệp class có thể được chạy bằng interpreter hoặc được biên dịch thành mã máy. Interpreter giúp chương trình bắt đầu nhanh vì JVM có thể thực thi bytecode mà không cần biên dịch trước toàn bộ ứng dụng. JIT compiler (Just-In-Time compiler) quan sát hành vi thực tế, chọn những đoạn mã được chạy thường xuyên và biên dịch chúng thành mã máy đã tối ưu.

Trong JVM hiện đại, hai cơ chế này thường phối hợp. Một phương thức có thể bắt đầu bằng thông dịch, được biên dịch ở mức tối ưu vừa phải để thu thập thông tin, rồi được biên dịch lại ở mức tối ưu sâu hơn khi trở thành mã nóng. Nếu giả định mà compiler dùng để tối ưu không còn đúng, JVM có thể deoptimize và quay lại trạng thái thực thi ít tối ưu hơn nhưng vẫn giữ đúng ngữ nghĩa chương trình.

Bài học tập trung vào đường đi từ bytecode đến mã máy, cách JVM nhận diện mã nóng, cách JIT tối ưu và cách quan sát quá trình này khi phân tích hiệu năng runtime.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích cách interpreter thực thi bytecode JVM và vai trò của operand stack.
2. Phân biệt bytecode độc lập nền tảng với mã máy phụ thuộc kiến trúc CPU.
3. Mô tả cách JVM thu thập profiling và quyết định biên dịch mã nóng.
4. Giải thích tiered compilation và vai trò của các mức biên dịch trong HotSpot.
5. Nhận diện các tối ưu thường gặp như inlining, constant folding, dead code elimination và escape analysis.
6. Giải thích speculative optimization, deoptimization và On-Stack Replacement (OSR).
7. Dùng công cụ JDK, log biên dịch và JFR để quan sát hoạt động interpreter/JIT.
8. Đánh giá benchmark Java đúng cách, có xét đến warm-up và trạng thái tối ưu của JVM.

## 1. Bytecode và mã máy là hai lớp biểu diễn khác nhau

### 1.1. Tại sao Java có bytecode?

Trình biên dịch Java thông thường chuyển mã nguồn thành tệp class chứa bytecode. Bytecode là tập lệnh trung gian được định nghĩa cho JVM. Một tệp class có thể chạy trên nhiều hệ điều hành và kiến trúc CPU nếu môi trường có JVM tương thích.

~~~text
Mã nguồn Java
      |
      | javac
      v
Tệp .class
Bytecode + metadata + constant pool
      |
      | JVM runtime
      +----------------------------+
      |                            |
      v                            v
Interpreter                  JIT compiler
thực thi bytecode             biên dịch bytecode
      |                            |
      |                            v
      |                       Mã máy native
      |                            |
      +-------------+--------------+
                    |
                    v
              CPU thực thi
~~~

Bytecode không phải mã máy của CPU. Ví dụ, lệnh JVM **iadd** có ý nghĩa cộng hai số nguyên trên operand stack. JVM trên x86-64 và JVM trên ARM64 đều phải bảo đảm hành vi của lệnh này, nhưng mã máy cuối cùng có thể khác nhau.

Điều này tạo ra hai lợi ích:

- **Tính di động:** cùng một bytecode có thể được thực thi trên các nền tảng có JVM tương thích.
- **Tối ưu theo runtime:** JIT có thể tận dụng CPU, kiểu đối tượng thực tế, nhánh thường được chọn và tần suất gọi phương thức trong tiến trình hiện tại.

### 1.2. Bytecode dùng mô hình stack-based

JVM là máy ảo dựa trên stack. Mỗi lần gọi phương thức Java, JVM tạo frame. Frame có local variables và operand stack. Lệnh bytecode thường lấy dữ liệu từ local variables hoặc operand stack, thực hiện thao tác rồi đưa kết quả trở lại operand stack.

Xét phương thức:

~~~java
public static int add(int a, int b) {
    int result = a + b;
    return result;
}
~~~

Có thể dùng JDK để xem bytecode:

~~~bash
javac Example.java
javap -c -p Example
~~~

Một đoạn bytecode điển hình cho phương thức add có dạng:

~~~text
0: iload_0
1: iload_1
2: iadd
3: ireturn
~~~

Diễn giải:

| Lệnh | Hành vi |
|---|---|
| iload_0 | Đọc local variable ở slot 0 và đẩy giá trị lên operand stack. |
| iload_1 | Đọc local variable ở slot 1 và đẩy giá trị lên operand stack. |
| iadd | Lấy hai số nguyên trên stack, cộng chúng và đẩy kết quả lên stack. |
| ireturn | Lấy kết quả kiểu int và trả về phương thức gọi. |

Ở mức khái niệm, operand stack biến đổi như sau:

~~~text
Bắt đầu       iload_0       iload_1        iadd         ireturn
  []             [a]          [a, b]        [a+b]          []
~~~

Đây là biểu diễn đơn giản. JVM còn kiểm tra kiểu dữ liệu và giới hạn stack của phương thức khi xác minh bytecode. Các kiểu long và double chiếm hai slot trong local variable array theo mô hình JVM; operand stack cũng có quy tắc riêng cho các giá trị này.

### 1.3. Các nhóm lệnh bytecode thường gặp

Một số nhóm lệnh giúp đọc bytecode dễ hơn:

| Nhóm | Ví dụ | Vai trò |
|---|---|---|
| Hằng số | iconst_0, bipush, ldc | Đưa hằng số lên operand stack. |
| Biến cục bộ | iload, aload, istore, astore | Đọc hoặc ghi local variable. |
| Số học | iadd, isub, imul, idiv | Tính toán trên giá trị số. |
| Đối tượng | new, checkcast, instanceof | Tạo đối tượng hoặc kiểm tra kiểu. |
| Field | getfield, putfield, getstatic, putstatic | Đọc và ghi field instance hoặc static. |
| Gọi phương thức | invokevirtual, invokestatic, invokespecial, invokeinterface, invokedynamic | Điều phối lời gọi phương thức. |
| Điều khiển luồng | ifeq, if_icmpge, goto, tableswitch | Rẽ nhánh và lặp. |
| Trả về | ireturn, areturn, return | Kết thúc phương thức và trả kết quả. |

Bytecode là hợp đồng hành vi mà JVM phải thực thi. Interpreter và JIT có thể sử dụng những chiến lược rất khác nhau, nhưng kết quả quan sát được phải tuân theo đặc tả Java và JVM.

## 2. Interpreter thực thi bytecode như thế nào?

### 2.1. Vai trò của interpreter

Interpreter đọc các lệnh bytecode và thực hiện hành vi tương ứng. Với mỗi lệnh, JVM xác định thao tác cần làm, đọc toán hạng, cập nhật frame hoặc đối tượng liên quan, rồi chuyển sang lệnh tiếp theo.

Ví dụ, với chuỗi lệnh:

~~~text
iload_0
iload_1
iadd
ireturn
~~~

Interpreter lần lượt đọc hai biến cục bộ, cộng chúng trên operand stack và trả kết quả về caller.

Interpreter cho phép ứng dụng bắt đầu chạy sớm. JVM không cần dành thời gian biên dịch tất cả phương thức trước khi chạy. Điều này đặc biệt hữu ích với:

- Ứng dụng chạy ngắn, kết thúc trước khi nhiều phương thức trở thành mã nóng.
- Các nhánh ít khi được sử dụng.
- Các phương thức chỉ được gọi một vài lần.
- Giai đoạn khởi động khi JVM chưa có đủ dữ liệu profiling.

### 2.2. Chi phí của thông dịch

Interpreter phải xử lý từng lệnh bytecode. Tùy cách triển khai, chi phí có thể gồm đọc opcode, điều phối tới đoạn xử lý lệnh, lấy toán hạng, cập nhật stack và kiểm tra trạng thái runtime.

Một phương thức chạy hàng triệu lần có thể lặp lại những bước điều phối này rất nhiều lần. Mã máy đã biên dịch có thể thực hiện nhiều thao tác trực tiếp bằng lệnh CPU, loại bỏ một phần chi phí thông dịch và tận dụng tối ưu hóa liên phương thức.

Tuy vậy, không thể kết luận interpreter luôn chậm trong mọi tình huống. Với đoạn mã ngắn hoặc chạy rất ít lần, thời gian biên dịch và tối ưu có thể lớn hơn phần thời gian tiết kiệm được. JVM cần cân bằng chi phí khởi động, chi phí biên dịch và hiệu năng steady-state.

### 2.3. Interpreter vẫn tham gia vào quá trình tối ưu

Interpreter không chỉ là phương án dự phòng. Trong các JVM có profiling khi thông dịch, quá trình này có thể thu thập thông tin hữu ích:

- Phương thức được gọi bao nhiêu lần.
- Vòng lặp quay lại bao nhiêu lần.
- Nhánh điều khiển nào thường được chọn.
- Kiểu đối tượng thực tế xuất hiện tại một điểm gọi đa hình.
- Một số hành vi liên quan đến cấp phát và lời gọi phương thức.

Thông tin này giúp JIT compiler tối ưu dựa trên hành vi thực tế thay vì chỉ nhìn cấu trúc bytecode tĩnh.

## 3. JIT compiler và nhận diện mã nóng

### 3.1. JIT là gì?

JIT (Just-In-Time) compiler biên dịch bytecode thành mã máy trong khi ứng dụng đang chạy. JVM có thể chọn biên dịch một phương thức hoặc một vòng lặp khi dữ liệu runtime cho thấy đoạn mã đó được thực thi thường xuyên.

JIT tạo ra mã máy phù hợp với kiến trúc CPU hiện tại. Trong HotSpot, mã máy được biên dịch thường được lưu trong code cache để có thể gọi lại mà không phải biên dịch lại ở mỗi lần thực thi.

JIT khác với biên dịch Java thông thường:

| Tiêu chí | Biên dịch Java (javac) | JIT compiler |
|---|---|---|
| Đầu vào | Mã nguồn Java | Bytecode và thông tin runtime |
| Thời điểm | Trước khi chạy ứng dụng | Trong khi JVM đang chạy |
| Đầu ra | Tệp class chứa bytecode | Mã máy native |
| Thông tin tối ưu | Chủ yếu từ mã nguồn và cấu trúc chương trình | Có thể dùng profiling của lần chạy hiện tại |
| Phụ thuộc CPU | Bytecode tương đối độc lập CPU | Mã máy phụ thuộc kiến trúc CPU |

### 3.2. Mã nóng (hot code)

JVM không cần biên dịch mọi phương thức. Nó ưu tiên mã nóng, thường là:

- Phương thức được gọi lặp lại nhiều lần.
- Vòng lặp có số lần quay lại lớn.
- Đoạn mã được gọi thường xuyên qua các luồng xử lý chính.
- Đoạn mã mà profiling cho thấy có tác động đáng kể đến thời gian chạy.

HotSpot có thể dùng bộ đếm lời gọi phương thức và bộ đếm vòng lặp (backedge counters) để theo dõi mức độ hoạt động. Khi một ngưỡng nội bộ được vượt qua, JVM có thể đưa phương thức hoặc vòng lặp vào hàng đợi biên dịch.

Các ngưỡng này phụ thuộc phiên bản JVM, tùy chọn runtime, chế độ biên dịch và trạng thái profiling. Không nên coi một con số cố định là quy tắc chung cho mọi JDK.

### 3.3. Profiling cung cấp thông tin gì?

Profiling động giúp JIT đưa ra quyết định tối ưu. Ví dụ, xét phương thức:

~~~java
interface PriceRule {
    int apply(int price);
}

final class DiscountRule implements PriceRule {
    public int apply(int price) {
        return price - 10;
    }
}

static int calculate(PriceRule rule, int price) {
    return rule.apply(price);
}
~~~

Nếu tại một điểm gọi, profiling cho thấy gần như mọi lần đều nhận DiscountRule, JIT có thể tối ưu dựa trên giả định rằng receiver thường thuộc kiểu này. Nó có thể inline phương thức apply vào calculate và giảm chi phí dispatch.

Nếu sau đó một kiểu triển khai khác xuất hiện, JVM cần bảo đảm hành vi vẫn đúng. Nó có thể dùng guard để kiểm tra giả định trước khi chạy đoạn mã đã tối ưu; khi giả định không đúng, luồng thực thi chuyển sang đường xử lý khác hoặc deoptimize.

Điểm quan trọng là profiling mô tả hành vi đã quan sát được, không phải cam kết rằng hành vi đó sẽ luôn tiếp tục trong tương lai.

## 4. Tiered Compilation trong HotSpot

### 4.1. Vì sao có nhiều mức biên dịch?

Một compiler tối ưu sâu thường mất nhiều thời gian hơn để biên dịch. Nếu JVM chỉ chờ đủ dữ liệu rồi mới tạo mã máy tối ưu nhất, ứng dụng có thể mất nhiều thời gian khởi động. Nếu chỉ dùng compiler rất nhanh, mã máy có thể chưa đạt hiệu năng tốt nhất.

HotSpot giải quyết sự đánh đổi này bằng tiered compilation: phương thức có thể trải qua nhiều mức thực thi và biên dịch. JVM vừa cải thiện hiệu năng sớm, vừa tiếp tục thu thập profiling để tối ưu những đoạn mã quan trọng.

### 4.2. Các mức thường gặp

Trong HotSpot có bật tiered compilation, các mức thường được mô tả như sau:

| Level | Hình thức | Mục đích khái quát |
|---|---|---|
| 0 | Interpreter | Bắt đầu thực thi bytecode và thu thập thông tin runtime. |
| 1 | C1 không profiling đầy đủ | Biên dịch nhanh để có mã máy cơ bản. |
| 2 | C1 với profiling hạn chế | Tạo mã máy và thu thập một phần dữ liệu. |
| 3 | C1 với profiling đầy đủ | Thu thập thông tin runtime phong phú hơn. |
| 4 | C2 tối ưu sâu | Tạo mã máy tối ưu hơn dựa trên profiling và các phép phân tích. |

C1 và C2 là tên các compiler trong HotSpot. Đây không phải tên mức bắt buộc của mọi JVM. Một JVM khác có thể có compiler, tầng tối ưu và chiến lược profiling khác.

~~~mermaid
flowchart TD
    A["Bytecode của phương thức"] --> B["Level 0: Interpreter"]
    B --> C{"Đủ điều kiện biên dịch?"}
    C -->|Chưa| B
    C -->|Có| D["C1: mã máy nhanh"]
    D --> E["Tiếp tục profiling"]
    E --> F{"Mã vẫn nóng và đủ dữ liệu?"}
    F -->|Chưa| D
    F -->|Có| G["C2: mã máy tối ưu sâu"]
    G --> H["Thực thi mã tối ưu"]
    H --> I{"Giả định tối ưu còn hợp lệ?"}
    I -->|Có| H
    I -->|Không| J["Deoptimization hoặc đường xử lý khác"]
    J --> B
~~~

Sơ đồ là mô hình khái quát. JVM có thể chuyển qua các mức khác nhau, biên dịch lại, bỏ qua một mức hoặc chọn đường thực thi tùy dữ liệu và cấu hình.

### 4.3. Compiler thread và hàng đợi biên dịch

Biên dịch JIT thường được thực hiện bởi các compiler thread của JVM. Khi một phương thức đủ điều kiện biên dịch, yêu cầu có thể được đưa vào hàng đợi. Compiler thread lấy yêu cầu, phân tích bytecode, tạo biểu diễn trung gian, tối ưu và sinh mã máy.

Biên dịch thường diễn ra đồng thời với ứng dụng, nhưng vẫn tiêu thụ CPU và bộ nhớ. Khi hệ thống có nhiều mã nóng hoặc nhiều yêu cầu biên dịch, hoạt động JIT có thể góp phần làm tăng tải CPU trong giai đoạn warm-up.

Nếu hàng đợi biên dịch bị quá tải hoặc compiler không theo kịp tốc độ phát sinh mã nóng, thời điểm một số phương thức được tối ưu có thể bị trì hoãn. Đây là lý do cần quan sát cả hoạt động compilation khi phân tích độ trễ khởi động và hiệu năng trong giai đoạn đầu.

## 5. JIT biến bytecode thành mã máy như thế nào?

Quy trình nội bộ thay đổi theo compiler và phiên bản JVM, nhưng có thể hình dung qua các bước sau:

~~~mermaid
flowchart TD
    A["Bytecode và metadata"] --> B["Phân tích phương thức"]
    B --> C["Xây dựng biểu diễn trung gian"]
    C --> D["Áp dụng profiling và giả định"]
    D --> E["Tối ưu hóa"]
    E --> F["Sinh mã máy"]
    F --> G["Lưu vào code cache"]
    G --> H["Chuyển luồng gọi sang mã đã biên dịch"]
~~~

### 5.1. Phân tích bytecode

Compiler đọc bytecode, xác định cấu trúc điều khiển, kiểu dữ liệu, lời gọi phương thức, truy cập field và các đường đi trong phương thức. Nó kết hợp thông tin này với dữ liệu profiling nếu có.

Một phương thức có thể chứa nhiều nhánh. Nếu một nhánh thường xuyên được chọn và nhánh còn lại hiếm khi xuất hiện, compiler có thể tối ưu đường thường gặp nhưng vẫn phải giữ hành vi đúng khi nhánh ít gặp được chạy.

### 5.2. Biểu diễn trung gian (Intermediate Representation)

Thay vì tối ưu trực tiếp trên từng opcode, compiler thường chuyển phương thức thành một biểu diễn trung gian (IR). IR giúp mô tả phép tính, luồng điều khiển, quan hệ dữ liệu và các giả định một cách thuận tiện cho phân tích.

Các compiler khác nhau có thể sử dụng nhiều dạng IR và nhiều bước biến đổi. Không có một cấu trúc IR duy nhất bắt buộc cho mọi JVM.

### 5.3. Tối ưu hóa

Compiler phân tích quan hệ giữa các phép tính và dữ liệu để loại bỏ chi phí không cần thiết, kết hợp phép tính, giảm nhánh và tận dụng đặc điểm CPU. Một số kỹ thuật phổ biến được trình bày ở phần tiếp theo.

### 5.4. Sinh mã máy và cài đặt mã

Sau tối ưu, compiler chọn các lệnh CPU phù hợp, cấp phát thanh ghi, xử lý nhánh và tạo mã máy. Trong HotSpot, mã được đặt vào code cache và JVM cập nhật thông tin cần thiết để lời gọi tiếp theo có thể đi tới phiên bản đã biên dịch.

Mã máy native phụ thuộc kiến trúc và khả năng của CPU. Vì vậy, mã được biên dịch trên một kiến trúc không thể mặc nhiên dùng nguyên trạng trên kiến trúc khác.

## 6. Các tối ưu JIT thường gặp

### 6.1. Method inlining

Inlining thay lời gọi một phương thức bằng phần thân của phương thức đó tại vị trí gọi. Ví dụ:

~~~java
static int square(int x) {
    return x * x;
}

static int total(int value) {
    return square(value) + 5;
}
~~~

Nếu JIT inline square, mã đã tối ưu có thể tương đương với:

~~~java
static int total(int value) {
    return value * value + 5;
}
~~~

Lợi ích:

- Giảm chi phí gọi và trả về phương thức.
- Cho compiler nhìn thấy biểu thức liên tục để tối ưu sâu hơn.
- Có thể loại bỏ kiểm tra hoặc thao tác trung gian khi compiler chứng minh được điều kiện.

Inlining không chỉ dành cho phương thức nhỏ. Quyết định phụ thuộc kích thước, tần suất gọi, độ nóng, độ sâu inline, khả năng phân tích kiểu và ngân sách biên dịch. Inline quá nhiều cũng có thể làm tăng kích thước mã máy và áp lực lên instruction cache.

### 6.2. Constant folding

Nếu compiler chứng minh một biểu thức chỉ phụ thuộc vào các hằng số, nó có thể tính kết quả trước:

~~~java
int limit = 20 * 5;
~~~

Thay vì thực hiện phép nhân mỗi lần, compiler có thể thay biểu thức bằng giá trị 100.

Trong ứng dụng thực tế, giá trị có thể không phải hằng compile-time nhưng trở thành hằng theo thông tin runtime hoặc theo giả định đã được kiểm tra. Khi đó, JVM cần giữ đường xử lý đúng nếu giả định thay đổi.

### 6.3. Constant propagation

Khi một biến có giá trị đã biết tại một điểm trong luồng điều khiển, compiler có thể truyền giá trị đó sang các biểu thức tiếp theo. Ví dụ:

~~~java
int threshold = 50;
if (threshold > 10) {
    process();
}
~~~

Nếu compiler chứng minh điều kiện luôn đúng trong ngữ cảnh đó, nó có thể loại bỏ nhánh không thể xảy ra.

### 6.4. Dead code elimination

Nếu một phép tính không ảnh hưởng kết quả quan sát được và không có tác dụng phụ cần giữ, compiler có thể loại bỏ phép tính đó.

~~~java
int unused = calculateExpensiveValue();
return 42;
~~~

Nếu lời gọi calculateExpensiveValue không có tác dụng phụ và kết quả không được dùng, compiler có thể loại bỏ lời gọi cùng phép tính. Nếu phương thức có tác dụng phụ, chẳng hạn ghi log hoặc thay đổi trạng thái quan sát được, compiler phải bảo toàn hành vi tương ứng.

### 6.5. Loop optimization

Vòng lặp thường là nơi có nhiều phép tính lặp lại. JIT có thể áp dụng:

- Loop invariant code motion: đưa phép tính không đổi theo vòng lặp ra ngoài vòng lặp khi an toàn.
- Loop unrolling: mở rộng một số vòng lặp để giảm chi phí điều khiển lặp và tạo thêm cơ hội tối ưu.
- Strength reduction: thay phép tính tốn kém bằng phép tính rẻ hơn khi tương đương.
- Range-check elimination: loại bỏ kiểm tra biên mảng nếu compiler chứng minh truy cập luôn hợp lệ.

Ví dụ, nếu độ dài mảng và giới hạn vòng lặp có thể được phân tích, compiler có thể loại bỏ một số kiểm tra biên lặp lại. Các tối ưu này phụ thuộc cấu trúc mã, dữ liệu runtime và khả năng chứng minh an toàn.

### 6.6. Escape analysis và scalar replacement

Escape analysis phân tích một đối tượng có thoát khỏi phạm vi mà nó được tạo hay không. Đối tượng có thể không thoát khỏi phương thức hoặc thread, nếu nó không được trả về, lưu vào vùng chia sẻ hoặc truyền tới nơi có thể giữ tham chiếu lâu hơn.

Ví dụ:

~~~java
class Point {
    int x;
    int y;
}

static int distanceSquared() {
    Point point = new Point();
    point.x = 3;
    point.y = 4;
    return point.x * point.x + point.y * point.y;
}
~~~

Nếu compiler chứng minh đối tượng point không thoát khỏi phương thức, nó có thể thay các field bằng giá trị scalar và loại bỏ cấp phát đối tượng trong mã máy đã biên dịch. Kỹ thuật này thường được gọi là scalar replacement.

Cần phân biệt:

- Escape analysis là bước phân tích khả năng thoát của đối tượng.
- Scalar replacement là một tối ưu có thể được thực hiện nhờ kết quả phân tích.
- Không nên mặc định mọi đối tượng local đều được cấp phát trên stack. Đặc tả Java không yêu cầu đối tượng phải nằm trên heap hay stack theo cách mô tả vật lý đơn giản; JVM có quyền tối ưu miễn giữ đúng hành vi quan sát được.

### 6.7. Lock elimination và lock coarsening

Nếu compiler chứng minh một đối tượng không được chia sẻ ra ngoài vùng thực thi hiện tại, một số thao tác đồng bộ trên đối tượng đó có thể không cần thiết. JIT có thể loại bỏ khóa tương ứng (lock elimination).

Lock coarsening có thể gộp một số vùng khóa liên tiếp trên cùng đối tượng thành vùng khóa rộng hơn để giảm chi phí lock/unlock, nếu việc biến đổi không làm thay đổi hành vi đồng bộ có thể quan sát được.

Các tối ưu khóa phụ thuộc JVM và cấu trúc chương trình. Không nên thiết kế mã dựa trên giả định compiler sẽ luôn loại bỏ mọi khóa không cần thiết.

### 6.8. Devirtualization và inline cache

Lời gọi virtual hoặc interface cần xác định phương thức thực tế dựa trên kiểu đối tượng. Khi profiling cho thấy một điểm gọi chủ yếu nhận một kiểu, JIT có thể dùng giả định kiểu để chuyển lời gọi động thành đường gọi trực tiếp có guard.

Inline cache lưu thông tin về kiểu receiver đã gặp tại một điểm gọi. Tùy hành vi, điểm gọi có thể là:

- Monomorphic: chủ yếu thấy một kiểu receiver.
- Polymorphic: thấy một số ít kiểu.
- Megamorphic: thấy nhiều kiểu và khó tối ưu thành một đường gọi đơn giản.

Những thuật ngữ này mô tả hành vi thường gặp trong tối ưu lời gọi động. Chi tiết cấu trúc inline cache phụ thuộc triển khai JVM.

## 7. Speculative optimization, deoptimization và OSR

### 7.1. Tối ưu dựa trên giả định

JIT có thể tạo mã nhanh bằng cách dựa trên thông tin profiling. Ví dụ, nếu một điểm gọi luôn nhận đối tượng thuộc kiểu DiscountRule, compiler có thể inline phương thức của lớp này.

Tuy nhiên, dữ liệu tương lai có thể khác. Một kiểu triển khai khác có thể xuất hiện, một nhánh hiếm có thể trở thành nhánh thường xuyên, hoặc một lớp có thể được nạp làm thay đổi giả định về hierarchy.

JVM có thể đặt guard để kiểm tra giả định. Nếu điều kiện đúng, mã tối ưu tiếp tục chạy. Nếu điều kiện sai, JVM cần chuyển sang đường thực thi bảo toàn ngữ nghĩa.

### 7.2. Deoptimization

Deoptimization là quá trình JVM rời khỏi một phiên bản mã máy đã tối ưu và quay về trạng thái có thể tiếp tục thực thi an toàn, thường là interpreter hoặc một phiên bản mã ít tối ưu hơn.

Các nguyên nhân có thể gồm:

- Guard về kiểu đối tượng không còn đúng.
- Giả định về class hierarchy bị vô hiệu khi một lớp mới được nạp.
- Một nhánh hiếm xuất hiện và không phù hợp với đường mã tối ưu.
- JVM cần khôi phục trạng thái phù hợp để xử lý một tình huống mà mã tối ưu chưa hỗ trợ trực tiếp.

Khi deoptimize, JVM cần tái tạo trạng thái logic của frame, biến cục bộ và operand stack để chương trình tiếp tục như thể nó vẫn đang thực thi bytecode. Người dùng không được thấy sai khác về kết quả do việc chuyển đổi này.

Deoptimization không mặc nhiên là lỗi. Nó là một cơ chế để JVM có thể tận dụng giả định khi chúng đúng và vẫn xử lý chính xác khi chúng sai. Tuy nhiên, deoptimization xảy ra liên tục có thể làm giảm hiệu năng nếu ứng dụng thay đổi kiểu dữ liệu hoặc đường thực thi quá thường xuyên so với giả định tối ưu.

### 7.3. On-Stack Replacement (OSR)

Một vòng lặp có thể chạy rất lâu trong một phương thức đã bắt đầu bằng interpreter. Nếu JVM chỉ biên dịch khi phương thức được gọi lại từ đầu, vòng lặp hiện tại có thể tiếp tục tốn thời gian thông dịch.

OSR cho phép JVM chuyển một frame đang hoạt động sang mã máy đã biên dịch tại một điểm an toàn trong vòng lặp. JVM ánh xạ trạng thái hiện tại của frame sang trạng thái mà phiên bản mã máy cần để tiếp tục.

~~~mermaid
flowchart TD
    A["Phương thức bắt đầu trong interpreter"] --> B["Vòng lặp chạy nhiều lần"]
    B --> C{"Backedge counter đủ nóng?"}
    C -->|Chưa| B
    C -->|Rồi| D["JIT biên dịch phiên bản OSR"]
    D --> E["Ánh xạ trạng thái frame hiện tại"]
    E --> F["Tiếp tục vòng lặp bằng mã máy"]
    F --> G{"Giả định tối ưu còn đúng?"}
    G -->|Có| F
    G -->|Không| H["Deoptimization"]
    H --> B
~~~

OSR đặc biệt hữu ích cho vòng lặp dài. Nó không có nghĩa JVM thay đổi bytecode gốc trong tệp class; JVM tạo và sử dụng phiên bản mã máy tương ứng trong runtime.

### 7.4. Safepoint và khả năng chuyển trạng thái

Một số hoạt động của JVM cần quan sát trạng thái thread nhất quán, chẳng hạn một số thao tác GC, deoptimization hoặc thao tác runtime khác. Safepoint là trạng thái mà thread có thể dừng tại vị trí an toàn để JVM thực hiện công việc cần thiết.

Compiler cần tạo metadata để JVM có thể xác định trạng thái Java tương ứng khi thread đang chạy mã máy đã tối ưu. Điều này giúp JVM vẫn có thể xử lý GC, exception, stack walking và các thao tác runtime dù mã Java đã được biên dịch thành mã native.

Không phải mọi lần chuyển đổi đều dừng toàn bộ ứng dụng theo cùng một cách. Thời gian và phạm vi safepoint phụ thuộc thao tác JVM và collector.

## 8. Code cache và vòng đời mã đã biên dịch

### 8.1. Code cache là gì?

Trong HotSpot, code cache là vùng bộ nhớ dùng để lưu mã máy được JIT compiler tạo ra và một số stub runtime. Khi phương thức đã có phiên bản mã máy, JVM có thể điều hướng lời gọi phù hợp tới phiên bản đó.

Code cache khác với Java heap:

- Heap lưu đối tượng Java và được GC quản lý.
- Code cache lưu mã máy và cấu trúc liên quan đến mã đã biên dịch.
- Tùy chọn -Xmx giới hạn heap, không phải giới hạn code cache.

Code cache là chi tiết triển khai HotSpot. Các JVM khác có thể quản lý mã đã biên dịch theo cấu trúc khác.

### 8.2. Khi code cache chịu áp lực

Nếu code cache đạt giới hạn, JVM có thể gặp khó khăn khi lưu thêm mã đã biên dịch. Tùy phiên bản và cấu hình, JVM có thể dọn các nmethod không còn dùng, điều chỉnh hoạt động biên dịch hoặc phát cảnh báo về code cache.

Dấu hiệu cần xem:

- Log cảnh báo code cache đầy hoặc gần đầy.
- Số lượng mã được biên dịch tăng nhanh.
- Compiler ngừng hoặc giảm biên dịch do thiếu không gian.
- Hiệu năng giảm sau giai đoạn warm-up dù CPU ứng dụng không thay đổi nhiều.

Không nên tăng code cache một cách máy móc. Cần kiểm tra số lượng phương thức nóng, hành vi sinh mã, cấu hình compiler và phiên bản JVM trước khi thay đổi giới hạn.

## 9. Quan sát interpreter và JIT trong thực tế

### 9.1. Xem bytecode bằng javap

Tạo chương trình:

~~~java
public class JitDemo {
    static int sum(int n) {
        int total = 0;
        for (int i = 0; i < n; i++) {
            total += i;
        }
        return total;
    }

    public static void main(String[] args) {
        long checksum = 0;
        for (int i = 0; i < 100_000; i++) {
            checksum += sum(100);
        }
        System.out.println(checksum);
    }
}
~~~

Biên dịch và xem bytecode:

~~~bash
javac JitDemo.java
javap -c -p JitDemo
~~~

Tập trung vào:

- Lệnh nạp và lưu biến cục bộ.
- Lệnh cộng số nguyên.
- Lệnh so sánh và nhảy để tạo vòng lặp.
- Lời gọi sum từ main.
- Lệnh trả về.

Số offset và chuỗi bytecode chính xác có thể khác giữa phiên bản compiler, JDK và mã nguồn. Dùng kết quả javap của chính chương trình đang khảo sát thay vì ghi nhớ một chuỗi lệnh cố định.

### 9.2. Quan sát hoạt động biên dịch trên HotSpot

Với HotSpot, có thể bật log compilation:

~~~bash
java -XX:+PrintCompilation JitDemo
~~~

Tùy phiên bản JDK, tùy chọn chẩn đoán có thể khác hoặc yêu cầu mở khóa diagnostic options. Với JDK hỗ trợ unified logging, có thể thử:

~~~bash
java -Xlog:jit+compilation=debug JitDemo
~~~

Log compilation thường cho biết phương thức nào được biên dịch, mức biên dịch, trạng thái OSR hoặc thông tin liên quan tùy phiên bản. Đọc log cần chú ý PID, timestamp, tên phương thức và các cột level/OSR nếu được in ra.

Các tùy chọn log cụ thể có thể thay đổi giữa bản phát hành. Khi một tag không được hỗ trợ, kiểm tra java -Xlog:help để xem tag khả dụng.

### 9.3. Dùng LogCompilation và công cụ phân tích

HotSpot có thể tạo log chi tiết hơn bằng các tùy chọn diagnostic phù hợp:

~~~bash
java -XX:+UnlockDiagnosticVMOptions -XX:+LogCompilation -XX:LogFile=jit.log JitDemo
~~~

Tệp log này có cấu trúc XML và chứa nhiều thông tin về các yêu cầu biên dịch, profiling, quyết định tối ưu và trạng thái mã. Có thể dùng JITWatch hoặc công cụ phân tích tương thích để liên kết log compilation với bytecode và mã assembly khi có cấu hình hỗ trợ.

Không nên đọc log XML lớn bằng mắt từ đầu đến cuối. Hãy lọc theo tên phương thức, compile ID hoặc thời điểm để tìm sự kiện liên quan đến phương thức đang điều tra.

### 9.4. Dùng jcmd để xem trạng thái compiler

Với một JVM đang chạy, jcmd có thể cung cấp thông tin chẩn đoán:

~~~bash
jcmd <pid> help
jcmd <pid> Compiler.queue
jcmd <pid> Compiler.codecache
~~~

- Compiler.queue hiển thị thông tin hàng đợi biên dịch trên JVM hỗ trợ lệnh này.
- Compiler.codecache hiển thị tình trạng code cache trên JVM hỗ trợ lệnh này.
- help liệt kê các diagnostic command thực sự có trên tiến trình đang chạy.

Thay PID bằng process ID của tiến trình Java. Không phải mọi lệnh có mặt trên mọi phiên bản JDK hoặc mọi bản JVM.

### 9.5. Dùng Java Flight Recorder

Java Flight Recorder (JFR) có thể ghi sự kiện runtime liên quan đến compilation, CPU, thread, allocation và GC. Có thể bắt đầu ghi với cấu hình profile:

~~~bash
jcmd <pid> JFR.start name=JitInvestigation settings=profile duration=60s filename=jit-investigation.jfr
~~~

Sau khi ghi xong, xem sự kiện liên quan:

~~~bash
jfr summary jit-investigation.jfr
jfr print --events jdk.Compilation jit-investigation.jfr
~~~

Danh sách sự kiện có thể thay đổi theo JDK và cấu hình recording. Nếu sự kiện không xuất hiện, dùng jfr metadata hoặc jfr summary để kiểm tra những sự kiện thực tế có trong tệp.

JFR giúp trả lời những câu hỏi như:

- Có hoạt động biên dịch đáng kể trong giai đoạn khởi động không?
- Phương thức nào được biên dịch nhiều lần?
- Compiler thread tiêu thụ bao nhiêu CPU?
- Việc biên dịch có trùng với giai đoạn độ trễ tăng không?
- Mã nóng có xuất hiện sau một khoảng warm-up nhất định không?

### 9.6. Bảng chọn công cụ

| Câu hỏi | Công cụ nên bắt đầu |
|---|---|
| Phương thức Java sinh bytecode nào? | javap -c -p |
| Phương thức nào đang được biên dịch? | -XX:+PrintCompilation hoặc unified compilation log |
| Vì sao phương thức được biên dịch ở một mức nhất định? | LogCompilation, JITWatch hoặc dữ liệu profiling phù hợp |
| Hàng đợi compiler có đang tích tụ không? | jcmd PID Compiler.queue nếu được hỗ trợ |
| Code cache còn bao nhiêu dung lượng? | jcmd PID Compiler.codecache nếu được hỗ trợ |
| Compilation có liên quan đến CPU hoặc độ trễ không? | JFR và profiler |
| CPU cao nằm ở phương thức nào? | JFR, async-profiler hoặc profiler tương thích |

## 10. Benchmark Java và hiện tượng warm-up

### 10.1. Vì sao lần chạy đầu khác những lần sau?

Khi JVM vừa khởi động, nhiều phương thức chưa được biên dịch. Chương trình có thể bắt đầu bằng interpreter, sau đó một số phương thức trở thành mã nóng và được JIT biên dịch.

Do đó, hiệu năng có thể thay đổi theo thời gian:

~~~text
Hiệu năng
  ^
  |                         _____________
  |                    ____/
  |               ____/
  |          ____/
  |_________/
  +--------------------------------------> Thời gian
       khởi động       warm-up      steady-state
~~~

Đây là mô hình minh họa. Không phải ứng dụng nào cũng có đường cong như vậy; có ứng dụng chạy ngắn, có ứng dụng ổn định từ đầu, và có ứng dụng chịu tải thay đổi theo thời gian.

### 10.2. Những lỗi benchmark thường gặp

**Đo cả thời gian khởi động rồi kết luận về steady-state.** Nếu mục tiêu là hiệu năng lâu dài, cần tách thời gian khởi động và warm-up khỏi giai đoạn đo.

**Đo quá ít lần.** Một vài lần chạy có thể bị ảnh hưởng bởi JIT, GC, hệ điều hành, CPU frequency scaling và tải nền.

**Để compiler loại bỏ phép tính.** Nếu kết quả không được sử dụng và phép tính không có tác dụng phụ, JIT có thể loại bỏ nó. Benchmark khi đó không còn đo công việc mà người viết nghĩ rằng đang đo.

**Dùng dữ liệu quá đơn giản.** Hằng số hoặc dữ liệu có cấu trúc quá dễ dự đoán có thể giúp compiler tối ưu mạnh hơn so với workload thực tế.

**Không kiểm soát GC và cấp phát.** Một phép đo có thể bị ảnh hưởng bởi GC hoặc áp lực cấp phát. Cần ghi nhận allocation rate và GC event nếu bài toán liên quan.

**Không dùng harness phù hợp.** Với benchmark vi mô, nên dùng Java Microbenchmark Harness (JMH) thay vì tự viết vòng lặp đo thời gian bằng System.nanoTime() mà không kiểm soát warm-up, fork, dead-code elimination và các yếu tố nhiễu.

### 10.3. Ví dụ JMH ở mức khái niệm

Một benchmark JMH tối thiểu có thể có dạng:

~~~java
import org.openjdk.jmh.annotations.*;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(java.util.concurrent.TimeUnit.NANOSECONDS)
public class SumBenchmark {
    @Param({"100", "1000"})
    int size;

    @Benchmark
    public long sum() {
        long total = 0;
        for (int i = 0; i < size; i++) {
            total += i;
        }
        return total;
    }
}
~~~

JMH quản lý warm-up, measurement và fork theo cấu hình benchmark. Kết quả trả về từ phương thức benchmark giúp harness quan sát kết quả tính toán, giảm nguy cơ phép tính bị loại bỏ hoàn toàn.

Đây chỉ là phần thân benchmark. Để chạy, dự án cần cấu hình dependency và plugin JMH theo hướng dẫn của phiên bản đang dùng. Không nên so sánh kết quả giữa các máy hoặc JDK khác nhau nếu chưa ghi lại cấu hình môi trường.

## 11. Phân tích triệu chứng hiệu năng liên quan đến JIT

| Triệu chứng | Khả năng cần kiểm tra | Dữ liệu nên thu thập |
|---|---|---|
| Thời gian phản hồi cao sau khi khởi động | Mã nóng chưa được biên dịch hoặc compiler đang bận | JFR, compilation log, latency theo thời gian |
| CPU tăng trong warm-up | Nhiều phương thức đang được biên dịch | JFR compilation event, compiler thread CPU |
| Hiệu năng giảm sau khi một kiểu đối tượng mới xuất hiện | Giả định profiling hoặc inline cache thay đổi | Compilation log, JFR, profile kiểu receiver |
| Phương thức liên tục bị deoptimize | Giả định tối ưu không ổn định | LogCompilation và sự kiện deoptimization nếu có |
| Code cache gần đầy | Quá nhiều mã máy hoặc giới hạn code cache thấp | Compiler.codecache, log JVM |
| Benchmark giữa hai lần chạy khác xa | Warm-up, fork, GC, JIT hoặc tải hệ thống khác nhau | JMH result, JFR, cấu hình JVM |
| CPU cao dù heap không tăng | Tính toán nóng, vòng lặp, lock contention hoặc compiler activity | CPU profile, JFR, compilation log |

Không nên kết luận JIT là nguyên nhân chỉ từ một dấu hiệu như CPU cao hoặc độ trễ tăng. Hãy đối chiếu thời điểm compilation, trạng thái thread, GC và profile CPU để xác định phần chi phí thực sự.

## 12. Những nhầm lẫn cần tránh

1. **Coi bytecode là mã máy.** Bytecode là lệnh của JVM; mã máy là lệnh dành cho CPU cụ thể.
2. **Cho rằng JVM luôn biên dịch toàn bộ chương trình trước khi chạy.** Interpreter cho phép thực thi ngay; JIT chỉ biên dịch những đoạn phù hợp với chính sách runtime.
3. **Cho rằng phương thức được JIT biên dịch chỉ một lần.** JVM có thể biên dịch lại ở mức khác hoặc deoptimize khi giả định không còn đúng.
4. **Cho rằng phương thức càng nhỏ luôn được inline.** Quyết định inline còn phụ thuộc profiling, ngân sách compiler, call-site và các ràng buộc khác.
5. **Cho rằng mã đã biên dịch luôn nhanh hơn trong mọi tình huống.** Với mã chạy ít lần, chi phí biên dịch có thể không được bù lại.
6. **Cho rằng deoptimization đồng nghĩa với lỗi ứng dụng.** Đây là cơ chế hợp lệ để khôi phục trạng thái khi giả định tối ưu không còn phù hợp.
7. **Cho rằng mọi JVM dùng C1 và C2.** Đây là chi tiết của HotSpot; JVM khác có thể dùng compiler và chính sách khác.
8. **Cho rằng tăng code cache luôn giải quyết được hiệu năng.** Cần xác định code cache thực sự là nút thắt trước khi thay đổi cấu hình.
9. **Cho rằng benchmark vòng lặp đơn giản phản ánh workload thật.** JIT có thể loại bỏ hoặc tối ưu mạnh phép tính trong benchmark không được thiết kế cẩn thận.

## Kết luận

Interpreter cho phép JVM bắt đầu thực thi bytecode nhanh và thu thập thông tin runtime. JIT compiler sử dụng thông tin đó để nhận diện mã nóng, biên dịch thành mã máy và áp dụng các tối ưu như inlining, constant folding, loop optimization và escape analysis. Tiered compilation giúp cân bằng thời gian khởi động với hiệu năng lâu dài.

Vì JIT có thể dựa trên giả định về kiểu dữ liệu và hành vi đã quan sát, JVM cần guard, deoptimization và OSR để chuyển đổi an toàn khi tình huống runtime thay đổi. Khi điều tra hiệu năng, hãy kết hợp bytecode từ javap, compilation log, JFR, thông tin code cache và benchmark có warm-up rõ ràng. Những dữ liệu này giúp xác định chương trình đang thông dịch, đang được biên dịch, đã chạy mã máy tối ưu hay đang mất hiệu năng do một giả định không còn phù hợp.
